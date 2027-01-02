# (20/12 22:20 local, q6o44g) PELO DE LA CABEZA DEL MESSI ACTUAL (Agustin: "y el pelo?", "las formas siguen sin convencerme del todo y el
# largo", "la cara es el Messi actual", "actualizado a noviembre"). La v13 tenia el copete alto peinado para arriba y atras (Messi 2018-22).
# Messi 2026 (foto de Commons "2026 Lionel Messi (cropped)", lo mas nuevo que hay): costados CORTOS y prolijos (~1 cm, mas corto sobre la
# oreja y en la nuca), arriba 3-4 cm peinado HACIA ADELANTE y hacia su izquierda, flequillo texturado que se levanta un poco sobre la frente
# y cae, poco volumen (sube ~1.5 cm al frente y se aplana hacia la coronilla), remolino atras arriba.
# Se rehace SOLO la forma de cada hebra: misma raiz, misma cantidad de nodos, vertices, caras, ancho, color (UV / UV2) y pesos de hueso.
# La cinta queda con la cara hacia afuera (lado y normal como suave12 / mechon13: N . costado = +-0.48).
# uso: pelo17.py strands_entrada.npz strands_salida.npz
import sys, os, numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox'); import fmdl
A = dict(np.load(sys.argv[1])); V, N, sid = A['V'], A['N'], A['sid']; n = len(sid)
st = np.flatnonzero(np.r_[True, np.diff(sid) != 0]); en = np.r_[st[1:], n]; ns = len(st); nn = (en - st) // 2
rng = np.random.default_rng(1720)
nz = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)
sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
C0 = np.array([0.0, 1.722, 0.065])                                   # centro de la esfera que mejor pasa por las raices (R 9.0 cm)
cen = (V[0::2] + V[1::2]) / 2; hw = np.linalg.norm(V[1::2] - V[0::2], axis=1) / 2
r0 = cen[st // 2]; u0 = nz(r0 - C0)
# piel (cara + cuero cabelludo) para no atravesarla
FF = fmdl.Fmdl('/tmp/mr/orig/face_high.fmdl'); fm = fmdl.meshes(FF)
SP = np.concatenate([fm[i]['pos'] for i in (1, 2, 3)]).astype(np.float64); SN = nz(np.concatenate([fm[i]['nrm'][:, :3] for i in (1, 2, 3)]).astype(np.float64))
SKT = cKDTree(SP)
UP = np.array([0, 1.0, 0]); FW = np.array([0, 0, 1.0]); LF = np.array([1.0, 0, 0])     # LF = su izquierda (mira a +z)
WH = nz(np.array([-0.12, 0.70, -0.70]))                                # remolino: atras arriba, apenas a su derecha
# la cabeza no es una esfera: radio del cuero cabelludo en cada direccion = el de la PIEL de la cabeza (sin las orejas)
SC = SP[(SP[:, 1] > 1.60) & ~((np.abs(SP[:, 0]) > 0.072) & (SP[:, 1] < 1.735))]
KUS = cKDTree(nz(SC - C0)); RSC = np.linalg.norm(SC - C0, axis=1)
def Rs_viejo(u):
    _, j_ = KUS.query(u, k=16, workers=-1); return np.median(RSC[j_], axis=1)
# (21/12 00:30 local, Agustin: "revisar que no quede pelo flotando ni capas por debajo sin pelo") MEDIDO con revisar19.py: 5481 raices
# quedaban de 2 a 6 mm AFUERA de la piel (detras y arriba de la oreja y en la nuca): el radio de arriba es la mediana de 16 vertices
# vecinos de una malla de pocos poligonos y sin la zona de la oreja, y ahi da de mas. Ahora la piel es la malla EXACTA:
# - radio del cuero por direccion = rayo desde el centro contra la piel sin las orejas (tabla de 0.5 grados);
# - cada raiz va al punto mas cercano de esa piel, hundida 0.4 mm (como las de la v13 que estaban bien);
# - despues ninguna hebra queda a menos de 1.2 mm ni a mas de 24 mm de la piel (medido contra los triangulos, no contra vertices).
import trimesh
from scipy.ndimage import distance_transform_edt, map_coordinates
_vs, _fs, _o = [], [], 0
for i_ in (1, 2, 3): _vs.append(fm[i_]['pos'].astype(np.float64)); _fs.append(fm[i_]['faces'] + _o); _o += len(fm[i_]['pos'])
SKM = trimesh.Trimesh(np.concatenate(_vs), np.concatenate(_fs), process=False)
_ev = (np.abs(SKM.vertices[:, 0]) > 0.072) & (SKM.vertices[:, 2] > 0.030) & (SKM.vertices[:, 2] < 0.085) & (SKM.vertices[:, 1] > 1.640) & (SKM.vertices[:, 1] < 1.722)
SKH = trimesh.Trimesh(SKM.vertices, SKM.faces[~_ev[SKM.faces].any(1)], process=False)          # sin las orejas
def skin_out(M, Q):
    """punto mas cercano de la malla M, distancia con signo (+ afuera) y normal hacia afuera"""
    c, d, tri = trimesh.proximity.closest_point(M, Q); nf = M.face_normals[tri]
    nf = np.where(((M.triangles_center[tri] - C0) * nf).sum(1)[:, None] < 0, -nf, nf)
    return c, ((Q - c) * nf).sum(1), nf
_la = np.radians(np.arange(-90, 90.01, 0.5)); _lo = np.radians(np.arange(-180, 180.01, 0.5)); _LA, _LO = np.meshgrid(_la, _lo, indexing='ij')
_U = np.stack([np.sin(_LO) * np.cos(_LA), np.sin(_LA), -np.cos(_LO) * np.cos(_LA)], -1).reshape(-1, 3)      # costura adelante (sin pelo)
_loc, _ir, _ = SKH.ray.intersects_location(np.tile(C0, (len(_U), 1)), _U, multiple_hits=True)
_dh = np.linalg.norm(_loc - C0, axis=1); _R = np.zeros(len(_U)); np.maximum.at(_R, _ir, np.where(_dh < 0.16, _dh, 0)); _R = _R.reshape(_LA.shape)
_j = distance_transform_edt(_R <= 0, return_distances=False, return_indices=True); RGRID = _R[_j[0], _j[1]]      # agujeros (oreja, cuello): el vecino
# (21/12) la piel de la cabeza es de pocos poligonos (caras planas de ~1 cm atras): las hebras seguian ese radio y el peinado quedaba
# FACETADO (tejas con bordes oscuros atras y en la nuca). El radio que siguen las capas se suaviza (~4 grados = ~6 mm); que no entren
# en la piel lo siguen asegurando la raiz en la piel exacta y el empuje de abajo (1.2 mm contra los triangulos).
from scipy.ndimage import gaussian_filter1d
for _i, _a in enumerate(_la): RGRID[_i] = gaussian_filter1d(RGRID[_i], min(8.0 / max(np.cos(_a), 0.04), 300.0), mode='wrap')
RGRID = gaussian_filter1d(RGRID, 8.0, axis=0, mode='nearest')
def Rs(u):
    la = np.degrees(np.arcsin(np.clip(u[..., 1], -1, 1))); lo = np.degrees(np.arctan2(u[..., 0], -u[..., 2]))
    return map_coordinates(RGRID, [(la.ravel() + 90) * 2, (lo.ravel() + 180) * 2], order=1, mode='nearest').reshape(la.shape)
# muchas "raices" de la v13 no estaban en el cuero: eran el principio de hebras calcadas de las tarjetas, en el aire dentro del copete
# (hasta 4 cm arriba). Cada raiz va a la piel, en su misma direccion desde el centro.
R0r = np.linalg.norm(r0 - C0, axis=1); dR = R0r - Rs_viejo(u0)
mv = (dR > 0.0015) | (dR < -0.004); print('raices llevadas a la piel: %d de %d (estaban hasta %.1f mm afuera)' % (mv.sum(), ns, dR.max() * 1000))
r0 = np.where(mv[:, None], C0 + u0 * (Rs_viejo(u0) + 0.0003)[:, None], r0); R0r = np.linalg.norm(r0 - C0, axis=1)
_c, _d, _n = skin_out(SKH, r0); _fix = np.abs(_d + 0.0004) > 0.0006
print('raices llevadas a la piel exacta: %d (estaban de %.1f a %.1f mm de la piel)' % (_fix.sum(), _d.min() * 1000, _d.max() * 1000))
r0 = np.where(_fix[:, None], _c - 0.0004 * _n, r0); u0 = nz(r0 - C0); R0r = np.linalg.norm(r0 - C0, axis=1)
dR0 = R0r - Rs(u0)
# ---- zonas por raiz
ny = u0[:, 1]; nzf = u0[:, 2]
wTop = sm(0.30, 0.62, ny)                                              # arriba .. costado
front = sm(0.15, 0.55, nzf)                                            # hacia la frente
crown = sm(-0.15, -0.55, nzf) * wTop                                   # coronilla
backL = sm(-0.30, -0.70, nzf) * (1 - wTop)                             # nuca / atras abajo
low = sm(0.25, -0.25, ny)                                              # bajo (sobre la oreja, nuca)
# ruido suave por zona (mechones de largo parecido: ~1 cm)
KR = cKDTree(r0); pn = rng.normal(0, 1, ns); pn = np.array([pn[i].mean() for i in KR.query_ball_point(r0, 0.008)]); pn /= pn.std()
Ltop = (0.030 + 0.010 * front - 0.006 * crown) * (1 + 0.06 * pn)
Lsid = (0.0165 - 0.0070 * low) * (1 + 0.06 * pn)
L = (wTop * Ltop + (1 - wTop) * Lsid) * (1 - 0.15 * backL) * rng.uniform(0.85, 1.15, ns)
L = np.minimum(L, (nn - 1) * 0.011 + 0.003)                           # una hebra de pocos nodos no puede ser larga (quedaria quebrada)
hmax = (wTop * (0.0125 + 0.0105 * front - 0.0045 * crown) + (1 - wTop) * (0.0045 - 0.0017 * low)) * np.sqrt(rng.uniform(0.15, 1.0, ns))   # capas (mas hebras afuera: la superficie del peinado queda llena); al frente ~1.6 cm
lift = np.radians(wTop * (28 + 36 * front) + (1 - wTop) * 12) * rng.uniform(0.8, 1.2, ns)          # el flequillo nace mas parado y despues va hacia adelante
# ---- direccion del peinado (tangente al cuero cabelludo) en un punto de la esfera
def flow(u, wt, fr):
    fz = sm(0.35, 0.75, u[..., 2:3])                                   # al frente el flequillo barre hacia su izquierda (no cae sobre la frente)
    dT = (1 - fz) * (FW + 0.42 * LF) + fz * (0.35 * FW + 0.9 * LF + 0.25 * UP)
    t_top = nz(dT - u * (dT * u).sum(-1, keepdims=True) + 1e-9)
    aw = u - WH; aw = aw - u * (aw * u).sum(-1, keepdims=True); aw = nz(aw + 1e-9)          # lejos del remolino
    t_cr = aw
    t_sd = nz((-UP - 0.25 * FW) - u * ((-UP - 0.25 * FW) * u).sum(-1, keepdims=True) + 1e-9)
    wc = sm(-0.05, -0.45, u[..., 2:3]) * wt[..., None]
    t = (wt[..., None] * ((1 - wc) * t_top + wc * t_cr) + (1 - wt[..., None]) * t_sd)
    return nz(t - u * (t * u).sum(-1, keepdims=True) + 1e-9)
# ---- mechones de ~4 mm arriba / 2.5 mm a los costados: guia = la del centro de la celda; las puntas se juntan
cell = np.where(wTop > 0.5, 0.004, 0.0025); key = np.floor(r0 / cell[:, None]).astype(np.int64)
_, grp = np.unique(key[:, 0] * 1000003 + key[:, 1] * 1009 + key[:, 2] + (wTop > 0.5) * 7, return_inverse=True)
ng = grp.max() + 1; gc = np.zeros((ng, 3)); np.add.at(gc, grp, r0); gc /= np.bincount(grp, minlength=ng)[:, None]
gdev = rng.normal(0, np.radians(9), (ng, 2))                           # cada mechon un poco para su lado
clump = rng.uniform(0.15, 0.35, ng)
MECH = os.environ.get('MECH', '0') == '1'
if MECH:
    # (21/12 00:07 local, Agustin: "encuentra un equilibrio entre mechones marcados con hebras y pelos sueltos. para que la fisica se sienta
    # real no siempre el pelo se peina para un lado. no se separa tanto") como el "clump" de dos niveles de Houdini / XGen:
    # - mechones GRANDES (8 mm arriba, 5 mm costados) que apenas se juntan y mechones CHICOS (2.5 / 1.8 mm) que se juntan en la punta:
    #   se ve el mechon con sus hebras pero sin huecos grandes entre mechones.
    # - la direccion del peinado cambia de a zonas (ruido suave de ~1.5 cm, +-16 grados arriba, +-8 a los costados) y un 6 % de hebras
    #   cruza a otro lado: no todo va para el mismo lado.
    # - 4 % de PELOS SUELTOS (no en la frente): sin mechon, mas parados, con mas onda y para cualquier lado.
    rngM = np.random.default_rng(1919)
    # (21/12) los mechones eran CUBOS de una grilla (celdas de 8 / 5 mm alineadas a los ejes) con un desvio distinto por celda: como el
    # brillo del pelo depende de la direccion de la hebra, cada celda se iluminaba distinto y atras / en la nuca se veian tejas cuadradas.
    # Ahora son celdas de Voronoi (semillas al azar entre las raices, cada raiz va a la semilla mas cercana): bordes irregulares como en
    # un peinado real, y el desvio propio de cada mechon es chico (3.5 grados); la variacion grande la da el ruido suave dn.
    _dens = np.array([len(x) for x in KR.query_ball_point(r0, 0.004)]) / (np.pi * 0.004 ** 2)
    def _voronoi(csz, seed):
        rr = np.random.default_rng(seed); sd = np.flatnonzero(rr.random(ns) < 1.0 / np.maximum(_dens * csz ** 2, 1.0))
        _, g = cKDTree(r0[sd]).query(r0 + rr.normal(0, 0.15, (ns, 3)) * csz[:, None] * 0, workers=-1)
        _, g = np.unique(g, return_inverse=True); return g
    grp = _voronoi(0.005 + 0.003 * wTop, 2101)
    ng = grp.max() + 1; gc = np.zeros((ng, 3)); np.add.at(gc, grp, r0); gc /= np.bincount(grp, minlength=ng)[:, None]
    gdev = rngM.normal(0, np.radians(3.5), (ng, 2))
    clump = rngM.uniform(0.15, 0.30, ng) * 0.5 / 0.6                   # grandes: la cuenta de abajo multiplica por 0.6
    grp2 = _voronoi(0.0018 + 0.0007 * wTop, 2102)
    ng2 = grp2.max() + 1; clump2 = rngM.uniform(0.35, 0.60, ng2)
    dn = rngM.normal(0, 1, ns); dn = np.array([dn[i].mean() for i in KR.query_ball_point(r0, 0.015)]); dn /= dn.std()
    stray = (rngM.random(ns) < 0.04) & (u0[:, 2] < 0.45) & (wTop > 0.2)
    cross = (rngM.random(ns) < 0.06) & ~stray
    dirx = dn * np.radians(16 * wTop + 8 * (1 - wTop)) + cross * rngM.normal(0, np.radians(28), ns) + stray * rngM.normal(0, np.radians(35), ns)
    print('mechones: %d grandes, %d chicos; pelos sueltos %d, cruzados %d' % (ng, ng2, stray.sum(), cross.sum()))
    # (21/12, "ni capas por debajo sin pelo") revisar19.py encontro 38-58 celdas con 4 a 17 mm de AIRE debajo del copete de adelante: la
    # altura de cada hebra iba de 0.39 a 1 del maximo (raiz cuadrada de 0.15..1) y ninguna viajaba cerca del cuero. Ahora 0.03..1 con mas
    # hebras abajo (potencia 0.75): debajo del copete hay pelo acostado, como en un peinado real.
    hbase = wTop * (0.0125 + 0.0105 * front - 0.0045 * crown) + (1 - wTop) * (0.0045 - 0.0017 * low)
    hmax = hbase * rngM.uniform(0.03, 1.0, ns) ** 0.75
wavA = rng.uniform(0.0004, 0.0011, ns) * (0.4 + 0.6 * wTop); wavF = rng.uniform(1.0, 2.2, ns); wavP = rng.uniform(0, 6.283, ns)
flick = front * wTop * rng.uniform(0.0, 1.0, ns) ** 2                  # flequillo: la punta se levanta un poco
droop = rng.uniform(0.25, 0.5, ns) * (0.5 + 0.5 * wTop)
if MECH:
    # (21/12) TEJAS ATRAS: las hebras de la coronilla (salen del remolino hacia atras y abajo) terminaban todas a la misma distancia y con la
    # punta levantada: sobre el pelo corto de atras quedaba un ESCALON con borde recto (brillo arriba, sombra abajo) que se veia como tejas.
    # Ahora el largo de la coronilla varia mas (x0.6..1.35) y la punta se acuesta sobre el pelo de abajo.
    _ck = sm(0.15, 0.5, crown)
    L = L * np.where(_ck > 0, np.clip(rngM.lognormal(0.0, 0.22, ns), 0.6, 1.35) ** _ck, 1.0)
    droop = np.minimum(droop + 0.40 * _ck, 0.9)
# ---- integrar cada hebra sobre la esfera (radio propio de la raiz + altura h(s)), con la direccion del peinado
NS = 24                                                                 # pasos finos; despues se toman los nodos que tiene la hebra
s = np.linspace(0, 1, NS)
P = np.zeros((ns, NS, 3)); u = u0.copy(); ang = np.zeros(ns)
dev = gdev[grp]
if MECH:
    dev = dev + dirx[:, None]; lift = lift * np.where(stray, rngM.uniform(1.15, 1.4, ns), 1.0); hmax = hmax * np.where(stray, 1.12, 1.0)
    lift = np.minimum(lift, np.radians(75))                            # un suelto del frente pasaba de 90 grados: tan < 0 y la hebra se iba al infinito
for k in range(NS):
    sk = s[k]
    h = hmax * (1 - np.exp(-sk * L * np.tan(lift) / np.maximum(hmax, 1e-4))) * (1 - droop * sm(0.55, 1.0, sk)) + flick * 0.003 * sm(0.6, 1.0, sk)   # punta peinada: se apoya sobre las de abajo
    Rk = Rs(u) + dR0 * (1 - sk); P[:, k] = C0 + u * (Rk + h)[:, None]
    if k == NS - 1: break
    t = flow(u, wTop, front)
    b = np.cross(u, t)
    t = nz(t * np.cos(dev[:, :1]) + b * np.sin(dev[:, :1]))             # desvio del mechon
    ds = L / (NS - 1); u = nz(u + t * (ds / (Rk + h))[:, None])
# mechones: acercar cada hebra a la guia de su celda de la raiz (0) a la punta (clump)
G = np.zeros((ng, NS, 3)); np.add.at(G, grp, P); G /= np.bincount(grp, minlength=ng)[:, None, None]
off0 = r0 - gc[grp]; Pg = G[grp] + off0[:, None, :]                    # la guia corrida a esta raiz
if not MECH:
    P = P + (Pg - P) * (clump[grp][:, None] * s[None] ** 1.3)[..., None] * 0.6
else:
    kS = np.where(stray, 0.0, 1.0)[:, None]                             # los sueltos no entran en ningun mechon
    P = P + (Pg - P) * (kS * clump[grp][:, None] * s[None] ** 1.6)[..., None] * 0.6
    G2 = np.zeros((ng2, NS, 3)); np.add.at(G2, grp2, P); G2 /= np.bincount(grp2, minlength=ng2)[:, None, None]
    gc2 = np.zeros((ng2, 3)); np.add.at(gc2, grp2, r0); gc2 /= np.bincount(grp2, minlength=ng2)[:, None]
    Pg2 = G2[grp2] + (r0 - gc2[grp2])[:, None, :]
    P = P + (Pg2 - P) * (kS * clump2[grp2][:, None] * s[None] ** 1.4)[..., None] * 0.7
    wavA = wavA * np.where(stray, 2.5, 1.0)
# onda propia (0 en la raiz)
tg = np.gradient(P, axis=1); tg = nz(tg); e1 = nz(np.cross(tg, (P - C0))); e2 = np.cross(tg, e1)
ph = 6.283 * wavF[:, None] * s[None] * (L[:, None] / 0.015) + wavP[:, None]
P = P + (wavA[:, None] * s[None] ** 1.2)[..., None] * (np.sin(ph)[..., None] * e1 + 0.5 * np.cos(1.3 * ph)[..., None] * e2)
# no atravesar la piel: al menos 1.2 mm por fuera (la raiz queda donde estaba)
for it in range(3):
    Q = P[:, 1:].reshape(-1, 3); _, ki = SKT.query(Q, workers=-1); d = ((Q - SP[ki]) * SN[ki]).sum(1)
    near = np.linalg.norm(Q - SP[ki], axis=1) < 0.012
    push = np.where(near & (d > -0.004), np.minimum(np.maximum(0.0012 - d, 0), 0.004), 0)[:, None] * SN[ki]; P[:, 1:] = (Q + push).reshape(ns, NS - 1, 3)   # solo cerca de la superficie
# (21/12) contra la piel EXACTA: nada a menos de 1.2 mm (salvo el arranque, que sale de la raiz hundida) ni a mas de 24 mm
for it in range(3):
    Q = P[:, 1:].reshape(-1, 3); c_, d_, n_ = skin_out(SKM, Q)
    lo_ = np.tile(np.minimum(0.0012, s[1:] * L[:, None].max() * 0 + 0.0012 * np.minimum(s[1:] * 8, 1.0))[None], (ns, 1)).reshape(-1)   # sube en el primer octavo de la hebra
    mv_ = np.clip(lo_ - d_, 0, 0.012) - np.clip(d_ - 0.024, 0, None)
    P[:, 1:] = (Q + mv_[:, None] * n_).reshape(ns, NS - 1, 3)
print('altura sobre la piel despues: min %.2f  p50 %.1f  max %.1f mm' % (d_.min() * 1000, np.median(d_) * 1000, d_.max() * 1000))
# ---- rearmar los vertices
# (21/12) MAS NODOS EN LAS HEBRAS CORTAS: atras y en la nuca habia hebras de 12-17 mm con 3-5 nodos (tramos rectos de 4-6 mm). Un tramo
# recto brilla como un espejo y los quiebres de las hebras vecinas caen a la misma altura: se veian TEJAS con brillo y un borde recto
# (tambien con la luz vieja). Ahora cada hebra tiene tramos de 3 mm como maximo (hasta 14 nodos): ~1.37 veces los vertices del pelo de
# la cabeza (+~180 mil, unos 10 MB). UV / UV2 / ancho se interpolan a lo largo de la hebra; pesos de hueso y numero de hebra se copian.
TRAMO = float(os.environ.get('TRAMO', '0.003'))
Lf = np.array([min(L[i], np.linalg.norm(np.diff(P[i], axis=0), axis=1).sum()) for i in range(ns)])
mN = np.maximum(nn, np.minimum(np.ceil(Lf / TRAMO).astype(int) + 1, 14)) if TRAMO > 0 else nn.copy()
nv = int(2 * mN.sum()); stN = np.r_[0, np.cumsum(2 * mN)[:-1]].astype(np.int64)
oV = np.empty((nv, 3)); oN = np.empty((nv, 3)); oT = np.ones((nv, 4)); oUV = np.empty((nv, 2), A['UV'].dtype); oUV2 = np.empty((nv, 2), A['UV2'].dtype)
oW = np.empty((nv, A['W'].shape[1]), A['W'].dtype); osid = np.empty(nv, A['sid'].dtype); oF = []
for i in range(ns):
    a, m0, b, m = st[i], nn[i], stN[i], mN[i]
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[i], axis=0), axis=1))]      # cortar en el largo pedido (el cuero no esferico estira el camino)
    sf = np.linspace(0, min(L[i], arc[-1]), m); Cn = np.stack([np.interp(sf, arc, P[i, :, j]) for j in range(3)], 1)
    Cn[0] = r0[i]
    tgn = np.gradient(Cn, axis=0); tgn = nz(tgn)
    out = nz(Cn - C0)
    hu = nz(np.cross(tgn, out)); X = nz(np.cross(hu, tgn))
    X = np.where(((X * out).sum(1) < 0)[:, None], -X, X)
    t0 = np.linspace(0, 1, m0); t1 = np.linspace(0, 1, m)
    hl = np.interp(t1, t0, hw[a // 2:a // 2 + m0])[:, None]
    oV[b:b + 2 * m:2] = Cn - hu * hl; oV[b + 1:b + 2 * m:2] = Cn + hu * hl
    oN[b:b + 2 * m:2] = X * 0.876216 - hu * 0.481919; oN[b + 1:b + 2 * m:2] = X * 0.876216 + hu * 0.481919
    oT[b:b + 2 * m:2, :3] = hu; oT[b + 1:b + 2 * m:2, :3] = hu
    for sd in (0, 1):
        for j in (0, 1):
            oUV[b + sd:b + 2 * m:2, j] = np.interp(t1, t0, A['UV'][a + sd:a + 2 * m0:2, j]); oUV2[b + sd:b + 2 * m:2, j] = np.interp(t1, t0, A['UV2'][a + sd:a + 2 * m0:2, j])
    oW[b:b + 2 * m] = A['W'][a]; osid[b:b + 2 * m] = A['sid'][a]
    k_ = b + 2 * np.arange(m - 1); oF.append(np.stack([k_, k_ + 2, k_ + 1, k_ + 1, k_ + 2, k_ + 3], 1).reshape(-1, 3))
A['V'], A['N'], A['T'], A['UV'], A['UV2'], A['W'], A['sid'], A['F'] = oV.astype(V.dtype), oN.astype(N.dtype), oT.astype(A['T'].dtype), oUV, oUV2, oW, osid, np.concatenate(oF).astype(A['F'].dtype)
print('nodos de la cabeza: %d -> %d (tramo maximo %.1f mm)' % (nn.sum(), mN.sum(), TRAMO * 1000))
nn = mN; st = stN; en = st + 2 * mN; n = nv
# (21/12) entre dos nodos la hebra es recta: en una hebra de pocos nodos la cuerda cortaba la curva de la frente (hasta 3 mm adentro).
# Se mide el medio de cada tramo y, si queda adentro, se corren afuera los dos nodos del tramo (no la raiz).
_s2v = np.repeat(np.arange(ns), nn)
for it in range(3):
    _cn = (oV[0::2] + oV[1::2]) / 2; _same = _s2v[1:] == _s2v[:-1]; _mid = (_cn[1:] + _cn[:-1]) / 2
    _same[np.r_[0, np.cumsum(nn)[:-1]]] = False                     # el tramo que sale de la raiz hundida no cuenta
    _, _dm, _nm = skin_out(SKM, _mid[_same]); _def = np.clip(0.0008 - _dm, 0, 0.004)
    if (_def > 0).sum() == 0: break
    _sh = np.zeros_like(_cn); _jj = np.flatnonzero(_same)
    np.add.at(_sh, _jj, _def[:, None] * _nm); np.add.at(_sh, _jj + 1, _def[:, None] * _nm)
    _sh[np.r_[0, np.cumsum(nn)[:-1]]] = 0                                # la raiz queda
    oV[0::2] += _sh; oV[1::2] += _sh
    print('tramos que cortaban la piel corregidos: %d (el peor %.1f mm)' % ((_def > 0).sum(), _def.max() * 1000))
A['V'] = oV.astype(V.dtype)
if os.environ.get('DBG'): np.savez('/tmp/ds/dbg_p.npz', P=P, L=L, r0=r0, nn=nn, st=st, oV=oV, isnan=np.isnan(P).any((1,2)))
# hebras sueltas que quedaron SOBRE LA FRENTE (raiz aislada, adelante y debajo del nacimiento del pelo): se sacan
KR0 = cKDTree(r0); cnt = np.array([len(x) for x in KR0.query_ball_point(r0, 0.004)])
drop = (cnt <= 3) & (u0[:, 2] > 0.2)
# (21/12) y las que quedarian flotando: raiz a mas de 1 mm de la piel, o un nodo a mas de 5.5 mm de cualquier otra hebra (pelo solo en el aire)
_cn = (oV[0::2] + oV[1::2]) / 2; _s2 = np.repeat(np.arange(ns), nn); _, _dr, _ = skin_out(SKM, r0)
_dd, _ii = cKDTree(_cn).query(_cn, k=24, workers=-1); _dd = np.where(_s2[_ii] != _s2[:, None], _dd, 1e9)
_lone = np.zeros(ns, bool); _lone[np.unique(_s2[_dd.min(1) > 0.0055])] = True
print('hebras flotando sacadas: raiz fuera de la piel %d, solas en el aire %d' % ((_dr > 0.001).sum(), _lone.sum()))
drop |= (_dr > 0.001) | _lone
if drop.any():
    kv = np.ones(n, bool)
    for i in np.flatnonzero(drop): kv[st[i]:en[i]] = False
    remap = np.cumsum(kv) - 1; F = A['F']; F = F[kv[F].all(1)]; A['F'] = remap[F]
    for k in ('V', 'N', 'T', 'UV', 'UV2', 'W', 'sid'): A[k] = A[k][kv]
    A['cid'] = A['cid'][~drop]
    keep = ~drop; st_old, en_old = st, en
    print('hebras sueltas sobre la frente sacadas: %d' % drop.sum())
    sid2 = np.cumsum(np.r_[True, np.diff(A['sid']) != 0]) - 1; A['sid'] = sid2.astype(A['sid'].dtype)   # numeracion seguida
    oV = A['V']; n2 = len(sid2)
    st = np.flatnonzero(np.r_[True, np.diff(sid2) != 0]); en = np.r_[st[1:], n2]
    r0, u0, wTop, front, crown, backL = r0[keep], u0[keep], wTop[keep], front[keep], crown[keep], backL[keep]
np.savez(sys.argv[2], **A)
cn2 = (oV[0::2] + oV[1::2]) / 2; tip = cn2[(en - 2) // 2]
Ln = np.array([np.linalg.norm(np.diff(cn2[a // 2:b // 2], axis=0), axis=1).sum() for a, b in zip(st, en)])
for nm, mk in (('arriba adelante', (wTop > 0.6) & (front > 0.5)), ('arriba medio', (wTop > 0.6) & (front <= 0.5) & (crown < 0.3)), ('coronilla', crown >= 0.3), ('costados', wTop < 0.3), ('atras abajo', backL > 0.5)):
    print('%-16s %5d  largo p10/50/90 %4.1f %4.1f %4.1f mm  altura de la punta sobre la raiz p50 %4.1f mm' % (nm, mk.sum(), *np.percentile(Ln[mk], [10, 50, 90]) * 1000, np.median(((tip - r0) * u0).sum(1)[mk]) * 1000))
print('guardado', sys.argv[2])
