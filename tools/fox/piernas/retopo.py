# PIERNA NUEVA desde el escaneo real (Artec "Body scan", CC BY 4.0): anillos perpendiculares al eje, radios del escaneo
import sys, os, numpy as np
from secc import radii, centroid, frame
from ejes import live, fit_curve, SK
NS = 64                                   # segmentos por anillo
OV = 4                                    # sobremuestreo angular
TH = (np.arange(NS * OV) + 0.5 - OV / 2) * 2 * np.pi / (NS * OV)
TH0 = np.arange(NS) * 2 * np.pi / NS
# anclas de altura juego -> escaneo (tobillo, rodilla, entrepierna)
ANC_G = np.array([0.107, 0.543, 0.860, 1.000]); ANC_S = np.array([0.085, float(__import__('os').environ.get('KNEE_S', '0.505')), 0.800, 0.940])
def ring_heights(y0=0.120, y1=0.95):
    # (19/12, Agustin: "el modelo de toda la pierna hasta el junte con el botin") la pierna ENTERA (0.12 .. 0.95) tiene que entrar en
    # una malla: tope 65535 indices = 86 anillos de 64 (65280 + relleno). Canilla bajo la media cada 2 cm, rodilla 6 mm, muslo 8-10.5 mm,
    # bajo el short 16.5 mm.
    ys = [y0]
    while ys[-1] < y1 - 1e-9:
        y = ys[-1]; dk = abs(y - 0.543)
        ys.append(y + (0.020 if y < 0.299 else TOP_K if y >= 0.80 else 0.006 if dk < 0.07 else 0.0065 if dk < 0.11 else 0.008 if y < 0.65 else 0.0105))
    ys[-1] = y1; return np.array(ys)
TOP_K = 0.0165
assert len(ring_heights()) == 86, len(ring_heights())
def smooth_poly(P, deg):
    return fit_curve(P, deg)
def build(side, kgirth=1.0, verbose=False):
    m = live('thigh_short'); V, F = m['pos'], m['faces']
    d = np.load('/home/user/w/piernas/scan/body_g.npz'); SV, SF = d['V'], d['F']
    gc, gt = smooth_poly(np.load('eje_juego_%s.npy' % side), 3)
    sc, st = smooth_poly(np.load('eje_scan_%s.npy' % side), 2)
    ys = ring_heights()
    rings = []; info = []
    PANTS = [live(n) for n in ('pants_in_sub', 'pants_out_sub', 'pants_out_sub_tight')]
    for y in ys:
        ysn = np.interp(y, ANC_G, ANC_S)
        # corte del escaneo perpendicular a su eje, recentrado
        YF = 0.775                                   # arriba de la entrepierna del escaneo: eje recto y centro fijo (el corte ya toma la pelvis)
        if ysn <= YF:
            c = sc(ysn); n = st(ysn)
            for _ in range(2):
                r, (f, s) = radii(SV, SF, c, n, TH, 0.14)
                g = centroid(np.where(np.isfinite(r), r, np.nanmedian(r[np.isfinite(r)])), TH); c = c + g[0] * f + g[1] * s
            off = c - sc(ysn)
        else:
            n = st(YF); c = sc(YF) + off + n * (ysn - YF) / n[1]
        r, (f, s) = radii(SV, SF, c, n, TH, 0.16)
        bad = ~np.isfinite(r) | (r > 0.15)
        if ysn > YF - 0.03:
            # lado de adentro: el rayo no puede pasar la linea media del cuerpo (ahi empieza la otra pierna / la pelvis)
            hx = c[0] + r * (np.cos(TH) * f[0] + np.sin(TH) * s[0])
            bad |= (np.sign(hx) != np.sign(c[0])) | (np.abs(hx) < 0.012)
            if ysn > YF and 'r_in' in dir():
                med = (np.cos(TH) * f[0] + np.sin(TH) * s[0]) * np.sign(c[0]) < -0.5   # mirando hacia adentro
                r = np.where(med, np.minimum(np.where(np.isfinite(r), r, 1.0), r_in * 1.0), r)   # adentro: aductor como en la entrepierna
                bad &= ~med
        if ysn <= YF: r_in = np.where(np.isfinite(r), r, np.nan); r_in = np.where(np.isnan(r_in), np.nanmedian(r_in), r_in)
        if bad.any(): r[bad] = np.interp(TH[bad], TH[~bad], r[~bad], period=2 * np.pi)
        rs = r.reshape(NS, OV).mean(1)
        # corte del juego (pierna viva) en el mismo anillo
        cg = gc(min(y, 0.80)); cg[1] = y; ng = gt(min(y, 0.80))
        rl, (fg, sg) = radii(V, F, cg, ng, TH, 0.16)
        ok = np.isfinite(rl) & (rl < 0.14)
        rl = np.interp(TH, TH[ok], rl[ok], period=2 * np.pi) if ok.sum() > 8 else None
        rl = rl.reshape(NS, OV).mean(1) if rl is not None else None
        rp = np.full(NS, np.inf)
        if y > 0.69:
            for pm in PANTS:
                q, _ = radii(pm['pos'], pm['faces'], cg, ng, TH, 0.25, f_s=(fg, sg)); rp = np.minimum(rp, q.reshape(NS, OV).min(1))
        rings.append(dict(y=y, c=cg, n=ng, f=fg, s=sg, rs=rs, rl=rl, rp=rp, cs=c, fs=f, ss=s, ns=n, rs0=rs.copy()))
        if verbose: print('%.3f scan %.4f juego %s' % (y, rs.mean(), '%.4f' % rl.mean() if rl is not None else '--'))
    # giro del escaneo alrededor del eje (pie hacia afuera en el escaneo): el que mejor iguala la pierna del juego (0.40..0.68)
    sel = [R for R in rings if R['rl'] is not None and 0.40 < R['y'] < 0.68]
    best = None
    for ph in range(-60, 61, 2):
        e = 0.0
        for R in sel:
            a = np.interp(TH0 + np.deg2rad(ph), TH0, R['rs'], period=2 * np.pi); a = a - a.mean(); b = R['rl'] - R['rl'].mean()
            e += ((a - b) ** 2).sum()
        if best is None or e < best[0]: best = (e, ph)
    phi = float(os.environ.get('PHI_' + side, best[1]))
    if verbose or True: print(side, 'giro del escaneo', best[1], 'usado', phi)
    for R in rings: R['rs'] = np.interp(TH0 + np.deg2rad(phi), TH0, R['rs'], period=2 * np.pi); R['phi'] = phi
    return rings
if __name__ == '__main__':
    R = build(sys.argv[1] if len(sys.argv) > 1 else 'l', verbose=True)
