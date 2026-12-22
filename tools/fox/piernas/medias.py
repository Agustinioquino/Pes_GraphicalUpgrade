# MEDIAS NUEVAS (corta / media / alta) hechas sobre la pierna nueva: la tela cubre la forma mas grande de las tres (A / B / C) + 1.6 mm,
# abajo (tobillo, dentro del botin) sigue la media de Konami; puno elastico arriba con borde doblado. UV, UV2 y color de vertice
# pasados de la media de Konami (los disenos de medias de cada equipo siguen saliendo igual); pesos de la pierna (no se separan al correr).
import sys, os, types, numpy as np
sys.modules['make_fpk_sin_short'] = types.SimpleNamespace(entries=None)
sys.path.insert(0, '/home/user/w'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox')
import subdividir_publico as SP
from fmdl import Fmdl
import fmdl as FM
from scipy.ndimage import gaussian_filter
from pliegues_medias import HEM as PL_HEM
from secc import radii
from geom import closest_on_tris, vnormals, tangents, weld_index
from pesos import transfer
import caras
from exportar import fill_streams
FPK = '/home/user/w/piernas/fpk/'
TOP = {'short': 0.350, 'middle': 0.512, 'long': 0.588}   # (19/12 noche) normal 2.6 cm mas abajo, larga 3.9 cm mas corta
NS = 64; TH0 = np.arange(NS) * 2 * np.pi / NS
THIGH_BONES = [b['name'] for b in Fmdl(FPK + 'thigh_short.fmdl').bones]
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def seam_angle(m, side):
    P = m['pos']; uv = m['uv']; sg = 1 if side == 'l' else -1
    sel = (P[:, 0] * sg > 0) & (P[:, 1] > 0.18) & (P[:, 1] < 0.34)
    c = P[sel].mean(0); th = np.arctan2(P[sel, 0] - c[0], P[sel, 2] - c[2]) % (2 * np.pi)
    u = uv[sel, 0]; lo = u <= np.percentile(u, 3); hi = u >= np.percentile(u, 97)
    a = np.angle(np.exp(1j * th[lo]).mean() + np.exp(1j * th[hi]).mean()) % (2 * np.pi)
    return a
def heights(T, ln='middle'):
    """(15/12 v3) anillos: cada 4-5 mm en el tobillo (pliegues reales en la malla) y arriba (puno doblado), 7 mm en los bordes de la
    canillera y la rodilla, y la canilla lo que alcance: una malla de la media tiene que quedar < 65535 indices (<= 82 anillos)"""
    from pliegues_medias import HEM
    hem = T - HEM[ln]
    def step(y, shin):
        if y > T - 0.010 or abs(y - hem) < 0.012: return 0.004   # borde de arriba y dobladillo
        if y > hem: return 0.007                                 # la capa doblada es lisa
        if 0.085 <= y < 0.235: return 0.004 if ln == 'short' else 0.005
        if ln != 'short' and 0.37 < y < 0.43: return 0.007
        if ln == 'long' and abs(y - 0.543) < 0.05: return 0.007
        return shin
    for shin in (0.008, 0.009, 0.010, 0.011, 0.012, 0.014, 0.016):
        ys = [0.055]
        while ys[-1] < T - 1e-4: ys.append(ys[-1] + step(ys[-1], shin))
        ys[-1] = T
        # dobladillo del puno: anillos justos para el escalon redondeado
        ys = np.sort(np.concatenate([ys, hem + np.array([-0.003, -0.0015, 0.0, 0.0012, 0.0025, 0.004])]))
        keep = [ys[0]]
        for y in ys[1:]:
            if y - keep[-1] > 0.0009: keep.append(y)
        keep[-1] = T; ys = np.array(keep)
        if len(ys) <= 82: return ys
    raise ValueError('demasiados anillos')
def side_sock(side, ln, sockm):
    D = {op: np.load('pierna_%s_%s.npz' % (op, side)) for op in 'ABC'}
    B = D['B']; ty = B['y']; RC, RF, RSd, th_leg = B['RC'], B['RF'], B['RSd'], B['th']
    seam = seam_angle(sockm, side); th = (TH0 + seam) % (2 * np.pi)
    T = TOP[ln]; ys = heights(T, ln)
    # forma mas grande de las tres, en los angulos de la media
    def leg_r(op, y):
        RR = D[op]['RR']; i = np.clip(np.searchsorted(ty, y) - 1, 0, len(ty) - 2); t = np.clip((y - ty[i]) / (ty[i + 1] - ty[i]), 0, 1)
        r = RR[i] * (1 - t) + RR[i + 1] * t
        return np.interp(th, th_leg, r, period=2 * np.pi)
    def frame_at(y):
        i = np.clip(np.searchsorted(ty, y) - 1, 0, len(ty) - 2); t = np.clip((y - ty[i]) / (ty[i + 1] - ty[i]), 0, 1)
        c = RC[i] * (1 - t) + RC[i + 1] * t; f = RF[i] * (1 - t) + RF[i + 1] * t; s = RSd[i] * (1 - t) + RSd[i + 1] * t
        if y < ty[0]: c = RC[0].copy(); c[1] = y; f, s = RF[0], RSd[0]
        f = f / np.linalg.norm(f); s = s / np.linalg.norm(s); n = np.cross(s, f); n /= np.linalg.norm(n)
        return c, f, s, n
    ENV = []; RK = []; FR = []
    for y in ys:
        c, f, s, n = frame_at(y); FR.append((c, f, s))
        env = np.max([leg_r(op, max(y, ty[0])) for op in 'ABC'], 0) if y >= ty[0] else np.zeros(NS)
        # media de Konami por rayos desde el mismo centro (en los angulos th, 4 muestras por segmento)
        thf = (np.repeat(th, 4) + np.tile((np.arange(4) - 1.5) / 4 * 2 * np.pi / NS, NS))
        rk, _ = radii(sockm['pos'], sockm['faces'], c, n, (thf - 0) % (2 * np.pi), 0.2, f_s=(f, s))   # (15/12 v2) siempre el plano del anillo: cambiar de plano en 0.20 dejaba un escalon en el tobillo
        ok = np.isfinite(rk) & (rk < 0.16)
        rk = np.interp(thf, thf[ok], rk[ok], period=2 * np.pi).reshape(NS, 4).mean(1) if ok.sum() > 10 else np.full(NS, np.nan)
        ENV.append(env); RK.append(rk)
    ENV = np.array(ENV); RK = np.array(RK)
    if np.isnan(RK).any():
        for i in range(len(RK)):
            if np.isnan(RK[i]).any(): RK[i] = RK[i - 1] if i else np.nanmean(RK, 0)
    RK = gaussian_filter(RK, (1.5, 1.0), mode=('nearest', 'wrap'))   # (15/12 v2) sin quiebres entre anillos (Agustin: "formas raras")
    # tela: se apoya en lo saliente y puentea los huecos (no entra en cada surco del musculo)
    sm = gaussian_filter(ENV, (2.5, 2.0), mode=('nearest', 'wrap'))
    tgt = gaussian_filter(np.maximum(ENV, sm), (1.0, 1.0), mode=('nearest', 'wrap')) + 0.0016
    # (15/12 v3) abajo de 0.30 la pierna nueva no se dibuja (corte mas bajo 0.316): ahi manda la media de Konami (tobillo que calza en el
    # botin) y pasa suave a la forma de la pierna; el tope "no atravesar la piel" solo donde hay piel. Antes el tope empezaba en 0.12 con
    # el borde ensanchado del escaneo (talon) y dejaba un labio en el tobillo.
    w = ss(0.16, 0.30, ys)[:, None]
    R = (1 - w) * RK + w * tgt
    # (19/12) pierna ENTERA bajo la media (hasta 0.12): la tela queda siempre por fuera de la piel mas grande desde 0.17 (mas abajo la
    # piel va metida 4 mm: tobillo dentro de media y botin)
    wc = ss(0.16, 0.19, ys)[:, None]
    R = R + wc * np.maximum(0, ENV + 0.0018 - R)
    # canillera (media y alta): placa rigida de ~3.5 mm adelante de la tibia, 8 cm de ancho, de 0.18 a 0.41; la tela la cubre y
    # marca su borde. Va un poco hacia adentro (la tibia se toca por la cara interna)
    if ln != 'short':
        # frente real de la pierna (+Z del juego) en el marco de cada anillo, corrido 8 grados hacia adentro (-X izq / +X der)
        med = np.array([-1.0 if side == 'l' else 1.0, 0, 0])
        a = np.zeros((len(ys), NS))
        for i in range(len(ys)):
            c, f, s_ = FR[i]; d = np.cos(th)[:, None] * f + np.sin(th)[:, None] * s_
            tgt_d = np.array([0, 0, 1.0]) * np.cos(0.14) + med * np.sin(0.14)
            a[i] = np.arccos(np.clip(d @ tgt_d / np.linalg.norm(d, axis=1), -1, 1))
        wa = ss(0.80, 0.62, a); wy = ss(0.168, 0.188, ys)[:, None] * (1 - ss(0.385, 0.415, ys))[:, None]
        c0 = np.argmin(a, 1); R0 = gaussian_filter(R[np.arange(len(ys)), c0], 2.0, mode='nearest')
        plate = (R0 + 0.0045)[:, None] / np.cos(0.6 * np.clip(a, 0, 0.9))   # placa curva, mas plana que la canilla
        dR = (np.maximum(plate, R + 0.0015) - R) * wy * wa
        R = R + gaussian_filter(dR, (0.8, 0.8), mode=('nearest', 'wrap'))   # la tela puentea el borde de la placa
    # (15/12 v3, Agustin: "pliegues reales en el modelo") pliegues en la malla: el mismo diseno que el mapa (pliegues_medias.py),
    # ensanchados GEO_BLUR para los anillos de 4-5 mm; el mapa de relieve lleva solo lo fino que falta
    import pliegues_medias as PL
    sd = 1.0 if side == 'l' else -1.0
    TF = np.zeros((len(ys), NS))
    for i in range(len(ys)):
        c, f, s_ = FR[i]; d = np.cos(th)[:, None] * f + np.sin(th)[:, None] * s_
        TF[i] = np.arctan2(d[:, 0] * sd, d[:, 2])                # angulo desde el frente (+ = afuera), como en el mapa
    Yg = np.repeat(ys[:, None], NS, 1)
    dh = PL.height(ln, Yg.ravel(), TF.ravel(), R.ravel(), sd, PL.rng_for(ln, sd), blur=PL.GEO_BLUR, geo=True).reshape(R.shape) / 1000
    R = R + dh
    R = R + ss(0.16, 0.19, ys)[:, None] * np.maximum(0, ENV + 0.0014 - R)      # donde hay piel la tela no la atraviesa
    # (15/12 v3, Agustin: "falta la parte de arriba de la media que se ve en el original, el doblez") PUNO DOBLADO: la capa de afuera
    # baja 3.4 cm desde el borde y queda 3.5 mm por encima de la media, con el dobladillo redondeado y la media apretada justo debajo
    hem = T - PL.HEM[ln]
    R += (0.0035 * ss(hem - 0.0012, hem + 0.0012, ys) + 0.0008 * np.exp(-((ys - (hem + 0.0016)) / 0.0011) ** 2)
          - 0.0003 * np.exp(-((ys - (hem - 0.0022)) / 0.0012) ** 2))[:, None]
    P = []
    for i, y in enumerate(ys):
        c, f, s = FR[i]; d = np.cos(th)[:, None] * f + np.sin(th)[:, None] * s
        P.append(c + R[i][:, None] * d)
    # borde doblado: arriba del todo la tela vuelve 2.4 mm hacia adentro y baja 1 cm por dentro
    c, f, s = FR[-1]; d = np.cos(th)[:, None] * f + np.sin(th)[:, None] * s
    # (el borde de adentro apoya sobre la piel de la forma mas gruesa: no queda hueco oscuro entre media y pierna)
    rin = np.maximum(np.max([leg_r(op, T) for op in 'ABC'], 0) + 0.0008, R[-1] - 0.0060)   # (v3) apoya sobre la forma mas grande (C en tension no la atraviesa)
    # (v3) borde grueso y redondo como el de Konami: punta 1.8 mm arriba, la capa de adentro arranca 0.4 mm arriba del borde
    P.append(c + (0.5 * (R[-1] + rin))[:, None] * d + np.array([0, 0.0018, 0])); P.append(c + rin[:, None] * d + np.array([0, 0.0004, 0]))
    P.append(c + rin[:, None] * d - np.array([0, 0.010, 0]))
    P = np.array(P); P = np.concatenate([P, P[:, :1]], 1)          # columna repetida (costura de la UV)
    return P, th, seam
def dll_counts():
    import glob, re
    out = set()
    for f in glob.glob('/home/user/Pes_GraphicalUpgrade/src/*.cpp'):
        out |= {int(x) for x in re.findall(r'(?<![0-9.x])([0-9]{4,5})u?(?![0-9.])', open(f, errors='ignore').read())}
    return out | {65280, 65283, 65289}
def faces_grid(nr, W, lat):
    Fq = []
    for i in range(nr - 1):
        for j in range(W - 1):
            a, b, c, d = i * W + j, i * W + j + 1, (i + 1) * W + j + 1, (i + 1) * W + j
            Fq += [(a, c, b), (a, d, c)] if lat > 0 else [(a, b, c), (a, c, d)]
    return np.array(Fq)
def build(ln):
    src = FPK + 'socks_%s.fmdl' % ln; F0 = Fmdl(src); M0 = SP.read_mesh(F0, 0); km = FM.meshes(F0)[0]
    # atributos crudos de Konami: color (3) y uv2 (9)
    col = uv2 = None
    for vf in M0['vfs']:
        if vf['usage'] == 3: col = SP.decode(vf, SP.get_attr(M0, vf))
        if vf['usage'] == 9: uv2 = SP.decode(vf, SP.get_attr(M0, vf))
    Vs = []; Fs = []; Ps = []; o = 0; nudge = []; shapes = []
    for side in 'lr':
        P, th, seam = side_sock(side, ln, km); nr, W = P.shape[:2]; shapes.append((nr, W))
        Vs.append(P.reshape(-1, 3)); Fs.append(faces_grid(nr, W, 1 if side == 'l' else -1) + o); o += nr * W
        # para leer la UV: la columna 0 mira un poquito despues de la costura y la ultima un poquito antes
        nj = np.zeros((nr, W)); nj[:, 0] = 1; nj[:, -1] = -1; nudge.append(nj.ravel())
    V = np.concatenate(Vs); Fc = np.concatenate(Fs); nud = np.concatenate(nudge)
    # punto de lectura con el empujon angular (1 grado) alrededor del eje vertical local
    a = np.deg2rad(1.0) * nud; cx = np.where(V[:, 0] > 0, 1, -1)
    ctr = np.zeros_like(V); ctr[:, 0] = 0.17 * cx; ctr[:, 2] = 0.045; ctr[:, 1] = V[:, 1]
    q = V - ctr; Q = ctr + np.stack([q[:, 0] * np.cos(a) + q[:, 2] * np.sin(a), q[:, 1], -q[:, 0] * np.sin(a) + q[:, 2] * np.cos(a)], 1)
    # (16/12, Agustin: "en la media de konami la textura no esta desplazada") la media nueva termina 1-1.4 cm mas arriba que la de
    # Konami: la UV del kit (uv) se lee a la MISMA distancia del borde de arriba que en Konami (franja del puno igual de alta);
    # corrimiento completo en los 7 cm de arriba (puno doblado), se apaga hasta 13 cm. UV2 / color / pesos se leen como antes.
    # (16/12) lectura del lado correcto de la costura de la UV: cerca de la costura (primer / ultimo cuarto de columnas) solo se
    # buscan triangulos de Konami de la mitad de la isla que corresponde a esa punta; antes ~370 triangulos cruzaban la isla entera
    # (franja con todo el kit apretado en la cara de adentro de la pierna)
    KF = km['faces']; ku = km['uv'][KF][:, :, 0].mean(1); kx = np.sign(km['pos'][KF][:, :, 0].mean(1))
    colf = np.concatenate([np.tile(np.arange(W_) / (W_ - 1), nr_) for nr_, W_ in shapes])
    def leer(Qp):
        t_, b_, d_ = closest_on_tris(Qp, km['pos'], KF); t_ = t_.copy(); b_ = b_.copy(); d_ = d_.copy()
        for sgn in (1, -1):
            sv = np.sign(V[:, 0]) == sgn; fs = kx == sgn; u_lo, u_hi = ku[fs].min(), ku[fs].max(); mid = 0.5 * (u_lo + u_hi)
            u_ = (km['uv'][KF[t_]][:, :, 0] * b_[:, :, None][:, :, 0]).sum(1)
            a0 = sv & (colf > 0.05) & (colf < 0.20); a1 = sv & (colf > 0.80) & (colf < 0.95)
            lo_first = np.median(u_[a0]) < np.median(u_[a1])
            for ends, low in (((colf < 0.25), lo_first), ((colf > 0.75), not lo_first)):
                sel = sv & ends; fsub = np.where(fs & ((ku < mid) if low else (ku >= mid)))[0]
                tt, bb, dd = closest_on_tris(Qp[sel], km['pos'], KF[fsub]); t_[sel] = fsub[tt]; b_[sel] = bb; d_[sel] = dd
        return t_, b_, d_
    t, b, dist = leer(Q)
    tri = KF[t]
    uv = (km['uv'][tri] * b[:, :, None]).sum(1)
    # (16/12 v3, Agustin: "sigue un poco caida el uv, y estirado en la parte de abajo") la v del kit se toma de Konami a la MISMA
    # distancia del borde de arriba, en el mismo angulo alrededor de la pierna, escalada pareja (~3 %) hasta el tobillo (Y_ANK).
    # Konami se muestrea denso sobre sus triangulos: por angulo, v mediana cada 2 mm de distancia al borde. u y el pie: como antes.
    Y_ANK, NB = 0.15, 32
    ang = lambda Pp: np.arctan2(Pp[:, 0] - 0.17 * np.sign(Pp[:, 0]), Pp[:, 2] - 0.045) * np.sign(Pp[:, 0])
    g = np.linspace(0, 1, 7); B1, B2 = np.meshgrid(g, g); m_ = (B1 + B2) <= 1; bw = np.stack([1 - B1[m_] - B2[m_], B1[m_], B2[m_]], 1)
    SP_ = np.einsum('sk,tkc->tsc', bw, km['pos'][KF]).reshape(-1, 3); SV_ = np.einsum('sk,tk->ts', bw, km['uv'][KF][:, :, 1]).reshape(-1)
    o_ = 0
    for (nr_, W_), sgn in zip(shapes, (1, -1)):
        idx = np.arange(o_, o_ + nr_ * W_).reshape(nr_, W_); o_ += nr_ * W_
        topN = V[idx[nr_ - 4], 1]; aN = ang(V[idx[nr_ - 4]])                 # borde de afuera del puno, por columna
        ks = np.sign(SP_[:, 0]) == sgn; Ps, Vs_ = SP_[ks], SV_[ks]; aK = ang(Ps)
        bK = ((aK + np.pi) / (2 * np.pi) * NB).astype(int) % NB
        topK = np.array([Ps[bK == k, 1].max() for k in range(NB)])
        dd = np.arange(0, 0.60, 0.002); LUT = np.zeros((NB, len(dd)))
        for k in range(NB):
            sel = bK == k; d_ = topK[k] - Ps[sel, 1]; v_ = Vs_[sel]; db = np.round(d_ / 0.002).astype(int)
            xs = np.unique(db); med = np.array([np.median(v_[db == q]) for q in xs])
            LUT[k] = np.interp(dd, xs * 0.002, np.maximum.accumulate(med))
        LUT = (np.roll(LUT, 1, 0) + 2 * LUT + np.roll(LUT, -1, 0)) / 4          # suave entre angulos vecinos
        fb = (aN + np.pi) / (2 * np.pi) * NB - 0.5; k0 = np.floor(fb).astype(int); t_ = fb - k0
        tK = (1 - t_) * topK[k0 % NB] + t_ * topK[(k0 + 1) % NB]
        # (16/12, Agustin: "el uv marca la separacion de la media original abajo") en el kit el puno acanalado de Konami va de v 0.307
        # a V_RIB = 0.349 (medido en el kit ARG 4K y el 1K, plantilla comun) y en Konami ocupa mas que nuestro puno doblado (6.5 cm):
        # el borde del acanalado quedaba debajo del dobladillo. Ahora todo el acanalado cae en la capa doblada (hasta el dobladillo) y
        # debajo se vuelve a la distancia de Konami en 10 cm. Solo medias con puno de 6.5 cm (la corta ya estaba bien).
        V_RIB, BL = 0.349, 0.10
        if PL_HEM.get(ln, 0) > 0.05:
            Dk = np.array([dd[min(np.searchsorted(LUT[k], V_RIB), len(dd) - 1)] for k in range(NB)])
            Drib = (1 - t_) * Dk[k0 % NB] + t_ * Dk[(k0 + 1) % NB]
            Fh = PL_HEM[ln] + 0.0015
            print('  %s lado %+d: acanalado Konami %.1f..%.1f cm -> dobladillo %.1f cm' % (ln, sgn, Drib.min() * 100, Drib.max() * 100, Fh * 100))
        else:
            Drib = None
        for i in range(nr_ - 3):
            y = V[idx[i], 1]; up = y > Y_ANK
            if not up.any(): continue
            dq = (topN - y) * (tK - Y_ANK) / (topN - Y_ANK)
            if Drib is not None:
                dq = np.where(dq <= Fh, dq * Drib / Fh,
                              np.where(dq < Fh + BL, Drib + (dq - Fh) * (Fh + BL - Drib) / BL, dq))
            vq = (1 - t_) * np.array([np.interp(dq[j], dd, LUT[k0[j] % NB]) for j in range(W_)]) + \
                 t_ * np.array([np.interp(dq[j], dd, LUT[(k0[j] + 1) % NB]) for j in range(W_)])
            w8 = ss(Y_ANK, Y_ANK + 0.03, y)                                    # empalme suave con el pie
            uv[idx[i], 1] = np.where(up, (1 - w8) * uv[idx[i], 1] + w8 * vq, uv[idx[i], 1])
    # borde doblado (3 filas de arriba de cada pierna): misma u que el puno, v un poco adentro de la tela (no queda UV degenerada)
    o_ = 0
    for nr_, W_ in shapes:
        top = o_ + (nr_ - 4) * W_
        for k_, dv in ((1, 0.003), (2, 0.006), (3, 0.014)):
            uv[o_ + (nr_ - 4 + k_) * W_: o_ + (nr_ - 3 + k_) * W_] = uv[top: top + W_] + np.array([0, dv])
        o_ += nr_ * W_
    u2 = (uv2[tri] * b[:, :, None]).sum(1) if uv2 is not None else None
    # (16/12, Agustin: foto de la media normal con un corte en la cara de adentro) la isla de la UV2 de Konami tiene la costura en
    # otro angulo (cara de adentro, ~-85 grados) que nuestra malla (costura en la columna 0 / ultima): ~350 triangulos cruzaban la
    # isla entera y el relieve (socks_nrm se lee con la UV2) quedaba cortado ahi. Ahora la u2 es nuestra: columnas parejas, costura en
    # la columna 0 (la misma de la UV del kit), ancho de cada fila segun su vuelta real (como Konami: el tobillo usa menos isla) y el
    # mismo sentido que Konami. La v2 sigue siendo la de Konami. socks_nrm se vuelve a hornear con esta UV2 (pliegues_medias.py).
    if u2 is not None:
        o_ = 0
        for nr_, W_ in shapes:
            idx = np.arange(o_, o_ + nr_ * W_).reshape(nr_, W_); o_ += nr_ * W_
            U = u2[idx, 0]; lo, hi = U.min(), U.max(); sp = hi - lo
            d = np.diff((U - lo) / sp, axis=1); d -= np.round(d); sg = np.sign(np.median(d.sum(1)))
            Pv = V[idx]; circ = np.linalg.norm(np.diff(Pv, axis=1), axis=2).sum(1)
            k = (circ / circ.max())[:, None] * 0.98
            cf = np.arange(W_)[None, :] / (W_ - 1)
            u2[idx, 0] = lo + sp * (0.5 + sg * (cf - 0.5) * k)
            # las dos piernas comparten la isla: u2 crece con el angulo (hacia afuera) en las dos, asi un texel de socks_nrm es el
            # mismo lugar de la media en la izquierda y en la derecha (Konami las tenia en sentidos opuestos)
            rm = nr_ // 2; cc = (cf[0] > 0.1) & (cf[0] < 0.9); aa = np.unwrap(ang(V[idx[rm]]))
            if np.corrcoef(aa[cc], u2[idx[rm], 0][cc])[0, 1] < 0: u2[idx, 0] = lo + hi - u2[idx, 0]
    # (v3) UV2 de la parte de adentro del borde: arriba de la isla (relieve plano en socks_nrm; antes leia el de afuera y brillaba raro)
    if u2 is not None:
        o_ = 0
        for nr_, W_ in shapes:
            top = o_ + (nr_ - 4) * W_
            for k_, dv in ((1, 0.0022), (2, 0.0032), (3, 0.0042)):
                u2[o_ + (nr_ - 4 + k_) * W_: o_ + (nr_ - 3 + k_) * W_] = u2[top: top + W_] - np.array([0, dv])
            o_ += nr_ * W_
    cl = (col[tri] * b[:, :, None]).sum(1) if col is not None else None
    # pesos: Konami abajo, pierna arriba (por nombre de hueso)
    names = [bn['name'] for bn in F0.bones]; grp = F0.groups[M0['bgroup']]; local = {names[g]: i for i, g in enumerate(grp)}
    KW = np.zeros((len(V), len(grp)))
    for k in range(3):
        vi = tri[:, k]
        for j in range(4): np.add.at(KW, (np.arange(len(V)), [local[names[x]] for x in km['idx'][vi, j]]), b[:, k] * km['w'][vi, j])
    li, lw, _ = transfer(V); LW = np.zeros_like(KW); miss = np.zeros(len(V))
    for j in range(4):
        nm = [THIGH_BONES[x] for x in li[:, j]]
        for vi_, (bn, ww) in enumerate(zip(nm, lw[:, j] / 255.0)):
            if ww == 0: continue
            if bn in local: LW[vi_, local[bn]] += ww
            else: miss[vi_] += ww
    # (20/12, medido en el visor con el pique: en el tobillo la media seguia al pie (pesos de Konami: dsk_foot / sk_foot hasta y 0.24)
    # y la piel de la pierna entera, debajo, solo a la canilla (dsk_leg): al doblar el pie la piel atravesaba la media por delante.
    # Ahora la media usa los pesos de la pierna hasta el tobillo y los del pie recien adentro del botin (y < 0.125, el cuello del botin
    # llega a 0.11), igual que la piel.
    wl = ss(0.105, 0.125, V[:, 1]) * (miss < 0.05)
    W_ = KW * (1 - wl)[:, None] + LW * wl[:, None]
    order = np.argsort(-W_, 1)[:, :4]; ww = np.take_along_axis(W_, order, 1); ww /= ww.sum(1, keepdims=True)
    qw = np.floor(ww * 255).astype(int); qw[:, 0] += 255 - qw.sum(1); order = np.where(qw > 0, order, 0)
    weld = weld_index(V); N = vnormals(V, Fc, weld); Tg, tw = tangents(V, Fc, u2 if u2 is not None else uv, N); tw = -tw
    # (15/12) el relieve de la media (socks_nrm) se lee con la UV2: las tangentes de Konami siguen la UV2 (|cos| 1.0) y su w es -(el de tangents())
    attrs = {0: V, 2: np.concatenate([N, np.zeros((len(V), 1))], 1), 14: np.concatenate([Tg, tw[:, None]], 1), 1: qw.astype(float), 7: order.astype(float), 8: uv}
    if cl is not None: attrs[3] = cl
    if u2 is not None: attrs[9] = u2
    # (la media alta daba 65280 indices = la boca (mouth.fmdl) y el muslo corto nuevo: la DLL reconoce cada malla por esa cantidad)
    # -> 2 triangulos degenerados (65286; el muslo corto queda en 65283)
    # (15/12 v3) con los anillos nuevos el conteo cambia: se rellena con triangulos degenerados hasta no chocar con ningun conteo
    # que la DLL compara (todos los numeros de 4-5 cifras de src/*.cpp, conservador)
    used = dll_counts()
    while len(Fc) * 3 in used: Fc = np.concatenate([Fc, Fc[:1, [0, 0, 0]]])
    assert len(Fc) * 3 <= 65535, len(Fc) * 3
    out = SP.rebuild(F0, {0: (len(V), Fc, fill_streams(M0, len(V), attrs))})
    return out, dict(nv=len(V), ni=len(Fc) * 3, uv_dist_mm=np.percentile(dist * 1000, [50, 95, 100]).round(1).tolist(), V=V, F=Fc)
if __name__ == '__main__':
    od = sys.argv[1] if len(sys.argv) > 1 else 'out_B'; os.makedirs(od, exist_ok=True)
    for ln in ('short', 'middle', 'long'):
        b, info = build(ln); open(os.path.join(od, 'socks_%s.fmdl' % ln), 'wb').write(b)
        print('  caras al derecho (sentido Konami):', caras.arreglar_archivo(os.path.join(od, 'socks_%s.fmdl' % ln)))
        np.savez(os.path.join(od, 'socks_%s_geo.npz' % ln), V=info.pop('V'), F=info.pop('F')); print(ln, info)
