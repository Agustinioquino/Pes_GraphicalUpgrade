import numpy as np
from scipy.spatial import cKDTree
def closest_on_tris(P, V, F, k=16):
    """punto mas cercano de cada P sobre los triangulos (V,F): (tri, baricentricas, distancia)"""
    C = V[F].mean(1); t = cKDTree(C); _, cand = t.query(P, k=min(k, len(F)))
    best_d = np.full(len(P), np.inf); best_t = np.zeros(len(P), int); best_b = np.zeros((len(P), 3))
    for j in range(cand.shape[1]):
        T = F[cand[:, j]]; a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
        bc = _bary_closest(P, a, b, c); q = bc[:, :1] * a + bc[:, 1:2] * b + bc[:, 2:] * c
        d = np.linalg.norm(P - q, axis=1); m = d < best_d
        best_d[m] = d[m]; best_t[m] = cand[m, j]; best_b[m] = bc[m]
    return best_t, best_b, best_d
def _bary_closest(p, a, b, c):
    # Ericson, Real-Time Collision Detection 5.1.5 (vectorizado)
    ab = b - a; ac = c - a; ap = p - a
    d1 = (ab * ap).sum(1); d2 = (ac * ap).sum(1)
    bp = p - b; d3 = (ab * bp).sum(1); d4 = (ac * bp).sum(1)
    cp = p - c; d5 = (ab * cp).sum(1); d6 = (ac * cp).sum(1)
    va = d3 * d6 - d5 * d4; vb = d5 * d2 - d1 * d6; vc = d1 * d4 - d3 * d2
    den = va + vb + vc; den = np.where(np.abs(den) < 1e-20, 1e-20, den)
    v = vb / den; w = vc / den; out = np.stack([1 - v - w, v, w], 1)
    def setm(m, arr):
        out[m] = arr[m]
    one = np.ones_like(d1); z = np.zeros_like(d1)
    setm((d1 <= 0) & (d2 <= 0), np.stack([one, z, z], 1))
    setm((d3 >= 0) & (d4 <= d3), np.stack([z, one, z], 1))
    setm((d6 >= 0) & (d5 <= d6), np.stack([z, z, one], 1))
    with np.errstate(divide='ignore', invalid='ignore'):
        t = d1 / (d1 - d3); m = (vc <= 0) & (d1 >= 0) & (d3 <= 0); setm(m, np.stack([1 - t, t, z], 1))
        t = d2 / (d2 - d6); m = (vb <= 0) & (d2 >= 0) & (d6 <= 0); setm(m, np.stack([1 - t, z, t], 1))
        t = (d4 - d3) / ((d4 - d3) + (d5 - d6)); m = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0); setm(m, np.stack([z, 1 - t, t], 1))
    return np.nan_to_num(out)
def vnormals(V, F, weld=None):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); N = np.zeros_like(V)
    for k in range(3): np.add.at(N, F[:, k], n)
    if weld is not None:            # sumar entre vertices en la misma posicion (costura de UV)
        S = np.zeros_like(N); np.add.at(S, weld, N); N = S[weld]
    return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-12)
def tangents(V, F, UV, N, weld=None):
    e1 = V[F[:, 1]] - V[F[:, 0]]; e2 = V[F[:, 2]] - V[F[:, 0]]
    d1 = UV[F[:, 1]] - UV[F[:, 0]]; d2 = UV[F[:, 2]] - UV[F[:, 0]]
    r = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; r = np.where(np.abs(r) < 1e-12, 1e-12, r)
    T = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / r[:, None]; B = (e2 * d1[:, :1] - e1 * d2[:, :1]) / r[:, None]
    TT = np.zeros_like(V); BB = np.zeros_like(V)
    for k in range(3): np.add.at(TT, F[:, k], T); np.add.at(BB, F[:, k], B)
    TT = TT - N * (TT * N).sum(1, keepdims=True)
    bad = np.linalg.norm(TT, axis=1) < 1e-6 * (np.linalg.norm(TT, axis=1).max() + 1e-30)
    if bad.any():                                   # UV degenerada: tangente horizontal alrededor de la normal
        alt = np.cross(np.array([0, 1.0, 0]), N[bad]); alt[np.linalg.norm(alt, axis=1) < 1e-6] = [1, 0, 0]; TT[bad] = alt
    TT /= np.linalg.norm(TT, axis=1, keepdims=True) + 1e-12
    w = np.sign((np.cross(N, TT) * BB).sum(1)); w[w == 0] = 1
    return TT, w
def weld_index(V, tol=1e-6):
    q = np.round(V / tol).astype(np.int64); _, inv = np.unique(q, axis=0, return_inverse=True); return inv.ravel()
