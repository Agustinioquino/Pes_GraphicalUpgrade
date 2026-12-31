# (24/12) Filas 897 a 900 (mapas propios de la cara, hebras nitidas, luz a la sombra del pelo, menos hebras de lejos), x628 y el aviso de x802
# con sus renglones de menu, en un ini vivo.
# Uso: python filas897_900.py <ini vivo> <ini del repo del mismo idioma>. Conserva latin-1, fines de linea y lo que haya tocado Agustin; no repite.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


def bloque(desde, hasta, ancla, ya, antes=False):   # copia las lineas desde..hasta (las dos incluidas) al lado del ancla
    if any(l.startswith(ya) for l in L):
        print("ya estaba:", ya.decode()); return
    a, z = una(S, desde), una(S, hasta); i = una(L, ancla) + (0 if antes else 1)
    assert 0 <= z - a < 20, "bloque raro %r" % desde
    L[i:i] = S[a:z + 1]


bloque(b"choice = x897 |", b"slider = y900 |", b"choice = x645 |", b"choice = x897 |")
i, j = una(L, b"choice = x802 |"), una(S, b"choice = x802 |")
assert L[i].split(b"|")[1:3] == S[j].split(b"|")[1:3], "x802 vivo tiene otro nombre u otras opciones"
L[i] = S[j]   # misma opcion, con el aviso de no usarla
if any(l.startswith(b"x897 =") for l in S):   # el ini principal (los de idioma no llevan valores)
    bloque(b"; (24/12) MAPAS NUEVOS DE UNA CARA", b"y900 =", b"x645 =", b"x897 =")
    bloque(b"x628 =", b"x628 =", b"y628 =", b"x628 =", antes=True)
open(dst, 'wb').write(nl.join(L)); print("listo:", dst)
