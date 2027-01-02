# (16/12, Agustin: corte en diagonal en el gemelo, piel lisa anaranjada de un lado; "parece tatuaje" en Messi)
# CAUSA: la malla 1 de cada thigh_* (skin_dirt, la capa de barro) tiene los mismos vertices que la piel. La piel se mueve en el VS
# (forma A / C del jugador, tension, bulto del musculo) y la capa de barro no hace lo mismo: donde la piel queda adentro de su
# forma B, la capa de barro (lisa, sin poros, con manchas del barro) queda por fuera y se ve; el borde es la linea donde cruzan.
# ARREGLO: la capa de barro va siempre por DEBAJO de la piel en cualquier forma: B + normal * (min(0, A.n, C.n) - MARGEN).
# Sus datos de variantes (pes_var_thigh2_*_dirt.dds) quedan con el reposo nuevo y sin desplazamientos (no se mueve).
# Lo que se pierde: el barro de las piernas (Konami) deja de verse.
# Uso: python3 dirt_adentro.py carpeta_fmdl [carpeta_dds]   (cambia los thigh_short / middle / long.fmdl y sus *_dirt.dds)
import sys, os, struct, numpy as np
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox'); sys.path.insert(0, '/home/user/w')
import types; sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
import subdividir_publico as SP
from fmdl import Fmdl, meshes
from scipy.spatial import cKDTree
MARGEN = 0.003   # m: cubre el hueco de atras de la rodilla del bulto (-2 mm) y la diferencia de normales

def rd(p):
    b = open(p, 'rb').read(); h, w = struct.unpack_from('<II', b, 12)
    return b[:148], np.frombuffer(b, np.float32, count=h * w * 4, offset=148).reshape(h, w, 4).copy()

def wr(p, hdr, D):
    open(p, 'wb').write(bytes(hdr) + np.ascontiguousarray(D, np.float32).tobytes())

def pos_offsets(F, m):
    """direccion en el archivo de la posicion (float32 x3) de cada vertice de la malla m"""
    d = F.d; M = SP.read_mesh(F, m)
    vf = [v for v in M['vfs'] if v['usage'] == 0][0]; st = M['streams'][vf['s']]
    bufs = [struct.unpack_from('<IIII', d, F.b0[14][1] + 16 * i) for i in range(F.b0[14][0])]
    a = F.b1[2][0] + bufs[st['bidx']][2] + st['moff'] + vf['voff']
    return a + np.arange(M['nvert']) * st['stride'], vf['fmt']

def arreglar(fmdl_path, var_main, var_dirt=None):
    """var_dirt None: solo el fmdl (Messi: su propia piel, mismos vertices y orden que la comun)"""
    F = Fmdl(fmdl_path); M = meshes(F)
    if len(M) < 2: return 'sin malla dirt'
    _, V = rd(var_main)
    N = V[8, :, :3].astype(np.float64); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    sA = (V[1, :, :3] * N).sum(1); sC = (V[4, :, :3] * N).sum(1)
    s = np.minimum(0.0, np.minimum(sA, sC)) - MARGEN
    Pm = M[0]['pos'].astype(np.float64); Pd = M[1]['pos'].astype(np.float64)
    assert len(Pm) == len(N), (len(Pm), len(N))
    dd, ii = cKDTree(Pm).query(Pd); assert dd.max() < 1e-5, ('la dirt no coincide con la piel (ya arreglada?)', dd.max())
    Nm = M[0]['nrm'][:, :3].astype(np.float64); Nm /= np.linalg.norm(Nm, axis=1, keepdims=True) + 1e-12
    Pn = Pd + Nm[ii] * s[ii][:, None]
    offs, fmt = pos_offsets(F, 1); assert fmt == 1 and len(offs) == len(Pn)
    b = bytearray(open(fmdl_path, 'rb').read())
    for o, p in zip(offs, Pn.astype(np.float32)): b[o:o + 12] = p.tobytes()
    open(fmdl_path, 'wb').write(bytes(b))
    if var_dirt:
        hd, D = rd(var_dirt); assert D.shape[1] == len(Pn)
        assert np.abs(D[0, :, :3] - Pd).max() < 1e-5
        D2 = D.copy(); D2[0, :, :3] = Pn; D2[1, :, :3] = 0; D2[4, :, :3] = 0; D2[7, :, :3] = 0
        wr(var_dirt, hd, D2)
    chk = meshes(Fmdl(fmdl_path))[1]['pos']; assert np.abs(chk - Pn).max() < 1e-6
    return 'dirt %d v adentro %.1f..%.1f mm (mediana %.1f)' % (len(Pn), -s[ii].max() * 1000, -s[ii].min() * 1000, -np.median(s[ii]) * 1000)

if __name__ == '__main__':
    fd = sys.argv[1]; td = sys.argv[2] if len(sys.argv) > 2 else os.path.join(fd, 'textures')
    for ln in ('short', 'middle', 'long'):
        print(ln, arreglar(os.path.join(fd, 'thigh_%s.fmdl' % ln), os.path.join(td, 'pes_var_thigh2_%s.dds' % ln),
                           os.path.join(td, 'pes_var_thigh2_%s_dirt.dds' % ln)))
