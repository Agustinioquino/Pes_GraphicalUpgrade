# Exporta las mallas de piel (fox_skin_mat) de un face_high.fmdl al formato de prueba de probar_horneado_dll (SKB1) y convierte la
# salida RGBA cruda en imagenes legibles. Uso:
#   python3 exportar_malla.py exportar face_high.fmdl malla.skb [--sin-normales]
#   python3 exportar_malla.py ver salida.rgba res carpeta_salida
import sys, os, struct, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "fox"))
import fmdl
def exportar(src, dst, conN=True):
    f = fmdl.Fmdl(src); ms = fmdl.meshes(f)
    cnt, off = f.b0[4]; matname = [f.strings[struct.unpack_from('<H', f.d, off + i * 0x10)[0]] for i in range(cnt)]
    P, N, U, F, starts = [], [], [], [], []; base = 0; ntri = 0
    for m in ms:
        if matname[m['mat']] != 'fox_skin_mat' or m['faces'] is None or m['uv'] is None: continue
        P.append(m['pos']); N.append(m['nrm'][:, :3]); U.append(m['uv']); F.append(m['faces'] + base); starts.append(ntri)
        base += m['nvert']; ntri += len(m['faces'])
    P = np.concatenate(P).astype(np.float32); N = np.concatenate(N).astype(np.float32); U = np.concatenate(U).astype(np.float32); F = np.concatenate(F).astype(np.uint32)
    with open(dst, 'wb') as o:
        o.write(b'SKB1' + struct.pack('<4I', len(P), len(F), len(starts), 1 if conN else 0))
        o.write(P.tobytes())
        if conN: o.write(N.tobytes())
        o.write(U.tobytes()); o.write(F.tobytes()); o.write(np.array(starts, np.uint32).tobytes())
    print(dst, 'vertices', len(P), 'triangulos', len(F), 'piezas', len(starts))
def ver(src, res, out):
    from PIL import Image
    a = np.fromfile(src, np.uint8).reshape(res, res, 4).astype(np.float32) / 255
    m = a[..., 3] > 0.5; T = a[..., 0] ** 2 * 30; t = np.clip(T / 30, 0, 1)
    heat = np.stack([np.clip(1.5 - np.abs(4 * t - 3), 0, 1), np.clip(1.5 - np.abs(4 * t - 2), 0, 1), np.clip(1.5 - np.abs(4 * t - 1), 0, 1)], -1); heat[~m] = 0
    os.makedirs(out, exist_ok=True)
    Image.fromarray((heat * 255).astype(np.uint8)).save(os.path.join(out, 'grosor_mm_colores.png'))
    Image.fromarray((np.stack([a[..., 1]] * 3, -1) * 255).astype(np.uint8)).save(os.path.join(out, 'curvatura_gris.png'))
    Image.fromarray((a * 255 + 0.5).astype(np.uint8), 'RGBA').save(os.path.join(out, 'pes_skin_thick_cara.png'))
if __name__ == '__main__':
    if sys.argv[1] == 'exportar': exportar(sys.argv[2], sys.argv[3], '--sin-normales' not in sys.argv)
    else: ver(sys.argv[2], int(sys.argv[3]), sys.argv[4])
