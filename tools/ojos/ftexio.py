# PES21 FX (14/12 68b8mw) leer / escribir FTEX de los ojos con tools/ftex.py: decodifica con Pillow (DDS en memoria) y escribe
# BC7 (formato 11 del Fox Engine, el que usan las texturas propias de cada cara), BC3 o BC1 con mips, cabecera de la ftex original.
import os, sys, io, struct
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ftex


def load(path):
    """-> (Ftex, RGBA uint8 HxWx4 de la mip 0)"""
    f = ftex.Ftex(open(path, "rb").read())
    if f.fmt in (2, 3, 4): dds = ftex.dxt_to_dds(f, mip0only=True)
    elif f.fmt == 0: return f, np.frombuffer(f.mips[0], np.uint8).reshape(f.h, f.w, 4)[..., [2, 1, 0, 3]].copy()
    else:
        dx = {11: 98, 9: 83, 8: 80}[f.fmt]
        hdr = struct.pack("<4sIIIIIII", b"DDS ", 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x80000, f.h, f.w, len(f.mips[0]), 0, 1) + b"\0" * 44
        hdr += struct.pack("<II4sIIIII", 32, 0x4, b"DX10", 0, 0, 0, 0, 0) + struct.pack("<IIIII", 0x1000, 0, 0, 0, 0)
        dds = hdr + struct.pack("<IIIII", dx, 3, 0, 1, 0) + f.mips[0]
    im = Image.open(io.BytesIO(dds)); im.load()
    return f, np.asarray(im.convert("RGBA")).copy()


def mips(img, gama=2.2):
    """cadena de mips por promedio de 2x2 (en lineal aproximado: gamma 2.2 solo para el color, alfa lineal; gama 1 = datos: normal, brillo)"""
    out = [img]
    a = img.astype(np.float32) / 255.0
    while a.shape[0] > 1 or a.shape[1] > 1:
        h, w = max(1, a.shape[0] // 2), max(1, a.shape[1] // 2)
        b = a[:h * 2 or 1, :w * 2 or 1]
        if a.shape[0] > 1 and a.shape[1] > 1:
            lin = np.concatenate([b[..., :3] ** gama, b[..., 3:]], -1).reshape(h, 2, w, 2, 4).mean((1, 3))
            a = np.concatenate([lin[..., :3] ** (1 / gama), lin[..., 3:]], -1)
        else:
            a = b.reshape(h, -1, w, b.shape[1] // w, 4).mean((1, 3))
        out.append((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
    return out


def save(template, img, path, fmt=11, mipcount=None, gama=2.2, id_de=None):
    """img RGBA uint8 -> ftex con la cabecera de 'template' (Ftex), formato 11 BC7 / 4 BC3 / 2 BC1. id_de = Ftex original: copia sus mips de 64 px para abajo.
    (22/12) La DLL reconoce cada cara por la huella del mip de 64 px de su normal (facegen.cpp HashFaceTexture): si cambia, la cara pierde
    su mapa de piel propio, sus cejas guardadas y sus texturas en alta."""
    import etcpak
    enc = {11: etcpak.compress_bc7, 4: etcpak.compress_bc3, 2: etcpak.compress_bc1}[fmt]
    data = []
    for m in mips(img, gama):
        h, w = m.shape[:2]; ph, pw = max(4, (h + 3) // 4 * 4), max(4, (w + 3) // 4 * 4)
        if (ph, pw) != (h, w): m = np.pad(m, ((0, ph - h), (0, pw - w), (0, 0)), mode="edge")
        data.append(bytes(enc(np.ascontiguousarray(m).tobytes(), pw, ph)))
        if mipcount and len(data) >= mipcount: break
    if id_de is not None:
        k = next(i for i in range(16) if max(img.shape[1] >> i, img.shape[0] >> i) <= 64); o = [m for i, m in enumerate(id_de.mips) if max(id_de.w >> i, id_de.h >> i) <= 64]
        assert id_de.fmt == fmt and len(o[0]) == len(data[k]); data[k:] = (o + data[k + len(o):])[:len(data) - k]
    f = ftex.Ftex(template.to_bytes())
    f.fmt, f.w, f.h, f.d = fmt, img.shape[1], img.shape[0], 1
    f.mips = data
    open(path, "wb").write(f.to_bytes(chunk=65536, small_first=True))


def huella(f):
    """la misma cuenta que HashFaceTexture de la DLL (FNV-1a del mip de 64 px)"""
    k = next(i for i in range(16) if max(f.w >> i, f.h >> i) <= 64); x = 1469598103934665603
    for b in f.mips[k]: x = ((x ^ b) * 1099511628211) & 0xffffffffffffffff
    return "%012x" % (x & 0xffffffffffff)
