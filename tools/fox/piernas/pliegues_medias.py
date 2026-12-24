# PLIEGUES DE LAS MEDIAS (15/12): socks_nrm nuevo (3264 x 3264, mismo formato que el de TorsoBody) para las medias nuevas.
# El juego lee el relieve de la media con la UV2 (las tangentes guardadas de Konami siguen la UV2): cada media tiene su isla
#   media (middle) u 0-0.35 | alta (long) u 0.35-0.66 | corta (short) u 0.66-0.98, v 0.41-0.99 | sin canillera (noguard) u 0.67-0.99, v 0.15-0.41
# El relieve se arma en milimetros sobre la superficie de cada media (altura y, angulo desde el frente, arco en mm) y se pasa a
# normal de tangente con el largo real de cada texel (R = -dh/du, G = +dh/dv como el resto de los mapas de TorsoBody).
#   - tobillo: tela amontonada (pliegues de 1-2 mm, mas en el frente donde dobla el pie y atras sobre el talon)
#   - debajo del puno: arrugas cortas de compresion; puno: elastico (rayas horizontales) y canale mas marcado
#   - media / alta: tela tirante sobre la canillera (lineas finas) y pliegues que abrazan el borde de abajo y de arriba de la placa
#   - alta: pliegues en diagonal atras de la rodilla
#   - toda la media: canale fino (tejido) y ondas suaves de la tela
import sys, os, types, numpy as np
sys.modules['make_fpk_sin_short'] = types.SimpleNamespace(entries=None)
sys.path.insert(0, '/home/user/w'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox')
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/torsobody')
import subdividir_publico as SP, fmdl as FM
from fmdl import Fmdl
from scipy.ndimage import gaussian_filter, distance_transform_edt, binary_dilation
from bake import uv_raster
from PIL import Image
N = 3264
TOP = {'short': 0.300, 'middle': 0.480, 'long': 0.625, 'noguard': 0.538}   # (21/12 07:48, Agustin eligio en la imagen de opciones: corta 1, normal 4, larga 7 = 19 / 37 / 52 cm sobre el tobillo; antes 0.350 / 0.512 / 0.588)
#   # (21/12) los mismos de medias.py (desde el 19/12 la normal y la larga son mas bajas)
# largo del puno doblado (borde -> dobladillo). 15/12 23:32 Agustin: en la de partido "un poco mas largo como el original" (medido en la vista contra la original: ~6.5 cm)
HEM = {'short': 0.034, 'middle': 0.065, 'long': 0.065, 'noguard': 0.065}
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def read(nm, d='out_B'):
    F = Fmdl(os.path.join(d, nm + '.fmdl')); M = SP.read_mesh(F, 0); m = FM.meshes(F)[0]
    vf = [v for v in M['vfs'] if v['usage'] == 9][0]
    uv2 = np.ascontiguousarray(SP.get_attr(M, vf)).view(np.float16).reshape(len(m['pos']), -1).astype(np.float64)[:, :2]
    return m['pos'].astype(np.float64), m['faces'].astype(np.int64), uv2

def surface_coords(P):
    """por vertice: lado (+1 izq x>0), angulo desde el frente (+ = hacia afuera), radio; centro del anillo por franja de 1 cm"""
    side = np.where(P[:, 0] > 0, 1.0, -1.0); th = np.zeros(len(P)); r = np.zeros(len(P))
    for sd in (1.0, -1.0):
        s = side == sd; yb = np.round(P[s, 1] / 0.01).astype(int)
        cx = np.zeros(s.sum()); cz = np.zeros(s.sum())
        for b in np.unique(yb):
            k = yb == b; cx[k] = P[s][k, 0].mean(); cz[k] = P[s][k, 2].mean()
        # centro suave en y
        o = np.argsort(P[s, 1]); cx[o] = gaussian_filter(cx[o], 40, mode='nearest'); cz[o] = gaussian_filter(cz[o], 40, mode='nearest')
        dx = (P[s, 0] - cx) * sd; dz = P[s, 2] - cz
        th[s] = np.arctan2(dx, dz); r[s] = np.hypot(dx, dz)
    return side, th, r

def wrap(a): return (a + np.pi) % (2 * np.pi) - np.pi

class Folds:
    """suma de pliegues: cresta gaussiana con valles suaves a los lados, ondulada, con largo angular limitado"""
    def __init__(s): s.h = None
    blur = 0.0   # (m) la malla lleva los pliegues ensanchados (gaussiana de 'blur'); el mapa lleva el resto
    def add(s, Y, TH, S, R, rng, n, y0, y1, A, sig, dth, thc=None, tilt=0.0, wav=(1.0, 3.0)):
        for _ in range(n):
            yc = rng.uniform(y0, y1); a = rng.uniform(*A); sg = rng.uniform(*sig) / 1000
            if s.blur > 0: se = np.hypot(sg, s.blur); a = a * sg / se; sg = se
            c = thc(rng) if callable(thc) else (rng.uniform(-np.pi, np.pi) if thc is None else thc)
            half = np.deg2rad(rng.uniform(*dth)); tl = rng.uniform(-tilt, tilt)
            wa = rng.uniform(*wav) / 1000; k = rng.uniform(2, 5); ph = rng.uniform(0, 2 * np.pi)
            dthv = wrap(TH - c)
            yy = yc + tl * dthv * R + wa * np.sin(k * dthv + ph)
            d = (Y - yy) / sg
            prof = np.exp(-0.5 * d * d) - 0.28 * (np.exp(-0.5 * ((d - 1.9) / 0.9) ** 2) + np.exp(-0.5 * ((d + 1.9) / 0.9) ** 2))
            win = ss(1.0, 0.55, np.abs(dthv) / half)       # se apaga en las puntas
            s.h += a * prof * win

def height(kind, Y, TH, R, side, rng, blur=0.0, geo=False, WL=None):
    """altura (mm) de la tela; geo=True: solo los pliegues ensanchados (lo que va en la malla), sin tejido"""
    T = TOP[kind]; S = TH * R                       # arco en m
    F = Folds(); F.h = np.zeros_like(Y); F.blur = blur
    k = 1.3 if kind == 'short' else 1.15
    front_back = lambda g: (0.0 if g.uniform() < 0.55 else np.pi) + g.normal(0, 0.45)
    # (21/12, Agustin: "la forma del tobillo esta bien en la normal ... en la corta esta super grande y la de larga") el MISMO tobillo en
    # las tres medias de medias.py: los pliegues del tobillo salen siempre del sorteo de la media normal (antes la corta llevaba 10
    # pliegues 13 % mas altos hasta 0.24 y cada largo su propio sorteo)
    ra = rng_for('middle', side) if kind in GEO_KINDS else rng
    # (21/12 07:48, Agustin: "la mas baja suelta mas el pie") la corta, floja: los mismos pliegues un 25 % mas hondos; la larga, tirante: 15 % menos
    ka = {'short': 1.45, 'middle': 1.15, 'long': 1.0}.get(kind, k)
    # tobillo amontonado
    F.add(Y, TH, S, R, ra, 8 if kind in GEO_KINDS else (10 if kind == 'short' else 8), 0.085, 0.20, (1.2 * ka, 2.4 * ka), (1.8, 3.2), (40, 110), front_back, 0.12)
    # pliegue del frente del tobillo (donde dobla el pie)
    F.add(Y, TH, S, R, ra, 3, 0.088, 0.122, (1.8, 2.8), (2.0, 3.0), (55, 80), lambda g: g.normal(0, 0.15), 0.05)
    # arriba del talon
    F.add(Y, TH, S, R, ra, 2, 0.095, 0.13, (1.3, 2.0), (1.8, 2.6), (40, 60), lambda g: np.pi + g.normal(0, 0.2), 0.08)
    # bajo el puno: arrugas cortas de compresion
    F.add(Y, TH, S, R, rng, 9, T - HEM[kind] - 0.030, T - HEM[kind] - 0.004, (0.45, 0.8), (1.1, 1.7), (14, 38), None, 0.25, (0.3, 1.0))
    if kind in ('middle', 'long'):
        # canillera: pliegues que abrazan el borde de abajo (0.17-0.19) y de arriba (0.40-0.42) de la placa (frente, 8 grados adentro)
        gc = lambda g: -0.14 + g.normal(0, 0.12)
        # (21/12) canillera nueva de medias.py: de 0.205 a 0.405 (antes 0.168-0.415)
        F.add(Y, TH, S, R, rng, 3, 0.186, 0.206, (1.0, 1.5), (1.6, 2.4), (35, 55), gc, 0.05)
        F.add(Y, TH, S, R, rng, 2, 0.408, 0.428, (0.7, 1.0), (1.6, 2.2), (30, 50), gc, 0.05)
    if kind == 'long':
        # atras de la rodilla: pliegues en diagonal
        F.add(Y, TH, S, R, rng, 5, 0.495, T - HEM[kind] - 0.004, (1.1, 1.7), (2.0, 3.0), (35, 60), lambda g: np.pi + g.normal(0, 0.3), 0.35)
    if kind == 'noguard':
        # sin placa la tela cae un poco sobre la canilla: ondas blandas
        F.add(Y, TH, S, R, rng, 5, 0.22, 0.44, (0.4, 0.7), (2.5, 4.0), (35, 70), lambda g: g.normal(0, 0.35), 0.15)
    h = F.h
    h *= np.where(Y < 0.07, ss(0.055, 0.07, Y), 1.0)       # adentro del botin no hace falta
    if geo: return h
    # puno: elastico (rayas horizontales cada 3.5 mm) y canale mas marcado
    cuff = ss(T - HEM[kind] + 0.001, T - HEM[kind] + 0.003, Y)   # capa doblada (arriba del dobladillo)
    # (21/12, Agustin: "la textura sigue estando estirada en muchas partes tanto que no se aprecian los detalles") TEJIDO v2. Antes: canale
    # de 1.4 mm de paso fijo medido en arco (S = angulo x radio): 3.6 texeles por raya (no se veia) y, como el radio cambia con la altura,
    # las rayas se abrian en abanico (se leia estirado / torcido). Ahora, como una media de verdad, la CANTIDAD de columnas del tejido
    # es fija en toda la vuelta: N_TEJ en el cuerpo (2 mm en el tobillo, 3 mm en la pantorrilla: la tela tirante se abre) y N_PUNO
    # canales anchos en la vuelta del puno. Enteros: cierra en la costura.
    # La columna del tejido es la COLUMNA DE LA MALLA (WL, en vueltas): con el angulo medido por posicion (TH) cada arruga o cambio de
    # centro torcia las rayas en remolinos (visto en el visor, vista de relieve).
    wl = 2 * np.pi * WL if WL is not None else TH
    # sin el segundo armonico en el cuerpo (2.5 a 4 texeles: al limite de lo que entra en la textura)
    h += cuff * (0.03 * np.cos(2 * np.pi * (T - Y) / 0.0035) + 0.15 * (np.cos(N_PUNO * wl) + 0.25 * np.cos(2 * N_PUNO * wl)))
    h += (1 - cuff) * 0.09 * np.cos(N_TEJ * wl)
    return h

N_TEJ, N_PUNO = 120, 84              # columnas del tejido alrededor de la pierna (cuerpo / vuelta del puno)
GUARD_Y = (0.305, 0.100)              # canillera: centro y media altura (m): de 0.205 a 0.405
GUARD_A = 0.92                        # medio ancho en el centro (rad, ~53 grados)
GUARD_MM = 6.5                        # grosor en el centro (mm); el borde queda en GUARD_BORDE de eso
GUARD_BORDE = 0.80
GEO_BLUR = 0.003                      # (m) ancho extra de los pliegues que van en la malla (anillos cada 4-5 mm)
GEO_KINDS = ('short', 'middle', 'long')  # medias hechas por medias.py (la noguard es la de Konami ajustada: todo en el mapa)
def rng_for(kind, sd, k=0): return np.random.default_rng(1215 + 17 * len(kind) + (0 if sd > 0 else 7) + 1000 * k)
def lowfreq(Y, S, rng, side):
    # ondas suaves de la tela: ruido estirado en vertical (tension a lo largo de la pierna), 0.25 mm
    G = 512; g = rng.normal(size=(G, G)); g = gaussian_filter(g, (11, 10), mode="wrap")   # ~15 mm en vertical x 6 mm alrededor; g /= g.std()
    iy = (np.clip(Y, 0, 0.7) / 0.7 * (G - 1)).astype(int); ix = ((S / 0.30) % 1.0 * (G - 1)).astype(int)
    return 0.25 * g[iy, (ix + (0 if side > 0 else G // 2)) % G]

def main(out='tex'):
    hmap = np.zeros((N, N), np.float32); mask = np.zeros((N, N), bool)
    dU = np.zeros((N, N), np.float32); dV = np.zeros((N, N), np.float32)     # mm por texel en u y en v
    pieces = [('short', 'socks_short'), ('middle', 'socks_middle'), ('long', 'socks_long'), ('noguard', 'socks_noguard')]
    for kind, nm in pieces:
        P, Fc, uv2 = read(nm)
        side, th, r = surface_coords(P)
        tid, bar = uv_raster(uv2, Fc, N)
        m = tid >= 0
        tri = Fc[tid[m]]; b = bar[m]
        def interp(a): return (a[tri] * b).sum(1)
        # (21/12) el puno nuevo tiene los bordes ondulados (vertices corridos en alto): el diseno se lee con el alto del anillo (Yn de
        # socks_*_geo.npz), asi el acanalado de la vuelta empieza justo en el labio en toda la vuelta
        Yv = P[:, 1]; gp = os.path.join('out_B', nm + '_geo.npz')
        if os.path.exists(gp):
            g_ = np.load(gp)
            if 'Yn' in g_.files and len(g_['Yn']) == len(P) and np.abs(g_['V'] - P).max() < 2e-3: Yv = g_['Yn'].astype(np.float64)
        Y = interp(Yv); R = interp(r)
        TH = np.arctan2(interp(np.sin(th)), interp(np.cos(th)))
        SD = np.sign(interp(side))
        WL = interp((np.arange(len(P)) % 65) / 64.0) if kind in GEO_KINDS else None     # columna de la malla (65 por anillo, la ultima repite la primera)
        # largo del texel: jacobiano de cada triangulo (m por unidad de uv) -> mm por texel
        e1 = P[Fc[:, 1]] - P[Fc[:, 0]]; e2 = P[Fc[:, 2]] - P[Fc[:, 0]]
        d1 = uv2[Fc[:, 1]] - uv2[Fc[:, 0]]; d2 = uv2[Fc[:, 2]] - uv2[Fc[:, 0]]
        det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; det = np.where(np.abs(det) < 1e-12, 1e-12, det)
        Pu = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det[:, None]; Pv = (e2 * d1[:, :1] - e1 * d2[:, :1]) / det[:, None]
        mu = np.linalg.norm(Pu, axis=1) * 1000 / N; mv = np.linalg.norm(Pv, axis=1) * 1000 / N
        H = np.zeros(m.sum())
        for sd in (1.0, -1.0):
            k = SD == sd
            H[k] = height(kind, Y[k], TH[k], R[k], sd, rng_for(kind, sd), WL=None if WL is None else WL[k]) + lowfreq(Y[k], TH[k] * R[k], rng_for(kind, sd, 1), sd)
            if kind in GEO_KINDS:     # lo que ya esta en la malla (pliegues ensanchados) no va dos veces
                H[k] -= height(kind, Y[k], TH[k], R[k], sd, rng_for(kind, sd), blur=GEO_BLUR, geo=True)
        if kind in GEO_KINDS:   # parte de adentro del borde doblado (3 ultimas filas de cada pierna): relieve plano
            nv = len(P); half = nv // 2; W_ = 65; nr = half // W_; fb = np.zeros(nv, bool)
            for o in (0, half): fb[o + (nr - 3) * W_: o + nr * W_] = True
            H[fb[tri].any(1)] = 0.0
        hmap[m] = H; mask |= m; dU[m] = np.clip(mu[tid[m]], 0.05, 2); dV[m] = np.clip(mv[tid[m]], 0.05, 2)
        print(kind, 'texeles', int(m.sum()), 'mm/texel u %.3f v %.3f' % (np.median(dU[m]), np.median(dV[m])), 'h p99 %.2f mm' % np.percentile(np.abs(H), 99))
    # rellenar afuera de las islas con el texel mas cercano (sin saltos en los bordes al derivar ni al bajar mips)
    idx = distance_transform_edt(~mask, return_distances=False, return_indices=True)
    hf = hmap[idx[0], idx[1]]; dUf = dU[idx[0], idx[1]]; dVf = dV[idx[0], idx[1]]
    gu = np.gradient(hf, axis=1) / dUf; gv = np.gradient(hf, axis=0) / dVf          # pendiente fisica (mm/mm)
    n = np.stack([-gu, gv, np.ones_like(gu)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    near = binary_dilation(mask, iterations=6)
    n[~near] = [0, 0, 1]
    rgba = np.concatenate([n[..., :2] * 0.5 + 0.5, n[..., 2:] * 0.5 + 0.5, np.ones((N, N, 1))], -1).astype(np.float32)
    print('pendiente: p50 %.3f p95 %.3f p99 %.3f' % tuple(np.percentile(np.hypot(gu, gv)[mask], [50, 95, 99])))
    # ftex con la cabecera del de TorsoBody (formato 11, 3264, mismas mips)
    from ftex import Ftex
    import make_texture_pack as MTP
    src = '/mnt/user-data/uploads/eFootball PES 2021/Dream Patch Sider/livecpk/TorsoBody/Asset/model/character/common/sourceimages/#windx11/socks_nrm.ftex'
    Ft = Ftex(open(src, 'rb').read())
    Ft.mips = encode_any(Ft, rgba); os.makedirs(out, exist_ok=True)
    open(os.path.join(out, 'socks_nrm.ftex'), 'wb').write(Ft.to_bytes())
    Image.fromarray((rgba[..., :3] * 255 + 0.5).astype(np.uint8)).save(os.path.join(out, 'vista_socks_nrm.png'))
    np.save('/tmp/socks_h.npy', hf.astype(np.float32))
    # hueco del tejido (para el material de la media en el visor): altura menos su promedio cercano, 0.5 = nivel medio, +-0.2 mm a tope
    from scipy.ndimage import uniform_filter
    cav = np.clip(0.5 + (hf - uniform_filter(hf, 13)) / 0.4, 0, 1); cav[~near] = 0.5
    Image.fromarray((cav * 255 + 0.5).astype(np.uint8)).save(os.path.join(out, 'socks_cavidad.png'))
    v = np.clip(0.5 + hf / 4.0, 0, 1); v[~near] = 0.5
    Image.fromarray((v * 255).astype(np.uint8)).resize((1632, 1632)).save(os.path.join(out, 'vista_socks_altura.png'))

def encode_any(F, rgba0):
    """como make_texture_pack.encode_chain pero con mips de tamano impar (3264 -> ... 51 -> 25): baja con resize"""
    import etcpak
    mips = []; cur = rgba0
    for i in range(len(F.mips)):
        w, h = F.mip_size(i)
        if cur.shape[0] != h or cur.shape[1] != w:
            if cur.shape[0] == 2 * h and cur.shape[1] == 2 * w:
                # (21/12) filtro [1 3 3 1] / 8 antes de bajar a la mitad. Con el promedio de 2x2 el canale del tejido (5 a 9 texeles por
                # columna) no se borraba al alejarse: quedaba un 20 % doblado en las mips 2 / 3 como rayas anchas y remolinos (muare)
                for ax in (0, 1):
                    c_ = np.moveaxis(cur, ax, 0); p_ = np.concatenate([c_[:1], c_, c_[-1:]], 0)
                    cur = np.moveaxis((p_[0:-3:2] + 3 * p_[1:-2:2] + 3 * p_[2:-1:2] + p_[3::2]) / 8.0, 0, ax)
            else:
                cur = np.stack([np.asarray(Image.fromarray(cur[..., c]).resize((w, h), Image.BOX)) for c in range(4)], -1)
        if i > 0:   # renormalizar la normal en cada mip
            nn = cur[..., :3] * 2 - 1; nn /= np.linalg.norm(nn, axis=-1, keepdims=True) + 1e-6; cur = cur.copy(); cur[..., :3] = nn * 0.5 + 0.5
        u8 = np.ascontiguousarray(np.clip(np.round(cur * 255.0), 0, 255).astype(np.uint8))
        pw, ph = (w + 3) // 4 * 4, (h + 3) // 4 * 4
        if (pw, ph) != (w, h): u8 = np.pad(u8, ((0, ph - h), (0, pw - w), (0, 0)), mode='edge')
        blk = etcpak.compress_bc7(u8.tobytes(), pw, ph, None)
        # el ftex de TorsoBody guarda las mips chicas con largo w*h (102x102 = 10404, no multiplo de 16): mismo largo que el original
        L = len(F.mips[i]); blk = bytes(blk)[:L] + b'\0' * max(0, L - len(blk))
        mips.append(bytes(blk))
    return mips

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'tex')
