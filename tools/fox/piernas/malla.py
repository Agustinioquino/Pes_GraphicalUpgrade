# arma la malla de anillos (quads -> 2 triangulos), costura atras-adentro
import numpy as np, sys
from retopo import build, NS, TH0
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def leg_mesh(side, rings, top_blend=(9.0, 9.1), amp=1.0, atl=0.0):
    lat = 1 if side == 'l' else -1
    seam = np.deg2rad(225 if side == 'l' else 135)       # atras-adentro
    # costura: rotar los angulos para que el indice 0 caiga en la costura
    th = (TH0 + seam) % (2 * np.pi)
    P = []; last_rl = None
    # opcion atletica: realza el relieve del escaneo (detalle = radio - radio suavizado) y suma gemelo / cuadriceps
    from scipy.ndimage import gaussian_filter
    RS = np.array([R['rs'] for R in rings]); ys = np.array([R['y'] for R in rings])
    sm = gaussian_filter(RS, (2.5, 2.0), mode=('nearest', 'wrap'))
    kw = np.exp(-((ys - 0.555) / 0.045) ** 2)[:, None]               # la rodilla no se exagera: relieve del escaneo al 70 %
    ka = amp * (1 - kw) + 0.7 * kw
    RS = sm + ka * (RS - sm)
    g = lambda y0, sy, t0, st: np.exp(-((ys[:, None] - y0) / sy) ** 2 - (((TH0[None] - np.deg2rad(t0) + np.pi) % (2 * np.pi) - np.pi) / np.deg2rad(st)) ** 2)
    tl = 90 if lat > 0 else 270                                   # afuera
    RS = RS + atl * (0.0045 * g(0.43, 0.05, 180 + 25 * (1 if lat < 0 else -1), 40) + 0.0030 * g(0.44, 0.045, 180 - 25 * (1 if lat < 0 else -1), 35)
                     + 0.0030 * g(0.66, 0.05, 0, 35) + 0.0025 * g(0.60, 0.03, (tl + 180) % 360 + (35 if lat > 0 else -35), 30)
                     + 0.0020 * max(atl - 1.0, 0) * g(0.66, 0.05, 180, 45))
    # rodilla esculpida (referencias: rotula, hueco sobre la rotula, tendon rotuliano con almohadillas a los costados)
    RS = RS + (0.0045 * g(0.557, 0.020, 0, 34) - 0.0018 * g(0.604, 0.014, 0, 38) + 0.0012 * g(0.512, 0.018, 0, 12)
               - 0.0010 * g(0.515, 0.016, 42, 14) - 0.0010 * g(0.515, 0.016, -42, 14))
    for i, R in enumerate(rings): R['rs2'] = RS[i]
    # pasada 1: radio por anillo (escaneo -> juego arriba) y tope del short
    RR = []; RPm = []
    for R in rings:
        okl = R['rl'] is not None and R['y'] <= 0.79       # arriba de 0.79 el corte de Konami ya no da la vuelta (adentro corta en 0.80)
        rl = R['rl'] if okl else last_rl
        if okl: last_rl = R['rl']
        r = np.interp(th, TH0, R['rs2'], period=2 * np.pi)
        if rl is not None:
            w = ss(*top_blend, R['y']); r = (1 - w) * r + w * np.interp(th, TH0, rl, period=2 * np.pi)
        ok = np.isfinite(R['rp'])
        rp = np.interp(th, TH0[ok], R['rp'][ok], period=2 * np.pi) - 0.004 if ok.sum() > 8 else np.full(NS, np.inf)
        RR.append(r); RPm.append(rp)
    RR = np.array(RR); RPm = np.array(RPm); SP_ = []
    # el short empieza en 0.70: abajo del dobladillo se usa el tope del primer anillo con short (sin escalon)
    has = np.isfinite(RPm).all(1)
    if has.any():
        i0 = np.argmax(has)
        for i in range(i0): RPm[i] = RPm[i0] + 0.002 * (i0 - i)
    # pasada 2: lo que hay que meter se reparte suave (max + gauss) para que no queden escalones
    from scipy.ndimage import maximum_filter
    dl = np.maximum(RR - RPm, 0)
    dl = gaussian_filter(maximum_filter(dl, size=(7, 5), mode=('nearest', 'wrap')), (2.0, 1.5), mode=('nearest', 'wrap'))
    # arriba de la entrepierna: suavizado entre anillos (el escaneo con slip y la pelvis deja dientes)
    yv = np.array([R['y'] for R in rings]); wt = ss(0.72, 0.79, yv)[:, None]
    RR = RR * (1 - wt) + gaussian_filter(RR, (4.0, 1.5), mode=('nearest', 'wrap')) * wt
    RR = np.minimum(RR - dl, RPm)
    RR = gaussian_filter(RR, (0.0, 0.0))
    for i, R in enumerate(rings):
        r = RR[i]
        d = np.cos(th)[:, None] * R['f'] + np.sin(th)[:, None] * R['s']
        p = R['c'] + r[:, None] * d
        # borde de arriba: afuera hasta la cadera (0.95), adelante / atras 0.90, adentro hasta la entrepierna (0.845)
        # anillos en abanico arriba de 0.80: por afuera llegan a 0.95 y por adentro se juntan hasta la entrepierna (0.845)
        sl = np.sin(th) * lat
        fr = np.where(sl >= 0, 1.0, 1.0 - 0.7 * np.abs(sl) ** 1.5)
        up = p[:, 1] > 0.80
        p[up, 1] = 0.80 + (p[up, 1] - 0.80) * fr[up]
        P.append(np.vstack([p, p[:1]]))                   # vertice repetido en la costura (UV)
        ts = th + np.deg2rad(R['phi'])                     # angulo en el escaneo
        q = R['cs'] + np.interp(ts, TH0, R['rs0'], period=2 * np.pi)[:, None] * (np.cos(ts)[:, None] * R['fs'] + np.sin(ts)[:, None] * R['ss'])
        SP_.append(np.vstack([q, q[:1]]))
    P = np.array(P)                                       # (nr, NS+1, 3)
    nr = len(P); W = NS + 1
    idx = lambda i, j: i * W + j
    Fq = []
    for i in range(nr - 1):
        for j in range(NS):
            a, b, c, d = idx(i, j), idx(i, j + 1), idx(i + 1, j + 1), idx(i + 1, j)
            Fq += [(a, c, b), (a, d, c)] if lat > 0 else [(a, b, c), (a, c, d)]
    leg_mesh.scan = np.array(SP_).reshape(-1, 3); leg_mesh.rr = RR.copy()
    return P.reshape(-1, 3), np.array(Fq), (nr, W), th
if __name__ == '__main__':
    for side in 'lr':
        R = build(side)
        for op, (amp, atl) in {'A': (1.0, 0.0), 'B': (1.5, 1.0), 'C': (1.85, 1.6)}.items():
            V, F, shp, th = leg_mesh(side, R, amp=amp, atl=atl)
            np.savez('pierna_%s_%s.npz' % (op, side), V=V, F=F, shp=shp, th=th, y=np.array([r['y'] for r in R]), S=leg_mesh.scan, RR=leg_mesh.rr, RC=np.array([r['c'] for r in R]), RF=np.array([r['f'] for r in R]), RSd=np.array([r['s'] for r in R]))
        print(side, V.shape, F.shape)
