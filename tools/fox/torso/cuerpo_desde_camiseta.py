# PES21 FX (03/12) - TORSO QUE SIGUE A LA CAMISETA: la piel del torso propio (cuerpo_a/b/c, ~10x mas vertices que la tela) se
# movia con pesos distintos a la camiseta que la cubre: al girar hombros / espalda la piel salia entre los vertices de la tela
# (franja de piel en la columna, manchas en el pecho bajo el collar). Aca cada vertice de piel tapado por la camiseta toma los
# pesos de la tela en el punto de la tela que tiene encima (punto mas cercano del triangulo, interpolado): piel y tela se mueven
# igual y la holgura de reposo se mantiene en cualquier pose. Cerca de los bordes de la tela (escote, mangas, ruedo) se mezcla
# de a poco con los pesos propios de la piel, para que el cuello y los brazos sigan unidos igual que antes.
# La camiseta queda ORIGINAL (cloth-mod y los collares usan sus pesos). Solo pesos: posiciones, normales, UV y caras iguales.
# Uso: python3 cuerpo_desde_camiseta.py <uniform nocloth #Win original> <carpeta cuerpo_x_N> <salida>
import sys, os, zlib, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..')]
from fmdl import Fmdl, meshes
from torso_pesos import write_mesh_weights
from scipy.spatial import cKDTree
FORMA = {"a": "shirt_out", "b": "shirt_in", "c": "shirt_out_tight"}
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def tela(path):
    F = Fmdl(path); nm = [b["name"] for b in F.bones]; P = []; T = []; W = []; off = 0
    for m in meshes(F):
        if m["pos"] is None or m.get("w") is None or m.get("faces") is None: continue
        P.append(m["pos"]); T.append(np.asarray(m["faces"]).reshape(-1, 3) + off); off += m["nvert"]
        for r in range(m["nvert"]):
            e = {}
            for j in range(4):
                if m["w"][r, j] > 0: e[nm[int(m["idx"][r, j])]] = e.get(nm[int(m["idx"][r, j])], 0.0) + float(m["w"][r, j])
            W.append(e)
    P = np.concatenate(P); T = np.concatenate(T)
    # soldar vertices repetidos (costuras UV / mallas) para hallar los bordes reales (escote, mangas, ruedo)
    _, uid = np.unique(np.round(P / 2e-4).astype(np.int64), axis=0, return_inverse=True); uid = uid.ravel()
    E = np.sort(uid[np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])], 1)
    Eu, cnt = np.unique(E, axis=0, return_counts=True); borde = np.zeros(uid.max() + 1, bool); borde[Eu[cnt == 1].ravel()] = True
    BP = P[np.isin(uid, np.where(borde)[0])]
    return P, T, W, BP
def punto_triangulo(p, a, b, c):
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = ab @ ap, ac @ ap
    if d1 <= 0 and d2 <= 0: return np.array([1, 0, 0.])
    bp = p - b; d3, d4 = ab @ bp, ac @ bp
    if d3 >= 0 and d4 <= d3: return np.array([0, 1, 0.])
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0: v = d1 / (d1 - d3); return np.array([1 - v, v, 0])
    cp = p - c; d5, d6 = ab @ cp, ac @ cp
    if d6 >= 0 and d5 <= d6: return np.array([0, 0, 1.])
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0: w = d2 / (d2 - d6); return np.array([1 - w, 0, w])
    va = d3 * d6 - d5 * d4
    if va <= 0 and (d4 - d3) >= 0 and (d5 - d6) >= 0: w = (d4 - d3) / ((d4 - d3) + (d5 - d6)); return np.array([0, 1 - w, w])
    den = 1 / (va + vb + vc); v = vb * den; w = vc * den; return np.array([1 - v - w, v, w])
def main(udir, cdir, out):
    os.makedirs(out, exist_ok=True); cache = {}
    for fn in sorted(os.listdir(cdir)):
        if not (fn.startswith("cuerpo_") and fn.endswith(".fmdl")): continue
        letra = fn[7]; pieza = FORMA[letra]
        if pieza not in cache:
            P, T, W, BP = tela(os.path.join(udir, pieza + ".fmdl"))
            C = P[T].mean(1); cache[pieza] = (P, T, W, cKDTree(C), cKDTree(BP))
        P, T, W, tc, tb = cache[pieza]
        src = os.path.join(cdir, fn); dst = os.path.join(out, fn); open(dst, "wb").write(open(src, "rb").read())
        F = Fmdl(src); nm = [b["name"] for b in F.bones]; ms = meshes(F); n_t = 0; perdida = []; dif = []
        for k in (1, 2, 3):
            m = ms[k]; gl = {g: i for i, g in enumerate(F.groups[m["group"]])}; loc = {nm[g]: i for g, i in gl.items()}
            w8 = np.round(m["w"] * 255).astype(int); i8 = np.array([[gl[int(x)] for x in row] for row in m["idx"]])
            _, cand = tc.query(m["pos"], k=12)
            db, _ = tb.query(m["pos"])
            for v in range(m["nvert"]):
                p = m["pos"][v]; best = None
                for t in cand[v]:
                    a, b, c = P[T[t]]; l = punto_triangulo(p, a, b, c); q = l @ np.array([a, b, c]); d = np.linalg.norm(p - q)
                    if best is None or d < best[0]: best = (d, t, l)
                d, t, l = best
                alfa = (1 - ss(0.025, 0.045, d)) * ss(0.015, 0.045, db[v])      # tapado por la tela y lejos de sus bordes
                if alfa < 0.01: continue
                tgt = {}
                for vi, lv in zip(T[t], l):
                    for bn, x in W[vi].items(): tgt[bn] = tgt.get(bn, 0.0) + x * lv
                s = sum(x for bn, x in tgt.items() if bn in loc); perdida.append(1 - s)
                if s < 0.6: continue
                old = {}
                for jx in range(4):
                    if m["w"][v, jx] > 0: bn = nm[int(m["idx"][v, jx])]; old[bn] = old.get(bn, 0.0) + float(m["w"][v, jx])
                new = {bn: (1 - alfa) * old.get(bn, 0.0) + alfa * tgt.get(bn, 0.0) / s for bn in set(old) | {b for b in tgt if b in loc}}
                top = sorted(new.items(), key=lambda z: -z[1])[:4]; tot = sum(x for _, x in top)
                qq = [int(round(255 * x / tot)) for _, x in top]; qq[0] += 255 - sum(qq)
                while len(top) < 4: top.append((top[0][0], 0.0)); qq.append(0)
                w8[v] = qq; i8[v] = [loc[bn] for bn, _ in top]; n_t += 1
                dif.append(sum(abs(tgt.get(x, 0) / s - dict(top).get(x, 0) / tot) for x in set(tgt) | dict(top).keys()))
            write_mesh_weights(dst, dst, k, w8.astype(np.uint8), i8.astype(np.uint8))
        chk = meshes(Fmdl(dst))
        for a0, b0 in zip(ms, chk):
            for key in ("pos", "faces", "uv", "nrm"):
                if a0.get(key) is not None: assert np.array_equal(a0[key], b0[key]), (fn, key)
        print("%-16s <- %-16s %6d vertices de piel con pesos de la tela | peso fuera del grupo medio %.3f | diferencia final con la tela %.3f | CRC %08X"
              % (fn, pieza, n_t, np.mean(perdida), np.mean(dif), zlib.crc32(open(dst, "rb").read())))
if __name__ == "__main__": main(sys.argv[1], sys.argv[2], sys.argv[3])
