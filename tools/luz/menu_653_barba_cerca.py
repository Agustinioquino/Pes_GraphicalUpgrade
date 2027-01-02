# -*- coding: utf-8 -*-
# (15/12 tc7k1c) agrega al menu, despues de la linea de z652 (pelusa), las lineas de las HEBRAS DE LA BARBA SOLO DE CERCA (fila 653).
# Uso: python menu_653_barba_cerca.py <ini> <es|en|pt>     (no hace nada si ya estan; el ini es latin-1)
import sys
L = {
 'es': ["choice = w653 | Barba con hebras: solo de cerca | Sí=0;Siempre=1 | De lejos quedan la barba 3D del juego y la pintada; las hebras se suman de cerca.",
        "slider = x653 | Barba con hebras: empieza a irse (mm por píxel) | 0 | 2 | Desde qué tamaño de píxel se van apagando (0 = 0.25). | %.2f",
        "slider = y653 | Barba con hebras: ya no se dibujan (mm por píxel) | 0 | 3 | Desde qué tamaño de píxel no se dibujan (0 = 0.5). | %.2f"],
 'en': ["choice = w653 | Strand beard: close-up only | Yes=0;Always=1 | Far away the game 3D beard and the painted one stay; strands are added up close.",
        "slider = x653 | Strand beard: starts fading (mm per pixel) | 0 | 2 | Pixel size where they start fading (0 = 0.25). | %.2f",
        "slider = y653 | Strand beard: gone (mm per pixel) | 0 | 3 | Pixel size where they are no longer drawn (0 = 0.5). | %.2f"],
 'pt': ["choice = w653 | Barba com fios: só de perto | Sim=0;Sempre=1 | De longe ficam a barba 3D do jogo e a pintada; os fios entram de perto.",
        "slider = x653 | Barba com fios: começa a sumir (mm por pixel) | 0 | 2 | A partir de que tamanho de pixel vão sumindo (0 = 0.25). | %.2f",
        "slider = y653 | Barba com fios: não desenha (mm por pixel) | 0 | 3 | A partir de que tamanho de pixel não são desenhados (0 = 0.5). | %.2f"],
}
def main():
    path, lang = sys.argv[1], sys.argv[2]
    raw = open(path, 'rb').read(); nl = b'\r\n' if b'\r\n' in raw else b'\n'
    lines = raw.split(nl)
    if any(b'= w653 |' in l for l in lines): print('ya estaba'); return
    at = [i for i, l in enumerate(lines) if l.startswith(b'slider = z652')]
    if len(at) != 1: print('ERROR: no encuentro la linea de z652 (una sola)'); sys.exit(1)
    for k, t in enumerate(L[lang]): lines.insert(at[0] + 1 + k, t.encode('latin-1'))
    open(path, 'wb').write(nl.join(lines)); print('agregadas despues de la linea', at[0] + 1)
if __name__ == '__main__': main()
