# (30/12 vcc50i, Agustin: "las piernas tienen muchos errores") PIEL DE LA PIERNA, shader aa7d1833f6a11481-ps_replace.txt (es del hilo padre: se
# parchea en el lugar el archivo VIVO, no se copia el del repo).
#   1) VENAS: el VS manda en v1.y = 2 + tension por grupo / 1024 y el PS hacia saturate(v1.y) = SIEMPRE 1: las venas iban a fondo en todos los
#      jugadores, tambien quietos. Ahora siguen al esfuerzo de esa pierna (v1.z = 7 + (528 + rodilla + 8 x esfuerzo) / 1200), como el brazo:
#      0.15 en reposo .. 0.75 a fondo, por x758 (0 = 1). z758 = 1 = como antes.
#   2) GRANO: y758 (0 = como antes .. 1) suaviza el relieve fino de la piel de la pierna (el mismo mapa visto 2 niveles mas chico); musculos,
#      tendones y pliegues, que son mas grandes, quedan.
#   python3 patch_aa7d_pierna_venas.py <aa7d vivo> [--probar | --salida archivo]
import sys, zlib, shutil
VIEJO = "if (lbQ > 527.5) { float k758 = IniParams.Load(int2(758, 0)).x; lbVein = saturate(v1.y) * (k758 > 0.0 ? k758 : 1.0); } }"
NUEVO = ("if (lbQ > 527.5) { float4 H758 = IniParams.Load(int2(758, 0)); float k758 = H758.x > 0.0 ? H758.x : 1.0;\r\n"
 "      // (30/12 vcc50i) v1.y = 2 + tension empaquetada: saturate() daba siempre 1 (venas a fondo en reposo). Ahora, el esfuerzo de la pierna\r\n"
 "      lbVein = k758 * (H758.z > 0.5 ? 1.0 : lerp(0.15, 0.75, smoothstep(0.2, 0.85, floor((lbQ - 528.0) / 8.0) / 7.0)));\r\n"
 "      float3 n758 = g_tex_normal.SampleBias(g_samplerLinear_Clamp_s, v2.xy, bBN + 2.0).xyw;   // grano de la piel: y758 0 = entero, 1 = suave\r\n"
 "      r2.xy = lerp(r2.xy, float2(n758.x * n758.z, n758.y) * 2.0 - 1.0, saturate(H758.y)); } }")
def main():
    p = sys.argv[1]; b = open(p, 'rb').read(); crc = lambda x: '%08X' % zlib.crc32(x)
    n = NUEVO if b'\r\n' in b else NUEVO.replace('\r\n', '\n'); v = VIEJO.encode()
    if b.count(v) != 1: sys.exit('no es el archivo esperado: la linea de las venas aparece %d veces (CRC %s). No se toco nada.' % (b.count(v), crc(b)))
    c = b.replace(v, n.encode()); print('CRC %s -> %s' % (crc(b), crc(c)))
    if '--probar' in sys.argv: return
    if '--salida' in sys.argv: open(sys.argv[sys.argv.index('--salida') + 1], 'wb').write(c); return
    shutil.copyfile(p, p + '.antes_venas_20261230'); open(p, 'wb').write(c); assert open(p, 'rb').read() == c; print('listo')
main()
