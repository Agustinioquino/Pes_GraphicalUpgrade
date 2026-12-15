"""(15/12) Parche de campeon COPA AMERICA 2024 redibujado limpio (vector), en vez de pegar la foto (Agustin: "el metodo de
plasmarlo es bastante malo"). Calcado de la foto del kit real: escudo con borde crema y filete dorado, fondo dorado con
brillo (lentejuela / metalizado), "CONMEBOL" chico, "COPA AMERICA", copa (boca dorada, cuerpo crema con banda dorada y
ondas), franja "CAMPEON" y "2024".
Salida: RGBA (color + silueta en alfa) y altura en gris (relieve para el tipo metal). Se pega con kits_hd.py --foto <png>
(si la foto trae alfa, se usa tal cual: sin igualar color ni recortar fondo).
uso: python3 parche_copa_2024.py salida.png [ancho=1024]"""
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FB = '/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf'
CREMA = (246, 236, 205); ORO = (205, 158, 62); ORO_OSC = (160, 112, 38); ORO_CL = (236, 196, 110)


def escudo(W, H, ins=0.0):
    """contorno del escudo (fraccion ins hacia adentro): arriba recto con puntas redondeadas, lados rectos, abajo cierra en curva
    hasta la punta. Se arma la mitad derecha y se refleja."""
    m = ins
    x1, y0 = 0.98 - m, 0.02 + m
    ys, yb, r = 0.55, 0.985 - m * 1.25, 0.06
    half = [(0.5, y0)]
    for a in np.linspace(1.5 * np.pi, 2 * np.pi, 8): half.append((x1 - r + r * np.cos(a), y0 + r + r * np.sin(a)))
    half.append((x1, ys))
    for t in np.linspace(0, 1, 32)[1:]:
        half.append((x1 + (0.5 - x1) * t ** 1.6, ys + (yb - ys) * np.sin(t * np.pi / 2)))
    left = [(1 - x, y) for x, y in half[::-1]][1:-1]
    return [(x * W, y * H) for x, y in half + left]


def texto(d, cx, cy, s, size, fill, W, track=0.04):
    f = ImageFont.truetype(FB, int(size))
    widths = [d.textlength(c, font=f) for c in s]
    tot = sum(widths) + track * size * (len(s) - 1)
    x = cx * W - tot / 2
    for c, wc in zip(s, widths):
        d.text((x, cy), c, font=f, fill=fill, anchor='ls'); x += wc + track * size


def main(out, W=1024):
    H = int(W * 1.24)
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    hgt = Image.new('L', (W, H), 0); dh = ImageDraw.Draw(hgt)
    d.polygon(escudo(W, H), fill=CREMA + (255,)); dh.polygon(escudo(W, H), fill=150)
    d.polygon(escudo(W, H, 0.045), fill=ORO_OSC + (255,))
    d.polygon(escudo(W, H, 0.055), fill=ORO + (255,)); dh.polygon(escudo(W, H, 0.055), fill=110)
    # brillo de lentejuela / metalizado: puntos dorados claros y oscuros (se ve como el campo de la foto)
    rng = np.random.default_rng(7)
    field = np.zeros((H, W), np.float32)
    n = int(W * H / 90)
    ys, xs = rng.integers(0, H, n), rng.integers(0, W, n)
    field[ys, xs] = rng.normal(0, 1, n)
    from scipy import ndimage
    field = ndimage.gaussian_filter(field, W / 700)
    field = field / (np.abs(field).max() + 1e-6)
    mk = Image.new('L', (W, H), 0); ImageDraw.Draw(mk).polygon(escudo(W, H, 0.055), fill=255)
    mk = np.asarray(mk) > 0
    a = np.asarray(img).astype(np.float32)
    g = np.clip(field * 2.2, -1, 1)[..., None]
    a[..., :3] = np.where(mk[..., None], a[..., :3] + g * 38, a[..., :3])
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(img)
    # letras de arriba
    texto(d, 0.5, 0.115 * H, 'CONMEBOL', W * 0.045, CREMA, W, 0.10); texto(dh, 0.5, 0.115 * H, 'CONMEBOL', W * 0.045, 200, W, 0.10)
    texto(d, 0.5, 0.195 * H, 'COPA AMÉRICA', W * 0.092, CREMA, W, 0.02); texto(dh, 0.5, 0.195 * H, 'COPA AMÉRICA', W * 0.092, 230, W, 0.02)
    # copa: boca, cuerpo (ovalo), pie
    cx = 0.5 * W
    def ov(x0, y0, x1, y1, f, hv):
        d.ellipse((x0 * W, y0 * H, x1 * W, y1 * H), fill=f); dh.ellipse((x0 * W, y0 * H, x1 * W, y1 * H), fill=hv)
    d.rounded_rectangle((0.40 * W, 0.595 * H, 0.60 * W, 0.655 * H), radius=W * 0.02, fill=CREMA); dh.rectangle((0.40 * W, 0.595 * H, 0.60 * W, 0.655 * H), fill=210)
    d.rectangle((0.445 * W, 0.56 * H, 0.555 * W, 0.61 * H), fill=ORO_CL)
    def vaso(ins):   # perfil de la copa: hombro ancho arriba, se afina hacia el pie
        ts = np.linspace(0, 1, 60); y0, y1 = 0.30, 0.585
        r = np.array([0.185 * np.sin(np.pi * (0.18 + 0.82 * t ** 0.85)) ** 0.55 for t in ts]) - ins
        r = np.maximum(r, 0.045 - ins)
        L = [(0.5 - ri, y0 + (y1 - y0) * t) for t, ri in zip(ts, r)]; R = [(0.5 + ri, y0 + (y1 - y0) * t) for t, ri in zip(ts, r)]
        return [(x * W, y * H) for x, y in L + R[::-1]]
    d.polygon(vaso(0.0), fill=CREMA); dh.polygon(vaso(0.0), fill=225)
    d.polygon(vaso(0.016), fill=(250, 244, 225)); dh.polygon(vaso(0.016), fill=235)
    d.rounded_rectangle((0.36 * W, 0.235 * H, 0.64 * W, 0.305 * H), radius=W * 0.03, fill=CREMA); dh.rectangle((0.36 * W, 0.235 * H, 0.64 * W, 0.305 * H), fill=225)
    d.rounded_rectangle((0.378 * W, 0.249 * H, 0.622 * W, 0.291 * H), radius=W * 0.02, fill=ORO)
    # parte de arriba del cuerpo dorada (cupula) y banda / barrido dorado
    body = Image.new('L', (W, H), 0); ImageDraw.Draw(body).polygon(vaso(0.016), fill=255)
    gold = Image.new('L', (W, H), 0); dg = ImageDraw.Draw(gold)
    dg.ellipse((0.30 * W, 0.24 * H, 0.70 * W, 0.40 * H), fill=255)                       # hombro dorado
    dg.polygon([(0.30 * W, 0.435 * H), (0.70 * W, 0.40 * H), (0.70 * W, 0.432 * H), (0.30 * W, 0.475 * H)], fill=255)   # barrido
    gm = Image.fromarray((np.asarray(gold) & np.asarray(body)).astype(np.uint8))
    img.paste(Image.new('RGBA', (W, H), ORO + (255,)), (0, 0), gm)
    d = ImageDraw.Draw(img)
    # ondas (zigzag) en la parte de abajo del cuerpo
    for k, yy in enumerate((0.495, 0.522, 0.549)):
        pts = [(x * W, (yy + (0.008 if i % 2 else -0.008)) * H) for i, x in enumerate(np.linspace(0.33, 0.67, 15))]
        line = Image.new('L', (W, H), 0); ImageDraw.Draw(line).line(pts, fill=255, width=max(2, int(W * 0.012)))
        lm = Image.fromarray((np.asarray(line) & np.asarray(body)).astype(np.uint8))
        img.paste(Image.new('RGBA', (W, H), ORO + (255,)), (0, 0), lm)
    d = ImageDraw.Draw(img)
    # franja CAMPEON entre dos filetes crema, y 2024
    for yy in (0.665, 0.785):
        d.rectangle((0.08 * W, yy * H, 0.92 * W, (yy + 0.012) * H), fill=CREMA); dh.rectangle((0.08 * W, yy * H, 0.92 * W, (yy + 0.012) * H), fill=200)
    texto(d, 0.47, 0.755 * H, 'CAMPEÓN', W * 0.105, CREMA, W, 0.02); texto(dh, 0.47, 0.755 * H, 'CAMPEÓN', W * 0.105, 230, W, 0.02)
    d.rounded_rectangle((0.80 * W, 0.69 * H, 0.88 * W, 0.765 * H), radius=W * 0.012, outline=CREMA, width=max(2, int(W * 0.008)))   # logito
    texto(d, 0.5, 0.875 * H, '2024', W * 0.10, CREMA, W, 0.04); texto(dh, 0.5, 0.875 * H, '2024', W * 0.10, 230, W, 0.04)
    # recorte a la silueta
    sil = Image.new('L', (W, H), 0); ImageDraw.Draw(sil).polygon(escudo(W, H), fill=255)
    img.putalpha(sil)
    img.save(out)
    hgt = Image.fromarray(np.minimum(np.asarray(hgt), np.asarray(sil)).astype(np.uint8)); hgt.save(out.replace('.png', '_altura.png'))
    print('parche', W, 'x', H, '->', out)


if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1024)
