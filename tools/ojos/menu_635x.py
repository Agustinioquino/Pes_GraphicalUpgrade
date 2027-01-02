# (15/12 68b8mw, Agustin: "puedes mejorar el sombreado de los ojos y su oclusion?") agrega a la tarjeta [MenuEyesV2] la eleccion x635
# (oclusion de los parpados v3, esclerotica y menisco de lagrima en fccd955f; Si = nuevo, No = como el 14/12), debajo de y636.
# Uso: python3 menu_635x.py <ini> <es|en|pt>. Conserva latin-1 y fines de linea; no repite.
import sys
T = {
 "es": "choice = x635 | Oclusión de los párpados nueva | Sí;No | Sí = el ojo queda hundido entre los párpados (sombra de contacto arriba y abajo, blanco menos blanco y rosado hacia los lagrimales, tira mojada de lágrima abajo). No = la sombra del párpado del 14/12.",
 "en": "choice = x635 | New eyelid occlusion | Yes;No | Yes = the eye sits inside the eyelids (contact shadow above and below, sclera less white and pinker toward the corners, wet tear line below). No = the 14/12 eyelid shadow.",
 "pt": "choice = x635 | Oclusão das pálpebras nova | Sim;Não | Sim = o olho fica afundado entre as pálpebras (sombra de contato em cima e embaixo, branco menos branco e rosado nos cantos, faixa molhada de lágrima embaixo). Não = a sombra da pálpebra de 14/12.",
}
fn, lang = sys.argv[1], sys.argv[2]
b = open(fn, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
if any(l.strip().startswith(b"choice = x635") for l in L): print("ya estaba"); sys.exit(0)
s0 = [i for i, l in enumerate(L) if l.strip() == b"[MenuEyesV2]"]; assert len(s0) == 1, "sin [MenuEyesV2] (correr antes menu_635_636.py)"
i = s0[0] + 1
while i < len(L) and not L[i].strip().startswith(b"["):
    if L[i].strip().startswith(b"slider = y636"): break
    i += 1
assert i < len(L) and L[i].strip().startswith(b"slider = y636"), "sin y636 en [MenuEyesV2]"
L.insert(i + 1, T[lang].encode("latin1"))
open(fn, 'wb').write(nl.join(L)); print("agregada en la linea", i + 2)
