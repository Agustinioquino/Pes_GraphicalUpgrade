#!/usr/bin/env python3
"""PES21 FX (27/12) - arma el reemplazo del antialiasing que el juego dibuja DE VERDAD en la repeticion: e44826863f298e9d.

El mod reemplazaba 1a7534929602c747, que casi nunca se dibuja (registro: "PS que dibujo el TAA del juego"). Este programa toma la traduccion
mecanica (tools/asm2hlsl.py sobre el ensamblador del catalogo), que es identica al juego, y le agrega SOLO:
  w331  sin parpadeo: saca el empujon de 0.001 por cuadro y deja promediar largo lo quieto (0 = identico al juego)
  w641  vistas 2 (movimiento) y 3 (cuanto pesa el cuadro actual), que antes salian vacias
No trae x332, y332, y331, 440, 454 ni 497: en su ini tienen valores que nunca se vieron, y prenderlos de golpe cambiaria la imagen.

Uso: parche_taa_e448.py <traducido.hlsl> <e44826863f298e9d-ps_replace.txt>
Cada punto donde se inserta tiene que aparecer UNA sola vez; si no, corta sin escribir nada.
"""
import re, sys

CAB = '''// PES 2021 - antialiasing temporal del juego, el que se dibuja en las repeticiones [hash e44826863f298e9d]
// Traducido del ensamblador (tools/asm2hlsl.py) y armado con tools/control/parche_taa_e448.py: con w331 = 0 y w641 = 0 es identico al juego.
// t0 cuadro actual, t1 historia, t2 velocidad, t3 profundidad, t4 velocidad por bloque, t5 mascara sin historia, t6 mitad anterior del damero,
// t7 alfa anterior. o0 = color resuelto (historia nueva), o1 = alfa de la historia.
'''
INI = 'Texture1D<float4> IniParams : register(t120);\n'

VEL = '''  const float pesVelPx = length(r1.xy);   // PES21: movimiento de este pixel en px por cuadro (sin el corrimiento del antialiasing)
  float pesAlfa = 2.0;                    // vista w641 = 3: 2 = sin historia valida
'''
VEC = '''    const float3 pesNMin = min(r7.xyz, min(min(r13.xyz, r15.xyz), min(r5.xyw, r14.xyz)));   // PES21: rango de los vecinos en el cuadro actual
    const float3 pesNMax = max(r7.xyz, max(max(r13.xyz, r15.xyz), max(r5.xyw, r14.xyz)));
'''
MOV = '''    const float pesMov = r5.z;   // PES21: el mayor entre el movimiento del bloque y 3 veces el propio
'''
ALFA = '''    // PES21 w331 IMAGEN QUIETA SIN PARPADEO: con el pixel quieto, el peso del cuadro actual sale solo de cuanto se sale la historia de la caja de
    // vecinos, y esa caja cambia en cada cuadro con el corrimiento: corrige una y otra vez una historia que ya estaba bien, y la nitidez lo
    // agranda. Si la historia (r5.xyw) sigue DENTRO del rango de sus vecinos se la deja promediar largo (0.02). Si algo cambio de verdad (llega una
    // sombra, un corte) queda fuera del rango y manda lo del juego. Con movimiento propio o del bloque no actua
    { const float kQ = saturate(IniParams.Load(int2(331, 0)).w);
      if (kQ > 0.0) {
        const float3 hQ = r5.xyw, rgQ = pesNMax - pesNMin + 0.02 * pesNMax + 1e-4;
        const float3 fQ = max(max(pesNMin - hQ, hQ - pesNMax), 0.0) / rgQ;
        const float inQ = 1.0 - smoothstep(0.10, 0.35, max(fQ.x, max(fQ.y, fQ.z)));
        const float stQ = (1.0 - smoothstep(0.03, 0.15, pesVelPx)) * (1.0 - smoothstep(0.10, 0.45, pesMov));
        // PRUEBA (27/12): w331 = 2 fuerza el peso 0.02 sin condiciones. Solo para medir
        r0.x = IniParams.Load(int2(331, 0)).w > 1.5 ? 0.02 : lerp(r0.x, lerp(max(r0.x, 0.02), 0.02, stQ * inQ), kQ);   // piso 0.02: sin el empujon de abajo, con peso 0 la historia no llegaria nunca a lo nuevo
      } }
    pesAlfa = r0.x;
'''
NUM = '''  // PRUEBA (27/12) w641 = 1: los numeros con que trabaja esta pasada, en bits blancos y negros (8 x 8 px cada uno, 32 por renglon) desde el 60 % del
  // ancho y el 30 % del alto. Los lee tools/control/leer_taa_numeros.py de una foto
  if ((int)(IniParams.Load(int2(641, 0)).w + 0.5) == 1) {
    const int2 bQ = int2(floor((v0.xy - floor(float2(0.60, 0.30) * cb0[2].xy)) / 8.0));
    if (all(bQ >= 0) && bQ.x < 32 && bQ.y < 38) {
      const float2 uC = 0.5 * cb5[11].xx;
      float n[38]; uint kN;
      n[0] = 1.0; n[37] = -2.5;
      [unroll] for (kN = 0; kN < 16; kN++) n[1 + kN] = cb5[9 + kN / 4][kN % 4];
      [unroll] for (kN = 0; kN < 4; kN++) n[17 + kN] = cb0[2][kN];
      const float4 vC = t2.SampleLevel(s9, uC, 0), wC = t4.SampleLevel(s11, uC, 0), hC = t1.SampleLevel(s11, uC, 0), cC = t0.SampleLevel(s9, uC, 0);
      n[21] = vC.x; n[22] = vC.y; n[23] = wC.x; n[24] = wC.y; n[25] = t5.SampleLevel(s11, uC, 0).x; n[26] = t7.SampleLevel(s11, uC, 0).x;
      n[27] = hC.x; n[28] = hC.y; n[29] = hC.z; n[30] = cC.x; n[31] = cC.y; n[32] = cC.z; n[33] = t3.SampleLevel(s9, uC, 0).x;
      n[34] = IniParams.Load(int2(331, 0)).w; n[35] = IniParams.Load(int2(332, 0)).w; n[36] = cb5[8].x;
      r1.xyz = ((asuint(n[bQ.y]) >> (31 - bQ.x)) & 1) ? 1.0 : 0.0;
    } }
'''
PASO = '''  // PES21 w331, LA CAUSA del titileo (medido en el juego, 27/12): cuando la historia ya casi no cambia, el juego la empuja 0.001 hacia el cuadro actual en
  // CADA cuadro. Como el cuadro actual va y viene con el corrimiento, cada pixel sube y baja 0.001 para siempre: en lo oscuro (0.018) es un nivel
  // entero de los 255, y la nitidez de despues lo lleva a 3 o mas. Ese empujon sirve para un formato de poca precision; la historia es de 16 bits
  // por canal y no lo necesita: queda la mezcla tal cual
  r1.xyz = lerp(r1.xyz, r0.xyw, saturate(IniParams.Load(int2(331, 0)).w));
'''
VISTA = '''  // PES21 w641: lo que ESTA pasada uso (2 = movimiento del pixel en px por cuadro, 3 = peso del cuadro actual). Mismos colores que 1a7534
  { const int vAA = (int)(IniParams.Load(int2(641, 0)).w + 0.5);
    if (vAA == 2 || vAA == 3) {
      float3 dA = (0.06 + 0.30 * saturate(dot(r1.xyz, float3(0.299, 0.587, 0.114)))).xxx;
      if (vAA == 2) { if (pesVelPx >= 0.05) dA = pesVelPx < 0.5 ? float3(0.10, 0.20, 0.95) : (pesVelPx < 2.0 ? float3(0.15, 0.85, 0.20) : (pesVelPx < 8.0 ? float3(1.0, 0.92, 0.15) : float3(0.95, 0.12, 0.10))); }
      else dA = pesAlfa > 1.5 ? float3(1.0, 1.0, 1.0) : (pesAlfa < 0.05 ? float3(0.10, 0.20, 0.95) : (pesAlfa < 0.12 ? float3(0.0, 0.90, 0.95)
              : (pesAlfa < 0.25 ? float3(0.15, 0.85, 0.20) : (pesAlfa < 0.5 ? float3(1.0, 0.92, 0.15) : float3(0.95, 0.12, 0.10)))));
      r1.xyz = dA;
    } }
'''
# (nombre, expresion del renglon, texto, 'd' despues / 'a' antes)
PUNTOS = [
    ('main',      r'void main\(',                                                        INI,   'a'),
    ('velocidad', r'r1\.xy = \(+r1\.xyxx \+ -\(cb5\[10\]\.zwzz\)\)+\.xy;',                VEL,   'd'),
    ('movimiento', r'r5\.z = \(sqrt\(r5\.zzzz\)\)\.z;',                                   None,  'd'),
    ('vecinos',   r'r14\.xyz = \(+t0\.Sample\(s11, \(r1\.zwzz\)\.xy\).*;',                VEC + MOV, 'd'),
    ('alfa',      r'r0\.x = \(saturate\(\(r0\.yyyy \* r0\.xxxx \+ r0\.wwww\)\)\)\.x;',    ALFA,  'd'),
    ('empujon',   r'r1\.xyz = \(+\(r2\.xyzx != 0\) \? r1\.xyzx : r0\.xywx\)+\.xyz;', PASO, 'd'),
    ('salida',    r'r0\.xyzw = \(min\(-\(r1\.xyzw\), .*;',                                NUM + VISTA, 'a'),
]

def main():
    ls = open(sys.argv[1], encoding='latin-1').read().replace('\r\n', '\n').split('\n')
    if any('PES21' in l for l in ls): sys.exit('ya esta parchado: usar la traduccion limpia')
    tieneIni = any(re.search(r'IniParams\s*:\s*register\(t120\)', l) for l in ls)   # el traductor nuevo ya lo declara
    pos = []
    for nom, rx, txt, donde in PUNTOS:
        c = [i for i, l in enumerate(ls) if re.search(rx, l)]
        if len(c) != 1: sys.exit('punto "%s": aparece %d veces (tiene que ser 1): %s' % (nom, len(c), c))
        pos.append((c[0], nom, txt, donde))
    if [p[0] for p in pos] != sorted(p[0] for p in pos): sys.exit('los puntos no estan en orden: %s' % [(p[1], p[0]) for p in pos])
    for i, nom, txt, donde in sorted(pos, reverse=True, key=lambda p: p[0]):
        if nom == 'main' and tieneIni: continue
        if txt: ls[i + (donde == 'd'):i + (donde == 'd')] = txt.rstrip('\n').split('\n')
    open(sys.argv[2], 'w', encoding='latin-1', newline='\n').write(CAB + '\n'.join(ls))
    print('listo: %s (%d renglones)' % (sys.argv[2], len(ls)))

main()
