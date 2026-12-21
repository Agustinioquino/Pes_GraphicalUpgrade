# (21/12 q6o44g, Agustin: "basate en la tecnologia strand hair de fc27", "luz pasando entre mechones") DISPERSION DOBLE (Zinke, Yuksel,
# Weber, Keyser 2008), la que usan Frostbite (FC) y Unreal: el castano del peinado es la luz que rebota entre fibras (parte LOCAL) y la
# sombra del sol dentro del peinado se tine y se abre en cada pelo cruzado (parte GLOBAL). Sus numeros salen de la MISMA fibra que usa
# la luz (R / TT / TRT de hair_light2 = PesHairPhys): por cada absorcion sigma_a (por radio, un canal) se integra la fibra en la esfera y
# se sacan a_f / a_b (cuanto sale hacia adelante / atras), alfa (corrimiento) y beta (ancho) de cada lado. Salida: tabla .npz para
# prev4 (hair_light3) y ajustes cortos para el shader del juego.
# uso: [SHF=0.05] doble_disp.py salida.npz   (SHF = corrimiento de las escamas en rad: alfa R = -2 SHF, TT = SHF, TRT = 4 SHF)
import os, sys, numpy as np
SHF = float(os.environ.get('SHF', '0.0349'))
G = lambda B, th: np.exp(-0.5 * th * th / (B * B)) / (2.5066283 * B)
def Fr(c): m_ = 1 - np.clip(c, 0, 1); return 0.04652 + (1 - 0.04652) * m_ ** 5
def fibre(sa, sL, sV, cPhi, rough=0.30, shf=0.0349):
    """la fibra de hair_light2 / PesHairPhys sin pelos cruzados (n = 0): R, TT, TRT por separado (escalar sigma_a)"""
    VoLp = cPhi * np.sqrt(np.clip(1 - sL * sL, 0, 1) * np.clip(1 - sV * sV, 0, 1)) + sL * sV
    cD = np.maximum(np.cos(0.5 * np.abs(np.arcsin(sV) - np.arcsin(sL))), 0.05); cTt = np.sqrt(np.clip(1 - (sV / 1.55) ** 2, 0.05, 1))
    cHalf = np.sqrt(np.clip(0.5 + 0.5 * cPhi, 0, 1)); r = rough
    aR, aT, aTR = -2 * shf, shf, 4 * shf; BR, BT, BTR = r * r, 0.5 * r * r, 2 * r * r
    npp = 1.19 / cD + 0.36 * cD; ia = 1 / npp; hh = np.clip(cHalf * (1 + ia * (0.6 - 0.8 * cPhi)), 0, 1)
    cGt = np.sqrt(np.clip(1 - (hh * ia) ** 2, 0, 1)); cGt2 = np.sqrt(1 - (0.5 * ia) ** 2)
    absT = np.exp(-sa * (2 * cGt / cTt)); absTR = np.exp(-sa * (4 * cGt2 / cTt))
    fT = Fr(cD * np.sqrt(np.clip(1 - hh * hh, 0, 1))); fTR = Fr(cD * 0.5); fR = Fr(np.sqrt(np.clip(0.5 + 0.5 * VoLp, 0, 1)))
    NR = 0.25 * cHalf; NT = np.exp(-3.65 * cPhi - 3.98); NTR = np.exp(17 * cPhi - 16.78)
    bR = BR * 1.41421356 * np.maximum(cHalf, 0.05); th = sL + sV
    R = G(bR, th - aR) * NR * fR
    TT = G(BT, th - aT) * NT * (1 - fT) ** 2 * absT
    TRT = G(BTR, th - aTR) * NTR * (1 - fTR) ** 2 * fTR * absTR
    return R, TT, TRT
if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/ds/doble.npz'
    nv, nphi = 400, 360
    sV = (np.arange(nv) + 0.5) / nv * 2 - 1; phi = (np.arange(nphi) + 0.5) / nphi * 2 * np.pi - np.pi
    dS = 2.0 / nv; dP = 2 * np.pi / nphi
    SV, PH = np.meshgrid(sV, phi, indexing='ij'); CP = np.cos(PH); fwd = np.abs(PH) > np.pi / 2
    thI = np.radians(np.linspace(-70, 70, 15)); wI = np.cos(thI); wI /= wI.sum()     # promedio sobre la luz (pesado por coseno)
    SA = np.concatenate([np.linspace(0, 1, 21), np.linspace(1.1, 6, 50)])
    tab = {k: np.zeros(len(SA)) for k in ('af', 'ab', 'alf', 'alb', 'btf', 'btb')}
    for j, sa in enumerate(SA):
        acc = np.zeros(6)
        for ti, wi in zip(thI, wI):
            sL = np.sin(ti); R, TT, TRT = fibre(sa, sL, SV, CP, shf=SHF); f = R + TT + TRT
            th = SV + sL                                            # = theta_i + theta_o en senos (el corrimiento de los lobulos)
            for side, msk in ((0, fwd), (1, ~fwd)):
                w = f * msk * dS * dP; a = w.sum(); m = (w * th).sum() / max(a, 1e-12); sd = np.sqrt(max((w * (th - m) ** 2).sum() / max(a, 1e-12), 0))
                acc[side] += wi * a; acc[2 + side] += wi * m * a; acc[4 + side] += wi * sd * a
        tab['af'][j], tab['ab'][j] = acc[0], acc[1]
        tab['alf'][j], tab['alb'][j] = acc[2] / max(acc[0], 1e-12), acc[3] / max(acc[1], 1e-12)
        tab['btf'][j], tab['btb'][j] = acc[4] / max(acc[0], 1e-12), acc[5] / max(acc[1], 1e-12)
    np.savez(out, SA=SA, SHF=SHF, **tab)
    for j in range(0, len(SA), 5): print('sa %.2f  a_f %.3f a_b %.3f | alfa f %+.3f b %+.3f | beta f %.3f b %.3f' % (SA[j], tab['af'][j], tab['ab'][j], tab['alf'][j], tab['alb'][j], tab['btf'][j], tab['btb'][j]))
    print(out)
