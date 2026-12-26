# Agrega la fila 880 de las piernas (x ligamentos, y musculos en la pierna; valores solo al ini en castellano) y sus dos renglones de menu.
# Uso: python menu880.py <ini vivo> <ini del repo del mismo idioma>. Conserva latin-1, fines de linea y todos los valores; no repite.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


if any(l.startswith(b"choice = y880 ") for l in L):
    sys.exit("ya estaba: no se toca " + dst)
for ancla, renglon in ((b"choice = w879 ", b"choice = y880 "), (b"slider = y305 ", b"slider = x880 ")):
    L.insert(una(L, ancla) + 1, S[una(S, renglon)])
if any(l.startswith(b"x880 =") for l in S) and not any(l.startswith(b"x880 =") for l in L):
    i = una(S, b"x880 ="); k = una(L, b"w879 =")
    assert S[i + 2].startswith(b"y880 =")
    L[k + 1:k + 1] = S[i - 1:i + 3]
open(dst, 'wb').write(nl.join(L)); print("listo", dst)
