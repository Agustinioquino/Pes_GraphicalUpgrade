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
from secc import radii
from geom import closest_on_tris, vnormals, tangents, weld_index
from pesos import transfer
from exportar import fill_streams
FPK = '/home/user/w/piernas/fpk/'
TOP = {'short': 0.350, 'middle': 0.538, 'long': 0.627}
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
def heights(T):
    ys = [0.055]
    while ys[-1] < T - 1e-4:
        y = ys[-1]; ys.append(y + (0.005 if y > T - 0.035 or abs(y - 0.543) < 0.06 else 0.008))
    ys[-1] = T; return np.array(ys)
def side_sock(side, ln, sockm):
    D = {op: np.load('pierna_%s_%s.npz' % (op, side)) for op in 'ABC'}
    B = D['B']; ty = B['y']; RC, RF, RSd, th_leg = B['RC'], B['RF'], B['RSd'], B['th']
    seam = seam_angle(sockm, side); th = (TH0 + seam) % (2 * np.pi)
    T = TOP[ln]; ys = heights(T)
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
        rk, _ = radii(sockm['pos'], sockm['faces'], c, np.array([0, 1.0, 0]) if y < 0.20 else n, (thf - 0) % (2 * np.pi), 0.2, f_s=(f, s))
        ok = np.isfinite(rk) & (rk < 0.16)
        rk = np.interp(thf, thf[ok], rk[ok], period=2 * np.pi).reshape(NS, 4).mean(1) if ok.sum() > 10 else np.full(NS, np.nan)
        ENV.append(env); RK.append(rk)
    ENV = np.array(ENV); RK = np.array(RK)
    if np.isnan(RK).any():
        for i in range(len(RK)):
            if np.isnan(RK[i]).any(): RK[i] = RK[i - 1] if i else np.nanmean(RK, 0)
    # tela: se apoya en lo saliente y puentea los huecos (no entra en cada surco del musculo)
    sm = gaussian_filter(ENV, (2.5, 2.0), mode=('nearest', 'wrap'))
    tgt = gaussian_filter(np.maximum(ENV, sm), (1.0, 1.0), mode=('nearest', 'wrap')) + 0.0016
    w = ss(0.14, 0.24, ys)[:, None]
    R = (1 - w) * RK + w * tgt
    R = np.where(ys[:, None] >= ty[0], np.maximum(R, ENV + 0.0012), R)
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
    # puno elastico: banda de 2.8 cm un poco mas gruesa, con la costura de abajo marcada
    R += 0.0008 * ss(T - 0.030, T - 0.026, ys)[:, None] - 0.0005 * np.exp(-((ys - (T - 0.028)) / 0.0018) ** 2)[:, None]
    P = []
    for i, y in enumerate(ys):
        c, f, s = FR[i]; d = np.cos(th)[:, None] * f + np.sin(th)[:, None] * s
        P.append(c + R[i][:, None] * d)
    # borde doblado: arriba del todo la tela vuelve 2.4 mm hacia adentro y baja 1 cm por dentro
    c, f, s = FR[-1]; d = np.cos(th)[:, None] * f + np.sin(th)[:, None] * s
    # (el borde de adentro apoya sobre la piel de la forma mas gruesa: no queda hueco oscuro entre media y pierna)
    rin = np.maximum(leg_r('B', T) + 0.0003, R[-1] - 0.0045)      # apoya sobre la pierna base (B)
    P.append(c + (0.5 * (R[-1] + rin))[:, None] * d + np.array([0, 0.0010, 0])); P.append(c + rin[:, None] * d)
    P.append(c + rin[:, None] * d - np.array([0, 0.010, 0]))
    P = np.array(P); P = np.concatenate([P, P[:, :1]], 1)          # columna repetida (costura de la UV)
    return P, th, seam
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
    t, b, dist = closest_on_tris(Q, km['pos'], km['faces'])
    tri = km['faces'][t]
    uv = (km['uv'][tri] * b[:, :, None]).sum(1)
    # borde doblado (3 filas de arriba de cada pierna): misma u que el puno, v un poco adentro de la tela (no queda UV degenerada)
    o_ = 0
    for nr_, W_ in shapes:
        top = o_ + (nr_ - 4) * W_
        for k_, dv in ((1, 0.003), (2, 0.006), (3, 0.014)):
            uv[o_ + (nr_ - 4 + k_) * W_: o_ + (nr_ - 3 + k_) * W_] = uv[top: top + W_] + np.array([0, dv])
        o_ += nr_ * W_
    u2 = (uv2[tri] * b[:, :, None]).sum(1) if uv2 is not None else None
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
    wl = ss(0.16, 0.24, V[:, 1]) * (miss < 0.05)
    W_ = KW * (1 - wl)[:, None] + LW * wl[:, None]
    order = np.argsort(-W_, 1)[:, :4]; ww = np.take_along_axis(W_, order, 1); ww /= ww.sum(1, keepdims=True)
    qw = np.floor(ww * 255).astype(int); qw[:, 0] += 255 - qw.sum(1); order = np.where(qw > 0, order, 0)
    weld = weld_index(V); N = vnormals(V, Fc, weld); Tg, tw = tangents(V, Fc, uv, N)
    attrs = {0: V, 2: np.concatenate([N, np.zeros((len(V), 1))], 1), 14: np.concatenate([Tg, tw[:, None]], 1), 1: qw.astype(float), 7: order.astype(float), 8: uv}
    if cl is not None: attrs[3] = cl
    if u2 is not None: attrs[9] = u2
    # (la media alta daba 65280 indices = la boca (mouth.fmdl) y el muslo corto nuevo: la DLL reconoce cada malla por esa cantidad)
    # -> 2 triangulos degenerados (65286; el muslo corto queda en 65283)
    if ln == 'long': Fc = np.concatenate([Fc, Fc[:1, [0, 0, 0]], Fc[:1, [0, 0, 0]]])
    out = SP.rebuild(F0, {0: (len(V), Fc, fill_streams(M0, len(V), attrs))})
    return out, dict(nv=len(V), ni=len(Fc) * 3, uv_dist_mm=np.percentile(dist * 1000, [50, 95, 100]).round(1).tolist(), V=V, F=Fc)
if __name__ == '__main__':
    od = sys.argv[1] if len(sys.argv) > 1 else 'out_B'; os.makedirs(od, exist_ok=True)
    for ln in ('short', 'middle', 'long'):
        b, info = build(ln); open(os.path.join(od, 'socks_%s.fmdl' % ln), 'wb').write(b)
        np.savez(os.path.join(od, 'socks_%s_geo.npz' % ln), V=info.pop('V'), F=info.pop('F')); print(ln, info)
