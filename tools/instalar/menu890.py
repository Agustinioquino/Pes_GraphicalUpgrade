# (24/12) El estadio en los rayos: suma las filas 890 y 891 y su tarjeta de menu a un ini vivo.
# Uso: python menu890.py <ini vivo> <ini del repo del mismo idioma>. Conserva latin-1, fines de linea y lo que haya tocado Agustin; no repite.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


if any(l.startswith(b"[MenuEstadioRayos]") for l in L):
    sys.exit("ya estaba: no se toca " + dst)
a = una(S, b"[MenuEstadioRayos]"); z = una(S, b"choice = w891 |") + 1
i = una(L, b"slider = w808 |") + 1
L[i:i] = [b""] + S[a:z]
if any(l.startswith(b"x890 =") for l in S):   # el ini principal (los de idioma no llevan valores)
    a = una(S, b"; (24/12) EL ESTADIO EN LOS RAYOS"); z = una(S, b"w891 =") + 1; i = una(L, b"w889 =") + 1
    L[i:i] = S[a:z]
open(dst, 'wb').write(nl.join(L)); print("listo:", dst)
