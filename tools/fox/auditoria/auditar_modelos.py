# (02/01/2027 vcc50i, Agustin: "deberias revisar problemas en otros modelos que tenemos instalados ahora" / "deberias revisar a fondo")
# AUDITORIA DE MODELOS fmdl: busca errores de armado que no se ven a simple vista pero cambian la luz, el relieve o el movimiento.
# Sirve para cualquier modelo nuevo antes de instalarlo (no mira el juego: mide los archivos).
# Por cada malla y por lado (izquierda x > 0 / derecha):
#   CARAS     orden de los triangulos contra el normal de los vertices (Fox: la cara mira al reves del producto cruz; debe dar 0 %)
#   TANGENTE  la tangente debe seguir la direccion en que crece la U de la textura (si no, el relieve del normal map se ilumina al reves)
#   MANO      w * (N x T) contra la direccion en que crece la V: mismo signo que en los modelos de Konami (negativo)
#   NORMALES  largo 1, sin ceros ni NaN; tangente no paralela al normal
#   PESOS     suman 255, ningun vertice sin hueso, ningun indice de hueso fuera de la paleta de la malla
#   UV        triangulos sin area en la textura (el relieve queda estirado)
#   ESPEJO    cantidad de triangulos de un lado y del otro
# Con una carpeta de referencia (el mismo modelo de Konami) dice ademas que cambio: vertices, indices, huesos de la paleta.
# Uso: python3 -I auditar_modelos.py <carpeta con fmdl> [<carpeta de referencia>] [todo]      ("todo" = lista tambien las mallas sin problemas)
import sys, os, struct, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [AQUI, os.path.dirname(AQUI)]
from fmdl import Fmdl, meshes

def crudo(f):
    """por malla: indices de hueso SIN traducir (lugar en la paleta) y pesos en bytes"""
    d = f.d; out = []
    cnt, off = f.b0[3]; mfa_cnt, mfa_off = f.b0[9]; mf_cnt, mf_off = f.b0[10]; vf_cnt, vf_off = f.b0[11]; bo_cnt, bo_off = f.b0[14]
    buf_base, _ = f.b1[2]; bufs = [struct.unpack_from('<IIII', d, bo_off + 16 * i) for i in range(bo_cnt)]
    for m in range(cnt):
        e = d[off + 0x30 * m: off + 0x30 * (m + 1)]; matinst, bgroup, index, nvert = struct.unpack_from('<HHHH', e, 4)
        nmf, nvf, _, _, fmf, fvf = struct.unpack_from('<BBBBHH', d, mfa_off + 8 * index)
        vfs = [struct.unpack_from('<BBH', d, vf_off + 4 * (fvf + i)) for i in range(nvf)]; vi = 0; ix = w = None
        for k in range(nmf):
            bidx, nf, stride, typ, moff = struct.unpack_from('<BBBBI', d, mf_off + 8 * (fmf + k)); base = buf_base + bufs[bidx][2] + moff
            a = np.frombuffer(d, np.uint8, count=stride * nvert, offset=base).reshape(nvert, stride)
            for usage, fmt, voff in vfs[vi: vi + nf]:
                if usage == 7 and fmt == 9: ix = a[:, voff:voff + 4].astype(np.int32)
                if usage == 1 and fmt == 8: w = a[:, voff:voff + 4].astype(np.int32)
            vi += nf
        out.append((ix, w, bgroup))
    return out

def malla(f, k, M, cr):
    """devuelve (datos, lista de problemas)"""
    mal = []; P = M['pos']; nv = M['nvert']
    if P is None: return {}, ['sin posiciones']
    P = P.astype(np.float64); F0 = M['faces'] if M['faces'] is not None else np.zeros((0, 3), np.int32)
    F0 = F0.reshape(-1, 3); ni = 3 * len(F0)
    if not np.isfinite(P).all(): mal.append('posiciones con NaN')
    if len(F0) and F0.max() >= nv: mal.append('indice de vertice fuera de la malla')
    dg = (F0[:, 0] == F0[:, 1]) | (F0[:, 1] == F0[:, 2]) | (F0[:, 0] == F0[:, 2]); F = F0[~dg]
    info = dict(nv=nv, ni=ni, deg=int(dg.sum()), box=(P.min(0), P.max(0)))
    usados = np.zeros(nv, bool); usados[F.ravel()] = True
    if (~usados).sum() > 0.02 * nv: mal.append('%d vertices sin usar' % int((~usados).sum()))
    N = M['nrm']; T = M['tan']; UV = M['uv']
    if N is not None:
        N = N[:, :3].astype(np.float64); ln = np.linalg.norm(N, axis=1)
        if ((ln < 0.9) | (ln > 1.1) | ~np.isfinite(ln))[usados].any(): mal.append('NORMALES: %d con largo distinto de 1' % int(((ln < 0.9) | (ln > 1.1) | ~np.isfinite(ln))[usados].sum()))
    if T is not None and N is not None:
        T4 = T.astype(np.float64); lt = np.linalg.norm(T4[:, :3], axis=1)
        if ((lt < 0.9) | (lt > 1.1) | ~np.isfinite(lt))[usados].any(): mal.append('TANGENTE: %d con largo distinto de 1' % int(((lt < 0.9) | (lt > 1.1) | ~np.isfinite(lt))[usados].sum()))
        par = np.abs((T4[:, :3] * N).sum(1)) > 0.5
        if par[usados].sum() > 0.01 * nv: mal.append('TANGENTE: %d casi paralelas al normal' % int(par[usados].sum()))
        if (np.abs(np.abs(T4[:, 3]) - 1) > 0.1)[usados].any(): mal.append('TANGENTE: w distinto de +1 / -1 en %d vertices' % int((np.abs(np.abs(T4[:, 3]) - 1) > 0.1)[usados].sum()))
    if len(F) and N is not None:
        e1 = P[F[:, 1]] - P[F[:, 0]]; e2 = P[F[:, 2]] - P[F[:, 0]]; fn = np.cross(e1, e2); ar = np.linalg.norm(fn, axis=1) > 1e-13
        Nf = N[F].mean(1); nf = (fn * Nf).sum(1) > 0; fi = P[F].mean(1)[:, 0] > 0
        lados = [(l, m) for l, m in (('izq', fi), ('der', ~fi)) if (m & ar).sum() >= 20]
        info['tri'] = {l: int(m.sum()) for l, m in lados}
        for l, m in lados:
            a = 100 * nf[m & ar].mean()
            if 3 < a < 97: mal.append('CARAS %s: %.0f %% de los triangulos con el orden al reves que el resto' % (l, min(a, 100 - a)))
            elif a >= 97: mal.append('CARAS %s: orden de triangulos al reves que en Fox (la cara quedaria invisible o dada vuelta)' % l)
        if len(lados) == 2:
            a, b = lados[0][1].sum(), lados[1][1].sum()
            if abs(a - b) > 0.05 * max(a, b): info['asim'] = (int(a), int(b))
        if T is not None and UV is not None:
            UVd = UV.astype(np.float64); u1 = UVd[F[:, 1]] - UVd[F[:, 0]]; u2 = UVd[F[:, 2]] - UVd[F[:, 0]]; det = u1[:, 0] * u2[:, 1] - u2[:, 0] * u1[:, 1]
            ok = ar & (np.abs(det) > 1e-14)
            sinuv = ar & ~ok
            if sinuv.sum() > 0.01 * ar.sum(): mal.append('UV: %.0f %% de los triangulos sin area en la textura' % (100 * sinuv.sum() / ar.sum()))
            dd = np.where(ok, det, 1)[:, None]; dPdu = (e1 * u2[:, 1:2] - e2 * u1[:, 1:2]) / dd; dPdv = (e2 * u1[:, 0:1] - e1 * u2[:, 0:1]) / dd
            Tf = T4[F][:, :, :3].mean(1); wf = T4[F][:, :, 3].mean(1)
            tu = (Tf * dPdu).sum(1) > 0; bv = (np.cross(Nf, Tf) * wf[:, None] * dPdv).sum(1) > 0
            for l, m in lados:
                mm = m & ok
                if mm.sum() < 20: continue
                b = 100 * tu[mm].mean(); c = 100 * bv[mm].mean(); info.setdefault('marco', {})[l] = (b, c)
                if b < 97: mal.append('TANGENTE %s: al reves en %.0f %% de los triangulos (relieve iluminado al reves de costado)' % (l, 100 - b))
                if c > 3: mal.append('MANO %s: bitangente al reves en %.0f %% de los triangulos (relieve iluminado al reves de arriba a abajo)' % (l, c))
    ix, w, grp = cr
    if ix is not None and w is not None:
        pal = f.groups[grp] if grp < len(f.groups) else []
        s = w.sum(1)
        if (np.abs(s - 255) > 1)[usados].any(): mal.append('PESOS: no suman 1 en %d vertices' % int((np.abs(s - 255) > 1)[usados].sum()))
        fuera = ((ix >= len(pal)) & (w > 0)).any(1)
        if fuera[usados].any(): mal.append('PESOS: %d vertices apuntan a un hueso que no esta en la paleta (%d huesos)' % (int(fuera[usados].sum()), len(pal)))
        info['paleta'] = [f.bones[b]['name'] for b in pal]
        usad = np.unique(ix[w > 0]); info['huesos_usados'] = [info['paleta'][i] for i in usad if i < len(pal)]
    return info, mal

def modelo(path):
    f = Fmdl(path); MS = meshes(f); CR = crudo(f)
    return [malla(f, k, M, CR[k]) for k, M in enumerate(MS)]

def main(d, ref=None, todo=False):
    n = nm = 0; resumen = []
    for fn in sorted(os.listdir(d)):
        if not fn.endswith('.fmdl'): continue
        try: R = modelo(os.path.join(d, fn))
        except Exception as e: print('%s: NO SE PUDO LEER (%s)' % (fn, str(e)[:90])); continue
        Rr = None
        if ref and os.path.exists(os.path.join(ref, fn)):
            try: Rr = modelo(os.path.join(ref, fn))
            except Exception: Rr = None
        lin = []
        for k, (info, mal) in enumerate(R):
            n += 1; cmp_ = ''
            if Rr is not None:
                if k >= len(Rr): cmp_ = 'malla NUEVA (no esta en la referencia)'
                else:
                    ir = Rr[k][0]; c = []
                    if ir.get('nv') != info.get('nv'): c.append('vertices %s -> %s' % (ir.get('nv'), info.get('nv')))
                    if ir.get('ni') != info.get('ni'): c.append('indices %s -> %s' % (ir.get('ni'), info.get('ni')))
                    if ir.get('paleta') != info.get('paleta'): c.append('paleta de huesos %d -> %d' % (len(ir.get('paleta') or []), len(info.get('paleta') or [])))
                    if not c and 'box' in ir and 'box' in info and max(np.abs(ir['box'][0] - info['box'][0]).max(), np.abs(ir['box'][1] - info['box'][1]).max()) > 1e-4: c.append('forma')
                    cmp_ = ('CAMBIADO: ' + ', '.join(c)) if c else 'igual a la referencia'
                    viejos = set(Rr[k][1]); mal = [(m + ('   [ya estaba en la referencia]' if m in viejos else '   [NUEVO respecto de la referencia]')) for m in mal]
            if mal or todo:
                lin.append('   malla %d: %d vertices, %d indices%s%s' % (k, info.get('nv', 0), info.get('ni', 0), (' | ' + cmp_) if cmp_ else '',
                           (' | triangulos izq / der %d / %d' % info['asim']) if 'asim' in info else ''))
                lin += ['      ' + m for m in mal]
            if mal: nm += 1
        if Rr is not None and len(Rr) != len(R): lin.append('   CANTIDAD DE MALLAS: %d en la referencia, %d aca' % (len(Rr), len(R)))
        if lin: print(fn); print('\n'.join(lin))
    print('\n%d mallas revisadas, %d con algo para mirar' % (n, nm))

if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if x != 'todo']
    main(a[0], a[1] if len(a) > 1 else None, 'todo' in sys.argv)
