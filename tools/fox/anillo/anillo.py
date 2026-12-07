# PES21 FX (07/12) - alianza de oro lisa (media cana) en el ANULAR DERECHO, dentro de hand_r.fmdl por jugador.
# Sale: face\real\<id>\#Win\hand_r.fmdl (la mano viva de TorsoBody + una malla nueva "MESH_ring") y
#       face\real\<id>\sourceimages\#windx11\anillo_bsm / _nrm / _srm.ftex
# La mano (malla 0) y la suciedad (malla 1) quedan byte a byte iguales; el anillo es una malla aparte con su
# material pes_3ddf_basic_color / pes3DDF_Blin (como el reloj del arbitro), pesado a los huesos del anular
# (promedio de los pesos de la piel debajo: sigue al dedo como la piel). Pocos poligonos (40 x 12).
# Uso: python3 anillo.py <hand_r.fmdl vivo> <ftex plantillas dir (accessory_*.ftex)> <id> <salida>
import sys, os, struct, io, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, '/home/user/w/scripts')
import fmdl as F_
from ftex import Ftex
from handframe import frame, bone_w

NU, NP = 36, 10                    # segmentos alrededor del dedo / puntos del perfil
WIDTH = 0.00322                     # ancho de la alianza (foto: 3.5 - 4 mm)
THICK = 0.0011                     # espesor
GAP = 0.00018                      # luz entre la piel y la cara de adentro
POS = 0.47                         # lugar en la falange (0 = nudillo, 1 = articulacion media): justo arriba de la membrana
TW, TH = 512, 128

def slice_pts(P, Fc, own, c, n):
    s = (P - c) @ n; pts = []
    for f in Fc:
        if own[f].min() < 0.3: continue
        for i in range(3):
            p, q = f[i], f[(i + 1) % 3]
            if (s[p] < 0) != (s[q] < 0):
                t = s[p] / (s[p] - s[q]); pts.append(P[p] + (P[q] - P[p]) * t)
    return np.array(pts)

def finger_frame(hpath):
    H = frame(hpath)
    m = H['m']; P = H['P']; W = H['W']; J = H['J']['ring']
    ids = J['ids']                                   # mata, mcp, pip, dip
    own = W[:, ids].sum(1)
    j1, j2 = J['joints'][0], J['joints'][1]
    ax0 = (j2 - j1) / np.linalg.norm(j2 - j1)
    # eje real del dedo en esa zona: centros de dos cortes
    cs = []
    for f in (POS - 0.06, POS + 0.14):
        c = j1 + (j2 - j1) * f; q = slice_pts(P, m['faces'], own, c, ax0); cs.append(q.mean(0))
    ax = cs[1] - cs[0]; ax /= np.linalg.norm(ax)
    c = j1 + (j2 - j1) * POS
    # e1 hacia el dorso (contra la palma), e2 de costado
    e1 = -H['palm'] + ax * (H['palm'] @ ax); e1 /= np.linalg.norm(e1); e2 = np.cross(ax, e1)
    # centro del dedo = centro de la caja del corte (el promedio de los puntos se corre hacia donde hay mas vertices)
    for it in range(3):
        q = slice_pts(P, m['faces'], own, c, ax) - c; x, y = q @ e1, q @ e2
        c = c + e1 * 0.5 * (x.max() + x.min()) + e2 * 0.5 * (y.max() + y.min())
    # contorno de la piel: maximo radio por angulo en varios cortes a lo ancho de la alianza (+0.6 mm a cada lado)
    bins = 72; rb = np.zeros(bins)
    for da in np.linspace(-WIDTH / 2 - 0.0003, WIDTH / 2 + 0.0003, 9):
        q = slice_pts(P, m['faces'], own, c + ax * da, ax) - (c + ax * da)
        x, y = q @ e1, q @ e2; a = np.arctan2(y, x); r = np.hypot(x, y)
        k = ((a + np.pi) / (2 * np.pi) * bins).astype(int) % bins
        np.maximum.at(rb, k, r)
    idx = np.arange(bins); good = rb > 0
    rb = np.interp(idx, np.concatenate([idx[good] - bins, idx[good], idx[good] + bins]), np.tile(rb[good], 3))
    # pesos: promedio de la piel debajo de la alianza (vertices a menos de 3 mm del plano y del dedo)
    s = (P - c) @ ax; d = (P - c) - np.outer(s, ax); r = np.linalg.norm(d, axis=1)
    sel = (np.abs(s) < WIDTH / 2 + 0.001) & (r < rb.max() + 0.002) & (own > 0.5)
    wv = W[sel].mean(0)
    return dict(c=c, ax=ax, e1=e1, e2=e2, rb=rb, w=wv, nsel=int(sel.sum()), H=H, j1=j1, j2=j2)

def radius_at(rb, th):
    bins = len(rb); t = (np.asarray(th) + np.pi) / (2 * np.pi) * bins - 0.5
    i0 = np.floor(t).astype(int); f = t - i0
    return rb[i0 % bins] * (1 - f) + rb[(i0 + 1) % bins] * f

def build(G):
    th = np.linspace(-np.pi, np.pi, NU + 1)            # ultima columna = primera (costura de la UV)
    rs = radius_at(G['rb'], th[:-1])
    # suavizado circular y medio camino a un circulo (una alianza es redonda; nunca menos que la piel + luz)
    k = np.ones(5) / 5; rsm = np.convolve(np.tile(rs, 3), k, 'same')[NU:2 * NU]
    rin = np.maximum(0.92 * rsm + 0.08 * rs.mean(), rs) + GAP
    rin = np.concatenate([rin, rin[:1]])
    # perfil cerrado (a = a lo ancho, h = radial): afuera media cana, adentro casi plano ("comfort fit")
    t = np.linspace(0, 2 * np.pi, NP + 1)
    ct, st = np.cos(t), np.sin(t)
    a = (WIDTH / 2) * np.sign(ct) * np.abs(ct) ** 0.55
    h = np.where(st >= 0, THICK * 0.18 + (THICK * 0.82) * np.abs(st) ** 0.75, THICK * 0.18 * (1 - np.abs(st) ** 0.25))
    TH_, T_ = np.meshgrid(th, np.arange(NP + 1), indexing='ij')     # (NU+1, NP+1)
    R = rin[:, None] + h[None, :]
    rad = np.cos(th)[:, None, None] * G['e1'] + np.sin(th)[:, None, None] * G['e2']
    Pg = G['c'] + rad * R[..., None] + G['ax'] * a[None, :, None]
    # normales por diferencias con vuelta (sin costura de normales)
    Pi = Pg[:-1, :-1]
    du = np.roll(Pi, -1, 0) - np.roll(Pi, 1, 0); dv = np.roll(Pi, -1, 1) - np.roll(Pi, 1, 1)
    N = np.cross(du, dv); N /= np.linalg.norm(N, axis=-1, keepdims=True)
    out = Pi - G['c'] - G['ax'] * ((Pi - G['c']) @ G['ax'])[..., None]
    sgn = np.sign((N * (Pi - (G['c'] + rad[:-1] * (rin[:-1, None] + THICK * 0.5)[..., None]
                                + G['ax'] * a[None, :-1, None] * 0))).sum(-1).sum())
    N = N * sgn
    T = du / np.linalg.norm(du, axis=-1, keepdims=True)
    T = T - N * (T * N).sum(-1, keepdims=True); T /= np.linalg.norm(T, axis=-1, keepdims=True)
    wrap = lambda X: np.concatenate([np.concatenate([X, X[:, :1]], 1), np.concatenate([X[:1], X[:1, :1]], 1)], 0)
    Nn, Tt = wrap(N), wrap(T)
    U = (th + np.pi) / (2 * np.pi); V = np.arange(NP + 1) / NP
    # UV dentro del parche de oro del atlas del brazo (el juego pone arm_bsm como color de todo material de la mano)
    UV = np.stack(np.meshgrid(0.483 + 0.030 * U, 0.585 + 0.028 * V, indexing='ij'), -1)
    nv = NP + 1
    vid = lambda i, j: i * nv + j
    fc = []
    for i in range(NU):
        for j in range(NP):
            a0, b0, c0, d0 = vid(i, j), vid(i + 1, j), vid(i + 1, j + 1), vid(i, j + 1)
            fc += [(a0, b0, c0), (a0, c0, d0)]
    fc = np.array(fc)
    P = Pg.reshape(-1, 3); N = Nn.reshape(-1, 3); T = Tt.reshape(-1, 3); UV = UV.reshape(-1, 2)
    fn = np.cross(P[fc[:, 1]] - P[fc[:, 0]], P[fc[:, 2]] - P[fc[:, 0]])
    if (fn * N[fc[:, 0]]).sum() > 0: fc = fc[:, [0, 2, 1]]          # Konami: giro horario de frente
    # binormal: signo como en el juego (B = cross(N, T) * w)
    return dict(pos=P, nrm=N, tan=T, uv=UV, faces=fc, rin=rin)

# ------------------------------------------------------------------ texturas (oro pulido)
def textures():
    rng = np.random.default_rng(52836)
    u = (np.arange(TW) + 0.5) / TW; v = (np.arange(TH) + 0.5) / TH
    U, V = np.meshgrid(u, v)
    # rayitas finas de uso: casi todas a lo largo de la vuelta (pulido), algunas cruzadas
    Hs = np.zeros((TH, TW))
    for k in range(260):
        x0, y0 = rng.random() * TW, rng.random() * TH
        ang = rng.normal(0, 0.12) if rng.random() < 0.8 else rng.random() * np.pi
        L = rng.uniform(8, 70); dep = rng.uniform(0.2, 1.0)
        n = int(L * 2)
        xs = (x0 + np.cos(ang) * np.linspace(0, L, n)).astype(int) % TW
        ys = (y0 + np.sin(ang) * np.linspace(0, L, n)).astype(int) % TH
        Hs[ys, xs] -= dep
    blur = lambda X: (X + np.roll(X, 1, 0) + np.roll(X, -1, 0) + np.roll(X, 1, 1) + np.roll(X, -1, 1)) / 5
    Hs = blur(Hs)
    nz = blur(blur(rng.standard_normal((TH, TW))))
    Hs = Hs * 0; H = 0.08 * nz
    # color: oro amarillo 18k (sRGB). Mas oscuro en los cantos de adentro (V cerca de 0 / 1 es la cara interna)
    gold = np.array([232, 178, 82]) / 255
    inner = np.clip(1 - np.abs(np.sin(V * 2 * np.pi)) * 4, 0, 1) * (np.sin(V * 2 * np.pi) < 0)
    col = gold[None, None] * (0.97 + 0.03 * nz[..., None]) * (1 - 0.10 * inner[..., None])
    col = col * (1 + 0.05 * np.clip(Hs, -1, 0)[..., None])
    # srm: R brillo (alto, metal), G rugosidad (pulido; un poco mas en las rayas), B metal
    spec = np.full((TH, TW), 0.95) + 0.03 * np.clip(Hs, -1, 0)
    rough = np.clip(0.16 - 0.10 * np.clip(Hs, -1, 0) + 0.02 * nz, 0.08, 0.40)
    metal = np.ones((TH, TW))
    hx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * 0.5 * 0.35
    hy = (np.roll(H, 1, 0) - np.roll(H, -1, 0)) * 0.5 * 0.35
    n = np.stack([-hx, -hy, np.ones_like(H)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return np.clip(col, 0, 1), n, np.clip(spec, 0, 1), rough, metal

def write_ftex(template, rgba, out, mips=7):
    from PIL import Image
    T = Ftex(open(template, 'rb').read())
    h, w = rgba.shape[:2]
    T.w, T.h, T.d = w, h, 1
    pf = {2: 'DXT1', 4: 'DXT5'}[T.fmt]
    cur = rgba.astype(np.float32); ms = []
    for i in range(mips):
        if i: cur = 0.25 * (cur[0::2, 0::2] + cur[1::2, 0::2] + cur[0::2, 1::2] + cur[1::2, 1::2])
        im = Image.fromarray(np.clip(np.round(cur * 255), 0, 255).astype(np.uint8), 'RGBA')
        b = io.BytesIO(); im.save(b, format='DDS', pixel_format=pf); dd = b.getvalue()
        bs = 8 if pf == 'DXT1' else 16
        need = max(1, cur.shape[1] // 4) * max(1, cur.shape[0] // 4) * bs
        ms.append(dd[-need:])
    T.mips = ms
    hdr = T.header
    hdr[48:64] = os.urandom(16)
    open(out, 'wb').write(T.to_bytes(chunk=65536, small_first=True))

# ------------------------------------------------------------------ fmdl: agregar una malla con su material
ESZ = {0: 0x30, 1: 8, 2: 0x20, 3: 0x30, 4: 0x10, 5: 0x44, 6: 4, 7: 4, 8: 4, 9: 8, 10: 8, 11: 4, 12: 8, 13: 0x20, 14: 0x10,
       16: 0x10, 17: 8, 18: 8, 20: 0x88}

def add_mesh(src, M, bi, bw, tex_dir, tex_names):
    T = F_.Fmdl(src); d = T.d
    hdr = list(struct.unpack_from("<4sfQQQIIIIII", d, 0))
    info = hdr[2]; n0, n1, s0, s0len, s1, s1len = hdr[5:11]
    order = [struct.unpack_from("<HHI", d, info + 8 * i)[0] for i in range(n0)]
    blk = {t: bytearray(d[T.b0[t][1]:T.b0[t][1] + T.b0[t][0] * ESZ[t]]) for t in order}
    cnt = {t: T.b0[t][0] for t in order}
    s1blk = {t: bytes(d[T.b1[t][0]:T.b1[t][0] + T.b1[t][1]]) for t in T.b1}
    strs = bytearray(s1blk[3])
    names = list(T.strings)
    def sidx(text):
        if text in names: return names.index(text)
        off = len(strs); strs.extend(text.encode('ascii') + b'\0')
        blk[12].extend(struct.pack("<HHI", 3, len(text), off)); cnt[12] += 1; names.append(text); return len(names) - 1
    def app(t, b): blk[t].extend(b); cnt[t] += 1; return cnt[t] - 1
    nmesh = cnt[3]; lods = struct.unpack_from("<I", blk[16], 0)[0]
    # buffers: vertices (pos f32x3 | normal h4, tangente h4, pesos u8x4, indices u8x4, uv h2) e indices u16
    bo = [struct.unpack_from("<IIII", blk[14], 16 * i) for i in range(cnt[14])]
    B = s1blk[2]
    raw = [bytearray(B[o:o + l]) for (_, l, o, _) in bo]
    n = len(M['pos']); assert n < 65535
    pad16 = lambda b: b.extend(b'\0' * (-len(b) % 16))
    for b in raw: pad16(b)
    o_pos = len(raw[0]); raw[0].extend(M['pos'].astype('<f4').tobytes())
    rec = np.zeros((n, 28), np.uint8)
    rec[:, 0:8] = np.concatenate([M['nrm'], np.ones((n, 1))], 1).astype('<f2').view(np.uint8).reshape(n, 8)
    rec[:, 8:16] = np.concatenate([M['tan'], np.ones((n, 1))], 1).astype('<f2').view(np.uint8).reshape(n, 8)
    rec[:, 16:20] = bw; rec[:, 20:24] = bi; rec[:, 24:28] = M['uv'].astype('<f2').view(np.uint8).reshape(n, 4)
    o_att = len(raw[1]); raw[1].extend(rec.tobytes())
    first_idx = len(raw[2]) // 2; ind = M['faces'].ravel().astype('<u2').tobytes(); raw[2].extend(ind)
    for b in raw: pad16(b)
    nb = bytearray(); offs = []
    for b in raw: offs.append(len(nb)); nb.extend(b)
    blk[14] = bytearray(b''.join(struct.pack("<IIII", bo[i][0], len(raw[i]), offs[i], 0) for i in range(3)))
    # mesh format: copia del de la malla 0 (mismo formato de vertices), con los offsets nuevos
    mfa0 = struct.unpack_from("<BBBBHH", blk[9], 0)
    nmf, nvf, u0, u1, fmf, fvf = mfa0
    new_mf = cnt[10]; new_vf = cnt[11]
    for k in range(nmf):
        bidx, nf, stride, typ, moff = struct.unpack_from("<BBBBI", blk[10], 8 * (fmf + k))
        app(10, struct.pack("<BBBBI", bidx, nf, stride, typ, o_pos if bidx == 0 else o_att))
    for k in range(nvf): app(11, bytes(blk[11][4 * (fvf + k):4 * (fvf + k) + 4]))
    mfa = app(9, struct.pack("<BBBBHH", nmf, nvf, u0, u1, new_mf, new_vf))
    # material, texturas, parametros (como el reloj del arbitro: MatParamIndex_0 = 7, SelfColor = 1,1,1,1)
    mat = app(8, struct.pack("<HH", sidx('pes_3ddf_basic_color'), sidx('pes3DDF_Blin')))
    path = sidx(tex_dir)
    t0 = cnt[6]
    for nm in tex_names: app(6, struct.pack("<HH", sidx(nm), path))
    vec = bytearray(s1blk[0]); v0 = len(vec) // 16
    vec.extend(struct.pack("<4f", 7.0, 0, 0, 0)); vec.extend(struct.pack("<4f", 1, 1, 1, 1))
    p0 = cnt[7]
    for k, slot in enumerate(('Base_Tex_SRGB', 'NormalMap_Tex_NRM', 'SpecularMap_Tex_LIN')): app(7, struct.pack("<HH", sidx(slot), t0 + k))
    app(7, struct.pack("<HH", sidx('MatParamIndex_0'), v0)); app(7, struct.pack("<HH", sidx('SelfColor'), v0 + 1))
    mi = app(4, struct.pack("<HHHBBHHI", sidx('anillo_oro'), 0, mat, 3, 2, p0, p0 + 3, 0))
    # grupo de mallas + malla + caras por LOD
    grp = app(1, struct.pack("<HHhh", sidx('MESH_ring'), 0, -1, -1))
    e0 = bytearray(blk[2][:0x20]); struct.pack_into("<HHHH", e0, 4, grp, 1, nmesh, 0)
    struct.pack_into("<I", e0, 16, 0); app(2, bytes(e0))
    fi = cnt[17]
    for k in range(lods): app(17, struct.pack("<II", 0, len(M['faces']) * 3))
    me = bytearray(0x30); struct.pack_into("<IHHHHIIIQ", me, 0, 0, mi, 0, mfa, n, 0, first_idx, len(M['faces']) * 3, fi)
    app(3, bytes(me))
    # rearmar s0 (mismo orden de bloques; cada uno alineado a 8, las cajas a 16) y s1
    s0b = bytearray(); offs0 = {}
    for t in order:
        al = 16 if t == 13 else 8
        s0b.extend(b'\0' * (-len(s0b) % al)); offs0[t] = len(s0b); s0b.extend(blk[t])
    s0b.extend(b'\0' * (-len(s0b) % 16))
    s1parts = {0: bytes(vec), 1: s1blk[1], 2: bytes(nb), 3: bytes(strs)}
    s1b = bytearray(); offs1 = {}
    for t in sorted(s1parts):
        s1b.extend(b'\0' * (-len(s1b) % 16)); offs1[t] = (len(s1b), len(s1parts[t])); s1b.extend(s1parts[t])
    s1b.extend(b'\0' * (-len(s1b) % 16))
    hb = bytearray(d[:s0])
    for i, t in enumerate(order): struct.pack_into("<HHI", hb, info + 8 * i, t, cnt[t], offs0[t])
    for k, t in enumerate(sorted(s1parts)): struct.pack_into("<III", hb, info + 8 * n0 + 12 * k, t, offs1[t][0], offs1[t][1])
    hdr[8] = len(s0b); hdr[9] = s0 + len(s0b); hdr[10] = len(s1b)
    struct.pack_into("<4sfQQQIIIIII", hb, 0, *hdr)
    return bytes(hb) + bytes(s0b) + bytes(s1b)

def main():
    hand, tpl, pid, outdir = sys.argv[1:5]
    G = finger_frame(hand)
    print('anular: centro %s eje %s, piel %d vertices, radio piel %.1f..%.1f mm' % (np.round(G['c'], 4), np.round(G['ax'], 3), G['nsel'],
          G['rb'].min() * 1000, G['rb'].max() * 1000))
    M = build(G)
    print('alianza: %d vertices, %d triangulos, radio interno %.1f..%.1f mm (talle aprox. %.1f mm de diametro)' % (len(M['pos']), len(M['faces']),
          M['rin'].min() * 1000, M['rin'].max() * 1000, 2 * M['rin'].mean() * 1000))
    # pesos: los 4 huesos con mas peso de la piel debajo (indices locales del grupo 0 = indices del modelo)
    w = G['w'].copy(); keep = np.zeros_like(w); ids = G['H']['J']['ring']['ids']; keep[ids] = 1; w *= keep   # solo huesos del anular
    top = np.argsort(-w)[:4]; ws = w[top] / w[top].sum()
    q = np.round(ws * 255).astype(int); q[0] += 255 - q.sum()
    names = [G['H']['F'].bones[i]['name'] for i in top]
    print('pesos:', ', '.join('%s %.2f' % (a, b) for a, b in zip(names, ws)))
    grp = G['H']['F'].groups[0]; loc = [grp.index(int(b)) for b in top]
    bi = np.tile(np.array(loc, np.uint8), (len(M['pos']), 1)); bw = np.tile(np.clip(q, 0, 255).astype(np.uint8), (len(M['pos']), 1))
    win = os.path.join(outdir, pid, '#Win'); src = os.path.join(outdir, pid, 'sourceimages', '#windx11')
    os.makedirs(win, exist_ok=True); os.makedirs(src, exist_ok=True)
    tex_dir = '/Assets/pes16/model/character/face/real/%s/sourceimages/' % pid
    out = add_mesh(hand, M, bi, bw, tex_dir, ['anillo_bsm.tga', 'anillo_nrm.tga', 'anillo_srm.tga'])
    open(os.path.join(win, 'hand_r.fmdl'), 'wb').write(out)
    print('hand_r.fmdl: %d bytes' % len(out))
    bsm, n, spec, rough, metal = textures(); one = np.ones(bsm.shape[:2])
    write_ftex(os.path.join(tpl, 'accessory_bsm.ftex'), np.dstack([bsm, one]), os.path.join(src, 'anillo_bsm.ftex'))
    write_ftex(os.path.join(tpl, 'accessory_nrm.ftex'), np.dstack([one, n[..., 1] * 0.5 + 0.5, 0 * one, n[..., 0] * 0.5 + 0.5]), os.path.join(src, 'anillo_nrm.ftex'))
    write_ftex(os.path.join(tpl, 'accessory_srm.ftex'), np.dstack([spec, rough, metal, one]), os.path.join(src, 'anillo_srm.ftex'))
    np.savez_compressed(os.path.join(outdir, 'preview_anillo.npz'), pos=M['pos'], nrm=M['nrm'], uv=M['uv'], faces=M['faces'],
                        bsm=bsm.astype(np.float16), rough=rough.astype(np.float16), wloc=bw[0], iloc=bi[0], top=top)

if __name__ == '__main__':
    main()
