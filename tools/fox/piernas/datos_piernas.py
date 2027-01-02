# datos por vertice de las piernas nuevas para los shaders del mod (los enlaza la DLL por la cantidad de indices de cada malla):
#   pes_var_thigh2_<largo>[_dirt|_classic].dds (t127, 10 filas como pes_var_*: 0 reposo = posicion EXACTA del fmdl nuevo; 1..3 A
#     escaneo real = "robusto" (desplazamiento, normal, tangente), 4..6 C tension = "atletico", 7..9 base = B sin cambio)
#   pes_limb_thigh2_<largo>[_classic].dds (t126, 2 filas como pes_limb_thigh_*: 0 cabecera (tipo 4 = pierna nueva, 5 = classic
#     nueva), 1 por vertice isquios / pantorrilla / cuadriceps llevados desde los de Konami por el punto mas cercano)
import sys, os, struct, numpy as np
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox')
from fmdl import Fmdl, meshes
import exportar
from exportar import assemble
from classic import CUT_C
from geom import vnormals, tangents, weld_index, closest_on_tris
from scipy.spatial import cKDTree
from ejes import live
TEX = '/home/user/Pes_GraphicalUpgrade/package/PES21FX/textures/'
def rd(p):
    b = open(p, 'rb').read(); h, w = struct.unpack_from('<II', b, 12)
    return b[:148], np.frombuffer(b, np.float32, count=h * w * 4, offset=148).reshape(h, w, 4).copy()
def wr(p, hdr, D):
    h = bytearray(hdr); struct.pack_into('<I', h, 12, D.shape[0]); struct.pack_into('<I', h, 16, D.shape[1]); struct.pack_into('<I', h, 20, D.shape[1] * 16)
    open(p, 'wb').write(bytes(h) + np.ascontiguousarray(D, np.float32).tobytes())
def frame_of(V, F, UV):
    weld = weld_index(V); N = vnormals(V, F, weld); T, tw = tangents(V, F, UV, N)
    TT = np.zeros_like(T); np.add.at(TT, weld, T); T2 = TT[weld]; T2 -= N * (T2 * N).sum(1, keepdims=True); T2 /= np.linalg.norm(T2, axis=1, keepdims=True) + 1e-12
    return N, T2
def orientar(N, Nref):
    """(02/01/2027 vcc50i) ERROR PROPIO: la pierna izquierda es el espejo de la derecha y sus triangulos quedan con el orden al reves, asi que
    frame_of daba ahi el normal hacia ADENTRO. Los normales de A y C (filas 2 y 5 de pes_var_thigh2_*) salieron invertidos en toda la pierna
    izquierda: PesVariantMorph mezcla n = lerp(base, variante, |fisico|), o sea que pasando la mitad del fisico o de la tension la luz de esa
    pierna quedaba dada vuelta y el empuje del musculo (que va por el normal) iba hacia adentro. El normal se orienta con el del modelo."""
    c = (N * Nref).sum(1); assert np.abs(c).min() > 0.5, ('normal de la variante casi perpendicular al del modelo', float(np.abs(c).min()))
    return N * np.sign(c)[:, None]
def shapes(length, classic):
    old = dict(exportar.CUT)
    if classic: exportar.CUT[length] = CUT_C[length]
    try:
        VB, UV, F, _ = assemble('B', length); VA = assemble('A', length)[0]; VC = assemble('C', length)[0]
    finally: exportar.CUT.update(old)
    return VB, VA, VC, UV, F
def main(od='out_B'):
    os.makedirs(os.path.join(od, 'textures'), exist_ok=True); rep = []
    hv, _ = rd(TEX + 'pes_var_arm_u.dds')
    for length in ('short', 'middle', 'long'):
        for classic in (False, True):
            suf = length + ('_classic' if classic else '')
            M = meshes(Fmdl(os.path.join(od, 'thigh_%s.fmdl' % suf)))
            VB, VA, VC, UV, F = shapes(length, classic)
            P0 = M[0]['pos'].astype(np.float64)
            err = np.abs(P0 - VB).max(); assert err < 1e-5, (suf, err)
            NB = M[0]['nrm'][:, :3].astype(np.float64); TB = M[0]['tan'][:, :3].astype(np.float64)
            NA, TA = frame_of(VA, F, UV); NC, TC = frame_of(VC, F, UV)
            NA, NC = orientar(NA, NB), orientar(NC, NB)   # (02/01/2027) ver orientar: la izquierda salia al reves
            def var_rows(idx, Prest):
                O = np.zeros((10, len(idx), 4), np.float32); O[0, :, :3] = Prest
                O[1, :, :3] = VA[idx] - VB[idx]; O[2, :, :3] = NA[idx]; O[3, :, :3] = TA[idx]
                O[4, :, :3] = VC[idx] - VB[idx]; O[5, :, :3] = NC[idx]; O[6, :, :3] = TC[idx]
                O[8, :, :3] = NB[idx]; O[9, :, :3] = TB[idx]
                return O
            if not classic:
                # (21/12) bajo la media la pierna queda en la forma base B: las medias nuevas visten esa forma (medias.py), no la mas
                # grande de las tres. Las variantes A / C se apagan igual que la tension (entre 3.5 y 0.5 cm bajo el borde de la media).
                tv = np.clip((VB[:, 1] - (exportar.SOCK_TOP[length] - 0.035)) / 0.030, 0, 1); tv = (tv * tv * (3 - 2 * tv))[:, None]
                VA = VB + (VA - VB) * tv; VC = VB + (VC - VB) * tv
                mez = lambda X, B_: (lambda Z: Z / (np.linalg.norm(Z, axis=1, keepdims=True) + 1e-12))(B_ + (X - B_) * tv)
                NA, TA, NC, TC = mez(NA, NB), mez(TA, TB), mez(NC, NB), mez(TC, TB)
            wr(os.path.join(od, 'textures', 'pes_var_thigh2_%s.dds' % suf), hv, var_rows(np.arange(len(VB)), M[0]['pos']))
            dA = np.linalg.norm(VA - VB, axis=1) * 1000; dC = np.linalg.norm(VC - VB, axis=1) * 1000
            rep.append('%-14s piel %5d v  A p95 %.1f max %.1f mm  C p95 %.1f max %.1f mm' % (suf, len(VB), np.percentile(dA, 95), dA.max(), np.percentile(dC, 95), dC.max()))
            if not classic and len(M) > 1:           # dirt: los mismos vertices de la piel (misma posicion)
                Pd = M[1]['pos'].astype(np.float64); dd, ii = cKDTree(VB).query(Pd); assert dd.max() < 1e-6, dd.max()
                wr(os.path.join(od, 'textures', 'pes_var_thigh2_%s_dirt.dds' % suf), hv, var_rows(ii, M[1]['pos']))
                rep.append('%-14s dirt %5d v' % (suf, len(Pd)))
            # musculos con textura (t126): cabecera de Konami + pesos por vertice por el punto mas cercano
            hl, L = rd(TEX + 'pes_limb_thigh_%s.dds' % suf); lv = live('thigh_%s' % suf)
            assert L.shape[1] == len(lv['pos']), (suf, L.shape, len(lv['pos']))
            t, b, d = closest_on_tris(VB, lv['pos'].astype(np.float64), lv['faces'])
            Lo = np.zeros((2, len(VB), 4), np.float32); Lo[0, :8] = L[0, :8]
            Lo[0, 0, 0] = 5.0 if L[0, 0, 0] > 2.5 else 4.0          # 2 -> 4, 3 (sin sk_leg) -> 5: pierna nueva (forma C con la tension)
            Lo[0, 0, 2] = len(VB)
            Lo[0, 0, 3] = exportar.SOCK_TOP[length]   # (21/12) alto del borde de la media: lo lee el shader del padre (pes_limbs PesLegUnderSock) para apagar bulto e inercia bajo la media
            Lo[1] = (L[1][lv['faces'][t]] * b[:, :, None]).sum(1)
            if os.environ.get('PESOS_KONAMI', '0') != '1':
                # (19/12 noche, Agustin: "la tension deberia tensar mas partes y de una manera mas creible") MEDIDO: los pesos llevados
                # desde la pierna corta de Konami no tenian pantorrilla debajo de y 0.35 ni grupo para la canilla o la cara de adentro
                # del muslo. Ahora salen de la anatomia (pesos_musculo.py): x isquios, y pantorrilla, z cuadriceps, w canilla / aductores
                import pesos_musculo as PM
                RC_, ys_ = PM.cargar_anillos('.'); yv_, ph_ = PM.y_phi(VB, RC_, ys_); Lo[1] = PM.pesos(yv_, ph_)
            if not classic:
                # (19/12) pierna entera: bajo la media no hay tension ni bulto (la media no se deforma con el musculo y la piel
                # la atravesaria); se apaga entre 3.5 y 0.5 cm por debajo del borde de la media de ese largo
                top = exportar.SOCK_TOP[length]; yv = VB[:, 1]
                tm = np.clip((yv - (top - 0.035)) / 0.030, 0, 1); Lo[1, :, :4] *= (tm * tm * (3 - 2 * tm))[:, None]
            wr(os.path.join(od, 'textures', 'pes_limb_thigh2_%s.dds' % suf), hl, Lo)
            rep.append('%-14s t126 tipo %d (Konami %d), pesos desde %.1f mm (p95)' % (suf, Lo[0, 0, 0], L[0, 0, 0], np.percentile(d * 1000, 95)))
    print('\n'.join(rep)); return rep
if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'out_B')
