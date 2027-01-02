# (15/12 68b8mw, Agustin: "que los ojos llenen por completo los huecos... pasa en todas las caras") agrega a la tarjeta [MenuEyesV2] el
# ajuste del globo al hueco (fila 649, VS 69758ab9) y los parpados que siguen al ojo con las expresiones apagadas (fila 650,
# exprbones.cpp), al final de la tarjeta. Uso: python3 menu_ojo_hueco.py <ini> <es|en|pt>.
# Conserva latin-1 y fines de linea; no repite.
import sys
T = {
 "es": ["choice = w649 | Ojo que llena el hueco | Sí;No | Sí = el globo del ojo se agranda un poco y se adelanta para tocar los párpados (sin el hueco oscuro). Las sombras del sol usan el ojo del juego. No = como el juego.",
        "slider = x649 | Tamaño del ojo | 0 | 1.3 | 0 = 1.06 (recomendado); 1 = como el juego. Si el blanco del ojo asoma por las comisuras, bajarlo. | %.2f",
        "slider = y649 | Ojo hacia adelante (mm) | -1 | 2 | 0 = 0.5 mm. Más = más afuera. Si atraviesa los párpados, bajarlo. | %.2f",
        "slider = z649 | Ojo hacia arriba (mm) | -2 | 2 | Corre el globo arriba o abajo dentro del hueco. 0 = nada. | %.2f",
        "choice = x650 | Párpados que siguen al ojo | Sí;No | Sí = los párpados de arriba y de abajo acompañan al ojo cuando mira arriba, abajo o al costado, también con \"Expresiones más marcadas\" apagado. No = como antes."],
 "en": ["choice = w649 | Eye fills the socket | Yes;No | Yes = the eyeball grows a little and moves forward to touch the eyelids (no dark gap). Sun shadows use the game eye. No = as the game.",
        "slider = x649 | Eye size | 0 | 1.3 | 0 = 1.06 (recommended); 1 = as the game. If the white shows past the corners, lower it. | %.2f",
        "slider = y649 | Eye forward (mm) | -1 | 2 | 0 = 0.5 mm. More = further out. If it pokes through the eyelids, lower it. | %.2f",
        "slider = z649 | Eye up (mm) | -2 | 2 | Moves the eyeball up or down inside the socket. 0 = none. | %.2f",
        "choice = x650 | Eyelids follow the eye | Yes;No | Yes = upper and lower eyelids follow the eye when it looks up, down or sideways, also with \"Stronger expressions\" off. No = as before."],
 "pt": ["choice = w649 | Olho que preenche a cavidade | Sim;Não | Sim = o globo do olho cresce um pouco e vem para frente até tocar as pálpebras (sem o vão escuro). As sombras do sol usam o olho do jogo. Não = como o jogo.",
        "slider = x649 | Tamanho do olho | 0 | 1.3 | 0 = 1.06 (recomendado); 1 = como o jogo. Se o branco aparecer nos cantos, diminuir. | %.2f",
        "slider = y649 | Olho para frente (mm) | -1 | 2 | 0 = 0.5 mm. Mais = mais para fora. Se atravessar as pálpebras, diminuir. | %.2f",
        "slider = z649 | Olho para cima (mm) | -2 | 2 | Move o globo para cima ou para baixo na cavidade. 0 = nada. | %.2f",
        "choice = x650 | Pálpebras que seguem o olho | Sim;Não | Sim = as pálpebras de cima e de baixo acompanham o olho quando olha para cima, para baixo ou para o lado, também com \"Expressões mais marcadas\" desligado. Não = como antes."],
}
fn, lang = sys.argv[1], sys.argv[2]
b = open(fn, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
have = [x for x in T[lang] if any(l.strip().startswith(x.encode("latin1")[:13]) for l in L)]
new = [x for x in T[lang] if x not in have]
if not new: print("ya estaba"); sys.exit(0)
s0 = [i for i, l in enumerate(L) if l.strip() == b"[MenuEyesV2]"]; assert len(s0) == 1, "sin [MenuEyesV2] (correr antes menu_635_636.py)"
i = s0[0] + 1; last = s0[0]
while i < len(L) and not L[i].strip().startswith(b"["):
    if L[i].strip(): last = i
    i += 1
L[last + 1:last + 1] = [x.encode("latin1") for x in new]
open(fn, 'wb').write(nl.join(L)); print("agregadas despues de la linea", last + 1)
