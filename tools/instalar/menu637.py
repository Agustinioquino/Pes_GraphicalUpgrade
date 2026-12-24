# (24/12) Caras asperas: y637 / z637 (SSS de las caras convertidas sin marca de piel) y sus dos renglones de menu en un ini vivo.
# Uso: python menu637.py <ini vivo> <ini del repo del mismo idioma>. Conserva latin-1, fines de linea y lo que haya tocado Agustin; no repite.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


if any(l.startswith(b"choice = y637 |") for l in L):
    sys.exit("ya estaba: no se toca " + dst)
i = una(L, b"choice = z616 |") + 1
L[i:i] = [S[una(S, b"choice = y637 |")], S[una(S, b"choice = z637 |")]]
if any(l.startswith(b"y637 =") for l in S):   # el ini principal (los de idioma no llevan valores)
    a = una(S, b"; (24/12) CARAS SIN MARCA"); i = una(L, b"w95 =") + 1
    L[i:i] = S[a:a + 3]
open(dst, 'wb').write(nl.join(L)); print("listo:", dst)
