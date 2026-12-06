# pes_limb_micro_m.dds (1024 RGBA8 con mips): RGB = mascara de zonas (mask_micro.py), A = oclusion (2048 -> 1024)
# uso: python3 write_mask.py <mask rgb 1024 .npy> <ao 2048 .npy> <salida.dds>
import sys, struct, numpy as np
M = np.load(sys.argv[1]).astype(np.float64)[..., :3] / 255.0; ao = np.load(sys.argv[2]).astype(np.float64) / 255.0
img = np.concatenate([M, ao.reshape(1024, 2, 1024, 2).mean((1, 3))[..., None]], 2); mips = []
while True:
    mips.append(img)
    if img.shape[0] <= 1: break
    img = (img[0::2, 0::2] + img[1::2, 0::2] + img[0::2, 1::2] + img[1::2, 1::2]) * 0.25
hdr = struct.pack('<4sI I I I I I I 11I', b'DDS ', 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x8, 1024, 1024, 4096, 0, len(mips), *([0] * 11))
pf = struct.pack('<I I 4s I I I I I', 32, 0x41, b'\0\0\0\0', 32, 0x000000ff, 0x0000ff00, 0x00ff0000, 0xff000000)
caps = struct.pack('<I I I I I', 0x1000 | 0x400000 | 0x8, 0, 0, 0, 0)
with open(sys.argv[3], 'wb') as f:
    f.write(hdr + pf + caps)
    for m_ in mips: f.write((np.clip(m_, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
print('ok', sys.argv[3])
