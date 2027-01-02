# PES21 FX (14/12 68b8mw) - hoja comparativa de las texturas de color de iris: ORIGINAL del juego arriba, NUEVA abajo, los 11 colores.
# Uso: python vista_previa_iris.py carpeta_ftex_originales carpeta_png_nuevas salida.png
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ftexio
NAMES = [("00_darkbrown", "castano oscuro"), ("01_brown", "castano"), ("02_lightbrown", "castano claro"), ("03_amber", "ambar"),
         ("04_darkgray", "gris oscuro"), ("05_gray", "gris"), ("06_lightgray", "gris claro"), ("07_blue", "celeste"), ("08_hazel", "avellana"),
         ("09_green", "verde"), ("10_violet", "violeta")]
W = 420; HALF = 0.275; COLS = 6; PAD = 34


def font(sz):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"):
        if os.path.exists(p): return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def crop(im):
    n = im.size[0]; a = int(round((0.5 - HALF) * n)); b = int(round((0.5 + HALF) * n))
    return im.crop((a, a, b, b)).resize((W, W), Image.LANCZOS)


if __name__ == "__main__":
    src, new, out = sys.argv[1:4]
    rows = (len(NAMES) + COLS - 1) // COLS
    sheet = Image.new("RGB", (COLS * W, rows * (2 * W + PAD) + 60), (24, 24, 24))
    d = ImageDraw.Draw(sheet); f = font(22); fs = font(17)
    d.text((14, 16), "Color de iris: ORIGINAL del juego (arriba, 256 px) y NUEVA (abajo, 1024 px), misma zona de la textura", font=f, fill=(240, 240, 240))
    for i, (nm, es) in enumerate(NAMES):
        x = (i % COLS) * W; y = 60 + (i // COLS) * (2 * W + PAD)
        _, o = ftexio.load(os.path.join(src, "eye_color_sub_" + nm + ".ftex"))
        sheet.paste(crop(Image.fromarray(o[..., :3])), (x, y))
        sheet.paste(crop(Image.open(os.path.join(new, "eye_color_sub_" + nm + ".png")).convert("RGB")), (x, y + W))
        d.rectangle((x, y + 2 * W, x + W, y + 2 * W + PAD), fill=(24, 24, 24))
        d.text((x + 8, y + 2 * W + 6), "%s (%s)" % (es, nm), font=fs, fill=(230, 230, 230))
        d.text((x + 8, y + 6), "original", font=fs, fill=(255, 255, 255)); d.text((x + 8, y + W + 6), "nueva", font=fs, fill=(255, 255, 255))
    sheet.save(out)
    print(out, sheet.size)
