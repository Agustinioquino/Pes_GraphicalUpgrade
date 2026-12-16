# tatuaje de la pierna izquierda de Messi (pantorrilla): manga negra solida desde el tobillo hasta abajo de la rodilla, con piel en negativo:
# "10" y pelota en la canilla, manos de Thiago y su nombre atras. Se dibuja en un mapa (vuelta de la pierna x altura) y se pasa a la UV
# nueva de la pierna (thigh_*). Tinta = capa multiplicativa sobre la piel nueva (poros y relieve siguen debajo), negro un poco azulado.
import sys, os, numpy as np
OUTD = os.path.abspath('.') + '/'; os.chdir('/home/user/w/piernas/modelo')
sys.path.insert(0, '/home/user/w/piernas/modelo')
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy.ndimage import gaussian_filter
from exportar import SP, Fmdl
from bake import uv_raster
from ajustar_ropa import frame
sys.path.insert(0, '/home/user/w/messi_cuerpo/brazo'); from lab import rgb2lab, lab2rgb
N = 4096
# --- mapa del tatuaje: x = arco (m) alrededor de la pierna desde la canilla (0) hacia afuera, y = altura (m)
PX = 4000.0                      # px por metro (0.25 mm)
C0 = 0.40                         # vuelta maxima (m) que se dibuja
Y0, Y1 = 0.08, 0.56
W, H = int(C0 * PX), int((Y1 - Y0) * PX)
def XY(x, y): return (x * PX, (Y1 - y) * PX)
ink = Image.new('L', (W, H), 0); d = ImageDraw.Draw(ink)
rng = np.random.default_rng(10)
# borde de arriba organico (mas alto atras), abajo a 3 cm del tobillo
xs = np.linspace(0, C0, 400)
def top(x):
    u = x / C0
    return 0.455 + 0.025 * (0.5 - 0.5 * np.cos(2 * np.pi * u)) + 0.006 * np.sin(2 * np.pi * u * 5 + 1) + 0.003 * np.sin(2 * np.pi * u * 11)
def bot(x): u = x / C0; return 0.128 + 0.004 * np.sin(2 * np.pi * u * 3)
poly = [XY(x, top(x)) for x in xs] + [XY(x, bot(x)) for x in xs[::-1]]
d.polygon(poly, fill=255)
# negativos (piel): "10" y pelota en la canilla (algo hacia afuera), manos y nombre de Thiago atras / adentro
neg = Image.new('L', (W, H), 0); dn = ImageDraw.Draw(neg)
f10 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf', int(0.058 * PX))
cx = 0.035
dn.text(XY(cx, 0.425), '10', font=f10, fill=255, anchor='mm')
# pelota: anillo + pentagonos (lineas de piel)
bx, by, br = 0.04, 0.335, 0.022
X0, Yb = XY(bx, by); R = br * PX
dn.ellipse([X0 - R, Yb - R, X0 + R, Yb + R], outline=255, width=int(0.0022 * PX))
for k in range(5):
    a = 2 * np.pi * k / 5 - np.pi / 2
    pts = [(X0 + 0.38 * R * np.cos(a + 2 * np.pi * j / 5), Yb + 0.38 * R * np.sin(a + 2 * np.pi * j / 5)) for j in range(5)]
dn.polygon([(X0 + 0.38 * R * np.cos(-np.pi / 2 + 2 * np.pi * j / 5), Yb + 0.38 * R * np.sin(-np.pi / 2 + 2 * np.pi * j / 5)) for j in range(5)], fill=255)
for j in range(5):
    a = -np.pi / 2 + 2 * np.pi * j / 5
    dn.line([(X0 + 0.38 * R * np.cos(a), Yb + 0.38 * R * np.sin(a)), (X0 + R * np.cos(a), Yb + R * np.sin(a))], fill=255, width=int(0.0016 * PX))
# manos de Thiago (bebe: 6 cm), palma + dedos, contorno de tinta adentro
def mano(xc, yc, s, ang, flip):
    """huella de mano de bebe: palma redondeada, 4 dedos abiertos en abanico y pulgar al costado (flip = -1 mano izquierda)"""
    m = Image.new('L', (W, H), 0); dm = ImageDraw.Draw(m)
    X, Y = XY(xc, yc); S = s * PX
    dm.ellipse([X - 0.30 * S, Y - 0.22 * S, X + 0.30 * S, Y + 0.30 * S], fill=255)              # palma
    dm.ellipse([X - 0.26 * S, Y + 0.10 * S, X + 0.26 * S, Y + 0.40 * S], fill=255)              # talon de la mano
    for k, (ad, ln) in enumerate(((-26, 0.36), (-9, 0.42), (8, 0.40), (24, 0.32))):
        a = np.radians(ad * flip); bx = X + flip * (-0.21 + 0.14 * k) * S; by = Y - 0.16 * S + abs(k - 1.5) * 0.03 * S
        ex = bx + np.sin(a) * ln * S; ey = by - np.cos(a) * ln * S; wd = 0.075 * S
        dm.line([(bx, by), (ex, ey)], fill=255, width=int(2 * wd)); dm.ellipse([ex - wd, ey - wd, ex + wd, ey + wd], fill=255)
    a = np.radians(-62 * flip); bx = X - flip * 0.24 * S; by = Y + 0.10 * S; ln = 0.30 * S; wd = 0.085 * S
    ex = bx + np.sin(a) * ln; ey = by - np.cos(a) * ln
    dm.line([(bx, by), (ex, ey)], fill=255, width=int(2 * wd)); dm.ellipse([ex - wd, ey - wd, ex + wd, ey + wd], fill=255)
    return m.rotate(ang, center=(X, Y), resample=Image.BILINEAR)
for xc, yc, ang, fl in ((0.170, 0.395, 10, -1), (0.232, 0.400, -8, 1)):
    h = mano(xc, yc, 0.058, ang, fl)
    neg.paste(255, (0, 0), h)
fth = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf', int(0.016 * PX))
dn.text(XY(0.201, 0.352), 'Thiago', font=fth, fill=255, anchor='mm')
# lineas finas de piel cerca del borde (ornamento)
for k in range(9):
    x = 0.02 + k * 0.042
    pts = [XY(x + 0.01 * np.sin(t * 9), top(x) - 0.012 - t * 0.05) for t in np.linspace(0, 1, 30)]
    dn.line(pts, fill=255, width=int(0.0009 * PX))
inkm = np.array(ink).astype(np.float32) / 255 * (1 - np.array(neg).astype(np.float32) / 255)
inkm = gaussian_filter(inkm, 1.6)               # borde de tinta curada (~0.4 mm)
Image.fromarray((255 - inkm * 255).astype(np.uint8)).resize((W // 4, H // 4)).save(OUTD + 'mapa_tatuaje.png')
np.save(OUTD + 'mapa.npy', inkm.astype(np.float16))
# --- pasar a la UV: pierna izquierda de thigh_short nueva
F0 = Fmdl('/home/user/w/piernas/modelo/out_B/thigh_short.fmdl'); M = SP.read_mesh(F0, 0)
at = {vf['usage']: SP.decode(vf, SP.get_attr(M, vf)) for vf in M['vfs']}
P = at[0][:, :3].astype(float); UV = at[8][:, :2].astype(float); Fc = M['faces']
left = (P[Fc][:, :, 0] > 0).all(1)
tid, bar = uv_raster(UV, Fc[left], N); Fl = Fc[left]
ok = tid >= 0
Q = (P[Fl[tid[ok]]] * bar[ok][:, :, None]).sum(1)
c, f, s, i, t = frame('l', Q[:, 1])
q = Q - c; th = np.arctan2((q * s).sum(1), (q * f).sum(1))           # 0 = canilla, + hacia afuera
r = np.linalg.norm(q - (q * np.array([0, 1, 0])).sum(1)[:, None] * np.array([0, 1, 0]), axis=1)
x = np.mod(th, 2 * np.pi) * r                                       # arco desde la canilla hacia afuera
yy = Q[:, 1]
px = np.clip((x * PX).astype(int), 0, W - 1); py = np.clip(((Y1 - yy) * PX).astype(int), 0, H - 1)
val = np.where((x < C0) & (yy > Y0) & (yy < Y1), inkm[py, px], 0.0)
# en la costura de la vuelta (x cerca de C0 / 0) se cierra: arco total por altura
circ = 2 * np.pi * r
val = np.where(x > C0, np.interp(yy, [0, top(0) - 0.01, top(0) + 0.01, 1], [1, 1, 0, 0]) * (yy > bot(0)), val)
INK = np.zeros((N, N), np.float32); INK[ok] = val
# --- piel base: thigh_3 nueva llevada al tono de Messi (mismo corrimiento Lab que el brazo)
base = np.array(Image.open('/home/user/w/piernas/modelo/tex/thigh_3_bsm_4096.png').convert('RGB')).astype(np.float32) / 255
base = lab2rgb(rgb2lab(base) + np.array([-1.24, -0.62, -6.03])).astype(np.float32)
lin = lambda c: np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
srgb = lambda c: np.where(c > 0.0031308, 1.055 * np.clip(c, 0, 1) ** (1 / 2.4) - 0.055, 12.92 * c)
T = np.array([0.075, 0.085, 0.105])                                  # tinta negra curada (lineal): negro algo azulado
noise = gaussian_filter(np.random.default_rng(3).standard_normal((N, N)).astype(np.float32), 6) * 0.9
Tm = T[None, None, :] * (1 + 0.25 * noise[..., None])
a = INK[..., None]
out = srgb(lin(base) * (1 - a + a * Tm))
out = np.clip(out, 0, 1)
np.save(OUTD + 'thigh_messi.npy', (out * 255 + .5).astype(np.uint8))
Image.fromarray((out * 255 + .5).astype(np.uint8)).save(OUTD + 'thigh_bsm_messi.png')
Image.fromarray((out * 255 + .5).astype(np.uint8)).resize((1024, 1024)).save(OUTD + 'vista_thigh_bsm_messi.jpg')
print('texeles con tinta', (INK > 0.5).sum())
