# -*- coding: utf-8 -*-
# (23/12, Agustin: "tenemos que pasar las piernas nuevas las ultimas del visor") TEXTURAS DE LA PIERNA PARA EL JUEGO, iguales a lo que
# muestra el visor en reposo. El visor suma dos cosas que NO estan en los .ftex de tex/:
#   1) la forma horneada (tex/forma_color.png, 0.5 = nada): alb = B * exp(0.35 * fc * k); en reposo k = 0.6 * uFormaR (surcos) y
#      0.8 * uFormaR (lomos), uFormaR = 0.35 de fabrica (index.html, linea "fc = mix(...)"). Lo que sube con el esfuerzo queda para el shader.
#   2) la costura de la UV igualada en TODOS los mapas (costura_uv, que el visor aplica en armar_datos.py cost()).
# Uso (cwd = carpeta de trabajo con out_B/ y tex/):  python3 texturas_juego.py <salida/>
import sys, os, numpy as np
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, '..'), os.path.join(H, '..', '..'), os.path.join(H, '..', '..', 'torsobody')]
from ftex import Ftex
import make_texture_pack as MTP, fmdl as FM, costura_uv as CU
from fmdl import Fmdl
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
m = FM.meshes(Fmdl('out_B/thigh_short.fmdl'))[0]
P = m['pos'].astype(np.float64); UV = m['uv'][:, :2].astype(np.float64); F = m['faces'].astype(np.int64)
C = CU.costuras(P, UV, F); MASC = {}
def cost(im, nom):
    n = im.shape[0]
    if n not in MASC: MASC[n] = CU.mascara(UV, F, n)
    a = CU.salto(im, C); o = CU.igualar(im, C, MASC[n]); print('  %-14s costura: salto antes %s despues %s' % (nom, a, CU.salto(o, C)), flush=True); return o
fc = np.asarray(Image.open('tex/forma_color.png').convert('RGB').resize((4096, 4096), Image.BILINEAR), np.float32) / 255 * 2 - 1
FR = float(os.environ.get('FORMA_R', '0.35'))
fk = np.where(fc < 0, 0.6 * FR, 0.8 * FR) * fc; del fc
for t in ['thigh_%d_bsm' % i for i in range(1, 7)] + ['thigh_nrm', 'thigh_srm', 'thigh_trm']:
    Fx = Ftex(open('tex/%s.ftex' % t, 'rb').read()); im = MTP.decode(Fx).astype(np.float32)
    if im.max() > 1.5: im /= 255
    if 'bsm' in t:
        assert im.shape[0] == 4096, im.shape
        im[..., :3] = np.clip(im[..., :3] * np.exp(0.35 * fk), 0, 1)
    u8 = (np.clip(im, 0, 1) * 255 + 0.5).astype(np.uint8)
    u8 = np.concatenate([cost(u8[..., :3], t), u8[..., 3:]], -1)
    Fx.mips = MTP.encode_chain(Fx, u8.astype(np.float32) / 255); open(out + t + '.ftex', 'wb').write(Fx.to_bytes())
    Image.fromarray(u8[..., :3]).resize((1024, 1024), Image.LANCZOS).save(out + 'vista_%s.png' % t)
# venas (dds RGBA8 sin comprimir de 2048, cabecera de 148 B)
b = bytearray(open('out_B/textures/pes_veins_thigh.dds', 'rb').read()); n = 2048
v = np.frombuffer(bytes(b), np.uint8, count=n * n * 4, offset=148).reshape(n, n, 4).copy()
v[..., :3] = cost(v[..., :3], 'venas'); o = 148; mp = v.astype(np.float32)
while True:      # toda la cadena de mips (promedio 2x2), para que no quede el nivel 0 nuevo con los chicos viejos
    k = mp.shape[0]; b[o:o + k * k * 4] = (mp + 0.5).astype(np.uint8).tobytes(); o += k * k * 4
    if k == 1: break
    mp = mp.reshape(k // 2, 2, k // 2, 2, 4).mean((1, 3))
assert o == len(b), (o, len(b)); open(out + 'pes_veins_thigh.dds', 'wb').write(bytes(b))
