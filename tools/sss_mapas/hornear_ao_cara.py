# Hornea la OCLUSION AMBIENTAL (sombra de detalle: aletas y base de la nariz, cuenca del ojo, pliegue de la oreja, bajo el labio y
# el menton, nacimiento del pelo) de UNA cara en sus UV, con su propia malla. Agustin 14/12: "un depth map para el sss especifico
# para esta cara, al igual que otras texturas para detalle en sombras".
# Rayos hacia AFUERA (coseno alrededor de la normal) contra la piel de la cara + las mallas del pelo que se pasen (casquete, hebras);
# alcance 40 mm con caida suave: sombra de contacto, no la sombra del sol. Salida 1024: R = oclusion (1 = abierto), G = oclusion
# de alcance corto 8 mm (micro sombra), B = cuanto del cielo de ARRIBA se ve (para la luz del cielo), A = piel.
# Uso: python3 hornear_ao_cara.py salida_dir face_high.fmdl [hair_high.fmdl:1]
import sys, os, numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fox"))
import fmdl, hornear_grosor_curvatura as hg
from PIL import Image
RES = hg.RES; NRAY = 128; RMAX = 0.040; RMIN = 0.008

def raster(P, N, U, F):
    pos = np.zeros((RES, RES, 3), np.float32); nrm = np.zeros((RES, RES, 3), np.float32); msk = np.zeros((RES, RES), bool); uv = U * RES
    for t in F:
        a, b, c = uv[t]; x0, x1 = max(int(np.floor(min(a[0], b[0], c[0]))), 0), min(int(np.ceil(max(a[0], b[0], c[0]))), RES - 1)
        y0, y1 = max(int(np.floor(min(a[1], b[1], c[1]))), 0), min(int(np.ceil(max(a[1], b[1], c[1]))), RES - 1)
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if x1 < x0 or y1 < y0 or abs(d) < 1e-12: continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        l0 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d; l1 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d; l2 = 1 - l0 - l1
        ins = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        if not ins.any(): continue
        iy = (ys[ins] - 0.5).astype(int); ix = (xs[ins] - 0.5).astype(int); L = np.stack([l0[ins], l1[ins], l2[ins]], 1)
        pos[iy, ix] = L @ P[t]; nrm[iy, ix] = L @ N[t]; msk[iy, ix] = True
    return pos, nrm, msk

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    P, N, U, F = hg.skin_mesh(sys.argv[2]); N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-8)
    OP, OF = [P], [F]; base = len(P)
    for hp in sys.argv[3:]:        # archivo.fmdl o archivo.fmdl:1,2 (solo esas mallas: las TARJETAS de pelo no sirven, dan manchas cuadradas)
        hp, _, only = hp.partition(':'); only = [int(x) for x in only.split(',')] if only else None
        for mi, m in enumerate(fmdl.meshes(fmdl.Fmdl(hp))):
            if m['faces'] is None or (only is not None and mi not in only): continue
            OP.append(m['pos']); OF.append(m['faces'] + base); base += len(m['pos'])
    inter = trimesh.ray.ray_pyembree.RayMeshIntersector(trimesh.Trimesh(np.concatenate(OP), np.concatenate(OF), process=False))
    pos, nrm, msk = raster(P, N, U, F); p = pos[msk]; n = nrm[msk]; n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-8)
    k = np.arange(NRAY) + 0.5; r = np.sqrt(k / NRAY) * 0.985; ph = k * 2.399963; loc = np.stack([r * np.cos(ph), r * np.sin(ph), np.sqrt(1 - r * r)], 1)
    t1 = np.cross(n, np.where(np.abs(n[:, :1]) < 0.9, [[1, 0, 0]], [[0, 1, 0]])); t1 /= np.linalg.norm(t1, axis=1, keepdims=True); t2 = np.cross(n, t1)
    ao = np.zeros(len(p)); aos = np.zeros(len(p)); sky = np.zeros(len(p)); skyw = np.zeros(len(p)); org = p + n * 0.0003
    for j in range(NRAY):
        d = t1 * loc[j, 0] + t2 * loc[j, 1] + n * loc[j, 2]; lh, ri, _ = inter.intersects_location(org, d, multiple_hits=False)
        dist = np.full(len(p), 1.0)
        if len(ri): dist[ri] = np.linalg.norm(lh - org[ri], axis=1)
        v = np.clip(dist / RMAX, 0, 1) ** 0.7; ao += v; aos += np.clip(dist / RMIN, 0, 1); up = np.clip(d[:, 1], 0, 1); sky += v * up; skyw += up
    ao /= NRAY; aos /= NRAY; sky = sky / np.maximum(skyw, 1e-3)
    ch = []
    for a_, s_ in ((ao, 1.2), (aos, 0.8), (sky, 2.0)):
        T = np.zeros((RES, RES), np.float32); T[msk] = a_; T = hg.blur(T, msk, s_); T, m2 = hg.dilate(T, msk, 12); ch.append(T)
    img = np.stack(ch + [m2.astype(np.float32)], -1)
    Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGBA').save(os.path.join(out, 'cara_oclusion.png'))
    hg.write_dds(os.path.join(out, 'cara_oclusion.dds'), img)
    for nm, c in (('oclusion_para_ver.png', 0), ('micro_sombra_para_ver.png', 1), ('cielo_visible_para_ver.png', 2)):
        Image.fromarray((np.clip(np.where(m2, img[..., c], 0), 0, 1) * 255).astype(np.uint8)).save(os.path.join(out, nm))
    print('oclusion p5/50/95', np.percentile(ao, [5, 50, 95]).round(2), '| corta', np.percentile(aos, [5, 50, 95]).round(2), '| cielo', np.percentile(sky, [5, 50, 95]).round(2))
