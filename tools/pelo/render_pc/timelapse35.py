# PES21 FX (21/12 q6o44g) TIMELAPSE DE LUZ v29 (vista previa, render mio, NO captura del juego). Agustin 06:51 local: "renderiza en mi pc
# un timelapse de un minuto moviendo la luz en altura y en angulo y con la cara de frente y de perfil".
# El sol da una vuelta entera alrededor de la cabeza (angulo) y sube y baja dos veces (altura 6 -> 70 -> 6 grados); cada cuadro tiene
# la cara de FRENTE y de PERFIL lado a lado con la misma luz. Se dibujan N cuadros clave (por defecto 240 = 4 por segundo) y el video de
# 60 s se arma con fundido entre cuadros (la luz cambia lento, no se nota). Valores de piel / pelo: los de correr.py (foto).
# (21/12 noche) timelapse35 = lo mismo con prev4 en la placa (GPU=1) y la piel v35.
# Uso: python timelapse35.py salida_dir PW N [parte] [total]   (cuadros i con i % total == parte; los que ya existen se saltean)
import os as _os_pr; _PR=(_os_pr.environ.get('PESR') or _os_pr.path.join(_os_pr.path.dirname(_os_pr.path.dirname(_os_pr.path.abspath(__file__))),'datos')).replace('\\','/')   # (paquete render_pelo) raiz de los datos
import sys, os, time, numpy as np
_os_pr = os; _PR = (os.environ.get('PESR') or '/').replace('\\', '/').rstrip('/')
os.environ.setdefault('SINCAP', '1')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prev4
from PIL import Image, ImageDraw, ImageFont
out = sys.argv[1]; pw = int(sys.argv[2]); N = int(sys.argv[3]); part = int(sys.argv[4]) if len(sys.argv) > 4 else 0; tot = int(sys.argv[5]) if len(sys.argv) > 5 else 1
SS = int(os.environ.get('TL_SS', '2')); os.makedirs(out, exist_ok=True)
def font(sz):
    for p in ('C:/Windows/Fonts/arial.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p, sz)
    return ImageFont.load_default()
F1 = font(max(12, pw // 26)); F2 = font(max(10, pw // 36))
d_ = lambda p: os.path.join(os.environ.get('PESR', '/'), p) if os.environ.get('PESR') else '/' + p
sc = prev4.Scene([os.environ.get('STR', d_('tmp/mr/strands_v24.npz')), os.environ.get('FILL', d_('tmp/mr/fill_v25c.npz'))], os.environ.get('FACETEX', d_('tmp/mr/out/tex/face_bsm_alp.png')))
own = np.asarray(Image.open(d_('tmp/mr/sss2/own/966b8f46d9e7_para_ver.png')).convert('RGB')).astype(np.float32) / 255
kp = np.ones(len(sc.F), bool); kp[np.nonzero(sc.M == 1)[0][:783]] = False
sc.F, sc.K, sc.M, sc.Pv, sc.PEL, sc.KND = sc.F[kp], sc.K[kp], sc.M[kp], sc.Pv[kp], sc.PEL[kp], sc.KND[kp]
sc.occ = np.ascontiguousarray(own[..., 2]); sc.occk = 0.55; sc.own = np.ascontiguousarray(own); prev4.prep(sc)
sc.jit = np.random.default_rng(9).random(len(sc.F)).astype(np.float32)[np.arange(len(sc.F)) // 24 * 24 % len(sc.F)]; sc.ojos = 1
sc.hmod = int(os.environ.get('HMOD', '5'))
VIEWS = [('frente', dict(yaw=6, pitch=-5, cy=1.70, cz=0.06)), ('perfil', dict(yaw=70, pitch=-5, cy=1.70, cz=0.06))]
for i in range(N):
    if i % tot != part or os.path.exists('%s/tl_%04d.jpg' % (out, i)): continue
    s = i / max(N - 1, 1); t0 = time.time()
    az = -150 + 360 * s                                       # una vuelta entera alrededor de la cabeza
    el = 6 + 64 * (0.5 - 0.5 * np.cos(2 * np.pi * 2 * s))     # baja -> alta -> baja, dos veces
    tiles = []
    for nm, v in VIEWS:
        back = max(0.0, np.cos(np.radians(az - (v['yaw'] + 180))))   # contraluz para esta camara: la camara abre como haria una real
        expo = 0.42 + 0.30 * back + 0.20 * (1 - min(el, 40) / 40)
        img = prev4.render(sc, W=pw, H=pw, sunAz=az, sunEl=el, fpx=1750 * pw / 760, expo=expo, ss=SS, **v)
        im = Image.fromarray(img); dr = ImageDraw.Draw(im); dr.text((10, 8), nm, fill=(255, 255, 255), font=F1); tiles.append(im)
    fr = Image.new('RGB', (pw * 2, pw)); fr.paste(tiles[0], (0, 0)); fr.paste(tiles[1], (pw, 0)); dr = ImageDraw.Draw(fr)
    dr.text((pw + pw // 3, 8), 'sol: angulo %3.0f  altura %2.0f' % (az % 360, el), fill=(255, 235, 120), font=F1)
    dr.text((10, pw - pw // 22 - 6), 'Vista previa mia, no es captura del juego. Piel v35 (poros y arrugas en el relieve), pelo quieto.', fill=(230, 230, 230), font=F2)
    fr.save('%s/tl_%04d.tmp.jpg' % (out, i), quality=96); os.replace('%s/tl_%04d.tmp.jpg' % (out, i), '%s/tl_%04d.jpg' % (out, i))
    print('cuadro %d/%d sol %.0f / %.0f  %.0f s' % (i, N, az, el, time.time() - t0), flush=True)
