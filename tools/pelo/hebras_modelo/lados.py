# (15/12 q6o44g) LADO Y DIRECCION DE CADA CINTA COHERENTES CON SU FORMA.
# raiz6.py copia la normal (N) y el costado (T) de los vertices de otra hebra (filas "rows") para la capa de abajo y algunas raices: en
# ~4800 hebras el costado guardado no coincide con la cinta (el vertice izquierdo no queda en -T) y la direccion de la fibra que lee el
# shader (cross(N, T) x T.w) no sigue a la hebra. Eso tuerce la luz de esas hebras y rompe el ensanche a un pixel (pes_hairpx.hlsli),
# que abre cada vertice hacia su lado = signo(N . T).
# Arreglo, solo en las hebras incoherentes: T = costado real de la cinta, N = normal copiada enderezada (perpendicular a la hebra y al
# costado) inclinada +-0.55 como el resto, direccion de la fibra de la punta a la raiz (como la mayoria de las hebras calcadas, v5) y
# el sentido de los triangulos igual que antes respecto de la cinta. Las hebras que ya estaban bien no se tocan.
import numpy as np

nz = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def arreglar(R, umbral=0.9):
    V = R['V'].copy(); N = R['N'].copy(); T = R['T'].copy(); F = R['F'].copy(); sid = R['sid']
    s2 = sid[0::2]; ini = np.r_[0, np.flatnonzero(np.diff(s2)) + 1]; fin = np.r_[ini[1:], len(s2)]
    fs = sid[F[:, 0]]                                                     # hebra de cada triangulo
    fo = np.argsort(fs, kind='stable'); fsb = np.searchsorted(fs[fo], s2[ini]); fse = np.searchsorted(fs[fo], s2[ini], 'right')
    nfix = 0; nsw = 0
    for a, b, fa, fb in zip(ini, fin, fsb, fse):
        if b - a < 2: continue
        L = V[2 * a:2 * b:2]; Rr = V[2 * a + 1:2 * b:2]; C = (L + Rr) / 2; hw = (Rr - L) / 2
        tg = nz(np.gradient(C, axis=0)); Tl = T[2 * a:2 * b:2, :3]
        B = np.cross(N[2 * a:2 * b:2], Tl) * T[2 * a:2 * b:2, 3:4]
        okS = np.mean(np.sum(nz(hw) * Tl, 1)); okB = np.mean(np.abs(np.sum(nz(B) * tg, 1)))
        if okS > umbral and okB > 0.5: continue
        srn = nz(hw - tg * np.sum(hw * tg, 1, keepdims=True))
        nr = nz(N[2 * a:2 * b:2] + N[2 * a + 1:2 * b:2])
        nr = nr - tg * np.sum(nr * tg, 1, keepdims=True); nr = nr - srn * np.sum(nr * srn, 1, keepdims=True)
        bad = np.linalg.norm(nr, axis=1) < 1e-3; nr[bad] = np.cross(tg[bad], srn[bad]); nr = nz(nr)
        sw = False
        if np.mean(np.sum(np.cross(nr, srn) * tg, 1)) > 0:                 # fibra de la punta a la raiz: si no, se cambian izquierda y derecha
            L, Rr = Rr.copy(), L.copy(); srn = -srn; nsw += 1; sw = True
            V[2 * a:2 * b:2] = L; V[2 * a + 1:2 * b:2] = Rr
        N[2 * a:2 * b:2] = nz(nr - 0.55 * srn); N[2 * a + 1:2 * b:2] = nz(nr + 0.55 * srn)
        T[2 * a:2 * b, :3] = np.repeat(srn, 2, 0); T[2 * a:2 * b, 3] = 1.0
        if sw:                                                            # al cambiar izquierda y derecha se invierte cada triangulo: se
            fi = fo[fa:fb]; F[fi] = F[fi][:, [0, 2, 1]]                   # da vuelta el orden para que quede como estaba
        nfix += 1
    out = dict(R); out.update(V=V, N=N, T=T, F=F)
    return out, nfix, nsw


if __name__ == '__main__':
    import sys
    R = dict(np.load(sys.argv[1])); o, n, s = arreglar(R)
    print('hebras arregladas: %d (izquierda / derecha cambiadas en %d)' % (n, s))
    np.savez(sys.argv[2], **o)
