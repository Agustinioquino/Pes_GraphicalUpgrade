# texturas finales de la pierna nueva (4096): color en 6 tonos, relieve, brillo / rugosidad, translucidez. Pensadas para verse bien
# tambien con el shader de Konami (F9): el color lleva una oclusion suave en pliegues y bordes de musculo.
import sys, os, numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, binary_dilation, distance_transform_edt
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/torsobody')
from ftex import Ftex
import make_texture_pack as MTP
N = 4096
VIVO = '/home/user/w/piernas/vivo/common/sourceimages/#windx11/'
UPL = '/mnt/user-data/uploads/eFootball PES 2021/Dream Patch Sider/livecpk/TorsoBody/Asset/model/character/common/sourceimages/#windx11/'
def tex_path(n):
    import os
    return VIVO + n + '.ftex' if os.path.exists(VIVO + n + '.ftex') else UPL + n + '.ftex'
def push_pull(img, valid, levels=12):
    """rellena lo no valido con el promedio de lo valido (piramide)"""
    I = img * valid[..., None]; W = valid.astype(np.float32)
    pyr = [(I, W)]
    for _ in range(levels):
        I, W = pyr[-1]
        if I.shape[0] < 2: break
        I2 = I[0::2, 0::2] + I[1::2, 0::2] + I[0::2, 1::2] + I[1::2, 1::2]; W2 = W[0::2, 0::2] + W[1::2, 0::2] + W[0::2, 1::2] + W[1::2, 1::2]
        pyr.append((I2, W2))
    I, W = pyr[-1]; cur = I / np.maximum(W, 1e-6)[..., None]
    for I, W in reversed(pyr[:-1]):
        up = np.repeat(np.repeat(cur, 2, 0), 2, 1)[:I.shape[0], :I.shape[1]]
        w = np.clip(W, 0, 1)[..., None]; cur = np.where(W[..., None] > 0, I / np.maximum(W, 1e-6)[..., None], up) * w + up * (1 - w)
    return np.where(valid[..., None], img, cur)
def rgb2lab(c):
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]); x = c @ M.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(x > 0.008856, np.cbrt(x), 7.787 * x + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)
def lab2rgb(L):
    fy = (L[..., 0] + 16) / 116; fx = fy + L[..., 1] / 500; fz = fy - L[..., 2] / 200
    f = np.stack([fx, fy, fz], -1); x = np.where(f ** 3 > 0.008856, f ** 3, (f - 16 / 116) / 7.787) * np.array([0.9505, 1.0, 1.089])
    Mi = np.linalg.inv(np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])); c = x @ Mi.T
    c = np.clip(c, 0, 1); return np.where(c > 0.0031308, 1.055 * c ** (1 / 2.4) - 0.055, 12.92 * c)
if __name__ == '__main__':
    d = np.load('bake_%d.npz' % N); col = d['col'].astype(np.float32); nrm = d['nrm'].astype(np.float32); mask = d['mask']
    hy = np.load('bake_%d_y.npy' % N) if False else None
    out = '/home/user/w/piernas/modelo/tex/'; os.makedirs(out, exist_ok=True)
    # 1) zona del slip del escaneo (arriba, bajo el short) y huecos: se rellena con piel de alrededor
    lum = col.mean(-1); med = np.median(lum[mask])
    skin = mask & (lum > 0.55 * med) & (col[..., 0] > col[..., 2] * 1.05)
    skin &= ~binary_dilation(~skin & mask, iterations=6)                        # sacar el borde del slip
    col_f = push_pull(col, skin)
    nrm_f = np.where(skin[..., None], nrm, np.array([0, 0, 1.0]))
    nrm_f = np.where((~skin & mask)[..., None], gaussian_filter(nrm_f, (6, 6, 0)), nrm_f)
    # 2) des-iluminar suave: la luz del estudio del escaneo (bajas frecuencias) se reparte a la mitad
    #    v2: la luz del escaneo era distinta en cada pierna (una mas clara atras, la otra adelante): se saca toda la variacion
    #    grande (> 3 cm) y el 60 % de la media (1-3 cm); el sombreado de musculos se vuelve a poner desde la malla (paso 3b)
    L = rgb2lab(np.clip(col_f, 0, 1)); mf = mask.astype(np.float32)
    nlow = lambda x, s: gaussian_filter(x * mf, s) / np.maximum(gaussian_filter(mf, s), 1e-4)
    l40 = nlow(L[..., 0], 40); l150 = nlow(L[..., 0], 150)
    L[..., 0] = L[..., 0] - (l150 - np.median(l150[mask])) - 0.6 * (l40 - l150)
    # 3) oclusion suave (para el shader de Konami): cavidad desde la curvatura del relieve + pliegue de la rodilla
    nx, ny = nrm_f[..., 0], nrm_f[..., 1]
    div = np.gradient(nx, axis=1) + np.gradient(ny, axis=0)
    cav = np.clip(gaussian_filter(div, 3) * 60, -1, 1)
    L[..., 0] *= (1 - 0.10 * np.clip(cav, 0, 1))
    # 3b) sombreado de la forma horneado desde la malla nueva (curvatura media: vientre del musculo claro, surcos oscuros) y
    #     oclusion propia de cada pierna; asi el color tiene la definicion aunque no haya luz del shader
    A = np.load('ao_%d.npz' % N); hc = A['hc']; ao = A['ao'].astype(np.float32); sh = np.percentile(np.abs(hc[mask]), 95)
    L[..., 0] = L[..., 0] * (0.85 + 0.15 * np.where(mask, ao, 1)) + float(os.environ.get('CURV_K', '3.0')) * np.clip(hc / sh, -1.5, 1.5)
    # 4) micro relieve real (poros, folículos, vello) desde el detalle fino del propio escaneo
    hp = L[..., 0] - gaussian_filter(L[..., 0], 2.5)
    h = -hp / 100.0 * 0.9
    gx = np.gradient(h, axis=1); gy = np.gradient(h, axis=0)
    k = 0.055 / max(float(np.std(gx[mask])), 1e-9); gx *= k; gy *= k          # poros: pendiente tipica 0.055 (sutil, como piel real)
    # 4b) relieve esculpido (esculpir.py): tendones, surcos entre musculos, pliegue de la rodilla. Pendiente por texel con
    #     4.67 texel / mm (escala de la UV visible)
    import esculpir
    SK = float(os.environ.get('SCULPT_K', '1.0')); hs = np.zeros((N, N), np.float32)
    if SK > 0:
        sel = mask & (A['y'] > 0.05)
        hs[sel] = esculpir.altura(A['y'][sel].astype(np.float64), A['th'][sel].astype(np.float64)) * SK
        hs = gaussian_filter(push_pull(hs[..., None], sel)[..., 0], 1.0)   # relleno afuera de la isla: sin escalon en el borde
        PXMM = N * 1.14 / 1000.0
        yv = A['y'].astype(np.float32); dyr = np.abs(np.gradient(yv, axis=0)) * 1000; dyr = np.where(sel & (dyr > 1e-3), dyr, 1 / PXMM)
        gx = gx + np.gradient(hs, axis=1) * PXMM; gy = gy + np.gradient(hs, axis=0) / dyr
        L[..., 0] += 0.5 * np.clip(hs, -2, 2)          # surcos un poco mas oscuros, tendones un poco mas claros
    # 4c) (15/12 v3, Agustin: "en el original se percibe cierto efecto de lineas en la piel o poros") detalle fino REAL de la piel
    #     de Konami (micro_pierna.py: lineas cruzadas, poros) sintetizado en la UV nueva; el del escaneo (vello) queda a la mitad
    MI = np.load('micro_%d.npz' % N) if os.path.exists('micro_%d.npz' % N) else None
    KMI = float(os.environ.get('MICRO_K', '1.0'))
    if MI is not None:
        gx = 0.5 * gx + KMI * MI['gu']; gy = 0.5 * gy + KMI * MI['gv']
    nm = np.stack([nrm_f[..., 0] - gx, nrm_f[..., 1] - gy, nrm_f[..., 2]], -1); nm /= np.linalg.norm(nm, axis=-1, keepdims=True)
    # 4d) (15/12 23:39 Agustin: "que el pantalon produzca sombra sobre la pierna") SOMBRA DE CONTACTO DEL SHORT: la sombra del sol del
    #     juego es de pocos cm por texel y no marca el borde; aca va la oclusion pegada al dobladillo. Todos los shorts (pants_in_sub,
    #     pants_out_sub, _tight, _inner) terminan en y 0.701 adelante / 0.717 atras en reposo. Baja 8 cm por fuera (hasta -42 % en el borde) y
    #     adentro del short la piel queda oscura (-57 %): si el short se levanta al correr no aparece piel iluminada de mas.
    thr = A['th'].astype(np.float32); yy = A['y'].astype(np.float32)   # th en radianes, 0 = frente
    hem = 0.701 + 0.016 * 0.5 * (1 - np.cos(thr))
    def _ss(a_, b_, x): t_ = np.clip((x - a_) / (b_ - a_), 0, 1); return t_ * t_ * (3 - 2 * t_)
    OCC = np.where(mask, 1 - 0.42 * _ss(hem - 0.080, hem + 0.004, yy) ** 1.4 - 0.15 * _ss(hem + 0.004, hem + 0.040, yy), 1).astype(np.float32)
    # 5) tonos: media y desvio del color de cada tono de Konami (thigh_N_bsm, pierna en u < 0.5)
    base = L.copy(); bm = base[mask].mean(0); bs = base[mask].std(0)
    for t in (range(1, 7) if os.environ.get('SOLO_NRM') != '1' else []):
        F = Ftex(open(tex_path('thigh_%d_bsm' % t), 'rb').read()); k = MTP.decode(F, 2)[..., :3]; h_, w_ = k.shape[:2]
        kk = k[h_ // 10: h_ * 9 // 10, w_ // 20: w_ * 9 // 20].reshape(-1, 3); kk = kk[kk.mean(1) > 0.15]
        KL = rgb2lab(kk); km, ks = KL.mean(0), KL.std(0)
        T = (base - bm) * np.array([1.0, 1.0, 1.0]) * np.clip(ks / bs, 0.6, 1.4) * 0.5 + (base - bm) * 0.5 + km
        rgb = lab2rgb(T)
        if MI is not None: rgb = np.clip(rgb * np.exp(np.clip(MI['C'], -0.5, 0.5) * KMI), 0, 1)   # poros y lineas en el color
        rgb = rgb * OCC[..., None]                                                                   # sombra de contacto del short
        rgba = np.concatenate([rgb, np.ones(rgb.shape[:2] + (1,))], -1)
        F.mips = MTP.encode_chain(F, rgba)
        open(out + 'thigh_%d_bsm.ftex' % t, 'wb').write(F.to_bytes())
        Image.fromarray((rgb * 255).astype(np.uint8)).resize((1024, 1024)).save(out + 'vista_thigh_%d_bsm.png' % t)
        if t == 3: Image.fromarray((rgb * 255).astype(np.uint8)).save(out + 'thigh_3_bsm_4096.png')
        print('tono', t, 'konami Lab', km.round(1), 'resultado', rgb2lab(rgb[mask][::997]).mean(0).round(1))
    # 6) relieve (BC5: R = x, G = -y como el juego)
    F = Ftex(open(tex_path('thigh_nrm'), 'rb').read())
    rg = np.stack([nm[..., 0] * 0.5 + 0.5, -nm[..., 1] * 0.5 + 0.5, np.zeros((N, N)), np.ones((N, N))], -1)
    F.mips = MTP.encode_chain(F, rg); open(out + 'thigh_nrm.ftex', 'wb').write(F.to_bytes())
    Image.fromarray((np.clip(np.stack([rg[..., 0], rg[..., 1], nm[..., 2] * 0.5 + 0.5], -1), 0, 1) * 255).astype(np.uint8)).resize((2048, 2048)).save(out + 'vista_thigh_nrm.png')
    # 7) brillo (R) y rugosidad (G): canilla y rodilla mas brillantes (piel tensa sobre hueso), poros y vello cortan el brillo
    yy, xx = np.mgrid[0:N, 0:N] / N
    shin = np.clip(1 - np.abs(cav) * 0, 0, 1)
    pores = np.clip(-hp / 6.0, 0, 1)
    R = np.clip(0.84 + 0.06 * np.clip(-cav, 0, 1) - 0.10 * pores - 0.10 * np.clip(cav, 0, 1) + (KMI * MI['R'] if MI is not None else 0), 0.40, 1.0)
    G = np.clip(0.615 + 0.03 * pores + 0.03 * np.clip(cav, 0, 1) + (KMI * MI['G'] if MI is not None else 0), 0.50, 0.75)
    F = Ftex(open(tex_path('thigh_srm'), 'rb').read())
    R = R * (0.4 + 0.6 * OCC)                     # sin brillo del sol bajo el short
    F.mips = MTP.encode_chain(F, np.stack([R, G, np.zeros_like(R), np.ones_like(R)], -1)); open(out + 'thigh_srm.ftex', 'wb').write(F.to_bytes())
    Image.fromarray((np.stack([R, G, np.zeros_like(R)], -1) * 255).astype(np.uint8)).resize((2048, 2048)).save(out + 'vista_thigh_srm.png')
    # 8) translucidez (2048): mas en la carne, menos sobre la canilla / rotula (relieve convexo fuerte) 
    F = Ftex(open(tex_path('thigh_trm'), 'rb').read()); w_, h_ = F.mip_size(0)
    tr = np.clip(0.105 + 0.025 * np.clip(cav, -1, 1) - 0.02 * np.clip(-cav, 0, 1), 0.07, 0.14)
    tr = tr.reshape(h_, N // h_, w_, N // w_).mean((1, 3))
    F.mips = MTP.encode_chain(F, np.stack([tr, tr, tr, np.ones_like(tr)], -1)); open(out + 'thigh_trm.ftex', 'wb').write(F.to_bytes())
    print('listo')
