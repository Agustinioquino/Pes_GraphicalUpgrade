# arma la malla de anillos (quads -> 2 triangulos), costura atras-adentro
import numpy as np, sys
from retopo import build, NS, TH0
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def leg_mesh(side, rings, top_blend=(9.0, 9.1), amp=1.0, atl=0.0, post=None):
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
    # (19/12, Agustin: "este lado de la rodilla no me termina de gustar, muy marcado" = costado de afuera-atras de la rodilla y borde
    # del gemelo externo) ahi el relieve del escaneo se deja a menos de la mitad
    _sg = 1 if lat > 0 else -1
    _d = (TH0[None] - np.deg2rad(90 if lat > 0 else 270) + np.pi) % (2 * np.pi) - np.pi      # medido: surcos de -5 a -7 mm a 45 grados del frente, lado de afuera
    ka = ka * (1 - 0.62 * ss(0.42, 0.48, ys)[:, None] * (1 - ss(0.66, 0.72, ys))[:, None] * np.exp(-(_d / np.deg2rad(68)) ** 4))
    det = ka * (RS - sm)
    # frente de la rodilla: el escaneo trae surcos de -5 a -7 mm a los costados de la rotula (rotula "recortada", muy marcada de
    # perfil): lo que pasa de -1.8 mm queda a un cuarto
    wk = ss(0.45, 0.50, ys)[:, None] * (1 - ss(0.64, 0.70, ys))[:, None]
    det = np.where(det < -0.0018, det * (1 - wk) + wk * (-0.0018 + (det + 0.0018) * 0.25), det)
    # y todo el frente de la rodilla (rotula y costados) usa solo un tercio del relieve del escaneo: la forma la pone la rotula esculpida
    _f = (TH0[None] + np.pi) % (2 * np.pi) - np.pi
    det = det * (1 - 0.65 * ss(0.46, 0.50, ys)[:, None] * (1 - ss(0.66, 0.72, ys))[:, None] * np.exp(-(_f / np.deg2rad(105)) ** 6))
    RS = sm + det
    g = lambda y0, sy, t0, st: np.exp(-((ys[:, None] - y0) / sy) ** 2 - (((TH0[None] - np.deg2rad(t0) + np.pi) % (2 * np.pi) - np.pi) / np.deg2rad(st)) ** 2)
    tl = 90 if lat > 0 else 270                                   # afuera
    RS = RS + atl * (0.0045 * g(0.43, 0.05, 180 + 25 * (1 if lat < 0 else -1), 40) + 0.0030 * g(0.44, 0.045, 180 - 25 * (1 if lat < 0 else -1), 35)
                     + 0.0030 * g(0.66, 0.05, 0, 35) + 0.0025 * g(0.60, 0.03, (tl + 180) % 360 + (35 if lat > 0 else -35), 30)
                     + 0.0020 * max(atl - 1.0, 0) * g(0.66, 0.05, 180, 45))
    # rodilla esculpida (referencias: rotula, hueco sobre la rotula, tendon rotuliano con almohadillas a los costados)
    RS = RS + (0.0034 * g(0.557, 0.022, 0, 36) - 0.0012 * g(0.604, 0.016, 0, 38) + 0.0012 * g(0.512, 0.018, 0, 12)
               - 0.0010 * g(0.515, 0.016, 42, 14) - 0.0010 * g(0.515, 0.016, -42, 14))
    # (19/12, Agustin: "siento que falla un poco la anatomia desde esa vista" = de atras: pantorrilla como tubo, corva sin forma)
    # ANATOMIA DE ATRAS esculpida sobre los anillos (mm radiales con post = 1). md = angulo hacia adentro desde atras, lt = hacia afuera.
    #  - gemelo: dos cabezas con borde de abajo marcado (la de adentro mas grande y mas baja: 0.355; la de afuera termina en 0.385),
    #    surco entre las dos; abajo el soleo asoma a los costados y la pierna se afina hacia el tendon de Aquiles (cresta atras)
    #  - corva: tendones de los isquios a los costados (biceps femoral afuera, semitendinoso adentro), hueco entre los dos por
    #    arriba del pliegue y almohadilla suave en el pliegue (rodilla extendida)
    #  - isquios: dos vientres con surco al medio
    post = (0.35 + 0.65 * min(atl, 1.0) + 0.35 * max(atl - 1.0, 0) / 0.6) if post is None else post
    sg = 1 if lat > 0 else -1
    dth = lambda t0: (TH0[None] - np.deg2rad(t0) + np.pi) % (2 * np.pi) - np.pi
    md = lambda o: 180 + sg * o; lt = lambda o: 180 - sg * o
    Y = ys[:, None]
    ebk = 2.2 - 0.6 * min(atl, 1.6)      # reposo (B): borde de abajo ancho y suave; tension (C): mas corto y marcado
    def vientre(t0, st, yb, eb, yp, yt, pw=2.0):
        eb = eb * ebk   # borde de abajo en yb (ancho eb), maximo en yp, se apaga hacia yt
        q = (dth(t0) / np.deg2rad(st)) ** 2
        ybq = yb + 0.035 * np.minimum(q, 1.5)            # borde de abajo redondeado: sube hacia los costados de la cabeza
        fy = ss(ybq, ybq + eb, Y) * (1 - ss(yp, yt, Y))
        return fy * np.exp(-np.abs(dth(t0) / np.deg2rad(st)) ** pw)
    def tira(t0, st, y0, y1, e=0.02):               # cresta / surco a lo largo de la pierna entre y0 e y1
        return ss(y0, y0 + e, Y) * (1 - ss(y1 - e, y1, Y)) * np.exp(-(dth(t0) / np.deg2rad(st)) ** 2)
    RS = RS + post * 0.001 * (
          5.2 * vientre(md(40), 32, 0.325, 0.024, 0.405, 0.515, 2.0)       # gemelo interno
        + 3.6 * vientre(lt(34), 28, 0.346, 0.024, 0.425, 0.515, 2.0)       # gemelo externo
        + 2.6 * vientre(md(80), 22, 0.345, 0.03, 0.410, 0.510) + 1.4 * vientre(lt(76), 22, 0.362, 0.03, 0.435, 0.515)   # silueta de atras: panza del gemelo a los lados
        - 1.6 * tira(md(4), 7, 0.360, 0.495)                              # surco entre las cabezas
        + 1.6 * tira(lt(78), 16, 0.220, 0.370, 0.04)                      # soleo por afuera
        + 1.2 * tira(md(82), 16, 0.210, 0.345, 0.04)                      # soleo por adentro
        - 2.0 * tira(md(42), 20, 0.150, 0.320, 0.04) - 2.0 * tira(lt(42), 20, 0.150, 0.340, 0.04)   # se afina a los lados del Aquiles
        + 1.6 * tira(180, 9, 0.100, 0.310, 0.05)                          # tendon de Aquiles
        + 1.2 * tira(lt(40), 11, 0.548, 0.665, 0.03)                       # tendon del biceps femoral
        + 2.0 * tira(md(36), 10, 0.545, 0.675, 0.03)                      # semitendinoso
        - 1.2 * tira(180, 15, 0.572, 0.660, 0.03)                         # hueco entre los tendones
        + 1.0 * g(0.538, 0.018, 180, 20)                                  # almohadilla del pliegue
        + 2.6 * vientre(md(27), 24, 0.655, 0.04, 0.72, 0.84) + 2.6 * vientre(lt(30), 24, 0.640, 0.04, 0.71, 0.84)   # isquios
        - 1.1 * tira(180, 6, 0.650, 0.800, 0.04))                         # surco entre los isquios
    # (19/12) pierna entera bajo la media: el final (tobillo, siempre bajo media y botin) entra hasta 10 mm (medido: la media normal / alta de Konami es 5-7 mm mas fina que el escaneo ahi) para que la media, que ahi
    # sigue al pie, no deje asomar la piel al doblar el tobillo
    RS = RS - 0.010 * (1 - ss(0.135, 0.21, ys))[:, None]
    i17 = int(np.argmin(np.abs(ys - 0.20)))                 # el escaneo se abre hacia el pie: abajo de 0.18 no pasa del anillo de 0.18
    for i in range(i17): RS[i] = np.minimum(RS[i], RS[i17] - 0.010 * (1 - ss(0.135, 0.21, ys[i])))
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
    # (19/12, Agustin: "hundimiento raro" en el borde de arriba) al meter la pierna dentro del short quedaban canaletas verticales
    # arriba de 0.82: ahi se suaviza alrededor del anillo y se baja 1.5 mm parejo (sigue dentro del short)
    wt2 = ss(0.80, 0.86, yv)[:, None]
    RRs = gaussian_filter(RR, (2.5, 4.0), mode=('nearest', 'wrap')) - 0.0015
    RR = np.minimum(RR * (1 - wt2) + RRs * wt2, RPm)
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
    RB = {side: build(side) for side in 'lr'}
    # (19/12) rodillas: cada pierna del escaneo trae la suya (una con remolino de surcos, otra con la rotula hecha un bulto). Entre
    # 0.47 y 0.66 cada rodilla es el promedio de la propia y el espejo de la otra: salen parejas y sin los defectos de cada una.
    mir = (NS - np.arange(NS)) % NS
    rs0 = {s_: np.array([r['rs'] for r in RB[s_]]) for s_ in 'lr'}
    yk = np.array([r['y'] for r in RB['l']]); wk_ = 0.5 * ss(0.44, 0.49, yk) * (1 - ss(0.64, 0.70, yk))
    for s_, o_ in (('l', 'r'), ('r', 'l')):
        for i, r in enumerate(RB[s_]): r['rs'] = (1 - wk_[i]) * rs0[s_][i] + wk_[i] * (rs0[o_][i][mir] - rs0[o_][i].mean() + rs0[s_][i].mean())
    for side in 'lr':
        R = RB[side]
        for op, (amp, atl) in {'A': (1.0, 0.0), 'B': (1.5, 1.0), 'C': (1.85, 1.6)}.items():
            V, F, shp, th = leg_mesh(side, R, amp=amp, atl=atl)
            np.savez('pierna_%s_%s.npz' % (op, side), V=V, F=F, shp=shp, th=th, y=np.array([r['y'] for r in R]), S=leg_mesh.scan, RR=leg_mesh.rr, RC=np.array([r['c'] for r in R]), RF=np.array([r['f'] for r in R]), RSd=np.array([r['s'] for r in R]))
        print(side, V.shape, F.shape)
