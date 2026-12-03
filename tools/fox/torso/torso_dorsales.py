# PES21 FX (03/12) - FORMA DE LOS DORSALES del torso propio (pedido de Agustin: mejorar el modelo, paso 1).
# El torso de TorsoBody se angosta hasta 1.22-1.24 m (a la altura de las costillas) y despues se abre de golpe hacia la axila:
# +29 mm de ancho en los ultimos 8 cm (dorsales "muy arriba"). Aca el costado se rellena de a poco entre 1.17 y 1.31 m para que
# el ensanche empiece mas abajo: cada lado sale por x una fraccion de lo que le falta para la recta entre su ancho en 1.16 y en
# 1.32 m (maximo MAXMM), solo en la parte de afuera del costado, con el desplazamiento promediado (sin quiebres). Quedan EXACTOS
# los bordes (anillos del brazo, cuello, cintura), todo debajo de 1.16 y arriba de 1.30; con la ajustada (c) maximo 2 mm. Pesos (Konami), UV y caras iguales.
# Uso: python3 torso_dorsales.py <carpeta cuerpo_x_N> <salida> [fraccion=0.6] [maximo_mm=5]
import sys, os, shutil, zlib, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '..'), os.path.join(HERE, '..', 'pelvis')]
from torso_mesh import load_parts, gauss_matrix, vertex_normals, rotate_min
from pelvis_fmdl import write_mesh_geom
from fmdl import Fmdl, meshes
Y0, Y1 = 1.16, 1.32
MAXC = 2.0     # forma c (camiseta ajustada): menos holgura en el costado bajo la axila
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def perfil(P, s):
    ys = np.arange(1.12, 1.36, 0.005); h = []
    for y in ys:
        q = P[(np.abs(P[:, 1] - y) < 0.004) & (np.abs(P[:, 2] - 0.01) < 0.05)]; q = q[s * q[:, 0] > 0]
        h.append((s * q[:, 0]).max() if len(q) else np.nan)
    h = np.array(h); ok = np.isfinite(h); h = np.interp(ys, ys[ok], h[ok])
    return ys, np.convolve(np.pad(h, 2, mode="edge"), np.ones(5) / 5, mode="valid")
def dorsales(cdir, fn, dst, frac, maxmm):
    T = load_parts(cdir, [(fn, i) for i in (1, 2, 3)]); P0 = T["Pw"]; F = T["Fw"]; D = np.zeros_like(P0)
    for s in (1.0, -1.0):
        ys, h = perfil(P0, s)
        lin = np.interp(Y0, ys, h) + (np.interp(Y1, ys, h) - np.interp(Y0, ys, h)) * (ys - Y0) / (Y1 - Y0)
        dl = np.clip(frac * (lin - h), 0, maxmm / 1000) * ss(Y0, Y0 + 0.03, ys) * (1 - ss(1.27, 1.30, ys))
        y = P0[:, 1]; hv = np.interp(y, ys, h); dv = np.interp(y, ys, dl)
        w = ss(0.55, 0.92, s * P0[:, 0] / hv) * (s * P0[:, 0] > 0) * (y > Y0) * (y < 1.315)
        D[:, 0] += s * dv * w
    G = gauss_matrix(P0, F, 0.012)
    for _ in range(2): D = G @ D
    fijo = np.zeros(len(P0), bool); fijo[T["boundary"]] = True; fijo |= (P0[:, 1] < Y0) | (P0[:, 1] > 1.315)
    D[fijo] = 0
    P = P0 + D; N0 = vertex_normals(P0, F); N1 = vertex_normals(P, F)
    shutil.copyfile(os.path.join(cdir, fn + ".fmdl"), dst)
    for p in T["parts"]:
        wd = T["inv"][p["off"]:p["off"] + p["nvert"]]
        nrm4 = np.concatenate([rotate_min(N0[wd], N1[wd], p["nrm"]), np.zeros((p["nvert"], 1))], 1)
        tan = p["tan"].copy(); tan[:, :3] = rotate_min(N0[wd], N1[wd], tan[:, :3])
        write_mesh_geom(dst, dst, p["index"], P[wd], nrm4, tan)
    a, b = meshes(Fmdl(os.path.join(cdir, fn + ".fmdl"))), meshes(Fmdl(dst))
    for x, z in zip(a, b):
        for key in ("faces", "uv", "w", "idx"):
            if x.get(key) is not None: assert np.array_equal(x[key], z[key]), key
    amt = np.linalg.norm(D, axis=1) * 1000
    return amt, zlib.crc32(open(dst, "rb").read())
if __name__ == "__main__":
    cdir, out = sys.argv[1:3]; frac = float(sys.argv[3]) if len(sys.argv) > 3 else 0.6; mx = float(sys.argv[4]) if len(sys.argv) > 4 else 5.0
    os.makedirs(out, exist_ok=True)
    for f in sorted(os.listdir(cdir)):
        if f.startswith("cuerpo_") and f.endswith(".fmdl"):
            amt, crc = dorsales(cdir, f[:-5], os.path.join(out, f), frac, min(mx, MAXC) if f[7] == "c" else mx)
            print("%s: %d vertices movidos, maximo %.1f mm, medio %.2f mm | CRC %08X" % (f, (amt > 0.01).sum(), amt.max(), amt[amt > 0.01].mean(), crc))
