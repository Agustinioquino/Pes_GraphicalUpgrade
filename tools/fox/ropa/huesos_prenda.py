# (02/01/2027 vcc50i, Agustin: "los calentadores mangas torso deberian adaptarse mejor a la musculatura y a los cambios de tamaño",
# "lo mismo con las piernas y medias") HUESOS DE LA PIEL EN LA PRENDA.
# Para que una prenda pegada a la pierna (media) se mueva EXACTAMENTE como la piel de abajo, su shader tiene que ver lo mismo que el
# de la piel: el mismo personaje (los shaders lo buscan con el hueso 0 de la paleta del dibujo: en la piel es dsk_hip) y la misma
# rodilla (sk_thigh y sk_leg de cada lado). Las medias de Konami traen otra paleta (la corta solo pie y canilla). Aca se agregan a la
# paleta de la prenda los huesos que faltan, SIN tocar posiciones, normales, UV, pesos ni triangulos:
#   - dsk_hip pasa a ser el hueso 0 de la paleta (los demas se corren un lugar: a cada indice de hueso con peso se le suma 1)
#   - sk_thigh_l / sk_leg_l / sk_thigh_r / sk_leg_r que falten van al final; ningun vertice los usa (igual que sk_leg en thigh_*.fmdl
#     de Konami, que esta en la paleta con caja de un punto y sin pesos)
# Los registros de hueso se copian del archivo donante (thigh_short.fmdl). El archivo se rearma corriendo los offsets.
# Uso: python3 huesos_prenda.py <prenda.fmdl> <donante.fmdl> <salida.fmdl>
import sys, os, struct, zlib, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from fmdl import Fmdl, meshes
QUIERO = ['dsk_hip', 'sk_thigh_l', 'sk_leg_l', 'sk_thigh_r', 'sk_leg_r']
PADRE = {'dsk_hip': None, 'sk_thigh_l': 'dsk_hip', 'sk_thigh_r': 'dsk_hip', 'sk_leg_l': 'sk_thigh_l', 'sk_leg_r': 'sk_thigh_r'}
A16 = lambda n: (n + 15) & ~15

def tablas(d):
    info, = struct.unpack_from('<Q', d, 8); assert info == 64
    n0, n1, s0, s0len, s1, s1len = struct.unpack_from('<IIIIII', d, 32)
    t0 = [struct.unpack_from('<HHI', d, 64 + 8 * i) for i in range(n0)]
    t1 = [struct.unpack_from('<III', d, 64 + 8 * n0 + 12 * i) for i in range(n1)]
    return n0, n1, s0, s0len, s1, s1len, t0, t1

def blend_lugar(f):
    """por malla: (offset absoluto del primer vertice, stride, offset del indice de huesos, offset del peso, cantidad, grupo)"""
    d = f.d; out = []
    cnt, off = f.b0[3]; mfa_cnt, mfa_off = f.b0[9]; mf_cnt, mf_off = f.b0[10]; vf_cnt, vf_off = f.b0[11]; bo_cnt, bo_off = f.b0[14]
    buf_base, _ = f.b1[2]
    bufs = [struct.unpack_from('<IIII', d, bo_off + 16 * i) for i in range(bo_cnt)]
    for m in range(cnt):
        e = d[off + 0x30 * m: off + 0x30 * (m + 1)]
        matinst, bgroup, index, nvert = struct.unpack_from('<HHHH', e, 4)
        nmf, nvf, _, _, fmf, fvf = struct.unpack_from('<BBBBHH', d, mfa_off + 8 * index)
        vfs = [struct.unpack_from('<BBH', d, vf_off + 4 * (fvf + i)) for i in range(nvf)]
        vi = 0; li = lw = None
        for k in range(nmf):
            bidx, nf, stride, typ, moff = struct.unpack_from('<BBBBI', d, mf_off + 8 * (fmf + k))
            base = buf_base + bufs[bidx][2] + moff
            for usage, fmt, voff in vfs[vi: vi + nf]:
                if usage == 7 and fmt == 9: li = (base, stride, voff)
                if usage == 1 and fmt == 8: lw = (base, stride, voff)
            vi += nf
        assert li and lw, 'malla %d sin indices / pesos de hueso' % m
        out.append((li, lw, nvert, bgroup))
    return out

def agregar(src, donante, dst, ver=True):
    d = open(src, 'rb').read(); F = Fmdl(src); D = Fmdl(donante); dd = D.d
    n0, n1, s0, s0len, s1, s1len, t0, t1 = tablas(d)
    tipos = [t for t, _, _ in t0]; assert tipos[0] == 0 and tipos.index(13) == tipos.index(12) + 1, tipos
    c0, o0 = t0[0][1], t0[0][2]; i12 = tipos.index(12); c12, o12 = t0[i12][1], t0[i12][2]; c13, o13 = t0[i12 + 1][1], t0[i12 + 1][2]
    assert o0 == 0 and t0[1][2] == c0 * 0x30 and o13 % 16 == 0 and 0 <= o13 - (o12 + 8 * c12) < 16
    assert (t0[i12 + 2][2] if i12 + 2 < n0 else s0len) >= o13 + 0x20 * c13 and (i12 + 2 >= n0 or t0[i12 + 2][2] == o13 + 0x20 * c13)
    assert [t for t, _, _ in t1][-1] == 3 and len(F.groups) == 1, 'se espera una sola paleta y las cadenas al final'
    nombres = [b['name'] for b in F.bones]; dn = [b['name'] for b in D.bones]
    faltan = [n for n in QUIERO if n not in nombres]
    S0 = d[s0: s0 + s0len]; o3, l3 = t1[-1][1], t1[-1][2]; cad = bytearray(d[s1 + o3: s1 + o3 + l3])
    dc, do = D.b0[0]; d13c, d13o = D.b0[13]
    hues = bytearray(); desc = bytearray(); cajas = bytearray(); mundo = {b['name']: np.array(b['world'][:3]) for b in F.bones}
    for k, n in enumerate(faltan):
        j = dn.index(n); rec = bytearray(dd[do + 0x30 * j: do + 0x30 * (j + 1)])
        _, _, caja_d, unk = struct.unpack_from('<HhHH', rec, 0); loc = np.array(struct.unpack_from('<3f', rec, 0x10))
        p = PADRE[n]; ip = -1 if p is None else (nombres + faltan).index(p)
        w = np.array(struct.unpack_from('<3f', rec, 0x20)) if p is None else mundo[p] + loc; mundo[n] = w
        struct.pack_into('<HhHH', rec, 0, len(F.strings) + k, ip, c13 + k, unk); struct.pack_into('<3f', rec, 0x20, *w)
        hues += rec
        desc += struct.pack('<HHI', 3, len(n), len(cad)); cad += n.encode('ascii') + b'\0'
        bx = struct.unpack_from('<8f', dd, d13o + 0x20 * caja_d)
        if bx[:3] != bx[4:7]:                                    # el donante tiene vertices en ese hueso y la prenda no: caja de un punto
            pt = np.array(struct.unpack_from('<3f', dd, do + 0x30 * j + 0x20)); bx = (*pt, 1.0, *pt, 1.0)
        cajas += struct.pack('<8f', *bx)
    k = len(faltan)
    # seccion 0 rearmada: huesos + (bloques 1..11 tal cual) + cadenas + relleno a 16 + cajas + (lo que sigue tal cual)
    a = S0[:c0 * 0x30] + hues + S0[c0 * 0x30: o12 + 8 * c12] + desc
    o13n = A16(len(a)); a += b'\0' * (o13n - len(a)) + S0[o13: o13 + 0x20 * c13] + cajas
    corr = len(a) - (o13 + 0x20 * c13); assert corr % 16 == 0
    a += S0[o13 + 0x20 * c13:]
    # paleta: dsk_hip primero, lo de antes corrido un lugar, los demas agregados al final
    todos = nombres + faltan; gc, go_ = F.b0[5]; go = go_ - s0; assert gc == 1
    viejo = F.groups[0]; nuevo = [todos.index('dsk_hip')] + [i for i in viejo if todos[i] != 'dsk_hip'] + [todos.index(n) for n in QUIERO[1:] if todos.index(n) not in viejo]
    assert len(nuevo) <= 32 and 'dsk_hip' not in [todos[i] for i in viejo], 'paleta llena o dsk_hip ya estaba'
    go += 0x30 * k                                               # el bloque 5 esta entre los que se corrieron con los huesos
    a = bytearray(a); struct.pack_into('<H', a, go + 2, len(nuevo)); struct.pack_into('<%dH' % len(nuevo), a, go + 4, *nuevo)
    # tabla de bloques
    tab = bytearray()
    for i, (t, c, o) in enumerate(t0):
        if t == 0: c += k
        elif i < i12: o += 0x30 * k
        elif t == 12: c += k; o += 0x30 * k
        elif t == 13: c += k; o = o13n
        else: o += corr
        tab += struct.pack('<HHI', t, c, o)
    s1b = bytearray(d[s1: s1 + o3]) + cad; l3n = len(cad); s1b += b'\0' * (A16(len(s1b)) - len(s1b))
    for t, o, l in t1[:-1]: tab += struct.pack('<III', t, o, l)
    tab += struct.pack('<III', 3, o3, l3n)
    cab = bytearray(d[:64]); struct.pack_into('<IIIIII', cab, 32, n0, n1, s0, len(a), s0 + len(a), len(s1b))
    out = bytearray(bytes(cab) + bytes(tab) + d[64 + len(tab): s0] + bytes(a) + bytes(s1b))
    # indices de hueso de cada vertice: +1 donde el peso no es 0 (los lugares sin peso quedan en 0)
    cambio = s0 + len(a) - s1; nv = 0
    for (bi, st, vo), (bw, stw, vow), nvert, g in blend_lugar(F):
        for i in range(nvert):
            pi = bi + st * i + vo + cambio; pw = bw + stw * i + vow + cambio
            for c in range(4):
                if out[pw + c]: out[pi + c] += 1
                else: out[pi + c] = 0
        nv += nvert
    open(dst, 'wb').write(out)
    if ver: print('%s: +%d huesos (%s), paleta %d -> %d, %d vertices, %d -> %d bytes' % (os.path.basename(src), k, ' '.join(faltan), len(viejo), len(nuevo), nv, len(d), len(out)))
    comprobar(src, dst, donante)
    return faltan, nuevo

def comprobar(src, dst, donante):
    """el archivo nuevo se lee bien y solo cambio lo que tenia que cambiar"""
    A, B, D = Fmdl(src), Fmdl(dst), Fmdl(donante); MA, MB = meshes(A), meshes(B)
    na, nb = [b['name'] for b in A.bones], [b['name'] for b in B.bones]
    assert nb[:len(na)] == na and all(n in nb for n in QUIERO), nb
    assert A.strings == B.strings[:len(A.strings)], 'cadenas corridas'
    pal = [nb[i] for i in B.groups[0]]; assert pal[0] == 'dsk_hip' and pal[1:1 + len(A.groups[0])] == [na[i] for i in A.groups[0]], pal
    assert len(set(pal)) == len(pal) and all(n in pal for n in QUIERO)
    for b in B.bones:                                              # padres validos y posicion de mundo = padre + local
        if b['parent'] >= 0:
            p = B.bones[b['parent']]; assert np.abs(np.array(p['world'][:3]) + np.array(b['local'][:3]) - np.array(b['world'][:3])).max() < 2e-3, b
    dn = {b['name']: b for b in D.bones}
    for n in nb[len(na):]: assert np.abs(np.array(dn[n]['local']) - np.array(next(b for b in B.bones if b['name'] == n)['local'])).max() == 0
    assert len(MA) == len(MB)
    for a, b in zip(MA, MB):
        for k in ('pos', 'w', 'nrm', 'tan', 'uv', 'faces'): assert np.array_equal(a[k], b[k]), k
        m = a['w'] > 0                                            # mismo hueso (por nombre) en cada lugar con peso
        assert np.array_equal(np.array(na)[a['idx']][m], np.array(nb)[b['idx']][m]), 'pesos a otro hueso'
    # el resto del archivo igual, bloque por bloque
    ta, tb = tablas(A.d), tablas(B.d)
    def bloque0(d, T, i):
        s0, s0len, t0 = T[2], T[3], T[6]; fin = t0[i + 1][2] if i + 1 < len(t0) else s0len
        return d[s0 + t0[i][2]: s0 + fin]
    for i, (t, c, o) in enumerate(ta[6]):
        if t in (0, 5, 12, 13): continue
        x, y = bloque0(A.d, ta, i), bloque0(B.d, tb, i)
        assert x.rstrip(b'\0') == y.rstrip(b'\0') and tb[6][i][1] == c, 'bloque %d cambio' % t
    s1a, s1b = ta[4], tb[4]
    for (t, o, l), (t2, o2, l2) in zip(ta[7][:-1], tb[7][:-1]):
        assert (t, o, l) == (t2, o2, l2)
        x, y = np.frombuffer(A.d, np.uint8, l, s1a + o), np.frombuffer(B.d, np.uint8, l2, s1b + o2)
        dif = int((x != y).sum())
        assert t == 2 or dif == 0, 'bloque %d de la seccion 1 cambio' % t
        if t == 2: assert dif <= 4 * sum(m['nvert'] for m in MA), dif
    assert len(B.d) == tb[4] + tb[5]
    return True

if __name__ == '__main__':
    agregar(*sys.argv[1:4])
