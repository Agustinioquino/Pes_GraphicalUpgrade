"""(02/01/2027 vcc50i) Cuanto de la sombra del collar (capa collar_ao) se ve sobre la piel redondeada, antes y despues de la fila 770, y cuanto pisa al collar.
Uso: python3 -I cuello_capa_altura.py <face_high.fmdl> <collar.fmdl> <salida.png> [mm]   (modelos del juego; camara a 1 m, no es el juego)"""
import os, sys, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from collections import Counter
from fmdl import Fmdl, meshes
from PIL import Image
RING = np.array([[0,1.3854],[.3194,1.431],[.7583,1.4715],[1.1102,1.4866],[1.241,1.4907],[1.328,1.4975],[1.5004,1.5159],[1.6932,1.5303],[1.8891,1.5447],[2.0976,1.55],[2.3377,1.5426],[2.6673,1.5309],[3.1416,1.5249]])
ss = lambda x: (lambda t: t*t*(3-2*t))(np.clip(x, 0, 1))
H = lambda p: p[..., 1]-np.interp(np.arctan2(np.abs(p[..., 0]), p[..., 2]-.0565), RING[:, 0], RING[:, 1])
MM = float(sys.argv[4]) if len(sys.argv) > 4 else 1.2
W, HH, F = 560, 420, 1900.


def prep(m):
    P = m['pos'].astype(float); N = m['nrm'][:, :3].astype(float); N /= np.linalg.norm(N, axis=1, keepdims=True)
    t = m['faces'].reshape(-1, 3); t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    return P, N, t


def bari(n): return np.array([(i/n, j/n, 1-(i+j)/n) for i in range(n+1) for j in range(n+1-i)])


def raster(P, N, t, cam, R, piel=False, capa=0., wv=None):
    z = np.full((HH, W), 1e9); nl = np.zeros((HH, W))
    for T in t:
        p, nn = P[T], N[T]; L = max(np.linalg.norm(p[0]-p[1]), np.linalg.norm(p[1]-p[2]), np.linalg.norm(p[0]-p[2]))
        bb = bari(int(np.clip(L*F*1.6, 2, 130))); q = bb@p; n = bb@nn; n /= np.linalg.norm(n, axis=1, keepdims=True)
        if piel:
            pr = sum(bb[:, k:k+1]*(q-((q-p[k])@nn[k])[:, None]*nn[k]) for k in range(3)); q = q+(pr-q)*(.18*(bb@wv[T])*ss(H(q)/.04))[:, None]
        v = (q-cam)@R.T; d = v[:, 2]; c = -((q-cam)*n).sum(1)/np.linalg.norm(q-cam, axis=1); ok = c > 0.02
        if capa: d = d-(0.1+capa*ss(H(q)/.04))*1e-3/np.maximum(c, .3)
        x = (v[:, 0]/v[:, 2]*F+W/2).astype(int); y = (HH/2-v[:, 1]/v[:, 2]*F).astype(int); ok &= (x >= 0)&(x < W)&(y >= 0)&(y < HH)
        x, y, d, s = x[ok], y[ok], d[ok], (n@np.array([.3, .6, .7]))[ok]; o = np.argsort(-d); x, y, d, s = x[o], y[o], d[o], s[o]
        m = d < z[y, x]; z[y[m], x[m]] = d[m]; nl[y[m], x[m]] = s[m]
    return z, nl


M = meshes(Fmdl(sys.argv[1])); A = prep(M[0]); B = prep(M[4]); C = [prep(m) for m in meshes(Fmdl(sys.argv[2]))]
_, w = np.unique(np.round(A[0], 5), axis=0, return_inverse=True); w = w.ravel()
e = Counter(tuple(sorted(x)) for T in w[A[2]] for x in ((T[0], T[1]), (T[1], T[2]), (T[2], T[0]))); bd = {v for k, c in e.items() if c == 1 for v in k}
wv = np.array([0. if x in bd else 1. for x in w]); hoja = []
for yaw, el in ((0, 10), (35, 10), (80, 5)):
    a, b = np.radians(yaw), np.radians(el); f = -np.array([np.sin(a)*np.cos(b), np.sin(b), np.cos(a)*np.cos(b)]); ri = np.cross(f, [0, 1, 0]); ri /= np.linalg.norm(ri); R = np.stack([ri, np.cross(ri, f), f]); cam = np.array([0, 1.49, .08])-f
    zs, ns = raster(*A, cam, R, True, wv=wv); zc = np.full((HH, W), 1e9); nc = np.zeros((HH, W))
    for c in C:
        z, n = raster(*c, cam, R); m = z < zc; zc[m] = z[m]; nc[m] = n[m]
    fila = []
    for mm in (0, MM):
        zl, _ = raster(*B, cam, R, capa=mm)
        vis = (zl <= zs+2e-6)&(zl < 1e8); zona = (zs < 1e8)&(zl < 1e8)&(zs < zc); im = np.zeros((HH, W, 3)); im[zs < 1e8] = (225, 170, 140); im *= np.clip(ns, .35, 1)[..., None]
        im[vis] *= .55; col = zc < np.where(vis, zl, zs); im[col] = (np.array([200, 50, 60])*np.clip(nc, .35, 1)[..., None])[col]
        pisa = (zc < zs)&(zc < 1e8)&(zl < zc); im[pisa] = (255, 230, 0)
        print('giro %d  altura %.1f mm: capa visible en %.0f %% de la piel que cubre; pisa %.2f %% del collar' % (yaw, mm, 100*(vis&zona).sum()/max(zona.sum(), 1), 100*pisa.sum()/max((zc < 1e8).sum(), 1)))
        fila.append(im)
    hoja.append(np.hstack(fila))
Image.fromarray(np.vstack(hoja).astype(np.uint8)).save(sys.argv[3])
