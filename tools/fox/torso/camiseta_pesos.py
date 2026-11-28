# PES21 FX (28/11) - CAMISETA QUE SIGUE AL TORSO: en la espalda y el pecho altos (entre omoplatos, pecho alto) un tercio de la piel
# del torso se mueve con otros huesos que la camiseta (diferencia L1 de pesos > 0.5): al llevar los hombros adelante la piel
# atraviesa la tela (arquero de espaldas en la previa). Aca la tela toma, en esa zona, los pesos de la piel que tiene debajo
# (promedio de los 4 vertices de piel mas cercanos), mezclados con los suyos con una mascara suave: nada cambia en el cuello, la
# axila, la manga, los costados ni debajo de 1.20 m. Solo pesos (posiciones, normales, UV e indices de triangulos iguales):
# sirve sin shaders, con shaders y con la fisica de la ropa (cloth-mod toma la pose de la camiseta de estos pesos).
# Uso: python3 camiseta_pesos.py <carpeta uniform nocloth #Win> <carpeta con cuerpo_a/b/c_1.fmdl> <salida> [mezcla 0..1 = 0.8]
import sys, os, struct, zlib, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..')]
from fmdl import Fmdl, meshes
from torso_pesos import write_mesh_weights
from scipy.spatial import cKDTree
PIEZAS = {"shirt_out": "a", "shirt_in": "b", "shirt_out_tight": "c", "shirt_in_tight": "c"}   # "shirt" (modelo viejo, 15 huesos) no: le faltan los huesos de la piel de abajo y empeoraba
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def mascara(P, N):
    p = P.copy(); p[:, 0] = np.abs(p[:, 0])
    n = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    fb = ss(0.35, 0.75, np.abs(n[:, 2]))                                    # mira adelante o atras (no los costados)
    sA = (p - np.array([0.2631, 1.3704, 0.0195])) @ np.array([0.7611, -0.6432, -0.0839])
    arm = ss(-0.09, -0.035, sA)                                             # lejos del hombro / axila / manga
    w0 = p[:, 0]; w1 = p[:, 2] - 0.035; rho = np.maximum(np.hypot(w0, w1), 1e-5); c1 = w1 / rho
    c2 = 2 * c1 * c1 - 1; c3 = (4 * c1 * c1 - 3) * c1; c4 = 2 * c2 * c2 - 1
    rr = 0.07043 - 0.00015 * c1 - 0.01002 * c2 + 0.00154 * c3 + 0.00102 * c4
    yy = 1.53524 - 0.01994 * c1 - 0.01021 * c2 + 0.00642 * c3 - 0.00158 * c4
    dn = np.hypot(np.maximum(rho - rr, 0), np.minimum(p[:, 1] - yy, 0))     # distancia al anillo del cuello
    neck = 1 - ss(0.03, 0.06, dn)                                           # el escote / cuello queda igual
    return fb * (1 - arm) * (1 - neck) * ss(1.20, 1.28, p[:, 1])
def piel(path):
    F = Fmdl(path); nm = [b["name"] for b in F.bones]; ms = meshes(F); P = []; W = []
    for k in (1, 2, 3):
        m = ms[k]; P.append(m["pos"])
        for r in range(m["nvert"]):
            e = {}
            for j in range(4):
                if m["w"][r, j] > 0: e[nm[int(m["idx"][r, j])]] = e.get(nm[int(m["idx"][r, j])], 0.0) + float(m["w"][r, j])
            W.append(e)
    return np.concatenate(P), W
def main(udir, cdir, out, mix=0.8):
    os.makedirs(out, exist_ok=True); cache = {}
    for pieza, letra in PIEZAS.items():
        src = os.path.join(udir, pieza + ".fmdl")
        if not os.path.exists(src): print("falta", src); continue
        if letra not in cache:
            SP, SW = piel(os.path.join(cdir, "cuerpo_%s_1.fmdl" % letra)); cache[letra] = (cKDTree(SP), SW)
        tree, SW = cache[letra]
        dst = os.path.join(out, pieza + ".fmdl"); open(dst, "wb").write(open(src, "rb").read())
        F = Fmdl(src); nm = [b["name"] for b in F.bones]; ms = meshes(F); tocados = 0; antes = despues = 0.0; nz = 0
        for k, m in enumerate(ms):
            if m.get("w") is None or m["nrm"] is None: continue
            grupo = [nm[g] for g in F.groups[m["group"]]]; loc = {b: i for i, b in enumerate(grupo)}
            a = mascara(m["pos"], m["nrm"][:, :3]) * mix
            d, j = tree.query(m["pos"], k=4, distance_upper_bound=0.04)
            w8 = np.round(m["w"] * 255).astype(int); i8 = np.zeros((m["nvert"], 4), int)
            gl = {g: i for i, g in enumerate(F.groups[m["group"]])}
            for v in range(m["nvert"]): i8[v] = [gl[int(x)] for x in m["idx"][v]]
            for v in np.where(a > 0.01)[0]:
                ok = np.isfinite(d[v])
                if not ok.any(): continue
                tgt = {}; ws = 1.0 / np.maximum(d[v][ok], 0.002)
                for jj, wv in zip(j[v][ok], ws / ws.sum()):
                    for b, x in SW[jj].items():
                        if b in loc: tgt[b] = tgt.get(b, 0.0) + x * wv     # solo huesos que la malla de la tela ya tiene
                s = sum(tgt.values())
                if s < 0.5: continue                                         # la piel de abajo usa huesos que la tela no tiene
                old = {}
                for jx in range(4):
                    if m["w"][v, jx] > 0: b = nm[int(m["idx"][v, jx])]; old[b] = old.get(b, 0.0) + float(m["w"][v, jx])
                new = {b: (1 - a[v]) * old.get(b, 0.0) + a[v] * tgt.get(b, 0.0) / s for b in set(old) | set(tgt)}
                top = sorted(new.items(), key=lambda t: -t[1])[:4]; tot = sum(x for _, x in top)
                q = [int(round(255 * x / tot)) for _, x in top]; q[0] += 255 - sum(q)
                while len(top) < 4: top.append((top[0][0], 0.0)); q.append(0)
                w8[v] = q; i8[v] = [loc[b] for b, _ in top]; tocados += 1
                l1 = lambda A, B: sum(abs(A.get(x, 0) - B.get(x, 0)) for x in set(A) | set(B))
                antes += l1(old, tgt); despues += l1({b: x / tot for b, x in top}, {b: x / s for b, x in tgt.items()}); nz += 1
            write_mesh_weights(dst, dst, k, w8.astype(np.uint8), i8.astype(np.uint8))
        chk = meshes(Fmdl(dst))
        for a0, b0 in zip(ms, chk):
            for key in ("pos", "faces", "uv"):
                if a0.get(key) is not None: assert np.array_equal(a0[key], b0[key]), (pieza, key)
        print("%-16s %4d vertices con pesos nuevos, diferencia con la piel media %.3f -> %.3f | %d B CRC %08X" % (pieza, tocados, antes / max(nz, 1), despues / max(nz, 1), os.path.getsize(dst), zlib.crc32(open(dst, "rb").read())))
if __name__ == "__main__": main(sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 0.8)
