# (15/12 tc7k1c) hair_high de Messi (face.fpk v7 -> v8): marca las hebras de la BARBA con color de vertice G = 255 (las demas hebras
# quedan 0, las tarjetas del juego traen B = 128). Barba = hebra (componente conexa) con mas de la mitad de sus vertices pesados
# (> 0.05) a huesos skf_* (mandibula, labios, mejillas). Se saltean 0 / 1 (piel / casquete) y 23-25 (cejas y pestanas).
# Los shaders del pelo (02f1 / c75f) apagan esas hebras de lejos (fila 653). Solo cambia bytes del color: mismo tamano.
# Uso: python barba_marcar_cerca.py <face.fpk v7> <face.fpk salida>
import sys, struct, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'fox'))
import fmdl, fpk_edit, numpy as np, tempfile
src = open(sys.argv[1], 'rb').read(); f = fpk_edit.read(src)
ent = [e for e in f['ents'] if e[0].endswith('hair_high.fmdl')][0]
p = tempfile.mktemp(); open(p, 'wb').write(ent[1])
F = fmdl.Fmdl(p); d = bytearray(F.d); ms = fmdl.meshes(F)
skf = np.array([b['name'].startswith('skf_') for b in F.bones])
cnt, off = F.b0[3]; _, mfa_off = F.b0[9]; _, mf_off = F.b0[10]; _, vf_off = F.b0[11]; bo_cnt, bo_off = F.b0[14]
buf_base, _ = F.b1[2]; bufs = [struct.unpack_from("<IIII", d, bo_off + 16 * i) for i in range(bo_cnt)]
def colloc(m):
    e = d[off + 0x30 * m: off + 0x30 * (m + 1)]; _, _, index, _ = struct.unpack_from("<HHHH", e, 4)
    nmf, nvf, _, _, fmf, fvf = struct.unpack_from("<BBBBHH", d, mfa_off + 8 * index)
    vfs = [struct.unpack_from("<BBH", d, vf_off + 4 * (fvf + i)) for i in range(nvf)]; vi = 0
    for k in range(nmf):
        bidx, nf, stride, typ, moff = struct.unpack_from("<BBBBI", d, mf_off + 8 * (fmf + k))
        for usage, fmt, voff in vfs[vi:vi + nf]:
            if usage == 3: return buf_base + bufs[bidx][2] + moff + voff, stride
        vi += nf
tot = 0
for i, m in enumerate(ms):
    if m['mat'] != 0 or i in (0, 1, 23, 24, 25): continue
    n = m['nvert']; vb = np.zeros(n, bool)
    for k in range(4): vb |= (m['w'][:, k] > 0.05) & skf[m['idx'][:, k]]
    if not vb.any(): continue
    par = np.arange(n)
    def find(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    for a, b, c in m['faces']:
        for u, v in ((a, b), (b, c)):
            ru, rv = find(u), find(v)
            if ru != rv: par[ru] = rv
    root = np.array([find(x) for x in range(n)])
    frac = np.bincount(root, weights=vb, minlength=n) / np.maximum(np.bincount(root, minlength=n), 1)
    base, stride = colloc(i)
    for v in np.where(frac[root] > 0.5)[0]:
        q = base + v * stride; assert d[q] == 0 and d[q + 2] == 0; d[q + 1] = 255
    tot += int((frac[root] > 0.5).sum())
ent[1] = bytes(d); open(sys.argv[2], 'wb').write(fpk_edit.write(f)); print('vertices de barba marcados:', tot)
