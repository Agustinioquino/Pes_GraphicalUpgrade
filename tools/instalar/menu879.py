# Agrega la fila 879 (valores, solo al ini en castellano), la tarjeta [MenuBrazoManga] y los renglones z879 / w879.
# Uso: python menu879.py <ini vivo> <ini del repo del mismo idioma>. Toma los textos del repo; conserva latin-1 y fines de linea; no repite.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


if any(b"879" in l and l.startswith((b"choice", b"toggle", b"x879")) for l in L):
    sys.exit("ya estaba: no se toca " + dst)
mas = 0
for nuevo, ancla in ((b"choice = z879 ", b"slider = z80 "), (b"choice = w879 ", b"slider = w878 ")):
    L.insert(una(L, ancla) + 1, S[una(S, nuevo)]); mas += 1
i = una(S, b"[MenuBrazoManga]"); j = i
while S[j].strip():
    j += 1
k = una(L, b"choice = w323 ")
L[k + 1:k + 1] = [b""] + S[i:j]; mas += j - i + 1
if any(l.startswith(b"x879 =") for l in S):
    i = una(S, b"x879 ="); j = i
    while S[j - 1].startswith(b";"):
        j -= 1
    k = una(L, b"w878 =")
    L[k + 1:k + 1] = S[j:i + 4]; mas += i + 4 - j
open(dst, 'wb').write(nl.join(L)); print("lineas nuevas:", mas)
