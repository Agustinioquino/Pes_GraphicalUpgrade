# (02/01/2027 vcc50i, Agustin: "los calentadores mangas torso deberian adaptarse mejor a la musculatura y a los cambios de tamaño",
# "lo mismo con las piernas y medias") LA ROPA PEGADA A LA PIERNA LLEVA LOS DATOS DE LA PIEL DE ABAJO.
# MEDIDO antes (tools/fox/ropa/medir_ropa.py, 02/01): bajo la media la piel quedaba congelada en la forma base (fisico 0 mm de hasta 11,
# musculos 0 de hasta 5) porque la media no se movia; y los calentadores seguian al musculo pero no al fisico (hasta 18 mm en el aire).
# Regla general (vale para cualquier prenda nueva): cada vertice de la prenda toma, del punto mas cercano de la piel,
#   - el cambio de fisico (A escaneo real / C tension: desplazamiento, y el giro de la normal y la tangente)      -> t127, 10 filas
#   - el empuje de cada uno de los 16 musculos, la carne blanda y los pesos por grupo                             -> t126, 7 filas
#   - la DIRECCION del empuje = la normal de la piel de abajo (no la de la prenda: en el doblez del borde de la media la normal de
#     la prenda mira para arriba o para adentro y la piel la atravesaba 5 mm)                       -> t127, canal w de las filas 7..9
# Tres reglas de borde, todas en tablas de aca arriba:
#   TOBILLO  hacia el botin todo se apaga (el botin no cambia de tamano): piel y prendas, entre 12.5 y 16.5 cm de altura.
#   LEJOS    la parte de la prenda que no tiene pierna debajo (el pie de la media, la cadera de los calentadores classic) no recibe el
#            fisico de la pierna: entero hasta 1 cm de la piel, nada desde 3 cm (queda quieta, como hoy).
#   RIGIDO   zonas duras de cada prenda (la canillera de las medias normal y larga, la misma superelipse con que se modelo en medias.py):
#            ahi la prenda sigue al fisico (la placa va apoyada en la pierna) pero no al musculo ni a la carne (una placa no se abulta).
# La piel recibe datos nuevos SIN el apagado bajo la media (thigh3): los viejos (thigh2) quedan como estan para x768 = 0.
# Salida (todas R32G32B32A32_FLOAT, mismo formato que pes_var_* / pes_limb_*):
#   pes_var_thigh3.dds                                  piel, igual para los tres largos (la malla es la misma). La capa de barro (54594
#                                                       indices) ya no coincide con la piel y hoy va apagada (x760): sigue con sus datos de antes
#   pes_limb_thigh3_<largo>[_classic].dds               como thigh2 con los pesos sin apagar; cabecera w = -(borde de la media)
#   pes_ropa_limb_<prenda>.dds, pes_ropa_var_<prenda>.dds   socks_short / middle / long / noguard (con los huesos de huesos_prenda.py),
#                                                       tights_* y spats (su pes_limb_* de antes queda para x768 = 0)
# OJO con los pesos por grupo (fila 1 de t126: cuanto es isquios / pantorrilla / cuadriceps / canilla cada vertice; de ahi sale cuanto
# va cada vertice hacia la forma C con la tension): los de la piel instalada salen de las mascaras dibujadas (pesos_musculo con
# ANAT_GRUPOS = 0) y los empujes de los 16 musculos de los mapas de anatomia. La prenda NO los recalcula: los toma de la piel.
# Uso (cwd = carpeta del modelo con pierna_*.npz y anatomia_mapas.npz):
#   python3 datos_ropa.py <modelos vivos> <medias con huesos> <textures del mod> <salida>
import sys, os, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(AQUI, '..', 'piernas'), os.path.join(AQUI, '..')]
from fmdl import Fmdl, meshes
import exportar, datos_piernas as DP, pesos_musculo as PM
from datos_musculos16 import rd, wr, filas
from geom import closest_on_tris
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
TOBILLO = (0.125, 0.165)      # altura de reposo (m): 0 adentro del botin (el cuello llega a 0.11), entero desde 0.165
LEJOS = (0.010, 0.030)        # separacion prenda - piel (m): fisico entero hasta 1 cm, nada desde 3
# zonas rigidas por prenda: (altura del centro, media altura, medio ancho en radianes) de una superelipse de exponente 4 mirando al frente
# real de la canilla (8 grados hacia adentro): pliegues_medias.py GUARD_Y / GUARD_A
RIGIDO = {'socks_middle': [(0.305, 0.100, 0.92)], 'socks_long': [(0.305, 0.100, 0.92)]}
MEDIAS = {'socks_short': ('short', 46080), 'socks_middle': ('middle', 59136), 'socks_long': ('long', 62208), 'socks_noguard': ('middle', 7452)}
CALENT = {'tights_short': 5568, 'tights_middle': 8424, 'tights_long': 12708, 'tights_short_classic': 4092, 'tights_middle_classic': 6372,
          'tights_long_classic': 9612, 'spats': 5916, 'spats_classic': 4608}
norm = lambda X: X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-12)
def pesos_piel(y, ph):
    """pesos por grupo como los de la piel instalada (mascaras dibujadas, sin los mapas de anatomia)"""
    g = PM._AM; PM._AM = False
    try: return PM.pesos(y, ph)
    finally: PM._AM = g

def piel(dm, dt):
    """piel entera (los tres largos traen los mismos vertices): formas B / A / C con el tobillo apagado y sus marcos"""
    VB, VA, VC, UV, F = DP.shapes('short', False)
    MS = {l: meshes(Fmdl(os.path.join(dm, 'thigh_%s.fmdl' % l))) for l in ('short', 'middle', 'long')}
    for l, M in MS.items(): assert np.abs(M[0]['pos'].astype(np.float64) - VB).max() < 1e-5, l
    M = MS['short']; NB = M[0]['nrm'][:, :3].astype(np.float64); TB = M[0]['tan'][:, :3].astype(np.float64)
    NA, TA = DP.frame_of(VA, F, UV); NC, TC = DP.frame_of(VC, F, UV)
    NA, NC = DP.orientar(NA, NB), DP.orientar(NC, NB)   # (02/01) la pierna izquierda salia con el normal al reves: ver datos_piernas.orientar
    fa = ss(*TOBILLO, VB[:, 1])[:, None]
    mez = lambda X, B_: norm(B_ + (X - B_) * fa)
    RC, ys = PM.cargar_anillos('.'); yv, ph = PM.y_phi(VB, RC, ys); PW = pesos_piel(yv, ph)
    _, Lm = rd(os.path.join(dt, 'pes_limb_thigh2_short.dds')); nv = len(VB)      # empujes y carne blanda de la piel instalada (iguales en los tres largos)
    E = np.stack([Lm[2 + k // 4, :nv, k % 4] for k in range(16)], 1).astype(np.float64); J = Lm[6, :nv, :3].astype(np.float64)
    S = dict(VB=VB, F=F, NB=NB, TB=TB, PW=PW, E=E, J=J, dA=(VA - VB) * fa, dC=(VC - VB) * fa, NA=mez(NA, NB), TA=mez(TA, TB), NC=mez(NC, NB), TC=mez(TC, TB), M=M)
    # control: fuera de la media y del tobillo los datos nuevos son los de hoy (mismo calculo que datos_piernas.py)
    _, L = rd(os.path.join(dt, 'pes_var_thigh2_short.dds')); lib = (VB[:, 1] > exportar.SOCK_TOP['short']) & (fa[:, 0] >= 1)
    # (los normales se comparan con el signo de lo instalado: sirve tanto con los archivos de antes del arreglo de la pierna izquierda,
    #  tools/fox/piernas/normal_izquierda.py, como con los arreglados)
    sg = np.sign((L[2, :, :3] * L[8, :, :3]).sum(1))[:, None]
    e = max(np.abs(L[1, lib, :3] - S['dA'][lib]).max(), np.abs(L[4, lib, :3] - S['dC'][lib]).max(), np.abs(L[2, lib, :3] * sg[lib] - S['NA'][lib]).max(),
            np.abs(L[5, lib, :3] * sg[lib] - S['NC'][lib]).max())
    assert e < 2e-5, ('los datos de la piel no salen iguales a los instalados', e)
    return S

def rigido(nom, VG, RC, ys):
    """1 = la prenda sigue al musculo, 0 = zona dura (borde suave de 0.9 a 1.1 del radio de la placa)"""
    k = np.ones(len(VG)); y = VG[:, 1]; izq = VG[:, 0] > 0
    cx = np.where(izq, np.interp(y, ys, RC['l'][:, 0]), np.interp(y, ys, RC['r'][:, 0])); cz = np.where(izq, np.interp(y, ys, RC['l'][:, 2]), np.interp(y, ys, RC['r'][:, 2]))
    d = np.stack([VG[:, 0] - cx, VG[:, 2] - cz], 1); d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-12
    fr = np.stack([np.where(izq, -1.0, 1.0) * np.sin(0.14), np.full(len(VG), np.cos(0.14))], 1)
    a = np.arccos(np.clip((d * fr).sum(1), -1, 1))
    for y0, hy, ha in RIGIDO.get(nom, []):
        rho = (np.abs(a / ha) ** 4 + np.abs((y - y0) / hy) ** 4) ** 0.25; k = np.minimum(k, ss(0.9, 1.1, rho))
    return k

def var_filas(P32, dA, NA, TA, dC, NC, TC, N0, T0, D=None):
    O = np.zeros((10, len(P32), 4), np.float32); O[0, :, :3] = P32
    if D is not None: O[7, :, 3], O[8, :, 3], O[9, :, 3] = D[:, 0], D[:, 1], D[:, 2]      # direccion del empuje (pes_limbs.hlsli PesLegPushDir)
    O[1, :, :3] = dA; O[2, :, :3] = NA; O[3, :, :3] = TA; O[4, :, :3] = dC; O[5, :, :3] = NC; O[6, :, :3] = TC
    O[8, :, :3] = N0; O[9, :, :3] = T0
    return O

def llevar(S, VG, NG, TG):
    """datos de fisico de la prenda desde el punto mas cercano de la piel; devuelve tambien la separacion (m)"""
    t, b, d = closest_on_tris(VG, S['VB'], S['F']); tri = S['F'][t]
    it = lambda X: (X[tri] * b[:, :, None]).sum(1)
    fd = (1.0 - ss(*LEJOS, d))[:, None]
    dA, dC = it(S['dA']) * fd, it(S['dC']) * fd
    NA = norm(NG + fd * it(S['NA'] - S['NB'])); NC = norm(NG + fd * it(S['NC'] - S['NB']))
    def tg(Tv, N):
        X = TG + fd * it(Tv - S['TB']); X -= N * (X * N).sum(1, keepdims=True); return norm(X)
    return dict(dA=dA, NA=NA, TA=tg(S['TA'], NA), dC=dC, NC=NC, TC=tg(S['TC'], NC), sep=d, PW=it(S['PW']), E=it(S['E']) * fd, J=it(S['J']) * fd, D=norm(it(S['NB'])))

def main(dm, dmed, dt, do):
    os.makedirs(do, exist_ok=True); rep = []; RC, ys = PM.cargar_anillos('.')
    S = piel(dm, dt); VB = S['VB']; M = S['M']; hv, _ = rd(os.path.join(dt, 'pes_var_thigh2_short.dds'))
    # ---- piel: fisico sin el apagado bajo la media (una sola para los tres largos)
    wr(os.path.join(do, 'pes_var_thigh3.dds'), hv, var_filas(M[0]['pos'], S['dA'], S['NA'], S['TA'], S['dC'], S['NC'], S['TC'], S['NB'], S['TB']))
    rep.append('piel  pes_var_thigh3: %d v, fisico A hasta %.1f mm, C hasta %.1f mm' % (len(VB), 1000 * np.linalg.norm(S['dA'], axis=1).max(), 1000 * np.linalg.norm(S['dC'], axis=1).max()))
    PW = S['PW']
    for l in ('short', 'middle', 'long'):
        for c in ('', '_classic'):
            hl, L = rd(os.path.join(dt, 'pes_limb_thigh2_%s%s.dds' % (l, c))); assert L.shape[0] == 7 and abs(L[0, 0, 3] - exportar.SOCK_TOP[l]) < 1e-6
            if not c:
                nv = int(round(L[0, 0, 2])); assert nv == len(VB)
                lib = VB[:, 1] > exportar.SOCK_TOP[l]; e = np.abs(L[1, :nv][lib] - PW[lib]).max(); assert e < 1e-5, ('los pesos no salen iguales a los instalados', e)
                L[1, :nv] = PW
            L[0, 0, 3] = -exportar.SOCK_TOP[l]
            wr(os.path.join(do, 'pes_limb_thigh3_%s%s.dds' % (l, c)), hl, L)
    rep.append('piel  pes_limb_thigh3_*: 6 archivos, pesos sin apagar bajo la media, cabecera w = -(borde de la media)')
    hl, Lp = rd(os.path.join(dt, 'pes_limb_thigh2_short.dds'))
    # ---- prendas
    for nom in list(MEDIAS) + list(CALENT):
        media = nom in MEDIAS
        F = Fmdl(os.path.join(dmed if media else dm, nom + '.fmdl')); MM = meshes(F); assert len(MM) == 1, nom; G = MM[0]
        nidx = MEDIAS[nom][1] if media else CALENT[nom]; assert len(G['faces']) * 3 == nidx, (nom, len(G['faces']) * 3)
        VG = G['pos'].astype(np.float64); NG = G['nrm'][:, :3].astype(np.float64); TG = G['tan'][:, :3].astype(np.float64)
        T = llevar(S, VG, NG, TG); sep = T['sep']; sig = rigido(nom, VG, RC, ys)
        wr(os.path.join(do, 'pes_ropa_var_%s.dds' % nom), hv, var_filas(G['pos'], T['dA'], T['NA'], T['TA'], T['dC'], T['NC'], T['TC'], NG, TG, T['D']))
        txt = '%-22s %5d v %5d indices  fisico A hasta %.1f mm, C hasta %.1f mm; separacion de la piel p50 %.1f mm' % (
            nom, len(VG), nidx, 1000 * np.linalg.norm(T['dA'], axis=1).max(), 1000 * np.linalg.norm(T['dC'], axis=1).max(), 1000 * np.median(sep))
        P32 = G['pos'].astype(np.float32)
        if media:
            pal = [F.bones[j]['name'] for j in F.groups[G['group']]]; assert pal[0] == 'dsk_hip', pal
            O = np.zeros((7, len(VG), 4), np.float32); O[0, :9] = Lp[0, :9]
            O[0, 0, 2] = len(VG); O[0, 0, 3] = 0.0
            O[0, 1, 0], O[0, 1, 1] = pal.index('sk_thigh_l'), pal.index('sk_leg_l'); O[0, 2, 0], O[0, 2, 1] = pal.index('sk_thigh_r'), pal.index('sk_leg_r')
            O[0, 9, :3] = P32.min(0); O[0, 9, 3] = 2.0; O[0, 10, :3] = P32.max(0)      # w = 2: media (1 = calentador)
            O[6, :, 3] = (P32[:, 0] + np.float32(3.0) * P32[:, 1] + np.float32(7.0) * P32[:, 2]).astype(np.float32)
            hc = hl
        else:                                              # calentador: su cabecera de antes (huesos, caja, comprobacion del reposo)
            hc, O = rd(os.path.join(dt, 'pes_limb_%s.dds' % nom)); assert O.shape == (7, len(VG), 4) and O[0, 9, 3] == 1.0, (nom, O.shape)
        O[1] = T['PW']
        for k in range(16): O[2 + k // 4, :, k % 4] = T['E'][:, k] * sig
        O[6, :, :3] = T['J'] * sig[:, None]
        wr(os.path.join(do, 'pes_ropa_limb_%s.dds' % nom), hc, O)
        txt += '; empuje de un musculo hasta %.1f mm; zona dura %d %% de los vertices' % (1000 * np.abs(O[2:6]).max(), 100 * (sig < 0.5).mean())
        if media: txt += '; huesos de la rodilla en la paleta %s' % [int(O[0, 1, 0]), int(O[0, 1, 1]), int(O[0, 2, 0]), int(O[0, 2, 1])]
        rep.append(txt)
    print('\n'.join(rep)); return rep
if __name__ == '__main__':
    main(*sys.argv[1:5])
