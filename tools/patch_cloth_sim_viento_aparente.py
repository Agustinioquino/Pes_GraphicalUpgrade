# Viento en la ropa 28/11 (oct0yg, Agustin: "haz que el pelo y la ropa se vean afectadas por el viento de verdad"): parchea EN EL LUGAR el
# cloth_sim.hlsl VIVO, sin tocar sus lineas PES21FX_LIVE_*. Que cambia: con el viento unico la tela recibe el VIENTO APARENTE = viento de la
# cancha MENOS la velocidad con que el jugador se traslada en el mundo (la tela se simula en el espacio del modelo y antes correr no le
# hacia viento: solo la frenaba). Al correr la camiseta se pega por delante y flamea atras; corriendo contra el viento, mas; con el viento a
# favor y a la misma velocidad, casi nada. PES_RUN_WIND = cuanto cuenta correr (0.7); tope 10 m/s (cortes de camara / teletransportes = 0).
# Uso: python patch_cloth_sim_viento_aparente.py "<juego>\\cloth-mod\\shaders\\cloth_sim.hlsl"  (juego cerrado; copia .antes_aparente_20261128)
#      agregar --probar al final para solo comprobar que el bloque esta (no escribe nada)
import sys, zlib, shutil
A = "            s_pesWindOn = pesWOn; s_windHem = pesEffOk ? pesEff.z : 1.0;\n"
B = ("            // PES21 FX (28/11 oct0yg) VIENTO APARENTE: la tela se simula en el espacio del modelo, asi que trasladarse por la cancha no le\n"
     "            // hacia viento. Con el viento unico se le resta al viento la velocidad del jugador en el mundo (traslacion entre el cuadro\n"
     "            // anterior y este, x PES_RUN_WIND): al correr se pega adelante y flamea atras. Tope 10 m/s; mas que 12 = corte de camara = nada\n"
     "            if (pesWOn && !(s_flags & 32)) {\n"
     "                const float dtA = max(h * float(s_substeps), 1e-4);\n"
     "                float3 vTr = float3(s_W[0].w - s_Wp[0].w, s_W[1].w - s_Wp[1].w, s_W[2].w - s_Wp[2].w) / dtA;\n"
     "                const float vl = length(vTr);\n"
     "                if (vl > 12.0) vTr = 0; else if (vl > 10.0) vTr *= 10.0 / vl;\n"
     "                windBase -= mul(transpose(W), vTr) * 0.7;   // PES_RUN_WIND\n"
     "            }\n") + A
if __name__ == '__main__':
    p = sys.argv[1]
    b = open(p, 'rb').read(); s = b.decode('latin-1'); crlf = '\r\n' in s; t = s.replace('\r\n', '\n')
    if 'VIENTO APARENTE' in t: sys.exit('YA TIENE EL VIENTO APARENTE: no se toca')
    if 'pesHemOf' not in t: sys.exit('NO tiene el ruedo (falta patch_cloth_sim_ruedo.py): no se toca')
    m = t.count(A)
    if m != 1: sys.exit('bloque encontrado %d veces (debe ser 1): NO se toco nada' % m)
    if '--probar' in sys.argv: sys.exit('PRUEBA OK: el bloque esta una vez; no se escribio nada (CRC actual %08X)' % (zlib.crc32(b) & 0xffffffff))
    t = t.replace(A, B)
    if crlf: t = t.replace('\n', '\r\n')
    bak = p + '.antes_aparente_20261128'; shutil.copy2(p, bak)
    nb = t.encode('latin-1'); open(p, 'wb').write(nb)
    print('antes %08X (%d B) -> despues %08X (%d B); copia %s' % (zlib.crc32(b) & 0xffffffff, len(b), zlib.crc32(nb) & 0xffffffff, len(nb), bak))
