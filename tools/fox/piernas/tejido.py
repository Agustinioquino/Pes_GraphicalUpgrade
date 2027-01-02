# (21/12, Agustin: "rehacer el color, tomando lo nuevo en cuenta" / "tener en cuenta la anatomia por dentro") mapa de TEJIDO bajo la piel
# de la pierna nueva, desde el modelo interno (anatomia.py): para cada punto de la piel (alto y, angulo desde el frente + afuera) cuanto
# hueso, tendon o vientre de musculo tiene justo debajo. Sirve para el tinte del color (hueso y tendon bajo la piel = mas palido y
# amarillento; vientre de musculo = mas calido), y despues para venas / grosor del SSS.
#   cwd = carpeta de los npz (pierna_B_l_v10.npz). mapa() -> ys (m), ang (rad), dict(hueso, tendon, musculo) cada uno (ny, NPH) 0..1
import numpy as np, os, sys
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
# (21/12 10:29, Agustin: "segui" -> rehacer grupos musculares / tendones / masas sobre la pierna nueva; 05:41: "esas partes de adentro
# te sirven para entender donde van venas, grupos musculares, rebotes de inercia, tendones, ligamentos") TABLA DE MUSCULOS: para cada
# estructura del modelo interno, donde es la que queda justo bajo la piel (la mas cercana, a menos de ~1 cm) por el perfil de su
# vientre (grosor a esa altura / grosor maximo). Es la misma forma que dio el relieve a la malla: el bulto de la tension, el rebote
# y el color horneado caen en el mismo lugar. python3 tejido.py tabla -> anatomia_mapas.npz (lo lee pesos_musculo.py).
def tabla(var='B', side='l'):
    f = 'pierna_%s_%s_v10.npz' % (var, side)
    D = np.load(f if os.path.exists(f) else 'pierna_%s_%s.npz' % (var, side)); dg = {}
    AN.rehacer(D, side, var, dg)
    ys, ang, fin, S, c = dg['ys'], dg['ang'], dg['fin'], dg['S'], dg['c']
    u = np.stack([np.sin(ang), np.cos(ang)], 1)
    nom = [n for n in AN.E if AN.E[n][0] in 'hmt']
    Dn = {n: np.full(fin.shape, 99.0) for n in nom}; G = {n: np.zeros(len(ys)) for n in nom}
    for j, y in enumerate(ys):
        t = AN.T(y); P = fin[j][:, None] * u
        for n in nom:
            p = AN.params(n, t, AN.VAR[var]['mus'])
            if p is None or p[2] < 0.4 or p[3] < 0.4: continue
            cx, cz, a, b = p; q = c[j] + S[j] * np.array([cx, cz]); a2, b2 = S[j][0] * a, S[j][1] * b
            rr = np.sqrt(((P[:, 0] - q[0]) / a2) ** 2 + ((P[:, 1] - q[1]) / b2) ** 2)
            Dn[n][j] = (rr - 1.0) * min(a2, b2); G[n][j] = min(a2, b2)
    near = np.stack([Dn[n] for n in nom]).argmin(0)
    mmc = np.median(fin) * 2 * np.pi / len(ang)
    sm = lambda x, mm: nd.gaussian_filter(x, (mm / 1000.0 / AN.DY, mm / mmc), mode=('nearest', 'wrap'))
    M = {}
    for i, n in enumerate(nom):
        if AN.E[n][0] == 'h': continue
        w = (near == i) * np.exp(-np.maximum(Dn[n] - 4.0, 0) / 5.0)
        if w.sum() < 1: continue
        g = nd.gaussian_filter1d(G[n], 0.010 / AN.DY, mode='nearest'); g = g / max(g.max(), 1e-6)
        m = sm(w, 6.0) * (np.clip(g, 0, 1) ** (0.8 if AN.E[n][0] == 'm' else 0.3))[:, None]
        M[n] = (m / max(m.max(), 1e-6)).astype(np.float32)
    return ys, ang, M
def muestrear(M, ys, ang, y, th):
    """M (ny, NPH) -> valor por texel (y m, th rad lateral-positivo)"""
    fj = np.interp(y, ys, np.arange(len(ys))); n = len(ang); fk = ((th - ang[0]) / (2 * np.pi) * n) % n
    return nd.map_coordinates(M, [fj, fk], order=1, mode='grid-wrap').astype(np.float32)
if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'tabla':
    ys, ang, M = tabla()
    np.savez_compressed('anatomia_mapas.npz', ys=ys.astype(np.float32), ang=ang.astype(np.float32), nombres=np.array(list(M)), M=np.stack([M[n] for n in M]))
    for n in M:
        wy = M[n].sum(1); z = (M[n] * np.exp(1j * ang)[None]).sum(); on = ys[wy > 0.25 * wy.max()]
        print('%-14s pico y %.3f  (%.3f-%.3f)  angulo %+5.0f' % (n, ys[wy.argmax()], on.min(), on.max(), np.degrees(np.angle(z))))
    sys.exit()
if __name__ == '__main__':
    from PIL import Image
    ys, ang, W = mapa()
    im = np.stack([W['hueso'], W['musculo'], W['tendon']], -1)[::-1]     # rojo hueso, verde musculo, azul tendon; arriba = rodilla
    Image.fromarray((np.clip(im, 0, 1) * 255).astype(np.uint8)).resize((720, 660), Image.BILINEAR).save('tejido_mapa.png')
    print('tejido_mapa.png: columnas = angulo -180..180 (0 = frente al centro, + afuera a la derecha); max', {k: round(float(v.max()), 2) for k, v in W.items()})
