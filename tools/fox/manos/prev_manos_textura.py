import sys; sys.path.insert(0, '/home/user/w/scripts')
from prev_textura import *
OUT = sys.argv[1]; HAND = sys.argv[2] if len(sys.argv) > 2 else '/home/user/w/out4/hand_l.fmdl'; DDS = sys.argv[3] if len(sys.argv) > 3 else '/home/user/w/hd/v2/pes_hand_l.dds'
ARM = sys.argv[4] if len(sys.argv) > 4 else '/home/user/w/out5/arm.fmdl'
BSM = load_rgba(sys.argv[5] if len(sys.argv) > 5 else '/home/user/w/png_arm_3_bsm.png'); NRM = load_rgba(sys.argv[6] if len(sys.argv) > 6 else '/home/user/w/png_arm_nrm.png')
STN = load_rgba('/home/user/w/png_limb_stain_m.png')
H = frame('/home/user/w/kon/hand_l.fmdl'); palm, up, lat = H['palm'], H['up'], H['lat']
def part(mesh, M, keep=None):
    P, N, T = mesh.posed(M); Fc = mesh.faces if keep is None else mesh.faces[keep]
    return (P, N, T, mesh.UV, Fc)
def fit(parts, R, size, pad=0.86):
    q = np.concatenate([p[0][np.unique(p[4])] for p in parts]) @ R.T
    c = 0.5 * (q.min(0) + q.max(0)); return c, pad * size / max(np.ptp(q[:, 0]), np.ptp(q[:, 1]))
S = 440
# ---------------- manos
hs = Mesh(HAND, 0); hd = Mesh(HAND, 1)
rel = relaxed(HAND, DDS, 0.8)
hs_f = Mesh(HAND, 0); corrective(hs_f, DDS)
from pulgar_puno import fist_thumb
fi = fist_thumb(H, hs_f, None, True)
poses = [('relajada, dorso', rel, hs, look(palm - 0.25 * up)), ('relajada, palma', rel, hs, look(-palm + 0.25 * up)),
         ('apretada, nudillos', fi, hs_f, look(palm - 0.6 * up)), ('apretada, palma', fi, hs_f, look(-palm + 0.35 * up - 0.3 * lat))]
rows = [('color + normal map', dict()), ('con suciedad (barro)', dict(dirt=True)), ('solo normal map (gris)', dict(clay=True))]
im = Image.new('RGB', (S * len(poses), S * len(rows) + 30), (20, 20, 24)); dr = ImageDraw.Draw(im)
for j, (t, M, ms, R) in enumerate(poses):
    sk = [part(ms, M)]; dt = [part(hd, M)]
    c, sc = fit(sk, R, S)
    for i, (rt, kw) in enumerate(rows):
        a = draw(sk, dt if kw.get('dirt') else [], R, S, c, sc, BSM, NRM, STN, clay=kw.get('clay', False))
        im.paste(a, (j * S, 30 + i * S))
    dr.text((j * S + 8, 8), t, fill=(255, 255, 255))
for i, (rt, _) in enumerate(rows): dr.text((8, 30 + i * S + 6), rt, fill=(255, 230, 160))
im.save(OUT + '_manos.png')
# ---------------- brazo (con la mano relajada)
am = Mesh(ARM, 0); ad = Mesh(ARM, 1)
keep_a = (am.P[am.faces][:, :, 0] > 0).all(1); keep_d = (ad.P[ad.faces][:, :, 0] > 0).all(1)
cols = []
for ang, lab in ((0, 'estirado, mano relajada'), (110, 'codo a 110, puno apretado')):
    Me, E, ax = elbow(am, ang if ang else 1)
    if not ang: Me = {}
    Mh = compose(Me, fi if ang else rel); hsk = hs_f if ang else hs
    sk = [part(am, Me, keep_a), part(hsk, Mh)]; dt = [part(ad, Me, keep_d), part(hd, Mh)]
    if not ang:
        cols += [(lab + ': costado', sk, dt, look(np.array([-1.0, 0, 0.15]))), (lab + ': atras', sk, dt, look(np.array([0.1, 0, 1.0])))]
    else:
        Uw = am.W[:, am.nm['sk_upperarm_l']] + am.W[:, am.nm['dsk_upperarm_skin_l']] + am.W[:, am.nm['dsk_upperarm_skin_t_l']]; up_ = am.P[(am.P[:, 0] > 0) & (Uw > 0.9)].mean(0); u = E - up_; u /= np.linalg.norm(u)
        Rz = rodrigues(ax, np.radians(ang)); fw = Rz @ u
        cols += [(lab + ': costado', sk, dt, look(-ax)), (lab + ': atras del codo', sk, dt, look(0.8 * (fw - u) / np.linalg.norm(fw - u) - 0.45 * ax))]
im = Image.new('RGB', (S * len(cols), S * len(rows) + 30), (20, 20, 24)); dr = ImageDraw.Draw(im)
for j, (t, sk, dt, R) in enumerate(cols):
    c, sc = fit(sk, R, S, 0.92)
    for i, (rt, kw) in enumerate(rows):
        a = draw(sk, dt if kw.get('dirt') else [], R, S, c, sc, BSM, NRM, STN, clay=kw.get('clay', False))
        im.paste(a, (j * S, 30 + i * S))
    dr.text((j * S + 8, 8), t, fill=(255, 255, 255))
for i, (rt, _) in enumerate(rows): dr.text((8, 30 + i * S + 6), rt, fill=(255, 230, 160))
im.save(OUT + '_brazo.png')
print('ok')
