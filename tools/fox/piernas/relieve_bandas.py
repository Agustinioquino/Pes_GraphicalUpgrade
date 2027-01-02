# (16/12, Agustin: "in game no se ven los detalles de la textura normales" / "la pierna en el preview se ve distinto")
# MEDIDO contra el thigh_nrm de Konami a igual escala fisica (Konami 5.1 texeles/mm, la nueva 4.3): el relieve de 4 a 35 mm de la
# nueva es 2.7-3 veces mas suave (las formas grandes estan en la malla, pero tendones / separaciones de musculo / venas de 4-12 mm
# no entran en una malla de ~1 cm y de lejos el detalle fino se pierde en los mips). Sube esas bandas; lo fino (< 1.5 mm) igual.
import sys, os, numpy as np
from scipy.ndimage import gaussian_filter
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/torsobody'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox/torso')
from ftex import Ftex
import make_texture_pack as MTP
DENS = 4.30                                     # texeles por mm de la UV nueva (medido)
EDGES = [1.5, 4.0, 12.0, 35.0]                  # mm
GAIN = [1.0, 1.35, 2.4, 1.7, 1.15]              # < 1.5 | 1.5-4 | 4-12 | 12-35 | > 35 mm
def nb(a, m, s): return gaussian_filter(a * m, s) / np.maximum(gaussian_filter(m, s), 1e-3)
def main(src, mask_npz, out):
    F = Ftex(open(src, 'rb').read()); a = MTP.decode(F, 0).astype(np.float32)
    m = np.load(mask_npz)['mask'].astype(np.float32)
    x = a[..., 0] * 2 - 1; g = a[..., 1] * 2 - 1
    Lx = [x] + [nb(x, m, e * DENS) for e in EDGES]; Lg = [g] + [nb(g, m, e * DENS) for e in EDGES]
    nx = sum(GAIN[i] * (Lx[i] - Lx[i + 1]) for i in range(len(EDGES))) + GAIN[-1] * Lx[-1]
    ng = sum(GAIN[i] * (Lg[i] - Lg[i + 1]) for i in range(len(EDGES))) + GAIN[-1] * Lg[-1]
    nx = np.where(m > 0.5, nx, x); ng = np.where(m > 0.5, ng, g)
    r = np.hypot(nx, ng); k = np.minimum(1.0, 0.92 / np.maximum(r, 1e-6)); nx *= k; ng *= k   # sin pasarse de la media esfera
    rg = np.stack([nx * 0.5 + 0.5, ng * 0.5 + 0.5, np.zeros_like(nx), np.ones_like(nx)], -1)
    F.mips = MTP.encode_chain(F, np.clip(rg, 0, 1)); open(out, 'wb').write(F.to_bytes())
    return rg
if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3])
