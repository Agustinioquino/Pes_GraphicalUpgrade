# cortes de mallas por un plano y radios por rayos desde un centro (para retopologia por anillos)
import numpy as np
def frame(n):
    n = n / np.linalg.norm(n)
    f = np.array([0, 0, 1.0]) - n[2] * n; f /= np.linalg.norm(f)        # adelante (+Z) en el plano
    s = np.array([1.0, 0, 0]) - n[0] * n - (np.array([1.0, 0, 0]) @ f) * f; s /= np.linalg.norm(s)   # costado (+X)
    return f, s
def segments(V, F, p, n, near=0.2):
    d = (V - p) @ n
    da, db, dc = d[F[:, 0]], d[F[:, 1]], d[F[:, 2]]
    cr = ~(((da > 0) & (db > 0) & (dc > 0)) | ((da < 0) & (db < 0) & (dc < 0)))
    cr &= np.linalg.norm(V[F[:, 0]] - p, axis=1) < near
    T = F[cr]; D = np.stack([d[T[:, 0]], d[T[:, 1]], d[T[:, 2]]], 1)
    pts = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        a, b = D[:, i], D[:, j]; m = (np.sign(a) != np.sign(b)) & (a != b)
        t = np.where(m, a / np.where(m, a - b, 1), 0)
        pts.append((V[T[:, i]] + (V[T[:, j]] - V[T[:, i]]) * t[:, None], m))
    S = []
    # cada triangulo que cruza tiene 2 aristas cortadas
    P = np.stack([q for q, _ in pts], 1); M = np.stack([m for _, m in pts], 1)
    ok = M.sum(1) == 2
    P = P[ok]; M = M[ok]
    idx = np.argsort(~M, axis=1, kind='stable')[:, :2]
    A = P[np.arange(len(P)), idx[:, 0]]; B = P[np.arange(len(P)), idx[:, 1]]
    return A, B
def radii(V, F, c, n, th, near=0.2, f_s=None):
    f, s = frame(n) if f_s is None else f_s
    A, B = segments(V, F, c, n, near)
    if len(A) == 0: return np.full(len(th), np.inf), (f, s)
    a = np.stack([(A - c) @ f, (A - c) @ s], 1); b = np.stack([(B - c) @ f, (B - c) @ s], 1)
    u = np.stack([np.cos(th), np.sin(th)], 1)                    # rayo (adelante, costado)
    D = b - a
    cx = lambda p, q: p[..., 0] * q[..., 1] - p[..., 1] * q[..., 0]
    den = cx(u[:, None, :], D[None])                              # (nth, nseg)
    with np.errstate(divide='ignore', invalid='ignore'):
        t = cx(a[None], D[None]) / den                            # distancia por el rayo
        sg = cx(a[None], u[:, None, :]) / den                     # posicion en el segmento
    ok = (np.abs(den) > 1e-12) & (t > 1e-4) & (sg >= 0) & (sg <= 1)
    t = np.where(ok, t, np.inf)
    return t.min(1), (f, s)
def centroid(r, th):
    x = r * np.cos(th); y = r * np.sin(th)
    x2 = np.roll(x, -1); y2 = np.roll(y, -1); cr = x * y2 - x2 * y; A = cr.sum() / 2
    return np.array([((x + x2) * cr).sum(), ((y + y2) * cr).sum()]) / (6 * A)
