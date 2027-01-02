# (15/12 q6o44g) PELO DE MESSI v9: HEBRAS QUE NACEN DEL CUERO CABELLUDO. Agustin: "le falta pelo abajo de este o no se conecta este pelo
# con la cabeza del todo", "quiero que las hebras nascan desde la cabeza y que cubran los espacios que faltan", "detalles de hebras con la
# punta mas corta", "pelo con grosor real por zonas", "como lo hacen otros juegos".
# MEDIDO: las hebras calcadas de las tarjetas forman una cascara de 2-3 mm de espesor que flota ~9 mm (mediana) sobre el craneo del
# modelo de la cara; lo que tapaba ese hueco era el casquete pintado (malla 1), que la v6 saco. Sin casquete se ve a traves.
# Como en los grooms de otros motores (raiz sobre la malla del cuero cabelludo, hebras guia + hebras hijas, ancho de raiz a punta,
# largo distinto por hebra):
#   1. RAIZ: cada hebra larga baja hasta el craneo con una curva (sale derecha de la piel y dobla hacia el peinado).
#   2. CAPA DE ABAJO: hebras nuevas que nacen del craneo en la zona con pelo, suben hasta la cascara y siguen la direccion del peinado.
#   3. PUNTAS segun la zona: pelo largo de arriba afinado al 12 % y con largos desparejos; costados y nuca (maquina) con punta recta.
#   4. GROSOR POR ZONA: fibra entera arriba y en la coronilla, mas fina en los costados, sienes y nuca, +-12 % al azar por hebra.
#   5. PELOS NUEVOS: hebras cortas y finas (crecimiento nuevo) que se despegan del peinado.
# Solo toca hebras largas (pelo de la cabeza). Uso: python3 raiz6.py entrada.npz salida.npz [hebras de abajo = 9000]
import sys, numpy as np, trimesh
from scipy.spatial import cKDTree
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox'); import fmdl
src, dst = sys.argv[1], sys.argv[2]; NUND = int(sys.argv[3]) if len(sys.argv) > 3 else 9000; LMIN = 0.012
import os; WK = float(os.environ.get('PES_ANCHO', '0.72'))      # ancho de la cinta de cada hebra larga contra la v7 (0.45 mm de mediana -> 0.32)
rng = np.random.default_rng(751109); nz = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)
sm = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
O = '/tmp/mr/orig/'; fm = fmdl.meshes(fmdl.Fmdl(O + 'face_high.fmdl')); hm = fmdl.meshes(fmdl.Fmdl(O + 'hair_high.fmdl'))
HV = np.concatenate([fm[i]['pos'] for i in (1, 2, 3)]).astype(np.float64); o = 0; HFc = []
for i in (1, 2, 3): HFc.append(fm[i]['faces'] + o); o += fm[i]['nvert']
head = trimesh.Trimesh(HV, np.concatenate(HFc), process=False)
D = dict(np.load(src)); V = D['V']; sid = D['sid']; F = D['F']
st = np.flatnonzero(np.r_[True, np.diff(sid) != 0]); en = np.r_[st[1:], len(sid)]; ns = len(st)
fs = sid[F[:, 0]]; fst = np.searchsorted(fs, sid[st])
flip = (F[fst, 1] - F[fst, 0]) != 1                                      # sentido de las caras de cada hebra (se conserva)
P = (V[0::2] + V[1::2]) * 0.5; HW = (V[1::2] - V[0::2]) * 0.5; a = st // 2; b = en // 2
LEN = np.array([np.linalg.norm(np.diff(P[i:j], axis=0), axis=1).sum() for i, j in zip(a, b)]); largo = LEN > LMIN
# ---- cuero cabelludo con pelo: puntos del casquete viejo llevados al craneo (solo donde hay hebras largas cerca)
cap = hm[1]; cp = cap['pos'].astype(np.float64); cf = cap['faces']; ar = 0.5 * np.linalg.norm(np.cross(cp[cf[:, 1]] - cp[cf[:, 0]], cp[cf[:, 2]] - cp[cf[:, 0]]), axis=1)
t = rng.choice(len(cf), 60000, p=ar / ar.sum()); u = rng.random((60000, 2)); m = u.sum(1) > 1; u[m] = 1 - u[m]
cs = cp[cf[t, 0]] + (cp[cf[t, 1]] - cp[cf[t, 0]]) * u[:, :1] + (cp[cf[t, 2]] - cp[cf[t, 0]]) * u[:, 1:]
nodL = np.concatenate([np.arange(i, j) for i, j, l in zip(a, b, largo) if l]); KN = cKDTree(P[nodL])
dn, _ = KN.query(cs); cs = cs[dn < 0.012]
Q, dq, tq = trimesh.proximity.closest_point(head, cs); ok = dq < 0.018; Q = Q[ok]; QN = head.face_normals[tq[ok]]; cs = cs[ok]
QN = np.where(((cs - Q) * QN).sum(1, keepdims=True) < 0, -QN, QN)       # normal hacia afuera (hacia el pelo)
bad = np.linalg.norm(cs - Q, axis=1) < 1e-5; QN[bad] = nz(Q[bad] - np.array([0, 1.72, 0.06]))
# (2a vuelta, Agustin 11:50: "en la frente ... el pelo nace de un lugar donde no deberia") LINEA REAL DEL PELO: el casquete baja mas que el pelo
# pintado en la cara y habia raices sobre la frente. Solo vale el craneo donde la textura de la cara (face_bsm_alp) tiene pelo pintado.
import cv2; from PIL import Image
HUV = np.concatenate([fm[i]['uv'] for i in (1, 2, 3)]).astype(np.float64); HF_ = np.concatenate(HFc)
tex = np.array(Image.open(O + 'face_bsm_alp.png'))[..., :3].astype(np.float32); TS = tex.shape[0]; Lm = tex @ np.array([0.299, 0.587, 0.114], np.float32)
skin = cv2.GaussianBlur(np.where(Lm > 110, Lm, np.nan_to_num(np.median(Lm[Lm > 110]))), (0, 0), 60)
dens = cv2.GaussianBlur(np.clip((skin - Lm) / (0.42 * skin), 0, 1), (0, 0), 3.0)                 # igual que fill.py: cuanto pelo pintado hay
bq = trimesh.triangles.points_to_barycentric(HV[HF_[tq[ok]]], Q); uq = (HUV[HF_[tq[ok]]] * bq[..., None]).sum(1)
pq = np.clip((uq * TS).astype(int), 0, TS - 1); dQ = dens[pq[:, 1], pq[:, 0]]; keep = dQ > float(os.environ.get('PES_LINEA', '0.5'))
print('cuero cabelludo: %d puntos, %d con pelo pintado en la cara (los demas, frente / sien / nuca pelada, no dan raiz)' % (len(Q), keep.sum()))
np.savez('/tmp/mr/v9/q.npz', Q=Q, d=dQ)
if (~keep).any():                                                        # margen: nada nace a menos de 3 mm de la piel pelada
    dm, _ = cKDTree(Q[~keep]).query(Q); keep &= dm > 0.003
Q = Q[keep]; QN = QN[keep]
KQ = cKDTree(Q); print('cuero cabelludo con pelo: %d puntos' % len(Q))
def zona(p):                                                             # grosor de la fibra segun la zona (1 = fibra entera)
    y = p[..., 1]; z = p[..., 2]
    k = 0.70 + 0.30 * sm((y - 1.715) / 0.075)                            # costados y sienes mas finos, arriba y coronilla enteros
    return k * (1.0 - 0.10 * sm((0.0 - z) / 0.03) * sm((1.74 - y) / 0.04))   # nuca: la mas fina
def perfil(s, s0, tip=0.06):                                             # ancho de raiz a punta: raiz 0.85, entero, y desde s0 baja hasta "tip"
    return np.where(s < s0, 0.85 + 0.15 * np.clip(s / 0.15, 0, 1), 1.0 - (1.0 - tip) * (np.clip(s - s0, 0, 1) / (1 - s0)) ** 1.3)
# (2a vuelta, Agustin 11:48: "algunas puntas no le convencen para ciertas partes del pelo") PUNTA SEGUN LA ZONA Y EL LARGO: el pelo corto de
# los costados y la nuca esta cortado a maquina = punta recta (queda al 55 % del ancho y recien se afina en el ultimo cuarto, sin acortar);
# solo el pelo largo de arriba (tijera, puntas gastadas) se afina de verdad (al 12 %) y tiene largos desparejos.
def punta(zk, L):                                                        # 0 = punta recta de maquina .. 1 = punta fina de pelo largo
    return float(sm((zk - 0.78) / 0.18) * sm((L - 0.016) / 0.014))
out = {k: [] for k in ('V', 'N', 'T', 'UV', 'UV2', 'W', 'sid')}; FF = []; nv = 0; nid = 0; stat = dict(raiz=0, corta=0, nodos=0)
def emit(p, hw, rows, fl):                                               # p, hw: nodos; rows: fila (vertice izquierdo) de donde copia cada nodo
    global nv, nid
    n = len(p); out['V'].append(np.stack([p - hw, p + hw], 1).reshape(-1, 3)); ix = np.stack([rows, rows + 1], 1).reshape(-1)
    for k in ('N', 'T', 'UV', 'UV2', 'W'): out[k].append(D[k][ix])
    out['sid'].append(np.full(2 * n, nid)); i0 = nv + 2 * np.arange(n - 1)[:, None]; f = np.concatenate([i0 + [0, 1, 2], i0 + [1, 3, 2]])
    FF.append(f[:, [0, 2, 1]] if fl else f); nv += 2 * n; nid += 1
arc = lambda p: np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
ROOT = np.zeros((ns, 3)); TAN = np.zeros((ns, 3))
for i in range(ns):
    p = P[a[i]:b[i]].copy(); hw = HW[a[i]:b[i]].copy(); rows = np.arange(st[i], en[i], 2); ROOT[i] = p[0]; TAN[i] = nz(p[-1] - p[0])
    if not largo[i] and p[0][1] < 1.70: emit(p, hw, rows, flip[i]); continue          # barba, patillas bajas, cejas: como estan
    d = arc(p); s = d / d[-1]
    pk = punta(zona(p[0]), d[-1])
    if largo[i] and rng.random() < 0.34 * pk:                                              # punta mas corta: se corta entre el 6 y el 22 % del largo
        cut = 1 - rng.uniform(0.06, 0.22); k = max(3, int(np.searchsorted(s, cut)) + 1)
        if k < len(p): p = p[:k]; hw = hw[:k]; rows = rows[:k]; d = d[:k]; s = d / d[-1]; stat['corta'] += 1
    base = np.median(np.linalg.norm(hw, axis=1)[(s > 0.2) & (s < 0.7)]) if ((s > 0.2) & (s < 0.7)).any() else np.linalg.norm(hw, axis=1).max()
    dq_, qi = KQ.query(p[0]); r0 = Q[qi] - QN[qi] * 0.0004; dd = np.linalg.norm(p[0] - r0); kz = zona(r0) * rng.uniform(0.88, 1.12)
    if 0.0008 < dd < 0.035:                                              # baja hasta el craneo: sale derecha de la piel y dobla hacia el peinado
        t0 = nz(p[1] - p[0]); c1 = r0 + QN[qi] * 0.5 * dd; c2 = p[0] - t0 * 0.35 * dd; kk = 1 if dd < 0.006 else 2
        tt = (np.arange(kk) / kk)[:, None]; ext = (1 - tt) ** 3 * r0 + 3 * (1 - tt) ** 2 * tt * c1 + 3 * (1 - tt) * tt ** 2 * c2 + tt ** 3 * p[0]
        p = np.vstack([ext, p]); hw = np.vstack([np.repeat(hw[:1], kk, 0), hw]); rows = np.r_[np.repeat(rows[:1], kk), rows]; stat['raiz'] += 1; stat['nodos'] += kk
        d = arc(p); s = d / d[-1]
    if largo[i]: hw = nz(hw) * (WK * base * kz * perfil(s, rng.uniform(0.45, 0.65) + 0.25 * (1 - pk), 0.55 - 0.43 * pk))[:, None]
    emit(p, hw, rows, flip[i])
print('%d hebras largas bajadas al craneo (+%d nodos), %d con la punta mas corta' % (stat['raiz'], stat['nodos'], stat['corta']))
# ---- capa de abajo: hebras nuevas que nacen del craneo y suben hasta la cascara del peinado
li = np.flatnonzero(largo); KR = cKDTree(ROOT[li]); sel = rng.choice(len(Q), min(NUND, len(Q)), replace=False); nu = 0
dsh, _ = KN.query(Q); fuera = 0                                                     # alto de la cascara sobre cada punto del craneo
for q in sel:
    dr_, gi = KR.query(Q[q], k=5); g = li[gi[rng.integers(0, 3)]]; n = QN[q]
    flow = nz((TAN[li[gi]] / (dr_[:, None] + 0.002)).sum(0)); flow = nz(flow - n * (flow * n).sum() * 0.8)
    h = max(0.0015, dsh[q] * rng.uniform(0.55, 1.0)); Lh = rng.uniform(0.006, 0.014); s = np.linspace(0, 1, 4)[:, None]
    sd = nz(np.cross(flow, n)); wob = rng.normal(0, 0.0012)
    for _ in range(4):                                                   # la punta no puede quedar sobre piel pelada (frente, sien): se acorta
        p = Q[q] - n * 0.0004 + n * h * (1 - (1 - s) ** 2) + flow * Lh * s ** 1.5 + sd * wob * s
        if KQ.query(p[-1])[0] < h + 0.0025: break
        Lh *= 0.5
    else: fuera += 1; continue
    tg = nz(np.gradient(p, axis=0)); ang = rng.uniform(0, 3.14); side = nz(np.cross(tg, n)) * np.cos(ang) + nz(np.cross(tg, np.cross(tg, n))) * np.sin(ang)
    rg = np.arange(st[g], en[g], 2); rows = rg[np.round(np.linspace(0, (len(rg) - 1) * 0.6, 4)).astype(int)]
    base = np.median(np.linalg.norm(HW[a[g]:b[g]], axis=1)); hw = side * (WK * base * zona(Q[q]) * rng.uniform(0.8, 1.1) * perfil(s[:, 0], rng.uniform(0.5, 0.7), 0.35))[:, None]
    emit(p, hw, rows, False); nu += 1
print('%d hebras nuevas en la capa de abajo (%d descartadas por salirse del pelo)' % (nu, fuera))
# ---- pelos nuevos: hebras cortas y finas que se despegan (crecimiento nuevo)
nb = 0
for i in li[rng.random(len(li)) < 0.05]:
    p = P[a[i]:b[i]]; d = arc(p); s = d / d[-1]; k = max(3, int(np.searchsorted(s, rng.uniform(0.3, 0.6))) + 1)
    if k >= len(p): continue
    p = p[:k].copy(); s = (arc(p) / arc(p)[-1])[:, None]; hw0 = HW[a[i]:a[i] + k]; _, qi = KQ.query(p[0]); n = QN[qi]; sd = nz(hw0)
    p = p + n * rng.uniform(0.0015, 0.005) * s ** 1.4 + sd * rng.normal(0, 0.001) * s
    hw = sd * (np.median(np.linalg.norm(hw0, axis=1)) * 0.5 * zona(p[0]) * perfil(s[:, 0], 0.3))[:, None]
    emit(p, hw, np.arange(st[i], st[i] + 2 * k, 2), flip[i]); nb += 1
print('%d pelos nuevos cortos' % nb)
R = {k: np.concatenate(v) for k, v in out.items()}; R['F'] = np.concatenate(FF); R['cid'] = np.zeros(nid, int)
print('total %d hebras, %d vertices, %d triangulos (antes %d / %d)' % (nid, len(R['V']), len(R['F']), len(V), len(F)))
import lados; R, nfx, nsw = lados.arreglar(R); print('lados: %d hebras con costado / direccion arreglados (%d cambiadas de lado)' % (nfx, nsw))   # (15/12) capa de abajo con N / T copiados
np.savez(dst, **R)
