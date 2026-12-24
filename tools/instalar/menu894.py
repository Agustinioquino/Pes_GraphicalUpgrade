# (24/12) Penumbra real: suma la fila 894 y sus dos renglones de menu a un ini vivo.
# Uso: python menu894.py <ini vivo> <ini del repo del mismo idioma>. Conserva latin-1, fines de linea y lo que haya tocado Agustin; no repite.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


if any(l.startswith(b"slider = x894 |") for l in L):
    sys.exit("ya estaba: no se toca " + dst)
i = una(L, b"choice = z800 |") + 1
L[i:i] = [S[una(S, b"slider = x894 |")], S[una(S, b"choice = w894 |")]]
i = una(L, b"choice = w137 |") + 1   # del hilo del pasto (PR 146): la raya recta donde empieza el desenfoque
L[i:i] = [S[una(S, b"choice = w889 |")]]
if any(l.startswith(b"x894 =") for l in S):   # el ini principal (los de idioma no llevan valores)
    a = una(S, b"; (24/12) PENUMBRA REAL"); z = una(S, b"w894 =") + 1; i = una(L, b"w891 =") + 1
    L[i:i] = S[a:z]
open(dst, 'wb').write(nl.join(L)); print("listo:", dst)
