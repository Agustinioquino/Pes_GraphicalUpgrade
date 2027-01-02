# -*- coding: utf-8 -*-
# (15/12 tc7k1c) agrega al menu, despues de la linea de z620 (Exposicion EV), las lineas de la EXPOSICION DE LA CARA EN PRIMER PLANO (fila 651).
# Uso: python menu_651_exposicion_cara.py <ini> <es|en|pt>     (no hace nada si ya estan; el ini es latin-1)
import sys
L = {
 'es': ["choice = x651 | Exposición de la cara | Prendida=0;Apagada=1 | Con sombras muy marcadas en un primer plano, la exposición mide la cara y abre como una cámara de TV. Apagada = queda la de la cancha.",
        "slider = y651 | Exposición de la cara: EV máximo | 0 | 1.5 | Cuánto puede abrir como mucho (0 = 0.4). | %.2f",
        "slider = z651 | Exposición de la cara: contraste | 0 | 10 | Desde qué diferencia entre la piel al sol y la piel en sombra actúa (0 = 3 veces). | %.1f",
        "slider = w651 | Exposición de la cara: codo de las luces | 0 | 2 | Cuánto se comprimen las luces altas para que el lado al sol no se queme (0 = 1). | %.2f"],
 'en': ["choice = x651 | Face exposure | On=0;Off=1 | With very hard shadows in a close-up, exposure meters the face and opens up like a TV camera. Off = the pitch exposure stays.",
        "slider = y651 | Face exposure: max EV | 0 | 1.5 | How far it can open at most (0 = 0.4). | %.2f",
        "slider = z651 | Face exposure: contrast | 0 | 10 | Lit skin / shadowed skin ratio where it starts (0 = 3x). | %.1f",
        "slider = w651 | Face exposure: highlight knee | 0 | 2 | How much highlights are compressed so the sunlit side does not clip (0 = 1). | %.2f"],
 'pt': ["choice = x651 | Exposição do rosto | Ligada=0;Desligada=1 | Com sombras muito marcadas num close, a exposição mede o rosto e abre como uma câmera de TV. Desligada = fica a do campo.",
        "slider = y651 | Exposição do rosto: EV máximo | 0 | 1.5 | Quanto pode abrir no máximo (0 = 0.4). | %.2f",
        "slider = z651 | Exposição do rosto: contraste | 0 | 10 | A partir de que diferença entre a pele ao sol e a pele na sombra atua (0 = 3 vezes). | %.1f",
        "slider = w651 | Exposição do rosto: joelho das luzes | 0 | 2 | Quanto as luzes altas são comprimidas para o lado ao sol não estourar (0 = 1). | %.2f"],
}
def main():
    path, lang = sys.argv[1], sys.argv[2]
    raw = open(path, 'rb').read(); nl = b'\r\n' if b'\r\n' in raw else b'\n'
    lines = raw.split(nl)
    if any(b'= x651 |' in l for l in lines): print('ya estaba'); return
    at = [i for i, l in enumerate(lines) if l.startswith(b'slider = z620')]
    if len(at) != 1: print('ERROR: no encuentro la linea de z620 (una sola)'); sys.exit(1)
    for k, t in enumerate(L[lang]): lines.insert(at[0] + 1 + k, t.encode('latin-1'))
    open(path, 'wb').write(nl.join(lines)); print('agregadas despues de la linea', at[0] + 1)
if __name__ == '__main__': main()
