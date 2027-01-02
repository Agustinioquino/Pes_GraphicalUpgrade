# (31/12 vcc50i) Vista previa de "la luz sigue al musculo" con la malla del juego (thigh_short.fmdl vivo): pierna relajada, tensa HOY (la piel se
# mueve, la normal no) y tensa CON EL ARREGLO (normal inclinada con los vecinos de datos_luz_musculo.py, igual que PesLegTilt). No es captura.
# Uso: python3 luz_musculo_vista.py <thigh_short.fmdl> <pes_limb_thigh2_short.dds NUEVO> <salida.png> [x263 = 0.71]
import sys, os, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(AQUI)); sys.path.insert(0, AQUI)
from fmdl import Fmdl, meshes
from datos_luz_musculo import rd, base, EXTRA
from PIL import Image, ImageDraw, ImageFont
def raster(P, Nrm, F, R, W, H, esc, cx, cy):
    """ortografica: R filas = (derecha, arriba, hacia la camara). Devuelve normal por pixel (H, W, 3) y mascara"""
    Q = P @ R.T; X = (Q[:, 0] - cx) * esc + W / 2; Y = H / 2 - (Q[:, 1] - cy) * esc; Z = Q[:, 2]
    zb = np.full((H, W), -1e9); NO = np.zeros((H, W, 3)); 
    for t in F:
        x, y, z = X[t], Y[t], Z[t]
        d = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(d) < 1e-9: continue
        x0, x1 = int(max(np.floor(x.min()), 0)), int(min(np.ceil(x.max()), W - 1)); y0, y1 = int(max(np.floor(y.min()), 0)), int(min(np.ceil(y.max()), H - 1))
        if x1 < x0 or y1 < y0: continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        l0 = ((y[1] - y[2]) * (xs - x[2]) + (x[2] - x[1]) * (ys - y[2])) / d; l1 = ((y[2] - y[0]) * (xs - x[2]) + (x[0] - x[2]) * (ys - y[2])) / d; l2 = 1 - l0 - l1
        ins = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        if not ins.any(): continue
        zz = l0 * z[0] + l1 * z[1] + l2 * z[2]; sub = zb[y0:y1 + 1, x0:x1 + 1]; m = ins & (zz > sub)
        if not m.any(): continue
        sub[m] = zz[m]; nn = l0[..., None] * Nrm[t[0]] + l1[..., None] * Nrm[t[1]] + l2[..., None] * Nrm[t[2]]; NO[y0:y1 + 1, x0:x1 + 1][m] = nn[m]
    return NO, zb > -1e8
def luz(NO, mk, R, Ld):
    n = NO / (np.linalg.norm(NO, axis=2, keepdims=True) + 1e-9); V = R[2]; L = Ld / np.linalg.norm(Ld); Hh = (L + V) / np.linalg.norm(L + V)
    nl = (n @ L); dif = np.clip(nl, 0, 1) * 0.5 + np.clip(nl * 0.5 + 0.5, 0, 1) ** 2 * 0.22      # sol + envoltura de la piel
    amb = 0.16 + 0.10 * np.clip(n @ np.array([0, 1.0, 0]), -1, 1)
    sp = np.clip(n @ Hh, 0, 1) ** 28 * 0.20 * (nl > 0)
    col = np.array([0.86, 0.62, 0.50])[None, None] * (dif * 2.1 + amb)[..., None] * np.array([1.0, 0.96, 0.90]) + sp[..., None]
    out = np.where(mk[..., None], col, np.array([0.075, 0.08, 0.09])); return (np.clip(out, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)
def main(fm, dds, sal, kc=0.71):
    kc = float(kc); m = meshes(Fmdl(fm))[0]; P = m['pos'].astype(np.float64); N = m['nrm'][:, :3].astype(np.float64); F = np.asarray(m['faces']).reshape(-1, 3); nv = len(P)
    hdr, L = rd(dds); assert L.shape[1] == nv + EXTRA; E = L[2:6, :nv].transpose(1, 0, 2).reshape(nv, 16).astype(np.float64)
    VI = L[0, EXTRA:, :2].astype(int); VL = L[0, EXTRA:, 2:].astype(np.float64); n, e1, e2 = base(N)
    ten = np.zeros(16); ten[[0, 1, 2, 4, 5, 6, 7, 8, 9]] = 1.0          # cuadriceps, isquios, gemelos, soleo y tibial a tope
    b = (E @ ten) * kc; g = np.zeros((nv, 3))
    for j, e in enumerate((e1, e2)):
        hay = VL[:, j] != 0.0; g += np.where(hay, (b[VI[:, j]] - b) / np.where(hay, VL[:, j], 1.0), 0.0)[:, None] * e
    N2 = n - g; N2 /= np.linalg.norm(N2, axis=1, keepdims=True); P1 = P + n * b[:, None]
    izq = P[:, 0] > 0; sel = izq[F].all(1); Fi = F[sel]
    W, H = 430, 1000; esc = H / 0.90; filas = []
    for nm, ang, Ld in (('de frente', 25.0, (0.75, 0.55, 0.35)), ('de atras', 200.0, (-0.80, 0.50, -0.30))):
        a = np.radians(ang); R = np.array([[np.cos(a), 0, -np.sin(a)], [0, 1, 0], [np.sin(a), 0, np.cos(a)]]); Ld = np.array(Ld)
        c = (P[izq] @ R.T); cx = (c[:, 0].min() + c[:, 0].max()) / 2; cy = (c[:, 1].min() + c[:, 1].max()) / 2
        col = [luz(*raster(Pp, Nn, Fi, R, W, H, esc, cx, cy), R, Ld) for Pp, Nn in ((P, n), (P1, n), (P1, N2))]
        dif = np.abs(col[2].astype(int) - col[1].astype(int)).sum(2); filas.append((nm, col, dif))
    pad = 46; img = Image.new('RGB', (3 * W + 4 * 8, 2 * (H + pad) + 34), (19, 21, 24)); d = ImageDraw.Draw(img)
    try: f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 19); f2 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 15)
    except Exception: f = f2 = ImageFont.load_default()
    d.text((10, 6), 'La luz sigue al musculo. Malla del juego (thigh_short), vista mia, NO es captura. Musculos a tope, x263 = %.2f' % kc, fill=(235, 235, 235), font=f2)
    for r, (nm, col, dif) in enumerate(filas):
        for c, (im, tt) in enumerate(zip(col, ('RELAJADA', 'TENSA HOY (la luz no cambia)', 'TENSA CON EL ARREGLO'))):
            x = 8 + c * (W + 8); y = 34 + r * (H + pad); img.paste(Image.fromarray(im), (x, y + pad - 8)); d.text((x + 6, y + 8), '%s, %s' % (tt, nm), fill=(255, 190, 60) if c == 2 else (230, 230, 230), font=f2)
        print('%s: pixeles de la pierna que cambian mas de 4 %% de brillo: %.0f %%; cambio maximo %.0f %%' % (nm, 100 * (dif[dif > 0] > 30).mean() if (dif > 0).any() else 0, dif.max() / 7.65))
    img.save(sal); print(sal, img.size)
if __name__ == '__main__': main(*sys.argv[1:5])
