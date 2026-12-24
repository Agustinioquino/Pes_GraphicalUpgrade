#!/usr/bin/env python3
"""Vista previa con texturas (06/12): color (arm_N_bsm), normal map (arm_nrm, espacio tangente como el VS 1c02a92a:
B = cross(N, T) * signo), capa de suciedad (malla skin_dirt con limb_stain, su propia UV) y poses: mano relajada (la de los datos
del shader: filas 8 / 9 de pes_hand, y303 = 0.8), puno apretado (con las correctivas del shader), brazo estirado y codo a 110.
Rasteriza con rastid (uvbake) y sombrea por pixel."""
import sys, os
sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, '/home/user/w/sg/tools/fox/torso'); sys.path.insert(0, '/home/user/repo/tools/fox')
import numpy as np
from PIL import Image, ImageDraw
from fmdl import Fmdl, meshes
from uvbake import rasterize
from pose_mano import rodrigues, pose_mats, FIST
from handframe import frame, bone_w
from render import look

def srgb2lin(c): return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def lin2srgb(c): c = np.clip(c, 0, 1); return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)
def sample(tex, u, v):
    H, W = tex.shape[:2]; x = u * W - 0.5; y = v * H - 0.5
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
    def g(yy, xx): return tex[np.clip(yy, 0, H - 1), np.clip(xx, 0, W - 1)]
    return (g(y0, x0) * (1 - fx) + g(y0, x0 + 1) * fx) * (1 - fy) + (g(y0 + 1, x0) * (1 - fx) + g(y0 + 1, x0 + 1) * fx) * fy

class Mesh:
    def __init__(s, path, mi):
        s.F = Fmdl(path); m = meshes(s.F)[mi]; s.m = m
        s.P = m['pos'].astype(float); s.N = m['nrm'][:, :3].astype(float); s.T = m['tan'].astype(float)
        s.UV = m['uv'][:, :2].astype(float); s.faces = np.asarray(m['faces']).reshape(-1, 3); s.W = bone_w(s.F, m)
        s.nm = {b['name']: i for i, b in enumerate(s.F.bones)}
    def posed(s, Mn):
        """Mn: {nombre de hueso: (R, t)}"""
        M = {s.nm[k]: v for k, v in Mn.items() if k in s.nm}
        out = np.zeros_like(s.P); on = np.zeros_like(s.N); ot = np.zeros_like(s.N); tot = np.zeros(len(s.P))
        for b in range(s.W.shape[1]):
            w = s.W[:, b]; sel = w > 0
            if not sel.any(): continue
            R, t = M.get(b, (np.eye(3), np.zeros(3)))
            out[sel] += w[sel, None] * (s.P[sel] @ R.T + t); on[sel] += w[sel, None] * (s.N[sel] @ R.T); ot[sel] += w[sel, None] * (s.T[sel, :3] @ R.T)
            tot[sel] += w[sel]
        out /= tot[:, None]; on /= np.linalg.norm(on, axis=1, keepdims=True); ot -= on * (ot * on).sum(1, keepdims=True); ot /= np.maximum(np.linalg.norm(ot, axis=1, keepdims=True), 1e-9)
        return out, on, np.concatenate([ot, s.T[:, 3:4]], 1)

def compose(A, B):
    """A despues de B"""
    out = dict(B)
    for k, (Rb, tb) in B.items():
        if k in A: Ra, ta = A[k]; out[k] = (Ra @ Rb, Ra @ tb + ta)
    for k, v in A.items():
        if k not in out: out[k] = v
    return out

def relaxed(hand_path, dds, amt=0.8):
    """mano relajada como pes_hands.hlsli (filas 8 / 9 / 10), en reposo: {nombre: (R, t)}"""
    F = Fmdl(hand_path); m = meshes(F)[0]; nv = m['nvert']; pal = [F.bones[b]['name'] for b in F.groups[m['group']]]
    D = np.frombuffer(open(dds, 'rb').read(), np.float32, count=nv * 44, offset=148).reshape(11, nv, 4)
    out = {}
    for i, name in enumerate(pal):
        e = int(round(D[10, i, 0]))
        if e < 0: continue
        f, s_ = e // 3, e % 3
        Rc = np.eye(3); tc = np.zeros(3)
        for j in (2, 1, 0):
            if j > s_: continue
            J0 = D[8, 3 * f + j]; J1 = D[9, 3 * f + j]
            if J0[0] < -0.5: continue
            q = J0[1:4].astype(float); b = J1[:3].astype(float); b /= np.linalg.norm(b)
            Rb = rodrigues(b, amt * float(J1[3]))
            Rc = Rb @ Rc; tc = Rb @ tc + (q - Rb @ q)
        out[name] = (Rc, tc)
    return out

def fist(H):
    M = pose_mats(H, 1.0, FIST); names = {i: b['name'] for i, b in enumerate(H['F'].bones)}
    return {names[k]: v for k, v in M.items()}

def corrective(mesh, dds):
    nv = len(mesh.P); D = np.frombuffer(open(dds, 'rb').read(), np.float32, count=nv * 44, offset=148).reshape(11, nv, 4)
    kc = 1.06 * (D[0, :, 3] >= 0)
    mesh.P = mesh.P + D[1, :, :3] + kc[:, None] * D[3, :, :3] + D[5, :, 3:4] * mesh.N
    n = mesh.N + D[2, :, :3] + kc[:, None] * D[4, :, :3] + D[5, :, :3]; mesh.N = n / np.linalg.norm(n, axis=1, keepdims=True)

def elbow(arm, ang):
    P = arm.P; W = arm.W; nm = arm.nm; left = P[:, 0] > 0
    U = W[:, nm['sk_upperarm_l']] + W[:, nm['dsk_upperarm_skin_l']] + W[:, nm['dsk_upperarm_skin_t_l']]
    Fo = W[:, nm['dsk_forearm_t_l']] + W[:, nm['dsk_forearm_l']] + W[:, nm['sk_forearm_l']]
    s = np.clip(np.minimum(U, Fo) - 0.1, 0, None) * left; E = (P * s[:, None]).sum(0) / s.sum()
    up = P[left & (U > 0.9)].mean(0); d = E - up; d /= np.linalg.norm(d); ax = np.cross(d, np.array([0, 0, 1.0])); ax /= np.linalg.norm(ax)
    M = {}
    names = set(nm) | set(['skh_%s_%s_l' % (f, s_) for f in ('thumb', 'index', 'middle', 'ring', 'pinky') for s_ in ('mata', 'mcp', 'pip', 'dip')])
    for name in names:
        if not name.endswith('_l'): continue
        f = 1.0 if (name.startswith('skh_') or name in ('sk_forearm_l', 'sk_hand_l', 'dsk_forearm_t_l', 'dsk_forearm_l', 'dsk_wrist_l')) else (0.5 if name == 'dsk_elbow_l' else 0)
        if f == 0: continue
        R = rodrigues(ax, np.radians(ang * f)); M[name] = (R, E - R @ E)
    return M, E, ax

def draw(skin, dirt, R, size, center, scale, bsm, nrm, stain, clay=False, dirt_k=1.0, light=(-0.45, 0.55, -0.70)):
    """skin / dirt: listas de (P, N, T, UV, faces, keep_mask_de_caras)"""
    def screen(P): s = P @ R.T - center; return np.stack([s[:, 0] * scale + size / 2, size / 2 - s[:, 1] * scale, -s[:, 2]], 1)
    def ras(parts):
        tris = []; own = []
        for pi, (P, N, T, UV, Fc) in enumerate(parts):
            sp = screen(P); tris.append(sp[Fc]); own.append(np.stack([np.full(len(Fc), pi), np.arange(len(Fc))], 1))
        tris = np.concatenate(tris); own = np.concatenate(own)
        idv, b0, b1 = rasterize(size, size, tris, '/tmp/_prevtex')
        mk = idv >= 0; ii = np.nonzero(mk); o = own[idv[ii]]
        w = np.stack([b0[ii], b1[ii], 1 - b0[ii] - b1[ii]], 1)
        z = (tris[idv[ii]][:, :, 2] * w).sum(1)
        return mk, ii, o, w, z
    def interp(parts, o, w, attr):
        out = None
        for pi, p in enumerate(parts):
            sel = o[:, 0] == pi
            if not sel.any(): continue
            A = p[attr]; f = p[4][o[sel, 1]]
            v = A[f[:, 0]] * w[sel, 0:1] + A[f[:, 1]] * w[sel, 1:2] + A[f[:, 2]] * w[sel, 2:3]
            if out is None: out = np.zeros((len(o), v.shape[1]))
            out[sel] = v
        return out
    img = np.zeros((size, size, 3)); img[:] = srgb2lin(np.array([38, 40, 46]) / 255.0)
    mk, ii, o, w, z = ras(skin)
    N = interp(skin, o, w, 1); N /= np.linalg.norm(N, axis=1, keepdims=True)
    T = interp(skin, o, w, 2); t3 = T[:, :3] - N * (T[:, :3] * N).sum(1, keepdims=True); t3 /= np.maximum(np.linalg.norm(t3, axis=1, keepdims=True), 1e-9)
    B = np.cross(N, t3) * np.where(T[:, 3:4] < 0, -1.0, 1.0)
    UV = interp(skin, o, w, 3)
    nt = sample(nrm, UV[:, 0], UV[:, 1]); nx = nt[:, 0] * 2 - 1; ny = nt[:, 1] * 2 - 1; nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
    Nn = nx[:, None] * t3 + ny[:, None] * B + nz[:, None] * N; Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
    alb = np.full((len(o), 3), 0.42) if clay else srgb2lin(sample(bsm, UV[:, 0], UV[:, 1])[:, :3])
    if dirt and not clay:
        dm, di, do, dw, dz = ras(dirt)
        zs = np.full((size, size), -1e9); zs[ii] = z
        ok = dz >= zs[di] - 0.0025
        if ok.any():
            DUV = interp(dirt, do[ok], dw[ok], 3); st = sample(stain, DUV[:, 0], DUV[:, 1])
            lut = -np.ones((size, size), int); lut[ii] = np.arange(len(o)); k = lut[di[0][ok], di[1][ok]]; g = k >= 0
            a = np.clip(st[g, 3] * dirt_k, 0, 1)[:, None]
            alb[k[g]] = alb[k[g]] * (1 - a) + srgb2lin(st[g, :3]) * a
    Rv = np.asarray(R)
    L = np.array(light, float); L /= np.linalg.norm(L); Lw = Rv.T @ L   # luz relativa a la camara (r, u, f; z negativa = hacia la camara)
    V = Rv.T @ np.array([0, 0, -1.0])
    dif = np.clip((Nn @ Lw + 0.3) / 1.3, 0, 1) ** 1.3
    Hh = Lw + V; Hh /= np.linalg.norm(Hh); spec = 0.05 * np.clip(Nn @ Hh, 0, 1) ** 40
    amb = 0.22 + 0.10 * (Nn @ np.array([0, 1.0, 0]))
    fill = 0.18 * np.clip(Nn @ (Rv.T @ np.array([0.6, -0.1, -0.5])), 0, 1)
    col = alb * (amb + 1.05 * dif + fill)[:, None] + spec[:, None]
    img[ii] = col
    return Image.fromarray((lin2srgb(img) * 255).astype(np.uint8))

def load_rgba(p): return np.asarray(Image.open(p).convert('RGBA')).astype(np.float64) / 255.0
