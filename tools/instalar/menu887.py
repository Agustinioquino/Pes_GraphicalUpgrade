# (24/12) Franja de pasto aplastada: suma el deslizador w887 (capas de cerca, 0 = sin tope) y el texto nuevo de w885 en un ini vivo.
# Uso: python menu887.py <ini vivo> <ini del repo del mismo idioma>. Conserva latin-1, fines de linea y lo demas que haya tocado Agustin; no repite.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


if any(l.startswith(b"slider = w887 |") for l in L):
    sys.exit("ya estaba: no se toca " + dst)
L[una(L, b"choice = w885 |")] = S[una(S, b"choice = w885 |")]
L.insert(una(L, b"slider = z887 |"), S[una(S, b"slider = w887 |")])
open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


if any(l.startswith(b"slider = w887 |") for l in L):
    sys.exit("ya estaba: no se toca " + dst)
L[una(L, b"choice = w885 |")] = S[una(S, b"choice = w885 |")]
L.insert(una(L, b"slider = z887 |"), S[una(S, b"slider = w887 |")])
if any(l.startswith(b"w887 =") for l in S):   # valores: solo el ini en castellano
    i = una(L, b"w887 =")
    if L[i].split(b"=")[1].strip() in (b"0", b"0.0", b"0.000", b""):
        L[i] = b"w887 = 6"
open(dst, 'wb').write(nl.join(L)); print("listo:", dst)
