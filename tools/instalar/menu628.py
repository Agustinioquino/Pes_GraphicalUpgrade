# Agrega y628 (valor, solo al ini en castellano; opcion en los tres menus) y actualiza los textos de w802 y w805.
# Uso: python menu628.py <ini vivo> <ini del repo del mismo idioma>. Conserva latin-1 y fines de linea; no cambia ningun valor; no repite.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")


def una(lista, pat):
    at = [i for i, l in enumerate(lista) if any(l.startswith(k + pat) for k in (b"choice = ", b"slider = ", b""))]
    assert len(at) == 1, "%r aparece %d veces" % (pat, len(at))
    return at[0]


if any(l.startswith(b"choice = y628 ") for l in L):
    sys.exit("ya estaba: no se toca " + dst)
for f in (b"w802 | ", b"w805 | "):
    at = [i for i, l in enumerate(L) if l.startswith((b"choice = " + f, b"slider = " + f))]
    assert at and all(L[i] == L[at[0]] for i in at), "%r: %d renglones distintos" % (f, len(at))
    L[at[0]] = S[una(S, f)]
    for i in reversed(at[1:]): del L[i]   # el ini vivo trae el renglon de w805 repetido
k = una(L, b"x858 | "); L.insert(k + 1, S[una(S, b"y628 | ")])
if any(l.startswith(b"y628 =") for l in S) and not any(l.startswith(b"y628 =") for l in L):
    i = una(S, b"y628 ="); k = una(L, b"w805 ="); L[k + 1:k + 1] = S[i - 1:i + 1]
open(dst, 'wb').write(nl.join(L)); print("listo", dst)
