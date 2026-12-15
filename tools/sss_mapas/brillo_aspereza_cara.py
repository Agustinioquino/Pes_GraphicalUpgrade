# (14/12 q6o44g) MAPA DE BRILLO Y DE ASPEREZA de una cara, rehecho desde el original (Agustin: "podrias incluir un mapa de brillo cuando le
# da la luz? para que se marque como si fuera piel real?, y marque detalles de la piel?" y "un mapa roughness para la transpiracion real").
# El sombreador de cara del juego (5ce3) lee de face_srm SOLO dos canales: R = cuanto brilla, G = aspereza (0 = espejo, 1 = mate).
# B y A no se leen ahi: se dejan como estan. Se parte del ORIGINAL de la cara y se le suma lo que una piel real tiene y el mapa no:
#   - poros y surcos: dentro del poro no hay brillo y la piel es mas aspera; el lomo entre poros brilla mas (cavidad sacada del mapa de
#     normales de la misma cara + puntos oscuros del color);
#   - zonas con mas grasa y transpiracion (frente, entrecejo, nariz, labio de arriba, menton): mas lisas y brillosas; mejillas y cuello mate;
#   - ojeras y parpados: piel fina y lisa; labios: lisos con sus estrias;
#   - variacion fina (cada 0.3 - 1 mm) para que el brillo se rompa en puntitos y no sea una mancha pareja.
# Las zonas salen de los PESOS DE HUESO de la malla (sirve para cualquier cara con el esqueleto de PES), no de cajas pintadas a mano.
# Donde hay pelo, cejas o barba pintados (brillo original muy bajo) no se toca.
# Uso: python3 brillo_aspereza_cara.py face_srm.ftex face_nrm.png face_bsm_alp.png face_high.fmdl carpeta_salida
import sys, os, struct, numpy as np, cv2
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "fox")); sys.path.insert(0, os.path.join(H, "..", "ojos"))
import fmdl, ftexio
from PIL import Image

def sm(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def zonas(path, res):
    f = fmdl.Fmdl(path); ms = fmdl.meshes(f); cnt, off = f.b0[4]
    matname = [f.strings[struct.unpack_from('<H', f.d, off + i * 0x10)[0]] for i in range(cnt)]; bn = [b['name'] for b in f.bones]
    Z = {'nariz': ('skf_nose', 'skf_nosewing_l', 'skf_nosewing_r'), 'entrecejo': ('skf_glabella',), 'ceja': ('skf_brow_o_l', 'skf_brow_o_r', 'skf_brow_i_l', 'skf_brow_i_r'),
         'parpado': ('skf_eyelid_t_l', 'skf_eyelid_t_r', 'skf_eyelid_b_l', 'skf_eyelid_b_r'), 'ojera': ('skf_orbicularisoculi_b_l', 'skf_orbicularisoculi_b_r'),
         'labio': ('skf_lip_t_c', 'skf_lip_t_l', 'skf_lip_t_r', 'skf_lip_b_c', 'skf_lip_b_l', 'skf_lip_b_r', 'skf_lip_s_l', 'skf_lip_s_r', 'skf_lip_volume'),
         'mejilla': ('skf_cheek_l', 'skf_cheek_r', 'skf_cheek_s_l', 'skf_cheek_s_r'), 'surco': ('skf_nasolabialfold_t_l', 'skf_nasolabialfold_t_r'),
         'menton': ('skf_jaw', 'skf_doublechin'), 'cuello': ('sk_neck', 'sk_chest', 'dsk_scm', 'dsk_neckback', 'dsk_clavicle_l', 'dsk_clavicle_r')}
    keys = list(Z) + ['frente', 'piel']; out = {k: np.zeros((res, res), np.float32) for k in keys}
    skin = [m for m in ms if matname[m['mat']] == 'fox_skin_mat' and m['faces'] is not None and m['uv'] is not None]
    P = np.concatenate([m['pos'] for m in skin]); up = int(np.argmax(P.max(0) - P.min(0)))      # eje de la altura = el mas largo de la cabeza con cuello
    wb = np.concatenate([sum(np.where(np.isin(m['idx'][:, c], [i for i, n in enumerate(bn) if n in Z['ceja']]), m['w'][:, c], 0) for c in range(4)) for m in skin])
    hb = float((P[:, up] * wb).sum() / max(wb.sum(), 1e-6)); cen = P[wb > 0.3].mean(0) if (wb > 0.3).any() else P.mean(0)
    ctr = P.mean(0); fw = cen - ctr; fw[up] = 0; fw /= max(np.linalg.norm(fw), 1e-6)                # hacia adelante = del centro de la cabeza a las cejas
    for m in skin:
        W = {k: sum(np.where(np.isin(m['idx'][:, c], [i for i, n in enumerate(bn) if n in names]), m['w'][:, c], 0) for c in range(4)) for k, names in Z.items()}
        n = m['nrm'][:, :3]; n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
        W['frente'] = sm(m['pos'][:, up], hb + 0.006, hb + 0.022) * sm(n @ fw, 0.15, 0.6) * (1 - np.clip(W['ceja'] * 2, 0, 1))
        W['piel'] = np.ones(len(n), np.float32)
        uv = m['uv'] * res
        for t in m['faces']:
            pts = np.round(uv[t]).astype(np.int32)
            for k in keys:
                v = float(W[k][t].mean())
                if v > 0.01: cv2.fillConvexPoly(out[k], pts, v)
    return {k: np.clip(cv2.GaussianBlur(v, (0, 0), res / 1024 * (1.5 if k == 'piel' else 6.0)), 0, 1) for k, v in out.items()}

def desnuda(R0, A, cover):
    # piel sin pelo / barba / cejas pintados: ahi el brillo original baja mucho y el color es mucho mas oscuro que la piel. cover = donde hay malla de piel
    res = R0.shape[0]; ref = cover > 0.9
    Rb = cv2.GaussianBlur(R0, (0, 0), res / 1024 * 4.0); med = float(np.median(Rb[ref]))
    Lc = cv2.GaussianBlur(A[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32), (0, 0), res / 1024 * 2.5); medL = float(np.median(Lc[ref]))
    return cv2.GaussianBlur((cover * sm(Rb, med * 0.40, med * 0.62) * (1 - sm(1 - Lc / medL, 0.22, 0.40))).astype(np.float32), (0, 0), res / 1024 * 2.0)

def cavidad(N, alb):
    # del mapa de normales: donde las normales "se juntan" hay un pozo (poro, surco); el signo de cada eje se decide comparando con el color
    # (poros y surcos son mas oscuros en el color de la misma cara), asi no depende de la convencion del mapa
    nx, ny = N[..., 0] * 2 - 1, N[..., 1] * 2 - 1
    L = alb[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32)
    def esc(s0, s1):
        gx = cv2.Sobel(cv2.GaussianBlur(nx, (0, 0), s0), cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(cv2.GaussianBlur(ny, (0, 0), s0), cv2.CV_32F, 0, 1, ksize=3)
        hp = cv2.GaussianBlur(L, (0, 0), s0) - cv2.GaussianBlur(L, (0, 0), s1)
        cx = np.corrcoef(gx[::4, ::4].ravel(), hp[::4, ::4].ravel())[0, 1]; cy = np.corrcoef(gy[::4, ::4].ravel(), hp[::4, ::4].ravel())[0, 1]
        d = np.sign(cx) * gx + np.sign(cy) * gy                                                       # > 0 = lomo, < 0 = pozo
        d = d - cv2.GaussianBlur(d, (0, 0), s1 * 2)
        return np.clip(d / (2.5 * d.std() + 1e-6), -1, 1), hp, (cx, cy)
    fino, hpf, cf = esc(0.8, 3.0); medio, hpm, cm = esc(2.5, 9.0)
    poro = np.clip(-hpf / (2.5 * hpf.std() + 1e-6), 0, 1)                                              # puntos oscuros del color
    return fino, medio, poro, cf, cm

if __name__ == "__main__":
    srm_p, nrm_p, alb_p, face, out = sys.argv[1:6]; os.makedirs(out, exist_ok=True)
    tpl, S8 = ftexio.load(srm_p); S = S8.astype(np.float32) / 255; res = S.shape[0]
    N = np.asarray(Image.open(nrm_p).convert('RGBA').resize((res, res), Image.LANCZOS)).astype(np.float32) / 255
    A = np.asarray(Image.open(alb_p).convert('RGBA').resize((res, res), Image.LANCZOS)).astype(np.float32) / 255
    Z = zonas(face, res); fino, medio, poro, cf, cm = cavidad(N, A)
    print('signo de la cavidad (correlacion con el color): fino %.3f %.3f, medio %.3f %.3f' % (cf + cm))
    R0, G0 = S[..., 0], S[..., 1]
    # piel desnuda: dentro de la malla de piel y sin pelo / ceja / barba pintados (ahi el original baja mucho el brillo)
    piel = desnuda(R0, A, Z['piel'])
    # zonas grasas y de transpiracion (frente, entrecejo, nariz, labio de arriba y menton) y zonas mates
    labio = sm(Z['labio'], 0.45, 0.85); nariz = sm(Z['nariz'], 0.25, 0.75); frente = Z['frente']; entre = sm(Z['entrecejo'], 0.2, 0.6)
    bozo = sm(Z['labio'], 0.08, 0.3) * (1 - labio); menton = sm(Z['menton'], 0.55, 0.9) * (1 - labio) * (1 - sm(Z['cuello'], 0.1, 0.4))
    ojera = np.clip(sm(Z['ojera'], 0.2, 0.6) + sm(Z['parpado'], 0.15, 0.5), 0, 1); mej = sm(Z['mejilla'], 0.3, 0.7) * (1 - nariz); cuello = sm(Z['cuello'], 0.3, 0.7)
    T = np.clip(frente * 0.85 + entre * 0.9 + nariz * 1.0 + bozo * 0.6 + menton * 0.5, 0, 1)
    rng = np.random.default_rng(7511)
    def ruido(s):
        n = cv2.GaussianBlur(rng.standard_normal((res, res)).astype(np.float32), (0, 0), s); return n / n.std()
    var = 0.6 * ruido(res / 2048 * 1.6) + 0.4 * ruido(res / 2048 * 5.0)                                # cada ~0.3 y ~1 mm
    pozo = np.clip(-(0.75 * fino + 0.25 * medio), 0, 1); lomo = np.clip(0.75 * fino + 0.25 * medio, 0, 1); pozo = np.clip(pozo + 0.5 * poro, 0, 1)
    # BRILLO (R): se apaga dentro del poro / surco, sube en el lomo; mas en las zonas grasas, menos en mejillas y cuello
    R = R0 * (1 + 0.22 * T + 0.20 * labio + 0.10 * ojera - 0.06 * mej - 0.10 * cuello) * (1 - 0.40 * pozo) * (1 + 0.14 * lomo) * (1 + 0.04 * var) * 1.03
    # ASPEREZA (G): zonas grasas / humedas mas lisas, poros y surcos mas asperos, lomos apenas mas lisos
    G = G0 * (1 - 0.13 * T - 0.16 * labio - 0.07 * ojera + 0.04 * mej + 0.05 * cuello) + 0.08 * pozo - 0.025 * lomo + 0.018 * var
    G = np.where(labio > 0, G + labio * 0.06 * np.clip(-medio, 0, 1), G)                               # estrias de los labios
    w = piel[..., None]
    O = S.copy(); O[..., 0] = R0 + (np.clip(R, 0.02, 0.95) - R0) * piel; O[..., 1] = G0 + (np.clip(G, 0.12, 0.98) - G0) * piel
    O8 = (np.clip(O, 0, 1) * 255 + 0.5).astype(np.uint8); O8[..., 2:] = S8[..., 2:]
    dst = os.path.join(out, 'face_srm.ftex'); ftexio.save(tpl, O8, dst, fmt=tpl.fmt if hasattr(tpl, 'fmt') else 11)
    _, chk = ftexio.load(dst); e = np.abs(chk.astype(np.int16) - O8.astype(np.int16))
    print('guardado %s: error de compresion medio R %.2f G %.2f, B y A iguales al original: %s' % (dst, e[..., 0].mean(), e[..., 1].mean(),
          'si' if np.abs(chk[..., 2:].astype(np.int16) - S8[..., 2:].astype(np.int16)).mean() < 3 else 'NO'))
    m = piel > 0.5
    for k, zz in (('frente', frente), ('nariz', nariz), ('mejilla', mej), ('labios', labio), ('ojeras', ojera), ('menton', menton), ('cuello', cuello)):
        s = m & (zz > 0.5)
        if s.any(): print('%-8s %7d texeles: brillo %.3f -> %.3f, aspereza %.3f -> %.3f' % (k, s.sum(), R0[s].mean(), O[..., 0][s].mean(), G0[s].mean(), O[..., 1][s].mean()))
    Image.fromarray(O8).save(os.path.join(out, 'face_srm_nuevo.png')); Image.fromarray(S8).save(os.path.join(out, 'face_srm_original.png'))
    g = lambda x: np.repeat((np.clip(x, 0, 1) * 255).astype(np.uint8)[..., None], 3, 2)
    def rot(im, t):
        im = im.copy(); cv2.putText(im, t, (24, 70), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (255, 220, 60), 4, cv2.LINE_AA); return im
    hoja = np.vstack([np.hstack([rot(g(R0), 'BRILLO original'), rot(g(O[..., 0]), 'BRILLO nuevo')]), np.hstack([rot(g(G0), 'ASPEREZA original'), rot(g(O[..., 1]), 'ASPEREZA nueva')])])
    Image.fromarray(hoja).resize((2048, 2048), Image.LANCZOS).save(os.path.join(out, 'brillo_y_aspereza_original_y_nuevo.png'))
    y0, y1, x0, x1 = [int(v * res) for v in (0.30, 0.55, 0.36, 0.64)]                                 # recorte de cerca (centro de la cara)
    np.save(os.path.join(out, 'zonas_T.npy'), T.astype(np.float16))
    Image.fromarray(np.hstack([g(R0)[y0:y1, x0:x1], g(O[..., 0])[y0:y1, x0:x1], g(G0)[y0:y1, x0:x1], g(O[..., 1])[y0:y1, x0:x1]])).save(os.path.join(out, 'recorte_de_cerca.png'))
