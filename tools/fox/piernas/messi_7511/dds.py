import sys, struct, numpy as np, etcpak
from PIL import Image
def write_bc7(path, rgba):
    h, w = rgba.shape[:2]; im = Image.fromarray(rgba, 'RGBA'); mips = []
    while True:
        a = np.ascontiguousarray(np.array(im))
        hh, ww = a.shape[:2]; ph, pw = (hh + 3) // 4 * 4, (ww + 3) // 4 * 4
        if (ph, pw) != (hh, ww): a = np.pad(a, ((0, ph - hh), (0, pw - ww), (0, 0)), mode='edge')
        mips.append(etcpak.compress_bc7(a.tobytes(), pw, ph))
        if ww == 1 and hh == 1: break
        im = im.resize((max(1, ww // 2), max(1, hh // 2)), Image.LANCZOS)
    hdr = bytearray(148); hdr[:4] = b'DDS '
    struct.pack_into('<IIIIIII', hdr, 4, 124, 0x00021007, h, w, w * h, 0, len(mips))   # como el arm_bsm.dds de la cara (BC7 = 1 byte por pixel)
    struct.pack_into('<II4s', hdr, 76, 32, 4, b'DX10')
    struct.pack_into('<I', hdr, 108, 0x401008)
    struct.pack_into('<IIIII', hdr, 128, 98, 3, 0, 1, 0)
    open(path, 'wb').write(bytes(hdr) + b''.join(mips))
if __name__ == '__main__':
    a = np.array(Image.open(sys.argv[1]).convert('RGBA')); write_bc7(sys.argv[2], a)
