# Agrega las filas 882, 884 y z / w 880 (valores, solo al ini en castellano) y sus renglones de menu: sombra de la ropa con fisica, camisetas por
# personaje, muslo bajo el short y rebote de la pierna con el juego lento (y884).
# Uso: python menu882.py <ini vivo> <ini del repo del mismo idioma>. Conserva la codificacion, los fines de linea y todos los valores. Cada parte se
# agrega solo si falta: sirve tambien sobre un ini que ya tenia una version anterior de este script.
import sys
dst, src = sys.argv[1], sys.argv[2]
b = open(dst, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
S = open(src, 'rb').read().replace(b"\r\n", b"\n").split(b"\n"); hechas = []


def una(lista, pre):
    at = [i for i, l in enumerate(lista) if l.startswith(pre)]
    assert len(at) == 1, "%r aparece %d veces" % (pre, len(at))
    return at[0]


def esta(lista, pre): return any(l.startswith(pre) for l in lista)
def tras(ancla, nuevas): k = una(L, ancla); L[k + 1:k + 1] = nuevas; hechas.append(nuevas[-1].split(b"|")[0].decode('cp1252').strip())


if not esta(L, b"choice = x882 "):
    i = una(S, b"choice = x882 "); assert S[i + 1].startswith(b"slider = y882 ") and S[i + 2].startswith(b"choice = w882 ")
    if esta(L, b"choice = w806 "): tras(b"choice = w806 ", S[i:i + 3])
    else:   # los menus en ingles y portugues no traian la tarjeta entera
        k = una(L, b"[MenuDynSun]"); a = una(S, b"[MenuCharShadow]"); L[k:k] = S[a:i + 4]; hechas.append("MenuCharShadow")
if not esta(L, b"choice = x884 "): tras(b"choice = y879 ", [S[una(S, b"choice = x884 ")]])   # brazo: comparar con la lista por lugar
if not esta(L, b"slider = z880 "): i = una(S, b"slider = z880 "); tras(b"choice = y880 ", S[i:i + 2])   # muslo bajo el short
if not esta(L, b"choice = y884 "): tras(b"slider = w880 ", [S[una(S, b"choice = y884 ")]])   # rebote con el juego lento
if esta(S, b"x882 ="):   # valores: solo el ini en castellano los trae
    if not esta(L, b"x882 ="): i = una(S, b"x882 ="); tras(b"w559 =", S[i - 3:i + 4])
    if not esta(L, b"x884 ="): i = una(S, b"x884 ="); tras(b"w879 =", S[i - 1:i + 1])
    if not esta(L, b"y884 ="): i = una(S, b"y884 ="); tras(b"x884 =", S[i - 1:i + 1])
    if not esta(L, b"z880 ="): i = una(S, b"z880 ="); tras(b"y880 =", S[i - 1:i + 3])
if not hechas: sys.exit("ya estaba todo: no se toca " + dst)
open(dst, 'wb').write(nl.join(L)); print("listo", dst, "|", "; ".join(hechas))
