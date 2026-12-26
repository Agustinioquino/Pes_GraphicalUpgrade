# PES21 FX (21/12 q6o44g) DETALLE DE PIEL DEL JUEGO EN LA VISTA PREVIA: normal map de la cara (face_nrm), poros por zona a tamano real
# (pes_pores.hlsli PesTriPores5: seis mosaicos de 20 mm triplanares sobre la posicion, pesos por las guias pes_face_pores / pores2 /
# zones), rugosidad (face_srm G + varianza del poro, Toksvig, piso 0.42 / 0.33 zona T como 5ce3), brillo cortado en el hueco del poro
# y micro sombra (Chan 2018, la del mod). Agustin 21/12 02:25: "falta un mapa de poros que se perciba con la luz"; "y un roughness".
# La vista previa no tenia NADA de esto (piel lisa con la textura sola): el juego si lo tiene desde los poros v6 (04/11).
# Signos del normal map de la cara medidos (21/12, integrabilidad + poros hundidos): x a lo largo de +dP/du, y a lo largo de -dP/dv.
import os as _os_pr; _PR=(_os_pr.environ.get('PESR') or _os_pr.path.join(_os_pr.path.dirname(_os_pr.path.dirname(_os_pr.path.abspath(__file__))),'datos')).replace('\\','/')   # (paquete render_pelo) raiz de los datos
import os, numpy as np, cv2
from PIL import Image
TEX = _PR+'/repo/package/PES21FX/textures/'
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

def _poros(q):                                            # poros_zonas.py: pendientes u / v + hueco (uint8), con niveles para lejos y la varianza que se pierde en cada uno
    if 'poros' not in _C:
        a = np.load(q); L = [a]; g = a[..., :2].astype(np.float32) / 255 * 3.2 - 1.6; S = [cv2.resize((g * g).sum(-1), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)]; del g
        while L[-1].shape[0] > 256: L.append(cv2.resize(L[-1], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)); S.append(cv2.resize(S[-1], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA))
        _C['poros'] = (L, S)
    return _C['poros']
def detalle(P, N, uv, msk, mmpx, nrm_path=os.environ.get('NRMTEX', _PR+'/tmp/mr/orig/face_nrm.png'), srm_path=os.environ.get('SRMTEX', _PR+'/tmp/mr/orig/face_srm.png'), fuerza=1.0):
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
    # (21/12 noche, Agustin: "faltan los detalles de microporos por zonas con la luz") cuanto relieve lleva cada zona (R mejilla / resto, G nariz y
    # menton, F frente, C parpados, L labios, N cuello; el entrecejo aparte) y una SEGUNDA capa mas fina (el mismo mosaico a 1 / 2.3 de tamano =
    # microporos y lineas de 0.05-0.2 mm) que solo mueve el BRILLO, no el color ni la sombra: se ve donde la luz roza y se apaga de lejos.
    ZG = [float(x) for x in os.environ.get('ZPORO', '1.35,1.45,0.95,1.0,0.8,1.1').split(',')]; ZM = [float(x) for x in os.environ.get('ZMICRO', '1.1,1.2,0.5,0.7,0.5,0.9').split(',')]
    px = os.environ.get('POROTEX', ''); px = px if px and os.path.exists(px) else ''    # poros uno por uno (poros_zonas.py): los mosaicos quedan para las lineas finas, casi sin sus poros iguales
    if px: ZG = [a * b for a, b in zip(ZG, (0.75, 0.25, 0.75, 1.0, 1.0, 0.8))]; ZM = [a * b for a, b in zip(ZM, (1.0, 0.5, 1.0, 1.0, 1.0, 1.0))]
    mic = np.clip((0.32 - mmpx) / 0.20, 0, 1) if os.environ.get('MICROZ', '1') == '1' else 0.0
    if os.environ.get('MICROZ', '1') != '1': ZG = [1.0] * 6
    gz = (wR * ZG[0] + wG * ZG[1] + wF * ZG[2] + wC * ZG[3] + wL * ZG[4] + wN * ZG[5]) * (1 - 0.45 * np.clip(zB[..., 1], 0, 1) * (os.environ.get('MICROZ', '1') == '1'))
    lvm = min(lvl + 1, 8); am = np.zeros(u.shape + (4,), np.float32)
    acc = np.zeros(u.shape + (4,), np.float32); var = np.zeros(u.shape, np.float32)
    for name, w, ofs, vk, zm in (('pes_skin_pores_round', wR, 0.0, 1.0, ZM[0]), ('pes_skin_pores_large', wG, 0.23, 1.0, ZM[1]), ('pes_skin_forehead', wF, 0.61, 1.0, ZM[2]),
                             ('pes_skin_crepe', wC, 0.11, 0.6, ZM[3]), ('pes_skin_lips', wL, 0.37, 0.0, ZM[4]), ('pes_skin_neck', wN, 0.83, 0.8, ZM[5])):
        if (w > 0.02).sum() == 0: continue
        # (21/12 noche) solo los pixeles de piel que usan este mosaico (acomodados en filas de 4096 para cv2.remap)
        sel = np.nonzero(((w > 0) & msk).ravel())[0]; nn = len(sel)
        if nn == 0: continue                                                           # la zona cae fuera de la piel visible (tomas de cerca)
        sel = np.concatenate([sel, np.full(-nn % 4096, sel[-1])]).reshape(-1, 4096)
        qa, wa, ga = q.reshape(-1, 3)[sel], w.ravel()[sel], wgt.reshape(-1, 3)[sel]; qs = qa + ofs
        mX = _tile(name, qs[..., 2], qs[..., 1] + 0.31, lvl); mY = _tile(name, qs[..., 0] + 0.57, qs[..., 2] + 0.13, lvl); mZ = _tile(name, qs[..., 0], qs[..., 1], lvl)
        tX = mX[..., :3] * 2 - 1; tY = mY[..., :3] * 2 - 1; tZ = mZ[..., :3] * 2 - 1; wx, wy, wz = ga[..., 0], ga[..., 1], ga[..., 2]
        a4 = np.stack([wy * tY[..., 0] + wz * tZ[..., 0], wx * tX[..., 1] + wz * tZ[..., 1], wx * tX[..., 0] + wy * tY[..., 1],
                       wx * mX[..., 3] + wy * mY[..., 3] + wz * mZ[..., 3]], -1)
        acc.reshape(-1, 4)[sel.ravel()[:nn]] += (a4 * wa[..., None]).reshape(-1, 4)[:nn]
        if mic > 0 and zm > 0:                                                         # girada 90 grados y a otra escala: no se repite a la vista con la primera
            qm = np.stack([qa[..., 1], qa[..., 2], qa[..., 0]], -1) * 2.3 + ofs * 1.7
            mX = _tile(name, qm[..., 0], qm[..., 1] + 0.31, lvm); mY = _tile(name, qm[..., 2] + 0.57, qm[..., 1] + 0.13, lvm); mZ = _tile(name, qm[..., 2], qm[..., 0], lvm)
            tX = mX[..., :3] * 2 - 1; tY = mY[..., :3] * 2 - 1; tZ = mZ[..., :3] * 2 - 1
            a4 = np.stack([wy * tY[..., 0] + wz * tZ[..., 0], wx * tX[..., 1] + wz * tZ[..., 1], wx * tX[..., 0] + wy * tY[..., 1], wx * mX[..., 3] + wy * mY[..., 3] + wz * mZ[..., 3]], -1)
            am.reshape(-1, 4)[sel.ravel()[:nn]] += (a4 * (wa * zm)[..., None]).reshape(-1, 4)[:nn]
        if vk > 0:
            lX = np.linalg.norm(_tile(name, qa[..., 2], qa[..., 1] + 0.31, lvv)[..., :3] * 2 - 1, axis=-1); lY = np.linalg.norm(_tile(name, qa[..., 0] + 0.57, qa[..., 2] + 0.13, lvv)[..., :3] * 2 - 1, axis=-1)
            lZ = np.linalg.norm(_tile(name, qa[..., 0], qa[..., 1], lvv)[..., :3] * 2 - 1, axis=-1)
            var.reshape(-1)[sel.ravel()[:nn]] += (np.clip((1 - (wx * lX + wy * lY + wz * lZ)) * 8, 0, 1) * wa * vk).ravel()[:nn]
    dNm = acc[..., :3] - Ng * (acc[..., :3] * Ng).sum(-1, keepdims=True)
    near = np.clip((2.0 - mmpx) / 1.2, 0, 1); close = np.clip((0.4 - mmpx) / 0.25, 0, 1)
    wPore = np.clip(g2[..., 3] - g1[..., 3] - g2[..., 2], 0, 1); dens = 0.8 + (0.25 + g1[..., 0] - 0.8) * wPore
    skinM = 0.5 + 0.5 * zn[..., 3]
    str_ = 1.35 * near * 1.1 * skinM * dens * fuerza * gz                                  # x94 = 1.35 del ini vivo
    hueco = 0.0; varp = 0.0
    if px:
        L, S = _poros(px); k = int(np.clip(np.round(np.log2(max(mmpx / 0.085, 1.0))), 0, len(L) - 1)); g = _uv(L[k], u, v).astype(np.float32) / 255; kp = float(os.environ.get('POROK', '1.6')) * near * skinM * fuerza / 0.9
        gu, gv = (g[..., 0] * 3.2 - 1.6) * kp, (g[..., 1] * 3.2 - 1.6) * kp; hueco = g[..., 2] * np.clip(kp, 0, 1); Nn = Nn - gu[..., None] * Tu - gv[..., None] * Bv; Nn = Nn / np.maximum(np.linalg.norm(Nn, axis=-1, keepdims=True), 1e-9)
        if k > 0: varp = np.clip(_uv(S[k - 1], u, v) * kp * kp - gu * gu - gv * gv, 0, 0.5)      # poros mas chicos que un pixel: el relieve perdido pasa a aspereza
    Np = Nn + str_[..., None] * dNm; Np = Np / np.maximum(np.linalg.norm(Np, axis=-1, keepdims=True), 1e-9)
    Ns = Np; cavM = 0.0
    if np.max(mic) > 0:
        dM = am[..., :3] - Ng * (am[..., :3] * Ng).sum(-1, keepdims=True); Ns = Np + (1.35 * float(os.environ.get('MICROZK', '1.8')) * mic * skinM)[..., None] * dM; Ns = Ns / np.maximum(np.linalg.norm(Ns, axis=-1, keepdims=True), 1e-9)
        cavM = np.clip(am[..., 3], 0, 1) * mic
    poreA = acc[..., 3] * near * (0.5 + (0.3 + g1[..., 0] - 0.5) * wPore); poreA = np.clip(poreA * (0.35 if px else 1.0) + 0.30 * hueco, 0, 1); poreC = poreA * close
    tz = g1[..., 2]
    rough = np.sqrt(1 + 1.5 * varp) * np.clip(1 + var * 0.30 / 0.42 + poreA * 0.20 / 0.42, 1, 2) * (1 + 0.12 * np.clip(poreA * 2 - 0.3, 0, 1))
    if srm_path and os.path.exists(srm_path):
        sr = _uv(_img(srm_path), u, v); rough = rough * np.clip(sr[..., 1] / 0.68, 0.45, 1.6); spec = np.clip(sr[..., 0] / 0.50, 0.2, 2.0)
    else: spec = np.ones_like(u)
    rough = rough * (0.42 + (0.33 - 0.42) * tz) / 0.42                                   # piso 0.42 / 0.33 en la zona T (grasa)
    # (21/12 noche, Agustin: "que paso con el roughness map") el face_srm original va de 0.60 a 0.80 en toda la cara (medido): todas las zonas brillaban
    # igual. RZONA = por cuanto se multiplica la aspereza en R mejilla / resto, G nariz y menton, F frente, C parpados, L labios, N cuello (estimado:
    # nariz y frente grasas, mejilla y cuello mates, labio humedo), mas parches de grasa de 2-6 mm (g1.x). El mapa original sigue debajo.
    if os.environ.get('RZONA', '1') != '0':
        RZ = [float(x) for x in os.environ.get('RZONA', '1.12,0.86,1.02,0.96,0.70,1.15').split(',')]
        rz = wR * RZ[0] + wG * RZ[1] + wF * RZ[2] + wC * RZ[3] + wL * RZ[4] + wN * RZ[5]
        rough = rough * rz * (1 + 0.22 * (0.5 - np.clip(g1[..., 0], 0, 1))); spec = np.maximum(spec, 0.9 * wL) * (1 + 0.25 * np.clip(1 - rz, 0, 0.4))
    # (21/12, informe; Weyrich 2006, 149 personas: el brillo mas fuerte esta en nariz, cejas, parpados, labios y frente) la SRM original lo tiene al reves
    # (mejilla 170, nariz 140, labio 76 de 255). ZBRILLO: R mejilla / resto, G nariz y menton, F frente, C parpados, L labios, N cuello.
    ZB = [float(x) for x in os.environ.get('ZBRILLO', '0.86,1.24,1.02,1.12,1.25,0.90').split(',')]
    spec = spec * (wR * ZB[0] + wG * ZB[1] + wF * ZB[2] + wC * ZB[3] + wL * ZB[4] + wN * ZB[5])
    spec = spec * (1 - 0.45 * poreC) * (0.95 + 0.17 * tz)
    # de cerca el relieve se ve de verdad (dos capas de normal): la aspereza ya no tiene que representarlo, el brillo queda mas cerrado y rompe en los poros
    rough = rough * (1 - 0.12 * mic); spec = spec * (1 - 0.35 * cavM)
    # (21/12 noche) antes 1 - poreA: el fondo del poro quedaba en 0.1-0.2 y la micro sombra lo apagaba entero = puntos negros / rojos en la
    # nariz (Agustin: "los poros no me terminan de gustar"). Un poro real tapa ~30 % del cielo: MICROK 0.3.
    ao = 1 - np.clip(poreA, 0, 1) * float(os.environ.get('MICROK', '0.3'))
    if px: ao = ao * (1 - 0.05 * hueco)                                                # poro propio: su hondura si se conoce (los grandes de la nariz tapan mas que los de la frente)
    okf = ok[..., None]
    return dict(N=np.where(okf, Np, N), Ns=np.where(okf, Ns, N), rough=np.where(ok, rough, 1.0), spec=np.where(ok, spec, 1.0), ao=np.where(ok, ao, 1.0), ok=ok, poreA=poreA)
