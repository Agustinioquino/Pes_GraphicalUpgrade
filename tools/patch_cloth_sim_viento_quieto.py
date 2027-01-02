# Viento en la ropa 28/11 (oct0yg, Agustin: "mejora como se aplica el viento cuando el jugador esta quieto tambien"): parchea EN EL LUGAR
# el cloth_sim.hlsl VIVO (requiere patch_cloth_sim_viento_aparente.py). Que cambia: con el viento unico, a la tela suelta le llega
# ademas el ALETEO por la estela del cuerpo (desprendimiento de remolinos de von Karman detras del torso): un empuje de costado,
# perpendicular al viento, a la frecuencia real f = 0.2 x U / 0.35 m (5 m/s -> ~3 Hz), que viaja con el aire por la prenda y crece con
# U^2 (5 m/s ~ medio cm, 10 m/s ~ 1 cm en lo suelto). Lo cosido (pin alto) no se mueve. Antes, quieto, la tela solo se corria
# hacia donde sopla y se quedaba ahi. Tope de aceleracion 15 m/s2.
# Uso: python patch_cloth_sim_viento_quieto.py "<juego>\\cloth-mod\\shaders\\cloth_sim.hlsl"  (juego cerrado; copia .antes_quieto_20261128)
#      agregar --probar al final para solo comprobar que los bloques estan (no escribe nada)
import sys, zlib, shutil
HUNKS = [
["    float3 pesSlow = 0;\n    if (any(windBase != 0)) {",
 "    float3 pesSlow = 0, pesFlut = 0;   // PES21 FX (28/11 oct0yg): aleteo por la estela del cuerpo\n    if (any(windBase != 0)) {"],
["        if (s_pesWindOn) { kW = g_windResponse; pesWs = ws; pesSlow = slow; } else k += g_windResponse;\n",
 "        if (s_pesWindOn) { kW = g_windResponse; pesWs = ws; pesSlow = slow; } else k += g_windResponse;\n"
 "        // PES21 FX (28/11 oct0yg, Agustin: \"mejora como se aplica el viento cuando el jugador esta quieto\") ALETEO POR LA ESTELA: detras\n"
 "        // del torso el aire suelta remolinos alternados (Strouhal 0.2, ancho 0.35 m): empuje de costado a f = 0.2 U / 0.35 que viaja con el\n"
 "        // viento por la prenda, mas fuerte en lo suelto y con U^2; con el viento de la DLL (y495 turbulencia ya va en las rachas)\n"
 "        const float fr = clamp(0.57 * ws, 0.3, 8.0);\n"
 "        const float phF = 6.2831853 * fr * tt - dot(r, wd) * 6.2831853 * fr / max(ws, 0.5) + dot(r, up) * 3.0;\n"
 "        const float envF = 0.65 + 0.35 * sin(phF * 0.31 + dot(r, side) * 4.0);\n"
 "        pesFlut = s_pesWindOn ? side * (sin(phF) * min(0.1 * ws * ws, 15.0) * envF * saturate(1.0 - pin * 2.0)) : float3(0, 0, 0);\n"],
["        if (dn * wn > 0.0) v += n * dn * min(kW * (1.0 + 0.6 * hem) * h, 1.0);\n",
 "        if (dn * wn > 0.0) v += n * dn * min(kW * (1.0 + 0.6 * hem) * h, 1.0);\n"
 "        v += pesFlut * h;   // PES21 FX (28/11 oct0yg) aleteo por la estela del cuerpo\n"],
]
if __name__ == '__main__':
    p = sys.argv[1]
    b = open(p, 'rb').read(); s = b.decode('latin-1'); crlf = '\r\n' in s; t = s.replace('\r\n', '\n')
    if 'pesFlut' in t: sys.exit('YA TIENE EL ALETEO (pesFlut): no se toca')
    if 'VIENTO APARENTE' not in t: sys.exit('NO tiene el viento aparente (falta patch_cloth_sim_viento_aparente.py): no se toca')
    for k, (a, c) in enumerate(HUNKS):
        m = t.count(a)
        if m != 1: sys.exit('bloque %d encontrado %d veces (debe ser 1): NO se toco nada' % (k + 1, m))
    if '--probar' in sys.argv: sys.exit('PRUEBA OK: los %d bloques estan; no se escribio nada (CRC actual %08X)' % (len(HUNKS), zlib.crc32(b) & 0xffffffff))
    for a, c in HUNKS: t = t.replace(a, c)
    if crlf: t = t.replace('\n', '\r\n')
    bak = p + '.antes_quieto_20261128'; shutil.copy2(p, bak)
    nb = t.encode('latin-1'); open(p, 'wb').write(nb)
    print('antes %08X (%d B) -> despues %08X (%d B); copia %s' % (zlib.crc32(b) & 0xffffffff, len(b), zlib.crc32(nb) & 0xffffffff, len(nb), bak))
