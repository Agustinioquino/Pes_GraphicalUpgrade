"""(07/12) Replica numpy del VS de la mano (pes_hands.hlsli PesHandSkin + pes_limbs PesHandBulge) sobre la mano viva (out7) con su t126
(pes_hand_l.dds instalado). Para revisar 'Manos (deformacion)' con el modelo nuevo.  uso: sim_vs_mano.py <png>"""
import sys, os; sys.path.insert(0, '/home/user/w/scripts')
import numpy as np
from handframe import frame, bone_w, FING
from fmdl import Fmdl, meshes
from pose_mano import pose_mats
HAND = os.environ.get('HAND', '/home/user/w/out7/hand_l.fmdl'); DDS = os.environ.get('DDS', '/mnt/project-files/manos/datos_shader/pes_hand_l.dds')
H = frame(HAND); F = Fmdl(HAND); m = meshes(F)[0]; nv = m['nvert']
P = m['pos'].astype(float); N = m['nrm'][:, :3].astype(float); N /= np.linalg.norm(N, axis=1, keepdims=True)
BI = m['idx']; BW = m['w'].astype(float); BW /= BW.sum(1, keepdims=True)
raw = open(DDS, 'rb').read(); hdr = 148 if raw[84:88] == b'DX10' else 128
w_ = int.from_bytes(raw[16:20], 'little'); h_ = int.from_bytes(raw[12:16], 'little')
D = np.frombuffer(raw, np.float32, count=w_ * h_ * 4, offset=hdr).reshape(h_, w_, 4).astype(float)
assert w_ >= nv, (w_, nv)
INI = dict(y300=1.0, z300=1.0, w300=1.0, x301=1.0, x303=1.0, y303=0.8, z303=float(os.environ.get('Z303', '1')), w303=0.35, kc263=1.0)
def mats(Mp):
    R = np.repeat(np.eye(3)[None], 32, 0); T = np.zeros((32, 3))
    for b, (r, t) in Mp.items(): R[b] = r; T[b] = t
    return R, T
def jang(Ra, Rb): Rr = Ra.T @ Rb; return np.arccos(np.clip((np.trace(Rr) - 1) * 0.5, -1, 1))
def curl(R, f):
    if f < 0: return 0.0
    c = D[6, f]
    if c[3] < 1e-3: return 0.0
    a = jang(R[int(c[0])], R[int(c[1])]) + jang(R[int(c[1])], R[int(c[2])]); return float(np.clip(a / c[3], 0, 1))
def axrot(a, t):
    a = a / np.linalg.norm(a); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]]); return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K
def relaxed(R, T):
    rf = [INI['y303'] * (INI['z303'] if f == 0 else 1) * (1 - np.clip((curl(R, f) / max(INI['w303'], .05)), 0, 1) ** 2 * (3 - 2 * np.clip(curl(R, f) / max(INI['w303'], .05), 0, 1))) for f in range(5)]
    R2 = R.copy(); T2 = T.copy()
    for i in range(32):
        e = int(round(D[10, i, 0])) if i < w_ else -1
        if e < 0: continue
        f, s = e // 3, e % 3; amt = rf[f]
        if amt < 1e-4: continue
        Rc = np.eye(3); tc = np.zeros(3)
        for j in (2, 1, 0):
            if j > s: continue
            J0, J1 = D[8, 3 * f + j], D[9, 3 * f + j]
            if J0[0] < -0.5: continue
            k = int(round(J0[0])); q = R[k] @ J0[1:] + T[k]; b = R[k] @ J1[:3]; b /= np.linalg.norm(b)
            Rb = axrot(b, amt * J1[3]); Rc = Rb @ Rc; tc = Rb @ tc + (q - Rb @ q)
        T2[i] = Rc @ T[i] + tc; R2[i] = Rc @ R[i]
    return R2, T2, rf
def quat(R):
    t = np.trace(R)
    if t > 0: s = np.sqrt(t + 1) * 2; return np.array([(R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s, .25 * s])
    i = np.argmax(np.diag(R)); j, k = (i + 1) % 3, (i + 2) % 3; s = np.sqrt(1 + R[i, i] - R[j, j] - R[k, k]) * 2; q = np.zeros(4)
    q[i] = .25 * s; q[j] = (R[i, j] + R[j, i]) / s; q[k] = (R[i, k] + R[k, i]) / s; q[3] = (R[k, j] - R[j, k]) / s; return q
def qmul(a, b): return np.concatenate([a[3] * b[:3] + b[3] * a[:3] + np.cross(a[:3], b[:3]), [a[3] * b[3] - a[:3] @ b[:3]]])
def qrot(q, v): return v + 2 * np.cross(np.broadcast_to(q[..., :3], v.shape), np.cross(np.broadcast_to(q[..., :3], v.shape), v) + q[..., 3:4] * v)
def skin(R, T, p, n, kd):
    M = np.einsum('vk,vkij->vij', BW, R[BI]); Tt = np.einsum('vk,vki->vi', BW, T[BI])
    pl = np.einsum('vij,vj->vi', M, p) + Tt; nl = np.einsum('vij,vj->vi', M, n)
    Qb = np.array([quat(r) for r in R]); Db = np.array([.5 * qmul(np.r_[t, 0], q) for t, q in zip(T, Qb)])
    q = Qb[BI]; d = Db[BI]; sg = np.sign((q * q[:, :1]).sum(-1)); sg[sg == 0] = 1
    Q = (BW[..., None] * q * sg[..., None]).sum(1); Dq = (BW[..., None] * d * sg[..., None]).sum(1)
    ln = np.linalg.norm(Q, axis=1, keepdims=True); Q /= ln; Dq /= ln
    trq = 2 * (Q[:, 3:4] * Dq[:, :3] - Dq[:, 3:4] * Q[:, :3] + np.cross(Q[:, :3], Dq[:, :3]))
    pd = qrot(Q, p) + trq; nd = qrot(Q, n)
    k = kd[:, None]; return pl * (1 - k) + pd * k, nl * (1 - k) + nd * k
def bulge(R, nposed):
    p = np.c_[np.abs(P[:, 0]), P[:, 1:]]; n = np.c_[np.where(P[:, 0] < 0, -N[:, 0], N[:, 0]), N[:, 1:]]
    PALM = np.array([-0.7590, -0.6381, 0.1295]); UPH = np.array([0.6494, -0.7564, 0.0786]); WR = np.array([0.5869, 1.0879, 0.0567])
    nP = n @ PALM; palmar = np.clip((nP + .2) / .6, 0, 1); dorsal = np.clip((.1 - nP) / .6, 0, 1)
    fist = .25 * sum(curl(R, f) for f in (1, 2, 3, 4)); thf = curl(R, 0)
    g = lambda c, s: np.exp(-.5 * ((p - c) ** 2).sum(1) / s ** 2)
    b = .0030 * g(np.array([.6139, 1.0342, .1169]), .013) * palmar * max(thf, .6 * fist) + .0022 * g(np.array([.6148, 1.0443, .0438]), .013) * palmar * fist + .0022 * g(np.array([.6472, 1.0167, .1150]), .010) * dorsal * thf
    t = np.clip(((p - WR) @ UPH - .012) / .018, 0, 1); return b * INI['kc263'] * t * t * (3 - 2 * t)
def run(Mp, mode):
    R, T = mats(Mp)
    if mode == 'juego': return skin(R, T, P, N, np.zeros(nv))
    h0 = D[0, :nv]; fa = np.round(h0[:, 2]).astype(int); fb = np.round(h0[:, 3]).astype(int)
    cu = np.array([curl(R, f) for f in range(5)]); ca = cu[np.clip(fa, 0, 4)] * (fa >= 0); cb = np.where(fb >= 0, cu[np.clip(fb, 0, 4)], 0)
    cv = .25 * cu[1:].sum(); kf = INI['z300'] * ca; kc = INI['w300'] * np.minimum(ca, cb); kv = INI['x301'] * cv
    pr = P + kf[:, None] * D[1, :nv, :3] + kc[:, None] * D[3, :nv, :3] + kv * D[5, :nv, 3:4] * N
    nr = N + kf[:, None] * D[2, :nv, :3] + kc[:, None] * D[4, :nv, :3] + kv * D[5, :nv, :3]; nr /= np.linalg.norm(nr, axis=1, keepdims=True)
    kd = np.clip(INI['y300'], 0, 1) * h0[:, 1]
    R2, T2, rf = relaxed(R, T) if INI['x303'] > .5 else (R, T, None)
    op, on = skin(R2, T2, pr, nr, kd)
    if mode == 'completo': op = op + bulge(R, on)[:, None] * on / np.linalg.norm(on, axis=1, keepdims=True)
    return op, on
if __name__ == '__main__':
    print('t126', w_, 'x', h_, 'vertices', nv, '| fila0 x=1:', (D[0, :nv, 0] > .5).mean(), '| y (DQ) med', np.median(D[0, :nv, 1]))
    print('correctiva nudillos |r1| max %.2f mm, contacto |r3| max %.2f mm, venas max %.2f mm' % (np.linalg.norm(D[1, :nv, :3], axis=1).max() * 1e3, np.linalg.norm(D[3, :nv, :3], axis=1).max() * 1e3, np.abs(D[5, :nv, 3]).max() * 1e3))
    for f in range(5): print('dedo', f, 'fila6', np.round(D[6, f], 3), 'fila8', [np.round(D[8, 3 * f + j], 3) for j in range(3)])
