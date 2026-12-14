#!/usr/bin/env python3
"""(14/12 azl302) Codifica los mapas nuevos del torso (mapas_torso.py, npy) a .ftex con la cabecera de los de TorsoBody (mismo formato,
tamano y mips que el vivo): torso_1..6_bsm (BC7 4096), torsob_nrm (BC5 4096), torsob_srm; y los arm_1..6_bsm de <salida>/brazo con la
cabecera de los arm_N_bsm VIVOS (2048). Vuelta: decodifica y da el error medio contra el npy.
uso: encode_torso.py <carpeta npy (mapas_torso)> <carpeta TorsoBody #windx11> <carpeta arm_N_bsm vivos> <salida>"""
import sys, os, zlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path[:0] = [R, os.path.join(R, 'torsobody'), os.path.join(R, 'fox')]
from ftex import Ftex
from make_texture_pack import encode_chain, decode

def main(src, tb, armdir, out):
    os.makedirs(out, exist_ok=True)
    jobs = [('torso_%d_bsm' % t, tb, src) for t in range(1, 7)] + [('torsob_nrm', tb, src), ('torsob_srm', tb, src)] + \
           [('arm_%d_bsm' % t, armdir, src + '/brazo') for t in range(1, 7)]
    for nm, tdir, sdir in jobs:
        G = Ftex(open(tdir + '/%s.ftex' % nm, 'rb').read())
        a = np.load(sdir + '/%s.npy' % nm).astype(np.float32) / 255.0
        assert a.shape[0] == G.h and a.shape[1] == G.w, (nm, a.shape, G.w, G.h)
        G.mips = encode_chain(G, a)
        data = G.to_bytes(chunk=65536, small_first=True)
        open(out + '/%s.ftex' % nm, 'wb').write(data)
        b = decode(Ftex(data)); k = 2 if nm == 'torsob_nrm' else 3
        err = np.abs(b[..., :k] - a[..., :k]).mean() * 255
        print('%-12s fmt %2d %dx%d mips %2d  %5.1f MB  error medio %.2f / 255  CRC %08X' % (
            nm, G.fmt, G.w, G.h, len(G.mips), len(data) / 1e6, err, zlib.crc32(data) & 0xffffffff), flush=True)

if __name__ == '__main__':
    main(*sys.argv[1:5])
