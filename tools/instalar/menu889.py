# (24/12) Pasto 3D en la camara de juego: suma la fila 889 y sus tres renglones de menu a un ini vivo, y cambia cuatro valores (x887, y885, z885, x886).
# Uso: python menu889.py <ini vivo> <ini del repo del mismo idioma>. Conserva latin-1, fines de linea y lo demas que haya tocado Agustin; no repite.
# Los cuatro valores solo se cambian si siguen como se instalaron; si Agustin los movio desde el menu, quedan los suyos y se avisa.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")
CAMBIAN = ((b"x887", 2.5), (b"y885", 2.6), (b"z885", 1.7), (b"x886", 0.6))


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


if any(l.startswith(b"choice = x889 |") for l in L):
    sys.exit("ya estaba: no se toca " + dst)
for pre in (b"choice = x889 |", b"slider = z889 |", b"slider = y889 |"):
    L.insert(una(L, b"choice = w885 |"), S[una(S, pre)])
if any(l.startswith(b"x889 =") for l in S):   # el ini principal (los de idioma no llevan valores)
    at = una(L, b"w887 =") + 1
    L[at:at] = [S[una(S, b"; (24/12) CAMARA DE JUEGO: x889")]] + [S[una(S, k)] for k in (b"x889 =", b"y889 =", b"z889 =", b"w889 =")]
    for k, antes in CAMBIAN:
        i = una(L, k + b" ="); hoy = float(L[i].split(b"=")[1].split(b";")[0]); n = S[una(S, k + b" =")]
        if abs(hoy - antes) < 0.001:
            L[i] = n; print("%s: %g -> %s" % (k.decode(), antes, n.split(b"=")[1].strip().decode()))
        else:
            print("OJO %s = %g lo movio Agustin: queda" % (k.decode(), hoy))
open(dst, 'wb').write(nl.join(L)); print("listo:", dst)
