# Agrega las filas 885..887 (valores, solo al ini en castellano), la tarjeta [MenuGrassCercaJuego] y las opciones nuevas de w107.
# Uso: python menu885.py <ini vivo> <ini del repo del mismo idioma>. Toma los textos del repo; conserva latin-1 y fines de linea; no repite.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


if any(l.startswith((b"[MenuGrassCercaJuego]", b"x885 =")) for l in L):
    sys.exit("ya estaba: no se toca " + dst)
L[una(L, b"choice = w107 ")] = S[una(S, b"choice = w107 ")]
i = una(S, b"[MenuGrassCercaJuego]"); j = i
while S[j].strip():
    j += 1
k = una(L, b"[MenuGrassNatural]")
L[k:k] = S[i:j] + [b""]; mas = j - i + 1
if any(l.startswith(b"x885 =") for l in S):
    i = una(S, b"x885 ="); j = una(S, b"w887 =") + 1
    while S[i - 1].startswith(b";"):
        i -= 1
    k = una(L, b"w879 =")
    L[k + 1:k + 1] = S[i:j]; mas += j - i
open(dst, 'wb').write(nl.join(L)); print("lineas nuevas:", mas)
