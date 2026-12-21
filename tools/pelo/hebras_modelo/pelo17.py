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
def Rs(u):
    _, j_ = KUS.query(u, k=16, workers=-1); return np.median(RSC[j_], axis=1)
# muchas "raices" de la v13 no estaban en el cuero: eran el principio de hebras calcadas de las tarjetas, en el aire dentro del copete
# (hasta 4 cm arriba). Cada raiz va a la piel, en su misma direccion desde el centro.
R0r = np.linalg.norm(r0 - C0, axis=1); dR = R0r - Rs(u0)
mv = (dR > 0.0015) | (dR < -0.004); print('raices llevadas a la piel: %d de %d (estaban hasta %.1f mm afuera)' % (mv.sum(), ns, dR.max() * 1000))
r0 = np.where(mv[:, None], C0 + u0 * (Rs(u0) + 0.0003)[:, None], r0); R0r = np.linalg.norm(r0 - C0, axis=1)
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
    cell = np.where(wTop > 0.5, 0.008, 0.005); key = np.floor(r0 / cell[:, None]).astype(np.int64)
    _, grp = np.unique(key[:, 0] * 1000003 + key[:, 1] * 1009 + key[:, 2] + (wTop > 0.5) * 7, return_inverse=True)
    ng = grp.max() + 1; gc = np.zeros((ng, 3)); np.add.at(gc, grp, r0); gc /= np.bincount(grp, minlength=ng)[:, None]
    gdev = rngM.normal(0, np.radians(7), (ng, 2))
    clump = rngM.uniform(0.15, 0.30, ng) * 0.5 / 0.6                   # grandes: la cuenta de abajo multiplica por 0.6
    cell2 = np.where(wTop > 0.5, 0.0025, 0.0018); key2 = np.floor(r0 / cell2[:, None]).astype(np.int64)
    _, grp2 = np.unique(key2[:, 0] * 1000003 + key2[:, 1] * 1009 + key2[:, 2] + (wTop > 0.5) * 7, return_inverse=True)
    ng2 = grp2.max() + 1; clump2 = rngM.uniform(0.35, 0.60, ng2)
    dn = rngM.normal(0, 1, ns); dn = np.array([dn[i].mean() for i in KR.query_ball_point(r0, 0.015)]); dn /= dn.std()
    stray = (rngM.random(ns) < 0.04) & (u0[:, 2] < 0.45) & (wTop > 0.2)
    cross = (rngM.random(ns) < 0.06) & ~stray
    dirx = dn * np.radians(16 * wTop + 8 * (1 - wTop)) + cross * rngM.normal(0, np.radians(28), ns) + stray * rngM.normal(0, np.radians(35), ns)
    print('mechones: %d grandes, %d chicos; pelos sueltos %d, cruzados %d' % (ng, ng2, stray.sum(), cross.sum()))
wavA = rng.uniform(0.0004, 0.0011, ns) * (0.4 + 0.6 * wTop); wavF = rng.uniform(1.0, 2.2, ns); wavP = rng.uniform(0, 6.283, ns)
flick = front * wTop * rng.uniform(0.0, 1.0, ns) ** 2                  # flequillo: la punta se levanta un poco
droop = rng.uniform(0.25, 0.5, ns) * (0.5 + 0.5 * wTop)
# ---- integrar cada hebra sobre la esfera (radio propio de la raiz + altura h(s)), con la direccion del peinado
NS = 24                                                                 # pasos finos; despues se toman los nodos que tiene la hebra
s = np.linspace(0, 1, NS)
P = np.zeros((ns, NS, 3)); u = u0.copy(); ang = np.zeros(ns)
dev = gdev[grp]
if MECH:
    dev = dev + dirx[:, None]; lift = lift * np.where(stray, rngM.uniform(1.2, 1.6, ns), 1.0); hmax = hmax * np.where(stray, 1.25, 1.0)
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
# ---- rearmar los vertices con los nodos que tiene cada hebra
oV = np.empty_like(V); oN = np.empty_like(N); oT = A['T'].copy()
for i in range(ns):
    a, m = st[i], nn[i]
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[i], axis=0), axis=1))]      # cortar en el largo pedido (el cuero no esferico estira el camino)
    sf = np.linspace(0, min(L[i], arc[-1]), m); Cn = np.stack([np.interp(sf, arc, P[i, :, j]) for j in range(3)], 1)
    Cn[0] = r0[i]
    tgn = np.gradient(Cn, axis=0); tgn = nz(tgn)
    out = nz(Cn - C0)
    hu = nz(np.cross(tgn, out)); X = nz(np.cross(hu, tgn))
    X = np.where(((X * out).sum(1) < 0)[:, None], -X, X)
    hl = hw[a // 2:a // 2 + m][:, None]
    oV[a:a + 2 * m:2] = Cn - hu * hl; oV[a + 1:a + 2 * m:2] = Cn + hu * hl
    oN[a:a + 2 * m:2] = X * 0.876216 - hu * 0.481919; oN[a + 1:a + 2 * m:2] = X * 0.876216 + hu * 0.481919
    oT[a:a + 2 * m:2, :3] = hu; oT[a + 1:a + 2 * m:2, :3] = hu
A['V'], A['N'], A['T'] = oV.astype(V.dtype), oN.astype(N.dtype), oT.astype(A['T'].dtype)
# hebras sueltas que quedaron SOBRE LA FRENTE (raiz aislada, adelante y debajo del nacimiento del pelo): se sacan
KR0 = cKDTree(r0); cnt = np.array([len(x) for x in KR0.query_ball_point(r0, 0.004)])
drop = (cnt <= 3) & (u0[:, 2] > 0.2)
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
