# Escaneos Artec 3D (CC BY 3.0, "This 3D model by Artec Group inc. (www.artec3d.com)") -> npz (mm, como vienen)
import numpy as np, sys, struct, re
D = '/tmp/scan/'; O = '/home/user/w/scan/'
def ply(p):
    raw = open(p, 'rb').read(); h = raw.index(b'end_header\n') + 11; hdr = raw[:h].decode('latin-1')
    nv = int(re.search(r'element vertex (\d+)', hdr).group(1)); nf = int(re.search(r'element face (\d+)', hdr).group(1))
    V = np.frombuffer(raw, '<f4', nv * 3, h).reshape(nv, 3).astype(np.float64)
    fd = np.frombuffer(raw, np.dtype([('n', 'u1'), ('i', '<i4', 3)]), nf, h + nv * 12)
    assert (fd['n'] == 3).all(); return V, fd['i'].astype(np.int64)
def obj(p):
    V = []; F = []
    with open(p) as f:
        for ln in f:
            if ln.startswith('v '): V.append(ln.split()[1:4])
            elif ln.startswith('f '): F.append([int(t.split('/')[0]) - 1 for t in ln.split()[1:4]])
    return np.array(V, float), np.array(F, np.int64)
def stl(p):
    raw = open(p, 'rb').read(); n = struct.unpack('<I', raw[80:84])[0]
    a = np.frombuffer(raw, np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]), n, 84)
    P = a['v'].reshape(-1, 3).astype(np.float64)
    q = np.round(P, 4); u, inv = np.unique(q, axis=0, return_inverse=True)
    return u, inv.reshape(-1, 3)
for nm, (V, F) in (('hand', ply(D + 'hand_ply/Hand.ply/Hand.ply')), ('top_hand', obj(D + 'top_hand/Top of hand OBJ/top_of_hand.obj')),
                   ('arm', stl(D + 'arm_stl/arm stl/arm.stl'))):
    np.savez(O + nm + '.npz', V=V, F=F)
    e = np.linalg.norm(V[F[:, 0]] - V[F[:, 1]], axis=1)
    print('%-9s %7d v %7d tri  tamano %s mm  arista mediana %.2f mm' % (nm, len(V), len(F), np.round(np.ptp(V, 0), 1), np.median(e)))
