# PES21 FX (21/12 q6o44g) PARTES PESADAS DE LA VISTA PREVIA EN LA PLACA (NVIDIA Warp). Agustin 17:07: "podes usar mi gpu y cpu".
# Mismas cuentas que prev4 / prev3 (pcss2, gi, sun_scatter) pasadas a kernels: sombra con penumbra, rebotes de luz con rayos y luz que cruza la
# piel. Se activa con GPU=1 (o GPU=cpu para correr los mismos kernels en el procesador y comparar). Memoria: la escena + un mapa de sol de
# 3000 x 3000 = ~300 MB por proceso. Con GPU=0 prev4 queda como antes.
import os, numpy as np, warp as wp
wp.config.quiet = True; wp.init()
DEV = 'cpu' if os.environ.get('GPU') == 'cpu' else 'cuda:0'
GA = 2.3999632
A = lambda x, t=wp.float32: wp.array(np.ascontiguousarray(x), dtype=t, device=DEV)

@wp.func
def leer(zl: wp.array2d(dtype=wp.float32), ix: int, iy: int):
    if ix < 0 or iy < 0 or ix >= zl.shape[1] or iy >= zl.shape[0]: return -1.0e9
    return zl[iy, ix]

@wp.kernel
def k_pcss(zl: wp.array2d(dtype=wp.float32), lx: wp.array(dtype=wp.float32), ly: wp.array(dtype=wp.float32), lz: wp.array(dtype=wp.float32),
           nl: wp.array(dtype=wp.float32), rot: wp.array(dtype=wp.float32), k: float, out: wp.array(dtype=wp.float32)):
    i = wp.tid(); z = lz[i] + 0.0009 + 0.0016 * (1.0 - wp.clamp(nl[i], 0.0, 1.0)); zs = float(0.0); cn = float(0.0)
    for j in range(16):
        r = wp.sqrt((float(j) + 0.5) / 16.0) * 12.0; a = rot[i] + float(j) * 2.3999632
        zz = leer(zl, int(wp.rint(lx[i] + wp.cos(a) * r)), int(wp.rint(ly[i] + wp.sin(a) * r)))
        if zz > z: zs = zs + zz; cn = cn + 1.0
    d = 0.0
    if cn > 0.0: d = zs / cn - lz[i]
    w = wp.clamp(d * k, 1.0, 18.0); s = float(0.0)
    for j in range(32):
        r = wp.sqrt((float(j) + 0.5) / 32.0) * w; a = rot[i] + float(j) * 2.3999632 + 1.3
        x = lx[i] + wp.cos(a) * r - 0.5; y = ly[i] + wp.sin(a) * r - 0.5; x0 = wp.floor(x); y0 = wp.floor(y); fx = x - x0; fy = y - y0; ix = int(x0); iy = int(y0)
        va = 0.0; vb = 0.0; vc = 0.0; vd = 0.0
        if leer(zl, ix, iy) <= z: va = 1.0
        if leer(zl, ix + 1, iy) <= z: vb = 1.0
        if leer(zl, ix, iy + 1) <= z: vc = 1.0
        if leer(zl, ix + 1, iy + 1) <= z: vd = 1.0
        s = s + (va * (1.0 - fx) + vb * fx) * (1.0 - fy) + (vc * (1.0 - fx) + vd * fx) * fy
    out[i] = s / 32.0

_Z = {}
def _zl(zl):                                              # el mapa del sol se sube una sola vez por cuadro
    k = (id(zl), float(zl[::97, ::89].sum()))
    if k not in _Z:
        if len(_Z) > 3: _Z.pop(next(iter(_Z)))
        _Z[k] = (A(zl.astype(np.float32)), zl)
    return _Z[k][0]
def pcss2(zl, lx, ly, lz, nl, sfp, rot, SUNANG=0.00465):
    m = np.nonzero((lz.ravel() > -1e8) & np.isfinite(lz.ravel()))[0]; o = wp.zeros(len(m), dtype=wp.float32, device=DEV); g = lambda x: A(x.ravel()[m].astype(np.float32))
    wp.launch(k_pcss, len(m), [_zl(zl), g(lx), g(ly), g(lz), g(nl), g(rot), SUNANG * sfp, o], device=DEV)
    r = np.ones(lz.size, np.float32); r[m] = o.numpy(); return r.reshape(lz.shape)

@wp.struct
class Cielo:
    skyz: wp.vec3; skyh: wp.vec3; stands: wp.vec3; Lg: wp.vec3; Ls: wp.vec3; amb: wp.vec3; sun: wp.vec3; L: wp.vec3; C: wp.vec3
    r0: wp.vec3; r1: wp.vec3; r2: wp.vec3; sfp: float; SW: int; shirt: float; semilla: int

@wp.kernel
def k_gi(mesh: wp.uint64, zl: wp.array2d(dtype=wp.float32), alb: wp.array(dtype=wp.vec3), gn: wp.array(dtype=wp.vec3), gc: wp.array(dtype=wp.vec3),
         gh: wp.array(dtype=wp.int32), P: wp.array(dtype=wp.vec3), N: wp.array(dtype=wp.vec3), c: Cielo, nray: int, out: wp.array(dtype=wp.vec3)):
    i = wp.tid(); p = P[i]; n = N[i]; st = wp.rand_init(c.semilla, i)
    a = wp.vec3(0.0, 1.0, 0.0)
    if wp.abs(n[1]) >= 0.9: a = wp.vec3(1.0, 0.0, 0.0)
    t = wp.normalize(wp.cross(a, n)); b = wp.cross(n, t); o = p + n * 0.0008; ph0 = wp.randf(st); E = wp.vec3(0.0, 0.0, 0.0)
    for r in range(nray):
        u = (float(r) + wp.randf(st)) / float(nray); ph = 6.2831853 * (ph0 + float(r) * 0.6180339887); rr = wp.sqrt(u)
        d = t * (rr * wp.cos(ph)) + b * (rr * wp.sin(ph)) + n * wp.sqrt(1.0 - u)
        q = wp.mesh_query_ray(mesh, o, d, 100.0)
        if q.result:
            f = q.face; x = gc[f] - c.C; ix = wp.clamp(int(c.sfp * wp.dot(x, c.r0) + float(c.SW) * 0.5), 0, c.SW - 1); iy = wp.clamp(int(-c.sfp * wp.dot(x, c.r1) + float(c.SW) * 0.5), 0, c.SW - 1)
            lit = 0.0
            if zl[iy, ix] <= -(1.0 - wp.dot(x, c.r2)) + 0.002: lit = 1.0
            h = wp.dot(gn[f], c.L)
            if gh[f] == 1: h = wp.abs(h) * 0.6
            else: h = wp.clamp(h, 0.0, 1.0)
            E = E + wp.cw_mul(alb[f], c.sun * (h * lit) + c.amb)
            continue
        Lr = c.Lg
        if d[1] >= 0.0:
            h = wp.pow(wp.clamp(1.0 - d[1], 0.0, 1.0), 3.0); k = wp.clamp((d[1] - 0.10) / 0.18, 0.0, 1.0); k = k * k * (3.0 - 2.0 * k)
            Lr = (c.skyz * (1.0 - h) + c.skyh * h) * k + c.stands * (1.0 - k)
        if c.shirt > 0.0 and d[1] < -0.05:
            tt = (1.47 - p[1]) / d[1]; hx = p[0] + d[0] * tt; hz = p[2] + d[2] * tt
            if hx * hx + hz * hz < c.shirt * c.shirt and tt < 0.6: Lr = c.Ls
        E = E + Lr
    out[i] = E / float(nray)

def malla(sc):
    if getattr(sc, '_wpm', None) is None or sc._wpm[0] is not sc.gm:
        F = np.asarray(sc.gm.faces, np.int32)
        me = wp.Mesh(points=A(np.asarray(sc.gm.vertices, np.float32), wp.vec3), indices=A(F.ravel(), wp.int32))
        sc._wpm = (sc.gm, me, A(sc.gAlb.astype(np.float32), wp.vec3), A(sc.gN.astype(np.float32), wp.vec3), A(sc.gC.astype(np.float32), wp.vec3), A(sc.gH.astype(np.int32), wp.int32))
    return sc._wpm
def gi(sc, P, N, msk, L, sunc, sunEl, luz, nray, K):
    """luz = (zl, C, RL, sfp, SW) para saber si el punto golpeado ve el sol; K = constantes de prev4"""
    zl, C, RL, sfp, SW = luz; idx = np.nonzero(msk.ravel())[0]; _, me, al, gn, gc, gh = malla(sc); c = Cielo()
    s = max(np.sin(np.deg2rad(sunEl)), 0.0); eup = 0.5 * (K['SKYZ'] + K['SKYH']) * 0.8; v = lambda x: wp.vec3(*[float(y) for y in x])
    c.skyz = v(K['SKYZ']); c.skyh = v(K['SKYH']); c.stands = v(K['STANDS']); c.Lg = v(K['GRASS'] * (sunc * np.sin(np.deg2rad(sunEl)) + eup)); c.amb = v(eup * 0.5); c.sun = v(sunc)
    c.L = v(L); c.C = v(C); c.r0 = v(RL[0]); c.r1 = v(RL[1]); c.r2 = v(RL[2]); c.sfp = float(sfp); c.SW = int(SW); c.semilla = 3
    c.shirt = 0.0 if K['SHIRT'] is None else float(K['SHIRTR']); c.Ls = v((0, 0, 0) if K['SHIRT'] is None else K['SHIRT'] * (sunc * s * 0.85 + eup * 0.9))
    o = wp.zeros(len(idx), dtype=wp.vec3, device=DEV); g = lambda x: A(x.reshape(-1, 3)[idx].astype(np.float32), wp.vec3)
    wp.launch(k_gi, len(idx), [me.id, _zl(zl), al, gn, gc, gh, g(P), g(N), c, nray, o], device=DEV)
    r = np.zeros(msk.shape + (3,), np.float32); r.reshape(-1, 3)[idx] = o.numpy(); return r

@wp.kernel
def k_scat(Z: wp.array2d(dtype=wp.float32), D2: wp.array2d(dtype=wp.float32), GT: wp.array2d(dtype=wp.float32), fix: int, lx: wp.array(dtype=wp.float32), ly: wp.array(dtype=wp.float32),
           lz: wp.array(dtype=wp.float32), rot: wp.array(dtype=wp.float32), tg: wp.array(dtype=wp.int32), tq: wp.array(dtype=wp.float32), ts: wp.array(dtype=wp.float32),
           tw: wp.array(dtype=wp.vec3), tn: wp.array(dtype=wp.float32), sfp: float, st: float, nrot: int, out: wp.array(dtype=wp.vec3)):
    i = wp.tid(); M = wp.vec3(0.0, 0.0, 0.0); n = Z.shape[0]
    for r in range(nrot):
        for j in range(19):
            g = tg[j]; a = rot[i] + float(j) * 2.3999632 + float(r) * 6.2831853 / float(nrot); k = tq[j] * ts[g] * sfp; s2 = ts[g] * ts[g]
            ix = int(wp.floor((lx[i] + wp.cos(a) * k) / st)); iy = int(wp.floor((ly[i] - wp.sin(a) * k) / st))
            if ix < 0 or iy < 0 or ix >= n or iy >= n: continue
            z = Z[iy, ix]
            if z < -1.0e8: continue
            dz = wp.max(wp.abs(z - lz[i]) - 0.0005, 0.0)
            if fix == 1: v = s2 + D2[iy, ix]; w = wp.exp(-dz * dz / (2.0 * v)) * wp.sqrt(s2 / v) / tn[g] * GT[iy, ix]
            else: w = wp.exp(-dz * dz / (2.0 * s2)) / tn[g]
            M = M + tw[g] * w
    out[i] = M / float(nrot)
def scatter(Z, D2, GT, kB, lx, ly, lz, rot, st, sfp, nrot, p3):
    """el lazo de prev3.sun_scatter, solo donde el factor kB no es cero (piel de espaldas al sol)"""
    m = np.nonzero((kB.ravel() > 0) & np.isfinite(lz.ravel()))[0]; o = wp.zeros(len(m), dtype=wp.vec3, device=DEV); g = lambda x: A(x.ravel()[m].astype(np.float32)); fx = D2 is not None
    z1 = np.zeros((1, 1), np.float32)
    wp.launch(k_scat, len(m), [A(np.nan_to_num(Z, nan=-1e9)), A(D2 if fx else z1), A(GT if fx else z1), int(fx), g(lx), g(ly), g(lz), g(rot), A(np.array(p3.TS_G), wp.int32),
                               A(np.array(p3.TS_Q, np.float32)), A(np.array(p3.TS_S, np.float32)), A(p3.TS_W, wp.vec3), A(np.array(p3.TS_N, np.float32)), float(sfp), float(st), nrot, o], device=DEV)
    r = np.zeros((lz.size, 3), np.float32); r[m] = o.numpy(); return r.reshape(lz.shape + (3,))
