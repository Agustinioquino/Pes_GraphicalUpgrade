# (06/12 r6b39o) Modelo unico CON camiseta (livecpk\TorsoBody\...\cuerpo\#Win\cuerpo_u_N.fmdl): los triangulos del torso que
# quedan debajo de la remera se vuelven degenerados (a, a, a): no se dibujan ni con los shaders del mod ni en la vista original
# (F9), porque es el modelo el que no los trae. Pedido de Agustin: "que el torso en el pecho no se renderice al tener la remera",
# "la union del cuello tampoco se dibuja", "no todo, la parte de abajo si, y los hombros", "en la vista original tambien deberia
# ocultarse esas partes" + costados y axilas marcados en la imagen, "usa sider".
# Se mantiene la cantidad de indices y de vertices de cada malla (la DLL reconoce el torso por la cantidad de indices) y no se
# toca la malla del brazo (arm_mat) ni nada fuera del buffer de indices. La version SIN camiseta (content\sin-camiseta\cuerpo,
# la sirve SinCamiseta.lua) queda entera.
# Se oculta: pecho, espalda, costados y axilas entre la cintura (W m) y el cuello, y la union con el cuello de la cara toda la
# vuelta (hasta U cm bajo el anillo + lo que el torso sube sobre el anillo). Queda: la parte de abajo (debajo de W, el abdomen) y
# el hombro entero (10 cm desde la costura con el brazo, arriba y abajo).
# Uso: python3 ocultar_bajo_camiseta.py entrada.fmdl salida.fmdl [imagen.png]
import sys, struct, numpy as np
sys.path[:0] = [__file__.rsplit('/', 3)[0]]
from fmdl import Fmdl, meshes

W, U = float(__import__("os").environ.get("OC_W", "1.165")), 0.04
RA = float(__import__("os").environ.get("OC_RA", "0.075"))   # radio del brazo (hombro y biceps)
# (23:49 / 23:55) Agustin: "el corte del abdomen deberia estar mas arriba", despues "a partir de la linea" (~1.19 m): W = 1.165
cA = np.array([0.2631, 1.3704, 0.0195]); nA = np.array([0.7611, -0.6432, -0.0839])
cN = np.array([0.0, 1.5223, 0.0552]); nN = np.array([0.0, 0.8564, 0.5163]); e2 = np.array([0.0, 0.5163, -0.8564])
up = np.array([0.0, 1.0, 0.0]); upA = up - up.dot(nA) * nA; upA /= np.linalg.norm(upA)   # arriba, perpendicular al brazo


def SS(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def armpart(p, a0, a1, r0=0.11, r1=0.13):
    qa = p - cA; sA = qa @ nA; rad = qa - sA[:, None] * nA; rA = np.linalg.norm(rad, axis=1)
    return SS(a0, a1, sA) * (1 - SS(r0, r1, rA)), rad


def hide(P):
    p = np.c_[np.abs(P[:, 0]), P[:, 1], P[:, 2]]
    seam, _ = armpart(p, -0.004, 0.004)                      # 1 = brazo pasado la costura
    band, rad = armpart(p, -0.10, -0.06, RA - 0.01, RA + 0.01)   # 1 = hombro y biceps: hasta 10 cm de la costura y a menos
    # de RA del eje del brazo (23:55 Agustin: "parte laterales no, bicep y brazo entero si": el costado bajo la axila queda afuera)
    top = SS(-0.01, 0.02, rad @ upA)                         # mitad de arriba del hombro (la axila no)
    qn = p - cN; sN = qn @ nN; wn = qn - sN[:, None] * nN
    lw = np.maximum(np.linalg.norm(wn, axis=1), 1e-5); ct = (wn @ e2) / lw
    hN = 0.00037 - 0.00183 * ct - 0.01279 * (2 * ct * ct - 1)
    uni = SS(-U - 0.01, -U, sN - hN) * (1 - SS(0.12, 0.15, lw))
    body = (1 - band) * SS(W, W + 0.05, p[:, 1])           # (23:49) "lo pintado deberia estar": el hombro entero, con su parte de abajo
    return (1 - seam) * (1 - SS(0.30, 0.33, p[:, 0])) * np.maximum(body, uni)


def main(src, dst, png=None):
    f = Fmdl(src); d = bytearray(f.d); M = meshes(f)
    cnt, off = f.b0[3]; bo_cnt, bo_off = f.b0[14]; buf_base, _ = f.b1[2]
    bufs = [struct.unpack_from("<IIII", f.d, bo_off + 16 * i) for i in range(bo_cnt)]
    ib = [b for b in bufs if b[0] == 1][0]
    names = [s for s in f.strings]
    tot = 0; vis = []
    for k, m in enumerate(M):
        mat = struct.unpack_from("<H", f.d, f.b0[4][1] + 16 * m['mat'])[0]
        if names[mat] != 'torso_mat': continue
        e = f.d[off + 0x30 * k: off + 0x30 * (k + 1)]
        ff, fc = struct.unpack_from("<II", e, 0x10)
        F = m['faces']; h = hide(m['pos'].astype(np.float64))
        out = h[F].mean(axis=1) > 0.5
        G = F.copy(); G[out] = F[out][:, :1]
        o = buf_base + ib[2] + 2 * ff
        d[o: o + 2 * fc] = G.astype('<u2').tobytes()
        tot += out.sum(); vis.append((m['pos'], F, out))
        print('malla %d: %d triangulos, ocultos %d (%.1f %%)' % (k, len(F), out.sum(), 100 * out.mean()))
    assert len(d) == len(f.d)
    open(dst, 'wb').write(bytes(d))
    print('total ocultos', tot)
    if png:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        P = np.concatenate([v[0] for v in vis]).astype(float); base = np.cumsum([0] + [len(v[0]) for v in vis])
        F = np.concatenate([v[1] + base[i] for i, v in enumerate(vis)]); O = np.concatenate([v[2] for v in vis])
        fig, ax = plt.subplots(1, 3, figsize=(16, 8), facecolor='#222')
        for a, view, tit in [(ax[0], 'f', 'Frente'), (ax[1], 'b', 'Espalda'), (ax[2], 's', 'Costado')]:
            if view == 's': x, z = P[:, 2], P[:, 0]
            else: s = 1 if view == 'f' else -1; x, z = P[:, 0] * s, P[:, 2] * s
            zs = z[F].mean(1); o = np.argsort(zs); tri = F[o]
            col = np.where(O[o], 1.0, 0.0)
            a.tripcolor(x, P[:, 1], tri, facecolors=col, cmap=matplotlib.colors.ListedColormap(['#d9b49a', '#c0392b']), edgecolors='none', vmin=0, vmax=1)
            a.set_aspect('equal'); a.set_title(tit + ': rojo = no se dibuja con camiseta', color='w'); a.axis('off')
        plt.tight_layout(); plt.savefig(png, dpi=100, facecolor='#222')


if __name__ == '__main__':
    main(*sys.argv[1:4])
