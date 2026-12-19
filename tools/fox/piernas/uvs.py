# UV nueva: cada pierna una isla propia (sin espejo), trapecios en escalera: izq arriba pegada a u=0, der abajo pegada a u=1 (lo angosto de una al lado de lo ancho de la otra)
import numpy as np
# (19/12, Agustin: "revisa los uvs", "veo algunos escalones") ANTES: por arriba de y 0.72 (2 cm sobre el borde del short) la UV iba a 1/4
# de densidad "porque queda bajo el short". En el juego el short se levanta al correr / patear y esa piel se ve: textura estirada 4
# veces a lo largo (medido: 0.28 uv/m contra 1.05 en el resto). AHORA toda la pierna a la misma densidad. Para que entren las dos:
# la izquierda girada 180 grados (muslo arriba, pegada a u = 0), la derecha derecha (muslo abajo, pegada a u = 1) y corrida hacia
# abajo: lado a lado solo quedan las dos pantorrillas (lo angosto). Girar no es espejar: el signo de la tangente no cambia.
def ring_arc(P):      # P (nr, W, 3) -> arco acumulado por anillo y largo por eje
    seg = np.linalg.norm(np.diff(P, axis=1), axis=2)
    a = np.concatenate([np.zeros((P.shape[0], 1)), np.cumsum(seg, 1)], 1)
    c = P[:, :-1].mean(1); ds = np.linalg.norm(np.diff(c, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(ds)])
    return a, s
def layout(PL, PR, margin=0.012, gap=0.02):
    aL, sL = ring_arc(PL); aR, sR = ring_arc(PR)
    CL, CR = aL[:, -1], aR[:, -1]
    best = None; vv = np.linspace(0, 3, 1200)
    for d in np.arange(0.0, sL[-1] + 0.001, 0.005):          # corrimiento de la derecha hacia abajo (m)
        tot = max(sL[-1], d + sR[-1])
        sc = (1 - 2 * margin) / tot                            # tope por el alto
        # ancho por fila en metros (v en metros desde arriba): izq girada (s = SL - v), der (s = v - d)
        wl = np.interp(sL[-1] - vv, sL, CL, left=0, right=0); wr = np.interp(vv - d, sR, CR, left=0, right=0)
        both = (wl > 0) & (wr > 0)
        wmax = max((wl + wr)[both].max() if both.any() else 0, wl.max(), wr.max())
        sc = min(sc, (1 - 2 * margin - gap) / wmax)
        if best is None or sc > best[0] + 1e-6: best = (sc, d)
    sc, d = best
    uvL = np.stack([margin + (CL[:, None] - aL) * sc, np.repeat((margin + (sL[-1] - sL) * sc)[:, None], aL.shape[1], 1)], -1)
    uvR = np.stack([1 - margin - (CR[:, None] - aR) * sc, np.repeat((margin + (d + sR) * sc)[:, None], aR.shape[1], 1)], -1)
    return uvL, uvR, sc
if __name__ == '__main__':
    import sys
    op = sys.argv[1] if len(sys.argv) > 1 else 'B'
    L = np.load('pierna_%s_l.npz' % op); R = np.load('pierna_%s_r.npz' % op)
    PL = L['V'].reshape(*L['shp'], 3); PR = R['V'].reshape(*R['shp'], 3)
    uvL, uvR, sc = layout(PL, PR)
    print('escala %.3f uv/m -> %.1f px/mm a 4096' % (sc, sc * 4.096))
    from PIL import Image, ImageDraw
    I = Image.new('RGB', (1024, 1024)); D = ImageDraw.Draw(I)
    for uv, col in ((uvL, (80, 200, 255)), (uvR, (255, 160, 80))):
        for i in range(uv.shape[0]):
            D.line([tuple(p) for p in uv[i] * 1024], fill=col)
        for j in range(uv.shape[1]):
            D.line([tuple(p) for p in uv[:, j] * 1024], fill=col)
    I.save('uv_%s.png' % op)
