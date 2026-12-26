# (24/12 q6o44g) Vuelve a hornear el mapa propio de piel de una cara (PES21FX\mapas_piel\<id>.dds) con mas calidad. Agustin: "puedes mejorar este mapa".
# Que mejora contra hornear_ao_cara.py + armar_mapa_propio.py:
#   - se hornea desde una cara en ALTA (3 a 4 millones de puntos): la malla del juego redondeada (triangulos PN) + el relieve instalado como altura real;
#   - pliegues, arrugas y labios salen de los rayos, no de puntitos sueltos: la cavidad vieja tenia el signo del relieve al reves (se elegia por color);
#   - 96 rayos por texel de 2048 (384 por texel del mapa) y sin el casco de pelo como obstaculo.
# Solo cambia B (oclusion: 0 abierto .. 1 tapado). R grosor, G curvatura y A quedan byte a byte iguales.
# Uso: python3 hornear_mapa_fino.py horno carpeta face_high.fmdl relieve.npz (N = face_nrm RGBA 2048)
#      python3 hornear_mapa_fino.py armar carpeta mapa_de_antes.dds salida.dds
import sys, os, zlib, numpy as np, cv2
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "..", "fox"), os.path.join(H, "..", "ojos"), os.path.join(H, "..")]
import hornear_grosor_curvatura as hg
RES = 1024; AL = 2048; NRAY = 96; DIV = 8; PISO = 0.03; TOPE = 0.62
LARGO, CORTO = 0.040, 0.010      # alcance de la oclusion de forma y de la de pliegue (m)


def curvar(P, N, U, F):
    """Triangulos PN (Vlachos 2001): DIV x DIV pedazos por triangulo. Bordes iguales entre vecinos porque salen de los mismos vertices y normales."""
    ij = [(i, j) for i in range(DIV + 1) for j in range(DIV + 1 - i)]; k = {a: n for n, a in enumerate(ij)}
    u = np.array([i / DIV for i, j in ij]); v = np.array([j / DIV for i, j in ij]); w = 1 - u - v
    T = [(k[i, j], k[i + 1, j], k[i, j + 1]) for i, j in ij if i + j < DIV] + [(k[i + 1, j], k[i + 1, j + 1], k[i, j + 1]) for i, j in ij if i + j < DIV - 1]
    p1, p2, p3 = (P[F[:, c]] for c in range(3)); n1, n2, n3 = (N[F[:, c]] for c in range(3))
    b = lambda pi, pj, ni: (2 * pi + pj - ((pj - pi) * ni).sum(1, keepdims=True) * ni) / 3
    b210, b120, b021, b012, b102, b201 = b(p1, p2, n1), b(p2, p1, n2), b(p2, p3, n2), b(p3, p2, n3), b(p3, p1, n3), b(p1, p3, n1)
    E = (b210 + b120 + b021 + b012 + b102 + b201) / 6; b111 = E + (E - (p1 + p2 + p3) / 3) / 2
    c = lambda a, x: a[:, None, :] * x[None, :, None]
    Q = (c(p1, w ** 3) + c(p2, u ** 3) + c(p3, v ** 3) + c(b210, 3 * w * w * u) + c(b120, 3 * w * u * u) + c(b201, 3 * w * w * v) + c(b021, 3 * u * u * v)
         + c(b102, 3 * w * v * v) + c(b012, 3 * u * v * v) + c(b111, 6 * w * u * v))
    M = c(n1, w) + c(n2, u) + c(n3, v); V = c(U[F[:, 0]], w) + c(U[F[:, 1]], u) + c(U[F[:, 2]], v)
    G = (np.array(T)[None] + (np.arange(len(F)) * len(ij))[:, None, None]).reshape(-1, 3)
    return Q.reshape(-1, 3), M.reshape(-1, 3), V.reshape(-1, 2), G


def alta(face, relieve):
    """La cara en alta: un vertice cada texel de 2048 (~0.18 mm) sobre la superficie redondeada, movido por la altura integrada del relieve instalado.
    R > 127 = pendiente hacia la derecha, G > 127 = hacia arriba (medido el 05/12), asi que dz/dx = -x y dz/dy (hacia abajo) = +y."""
    import hornear_ao_cara as ao
    P, N, U, F = hg.skin_mesh(face); N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-8); P, N, U, F = curvar(P, N, U, F)
    ao.RES = AL; pos, nrm, msk = ao.raster(P, N, U, F); nrm /= np.maximum(np.linalg.norm(nrm, axis=2, keepdims=True), 1e-8)
    M = np.load(relieve)['N'].astype(np.float32) / 255 * 2 - 1; nz = np.sqrt(np.clip(1 - M[..., 0] ** 2 - M[..., 1] ** 2, .05, 1))
    h = altura(-M[..., 0] / nz, M[..., 1] / nz); h = h - cv2.GaussianBlur(h, (0, 0), 45)      # la forma grande ya esta en la malla
    du = np.linalg.norm(np.gradient(pos, axis=1), axis=2); du = np.where(cv2.erode(msk.astype(np.uint8), np.ones((5, 5))) > 0, du, np.median(du[msk])); esc = cv2.GaussianBlur(np.clip(du, 5e-5, 5e-4), (0, 0), 25)
    return pos + nrm * (np.clip(h, -8, 8) * esc)[..., None], nrm, msk, h * esc


def horno(out, face, relieve):
    """Rayos contra la cara en alta. Sin el pelo: la sombra del pelo la hace el pelo de verdad."""
    from embreex.rtcore_scene import EmbreeScene
    from embreex.mesh_construction import TriangleMesh
    pos, nrm, msk, h = alta(face, relieve); print('altura mm p1/50/99', (np.percentile(h[msk], [1, 50, 99]) * 1e3).round(3), flush=True)
    i = np.arange(AL * AL, dtype=np.int32).reshape(AL, AL); q = msk[:-1, :-1] & msk[1:, :-1] & msk[:-1, 1:] & msk[1:, 1:]
    lej = lambda a, b: np.linalg.norm(a - b, axis=2) < .003; q &= lej(pos[:-1, :-1], pos[1:, 1:]) & lej(pos[1:, :-1], pos[:-1, 1:])
    a, b, c, d = (x[q] for x in (i[:-1, :-1], i[:-1, 1:], i[1:, :-1], i[1:, 1:])); F = np.concatenate([np.stack([a, b, c], 1), np.stack([b, d, c], 1)])
    V = pos.reshape(-1, 3).astype(np.float32); sc = EmbreeScene(); TriangleMesh(sc, V[F]); del F
    ids = np.flatnonzero(msk); n0 = nrm.reshape(-1, 3); sc.run(V[:1] + 9, n0[:1].astype(np.float32), query='DISTANCE')      # arma el arbol una vez, antes de repartir
    k = np.arange(NRAY) + 0.5; r = np.sqrt(k / NRAY) * 0.985; ph = k * 2.399963; ruido = np.random.default_rng(3).random(AL * AL).astype(np.float32) * 6.2832
    def parte(w):
        idx = ids[w::4]; p, n = V[idx], n0[idx]; t1 = np.cross(n, np.where(np.abs(n[:, :1]) < 0.9, [[1, 0, 0]], [[0, 1, 0]])); t1 /= np.linalg.norm(t1, axis=1, keepdims=True); t2 = np.cross(n, t1)
        o = (p + n * 0.00006).astype(np.float32); L = np.zeros(len(p), np.float32); C = L.copy()
        for j in range(NRAY):
            f = ph[j] + ruido[idx]; e = (t1 * (r[j] * np.cos(f))[:, None] + t2 * (r[j] * np.sin(f))[:, None] + n * np.sqrt(1 - r[j] ** 2)).astype(np.float32)
            s = np.minimum(sc.run(o, e, query='DISTANCE'), 1.0); L += np.clip(s / LARGO, 0, 1) ** 0.7; C += np.clip(s / CORTO, 0, 1)
        np.savez(os.path.join(out, 'horno_%d.npz' % w), idx=idx, L=L / NRAY, C=C / NRAY)
    hijos = []
    for w in range(4):
        pid = os.fork()
        if pid == 0:
            try: parte(w); os._exit(0)
            except BaseException as x: print('parte', w, repr(x), flush=True); os._exit(1)
        hijos.append(pid)
    assert all(os.waitpid(x, 0)[1] == 0 for x in hijos); np.savez(os.path.join(out, 'base2.npz'), msk=msk, h=h.astype(np.float32))


def altura(nx, ny):
    """Altura desde las pendientes (Frankot-Chellappa), en las unidades del relieve."""
    h, w = nx.shape; fx = np.fft.fftfreq(w)[None] * 2 * np.pi; fy = np.fft.fftfreq(h)[:, None] * 2 * np.pi
    d = fx * fx + fy * fy; d[0, 0] = 1; Z = (-1j * fx * np.fft.fft2(nx) - 1j * fy * np.fft.fft2(ny)) / d; Z[0, 0] = 0
    return np.real(np.fft.ifft2(Z)).astype(np.float32)


def leer(p):
    b = open(p, 'rb').read(); W = int.from_bytes(b[16:20], 'little'); return np.frombuffer(b[128:128 + W * W * 4], np.uint8).reshape(W, W, 4).astype(np.float32) / 255


def armar(out, antes, salida):
    A = leer(antes); z = np.load(os.path.join(out, 'base2.npz')); msk = z['msk']; L = np.ones(AL * AL, np.float32); C = L.copy()
    for w in range(4): q = np.load(os.path.join(out, 'horno_%d.npz' % w)); L[q['idx']] = q['L']; C[q['idx']] = q['C']
    B = np.where(msk, 1 - L.reshape(AL, AL) * (0.5 + 0.5 * C.reshape(AL, AL)), 0).astype(np.float32); B = hg.blur(B, msk, 1.0); B, m2 = hg.dilate(B, msk, 24); B = np.where(m2, B, 0)
    B = cv2.resize(B.astype(np.float32), (RES, RES), interpolation=cv2.INTER_AREA); B = np.clip((B - PISO) / (1 - PISO), 0, 1)      # el grano parejo de los poros no es sombra: se resta
    B = TOPE * (1 - np.exp(-B / TOPE))      # suave: en el juego se suma con otras cuatro oclusiones
    R = A.copy(); R[..., 2] = B; hg.write_dds(salida, R); s = open(antes, 'rb').read(); n = open(salida, 'rb').read(); assert len(s) == len(n) and s[:128] == n[:128]
    # grosor, curvatura y zona: los mismos bytes de antes en todos los mips
    x = np.frombuffer(s[128:], np.uint8).reshape(-1, 4).copy(); x[:, 2] = np.frombuffer(n[128:], np.uint8).reshape(-1, 4)[:, 2]; open(salida, 'wb').write(s[:128] + x.tobytes())
    m = A[..., 3] > .5; print('%08X' % zlib.crc32(open(salida, 'rb').read()), 'oclusion media antes %.3f ahora %.3f, p95 %.2f %.2f' % (A[..., 2][m].mean(), B[m].mean(), np.percentile(A[..., 2][m], 95), np.percentile(B[m], 95)))


if __name__ == "__main__":
    if sys.argv[1] == 'horno': os.makedirs(sys.argv[2], exist_ok=True); horno(*sys.argv[2:5])
    else: armar(*sys.argv[2:5])
