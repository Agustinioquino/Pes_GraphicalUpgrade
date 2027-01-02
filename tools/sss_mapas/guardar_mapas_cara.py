# (24/12 q6o44g) Escribe los mapas nuevos de una cara (salida de sacar_pelo_pintado.py) en el formato del juego, con la cabecera de los vivos, y los relee.
# El relieve conserva los mips de 64 px para abajo (la DLL reconoce la cara por esa huella). Uso: guardar_mapas_cara.py mapas.npz bsm.ftex nrm.ftex srm.ftex salida_dir
import sys, os, zlib, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ojos"))
import ftexio
from PIL import Image
z = np.load(sys.argv[1]); out = sys.argv[5]; os.makedirs(out, exist_ok=True)
for k, src, nom, g in (('B', sys.argv[2], 'face_bsm_alp', 2.2), ('N', sys.argv[3], 'face_nrm', 1.0), ('S', sys.argv[4], 'face_srm', 1.0)):
    t, v = ftexio.load(src); im = z[k].copy(); p = os.path.join(out, nom + '.ftex')
    assert (im[..., 3] == v[..., 3]).all() and (k != 'N' or 'poro' in z.files or (im[..., 2] == v[..., 2]).all()) and (k != 'S' or (im[..., 2:] == v[..., 2:]).all())      # solo cambian los canales pedidos
    ftexio.save(t, im, p, fmt=11, mipcount=len(t.mips), gama=g, id_de=t if k == 'N' else None); f, b = ftexio.load(p)
    assert (f.w, f.h, len(f.mips), f.fmt) == (t.w, t.h, len(t.mips), t.fmt); a, c = open(src, 'rb').read(32), open(p, 'rb').read(32); assert a[0x10:0x20] == c[0x10:0x20]
    if k == 'N': assert ftexio.huella(f) == ftexio.huella(t); print('huella', ftexio.huella(f))
    print(nom, '%08X -> %08X' % (zlib.crc32(open(src, 'rb').read()), zlib.crc32(open(p, 'rb').read())), f.w, f.h, len(f.mips), 'mips, error medio', np.abs(b.astype(int) - im).reshape(-1, 4).mean(0).round(2), os.path.getsize(src), os.path.getsize(p))
    Image.fromarray(np.dstack([im[..., :3], np.full(im.shape[:2], 255, np.uint8)])).save(os.path.join(out, nom + '_ver.png'))
