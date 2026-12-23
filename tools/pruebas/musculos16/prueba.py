# (23/12 vcc50i, paquete B) Prueba sin juego del shader de los 16 musculos (pes_limbs.hlsli PesLeg16Push / PesLeg16Jig).
# Compara, vertice por vertice, la cuenta del shader del juego (escrita aca desde el HLSL, con los datos de 7 filas) contra la del
# VS del visor (escrita desde el GLSL de index.html, con los datos SG del visor), parte por parte: cada musculo con su vientre corrido,
# cada musculo profundo, la carne amontonada, cada masa del rebote y la rodilla. El tamano del corrimiento tiene que dar igual. La
# direccion no: el visor empuja la capa profunda, la carne amontonada y la rodilla desde el eje del hueso y el juego sobre la normal
# (asi la sombra y la piel usan la misma cuenta); eso se informa al final.
# Uso: python3 -I prueba.py <pes_limb_thigh2_short.dds de 7 filas> <modelo_datos.json del visor> <thigh_short.fmdl>
import sys, os, json, base64, struct, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'fox'))
from fmdl import Fmdl, meshes
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
Y16 = np.array([0.6431, 0.6994, 0.7344, 0.6873, 0.6731, 0.6723, 0.4432, 0.4732, 0.3437, 0.3581, 0.3608, 0.7857, 0.5747, 0.2801, 0.1776, 0.6877])
PA = np.array([(0.62, 0.90, 10.0, 0.06), (0.64, 0.93, -125.0, 0.06), (0.57, 0.80, -160.0, 0.05), (0.57, 0.76, 140.0, 0.05), (0.465, 0.545, -172.0, 0.025),
               (0.19, 0.45, -150.0, 0.05), (0.17, 0.37, 30.0, 0.04), (0.83, 0.96, 55.0, 0.04), (0.76, 0.96, -62.0, 0.05), (0.84, 0.97, 168.0, 0.04), (0.14, 0.31, 102.0, 0.04)])
PB = np.array([(55.0, 0.0026), (45.0, 0.0024), (35.0, 0.0022), (30.0, 0.0018), (40.0, 0.0012), (60.0, 0.0020), (25.0, 0.0010), (24.0, 0.0020), (30.0, 0.0020), (50.0, 0.0026), (22.0, 0.0010)])
def eje(ap):
    y = ap[:, 1]; ab = (y < 0.543)[:, None]
    e0 = np.where(ab, (0.194, 0.107, 0.041), (0.141, 0.543, 0.088)); e1 = np.where(ab, (0.141, 0.543, 0.088), (0.09, 0.96, 0.053))
    t = np.clip(((ap - e0) * (e1 - e0)).sum(1) / ((e1 - e0) ** 2).sum(1), 0, 1); return e0 + (e1 - e0) * t[:, None]
def juego(D, ap, mus, gra, pro, jig, flex):
    """PesLeg16Push: escalar sobre la normal. PesLeg16Jig sin girar (huesos en reposo)."""
    y = ap[:, 1]; fm = 1 - ss(0.925, 0.962, y); E = np.stack([D[2 + k // 4, :, k % 4] for k in range(16)], 1).astype(np.float64)
    jm = D[6, :, :3].astype(np.float64) * fm[:, None]; jt = jm.max(1); l = np.abs(E); sl = l.sum(1); dy = y[:, None] - Y16
    b = (mus * fm[:, None] * (1 + np.clip(gra * dy / 0.085, -0.55, 0.55)) * E).sum(1)
    am = -(l * jig[:, 3] * np.clip(dy / 0.075, -1, 1)).sum(1)
    b += np.clip(am / (sl + 0.0006) * 0.42, -0.0045, 0.0055) * jt * fm * ss(0.13, 0.20, y)
    ax = eje(ap); ph = np.degrees(np.arctan2(ap[:, 0] - ax[:, 0], ap[:, 2] - ax[:, 2]))
    for j in range(11):
        dp = np.abs(ph - PA[j, 2]); dp = np.minimum(dp, 360 - dp) / PB[j, 0]
        b += max(pro[j], 0) * fm * PB[j, 1] * ss(PA[j, 0], PA[j, 0] + PA[j, 3], y) * (1 - ss(PA[j, 1] - PA[j, 3], PA[j, 1], y)) * np.exp(-dp * dp)
    sk = float(ss(0.12, 0.85, flex)); z = (y > 0.36) & (y < 0.66)
    phk = np.arctan2(ap[:, 0] - 0.1525, ap[:, 2] - 0.056)
    b += z * (0.0050 * sk * np.exp(-(phk / 1.05) ** 2) * ss(0.485, 0.525, y) * (1 - ss(0.585, 0.63, y)) - 0.0030 * sk * np.exp(-((np.abs(phk) - np.pi) / 0.8) ** 2) * ss(0.50, 0.535, y) * (1 - ss(0.56, 0.60, y)))
    b = np.clip(b, -0.006, 0.012)
    den = sl + 0.0006; sh = np.array([(6 <= k <= 10) or k in (13, 14) for k in range(16)])
    vs = (l[:, sh, None] * jig[None, sh, :3]).sum(1); vt = (l[:, ~sh, None] * jig[None, ~sh, :3]).sum(1)
    gG = jig[[6, 7, 8], :3].mean(0); gQ = jig[[0, 1, 2], :3].mean(0); gH = jig[[4, 5, 11], :3].mean(0)
    o = jt[:, None] * (vt + vs) / den[:, None] + (0.0006 / den * jt)[:, None] * (jm[:, :1] * gG + jm[:, 1:2] * gQ + jm[:, 2:3] * gH) / np.maximum(jm.sum(1), 1e-4)[:, None]
    return b, o
def visor(SG, aP, aN, mus, gra, pro, jig, flex):
    """VS del visor (uSG = 1, pierna izquierda, sin media, grasa, tamano ni forma): devuelve el corrimiento p - aP y el rebote jw"""
    y = aP[:, 1]; p = aP.copy(); fm = 1 - ss(0.925, 0.962, y); lk = np.linalg.norm(SG[:, :16], axis=2); sl = lk.sum(1)
    for k in range(16):
        a = mus[k] * fm * (1 + np.clip(gra[k] * (y - Y16[k]) / 0.085, -0.55, 0.55)); p += a[:, None] * SG[:, k]
    jm = SG[:, 32] * fm[:, None]; jt = jm.max(1); den = sl + 0.0006; jp = np.zeros_like(p); amon = np.zeros(len(p))
    for k in range(16):
        jp += (lk[:, k] / den)[:, None] * jig[k, :3]; amon -= (lk[:, k] / den) * jig[k, 3] * np.clip((y - Y16[k]) / 0.075, -1, 1)
    gG = jig[[6, 7, 8], :3].mean(0); gQ = jig[[0, 1, 2], :3].mean(0); gH = jig[[4, 5, 11], :3].mean(0)
    jw = jt[:, None] * jp + (0.0006 / den * jt)[:, None] * (jm[:, :1] * gG + jm[:, 1:2] * gQ + jm[:, 2:3] * gH) / np.maximum(jm.sum(1), 1e-4)[:, None]
    ax = eje(aP); dr = aP - ax; dr /= np.maximum(np.linalg.norm(dr, axis=1, keepdims=True), 0.001)
    ph = np.degrees(np.arctan2(aP[:, 0] - ax[:, 0], aP[:, 2] - ax[:, 2])); pr = np.zeros(len(p))
    for k in range(11):
        a = pro[k] * fm; dp = np.abs(ph - PA[k, 2]); dp = np.minimum(dp, 360 - dp)
        pr += np.where(a > 0, a, 0) * PB[k, 1] * ss(PA[k, 0], PA[k, 0] + PA[k, 3], y) * (1 - ss(PA[k, 1] - PA[k, 3], PA[k, 1], y)) * np.exp(-(dp / PB[k, 0]) ** 2)
    p += dr * (np.clip(amon * 0.42, -0.0045, 0.0055) * jt * fm * ss(0.13, 0.20, y))[:, None]; p += dr * pr[:, None]
    sk = float(ss(0.12, 0.85, flex)); z = (y > 0.36) & (y < 0.66); phk = np.arctan2(np.abs(aP[:, 0]) - 0.1525, aP[:, 2] - 0.056)
    p += dr * (z * 0.0050 * sk * np.exp(-(phk / 1.05) ** 2) * ss(0.485, 0.525, y) * (1 - ss(0.585, 0.63, y)))[:, None]
    p -= dr * (z * 0.0030 * sk * np.exp(-((np.abs(phk) - np.pi) / 0.8) ** 2) * ss(0.50, 0.535, y) * (1 - ss(0.56, 0.60, y)))[:, None]
    return p - aP, jw       # (el giro de la tibia de la rodilla del visor no se lleva al juego: no se compara)
def main(fd, fv, fm_):
    b = open(fd, 'rb').read(); h, w = struct.unpack_from('<II', b, 12); D = np.frombuffer(b, np.float32, h * w * 4, 148).reshape(h, w, 4); assert h == 7, h
    d = json.load(open(fv)); pi = d['partes']['pierna']; raw = base64.b64decode(d['datos']); nv = pi['nv']; assert nv == w
    P = np.frombuffer(raw, np.float32, nv * 3, pi['P']).reshape(nv, 3).astype(np.float64)
    SG = np.frombuffer(raw, np.float16, nv * 99, pi['SG']).reshape(nv, 33, 3).astype(np.float64)
    M = meshes(Fmdl(fm_))[0]; N = M['nrm'][:, :3].astype(np.float64); N /= np.linalg.norm(N, axis=1, keepdims=True); assert np.abs(M['pos'] - P).max() < 1e-5
    izq = P[:, 0] > 0; rng = np.random.default_rng(7); fallas = 0; Pi, Ni, n = P[izq], N[izq], int(izq.sum())
    z16, z11, zj = np.zeros(16), np.zeros(11), np.zeros((16, 4))
    def caso(nombre, mus, gra, pro, jig, flex, tol):
        """cada parte por separado: el TAMANO del corrimiento tiene que ser el mismo (el juego lo pone sobre la normal; el visor pone
        los musculos sobre la normal y la capa profunda, la carne amontonada y la rodilla desde el eje del hueso)"""
        nonlocal fallas
        bj, oj = juego(D[:, izq], Pi, np.tile(mus, (n, 1)), gra, pro, jig, flex); dv, jw = visor(SG[izq], Pi, Ni, mus, gra, pro, jig, flex)
        e = np.abs(np.linalg.norm(dv, axis=1) - np.abs(bj)).max() * 1000; ej = np.linalg.norm(jw - oj, axis=1).max() * 1000
        ang = np.linalg.norm(dv - Ni * (dv * Ni).sum(1)[:, None], axis=1).max() * 1000
        print('%-34s empuje max %5.2f mm  dif de tamano %.4f mm  rebote dif %.4f mm  (el visor lo mueve hasta %.2f mm de costado)' % (nombre, np.abs(bj).max() * 1000, e, ej, ang))
        if e > tol or ej > 0.02: fallas += 1; print('  FALLA')
    caso('16 musculos a tension 1', np.ones(16), z16, z11, zj, 0, 0.01)
    for k in range(16): m = z16.copy(); m[k] = 1.3; caso('  musculo %2d solo, vientre corrido' % k, m, np.full(16, 0.4), z11, zj, 0, 0.01)
    caso('capa profunda al maximo', z16, z16, np.full(11, 1.6), zj, 0, 0.01)
    for k in range(11): q = z11.copy(); q[k] = 1.0; caso('  profundo %2d solo' % k, z16, z16, q, zj, 0, 0.01)
    jj = zj.copy(); jj[:, 3] = rng.normal(0, 0.006, 16); caso('carne amontonada (a lo largo)', z16, z16, z11, jj, 0, 0.01)
    jj = zj.copy(); jj[:, :3] = rng.normal(0, 0.004, (16, 3)); caso('rebote de las 16 masas', z16, z16, z11, jj, 0, 0.01)
    for k in range(16): jj = zj.copy(); jj[k, :3] = (0.004, -0.003, 0.002); caso('  masa %2d sola' % k, z16, z16, z11, jj, 0, 0.01)
    caso('rodilla doblada del todo', z16, z16, z11, zj, 1.0, 0.01); caso('rodilla a medias', z16, z16, z11, zj, 0.45, 0.01)
    # todo junto al azar: no puede dar igual (direcciones distintas); se informa cuanto se aparta sobre la normal
    peor = 0.0; tope = 0.0
    for c in range(40):
        mus = rng.uniform(-0.2, 1.6, 16) * (rng.random(16) < 0.8); gra = rng.uniform(-0.55, 0.55, 16); pro = rng.uniform(0, 1.6, 11) * (rng.random(11) < 0.6)
        jig = np.concatenate([rng.normal(0, 0.004, (16, 3)), rng.normal(0, 0.003, (16, 1))], 1); flex = rng.random()
        bj, oj = juego(D[:, izq], Pi, np.tile(mus, (n, 1)), gra, pro, jig, flex); dv, jw = visor(SG[izq], Pi, Ni, mus, gra, pro, jig, flex)
        ok = np.abs(bj) < 0.0119; peor = max(peor, np.abs((dv * Ni).sum(1) - bj)[ok].max() * 1000); tope = max(tope, np.abs(bj).max() * 1000)
    print('todo junto, 40 casos al azar (%d vertices): el juego se aparta del visor hasta %.2f mm sobre la normal (donde la normal no mira desde el hueso: canilla y tobillo); empuje max %.1f mm (tope 12)' % (n, peor, tope))
    print('TODO BIEN' if not fallas else 'FALLAS: %d' % fallas); return fallas
if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:4]))
