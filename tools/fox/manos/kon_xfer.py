"""(08/12 azl302) Lleva a la mano y al brazo nuevos lo que el ORIGINAL de Konami trae pintado en su atlas: por cada texel nuestro
(posicion de reposo) el punto mas cercano de la malla de Konami (hand_l / hand_r malla 0, arm.fmdl) -> su UV -> lectura bilineal.
Salida /tmp/kon_xfer.npz: ys, xs (2048), uv (Konami), d (m), owner. uso: kon_xfer.py"""
import sys, numpy as np
sys.path.insert(0, '/home/user/w/hd/scripts'); sys.path.insert(0, '/home/user/repo/tools/fox')
from datos_mano import transfer
from fmdl import Fmdl, meshes
S = 2048; Z = np.load('/home/user/w/tex/bake4k_o7.npz'); key = (Z['ys'].astype(np.int64) // 2) * S + Z['xs'].astype(np.int64) // 2; _, first = np.unique(key, return_index=True)
ys = Z['ys'][first].astype(int) // 2; xs = Z['xs'][first].astype(int) // 2; ow = Z['owner'][first]; P = Z['P'][first].astype(float)
uvo = np.zeros((len(P), 2), np.float32); dd = np.zeros(len(P), np.float32)
def run(sel, mesh_list):
    Ps = np.concatenate([m['pos'].astype(float) for m in mesh_list]); off = np.cumsum([0] + [len(m['pos']) for m in mesh_list])
    Ts = np.concatenate([np.asarray(m['faces']).reshape(-1, 3) + o for m, o in zip(mesh_list, off)]); Ts = Ts[(Ts[:, 0] != Ts[:, 1]) & (Ts[:, 1] != Ts[:, 2]) & (Ts[:, 0] != Ts[:, 2])]
    UV = np.concatenate([m['uv'][:, :2].astype(float) for m in mesh_list]); Q = P[sel]
    for i in range(0, len(sel), 60000):
        t, b, d = transfer(Ps, Ts, Q[i:i + 60000], K=16); f = Ts[t]
        uvo[sel[i:i + 60000]] = UV[f[:, 0]] * b[:, 0:1] + UV[f[:, 1]] * b[:, 1:2] + UV[f[:, 2]] * b[:, 2:3]; dd[sel[i:i + 60000]] = d
    print(len(sel), 'distancia mm: mediana %.2f p95 %.2f max %.2f' % (np.median(dd[sel]) * 1e3, np.percentile(dd[sel], 95) * 1e3, dd[sel].max() * 1e3), flush=True)
kl = meshes(Fmdl('/home/user/w/kon/hand_l.fmdl'))[0]; kr = meshes(Fmdl('/home/user/w/kon/hand_r.fmdl'))[0]
hs = np.nonzero(ow != 3)[0]; left = P[hs, 0] > 0
run(hs[left], [kl]); run(hs[~left], [kr])
am = meshes(Fmdl('/home/user/w/kon/arm.fmdl')); print('arm mallas', [(len(m['pos']), m['uv'][:, :2].min(0).round(2), m['uv'][:, :2].max(0).round(2)) for m in am])
run(np.nonzero(ow == 3)[0], [am[0]])
np.savez_compressed('/tmp/kon_xfer.npz', ys=ys, xs=xs, uv=uvo, d=dd, owner=ow)
