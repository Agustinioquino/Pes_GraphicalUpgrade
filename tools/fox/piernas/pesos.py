# pesos de la pierna nueva desde la pierna viva de Konami (thigh_short): punto mas cercano + baricentricas, 4 huesos, u8 que suman 255
import numpy as np
from geom import closest_on_tris
from ejes import live
def transfer(P, src=None):
    m = src or live('thigh_short')
    V, F, W, I = m['pos'], m['faces'], m['w'], m['idx']        # idx = id de hueso del modelo (grupo 0 = identidad)
    t, b, d = closest_on_tris(P, V, F)
    nb = 15; acc = np.zeros((len(P), nb))
    for k in range(3):
        vi = F[t, k]
        for j in range(4): np.add.at(acc, (np.arange(len(P)), I[vi, j]), b[:, k] * W[vi, j])
    # arriba del corte de Konami (0.85) la piel pasa a seguir la cadera (dsk_hip) de a poco
    t_ = np.clip((P[:, 1] - 0.85) / 0.10, 0, 1); hw = 0.5 * t_ * t_ * (3 - 2 * t_)
    acc = acc * (1 - hw)[:, None]; acc[:, 0] += hw
    order = np.argsort(-acc, 1)[:, :4]; ww = np.take_along_axis(acc, order, 1)
    ww = ww / ww.sum(1, keepdims=True)
    q = np.floor(ww * 255).astype(int); rem = 255 - q.sum(1)
    q[np.arange(len(P)), 0] += rem
    order = np.where(q > 0, order, 0)
    return order.astype(np.uint8), q.astype(np.uint8), d
if __name__ == '__main__':
    L = np.load('pierna_B_l.npz'); o, q, d = transfer(L['V'])
    print('dist mm p50/p95/max', np.percentile(d * 1000, [50, 95, 100]).round(1)); print(o[:3], q[:3])
