# Ropa 30/12 (vcc50i, Agustin: "las piernas tienen muchos errores"; la pierna atravesaba el short): parchea EN EL LUGAR el
# cloth_sim.hlsl VIVO del cloth-mod. SOLO EL SHORT y SOLO la copia que se dibuja (correccion de x256 = 2). La fisica no cambia.
# Causas, medidas con el short de Konami y el muslo nuevo en clips del juego (tools/fox/short_pierna):
#   1. la piel que usa la correccion es la del cuadro anterior y se adelantaba con la velocidad de ESE cuadro menos la de la prenda en
#      ESTE cuadro (dos intervalos distintos): en un pique el muslo iba a parar a otro lado. A 30 cuadros por segundo, con la tela metida
#      20 / 30 / 45 mm, quedaba dentro el 13 / 28 / 48 % de los puntos. Llevar la piel solo con los huesos del short deja 0 / 2 / 24 %.
#   2. la tela se podia sacar 2.5 cm como maximo: en el short pasa a 8 cm.
#   3. solo se buscaba piel a 2.5 cm de la tela o de su reposo: si la tela se metio mas y el short es suelto no habia nada. Ahora
#      tambien se busca en el camino del reposo a la tela.
# z884 = 1: todo como antes (para comparar en vivo). Remeras, mangas, pecheras y camperas quedan iguales.
# Uso: python patch_cloth_sim_muslo_velocidad.py "<juego>\\cloth-mod\\shaders\\cloth_sim.hlsl"  (juego cerrado; copia .antes_muslo_20261230)
#      --probar al final: solo comprueba que los bloques estan. --salida ARCHIVO: escribe ahi y no toca el original.
import sys, zlib, shutil
HUNKS = [
["void pesBodyQuery(uint p, uint k, float3 x, float3 xr)\n{\n",
 "// (30/12 vcc50i) short: ver tools/patch_cloth_sim_muslo_velocidad.py. z884 = 1 = como antes\n"
 "#define PES_SHORT_LIFT_MAX 0.08   // (m) cuanto se saca el short de adentro del muslo como maximo (al dibujar)\n"
 "#define PES_SHORT_LATERAL  0.05   // (m) alcance del plano de la piel encontrada en el camino del reposo a la tela\n"
 "#define PES_SHORT_PATH     4      // puntos del camino del reposo a la tela\n"
 "bool pesShortFix() { return g_legCount > 0 && s_bodyPrm.x > 1.5 && IniParams.Load(int2(884, 0)).z < 0.5; }\n"
 "void pesBodyQuery(uint p, uint k, float3 x, float3 xr)\n{\n"],
["    [loop] for (uint qp = 0; qp < 2 && vA == 0; ++qp) {\n"
 "    if (qp == 1 && !(all(isfinite(xr)) && dot(xr, xr) > 1e-8)) break;   // reposo no calculado: nada\n"
 "    float3 b = mul(Ai, (qp == 0 ? x : xr) - float3(A[0].w, A[1].w, A[2].w));\n",
 "    bool sFix = pesShortFix(), sFar = false;\n"
 "    uint qN = (sFix && distance(x, xr) > 0.02) ? 2 + PES_SHORT_PATH : 2;\n"
 "    [loop] for (uint qp = 0; qp < qN && vA == 0; ++qp) {\n"
 "    if (qp == 1 && !(all(isfinite(xr)) && dot(xr, xr) > 1e-8)) break;   // reposo no calculado: nada\n"
 "    float3 xq = qp == 0 ? x : xr;\n"
 "    if (qp >= 2) { xq = lerp(xr, x, float(qp - 1) / float(PES_SHORT_PATH + 1)); sFar = true; }   // (30/12) del reposo hacia la tela: la primera piel\n"
 "    float3 b = mul(Ai, xq - float3(A[0].w, A[1].w, A[2].w));\n"],
["        if (rl > 0.05) rv *= 0.05 / rl;\n        rv = mul(Rw, rv);\n",
 "        if (rl > 0.05) rv *= 0.05 / rl;\n        if (sFix) rv = 0;   // (30/12) short: la piel va con los huesos del short, sin adelantar la velocidad del cuadro anterior\n        rv = mul(Rw, rv);\n"],
["        s_bv[k][j] = uint2(hv.x | (hv.y << 16), hv.z | 0x10000u);\n",
 "        s_bv[k][j] = uint2(hv.x | (hv.y << 16), hv.z | 0x10000u | (sFar ? 0x20000u : 0u));\n"],
["        if (dot(lat, lat) < PES_BODY_LATERAL * PES_BODY_LATERAL && d < m) y += n * min(m - d, PES_BODY_LIFT_MAX);\n",
 "        float latM = (s_bv[k][j].y & 0x20000u) ? PES_SHORT_LATERAL : PES_BODY_LATERAL;   // (30/12) solo el short\n"
 "        if (dot(lat, lat) < latM * latM && d < m) y += n * min(m - d, pesShortFix() ? PES_SHORT_LIFT_MAX : PES_BODY_LIFT_MAX);\n"],
]
if __name__ == '__main__':
    p = sys.argv[1]
    b = open(p, 'rb').read(); s = b.decode('latin-1'); crlf = '\r\n' in s; t = s.replace('\r\n', '\n')
    if 'pesShortFix' in t: sys.exit('YA TIENE EL CAMBIO (pesShortFix): no se toca')
    for k, (a, c) in enumerate(HUNKS):
        m = t.count(a)
        if m != 1: sys.exit('bloque %d encontrado %d veces (debe ser 1): NO se toco nada' % (k + 1, m))
    if '--probar' in sys.argv: sys.exit('PRUEBA OK: los %d bloques estan; no se escribio nada (CRC actual %08X)' % (len(HUNKS), zlib.crc32(b) & 0xffffffff))
    for a, c in HUNKS: t = t.replace(a, c)
    if crlf: t = t.replace('\n', '\r\n')
    nb = t.encode('latin-1'); dst = p
    if '--salida' in sys.argv: dst = sys.argv[sys.argv.index('--salida') + 1]
    else: shutil.copy2(p, p + '.antes_muslo_20261230')
    open(dst, 'wb').write(nb)
    print('antes %08X (%d B) -> despues %08X (%d B) en %s' % (zlib.crc32(b) & 0xffffffff, len(b), zlib.crc32(nb) & 0xffffffff, len(nb), dst))
