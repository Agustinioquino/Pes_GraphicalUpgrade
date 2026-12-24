#!/usr/bin/env python3
# (19/12 tc7k1c, Agustin: "mas opciones en la tarjeta piel, faltan cosas agregadas") controles del SSS en la textura de la cara (fila 626)
# y del cuerpo (fila 722) en la tarjeta "Dispersion de luz en la piel (SSS)", despues de la linea de x637.
# Uso: menu_626_722.py <archivo ini> <es|en|pt>   (latin-1, respeta CRLF; no hace nada si ya estan)
import sys
L = {
 'es': ["choice = x626 | SSS en la textura de la cara | Prendido=0;Apagado=1 | Prendido = la luz del sol se guarda sobre la piel de la cara (su textura) y se esparce ahí en milímetros reales: el borde de las sombras de la nariz, el pelo y el estadio se ablanda y toma color igual de cerca que de lejos, sin temblar al mover la cámara. Solo las 4 caras más cercanas (hasta 8 m). Apagado = solo el SSS de pantalla.",
        "slider = y626 | Fuerza en la cara | 0 | 2 | Cuánto pesa el SSS en la textura de la cara. 1 = real; 0 cuenta como 1. | %.2f",
        "choice = x722 | SSS en la textura del cuerpo | Prendido=0;Apagado=1 | Lo mismo en brazos, manos, muslos y torso de los 4 cuerpos más cercanos (hasta 20 m). Apagado = el cuerpo solo con el SSS de pantalla.",
        "slider = y722 | Fuerza en el cuerpo | 0 | 2 | Cuánto pesa el SSS en la textura del cuerpo. 1 = real; 0 cuenta como 1. | %.2f"],
 'en': ["choice = x626 | SSS in the face texture | On=0;Off=1 | On = sunlight is stored on the face skin (its texture) and spread there in real millimetres: the edge of the nose, hair and stadium shadows softens and takes colour the same up close and far away, with no shimmer when the camera moves. Only the 4 nearest faces (up to 8 m). Off = screen SSS only.",
        "slider = y626 | Strength on the face | 0 | 2 | Weight of the texture SSS on the face. 1 = real; 0 counts as 1. | %.2f",
        "choice = x722 | SSS in the body texture | On=0;Off=1 | The same on arms, hands, thighs and torso of the 4 nearest bodies (up to 20 m). Off = body with screen SSS only.",
        "slider = y722 | Strength on the body | 0 | 2 | Weight of the texture SSS on the body. 1 = real; 0 counts as 1. | %.2f"],
 'pt': ["choice = x626 | SSS na textura do rosto | Ligado=0;Desligado=1 | Ligado = a luz do sol é guardada sobre a pele do rosto (sua textura) e se espalha ali em milímetros reais: a borda das sombras do nariz, do cabelo e do estádio fica suave e ganha cor igual de perto e de longe, sem tremer ao mover a câmera. Só os 4 rostos mais próximos (até 8 m). Desligado = só o SSS de tela.",
        "slider = y626 | Força no rosto | 0 | 2 | Quanto pesa o SSS na textura do rosto. 1 = real; 0 conta como 1. | %.2f",
        "choice = x722 | SSS na textura do corpo | Ligado=0;Desligado=1 | O mesmo em braços, mãos, coxas e tronco dos 4 corpos mais próximos (até 20 m). Desligado = corpo só com o SSS de tela.",
        "slider = y722 | Força no corpo | 0 | 2 | Quanto pesa o SSS na textura do corpo. 1 = real; 0 conta como 1. | %.2f"],
}
p, lang = sys.argv[1], sys.argv[2]
raw = open(p, 'rb').read(); nl = b'\r\n' if b'\r\n' in raw else b'\n'
lines = raw.split(nl)
if any(l.startswith(b'choice = x626') for l in lines): print('ya estaba'); sys.exit(0)
idx = [i for i, l in enumerate(lines) if l.startswith(b'choice = x637')]
assert len(idx) == 1, 'no encuentro la linea de x637'
lines[idx[0] + 1:idx[0] + 1] = [s.encode('latin-1') for s in L[lang]]
open(p, 'wb').write(nl.join(lines)); print('agregadas 4 lineas')
