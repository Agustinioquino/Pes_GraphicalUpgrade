# (14/12 tc7k1c) z109 "Color en la sombra" pasa de 0..1 a -1..1: negativo = SOMBRA NEUTRA (sin el azul del cielo, mas negra; 619b).
# En el ini principal pone z109 = -0.6. Uso: python3 menu_z109_sombra_neutra.py <ini> <es|en|pt>. Conserva latin-1 y fines de linea.
import sys
T = {"es": "slider = z109 | Color en la sombra | -1 | 1 | Negativo = sombra neutra: donde no da el sol la luz pierde el azul del cielo y queda mas negra, como una sombra real (-0.6 = recomendado, -1 = gris y 30 % mas oscura). Positivo = saturacion extra en la sombra (como antes). 0 = la del juego. | %.2f",
     "en": "slider = z109 | Colour in shadow | -1 | 1 | Negative = neutral shadow: where the sun does not reach, the light loses the blue of the sky and gets darker, like a real shadow (-0.6 = recommended, -1 = grey and 30 % darker). Positive = extra saturation in shadow (as before). 0 = the game's. | %.2f",
     "pt": "slider = z109 | Cor na sombra | -1 | 1 | Negativo = sombra neutra: onde o sol nao chega a luz perde o azul do ceu e fica mais escura, como uma sombra real (-0.6 = recomendado, -1 = cinza e 30 % mais escura). Positivo = saturacao extra na sombra (como antes). 0 = a do jogo. | %.2f"}
fn, lang = sys.argv[1], sys.argv[2]
b = open(fn, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
k = [i for i, l in enumerate(L) if l.startswith(b"slider = z109 |")]; assert len(k) == 1, "sin el slider z109"
L[k[0]] = T[lang].encode("latin1")
if lang == "es":
    v = [i for i, l in enumerate(L) if l.startswith(b"z109 =")]; assert v, "sin z109 en [Constants]"
    for i in v: L[i] = b"z109 = -0.6"
open(fn, 'wb').write(nl.join(L)); print("listo", lang)
