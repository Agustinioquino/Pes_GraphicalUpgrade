# horneado de la piel de la pierna nueva desde el escaneo: color (albedo del escaneo), relieve (normal del escaneo sobre la
# malla de anillos), cavidad. Por texel: triangulo de la UV nueva -> punto del escaneo (correspondencia S guardada por vertice)
import sys, numpy as np
from PIL import Image
from scipy.spatial import cKDTree
from geom import _bary_closest, vnormals, tangents, weld_index
from exportar import leg_parts, Y0_LEG
Image.MAX_IMAGE_PIXELS = None
SCAN_PNG = '/tmp/scan_body/x/3D body scan/Dima_body scan_1.png'
def uv_raster(UV, F, N):
    tid = np.full((N, N), -1, np.int32); bar = np.zeros((N, N, 3), np.float32)
    P = UV * N
    for t in range(len(F)):
        a, b, c = P[F[t]]
        x0 = int(max(np.floor(min(a[0], b[0], c[0])), 0)); x1 = int(min(np.ceil(max(a[0], b[0], c[0])) + 1, N))
        y0 = int(max(np.floor(min(a[1], b[1], c[1])), 0)); y1 = int(min(np.ceil(max(a[1], b[1], c[1])) + 1, N))
        if x0 >= x1 or y0 >= y1: continue
        xs, ys = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
        d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(d) < 1e-12: continue
        w1 = ((xs - a[0]) * (c[1] - a[1]) - (ys - a[1]) * (c[0] - a[0])) / d; w2 = ((b[0] - a[0]) * (ys - a[1]) - (b[1] - a[1]) * (xs - a[0])) / d; w0 = 1 - w1 - w2
        e = -0.02                                          # un poco de margen para no dejar huecos en las aristas
        m = (w0 >= e) & (w1 >= e) & (w2 >= e)
        sub = tid[y0:y1, x0:x1]; m &= sub < 0
        sub[m] = t; bar[y0:y1, x0:x1][m] = np.stack([w0, w1, w2], -1)[m]
    return tid, bar
def bake(N=2048, op='B'):
    parts, sc = leg_parts(op)
    d = np.load('/home/user/w/piernas/scan/body_g.npz'); SV, SF, SN, VT, FT = d['V'], d['F'], d['N'], d['VT'], d['FT']
    tex = np.asarray(Image.open(SCAN_PNG).convert('RGB'))
    TH, TW = tex.shape[:2]
    col = np.zeros((N, N, 3), np.float32); nrm = np.zeros((N, N, 3), np.float32); cav = np.zeros((N, N), np.float32); mask = np.zeros((N, N), bool)
    for side, (P, uv, D) in zip('lr', parts):
        k0 = np.argmax(D['y'] >= Y0_LEG); nr, W = P.shape[:2]
        S = D['S'].reshape(nr, W, 3)[k0:].reshape(-1, 3); UV = uv[k0:].reshape(-1, 2)
        F = D['F'] - k0 * W; F = F[(F >= 0).all(1)]
        # marco tangente de la malla en el espacio del escaneo
        weld = weld_index(S, 1e-7); Nn = vnormals(S, F, weld)
        ctr = S.reshape(-1, W, 3)[:, :-1].mean(1, keepdims=True); rad = (S.reshape(-1, W, 3) - ctr).reshape(-1, 3)
        if ((Nn * rad).sum(1) < 0).mean() > 0.5: Nn = -Nn          # normales hacia afuera en las dos piernas
        Tt, tw = tangents(S, F, UV, Nn)
        tid, bar = uv_raster(UV, F, N)
        sel = tid >= 0; mask |= sel
        T3 = F[tid[sel]]; b = bar[sel]
        p = (S[T3] * b[:, :, None]).sum(1); n0 = (Nn[T3] * b[:, :, None]).sum(1); n0 /= np.linalg.norm(n0, axis=1, keepdims=True)
        t0 = (Tt[T3] * b[:, :, None]).sum(1); t0 -= n0 * (t0 * n0).sum(1, keepdims=True); t0 /= np.linalg.norm(t0, axis=1, keepdims=True) + 1e-12
        sgn = np.sign(tw[T3[:, 0]]); b0 = np.cross(n0, t0) * sgn[:, None]
        # punto del escaneo: rayo por la normal (+-2 cm) aproximado por el mas cercano entre triangulos candidatos
        near = (np.abs(SV[:, 0] - p[:, 0].mean()) < 0.35) & (SV[:, 1] < 1.0)
        fi = np.where(near[SF].all(1))[0]; C = SV[SF[fi]].mean(1); kd = cKDTree(C)
        out_t = np.zeros(len(p), int); out_b = np.zeros((len(p), 3)); best = np.full(len(p), np.inf)
        for ch in range(0, len(p), 400000):
            q = p[ch:ch + 400000]; _, cand = kd.query(q, k=10)
            for j in range(cand.shape[1]):
                T = SF[fi[cand[:, j]]]; a_, b_, c_ = SV[T[:, 0]], SV[T[:, 1]], SV[T[:, 2]]
                bc = _bary_closest(q, a_, b_, c_); qq = bc[:, :1] * a_ + bc[:, 1:2] * b_ + bc[:, 2:] * c_
                dd = np.linalg.norm(q - qq, axis=1); m = dd < best[ch:ch + 400000]
                best[ch:ch + 400000][m] = dd[m]; out_t[ch:ch + 400000][m] = fi[cand[m, j]]; out_b[ch:ch + 400000][m] = bc[m]
        # color del escaneo (bilineal)
        tuv = (VT[FT[out_t]] * out_b[:, :, None]).sum(1)
        x = np.clip(tuv[:, 0] * TW - 0.5, 0, TW - 2); y = np.clip((1 - tuv[:, 1]) * TH - 0.5, 0, TH - 2)
        x0 = x.astype(int); y0 = y.astype(int); fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
        c = tex[y0, x0] * (1 - fx) * (1 - fy) + tex[y0, x0 + 1] * fx * (1 - fy) + tex[y0 + 1, x0] * (1 - fx) * fy + tex[y0 + 1, x0 + 1] * fx * fy
        col[sel] = c / 255.0
        # normal del escaneo (suave por vertice) en el espacio tangente de la malla nueva
        ns = (SN[SF[out_t]] * out_b[:, :, None]).sum(1); ns /= np.linalg.norm(ns, axis=1, keepdims=True)
        nrm[sel] = np.stack([(ns * t0).sum(1), (ns * b0).sum(1), (ns * n0).sum(1)], 1)
        cav[sel] = p[:, 1]                                 # altura en el escaneo (para el relleno bajo el short)
        print(side, 'texels', sel.sum(), 'distancia al escaneo mm p50/p95', np.percentile(best * 1000, [50, 95]).round(2))
    return col, nrm, cav, mask
if __name__ == '__main__':
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 2048
    col, nrm, cav, mask = bake(N)
    np.savez_compressed('bake_%d.npz' % N, col=col.astype(np.float16), nrm=nrm.astype(np.float16), mask=mask)
    Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8)).save('bake_col_%d.png' % N)
    Image.fromarray((np.clip(nrm * 0.5 + 0.5, 0, 1) * 255).astype(np.uint8)).save('bake_nrm_%d.png' % N)
