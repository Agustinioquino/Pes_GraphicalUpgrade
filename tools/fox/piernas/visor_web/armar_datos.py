# (19/12, Agustin: "me darias un visor para rotar y ver el modelo con los tipos de media, y la textura de argentina ... mas el
# tensado", "la pelvis tambien y unido al torso") junta modelo.bin / modelo.json y las texturas .webp del visor web (index.html).
# cwd = /home/user/w/piernas/visor (export_piernas.py, web/escena_v8*.{json,bin}, web/*.png).  Uso: python3 armar_datos.py <salida/>
# Antes: export_piernas.py con ESC=_v8 / _v8m / _v8l (sel 0 / 1 / 2) y tension.py 1.0 short|middle|long (forma tensada por largo
# de media: bajo la media los pesos de musculo estan apagados, igual que en el juego).
import sys, os, json, numpy as np
from PIL import Image
O = sys.argv[1]
CUERPO = '/mnt/project-files/manos/instalacion_20261206/nuevo/sin-camiseta_cuerpo/'
def esc(s):
    m = json.load(open('web/escena_%s.json' % s)); b = open('web/escena_%s.bin' % s, 'rb').read(); r = {}
    for e in m:
        d = {k: np.frombuffer(b, np.float32, count=e['nv'] * n, offset=e[k]).reshape(-1, n) for k, n in (('P', 3), ('N', 3), ('T', 3), ('B', 3), ('UV', 2))}
        d['F'] = np.frombuffer(b, np.uint32, count=e['nt'] * 3, offset=e['F']); r[e['nombre']] = d
    return r
s = esc('v8'); m = esc('v8m'); l = esc('v8l')
leg = dict(s['thigh_short'])
for suf, f in (('', ''), ('m', '_middle'), ('l', '_long')):
    t = np.load('/tmp/uv/tension_kc1.00%s.npz' % f); assert t['P'].shape == leg['P'].shape
    leg['P2' + suf] = t['P']; n = t['N'][:, :3].astype(np.float64); leg['N2' + suf] = (n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)).astype(np.float32)
    print('tension', suf or 'corta', 'max mm %.1f' % (1000 * np.abs(leg['P2' + suf] - leg['P']).max()))
assert np.abs(m['thigh_middle']['P'] - leg['P']).max() < 1e-5 and np.abs(l['thigh_long']['P'] - leg['P']).max() < 1e-5
parts = {'pierna': leg, 'media_corta': s['socks_short'], 'media_normal': m['socks_middle'], 'media_larga': l['socks_long'], 'short': s['short0']}
# torso y brazos del modelo unico sin camiseta (tono 3)
src = open('export_piernas.py').read().split('PIEL = dict')[0]
os.environ['FMDL_DIR'] = CUERPO; sys.argv = ['x']; exec(src)
for k in (1, 2, 3, 4): agregar('c%d' % k, 'cuerpo_u_3', k, {})
def junta(ps):
    o = 0; d = {k: [] for k in ('P', 'N', 'T', 'B', 'UV', 'F')}
    for p in ps:
        for k in ('P', 'N', 'T', 'B', 'UV'): d[k].append(p[k])
        d['F'].append(p['F'].reshape(-1) + o); o += len(p['P'])
    return {k: np.concatenate(v) for k, v in d.items()}
parts['torso'] = junta(partes[:3]); parts['brazos'] = junta(partes[3:])
blob = bytearray(); meta = {}
for nm, d in parts.items():
    e = {'nv': len(d['P']), 'ni': len(d['F'])}
    for k, a in d.items():
        while len(blob) % 4: blob += b'\0'
        e[k] = len(blob); blob += np.ascontiguousarray(a.astype(np.uint32 if k == 'F' else np.float32)).tobytes()
    meta[nm] = e
import base64; json.dump({'partes': meta, 'datos': base64.b64encode(bytes(blob)).decode()}, open(O + 'modelo_datos.json', 'w'))   # base64: el visor publicado no sirve .bin; print('modelo.bin %.1f MB' % (len(blob) / 1e6))
if os.environ.get('SOLO_MODELO'): sys.exit()
for a, dst, q in [('n8_thigh_3_bsm', 'piel', 92), ('n8_thigh_nrm', 'piel_normal', 97), ('n8_thigh_srm', 'piel_brillo', 90), ('n8_thigh_trm', 'piel_luz', 90), ('socks_nrm', 'media_relieve', 95), ('kitarg', 'kit_argentina', 93)]:
    Image.open('web/%s.png' % a).convert('RGB').save(O + dst + '.webp', quality=q, method=4)
b = open('/home/user/w/piernas/modelo/out_B/textures/pes_veins_thigh.dds', 'rb').read()
Image.fromarray(np.frombuffer(b, np.uint8, count=2048 * 2048 * 4, offset=148).reshape(2048, 2048, 4)[..., :3]).save(O + 'venas.webp', quality=96, method=4)
