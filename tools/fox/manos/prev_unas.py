# Vista de las unas nuevas: arcilla y textura, de cerca (mano relajada y puno)
import sys; sys.path.insert(0, '/home/user/w/scripts')
from prev_textura import *
OUT, HAND, DDS = sys.argv[1], sys.argv[2], sys.argv[3]
OLD = sys.argv[4] if len(sys.argv) > 4 else None
BSM = load_rgba('/home/user/w/png_arm_3_bsm.png'); NRM = load_rgba('/home/user/w/png_arm_nrm.png'); STN = load_rgba('/home/user/w/png_limb_stain_m.png')
H = frame('/home/user/w/kon/hand_l.fmdl'); palm, up, lat = H['palm'], H['up'], H['lat']
def part(mesh, M): P, N, T = mesh.posed(M); return (P, N, T, mesh.UV, mesh.faces)
def fitv(P, R, size, pad=0.9):
    q = P @ R.T; c = 0.5 * (q.min(0) + q.max(0)); return c, pad * size / max(np.ptp(q[:, 0]), np.ptp(q[:, 1]))
S = 520
def views(hand_path):
    hs = Mesh(hand_path, 0)
    rel = relaxed(hand_path, DDS if hand_path == HAND else '/home/user/w/unas/v1/pes_hand_l.dds', 0.55)
    hf = Mesh(hand_path, 0); corrective(hf, DDS if hand_path == HAND else '/home/user/w/unas/v1/pes_hand_l.dds')
    from pulgar_puno import fist_thumb
    fi = fist_thumb(H, hf, None, False)
    dist = sum(hs.W[:, hs.nm[n]] for n in hs.nm if n.endswith('_dip_l') or n == 'skh_thumb_pip_l')
    idx = hs.W[:, hs.nm['skh_index_dip_l']]; th = hs.W[:, hs.nm['skh_thumb_pip_l']]
    out = []
    plates = plate_idx(hand_path)
    def nail_view(M, ms, ks, tilt):
        P, N, T = ms.posed(M)
        if plates is None:
            ref = Mesh(os.environ.get('FRAME', HAND), 0); Pr, Nr, _ = ref.posed(M if ms is hs else M)
            sel = np.concatenate([plates_ref[k] for k in ks]); P0 = Pr[sel]; n = Nr[sel].mean(0)
        else:
            sel = np.concatenate([plates[k] for k in ks]); P0 = P[sel]; n = N[sel].mean(0)
        n /= np.linalg.norm(n); R = look(-n + tilt)
        return R, P0
    global plates_ref
    out_specs = (('4 unas de cerca', rel, hs, (1, 2, 3, 4), -0.35 * up, 1.25), ('indice de cerca', rel, hs, (1,), -0.2 * up - 0.5 * lat, 2.2),
                 ('pulgar de cerca', rel, hs, (0,), -0.3 * up, 2.2), ('indice de costado', rel, hs, (1,), 2.5 * lat - 0.3 * up, 2.0))
    for lab, M, ms, ks, tilt, zoom in out_specs:
        R, P0 = nail_view(M, ms, ks, tilt)
        sk = [part(ms, M)]; c, sc = fitv(P0, R, S, 0.8 / zoom)
        out.append((lab, sk, R, c, sc))
    return out
import os, pickle
def plate_idx(path):
    # placa de arriba de cada una (filas de la placa + borde libre = 63 vertices en la v2), sacada de los metadatos de unas.py
    if not os.path.exists(path + '.unas.pkl'): return None
    return [np.arange(e['start'], e['start'] + int((e['faces'].max() + 1) * 63 / 99)) for e in pickle.load(open(path + '.unas.pkl', 'rb'))]
plates_ref = plate_idx(os.environ.get('FRAME', HAND))
cols = views(HAND)
rows = [('nueva: arcilla', HAND, True), ('nueva: textura de Konami 2048', HAND, False)]
TEX = {}
NEWTEX = os.environ.get('NEWTEX')
if NEWTEX:
    nn = load_rgba(NEWTEX + '/arm_nrm_2k.png')
    rows = [rows[0]]
    for t in os.environ.get('TONOS', '36'):
        TEX['t' + t] = (load_rgba(NEWTEX + '/arm_%s_bsm_2k.png' % t), nn)
        rows.append(('textura nueva 2k, tono %s' % t, HAND, 't' + t))
if OLD:
    oc = views(OLD); rows = [('antes: arcilla', OLD, True)] + rows
im = Image.new('RGB', (S * len(cols), S * len(rows) + 30), (20, 20, 24)); dr = ImageDraw.Draw(im)
for i, (rt, hp, clay) in enumerate(rows):
    cc = oc if hp == OLD else cols
    for j, (lab, sk, R, c, sc) in enumerate(cc):
        c0, sc0 = cols[j][3], cols[j][4]
        bs, nr = TEX[clay] if isinstance(clay, str) else (BSM, NRM)
        a = draw(sk, [], R, S, c0, sc0, bs, nr, STN, clay=(clay is True), light=(-0.35, 0.65, -0.68))
        im.paste(a, (j * S, 30 + i * S))
        if i == 0: dr.text((j * S + 8, 8), lab, fill=(255, 255, 255))
    dr.text((8, 30 + i * S + 6), rt, fill=(255, 230, 160))
im.save(OUT); print('ok', OUT)
