# (02/01/2027 vcc50i) ARREGLO DE UN ERROR PROPIO en los datos instalados de la pierna (pes_var_thigh2_*.dds, t127).
# Que estaba mal: en la pierna IZQUIERDA los normales de las formas A (robusto) y C (atletico / tension), filas 2 y 5, estan dados vuelta
#   (ver datos_piernas.orientar). En el juego (leido en pes_variants.hlsli PesVariantMorph y en 1c02 / c6ef): con el fisico o la tension
#   pasando la mitad, la luz de la pierna izquierda se da vuelta y el empuje de los musculos va hacia adentro; cerca de la mitad el normal
#   queda sin direccion clara y salta.
# Que hace: rehace SOLO las filas 2 y 5 de los 6 archivos de piel (y las copia a los 3 de barro), con el mismo calculo de datos_piernas.py.
#   Antes de escribir comprueba que ese calculo reproduce lo instalado (filas 1 a 6 de todos los vertices con el normal sin orientar), y
#   que despues del arreglo la pierna derecha y todas las demas filas quedan byte a byte como estaban.
# Uso (cwd = carpeta con los datos del modelo de piernas, /home/user/w/piernas/modelo):
#   python3 -I normal_izquierda.py <textures instaladas> <salida>
import sys, os, zlib, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [AQUI, os.path.dirname(AQUI)]
import datos_piernas as DP, exportar
from scipy.spatial import cKDTree
norm = lambda X: X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-12)

def filas(length, classic, NB, TB, orientado):
    VB, VA, VC, UV, F = DP.shapes(length, classic)
    NA, TA = DP.frame_of(VA, F, UV); NC, TC = DP.frame_of(VC, F, UV)
    if orientado: NA, NC = DP.orientar(NA, NB), DP.orientar(NC, NB)
    if not classic:   # igual que datos_piernas.main: bajo la media la pierna queda en la forma base
        tv = np.clip((VB[:, 1] - (exportar.SOCK_TOP[length] - 0.035)) / 0.030, 0, 1); tv = (tv * tv * (3 - 2 * tv))[:, None]
        VA = VB + (VA - VB) * tv; VC = VB + (VC - VB) * tv
        mez = lambda X, B_: norm(B_ + (X - B_) * tv)
        NA, TA, NC, TC = mez(NA, NB), mez(TA, TB), mez(NC, NB), mez(TC, TB)
    return VB, [VA - VB, NA, TA, VC - VB, NC, TC]

def main(dt, do):
    os.makedirs(do, exist_ok=True); rep = []
    for length in ('short', 'middle', 'long'):
        for classic in (False, True):
            suf = length + ('_classic' if classic else ''); f = 'pes_var_thigh2_%s.dds' % suf
            hv, D = DP.rd(os.path.join(dt, f)); assert D.shape[0] == 10, (f, D.shape)
            NB = D[8, :, :3].astype(np.float64); TB = D[9, :, :3].astype(np.float64)
            if min((D[r, :, :3] * D[8, :, :3]).sum(1).min() for r in (2, 5)) > 0.5:
                rep.append('%-36s ya esta arreglado (ningun normal dado vuelta): no se toca' % f); continue
            VB, viejo = filas(length, classic, NB, TB, False)
            assert len(VB) == D.shape[1] and np.abs(D[0, :, :3] - VB).max() < 1e-5, (f, 'no es la malla de esta herramienta')
            e = max(np.abs(D[1 + k, :, :3] - viejo[k]).max() for k in range(6))
            assert e < 2e-5, (f, 'el calculo no reproduce lo instalado', e)
            _, nuevo = filas(length, classic, NB, TB, True)
            O = D.copy(); O[2, :, :3] = nuevo[1]; O[5, :, :3] = nuevo[4]
            der = VB[:, 0] < 0; cam = np.abs(O - D).max(2).max(0) > 2e-5
            assert not cam[der].any(), (f, 'cambio la pierna derecha')
            O[:, ~cam] = D[:, ~cam]                                        # lo que no cambia queda byte a byte
            for r in (2, 5):
                c = (O[r, :, :3] * O[8, :, :3]).sum(1); assert c.min() > 0.5, (f, r, float(c.min()))
            assert all(np.array_equal(O[r], D[r]) for r in (0, 1, 3, 4, 6, 7, 8, 9)), f
            DP.wr(os.path.join(do, f), hv, O)
            rep.append('%-36s %08X -> %08X  vertices de la izquierda corregidos: %d de %d' % (f, zlib.crc32(open(os.path.join(dt, f), 'rb').read()),
                       zlib.crc32(open(os.path.join(do, f), 'rb').read()), int(cam.sum()), int((~der).sum())))
            fd = 'pes_var_thigh2_%s_dirt.dds' % suf
            if not classic and os.path.exists(os.path.join(dt, fd)):
                # barro: copia de los vertices de la piel, metida hacia adentro por dirt_adentro.py (reposo distinto, filas 1 / 4 / 7 en cero).
                # Cada vertice se empareja con el de piel cercano que tiene EXACTAMENTE sus mismas filas 2, 3, 5, 6, 8 y 9.
                hd, B = DP.rd(os.path.join(dt, fd)); _, cand = cKDTree(D[0, :, :3]).query(B[0, :, :3], k=24)
                R6 = [2, 3, 5, 6, 8, 9]; dif = np.abs(D[R6][:, cand, :3] - B[R6][:, :, None, :3]).max(3).max(0)      # (barro, candidato)
                ii = cand[np.arange(len(cand)), dif.argmin(1)]
                assert dif.min(1).max() == 0, (fd, 'un vertice del barro no tiene su par en la piel', float(dif.min(1).max()))
                Ob = B.copy(); Ob[2] = O[2, ii]; Ob[5] = O[5, ii]; DP.wr(os.path.join(do, fd), hd, Ob)
                assert all(np.array_equal(Ob[r], B[r]) for r in (0, 1, 3, 4, 6, 7, 8, 9)) and np.array_equal(Ob[:, B[0, :, 0] < 0], B[:, B[0, :, 0] < 0]), fd
                rep.append('%-36s %08X -> %08X  vertices corregidos: %d de %d' % (fd, zlib.crc32(open(os.path.join(dt, fd), 'rb').read()),
                           zlib.crc32(open(os.path.join(do, fd), 'rb').read()), int((np.abs(Ob - B).max(2).max(0) > 0).sum()), B.shape[1]))
    print('\n'.join(rep)); return rep

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
