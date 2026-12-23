# escribe thigh_{short,middle,long}.fmdl con la pierna nueva (malla 0 piel, malla 1 dirt) sobre el fmdl vivo de Konami
import sys, os, types, struct, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import caras
sys.modules['make_fpk_sin_short'] = types.SimpleNamespace(entries=None)
sys.path.insert(0, '/home/user/w'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox')
import subdividir_publico as SP
from fmdl import Fmdl
import fmdl as FM
from geom import closest_on_tris, vnormals, tangents, weld_index
from pesos import transfer
from uvs import layout
FPK = '/home/user/w/piernas/fpk/'
# (19/12, Agustin: "deberias hacer el modelo de toda la pierna hasta el junte con el botin y despues colocar la media sobre") los
# tres largos llevan la pierna ENTERA (0.12 .. 0.95); la media va encima. Antes: 0.322 / 0.489 / 0.581.
Y_BOT = 0.12
CUT = {'short': Y_BOT, 'middle': Y_BOT, 'long': Y_BOT}
# la DLL reconoce cada malla por su cantidad de indices: 65280 es la boca; triangulos degenerados al final -> 65283 / 65292 / 65295
PAD = {'short': 1, 'middle': 4, 'long': 5}
SOCK_TOP = {'short': 0.300, 'middle': 0.480, 'long': 0.625}   # (21/12 07:48, Agustin eligio en la imagen de opciones: corta 1, normal 4, larga 7 = 19 / 37 / 52 cm sobre el tobillo; antes 0.350 / 0.512 / 0.588)
#   # (19/12 noche) normal 2.6 cm mas abajo, larga 3.9 cm mas corta
DIRT_TOP = 0.76
Y0_LEG = Y_BOT - 0.006
def full_legs(op):
    L = np.load('pierna_%s_l.npz' % op); R = np.load('pierna_%s_r.npz' % op)
    return L, R
def leg_parts(op):
    L, R = full_legs(op)
    PL = L['V'].reshape(*L['shp'], 3); PR = R['V'].reshape(*R['shp'], 3)
    k0 = np.argmax(L['y'] >= Y0_LEG)                   # la UV de la piel arranca en el anillo mas bajo de la pierna corta
    # (21/12) la forma nueva (anatomia.py) conserva la UV de la v10: las texturas horneadas siguen valiendo. pierna_B_?_v10.npz = salida
    # de malla.py antes de anatomia.py
    if os.path.exists('pierna_B_l_v10.npz') and os.environ.get('UV_NUEVA', '0') != '1':
        L0 = np.load('pierna_B_l_v10.npz'); R0 = np.load('pierna_B_r_v10.npz')
        uvL, uvR, sc = layout(L0['V'].reshape(*L0['shp'], 3)[k0:], R0['V'].reshape(*R0['shp'], 3)[k0:])
    else: uvL, uvR, sc = layout(PL[k0:], PR[k0:])
    pad = lambda uv: np.concatenate([np.repeat(uv[:1], k0, 0), uv])
    uvL, uvR = pad(uvL), pad(uvR)
    return [(PL, uvL, L), (PR, uvR, R)], sc
def assemble(op, length):
    parts, sc = leg_parts(op)
    V = []; UV = []; F = []; RING = []; o = 0
    for P, uv, D in parts:
        nr, W = P.shape[:2]; ys = D['y']
        keep = np.where(ys >= CUT[length] - 0.006)[0]; i0 = keep[0]
        Pk = P[i0:].reshape(-1, 3); uvk = uv[i0:].reshape(-1, 2)
        Fk = D['F'] - i0 * W; Fk = Fk[(Fk >= 0).all(1)]
        V.append(Pk); UV.append(uvk); F.append(Fk + o); RING.append(np.repeat(ys[i0:], W)); o += len(Pk)
    return np.concatenate(V), np.concatenate(UV), np.concatenate(F), np.concatenate(RING)
def fill_streams(M, nv, attrs):
    """attrs: {usage: array} -> streams nuevos con el mismo formato que la malla M"""
    st = [dict(bidx=s['bidx'], stride=s['stride'], moff=s['moff'], raw=np.zeros((nv, s['stride']), np.uint8)) for s in M['streams']]
    for vf in M['vfs']:
        u = vf['usage']
        if u not in attrs: raise SystemExit('falta atributo %d' % u)
        enc = SP.encode(vf, attrs[u]); sz = SP.SIZE[vf['fmt']]
        st[vf['s']]['raw'][:, vf['voff']:vf['voff'] + sz] = enc
    return st
def build_fmdl(op, length):
    src = FPK + 'thigh_%s.fmdl' % length
    F0 = Fmdl(src); M0 = SP.read_mesh(F0, 0); M1 = SP.read_mesh(F0, 1)
    V, UV, Fc, ys = assemble(op, length)
    weld = weld_index(V)
    N = vnormals(V, Fc, weld); T, tw = tangents(V, Fc, UV, N); tw = -tw  # (15/12) signo de la binormal como Fox: las mallas de Konami guardan w = -(el de tangents()); con el signo al reves el relieve sale invertido en v en el juego
    # tangente soldada en la costura (promedio) para que no se vea el corte
    TT = np.zeros_like(T); np.add.at(TT, weld, T); T2 = TT[weld]; T2 -= N * (T2 * N).sum(1, keepdims=True); T2 /= np.linalg.norm(T2, axis=1, keepdims=True) + 1e-12
    bi, bw, _ = transfer(V)
    attrs0 = {0: V, 2: np.concatenate([N, np.zeros((len(V), 1))], 1), 14: np.concatenate([T2, tw[:, None]], 1),
              1: bw.astype(np.float64), 7: bi.astype(np.float64), 8: np.column_stack([UV[:, 0], UV[:, 1]])}
    # dirt: misma superficie, triangulos con todos los vertices bajo DIRT_TOP, UV del dirt de Konami
    md = FM.meshes(F0)[1]
    ft = (V[Fc][:, :, 1] <= DIRT_TOP).all(1); Fd = Fc[ft]; used = np.unique(Fd); remap = -np.ones(len(V), int); remap[used] = np.arange(len(used))
    Vd = V[used]; Fd2 = remap[Fd]
    t, b, dist = closest_on_tris(Vd, md['pos'], md['faces'])
    uvd = (md['uv'][md['faces'][t]] * b[:, :, None]).sum(1)
    # (22/12, revisar_mallas.py) las tangentes de la capa de barro son de SU UV: copiaba las de la piel y en una pierna quedaban al reves
    Td, twd = tangents(Vd, Fd2, uvd, attrs0[2][used][:, :3])
    attrs1 = {0: Vd, 2: attrs0[2][used], 14: np.concatenate([Td, -twd[:, None]], 1), 1: attrs0[1][used], 7: attrs0[7][used], 8: uvd}
    # la DLL reconoce cada malla por su cantidad de indices: 65280 (muslo corto) es la de la boca (mouth.fmdl) -> 1 triangulo degenerado
    Fc = np.concatenate([Fc, np.repeat(Fc[:1, [0, 0, 0]], PAD[length], 0)])
    new = {0: (len(V), Fc, fill_streams(M0, len(V), attrs0)), 1: (len(Vd), Fd2, fill_streams(M1, len(Vd), attrs1))}
    out = SP.rebuild(F0, new)
    info = dict(nv=len(V), ni=len(Fc) * 3, nvd=len(Vd), nid=len(Fd2) * 3, dirt_dist_mm=float(np.percentile(dist * 1000, 95)))
    return out, info
if __name__ == '__main__':
    op = sys.argv[1] if len(sys.argv) > 1 else 'B'; od = sys.argv[2] if len(sys.argv) > 2 else 'out_' + op
    os.makedirs(od, exist_ok=True)
    for ln in ('short', 'middle', 'long'):
        b, info = build_fmdl(op, ln)
        open(os.path.join(od, 'thigh_%s.fmdl' % ln), 'wb').write(b); print(ln, info)
        print('  caras al derecho (sentido Konami):', caras.arreglar_archivo(os.path.join(od, 'thigh_%s.fmdl' % ln)))
