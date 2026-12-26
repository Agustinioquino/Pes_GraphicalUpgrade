# Ropa 23/12 (vcc50i, Agustin: "sacar guantes de la fisica"; 21:03 UTC: "manten la muñequera y la camisa interior"): parchea EN EL
# LUGAR el cloth_sim.hlsl VIVO del cloth-mod.
# Que cambia: el mod de ropa toma como "remera" todo lo que se dibuja con los VS de su lista y tiene 1000 vertices o mas. Entran los
# GUANTES del arquero (1241 / 1467 / 1134 vertices, uno por mano): se simulaban como tela suelta sin torso (0 puntos fijos). Ahora,
# con z879 = 1, la prenda con forma de guante (en la pose de armado: toda de un solo lado del cuerpo, a mas de 40 cm del eje, y de
# mas de 12 cm de alto y de ancho) no se sigue ("no rastreada"): sale tal cual la dibuja el juego (posiciones y normales originales)
# y no corre ni un paso de fisica. La munequera y la camiseta interior NO se tocan (van de los dos lados del cuerpo y la munequera
# mide 7 cm de alto): siguen con fisica como hoy. Remeras, shorts, cuellos, pecheras y camperas quedan como estaban.
# z879 = 0 (o una DLL sin la fila 879): todo como antes.
# Uso: python patch_cloth_sim_guantes.py "<juego>\\cloth-mod\\shaders\\cloth_sim.hlsl"   (juego cerrado; copia .antes_guantes_20261223)
#      agregar --probar al final para solo comprobar que los bloques estan (no escribe nada)
import sys, zlib, shutil
HUNKS = [
["[numthreads(THREADS, 1, 1)]\nvoid main(uint gi : SV_GroupIndex, uint3 gid : SV_GroupID)\n{\n",
 "// PES21 FX (23/12 vcc50i, Agustin: \"sacar guantes de la fisica\", \"manten la munequera y la camisa interior\") GUANTE: se miran 64\n"
 "// vertices repartidos de la pose de armado. Un guante queda todo de un solo lado del cuerpo, a mas de 40 cm del eje, y mide mas de\n"
 "// 12 cm de alto y de ancho (medido en cloth.log: guantes x 0.51..0.75, y 0.91..1.15; la munequera y la camiseta interior van de\n"
 "// los dos lados y la munequera mide 7 cm de alto: esas siguen con fisica). z879 = 1 prende.\n"
 "bool pesIsGlove()\n"
 "{\n"
 "    if (g_legCount > 0 || PES_IS_COLLAR || PES_IS_BIB || PES_IS_BIBW || PES_IS_JACKET) return false;\n"
 "    if (IniParams.Load(int2(879, 0)).z < 0.5) return false;\n"
 "    uint n = g_vertexCount;\n"
 "    if (n < 8) return false;\n"
 "    float3 lo = 1e9, hi = -1e9; float ax = 1e9;\n"
 "    [loop] for (uint k = 0; k < 64; ++k) {\n"
 "        float3 v = asfloat(g_bindPos.Load3(min(k * n / 64, n - 1) * 12));\n"
 "        lo = min(lo, v); hi = max(hi, v); ax = min(ax, abs(v.x));\n"
 "    }\n"
 "    return lo.x * hi.x > 0.0 && ax > 0.40 && hi.y - lo.y > 0.12 && hi.x - lo.x > 0.12;\n"
 "}\n"
 "[numthreads(THREADS, 1, 1)]\nvoid main(uint gi : SV_GroupIndex, uint3 gid : SV_GroupID)\n{\n"],
["        bool tracked = preStep ? complete : (stale ? complete : near);\n",
 "        bool tracked = preStep ? complete : (stale ? complete : near);\n"
 "        if (pesIsGlove()) tracked = false;   // PES21 FX (23/12 vcc50i): guantes sin fisica, dibujo original\n"],
]
if __name__ == '__main__':
    p = sys.argv[1]
    b = open(p, 'rb').read(); s = b.decode('latin-1'); crlf = '\r\n' in s; t = s.replace('\r\n', '\n')
    if 'pesIsGlove' in t: sys.exit('YA TIENE EL CAMBIO (pesIsGlove): no se toca')
    if 'pesNotShirt' in t: sys.exit('TIENE la version anterior del cambio (pesNotShirt): reponer la copia .antes_sueltas_20261223 y volver a correr')
    for k, (a, c) in enumerate(HUNKS):
        m = t.count(a)
        if m != 1: sys.exit('bloque %d encontrado %d veces (debe ser 1): NO se toco nada' % (k + 1, m))
    if '--probar' in sys.argv: sys.exit('PRUEBA OK: los %d bloques estan; no se escribio nada (CRC actual %08X)' % (len(HUNKS), zlib.crc32(b) & 0xffffffff))
    for a, c in HUNKS: t = t.replace(a, c)
    if crlf: t = t.replace('\n', '\r\n')
    bak = p + '.antes_guantes_20261223'; shutil.copy2(p, bak)
    nb = t.encode('latin-1'); open(p, 'wb').write(nb)
    print('antes %08X (%d B) -> despues %08X (%d B); copia %s' % (zlib.crc32(b) & 0xffffffff, len(b), zlib.crc32(nb) & 0xffffffff, len(nb), bak))
