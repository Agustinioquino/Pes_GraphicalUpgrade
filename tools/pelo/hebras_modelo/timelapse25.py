# PES21 FX (21/12 q6o44g) TIMELAPSE DE LUZ (vista previa, NO captura del juego): el sol da la vuelta de la manana (de costado, bajo)
# al mediodia (alto) y a la tarde a contraluz, sobre la cara de Messi con el pelo de hebras, la barba, las cejas, las pestanas, el SSS
# de la piel y la pelusa (que solo aparece de cerca, a contraluz y fuera de la sombra, como en el juego).
# Agustin 21/12 01:56: "generame una vista previa de como deberia verse un timelapse de luz con el pelo el sss y la pelusa".
# Uso: STR=... FILL=... python timelapse25.py salida_dir PW N [parte de] [total]   (cuadros i con i % total == parte)
import sys, os, time, numpy as np
os.environ.setdefault('SINCAP', '1')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prev4
from PIL import Image
out = sys.argv[1]; pw = int(sys.argv[2]); N = int(sys.argv[3]); part = int(sys.argv[4]) if len(sys.argv) > 4 else 0; tot = int(sys.argv[5]) if len(sys.argv) > 5 else 1
os.makedirs(out, exist_ok=True)
sc = prev4.Scene([os.environ.get('STR', '/tmp/mr/strands_v24.npz'), os.environ.get('FILL', '/tmp/mr/fill_v25c.npz')], os.environ.get('FACETEX', '/tmp/mr/out/tex/face_bsm_alp.png'))
own = np.asarray(Image.open('/tmp/mr/sss2/own/966b8f46d9e7_para_ver.png').convert('RGB')).astype(np.float32) / 255
kp = np.ones(len(sc.F), bool); kp[np.nonzero(sc.M == 1)[0][:783]] = False
sc.F, sc.K, sc.M, sc.Pv, sc.PEL, sc.KND = sc.F[kp], sc.K[kp], sc.M[kp], sc.Pv[kp], sc.PEL[kp], sc.KND[kp]
sc.occ = np.ascontiguousarray(own[..., 2]); sc.occk = 0.55; sc.own = np.ascontiguousarray(own); prev4.prep(sc)
sc.jit = np.random.default_rng(9).random(len(sc.F)).astype(np.float32)[np.arange(len(sc.F)) // 24 * 24 % len(sc.F)]; sc.ojos = 1
sc.hmod = int(os.environ.get('HMOD', '5'))
for i in range(N):
    if i % tot != part: continue
    s = i / (N - 1)
    az = -115 + 285 * s                                   # manana de costado (izquierda de la camara) -> frente -> contraluz
    el = 7 + 58 * np.sin(np.pi * min(s / 0.85, 1.0)) ** 0.9 if s < 0.85 else 7 + 28 * (1 - s) / 0.15 * 0.5 + 7 * 0
    back = max(0.0, np.cos(np.radians(az - 160)))         # contraluz: subir la exposicion como haria la camara
    expo = 0.42 + 0.30 * back + 0.20 * (1 - min(el, 40) / 40)
    kw = dict(yaw=-24, pitch=-4, sunAz=az, sunEl=el, fpx=2300 * pw / 760, cy=1.71, cz=0.06, expo=expo)
    t0 = time.time(); img = prev4.render(sc, W=pw, H=pw, **kw)
    Image.fromarray(img).save('%s/tl_%03d.png' % (out, i))
    print('cuadro %d/%d sol az %.0f alto %.0f expo %.2f %.0fs' % (i, N, az, el, expo, time.time() - t0), flush=True)
