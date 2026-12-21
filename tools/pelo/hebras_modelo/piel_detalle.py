# PES21 FX (21/12 q6o44g) DETALLE DE PIEL DEL JUEGO EN LA VISTA PREVIA: normal map de la cara (face_nrm), poros por zona a tamano real
# (pes_pores.hlsli PesTriPores5: seis mosaicos de 20 mm triplanares sobre la posicion, pesos por las guias pes_face_pores / pores2 /
# zones), rugosidad (face_srm G + varianza del poro, Toksvig, piso 0.42 / 0.33 zona T como 5ce3), brillo cortado en el hueco del poro
# y micro sombra (Chan 2018, la del mod). Agustin 21/12 02:25: "falta un mapa de poros que se perciba con la luz"; "y un roughness".
# La vista previa no tenia NADA de esto (piel lisa con la textura sola): el juego si lo tiene desde los poros v6 (04/11).
# Signos del normal map de la cara medidos (21/12, integrabilidad + poros hundidos): x a lo largo de +dP/du, y a lo largo de -dP/dv.
import os, numpy as np, cv2
from PIL import Image
TEX = '/home/user/Pes_GraphicalUpgrade/package/PES21FX/textures/'
_C = {}
def _img(p, mode='RGBA'):
    if p not in _C:                                       # los .dds BC7 / BC5 tardan segundos en leerse: se guarda una copia .npy al lado
        q = p + '.' + mode + '.npy'
        if os.path.exists(q) and os.path.getmtime(q) >= os.path.getmtime(p): a = np.load(q)
        else:
            a = np.asarray(Image.open(p).convert(mode))
            if p.lower().endswith('.dds'):
                try: t = q + '.%d.tmp.npy' % os.getpid(); np.save(t, a); os.replace(t, q)
                except OSError: pass
        _C[p] = a.astype(np.float32) / 255
    return _C[p]
def _pyr(name):
    k = 'pyr_' + name
    if k not in _C:
        a = _img(TEX + name + '.dds'); L = [a]
        while L[-1].shape[0] > 16: L.append(cv2.pyrDown(L[-1]))
        _C[k] = L
    return _C[k]
def _uv(T, u, v):
    h, w = T.shape[:2]
    return cv2.remap(T, (u * w - 0.5).astype(np.float32), (v * h - 0.5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
def _tile(name, a, b, lvl):
    L = _pyr(name); T = L[min(lvl, len(L) - 1)]; s = T.shape[0]
    return cv2.remap(T, (np.mod(a, 1.0) * s - 0.5).astype(np.float32), (np.mod(b, 1.0) * s - 0.5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)

def detalle(P, N, uv, msk, mmpx, nrm_path=os.environ.get('NRMTEX', '/tmp/mr/orig/face_nrm.png'), srm_path=os.environ.get('SRMTEX', '/tmp/mr/orig/face_srm.png'), fuerza=1.0):
    """P, N (HxWx3 mundo), uv (HxWx2), msk piel, mmpx = mm de piel por pixel (render a ss). Devuelve dict: N (normal con normal map +
    poros), rough (escala de la aspereza, 1 = la de siempre), spec (escala del brillo), ao (cavidad del poro para la micro sombra)"""
    u, v = uv[..., 0], uv[..., 1]
    gy, gx = np.gradient(P, axis=(0, 1)); uy, ux = np.gradient(uv, axis=(0, 1))
    det = ux[..., 0] * uy[..., 1] - ux[..., 1] * uy[..., 0]; det = np.where(np.abs(det) < 1e-12, 1e-12, det)[..., None]
    dpdu = (gx * uy[..., 1:2] - gy * ux[..., 1:2]) / det; dpdv = (gy * ux[..., 0:1] - gx * uy[..., 0:1]) / det
    def ortho(t):
        t = t - N * (t * N).sum(-1, keepdims=True); return t / np.maximum(np.linalg.norm(t, axis=-1, keepdims=True), 1e-9)
    Tu = ortho(dpdu); Bv = ortho(dpdv)
    # bordes (silueta / cambio de malla): derivadas basura -> sin detalle
    ok = msk & np.isfinite(Tu).all(-1) & (np.linalg.norm(gx, axis=-1) < 4 * mmpx * 1e-3) & (np.linalg.norm(gy, axis=-1) < 4 * mmpx * 1e-3)
    nm = _uv(_img(nrm_path), u, v); nx = nm[..., 0] * 2 - 1; ny = nm[..., 1] * 2 - 1; nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0.02, 1))
    Nn = nx[..., None] * Tu - ny[..., None] * Bv + nz[..., None] * N
    Nn = Nn / np.maximum(np.linalg.norm(Nn, axis=-1, keepdims=True), 1e-9)
    # ---- poros por zona (PesTriPores5)
    g1 = _uv(_img(TEX + 'pes_face_pores.dds'), u, v); g2 = _uv(_img(TEX + 'pes_face_pores2.dds'), u, v); zn = _uv(_img(TEX + 'pes_face_zones.dds'), u, v)
    zA = np.stack([g1[..., 1], g1[..., 3], 1 - g2[..., 3], g2[..., 2]], -1); zB = g2[..., :2]
    rem = np.ones(u.shape, np.float32)
    wL = np.clip(zA[..., 2], 0, 1); rem = rem - wL
    wN = np.clip(zA[..., 3], 0, 1) * rem; rem = rem - wN
    wC = np.clip(zA[..., 1], 0, 1) * rem; rem = rem - wC
    wF = np.clip(zB[..., 0] + 0.5 * zB[..., 1], 0, 1) * rem; rem = rem - wF
    wG = np.clip(zA[..., 0] + 0.5 * zB[..., 1], 0, 1) * rem; wR = np.maximum(rem - wG, 0)
    tileM = 0.020; q = P / tileM
    lvl = int(np.clip(np.round(np.log2(max(mmpx / (20.0 / 1024), 1.0))), 0, 8))   # mip del mosaico segun mm por pixel
    lvv = min(lvl + 3, 8)                                                              # area 6-8 veces mayor para la varianza (Toksvig)
    Ng = np.cross(gx, gy); Ng = Ng / np.maximum(np.linalg.norm(Ng, axis=-1, keepdims=True), 1e-12)
    Ng = np.where(((Ng * N).sum(-1) < 0)[..., None], -Ng, Ng)
    wgt = np.abs(Ng) ** 4; wgt /= np.maximum(wgt.sum(-1, keepdims=True), 1e-6); wgt = np.maximum(wgt - 0.03, 0); wgt /= np.maximum(wgt.sum(-1, keepdims=True), 1e-6)
    acc = np.zeros(u.shape + (4,), np.float32); var = np.zeros(u.shape, np.float32)
    for name, w, ofs, vk in (('pes_skin_pores_round', wR, 0.0, 1.0), ('pes_skin_pores_large', wG, 0.23, 1.0), ('pes_skin_forehead', wF, 0.61, 1.0),
                             ('pes_skin_crepe', wC, 0.11, 0.6), ('pes_skin_lips', wL, 0.37, 0.0), ('pes_skin_neck', wN, 0.83, 0.8)):
        if (w > 0.02).sum() == 0: continue
        # (21/12 noche) solo los pixeles de piel que usan este mosaico (acomodados en filas de 4096 para cv2.remap)
        sel = np.nonzero(((w > 0) & msk).ravel())[0]; nn = len(sel); sel = np.concatenate([sel, np.full(-nn % 4096, sel[-1])]).reshape(-1, 4096)
        qa, wa, ga = q.reshape(-1, 3)[sel], w.ravel()[sel], wgt.reshape(-1, 3)[sel]; qs = qa + ofs
        mX = _tile(name, qs[..., 2], qs[..., 1] + 0.31, lvl); mY = _tile(name, qs[..., 0] + 0.57, qs[..., 2] + 0.13, lvl); mZ = _tile(name, qs[..., 0], qs[..., 1], lvl)
        tX = mX[..., :3] * 2 - 1; tY = mY[..., :3] * 2 - 1; tZ = mZ[..., :3] * 2 - 1; wx, wy, wz = ga[..., 0], ga[..., 1], ga[..., 2]
        a4 = np.stack([wy * tY[..., 0] + wz * tZ[..., 0], wx * tX[..., 1] + wz * tZ[..., 1], wx * tX[..., 0] + wy * tY[..., 1],
                       wx * mX[..., 3] + wy * mY[..., 3] + wz * mZ[..., 3]], -1)
        acc.reshape(-1, 4)[sel.ravel()[:nn]] += (a4 * wa[..., None]).reshape(-1, 4)[:nn]
        if vk > 0:
            lX = np.linalg.norm(_tile(name, qa[..., 2], qa[..., 1] + 0.31, lvv)[..., :3] * 2 - 1, axis=-1); lY = np.linalg.norm(_tile(name, qa[..., 0] + 0.57, qa[..., 2] + 0.13, lvv)[..., :3] * 2 - 1, axis=-1)
            lZ = np.linalg.norm(_tile(name, qa[..., 0], qa[..., 1], lvv)[..., :3] * 2 - 1, axis=-1)
            var.reshape(-1)[sel.ravel()[:nn]] += (np.clip((1 - (wx * lX + wy * lY + wz * lZ)) * 8, 0, 1) * wa * vk).ravel()[:nn]
    dNm = acc[..., :3] - Ng * (acc[..., :3] * Ng).sum(-1, keepdims=True)
    near = np.clip((2.0 - mmpx) / 1.2, 0, 1); close = np.clip((0.4 - mmpx) / 0.25, 0, 1)
    wPore = np.clip(g2[..., 3] - g1[..., 3] - g2[..., 2], 0, 1); dens = 0.8 + (0.25 + g1[..., 0] - 0.8) * wPore
    skinM = 0.5 + 0.5 * zn[..., 3]
    str_ = 1.35 * near * 1.1 * skinM * dens * fuerza                                  # x94 = 1.35 del ini vivo
    Np = Nn + str_[..., None] * dNm; Np = Np / np.maximum(np.linalg.norm(Np, axis=-1, keepdims=True), 1e-9)
    poreA = acc[..., 3] * near * (0.5 + (0.3 + g1[..., 0] - 0.5) * wPore); poreC = poreA * close
    tz = g1[..., 2]
    rough = np.clip(1 + var * 0.30 / 0.42 + poreA * 0.20 / 0.42, 1, 2) * (1 + 0.12 * np.clip(poreA * 2 - 0.3, 0, 1))
    if srm_path and os.path.exists(srm_path):
        sr = _uv(_img(srm_path), u, v); rough = rough * np.clip(sr[..., 1] / 0.68, 0.45, 1.6); spec = np.clip(sr[..., 0] / 0.50, 0.2, 2.0)
    else: spec = np.ones_like(u)
    rough = rough * (0.42 + (0.33 - 0.42) * tz) / 0.42                                   # piso 0.42 / 0.33 en la zona T (grasa)
    spec = spec * (1 - 0.45 * poreC) * (0.95 + 0.17 * tz)
    # (21/12 noche) antes 1 - poreA: el fondo del poro quedaba en 0.1-0.2 y la micro sombra lo apagaba entero = puntos negros / rojos en la
    # nariz (Agustin: "los poros no me terminan de gustar"). Un poro real tapa ~30 % del cielo: MICROK 0.3.
    ao = 1 - np.clip(poreA, 0, 1) * float(os.environ.get('MICROK', '0.3'))
    okf = ok[..., None]
    return dict(N=np.where(okf, Np, N), rough=np.where(ok, rough, 1.0), spec=np.where(ok, spec, 1.0), ao=np.where(ok, ao, 1.0), ok=ok, poreA=poreA)
