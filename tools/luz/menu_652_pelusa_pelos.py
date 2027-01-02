# -*- coding: utf-8 -*-
# (15/12 tc7k1c) agrega al menu, despues de la linea de x554 (Pelusa a contraluz), las lineas de la PELUSA CON PELOS DE VERDAD (fila 652).
# Uso: python menu_652_pelusa_pelos.py <ini> <es|en|pt>     (no hace nada si ya estan; el ini es latin-1)
import sys
L = {
 'es': ["choice = w652 | Pelusa: pelos de verdad | Prendido=0;Apagado=1 | Pelitos sueltos con medidas reales en vez de un brillo parejo. Apagado = brillo parejo como antes.",
        "slider = x652 | Pelusa: pelos por mm² | 0 | 10 | Cantidad de pelos (0 = 4, mejilla real 3-5). | %.1f",
        "slider = y652 | Pelusa: largo (mm) | 0 | 4 | Largo de cada pelo (0 = 1.5). | %.2f",
        "slider = z652 | Pelusa: grueso (micras) | 0 | 80 | Grosor de cada pelo (0 = 30, vello real 20-40). | %.0f"],
 'en': ["choice = w652 | Peach fuzz: real hairs | On=0;Off=1 | Loose hairs with real sizes instead of an even sheen. Off = even sheen as before.",
        "slider = x652 | Peach fuzz: hairs per mm² | 0 | 10 | Amount of hairs (0 = 4, real cheek 3-5). | %.1f",
        "slider = y652 | Peach fuzz: length (mm) | 0 | 4 | Length of each hair (0 = 1.5). | %.2f",
        "slider = z652 | Peach fuzz: thickness (microns) | 0 | 80 | Thickness of each hair (0 = 30, real vellus 20-40). | %.0f"],
 'pt': ["choice = w652 | Penugem: pelos de verdade | Ligado=0;Desligado=1 | Pelinhos soltos com medidas reais em vez de um brilho uniforme. Desligado = brilho uniforme como antes.",
        "slider = x652 | Penugem: pelos por mm² | 0 | 10 | Quantidade de pelos (0 = 4, bochecha real 3-5). | %.1f",
        "slider = y652 | Penugem: comprimento (mm) | 0 | 4 | Comprimento de cada pelo (0 = 1.5). | %.2f",
        "slider = z652 | Penugem: espessura (mícrons) | 0 | 80 | Espessura de cada pelo (0 = 30, velo real 20-40). | %.0f"],
}
def main():
    path, lang = sys.argv[1], sys.argv[2]
    raw = open(path, 'rb').read(); nl = b'\r\n' if b'\r\n' in raw else b'\n'
    lines = raw.split(nl)
    if any(b'= w652 |' in l for l in lines): print('ya estaba'); return
    at = [i for i, l in enumerate(lines) if l.startswith(b'slider = x554')]
    if len(at) != 1: print('ERROR: no encuentro la linea de x554 (una sola)'); sys.exit(1)
    for k, t in enumerate(L[lang]): lines.insert(at[0] + 1 + k, t.encode('latin-1'))
    open(path, 'wb').write(nl.join(lines)); print('agregadas despues de la linea', at[0] + 1)
if __name__ == '__main__': main()
