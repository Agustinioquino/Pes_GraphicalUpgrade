# (23/12 vcc50i, paquete B) Los 16 musculos del visor POR VERTICE para el shader del juego (pes_limbs.hlsli PesLeg16*).
# Toma cada pes_limb_thigh2_<largo>[_classic].dds de 2 filas (datos_piernas.py) y su thigh_<largo>[_classic].fmdl, y escribe el mismo
# archivo con 7 filas:
#   0 cabecera y 1 pesos por grupo: sin cambios
#   2..5 empuje de cada musculo a tension 1 en metros (16 numeros: fila 2 + k / 4, canal k % 4), a lo largo de la normal guardada
#        (con signo: positivo = hacia afuera de la pierna). Es SG[k] de tools/fox/piernas/visor_web/armar_datos.py (vientre x mm).
#   6    carne blanda (SG[32] del visor): x bajo la rodilla, y muslo adelante, z muslo atras; w = cuanto del empuje vale (1 afuera
#        de la media, 0 debajo: la media del juego no sigue al musculo)
# NO pasar de 7 filas: con 8 o mas pes_hands.hlsli toma la textura por la de una mano.
# Uso (cwd = carpeta del modelo con pierna_B_*.npz y anatomia_mapas.npz):
#   python3 datos_musculos16.py <carpeta con thigh_*.fmdl> <carpeta con los dds de 2 filas> <salida>
import sys, os, struct, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI)); sys.path.insert(0, AQUI)
from fmdl import Fmdl, meshes
import pesos_musculo as PM
def rd(p):
    b = open(p, 'rb').read(); h, w = struct.unpack_from('<II', b, 12)
    return b[:148], np.frombuffer(b, np.float32, count=h * w * 4, offset=148).reshape(h, w, 4).copy()
def wr(p, hdr, D):
    h = bytearray(hdr); struct.pack_into('<I', h, 12, D.shape[0]); struct.pack_into('<I', h, 16, D.shape[1]); struct.pack_into('<I', h, 20, D.shape[1] * 16)
    open(p, 'wb').write(bytes(h) + np.ascontiguousarray(D, np.float32).tobytes())
_ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def filas(VB, N0, RC, ys):
    yv, ph = PM.y_phi(VB, RC, ys); MS = PM.musculos(yv, ph); K = MS.shape[1]; assert K == 16
    izq = VB[:, 0] > 0
    cen = np.stack([np.where(izq, np.interp(yv, ys, RC['l'][:, 0]), np.interp(yv, ys, RC['r'][:, 0])), yv,
                    np.where(izq, np.interp(yv, ys, RC['l'][:, 2]), np.interp(yv, ys, RC['r'][:, 2]))], 1)
    sg = np.sign(((VB - cen) * N0).sum(1)); sg[sg == 0] = 1
    E = MS.astype(np.float64) * np.array([m[2] for m in PM.MUSCULOS]) * 1e-3 * sg[:, None]
    PW = PM.pesos(yv, ph)
    atr = 0.5 - 0.5 * np.cos(np.radians(ph)); adn = np.exp(-((ph + 100) / 45.0) ** 2); afu = np.exp(-((ph - 90) / 40.0) ** 2)
    arr = _ss(0.585, 0.66, yv); aba = 1 - _ss(0.47, 0.525, yv)
    piso = (arr * (0.50 + 0.15 * atr + 0.30 * adn - 0.15 * afu) + aba * (0.12 + 0.45 * _ss(0.25, 0.85, atr)) * _ss(0.125, 0.215, yv)
            + np.clip(1 - arr - aba, 0, 1) * 0.15)
    T = np.clip(np.maximum(np.maximum(PW[:, 1] * 1.6, PW[:, 2] * 1.4), np.maximum(PW[:, 0] * 1.4, piso)), 0, 1)
    kn = _ss(0.50, 0.58, yv)
    J = np.stack([T * np.minimum(1, 2 * (1 - kn)), T * np.minimum(1, 2 * kn) * np.minimum(1, 2 * (1 - atr)), T * np.minimum(1, 2 * kn) * np.minimum(1, 2 * atr)], 1)
    return E, J, sg
def main(dm, dt, do):
    os.makedirs(do, exist_ok=True); RC, ys = PM.cargar_anillos('.'); rep = []
    for largo in ('short', 'middle', 'long'):
        for cl in ('', '_classic'):
            suf = largo + cl; hdr, L = rd(os.path.join(dt, 'pes_limb_thigh2_%s.dds' % suf))
            assert L.shape[0] in (2, 7), (suf, L.shape)
            M = meshes(Fmdl(os.path.join(dm, 'thigh_%s.fmdl' % suf)))[0]
            VB = M['pos'].astype(np.float64); N0 = M['nrm'][:, :3].astype(np.float64); assert L.shape[1] == len(VB), (suf, L.shape, len(VB))
            E, J, sg = filas(VB, N0, RC, ys)
            O = np.zeros((7, len(VB), 4), np.float32); O[:2] = L[:2]
            for k in range(16): O[2 + k // 4, :, k % 4] = E[:, k]
            O[6, :, :3] = J
            top = float(L[0, 0, 3])                      # borde de la media de este largo (0 = classic, sin media en la malla)
            tm = np.clip((VB[:, 1] - (top - 0.035)) / 0.030, 0, 1) if top > 0.05 else np.ones(len(VB)); O[6, :, 3] = tm * tm * (3 - 2 * tm)
            wr(os.path.join(do, 'pes_limb_thigh2_%s.dds' % suf), hdr, O)
            rep.append('%-14s %5d v  tipo %d  empuje max por musculo (mm): %s  normal hacia adentro en %d v  carne max %.2f  %.1f MB' % (
                suf, len(VB), O[0, 0, 0], ' '.join('%.1f' % (1000 * np.abs(E[:, k]).max()) for k in range(16)), int((sg < 0).sum()), J.max(), O.nbytes / 1e6))
    print('\n'.join(rep)); return rep
if __name__ == '__main__':
    main(*sys.argv[1:4])
