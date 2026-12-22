#!/usr/bin/env python3
# (19/12 tc7k1c, Agustin: "y fuera del sss?") controles de piel que actuan y no tenian menu: marcas de la piel (y124, tarjeta Piel nueva v5)
# y borde de la sombra del sol en la piel (fila 625, tarjeta Ambiente sobre la piel). La fila 625 vacia = prendida: para que un control
# suelto no la apague, en el ini de valores (es) se agrega w625 = 1 despues de w622.
# Uso: menu_124_625.py <archivo ini> <es|en|pt>   (latin-1, respeta CRLF; no hace nada si ya estan)
import sys
A = {  # despues de "choice = z616"
 'es': ["slider = y124 | Marcas de la piel | 0 | 1 | Realza lunares, pecas, manchas y venitas que la cara ya tiene pintadas. No inventa marcas. 0 = como el juego; 0.5 = natural. | %.2f"],
 'en': ["slider = y124 | Skin marks | 0 | 1 | Brings out moles, freckles, blotches and small veins already painted on the face. It never invents marks. 0 = as the game; 0.5 = natural. | %.2f"],
 'pt': ["slider = y124 | Marcas da pele | 0 | 1 | Realça pintas, sardas, manchas e veias pequenas que o rosto já tem pintadas. Não inventa marcas. 0 = como o jogo; 0.5 = natural. | %.2f"],
}
B = {  # despues de "choice = x624"
 'es': ["choice = w625 | Borde rojizo de la sombra del sol | Apagado=0;Prendido=1 | Prendido = en el borde de las sombras duras sobre la piel (nariz sobre la mejilla, contacto) aparece el filo rojizo de 2 a 3 mm de la piel real. No aclara ni oscurece la sombra. Cerca de las caras con SSS en la textura no se suma.",
        "slider = x625 | Ancho del borde rojizo | 0 | 2 | 1 = real; 0 cuenta como 1. | %.2f",
        "choice = y625 | Dónde cruza la contraluz | Según el grosor del modelo=0;Como antes (mapa del juego)=1 | Según el modelo = la luz solo cruza donde la cara es fina de verdad (orejas, aletas de la nariz, párpados, labios).",
        "choice = z625 | Translucidez según el tono de piel | Prendido=0;Apagado=1 | Prendido = las caras con un mapa de translucidez fuera de rango (convertidas) se llevan a un valor real según su tono: la piel oscura deja pasar menos luz. Apagado = el mapa de cada cara tal cual."],
 'en': ["choice = w625 | Reddish edge of the sun shadow | Off=0;On=1 | On = hard shadow edges on skin (nose on the cheek, contact) get the 2 to 3 mm reddish rim of real skin. It neither lightens nor darkens the shadow. Not added near faces with texture SSS.",
        "slider = x625 | Reddish edge width | 0 | 2 | 1 = real; 0 counts as 1. | %.2f",
        "choice = y625 | Where backlight crosses | By model thickness=0;As before (game map)=1 | By model = light only crosses where the face is really thin (ears, nostrils, eyelids, lips).",
        "choice = z625 | Translucency by skin tone | On=0;Off=1 | On = faces whose translucency map is out of range (converted) are brought to a real value for their tone: dark skin lets less light through. Off = each face's map as is."],
 'pt': ["choice = w625 | Borda avermelhada da sombra do sol | Desligado=0;Ligado=1 | Ligado = na borda das sombras duras sobre a pele (nariz sobre a bochecha, contato) aparece o fio avermelhado de 2 a 3 mm da pele real. Não clareia nem escurece a sombra. Perto dos rostos com SSS na textura não é somado.",
        "slider = x625 | Largura da borda avermelhada | 0 | 2 | 1 = real; 0 conta como 1. | %.2f",
        "choice = y625 | Onde a contraluz atravessa | Pela espessura do modelo=0;Como antes (mapa do jogo)=1 | Pelo modelo = a luz só atravessa onde o rosto é fino de verdade (orelhas, abas do nariz, pálpebras, lábios).",
        "choice = z625 | Translucidez pelo tom de pele | Ligado=0;Desligado=1 | Ligado = rostos com mapa de translucidez fora da faixa (convertidos) vão para um valor real pelo seu tom: pele escura deixa passar menos luz. Desligado = o mapa de cada rosto como está."],
}
p, lang = sys.argv[1], sys.argv[2]
raw = open(p, 'rb').read(); nl = b'\r\n' if b'\r\n' in raw else b'\n'
lines = raw.split(nl)
if any(l.startswith(b'choice = w625') for l in lines): print('ya estaba'); sys.exit(0)
def after(prefix, new):
    idx = [i for i, l in enumerate(lines) if l.startswith(prefix)]
    assert len(idx) == 1, prefix
    lines[idx[0] + 1:idx[0] + 1] = [s.encode('latin-1') for s in new]
after(b'choice = z616', A[lang]); after(b'choice = x624', B[lang])
if lang == 'es' and not any(l.startswith(b'w625') for l in lines):
    after(b'w622 = 1', ["; (19/12) 625 borde rojizo de la sombra del sol en la piel: w on (antes fila vacia = prendida), x ancho (0 = 1), y 1 = contraluz como antes, z 1 = sin correccion de translucidez", "w625 = 1"])
open(p, 'wb').write(nl.join(lines)); print('agregado')
