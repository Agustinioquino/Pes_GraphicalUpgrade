#!/usr/bin/env python3
"""(14/12 azl302) Mapas nuevos del torso (atlas 4096 de TorsoBody, el torso usa v 0..0.473) con el detalle fino real de micro_torso.py:
  torsob_nrm: musculos = el relieve de TorsoBody SIN su ruido por pixel (lo que queda bajo un gauss de 6 texeles, ~2 mm) + relieve fino
              real (poros y lineas de la piel del brazo de Konami). Misma convencion que el archivo de TorsoBody (n.x = -dh/dcol,
              n.y = +dh/dfila; el shader le da vuelta el verde con x286 como antes).
  torsob_srm: R = 226 (0.887, el nivel del brazo de Konami) + poros reales del srm de Konami; G = 178 (0.698) + los de Konami.
              En el juego (piel real) el shader multiplica el brillo de la zona por R / 0.887 y suma G - 0.698, como en el brazo.
  torso_N_bsm (6 tonos): tono de TorsoBody sin sus manchas de ruido (lo que queda sobre ~2 cm), pezones como estaban, y encima
              poros / pecas reales de Konami. Aro del hombro: el brazo viene mas claro en sus primeros ~6 cm (lo que tapa la manga) y
              TorsoBody le igualo el torso en el anillo; brazo y torso se llevan juntos a una recta entre el torso adentro y el brazo a
              media altura, por sector (arm_N_bsm nuevos en <salida>/brazo, solo cambia la parte de arriba del brazo).
uso: mapas_torso.py <micro.npz> <carpeta TorsoBody #windx11> <cuerpo_u.fmdl> <salida> [carpeta arm_N_bsm vivos]   (npy 4096 / 2048)"""
import sys, os
import numpy as np
from scipy.ndimage import gaussian_filter as gf, distance_transform_edt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
from texio import load_ftex
from geo_uv import geo

W = 4096
MESO = 6.0        # el relieve de TorsoBody: solo lo que pasa de ~2 mm (su ruido por pixel afuera)
TONE = 64.0       # tono de TorsoBody: solo lo que pasa de ~2 cm (sus manchas afuera)
NIP_UV = [(0.1764, 0.1915), (0.3218, 0.1926)]; NIP_R = 0.0140   # pezones de la textura de TorsoBody (medido 06/12)
SHOULDER = np.array([0.2631, 1.3704, 0.0195]); ARMAX = np.array([0.7611, -0.6432, -0.0839])

def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def nconv(a, m, s):
    """paso bajo normalizado dentro de la mascara (no mezcla con lo de afuera de las islas)"""
    w = gf(m.astype(np.float32), s) + 1e-6
    if a.ndim == 3: return np.dstack([gf(a[..., c] * m, s) / w for c in range(a.shape[-1])])
    return gf(a * m, s) / w
def fill(a, m):
    """afuera de las islas: el valor del texel valido mas cercano (filtrado y mips sin bordes)"""
    _, (iy, ix) = distance_transform_edt(~m, return_indices=True); return a[iy, ix]
def ld(p): return np.asarray(load_ftex(p), np.float64)

def arm_frame(P):
    Q = np.stack([np.abs(P[..., 0]), P[..., 1], P[..., 2]], -1) - SHOULDER; t = (Q * ARMAX).sum(-1); r = Q - t[..., None] * ARMAX
    e1 = np.array([0, -1.0, 0]); e1 = e1 - ARMAX * (e1 @ ARMAX); e1 /= np.linalg.norm(e1); e2 = np.cross(ARMAX, e1)
    return t, np.degrees(np.arctan2((r * e2).sum(-1), (r * e1).sum(-1))), np.linalg.norm(r, axis=-1)

def main(mz, tb, fm, out, armdir=None):
    armdir = armdir or tb   # arm_N_bsm VIVOS (los de manos 08/12 09:2x: instalar/20261208_manos_unas_brillo/nuevo/sourceimages)
    os.makedirs(out, exist_ok=True)
    Z = np.load(mz); m = Z['mask']; R0 = m.shape[0]
    gu, gv, dR, dG, dC = Z['gu'], Z['gv'], Z['R'], Z['G'], Z['C']
    # ---- relieve
    n0 = ld(tb + '/torsob_nrm.ftex')
    n = n0[:R0, :, :2] * 2 - 1; nz = np.sqrt(np.clip(1 - (n ** 2).sum(-1), 0.05, 1))
    su = nconv(-n[..., 0] / nz, m, MESO) + gu; sv = nconv(n[..., 1] / nz, m, MESO) + gv
    L = 1 / np.sqrt(1 + su ** 2 + sv ** 2); nx = -su * L; ny = sv * L
    nrm = n0.copy(); nrm[:R0, :, 0] = fill((nx + 1) / 2, m); nrm[:R0, :, 1] = fill((ny + 1) / 2, m); nrm[..., 2] = 0; nrm[..., 3] = 1
    np.save(out + '/torsob_nrm.npy', np.clip(nrm * 255 + 0.5, 0, 255).astype(np.uint8))
    # ---- srm
    s0 = ld(tb + '/torsob_srm.ftex'); srm = s0.copy()
    srm[:R0, :, 0] = fill((226 + dR) / 255, m); srm[:R0, :, 1] = fill((178 + dG) / 255, m); srm[:R0, :, 2] = 0; srm[..., 3] = 1
    np.save(out + '/torsob_srm.npy', np.clip(srm * 255 + 0.5, 0, 255).astype(np.uint8))
    print('relieve y srm listos', flush=True)
    # ---- color
    G = geo(fm, [1, 2, 3], W, W); P = G['P'][:R0]
    t, th, rr = arm_frame(P)
    yy, xx = np.mgrid[0:R0, 0:W]; keep = np.zeros((R0, W))
    for u, v in NIP_UV:
        d = np.hypot(xx / W - u, yy / W - v); keep = np.maximum(keep, 1 - ss(NIP_R * 0.8, NIP_R * 1.5, d))
    GA = geo(fm, [4], 2048, 2048); ta, tha, ra = arm_frame(GA['P']); ma = GA['mask']
    # (14/12) union del hombro: el brazo (Konami / nuestro arm_N) viene mas claro en los primeros ~6 cm (lo que tapa la manga) y TorsoBody
    # le igualo el torso en el anillo: queda un aro claro en el hombro. Perfil por sector (24) y por distancia al anillo (s = t, cm):
    # objetivo = recta entre el torso adentro (s = -8 cm) y el brazo a media altura (s = +13 cm); se corrige el paso bajo de los dos lados
    # hacia ese objetivo (el detalle queda), continuo en el anillo.
    S0, S1 = -0.080, 0.130; sb = np.arange(S0 - 0.01, S1 + 0.0201, 0.01); nb = len(sb) - 1; scen = 0.5 * (sb[1:] + sb[:-1])
    thb = np.linspace(-180, 180, 25); thc = 0.5 * (thb[1:] + thb[:-1])
    zt = m & (t > S0 - 0.01) & (rr < 0.15); za = ma & (ta >= 0) & (ta < S1 + 0.02)
    def prof(Lp, mk, tt, th_):
        it = np.clip(np.digitize(tt[mk], sb) - 1, 0, nb - 1); ih = np.clip(np.digitize(th_[mk], thb) - 1, 0, 23); k = it * 24 + ih
        cnt = np.bincount(k, None, nb * 24).reshape(nb, 24); out = np.zeros((nb, 24, 3))
        for c in range(3): out[..., c] = np.bincount(k, Lp[..., c][mk], nb * 24).reshape(nb, 24) / np.maximum(cnt, 1)
        return out, cnt
    def smooth_th(a): return (np.roll(a, 1, 1) + 2 * a + np.roll(a, -1, 1)) / 4
    def lookup(tab, tt, th_):
        """interpolacion bilineal (s, angulo periodico)"""
        fs = np.clip((tt - scen[0]) / 0.01, 0, nb - 1.001); i0 = np.floor(fs).astype(int); f = fs - i0
        fh = (th_ - thc[0]) / 15.0 % 24; j0 = np.floor(fh).astype(int); g = fh - j0; j1 = (j0 + 1) % 24
        return ((tab[i0, j0] * (1 - g)[..., None] + tab[i0, j1] * g[..., None]) * (1 - f)[..., None] + (tab[i0 + 1, j0] * (1 - g)[..., None] + tab[i0 + 1, j1] * g[..., None]) * f[..., None])
    os.makedirs(out + '/brazo', exist_ok=True)
    for tone in range(1, 7):
        c0 = ld(tb + '/torso_%d_bsm.ftex' % tone); a = ld(armdir + '/arm_%d_bsm.ftex' % tone)
        Lc = np.log(c0[:R0, :, :3] + 1 / 255.0); Llo = nconv(Lc, m, TONE)
        # junto al anillo el tono de TorsoBody ya esta igualado al brazo texel a texel: ahi se conserva (paso bajo corto) para que la union
        # no abra un escalon; se pasa al tono limpio entre 0.5 y 2.5 cm adentro del torso
        wr = (1 - ss(0.005, 0.025, -t)) * (rr < 0.17)
        Llo = Llo * (1 - wr[..., None]) + nconv(Lc, m, MESO) * wr[..., None]
        La = np.log(a[..., :3] + 1 / 255.0); Lalo = nconv(La, ma, 24.0)
        pt, ct = prof(Llo, zt, t, th); pa, ca = prof(Lalo, za, ta, tha)
        P_ = np.where((ct > 30)[..., None], pt, 0) + np.where((ca > 30)[..., None], pa, 0)
        n_ = (ct > 30).astype(float) + (ca > 30)
        # huecos (sectores sin datos): interpolar por s
        cur = np.zeros((nb, 24, 3))
        for j in range(24):
            ok = n_[:, j] > 0
            for c in range(3): cur[:, j, c] = np.interp(scen, scen[ok], P_[ok, j, c] / n_[ok, j]) if ok.any() else 0
        cur = smooth_th(cur)
        iA = np.argmin(np.abs(scen - (S0 + 0.005))); iB = np.argmin(np.abs(scen - (S1 - 0.005)))
        tgt = cur[iA][None] + (cur[iB] - cur[iA])[None] * ((scen - scen[iA]) / (scen[iB] - scen[iA]))[:, None, None]
        corr = np.where(((scen > scen[iA]) & (scen < scen[iB]))[:, None, None], tgt - cur, 0)
        wt = ss(S0, S0 + 0.02, t) * (1 - ss(0.13, 0.16, rr)) * m; wa = (1 - ss(S1 - 0.02, S1, ta)) * ma
        Lt = Llo + lookup(corr, t, th) * wt[..., None]
        La2 = La + lookup(corr, ta, tha) * wa[..., None]
        Lnew = Lt + keep[..., None] * (Lc - Llo) + (1 - keep[..., None]) * dC * (1 - 0.6 * wr[..., None])
        print('tono', tone, 'aro del hombro: correccion (log) brazo %.3f..%.3f' % (corr[scen > 0].min(), corr[scen > 0].max()), flush=True)
        col = c0.copy(); col[:R0, :, :3] = fill(np.exp(Lnew) - 1 / 255.0, m)
        np.save(out + '/torso_%d_bsm.npy' % tone, np.clip(col * 255 + 0.5, 0, 255).astype(np.uint8))
        ac = a.copy(); ac[..., :3] = np.exp(La2) - 1 / 255.0
        np.save(out + '/brazo/arm_%d_bsm.npy' % tone, np.clip(ac * 255 + 0.5, 0, 255).astype(np.uint8))

if __name__ == '__main__':
    main(*sys.argv[1:6])
