# (24/12 vcc50i) Va con tobillo_pie.py. La pierna entera (19/12) llega hasta el botin y sigue solo a la canilla; la media, desde
# hoy, vuelve a seguir al pie por debajo de y 0.21 como la de Konami (los botines estan hechos para eso). Con el tobillo doblado la
# piel de ahi abajo atravesaria la media (medido con 57 animaciones: hasta 23 mm). Esa piel nunca se ve (la media mas corta del
# juego llega a y 0.30): se ANULAN sus triangulos (a, a, a), en la piel y en la malla de suciedad. No se mueve ningun vertice ni
# cambia la cantidad de indices (la DLL reconoce la pierna por esa cantidad) ni los datos por vertice (pes_limb / pes_var).
# Uso: python3 pierna_sin_tobillo.py <thigh_*.fmdl> <salida.fmdl> [Y = 0.205]
import sys, os, struct, zlib, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fmdl import Fmdl, meshes
def main(src, dst, Y=0.205):
    f = Fmdl(src); d = bytearray(f.d); A = meshes(f)
    cnt, off = f.b0[3]; nb, bo = f.b0[14]; base, _ = f.b1[2]
    ib = [b for b in (struct.unpack_from('<IIII', f.d, bo + 16 * i) for i in range(nb)) if b[0] == 1][0]
    rep = []
    for k, a in enumerate(A):
        fa = np.asarray(a['faces']).copy(); P = a['pos']
        ya = (fa[:, 0] == fa[:, 1]) | (fa[:, 1] == fa[:, 2])
        q = (P[fa][:, :, 1] < Y).all(1) & ~ya
        fa[q] = fa[q][:, [0, 0, 0]]
        ff, fc = struct.unpack_from('<II', f.d, off + 0x30 * k + 0x10); assert fc == fa.size, (k, fc, fa.size)
        o = base + ib[2] + 2 * ff; assert bytes(d[o:o + 2 * fc]) == np.asarray(a['faces']).astype('<u2').tobytes(), 'los indices leidos no son los del archivo'
        d[o:o + 2 * fc] = fa.astype('<u2').tobytes()
        rep.append('malla %d: %d indices, anulados %d de %d triangulos (habia %d)' % (k, fc, int(q.sum()), len(fa), int(ya.sum())))
    assert len(d) == len(f.d); open(dst, 'wb').write(bytes(d))
    B = meshes(Fmdl(dst)); assert all(np.array_equal(a['pos'], b['pos']) and len(a['faces']) == len(b['faces']) for a, b in zip(A, B))
    print('%s %08X -> %08X  %s' % (os.path.basename(src), zlib.crc32(f.d), zlib.crc32(bytes(d)), ' | '.join(rep)))
if __name__ == '__main__': main(sys.argv[1], sys.argv[2], *(float(x) for x in sys.argv[3:4]))
