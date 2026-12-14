import sys, os; sys.path.insert(0, '/home/user/w/scripts')
exec(open('/home/user/w/scripts/sim_vs_mano.py').read().split("if __name__")[0])
from render import render, look
from PIL import Image, ImageDraw
src = open('/home/user/w/scripts/prev_poses.py').read()
POSES = eval(src.split("if os.environ.get('REALES'):")[1].split("POSES = ", 1)[1].split("\nif os.environ.get('SOLO')")[0])
POSES.append(('relajada (juego con dedos rectos)', {'index': (0, 0, 0), 'middle': (0, 0, 0), 'ring': (0, 0, 0), 'pinky': (0, 0, 0), 'thumb': (0, 0)}, 'palma'))
FIST = {'index': (80, 95, 65), 'middle': (85, 98, 65), 'ring': (88, 100, 62), 'pinky': (92, 100, 60), 'thumb': (25, 55)}
POSES.append(('puno (juego)', FIST, 'nudillos'))
Fc = m['faces']; Pw = np.round(P, 5); _, wid = np.unique(Pw, axis=0, return_inverse=True); wid = wid.ravel()
def fn(X): f = np.cross(X[Fc[:, 1]] - X[Fc[:, 0]], X[Fc[:, 2]] - X[Fc[:, 0]]); return f
E = np.unique(np.sort(np.concatenate([Fc[:, [0, 1]], Fc[:, [1, 2]], Fc[:, [2, 0]]]), 1), axis=0)
L0 = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1)
palm, up, lat = H['palm'], H['up'], H['lat']
VIEWS = {'palma': look(-palm + 0.3 * up), 'dorso': look(palm + 0.3 * up), 'costado': look(-lat + 0.2 * palm), 'nudillos': look(palm - 0.6 * up)}
S = int(os.environ.get('S', '420')); rows = []
for name, ang, vw in POSES:
    if 'thumb_to' in ang: ang = {k: v for k, v in ang.items() if k != 'thumb_to'}
    Mp = pose_mats(H, 1.0, ang)
    A, An = run(Mp, 'juego'); B, Bn = run(Mp, 'completo')
    d = np.linalg.norm(B - A, axis=1) * 1e3
    fa, fb = fn(A), fn(B); flip = ((fa * fb).sum(1) < 0).sum()
    sb = np.linalg.norm(B[E[:, 0]] - B[E[:, 1]], axis=1) / L0; sa = np.linalg.norm(A[E[:, 0]] - A[E[:, 1]], axis=1) / L0
    print('%-30s dif med %.2f p99 %.2f max %.2f mm | triangulos dados vuelta %d | estiramiento juego %.2f-%.2f, mod %.2f-%.2f' % (name, np.median(d), np.percentile(d, 99), d.max(), flip, sa.min(), sa.max(), sb.min(), sb.max()))
    R = VIEWS[vw]; c = A.mean(0) @ R.T
    ims = [render([(X, Fc, Xn, m['uv'].astype(float))], R, S, center=c, scale=S * 7.5)[0] for X, Xn in ((A, An), (B, Bn))]
    row = Image.new('RGB', (2 * S, S)); row.paste(ims[0], (0, 0)); row.paste(ims[1], (S, 0)); dr = ImageDraw.Draw(row); dr.text((8, 6), name + ' | juego', fill=(255, 255, 255)); dr.text((S + 8, 6), 'con Manos (deformacion)', fill=(255, 255, 255)); rows.append(row)
im = Image.new('RGB', (2 * S * 2, S * ((len(rows) + 1) // 2)))
for i, r in enumerate(rows): im.paste(r, ((i % 2) * 2 * S, (i // 2) * S))
im.save(sys.argv[1])
