# datos del visor de medias del celular: python3 medias_celular_datos.py <carpeta fmdl> <salida> [chequear]
import sys, os, json, base64, struct, numpy as np
sys.path[:0] = ['/home/user/Pes_GraphicalUpgrade/tools/fox/piernas', '/home/user/Pes_GraphicalUpgrade/tools/fox', '/home/user/w']
import types; sys.modules['make_fpk_sin_short'] = types.SimpleNamespace(entries=None)
import subdividir_publico as SP, fmdl as FM
from fmdl import Fmdl
def pack(path):
    F = Fmdl(path); M = SP.read_mesh(F, 0); m = FM.meshes(F)[0]; nv = len(m['pos'])
    vf = [v for v in M['vfs'] if v['usage'] == 9][0]
    uv2 = np.ascontiguousarray(SP.get_attr(M, vf)).view(np.float16).reshape(nv, -1).astype(np.float32)[:, :2]
    q = lambda a: np.clip(np.round(np.asarray(a, np.float64)[:, :4] * 127), -127, 127).astype(np.int8)
    idx = m['faces'].astype(np.uint16).ravel()
    return struct.pack('<II', nv, len(idx)) + m['pos'].astype(np.float32).tobytes() + q(m['nrm']).tobytes() + q(m['tan']).tobytes() + m['uv'].astype(np.float32).tobytes() + uv2.tobytes() + idx.tobytes()
src, out = sys.argv[1], sys.argv[2]
for n in ('short', 'middle', 'long'):
    b = pack(os.path.join(src, 'socks_%s.fmdl' % n))
    if len(sys.argv) > 3:
        old = base64.b64decode(json.load(open(os.path.join(out, 'media_%s.json' % n)))['b64']); print(n, 'igual al publicado:', old == b, len(old), len(b))
        if old != b:
            a = np.frombuffer(old, np.uint8); c = np.frombuffer(b, np.uint8); k = min(len(a), len(c)); d = np.where(a[:k] != c[:k])[0]; print('  primer byte distinto', d[:5], 'de', len(d))
    else:
        json.dump({'formato': 'nv,ni u32 + pos f32x3 + nrm i8x4 + tan i8x4 + uv f32x2 + uv2 f32x2 + idx u16', 'b64': base64.b64encode(b).decode()}, open(os.path.join(out, 'media_%s.json' % n), 'w')); print(n, len(b))
# relieve: socks_nrm.ftex (3264) a 4096 (potencia de 2: el visor del celular es WebGL 1 y necesita mips), con el tejido entero
if len(sys.argv) <= 3:
    from PIL import Image
    T = os.path.dirname(os.path.abspath(__file__))
    sys.path[:0] = [os.path.join(T, d) for d in ('../../torso', '../../..', '../../../torsobody', '../..')]
    from make_texture_pack import decode
    from ftex import Ftex
    fx = os.path.join(src, '..', 'tex', 'socks_nrm.ftex')
    if os.path.exists(fx):
        im = decode(Ftex(open(fx, 'rb').read())); im = (im[..., :3] * 255 + 0.5).astype(np.uint8)
        Image.fromarray(im).resize((4096, 4096), Image.BICUBIC).save(os.path.join(out, 'relieve.webp'), quality=92, method=4); print('relieve', os.path.getsize(os.path.join(out, 'relieve.webp')))
