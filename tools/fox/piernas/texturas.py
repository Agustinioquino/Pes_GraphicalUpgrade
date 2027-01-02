# texturas finales de la pierna nueva (4096): color en 6 tonos, relieve, brillo / rugosidad, translucidez. Pensadas para verse bien
# tambien con el shader de Konami (F9): el color lleva una oclusion suave en pliegues y bordes de musculo.
import sys, os, numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, binary_dilation, distance_transform_edt
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/torsobody')
from ftex import Ftex
import make_texture_pack as MTP
N = 4096
from exportar import leg_parts
UV_SC = leg_parts('B')[1]          # uv por metro de la UV de la pierna (19/12: 1.16, pareja en toda la pierna; antes 1.14 fijo)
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
def igualar_costura(arr, mask, ancho=160, adentro=8):
    """(19/12) Las dos orillas de la costura (atras de la pierna) vienen de lados distintos del escaneo y de filtros que ven un solo
    lado: quedaba un escalon de tono (~9 / 255) y de relieve (~20 / 255) = linea a lo largo de la pierna. Se mide la diferencia a
    'adentro' texels del borde, se suaviza a lo largo de la costura y cada orilla corre la mitad, apagandose en 'ancho' texels."""
    from scipy.ndimage import gaussian_filter1d
    n = arr.shape[0]; mf = mask.astype(np.float32); wsum = np.maximum(gaussian_filter(mf, 3.0), 1e-4)
    S = np.zeros(arr.shape, np.float32); hit = np.zeros(mask.shape, bool)
    lo = np.stack([gaussian_filter(arr[..., c] * mf, 3.0) / wsum for c in range(arr.shape[-1])], -1)
    for P, uv, D in leg_parts('B')[0]:
        k = np.arange(0, len(uv) - 1 + 1e-9, 0.02); i0 = np.minimum(k.astype(int), len(uv) - 2); f = (k - i0)[:, None]
        lado = []
        for c0, c1 in ((0, 1), (-1, -2)):
            e = (uv[i0, c0] * (1 - f) + uv[i0 + 1, c0] * f) * n; q = (uv[i0, c1] * (1 - f) + uv[i0 + 1, c1] * f) * n
            d = q - e; d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
            lado.append((e, d))
        px = lambda p: (np.clip(p[:, 1].astype(int), 0, n - 1), np.clip(p[:, 0].astype(int), 0, n - 1))
        va = lo[px(lado[0][0] + lado[0][1] * adentro)]; vb = lo[px(lado[1][0] + lado[1][1] * adentro)]
        dif = gaussian_filter1d(va - vb, 60, axis=0, mode='nearest')
        for (e, d), sg in zip(lado, (-0.5, 0.5)):
            for t in (-1.0, 0.0, 1.0):
                iy, ix = px(e + d * t); S[iy, ix] = sg * dif; hit[iy, ix] = True
    dist, (iy, ix) = distance_transform_edt(~hit, return_indices=True)
    w = np.clip(1 - dist / ancho, 0, 1); w = (w * w * (3 - 2 * w)).astype(np.float32)
    return arr + S[iy, ix] * w[..., None]
def micro_costura(MI, mask, w0=60.0, w1=150.0):
    """(21/12 10:30, Agustin, capturas de normales / mapa normal / relieve en gris de atras del muslo: "se ve la costura lo que afecta al
    resultado final") el detalle fino de Konami (lineas cruzadas, poros) esta sintetizado en el espacio de la UV: las dos orillas de la
    costura (atras de la pierna) no son paralelas en la UV (la isla es una cuna), asi que el rayado llegaba a la costura con otra
    direccion y otra fase de cada lado = linea a lo largo de la pierna. Ahora, a menos de w0 texels de la costura, el detalle se lee de
    UNA sola tira continua que cruza la costura (s = largo a lo largo de la costura, T = distancia con signo: + de un lado, - del
    otro) y se funde con el de la UV entre w0 y w1. Los gradientes se giran a la UV de cada orilla."""
    from scipy.ndimage import map_coordinates
    n = mask.shape[0]; E, Dv, Sv, Sa, Sg = [], [], [], [], []
    for P, uv, D in leg_parts('B')[0]:
        k = np.arange(0, len(uv) - 1 + 1e-9, 0.02); i0 = np.minimum(k.astype(int), len(uv) - 2); f = (k - i0)[:, None]; arc = None
        for c0, c1, sg in ((0, 1, 1.0), (-1, -2, -1.0)):
            e = (uv[i0, c0] * (1 - f) + uv[i0 + 1, c0] * f) * n; q = (uv[i0, c1] * (1 - f) + uv[i0 + 1, c1] * f) * n
            sh = np.gradient(e, axis=0); sh /= np.maximum(np.linalg.norm(sh, axis=1, keepdims=True), 1e-9)
            d = q - e; d = d - (d * sh).sum(1, keepdims=True) * sh; d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
            if arc is None: arc = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(e, axis=0), axis=1))])   # la otra orilla usa el mismo largo
            E.append(e); Dv.append(d); Sv.append(sh); Sa.append(arc); Sg.append(np.full(len(e), sg))
    E, Dv, Sv, Sa, Sg = (np.concatenate(x) for x in (E, Dv, Sv, Sa, Sg))
    ids = np.full((n, n), -1, np.int32)
    ids[np.clip(np.round(E[:, 1]).astype(int), 0, n - 1), np.clip(np.round(E[:, 0]).astype(int), 0, n - 1)] = np.arange(len(E))
    dist, (iy, ix) = distance_transform_edt(ids < 0, return_indices=True)
    sel = mask & (dist < w1); ys_, xs_ = np.where(sel); m = ids[iy[sel], ix[sel]]; del iy, ix
    rel = np.stack([xs_, ys_], 1) - E[m]; t = np.maximum((rel * Dv[m]).sum(1), 0.0); sv = Sa[m] + (rel * Sv[m]).sum(1)
    w = np.clip((w1 - dist[sel]) / (w1 - w0), 0, 1); w = w * w * (3 - 2 * w); kn = 1.0 / np.sqrt(w * w + (1 - w) ** 2)
    rows = np.where(mask.any(1))[0]; R0, H = rows.min() + 8, rows.max() - rows.min() - 16
    co = [R0 + np.mod(sv, H), n / 2.0 + Sg[m] * t]
    that = Dv[m] * Sg[m][:, None]; sh = Sv[m]
    lee = lambda a: map_coordinates(a, co, order=1, mode='nearest')
    out = {k: np.array(MI[k], np.float32) for k in ('gu', 'gv', 'R', 'G', 'C')}
    gt, gs = lee(out['gu']), lee(out['gv'])
    out['gu'][sel] = (w * (gt * that[:, 0] + gs * sh[:, 0]) + (1 - w) * out['gu'][sel]) * kn
    out['gv'][sel] = (w * (gt * that[:, 1] + gs * sh[:, 1]) + (1 - w) * out['gv'][sel]) * kn
    for k in ('R', 'G'):
        out[k][sel] = (w * lee(out[k]) + (1 - w) * out[k][sel]) * kn
    for c in range(3):
        cc = out['C'][..., c]; cc[sel] = (w * lee(cc) + (1 - w) * cc[sel]) * kn
    print('micro en la costura: %d texels en la tira continua' % int((w > 0.5).sum()))
    return out
if __name__ == '__main__':
    d = np.load('bake_%d.npz' % N); col = d['col'].astype(np.float32); nrm = d['nrm'].astype(np.float32); mask = d['mask']
    # zona de la rodilla (y 0.49-0.63 entera, se apaga hacia 0.45 y 0.67): donde se conserva detalle real del escaneo
    WK_ROD = np.load('ao_%d.npz' % N)['y'].astype(np.float32); WK_ROD = np.where(mask, np.clip((WK_ROD - 0.45) / 0.04, 0, 1) * np.clip((0.67 - WK_ROD) / 0.04, 0, 1), 0)
    WK_ROD = (WK_ROD * WK_ROD * (3 - 2 * WK_ROD)).astype(np.float32); RODILLA_FOTO = float(os.environ.get('RODILLA_FOTO', '0.0'))   # 0: el paso de manchas igual saca esa banda en la rodilla (raya del pliegue del escaneo)
    hy = np.load('bake_%d_y.npy' % N) if False else None
    # (19/12, Agustin: "sin vello pls") el vello venia de la foto del escaneo: pelos = lineas oscuras de 1-3 texels. Cierre morfologico
    # por canal (maximo y despues minimo en 9 texels = 1.9 mm): borra lo oscuro y fino, deja manchas, venitas y el tono. VELLO=1 lo deja.
    if os.environ.get('VELLO', '0') != '1':
        from scipy.ndimage import grey_closing, distance_transform_edt
        # afuera de la isla se copia la piel mas cercana ANTES del cierre: si no, el minimo trae el fondo negro y queda una linea
        # oscura en el borde de la isla (= en la costura, atras de la pierna)
        iy_, ix_ = distance_transform_edt(~mask, return_distances=False, return_indices=True)
        for ch in range(3):
            cf = col[..., ch][iy_, ix_]
            cc = grey_closing(cf, size=(9, 9)); col[..., ch] = np.where(mask, gaussian_filter(cc, 1.0), col[..., ch])
        # (19/12 tarde, pierna entera) la foto del escaneo trae su propia luz pintada: surcos oscuros y lomos claros de 1 a 15 mm
        # (tendones de abajo, rodilla, canilla "aspera"). Esa banda de la luminancia se deja al 40 %: el relieve lo da la normal y la
        # luz del juego. Se calcula a un cuarto de tamano (la banda es suave). LUZ_FOTO=1 la deja como venia.
        if os.environ.get('LUZ_FOTO', '0') != '1':
            from scipy.ndimage import zoom
            lq = col.mean(-1)[iy_, ix_][::4, ::4]
            b = np.log(np.maximum(gaussian_filter(lq, 1.5), 1e-3)) - np.log(np.maximum(gaussian_filter(lq, 18.0), 1e-3))
            # (21/12 09:25, Agustin: "me gusta que el color tenga ciertos detalles horneados ... en la rodilla") en la rodilla esa banda
            # de la foto es detalle real (borde de la rotula, almohadillas, pliegues) y la rodilla no cambio de lugar: ahi queda al 88 %
            k = np.exp(-0.6 * (1 - RODILLA_FOTO * WK_ROD) * zoom(b, 4, order=1)[:col.shape[0], :col.shape[1]]).astype(np.float32)
            col = np.where(mask[..., None], np.clip(col * k[..., None], 0, 1), col); del lq, b, k
        del cc, cf, iy_, ix_
    out = os.environ.get('TEX_OUT', '/home/user/w/piernas/modelo/tex/'); os.makedirs(out, exist_ok=True)
    # 1) zona del slip del escaneo (arriba, bajo el short) y huecos: se rellena con piel de alrededor
    lum = col.mean(-1); med = np.median(lum[mask])
    skin = mask & (lum > 0.55 * med) & (col[..., 0] > col[..., 2] * 1.05)
    # (19/12) solo cuenta como slip lo grande: un pliegue oscuro suelto (atras de la rodilla) es piel
    from scipy.ndimage import label, distance_transform_edt as edt
    lb, nl = label(mask & ~skin)
    if nl:
        sz = np.bincount(lb.ravel()); big = np.isin(lb, [i for i in range(1, nl + 1) if sz[i] > 40000])
        skin = mask & ~big
    # (19/12) la piel pegada al slip queda en sombra (pliegue de la ingle) o con el borde del elastico: tambien se rellena
    if nl and big.any():
        dslip = edt(~big); lum_s = gaussian_filter(lum * skin, 80) / np.maximum(gaussian_filter(skin.astype(np.float32), 80), 1e-4)
        skin &= ~((dslip < 220) & (lum < 0.80 * lum_s))
    skin &= edt(~(mask & ~skin)) > 80                                           # sacar el borde del slip (9 mm)
    hole = mask & ~skin
    # (19/12, Agustin: "veo algunos escalones") ANTES el slip se rellenaba con la piramide sola: bloques rectangulares de tonos distintos
    # (escalones) que en el juego se ven cuando el short se levanta. AHORA: color grande = el de la piel mas cercana (suavizado, sin
    # bloques ni cambio de tono) y encima el detalle real de la piel de al lado, espejado en el borde del slip (cada texel del hueco toma
    # el detalle del punto simetrico respecto del texel de piel mas cercano): poros y vello siguen sin corte.
    lowf = lambda x, s_: gaussian_filter(x * skin[..., None], (s_, s_, 0)) / np.maximum(gaussian_filter(skin.astype(np.float32), s_), 1e-4)[..., None]
    dist, (iy, ix) = edt(~skin, return_indices=True)
    lf10 = lowf(col, 10)
    near = lf10[iy, ix]                                                        # color (sin detalle) de la piel mas cercana
    q = near[::4, ::4]; sm = np.repeat(np.repeat(gaussian_filter(q, (15, 15, 0)), 4, 0), 4, 1)[:N, :N]
    wb = np.clip(dist / 96.0, 0, 1)[..., None]                                 # junto al borde, el relleno fino; adentro, el suave
    fill = gaussian_filter(near, (8, 8, 0)) * (1 - wb) + gaussian_filter(sm, (4, 4, 0)) * wb
    del near, q, sm
    det = np.where(skin[..., None], col - lf10, 0)                    # detalle de la piel (< ~2 mm)
    yy_, xx_ = np.mgrid[0:N, 0:N]
    sy = np.clip(2 * iy - yy_, 0, N - 1); sx = np.clip(2 * ix - xx_, 0, N - 1)
    ok = skin[sy, sx] & hole
    d_h = np.zeros_like(col); d_h[ok] = det[sy[ok], sx[ok]]
    col_f = np.where(hole[..., None], fill + d_h, col)
    del lf10, det, d_h, fill
    nrm_f = np.where(skin[..., None], nrm, np.array([0, 0, 1.0]))
    nrm_f = np.where(hole[..., None], gaussian_filter(nrm_f, (6, 6, 0)), nrm_f)
    # (19/12) el escaneo trae el slip con su elastico y sus costuras como relieve REAL: quedaba horneado en el normal de la piel de al
    #    lado (pendiente media 0.08 a menos de 1 cm del slip contra 0.02 en el resto) y las bandas lo subian x2 = una raya clara y un
    #    pozo oscuro a la altura del slip. El relieve horneado se apaga de 9 a 4 cm del slip (la forma del musculo esta en la malla)
    if nl and big.any():
        wn = np.clip((dslip - 200.0) / 220.0, 0, 1); wn = (wn * wn * (3 - 2 * wn))[..., None].astype(np.float32)
        nrm_f[..., :2] *= wn; nrm_f[..., 2] = np.sqrt(np.maximum(0, 1 - nrm_f[..., 0] ** 2 - nrm_f[..., 1] ** 2))
    # 1b) (21/12, Agustin: "lo que no te gusta mucho el relieve fino") el normal del escaneo se horneo sobre la pierna vieja: ademas del
    #     detalle de piel trae bultitos de 3-20 mm de esa forma (los "saltos" que se veian en la cebra) que ya no coinciden con la
    #     pierna nueva (la forma la da la malla desde la anatomia interna). Se deja solo lo fino (< ~3 mm: pliegues de piel, poros
    #     grandes, venitas) restando su pasa bajos. RELIEVE_V2=0 lo deja como antes.
    W_SURCO = None
    if os.environ.get('RELIEVE_V2', '1') == '1':
        pxmm_ = N * UV_SC / 1000.0; sg_ = 3.0 * pxmm_ / 2.0
        mfn = mask.astype(np.float32)
        lowxy = np.stack([gaussian_filter(nrm_f[..., c] * mfn, sg_) / np.maximum(gaussian_filter(mfn, sg_), 1e-4) for c in (0, 1)], -1)
        nxy = np.where(mask[..., None], nrm_f[..., :2] - lowxy, 0.0)
        # (21/12 09:2x, visto en la rodilla del visor: "quedo demasiado lisa") la rodilla no cambio de lugar ni de forma con la pierna
        # nueva y la malla ahi va suavizada (RODILLA_SUAVE): el relieve medio del escaneo (3-14 mm: borde de la rotula, almohadillas,
        # pliegues) es detalle real de rodilla y se conserva en esa zona (y 0.49-0.63, se apaga hacia 0.45 y 0.67).
        yk_ = np.load('ao_%d.npz' % N)['y'].astype(np.float32); wk_ = np.where(mask, np.clip((yk_ - 0.45) / 0.04, 0, 1) * np.clip((0.67 - yk_) / 0.04, 0, 1), 0)
        wk_ = (wk_ * wk_ * (3 - 2 * wk_)).astype(np.float32); sg2_ = 14.0 * pxmm_ / 2.0
        low2 = np.stack([gaussian_filter(nrm_f[..., c] * mfn, sg2_) / np.maximum(gaussian_filter(mfn, sg2_), 1e-4) for c in (0, 1)], -1)
        nxy = nxy + float(os.environ.get('RODILLA_MEDIO', '0.3')) * wk_[..., None] * np.where(mask[..., None], lowxy - low2, 0.0); del low2, yk_
        # (21/12 10:06, Agustin, con capturas de normales / brillo / translucidez: "sigue la linea en la rodilla derecha ... tiene mucha
        # fuerza") el surco del escaneo atras / al costado de la rodilla derecha volvio con la banda media (ahora al 30 %) y ademas
        # pasaba al brillo y a la translucidez por la cavidad. Se limita ACA, en el normal de partida: la parte ordenada (lo que queda al
        # promediar ~1 mm) no pasa de SURCO0 de pendiente en la zona de la rodilla; los poros no se tocan.
        LS0 = float(os.environ.get('SURCO0', '0.07'))
        ox_ = np.stack([gaussian_filter(nxy[..., c], 2.5) for c in (0, 1)], -1); rk0 = np.hypot(ox_[..., 0], ox_[..., 1])
        fk0 = wk_ * (1 - LS0 * np.tanh(rk0 / LS0) / np.maximum(rk0, 1e-6))
        print('surco en el normal de partida: pendiente ordenada p99 %.3f max %.3f -> limite %.2f' % (float(np.percentile(rk0[wk_ > 0.9], 99)), float(rk0[wk_ > 0.9].max()), LS0))
        nxy = nxy - fk0[..., None] * ox_
        # (21/12 10:07, Agustin: "esa linea esta presente en todas las texturas al igual que la de adelante de la rodilla derecha") con
        # el limite la raya seguia viendose (normal, brillo, translucidez, color). Ahora se ubica el surco (pendiente ordenada > 0.14
        # en la zona de la rodilla), se ensancha 6 px y ahi el relieve queda al 10 %; el color se rellena con la piel de al lado (W_SURCO)
        from scipy.ndimage import binary_dilation as _bd2
        W_SURCO = np.clip(gaussian_filter(_bd2((rk0 > float(os.environ.get('SURCO_UMBRAL', '0.14'))) & (wk_ > 0.5), iterations=6).astype(np.float32), 4.0) * 1.3, 0, 1)
        print('surco ubicado: %d texels' % int((W_SURCO > 0.5).sum()))
        nxy = nxy * (1 - 0.9 * W_SURCO[..., None]); del ox_, rk0, fk0, wk_
        nrm_f = np.concatenate([nxy, np.sqrt(np.maximum(0.0, 1.0 - (nxy ** 2).sum(-1, keepdims=True)))], -1).astype(np.float32)
        print('relieve v2: pasa altos del normal del escaneo, sigma %.1f px (3 mm)' % sg_); del lowxy, nxy
    # 2) des-iluminar suave: la luz del estudio del escaneo (bajas frecuencias) se reparte a la mitad
    #    v2: la luz del escaneo era distinta en cada pierna (una mas clara atras, la otra adelante): se saca toda la variacion
    #    grande (> 3 cm) y el 60 % de la media (1-3 cm); el sombreado de musculos se vuelve a poner desde la malla (paso 3b)
    L = rgb2lab(np.clip(col_f, 0, 1)); mf = mask.astype(np.float32)
    # (21/12 09:53, Agustin: "podes sacar los lunares de la piel?") lunares del escaneo: manchitas oscuras y redondeadas de 1 a 8 mm.
    # Se buscan como lo oscuro que desaparece con un cierre de 25 px (~1 cm), compactas (los pliegues, que son alargados, no se
    # tocan) y se rellenan con la piel de alrededor. LUNARES_ESCANEO=1 los deja.
    if W_SURCO is not None and W_SURCO.max() > 0:      # el surco de la rodilla tambien sale del color
        ok_ = mf * (W_SURCO < 0.05); den_ = np.maximum(gaussian_filter(ok_, 10), 1e-4)
        for ch in range(3):
            L[..., ch] = L[..., ch] * (1 - W_SURCO) + W_SURCO * gaussian_filter(L[..., ch] * ok_, 10) / den_
        del ok_, den_
    if os.environ.get('LUNARES_ESCANEO', '0') != '1':
        from scipy.ndimage import grey_closing as _gc, label as _lb, find_objects as _fo, binary_dilation as _bd
        th_ = _gc(gaussian_filter(L[..., 0], 1.0), size=(25, 25)) - L[..., 0]
        lbm, nm = _lb(mask & (th_ > 3.0)); luna = np.zeros(mask.shape, bool); nlu = 0
        for i_, sl_ in enumerate(_fo(lbm), 1):
            hh_, ww_ = sl_[0].stop - sl_[0].start, sl_[1].stop - sl_[1].start; bl_ = lbm[sl_] == i_; ar_ = int(bl_.sum())
            if 10 <= ar_ <= 900 and max(hh_, ww_) <= 2.2 * min(hh_, ww_) and ar_ >= 0.45 * hh_ * ww_ and th_[sl_][bl_].max() > 5.0:
                luna[sl_] |= bl_; nlu += 1
        if nlu:
            luna = _bd(luna, iterations=4); wl_ = gaussian_filter(luna.astype(np.float32), 1.5); ok_ = (mask & ~luna).astype(np.float32)
            den_ = np.maximum(gaussian_filter(ok_, 7), 1e-4)
            for ch in range(3):
                L[..., ch] = L[..., ch] * (1 - wl_) + wl_ * gaussian_filter(L[..., ch] * ok_, 7) / den_
            del wl_, ok_, den_
        print('lunares del escaneo sacados:', nlu); del th_, lbm, luna
    nlow = lambda x, s: gaussian_filter(x * mf, s) / np.maximum(gaussian_filter(mf, s), 1e-4)
    l40 = nlow(L[..., 0], 40); l150 = nlow(L[..., 0], 150)
    L[..., 0] = L[..., 0] - (l150 - np.median(l150[mask])) - (0.6 - 0.45 * RODILLA_FOTO * WK_ROD) * (l40 - l150)
    # (19/12) lo mismo con el tono (a, b): el escaneo trae la cara de adentro del muslo lisa y mas naranja (las piernas se tapaban una
    #    a otra) y la marca del short mas palida: en el juego eran parches de otro color con borde recto. Se saca el 65 % de la variacion
    #    grande del tono y el 35 % de la media; lo chico (venitas, rojeces, vello) queda igual
    def nlow_q(x, s):
        xq = (x * mf).reshape(N // 4, 4, N // 4, 4).mean((1, 3)); wq = mf.reshape(N // 4, 4, N // 4, 4).mean((1, 3))
        r = gaussian_filter(xq, s / 4) / np.maximum(gaussian_filter(wq, s / 4), 1e-4)
        return gaussian_filter(np.repeat(np.repeat(r, 4, 0), 4, 1), 2)
    for ch in (1, 2):
        c40 = nlow_q(L[..., ch], 40); c150 = nlow_q(L[..., ch], 150)
        L[..., ch] = L[..., ch] - 0.65 * (c150 - np.median(c150[mask])) - 0.35 * (c40 - c150)
    # 3) oclusion suave (para el shader de Konami): cavidad desde la curvatura del relieve + pliegue de la rodilla
    nx, ny = nrm_f[..., 0], nrm_f[..., 1]
    div = np.gradient(nx, axis=1) + np.gradient(ny, axis=0)
    cav = np.clip(gaussian_filter(div, 3) * 60, -1, 1)
    L[..., 0] *= (1 - float(os.environ.get('CAV_K', '0.03')) * np.clip(cav, 0, 1))   # (19/12) 0.10 -> 0.03: la cavidad la pone el juego (GTAO)
    # 3b) sombreado de la forma horneado desde la malla nueva (curvatura media: vientre del musculo claro, surcos oscuros) y
    #     oclusion propia de cada pierna; asi el color tiene la definicion aunque no haya luz del shader
    A = np.load('ao_%d.npz' % N); hc = A['hc']; ao = A['ao'].astype(np.float32); sh = np.percentile(np.abs(hc[mask]), 95)
    # 3a) (21/12, Agustin: "rehacer el color, tomando lo nuevo en cuenta" + "tener en cuenta la anatomia por dentro") TINTE POR TEJIDO
    #     desde el modelo interno de la pierna nueva (tejido.py): donde el hueso queda bajo la piel (cara interna de la tibia, rotula,
    #     tuberosidad, maleolos) la piel es mas palida y amarillenta (menos sangre debajo); sobre tendones (Aquiles, isquios, rotuliano)
    #     algo mas palida; sobre los vientres de musculo (gemelos, tibial, peroneos) mas calida y apenas mas oscura. Es color de piel,
    #     NO sombra: no depende de la luz. TEJIDO_K=0 lo apaga.
    TJK = float(os.environ.get('TEJIDO_K', '1.0'))
    if TJK > 0:
        import tejido
        ty, ta, TW = tejido.mapa('B', 'l')
        yA_ = A['y'].astype(np.float32); thA_ = A['th'].astype(np.float32)
        wh_, wt_, wm_ = (np.where(mask, tejido.muestrear(TW[k_], ty, ta, yA_, thA_), 0) for k_ in ('hueso', 'tendon', 'musculo'))
        # (21/12 09:22, Agustin, sobre la canilla: "que es ese amarillo raro?") el tinte de hueso subia el amarillo (b +1.4): ahora
        # hueso y tendon solo bajan la saturacion sobre el MISMO tono de la piel (a y b bajan juntos, proporcion 0.7 : 1) y aclaran.
        L[..., 0] += TJK * (2.0 * wh_ + 1.2 * wt_ - 0.8 * wm_)
        L[..., 1] += TJK * (-1.0 * wh_ - 0.6 * wt_ + 1.0 * wm_)
        L[..., 2] += TJK * (-1.4 * wh_ - 0.8 * wt_ + 0.3 * wm_)
        print('tinte por tejido: hueso %.0f %%, tendon %.0f %%, musculo %.0f %% de la piel' % tuple(100 * float((w_[mask] > 0.5).mean()) for w_ in (wh_, wt_, wm_)))
        del wh_, wt_, wm_, yA_, thA_
    # (19/12, Agustin: "no me gusta como el color ... se ve incluso sin shader" / 15/12 "la sombra no en las texturas, el juego debe hacer
    # las sombras") sin oclusion ni curvatura horneadas en el color por defecto (AO_K / CURV_K = 0): el color queda limpio y la forma la
    # sombrea el juego
    # (19/12) des-iluminar por la forma: la parte de la luminancia del escaneo (1-40 mm) que sigue a la curvatura y a la oclusion de la
    #     malla es sombra del estudio, no color de piel: se ajusta por minimos cuadrados (hc, hc suave, ao) y se resta
    if os.environ.get('DELIGHT', '0') == '1':
        mid = L[..., 0] - nlow(L[..., 0], 40 * N / 4096)
        feats = [np.clip(hc / sh, -1.5, 1.5), gaussian_filter(np.clip(hc / sh, -1.5, 1.5), 6), np.where(mask, ao, 1) - np.median(ao[mask]),
                 gaussian_filter(np.where(mask, ao, 1), 8) - np.median(ao[mask])]
        X = np.stack([f[mask] for f in feats], 1); X = X - X.mean(0); yv = mid[mask] - mid[mask].mean()
        coef, *_ = np.linalg.lstsq(X[::7], yv[::7], rcond=None)
        fit = sum(c * (f - f[mask].mean()) for c, f in zip(coef, feats))
        print('des-iluminar: coef', np.round(coef, 2), 'varianza explicada %.0f %%' % (100 * (1 - np.var(yv - X @ coef) / np.var(yv))))
        L[..., 0] = np.where(mask, L[..., 0] - fit, L[..., 0])
    AOK = float(os.environ.get('AO_K', '0.0'))
    L[..., 0] = L[..., 0] * (1 - AOK + AOK * np.where(mask, ao, 1)) + float(os.environ.get('CURV_K', '0.0')) * np.clip(hc / sh, -1.5, 1.5)
    # 4) micro relieve real (poros, folículos, vello) desde el detalle fino del propio escaneo
    hp = L[..., 0] - gaussian_filter(L[..., 0], 2.5)
    h = -hp / 100.0 * 0.9
    gx = np.gradient(h, axis=1); gy = np.gradient(h, axis=0)
    k = 0.055 / max(float(np.std(gx[mask])), 1e-9); gx *= k; gy *= k          # poros: pendiente tipica 0.055 (sutil, como piel real)
    # 4b) relieve esculpido (esculpir.py): tendones, surcos entre musculos, pliegue de la rodilla. Pendiente por texel con
    #     N * UV_SC / 1000 texel / mm
    import esculpir
    SK = float(os.environ.get('SCULPT_K', '1.0')); hs = np.zeros((N, N), np.float32)
    if SK > 0:
        sel = mask & (A['y'] > 0.05)
        # (21/12) con la pierna nueva (anatomia interna en la malla) los surcos entre musculos, cabezas del gemelo, banda iliotibial y
        # cresta de la tibia ya estan en la forma: esculpir solo agrega lo que la malla no puede (pliegues finos de la corva y tendones
        # de los isquios a los lados del hueco de la rodilla). ESCULPIR_TODO=1 = todos los rasgos como antes.
        ras_ = esculpir.RASGOS if os.environ.get('ESCULPIR_TODO') == '1' else esculpir.RASGOS[:7]
        hs[sel] = esculpir.altura(A['y'][sel].astype(np.float64), A['th'][sel].astype(np.float64), ras_) * SK
        hs = gaussian_filter(push_pull(hs[..., None], sel)[..., 0], 1.0)   # relleno afuera de la isla: sin escalon en el borde
        PXMM = N * UV_SC / 1000.0
        yv = A['y'].astype(np.float32); dyr = np.abs(np.gradient(yv, axis=0)) * 1000; dyr = np.where(sel & (dyr > 1e-3), dyr, 1 / PXMM)
        gx = gx + np.gradient(hs, axis=1) * PXMM; gy = gy + np.gradient(hs, axis=0) / dyr
        L[..., 0] += 0.5 * np.clip(hs, -2, 2)          # surcos un poco mas oscuros, tendones un poco mas claros
    # 4c) (15/12 v3, Agustin: "en el original se percibe cierto efecto de lineas en la piel o poros") detalle fino REAL de la piel
    #     de Konami (micro_pierna.py: lineas cruzadas, poros) sintetizado en la UV nueva; el del escaneo (vello) queda a la mitad
    MI = np.load('micro_%d.npz' % N) if os.path.exists('micro_%d.npz' % N) else None
    if MI is not None and os.environ.get('MICRO_COSTURA', '1') == '1': MI = micro_costura(MI, mask)
    KMI = float(os.environ.get('MICRO_K', '1.0'))
    # (19/12, Agustin: "textura de atras de la rodilla le falta detalle") donde el escaneo no traia detalle (corva, cara de adentro del
    # muslo: zonas que el escaner veia mal) el detalle fino de Konami va hasta al doble, asi no quedan parches lisos
    en = np.sqrt(gaussian_filter(hp * hp, 24)); kb = (1.0 + np.clip(1.0 - en / max(float(np.median(en[mask])), 1e-6), 0, 1)).astype(np.float32)
    if MI is not None:
        gx = 0.5 * gx + KMI * kb * MI['gu']; gy = 0.5 * gy + KMI * kb * MI['gv']
    # (19/12 19:55, Agustin, capturas de perfil: "lo raro era de perfil que parecia muy marcado ... le falta detalle en la rodilla en el
    # color ... esa marca en la pierna derecha desde perfil quizas es por los normales") MEDIDO en el visor: la malla es lisa; la marca
    # (un surco filoso en medialuna al costado de la rotula y un pozo en V arriba) es un pliegue del escaneo horneado en el normal,
    # que las bandas subian x2.4, mas su raya oscura en el color. En la zona de la rodilla (wkz): las bandas no se suben, la pendiente
    # se limita suave (paso 6a) y la raya del color se saca (paso 5). A cambio, detalle propio de una rodilla (pz, sobre la rotula):
    # arrugas finas horizontales en el relieve y en el color, piel apenas mas oscura y rojiza, moteado. RODILLA=0 lo deja como antes.
    RODILLA = os.environ.get('RODILLA', '1') == '1'
    _s = lambda a_, b_, x_: (lambda t_: t_ * t_ * (3 - 2 * t_))(np.clip((x_ - a_) / (b_ - a_), 0, 1))
    yA = A['y'].astype(np.float32); dthA = np.abs((np.degrees(A['th'].astype(np.float32)) + 180) % 360 - 180)    # 0 = adelante
    wkz = np.where(mask & RODILLA, _s(0.44, 0.48, yA) * (1 - _s(0.64, 0.69, yA)), 0).astype(np.float32)
    pz = np.where(mask & RODILLA, np.exp(-((yA - 0.556) / 0.038) ** 2 - (dthA / 42.0) ** 2), 0).astype(np.float32)
    hw = mm_ = None
    if RODILLA:
        rk = np.random.default_rng(11); ys_, xs_ = np.where(pz > 0.004); y0_, y1_, x0_, x1_ = ys_.min(), ys_.max() + 1, xs_.min(), xs_.max() + 1
        hw = np.zeros((N, N), np.float32); mm_ = np.zeros((N, N), np.float32)
        a0, a1, b0, b1 = y0_, y1_, x0_, x1_    # una sola caja con las dos rodillas (ruido continuo)
        w1 = rk.standard_normal((a1 - a0, b1 - b0)).astype(np.float32); w2 = rk.standard_normal((a1 - a0, b1 - b0)).astype(np.float32)
        h_ = gaussian_filter(w1, (1.7, 12)) - gaussian_filter(w1, (4.5, 12)); h_ /= h_.std() + 1e-9      # arrugas a lo ancho (1-2 mm)
        m_ = gaussian_filter(w2, 5) - gaussian_filter(w2, 15); m_ /= m_.std() + 1e-9                     # moteado (1-3 mm)
        md_ = gaussian_filter(rk.standard_normal(w1.shape).astype(np.float32), 38); md_ = np.clip(0.62 + 0.5 * md_ / (md_.std() + 1e-9), 0.12, 1.25)   # por parches: no un rayado parejo
        hw[a0:a1, b0:b1] = np.minimum(h_, 0.4) * md_ * pz[a0:a1, b0:b1]; mm_[a0:a1, b0:b1] = m_ * pz[a0:a1, b0:b1]
        gxw = np.gradient(hw, axis=1); gyw = np.gradient(hw, axis=0); kw = 0.060 / max(float(np.std(gyw[pz > 0.5])), 1e-9)
        gx = gx + kw * gxw; gy = gy + kw * gyw; del gxw, gyw
    nm = np.stack([nrm_f[..., 0] - gx, nrm_f[..., 1] - gy, nrm_f[..., 2]], -1); nm /= np.linalg.norm(nm, axis=-1, keepdims=True)
    # (15/12 23:53 Agustin: "la sombra no en las texturas, el juego debe hacer las sombras") sin sombra del short horneada
    # 5) tonos: media y desvio del color de cada tono de Konami (thigh_N_bsm, pierna en u < 0.5)
    # (19/12 noche, Agustin: "manchas en la textura abajo") tobillo / canilla baja: el escaneo trae manchas grandes de luz y color.
    # Abajo de 0.27 se sacan las manchas medianas (40 px) dejando el tono general (160 px) y el detalle fino
    bs0 = L[mask].std(0)
    if os.environ.get('MANCHAS', '0') != '1':
        # (19/12 19:5x, v2) medido en la textura con contraste x3: (a) el paso 5 multiplicaba TODA la variacion del escaneo x1.6 para
        # igualar el desvio de Konami (que incluye su sombreado horneado) = manchas naranjas / azuladas a lo largo de la canilla;
        # (b) junto al relleno del slip quedaba una raya oscura de ~16 px (piel en sombra al borde) y el relleno mas gris que la piel.
        # Ahora: color (a, b) sin las manchas de 30-600 px en toda la pierna; luminancia sin las de 30-250 px en la pierna de abajo
        # (y < 0.30, se va a 0.42); junto al slip (300 px) se saca todo lo de 6-250 px. El detalle fino (< 6 mm) no se toca.
        mf = mask.astype(np.float32)
        from scipy.ndimage import zoom as _zoom
        n4 = L.shape[0] // 4; m4 = mf.reshape(n4, 4, n4, 4).mean((1, 3))
        def gmv(arr, *ss):   # (a un cuarto de tamano: son bandas suaves)
            x4 = (arr * mf[..., None]).reshape(n4, 4, n4, 4, 3).mean((1, 3))
            return [_zoom(gaussian_filter(x4, (s_ / 4, s_ / 4, 0)) / np.maximum(gaussian_filter(m4, s_ / 4), 1e-4)[..., None], (4, 4, 1), order=1).astype(np.float32) for s_ in ss]
        g30, g250, g600 = gmv(L, 30, 250, 600)
        g6 = (gaussian_filter(L * mf[..., None], (6, 6, 0)) / np.maximum(gaussian_filter(mf, 6), 1e-4)[..., None]).astype(np.float32)
        yv_ = A['y'].astype(np.float32); wl = np.where(mask, 1 - np.clip((yv_ - 0.30) / 0.12, 0, 1), 0)
        wl = (wl * wl * (3 - 2 * wl)).astype(np.float32)
        ws = np.where(mask, 1 - np.clip(edt(~hole) / 300.0, 0, 1), 0) if hole.any() else np.zeros(mask.shape)
        ws = (ws * ws * (3 - 2 * ws)).astype(np.float32)
        wf = np.maximum(ws, 0.75 * wkz)   # junto al slip y en la rodilla (raya del pliegue) tambien lo fino (6-30 px)
        dL = np.maximum(np.maximum(0.85 * wl, ws), 0.6 * wkz) * (g30 - g250)[..., 0] + wf * (g6 - g30)[..., 0]
        # (21/12 09:22, "amarillo raro") las manchitas anaranjadas / amarillas de 1-6 mm del escaneo (banda 6-30 px del color a, b)
        # quedaban enteras y despues se subian x1.4-1.6: ahora se saca el 60 % en toda la pierna. MOTEADO_AB=0 = como antes.
        wfab = np.maximum(wf, float(os.environ.get('MOTEADO_AB', '0.6')) * mf)
        dab = np.maximum(0.8 * mf, ws)[..., None] * (g30 - g600)[..., 1:] + wfab[..., None] * (g6 - g30)[..., 1:]
        L = L - np.concatenate([dL[..., None], dab], -1)
        del g6, g30, g250, g600, dL, dab
        print('manchas: desvio antes', np.round(bs0, 2), 'despues', np.round(L[mask].std(0), 2))
    if RODILLA:   # detalle propio de la rodilla en el color (despues de sacar las manchas, para que no se lo lleve)
        L[..., 0] += -1.6 * pz + 1.2 * hw + 0.8 * mm_; L[..., 1] += 1.3 * pz + 0.45 * mm_; L[..., 2] += 0.5 * pz
    # 3c) (21/12 09:25, Agustin: "me gusta que el color tenga ciertos detalles horneados sobre ella, en la rodilla y en los musculos" /
    #     "no que sea lisa"; matiza lo del 15/12 y 19/12) SOMBREADO DE LA FORMA horneado en el color, medido sobre la pierna nueva
    #     (tejido.forma: relieve del modelo interno en dos bandas). No es sombra de una luz con direccion: es cavidad (surcos entre
    #     tendones y musculos, borde de la rotula, huecos a los lados del tendon rotuliano = mas oscuros y apenas mas rojizos, como la
    #     piel real en los pliegues) y lomo (vientres, rotula, cresta de la tibia = apenas mas claros). FORMA_K=0 lo apaga.
    #     Fuerza: la primera prueba (FORMA_K 1.0) me parecio muy marcada (surcos como rayas rojizas); Agustin 21/12 09:51 UTC:
    #     "si esta muy marcado baja este detalle un 17 %", 09:53 "mm mejor un 12%" -> 0.88; 10:06 "bajarlo un 4% mas" -> FORMA_K 0.84.
    #     Va DESPUES de sacar las manchas del escaneo (si no, ese paso se lleva el 85 % de la banda ancha en la pierna de abajo).
    FK = float(os.environ.get('FORMA_K', '0.84')); FORMA_D = None
    if FK > 0:
        import tejido
        ty, ta, FM = tejido.forma('B', 'l')
        yA_ = A['y'].astype(np.float32); thA_ = A['th'].astype(np.float32)
        s1_, s2_ = (float(np.percentile(np.abs(FM[k_]), 95)) for k_ in ('fino', 'ancho'))
        x1 = np.where(mask, np.clip(tejido.muestrear(FM['fino'], ty, ta, yA_, thA_) / s1_, -1.6, 1.6), 0)
        x2 = np.where(mask, np.clip(tejido.muestrear(FM['ancho'], ty, ta, yA_, thA_) / s2_, -1.6, 1.6), 0)
        hue_ = np.minimum(x1, 0) * float(os.environ.get('FORMA_FINO', '3.2')) + np.minimum(x2, 0) * float(os.environ.get('FORMA_ANCHO', '2.4'))   # <= 0
        lom_ = 1.6 * np.maximum(x1, 0) + 1.8 * np.maximum(x2, 0)
        # (21/12 10:06, Agustin: "veo un problema de costura en el color") sumada a L antes del paso de tonos, la forma se partia en
        # fino / grueso con un filtro que ve distinto cada lado de la costura (atras, justo donde va el surco del gemelo y el Aquiles):
        # ahora se guarda aparte y se suma DESPUES de ese paso, igual a los dos lados (es funcion de alto y angulo, continua).
        FORMA_D = (FK * np.stack([1.4 * (hue_ + lom_), -0.32 * hue_, -0.10 * hue_], -1)).astype(np.float32)
        print('forma horneada en el color: p95 fino %.2f mm, ancho %.2f mm; L p1 / p99 del aporte %.1f / %.1f' % (
            s1_, s2_, *np.percentile((hue_ + lom_)[mask], [1, 99])))
        del x1, x2, hue_, lom_, yA_, thA_
    # (19/12 20:30, Agustin: "un poco mas de realismo") piel viva: moteado rojizo muy leve de 3-9 mm (la sangre bajo la piel) y
    # unos pocos lunares chicos por pierna. Sin vello, sin manchas grandes, sin dibujos. REAL=0 lo saca.
    if os.environ.get('REAL', '1') == '1':
        rr_ = np.random.default_rng(23); n4_ = L.shape[0] // 4
        w_ = rr_.standard_normal((n4_, n4_)).astype(np.float32); mt_ = gaussian_filter(w_, 3.5) - gaussian_filter(w_, 10); mt_ /= mt_.std() + 1e-9
        from scipy.ndimage import zoom as _zm
        mt_ = _zm(mt_, 4, order=1) * mask
        L[..., 0] -= 0.35 * mt_; L[..., 1] += 0.55 * mt_; L[..., 2] -= 0.15 * mt_; del w_, mt_
        ysk, xsk = np.where(edt(mask) > 40); pick = rr_.choice(len(ysk), int(os.environ.get('LUNARES', '0')), replace=False)   # (21/12 09:53, Agustin: "podes sacar los lunares") antes 18 lunares chicos por textura
        for cy_, cx_ in zip(ysk[pick], xsk[pick]):
            r_ = rr_.uniform(3.0, 7.5); k_ = rr_.uniform(5, 13); R_ = int(r_ * 2.5) + 2
            yy_, xx_ = np.mgrid[-R_:R_ + 1, -R_:R_ + 1]; e_ = rr_.uniform(0.75, 1.3); an_ = rr_.uniform(0, 3.14)
            u_ = xx_ * np.cos(an_) + yy_ * np.sin(an_); v_ = -xx_ * np.sin(an_) + yy_ * np.cos(an_)
            g_ = 1 / (1 + np.exp((np.hypot(u_ * e_, v_ / e_) - r_) / 0.9))
            sl_ = (slice(cy_ - R_, cy_ + R_ + 1), slice(cx_ - R_, cx_ + R_ + 1))
            if L[sl_][..., 0].shape != g_.shape: continue
            L[sl_][..., 0] -= k_ * g_; L[sl_][..., 1] += 0.22 * k_ * g_; L[sl_][..., 2] += 0.30 * k_ * g_
    L = igualar_costura(L, mask)
    base = L.copy(); bm = base[mask].mean(0); bs = bs0
    # (19/12 v2) la escala de variacion de Konami (hasta x1.6) va SOLO al detalle fino (< 30 px); lo grande queda como viene
    if os.environ.get('MANCHAS', '0') != '1':
        lo_ = gmv(base, 30)[0]
    else:
        lo_ = np.broadcast_to(bm, base.shape).astype(np.float32)
    TONOS = [int(x_) for x_ in os.environ.get('TONOS', '1,2,3,4,5,6').split(',')]     # TONOS=3 SOLO_COLOR=1 = prueba rapida del color
    for t in (TONOS if os.environ.get('SOLO_NRM') != '1' else []):
        F = Ftex(open(tex_path('thigh_%d_bsm' % t), 'rb').read()); k = MTP.decode(F, 2)[..., :3]; h_, w_ = k.shape[:2]
        kk = k[h_ // 10: h_ * 9 // 10, w_ // 20: w_ * 9 // 20].reshape(-1, 3); kk = kk[kk.mean(1) > 0.15]
        KL = rgb2lab(kk); km, ks = KL.mean(0), KL.std(0)
        # (19/12) variacion de la piel igual a la de Konami del mismo tono (antes la mitad: piel plana y gris con la sombra horneada)
        # (21/12 09:22) el color (a, b) fino ya no se sube para igualar a Konami (tope 1.0; la luminancia sigue hasta 1.6)
        T = (base - lo_) * np.minimum(np.clip(ks / bs, 0.6, 1.6), np.array([1.6, 1.0, 1.0])) + (lo_ - bm) * np.clip(ks / bs, 0.6, 1.0) + km
        if FORMA_D is not None:
            if os.environ.get('FORMA_APARTE', '0') == '1':
                # (21/12 10:35, Agustin: "un slider [en el visor] para subir o bajar los detalles horneados") para el VISOR la forma no se
                # hornea en el color: va aparte como cociente (con forma / sin forma, en log, 0.5 = nada, +-0.35) a 2048 = forma_color.png
                # y el visor la multiplica con su control. Para el JUEGO se hornea adentro (FORMA_APARTE=0) con FORMA_K = 0.84 x control.
                if t == TONOS[0] or t == 3:
                    q_ = np.log(np.maximum(lab2rgb(T + FORMA_D), 1e-3) / np.maximum(lab2rgb(T), 1e-3)) / 0.35
                    q_ = np.where(mask[..., None], np.clip(q_ * 0.5 + 0.5, 0, 1), 0.5).astype(np.float32)
                    Image.fromarray((q_.reshape(2048, 2, 2048, 2, 3).mean((1, 3)) * 255 + 0.5).astype(np.uint8)).save(out + 'forma_color.png'); del q_
            else: T = T + FORMA_D
        if t == 3: print('escala de variacion (L a b)', np.round(ks / bs, 2))
        rgb = lab2rgb(T)
        if MI is not None: rgb = np.clip(rgb * np.exp(np.clip(MI['C'], -0.5, 0.5) * (KMI * kb)[..., None]), 0, 1)   # poros y lineas en el color
        rgb = push_pull(rgb, mask)   # (19/12) relleno de afuera de las islas con la piel del borde (antes blanco: se metia en los mips)
        rgba = np.concatenate([rgb, np.ones(rgb.shape[:2] + (1,))], -1)
        F.mips = MTP.encode_chain(F, rgba)
        open(out + 'thigh_%d_bsm.ftex' % t, 'wb').write(F.to_bytes())
        Image.fromarray((rgb * 255).astype(np.uint8)).resize((1024, 1024)).save(out + 'vista_thigh_%d_bsm.png' % t)
        if t == 3: Image.fromarray((rgb * 255).astype(np.uint8)).save(out + 'thigh_3_bsm_4096.png')
        print('tono', t, 'konami Lab', km.round(1), 'resultado', rgb2lab(rgb[mask][::997]).mean(0).round(1))
    if os.environ.get('SOLO_COLOR') == '1': sys.exit()
    # 6) relieve (BC5: R = x, G = -y como el juego)
    # 6a) (19/12, Agustin: "veo algunos escalones") las bandas de 4-35 mm se suben ACA, en flotante (relieve_bandas.py lo hacia
    #     sobre la textura BC5 ya decodificada: cada escalon de 8 bits y de bloque x2.4 quedaba como un escalon visible en el juego)
    if os.environ.get('BANDAS', '1') == '1':
        import relieve_bandas as RB
        mf_ = mask.astype(np.float32); bx, by = nm[..., 0], nm[..., 1]
        DN = N * UV_SC / 1000.0   # texeles por mm
        Lx = [bx] + [RB.nb(bx, mf_, e * DN) for e in RB.EDGES]; Ly = [by] + [RB.nb(by, mf_, e * DN) for e in RB.EDGES]
        nx_ = sum(RB.GAIN[i] * (Lx[i] - Lx[i + 1]) for i in range(len(RB.EDGES))) + RB.GAIN[-1] * Lx[-1]
        ny_ = sum(RB.GAIN[i] * (Ly[i] - Ly[i + 1]) for i in range(len(RB.EDGES))) + RB.GAIN[-1] * Ly[-1]
        if RODILLA:
            # (19/12 20:3x, Agustin: "se ve con poco detalle") MEDIDO: el limite de 0.20 sobre la pendiente TOTAL aplastaba tambien los
            # poros (desvio 0.32 -> 0.14) y las bandas a 1/3 alisaban 25 cm de pierna. Ahora las bandas quedan como en el resto de la
            # pierna y solo se limita suave (0.12) la parte de 4-35 mm, que es donde vive el surco del escaneo; lo fino no se toca.
            mx_ = RB.GAIN[2] * (Lx[2] - Lx[3]) + RB.GAIN[3] * (Lx[3] - Lx[4]); my_ = RB.GAIN[2] * (Ly[2] - Ly[3]) + RB.GAIN[3] * (Ly[3] - Ly[4])
            rk_ = np.hypot(mx_, my_); fk_ = 0.12 * np.tanh(rk_ / 0.12) / np.maximum(rk_, 1e-6)
            fk_ = wkz * (1 - fk_); nx_ = nx_ - fk_ * mx_; ny_ = ny_ - fk_ * my_; del mx_, my_, rk_, fk_
            print('rodilla: pendiente p99 en la zona %.3f' % float(np.percentile(np.hypot(nx_, ny_)[wkz > 0.9], 99)))
        if RODILLA and os.environ.get('SURCO', '1') == '1':
            # (19/12 21:58, Agustin, vista de normales: "esa linea tan fuerte en la rodilla habria que bajarle la intensidad, rodilla
            # derecha"; 21:56: "una rodilla si tiene detalle parejo con suavidad y en la otra no") MEDIDO: el surco del escaneo al costado
            # de la rotula derecha tiene pendiente 0.5 en la parte "ordenada" del relieve (lo que queda al promediar 1 mm: 1-12 mm de
            # ancho), 12 veces la mediana de la zona (0.04); el limite anterior (4-35 mm a 0.12) no lo agarraba entero. Se limita suave
            # esa parte ordenada a SURCO_LIM en las dos rodillas: los poros (desordenados, se anulan al promediar) no se tocan.
            LS = float(os.environ.get('SURCO_LIM', '0.13'))
            cx_ = RB.nb(nx_, mf_, 5.0) - RB.nb(nx_, mf_, 60.0); cy_ = RB.nb(ny_, mf_, 5.0) - RB.nb(ny_, mf_, 60.0)
            rk_ = np.hypot(cx_, cy_); fk_ = wkz * (1 - LS * np.tanh(rk_ / LS) / np.maximum(rk_, 1e-6))
            print('surco de la rodilla: pendiente ordenada p99 %.3f max %.3f -> limite %.2f' % (float(np.percentile(rk_[wkz > 0.9], 99)), float(rk_[wkz > 0.9].max()), LS))
            nx_ = nx_ - fk_ * cx_; ny_ = ny_ - fk_ * cy_; del cx_, cy_, rk_, fk_
        nx_ = np.where(mask, nx_, bx); ny_ = np.where(mask, ny_, by)
        r_ = np.hypot(nx_, ny_); k_ = np.minimum(1.0, 0.92 / np.maximum(r_, 1e-6)); nx_ *= k_; ny_ *= k_
        nm = np.stack([nx_, ny_, np.sqrt(np.maximum(0, 1 - nx_ ** 2 - ny_ ** 2))], -1)
    # (19/12) el pasa-altos del color y los filtros de bandas ven el fondo en el borde de la isla: quedaba un filo de 1-2 texels con la
    # normal volcada (R 200 / 92 medido) = linea a lo largo de la costura, atras de la pierna. Los 5 texels del borde y el relleno
    # copian la normal del interior mas cercano.
    nm = igualar_costura(nm, mask, ancho=120)
    from scipy.ndimage import binary_erosion
    me_ = binary_erosion(mask, iterations=5)
    iy_, ix_ = distance_transform_edt(~me_, return_distances=False, return_indices=True)
    nm = nm[iy_, ix_]; del iy_, ix_, me_
    nm /= np.linalg.norm(nm, axis=-1, keepdims=True)
    F = Ftex(open(tex_path('thigh_nrm'), 'rb').read())
    rg = np.stack([nm[..., 0] * 0.5 + 0.5, -nm[..., 1] * 0.5 + 0.5, np.zeros((N, N)), np.ones((N, N))], -1)
    # tramado de 1/2 nivel (triangular) antes de pasar a 8 bits: sin bandas en las pendientes suaves
    rg[..., :2] += (np.random.default_rng(1219).random((N, N, 2)) - np.random.default_rng(1912).random((N, N, 2))) * (0.5 / 255)
    F.mips = MTP.encode_chain(F, rg); open(out + 'thigh_nrm.ftex', 'wb').write(F.to_bytes())
    Image.fromarray((np.clip(np.stack([rg[..., 0], rg[..., 1], nm[..., 2] * 0.5 + 0.5], -1), 0, 1) * 255).astype(np.uint8)).resize((2048, 2048)).save(out + 'vista_thigh_nrm.png')
    # 7) brillo (R) y rugosidad (G). (19/12, Agustin: "revisa las texturas srm y trm") antes la rugosidad era casi plana (0.620-0.635) y
    #    el brillo solo seguia a los poros. Ahora ademas siguen a la anatomia: canilla (piel tensa sobre la tibia) mas brillante y lisa,
    #    rotula mas aspera (piel gruesa y arrugada), hueco de atras de la rodilla y cara de adentro del muslo mas mates.
    def zona(ya, yb, thc, wth, soft=0.03):
        y_ = A['y']; ss = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
        d = np.abs((np.degrees(A['th']) - thc + 180) % 360 - 180)
        return (ss((y_ - ya) / soft) * ss((yb - y_) / soft) * np.exp(-(d / wth) ** 2)).astype(np.float32)
    canilla = zona(0.10, 0.47, -5, 24); rotula = zona(0.505, 0.585, 0, 38); condilos = np.maximum(zona(0.50, 0.57, 85, 24), zona(0.50, 0.57, -85, 24))
    hueco = zona(0.515, 0.575, 180, 45)
    gemelo = zona(0.33, 0.50, 180, 75); adentro = zona(0.60, 0.97, -95, 55, 0.05); isquios = zona(0.58, 0.92, 180, 60, 0.05)
    cuadri = zona(0.62, 0.92, 10, 50, 0.05)
    hueso = np.maximum(np.maximum(canilla, rotula), 0.6 * condilos)
    carne = np.maximum(np.maximum(gemelo, adentro), np.maximum(isquios, 0.6 * cuadri))
    pores = np.clip(-hp / 6.0, 0, 1)
    R = 0.84 + 0.06 * np.clip(-cav, 0, 1) - 0.10 * pores - 0.10 * np.clip(cav, 0, 1) + (KMI * MI['R'] if MI is not None else 0)
    R = np.clip(R + 0.07 * canilla + 0.03 * condilos - 0.02 * rotula - 0.05 * hueco - 0.03 * adentro, 0.40, 1.0)
    G = 0.615 + 0.03 * pores + 0.03 * np.clip(cav, 0, 1) + (KMI * MI['G'] if MI is not None else 0)
    G = np.clip(G - 0.03 * canilla + 0.035 * rotula + 0.015 * hueco + 0.01 * adentro, 0.50, 0.75)
    RG = push_pull(np.stack([R, G], -1), mask)
    RG += (np.random.default_rng(7).random((N, N, 2)) - 0.5) * (1.0 / 63)       # tramado antes del BC1 (5:6:5): sin bandas
    R, G = np.clip(RG[..., 0], 0, 1), np.clip(RG[..., 1], 0, 1)
    F = Ftex(open(tex_path('thigh_srm'), 'rb').read())
    F.mips = MTP.encode_chain(F, np.stack([R, G, np.zeros_like(R), np.ones_like(R)], -1)); open(out + 'thigh_srm.ftex', 'wb').write(F.to_bytes())
    Image.fromarray((np.stack([R, G, np.zeros_like(R)], -1) * 255).astype(np.uint8)).resize((2048, 2048)).save(out + 'vista_thigh_srm.png')
    # 8) translucidez (2048). (19/12) antes plana en 0.093 (el shader de piel toma 0.143 como "normal": la pierna recibia 2/3 de la luz
    #    que cruza la piel). Ahora media ~0.13 y sigue a la anatomia: mas en la carne (gemelo, cara de adentro del muslo, isquios) y en
    #    el hueco de atras de la rodilla (piel fina), menos sobre la tibia, la rotula y los condilos (hueso justo abajo).
    F = Ftex(open(tex_path('thigh_trm'), 'rb').read()); w_, h_ = F.mip_size(0)
    TRB = float(os.environ.get('TRM_BASE', '0.128'))
    tr = TRB + 0.030 * carne + 0.025 * hueco - 0.040 * hueso + 0.020 * np.clip(cav, -1, 1) - 0.015 * np.clip(-cav, 0, 1)
    # (19/12 21:56, Agustin: "el mapa de translucidez es un poco pobre") ahora parte del GROSOR REAL horneado de la pierna
    # (tools/sss_mapas/hornear_grosor_pierna.py: mm de carne que cruza la luz y mm de piel sobre el hueso): tobillo, Aquiles, bordes
    # de la rotula y tendones de la corva dejan pasar mas; tibia, rotula, maleolos y condilos casi nada. Encima, la anatomia de antes
    # a la mitad, el relieve fino (pliegues = piel mas fina) y un moteado de 2-6 mm (capilares). TRM_GROSOR=0 = como antes.
    GV = os.environ.get('GROSOR_PNG', '/mnt/project-files/body_mod/grosor_sss_pierna_20261219/grosor_visor.png')
    if os.environ.get('TRM_GROSOR', '1') == '1' and os.path.exists(GV):
        g_ = np.asarray(Image.open(GV).convert('RGB').resize((N, N), Image.BICUBIC)).astype(np.float32) / 255
        mm_g = g_[..., 0] ** 2 * 120.0; hu_g = np.clip(g_[..., 1] * 40.0 / 12.0, 0, 1)
        thin = np.clip((118.0 - mm_g) / 70.0, 0, 1) * (0.35 + 0.65 * hu_g)
        mot = gaussian_filter(np.random.default_rng(81).standard_normal((N // 4, N // 4)).astype(np.float32), 2.2) - gaussian_filter(np.random.default_rng(82).standard_normal((N // 4, N // 4)).astype(np.float32), 6.0)
        mot = np.asarray(Image.fromarray(mot / (mot.std() + 1e-9)).resize((N, N), Image.BICUBIC))
        tr2 = 0.100 + 0.082 * thin - 0.022 * (1 - hu_g) + 0.5 * (tr - TRB) + 0.010 * np.clip(cav, -1, 1) + 0.005 * mot
        print('trm con grosor: media %.3f p5 %.3f p95 %.3f (antes media %.3f p5 %.3f p95 %.3f)' % (tr2[mask].mean(), *np.percentile(tr2[mask], [5, 95]), tr[mask].mean(), *np.percentile(tr[mask], [5, 95])))
        tr = tr2 + (TRB - tr2[mask].mean())          # misma media que antes: no cambia cuanta luz cruza en total, cambia donde
    tr = push_pull(np.clip(tr, 0.06, 0.20)[..., None], mask)[..., 0]
    tr = tr.reshape(h_, N // h_, w_, N // w_).mean((1, 3))
    tr = np.clip(tr + (np.random.default_rng(8).random(tr.shape) - 0.5) * (1.0 / 63), 0, 1)
    F.mips = MTP.encode_chain(F, np.stack([tr, tr, tr, np.ones_like(tr)], -1)); open(out + 'thigh_trm.ftex', 'wb').write(F.to_bytes())
    Image.fromarray((np.clip(tr / 0.2, 0, 1) * 255).astype(np.uint8)).save(out + 'vista_thigh_trm.png')
    print('listo')
