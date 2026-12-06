# PES21 FX (03/12) - PESOS DE KONAMI en el torso propio: Agustin: "deberia usar los pesos del torso original de Konami".
# Copia tal cual los pesos e indices de hueso de las mallas 1-3 de pants_out_sub / pants_in_sub / pants_out_sub_tight (misma
# topologia y mismos grupos de huesos) a cuerpo_a / b / c_N. Deshace el alisado de torso_pesos.py (16/11). Forma y UV iguales.
# Uso: python3 cuerpo_pesos_konami.py <carpeta pants_*_sub.fmdl> <carpeta cuerpo_x_N> <salida>
import sys, os, zlib, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '..')]
from fmdl import Fmdl, meshes
from torso_pesos import write_mesh_weights
FUENTE = {"a": "pants_out_sub", "b": "pants_in_sub", "c": "pants_out_sub_tight"}
def main(kdir, cdir, out):
    os.makedirs(out, exist_ok=True)
    for fn in sorted(os.listdir(cdir)):
        if not (fn.startswith("cuerpo_") and fn.endswith(".fmdl")): continue
        K = Fmdl(os.path.join(kdir, FUENTE[fn[7]] + ".fmdl")); mk = meshes(K)
        src = os.path.join(cdir, fn); dst = os.path.join(out, fn); open(dst, "wb").write(open(src, "rb").read())
        C = Fmdl(src); mc = meshes(C); n = 0
        for k in (1, 2, 3):
            a, b = mk[k], mc[k]
            assert a["nvert"] == b["nvert"] and [K.bones[g]["name"] for g in K.groups[a["group"]]] == [C.bones[g]["name"] for g in C.groups[b["group"]]]
            assert np.abs(a["pos"] - b["pos"]).max() < 0.01
            gl = {g: i for i, g in enumerate(K.groups[a["group"]])}
            i8 = np.array([[gl[int(x)] for x in r] for r in a["idx"]], np.uint8); w8 = np.round(a["w"] * 255).astype(np.uint8)
            n += int(((np.abs(a["w"] - b["w"]).sum(1) > 1e-3) | (a["idx"] != b["idx"]).any(1)).sum())
            write_mesh_weights(dst, dst, k, w8, i8)
        chk = meshes(Fmdl(dst))
        for k, (x, y) in enumerate(zip(mc, chk)):
            for key in ("pos", "faces", "uv", "nrm"):
                if x.get(key) is not None: assert np.array_equal(x[key], y[key])
            if k in (1, 2, 3): assert np.abs(y["w"] - mk[k]["w"]).max() < 1e-6 and np.array_equal(y["idx"], mk[k]["idx"])
        print("%s <- %s: %d vertices vuelven a los pesos de Konami | CRC %08X" % (fn, FUENTE[fn[7]], n, zlib.crc32(open(dst, "rb").read())))
if __name__ == "__main__": main(*sys.argv[1:4])
