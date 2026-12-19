"""Unas de verdad en la mano nueva (06/12, Agustin: "agregarle a las manos unas reales sin una gran cantidad de poligonos").
Referencias: topologia de unas para personajes de juego (placa como pieza aparte metida bajo los pliegues, borde libre con espesor),
anatomia (placa ~60 % de la falange distal, cuticula en arco, pliegues laterales, lunula, borde libre corto).
Cada una = placa de 7 x 6 + fila del borde libre, canto (0.45 mm) y cara de abajo: 77 vertices / 96 triangulos, pesada 100 % a la
falange distal. La placa se apoya donde Konami pinta la una (s, angulo en el marco del dedo) y su UV es el de la piel de abajo:
con las arm de cada cara la placa toma la una pintada. La piel alrededor se esculpe (pliegue proximal y laterales +0.25 mm, lecho -0.15).
uso: unas.py entrada.fmdl salida.fmdl"""
import sys, types
import numpy as np
sys.path.insert(0, '/home/user/w/tools'); sys.path.insert(0, '/home/user/repo/tools/fox'); sys.path.insert(0, '/home/user/w/sg/tools/fox/torso')
sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, '/home/user/w/tex/scripts')
sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
from subdividir_publico import read_mesh, get_attr, decode, encode, rebuild, SIZE
from fmdl import Fmdl, meshes
from torso_mesh import rotate_min
from handframe import bone_w, FING
from coords import hand_ctx
from ajustar_hombro import welded, vnorm
from scipy.spatial import cKDTree

MM = 1e-3
# por dedo: semiancho de la placa (mm), comienzo de la cuticula (fraccion de la falange distal), centro angular (grados, mano izq)
NAIL = dict(thumb=(7.3, 0.36, 33.0), index=(5.8, 0.40, 0.0), middle=(6.0, 0.40, 0.0), ring=(5.6, 0.41, 0.0), pinky=(4.7, 0.42, 0.0))
NU, NV = 9, 5

def ss(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)

def ray_tri(O, D, A, B, C):
    """O, D (k, 3); A, B, C (m, 3) -> t (k,), tri (k,), u, v (barycentricas de B y C); t = inf si no hay"""
    e1 = B - A; e2 = C - A
    p = np.cross(D[:, None, :], e2[None]); det = (e1[None] * p).sum(-1)
    inv = 1.0 / np.where(np.abs(det) < 1e-14, 1e-14, det)
    s = O[:, None, :] - A[None]; u = (s * p).sum(-1) * inv
    q = np.cross(s, e1[None]); v = (D[:, None, :] * q).sum(-1) * inv; t = (e2[None] * q).sum(-1) * inv
    ok = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (t > 0)
    t = np.where(ok, t, np.inf); j = np.argmin(t, 1); r = np.arange(len(O))
    return t[r, j], j, u[r, j], v[r, j]

def main(src, dst):
    F = Fmdl(src); M = read_mesh(F, 0); att = {vf['usage']: vf for vf in M['vfs']}
    P = decode(att[0], get_attr(M, att[0])); Nf = decode(att[2], get_attr(M, att[2])); Tf = decode(att[14], get_attr(M, att[14]))
    UV = decode(att[8], get_attr(M, att[8])); T = np.asarray(M['faces']).reshape(-1, 3)
    T = T[~((T[:, 0] == T[:, 1]) & (T[:, 1] == T[:, 2]))]
    m = meshes(F)[0]; W = bone_w(F, m); nm = {b['name']: i for i, b in enumerate(F.bones)}
    sfx = '_l' if 'skh_index_dip_l' in nm else '_r'; left = sfx == '_l'
    H = hand_ctx(src)
    # convencion de las caras: la normal geometrica (orden de los vertices) contra la normal guardada
    fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    wsign = np.sign((fn * Nf[T[:, 0], :3]).sum(1).mean())
    print('orden de caras: normal geometrica %s la guardada' % ('igual a' if wsign > 0 else 'opuesta a'))
    inv, Pw, Tw = welded(P, T)
    D = np.zeros_like(P)
    nails = []
    for f in FING:
        Q = H['segs'][f]; a = Q[-2]; b = Q[-1]; d = b - a; Ld = np.linalg.norm(d); d /= Ld
        pd = H['palm'] - (H['palm'] @ d) * d; pd /= np.linalg.norm(pd); dor = -pd; side = np.cross(d, dor)
        w_mm, f0, thc = NAIL[f]; thc = np.radians(thc if left else -thc)
        dorN = np.cos(thc) * dor + np.sin(thc) * side; sideN = np.cross(d, dorN)
        dist_b = 'skh_%s_%s%s' % (f, 'pip' if f == 'thumb' else 'dip', sfx); jb = nm[dist_b]
        # triangulos de la falange distal (para los rayos)
        near = np.linalg.norm(P - (a + b) / 2, axis=1) < Ld * 1.2
        tri = T[near[T].all(1)]
        s0 = f0 * Ld; s1 = Ld - 1.0 * MM; sfree = Ld + 0.5 * MM
        def cast(sv, th):
            O = a + np.outer(sv, d); Dd = np.outer(np.cos(th), dorN) + np.outer(np.sin(th), sideN)
            t, j, u, v = ray_tri(O, Dd, P[tri[:, 0]], P[tri[:, 1]], P[tri[:, 2]])
            return O, Dd, t, tri[j], u, v
        # radio del dedo a lo largo de la una (centro) para pasar mm -> angulo
        sv = np.linspace(s0, s1, 8); _, _, rc, _, _, _ = cast(sv, np.zeros(8))
        assert np.isfinite(rc).all(), (f, rc)
        nails.append(dict(f=f, a=a, d=d, Ld=Ld, dorN=dorN, sideN=sideN, w=w_mm * MM, s0=s0, s1=s1, sfree=sfree, jb=jb, cast=cast,
                          rfun=lambda s, sv=sv, rc=rc: np.interp(s, sv, rc)))
        # esculpido de la piel alrededor: distancia con signo al contorno en el plano (s, arco)
        sel = np.nonzero(near & (W[:, jb] > 0.2))[0]
        R = P[sel] - a; s = R @ d; Rr = R - np.outer(s, d)
        th = np.arctan2(Rr @ sideN, Rr @ dorN); r = np.linalg.norm(Rr, axis=1); arc = th * r
        wl = w_mm * MM * (0.9 + 0.1 * ss((s - s0) / (0.4 * (s1 - s0))))
        sp_ = s0 + 2.2 * MM * np.clip(arc / wl, -1, 1) ** 2           # cuticula en arco (los costados mas adelante)
        dl = np.abs(arc) - wl; dp = sp_ - s                              # > 0 afuera por el costado / por detras
        out = np.maximum(dl, dp); inside = (out < 0) & (s < sfree)
        frontal = np.abs(th) < np.radians(100)
        fold = np.exp(-0.5 * ((out - 0.7 * MM) / (0.65 * MM)) ** 2) * (out > 0) * (s < s1 + 0.5 * MM) * frontal
        fold *= np.where(dp > dl, 1.15, 0.5)                              # el pliegue proximal mas alto; los laterales bajos (contorno limpio)
        bed = ss(-out / (0.8 * MM)) * inside * frontal
        h = 0.0 * fold   # (06/12 b) la piel no se toca: el contorno visible es el borde de la placa
        D[sel] += h[:, None] * Nf[sel, :3] * 1.0
    # la misma deformacion en los vertices soldados (costuras de UV)
    Ps = P + D
    q = np.round(P, 6); _, wi = np.unique(q, axis=0, return_inverse=True); wi = wi.ravel()
    Dw = np.zeros((wi.max() + 1, 3)); cnt = np.zeros(wi.max() + 1)
    np.add.at(Dw, wi, D); np.add.at(cnt, wi, 1); Ps = P + (Dw / cnt[:, None])[wi]
    n0 = vnorm(Pw, Tw)[inv]; n1 = vnorm(welded(Ps, T)[1] if False else Pw + (Ps - P)[np.unique(inv, return_index=True)[1]], Tw)[inv]
    newN = rotate_min(n0, n1, Nf[:, :3]); newN /= np.linalg.norm(newN, axis=1, keepdims=True)
    newT = rotate_min(n0, n1, Tf[:, :3]); newT -= newN * (newT * newN).sum(1, keepdims=True); newT /= np.linalg.norm(newT, axis=1, keepdims=True)
    P2 = Ps
    # ---- placas
    sys.path.insert(0, '/home/user/w/hd/scripts'); from datos_mano import transfer
    Tok = T[(T[:, 0] != T[:, 1]) | (T[:, 1] != T[:, 2])]
    Nsk = newN
    def skin_n_at(Q):
        tri_, bar, _ = transfer(P2, Tok, Q, K=12); f_ = Tok[tri_]
        cp = (P2[f_] * bar[..., None]).sum(1); n_ = (Nsk[f_] * bar[..., None]).sum(1); n_ /= np.linalg.norm(n_, axis=1, keepdims=True)
        return cp, n_
    def skin_at(Q):
        tri_, bar, _ = transfer(P2, Tok, Q, K=12); f_ = Tok[tri_]
        uv = (UV[f_] * bar[..., None]).sum(1); tg = (newT[f_] * bar[..., None]).sum(1); tw = Tf[f_[:, 0], 3]
        return uv, tg, tw
    # islas de UV de la piel (la malla esta cortada en las costuras: componentes conexas por indice de vertice)
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    ee = np.concatenate([Tok[:, [0, 1]], Tok[:, [1, 2]], Tok[:, [2, 0]]])
    _, isl = connected_components(coo_matrix((np.ones(len(ee)), (ee[:, 0], ee[:, 1])), shape=(len(P2), len(P2))), directed=False)
    meta = []
    Pn, Nn, Tn, UVn, Fn, Bn = [], [], [], [], [], []
    base = len(P2)
    u_ = np.linspace(-1, 1, NU)
    for nl in nails:
        a, d, dorN, sideN, w = nl['a'], nl['d'], nl['dorN'], nl['sideN'], nl['w']
        s0, s1, sfree = nl['s0'], nl['s1'], nl['sfree']
        def cast2(sv, th):   # contra la piel ya esculpida
            O = a + np.outer(sv, d); Dd = np.outer(np.cos(th), dorN) + np.outer(np.sin(th), sideN)
            near = np.linalg.norm(P2 - (a + d * nl['Ld'] / 2), axis=1) < nl['Ld'] * 1.2
            tri = T[near[T].all(1)]
            t, j, uu, vv = ray_tri(O, Dd, P2[tri[:, 0]], P2[tri[:, 1]], P2[tri[:, 2]])
            return O, Dd, t, tri[j], uu, vv
        rows = []
        for k in range(NV):
            v = 1 - (1 - k / (NV - 1)) ** 1.4          # filas mas juntas hacia la punta (donde la piel se curva mas)
            sp_ = s0 + 2.2 * MM * u_ ** 2
            s = sp_ + v * (s1 - sp_)
            wl = w * (0.9 + 0.1 * ss(v / 0.4))
            th = u_ * wl / nl['rfun'](s)
            O, Dd, t, tr, bu, bv = cast2(s, th)
            assert np.isfinite(t).all(), (nl['f'], k, t)
            hgt = (0.06 + 0.24 * ss(v / 0.18) * (1 - np.abs(u_) ** 2.2)) * MM   # borde 0.06 mm sobre la piel, centro 0.30
            pos = O + Dd * (t + hgt)[:, None]
            b0 = 1 - bu - bv
            uv = UV[tr[:, 0]] * b0[:, None] + UV[tr[:, 1]] * bu[:, None] + UV[tr[:, 2]] * bv[:, None]
            tg = newT[tr[:, 0]] * b0[:, None] + newT[tr[:, 1]] * bu[:, None] + newT[tr[:, 2]] * bv[:, None]
            tw = Tf[tr[:, 0], 3]
            rows.append((pos, uv, tg, tw, isl[tr[:, 0]]))
        # vertices de la placa que cayeron en otra isla de UV (la costura de la punta pasa bajo el final de la una): UV ajustado
        # con un polinomio de grado 2 en (u, v) sobre los que si estan en la isla principal; tangente del vecino bueno de la columna
        vv_ = np.repeat((1 - (1 - np.arange(NV) / (NV - 1)) ** 1.4)[:, None], NU, 1); uu_ = np.tile(u_, (NV, 1))
        # Tambien los que estan en la misma isla pero donde el UV de la punta se estira mucho (esquinas del final de la placa: la
        # placa recta entre dos puntos lejanos en UV cruzaba texeles de afuera de la isla): ajuste robusto, fuera los de > 6 texeles
        IS = np.array([r_[4] for r_ in rows]); vals, cnt = np.unique(IS, return_counts=True); main_i = vals[cnt.argmax()]
        bad = IS != main_i
        A = np.stack([np.ones_like(uu_), uu_, vv_, uu_ ** 2, uu_ * vv_, vv_ ** 2, uu_ ** 2 * vv_, uu_ * vv_ ** 2], -1)
        UVp = np.array([r_[1] for r_ in rows])
        while True:   # se saca de a uno el peor mientras alguno de los que quedan se aleje > 6 texeles del ajuste
            cf, *_r = np.linalg.lstsq(A[~bad], UVp[~bad], rcond=None)
            res = np.linalg.norm(A @ cf - UVp, axis=-1) * 4096
            rr = np.where(bad, -1, res)
            if rr.max() <= 6.0 or (~bad).sum() <= 20: break
            bad[np.unravel_index(rr.argmax(), rr.shape)] = True
        if bad.any():
            TGp = np.array([r_[2] for r_ in rows]); TWp = np.array([r_[3] for r_ in rows])
            fit_err = res[~bad].max()
            UVp[bad] = A[bad] @ cf
            for kk, jj in zip(*np.nonzero(bad)):
                good_k = [k2 for k2 in range(NV) if not bad[k2, jj]]
                k2 = min(good_k, key=lambda q: abs(q - kk)) if good_k else kk
                TGp[kk, jj] = TGp[k2, jj]; TWp[kk, jj] = TWp[k2, jj]
            rows = [(rows[k][0], UVp[k], TGp[k], TWp[k], IS[k]) for k in range(NV)]
            print('%s: %d vertices de la placa con UV fuera de lugar (otra isla o punta estirada) -> ajustados (error del ajuste %.1f texeles a 4096)' % (nl['f'], bad.sum(), fit_err))
        rows = [r_[:4] for r_ in rows]
        # dos filas del borde libre: siguen la direccion de la placa (sin doblarse con la punta); UV y tangente = piel mas cercana
        p4, p5 = rows[-2][0], rows[-1][0]
        dirn = p5 - p4; dirn /= np.linalg.norm(dirn, axis=1, keepdims=True)
        sfr = sfree - 0.9 * MM * u_ ** 2
        ext = np.maximum(sfr - s1, 0.3 * MM)
        # UV del borde libre, canto y parte de abajo: la franja del final de la placa (v 0.96 .. 0.99), NO la piel mas cercana
        # (la punta del dedo es costura de UV: la piel mas cercana caia del otro lado y estiraba triangulos por el atlas)
        uv3, uv4 = rows[-2][1], rows[-1][1]; tg4, tw4 = rows[-1][2], rows[-1][3]
        def band(k): return uv4 + (uv3 - uv4) * k
        for fr, kb in ((0.5, 0.25), (1.0, 0.08)):
            pf = p5 + dirn * (ext * fr)[:, None] - dorN[None] * 0.10 * MM * fr
            rows.append((pf, band(kb), tg4, tw4))
        top = np.array([r_[0] for r_ in rows])            # (NV+1, NU, 3)
        uvs = np.array([r_[1] for r_ in rows]); tgs = np.array([r_[2] for r_ in rows]); tws = np.array([r_[3] for r_ in rows])
        nr = top.shape[0]
        # normales de la placa (hacia afuera: el lado de dorN)
        def grid_faces(nrow, ncol, off):
            fs = []
            for i in range(nrow - 1):
                for j in range(ncol - 1):
                    p00 = off + i * ncol + j; p01 = p00 + 1; p10 = p00 + ncol; p11 = p10 + 1
                    fs += [(p00, p10, p11), (p00, p11, p01)]
            return np.array(fs)
        def orient(fs, Pall, outward):
            g = np.cross(Pall[fs[:, 1]] - Pall[fs[:, 0]], Pall[fs[:, 2]] - Pall[fs[:, 0]])
            want = (g * outward).sum(1) * wsign > 0
            fs = fs.copy(); fs[~want] = fs[~want][:, [0, 2, 1]]; return fs
        def vn(Pl, fs, outward):
            g = np.cross(Pl[fs[:, 1]] - Pl[fs[:, 0]], Pl[fs[:, 2]] - Pl[fs[:, 0]])
            g *= np.sign((g * outward).sum(1))[:, None]
            n = np.zeros_like(Pl); [np.add.at(n, fs[:, c], g) for c in range(3)]
            return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        Ptop = top.reshape(-1, 3); ftop = grid_faces(nr, NU, 0)
        # (06/12 b) que ningun punto de la placa quede bajo la piel: se miden 28 puntos por triangulo y se levantan sus vertices
        bs = np.array([(a_, b_, 1 - a_ - b_) for a_ in np.linspace(0, 1, 7) for b_ in np.linspace(0, 1, 7) if a_ + b_ <= 1.0001])
        nskin_ = skin_n_at
        onf = ftop[(ftop < (NV * NU)).all(1)]          # solo la parte apoyada
        for it in range(8):
            Qs = (Ptop[onf][:, None, :, :] * bs[None, :, :, None]).sum(2).reshape(-1, 3)
            cp, nn_ = nskin_(Qs); sd_ = ((Qs - cp) * nn_).sum(1).reshape(len(onf), -1)
            lack = np.maximum(0, 0.08 * MM - sd_.min(1))
            if lack.max() < 1e-6: break
            up_ = np.zeros(len(Ptop)); [np.maximum.at(up_, onf[:, c], lack) for c in range(3)]
            vn_ = nskin_(Ptop)[1]
            Ptop = Ptop + vn_ * up_[:, None] * 1.05
        top = Ptop.reshape(top.shape)
        print('   %s: despegue %d pasadas, levantado max %.2f mm' % (nl['f'], it, 0 if it == 0 else up_.max() / MM))
        outw = (Ptop - (a + np.outer((Ptop - a) @ d, d)))   # radial
        outw /= np.linalg.norm(outw, axis=1, keepdims=True)
        Ntop = vn(Ptop, ftop, outw[ftop[:, 0]])
        # canto: fila del borde (con normal hacia adelante) y la misma fila 0.45 mm abajo
        e0 = top[-1]; tdir = dirn
        e1 = e0 - Ntop[-NU:] * 0.35 * MM
        Prim = np.concatenate([e0, e1]); frim = grid_faces(2, NU, 0)
        Nrim = np.concatenate([tdir + Ntop[-NU:], tdir - Ntop[-NU:]]); Nrim /= np.linalg.norm(Nrim, axis=1, keepdims=True)
        # cara de abajo: del canto hacia atras 1.6 mm y metida 0.35 mm en la piel
        u0 = e1; u1 = e1 - tdir * 1.4 * MM - Ntop[-NU:] * 0.30 * MM
        Pund = np.concatenate([u0, u1]); fund = grid_faces(2, NU, 0)
        Nund = np.concatenate([-Ntop[-NU:], -Ntop[-NU:]])
        Pall = np.concatenate([Ptop, Prim, Pund]); Nall = np.concatenate([Ntop, Nrim, Nund])
        o1 = len(Ptop); o2 = o1 + len(Prim)
        ff = np.concatenate([orient(ftop, Pall, Nall[ftop[:, 0]]), orient(frim + o1, Pall, Nall[frim[:, 0] + o1]), orient(fund + o2, Pall, Nall[fund[:, 0] + o2])])
        sr = (np.tile(band(0.08), (4, 1)), np.tile(tg4, (4, 1)), np.tile(tw4, 4))
        uv_all = np.concatenate([uvs.reshape(-1, 2), sr[0]]); tg_all = np.concatenate([tgs.reshape(-1, 3), sr[1]]); tw_all = np.concatenate([tws.reshape(-1), sr[2]])
        vpar = np.concatenate([np.repeat(np.r_[np.linspace(0, 1, NV), 1.5, 2.0], NU), np.full(len(Prim) + len(Pund), 2.0)])
        upar = np.concatenate([np.tile(u_, nr), np.tile(u_, 4)])
        tg_all = tg_all - Nall * (tg_all * Nall).sum(1, keepdims=True); tg_all /= np.maximum(np.linalg.norm(tg_all, axis=1, keepdims=True), 1e-12)
        off = base + sum(len(x) for x in Pn)
        meta.append(dict(f=nl['f'], start=off, n=len(Pall), u=upar, v=vpar, faces=ff.copy()))
        Pn.append(Pall); Nn.append(Nall); Tn.append(np.concatenate([tg_all, tw_all[:, None]], 1)); UVn.append(uv_all); Fn.append(ff + off); Bn.append(np.full(len(Pall), nl['jb']))
        print('%s: placa %.1f x %.1f mm, %d vertices, %d triangulos, borde 0.06 mm sobre la piel, centro 0.30' % (
            nl['f'], (s1 - s0) / MM, 2 * w / MM, len(Pall), len(ff)))
    Pn = np.concatenate(Pn); Nn = np.concatenate(Nn); Tn = np.concatenate(Tn); UVn = np.concatenate(UVn); Fn = np.concatenate(Fn); Bn = np.concatenate(Bn)
    # filas crudas: copia de un vertice de la punta con 100 % del hueso distal (pesos / indices locales)
    st = [dict(s_, raw=s_['raw'].copy()) for s_ in M['streams']]
    rawW = get_attr(M, att[1]); rawI = get_attr(M, att[7])
    newraw = [np.zeros((len(Pn), s_['raw'].shape[1]), np.uint8) for s_ in st]
    for jb in np.unique(Bn):
        tv = np.argmax(W[:, jb]); assert W[tv, jb] > 0.999, (F.bones[jb]['name'], W[tv, jb])
        k = Bn == jb
        for si in range(len(st)): newraw[si][k] = st[si]['raw'][tv]
    for si in range(len(st)): st[si]['raw'] = np.concatenate([st[si]['raw'], newraw[si]])
    allP = np.concatenate([P2, Pn]); allN = np.concatenate([np.concatenate([newN, Nf[:, 3:]], 1), np.concatenate([Nn, np.repeat(Nf[:1, 3:], len(Nn), 0)], 1)])
    allT = np.concatenate([np.concatenate([newT, Tf[:, 3:]], 1), Tn]); allUV = np.concatenate([UV, UVn])
    for u_k, arr in {0: allP, 2: allN, 14: allT, 8: allUV}.items():
        vf = att[u_k]; st[vf['s']]['raw'][:, vf['voff']:vf['voff'] + SIZE[vf['fmt']]] = encode(vf, arr)
    faces = np.concatenate([np.asarray(M['faces']).reshape(-1, 3), Fn])
    new = {0: (len(allP), faces, st)}
    # suciedad: sigue al vertice de piel mas cercano
    M1 = read_mesh(F, 1); a1 = {vf['usage']: vf for vf in M1['vfs']}
    P1 = decode(a1[0], get_attr(M1, a1[0])); dd, j1 = cKDTree(P).query(P1)
    N1 = decode(a1[2], get_attr(M1, a1[2])); T1 = decode(a1[14], get_attr(M1, a1[14]))
    nn = rotate_min(n0[j1], n1[j1], N1[:, :3]); nn /= np.linalg.norm(nn, axis=1, keepdims=True)
    tt = rotate_min(n0[j1], n1[j1], T1[:, :3]); tt -= nn * (tt * nn).sum(1, keepdims=True); tt /= np.linalg.norm(tt, axis=1, keepdims=True)
    st1 = [dict(s_, raw=s_['raw'].copy()) for s_ in M1['streams']]
    for u_k, arr in {0: P1 + (P2 - P)[j1], 2: np.concatenate([nn, N1[:, 3:]], 1), 14: np.concatenate([tt, T1[:, 3:]], 1)}.items():
        vf = a1[u_k]; st1[vf['s']]['raw'][:, vf['voff']:vf['voff'] + SIZE[vf['fmt']]] = encode(vf, arr)
    new[1] = (M1['nvert'], np.asarray(M1['faces']).reshape(-1, 3), st1)
    open(dst, 'wb').write(rebuild(F, new))
    import pickle; pickle.dump(meta, open(dst + '.unas.pkl', 'wb'))
    G = Fmdl(dst); print('->', dst, 'malla 0: %d vertices, %d indices; piel movida max %.2f mm' % (
        read_mesh(G, 0)['nvert'], len(np.asarray(read_mesh(G, 0)['faces']).reshape(-1, 3)) * 3, np.linalg.norm(P2 - P, axis=1).max() / MM))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
