# (14/12 q6o44g) Junta el grosor / curvatura (hornear_grosor_curvatura.py -> pes_skin_thick.png) y la oclusion (hornear_ao_cara.py ->
# cara_oclusion.png) de UNA cara en el archivo que lee la DLL (skinown.cpp): PES21FX\mapas_piel\<id>.dds, RGBA8 con mips.
# R = raiz(grosor / 30 mm), G = curvatura, B = oclusion (0 abierto .. 1 tapado) = 1 - oclusion x micro sombra, A = 0.75 donde hay piel.
# <id> = huella del mapa de normales de la cara como la calcula la DLL (HashFaceTexture): se saca aca de face_nrm.ftex.
# Uso: python3 armar_mapa_propio.py carpeta_de_los_png face_nrm.ftex salida_dir [face_nrm.png face_bsm_alp.png face_srm.png [face_bsm_alp_sin_barba.png]]   (suman la cavidad fina)
import sys, os, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ftex, hornear_grosor_curvatura as hg
from PIL import Image

def face_id(path):
    f = ftex.Ftex(open(path, 'rb').read()); w, h, mip = f.w, f.h, 0
    while (w > 64 or h > 64) and mip + 1 < len(f.mips): mip += 1; w = (w + 1) // 2; h = (h + 1) // 2
    n = ((w + 3) // 4) * ((h + 3) // 4) * (8 if f.fmt == 2 else 16) if f.fmt != 0 else w * h * 4
    hs = 1469598103934665603
    for b in f.mips[mip][:n]: hs ^= b; hs = (hs * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return '%012x' % (hs & 0xffffffffffff)

if __name__ == "__main__":
    src, nrm, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
    T = np.asarray(Image.open(os.path.join(src, 'pes_skin_thick.png')).convert('RGBA')).astype(np.float32) / 255
    O = np.asarray(Image.open(os.path.join(src, 'cara_oclusion.png')).convert('RGBA')).astype(np.float32) / 255
    R = int(os.environ.get('PES_OUT', 1024))      # el grosor puede venir horneado a 2048: el archivo del juego queda en 1024 (promedio de area)
    if T.shape[0] != R: T = cv2.resize(T, (R, R), interpolation=cv2.INTER_AREA)
    if O.shape[0] != R: O = cv2.resize(O, (R, R), interpolation=cv2.INTER_AREA)
    occ = np.clip(1.0 - O[..., 0] * (0.5 + 0.5 * O[..., 1]), 0, 1)
    if len(sys.argv) > 6:      # (15/12) + CAVIDAD FINA: face_nrm.png, face_bsm_alp.png y face_srm.png de la cara -> arrugas, surcos y poros grandes (lo que la malla no tiene)
        import brillo_aspereza_cara as bz
        N = np.asarray(Image.open(sys.argv[4]).convert('RGBA')).astype(np.float32) / 255; sz = N.shape[1::-1]
        A = np.asarray(Image.open(sys.argv[5]).convert('RGBA').resize(sz, Image.LANCZOS)).astype(np.float32) / 255
        S = np.asarray(Image.open(sys.argv[6]).convert('RGBA').resize(sz, Image.LANCZOS)).astype(np.float32) / 255
        fino, medio, poro, _, _ = bz.cavidad(N, A)
        pozo = 0.8 * np.clip((-medio - 0.2) / 0.8, 0, 1) + 0.3 * np.clip((-fino - 0.4) / 0.6, 0, 1) + 0.25 * poro          # solo los pozos marcados: el relieve suave no oscurece
        pozo = pozo * bz.desnuda(S[..., 0], A, cv2.resize(T[..., 3], sz, interpolation=cv2.INTER_LINEAR))                # no en pelo / barba / cejas pintados
        if len(sys.argv) > 7:      # color de la misma cara con la barba pintada ya borrada (tex_cara.py): donde cambio habia barba / ceja pintada -> ahi no
            A2 = np.asarray(Image.open(sys.argv[7]).convert('RGBA').resize(sz, Image.LANCZOS)).astype(np.float32) / 255; lw = np.array([0.3, 0.59, 0.11], np.float32)
            dz = cv2.GaussianBlur((np.abs(A[..., :3] @ lw - A2[..., :3] @ lw) > 0.02).astype(np.float32), (0, 0), sz[0] / 1024 * 5.0); pozo = pozo * (1 - bz.sm(dz, 0.04, 0.20))
        cav = cv2.resize(pozo.astype(np.float32), (R, R), interpolation=cv2.INTER_AREA); k = float(os.environ.get('PES_CAV', 0.6))
        occ = np.clip(1 - (1 - occ) * (1 - k * np.clip(cav, 0, 1)), 0, 1); print('cavidad fina sumada: media %.3f, p95 %.2f' % (cav[T[..., 3] > 0.5].mean(), np.percentile(cav[T[..., 3] > 0.5], 95)))
    img = np.stack([T[..., 0], T[..., 1], occ, 0.75 * (T[..., 3] > 0.5)], -1)
    fid = face_id(nrm); hg.write_dds(os.path.join(out, fid + '.dds'), img)
    Image.fromarray((img[..., :3] * 255 + 0.5).astype(np.uint8)).save(os.path.join(out, fid + '_para_ver.png'))
    print('cara', fid, '->', os.path.join(out, fid + '.dds'), '| oclusion media %.3f, p95 %.2f' % (occ[T[..., 3] > 0.5].mean(), np.percentile(occ[T[..., 3] > 0.5], 95)))
