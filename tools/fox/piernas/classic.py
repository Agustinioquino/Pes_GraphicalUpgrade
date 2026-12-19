# thigh_{short,middle,long}_classic.fmdl con la pierna nueva: usan las MISMAS texturas que las normales (thigh_N_bsm, thigh_nrm /
# srm / trm), asi que tienen que tener la UV nueva. Misma superficie que la pierna nueva B, cortada abajo donde corta la classic de
# Konami; una sola malla (Konami no les pone dirt); pesos desde la classic viva (sus huesos: sin sk_leg).
# La cantidad de indices se corre (triangulos degenerados al final) para que la DLL no la confunda con la normal.
import sys, os, numpy as np
import caras
from exportar import assemble, fill_streams, SP, FPK, Fmdl
from geom import vnormals, tangents, weld_index
from pesos import transfer
from ejes import live
CUT_C = {'short': 0.322, 'middle': 0.476, 'long': 0.596}
def build(length, pad_tris):
    src = FPK + 'thigh_%s_classic.fmdl' % length
    F0 = Fmdl(src); M0 = SP.read_mesh(F0, 0)
    import exportar
    old = dict(exportar.CUT); exportar.CUT[length] = CUT_C[length]
    try: V, UV, Fc, ys = assemble('B', length)
    finally: exportar.CUT.update(old)
    weld = weld_index(V); N = vnormals(V, Fc, weld); T, tw = tangents(V, Fc, UV, N); tw = -tw  # (15/12) signo de la binormal como Fox: las mallas de Konami guardan w = -(el de tangents()); con el signo al reves el relieve sale invertido en v en el juego
    TT = np.zeros_like(T); np.add.at(TT, weld, T); T2 = TT[weld]; T2 -= N * (T2 * N).sum(1, keepdims=True); T2 /= np.linalg.norm(T2, axis=1, keepdims=True) + 1e-12
    bi, bw, d = transfer(V, live('thigh_%s_classic' % length))
    if pad_tris: Fc = np.concatenate([Fc, np.repeat(Fc[:1, [0, 0, 0]], pad_tris, 0)])   # degenerados: no dibujan nada
    attrs = {0: V, 2: np.concatenate([N, np.zeros((len(V), 1))], 1), 14: np.concatenate([T2, tw[:, None]], 1), 1: bw.astype(float), 7: bi.astype(float), 8: UV}
    for vf in M0['vfs']:                       # color de vertice (solo la long classic lo tiene): del punto mas cercano de la viva
        if vf['usage'] == 3:
            from geom import closest_on_tris
            lv = live('thigh_%s_classic' % length); c = SP.decode(vf, SP.get_attr(M0, vf))
            t, b, _ = closest_on_tris(V, lv['pos'], lv['faces']); attrs[3] = (c[lv['faces'][t]] * b[:, :, None]).sum(1)
    out = SP.rebuild(F0, {0: (len(V), Fc, fill_streams(M0, len(V), attrs))})
    return out, dict(nv=len(V), ni=len(Fc) * 3, dist_pesos_mm=np.percentile(d * 1000, [50, 95]).round(1).tolist())
if __name__ == '__main__':
    od = sys.argv[1] if len(sys.argv) > 1 else 'out_B'
    for ln in ('short', 'middle', 'long'):
        b, info = build(ln, 3 if ln == 'short' else 2)   # corta: 65289 (65283 / 65286 son el muslo corto y la media alta)
        open(os.path.join(od, 'thigh_%s_classic.fmdl' % ln), 'wb').write(b); print(ln, info)
        print('  caras al derecho (sentido Konami):', caras.arreglar_archivo(os.path.join(od, 'thigh_%s_classic.fmdl' % ln)))
