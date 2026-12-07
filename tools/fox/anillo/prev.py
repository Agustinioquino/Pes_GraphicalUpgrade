# Vista previa: mano derecha viva del juego (hand_r de TorsoBody, textura arm_3_bsm viva) + alianza, sombreado por pixel.
# Piel: textura + difusa; oro: metal (Fresnel de Schlick, reflejo de un entorno de estudio, brillo segun rugosidad).
import sys, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fmdl as F
from handframe import frame, bone_w
from pose_mano import pose_mats, skin, FIST

OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
H = frame('hand_r.fmdl')
fm = F.Fmdl(os.path.join(OUT, '52836/#Win/hand_r.fmdl')); ms = F.meshes(fm)
hand, ring = ms[0], ms[2]
skin_tex = np.asarray(Image.open('arm3.png').convert('RGB'), np.float32) / 255
gold_tex = np.asarray(Image.open('chk_bsm.png').convert('RGB'), np.float32) / 255
srm = np.asarray(Image.open('chk_srm.png').convert('RGB'), np.float32) / 255

def env(R):
    """entorno de estudio / estadio de noche: cielo gris azulado arriba, piso oscuro, dos ventanas de luz"""
    y = R[..., 1]
    c = np.where(y[..., None] > 0, np.array([0.55, 0.60, 0.68]) * (0.5 + 0.5 * y[..., None]), np.array([0.10, 0.09, 0.08]) * (1 + y[..., None]))
    for d, k in (((0.5, 0.7, -0.5), 2.2), ((-0.7, 0.3, -0.6), 1.2), ((0.0, 0.2, 1.0), 0.6)):
        d = np.array(d) / np.linalg.norm(d)
        c = c + k * np.clip((R @ d - 0.93) / 0.07, 0, 1)[..., None] ** 2
    return c

def raster(parts, Rm, size, center, scale):
    zb = np.full((size, size), -1e9, np.float32)
    G = dict(n=np.zeros((size, size, 3), np.float32), uv=np.zeros((size, size, 2), np.float32), mat=np.full((size, size), -1, np.int8))
    for mid, (P, Fc, N, UV) in enumerate(parts):
        s = (P @ Rm.T - center); sx = s[:, 0] * scale + size / 2; sy = size / 2 - s[:, 1] * scale; sz = -s[:, 2]
        n = N @ Rm.T
        for t in Fc:
            x, y, z = sx[t], sy[t], sz[t]
            area = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
            if area >= 0: continue
            x0, x1 = int(max(np.floor(x.min()), 0)), int(min(np.ceil(x.max()), size - 1))
            y0, y1 = int(max(np.floor(y.min()), 0)), int(min(np.ceil(y.max()), size - 1))
            if x1 < x0 or y1 < y0: continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            w0 = ((x[1] - gx) * (y[2] - gy) - (x[2] - gx) * (y[1] - gy)) / area
            w1 = ((x[2] - gx) * (y[0] - gy) - (x[0] - gx) * (y[2] - gy)) / area
            w2 = 1 - w0 - w1
            ins = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not ins.any(): continue
            zz = w0 * z[0] + w1 * z[1] + w2 * z[2]
            sub = zb[y0:y1 + 1, x0:x1 + 1]; upd = ins & (zz > sub)
            if not upd.any(): continue
            sub[upd] = zz[upd]
            nn = w0[..., None] * n[t[0]] + w1[..., None] * n[t[1]] + w2[..., None] * n[t[2]]
            uv = w0[..., None] * UV[t[0]] + w1[..., None] * UV[t[1]] + w2[..., None] * UV[t[2]]
            G['n'][y0:y1 + 1, x0:x1 + 1][upd] = nn[upd]; G['uv'][y0:y1 + 1, x0:x1 + 1][upd] = uv[upd]
            G['mat'][y0:y1 + 1, x0:x1 + 1][upd] = mid
    return G

def shade(G, Rm, bg=(0.09, 0.09, 0.10)):
    size = G['mat'].shape[0]
    img = np.zeros((size, size, 3), np.float32); img[:] = bg
    n = G['n'] / np.maximum(np.linalg.norm(G['n'], axis=-1, keepdims=True), 1e-9)
    L = np.array([0.45, 0.65, -0.6]); L /= np.linalg.norm(L)          # luz en coordenadas de camara (camara mira +z)
    V = np.array([0, 0, -1.0])
    Rinv = Rm                                                          # mundo -> camara; camara -> mundo = Rm.T
    sk = G['mat'] == 0
    if sk.any():
        uv = G['uv'][sk]; Ht, Wt = skin_tex.shape[:2]
        col = skin_tex[np.clip((uv[:, 1] * Ht).astype(int), 0, Ht - 1), np.clip((uv[:, 0] % 1 * Wt).astype(int), 0, Wt - 1)]
        nn = n[sk]; dif = np.clip(nn @ L, 0, 1); amb = 0.30 + 0.10 * nn[:, 1]
        sss = (np.clip(nn @ L * 0.5 + 0.5, 0, 1) ** 2)[:, None] * np.array([0.10, 0.03, 0.02])
        Hh = (L + V); Hh /= np.linalg.norm(Hh); spec = 0.06 * np.clip(nn @ Hh, 0, 1) ** 24
        img[sk] = col * (amb + 0.9 * dif)[:, None] + sss + spec[:, None]
    go = G['mat'] == 1
    if go.any():
        uv = G['uv'][go]; Ht, Wt = gold_tex.shape[:2]
        iy = np.clip((uv[:, 1] * Ht).astype(int), 0, Ht - 1); ix = np.clip((uv[:, 0] % 1 * Wt).astype(int), 0, Wt - 1)
        base = gold_tex[iy, ix] ** 2.2; rough = srm[iy, ix, 1]
        nn = n[go]
        refl_c = -V - 2 * ((-V) @ nn.T)[:, None] * nn                   # reflejo en camara
        refl_w = refl_c @ Rm                                          # a mundo
        e = env(refl_w)
        # rugosidad: mezcla con el entorno borroso (promedio)
        e_blur = 0.35 * np.array([0.40, 0.42, 0.46])
        k = np.clip(rough * 2.5, 0, 1)[:, None]
        e = e * (1 - k) + e_blur * k
        cosv = np.clip(nn @ V, 0, 1)
        Fr = base + (1 - base) * (1 - cosv)[:, None] ** 5
        Hh = (L + V); Hh /= np.linalg.norm(Hh)
        sp = np.clip(nn @ Hh, 0, 1) ** (2 / max(rough.mean(), 0.05) ** 2 * 0.5)
        col = Fr * e + base * 2.0 * sp[:, None] + base * 0.06 * np.clip(nn @ L, 0, 1)[:, None]
        col = col / (1 + col * 0.35)
        img[go] = np.clip(col, 0, 1) ** (1 / 2.2)
    return np.clip(img, 0, 1)

def look(dirv, up=(0, 1, 0)):
    f = np.array(dirv, float); f /= np.linalg.norm(f)
    r = np.cross(np.array(up, float), f); r /= np.linalg.norm(r); u = np.cross(f, r)
    return np.stack([r, u, f])

def view(parts, dirv, size, focus, span, up=(0, 1, 0), ss=2):
    Rm = look(dirv, up)
    G = raster(parts, Rm, size * ss, focus @ Rm.T, size * ss / span)
    img = shade(G, Rm)
    im = Image.fromarray((img * 255).astype(np.uint8))
    return im.resize((size, size), Image.LANCZOS)

def parts_for(amount):
    Pm = hand['pos'].astype(float); Nm = hand['nrm'][:, :3].astype(float)
    Pr = ring['pos'].astype(float); Nr = ring['nrm'][:, :3].astype(float)
    if amount > 0:
        M = pose_mats(H, amount)
        Wh = bone_w(fm, hand); Wr = bone_w(fm, ring)
        Pm, Nm = skin(Pm, Nm, Wh, M); Pr, Nr = skin(Pr, Nr, Wr, M)
    return [(Pm, hand['faces'], Nm, hand['uv'].astype(float)), (Pr, ring['faces'], Nr, ring['uv'].astype(float))]

if __name__ == '__main__':
    J = H['J']['ring']; c = ring['pos'].astype(float).mean(0)
    palm = H['palm']; up = H['up']; lat = H['lat']
    tiles = []
    P0 = parts_for(0.0)
    tiles.append(('Dorso, de cerca', view(P0, palm, 560, c, 0.075, up=up)))
    tiles.append(('Mano entera', view(P0, palm, 560, H['mcpc'] - up * 0.02, 0.21, up=up)))
    tiles.append(('Costado', view(P0, palm * 0.4 + lat * 0.9, 560, c, 0.075, up=up)))
    tiles.append(('Palma', view(P0, -palm, 560, c, 0.075, up=up)))
    P1 = parts_for(0.55)
    c1 = P1[1][0].mean(0)
    tiles.append(('Medio puno (beso al anillo)', view(P1, palm * 0.8 - up * 0.3 + lat * 0.3, 560, c1, 0.09, up=up)))
    P2 = parts_for(1.0)
    c2 = P2[1][0].mean(0)
    tiles.append(('Puno cerrado', view(P2, -up * 0.8 + palm * 0.45 + lat * 0.3, 560, c2, 0.10, up=palm)))
    W_, H_ = 3 * 560, 2 * 560 + 60
    sheet = Image.new('RGB', (W_, H_), (20, 20, 22)); dr = ImageDraw.Draw(sheet)
    try: font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 22)
    except Exception: font = None
    for k, (t, im) in enumerate(tiles):
        x, y = (k % 3) * 560, 60 + (k // 3) * 560
        sheet.paste(im, (x, y)); dr.text((x + 12, y + 10), t, fill=(235, 235, 235), font=font)
    dr.text((12, 16), 'Alianza de oro, anular derecho - hand_r del juego (TorsoBody) + anillo 720 triangulos, oro pulido', fill=(255, 220, 140), font=font)
    sheet.save(os.path.join(OUT, 'vista_anillo.jpg'), quality=92)
    print('ok')
