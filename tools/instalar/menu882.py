# Agrega la fila 882 (valores, solo al ini en castellano) y sus tres renglones de menu (sombra de la ropa con fisica).
# Uso: python menu882.py <ini vivo> <ini del repo del mismo idioma>. Conserva latin-1, fines de linea y todos los valores; no repite.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


if any(l.startswith(b"choice = x882 ") for l in L):
    sys.exit("ya estaba: no se toca " + dst)
i = una(S, b"choice = x882 ")
assert S[i + 1].startswith(b"slider = y882 ") and S[i + 2].startswith(b"choice = w882 ")
if any(l.startswith(b"choice = w806 ") for l in L):
    k = una(L, b"choice = w806 "); L[k + 1:k + 1] = S[i:i + 3]
else:   # los menus en ingles y portugues no traian la tarjeta entera
    k = una(L, b"[MenuDynSun]"); a = una(S, b"[MenuCharShadow]"); L[k:k] = S[a:i + 4]
if any(l.startswith(b"x882 =") for l in S) and not any(l.startswith(b"x882 =") for l in L):
    i = una(S, b"x882 ="); k = una(L, b"w559 ="); L[k + 1:k + 1] = S[i - 3:i + 4]
open(dst, 'wb').write(nl.join(L)); print("listo", dst)
