# (24/12) Manojos del pasto en la camara de juego: suma el renglon w886 debajo de x886 y pone w886 = 1 (solo si sigue en 0 o no esta).
# Uso: python menu886.py <ini vivo> <ini del repo del mismo idioma>. Conserva latin-1, fines de linea y lo demas que haya tocado Agustin; no repite.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")
if any(l.startswith(b"slider = w886 |") for l in L):
    sys.exit("ya estaba: no se toca " + dst)


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


L.insert(una(L, b"slider = x886 |") + 1, S[una(S, b"slider = w886 |")])
if any(l.startswith(b"w886 =") for l in S):   # el ini principal (los de idioma no llevan valores)
    if any(l.startswith(b"w886 =") for l in L):
        i = una(L, b"w886 =")
        if float(L[i].split(b"=")[1].split(b";")[0]) == 0.0:
            L[i] = b"w886 = 1"
    else:
        L.insert(una(L, b"z886 =") + 1, b"w886 = 1")
open(dst, 'wb').write(nl.join(L)); print("listo:", dst)
