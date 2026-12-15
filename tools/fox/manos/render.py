"""Rasterizador simple (z-buffer, ortografico) para vistas previas de fmdl con textura y alambre."""
import sys, os
import numpy as np
sys.path.insert(0, '/home/user/repo/tools/fox')
from fmdl import Fmdl, meshes
from PIL import Image, ImageDraw

def look(dirv, up=(0, 1, 0)):
    f = np.array(dirv, float); f /= np.linalg.norm(f)
    r = np.cross(np.array(up, float), f); r /= np.linalg.norm(r)
    u = np.cross(f, r)
    return np.stack([r, u, f])   # filas: x pantalla, y pantalla, profundidad (hacia la camara = -f)

def render(parts, R, size=700, tex=None, wire=False, center=None, scale=None, light=(0.35, 0.45, -0.82), bg=(38, 40, 46)):
    """parts: lista de (pos Nx3, faces Mx3, nrm Nx3, uv Nx2)"""
    allp = np.concatenate([p[0] for p in parts])
    q = allp @ R.T
    if center is None: center = 0.5 * (q.min(0) + q.max(0))
    if scale is None: scale = 0.9 * size / max(np.ptp(q[:, 0]), np.ptp(q[:, 1]))
    img = np.zeros((size, size, 3), np.float32); img[:] = np.array(bg) / 255.0
    zb = np.full((size, size), -1e9, np.float32)
    L = np.array(light, float); L /= np.linalg.norm(L)
    Lv = L  # luz fija respecto de la camara
    edges = []
    for pos, F, N, UV in parts:
        s = (pos @ R.T - center); sx = s[:, 0] * scale + size / 2; sy = size / 2 - s[:, 1] * scale; sz = -s[:, 2]
        n = N @ R.T
        for t in F:
            x = sx[t]; y = sy[t]; z = sz[t]
            area = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
            if area >= 0: continue  # cara de atras (orden del juego)
            x0, x1 = int(max(np.floor(x.min()), 0)), int(min(np.ceil(x.max()), size - 1))
            y0, y1 = int(max(np.floor(y.min()), 0)), int(min(np.ceil(y.max()), size - 1))
            if x1 < x0 or y1 < y0: continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            w0 = ((x[1] - gx) * (y[2] - gy) - (x[2] - gx) * (y[1] - gy)) / area
            w1 = ((x[2] - gx) * (y[0] - gy) - (x[0] - gx) * (y[2] - gy)) / area
            w2 = 1 - w0 - w1
            ins = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not ins.any(): continue
            zz = w0 * z[0] + w1 * z[1] + w2 * z[2]
            sub = zb[y0:y1 + 1, x0:x1 + 1]
            upd = ins & (zz > sub)
            if not upd.any(): continue
            sub[upd] = zz[upd]
            nn = w0[..., None] * n[t[0]] + w1[..., None] * n[t[1]] + w2[..., None] * n[t[2]]
            nn /= np.maximum(np.linalg.norm(nn, axis=-1, keepdims=True), 1e-9)
            dif = np.clip(-(nn @ np.array([Lv[0], -Lv[1], Lv[2]])) * 0 + (nn @ Lv), 0, 1)
            amb = 0.28 + 0.12 * nn[..., 1]
            if UV is not None and UV.shape[1] == 3:
                col = w0[..., None] * UV[t[0]] + w1[..., None] * UV[t[1]] + w2[..., None] * UV[t[2]]
            elif tex is not None and UV is not None:
                u = w0 * UV[t[0], 0] + w1 * UV[t[1], 0] + w2 * UV[t[2], 0]
                v = w0 * UV[t[0], 1] + w1 * UV[t[1], 1] + w2 * UV[t[2], 1]
                H, Wt = tex.shape[:2]
                col = tex[np.clip((v * H).astype(int), 0, H - 1), np.clip((u * Wt).astype(int), 0, Wt - 1)]
            else:
                col = np.ones(gx.shape + (3,)) * np.array([0.78, 0.66, 0.58])
            rim = np.clip(1 - np.abs(nn[..., 2]), 0, 1) ** 3 * 0.10
            c = col * (amb + 0.85 * dif)[..., None] + rim[..., None]
            img[y0:y1 + 1, x0:x1 + 1][upd] = c[upd]
        if wire:
            edges.append((sx, sy, sz, F))
    out = Image.fromarray((np.clip(img, 0, 1) ** (1 / 1.0) * 255).astype(np.uint8))
    if wire:
        dr = ImageDraw.Draw(out)
        for sx, sy, sz, F in edges:
            for t in F:
                for a, b in ((0, 1), (1, 2), (2, 0)):
                    i, j = t[a], t[b]
                    mx, my = (sx[i] + sx[j]) / 2, (sy[i] + sy[j]) / 2
                    xi, yi = int(mx), int(my)
                    if 0 <= xi < size and 0 <= yi < size:
                        mz = (sz[i] + sz[j]) / 2
                        if mz >= zb[yi, xi] - 0.0015:
                            dr.line([(sx[i], sy[i]), (sx[j], sy[j])], fill=(20, 20, 20), width=1)
    return out, center, scale

def load_part(path, mesh=0):
    F = Fmdl(path); m = meshes(F)[mesh]
    return (m['pos'].astype(float), m['faces'], m['nrm'][:, :3].astype(float), m['uv'].astype(float))
