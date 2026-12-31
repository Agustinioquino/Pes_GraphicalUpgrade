# (31/12 vcc50i) vista previa de las arrugas dinamicas: tile viejo contra tile nuevo + tope, sobre shirt_out del juego con el kit de Argentina.
# Necesita lo mismo que cuello_vista.py (geo.npz, bsm.npy ...) en la carpeta de arriba. Uso: python pliegues_vista.py tile_viejo.dds tile_nuevo.dds salida.png
"""Hace la misma cuenta que el bloque 'arrugas dinamicas' de 7e64 (fila 69 y z22) con una compresion de ejemplo
(costado bajo la axila, panza y borde de la franja), con sol alto (71 grados, como las capturas del 27/12)."""
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
import cuello_vista as cv
def tile(path):
    f = open(path, 'rb').read(); return np.frombuffer(f, np.uint8, 1024 * 1024 * 4, 148).reshape(1024, 1024, 4)
def shade(pid, o, T, tope, capa2, x69=0.5, z69=0.95):
    u1 = o['u1']; alb = cv.bil(cv.bsm, u1)[..., :3] / 255.0
    # compresion de ejemplo (0..1): manchas blandas en UV del kit, como las que manda el simulador de tela
    def blob(c, r): return np.clip(1 - np.linalg.norm((u1 - np.array(c)) / np.array(r), axis=-1), 0, 1)
    # franja ancha que cruza el frente en diagonal + panza: asi se ve la entrada y la salida del pliegue
    sv = np.maximum(blob((0.33, 0.30), (0.16, 0.13)), 0.9 * blob((0.20, 0.42), (0.14, 0.06)))
    amt = np.clip(0.18 + sv * sv * (3 - 2 * sv) * 0.55, 0, 1) * x69
    cdir = np.array([1.0, 0.0]); ax = np.array([-cdir[1], cdir[0]]); sc = 7.0 / z69
    fuv = np.stack([u1 @ ax, u1 @ cdir], -1) * sc
    fo = cv.bil(T, fuv - np.floor(fuv)) / 255.0; fxy = fo[..., :2] * 2 - 1
    pxy = fxy[..., :1] * ax + fxy[..., 1:2] * cdir
    f2uv = fuv * 0.3 + 0.37; f2 = cv.bil(T, f2uv - np.floor(f2uv))[..., :2] / 255.0 * 2 - 1
    pxy = pxy + (f2[..., :1] * ax + f2[..., 1:2] * cdir) * 0.9 * capa2
    pd = pxy * amt[..., None] * 0.9
    if tope > 0:
        L = np.linalg.norm(pd, axis=-1, keepdims=True); pd = pd * tope / np.sqrt(tope * tope + L * L)
    n = o['n'] + o['t1'] * pd[..., :1] + o['b1'] * pd[..., 1:2]
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    cav = 1 - (1 - (0.85 + 0.15 * fo[..., 3])) * amt * 0.6
    Ls = np.array([0.45, 0.88, 0.12]); Ls /= np.linalg.norm(Ls)
    dif = np.clip(n @ Ls, 0, 1); amb = 0.34 + 0.10 * n[..., 1]
    lin = alb ** 2.2 * ((dif * 3.2 + amb * 0.8) * cav)[..., None]
    col = np.clip(lin, 0, 1) ** (1 / 2.2); col[pid == 0] = np.array([0.16, 0.17, 0.19])
    return (col * 255 + 0.5).astype(np.uint8)
if __name__ == '__main__':
    Tv, Tn = tile(sys.argv[1]), tile(sys.argv[2])
    sP = cv.g['sP']; c = sP.mean(0)
    pid, o = cv.raster(cv.rot(np.radians(-38), np.radians(4)), c + np.array([0.02, -0.03, 0]), 2600.0)
    pid = np.where(pid == 2, 1, pid)
    a = shade(pid, o, Tv, 0.0, 1.0); b = shade(pid, o, Tn, 0.30, 0.5)
    x0, x1 = 330, 1170
    S = Image.new('RGB', ((x1 - x0) * 2 + 10, cv.H_ + 60), (18, 18, 20)); S.paste(Image.fromarray(a[:, x0:x1]), (0, 60)); S.paste(Image.fromarray(b[:, x0:x1]), (x1 - x0 + 10, 60))
    d = ImageDraw.Draw(S); F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 26)
    d.text((16, 14), 'ANTES: arrugas de hoy (rayas cortas y filosas)', font=F, fill=(255, 255, 255)); d.text((x1 - x0 + 26, 14), 'DESPUÉS: pliegues largos y blandos, con tope', font=F, fill=(255, 255, 255))
    S.save(sys.argv[3]); print('ok', S.size)
