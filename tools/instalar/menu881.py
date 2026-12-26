# Agrega la fila 881 (valores, solo al ini en castellano), sus tres renglones de menu y los textos nuevos de w800 y w808 (rayos).
# Uso: python menu881.py <ini vivo> <ini del repo del mismo idioma>. Conserva latin-1, fines de linea y todos los valores; no repite.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


if any(l.startswith(b"choice = x881 ") for l in L):
    sys.exit("ya estaba: no se toca " + dst)
for f in (b"slider = w800 ", b"slider = w808 "):
    L[una(L, f)] = S[una(S, f)]
k = una(L, b"slider = w800 "); i = una(S, b"choice = x881 ")
assert S[i + 1].startswith(b"slider = y881 ") and S[i + 2].startswith(b"slider = z881 ")
L[k + 1:k + 1] = S[i:i + 3]
if any(l.startswith(b"x881 =") for l in S) and not any(l.startswith(b"x881 =") for l in L):
    i = una(S, b"x881 ="); k = una(L, b"w800 ="); L[k + 1:k + 1] = S[i - 1:i + 3]
open(dst, 'wb').write(nl.join(L)); print("listo", dst)
