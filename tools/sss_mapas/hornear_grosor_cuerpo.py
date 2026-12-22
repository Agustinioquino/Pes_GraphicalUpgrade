# (15/12 tc7k1c) GROSOR, CURVATURA Y CAVIDAD HORNEADOS DE BRAZOS Y MANOS, en la UV de la textura arm del cuerpo (la misma que usan el
# brazo del modelo unico cuerpo_u malla 4 y las manos hand_l / hand_r). Agustin 15/12: "estos sss tienen mapa para el grosor de la piel?".
# Mismo metodo que la cara (hornear_grosor_curvatura.py): rayos hacia adentro, curvatura media en bolas de 6 mm, cavidad = -curvatura.
# Brazo y manos se juntan en una sola malla para los rayos (la mano tapa a la muneca y al reves).
# Salida: pes_body_thick_arm.dds (RGBA8 con mips): R raiz(grosor / 30 mm), G curvatura (0.5 plana), B cavidad (oclusion), A = 0.663 donde
# hay piel (= "mapa propio" para la oclusion de ambiente de pes_skinthk, con la pelusa pareja: fzTex 1 en 619b).
# Uso: python3 hornear_grosor_cuerpo.py salida_dir cuerpo_u.fmdl hand_l.fmdl hand_r.fmdl
import sys, os, numpy as np, trimesh
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "fox"))
import fmdl
import hornear_grosor_curvatura as H

def all_meshes(path, only=None):
    out = []
    for i, m in enumerate(fmdl.meshes(fmdl.Fmdl(path))):
        if only is not None and i not in only: continue
        if m['faces'] is None or m['uv'] is None: continue
        out.append((m['pos'].astype(np.float64), m['nrm'][:, :3].astype(np.float64), np.asarray(m['uv'])[:, :2].astype(np.float64), np.asarray(m['faces']).reshape(-1, 3)))
    return out

def join(parts):
    P, N, U, F = [], [], [], []; base = 0
    for p, n, u, f in parts: P.append(p); N.append(n); U.append(u); F.append(f + base); base += len(p)
    return np.concatenate(P), np.concatenate(N), np.concatenate(U), np.concatenate(F)

if __name__ == "__main__":
    out, cu, hl, hr = sys.argv[1:5]; os.makedirs(out, exist_ok=True)
    parts = all_meshes(cu, only={4}) + all_meshes(hl) + all_meshes(hr)
    P, N, U, F = join(parts)
    print('vertices', len(P), 'triangulos', len(F), 'uv', U.min(0).round(3), U.max(0).round(3))
    H.skin_mesh = lambda path: (P, N, U, F)
    T, C = H.bake('cuerpo')
    m = ~np.isnan(T); T = np.where(m, T, 0); C = np.where(m, C, 0)
    T = H.blur(T, m, 1.5); C = H.blur(C, m, 2.5)
    cav = np.clip(-C / 60.0, 0, 1)
    T, m2 = H.dilate(T, m, 6); C, _ = H.dilate(C, m, 6); cav, _ = H.dilate(cav, m, 6)
    R = np.sqrt(np.clip(T / H.TMAX, 0, 1)); G = np.clip(0.5 + 0.5 * C / H.CURV_MAX, 0, 1)
    img = np.stack([R, G, cav, m2.astype(np.float32) * 0.663], -1)
    H.write_dds(os.path.join(out, 'pes_body_thick_arm.dds'), img)
    from PIL import Image
    t = np.clip(T * 1000 / 30, 0, 1)
    heat = np.stack([np.clip(1.5 - np.abs(4 * t - 3), 0, 1), np.clip(1.5 - np.abs(4 * t - 2), 0, 1), np.clip(1.5 - np.abs(4 * t - 1), 0, 1)], -1)
    heat[(np.abs(T * 1000 / 5 - np.round(T * 1000 / 5)) < 0.04) & (T * 1000 < 29)] = 1; heat[~m2] = 0
    Image.fromarray((heat * 255).astype(np.uint8)).save(os.path.join(out, 'brazo_grosor_mm_colores.png'))
    Image.fromarray((np.stack([1 - cav] * 3, -1) * np.where(m2, 1, 0)[..., None] * 255).astype(np.uint8)).save(os.path.join(out, 'brazo_cavidad_gris.png'))
    print('listo', out)
