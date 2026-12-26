# Agrega la fila 878 (valores, solo al ini en castellano) y sus 4 renglones de menu despues de "slider = z263".
# Uso: python3 menu878.py <ini vivo> <ini del repo del mismo idioma>. Toma los textos del repo; conserva latin-1 y fines de linea; no repite.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n")
men = [l for l in S if l.startswith((b"choice = x878 ", b"choice = y878 ", b"slider = z878 ", b"slider = w878 "))]; assert len(men) == 4
if any(l.startswith(b"choice = x878 ") for l in L): print("menu: ya estaba")
else:
    at = [i for i, l in enumerate(L) if l.startswith(b"slider = z263 ")]; assert len(at) == 1, "sin la linea z263"
    L[at[0] + 1:at[0] + 1] = men; print("menu: 4 despues de la linea", at[0] + 1)
if any(l.startswith(b"x878 =") for l in S):
    if any(l.startswith(b"x878 =") for l in L): print("valores: ya estaban")
    else:
        i = S.index(b"x878 = 1"); j = i
        while S[j - 1].startswith(b";"): j -= 1
        at = [k for k, l in enumerate(L) if l.startswith(b"w860 =")]; assert len(at) == 1, "sin la linea w860"
        L[at[0] + 1:at[0] + 1] = [b""] + S[j:i + 4]; print("valores: despues de la linea", at[0] + 1)
open(dst, 'wb').write(nl.join(L))
