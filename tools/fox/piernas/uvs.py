# UV nueva: cada pierna una isla propia (sin espejo), trapecios en escalera: izq arriba pegada a u=0, der abajo pegada a u=1 (lo angosto de una al lado de lo ancho de la otra)
import numpy as np
Y_HID = 0.72          # arriba de aca queda bajo el short: densidad 1/4
def ring_arc(P):      # P (nr, W, 3) -> arco acumulado por anillo y largo por eje
    seg = np.linalg.norm(np.diff(P, axis=1), axis=2)
    a = np.concatenate([np.zeros((P.shape[0], 1)), np.cumsum(seg, 1)], 1)
    c = P[:, :-1].mean(1); ds = np.linalg.norm(np.diff(c, axis=0), axis=1)
    yc = c[:, 1]; w = np.where(yc[1:] > Y_HID, 0.25, 1.0)
    s = np.concatenate([[0], np.cumsum(ds * w)])
    # bajo el short: el ancho no crece (se achica en la vuelta, no se ve)
    Cv = a[yc <= Y_HID, -1].max() if (yc <= Y_HID).any() else a[:, -1].max()
    k = np.minimum(1.0, Cv / a[:, -1]); k = np.where(yc > Y_HID, k, 1.0)
    return a * k[:, None], s
def layout(PL, PR, margin=0.012, gap=0.02):
    aL, sL = ring_arc(PL); aR, sR = ring_arc(PR)
    CL, CR = aL[:, -1], aR[:, -1]
    best = None
    for sc in np.arange(2.2, 0.8, -0.01):
        vL = margin + sL * sc; Vt = margin + sR[-1] * sc
        vR = 1 - margin - (sR[-1] - sR) * sc          # misma orientacion, corrida abajo y pegada a u=1 (escalera)
        if vL[-1] > 1 - margin or vR[0] < margin: continue
        # ancho por fila: izq en vL, der en vR
        vv = np.linspace(0, 1, 400)
        wl = np.interp(vv, vL, CL * sc, left=0, right=0); wr = np.interp(vv, vR, CR * sc, left=0, right=0)
        if (wl + wr).max() <= 1 - 2 * margin - gap: best = sc; break
    sc = best
    uvL = np.stack([margin + aL * sc, np.repeat((margin + sL * sc)[:, None], aL.shape[1], 1)], -1)
    uvR = np.stack([1 - margin - (CR[:, None] - aR) * sc, np.repeat((1 - margin - (sR[-1] - sR) * sc)[:, None], aR.shape[1], 1)], -1)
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
