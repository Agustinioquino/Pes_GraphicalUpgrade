# Vista del dorso del puno derecho de cerca, como la captura de Agustin del 07/12 (anillo): VS replicado (sim_vs_mano, 'completo')
# + PS aproximado con microdetalle (prev_micro.draw_micro). uso: vista_puno.py <png> <tono> <dir texturas> [nrm.npy] [S]
import sys, os; sys.path.insert(0, '/home/user/w/scripts')
OUTP, TONO, TEXD = sys.argv[1], sys.argv[2], sys.argv[3]; NRMP = sys.argv[4] if len(sys.argv) > 4 else TEXD + 'arm_nrm_2k.npy'
SZ = int(sys.argv[5]) if len(sys.argv) > 5 else 900
os.environ.setdefault('HAND', '/home/user/w/out7/hand_r.fmdl'); os.environ.setdefault('DDS', '/mnt/project-files/instalar/20261207_manos_datos/nuevo/pes_hand_r.dds')
src = open('/home/user/w/scripts/prev_micro.py').read().split("H = frame('/home/user/w/out4")[0]
src = src.replace("OUT, TONE = sys.argv[1], sys.argv[2]; S = int(sys.argv[3]) if len(sys.argv) > 3 else 560", "OUT, TONE, S = OUTP, TONO, SZ")
src = src.replace("TEX = os.environ.get('TEX', '/home/user/w/tex/out2k_sin/')", "TEX = TEXD")
src = src.replace("NRM_TB = np.load(TEX + 'arm_nrm_2k_tb.npy').astype(np.float64) / 255.0\n", "")
src = src.replace("NRM_NEW = np.load(TEX + 'arm_nrm_2k.npy')", "NRM_NEW = np.load(NRMP)")
src = src.replace("SRM = np.load(TEX + 'arm_srm_2k.npy')", "SRM = np.load('/home/user/w/tex/out2k_sin/arm_srm_2k.npy')")
exec(compile(src, 'prev_micro', 'exec'))
exec(open('/home/user/w/scripts/sim_vs_mano.py').read().split("if __name__")[0])
from render import look
from PIL import Image
FIST = {'index': (80, 95, 65), 'middle': (85, 98, 65), 'ring': (88, 100, 62), 'pinky': (92, 100, 60), 'thumb': (25, 55)}
Mp = pose_mats(H, 1.0, FIST); A, An = run(Mp, 'completo')
Rb, Tb = mats(Mp)
Tr = m['tan'][:, :3].astype(float); Tw = np.einsum('vk,vkij,vj->vi', BW, Rb[BI], Tr)
Tw = Tw - An * (Tw * An).sum(1, keepdims=True) / (An * An).sum(1, keepdims=True); Tw /= np.linalg.norm(Tw, axis=1, keepdims=True)
T4 = np.concatenate([Tw, m['tan'][:, 3:4].astype(float)], 1); T04 = m['tan'].astype(float)
An_ = An / np.linalg.norm(An, axis=1, keepdims=True)
part = (A, An_, T4, m['uv'][:, :2].astype(float), m['faces'], P, N, T04)
palm, up, lat = H['palm'], H['up'], H['lat']
VW = os.environ.get('VW', 'nudillos')
R = look(palm - 0.6 * up + float(os.environ.get('LAT', '0.25')) * lat)
q = A @ R.T; c = 0.5 * (q.min(0) + q.max(0)); sc = float(os.environ.get('ZOOM', '1.6')) * SZ / max(np.ptp(q[:, 0]), np.ptp(q[:, 1]))
c = c + np.array([float(os.environ.get('DX', '0')), float(os.environ.get('DY', '0')), 0]) / sc * SZ
img = draw_micro(part, R, SZ, c, sc, True, (-0.55, 0.6, -0.55), NRM_NEW); img.save(OUTP); print('ok', OUTP)
