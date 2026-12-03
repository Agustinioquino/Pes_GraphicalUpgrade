# PES21 FX (03/12) - MAS DETALLE EN LAS TEXTURAS DEL TORSO (pedido de Agustin: mejorar el modelo, paso 3).
# El color del torso (torso_N_bsm, 4096, 0.33 mm por texel) solo tiene manchas grandes: de cerca la piel se ve lisa y lavada,
# mientras el normal map (torsob_nrm) ya trae el grano de la piel. Aca el detalle se saca de ESE relieve, para que color, brillo
# y relieve coincidan:
#   1) altura del normal map (integrada por Fourier, Frankot-Chellappa), solo la parte fina (0.3..2 mm): poros y surquitos
#   2) color: SOLO un moteado fino de 1-4 mm (melanina / capilares) muy suave; los poros NO se oscurecen (Agustin: 'los poros no
#      son negros'); multiplicativo, asi cada tono (1..6) conserva su color medio
#   3) brillo (torsob_srm, R brillo / G rugosidad): los huecos un poco menos brillantes y mas asperos (cortan el reflejo)
# Solo adentro de las islas UV del torso (mallas 1-3 del cuerpo); lo demas de la textura queda igual. El normal map NO cambia.
# Uso: python3 torso_textura_detalle.py <carpeta #windx11 con torso_N_bsm / torsob_nrm / torsob_srm .ftex> <cuerpo_a_1.fmdl> <salida>
import sys, os, zlib, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '..'), os.path.join(HERE, '..', '..')]
from ftex import Ftex
from fmdl import Fmdl, meshes
import texio
from scipy.ndimage import gaussian_filter, binary_dilation
from PIL import Image, ImageDraw
import etcpak

CAV_COLOR, CAV_RED, MOTTLE, CAV_SPEC, CAV_ROUGH = 0.0, 0.0, 0.012, 0.10, 0.06   # 03/12 Agustin: 'los poros no son negros' -> el color NO se oscurece en los huecos

def mascara(fmdl, W, H):
    im = Image.new("L", (W, H), 0); dr = ImageDraw.Draw(im)
    for k, m in enumerate(meshes(Fmdl(fmdl))):
        if k not in (1, 2, 3): continue
        U = m["uv"][:, :2] * [W, H]
        for f in m["faces"].reshape(-1, 3): dr.polygon([tuple(U[i]) for i in f], fill=255)
    M = np.asarray(im) > 0
    M = binary_dilation(M, iterations=6)                       # cubre el borde de las islas (filtrado de las mips)
    return gaussian_filter(M.astype(np.float32), 2.0)

def altura(nrm):
    sx = nrm[..., 0] * 2 - 1; sy = nrm[..., 1] * 2 - 1           # pendientes (rojo = +T, verde = +B)
    H, W = sx.shape; fy = np.fft.fftfreq(H)[:, None]; fx = np.fft.fftfreq(W)[None, :]
    den = (fx * fx + fy * fy); den[0, 0] = 1
    Z = (-1j * fx * np.fft.fft2(-sx) - 1j * fy * np.fft.fft2(-sy)) / (2 * np.pi * den); Z[0, 0] = 0
    return np.real(np.fft.ifft2(Z)).astype(np.float32)

def mips_rgba(a, n):
    out = [a]
    for _ in range(1, n):
        p = out[-1]; h, w = p.shape[0] // 2, p.shape[1] // 2
        if h < 1 or w < 1: break
        out.append(p[:2 * h, :2 * w].reshape(h, 2, w, 2, -1).mean((1, 3)))
    return out

def codificar(F, img, comp):
    m = mips_rgba(img.astype(np.float32), F.mipCount); blocks = []
    for i, p in enumerate(m):
        u8 = np.ascontiguousarray((np.clip(p, 0, 1) * 255 + 0.5).astype(np.uint8))
        h, w = u8.shape[:2]
        if h < 4 or w < 4:                                          # mips de menos de 4 px: se rellenan a 4x4
            pad = np.zeros((max(4, h), max(4, w), 4), np.uint8); pad[:h, :w] = u8; pad[h:, :] = pad[h - 1:h, :]; pad[:, w:] = pad[:, w - 1:w]; u8 = pad
        b = comp(u8.tobytes(), u8.shape[1], u8.shape[0])
        assert len(b) == len(F.mips[i]), (i, len(b), len(F.mips[i]))
        blocks.append(b)
    F.mips = blocks
    return F.to_bytes(chunk=65536, small_first=True)

def main(src, fmdl, out):
    os.makedirs(out, exist_ok=True)
    nrm = texio.load_ftex(os.path.join(src, "torsob_nrm.ftex")); H, W = nrm.shape[:2]
    M = mascara(fmdl, W, H)
    h = altura(nrm)
    fino = h - gaussian_filter(h, 6.0)                              # 0.3..2 mm
    fino = gaussian_filter(fino, 0.6)
    s = fino[M > 0.5].std(); fino /= s
    sk = np.mean(fino[M > 0.5] ** 3)
    if sk > 0: fino = -fino                                        # los poros son pozos: la cola larga va para abajo
    cav = np.clip(-fino, 0, 3) / 3                                 # 0..1 en los huecos
    rng = np.random.default_rng(7)
    mot = sum(gaussian_filter(rng.standard_normal((H, W)).astype(np.float32), s_) * w_ for s_, w_ in ((3.0, 1.0), (6.0, 0.8), (12.0, 0.6)))
    mot /= mot[M > 0.5].std()
    red = gaussian_filter(rng.standard_normal((H, W)).astype(np.float32), 5.0); red /= red[M > 0.5].std()
    print("relieve: asimetria %.2f (%s), huecos > 0.5: %.1f %% del torso" % (sk, "invertido" if sk > 0 else "tal cual", 100 * (cav[M > 0.5] > 0.5).mean()))
    # color: oscurecer huecos, apenas mas rojo en ellos; moteado fino
    lum = 1 - CAV_COLOR * cav + MOTTLE * mot
    fac = np.stack([lum * (1 + CAV_RED * CAV_COLOR * cav + 0.006 * red), lum, lum * (1 - 0.004 * red)], -1)
    fac /= fac[M > 0.5].mean(0)                                    # el color medio del torso no cambia
    fac = 1 + (fac - 1) * M[..., None]
    for n in range(1, 7):
        fn = "torso_%d_bsm.ftex" % n; F = Ftex(open(os.path.join(src, fn), "rb").read())
        a = texio.load_ftex(os.path.join(src, fn)); b = a.copy(); b[..., :3] = np.clip(a[..., :3] * fac, 0, 1)
        d = codificar(F, b, etcpak.compress_bc7); open(os.path.join(out, fn), "wb").write(d)
        sel = M > 0.5
        print("%s: color medio del torso %s -> %s | %d B CRC %08X" % (fn, np.round(a[sel, :3].mean(0), 4), np.round(b[sel, :3].mean(0), 4), len(d), zlib.crc32(d)))
    fn = "torsob_srm.ftex"; F = Ftex(open(os.path.join(src, fn), "rb").read()); a = texio.load_ftex(os.path.join(src, fn)); b = a.copy()
    b[..., 0] = np.clip(a[..., 0] * (1 - CAV_SPEC * cav * M), 0, 1)
    b[..., 1] = np.clip(a[..., 1] + CAV_ROUGH * cav * M, 0, 1)
    d = codificar(F, b, etcpak.compress_bc1); open(os.path.join(out, fn), "wb").write(d)
    print("%s: brillo %.4f -> %.4f, rugosidad %.4f -> %.4f | %d B CRC %08X" % (fn, a[M > 0.5, 0].mean(), b[M > 0.5, 0].mean(), a[M > 0.5, 1].mean(), b[M > 0.5, 1].mean(), len(d), zlib.crc32(d)))

if __name__ == "__main__": main(*sys.argv[1:4])
