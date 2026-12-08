# (02/12 sg9jj5) el short choca con los muslos REALES del jugador (TorsoBody + musculatura), no solo con las piernas emparejadas
# del mod de ropa. Agustin: "no atravesamiento". Captura 30/11 (banca): con las rodillas dobladas el short se metia en el muslo
# (manchas rojas sobre la piel). cuerpo.cpp registra los muslos en las tablas del cuerpo (y558); aca el short las usa.
# Se aplica al cloth_sim.hlsl VIVO de la PC (no copiar el del repo). Uso: python patch_cloth_sim_short_muslos.py cloth_sim.hlsl
import sys
p = sys.argv[1]
s = open(p, 'rb').read().decode('latin-1')
nl = '\r\n' if '\r\n' in s else '\n'
a = "    if (s_bodyTab == 0xffffffffu || g_legCount > 0) return;"
b = "    if (s_bodyTab == 0xffffffffu) return;   // (02/12 sg9jj5) el short tambien busca la piel (s_bodyWant decide, y558)"
c = "            s_bodyWant = PES_BODY && s_bodyPrm.x > 0.5 && g_legCount == 0;"
d = ("            { float4 P558s = IniParams.Load(int2(558, 0));   // (02/12 sg9jj5) y558: el short choca con los muslos reales (cuerpo.cpp los registra)" + nl +
     "              bool pesShortBody = all(P558s == 0.0) || (P558s.w > 0.5 && P558s.y > 0.5);" + nl +
     "              s_bodyWant = PES_BODY && s_bodyPrm.x > 0.5 && (g_legCount == 0 || pesShortBody); }")
if b in s:
    print('ya aplicado'); sys.exit(0)
assert s.count(a) == 1 and s.count(c) == 1, 'el archivo no es el esperado'
s = s.replace(a, b).replace(c, d)
open(p, 'wb').write(s.encode('latin-1'))
print('ok')
