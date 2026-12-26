# MEDIAS NUEVAS (corta / media / alta) hechas sobre la pierna nueva: la tela cubre la forma mas grande de las tres (A / B / C) + 1.6 mm,
# abajo (tobillo, dentro del botin) sigue la media de Konami; puno elastico arriba con borde doblado. UV, UV2 y color de vertice
# pasados de la media de Konami (los disenos de medias de cada equipo siguen saliendo igual); pesos de la pierna (no se separan al correr).
import sys, os, types, numpy as np
sys.modules['make_fpk_sin_short'] = types.SimpleNamespace(entries=None)
sys.path.insert(0, '/home/user/w'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox')
import subdividir_publico as SP
from fmdl import Fmdl
import fmdl as FM
from scipy.ndimage import gaussian_filter
from pliegues_medias import HEM as PL_HEM
from secc import radii
from geom import closest_on_tris, vnormals, tangents, weld_index
from pesos import transfer
import caras
from exportar import fill_streams
FPK = '/home/user/w/piernas/fpk/'
TOP = {'short': 0.300, 'middle': 0.480, 'long': 0.625}   # (21/12 07:48, Agustin eligio en la imagen de opciones: corta 1, normal 4, larga 7 = 19 / 37 / 52 cm sobre el tobillo; antes 0.350 / 0.512 / 0.588)
# (21/12 07:48, Agustin: "la 7 tenga cierta caida y aprete mas mientras la mas baja suelta mas el pie") calce por largo:
# (cuanto puentea la tela, holgura x, tobillo x, caida del puno atras en m)
CALCE = {'short': (0.85, 1.15, 1.045, 0.0), 'middle': (0.85, 1.0, 1.0, 0.0), 'long': (0.55, 1.4, 0.985, 0.009)}   # (holgura de la larga 0.72 -> 1.0: con 0.72 el gemelo asomaba al correr, medido en 55 clips; 08:30 Agustin "hacer la media un poco mas grande" -> 1.4)
#   # (19/12 noche) normal 2.6 cm mas abajo, larga 3.9 cm mas corta
# (21/12 07:48, Agustin: "una version de media corta con canillera, y una version normal con cortes a lo bellingham atras") VARIANTES:
# None = la media comun del largo; 'guard' (corta): canillera chica bajo la media; 'cortes' (normal): agujeros cortados atras, sobre el gemelo
VARIANTE = None
# (21/12 08:01, Agustin: "la canillera que sobresalga de la media") canillera comun bajo la media corta: de 0.160 a 0.344, asoma 4.4 cm
# por arriba del borde de la media (0.300). La placa visible es una malla aparte (PLACA, canillera_corta.npz).
GUARD_CORTA = ((0.252, 0.092), 0.85)
PLACA = {}
# cortes: (alto y m, angulo desde ATRAS en grados (+ afuera), medio alto mm, medio ancho mm)
# (21/12 08:00, foto de Agustin "los agujeros mas asi") tres cortes GRANDES y anchos, uno arriba del otro sobre el gemelo, con tiras finas de
# tela entre medio (8-10 mm); borde irregular (cortado a mano). Antes: 6 agujeros chicos y parejos (parecian lunares).
CORTES = [(0.378, 2, 22, 31), (0.327, -3, 20, 33), (0.281, 1, 14, 22)]
HOYO = {}                                    # por lado: mascara (anillos, 64) de vertices de cada corte (-1 = ninguno)
# (22/12 01:21, Agustin: "ademas incluye mas versiones de medias") VERSIONES CON OTRA FORMA. La media se arma igual que la de su largo (asi
# la UV del kit, la UV2 y el color de Konami salen iguales) y recien despues se corre cada anillo a otra altura y se le cambia el radio:
#   'baja'      (corta)   tobillera: el puno queda a 0.225, apenas arriba del botin
#   'enrollada' (corta)   el puno de arriba enrollado sobre si mismo (rollo de 14-16 mm, borde a ~0.266)
#   'caida'     (normal)  floja, bajada a mano: borde a ~0.355 y la tela que sobra amontonada en pliegues sobre el tobillo
# (22/12 08:06, Agustin: "puedes revisar las medias nuevas mejorarlas y agregar mas"). Mejoras: el puno de estas versiones quedaba parejo a 5 mm
# de la piel (parecia un tubo): ahora 3 a 3.5 mm y cierra arriba; la baja junta tela en el tobillo; el rollo es chato e irregular.
# Nuevas: 'tobillera' (corta, apenas asoma del botin), 'pantorrilla' (normal bajada a media pantorrilla, el alto de Grealish o Dybala con
# canillera chica), 'doblada' (normal con el puno dado vuelta hacia afuera, 5.5 cm) y 'cuatro' (cuatro agujeros parejos sobre el gemelo:
# segun SoccerBible 2024 lo comun son tres, a veces cuatro, a la misma distancia).
BAJADA = {'baja': 0.225, 'enrollada': 0.266, 'caida': 0.355, 'tobillera': 0.176, 'pantorrilla': 0.390, 'doblada': 0.418}
CORTES_4 = [(0.392, 1, 11, 20), (0.353, -2, 12, 21), (0.314, 2, 12, 20), (0.277, -1, 11, 18)]
# pliegues sueltos de cada version: (alto del mas bajo, cada cuanto m, alto del pliegue abajo mm, arriba mm, parte del relieve de la media comun)
FLOJA = {'caida': (0.158, (0.017, 0.024), 7.8, 3.8, 0.6), 'baja': (0.138, (0.013, 0.019), 4.2, 1.8, 0.8), 'tobillera': (0.126, (0.012, 0.017), 2.6, 1.4, 0.8), 'pantorrilla': (0.150, (0.030, 0.046), 3.4, 1.2, 1.0)}
REM = {}                                     # por lado: grilla ya corrida (anillos, 65, 3)
def bajar_media(var, ln, ys, R0, R, DYv, TF, frame_at, th, leg_r, sd):
    """R0 = radio de la tela sin pliegues ni puno, R = con todo; los dos en la altura original ys. Devuelve la grilla en las alturas nuevas."""
    from pliegues_medias import HEM, rng_for
    T = TOP[ln]; hem = T - HEM[ln]; T2 = BAJADA[var]; Y0 = {'tobillera': 0.118, 'baja': 0.132}.get(var, 0.150); rg = rng_for(ln, sd, 7)
    piel = lambda y: np.max([leg_r(op, y) for op in 'ABC'], 0)
    base = lambda y: np.maximum(np.array([np.interp(y, ys, R0[:, k]) for k in range(NS)]), piel(y) + 0.0016)
    H2 = {'enrollada': 0.0, 'tobillera': 0.022, 'pantorrilla': 0.050, 'doblada': 0.055}.get(var, HEM[ln])
    yn = np.where(ys <= Y0, ys, np.where(ys <= hem, Y0 + (ys - Y0) * (T2 - H2 - Y0) / (hem - Y0), T2 - H2 + (ys - hem) * (H2 / HEM[ln])))
    G = R - R0; Rn = np.zeros_like(R); DY = DYv.copy()
    if var in FLOJA:
        yb_, cada, a0_, a1_, kg_ = FLOJA[var]
        # la tela que sobra (~12 cm) se amontona: pliegues que no dan la vuelta entera, inclinados, mas gordos abajo (la tela se apila sobre
        # el tobillo) y mas atras y a los costados que sobre la tibia. Alto del pliegue 3 a 8 mm, uno cada 20-26 mm.
        cs = []; y = yb_
        while y < T2 - H2 - 0.012: cs.append(y); y += rg.uniform(*cada)
        F_ = np.zeros_like(R)
        for j, yc in enumerate(cs):
            for m in range(3):                                    # tres arcos por altura, de un cuarto a media vuelta, que se cruzan
                a0 = rg.uniform(-np.pi, np.pi) if m == 0 else a0 + 2.1 + rg.uniform(-0.6, 0.6); an = rg.uniform(0.7, 1.7)
                inc = rg.uniform(-0.020, 0.020); d_ = np.angle(np.exp(1j * (TF - a0)))
                yy = yn[:, None] - (yc + rg.uniform(-0.008, 0.008) + inc * np.sin(d_) + 0.0025 * np.sin(3 * d_ + rg.uniform(0, 6)))
                am = 1e-3 * (a0_ - (a0_ - a1_) * np.clip((yc - yb_) / max(T2 - H2 - 0.012 - yb_, 0.01), 0, 1))
                pr = np.where(yy > 0, np.exp(-(yy / 0.0085) ** 2), np.exp(-(yy / 0.0050) ** 2))                 # cae: redondo arriba, filo abajo
                F_ = np.maximum(F_, am * rg.uniform(0.40, 1.25) * pr * np.exp(-(np.abs(d_) / an) ** 4))
        fr = 0.72 + 0.28 * np.clip((np.abs(TF) - 0.3) / 1.0, 0, 1)                                               # sobre la tibia, tirante
        en_ = (ys < hem - 1e-9)[:, None]; G = np.where(en_, G * kg_ + 0.0008, G) + gaussian_filter(np.where(en_, F_ * fr, 0.0), (0.5, 0.7), mode=('nearest', 'wrap')) * en_
    if var not in ('enrollada', 'doblada'):
        # el puno abraza la pierna: la capa doblada pasa de 5 a 3-3.5 mm y se cierra hacia el borde de arriba; no queda a nivel
        up_ = np.clip((ys - hem) / HEM[ln], 0, 1)[:, None]; G = np.where(ys[:, None] >= hem - 1e-9, G * (0.55 - 0.18 * ss(0.4, 1.0, up_)), G)
        # con el puno mas fino, el canto de abajo colgaba lo mismo (3 mm) sobre un escalon de la mitad y la cara quedaba dada vuelta
        DY[(ys > hem - 0.0020) & (ys < hem + 0.0060)] = 0.0
        DY += {'caida': 0.0045, 'baja': 0.0028}.get(var, 0.0018) * (np.cos(TF + rg.uniform(-0.6, 0.6)) + 0.35 * np.cos(2 * TF + rg.uniform(0, 6))) * ss(Y0, T2 - H2, yn)[:, None]
    for i, y in enumerate(yn): Rn[i] = (R0[i] if ys[i] <= Y0 else base(y)) + G[i]
    if var == 'enrollada':
        # rollo: los anillos del puno dan la vuelta por afuera de un ovalo chato (de abajo-adentro, por afuera, hasta arriba-adentro). Un puno
        # enrollado de verdad no es un aro: aprieta contra la pierna (9 mm de grueso, 17 de alto) y tiene partes mas gordas que otras.
        k = np.where(ys >= hem - 1e-9)[0]; t = np.linspace(0, 1, len(k)); fi = np.deg2rad(-115 + 290 * t)
        dbl = 1 + 0.16 * np.cos(2 * TF[-1] + 1.0) + 0.10 * np.cos(3 * TF[-1] + rg.uniform(0, 6)) + 0.07 * np.cos(5 * TF[-1] + 2.0)
        rr = 0.0046 * dbl; rv = 0.0086 * (1 + 0.6 * (dbl - 1)); y0 = T2 - 0.0092; rp = piel(y0) + 0.0008      # el elastico del rollo aprieta la pierna
        bajo = np.where((ys < hem - 1e-9) & (ys > Y0))[0]; lim = y0 - 0.0078
        yn[bajo] = Y0 + (ys[bajo] - Y0) * (lim - Y0) / (ys[bajo[-1]] - Y0)
        for i in bajo: Rn[i] = base(yn[i]) + G[i] * (1 - ss(0.02, 0.0, hem - ys[i]))
        DY[bajo] *= 1 - ss(0.03, 0.0, hem - ys[bajo])[:, None]
        vuelta = 0.0042 * np.cos(TF[-1] + 0.5) + 0.0015 * np.cos(3 * TF[-1])                                     # el rollo no queda a nivel
        DY[bajo] += vuelta[None] * ss(0.05, 0.0, hem - ys[bajo])[:, None]
        for q, i in enumerate(k):
            yn[i] = y0; Rn[i] = rp + 0.0004 + rr * (1 + np.cos(fi[q])); DY[i] = rv * np.sin(fi[q]) + vuelta
        yn = np.array(yn)
    if var == 'doblada':
        # puno dado vuelta hacia afuera: por fuera se ve la capa que baja 5.5 cm, con su canto de abajo suelto y el doblez redondo arriba. Se
        # modela como escalon (la cara de adentro de la solapa no se ve): canto que cuelga, solapa, doblez.
        k = np.where(ys >= hem - 1e-9)[0]; n_ = len(k); yb = T2 - H2
        canto = 0.0018 * np.cos(TF[-1] + 2.2) + 0.0014 * np.cos(2 * TF[-1] + rg.uniform(0, 6)) + 0.0009 * np.cos(5 * TF[-1] + rg.uniform(0, 6)); suelta = 1 + 0.30 * np.cos(2 * TF[-1] + rg.uniform(0, 6)) + 0.18 * np.cos(3 * TF[-1] + rg.uniform(0, 6))
        cam = [(0.0010, 0.0), (0.0028, -0.0007), (0.0041, -0.0005), (0.0048, 0.0006), (0.0049, 0.0024)]; fin = [(0.0036, H2 - 0.0060), (0.0035, H2 - 0.0028), (0.0028, H2 - 0.0008), (0.0018, H2)]
        med = n_ - len(cam) - len(fin); cam += [(0.0049 - 0.0013 * (q + 1) / (med + 1), 0.0024 + (H2 - 0.0084) * (q + 1) / (med + 1)) for q in range(med)] + fin
        bajo = np.where((ys < hem - 1e-9) & (ys > Y0))[0]; DY[bajo] *= 1 - ss(0.03, 0.0, hem - ys[bajo])[:, None]
        for q, i in enumerate(k):
            dr_, dy_ = cam[q]; yn[i] = yb + dy_; f_ = 1 - ss(0.0, H2 * 0.7, dy_); Rn[i] = base(yn[i]) + dr_ + 0.0011 * (suelta - 1) * f_ * min(1.0, dr_ / 0.004); DY[i] = canto * f_ * (q > 0)
        G[k] = 0; yn = np.array(yn)
    if var not in ('enrollada', 'doblada'):      # ningun anillo del canto del puno queda por debajo del anterior (triangulos dados vuelta)
        for i in np.where((ys > hem - 0.0080) & (ys < hem + 0.0080))[0]: DY[i] = np.maximum(DY[i], yn[i - 1] + DY[i - 1] + 0.0004 - yn[i])
    P = []
    for i, y in enumerate(yn):
        r_ = Rn[i] if ys[i] <= 0.16 else np.maximum(Rn[i], piel(max(y, 0.12)) + 0.0014)
        c, f, s, _n = frame_at(y); d = np.cos(th)[:, None] * f + np.sin(th)[:, None] * s
        P.append(c + r_[:, None] * d + np.stack([np.zeros(NS), DY[i], np.zeros(NS)], 1))
    # borde de adentro (3 filas), igual que la media comun pero en la altura nueva
    yt = yn[-1]; c, f, s, _n = frame_at(yt); d = np.cos(th)[:, None] * f + np.sin(th)[:, None] * s; ro = Rn[-1]
    ri = np.maximum(piel(yt) + 0.0008, ro - (0.0060 if var != 'doblada' else 0.0030)) if var != 'enrollada' else piel(yt) + 0.0006
    wt_ = DY[-1]; up = lambda mm: np.stack([np.zeros(NS), wt_ + mm * 1e-3, np.zeros(NS)], 1)
    if var == 'enrollada': P.append(c + (ri + 0.5 * (ro - ri))[:, None] * d + up(-0.8)); P.append(c + ri[:, None] * d + up(-2.0))
    else: P.append(c + (ri + 0.60 * (ro - ri))[:, None] * d + up(1.9)); P.append(c + ri[:, None] * d + up(0.4))
    c2, f2, s2, _n2 = frame_at(yt - 0.010); d2 = np.cos(th)[:, None] * f2 + np.sin(th)[:, None] * s2
    r2 = np.maximum(piel(yt - 0.010) + 0.0006, np.minimum(ri, base(yt - 0.010) - 0.0008) if var != 'enrollada' else 0)
    P.append(c2 + r2[:, None] * d2 + np.stack([np.zeros(NS), wt_ if var != 'enrollada' else wt_ * 0, np.zeros(NS)], 1))
    P = np.array(P); return np.concatenate([P, P[:, :1]], 1)
def guard_de(ln):
    if VARIANTE in ('caida', 'pantorrilla'): return None              # bajada a mano: sin canillera grande debajo
    if ln == 'short': return GUARD_CORTA if VARIANTE == 'guard' else None
    return (GUARD_Y, GUARD_A)
def cortar(P, ys, TF, n_out):
    """abre los cortes en la grilla (anillos, 64, 3): los vertices de adentro de cada corte van a su borde (elipse) deslizando sobre la
    tela (interpolacion en la grilla), los de afuera se corren apenas; devuelve la mascara de vertices de cada corte"""
    P0 = P[:n_out].copy(); nr, ns = P0.shape[:2]; M = np.full((len(P), ns), -1, int)
    ctr = P0.mean(1, keepdims=True); Rm = np.linalg.norm((P0 - ctr)[:, :, [0, 2]], axis=2)
    sgk = np.sign(np.median(np.angle(np.exp(1j * (np.roll(TF[:nr], -1, 1) - TF[:nr])))))          # hacia donde crece el angulo con la columna
    I0, K0 = np.meshgrid(np.arange(nr, dtype=float), np.arange(ns, dtype=float), indexing='ij'); If = I0.copy(); Kf = K0.copy()
    for h, (yc, ac, ry, rx) in enumerate(CORTES_4 if VARIANTE == 'cuatro' else CORTES):
        a0 = np.pi - np.radians(ac) if ac >= 0 else -np.pi - np.radians(ac)
        dx = np.angle(np.exp(1j * (TF[:nr] - a0))) * Rm * 1000; dy = (ys[:nr, None] - yc) * 1000
        fi_ = np.arctan2(dy / ry, dx / rx); rgc = np.random.default_rng(77 + 13 * h + int(P0[0, 0, 0] > 0))
        rho = np.hypot(dx / rx, dy / ry) / (1 + sum(a_ * np.sin(k_ * fi_ + rgc.uniform(0, 6.28)) for k_, a_ in ((2, 0.07), (3, 0.06), (5, 0.04)))); ins = rho < 1.0
        f = np.where(ins, 1.0, np.where(rho < 1.6, 1.15 + (rho - 1.0) * 0.75, rho)) / np.maximum(rho, 1e-3)
        f = np.where(rho < 0.08, 1.0, f); mv = (rho < 1.6)
        ndx = dx * f; ndy = dy * f
        Kf = np.where(mv, Kf + sgk * (ndx - dx) / (Rm * 1000 * 2 * np.pi / ns), Kf)
        If = np.where(mv, np.interp(yc + ndy / 1000, ys[:nr], np.arange(nr)), If)
        M[:nr][ins] = h
    i0 = np.clip(np.floor(If).astype(int), 0, nr - 2); ti = (If - i0)[..., None]; k0 = np.floor(Kf).astype(int); tk = (Kf - k0)[..., None]
    g = lambda i, k: P0[i, k % ns]
    P[:n_out] = (g(i0, k0) * (1 - tk) + g(i0, k0 + 1) * tk) * (1 - ti) + (g(i0 + 1, k0) * (1 - tk) + g(i0 + 1, k0 + 1) * tk) * ti
    return P, M
NS = 64; TH0 = np.arange(NS) * 2 * np.pi / NS
THIGH_BONES = [b['name'] for b in Fmdl(FPK + 'thigh_short.fmdl').bones]
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def seam_angle(m, side):
    """angulo de la costura de la UV del kit de Konami (lado l: x > 0). (21/12) Antes: promedio de los angulos de los puntos con u en el 3 %
    de abajo y de arriba (quedaba ~15 grados antes de donde la u empieza: las primeras columnas leian u pegada al borde de la isla). Ahora:
    donde la u de la isla vale 0, con la vuelta entera (fase de exp(i (angulo - 2 pi u)), u orientada para crecer con el angulo)."""
    P = m['pos']; uv = m['uv']; sg = 1 if side == 'l' else -1
    sel = (P[:, 0] * sg > 0) & (P[:, 1] > 0.18) & (P[:, 1] < 0.34)
    c = P[sel].mean(0); th = np.arctan2(P[sel, 0] - c[0], P[sel, 2] - c[2])
    u = uv[sel, 0]; un = (u - u.min()) / (u.max() - u.min())
    zs = [np.exp(1j * (th - 2 * np.pi * uo)).mean() for uo in (un, 1.0 - un)]
    z = zs[0] if abs(zs[0]) >= abs(zs[1]) else zs[1]
    return np.angle(z) % (2 * np.pi)
def heights(T, ln='middle'):
    """(15/12 v3) anillos: cada 4-5 mm en el tobillo (pliegues reales en la malla) y arriba (puno doblado), 7 mm en los bordes de la
    canillera y la rodilla, y la canilla lo que alcance: una malla de la media tiene que quedar < 65535 indices (<= 82 anillos)"""
    from pliegues_medias import HEM
    hem = T - HEM[ln]
    def step(y, shin):
        if y > T - 0.010 or abs(y - hem) < 0.012: return 0.004   # borde de arriba y dobladillo
        if y > hem: return 0.007                                 # la capa doblada es lisa
        if 0.085 <= y < 0.235: return 0.004 if ln == 'short' else 0.005
        if ln != 'short' and 0.37 < y < 0.43: return 0.007
        if VARIANTE in ('cortes', 'cuatro') and 0.262 < y < 0.405: return 0.0055      # malla fina donde van los cortes (borde redondo)
        if ln == 'long' and abs(y - 0.543) < 0.05: return 0.007
        return shin
    for shin in (0.008, 0.009, 0.010, 0.011, 0.012, 0.014, 0.016):
        ys = [0.055]
        while ys[-1] < T - 1e-4: ys.append(ys[-1] + step(ys[-1], shin))
        ys[-1] = T
        # dobladillo del puno: anillos justos para el escalon redondeado
        ys = np.sort(np.concatenate([ys, hem + np.array([-0.003, -0.0015, 0.0, 0.0012, 0.0025, 0.004])]))
        keep = [ys[0]]
        for y in ys[1:]:
            if y - keep[-1] > 0.0009: keep.append(y)
        keep[-1] = T; ys = np.array(keep)
        if len(ys) <= 82: return ys
    raise ValueError('demasiados anillos')
from pliegues_medias import GUARD_Y, GUARD_A, GUARD_MM, GUARD_BORDE     # canillera: de 0.205 a 0.405 (20 cm; antes 0.168-0.415)
def hull_r(r, th):
    """radio de la envolvente convexa de un anillo, en los mismos angulos (tela tensa alrededor: puentea los huecos)"""
    from scipy.spatial import ConvexHull
    Pp = np.stack([r * np.cos(th), r * np.sin(th)], 1); H = Pp[ConvexHull(Pp).vertices]
    ah = np.arctan2(H[:, 1], H[:, 0]); o = np.argsort(ah); H = H[o]; ah = ah[o]
    an = np.arctan2(np.sin(th), np.cos(th)); k = np.searchsorted(ah, an) % len(H); A = H[k - 1]; D = H[k] - A
    uu = np.stack([np.cos(an), np.sin(an)], 1); cx = lambda p, q: p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0]
    den = cx(uu, D); t = cx(A, D) / np.where(np.abs(den) < 1e-12, 1e-12, den)
    return np.maximum(r, np.where(np.isfinite(t) & (t > 0) & (t < 2 * r.max()), t, r))
def side_sock(side, ln, sockm, tobm=None):
    tobm = tobm or sockm      # malla de Konami de la que sale la forma del tobillo (dentro del botin)
    D = {op: np.load('pierna_%s_%s.npz' % (op, side)) for op in 'ABC'}
    B = D['B']; ty = B['y']; RC, RF, RSd, th_leg = B['RC'], B['RF'], B['RSd'], B['th']
    seam = seam_angle(sockm, side); th = (TH0 + seam) % (2 * np.pi)
    T = TOP[ln]; ys = heights(T, ln)
    # forma mas grande de las tres, en los angulos de la media
    def leg_r(op, y):
        RR = D[op]['RR']; i = np.clip(np.searchsorted(ty, y) - 1, 0, len(ty) - 2); t = np.clip((y - ty[i]) / (ty[i + 1] - ty[i]), 0, 1)
        r = RR[i] * (1 - t) + RR[i + 1] * t
        return np.interp(th, th_leg, r, period=2 * np.pi)
    def frame_at(y):
        i = np.clip(np.searchsorted(ty, y) - 1, 0, len(ty) - 2); t = np.clip((y - ty[i]) / (ty[i + 1] - ty[i]), 0, 1)
        c = RC[i] * (1 - t) + RC[i + 1] * t; f = RF[i] * (1 - t) + RF[i + 1] * t; s = RSd[i] * (1 - t) + RSd[i + 1] * t
        if y < ty[0]: c = RC[0].copy(); c[1] = y; f, s = RF[0], RSd[0]
        f = f / np.linalg.norm(f); s = s / np.linalg.norm(s); n = np.cross(s, f); n /= np.linalg.norm(n)
        return c, f, s, n
    ENV = []; RK = []; FR = []
    for y in ys:
        c, f, s, n = frame_at(y); FR.append((c, f, s))
        # (21/12, Agustin: "despues van las medias sobre, para que no se sientan como algo puesto asi nomas") la media VISTE la forma base B;
        # la mas grande de las tres (A / B / C) solo en los 3.5 cm de arriba, donde la pierna se ve y cambia con el jugador y la tension
        # (datos_piernas.py apaga las variantes A / C bajo la media igual que la tension). Antes: la mas grande en todo el largo (+3 mm).
        if y >= ty[0]:
            rb = leg_r('B', y); env = rb + ss(T - 0.035, T - 0.005, y) * (np.max([leg_r(op, y) for op in 'ABC'], 0) - rb)
        else: env = np.zeros(NS)
        # media de Konami por rayos desde el mismo centro (en los angulos th, 4 muestras por segmento)
        thf = (np.repeat(th, 4) + np.tile((np.arange(4) - 1.5) / 4 * 2 * np.pi / NS, NS))
        rk, _ = radii(tobm['pos'], tobm['faces'], c, n, (thf - 0) % (2 * np.pi), 0.2, f_s=(f, s))   # (15/12 v2) siempre el plano del anillo: cambiar de plano en 0.20 dejaba un escalon en el tobillo
        ok = np.isfinite(rk) & (rk < 0.16)
        rk = np.interp(thf, thf[ok], rk[ok], period=2 * np.pi).reshape(NS, 4).mean(1) if ok.sum() > 10 else np.full(NS, np.nan)
        ENV.append(env); RK.append(rk)
    ENV = np.array(ENV); RK = np.array(RK)
    if np.isnan(RK).any():
        for i in range(len(RK)):
            if np.isnan(RK[i]).any(): RK[i] = RK[i - 1] if i else np.nanmean(RK, 0)
    RK = gaussian_filter(RK, (1.5, 1.0), mode=('nearest', 'wrap'))   # (15/12 v2) sin quiebres entre anillos (Agustin: "formas raras")
    # (21/12) TELA TENSA: alrededor de la pierna la media es una banda elastica: puentea los huecos (envolvente convexa de cada anillo,
    # al 85 %: algo se mete) y a lo largo sigue la forma suavizada. La CANILLERA es un volumen rigido bajo la tela (casco de 20 cm de
    # alto, ~105 grados de ancho, 5 mm en el centro y 2.5 mm en el borde, esquinas redondas): la tela sale tangente de su borde hasta la
    # pierna. Antes: placa mas plana que la canilla con corte en angulo y alto = marco rectangular con filos (Agustin 21/12).
    a = np.zeros((len(ys), NS)); med = np.array([-1.0 if side == 'l' else 1.0, 0, 0])
    for i in range(len(ys)):
        c, f, s_ = FR[i]; d = np.cos(th)[:, None] * f + np.sin(th)[:, None] * s_
        tgt_d = np.array([0, 0, 1.0]) * np.cos(0.14) + med * np.sin(0.14)          # frente real, 8 grados hacia adentro (la tibia)
        a[i] = np.arccos(np.clip(d @ tgt_d / np.linalg.norm(d, axis=1), -1, 1))
    X = ENV.copy(); GD = guard_de(ln)
    if GD is not None:
        (GY0, GY1), GA_ = GD
        rho = (np.abs(a / GA_) ** 4 + np.abs((ys[:, None] - GY0) / GY1) ** 4) ** (1 / 4.0)
        thick = np.where(rho < 1, GUARD_MM * 1e-3 * (GUARD_BORDE + (1 - GUARD_BORDE) * ss(0.0, 0.35, 1 - rho)), 0.0)
        X = np.maximum(X, np.where(thick > 0, gaussian_filter(ENV, (2.0, 3.0), mode=('nearest', 'wrap')) + thick, 0.0))
    if GD is not None and ln == 'short':
        # placa visible: rejilla polar dentro de la superelipse (centro + 7 anillos x 48) sobre la pierna B suavizada, + canto
        NQ, NF = 7, 48; Vp = []; Fp = []
        def punto(q, fi, dentro=0.0):
            cx = np.sign(np.cos(fi)) * abs(np.cos(fi)) ** 0.5; sy_ = np.sign(np.sin(fi)) * abs(np.sin(fi)) ** 0.5
            aa = GA_ * q * cx; y = GY0 + GY1 * q * sy_; c, f, s_, n = frame_at(y)
            e0 = tgt_d - n * (tgt_d @ n); e0 /= np.linalg.norm(e0); e1 = np.cross(n, e0); e1 *= np.sign(e1 @ np.array([1.0, 0, 0])) * (1 if side == 'l' else -1)
            d = np.cos(aa) * e0 + np.sin(aa) * e1; thd = np.arctan2(d @ s_, d @ f) % (2 * np.pi)
            rl = gaussian_filter(leg_r('B', y), 2.5, mode='wrap'); o_ = np.argsort(th); r = np.interp(thd, th[o_], rl[o_], period=2 * np.pi)
            tk = GUARD_MM * 1e-3 * (GUARD_BORDE + (1 - GUARD_BORDE) * ss(0.0, 0.35, 1 - q))
            return c + (r + (tk - 0.0006) * (1 - dentro) + 0.0004 * dentro) * d
        Vp.append(punto(0.0, 0.0))
        for iq in range(1, NQ + 2):
            q = min(iq / NQ, 1.0) ** 0.8
            for k in range(NF): Vp.append(punto(q if iq <= NQ else 0.985, 2 * np.pi * k / NF, dentro=1.0 if iq > NQ else 0.0))
        for k in range(NF): Fp.append((0, 1 + k, 1 + (k + 1) % NF))
        for iq in range(NQ):
            for k in range(NF):
                a_, b_ = 1 + iq * NF + k, 1 + iq * NF + (k + 1) % NF; Fp += [(a_, a_ + NF, b_ + NF), (a_, b_ + NF, b_)]
        PLACA[side] = (np.array(Vp), np.array(Fp))
    BR = np.array([hull_r(x, th) if x.max() > 0 else x for x in X])
    KH, KG, KT, CAI = CALCE[ln]
    if VARIANTE in ('cortes', 'cuatro'): KG *= 1.4           # (21/12 08:43) la de cortes, mas holgada como la larga: la piel asomaba por la tela entre los cortes
    X = X + KH * (BR - X)
    sm = gaussian_filter(X, (1.6, 1.6), mode=('nearest', 'wrap'))      # (21/12 06:30, Agustin: "no se percibe la canillera por debajo") antes (2.5, 2.0)
    tgt = gaussian_filter(np.maximum(X, sm), (0.8, 0.8), mode=('nearest', 'wrap')) + 0.0016 * KG
    if GD is not None:
        # (21/12 07:4x, Agustin: "no se percibe la canillera por debajo") el suavizado de arriba borraba el canto de la placa. La placa es
        # dura: vuelve entera despues del suavizado (canto de GUARD_BORDE del grosor) y la tela solo la puentea: tirante de costado
        # (envolvente por anillo) y una carpa corta hacia arriba y abajo (1 anillo).
        placa = np.where(thick > 0, gaussian_filter(ENV, (2.0, 3.0), mode=('nearest', 'wrap')) + thick + 0.0016 * KG, 0.0)
        t2 = np.maximum(tgt, placa); t2 = np.maximum(t2, gaussian_filter(t2, (0.9, 0.0), mode='nearest'))
        B2 = np.array([hull_r(x, th) for x in t2]); tgt = t2 + KH * (B2 - t2)
    # (21/12) la pierna esta modelada entera hasta el corte del pie: la media la sigue desde 0.185; mas abajo pasa a la de Konami (tobillo
    # que calza en el botin). Antes la mezcla con la de Konami llegaba hasta 0.30 (media canilla con forma ajena a la pierna).
    w = ss(0.135, 0.185, ys)[:, None]
    R = (1 - w) * RK * KT + w * tgt
    wc = ss(0.16, 0.19, ys)[:, None]
    R = R + wc * np.maximum(0, ENV + 0.0018 * KG - R)
    # (15/12 v3, Agustin: "pliegues reales en el modelo") pliegues en la malla: el mismo diseno que el mapa (pliegues_medias.py),
    # ensanchados GEO_BLUR para los anillos de 4-5 mm; el mapa de relieve lleva solo lo fino que falta
    R0_ = R.copy()
    import pliegues_medias as PL
    sd = 1.0 if side == 'l' else -1.0
    TF = np.zeros((len(ys), NS))
    for i in range(len(ys)):
        c, f, s_ = FR[i]; d = np.cos(th)[:, None] * f + np.sin(th)[:, None] * s_
        TF[i] = np.arctan2(d[:, 0] * sd, d[:, 2])                # angulo desde el frente (+ = afuera), como en el mapa
    Yg = np.repeat(ys[:, None], NS, 1)
    dh = PL.height(ln, Yg.ravel(), TF.ravel(), R.ravel(), sd, PL.rng_for(ln, sd), blur=PL.GEO_BLUR, geo=True).reshape(R.shape) / 1000
    R = R + dh
    R = R + ss(0.16, 0.19, ys)[:, None] * np.maximum(0, ENV + 0.0014 * KG - R)      # donde hay piel la tela no la atraviesa
    # (21/12, Agustin: "no me gusta el doblez de la manga de la media, se ve poco realista") PUNO DOBLADO v2. Antes: banda cilindrica
    # perfecta con un cordon redondo abajo (parecia un cano). Ahora, como una vuelta de tejido doble: el borde de abajo CUELGA 1 mm por
    # debajo de donde nace (labio con sombra propia: el anillo de la media sube 2.2 mm por dentro y el del labio baja 1 mm), grosor de
    # 3.0-3.45 mm que cambia alrededor, borde de abajo y de arriba ondulados (+-1.6 / +-1.0 mm, ondas largas distintas por pierna y largo),
    # labio apenas abierto e irregular, y arriba la vuelta se afina (el elastico aprieta). Mismos anillos: los vertices se corren en alto.
    hem = T - PL.HEM[ln]; rg = PL.rng_for(ln, sd, 3); ih = int(np.argmin(np.abs(ys - hem)))
    def onda(amp, ks, ang):
        w_ = sum(a_ * np.cos(k_ * ang + rg.uniform(0, 2 * np.pi)) for k_, a_ in ks)
        return amp * w_ / (2.2 * np.sqrt(sum(a_ * a_ for _, a_ in ks) / 2))
    wv = onda(0.0016, ((1, 0.45), (2, 0.40), (3, 0.30), (5, 0.18)), TF[ih])        # alto del borde de abajo (m)
    wt = onda(0.0010, ((1, 0.50), (2, 0.35), (4, 0.20)), TF[-1])                  # alto del borde de arriba
    gro = 1.0 + onda(0.10, ((2, 0.4), (3, 0.4), (6, 0.25)), TF[ih])               # grosor de la vuelta
    lab = np.clip(onda(0.00045, ((4, 0.3), (7, 0.4), (11, 0.3)), TF[ih]), -0.0002, None)   # labio abierto en ondas cortas
    # caida: la vuelta de la larga baja por atras de la rodilla (la tela cede donde la pierna dobla) y arrastra lo de abajo
    cai_ = lambda TFr: -CAI * np.exp(-((np.abs(TFr) - np.pi) / 1.15) ** 2)
    wt = wt + cai_(TF[-1])
    u = (ys - hem) * 1000
    KU = [-6.0, -3.0, -1.5, 0.0, 1.2, 2.5, 4.0, 9.0]
    dr = np.interp(u, KU, [0.0, -0.25, 0.2, 2.5, 3.3, 3.45, 3.3, 3.0]) * 1e-3
    dr = np.where(u > 9.0, np.interp(T - ys, [0.0, 0.004, 0.010, 0.020], [2.5, 2.85, 3.0, 3.0]) * 1e-3, dr)
    dyl = np.interp(u, KU, [0.0, 0.0, 2.2, -1.0, -0.8, 0.0, 0.0, 0.0]) * 1e-3
    kl = np.interp(u, [-1.5, 0.0, 2.5, 5.0], [0.0, 1.0, 1.0, 0.0])                 # donde abre el labio
    R = R + np.where(dr[:, None] > 0, dr[:, None] * gro[None], dr[:, None]) + kl[:, None] * lab[None]
    DYv = dyl[:, None] + wv[None] * (1 - ss(0.006, 0.026, np.abs(ys - hem)))[:, None] + wt[None] * (1 - ss(0.004, 0.022, T - ys))[:, None] + cai_(TF) * (ss(hem - 0.060, hem - 0.004, ys) - (1 - ss(0.004, 0.022, T - ys)))[:, None]
    P = []
    for i, y in enumerate(ys):
        c, f, s = FR[i]; d = np.cos(th)[:, None] * f + np.sin(th)[:, None] * s
        P.append(c + R[i][:, None] * d + np.stack([np.zeros(NS), DYv[i], np.zeros(NS)], 1))
    # borde doblado: arriba del todo la tela vuelve hacia adentro y baja 1 cm por dentro
    c, f, s = FR[-1]; d = np.cos(th)[:, None] * f + np.sin(th)[:, None] * s
    # (el borde de adentro apoya sobre la piel de la forma mas gruesa: no queda hueco oscuro entre media y pierna)
    rin = np.maximum(np.max([leg_r(op, T) for op in 'ABC'], 0) + 0.0008, R[-1] - 0.0060)   # (v3) apoya sobre la forma mas grande (C en tension no la atraviesa)
    up = lambda mm: np.stack([np.zeros(NS), wt + mm * 1e-3, np.zeros(NS)], 1)
    P.append(c + (rin + 0.60 * (R[-1] - rin))[:, None] * d + up(1.9)); P.append(c + rin[:, None] * d + up(0.4))
    # (21/12) el labio de adentro baja 1 cm con el marco de ESA altura (la pierna va inclinada: con el marco de arriba se salia hasta
    # 1.8 mm por fuera de la capa de afuera en la corta y la alta) y nunca a menos de 1.8 mm de la capa de afuera
    c2, f2, s2, _n2 = frame_at(T - 0.010); d2 = np.cos(th)[:, None] * f2 + np.sin(th)[:, None] * s2
    ro2 = np.array([np.interp(T - 0.010, ys, R[:, k]) for k in range(NS)])
    r2 = np.maximum(np.max([leg_r(op, T - 0.010) for op in 'ABC'], 0) + 0.0006, np.minimum(rin, ro2 - 0.0018))
    P.append(c2 + r2[:, None] * d2 + np.stack([np.zeros(NS), wt, np.zeros(NS)], 1))
    P = np.array(P)
    if VARIANTE in BAJADA: REM[side] = bajar_media(VARIANTE, ln, ys, R0_, R, DYv, TF, frame_at, th, leg_r, sd)
    if VARIANTE in ('cortes', 'cuatro') and ln == 'middle':
        P, M_ = cortar(P, ys, TF, len(ys)); HOYO[side] = np.concatenate([M_, M_[:, :1]], 1)
        # (21/12 08:43, Agustin: "lo mismo pasa con la media con cortes" = la pierna atraviesa en animaciones) el borde del corte quedaba
        # pegado a la piel (0.8-2 mm): al doblar asomaba la piel por la tela del borde y el agujero se leia como un parche pintado. Ahora
        # el borde cortado se levanta 1.2 mm (la tela cortada se abre y queda un canto con grosor) y la tela de alrededor 0.6 mm.
        from scipy.ndimage import binary_dilation as _bd
        nrw = len(ys); hm = M_[:nrw] >= 0; vec = np.zeros(hm.shape)
        r1 = _bd(hm, structure=np.ones((3, 3)), iterations=1) & ~hm; r2 = _bd(hm, structure=np.ones((3, 3)), iterations=3) & ~hm & ~r1
        vec[hm] = 1.2e-3; vec[r1] = 0.8e-3; vec[r2] = 0.4e-3
        ctr_ = P[:nrw].mean(1, keepdims=True); rd = P[:nrw] - ctr_; rd[..., 1] = 0; rd /= np.linalg.norm(rd, axis=2, keepdims=True) + 1e-12
        P[:nrw] = P[:nrw] + rd * vec[..., None]
    P = np.concatenate([P, P[:, :1]], 1)          # columna repetida (costura de la UV)
    return P, th, seam, np.repeat(np.concatenate([ys, [T, T, T - 0.010]])[:, None], NS + 1, 1)
_KT = []
def KM_TOB():
    """(21/12, Agustin: en la corta el tobillo "esta super grande") la media corta de Konami es caida (31.7 cm de contorno a y 0.12 contra
    25.4 de la normal): el tobillo de las TRES medias nuevas sale de la media NORMAL de Konami (calza igual en el botin)"""
    if not _KT: _KT.append(FM.meshes(Fmdl(FPK + 'socks_middle.fmdl'))[0])
    return _KT[0]
def dll_counts():
    import glob, re
    out = set()
    for f in glob.glob('/home/user/Pes_GraphicalUpgrade/src/*.cpp'):
        out |= {int(x) for x in re.findall(r'(?<![0-9.x])([0-9]{4,5})u?(?![0-9.])', open(f, errors='ignore').read())}
    return out | {65280, 65283, 65289}
def faces_grid(nr, W, lat):
    Fq = []
    for i in range(nr - 1):
        for j in range(W - 1):
            a, b, c, d = i * W + j, i * W + j + 1, (i + 1) * W + j + 1, (i + 1) * W + j
            Fq += [(a, c, b), (a, d, c)] if lat > 0 else [(a, b, c), (a, c, d)]
    return np.array(Fq)
def build(ln, var=None):
    global VARIANTE; VARIANTE = var; HOYO.clear(); REM.clear()
    src = FPK + 'socks_%s.fmdl' % ln; F0 = Fmdl(src); M0 = SP.read_mesh(F0, 0); km = FM.meshes(F0)[0]
    # atributos crudos de Konami: color (3) y uv2 (9)
    col = uv2 = None
    for vf in M0['vfs']:
        if vf['usage'] == 3: col = SP.decode(vf, SP.get_attr(M0, vf))
        if vf['usage'] == 9: uv2 = SP.decode(vf, SP.get_attr(M0, vf))
    Vs = []; Fs = []; Ps = []; o = 0; nudge = []; shapes = []; Yns = []
    for side in 'lr':
        P, th, seam, Yn_ = side_sock(side, ln, km, KM_TOB()); nr, W = P.shape[:2]; shapes.append((nr, W)); Yns.append(Yn_.ravel())
        Fg = faces_grid(nr, W, 1 if side == 'l' else -1)
        if side in HOYO:            # caras con los tres vertices dentro del mismo corte: afuera
            hv = HOYO[side].ravel()[Fg]; Fg = Fg[~((hv[:, 0] >= 0) & (hv[:, 0] == hv[:, 1]) & (hv[:, 1] == hv[:, 2]))]
        Vs.append(P.reshape(-1, 3)); Fs.append(Fg + o); o += nr * W
        # para leer la UV: la columna 0 mira un poquito despues de la costura y la ultima un poquito antes
        nj = np.zeros((nr, W)); nj[:, 0] = 1; nj[:, -1] = -1; nudge.append(nj.ravel())
    V = np.concatenate(Vs); Fc = np.concatenate(Fs); nud = np.concatenate(nudge)
    # punto de lectura con el empujon angular (1 grado) alrededor del eje vertical local
    a = np.deg2rad(1.0) * nud; cx = np.where(V[:, 0] > 0, 1, -1)
    ctr = np.zeros_like(V); ctr[:, 0] = 0.17 * cx; ctr[:, 2] = 0.045; ctr[:, 1] = V[:, 1]
    q = V - ctr; Q = ctr + np.stack([q[:, 0] * np.cos(a) + q[:, 2] * np.sin(a), q[:, 1], -q[:, 0] * np.sin(a) + q[:, 2] * np.cos(a)], 1)
    # (16/12, Agustin: "en la media de konami la textura no esta desplazada") la media nueva termina 1-1.4 cm mas arriba que la de
    # Konami: la UV del kit (uv) se lee a la MISMA distancia del borde de arriba que en Konami (franja del puno igual de alta);
    # corrimiento completo en los 7 cm de arriba (puno doblado), se apaga hasta 13 cm. UV2 / color / pesos se leen como antes.
    # (16/12) lectura del lado correcto de la costura de la UV: cerca de la costura (primer / ultimo cuarto de columnas) solo se
    # buscan triangulos de Konami de la mitad de la isla que corresponde a esa punta; antes ~370 triangulos cruzaban la isla entera
    # (franja con todo el kit apretado en la cara de adentro de la pierna)
    KF = km['faces']; ku = km['uv'][KF][:, :, 0].mean(1); kx = np.sign(km['pos'][KF][:, :, 0].mean(1))
    colf = np.concatenate([np.tile(np.arange(W_) / (W_ - 1), nr_) for nr_, W_ in shapes])
    def leer(Qp):
        t_, b_, d_ = closest_on_tris(Qp, km['pos'], KF); t_ = t_.copy(); b_ = b_.copy(); d_ = d_.copy()
        for sgn in (1, -1):
            sv = np.sign(V[:, 0]) == sgn; fs = kx == sgn; u_lo, u_hi = ku[fs].min(), ku[fs].max(); mid = 0.5 * (u_lo + u_hi)
            u_ = (km['uv'][KF[t_]][:, :, 0] * b_[:, :, None][:, :, 0]).sum(1)
            a0 = sv & (colf > 0.05) & (colf < 0.20); a1 = sv & (colf > 0.80) & (colf < 0.95)
            lo_first = np.median(u_[a0]) < np.median(u_[a1])
            for ends, low in (((colf < 0.25), lo_first), ((colf > 0.75), not lo_first)):
                sel = sv & ends; fsub = np.where(fs & ((ku < mid) if low else (ku >= mid)))[0]
                tt, bb, dd = closest_on_tris(Qp[sel], km['pos'], KF[fsub]); t_[sel] = fsub[tt]; b_[sel] = bb; d_[sel] = dd
        return t_, b_, d_
    t, b, dist = leer(Q)
    tri = KF[t]
    uv = (km['uv'][tri] * b[:, :, None]).sum(1)
    # (16/12 v3, Agustin: "sigue un poco caida el uv, y estirado en la parte de abajo") la v del kit se toma de Konami a la MISMA
    # distancia del borde de arriba, en el mismo angulo alrededor de la pierna, escalada pareja (~3 %) hasta el tobillo (Y_ANK).
    # Konami se muestrea denso sobre sus triangulos: por angulo, v mediana cada 2 mm de distancia al borde. u y el pie: como antes.
    Y_ANK, NB = 0.15, 32
    ang = lambda Pp: np.arctan2(Pp[:, 0] - 0.17 * np.sign(Pp[:, 0]), Pp[:, 2] - 0.045) * np.sign(Pp[:, 0])
    g = np.linspace(0, 1, 7); B1, B2 = np.meshgrid(g, g); m_ = (B1 + B2) <= 1; bw = np.stack([1 - B1[m_] - B2[m_], B1[m_], B2[m_]], 1)
    SP_ = np.einsum('sk,tkc->tsc', bw, km['pos'][KF]).reshape(-1, 3); SV_ = np.einsum('sk,tk->ts', bw, km['uv'][KF][:, :, 1]).reshape(-1)
    o_ = 0
    for (nr_, W_), sgn in zip(shapes, (1, -1)):
        idx = np.arange(o_, o_ + nr_ * W_).reshape(nr_, W_); o_ += nr_ * W_
        topN = V[idx[nr_ - 4], 1]; aN = ang(V[idx[nr_ - 4]])                 # borde de afuera del puno, por columna
        ks = np.sign(SP_[:, 0]) == sgn; Ps, Vs_ = SP_[ks], SV_[ks]; aK = ang(Ps)
        bK = ((aK + np.pi) / (2 * np.pi) * NB).astype(int) % NB
        topK = np.array([Ps[bK == k, 1].max() for k in range(NB)])
        dd = np.arange(0, 0.60, 0.002); LUT = np.zeros((NB, len(dd)))
        for k in range(NB):
            sel = bK == k; d_ = topK[k] - Ps[sel, 1]; v_ = Vs_[sel]; db = np.round(d_ / 0.002).astype(int)
            xs = np.unique(db); med = np.array([np.median(v_[db == q]) for q in xs])
            LUT[k] = np.interp(dd, xs * 0.002, np.maximum.accumulate(med))
        LUT = (np.roll(LUT, 1, 0) + 2 * LUT + np.roll(LUT, -1, 0)) / 4          # suave entre angulos vecinos
        fb = (aN + np.pi) / (2 * np.pi) * NB - 0.5; k0 = np.floor(fb).astype(int); t_ = fb - k0
        tK = (1 - t_) * topK[k0 % NB] + t_ * topK[(k0 + 1) % NB]
        # (16/12, Agustin: "el uv marca la separacion de la media original abajo") en el kit el puno acanalado de Konami va de v 0.307
        # a V_RIB = 0.349 (medido en el kit ARG 4K y el 1K, plantilla comun) y en Konami ocupa mas que nuestro puno doblado (6.5 cm):
        # el borde del acanalado quedaba debajo del dobladillo. Ahora todo el acanalado cae en la capa doblada (hasta el dobladillo) y
        # debajo se vuelve a la distancia de Konami en 10 cm. Solo medias con puno de 6.5 cm (la corta ya estaba bien).
        V_RIB, BL = 0.349, 0.10
        if PL_HEM.get(ln, 0) > 0.05:
            Dk = np.array([dd[min(np.searchsorted(LUT[k], V_RIB), len(dd) - 1)] for k in range(NB)])
            Drib = (1 - t_) * Dk[k0 % NB] + t_ * Dk[(k0 + 1) % NB]
            Fh = PL_HEM[ln] + 0.0015
            print('  %s lado %+d: acanalado Konami %.1f..%.1f cm -> dobladillo %.1f cm' % (ln, sgn, Drib.min() * 100, Drib.max() * 100, Fh * 100))
        else:
            Drib = None
        for i in range(nr_ - 3):
            y = V[idx[i], 1]; up = y > Y_ANK
            if not up.any(): continue
            dq = (topN - y) * (tK - Y_ANK) / (topN - Y_ANK)
            if ln == 'short':
                # (21/12, visto en el visor: "el dibujo del kit queda comprimido en alto" en la corta nueva de 19 cm) la escala pareja
                # hasta el tobillo apretaba todo el kit de Konami (24 cm) un 33 %. Ahora la distancia al borde es la real (dibujo y escudo
                # a su tamano) y lo que sobra del kit se recupera en la franja LISA entre el puno y el escudo (el escudo de Konami va
                # abajo, cerca del tobillo: los ultimos 7.5 cm se dejan a tamano real desde el tobillo; el puno de arriba tambien).
                need = tK - Y_ANK; L = topN - Y_ANK; a0 = PL_HEM.get(ln, 0.034) + 0.006; LB = 0.075
                dn = topN - y; b0 = L - LB; bk = need - LB
                dq = np.where(dn <= a0, dn, np.where(dn >= b0, bk + (dn - b0), a0 + (dn - a0) * (bk - a0) / np.maximum(b0 - a0, 1e-3)))
            if Drib is not None:
                dq = np.where(dq <= Fh, dq * Drib / Fh,
                              np.where(dq < Fh + BL, Drib + (dq - Fh) * (Fh + BL - Drib) / BL, dq))
            vq = (1 - t_) * np.array([np.interp(dq[j], dd, LUT[k0[j] % NB]) for j in range(W_)]) + \
                 t_ * np.array([np.interp(dq[j], dd, LUT[(k0[j] + 1) % NB]) for j in range(W_)])
            w8 = ss(Y_ANK, Y_ANK + 0.03, y)                                    # empalme suave con el pie
            uv[idx[i], 1] = np.where(up, (1 - w8) * uv[idx[i], 1] + w8 * vq, uv[idx[i], 1])
    # (21/12, Agustin: "el modelo de las medias tambien tiene errores de uv"; medido: ~10 columnas por fila con u pegada al borde de la
    # isla (0.819) junto a la costura, en la cara de adentro de atras: ~540 triangulos aplastados / dados vuelta por media) la u del kit
    # ya no se lee del triangulo de Konami mas cercano (cerca de la costura caia del otro lado de la isla). Ahora sale del ANGULO desde
    # la costura: Konami se muestrea denso, por cada franja de distancia al borde de arriba se arma u normalizada (0..1 en la isla de
    # ese lado) segun el angulo desde SU costura, creciente, y nuestra columna c (angulo c / (W - 1) x 360 desde la costura) la toma de
    # ahi. Asi la distribucion del kit alrededor de la pierna es la de Konami (escudos y franjas en el mismo lugar), cada fila es
    # monotona (nada dado vuelta) y las columnas 0 y ultima son los dos bordes de la isla (la costura).
    o_ = 0
    for (nr_, W_), sgn, side in zip(shapes, (1, -1), 'lr'):
        idx = np.arange(o_, o_ + nr_ * W_).reshape(nr_, W_); o_ += nr_ * W_
        ks = np.sign(SP_[:, 0]) == sgn; Ps = SP_[ks]
        SU_ = np.einsum('sk,tk->ts', bw, km['uv'][KF][:, :, 0]).reshape(-1)[ks]
        u_lo, u_hi = SU_.min(), SU_.max(); un = (SU_ - u_lo) / (u_hi - u_lo)
        seam = seam_angle(km, side)
        # centro de cada anillo de Konami (por altura), angulo desde la costura en el mismo sentido que nuestras columnas (TH0 + seam)
        yb = np.round(Ps[:, 1] / 0.01).astype(int); cxz = {}
        for q in np.unique(yb): cxz[q] = Ps[yb == q][:, [0, 2]].mean(0)
        C = np.array([cxz[q] for q in yb])
        phi = (np.arctan2(Ps[:, 0] - C[:, 0], Ps[:, 2] - C[:, 1]) - seam) % (2 * np.pi) / (2 * np.pi)
        topK = Ps[:, 1].max(); dK = topK - Ps[:, 1]
        NPH, DB = 48, np.arange(0.0, 0.62, 0.02)
        ULUT = np.zeros((len(DB), NPH + 1))
        pb = np.minimum((phi * NPH).astype(int), NPH - 1)
        # sentido: en la mitad de la vuelta (lejos de la costura) u crece o decrece con el angulo
        midb = (pb >= NPH // 4) & (pb < 3 * NPH // 4)
        flip = np.corrcoef(phi[midb], un[midb])[0, 1] < 0
        uo = 1.0 - un if flip else un                                  # u orientada: crece con el angulo desde la costura
        for i_, d0 in enumerate(DB):
            # (v2) una sola curva para toda la media (u segun el angulo, igual a cualquier altura, como las columnas de Konami): con una
            # curva por franja las columnas se torcian con la altura (cuadricula en diagonal). Medida desde la costura de Konami.
            sel = (dK > 0.02) & (Ps[:, 1] > Y_ANK)
            d_ph = np.angle(np.exp(2j * np.pi * (phi[sel] - uo[sel])).mean()) / (2 * np.pi)
            ph_b = (phi - d_ph) % 1.0
            pb = np.minimum((ph_b * NPH).astype(int), NPH - 1)
            med = np.full(NPH, np.nan)
            for k in range(NPH):
                s_ = sel & (pb == k)
                # junto a la costura hay puntos de los dos bordes de la isla: solo los del borde que toca a esta punta
                if k < NPH // 4: s_ &= uo < 0.5
                elif k >= 3 * NPH // 4: s_ &= uo >= 0.5
                if s_.any(): med[k] = np.median(uo[s_])
            kk = np.arange(NPH); ok_ = ~np.isnan(med)
            if ok_.sum() < NPH // 2:                                   # mas abajo que el pie de Konami: la franja de arriba
                ULUT[i_] = ULUT[i_ - 1] if i_ > 0 else np.linspace(0, 1, NPH + 1); continue
            med = np.interp(kk, kk[ok_], med[ok_])
            # extremos: la costura (0 y 1); en el medio, creciente
            xs = np.concatenate([[0.0], (kk + 0.5) / NPH, [1.0]]); ys_ = np.concatenate([[0.0], np.clip(med, 0.0, 1.0), [1.0]])
            # creciente con pendiente minima (40 % de la media): sin columnas con la misma u (textura aplastada)
            dy = np.maximum(np.diff(ys_), 0.4 * np.diff(xs)); ys_ = np.concatenate([[0.0], np.cumsum(dy)]); ys_ /= ys_[-1]
            ULUT[i_] = np.interp(np.linspace(0, 1, NPH + 1), xs, ys_)
        ULUT = gaussian_filter(ULUT, (1.0, 0.0), mode='nearest')
        for i_ in range(len(DB)): ULUT[i_] = (ULUT[i_] - ULUT[i_][0]) / (ULUT[i_][-1] - ULUT[i_][0])   # (el suavizado entre franjas no rompe el orden)
        cf = np.arange(W_) / (W_ - 1)
        topN = V[idx[nr_ - 4], 1].mean()
        for i in range(nr_):
            dq = np.clip((topN - V[idx[min(i, nr_ - 4)], 1].mean()) * (topK - Y_ANK) / max(topN - Y_ANK, 1e-3), 0.0, DB[-1])
            j0 = min(int(dq / 0.02), len(DB) - 2); tt = dq / 0.02 - j0
            row = (1 - tt) * ULUT[j0] + tt * ULUT[j0 + 1]
            # en el pie (anillo largo hacia la punta, dentro del botin) la columna se toma por largo de tela alrededor, no por angulo
            Pr = V[idx[i]]; al = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(Pr, axis=0), axis=1))]); al /= max(al[-1], 1e-9)
            wf = 1.0 - ss(0.10, 0.13, Pr[:, 1].mean())
            g_ = np.interp((1 - wf) * cf + wf * al, np.linspace(0, 1, NPH + 1), row)
            if flip: g_ = 1.0 - g_                                     # de vuelta al sentido de la isla de Konami
            uv[idx[i], 0] = u_lo + (u_hi - u_lo) * g_
    # (21/12) v a lo largo de la TELA, no de la altura: en el dobladillo del puno (anillos a 1 mm de alto que hacen el escalon redondeado)
    # y en el pie (dentro del botin) la v salia de la altura y esos anillos quedaban con la textura aplastada / estirada. Por columna, en
    # esas dos zonas, la v vieja se vuelve a leer con la altura equivalente al largo de tela recorrido (mismos extremos, misma
    # distribucion del kit: el acanalado sigue cayendo hasta el dobladillo).
    def v_por_tela(idx, r0, r1):
        Pz = V[idx[r0:r1 + 1]]; vz = uv[idx[r0:r1 + 1], 1].copy()
        sg_ = np.sign(vz[-1].mean() - vz[0].mean()) or 1.0
        vz = sg_ * np.maximum.accumulate(sg_ * vz, axis=0)                  # la v leida de Konami puede ir y volver: monotona
        for j in range(idx.shape[1]):
            h = Pz[:, j, 1] - Pz[0, j, 1]; sl = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(Pz[:, j], axis=0), axis=1))])
            if h[-1] <= 1e-6 or sl[-1] <= 1e-6: continue
            hm = np.maximum.accumulate(h) + np.arange(len(h)) * 1e-7
            uv[idx[r0:r1 + 1, j], 1] = np.interp(sl * (h[-1] / sl[-1]), hm, vz[:, j])
    o_ = 0
    hemY = TOP[ln] - PL_HEM.get(ln, 0.0)
    for nr_, W_ in shapes:
        idx = np.arange(o_, o_ + nr_ * W_).reshape(nr_, W_); o_ += nr_ * W_
        yr = V[idx[:, 0], 1]
        if PL_HEM.get(ln, 0) > 0.0:
            r0 = int(np.searchsorted(yr, hemY - 0.03)); v_por_tela(idx, r0, nr_ - 4)
        r1 = int(np.searchsorted(yr, Y_ANK + 0.05)); v_por_tela(idx, 0, r1)
    # borde doblado (3 filas de arriba de cada pierna): misma u que el puno. (21/12) La v sigue a la tela que da la vuelta: del borde
    # hacia adentro sigue el mismo sentido que afuera (antes volvia para atras: ~390 triangulos de la cara de adentro dados vuelta) y se
    # queda dentro del acanalado del kit (v del borde - hasta 0.005; el acanalado empieza en 0.307).
    o_ = 0
    for nr_, W_ in shapes:
        top = o_ + (nr_ - 4) * W_; dvs = np.sign(uv[top: top + W_, 1].mean() - uv[top - W_: top, 1].mean())
        # v por largo de tela con la densidad de v del puno (ultimos 2 cm), sin pasar el borde del acanalado del kit (0.3072)
        rb = top - W_ * 5; kv = np.abs(uv[top: top + W_, 1] - uv[rb: rb + W_, 1]) / np.maximum(np.linalg.norm(V[top: top + W_] - V[rb: rb + W_], axis=1), 1e-4)
        tot = sum(np.linalg.norm(V[o_ + (nr_ - 4 + k_) * W_: o_ + (nr_ - 3 + k_) * W_] - V[o_ + (nr_ - 5 + k_) * W_: o_ + (nr_ - 4 + k_) * W_], axis=1) for k_ in (1, 2, 3))
        if dvs < 0: kv = np.minimum(kv, np.maximum(uv[top: top + W_, 1] - 0.3072, 0.0) / np.maximum(tot, 1e-4))   # si no hay lugar, mas apretado pero parejo
        acc = np.zeros(W_)
        for k_ in (1, 2, 3):
            r_ = o_ + (nr_ - 4 + k_) * W_
            acc += np.linalg.norm(V[r_: r_ + W_] - V[r_ - W_: r_], axis=1)
            uv[r_: r_ + W_, 0] = uv[top: top + W_, 0]
            uv[r_: r_ + W_, 1] = uv[top: top + W_, 1] + dvs * kv * acc
        o_ += nr_ * W_
    u2 = (uv2[tri] * b[:, :, None]).sum(1) if uv2 is not None else None
    # (16/12, Agustin: foto de la media normal con un corte en la cara de adentro) la isla de la UV2 de Konami tiene la costura en
    # otro angulo (cara de adentro, ~-85 grados) que nuestra malla (costura en la columna 0 / ultima): ~350 triangulos cruzaban la
    # isla entera y el relieve (socks_nrm se lee con la UV2) quedaba cortado ahi. Ahora la u2 es nuestra: columnas parejas, costura en
    # la columna 0 (la misma de la UV del kit), ancho de cada fila segun su vuelta real (como Konami: el tobillo usa menos isla) y el
    # mismo sentido que Konami. La v2 sigue siendo la de Konami. socks_nrm se vuelve a hornear con esta UV2 (pliegues_medias.py).
    if u2 is not None:
        o_ = 0
        for nr_, W_ in shapes:
            idx = np.arange(o_, o_ + nr_ * W_).reshape(nr_, W_); o_ += nr_ * W_
            U = u2[idx, 0]; lo, hi = U.min(), U.max(); sp = hi - lo
            d = np.diff((U - lo) / sp, axis=1); d -= np.round(d); sg = np.sign(np.median(d.sum(1)))
            Pv = V[idx]; circ = np.linalg.norm(np.diff(Pv, axis=1), axis=2).sum(1)
            # (21/12) vuelta suavizada entre filas: en el dobladillo la vuelta crece 15 % en 2 filas y las puntas de la fila se corrian de golpe
            k = (gaussian_filter(circ, 3.0, mode='nearest') / circ.max())[:, None] * 0.98
            cf = np.arange(W_)[None, :] / (W_ - 1)
            u2[idx, 0] = lo + sp * (0.5 + sg * (cf - 0.5) * k)
            # las dos piernas comparten la isla: u2 crece con el angulo (hacia afuera) en las dos, asi un texel de socks_nrm es el
            # mismo lugar de la media en la izquierda y en la derecha (Konami las tenia en sentidos opuestos)
            rm = nr_ // 2; cc = (cf[0] > 0.1) & (cf[0] < 0.9); aa = np.unwrap(ang(V[idx[rm]]))
            if np.corrcoef(aa[cc], u2[idx[rm], 0][cc])[0, 1] < 0: u2[idx, 0] = lo + hi - u2[idx, 0]
    # (v3) UV2 de la parte de adentro del borde: arriba de la isla (relieve plano en socks_nrm; antes leia el de afuera y brillaba raro)
    if u2 is not None:
        o_ = 0
        for nr_, W_ in shapes:
            top = o_ + (nr_ - 4) * W_
            # (21/12) separacion por largo de tela (antes pasos fijos de 0.001: filas aplastadas); el primer paso 0.0022 como antes
            rb = top - W_ * 5; kv = np.abs(u2[top: top + W_, 1] - u2[rb: rb + W_, 1]) / np.maximum(np.linalg.norm(V[top: top + W_] - V[rb: rb + W_], axis=1), 1e-4)
            acc = np.zeros(W_)
            for k_ in (1, 2, 3):
                r_ = o_ + (nr_ - 4 + k_) * W_
                acc += np.linalg.norm(V[r_: r_ + W_] - V[r_ - W_: r_], axis=1)
                u2[r_: r_ + W_, 0] = u2[top: top + W_, 0]
                u2[r_: r_ + W_, 1] = u2[top: top + W_, 1] - (0.0012 + kv * acc)
            o_ += nr_ * W_
        # v2 por largo de tela en el dobladillo y en el pie (como la v del kit)
        o_ = 0
        for nr_, W_ in shapes:
            idx = np.arange(o_, o_ + nr_ * W_).reshape(nr_, W_); o_ += nr_ * W_
            yr = V[idx[:, 0], 1]
            for r0, r1 in (((int(np.searchsorted(yr, hemY - 0.03)), nr_ - 4) if PL_HEM.get(ln, 0) > 0.0 else (0, -1)), (0, int(np.searchsorted(yr, Y_ANK + 0.05)))):
                if r1 <= r0: continue
                # la v2 de Konami es la isla del relieve, sin diseno: en estas zonas va derecha de un extremo al otro por largo de tela
                Pz = V[idx[r0:r1 + 1]]; vz = u2[idx[r0:r1 + 1], 1].copy()
                for j in range(W_):
                    sl = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(Pz[:, j], axis=0), axis=1))])
                    if sl[-1] <= 1e-6: continue
                    u2[idx[r0:r1 + 1, j], 1] = vz[0, j] + (vz[-1, j] - vz[0, j]) * sl / sl[-1]
    cl = (col[tri] * b[:, :, None]).sum(1) if col is not None else None
    if len(REM) == 2: V = np.concatenate([REM[s_].reshape(-1, 3) for s_ in 'lr']);      # la forma corrida entra recien aca: UV y color ya salieron de la media comun
    # pesos: Konami abajo, pierna arriba (por nombre de hueso)
    names = [bn['name'] for bn in F0.bones]; grp = F0.groups[M0['bgroup']]; local = {names[g]: i for i, g in enumerate(grp)}
    KW = np.zeros((len(V), len(grp)))
    for k in range(3):
        vi = tri[:, k]
        for j in range(4): np.add.at(KW, (np.arange(len(V)), [local[names[x]] for x in km['idx'][vi, j]]), b[:, k] * km['w'][vi, j])
    li, lw, _ = transfer(V); LW = np.zeros_like(KW); miss = np.zeros(len(V))
    for j in range(4):
        nm = [THIGH_BONES[x] for x in li[:, j]]
        for vi_, (bn, ww) in enumerate(zip(nm, lw[:, j] / 255.0)):
            if ww == 0: continue
            if bn in local: LW[vi_, local[bn]] += ww
            else: miss[vi_] += ww
    # (20/12, medido en el visor con el pique: en el tobillo la media seguia al pie (pesos de Konami: dsk_foot / sk_foot hasta y 0.24)
    # y la piel de la pierna entera, debajo, solo a la canilla (dsk_leg): al doblar el pie la piel atravesaba la media por delante.
    # Ahora la media usa los pesos de la pierna hasta el tobillo y los del pie recien adentro del botin (y < 0.125, el cuello del botin
    # llega a 0.11), igual que la piel.
    wl = ss(0.105, 0.125, V[:, 1]) * (miss < 0.05)
    W_ = KW * (1 - wl)[:, None] + LW * wl[:, None]
    order = np.argsort(-W_, 1)[:, :4]; ww = np.take_along_axis(W_, order, 1); ww /= ww.sum(1, keepdims=True)
    qw = np.floor(ww * 255).astype(int); qw[:, 0] += 255 - qw.sum(1); order = np.where(qw > 0, order, 0)
    weld = weld_index(V); N = vnormals(V, Fc, weld); N[np.linalg.norm(N, axis=1) < 0.5] = (0.0, 1.0, 0.0)      # vertices sin caras (adentro de un corte): normal valida
    Tg, tw = tangents(V, Fc, u2 if u2 is not None else uv, N); tw = -tw
    # (15/12) el relieve de la media (socks_nrm) se lee con la UV2: las tangentes de Konami siguen la UV2 (|cos| 1.0) y su w es -(el de tangents())
    attrs = {0: V, 2: np.concatenate([N, np.zeros((len(V), 1))], 1), 14: np.concatenate([Tg, tw[:, None]], 1), 1: qw.astype(float), 7: order.astype(float), 8: uv}
    if cl is not None: attrs[3] = cl
    if u2 is not None: attrs[9] = u2
    # (la media alta daba 65280 indices = la boca (mouth.fmdl) y el muslo corto nuevo: la DLL reconoce cada malla por esa cantidad)
    # -> 2 triangulos degenerados (65286; el muslo corto queda en 65283)
    # (15/12 v3) con los anillos nuevos el conteo cambia: se rellena con triangulos degenerados hasta no chocar con ningun conteo
    # que la DLL compara (todos los numeros de 4-5 cifras de src/*.cpp, conservador)
    used = dll_counts()
    while len(Fc) * 3 in used: Fc = np.concatenate([Fc, Fc[:1, [0, 0, 0]]])
    assert len(Fc) * 3 <= 65535, len(Fc) * 3
    out = SP.rebuild(F0, {0: (len(V), Fc, fill_streams(M0, len(V), attrs))})
    return out, dict(nv=len(V), ni=len(Fc) * 3, uv_dist_mm=np.percentile(dist * 1000, [50, 95, 100]).round(1).tolist(), V=V, F=Fc, Yn=np.concatenate(Yns))
if __name__ == '__main__':
    od = sys.argv[1] if len(sys.argv) > 1 else 'out_B'; os.makedirs(od, exist_ok=True)
    TODAS = (('short', None), ('middle', None), ('long', None), ('short', 'guard'), ('middle', 'cortes'), ('short', 'baja'), ('short', 'enrollada'), ('middle', 'caida'), ('short', 'tobillera'), ('middle', 'pantorrilla'), ('middle', 'doblada'), ('middle', 'cuatro'))
    solo = sys.argv[2].split(',') if len(sys.argv) > 2 else None      # medias.py <salida> [baja,enrollada,caida] = solo esas variantes
    for ln, var in [t_ for t_ in TODAS if solo is None or t_[1] in solo]:
        nom = ln + ('_' + var if var else '')
        b, info = build(ln, var); open(os.path.join(od, 'socks_%s.fmdl' % nom), 'wb').write(b)
        print(nom, info['nv'], 'v', info['ni'], 'indices')
        if var == 'guard' and len(PLACA) == 2:
            (Vl, Fl_), (Vr, Fr_) = PLACA['l'], PLACA['r']
            np.savez(os.path.join(od, 'canillera_corta.npz'), V=np.concatenate([Vl, Vr]), F=np.concatenate([Fl_, Fr_ + len(Vl)]), lado=np.concatenate([np.ones(len(Vl)), -np.ones(len(Vr))]))
        print('  caras al derecho (sentido Konami):', caras.arreglar_archivo(os.path.join(od, 'socks_%s.fmdl' % nom)))
        np.savez(os.path.join(od, 'socks_%s_geo.npz' % nom), V=info.pop('V'), F=info.pop('F'), Yn=info.pop('Yn'))   # Yn = alto del anillo antes de ondular los bordes (pliegues_medias.py); print(ln, info)
