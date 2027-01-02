# (21/12 20:44, Agustin: "hay que retocar el mapa de grosor para el sss") MAPA DE GROSOR de la pierna nueva para la luz que cruza la
# piel. El del 19/12 era de la pierna vieja (antes de rehacer la forma desde la anatomia interna) y no coincidia de un borde al otro
# del corte de la UV. Se hornea por vertice y se pasa a la textura por la UV:
#   rojo  = cuanta carne atraviesa la luz que entra por ese punto: rayos hacia adentro de la pierna (el del medio + 6 abiertos 45
#           grados) hasta la pared de enfrente, media armonica (pesa mas el camino corto: tobillo, Aquiles, bordes). raiz(mm / 200)
#   verde = a cuantos mm bajo la piel esta el hueso (modelo interno, anatomia.py: tibia, perone, femur, rotula). mm / 40
#   azul  = sin uso (0)
# El visor lee tmm = r * r * 200, hueso = g * 40 (21/12: tope 200 y no 120, para que el muslo no quede pegado al tope y se vea como
# cambia con la grasa y el esfuerzo). OJO: pes_thick_thigh del juego sigue con tope 120: al llevarlo, hornear con tope=120.
#   uso desde armar_datos.py: grosor_pierna.hornear(P, UV, F, Nrm, y, phi, carpeta_npz) -> imagen (n, n, 3) uint8 + mascara
import numpy as np, os
from scipy import ndimage as nd

def _rayos(o, d, v0, e1, e2, paso=96):
    """distancia (m) al primer triangulo que cruza cada rayo (inf si ninguno); descarta lo que esta a menos de 2 mm (la propia pared)"""
    out = np.full(len(o), np.inf, np.float32)
    for i in range(0, len(o), paso):
        O = o[i:i + paso, None]; D = d[i:i + paso, None]
        h = np.cross(D, e2[None]); a = (e1[None] * h).sum(-1)
        f = 1.0 / np.where(np.abs(a) < 1e-12, 1e-12, a); s = O - v0[None]
        u = f * (s * h).sum(-1); q = np.cross(s, e1[None]); v = f * (D * q).sum(-1); t = f * (e2[None] * q).sum(-1)
        ok = (np.abs(a) > 1e-12) & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0.002)
        out[i:i + paso] = np.where(ok, t, np.inf).min(1)
    return out

def grosor_vertices(P, F, N):
    """mm de carne que cruza la luz que entra por cada vertice (cada pierna contra su propia malla)"""
    P = P.astype(np.float32); T = np.zeros(len(P), np.float32)
    for sg in (1, -1):
        vi = np.where(P[:, 0] * sg > 0)[0]; f = F[(P[F[:, 0], 0] * sg > 0)]
        v0 = P[f[:, 0]]; e1 = P[f[:, 1]] - v0; e2 = P[f[:, 2]] - v0
        n = -N[vi].astype(np.float32); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
        a = np.cross(n, np.array([0, 1, 0], np.float32)); a /= np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-6); b = np.cross(n, a)
        dirs = [n] + [0.7071 * n + 0.7071 * (np.cos(k * np.pi / 3) * a + np.sin(k * np.pi / 3) * b) for k in range(6)]
        inv = np.zeros(len(vi), np.float32); cnt = np.zeros(len(vi), np.float32)
        for k, d in enumerate(dirs):
            t = _rayos(P[vi], d.astype(np.float32), v0, e1, e2); ok = np.isfinite(t) & (t < 0.40); w = 2.0 if k == 0 else 1.0
            inv += np.where(ok, w / np.maximum(t, 1e-4), 0); cnt += ok * w
        T[vi] = np.where(cnt > 0, cnt / np.maximum(inv, 1e-6), 0.12) * 1000.0
    return T

def hueso_mapa(var='B', side='l'):
    """mm de la piel al hueso mas cercano en la rejilla del modelo interno (alto ys, angulo ang). Distancia de verdad al contorno de
    cada hueso (elipse por altura, 96 puntos), no la aproximacion radial de tejido.py, que acercaba de mas el femur a la corva"""
    import anatomia as AN
    f = 'pierna_%s_%s_v10.npz' % (var, side)
    D = np.load(f if os.path.exists(f) else 'pierna_%s_%s.npz' % (var, side)); dg = {}
    AN.rehacer(D, side, var, dg)
    ys, ang, fin, S, c = dg['ys'], dg['ang'], dg['fin'], dg['S'], dg['c']
    u = np.stack([np.sin(ang), np.cos(ang)], 1); H = np.full(fin.shape, 60.0); th = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    for j, y in enumerate(ys):
        t = AN.T(y); Pj = fin[j][:, None] * u
        for n in AN.E:
            if AN.E[n][0] != 'h': continue
            p = AN.params(n, t, AN.VAR[var]['mus'])
            if p is None or p[2] < 0.4 or p[3] < 0.4: continue
            cx, cz, a, b = p; q = c[j] + S[j] * np.array([cx, cz]); a2, b2 = S[j][0] * a, S[j][1] * b
            B = q[None] + np.stack([a2 * np.cos(th), b2 * np.sin(th)], 1)
            d = np.sqrt(((Pj[:, None] - B[None]) ** 2).sum(-1)).min(1)
            d = np.where(((Pj[:, 0] - q[0]) / a2) ** 2 + ((Pj[:, 1] - q[1]) / b2) ** 2 < 1, 0, d)
            H[j] = np.minimum(H[j], d)
    # un hueso de la altura de al lado tambien cuenta (cabeza del perone, rotula): minimo en +-6 mm de alto con su distancia
    H = np.minimum(H, nd.minimum_filter1d(H, 7, axis=0, mode='nearest') + 4.0)
    return ys, ang, H

def hueso_vertices(y, phi, carpeta):
    """mm de la piel al hueso por vertice (y en m, phi en grados: 0 frente, + afuera). Fuera del modelo interno (muslo alto) = 40"""
    import tejido
    aca = os.getcwd(); os.chdir(carpeta)
    try: ys, ang, H = hueso_mapa()
    finally: os.chdir(aca)
    H = np.clip(nd.gaussian_filter(H, (2.0, 2.0), mode=('nearest', 'wrap')), 0, 40)
    h = tejido.muestrear(H, ys, ang, np.clip(y, ys[0], ys[-1]), np.radians(phi))
    k = np.clip((y - 0.70) / 0.05, 0, 1); k = k * k * (3 - 2 * k)          # arriba el femur queda siempre hondo
    return h * (1 - k) + 40.0 * k

def rasterizar(UV, F, A, n):
    """valores por vertice A (nv, k) -> textura (n, n, k) por la UV (px = u * n, py = v * n) + mascara de lo cubierto"""
    A = np.asarray(A, np.float32); im = np.zeros((n, n, A.shape[1]), np.float32); M = np.zeros((n, n), bool); X = UV * n
    for f in F:
        p = X[f]; x0 = max(int(np.floor(p[:, 0].min() - 0.5)), 0); x1 = min(int(np.ceil(p[:, 0].max() + 0.5)), n - 1)
        y0 = max(int(np.floor(p[:, 1].min() - 0.5)), 0); y1 = min(int(np.ceil(p[:, 1].max() + 0.5)), n - 1)
        if x1 < x0 or y1 < y0: continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (p[1, 1] - p[2, 1]) * (p[0, 0] - p[2, 0]) + (p[2, 0] - p[1, 0]) * (p[0, 1] - p[2, 1])
        if abs(d) < 1e-9: continue
        w0 = ((p[1, 1] - p[2, 1]) * (gx - p[2, 0]) + (p[2, 0] - p[1, 0]) * (gy - p[2, 1])) / d
        w1 = ((p[2, 1] - p[0, 1]) * (gx - p[2, 0]) + (p[0, 0] - p[2, 0]) * (gy - p[2, 1])) / d; w2 = 1 - w0 - w1
        ok = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        if not ok.any(): continue
        v = w0[..., None] * A[f[0]] + w1[..., None] * A[f[1]] + w2[..., None] * A[f[2]]
        im[y0:y1 + 1, x0:x1 + 1][ok] = v[ok]; M[y0:y1 + 1, x0:x1 + 1][ok] = True
    return im, M

def hornear(P, UV, F, N, y, phi, carpeta, n=1024, T=None, tope=200.0):
    """-> (imagen uint8 (n, n, 3), mascara, grosor mm por vertice, hueso mm por vertice)"""
    if T is None: T = grosor_vertices(P, F, N)
    H = hueso_vertices(y, phi, carpeta)
    im, M = rasterizar(UV, F, np.stack([T, H], 1), n)
    # suavizado dentro de la isla (6 texeles a 1024: el grosor es de baja frecuencia) y relleno hacia afuera para el filtrado
    w = nd.gaussian_filter(M.astype(np.float32), 6.0 * n / 1024); s = np.stack([nd.gaussian_filter(im[..., k] * M, 6.0 * n / 1024) for k in range(2)], -1)
    im = np.where(M[..., None], s / np.maximum(w, 1e-4)[..., None], 0)
    ii = nd.distance_transform_edt(~M, return_distances=False, return_indices=True); im = im[ii[0], ii[1]]
    out = np.zeros((n, n, 3), np.uint8)
    out[..., 0] = np.clip(np.sqrt(np.clip(im[..., 0], 0, tope) / tope) * 255 + 0.5, 0, 255)
    out[..., 1] = np.clip(im[..., 1] / 40.0 * 255 + 0.5, 0, 255)
    return out, M, T, H
