# (24/12 vcc50i, Agustin: "en algunos botines tambien se ve como la media atraviesa el botin", "pensa que hay botines propios de
# facemakers que tienen distintas formas", "me gustaba la forma") TOBILLO DE LAS MEDIAS NUEVAS COMO LO ESPERAN LOS BOTINES.
# Todos los botines (los de Konami y los de facemakers) estan hechos alrededor de la media de Konami: de su ancho en el cuello del
# botin y de como se dobla con el pie. Las medias nuevas (medias.py) tenian dos diferencias ahi:
#   1. pesos: desde el 20/12 seguian a la canilla hasta y 0.125 y al pie recien por debajo (la de Konami sigue al pie 76 % a y 0.12,
#      53 % a 0.14, 33 % a 0.165 y 6 % a 0.20). El botin va rigido al pie: al mover el tobillo la media se cruzaba con el cuello.
#   2. ancho: entre y 0.085 y 0.13 eran 2 a 7 mm mas anchas que la de Konami.
# Aca NO se rehace la media: se toma la ya entregada y
#   - se le ponen los pesos de la media NORMAL de Konami (por el punto mas cercano) por debajo de y 0.17, mezclados hasta 0.21;
#   - por debajo de y 0.125 (lo que queda dentro del botin) se achica solo lo que sobra respecto de la de Konami, mezclado hasta 0.15.
# De 0.15 para arriba no cambia ningun vertice (la forma que eligio Agustin). Normales rehechas; tangentes re-ortogonalizadas.
# La piel de la pierna entera queda debajo y sigue solo a la canilla: sus triangulos por debajo de y 0.205 se anulan con
# pierna_sin_tobillo.py (si no, al doblar el pie atravesaria la media, que fue el motivo del cambio del 20/12).
# Uso: python3 tobillo_pie.py <media nueva.fmdl> <socks_middle.fmdl de Konami> <salida.fmdl>
import sys, os, zlib, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI); sys.path.insert(0, os.path.dirname(AQUI))
import trimesh
from exportar import SP, fill_streams
from fmdl import Fmdl, meshes
from geom import closest_on_tris, vnormals, weld_index
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
TOB = np.array([0.194, 0.107, 0.041])          # articulacion del tobillo izquierdo en la pose de las mallas (body.skl)
Y_PESO = (0.17, 0.21); Y_ANCHO = (0.125, 0.15)
def nombres(f, m): return [f.bones[j]['name'] for j in f.groups[m['group']]]
def main(src, kon, dst):
    F0 = Fmdl(src); M0 = SP.read_mesh(F0, 0); m = meshes(F0)[0]; hb = nombres(F0, m)
    FK = Fmdl(kon); k = meshes(FK)[0]; hk = [b['name'] for b in FK.bones]      # meshes() da el id de hueso del modelo
    P = m['pos'].astype(np.float64); Fc = np.asarray(m['faces']).astype(np.int64); KP = k['pos'].astype(np.float64); KF = np.asarray(k['faces']).astype(np.int64)
    attrs = {vf['usage']: SP.decode(vf, SP.get_attr(M0, vf)) for vf in M0['vfs']}
    W0 = np.asarray(attrs[1], float); I0 = np.asarray(attrs[7]).astype(int); esc = 255.0 if W0.sum(1).max() > 1.5 else 1.0
    # pesos completos (vertice x hueso) de la nueva y de la de Konami, en los huesos de la nueva
    nb = len(hb); WN = np.zeros((len(P), nb)); np.add.at(WN, (np.arange(len(P))[:, None], I0), W0 / esc); WN /= WN.sum(1, keepdims=True)
    kw = np.asarray(k['w'], float); kw /= kw.sum(1, keepdims=True); WK = np.zeros((len(KP), nb))
    falta = sorted({hk[i] for i in np.unique(np.asarray(k['idx'])[(kw > 0) & (KP[:, 1:2] < Y_PESO[1] + 0.03)]) if hk[i] not in hb}); assert not falta, ('huesos de Konami que la media nueva no tiene', falta)
    for c in range(4): np.add.at(WK, (np.arange(len(KP)), [hb.index(hk[i]) if hk[i] in hb else 0 for i in np.asarray(k['idx'])[:, c]]), kw[:, c])
    Pn = P.copy(); Wn = WN.copy(); rep = []
    for sg in (1.0, -1.0):
        sel = np.where((P[:, 0] * sg > 0) & (P[:, 1] < Y_PESO[1]))[0]; kf = KF[(KP[KF][:, :, 0] * sg > 0).all(1)]
        t, b, d = closest_on_tris(P[sel], KP, kf); wk = (WK[kf[t]] * b[:, :, None]).sum(1)
        a = (1 - ss(Y_PESO[0], Y_PESO[1], P[sel, 1]))[:, None]; Wn[sel] = a * wk + (1 - a) * WN[sel]
        # ancho: rayo horizontal desde el eje del tobillo; solo se achica lo que pasa a la de Konami
        s2 = np.where((P[:, 0] * sg > 0) & (P[:, 1] < Y_ANCHO[1]))[0]; q = P[s2]
        cen = np.stack([np.full(len(q), TOB[0] * sg), q[:, 1], np.full(len(q), TOB[2])], 1); dr = q - cen; rq = np.linalg.norm(dr, axis=1); dr /= rq[:, None]
        KM = trimesh.Trimesh(KP, kf, process=False); loc, ir, _ = KM.ray.intersects_location(cen, dr, multiple_hits=True); rk = np.full(len(q), np.nan)
        for l_, i_ in zip(loc, ir):
            rr = np.linalg.norm(l_ - cen[i_]); rk[i_] = rr if np.isnan(rk[i_]) else max(rk[i_], rr)
        sob = np.where(np.isfinite(rk), np.maximum(rq - rk, 0.0), 0.0) * (1 - ss(Y_ANCHO[0], Y_ANCHO[1], q[:, 1]))
        Pn[s2] = q - dr * sob[:, None]
        rep.append('lado %s: pesos en %d v, achicados %d v (max %.1f mm)' % ('izq' if sg > 0 else 'der', len(sel), int((sob > 1e-5).sum()), sob.max() * 1000))
    assert np.abs(Pn - P)[P[:, 1] >= Y_ANCHO[1]].max() == 0.0
    # 4 pesos mas grandes, a 255
    order = np.argsort(-Wn, 1)[:, :4]; ww = np.take_along_axis(Wn, order, 1); ww /= ww.sum(1, keepdims=True)
    qw = np.floor(ww * 255).astype(int); qw[:, 0] += 255 - qw.sum(1); order = np.where(qw > 0, order, 0)
    cambia = P[:, 1] < Y_PESO[1]
    I1 = I0.copy(); W1 = np.round(W0 / esc * 255).astype(int); I1[cambia] = order[cambia]; W1[cambia] = qw[cambia]
    weld = weld_index(Pn); N = vnormals(Pn, Fc, weld); N0 = np.asarray(attrs[2], float)[:, :3]
    if (N * N0).sum(1).mean() < 0: N = -N
    mal = np.linalg.norm(N, axis=1) < 0.5; N[mal] = N0[mal]
    mov = np.linalg.norm(Pn - P, axis=1) > 1e-7; Nf = N0.copy(); Nf[mov] = N[mov]      # solo donde se movio algo
    T0 = np.asarray(attrs[14], float); T = T0[:, :3] - Nf * (T0[:, :3] * Nf).sum(1, keepdims=True); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-12
    attrs[0] = Pn; attrs[2] = np.concatenate([Nf, np.asarray(attrs[2], float)[:, 3:]], 1); attrs[14] = np.concatenate([T, T0[:, 3:]], 1)
    attrs[1] = W1.astype(float) * (esc / 255.0); attrs[7] = I1.astype(float)
    out = SP.rebuild(F0, {0: (len(Pn), Fc, fill_streams(M0, len(Pn), attrs))}); open(dst, 'wb').write(out)
    a = meshes(Fmdl(dst))[0]
    assert len(a['faces']) == len(m['faces']) and len(a['pos']) == len(P) and np.abs(a['uv'] - m['uv']).max() < 1e-6
    assert np.abs(a['pos'] - P)[P[:, 1] >= Y_ANCHO[1] + 0.001].max() < 2e-5, 'se movio algo por encima del botin'
    print('%s %08X -> %s %08X  %d v %d indices  %s' % (os.path.basename(src), zlib.crc32(open(src, 'rb').read()), os.path.basename(dst), zlib.crc32(out), len(P), len(Fc) * 3, ' | '.join(rep)))
if __name__ == '__main__': main(*sys.argv[1:4])
