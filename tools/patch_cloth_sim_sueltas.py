# Ropa 23/12 (vcc50i, Agustin: "sacar guantes de la fisica"): parchea EN EL LUGAR el cloth_sim.hlsl VIVO del cloth-mod.
# Que cambia: el mod de ropa toma como "remera" todo lo que se dibuja con los VS de su lista y tiene 1000 vertices o mas. Entran
# cosas que no son una remera: los guantes (1241 / 1467 / 1134 vertices, uno por mano), la camiseta interior de manga larga (1550),
# las munequeras (1767) y una pieza de 21799 vertices en la cintura. Se simulaban como tela suelta sin torso (0 puntos fijos): se
# mueven solas y gastan placa. Ahora, con z879 = 1, la prenda que no tiene forma de remera (en la pose de armado: menos de 25 cm de
# ancho, o menos de 35 cm de alto, o sin nada cerca del eje del cuerpo) no se sigue ("no rastreada"): sale tal cual la dibuja el
# juego (posiciones y normales originales) y no corre ni un paso de fisica. Shorts, cuellos y pecheras quedan como estaban; la
# campera tambien (es ancha y alta); la pieza de 21799 vertices entraba como "campera" por su tamano y ahora queda afuera.
# z879 = 0 (o una DLL sin la fila 879): todo como antes.
# Uso: python patch_cloth_sim_sueltas.py "<juego>\\cloth-mod\\shaders\\cloth_sim.hlsl"   (juego cerrado; copia .antes_sueltas_20261223)
#      agregar --probar al final para solo comprobar que los bloques estan (no escribe nada)
import sys, zlib, shutil
HUNKS = [
["[numthreads(THREADS, 1, 1)]\nvoid main(uint gi : SV_GroupIndex, uint3 gid : SV_GroupID)\n{\n",
 "// PES21 FX (23/12 vcc50i, Agustin: \"sacar guantes de la fisica\") PRENDA QUE NO ES UNA REMERA: guantes, camiseta interior de manga\n"
 "// larga, munequeras. Se miran 64 vertices repartidos de la pose de armado: una remera mide mas de 25 cm de ancho y mas de 35 cm de\n"
 "// alto y tiene tela cerca del eje del cuerpo (medido en cloth.log: remeras 40-79 cm x 52-67 cm; guantes 22 cm de ancho y de un solo\n"
 "// lado; munequeras 7 cm de alto; interior 32 cm de alto y nada a menos de 23 cm del eje). z879 = 1 prende. El short, el cuello,\n"
 "// y la pechera no pasan por aca.\n"
 "bool pesNotShirt()\n"
 "{\n"
 "    if (g_legCount > 0 || PES_IS_COLLAR || PES_IS_BIB || PES_IS_BIBW) return false;   // la campera pasa por la forma: es ancha y alta\n"
 "    if (IniParams.Load(int2(879, 0)).z < 0.5) return false;\n"
 "    uint n = g_vertexCount;\n"
 "    if (n < 8) return false;\n"
 "    float3 lo = 1e9, hi = -1e9; float ax = 1e9;\n"
 "    [loop] for (uint k = 0; k < 64; ++k) {\n"
 "        float3 v = asfloat(g_bindPos.Load3(min(k * n / 64, n - 1) * 12));\n"
 "        lo = min(lo, v); hi = max(hi, v); ax = min(ax, abs(v.x));\n"
 "    }\n"
 "    return !(hi.x - lo.x > 0.25 && hi.y - lo.y > 0.35 && ax < 0.10);\n"
 "}\n"
 "[numthreads(THREADS, 1, 1)]\nvoid main(uint gi : SV_GroupIndex, uint3 gid : SV_GroupID)\n{\n"],
["        bool tracked = preStep ? complete : (stale ? complete : near);\n",
 "        bool tracked = preStep ? complete : (stale ? complete : near);\n"
 "        if (pesNotShirt()) tracked = false;   // PES21 FX (23/12 vcc50i): guantes, interior, munequeras: sin fisica, dibujo original\n"],
]
if __name__ == '__main__':
    p = sys.argv[1]
    b = open(p, 'rb').read(); s = b.decode('latin-1'); crlf = '\r\n' in s; t = s.replace('\r\n', '\n')
    if 'pesNotShirt' in t: sys.exit('YA TIENE EL CAMBIO (pesNotShirt): no se toca')
    for k, (a, c) in enumerate(HUNKS):
        m = t.count(a)
        if m != 1: sys.exit('bloque %d encontrado %d veces (debe ser 1): NO se toco nada' % (k + 1, m))
    if '--probar' in sys.argv: sys.exit('PRUEBA OK: los %d bloques estan; no se escribio nada (CRC actual %08X)' % (len(HUNKS), zlib.crc32(b) & 0xffffffff))
    for a, c in HUNKS: t = t.replace(a, c)
    if crlf: t = t.replace('\n', '\r\n')
    bak = p + '.antes_sueltas_20261223'; shutil.copy2(p, bak)
    nb = t.encode('latin-1'); open(p, 'wb').write(nb)
    print('antes %08X (%d B) -> despues %08X (%d B); copia %s' % (zlib.crc32(b) & 0xffffffff, len(b), zlib.crc32(nb) & 0xffffffff, len(nb), bak))
