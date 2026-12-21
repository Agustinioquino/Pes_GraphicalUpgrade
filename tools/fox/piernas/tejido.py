# (21/12, Agustin: "rehacer el color, tomando lo nuevo en cuenta" / "tener en cuenta la anatomia por dentro") mapa de TEJIDO bajo la piel
# de la pierna nueva, desde el modelo interno (anatomia.py): para cada punto de la piel (alto y, angulo desde el frente + afuera) cuanto
# hueso, tendon o vientre de musculo tiene justo debajo. Sirve para el tinte del color (hueso y tendon bajo la piel = mas palido y
# amarillento; vientre de musculo = mas calido), y despues para venas / grosor del SSS.
#   cwd = carpeta de los npz (pierna_B_l_v10.npz). mapa() -> ys (m), ang (rad), dict(hueso, tendon, musculo) cada uno (ny, NPH) 0..1
import numpy as np, os
from scipy import ndimage as nd
import anatomia as AN
def mapa(var='B', side='l'):
    f = 'pierna_%s_%s_v10.npz' % (var, side)
    D = np.load(f if os.path.exists(f) else 'pierna_%s_%s.npz' % (var, side)); dg = {}
    AN.rehacer(D, side, var, dg)
    ys, ang, fin, S, c = dg['ys'], dg['ang'], dg['fin'], dg['S'], dg['c']
    u = np.stack([np.sin(ang), np.cos(ang)], 1)
    dmin = {k: np.full(fin.shape, 99.0) for k in 'hmt'}; esp = np.zeros(fin.shape)
    for j, y in enumerate(ys):
        t = AN.T(y); P = fin[j][:, None] * u                       # piel (mm, centro del anillo)
        for n in AN.E:
            tipo = AN.E[n][0]
            if tipo not in dmin: continue
            p = AN.params(n, t, AN.VAR[var]['mus'])
            if p is None or p[2] < 0.4 or p[3] < 0.4: continue
            cx, cz, a, b = p; q = c[j] + S[j] * np.array([cx, cz]); a2, b2 = S[j][0] * a, S[j][1] * b
            rr = np.sqrt(((P[:, 0] - q[0]) / a2) ** 2 + ((P[:, 1] - q[1]) / b2) ** 2)
            d = (rr - 1.0) * min(a2, b2)                                # mm de la piel al borde de la estructura (aprox.)
            if tipo == 'm': esp[j] = np.where(d < dmin['m'][j], 2 * min(a2, b2), esp[j])
            dmin[tipo][j] = np.minimum(dmin[tipo][j], d)
    sm = lambda x: nd.gaussian_filter(x, (0.006 / AN.DY, 4.0), mode=('nearest', 'wrap'))
    wh = sm(np.exp(-np.maximum(dmin['h'] - 3.0, 0) / 3.0))           # hueso a menos de ~3-8 mm de la piel
    wt = sm(np.exp(-np.maximum(dmin['t'] - 2.5, 0) / 2.5)) * (1 - 0.7 * wh)
    wm = sm(np.clip(esp / 30.0, 0, 1) * np.exp(-np.maximum(dmin['m'] - 5.0, 0) / 4.0)) * (1 - wh) * (1 - wt)
    fade = AN.ss(0.125, 0.165, ys) * (1 - AN.ss(0.56, 0.60, ys))
    return ys, ang, dict(hueso=wh * fade[:, None], tendon=wt * fade[:, None], musculo=wm * fade[:, None])
def forma(var='B', side='l'):
    """(21/12 09:25, Agustin: "me gusta que el color tenga ciertos detalles horneados ... en la rodilla y en los musculos" / "no que
    sea lisa") relieve del modelo interno de la pierna nueva (mm), SIN el suavizado de la rodilla que lleva la malla, partido en dos
    bandas para hornear el sombreado de la forma en el color: 'fino' (2.5-7 mm: surcos entre tendones, borde de la rotula, almohadillas,
    tabiques entre musculos) y 'ancho' (7-25 mm: vientres y huecos). Positivo = sobresale. -> ys, ang, dict(fino, ancho) en (ny, NPH)"""
    f = 'pierna_%s_%s_v10.npz' % (var, side)
    D = np.load(f if os.path.exists(f) else 'pierna_%s_%s.npz' % (var, side)); dg = {}
    AN.rehacer(D, side, var, dg)
    ys, ang, Em, fin = dg['ys'], dg['ang'], dg['Em'], dg['fin']
    Dm = np.clip(Em - AN.lp(Em), -9.0, 9.0)
    mmc = np.median(fin) * 2 * np.pi / len(ang)                        # mm por columna (radio medio de la pierna)
    g = lambda x, mm: nd.gaussian_filter(x, (mm / 1000.0 / AN.DY, mm / mmc), mode=('nearest', 'wrap'))
    g7 = g(Dm, 7.0); fade = (AN.ss(0.125, 0.165, ys) * (1 - AN.ss(0.70, 0.75, ys)))[:, None]
    return ys, ang, dict(fino=(g(Dm, 2.5) - g7) * fade, ancho=(g7 - g(Dm, 25.0)) * fade)   # 2.5 mm abajo: la rejilla del modelo es de 2 mm
def muestrear(M, ys, ang, y, th):
    """M (ny, NPH) -> valor por texel (y m, th rad lateral-positivo)"""
    fj = np.interp(y, ys, np.arange(len(ys))); n = len(ang); fk = ((th - ang[0]) / (2 * np.pi) * n) % n
    return nd.map_coordinates(M, [fj, fk], order=1, mode='grid-wrap').astype(np.float32)
if __name__ == '__main__':
    from PIL import Image
    ys, ang, W = mapa()
    im = np.stack([W['hueso'], W['musculo'], W['tendon']], -1)[::-1]     # rojo hueso, verde musculo, azul tendon; arriba = rodilla
    Image.fromarray((np.clip(im, 0, 1) * 255).astype(np.uint8)).resize((720, 660), Image.BILINEAR).save('tejido_mapa.png')
    print('tejido_mapa.png: columnas = angulo -180..180 (0 = frente al centro, + afuera a la derecha); max', {k: round(float(v.max()), 2) for k, v in W.items()})
