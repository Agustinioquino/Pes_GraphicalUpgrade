# Agrega w881 (valor, solo al ini en castellano) y su renglon de menu: malla entera en los rayos para los jugadores que se ven.
# Uso: python menu881w.py <ini vivo> <ini del repo del mismo idioma>. Conserva la codificacion, los fines de linea y todos los valores; no repite.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


if any(l.startswith(b"choice = w881 ") for l in L):
    sys.exit("ya estaba: no se toca " + dst)
L.insert(una(L, b"slider = z881 ") + 1, S[una(S, b"choice = w881 ")])
if any(l.startswith(b"w881 =") for l in S) and not any(l.startswith(b"w881 =") for l in L):
    L[una(L, b"x881 =") - 1] = S[una(S, b"x881 =") - 1]
    L.insert(una(L, b"z881 =") + 1, S[una(S, b"w881 =")])
open(dst, 'wb').write(nl.join(L)); print("listo", dst)
