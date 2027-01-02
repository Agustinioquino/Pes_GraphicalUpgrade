# (14/12 q6o44g) Correccion ANATOMICA del grosor horneado de una cara (Agustin: "puedes mejorar un poco mas el mapa de messi para el sss").
# El horneado mide la malla, pero la malla del juego no tiene lo que hay DETRAS de la piel:
#   - aletas de la nariz: la fosa nasal casi no esta modelada -> salen de 10-15 mm; reales 3-5 mm (cartilago fino) -> tope
#   - punta de la nariz: cartilago, 8-10 mm reales -> tope suave
#   - parpados: la malla los da de 1-4 mm, pero detras esta el globo del ojo (tejido): no se traslucen -> piso de 12 mm
#   - labios: detras estan los dientes y la encia: piso de 10 mm (a contraluz no deben encenderse en rojo)
#   - oreja: se deja la medida de la malla (borde fino, centro mas grueso) con un piso de 1.8 mm
# Las zonas salen de los PESOS DE HUESO de la malla (skf_nosewing_*, skf_nose, skf_eyelid_*, skf_lip_*), no de cajas pintadas a mano:
# sirve para cualquier cara con el esqueleto de PES. Tambien suaviza la oclusion quebrada del borde de los labios.
# Uso: python3 refinar_mapa_cara.py carpeta_horneado face_high.fmdl [carpeta_oclusion]   (reescribe pes_skin_thick.png, guarda _sin_refinar)
import sys, os, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fox"))
import fmdl, struct
from PIL import Image
TMAX = 0.030
def zone_masks(path, res):
    f = fmdl.Fmdl(path); ms = fmdl.meshes(f); cnt, off = f.b0[4]
    matname = [f.strings[struct.unpack_from('<H', f.d, off + i * 0x10)[0]] for i in range(cnt)]; bn = [b['name'] for b in f.bones]
    Z = {'ala': ('skf_nosewing_l', 'skf_nosewing_r'), 'nariz': ('skf_nose',), 'parpado': ('skf_eyelid_t_l', 'skf_eyelid_t_r', 'skf_eyelid_b_l', 'skf_eyelid_b_r'),
         'labio': ('skf_lip_t_c', 'skf_lip_t_l', 'skf_lip_t_r', 'skf_lip_b_c', 'skf_lip_b_l', 'skf_lip_b_r', 'skf_lip_s_l', 'skf_lip_s_r', 'skf_lip_volume')}
    out = {k: np.zeros((res, res), np.float32) for k in Z}; zf = np.zeros((res, res), np.float32)
    for m in ms:
        if matname[m['mat']] != 'fox_skin_mat' or m['faces'] is None or m['uv'] is None: continue
        W = {k: sum(np.where(np.isin(m['idx'][:, c], [i for i, n in enumerate(bn) if n in names]), m['w'][:, c], 0) for c in range(4)) for k, names in Z.items()}
        uv = m['uv'] * res
        for t in m['faces']:
            pts = np.round(uv[t]).astype(np.int32)
            for k in Z:      # relleno plano con la media del triangulo (despues se difumina 6 px: alcanza para una mascara de zona)
                v = float(W[k][t].mean())
                if v > 0.01: cv2.fillConvexPoly(out[k], pts, v)
    return {k: np.clip(cv2.GaussianBlur(v, (0, 0), res / 1024 * 5.0), 0, 1) for k, v in out.items()}

if __name__ == "__main__":
    d, face = sys.argv[1], sys.argv[2]; p = os.path.join(d, 'pes_skin_thick.png'); raw = os.path.join(d, 'pes_skin_thick_sin_refinar.png')
    if not os.path.exists(raw): Image.open(p).save(raw)
    I = np.asarray(Image.open(raw).convert('RGBA')).astype(np.float32) / 255; res = I.shape[0]; T = I[..., 0] ** 2 * TMAX; T0 = T.copy()
    Zm = zone_masks(face, res); sm = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
    wa = sm(Zm['ala'], 0.32, 0.8); T = T * (1 - wa) + np.minimum(T, 0.0042) * wa                      # aletas: tope 4.2 mm
    wn = sm(Zm['nariz'], 0.45, 0.9) * (1 - wa); T = T * (1 - wn) + np.minimum(T, 0.0095) * wn           # punta: tope 9.5 mm
    wp = sm(Zm['parpado'], 0.06, 0.28); T = T * (1 - wp) + np.maximum(T, 0.012) * wp                     # parpados: piso 12 mm
    wl = sm(Zm['labio'], 0.35, 0.8); T = T * (1 - wl) + np.maximum(T, 0.010) * wl                       # labios: piso 10 mm
    T = np.maximum(T, 0.0018)
    # sin ruido de rayos pero con los bordes: filtro bilateral (3 px, 2 mm)
    T = cv2.bilateralFilter(T.astype(np.float32), 0, 0.002, res / 1024 * 2.0)
    O = I.copy(); O[..., 0] = np.sqrt(np.clip(T / TMAX, 0, 1)); Image.fromarray((np.clip(O, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGBA').save(p)
    m = I[..., 3] > 0.5
    for k, w in (('aletas', wa), ('punta', wn), ('parpados', wp), ('labios', wl)):
        s = m & (w > 0.5)
        if s.any(): print('%-9s %6d texeles: grosor medio %.1f mm -> %.1f mm' % (k, s.sum(), T0[s].mean() * 1000, T[s].mean() * 1000))
    def heat(Tm):
        t = np.clip(Tm * 1000 / 30, 0, 1); h = np.stack([np.clip(1.5 - np.abs(4 * t - 3), 0, 1), np.clip(1.5 - np.abs(4 * t - 2), 0, 1), np.clip(1.5 - np.abs(4 * t - 1), 0, 1)], -1); h[~m] = 0; return (h * 255).astype(np.uint8)
    Image.fromarray(np.hstack([heat(T0), heat(T)])).resize((2048, 1024), Image.LANCZOS).save(os.path.join(d, 'grosor_antes_despues.png'))
    if len(sys.argv) > 3:      # oclusion: el anillo quebrado del borde de los labios, mas suave y a la mitad
        q = os.path.join(sys.argv[3], 'cara_oclusion.png'); qr = os.path.join(sys.argv[3], 'cara_oclusion_sin_refinar.png')
        if not os.path.exists(qr): Image.open(q).save(qr)
        A = np.asarray(Image.open(qr).convert('RGBA')).astype(np.float32) / 255; r2 = A.shape[0]; wl2 = cv2.resize(wl, (r2, r2), interpolation=cv2.INTER_AREA)[..., None]
        B = cv2.GaussianBlur(A[..., :3], (0, 0), r2 / 1024 * 3.5); B = 1 - (1 - B) * 0.5; A[..., :3] = A[..., :3] * (1 - wl2) + B * wl2
        Image.fromarray((np.clip(A, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGBA').save(q); print('oclusion de los labios suavizada')
