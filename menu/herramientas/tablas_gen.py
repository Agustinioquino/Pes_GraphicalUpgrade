# Genera menu/src/menudatos_tablas.inc.
# Entradas (no estan en el repo, salen del exe 1.07.02):
#   campos_exe.json   {propiedad: [bit, ancho, suma]} del lector de Player.bin del juego (FUN_1414cd260)
#   media_tabla.npy   600 enteros de la formula de la media (FUN_141e640a0)
# Copias: /mnt/project-files/body_mod/menu_nuevo_fuente/herr/
# Uso: python3 tablas_gen.py campos_exe.json media_tabla.npy > ../src/menudatos_tablas.inc
import json, sys
import numpy as np
T = {int(k): v for k, v in json.load(open(sys.argv[1])).items()}; TM = np.load(sys.argv[2])
def arr(n, t, v): v = list(v); return 'static const %s %s[%d] = { %s };\n' % (t, n, len(v), ', '.join(str(int(x)) for x in v))
o = '// tablas generadas (menu/herramientas/tablas_gen.py): no editar a mano\n'
o += '// propiedad -> { bit dentro del registro de Player.bin, ancho en bits, suma } (del lector del juego FUN_1414cd260)\n'
o += 'static const int16_t kMdProp[108][3] = { ' + ', '.join('{%d,%d,%d}' % tuple(T[k]) for k in range(108)) + ' };\n'
o += '// formula de la media del juego (FUN_141e640a0): columnas por puesto, lista de valores, pesos, base y curva\n'
o += arr('kMdPos', 'uint8_t', TM[:13]) + arr('kMdLi', 'uint8_t', TM[16:39]) + arr('kMdW', 'uint8_t', TM[40:40 + 23 * 13]) + arr('kMdB0', 'uint8_t', TM[0x154:0x154 + 13]) + arr('kMdCur', 'uint8_t', TM[0x198:0x198 + 100])
sys.stdout.write(o)
