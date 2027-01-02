# (24/12) Filas 895 (caras convertidas con el shader de piel) y 896 (color nuevo) con sus renglones de menu en un ini vivo.
# Uso: python filas895_896.py <ini vivo> <ini del repo del mismo idioma>. Conserva latin-1, fines de linea y lo que haya tocado Agustin; no repite.
# Antes hay que pasar menu637.py (el renglon de x895 va despues del de z637).
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


def bloque(desde, n, despues, ya):
    if any(l.startswith(ya) for l in L):
        print("ya estaba:", ya.decode()); return
    a = una(S, desde); i = una(L, despues) + 1; L[i:i] = S[a:a + n]


bloque(b"choice = x895 |", 1, b"choice = z637 |", b"choice = x895 |")
bloque(b"choice = x896 |", 4, b"slider = z633 |", b"choice = x896 |")
if any(l.startswith(b"x895 =") for l in S):   # el ini principal (los de idioma no llevan valores)
    bloque(b"; (24/12) CARAS CONVERTIDAS CON", 2, b"w894 =", b"x895 =")
    bloque(b"; (24/12) COLOR NUEVO", 6, b"x895 =", b"x896 =")
open(dst, 'wb').write(nl.join(L)); print("listo:", dst)
