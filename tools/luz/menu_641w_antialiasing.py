# -*- coding: utf-8 -*-
# (15/12 tc7k1c) agrega al menu "Vista de diagnostico" la linea de las vistas reales del antialiasing (w641), despues de la de z641.
# Uso: python menu_641w_antialiasing.py <ini> <es|en|pt>     (no hace nada si la linea ya esta; el ini es latin-1)
import sys
L = {
 'es': "choice = w641 | Antialiasing | Ninguna=0;Bordes que suaviza=1;Movimiento de cada píxel=2;Mezcla con el cuadro anterior=3 | Vistas reales del antialiasing temporal: lo que esa pasada usó en este cuadro, con el porcentaje de la pantalla de cada color. No se guarda prendida.",
 'en': "choice = w641 | Antialiasing | None=0;Edges it smooths=1;Motion of each pixel=2;Blend with the previous frame=3 | Real views of the temporal antialiasing: what that pass used in this frame, with the screen share of each colour. Never saved switched on.",
 'pt': "choice = w641 | Antialiasing | Nenhuma=0;Bordas que suaviza=1;Movimento de cada pixel=2;Mistura com o quadro anterior=3 | Vistas reais do antialiasing temporal: o que essa passada usou neste quadro, com a porcentagem da tela de cada cor. Não fica salva ligada.",
}
def main():
    path, lang = sys.argv[1], sys.argv[2]
    raw = open(path, 'rb').read(); nl = b'\r\n' if b'\r\n' in raw else b'\n'
    lines = raw.split(nl)
    if any(l.startswith(b'choice = w641') for l in lines): print('ya estaba'); return
    at = [i for i, l in enumerate(lines) if l.startswith(b'choice = z641')]
    if len(at) != 1: print('ERROR: no encuentro la linea de z641 (una sola)'); sys.exit(1)
    lines.insert(at[0] + 1, L[lang].encode('latin-1'))
    open(path, 'wb').write(nl.join(lines)); print('agregada despues de la linea', at[0] + 1)
if __name__ == '__main__': main()
