# PES21 FX (06/12 55gg2s) vista previa v2: misma malla real de 111009 y la misma cuenta del VS que vista_previa.py, pero
# con muestreo bilineal, 2x de supermuestreo y mas zoom. Izquierda: lo instalado (textura de la cara + curva + 1 capa extra).
# Derecha: v2 (textura nueva 2048, curva, sin capa extra). Uso: python vista_previa2.py datos alfa_juego.png alfa_v2.png salida.png
import sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import vista_previa as vp

def sample_bilinear(A, uv):
    h, w = A.shape
    x = np.mod(uv[..., 0], 1.0) * w - 0.5; y = np.clip(uv[..., 1], 0, 1) * h - 0.5
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx = x - x0; fy = y - y0
    x0c, x1c = np.clip(x0, 0, w - 1), np.clip(x0 + 1, 0, w - 1); y0c, y1c = np.clip(y0, 0, h - 1), np.clip(y0 + 1, 0, h - 1)
    return (A[y0c, x0c] * (1 - fx) + A[y0c, x1c] * fx) * (1 - fy) + (A[y1c, x0c] * (1 - fx) + A[y1c, x1c] * fx) * fy

vp.sample_alpha = sample_bilinear

def panel(V, T, A, P, yaw, pitch, L, W, H, scale, SS=2):
    center = np.array([-0.0268, 1.6965, 0.157])
    R = vp.rot(yaw, pitch)
    layers = vp.build(V, T, P, True)
    Ws, Hs, sc = W * SS, H * SS, scale * SS
    sh = vp.shadow_map(layers, T, A, R, Ws, Hs, center, sc, L, P)
    bg = vp.eye_bg(Ws, Hs, R, center, sc, sh)
    ink = vp.raster(layers, T, A, R, Ws, Hs, center, sc, [0.06, 0.045, 0.04])
    img = bg * (1 - ink[..., 3:4]) + ink[..., :3] * ink[..., 3:4]
    img = img.reshape(H, SS, W, SS, 3).mean((1, 3))
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)

if __name__ == "__main__":
    d, fa, fb, out = sys.argv[1:5]
    V, T = vp.load(d)
    T = np.array([t for t in T if (V[list(t), 0] < 0).all()])
    A0 = np.asarray(Image.open(fa).convert("L")).astype(float) / 255.0
    A1 = np.asarray(Image.open(fb).convert("L")).astype(float) / 255.0
    L = np.array([0.35, 0.85, 0.4])
    W, H = 640, 360
    rows = []
    for (yaw, pitch, sc) in [(0.0, 0.0, 20000.0), (-0.6, 0.25, 20000.0), (-1.25, 0.0, 20000.0)]:
        a = panel(V, T, A0, [1, 1, 0.85, 1], yaw, pitch, L, W, H, sc)
        b = panel(V, T, A1, [0, 0.7, 0.85, 1], yaw, pitch, L, W, H, sc)
        rows.append(np.concatenate([a, np.full((H, 8, 3), 255, np.uint8), b], 1))
        rows.append(np.full((8, rows[-1].shape[1], 3), 255, np.uint8))
    im = Image.fromarray(np.concatenate(rows[:-1], 0))
    dr = ImageDraw.Draw(im)
    dr.text((8, 4), "INSTALADO (textura de la cara + 1 capa extra)", fill=(0, 0, 0))
    dr.text((656, 4), "V2 (textura nueva 2048, menos pelos, mas cortos, sin capa extra)", fill=(0, 0, 0))
    im.save(out)
