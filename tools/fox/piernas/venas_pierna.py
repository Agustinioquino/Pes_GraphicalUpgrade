# (19/12, Agustin: "a los musculos tensos le hace falta mas detalle ... tension con venas normales")
# VENAS DE LA PIERNA EN RELIEVE, en la UV de la pierna nueva (misma idea que textures\pes_veins_arm.dds de los brazos):
#   R, G = pendiente del relieve en la convencion de thigh_nrm (+x con +u, verde = -v), B = mascara de la vena, A = 128.
# El PS de la piel la suma al normal segun la tension del musculo (aa7d: r2.xy += lbVein * (lv.xy * 2 - 1)).
# Recorridos (anatomia de superficie, pierna de deportista): safena mayor por adentro (tobillo -> pantorrilla -> detras de la
# rodilla -> muslo), safena menor por atras de la pantorrilla, ramas de la pantorrilla, venas de la canilla (tibial anterior),
# costado de afuera, y las del cuadriceps bajo (sobre el vasto interno y el recto). Sin vello ni manchas: solo relieve.
# Uso (cwd = carpeta de trabajo con pierna_B_*.npz):  python3 venas_pierna.py <salida.dds> [vista.png]
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter, distance_transform_edt, map_coordinates
from exportar import leg_parts
N = 2048
ARM = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'package', 'PES21FX', 'textures', 'pes_veins_arm.dds')
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
# (lado desde atras: 'm' adentro, 'l' afuera, grados desde atras; y) ... ancho mm (medio), alto mm
VENAS = [
    # safena mayor
    ([('m', 122, 0.135), ('m', 108, 0.20), ('m', 96, 0.30), ('m', 84, 0.40), ('m', 76, 0.48), ('m', 68, 0.555), ('m', 80, 0.62), ('m', 96, 0.70), ('m', 112, 0.80)], 1.25, 0.85),
    # safena menor
    ([('l', 42, 0.135), ('l', 24, 0.20), ('l', 8, 0.28), ('m', 3, 0.38), ('m', 0, 0.46), ('l', 2, 0.52)], 1.1, 0.65),
    # ramas de la pantorrilla
    ([('m', 88, 0.37), ('m', 66, 0.405), ('m', 50, 0.44), ('m', 38, 0.485)], 0.9, 0.55),
    ([('m', 99, 0.27), ('m', 76, 0.295), ('m', 50, 0.315), ('m', 22, 0.325), ('l', 4, 0.30)], 0.85, 0.5),
    ([('l', 6, 0.36), ('l', 28, 0.39), ('l', 46, 0.44), ('l', 52, 0.49)], 0.85, 0.5),
    # canilla y costado de afuera
    ([('l', 152, 0.16), ('l', 144, 0.24), ('l', 138, 0.32), ('l', 128, 0.41), ('l', 122, 0.49)], 1.0, 0.6),
    ([('l', 141, 0.29), ('l', 158, 0.335), ('m', 176, 0.375), ('m', 160, 0.42), ('m', 138, 0.455)], 0.8, 0.45),
    ([('l', 82, 0.20), ('l', 72, 0.29), ('l', 78, 0.38), ('l', 90, 0.46)], 0.9, 0.5),
    # rodilla y cuadriceps bajo
    ([('m', 82, 0.615), ('m', 112, 0.635), ('m', 140, 0.61), ('m', 156, 0.655), ('m', 172, 0.71), ('l', 168, 0.77)], 0.95, 0.55),
    ([('m', 150, 0.635), ('m', 132, 0.675), ('m', 118, 0.725)], 0.75, 0.4),
    ([('l', 124, 0.60), ('l', 112, 0.67), ('l', 122, 0.735), ('l', 136, 0.79)], 0.85, 0.45),
    ([('l', 150, 0.50), ('l', 140, 0.545), ('l', 126, 0.585)], 0.7, 0.4),
]
def catmull(P, n):
    P = np.asarray(P, float); Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = Q[i:i + 4]; t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return np.vstack(out + [P[-1:]])
def main(out, vista=None):
    parts, sc = leg_parts('B')
    rng = np.random.default_rng(7)
    H = np.zeros((N, N), np.float32); MK = np.zeros((N, N), bool)
    yy, xx = np.mgrid[0:N, 0:N]
    for side, (P, uv, D) in zip('lr', parts):
        nr, W = P.shape[:2]; th = D['th']; ys = D['y']; sg = 1 if side == 'l' else -1
        gi, gj = np.mgrid[0:nr, 0:W]
        pts = uv.reshape(-1, 2) * N - 0.5
        ip = LinearNDInterpolator(pts, np.stack([gi.ravel(), gj.ravel()], 1).astype(float))
        x0, x1 = int(max(pts[:, 0].min() - 2, 0)), int(min(pts[:, 0].max() + 3, N)); y0, y1 = int(max(pts[:, 1].min() - 2, 0)), int(min(pts[:, 1].max() + 3, N))
        ij = ip(np.stack([xx[y0:y1, x0:x1].ravel(), yy[y0:y1, x0:x1].ravel()], 1))
        ok = np.isfinite(ij[:, 0])
        pos = np.stack([map_coordinates(P[..., k], [ij[ok, 0], ij[ok, 1]], order=1) for k in range(3)], 1)
        # puntos de las venas sobre la superficie
        def surf(a, y):
            fi = np.interp(y, ys, np.arange(nr)); fj = ((a - th[0]) % (2 * np.pi)) / (2 * np.pi / (W - 1))
            return np.stack([map_coordinates(P[..., k], [fi, fj], order=1) for k in range(3)], 1)
        VP = []; VW = []; VH = []
        for ctrl, w, h in VENAS:
            c = np.array([[(180 + sg * d) if s == 'm' else (180 - sg * d), y] for s, d, y in ctrl], float)
            c = catmull(c, 60); t = np.linspace(0, 1, len(c))
            f1, f2, f3 = rng.uniform(0, 6.28, 3)
            c[:, 0] += 3.2 * np.sin(9 * t * len(ctrl) / 4 + f1) + 1.6 * np.sin(23 * t * len(ctrl) / 4 + f2)      # serpenteo
            c[:, 1] += 0.004 * np.sin(13 * t * len(ctrl) / 4 + f3)
            hh = h * ss(0, 0.10, t) * (1 - ss(0.88, 1.0, t)) * (0.8 + 0.2 * np.sin(17 * t + f2))
            hh = hh * (1 - 0.6 * ss(0.70, 0.80, c[:, 1]))                # bajo el short casi nada
            VP.append(surf(np.deg2rad(c[:, 0]), c[:, 1])); VW.append(np.full(len(c), w)); VH.append(hh)
        VP = np.vstack(VP); VW = np.concatenate(VW) * 1e-3; VH = np.concatenate(VH) * 1e-3
        d, k = cKDTree(VP).query(pos, distance_upper_bound=0.006)
        hit = np.isfinite(d); hv = np.zeros(len(pos), np.float32)
        hv[hit] = VH[k[hit]] * np.exp(-(d[hit] / VW[k[hit]]) ** 2)
        sub = np.zeros(ok.shape, np.float32); sub[ok] = hv
        blk = H[y0:y1, x0:x1]; m2 = ok.reshape(blk.shape)
        blk[m2] = sub.reshape(blk.shape)[m2]; MK[y0:y1, x0:x1] |= m2
        print(side, 'texeles', int(ok.sum()), 'con vena', int((hv > 2e-5).sum()), 'alto max %.2f mm' % (hv.max() * 1e3))
    iy, ix = distance_transform_edt(~MK, return_distances=False, return_indices=True); Hf = H[iy, ix]
    Hf = gaussian_filter(Hf, 0.7)
    tex_m = 1.0 / (sc * N) if sc > 1 else 1.0 / (1.164 * N)          # metros por texel
    dv, du = np.gradient(Hf); du /= tex_m; dv /= tex_m
    A = np.zeros((N, N, 4), np.float32)
    A[..., 0] = np.clip(0.5 - 0.5 * du, 0, 1); A[..., 1] = np.clip(0.5 + 0.5 * dv, 0, 1)
    A[..., 2] = np.clip(Hf / 0.0007, 0, 1); A[..., 3] = 128 / 255.0
    print('pendiente max %.2f, m por texel %.5f' % (max(np.abs(du).max(), np.abs(dv).max()), tex_m))
    hd = open(ARM, 'rb').read()[:148]
    mp = [A]
    while min(mp[-1].shape[:2]) > 1:
        c = mp[-1]; mp.append(0.25 * (c[0::2, 0::2] + c[1::2, 0::2] + c[0::2, 1::2] + c[1::2, 1::2]))
    open(out, 'wb').write(hd + b''.join(np.clip(np.round(x * 255), 0, 255).astype(np.uint8).tobytes() for x in mp))
    np.save(os.path.splitext(out)[0] + '_alto.npy', Hf.astype(np.float16))
    if vista:
        from PIL import Image
        Image.fromarray((np.clip(A[..., :3], 0, 1) * 255).astype(np.uint8)).save(vista)
if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
