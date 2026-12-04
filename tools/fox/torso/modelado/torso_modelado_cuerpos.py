# PES21 FX (03/12) - TORSO REHECHO: pasar la forma nueva (torso_modelado) a los cuerpos del juego cuerpo_{a,b,c}_{1..6}.fmdl.
# El archivo del cuerpo guarda el torso achicado y el shader lo devuelve a su tamano (z327). Aca se busca la posicion GUARDADA tal
# que, despues del shader, quede la forma nueva: efectivo nuevo = efectivo de antes + (modelo nuevo - Konami). Punto fijo suavizado, 4 vueltas.
# No cambian caras, UV ni pesos (Konami); normales y tangentes se giran con la superficie. Los bordes de union no se mueven.
# Uso: python3 torso_modelado_cuerpos.py <carpeta con cuerpo_x_N.fmdl base> <carpeta orig con pants_*_sub.fmdl> <salida>
import sys, os, shutil, zlib, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '..'), os.path.join(HERE, '..', '..'), os.path.join(HERE, '..', '..', 'pelvis')]
import torso_modelado as TM
from torso_mesh import load_parts, vertex_normals, rotate_min, gauss_matrix
from torso_regrow_ajuste import shader
from pelvis_fmdl import write_mesh_geom
from fmdl import Fmdl, meshes
ORIG = {"a": "pants_out_sub", "b": "pants_in_sub", "c": "pants_out_sub_tight"}
PAR = (0.018, 0.108)

def efectivo(T, Pw, N0w, N1w):
    """Posicion despues del shader, por vertice de archivo (usa la normal que queda escrita en el archivo)."""
    out = np.zeros((len(T["inv"]), 3)); nrm = []
    for p in T["parts"]:
        sl = slice(p["off"], p["off"] + p["nvert"]); wd = T["inv"][sl]
        n = rotate_min(N0w[wd], N1w[wd], p["nrm"][:, :3].astype(float)); t, _, _ = shader(Pw[wd], n, 0, PAR)
        out[sl] = Pw[wd] + n / np.linalg.norm(n, axis=1, keepdims=True) * (t[:, None] * 0.001); nrm.append(n)
    return out

def cuerpo(cdir, fn, D, dst):
    T = load_parts(cdir, [(fn, i) for i in (1, 2, 3)]); Ps = T["Pw"]; F = T["Fw"]; inv = T["inv"]
    N0 = vertex_normals(Ps, F); C = Ps - [0, 0, 0.06]; C[:, 1] = 0; sg = -1.0 if np.mean(np.einsum('ij,ij->i', N0, C)) < 0 else 1.0; N0 = N0 * sg
    cnt = np.bincount(inv, minlength=len(Ps))[:, None]
    obj = efectivo(T, Ps, N0, N0) + D                                   # a donde tiene que llegar cada vertice de archivo
    P = Ps.copy(); Dw = np.zeros_like(Ps); np.add.at(Dw, inv, D); P += Dw / cnt
    G = gauss_matrix(Ps, F, 0.008)                                      # la correccion se aplica suavizada: en las tetillas (triangulos muy chicos) la exacta se dispara
    for _ in range(4):
        N1 = vertex_normals(P, F) * sg; err = efectivo(T, P, N0, N1) - obj
        Ew = np.zeros_like(Ps); np.add.at(Ew, inv, err); P -= G @ (Ew / cnt)
    # tetillas: bulto de triangulos muy chicos; se mueve entero (rigido) con la piel de alrededor para que no se deforme
    e0 = np.zeros_like(Ps); np.add.at(e0, inv, obj - D); e0 /= cnt
    for s_ in (1, -1):
        r = np.linalg.norm(e0 - TM.TETILLA * [s_, 1, 1], axis=1); aro = (r > 0.011) & (r < 0.018); w = 1 - TM.ss(0.007, 0.011, r)
        if aro.any(): P = P + w[:, None] * ((P - Ps)[aro].mean(0) - (P - Ps))
    fijo = np.zeros(len(Ps), bool); fijo[T["boundary"]] = True; P[fijo] = Ps[fijo]
    N1 = vertex_normals(P, F) * sg; err = np.linalg.norm(efectivo(T, P, N0, N1) - obj, axis=1) * 1000
    shutil.copyfile(os.path.join(cdir, fn + ".fmdl"), dst)
    for p in T["parts"]:
        wd = inv[p["off"]:p["off"] + p["nvert"]]
        nrm4 = np.concatenate([rotate_min(N0[wd], N1[wd], p["nrm"][:, :3]), np.zeros((p["nvert"], 1))], 1)
        tan = p["tan"].copy(); tan[:, :3] = rotate_min(N0[wd], N1[wd], tan[:, :3])
        write_mesh_geom(dst, dst, p["index"], P[wd], nrm4, tan)
    a, b = meshes(Fmdl(os.path.join(cdir, fn + ".fmdl"))), meshes(Fmdl(dst))
    for k, (x, z) in enumerate(zip(a, b)):
        for key in ("faces", "uv", "w", "idx"):
            if x.get(key) is not None: assert np.array_equal(x[key], z[key]), key
        if k not in (1, 2, 3) and x.get("pos") is not None: assert np.array_equal(x["pos"], z["pos"]), "otra malla cambio"
    return np.linalg.norm(P - Ps, axis=1) * 1000, err, zlib.crc32(open(dst, "rb").read())

if __name__ == "__main__":
    cdir, odir, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True); Ds = {}
    for f in sorted(os.listdir(cdir)):
        if not (f.startswith("cuerpo_") and f.endswith(".fmdl")): continue
        let = f[7]
        if let not in Ds:
            O = TM.modelar(os.path.join(odir, ORIG[let] + ".fmdl"), 0); Ds[let] = O["P1"] - O["T"]["P"]
        mov, err, crc = cuerpo(cdir, f[:-5], Ds[let], os.path.join(out, f))
        print("%s: movido medio %.1f max %.1f mm | error contra el modelo: medio %.2f max %.2f mm | CRC %08X" % (f, mov.mean(), mov.max(), err.mean(), err.max(), crc))
