# Parche de oro en una zona LIBRE del atlas arm_N_bsm (BC7, 2048): bloques BC7 modo 6 de color solido.
# El juego pone la textura de piel del brazo en el color (Base_Tex_SRGB) de todos los materiales de la mano
# (FUN_141a950c0), asi que el color del anillo sale de aca; brillo (srm) y relieve (nrm) siguen siendo los del anillo.
# Zona libre medida (ningun brazo ni mano la usa, 4 px de margen a 512): u 0.459-0.537, v 0.56-0.638.
# Uso: python3 patch_arm.py <arm_N_bsm.ftex vivo> <salida arm_bsm.ftex>
import sys, os, struct
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ftex import Ftex
U0, U1, V0, V1 = 0.459, 0.537, 0.56, 0.638
GOLD = np.array([232, 178, 82])

def bc7_solid(rgb):
    bits = 1 << 6; pos = 7
    v = [int(c) for c in rgb] + [255]
    p = 1 if sum(c & 1 for c in v) >= 2 else 0
    for c in v:
        c7 = min(127, max(0, (c - p) >> 1))
        bits |= c7 << pos; pos += 7
        bits |= c7 << pos; pos += 7
    bits |= p << pos; pos += 1; bits |= p << pos; pos += 1
    return bits.to_bytes(16, 'little')

def main():
    src, dst = sys.argv[1:3]
    t = Ftex(open(src, 'rb').read()); assert t.fmt == 11, t.fmt
    rng = np.random.default_rng(1)
    for i, m in enumerate(t.mips):
        w, h = t.mip_size(i); bw = max(1, w // 4)
        x0, x1 = int(np.ceil(U0 * w / 4)), int(np.floor(U1 * w / 4))
        y0, y1 = int(np.ceil(V0 * h / 4)), int(np.floor(V1 * h / 4))
        if x1 <= x0 or y1 <= y0: continue
        mb = bytearray(m)
        for by in range(y0, y1):
            for bx in range(x0, x1):
                c = np.clip(GOLD * (1 + 0.015 * rng.standard_normal()), 0, 255).astype(int)
                o = 16 * (by * bw + bx); mb[o:o + 16] = bc7_solid(c)
        t.mips[i] = bytes(mb)
        print('mip %d: bloques x %d-%d y %d-%d' % (i, x0, x1, y0, y1))
    open(dst, 'wb').write(t.to_bytes(chunk=65536, small_first=True))

if __name__ == '__main__':
    main()
