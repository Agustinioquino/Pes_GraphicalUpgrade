# (19/12, Agustin: "me darias un visor para rotar y ver el modelo con los tipos de media, y la textura de argentina ... mas el
# tensado", "la pelvis tambien y unido al torso") junta modelo.bin / modelo.json y las texturas .webp del visor web (index.html).
# cwd = /home/user/w/piernas/visor (export_piernas.py, web/escena_v8*.{json,bin}, web/*.png).  Uso: python3 armar_datos.py <salida/>
# Antes: export_piernas.py con ESC=_v9 / _v9m / _v9l (sel 0 / 1 / 2) y tension.py 1.0 short|middle|long (datos de tension por largo
# de media: bajo la media los pesos de musculo estan apagados, igual que en el juego).
import sys, os, json, numpy as np
from PIL import Image
O = sys.argv[1]; TP = os.environ.get('TEX_P', 'n9')
CUERPO = '/mnt/project-files/manos/instalacion_20261206/nuevo/sin-camiseta_cuerpo/'
def esc(s):
    m = json.load(open('web/escena_%s.json' % s)); b = open('web/escena_%s.bin' % s, 'rb').read(); r = {}
    for e in m:
        d = {k: np.frombuffer(b, np.float32, count=e['nv'] * n, offset=e[k]).reshape(-1, n) for k, n in (('P', 3), ('N', 3), ('T', 3), ('B', 3), ('UV', 2))}
        d['F'] = np.frombuffer(b, np.uint32, count=e['nt'] * 3, offset=e['F']); r[e['nombre']] = d
    return r
E_ = os.environ.get('ESC', 'v9')
s = esc(E_); m = esc(E_ + 'm'); l = esc(E_ + 'l')
leg = dict(s['thigh_short'])
# (19/12 noche, Agustin: "la tension muscular ademas de deformar deberia verse como blendshapes, por grupo musculares") un
# blendshape por grupo (cuadriceps, isquios, gemelo) con la cuenta del juego (pes_limbs.hlsli PesLegMorphT + PesLegBulge) puesta
# lineal: D_g = (C - B) * (peso_g + (1 - suma de pesos) * 0.11) + normal * bulto_g. E_g = cambio de la normal con ese grupo al maximo.
# Uno por largo de media (bajo la media los pesos de musculo estan apagados). Van como medios flotantes (float16).
sys.path[:0] = ['/home/user/Pes_GraphicalUpgrade/tools/fox/piernas', '/home/user/w/piernas/modelo']
from geom import vnormals, weld_index
Fl = leg['F'].reshape(-1, 3).astype(np.int64); VB = leg['P'].astype(np.float64); wi = weld_index(VB)
def vn(V):
    n = vnormals(V, Fl, wi); n *= np.sign((n * leg['N']).sum(1))[:, None]; return n
N0 = vn(VB)
# (21/12 20:41, Agustin: "otra vez problemas de costura ... ahora en la otra pierna") todos los mapas de la piel pasan por costura_uv:
# los dos bordes del corte de atras de la UV quedan iguales y el relleno de afuera de cada borde es la piel del otro lado.
import costura_uv as _CU
_COST = _CU.costuras(VB, leg['UV'], Fl); _MASC = {}
def cost(im):
    im = np.asarray(im); n = im.shape[0]
    if n not in _MASC: _MASC[n] = _CU.mascara(leg['UV'], Fl, n)
    a = _CU.salto(im, _COST); o = _CU.igualar(im, _COST, _MASC[n]); print('  costura', im.shape[:2], 'salto antes', a, 'despues', _CU.salto(o, _COST)); return o
for suf, f in (('', ''), ('m', '_middle'), ('l', '_long')):
    t = np.load('/tmp/uv/tension_kc1.00%s.npz' % f); assert t['VC'].shape == leg['P'].shape
    wm = t['WM'].astype(np.float64); sw0 = wm.sum(1); sw = np.clip(sw0, 0, 1); tot = np.zeros_like(VB)
    for g in range(4):       # cuadriceps, isquios, gemelo, canal w (canilla abajo de la rodilla, aductores arriba)
        D = (t['VC'] - VB) * (wm[:, g] / np.maximum(sw0, 1.0) + ((1 - sw) * 0.11 if g < 3 else 0))[:, None] + t['NG'] * t['BUG'][:, g:g + 1]
        leg['D%d%s' % (g, suf)] = D.astype(np.float16); leg['E%d%s' % (g, suf)] = (vn(VB + D) - N0).astype(np.float16); tot += D
    print('tension', suf or 'corta', 'max mm por grupo', [round(1000 * float(np.abs(leg['D%d%s' % (g, suf)].astype(np.float64)).max()), 1) for g in range(3)],
          'los tres juntos vs forma del juego: dif max %.2f mm' % (1000 * np.abs(VB + tot - t['P']).max()))
assert np.abs(m['thigh_middle']['P'] - leg['P']).max() < 1e-5 and np.abs(l['thigh_long']['P'] - leg['P']).max() < 1e-5
# (19/12 20:49, Agustin: "podes agregar mas grupos musculares y un rebote muscular?") MUSCULOS POR SEPARADO (pesos_musculo.MUSCULOS):
# por vertice de la pierna, el empuje de cada musculo a tension 1 (normal hacia afuera * mm * vientre) y el cambio de la normal, mas
# la mascara del rebote (x pantorrilla, y cuadriceps, z isquios: carne blanda que se sacude al pisar; los huesos no). Van en una
# textura de datos que el visor lee por numero de vertice: 2 * K + 1 texeles RGB por vertice (float16; 21/12: 16 musculos = 33 texeles, sin canal alfa para que el archivo entre en 32 MiB).
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pesos_musculo as PM
RC_, ys_ = PM.cargar_anillos('/home/user/w/piernas/modelo'); yv_, ph_ = PM.y_phi(VB, RC_, ys_)
MS = PM.musculos(yv_, ph_); K_ = MS.shape[1]
cen = np.stack([np.where(VB[:, 0] > 0, np.interp(yv_, ys_, RC_['l'][:, 0]), np.interp(yv_, ys_, RC_['r'][:, 0])), yv_,
                np.where(VB[:, 0] > 0, np.interp(yv_, ys_, RC_['l'][:, 2]), np.interp(yv_, ys_, RC_['r'][:, 2]))], 1)
NO = N0 * np.sign(((VB - cen) * N0).sum(1))[:, None]
SG = np.zeros((len(VB), 2 * K_ + 1, 3), np.float32)
for k, (nom, g, mm) in enumerate(PM.MUSCULOS):
    D = NO * (MS[:, k] * mm * 1e-3)[:, None]; SG[:, k, :3] = D; SG[:, K_ + k, :3] = vn(VB + D) - N0
# (21/12 20:39, Agustin: "pasa con la grasa y los musculos ademas de con la inercia que no llegan a toda la pierna" / "al igual que el
# rebote muscular") la mascara del rebote era solo pantorrilla + cuadriceps + isquios: canilla, rodilla, cara de adentro del muslo y
# todo lo que queda entre vientres quedaban en 0 (ni rebote ni grasa). Ahora es "cuanta carne blanda hay" en TODA la pierna: un piso
# segun la zona (muslo 0.5 y mas adentro / atras, menos sobre la cintilla; rodilla 0.15; canilla 0.12 sobre la tibia hasta 0.57 atras;
# se apaga en el tobillo) y encima los vientres de antes. x = bajo la rodilla, y = muslo adelante, z = muslo atras (a que grupo de
# masas sigue donde no hay un musculo marcado).
PW = PM.pesos(yv_, ph_)
_ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
_atr = 0.5 - 0.5 * np.cos(np.radians(ph_)); _adn = np.exp(-((ph_ + 100) / 45.0) ** 2); _afu = np.exp(-((ph_ - 90) / 40.0) ** 2)
_arr = _ss(0.585, 0.66, yv_); _aba = 1 - _ss(0.47, 0.525, yv_)
_piso = (_arr * (0.50 + 0.15 * _atr + 0.30 * _adn - 0.15 * _afu) + _aba * (0.12 + 0.45 * _ss(0.25, 0.85, _atr)) * _ss(0.125, 0.215, yv_)
         + np.clip(1 - _arr - _aba, 0, 1) * 0.15)
_T = np.clip(np.maximum(np.maximum(PW[:, 1] * 1.6, PW[:, 2] * 1.4), np.maximum(PW[:, 0] * 1.4, _piso)), 0, 1)
_kn = _ss(0.50, 0.58, yv_)
SG[:, 2 * K_, 0] = _T * np.minimum(1, 2 * (1 - _kn)); SG[:, 2 * K_, 1] = _T * np.minimum(1, 2 * _kn) * np.minimum(1, 2 * (1 - _atr)); SG[:, 2 * K_, 2] = _T * np.minimum(1, 2 * _kn) * np.minimum(1, 2 * _atr)
leg['SG'] = SG.astype(np.float16)
# (21/12 10:29, Agustin: "ahora que cambiamos el modelo de la pierna tenemos que rehacer los grupos musculares las venas, y la
# inercia?") MASAS DEL REBOTE re-medidas: el centro de cada masa = centro del vientre de su musculo sobre la pierna nueva (promedio
# de la piel que mueve, llevado 45 % hacia el eje de la pierna), escrito como lo usa el visor: hueso (0 muslo, 1 canilla), t a lo
# largo del hueso, corrimiento x (+ afuera) y z desde la linea del hueso. Va en musculos.json; el visor pisa sus MASAS con esto.
BIND_ = dict(cad=np.array([0.09, 0.96, 0.053]), rod=np.array([0.141, 0.543, 0.088]), tob=np.array([0.194, 0.107, 0.041]))
izq_ = VB[:, 0] > 0; MASAS_ = []
for k in range(K_):
    w_ = MS[izq_, k].astype(np.float64) * PM.MUSCULOS[k][2]; c_ = ((VB[izq_] - 0.45 * (VB[izq_] - cen[izq_])) * w_[:, None]).sum(0) / max(w_.sum(), 1e-9)
    hu_ = int(c_[1] < BIND_['rod'][1]); a_, b_ = (BIND_['rod'], BIND_['tob']) if hu_ else (BIND_['cad'], BIND_['rod'])
    t_ = float(np.clip((c_[1] - a_[1]) / (b_[1] - a_[1]), 0.05, 0.95)); l_ = a_ + t_ * (b_ - a_)
    MASAS_.append([hu_, round(t_, 3), round(float(c_[0] - l_[0]), 4), round(float(c_[2] - l_[2]), 4)])
    print('masa %-16s hueso %d t %.2f dx %+.3f dz %+.3f (y %.3f)' % (PM.MUSCULOS[k][0], hu_, t_, c_[0] - l_[0], c_[2] - l_[2], c_[1]))
json.dump([[n, g, MASAS_[k]] for k, (n, g, mm) in enumerate(PM.MUSCULOS)], open(O + 'musculos.json', 'w'), ensure_ascii=False)
print('musculos', K_, 'empuje max mm', round(float(np.abs(SG[:, :K_, :3]).max()) * 1000, 2))
parts = {'pierna': leg, 'media_corta': s['socks_short'], 'media_normal': m['socks_middle'], 'media_larga': l['socks_long'], 'short': s['short0']}
# torso y brazos del modelo unico sin camiseta (tono 3)
src = open('export_piernas.py').read().split('PIEL = dict')[0]
os.environ['FMDL_DIR'] = CUERPO; sys.argv = ['x']; exec(src)
for k in (1, 2, 3, 4): agregar('c%d' % k, 'cuerpo_u_3', k, {})
# (21/12) el relieve de la media (socks_nrm) esta dibujado en la UV2, no en la UV del kit: el visor lo leia con la del kit y el tejido
# salia corrido y estirado (canale del puno en la canilla). Cada media lleva su UV2 y las tangentes de esa UV2, como en el juego.
import types as _t; sys.modules.setdefault('make_fpk_sin_short', _t.SimpleNamespace(entries=None)); sys.path.insert(0, '/home/user/w')
import subdividir_publico as _SP
# (21/12 07:48, Agustin) variantes de media: corta con canillera y normal con cortes atras (medias.py VARIANTE)
VARIANTES_M = [(n_, f_) for n_, f_ in (('media_corta_canillera', 'socks_short_guard'), ('media_normal_cortes', 'socks_middle_cortes'), ('media_baja', 'socks_short_baja'), ('media_enrollada', 'socks_short_enrollada'), ('media_caida', 'socks_middle_caida'), ('media_tobillera', 'socks_short_tobillera'), ('media_pantorrilla', 'socks_middle_pantorrilla'), ('media_doblada', 'socks_middle_doblada'), ('media_normal_cuatro', 'socks_middle_cuatro')) if os.path.exists('/home/user/w/piernas/modelo/out_B/' + f_ + '.fmdl')]
for _nm, _f in VARIANTES_M:
    C = '/home/user/w/piernas/modelo/out_B/'; agregar(_nm, _f, 0, {}); parts[_nm] = dict({k_: partes[-1][k_] for k_ in ('P', 'N', 'T', 'B', 'UV')}, F=np.array(partes[-1]['F']).reshape(-1)); partes.pop()
for _nm, _f in [('media_corta', 'socks_short'), ('media_normal', 'socks_middle'), ('media_larga', 'socks_long')] + VARIANTES_M:
    _M = _SP.read_mesh(Fmdl('/home/user/w/piernas/modelo/out_B/' + _f + '.fmdl'), 0); _vf = [v for v in _M['vfs'] if v['usage'] == 9][0]; _a = _SP.get_attr(_M, _vf)
    _u2 = np.ascontiguousarray(_a).view(np.float16).reshape(len(_a), -1).astype(np.float64)[:, :2]; _p = dict(parts[_nm]); assert len(_u2) == len(_p['P'])
    _T, _B = tangentes(_p['P'].astype(np.float64), _p['F'].reshape(-1, 3).astype(np.int64), _u2, _p['N'].astype(np.float64))
    _p['T'] = _T.astype(np.float32); _p['B'] = _B.astype(np.float32); _p['UV2'] = _u2.astype(np.float32); parts[_nm] = _p
# (21/12 08:30, Agustin: "estaba bien que se infle quiza habia que hacer la media un poco mas grande") la media copia el empuje de
# los musculos de la piel que tiene debajo: cada vertice de media toma los datos SG (empuje, normal, mascara de rebote) del vertice de
# pierna mas cercano del mismo lado. Asi la pantorrilla se infla bajo la media y la media se infla con ella (no la atraviesa).
from scipy.spatial import cKDTree as _KD
from geom import closest_on_tris as _cot
for _nm in ['media_corta', 'media_normal', 'media_larga'] + [n_ for n_, f_ in VARIANTES_M]:
    # (21/12 20:06, revision de medias pedida por Agustin) antes copiaba el vertice mas cercano: la media tiene 120 columnas y la pierna
    # 65, asi que donde el empuje cambia rapido (borde interno de la tibia) la media quedaba en escalones y la piel asomaba en una
    # raya a lo largo de la canilla. Ahora toma el punto mas cercano SOBRE los triangulos de la pierna y mezcla sus tres vertices.
    _P = np.asarray(parts[_nm]['P'], np.float64); _ti, _b, _d = _cot(_P, VB, Fl)
    _sg = leg['SG'].astype(np.float32)[Fl[_ti]]                                  # (n, 3, 2K+1, 3)
    parts[_nm]['SG'] = (_sg * _b[:, :, None, None].astype(np.float32)).sum(1).astype(np.float16); print('SG media', _nm, 'dist max mm', round(float(_d.max()) * 1000, 1))
def junta(ps):
    o = 0; d = {k: [] for k in ('P', 'N', 'T', 'B', 'UV', 'F')}
    for p in ps:
        for k in ('P', 'N', 'T', 'B', 'UV'): d[k].append(p[k])
        d['F'].append(p['F'].reshape(-1) + o); o += len(p['P'])
    return {k: np.concatenate(v) for k, v in d.items()}
parts['torso'] = junta(partes[:3]); parts['brazos'] = junta(partes[3:])
# (19/12 22:10, Agustin: "mostrarme en el visor el kit por encima, solo la camiseta con las mangas") la camiseta nueva del paquete
# 20261215_remera_argentina (hilo remeras): cuerpo de la remera (2 mallas), mangas cortas y cuello 38. Usa la misma textura del kit.
REM = os.environ.get('REMERA', '/mnt/project-files/instalar/20261215_remera_argentina/content/remera-arg/')
CAMISETA = [('shirt_out', [0, 1]), ('sleeve_short_001', [0]), ('collar_038', [0])] if os.path.exists(REM + 'shirt_out.fmdl') else []
if CAMISETA:
    n0_ = len(partes); C = REM
    for f_, ks_ in CAMISETA:
        for k_ in ks_: agregar('rem_%s_%d' % (f_, k_), f_, k_, {})
    parts['camiseta'] = junta(partes[n0_:]); print('camiseta', len(parts['camiseta']['P']), 'v')
# (20/12 00:5x, revision de las 55 animaciones) con la camiseta por fuera el juego usa el short "pants_out_sub" (remera afuera), no
# "pants_in_sub" (remera adentro): 1 cm mas fino adelante y 3 mm mas bajo. Con el de adentro la cintura asomaba por los costados de la
# camiseta al levantar la pierna. SHORT_FMDL=pants_in_sub = el de antes.
OUT_B0 = '/home/user/w/piernas/modelo/out_B/'
SHORT_F = os.environ.get('SHORT_FMDL', 'pants_out_sub' if CAMISETA else 'pants_in_sub'); SHORT_DIR = OUT_B0 if os.path.exists(OUT_B0 + SHORT_F + '.fmdl') else '/home/user/w/piernas/fpk/'   # out_B = short ajustado (ajustar_short.py)
# (20/12 01:1x, Agustin: "modelos que se cambian con kitserver pants 000, 01") la pierna del short en el juego es pants_0NN
# (uniform/cloth de dt35_g4.cpk, ShortsModel del kit): mallas 1 y 2 bajan hasta y 0.61 (la cintura pants_out_sub llega a 0.70).
PANTS_N = os.environ.get('PANTS_N', 'pants_001'); PANTS_K = '/home/user/w/pants35/Asset/model/character/uniform/cloth/#Win/'
PANTS_DIR = OUT_B0 + 'cloth/' if os.path.exists(OUT_B0 + 'cloth/' + PANTS_N + '.fmdl') else PANTS_K
C = SHORT_DIR; n0_ = len(partes); agregar('short_x', SHORT_F, 0, {})
if os.path.exists(PANTS_DIR + PANTS_N + '.fmdl'):
    C = PANTS_DIR; agregar('pants_1', PANTS_N, 1, {}); agregar('pants_2', PANTS_N, 2, {})
parts['short'] = junta(partes[n0_:]); print('short', SHORT_F, len(parts['short']['P']), 'v')
# pesos de piel (para las animaciones): 4 huesos por vertice, indices sobre la lista unica de huesos del visor
OUT_B = '/home/user/w/piernas/modelo/out_B/'
FUENTE = {'pierna': (OUT_B + 'thigh_short.fmdl', [0]), 'media_corta': (OUT_B + 'socks_short.fmdl', [0]), 'media_normal': (OUT_B + 'socks_middle.fmdl', [0]),
          'media_larga': (OUT_B + 'socks_long.fmdl', [0]), 'short': (SHORT_DIR + SHORT_F + '.fmdl', [0]),  # + pants_0NN abajo 'torso': (CUERPO + 'cuerpo_u_3.fmdl', [1, 2, 3]),
          'brazos': (CUERPO + 'cuerpo_u_3.fmdl', [4])}
FUENTE = {k: [v] for k, v in FUENTE.items()}
for _nm, _f in VARIANTES_M: FUENTE[_nm] = [(OUT_B + _f + '.fmdl', [0])]
if os.path.exists(PANTS_DIR + PANTS_N + '.fmdl'): FUENTE['short'].append((PANTS_DIR + PANTS_N + '.fmdl', [1, 2]))
if CAMISETA: FUENTE['camiseta'] = [(REM + f_ + '.fmdl', ks_) for f_, ks_ in CAMISETA]
huesos = []
for nm, fuentes in FUENTE.items():
  I = []; W = []
  for path, ks in fuentes:
    f = Fmdl(path); ms = meshes(f)
    for k in ks:
        ix = ms[k]['idx']; w = ms[k]['w'].astype(np.float64)
        if w.max() <= 1.0 + 1e-6: w = w * 255.0
        nom = [f.bones[b]['name'] for b in range(len(f.bones))]
        for b in nom:
            if b not in huesos: huesos.append(b)
        I.append(np.vectorize(lambda b: huesos.index(nom[b]) if b < len(nom) else 0)(ix)); W.append(w)
  I = np.concatenate(I); W = np.concatenate(W); W = W * 255.0 / np.maximum(W.sum(1, keepdims=True), 1e-9)
  Wi = np.floor(W).astype(np.int64); r = 255 - Wi.sum(1); Wi[np.arange(len(Wi)), W.argmax(1)] += r      # que sumen 255 justo
  assert len(I) == len(parts[nm]['P']), (nm, len(I), len(parts[nm]['P'])); assert len(huesos) <= 255
  parts[nm]['I'] = I.astype(np.uint8); parts[nm]['W'] = Wi.astype(np.uint8)
# (22/12 08:02, Agustin: "podes revisar las medias y huecos que pasan en algunos tipos de piernas") ANCLA de la media. Medido en los 13
# tipos: la boca de la media normal se abria hasta 18 mm y la de la larga hasta 21 mm con la rodilla doblada, y la piel pasaba el puno.
# La causa: cada vertice de media hacia las cuentas de forma / musculo / contacto en SU posicion y con SU normal, y en el borde
# doblado del puno la normal mira hacia adentro: donde la piel se hundia, la tela salia. Ahora cada vertice lleva el punto de piel
# que tiene debajo (AP, AN): el visor deforma ese punto y le suma la separacion de reposo. Los pesos de huesos tambien son los de ese
# punto. Del tobillo para abajo (y 0.130-0.160) vuelve a ser la media sola, porque ahi no hay pierna debajo.
# G0..G3 = el cambio de forma por grupo de la piel en ese punto (D0..D3 del mismo largo): bajo la media vale 0, pero en los ultimos
# centimetros antes del borde ya empuja y la media no lo tenia (la piel de atras pasaba el puno 7 mm con la rodilla doblada).
SUF_M = lambda nm: 'l' if nm == 'media_larga' else 'm' if nm in ('media_normal', 'media_normal_cortes', 'media_normal_cuatro', 'media_caida', 'media_doblada') else ''
def anclar(nm):
    d = parts[nm]; P_ = np.asarray(d['P'], np.float64); L_ = parts['pierna']; ti, b, dd = _cot(P_, VB, Fl); t3 = Fl[ti]
    Q = (VB[t3] * b[:, :, None]).sum(1); Nq = (np.asarray(L_['N'], np.float64)[t3] * b[:, :, None]).sum(1); Nq /= np.linalg.norm(Nq, axis=1, keepdims=True) + 1e-12
    if nm.startswith('media'):
        # boca cerrada: en el juego el labio apoya sobre la forma mas gruesa del musculo (A / C) y en reposo quedan 2 a 7 mm de aire. Aca la
        # media ya sigue a la piel, asi que el labio va a menos de 1 mm y el puno afina hacia el borde (de 7 a 3.6 mm en los ultimos 3 cm)
        nr = len(P_) // 130; fil = np.tile(np.repeat(np.arange(nr), 65), 2); top = np.repeat(P_.reshape(2, nr, 65, 3)[:, :, :, 1].max(1)[:, None], nr, 1).reshape(-1)
        cap = np.where(fil >= nr - 2, 0.9e-3, np.where(fil == nr - 3, 2.2e-3, 1.0))
        if nm not in ('media_enrollada', 'media_doblada'): h_ = np.clip((top - P_[:, 1]) / 0.030, 0, None); cap = np.where(fil < nr - 3, 3.6e-3 + h_ * 3.5e-3 + np.clip(h_ - 1, 0, None) * 0.060, cap)      # solo los ultimos 3 cm: mas abajo, y el pie, quedan como estan
        Pv = P_; P_ = Q + (P_ - Q) * np.minimum(1.0, cap / np.maximum(dd, 1e-9))[:, None]; print('   labio', nm, 'corrido hasta mm', round(float(np.linalg.norm(P_ - Pv, axis=1).max()) * 1000, 1), 'por debajo de los 3 cm', round(float(np.linalg.norm(P_ - Pv, axis=1)[top - Pv[:, 1] > 0.036].max()) * 1000, 2)); d['P'] = P_.astype(np.float32); dd = np.linalg.norm(P_ - Q, axis=1)
    k = _ss(0.130, 0.160, P_[:, 1])[:, None]; d['AP'] = (P_ + k * (Q - P_)).astype(np.float32)
    n_ = np.asarray(d['N'], np.float64) * (1 - k) + Nq * k; d['AN'] = (n_ / (np.linalg.norm(n_, axis=1, keepdims=True) + 1e-12)).astype(np.float16)
    for g in range(4): d['G%d' % g] = ((np.asarray(L_['D%d%s' % (g, SUF_M(nm))], np.float64)[t3] * b[:, :, None]).sum(1) * k).astype(np.float16)
    H = np.zeros((len(P_), len(huesos))); fi = np.arange(len(P_))
    for j in range(4):
        np.add.at(H, (fi, d['I'][:, j]), (1 - k[:, 0]) * d['W'][:, j])
        for c in range(3): np.add.at(H, (fi, L_['I'][t3[:, c], j]), k[:, 0] * b[:, c] * L_['W'][t3[:, c], j])
    o = np.argsort(-H, 1)[:, :4]; w = np.take_along_axis(H, o, 1); w = w * 255.0 / w.sum(1, keepdims=True); wi = np.floor(w).astype(np.int64); wi[fi, 0] += 255 - wi.sum(1)
    d['I'] = o.astype(np.uint8); d['W'] = wi.astype(np.uint8); print('ancla', nm, len(P_), 'v, separacion max mm', round(float((dd * k[:, 0]).max()) * 1000, 1))
for _nm in ['media_corta', 'media_normal', 'media_larga'] + [n_ for n_, f_ in VARIANTES_M]: anclar(_nm)
# (19/12 19:23 Agustin: "no tenes unos botines para cargar") botin original de Konami k0051 (Data\\dt33_g4.cpk; lo extrajo el hilo
# padre). Esta armado sobre el esqueleto de las animaciones en reposo (pierna recta, tobillo en boots.skl 0.0898, 0.1009, 0.0414) y las
# mallas de la pierna sobre body.skl (pierna abierta ~7 grados, tobillo 0.194, 0.107, 0.041): se lleva a la pose de las mallas con
# la inversa de la correccion de la canilla (animar.CORR) y va rigido al hueso del pie (sin doblez de la punta).
BOTIN = os.environ.get('BOTIN', '/mnt/project-files/body_mod/botines/k0051/')
FORMA_PNG = os.environ.get('TEX_DIR', '/home/user/w/piernas/modelo/tex/') + 'forma_color.png'
if os.path.exists(FORMA_PNG):       # (21/12) detalle de la forma aparte, para el control "Detalle horneado" del visor
    Image.fromarray(cost(np.asarray(Image.open(FORMA_PNG).convert('RGB')))).save(O + 'piel_forma.webp', lossless=True, quality=70, method=4); print('piel_forma', os.path.getsize(O + 'piel_forma.webp') >> 10, 'KB')
if os.path.exists(BOTIN + 'boots.fmdl'):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import animar
    C = BOTIN; agregar('botin', 'boots', 0, {}); bt = {k: np.array(partes[-1][k], np.float64) for k in ('P', 'N', 'T', 'B', 'UV')}; bt['F'] = np.array(partes[-1]['F']).reshape(-1)
    izq = bt['P'][:, 0] > 0; I = np.zeros((len(izq), 4), np.uint8); W = np.zeros((len(izq), 4), np.uint8); W[:, 0] = 255
    for lado, sel, sx in (('A', izq, 1.0), ('B', ~izq, -1.0)):
        Cc = animar.CORR['foot' + lado]; ab = np.array([sx * 0.0898, 0.1009, 0.0414]); am = np.array(animar.BIND['foot' + lado])
        bt['P'][sel] = (bt['P'][sel] - ab) @ Cc + am
        for k in ('N', 'T', 'B'): bt[k][sel] = bt[k][sel] @ Cc
        I[sel, 0] = huesos.index('sk_foot_l' if lado == 'A' else 'sk_foot_r')
    bt['I'] = I; bt['W'] = W; parts['botin'] = bt
    print('botin', len(izq), 'v, y', bt['P'][:, 1].min().round(3), bt['P'][:, 1].max().round(3), 'x', bt['P'][izq][:, 0].min().round(3), bt['P'][izq][:, 0].max().round(3))
# (21/12 08:01, Agustin: "la canillera que sobresalga de la media") placa de la media corta con canillera: malla aparte, rigida a la canilla
_cp = OUT_B + 'canillera_corta.npz'
if os.path.exists(_cp):
    _g = np.load(_cp); _V = _g['V'].astype(np.float64); _F = _g['F'].astype(np.int64); _N = np.zeros_like(_V)
    _fn = np.cross(_V[_F[:, 1]] - _V[_F[:, 0]], _V[_F[:, 2]] - _V[_F[:, 0]]); [np.add.at(_N, _F[:, j_], _fn) for j_ in range(3)]
    _N /= np.linalg.norm(_N, axis=1, keepdims=True) + 1e-12
    _eje = np.stack([np.where(_g['lado'] > 0, 0.1525, -0.1525), _V[:, 1], np.full(len(_V), 0.05)], 1)
    if ((_N * (_V - _eje)).sum(1) < 0).mean() > 0.5: _N = -_N; _F = _F[:, ::-1]
    _T = np.cross(np.array([0, 1.0, 0]), _N); _T /= np.linalg.norm(_T, axis=1, keepdims=True) + 1e-12
    _I = np.zeros((len(_V), 4), np.uint8); _W = np.zeros((len(_V), 4), np.uint8); _W[:, 0] = 255
    _I[:, 0] = np.where(_g['lado'] > 0, huesos.index('sk_leg_l'), huesos.index('sk_leg_r'))
    parts['canillera'] = dict(P=_V.astype(np.float32), N=_N.astype(np.float32), T=_T.astype(np.float32), B=np.cross(_N, _T).astype(np.float32), UV=np.zeros((len(_V), 2), np.float32), F=_F.reshape(-1), I=_I, W=_W)
    # (21/12 08:43, Agustin: "la canillera atraviesa la media y la pierna en animaciones") antes rigida a la canilla (sk_leg): al doblar
    # la rodilla / el tobillo la piel y la media se mueven con sus pesos y la placa no. Ahora cada vertice de la placa toma los pesos y
    # el empuje de musculo (SG) del vertice de pierna mas cercano: se mueve igual que la piel que tiene debajo (y que la media encima).
    _pl = parts['pierna']; _kdP = _KD(np.asarray(_pl['P'], np.float64)); _dd, _ii = _kdP.query(_V.astype(np.float64))
    # UV de la placa = disco (q cos, q sin) por el orden de la rejilla polar de medias.py (centro + 8 anillos x 48 por lado; el 8 = canto)
    _NQ, _NF = 7, 48; _per = 1 + (_NQ + 1) * _NF; _uv = np.zeros((len(_V), 2), np.float32)
    for _o in range(0, len(_V), _per):
        _uv[_o] = 0.5
        for _iq in range(1, _NQ + 2):
            _q = min(_iq / _NQ, 1.0) ** 0.8 if _iq <= _NQ else 0.985
            for _k in range(_NF): _fi = 2 * np.pi * _k / _NF; _uv[_o + 1 + (_iq - 1) * _NF + _k] = (0.5 + 0.5 * _q * np.cos(_fi), 0.5 + 0.5 * _q * np.sin(_fi))
    parts['canillera']['UV'] = _uv
    parts['canillera'].update(I=np.asarray(_pl['I'])[_ii].astype(np.uint8), W=np.asarray(_pl['W'])[_ii].astype(np.uint8), SG=leg['SG'][_ii])
    anclar('canillera')
    print('canillera: pesos de la pierna, dist max mm', round(float(_dd.max()) * 1000, 1))
json.dump(huesos, open('/tmp/uv/huesos_visor.json', 'w')); print('huesos', len(huesos))
# (22/12, "mas versiones de medias") el archivo del modelo tiene tope de 32 MB: cada media, menos la corta (la del arranque), va en su
# propio archivo de 3 MB y el visor lo baja recien cuando se elige
APARTE = tuple(k for k in parts if k.startswith('media_') and k != 'media_corta')
import base64
def empacar(cuales, archivo):
  blob = bytearray(); meta = {}
  for nm, d in cuales.items():
    e = {'nv': len(d['P']), 'ni': len(d['F'])}
    for k, a in d.items():
        while len(blob) % 4: blob += b'\0'
        e[k] = len(blob); blob += np.ascontiguousarray(a if a.dtype in (np.uint8, np.float16) else a.astype(np.uint32 if k == 'F' else np.float32)).tobytes()
    meta[nm] = e
  json.dump({'partes': meta, 'datos': base64.b64encode(bytes(blob)).decode()}, open(O + archivo, 'w')); print(archivo, '%.1f MB' % (os.path.getsize(O + archivo) / 1e6))   # base64: el visor publicado no sirve .bin
empacar({k: v for k, v in parts.items() if k not in APARTE}, 'modelo_datos.json')
for k in APARTE: empacar({k: parts[k]}, k + '.json')
# animaciones del juego (clips de partido) sobre esa lista de huesos
CL = os.environ.get('CLIPS', '/home/user/w/anim/clips')
# (19/12 20:56, Agustin: "podrias incluir mas animaciones gani para probar") clips de partido: tiro, pase, control, gambeta, cabezazo,
# barrida, festejo, de espaldas, de costado, salto y parado (body_anime_file0 / 1 / 4 / 5 / 7, mapa anim_mtar_mapa.tsv)
if not os.environ.get('SIN_ANIM'): os.system('HUESOS=/tmp/uv/huesos_visor.json python3 %s/animar.py %s %sanim.json caminar=walk_1_1.gani:0.5 trote=run_2_2.gani:0.7 correr=run_3_3.gani:0.9 sprint=run_4_4.gani:1 tiro=kick_long_0_0_instep_y0_000.gani:1 tiro_cr7=kick_long_3_0_instep_y0_000_cristiano.gani:1 pase=kick_short_0_0_inside_y0_000.gani:0.8 control=trap_0_0_000_y0_in.gani:0.6 gambeta=dribble_0_0_000_loop.gani:0.7 cabezazo=head_y09_0_0_000.gani:0.9 barrida=sliding_0_0_000.gani:1 festejo=dm_goal_jog_2_4_dashAirplane_045.gani:0.8 atras=back_2_0.gani:0.6 costado=side_1_1.gani:0.6 salto=avoidjump_3_3.gani:1 quieto=idle_0_1_walk_000_relax.gani:0.3 frenada=dm_move_runStop_3_1_walk_135_sweat.gani:0.5 giro=feintrun_bodyfake_turn_3_3_090_y0_out_Ltouch_ver20.gani:0.9 pase_largo=kick_mid_0_0_inside_y0_000.gani:0.9 conduccion=dribblerun_1_1_000_y0_out_ver10.gani:0.7 caida=fall_lowbody_0_0_000.gani:0.8 empujon=stagger_lowbody_0_0_000_hard.gani:0.8 bicicleta=feint_stepover_0_0_000_y0_ver20.gani:0.8 arquero_ataja=gkcatch_s02_0_0_y00.gani:0.8 arquero_lateral=gkmoveSeriesB_Front_3_3_90.gani:0.8 marca=js_run_2_2_loop_guard_back_main.gani:0.6 festejo_arquero=dm_goal_archer.gani:0.6 festejo_rodillas=dm_goal_allfours_0_3_run_guts_045.gani:0.8 hombro=tackleshoulder_3_0_interrupt_000.gani:0.9 caida_rodando=fall_lowbody_3_0_000_roll.gani:0.9 tropiezo=fall_lowbody_3_0_090_stagger_down.gani:0.9 palomita=fall_lowbody_3_0_180_divehead.gani:0.9 caida_atras=fall_lowbody_0_0_180_roll.gani:0.8 lesion_rueda=dm_injury_tumbleLoop_Rknee.gani:0.6 caida_festejo=dm_goal_Fall_Down01.gani:0.7 caida_sentado=dm_tu_idle_0_0_idle_fallBackWard.gani:0.6 barrida_rueda=fall_lowbody_3_0_000_slide_roll.gani:1 zambullida=fall_lowbody_3_0_090_plunge.gani:0.9 levantarse=riseup_allfours_0_0_000.gani:0.8 parado=kickoff_loop_standstill.gani:0.2 manos_rodillas=dm_miss_idle_0_0_HandOnKnee.gani:0.3 rabona=feintrun_ballroll_rabona_3_3_f022_y0_out_ver03.gani:0.9 tijera=feintrun_ballroll_scissors_3_3_045_y0_Ltouch_out_ver03.gani:0.9 sombrero=feintrun_chapeau_3_3_135_y0_in_ver20.gani:0.9 boomerang=feintrun_boomerang_3_3_f180_y2_out.gani:0.9 bloqueo_vuelo=block090_3_0_y02_000_fishdive.gani:0.9 caida_rodilla=fall_lowbody_3_0_180_diveknee.gani:0.9 quite=tacklefoot_near_0_0_000.gani:0.9 agarron=tacklehold_waist_3_0_020_falldown.gani:0.9 arquero_vuelo=gkdeflect_s02_0_0_y04_long.gani:0.9 arquero_suelo=gkcollapsing_s02b01_2_0_y04.gani:0.9 cabezazo_palomita=head_y09_sidle_3_0_000_far_rear_dive.gani:0.9 tres_dedos=kick_mid_0_0_outside_y0_000.gani:0.9 festejo_deslizar=dm_goal_Knee_slide01.gani:0.7 festejo_baile=dm_goal_ivoryCoastDance.gani:0.7' % (os.path.dirname(os.path.abspath(__file__)), CL, O))
if os.environ.get('SOLO_MODELO'): sys.exit()
# (19/12 19:42 Agustin: "que el visor cargue las texturas en la mas alta calidad posible") las texturas de la pierna salen DIRECTO
# de los .ftex del juego, a su tamano completo (4096) y SIN volver a comprimir (webp sin perdida): el visor muestra los mismos
# texels que carga el juego. Antes: png a 2048 + webp con perdida. El kit va a 2048 (su tamano), a la mitad de brillo como la base.
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), d) for d in ('../../torso', '../../..', '../../../torsobody', '../..')]
from make_texture_pack import decode
from ftex import Ftex
TEX = os.environ.get('TEX_DIR', '/home/user/w/piernas/modelo/tex/')
for a, dst in [('thigh_3_bsm', 'piel'), ('thigh_nrm', 'piel_normal'), ('thigh_srm', 'piel_brillo'), ('thigh_trm', 'piel_luz'), ('socks_nrm', 'media_relieve')]:
    im = decode(Ftex(open(TEX + a + '.ftex', 'rb').read()))
    im = (im[..., :3] * 255 + 0.5).astype(np.uint8)
    if a == 'socks_nrm' and os.path.exists(TEX + 'socks_cavidad.png'):      # azul = hueco del tejido (el visor rehace z desde rg)
        im = im.copy(); im[..., 2] = np.asarray(Image.open(TEX + 'socks_cavidad.png').resize(im.shape[1::-1], Image.BILINEAR))
    if dst != 'media_relieve': im = cost(im)
    Image.fromarray(im).save(O + dst + '.webp', lossless=True, quality=70, method=4); print(dst, im.shape, os.path.getsize(O + dst + '.webp') >> 10, 'KB')
if os.path.exists(BOTIN + 'boots.fmdl'):
    for a, dst in [('ek0051_c_L_bsm_alp', 'botin'), ('ek0051_n_L_nrm', 'botin_normal'), ('ek0051_s_L_srm', 'botin_brillo')]:
        im = decode(Ftex(open(BOTIN + a + '.ftex', 'rb').read())); print(dst, im.shape)
        Image.fromarray((im[..., :3] * 255 + 0.5).astype(np.uint8)).save(O + dst + '.webp', lossless=True, quality=70, method=4)
# (19/12 20:51, Agustin: "me falta para probar los otros colores de piel") los 6 tonos del juego: pierna thigh_N_bsm (4096, webp con
# perdida muy leve para que no pese: el 3 va sin perdida como siempre), brazos arm_N_bsm (2048). El torso no tiene sus 6 texturas aca:
# se corre en Lab lo mismo que se corre el brazo del tono 2 al N (aproximado).
def rgb2lab(c):
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]); x = c @ M.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(x > 0.008856, np.cbrt(x), 7.787 * x + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)
def lab2rgb(L):
    fy = (L[..., 0] + 16) / 116; fx = fy + L[..., 1] / 500; fz = fy - L[..., 2] / 200
    f = np.stack([fx, fy, fz], -1); x = np.where(f ** 3 > 0.008856, f ** 3, (f - 16 / 116) / 7.787) * np.array([0.9505, 1.0, 1.089])
    Mi = np.linalg.inv(np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])); c = x @ Mi.T
    c = np.clip(c, 0, 1); return np.where(c > 0.0031308, 1.055 * c ** (1 / 2.4) - 0.055, 12.92 * c)
ARMS = '/mnt/project-files/manos/instalacion_20261206/nuevo/sourceimages/'
dec = lambda p: decode(Ftex(open(p, 'rb').read()))[..., :3]
a2 = dec(ARMS + 'arm_2_bsm.ftex'); la2 = rgb2lab(a2[::8, ::8]).reshape(-1, 3).mean(0)
to_ = np.asarray(Image.open(O + 'torso.webp').convert('RGB')).astype(np.float32) / 255
if not os.path.exists(O + 'torso_base.png'): Image.fromarray((to_ * 255).astype(np.uint8)).save(O + 'torso_base.png')
to_ = np.asarray(Image.open(O + 'torso_base.png').convert('RGB')).astype(np.float32) / 255; lt = rgb2lab(to_)
for t in range(1, 7):
    if t != 3:
        im = dec(TEX + 'thigh_%d_bsm.ftex' % t); Image.fromarray(cost((im * 255 + 0.5).astype(np.uint8))).save(O + 'piel_%d.webp' % t, quality=94, method=4)
    an = dec(ARMS + 'arm_%d_bsm.ftex' % t); Image.fromarray((an * 255 + 0.5).astype(np.uint8)).save(O + 'brazo_%d.webp' % t, quality=94, method=4)
    d = rgb2lab(an[::8, ::8]).reshape(-1, 3).mean(0) - la2
    Image.fromarray((np.clip(lab2rgb(lt + d), 0, 1) * 255 + 0.5).astype(np.uint8)).save(O + 'torso_%d.webp' % t, quality=94, method=4)
    print('tono', t, 'Lab del brazo vs 2', d.round(1))
k = np.asarray(Image.open('web/kit4k.png').convert('RGB')).astype(np.uint16)
Image.fromarray(((k + 1) >> 1).astype(np.uint8)).save(O + 'kit_argentina.webp', lossless=True, quality=70, method=4)
b = open('/home/user/w/piernas/modelo/out_B/textures/pes_veins_thigh.dds', 'rb').read()
Image.fromarray(cost(np.frombuffer(b, np.uint8, count=2048 * 2048 * 4, offset=148).reshape(2048, 2048, 4)[..., :3])).save(O + 'venas.webp', lossless=True, quality=70, method=4)
# (21/12 20:44, Agustin: "hay que retocar el mapa de grosor para el sss") grosor.webp horneado sobre la pierna NUEVA (grosor_pierna.py):
# rojo = carne que cruza la luz, verde = profundidad del hueso; igualado en la costura como los demas mapas. Los rayos tardan ~90 s:
# quedan guardados junto a la malla mientras la malla no cambie.
import grosor_pierna as _GP, hashlib as _hl
_gk = '/home/user/w/piernas/modelo/grosor_rayos_%s.npy' % _hl.md5(np.ascontiguousarray(VB.astype(np.float32)).tobytes()).hexdigest()[:10]
_gT = np.load(_gk) if os.path.exists(_gk) else None
_g, _gm, _gT, _gH = _GP.hornear(VB, leg['UV'], Fl, NO, yv_, ph_, '/home/user/w/piernas/modelo', T=_gT); np.save(_gk, _gT)
Image.fromarray(cost(_g)).save(O + 'grosor.webp', lossless=True, quality=70, method=4)
print('grosor mm por vertice: tobillo %.0f, pantorrilla %.0f, rodilla %.0f, muslo %.0f; hueso a menos de 6 mm en %.0f %% de la piel bajo la rodilla' % (
    np.median(_gT[(yv_ > 0.12) & (yv_ < 0.18)]), np.median(_gT[(yv_ > 0.36) & (yv_ < 0.46)]), np.median(_gT[(yv_ > 0.51) & (yv_ < 0.58)]),
    np.median(_gT[(yv_ > 0.66) & (yv_ < 0.86)]), 100 * (_gH[(yv_ > 0.12) & (yv_ < 0.50)] < 6).mean()))
