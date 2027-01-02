# (24/12 vcc50i, Agustin: "hay que acomodar ... los calentadores con las piernas nuevas") Datos por vertice de los CALENTADORES
# (tights_short / middle / long, sus _classic, spats y spats_classic de common_package, ya ajustados a la pierna nueva por
# ajustar_ropa.py) para que el shader del juego los mueva igual que a la piel de abajo (pes_limbs.hlsli PesLegBulge / PesLegInertia,
# VS 1c9bde0e de medias / calentadores y VS de sombras c6ef). Mismo formato que pes_limb_thigh2_*.dds de 7 filas (datos_musculos16.py):
#   0 cabecera de la pierna de ese esqueleto (tipo 4 = con sk_leg, 5 = classic / spats, sin sk_leg), SIN borde de media (w = 0),
#     texel 9 = caja minima de la prenda y w = 1 ("comprobar el reposo"), texel 10 = caja maxima
#   1 pesos por grupo (isquios, pantorrilla, cuadriceps, canilla / aductores) de pesos_musculo.py, sin apagar bajo la media
#   2..5 empuje de cada uno de los 16 musculos a tension 1, sobre la normal de la prenda (con signo: siempre hacia afuera)
#   6 carne blanda (xyz) y en w la suma x + 3 y + 7 z de la posicion de reposo (el shader la compara: otra malla con la misma cantidad
#     de indices no se mueve)
# Uso (cwd = carpeta del modelo con pierna_B_*.npz y anatomia_mapas.npz):
#   python3 datos_calentadores.py <carpeta con tights_*.fmdl y spats*.fmdl> <carpeta con pes_limb_thigh2_*.dds de 7 filas> <salida>
import sys, os, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI)); sys.path.insert(0, AQUI)
from fmdl import Fmdl, meshes
import pesos_musculo as PM
from datos_musculos16 import rd, wr, filas
# prenda -> (pierna de la que sale la cabecera, cantidad de indices que espera la DLL: manos.cpp kLimbs)
PRENDAS = {'tights_short': ('short', 5568), 'tights_middle': ('middle', 8424), 'tights_long': ('long', 12708),
           'tights_short_classic': ('short_classic', 4092), 'tights_middle_classic': ('middle_classic', 6372), 'tights_long_classic': ('long_classic', 9612),
           'spats': ('short_classic', 5916), 'spats_classic': ('short_classic', 4608)}
def huesos(path):
    f = Fmdl(path); m = meshes(f)[0]; return [f.bones[j]['name'] for j in f.groups[m['group']]]
def main(dm, dt, do):
    os.makedirs(do, exist_ok=True); RC, ys = PM.cargar_anillos('.'); rep = []
    for nom, (pierna, nidx) in PRENDAS.items():
        hdr, L = rd(os.path.join(dt, 'pes_limb_thigh2_%s.dds' % pierna)); assert L.shape[0] == 7, (pierna, L.shape)
        F = Fmdl(os.path.join(dm, nom + '.fmdl')); MM = meshes(F); assert len(MM) == 1, (nom, len(MM)); M = MM[0]
        VB = M['pos'].astype(np.float32); N0 = M['nrm'][:, :3].astype(np.float64); assert len(M['faces']) * 3 == nidx, (nom, len(M['faces']) * 3, nidx)
        # los huesos de la cabecera (muslo y pierna / rodilla de cada lado) tienen que estar en el mismo lugar de la paleta de la prenda
        hb = [F.bones[j]['name'] for j in F.groups[M['group']]]
        typ = int(round(L[0, 0, 0])); S = [int(round(L[0, 1, 0])), int(round(L[0, 1, 1])), int(round(L[0, 2, 0])), int(round(L[0, 2, 1]))]
        esp = ['sk_thigh_l', 'sk_leg_l', 'sk_thigh_r', 'sk_leg_r'] if typ == 4 else ['sk_thigh_l', 'dsk_knee_l', 'sk_thigh_r', 'dsk_knee_r']
        assert [hb[i] for i in S] == esp, (nom, typ, S, [hb[i] for i in S])
        E, J, sg = filas(VB.astype(np.float64), N0, RC, ys)
        yv, ph = PM.y_phi(VB.astype(np.float64), RC, ys)
        O = np.zeros((7, len(VB), 4), np.float32); O[0, :9] = L[0, :9]
        O[0, 0, 2] = len(VB); O[0, 0, 3] = 0.0
        O[0, 9, :3] = VB.min(0); O[0, 9, 3] = 1.0; O[0, 10, :3] = VB.max(0)
        O[1] = PM.pesos(yv, ph)
        for k in range(16): O[2 + k // 4, :, k % 4] = E[:, k]
        O[6, :, :3] = J
        O[6, :, 3] = (VB[:, 0] + np.float32(3.0) * VB[:, 1] + np.float32(7.0) * VB[:, 2]).astype(np.float32)
        wr(os.path.join(do, 'pes_limb_%s.dds' % nom), hdr, O)
        rep.append('%-22s %5d v %5d indices  cabecera de %-14s tipo %d huesos %s  empuje max (mm) %.1f  normal hacia adentro %d v  %.0f KB' % (
            nom, len(VB), nidx, pierna, typ, S, 1000 * np.abs(E).sum(1).max(), int((sg < 0).sum()), O.nbytes / 1024))
    print('\n'.join(rep)); return rep
if __name__ == '__main__':
    main(*sys.argv[1:4])
