# (16/12, Agustin: "problemas" -> en el juego una pierna se veia oscura y la otra con la media transparente, en todas las piernas)
# CAUSA: la pierna derecha nueva es el espejo de la izquierda con los mismos triangulos -> en una pierna las normales
# quedaron para ADENTRO (luz al reves = oscura) y en la otra el sentido de los triangulos quedo al reves del de Konami
# (el juego descarta las caras de atras: se ve el interior, la media "transparente").
# Konami (medido en thigh / socks / tights / spats): normal guardada hacia AFUERA y cross(b-a, c-a) hacia ADENTRO.
# Este arreglo, por malla y por lado (x > 0 / x < 0): normal y signo w de la tangente invertidos si apuntan adentro;
# triangulos (a, b, c) -> (a, c, b) si quedaron hacia afuera. No cambia la cantidad de vertices ni de indices ni su orden.
import sys, os, struct, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); sys.path.append('/home/user/Pes_GraphicalUpgrade/tools/fox')
from fmdl import Fmdl
import fmdl as FM

def radial(P, idx_side, pts):
    """vector desde el eje de la pierna (centro de cada banda de 1 cm del mismo lado) hacia pts, sin componente y"""
    c = P[idx_side]; bins = np.round(c[:, 1] / 0.01).astype(int); cen = {}
    for b in np.unique(bins): cen[b] = c[bins == b].mean(0)
    pb = np.round(pts[:, 1] / 0.01).astype(int)
    ax = np.array([cen.get(b, cen[min(cen, key=lambda k: abs(k - b))]) for b in pb])
    r = pts - ax; r[:, 1] = 0; return r

def tangentes_malla(path, k):
    """(22/12, revisar_mallas.py) reescribe en el lugar las tangentes de la malla k desde su propia UV y su normal (no cambia nada mas)"""
    import subdividir_publico as SP; from geom import tangents
    f = Fmdl(path); M = SP.read_mesh(f, k); at = {v['usage']: SP.decode(v, SP.get_attr(M, v)) for v in M['vfs']}; m = FM.meshes(f)[k]; b = bytearray(f.d)
    N = at[2][:, :3].astype(np.float64); T, w = tangents(at[0].astype(np.float64), m['faces'].astype(np.int64), at[8][:, :2].astype(np.float64), N)
    vf = [v for v in M['vfs'] if v['usage'] == 14][0]; st = M['streams'][vf['s']]; assert vf['fmt'] == 6
    bo = [struct.unpack_from('<IIII', f.d, f.b0[14][1] + 16 * i) for i in range(f.b0[14][0])]; o0 = f.b1[2][0] + bo[st['bidx']][2] + st['moff'] + vf['voff']
    A = np.column_stack([T, -w]).astype(np.float16)
    for i in range(M['nvert']): b[o0 + i * st['stride']: o0 + i * st['stride'] + 8] = A[i].tobytes()
    open(path, 'wb').write(bytes(b))

def medir(m):
    P = m['pos'].astype(np.float64); F = m['faces']; N = m['nrm'][:, :3].astype(np.float64)
    out = {}
    for s in (1, -1):
        vs = np.where(np.sign(P[:, 0]) == s)[0]; fs = np.where(np.sign(P[F[:, 0], 0]) == s)[0]
        if not len(fs): continue
        a, b, c = P[F[fs, 0]], P[F[fs, 1]], P[F[fs, 2]]; cen = (a + b + c) / 3
        r = radial(P, vs, cen); n = np.cross(b - a, c - a)
        cara = float(((n * r).sum(1) > 0).mean()); nor = float(((N[F[fs]].mean(1) * r).sum(1) > 0).mean())
        out[s] = (vs, fs, cara, nor)
    return out

def arreglar(path):
    f = Fmdl(path); d = bytearray(f.d)
    cnt, off = f.b0[3]; buf_base, _ = f.b1[2]; bo_cnt, bo_off = f.b0[14]
    mfa_cnt, mfa_off = f.b0[9]; mf_cnt, mf_off = f.b0[10]; vf_cnt, vf_off = f.b0[11]
    bufs = [struct.unpack_from('<IIII', f.d, bo_off + 16 * i) for i in range(bo_cnt)]
    ib = [b for b in bufs if b[0] == 1][0]
    rep = []
    for k, m in enumerate(FM.meshes(f)):
        e = f.d[off + 0x30 * k: off + 0x30 * (k + 1)]; ff, fc = struct.unpack_from('<II', e, 0x10)
        _, _, index, nvert = struct.unpack_from('<HHHH', e, 4)
        nmf, nvf, _, _, fmf, fvf = struct.unpack_from('<BBBBHH', f.d, mfa_off + 8 * index)
        vfs = [struct.unpack_from('<BBH', f.d, vf_off + 4 * (fvf + i)) for i in range(nvf)]
        loc = {}; vi = 0                      # usage -> (offset del primer vertice, stride, voff)
        for q in range(nmf):
            bidx, nf, stride, typ, moff = struct.unpack_from('<BBBBI', f.d, mf_off + 8 * (fmf + q))
            for usage, fmt, voff in vfs[vi: vi + nf]: loc[usage] = (buf_base + bufs[bidx][2] + moff, stride, voff, fmt)
            vi += nf
        o = buf_base + ib[2] + 2 * ff
        T = np.frombuffer(bytes(d[o: o + 2 * fc]), '<u2').reshape(-1, 3).copy()
        med = medir(m); r = []
        for s, (vs, fs, cara, nor) in med.items():
            if nor < 0.5:                        # normales hacia adentro: invertir normal y signo w de la tangente
                for usage, comps in ((2, [0, 1, 2]), (14, [3])):
                    base, stride, voff, fmt = loc[usage]; assert fmt == 6
                    for v in vs:
                        p0 = base + stride * v + voff
                        h = np.frombuffer(bytes(d[p0: p0 + 8]), np.float16).copy(); h[comps] = -h[comps]; d[p0: p0 + 8] = h.tobytes()
            if cara > 0.5: T[fs] = T[fs][:, [0, 2, 1]]
            r.append('%s: normal %s, caras %s' % ('x+' if s > 0 else 'x-', 'invertida' if nor < 0.5 else 'ok', 'invertidas' if cara > 0.5 else 'ok'))
        d[o: o + 2 * fc] = T.astype('<u2').tobytes()
        rep.append('malla %d: ' % k + '; '.join(r))
    return bytes(d), rep

def arreglar_archivo(path):
    b, rep = arreglar(path); open(path, 'wb').write(b); return rep

def chequear(path):
    return ['malla %d ' % k + ' '.join('%s cara-afuera %.3f normal-afuera %.3f' % ('x+' if s > 0 else 'x-', c, n) for s, (_, _, c, n) in medir(m).items())
            for k, m in enumerate(FM.meshes(Fmdl(path)))]

def arreglar_var_dds(dds_path, fmdl_path, malla):
    """pes_var_thigh2_*.dds (t127): filas 2 / 5 / 8 = normal A / C / B por vertice; las da vuelta donde no coinciden con la normal del fmdl"""
    b = bytearray(open(dds_path, 'rb').read()); h, w = struct.unpack_from('<II', b, 12)
    D = np.frombuffer(bytes(b), np.float32, count=h * w * 4, offset=148).reshape(h, w, 4).copy()
    N = FM.meshes(Fmdl(fmdl_path))[malla]['nrm'][:, :3].astype(np.float32); assert len(N) == w, (len(N), w)
    flip = (D[8, :, :3] * N).sum(1) < 0
    for row in (2, 5, 8): D[row, flip, :3] *= -1
    b[148: 148 + D.nbytes] = D.tobytes(); open(dds_path, 'wb').write(bytes(b)); return int(flip.sum()), w

if __name__ == '__main__':
    for p in sys.argv[1:]: print(os.path.basename(p), arreglar_archivo(p), chequear(p))
