# LUZ DE CINE (24/12 tc7k1c, Agustin: "nuevas implementaciones") paso 1: la malla de piel de una cara del juego a un .npz que lee Blender.
# Uso: python exportar_cara.py face.fpk salida.npz [mallas de hair_high.fmdl que tapan luz, ej. 1]
import os
import struct
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fox"))
import fmdl  # noqa: E402
import fpk_edit  # noqa: E402


def mallas(blob):
    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, "m.fmdl")
        with open(p, "wb") as a:
            a.write(blob)
        f = fmdl.Fmdl(p)
        n, off = f.b0[4]
        mat = [f.strings[struct.unpack_from("<H", f.d, off + i * 16)[0]] for i in range(n)]
        return [(mat[m["mat"]], m) for m in fmdl.meshes(f) if m["faces"] is not None]


def juntar(ms):
    P, N, U, F, base = [], [], [], [], 0
    for m in ms:
        P.append(m["pos"])
        N.append(m["nrm"][:, :3])
        U.append(m["uv"])
        F.append(m["faces"] + base)
        base += len(m["pos"])
    N = np.concatenate(N)
    return np.concatenate(P), N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-8), np.concatenate(U), np.concatenate(F)


if __name__ == "__main__":
    with open(sys.argv[1], "rb") as a:
        ents = {n.split("/")[-1]: b for n, b, _ in fpk_edit.read(a.read())["ents"]}
    P, N, U, F = juntar([m for mat, m in mallas(ents["face_high.fmdl"]) if mat == "fox_skin_mat"])
    d = dict(P=P.astype(np.float32), N=N.astype(np.float32), U=U.astype(np.float32), F=F.astype(np.int32))
    if len(sys.argv) > 3:
        pelo = mallas(ents["hair_high.fmdl"])
        hp, _, _, hf = juntar([pelo[int(i)][1] for i in sys.argv[3].split(",")])
        d.update(HP=hp.astype(np.float32), HF=hf.astype(np.int32))
    np.savez_compressed(sys.argv[2], **d)
    print("piel: %d vertices, %d triangulos | UV de %s a %s" % (len(P), len(F), U.min(0).round(3), U.max(0).round(3)))
