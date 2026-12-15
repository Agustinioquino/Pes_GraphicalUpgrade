# Codifica las texturas 2048 (tex2k.py) a .ftex con las cabeceras de las del juego (Konami 2048):
# arm_N_bsm BC7 (plantilla arm_1_bsm, 10 mips), arm_nrm BC5, arm_srm DXT1, arm_trm DXT1. Tambien .dds para mirar.
import sys, os, numpy as np
sys.path[:0] = ['/home/user/repo/tools', '/home/user/repo/tools/torsobody', '/home/user/repo/tools/fox']
from ftex import Ftex
from make_texture_pack import encode_chain, ftex_to_dds, decode
SRC, OUT = sys.argv[1], sys.argv[2]
KON = '/mnt/user-data/uploads/copias pes/Asset/model/character/common/sourceimages/#windx11/'
os.makedirs(OUT + '/ftex', exist_ok=True); os.makedirs(OUT + '/dds', exist_ok=True)
jobs = [('arm_%d_bsm' % t, 'arm_1_bsm') for t in range(1, 7)] + [('arm_nrm', 'arm_nrm'), ('arm_srm', 'arm_srm'), ('arm_trm', 'arm_trm')]
for nm, tpl in jobs:
    G = Ftex(open(KON + tpl + '.ftex', 'rb').read())
    a = np.load(SRC + '/%s_2k.npy' % nm).astype(np.float32) / 255.0
    if nm == 'arm_nrm': a[..., 2] = 0; a[..., 3] = 1
    G.mips = encode_chain(G, a)
    open(OUT + '/ftex/%s.ftex' % nm, 'wb').write(G.to_bytes(chunk=65536, small_first=True))
    open(OUT + '/dds/%s.dds' % nm, 'wb').write(ftex_to_dds(G))
    # vuelta: decodificar y comparar
    H = Ftex(open(OUT + '/ftex/%s.ftex' % nm, 'rb').read()); b = decode(H)
    err = np.abs(b[..., :3] - a[..., :3]).mean() * 255 if nm != 'arm_nrm' else np.abs(b[..., :2] - a[..., :2]).mean() * 255
    print('%-10s fmt %d %dx%d mips %d  %.1f MB  error medio %.2f / 255' % (nm, H.fmt, H.w, H.h, len(H.mips), os.path.getsize(OUT + '/ftex/%s.ftex' % nm) / 1e6, err))
