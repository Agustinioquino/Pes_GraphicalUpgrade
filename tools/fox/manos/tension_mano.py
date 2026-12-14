"""(08/12 azl302) Agustin 08:41: "creemos un normal detallado de relieve de tension de cada dedo, partes de la palma, y nudillos".
Relieve de tension de la mano por PARTES, cada una con su canal, para que se marque segun cuanto se cierra cada dedo:
  dedo k (indice..menique): tendon extensor en el dorso (de la muneca al nudillo, cresta de ~3 mm), cabeza del metacarpiano
     (nudillo MCP) y nudillos de las falanges (PIP, DIP) en el dorso; del lado de la palma las almohadillas de cada falange y la de la
     base del dedo se llenan (volumen suave, sin lineas).
  pulgar: nudillos del dorso, tendon largo del dorso y almohadillas.
  palma: eminencia tenar (base del pulgar), hipotenar (borde del menique) y el hueco del centro.
Volumenes suaves (gauss), en mm, sobre la mano en reposo (bake4k_o7 + det_cache), promediados a 2048.
Salida: /tmp/tension_mano.npz  H (11, 2048, 2048) float32 mm: [pulgar, indice, medio, anular, menique, tenar, hipotenar, hueco,
        tendones extensores de los dedos (+ juncturae), extensores del pulgar (EPL / EPB + tabaquera), zona tirante de los nudillos 0..1]
(08/12 09:1x) Los tendones extensores se marcan sobre todo con los dedos ESTIRADOS / abiertos (y algo en el puno), no solo al cerrar:
van en canales propios con su propio peso; los del pulgar con la tabaquera anatomica entre EPL y EPB cuando el pulgar se estira.
uso: tension_mano.py"""
import sys, numpy as np
sys.path.insert(0, '/home/user/w/tex/scripts'); sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, '/home/user/repo/tools'); sys.path.insert(0, '/home/user/repo/tools/fox')
sys.path.insert(0, '/home/user/repo/tools/torsobody'); sys.path.insert(0, '/home/user/repo/tools/fox/torso'); sys.path.insert(0, '/home/user/w/tools')
import types; sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
from detalle import Hand, MM, FING, ss, g
from coords import finger_coords
from PIL import Image
S = 2048; W = '/home/user/w/tex/'
Z = np.load(W + 'bake4k_o7.npz'); K = np.load(W + 'det_cache.npz')
ys = Z['ys'].astype(np.int64); xs = Z['xs'].astype(np.int64); P = Z['P'].astype(np.float64); N = Z['N'].astype(np.float64)
raw = open('/mnt/project-files/instalar/20261208_manos_muneca_color/nuevo/textures/pes_limb_micro_m.dds', 'rb').read()
mm = np.frombuffer(raw, np.uint8, count=1024 * 1024 * 4, offset=128).reshape(1024, 1024, 4)
up2 = lambda c: np.asarray(Image.fromarray(mm[..., c]).resize((S, S), Image.BILINEAR)).astype(float) / 255
DOR, PAL, NAIL = up2(0), up2(1), up2(2)
print('dedos', FING)

def seg_dist(Pq, a, b, dor):
    d = b - a; L = np.linalg.norm(d); d = d / L; v = Pq - a; t = np.clip(v @ d / L, 0, 1)
    R = Pq - (a + np.outer(t * L, d)); R = R - np.outer(R @ dor, dor); return np.linalg.norm(R, axis=1), t

def dome(Pq, c, dor, rad):
    R = Pq - c; R = R - np.outer(R @ dor, dor); return g(np.linalg.norm(R, axis=1) / rad)

NC = 11
Hs = np.zeros((NC, S * S)); Cn = np.zeros(S * S)
for o, sd in ((1, 'l'), (2, 'r')):
    hd = Hand('/home/user/w/out7/hand_%s.fmdl' % sd, sd == 'l'); H = hd.H; sel = K['sel%d' % o]
    Pq = P[sel]; Nq = N[sel]; y2 = ys[sel] // 2; x2 = xs[sel] // 2
    dmk = DOR[y2, x2]; pmk = PAL[y2, x2]; nl = NAIL[y2, x2]; tot = np.maximum(dmk + pmk, 1e-3); dw = dmk / tot; pw = pmk / tot
    fi = K['fi%d' % o]; fw = K['fw%d' % o]
    dor = -H['palm'] / np.linalg.norm(H['palm']); wr = H['wrist']
    hgt = np.zeros((NC, len(sel)))
    facing = np.clip(Nq @ dor, 0, 1)                  # cara del dorso de la mano
    for k, f in enumerate(FING):
        Q = H['segs'][f]; J = H['J'][f]['joints']
        s, th, r, sg = finger_coords(Pq, Q, H['palm'], dorsal_rot=(40 if f == 'thumb' else 0), lat=H['lat'])
        dors = (1 - ss((np.abs(th) - 55) / 30)); palm_ = ss((np.abs(th) - 95) / 35)
        onf = (fi == k) * np.clip(fw * 1.5, 0, 1)        # texel del dedo k
        L = np.linalg.norm(np.diff(Q, axis=0), axis=1); jn = np.concatenate([[0.0], np.cumsum(L)])
        h = np.zeros(len(sel))
        if f != 'thumb':
            mcp = np.asarray(J[0]); wf = wr + 0.30 * ((mcp - wr) - ((mcp - wr) @ dor) * dor) * 0.0 + 0.35 * (((mcp - wr) @ H['lat']) * H['lat'])
            # tendon extensor: cresta en el dorso de la mano, de 1.5 cm pasada la muneca hasta el nudillo; sigue suave sobre la falange
            dt, tt = seg_dist(Pq, wf, mcp, dor)
            hgt[8] += 0.55 * g(dt / (1.35 * MM)) * ss((tt - 0.12) / 0.25) * (1 - 0.35 * ss((tt - 0.85) / 0.15)) * dw * (1 - onf) * (facing > 0.2)
            hgt[8] += 0.30 * g(np.abs(th) / 22.0) * g((s - 0.35 * L[0]) / (0.45 * L[0])) * onf * dors * (r < 0.016)
            # nudillo MCP (cabeza del metacarpiano) en el dorso
            h += 0.85 * dome(Pq, mcp + dor * 0.0, dor, 5.0 * MM) * dw * (facing > 0.0)
            hgt[10] = np.maximum(hgt[10], dome(Pq, mcp, dor, 7.5 * MM) * dw * (facing > 0.0))      # piel tirante sobre el nudillo (puno)
            # PIP / DIP en el dorso del dedo
            for j, (rad, hh) in enumerate(((3.6, 0.55), (2.8, 0.38))):
                h += hh * g((s - jn[j + 1]) / (rad * MM)) * g(np.abs(th) / 35.0) * onf * dors
                hgt[10] = np.maximum(hgt[10], (0.8 if j == 0 else 0.5) * g((s - jn[j + 1]) / (1.4 * rad * MM)) * g(np.abs(th) / 45.0) * onf * dors)
            # palma: almohadilla de la base del dedo (sobre la cabeza del metacarpiano) y de cada falange
            h += 0.45 * dome(Pq, mcp, dor, 6.0 * MM) * pw * (1 - onf * 0.5)
            for j in range(len(L)):
                mid = jn[j] + 0.5 * L[j]
                h += 0.30 * g((s - mid) / (0.30 * L[j])) * onf * palm_ * (1 - nl)
                if j > 0: h -= 0.16 * g((s - jn[j]) / (1.6 * MM)) * onf * palm_
        else:
            for j in range(len(J)):
                h += (0.6 if j == 0 else 0.45) * g((s - jn[j]) / ((4.2 if j == 0 else 3.2) * MM)) * g(np.abs(th) / 38.0) * onf * dors
            # tendon largo del pulgar por el dorso radial, de la muneca a la base del pulgar
            # extensores del pulgar (van al canal 9): EPL desde el centro radial del dorso de la muneca hasta el nudillo IP; EPB desde el
            # borde radial de la muneca hasta la base de la falange proximal; entre los dos, cerca de la muneca, la tabaquera anatomica
            Q0, Q1 = np.asarray(Q[0]), np.asarray(Q[1]); Q2 = np.asarray(Q[2]) if len(Q) > 2 else Q1
            rad_ = ((Q0 - wr) @ H['lat']) * H['lat']
            eplA = wr + 0.45 * rad_; epbA = wr + 1.05 * rad_ - 0.25 * ((Q0 - wr) - ((Q0 - wr) @ H['lat']) * H['lat'])
            dt, tt = seg_dist(Pq, eplA, Q2, dor)
            hgt[9] += 0.50 * g(dt / (1.3 * MM)) * ss((tt - 0.04) / 0.18) * (1 - pw) * (1 - nl)
            dt, tt = seg_dist(Pq, epbA, Q1, dor)
            hgt[9] += 0.40 * g(dt / (1.2 * MM)) * ss((tt - 0.04) / 0.18) * (1 - pw) * (1 - nl)
            sb = 0.5 * (eplA + epbA) + 0.22 * (Q1 - 0.5 * (eplA + epbA))
            hgt[9] -= 0.55 * dome(Pq, sb, dor, 4.5 * MM) * (1 - pw) * (1 - nl)
            for j in range(len(L)):
                h += 0.30 * g((s - (jn[j] + 0.5 * L[j])) / (0.30 * L[j])) * onf * palm_ * (1 - nl)
        hgt[k] = h
    # (08/12 referencias de anatomia de superficie) juncturae tendinum: bandas oblicuas que unen el tendon del anular con el del medio
    # y el del menique, cerca de los nudillos (canal del anular); primer interoseo dorsal: el abultamiento del dorso entre el pulgar y
    # el indice al cerrar el pulgar contra el indice (canal del pulgar)
    def tline(f, t): m_ = np.asarray(H['J'][f]['joints'][0]); w_ = wr + 0.35 * (((m_ - wr) @ H['lat']) * H['lat']); return w_ + t * (m_ - w_)
    for f2, t1, t2 in (('middle', 0.74, 0.80), ('pinky', 0.74, 0.82)):
        dt, tt = seg_dist(Pq, tline('ring', t1), tline(f2, t2), dor)
        hgt[8] += 0.30 * g(dt / (1.1 * MM)) * ss(tt / 0.15) * ss((1 - tt) / 0.15) * dw * (facing > 0.2)
    tb = np.asarray(H['segs']['thumb'][0]); im_ = np.asarray(H['J']['index']['joints'][0]); c_ = tb + 0.38 * (im_ - tb)
    hgt[0] += 1.0 * dome(Pq, c_, dor, 8.0 * MM) * np.clip(dw + 0.3, 0, 1) * (1 - nl)
    # palma (coordenadas del plano de la palma en mm; u: menique -> indice, v: muneca -> nudillos)
    uv = hd.palm_uv(Pq); ui, um, ur, up_ = hd.mcp_uv[:, 0]; vi, vm, vr, vp = hd.mcp_uv[:, 1]; sp = (ui - up_) / 3.0
    def ell(cu, cv, ru, rv): return g(np.sqrt(((uv[:, 0] - cu) / ru) ** 2 + ((uv[:, 1] - cv) / rv) ** 2))
    pin = pw * (1 - np.clip((fi >= 0) * fw * 1.5, 0, 1))
    hgt[5] = 1.10 * ell(ui + 0.35 * sp, 0.32 * vi, abs(sp) * 0.75, 15.0) * pin
    hgt[6] = 0.80 * ell(up_ - 0.15 * sp, 0.42 * vp, abs(sp) * 0.55, 19.0) * pin
    hgt[7] = -0.75 * ell(0.5 * (ui + up_) + 0.1 * sp, 0.58 * vm, abs(sp) * 0.85, 11.0) * pin
    key = y2 * S + x2
    for c in range(NC): Hs[c] += np.bincount(key, weights=hgt[c], minlength=S * S)
    Cn += np.bincount(key, minlength=S * S)
    print('mano', sd, ' '.join('%.2f/%.2f' % (hgt[c].min(), hgt[c].max()) for c in range(NC)), flush=True)
Hm = (Hs / np.maximum(Cn, 1)).reshape(NC, S, S).astype(np.float32)
np.savez_compressed('/tmp/tension_mano.npz', H=Hm); print('ok')
