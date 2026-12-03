# union brazo / torso de cerca, con las NORMALES DEL ARCHIVO (como las usa el juego, sin normal map): arriba el modelo unico, abajo antes
# Uso: python3 ver_union.py <unico.fmdl> <antes cuerpo.fmdl> <arm.fmdl> <salida.png>
import sys, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", ".."), os.path.join(HERE, "..", "escultura")]
import render_soft as RS
from fmdl import Fmdl, meshes
from PIL import Image, ImageDraw, ImageFont
SK = (0.80, 0.60, 0.50)
def partes(f, ks):
    M = meshes(Fmdl(f)); o = []
    for k in ks:
        m = M[k]; N = m["nrm"][:, :3].astype(float); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
        o.append((m["pos"].astype(float), m["faces"].reshape(-1, 3)[:, ::-1], SK, N))
    return o
uno, antes, arm, out = sys.argv[1:5]
filas = [("MODELO UNICO (torso + brazos, una sola superficie)", partes(uno, (1, 2, 3, 4))), ("ANTES (torso y brazo por separado)", partes(antes, (1, 2, 3)) + partes(arm, (0,)))]
vistas = [(0, 0, "frente"), (55, 0, "3/4 frente"), (125, 0, "3/4 espalda"), (180, 0, "espalda"), (20, 55, "desde arriba")]; tam = (560, 560); fil = []
for _, ms in filas: fil.append(np.concatenate([RS.dibujar(ms, y, p, centro=(0.205, 1.40, 0.03), alto=0.34, tam=tam) for y, p, _ in vistas], 1))
img = Image.fromarray((np.clip(np.concatenate(fil, 0), 0, 1) * 255).astype(np.uint8)); dr = ImageDraw.Draw(img); f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
for i, (nm, _) in enumerate(filas):
    for j, (_, _, vn) in enumerate(vistas): dr.text((j * tam[0] + 10, i * tam[1] + 8), nm if j == 0 else vn, font=f, fill=(255, 255, 255))
img.save(out)
