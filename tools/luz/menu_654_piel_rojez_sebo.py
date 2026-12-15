# -*- coding: utf-8 -*-
# (15/12 tc7k1c) agrega al menu, despues de la linea de y645 (oclusion de la cara), las lineas de ROJEZ EN REPOSO y SEBO EN MANCHAS (fila 654).
# Uso: python menu_654_piel_rojez_sebo.py <ini> <es|en|pt>     (no hace nada si ya estan; el ini es latin-1)
import sys
L = {
 'es': ["choice = w654 | Piel: rojez y brillo húmedo nuevos | Prendido=0;Apagado=1 | Rojez de la sangre en reposo por zonas (nariz, pómulos, párpados, orejas) y sebo en manchas cortado por los poros. Apagado = como antes.",
        "slider = x654 | Piel: rojez en reposo | -1 | 1 | Cuánta sangre se ve en la piel sin esfuerzo (0 = 0.35). Negativo = nada. | %.2f",
        "slider = y654 | Piel: brillo húmedo en manchas | -1 | 1 | Cuánto se junta el brillo en manchitas (0 = 1). Negativo = parejo como antes. | %.2f",
        "slider = z654 | Piel: corte del brillo en el poro | 0 | 1 | Cuánto se apaga el brillo dentro de cada poro (0 = 1 = casi todo). | %.2f"],
 'en': ["choice = w654 | Skin: new redness and wet sheen | On=0;Off=1 | Resting blood redness by zone (nose, cheekbones, eyelids, ears) and sebum in patches broken by the pores. Off = as before.",
        "slider = x654 | Skin: resting redness | -1 | 1 | How much blood shows in the skin at rest (0 = 0.35). Negative = none. | %.2f",
        "slider = y654 | Skin: wet sheen in patches | -1 | 1 | How much the sheen gathers in small patches (0 = 1). Negative = even as before. | %.2f",
        "slider = z654 | Skin: sheen cut in pores | 0 | 1 | How much the sheen goes out inside each pore (0 = 1 = almost all). | %.2f"],
 'pt': ["choice = w654 | Pele: vermelhidão e brilho úmido novos | Ligado=0;Desligado=1 | Vermelhidão do sangue em repouso por zona (nariz, maçãs, pálpebras, orelhas) e sebo em manchas cortado pelos poros. Desligado = como antes.",
        "slider = x654 | Pele: vermelhidão em repouso | -1 | 1 | Quanto sangue aparece na pele sem esforço (0 = 0.35). Negativo = nada. | %.2f",
        "slider = y654 | Pele: brilho úmido em manchas | -1 | 1 | Quanto o brilho se junta em manchinhas (0 = 1). Negativo = uniforme como antes. | %.2f",
        "slider = z654 | Pele: corte do brilho no poro | 0 | 1 | Quanto o brilho se apaga dentro de cada poro (0 = 1 = quase tudo). | %.2f"],
}
def main():
    path, lang = sys.argv[1], sys.argv[2]
    raw = open(path, 'rb').read(); nl = b'\r\n' if b'\r\n' in raw else b'\n'
    lines = raw.split(nl)
    if any(b'= w654 |' in l for l in lines): print('ya estaba'); return
    at = [i for i, l in enumerate(lines) if l.startswith(b'slider = y645')]
    if len(at) != 1: print('ERROR: no encuentro la linea de y645 (una sola)'); sys.exit(1)
    for k, t in enumerate(L[lang]): lines.insert(at[0] + 1 + k, t.encode('latin-1'))
    open(path, 'wb').write(nl.join(lines)); print('agregadas despues de la linea', at[0] + 1)
if __name__ == '__main__': main()
