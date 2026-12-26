// PES21 FX (04/12 08uxdh) - SSS NUEVO: LA PIEL POR CAPAS, CON EL PERFIL MEDIDO DE PIEL REAL.
// Agustin: "ve el sss como un sistema nuevo, refinado y detallado", "toma lo que ya funciona del sss y lo aprendido", "realista de next
// gen, propio de un motor nuevo". Pasada 2 de ssss.cpp (la DLL no cambia): entra la luz difusa que llega a cada pixel (t9, con las
// sombras adentro y sin la textura) y sale la misma luz despues de viajar bajo la piel.
//
// QUE QUEDA de la version del 10/11 (lo que funcionaba):
//  - QUE ES PIEL: la marca del G-buffer, sin el pelo pintado en la textura (PesSkinK) y sin el interior de la boca (mascara con
//    profundidad; regla de la boca: ni el centro ni las muestras lo tocan).
//  - LA LUZ VIAJA EN 3D: cada muestra se pesa con la distancia real en milimetros entre los dos puntos de la piel (posiciones
//    reconstruidas con la profundidad). Lo que esta lejos de verdad (el cuello bajo el menton, la oreja detras de la mejilla) no presta.
//  - ENERGIA: los pesos se normalizan por color: no aclara ni oscurece, solo mueve la luz. La textura se multiplica despues (nitida).
//  - De lejos manda la piel pre-integrada de las pasadas del sol, repartidas con LA MISMA medida (PesV5NearK): nunca las dos juntas.
//
// QUE ES NUEVO:
//  1) EL PERFIL. Antes era el de Burley con el alcance sacado del color de la textura: medido contra la piel real quedaba ancho y
//     poco separado por color (a 1 mm de un borde de sombra dejaba 25 % de rojo, 17 % de verde y 9 % de azul: un borde borroso y
//     grisaceo, piel de cera, y una peca oscura difundia menos que la mejilla de al lado). Ahora es el perfil MEDIDO de la piel de
//     tres capas (Donner y Jensen 2005; ajuste de d'Eon y Luebke 2007, el mismo que ya usa la contraluz): seis gaussianas, de la
//     epidermis (0.08 y 0.22 mm) a la dermis con sangre (1.4 y 2.7 mm). El azul casi no viaja (65 % sale donde entro), el verde
//     viaja decimas de milimetro y el rojo varios milimetros: a 1 mm del borde quedan 12 % de rojo y nada de verde ni azul. El borde
//     de la sombra queda NITIDO con un halo rojo de sangre, y los poros y arrugas no se lavan.
//     El alcance ya no depende del color de la textura: la melanina esta en la epidermis (es la textura, que se multiplica al salir);
//     la dermis difunde igual en todas las pieles.
//  2) UNA CAPA, UN GRUPO DE MUESTRAS. 26 lecturas repartidas por capa segun su propia gaussiana (4 a 8 por capa, radios por
//     cuantiles), giradas por pixel y por cuadro. La capa que no llega a medio pixel a esa distancia no se lee (su luz queda en el
//     lugar): de lejos son 6 a 14 lecturas, de cerca 26.
//  3) LUZ DENTRO DE POROS Y ARRUGAS (y95 con la piel v5; 0 = apagado). Las texturas de las caras traen los poros, las arrugas y los
//     pliegues pintados oscuros, y como la textura se multiplica al final quedaban grises y duros con cualquier luz. En la piel
//     real ese oscuro es luz que no entra en el surco, y la luz de al lado lo rellena por debajo: un pliegue se ve rojizo y blando,
//     no gris. Lo que la textura tiene algo mas oscuro que su alrededor (10 a 40 %) se trata como luz que no entra ANTES de
//     difundir, no como pigmento: el rojo rellena el surco, el verde a medias, el azul casi nada. Solo de cerca. Lo muy oscuro
//     (pestanas pintadas, lunares, tatuajes) no se toca.
// Fila 643 (14/12): x = 1 apaga la textura antes y despues de difundir (solo despues, como antes), y mezcla (0 = 0.5), z fuerza del
// alcance por zona con el grosor y la curvatura horneados (0 = 1), w = 1 apaga el alcance por zona.
// Fila 95: w on, x ancho (1 = piel real), y luz dentro de poros y arrugas. y100 = lo fino difunde algo mas ancho. x331 = giro por cuadro.
// Fila 805 (22/12 q6o44g, Agustin: "ahora tratemos pasar todo al juego"): x = 1 perfil de la vista previa v41: medido en un video de luz
// dura (verde / rojo 0.70 al 50 % de luz, 0.42 al 8 %; el azul llega tan lejos como el verde: el borde vira a rosado, no a naranja).
// Son las mismas capas con otro reparto y una septima de 6 mm (la cola larga del rojo). x = 0 = como antes, identico.
// Fila 618 (09/12): y perfil por tono de piel (melanina; 0 = 1), w on (vacia = prendida). x618 = piso de la pre-integrada (pes_skin5).

#include "pes_skin5.hlsli"   // (03/12 08uxdh) piel v5 (fila 616)
float3 PesSssPos(float2 uv, float z) {
  float2 pp = (PesUvAPant(uv) - m_cameraCenterOffset.xy) * m_projectionParam.xy;
  return float3(pp * z, z);
}
// las seis capas: varianza (mm2), desvio (mm) y cuanto de cada color lleva cada una (cada color suma 1)
static const float  kSkV[7] = { 0.0064, 0.0484, 0.187, 0.567, 1.99, 7.41, 36.0 };
static const float  kSkS[7] = { 0.08, 0.22, 0.43243, 0.75299, 1.41067, 2.72213, 6.0 };
static const float3 kSkW[6] = { float3(0.233, 0.455, 0.649), float3(0.100, 0.336, 0.344), float3(0.118, 0.198, 0.000),
                                float3(0.113, 0.007, 0.007), float3(0.358, 0.004, 0.000), float3(0.078, 0.000, 0.000) };
static const float3 kSkW41[7] = { float3(0.21, 0.27, 0.27), float3(0.11, 0.19, 0.19), float3(0.12, 0.18, 0.18), float3(0.14, 0.17, 0.17),
                                  float3(0.18, 0.13, 0.13), float3(0.11, 0.06, 0.06), float3(0.13, 0.0, 0.0) };   // (22/12) vista previa v41 (SWR / SWG / SWB)
static const float  kSkN[7] = { 1.0, 4.0, 4.0, 4.0, 8.0, 6.0, 6.0 };   // lecturas de cada capa (la primera, 0.08 mm, queda siempre en el pixel)
// las 26 lecturas (32 con la fila 805: las 6 ultimas son la capa de 6 mm): de que capa es cada una y a cuantos desvios cae (cuantiles de la gaussiana 2D: r = sqrt(-2 ln(1 - u)))
static const int   kSmG[32] = { 5, 5, 5, 5, 5, 5,  4, 4, 4, 4, 4, 4, 4, 4,  3, 3, 3, 3,  2, 2, 2, 2,  1, 1, 1, 1,  6, 6, 6, 6, 6, 6 };
static const float kSmQ[32] = { 0.4172, 0.7585, 1.0383, 1.3232, 1.6651, 2.2293,
                                0.3593, 0.6444, 0.8657, 1.0727, 1.2858, 1.5252, 1.8297, 2.3548,
                                0.5168, 0.9695, 1.4006, 2.0393,  0.5168, 0.9695, 1.4006, 2.0393,  0.5168, 0.9695, 1.4006, 2.0393,
                                0.4172, 0.7585, 1.0383, 1.3232, 1.6651, 2.2293 };

// (22/12 q6o44g) FRENO DE COLOR DE LA VISTA PREVIA v41 (fila 805 y = fuerza): comparando la misma cara, sin esto el parpado y el costado de la nariz
// quedaban naranjas y la frente con manchas rosadas. Es el color de la LUZ que sale de la piel (sin la textura): rojo / verde entre 1.02 y un
// tope suave desde 1.18, azul / verde hasta 0.95. No cambia cuanta luz hay (misma luminancia ya con la textura). De noche (luz blanca o fria de
// las torres) los topes se abren 10 %. Lo muy rojo (oreja a contraluz, de 1.8 a 2.6) no se toca: es luz que cruza la piel, no difusion.
float3 PesSk41Freno(float3 o, float3 alb, float k) {
  if (k <= 0.0 || min(o.x, min(o.y, o.z)) <= 1e-6) return o;
  float ab = IniParams.Load(int2(114, 0)).w > 0.5 ? 1.0 : 1.10;
  float q = o.x / o.y, b = o.z / o.y, hi = 1.18 * ab, lo = 1.02 / ab, bm = 0.95 * ab;
  float q2 = q > hi ? hi + 1.1 * (1.0 - exp(-(q - hi) / 1.1)) : (q < lo ? lo - 0.25 * (lo - q) : q);
  float b2 = b > bm ? bm + 0.22 * (b - bm) : b;
  float3 a = max(alb, 0.02), n = float3(q2, 1.0, b2) * o.y;
  n *= Lum(o * a) / max(Lum(n * a), 1e-6);
  return lerp(o, n, saturate(k) * (1.0 - smoothstep(1.8, 2.6, q)));
}

// (24/12 tc7k1c, Agustin: "haces la prueba de los jugadores con piel aspera tambien?") CARAS ASPERAS. Las caras convertidas (Enzo, Nico Paz, el
// Dibu) no usan el shader de piel del juego (5ce3) sino uno comun con recorte (PS 2403607a): no llevan la marca 250/255 ni translucidez.
// Esta pasada las salteaba y, con w95, los compute del juego (87c07ee8 / 551d79df) tambien dejaban la luz como estaba: quedaban sin
// ninguna difusion y la normal se veia cruda. El propio juego sabe que son piel: el alfa del buffer de luz es la mascara con la que sus
// compute eligen los pixeles, y llega entera hasta aca. Fila 637: y = 0 el SSS del mod tambien ahi, 1 = como antes (sin difusion), 2 = ahi
// el del juego (lo hacen los compute); z = 1 vista: rojo piel marcada, verde piel que solo conoce el juego.
bool PesGameSkin(float2 uv) { return inLight.SampleLevel(sPoint, uv, 0).w > 0.5; }
static bool g_sssGame = false;   // y637 = 0
bool PesSssIs(float2 uv) { return IsSkin(uv) || (g_sssGame && PesGameSkin(uv)); }
float PesSssK(float2 uv) { return IsSkin(uv) ? PesSkinK(uv) : 1.0; }   // sin marca no hay translucidez que diga donde hay pelo pintado: toda la pieza difunde, como en el juego

float4 main(float4 pos : SV_Position, float2 uv : TEXCOORD0) : SV_Target0 {
  float4 P = IniParams.Load(int2(95,0));
  float3 c0 = inLight.SampleLevel(sPoint, uv, 0).xyz;
  float4 P637 = IniParams.Load(int2(637, 0)); g_sssGame = P637.y < 0.5;
  if (P637.z > 0.5) { float lv = 0.15 + 0.5 * Lum(c0); if (IsSkin(uv)) return float4(lv, 0, 0, 1); if (PesGameSkin(uv)) return float4(0, lv, 0, 1); return float4(c0 * 0.3, 1); }
  if (P.w < 0.5 || !PesSssIs(uv)) return float4(c0, 1);
  // (15/12 tc7k1c, Agustin: "para el sss tambien mas informacion debug real") VISTAS REALES DEL SSS, x615 = 16 / 17 / 18: esta pasada
  // escribe sobre la piel el dato que ELLA usa (no una copia de la cuenta) y la composicion 619b lo muestra tal cual, sin textura.
  //  16 = alcance por zona (el ancho del perfil de este pixel respecto del ancho base x95), 17 = cuanto cambia la luz del pixel al
  //  difundirla (rojo gana, azul pierde), 18 = cuantas capas del perfil se resuelven a esta distancia. Colores planos de los cortes:
  //  cian = marcada como piel pero con peso de SSS 0, violeta = lejos (el perfil no llega a un pixel: piel pre-integrada).
  int dbgS = (int)(IniParams.Load(int2(615, 0)).x + 0.5); bool dbgOn = dbgS >= 16 && dbgS <= 18;
  uint mmW2 = 0, mmH2 = 0; inMouth.GetDimensions(mmW2, mmH2);
  if (PesMouthAt(pos.xy, mmW2, mmH2)) return float4(dbgOn ? float3(0.03, 0.03, 0.03) : c0, 1);   // el interior de la boca queda como sin SSS (regla de la boca)
  float skin0 = PesSssK(uv);
  if (skin0 <= 0.0) return float4(dbgOn ? float3(0.0, 0.90, 0.95) : c0, 1);
  float z0 = LinZ(uv);
  float2 rb; { uint lw, lh; inLight.GetDimensions(lw, lh); rb = 1.0 / float2(max(lw, 1u), max(lh, 1u)); }
  float pxm = 1.0 / max(2.0 * abs(m_projectionParam.x) * abs(z0) * rb.x / PesVistaK().x, 1e-5);   // pixeles por metro a esta distancia
  float mmToPx = 0.001 * pxm;
  bool v5 = PesSkinV5();
  float nearK = PesV5NearK(1.0 / max(pxm, 1e-5));   // la MISMA medida con la que las pasadas del sol apagan la pre-integrada
  if (v5 && IniParams.Load(int2(616, 0)).z > 0.5) return float4(lerp(float3(0.5, 0, 0), float3(0, 0.5, 0), nearK) * (0.3 + Lum(c0)), 1);   // diagnostico z616
  if (nearK <= 0.0) return float4(dbgOn ? float3(0.55, 0.20, 0.80) : c0, 1);   // de lejos el perfil no llega a un pixel: lo resuelve la piel pre-integrada de las luces
  // ancho: x95 (1 = piel real) y, con y100, lo fino (orejas, nariz, labios) algo mas ancho
  float wS = (P.x > 0 ? P.x : 1.0);
  float wS0 = wS;   // ancho base (para la vista 615 = 16)
  uint tq = (uint)(inNrm.SampleLevel(sPoint, uv, 0).z * 1023.0 + 0.5);
  float thinK = smoothstep(0.08, 0.70, (float)(tq >> 4) / 63.0);
  // (14/12 tc7k1c, Agustin: PDFs de RenderMan y Evergine) MAPA DE ALCANCE POR ZONA (el "DMFP map" pintado de RenderMan, el "SSS Scatter
  // Texture" de Evergine), sacado del grosor y la curvatura horneados de cada cara (t62): el cartilago fino (oreja, aleta de la nariz)
  // difunde mas (piel "gomosa" a contraluz) y lo que esta pegado al hueso (tabique, ceja, menton, pomulo: curvatura convexa fuerte)
  // difunde menos y queda mas nitido. Fila 643: w = 1 apaga (como antes, el grosor del G-buffer con y100), z fuerza (0 = 1).
  float zD = IniParams.Load(int2(643, 0)).z;
  float thB = IniParams.Load(int2(643, 0)).w < 0.5 ? PesThkThick(uv) : 0.0;
  if (thB > 0.0) {
    float cvB = (PesThkLoad(uv).y * 2.0 - 1.0) * 100.0;              // curvatura media en 1/m (convexo > 0)
    float thinB = 1.0 - smoothstep(0.004, 0.018, thB);               // oreja 3-6 mm = 1, labios ~10 mm = 0.6, mejilla = 0
    float boneB = saturate((cvB - 20.0) / 60.0);                     // radio de 5 cm o menos convexo: hueso cerca
    wS *= lerp(1.0, (1.0 + 0.35 * thinB) * (1.0 - 0.22 * boneB), zD > 0.0 ? saturate(zD) : 1.0);
  } else
  wS *= lerp(1.0, lerp(0.9, 1.25, thinK), saturate(IniParams.Load(int2(100,0)).y));
  wS = max(wS, 0.05);
  // (26/12 tc7k1c, Agustin: "el sss es lo que no me gusta", "tienen que ser mejoradas con cambios de shadder, asi como el sss de la piel") z81 PISO
  // EN PIXELES. En camara de juego un pixel tapa 2 a 4 mm de piel y la capa mas ancha del perfil mide 2.7 mm: difundia menos de un pixel y no se
  // veia (25/12: apagado, normal y maximo daban la misma foto). z81 = desvio minimo de esa capa en pixeles (0 = como antes, 2 = natural), con
  // tope de 4 veces el ancho real. De cerca, donde el perfil real ya mide mas que el piso, no cambia nada
  { float p81 = clamp(IniParams.Load(int2(81, 0)).z, 0.0, 4.0);
    if (p81 > 0.001) wS = clamp(p81 / max(2.72213 * mmToPx, 1e-5), wS, 4.0 * wS); }
  // de muy cerca (camara libre con zoom) la lectura mas lejana (2.23 desvios de la capa de 2.7 mm) no pasa de 110 px: mas cerca que
  // eso se encoge todo junto, con la misma forma (cada lectura lejos de la anterior es lo caro)
  float capS = min(1.0, 110.0 / max(6.0684 * wS * mmToPx, 1e-4));
  float sPx = wS * capS * mmToPx;   // pixeles por milimetro del perfil
  bool v41 = v5 && IniParams.Load(int2(805, 0)).x > 0.5;
  float capS7 = min(capS, 110.0 / max(13.376 * wS * mmToPx, 1e-4)), sPx7 = wS * capS7 * mmToPx;   // la capa de 6 mm tiene su propio tope: no encoge a las otras
  // que capas se resuelven a esta distancia (desvio de 0.25 a 0.5 px: entra de a poco); lo que no, queda en el pixel
  float fG[7]; fG[0] = 0.0; fG[6] = v41 ? saturate((kSkS[6] * sPx7 - 0.25) * 4.0) : 0.0;
  // (09/12 wn91iz, Agustin: "mejora el perfil del sss para ser mas preciso", "opciones no presentes en el sss anterior") PERFIL POR TONO
  // DE PIEL (fila 618, y = fuerza, 0 = 1). La melanina esta en la epidermis, arriba de todo: la luz que viaja lejos por la dermis (las
  // capas de 0.75 a 2.7 mm) la cruza dos veces, al entrar y al salir, y en una piel oscura vuelve mucha menos (Aliaga / Jarabo 2026: la
  // melanina acorta el camino que se ve). Sale mas cerca de donde entro: borde de sombra mas nitido y sin halo rojo-naranja en las pieles
  // oscuras; en las claras casi nada cambia. Lo que no viaja queda en el pixel (cada color sigue sumando 1: no aclara ni oscurece).
  float3 kW[7];
  [unroll] for (int g0 = 0; g0 < 6; g0++) kW[g0] = v41 ? kSkW41[g0] : kSkW[g0];
  kW[6] = v41 ? kSkW41[6] : 0.0;
  if (PesSk618On()) {
    float yM = IniParams.Load(int2(618, 0)).y;
    float3 aM = saturate(inAlb.SampleLevel(sPoint, uv, 0).xyz);
    float mel = saturate(log2(0.47 / max(Lum(aM), 1e-3)) / 2.85) * (yM > 0.0 ? saturate(yM) : 1.0);   // = PESMelanin (pes_common)
    float3 keep = 1.0 - mel * float3(0.40, 0.30, 0.0);
    float3 moved = 0.0;
    [unroll] for (int g1 = 3; g1 < 7; g1++) { moved += kW[g1] * (1.0 - keep); kW[g1] *= keep; }
    kW[0] += moved;
  }
  float3 wC = kW[0];
  [unroll] for (int g = 1; g < 7; g++) { fG[g] = saturate((kSkS[g] * sPx - 0.25) * 4.0); wC += (1.0 - fG[g]) * kW[g]; }
  // luz dentro de poros y arrugas: solo con la piel v5 y solo de cerca (cuando la capa de 0.43 mm ya se resuelve)
  float kCav = (v5 ? saturate(P.y) : 0.0) * fG[2];
  float L0 = 1.0;
  if (kCav > 0.0) L0 = max(Lum(saturate(inAlb.SampleLevel(sPoint, uv, 0).xyz)), 1e-3);
  // (14/12 tc7k1c, Agustin: "el sss no cambia el color de la piel, ni agrega blur"; GPU Gems 3 cap. 14, d'Eon y Luebke) TEXTURA ANTES Y
  // DESPUES DE DIFUNDIR (fila 643 x: 0 = 0.5, negativo = como antes, solo despues). Hasta hoy la textura se multiplicaba entera al
  // final: la luz se movia pero el color de la piel no viajaba con ella (ni rojo de la sangre de al lado ni piel suavizada). Con
  // mezcla m la luz entra multiplicada por textura^m, viaja, y la composicion pone el resto (textura^(1-m)): m = 0.5 es una capa
  // fina arriba que la luz cruza dos veces, al entrar y al salir (Weyrich 2006). El tono final de la piel no cambia; cambia que el
  // color se corre con la luz y los detalles chicos (manchas, rojeces) se ablandan como en la piel real.
  float4 P643 = IniParams.Load(int2(643, 0));
  float mixP = P643.x > 0.5 ? 0.0 : (P643.y > 0.0 ? saturate(P643.y) : 0.5);
  float3 pre0 = mixP > 0.0 ? pow(clamp(inAlb.SampleLevel(sPoint, uv, 0).xyz, 0.02, 1.0), mixP) : 1.0;
  float3 P0 = PesSssPos(uv, z0);
  float rot = 6.2831853 * frac(52.9829189 * frac(dot(pos.xy, float2(0.06711056, 0.00583715))) + (IniParams.Load(int2(331, 0)).x > 0.5 ? frac(m_timeParam.z * 7.31) : 0.0));
  float3 sE[32]; float sW[32]; float sL[32];
  float lSum = L0, lW = 1.0;
  float nTry = 0.0, nOk = 0.0;   // (06/12) lecturas anchas que caen en piel / que se intentaron: al lado del ojo, de la boca o del pelo faltan
  [unroll] for (int i = 0; i < 32; i++) {
    sE[i] = 0.0; sW[i] = 0.0; sL[i] = L0;
    int gi = kSmG[i];
    if (fG[gi] <= 0.0) continue;
    if (gi >= 3) nTry += 1.0;
    float rmm = kSmQ[i] * kSkS[gi];   // milimetros del perfil
    float a = rot + i * 2.3999632;
    float2 uvS = uv + float2(cos(a), sin(a)) * (rmm * (gi == 6 ? sPx7 : sPx)) * rb;
    if (any(uvS < 0.0) || any(uvS > 1.0) || !PesSssIs(uvS)) continue;
    float skS = PesSssK(uvS);
    if (skS <= 0.0) continue;
    float dRaw = inDepth.SampleLevel(sPoint, uvS, 0).x;   // una sola lectura de profundidad: posicion y prueba de boca visible
    if (mmW2 > 0) { float mz = inMouth.Load(int3(min((uint2)(uvS / rb), uint2(mmW2 - 1, mmH2 - 1)), 0)); if (mz > 0.0 && abs(mz - dRaw) <= 1e-6 + 2e-4 * abs(dRaw)) continue; }
    float3 Ps = PesSssPos(uvS, m_projectionParam.z / (dRaw - m_projectionParam.w));
    if (gi >= 3) nOk += 1.0;
    // distancia real entre los dos puntos de la piel, en milimetros del perfil. La lectura se eligio a rmm sobre la pantalla: si de
    // verdad esta mas lejos (piel de costado, otro lado de un borde) pesa menos, lo que diga su gaussiana
    float r3 = length(Ps - P0) * 1000.0 / (wS * (gi == 6 ? capS7 : capS));
    // (tope 1.6: la lectura cae en el centro de un pixel, que puede quedar algo mas cerca que rmm; sin tope, una que cae casi en el centro pesaria 8 veces)
    float eW = min(exp(-(r3 * r3 - rmm * rmm) / (2.0 * kSkV[gi])), 1.6);
    sW[i] = eW * skS * fG[gi] / kSkN[gi];
    sE[i] = inLight.SampleLevel(sPoint, uvS, 0).xyz;
    if (mixP > 0.0) sE[i] *= pow(clamp(inAlb.SampleLevel(sPoint, uvS, 0).xyz, 0.02, 1.0), mixP);
    if (kCav > 0.0) {
      sL[i] = Lum(saturate(inAlb.SampleLevel(sPoint, uvS, 0).xyz));
      if (gi >= 3) { float lk = skS * saturate(eW * 4.0); lSum += sL[i] * lk; lW += lk; }   // el tono de alrededor sale de las capas anchas (0.75 a 2.7 mm), sin lo que esta del otro lado de un borde
    }
  }
  // cuanto mas oscura que su alrededor es la textura en cada punto, llevado a "cuanta luz entra ahi". 0.92 = margen: una mejilla
  // pareja no cuenta. Un poro o una arruga oscurecen de 10 a 40 %: eso es surco. Lo MUY oscuro (menos de 0.6 de su alrededor, y
  // nada por debajo de 0.35) es pigmento o pelo pintado (la linea de las pestanas, un lunar, un tatuaje, el fondo de la nariz) y
  // queda como esta: no se aclara ni se enrojece
  float lRef = max(lSum / lW, 1e-3) * 0.92;
  // (06/12 08uxdh, capturas de Agustin: el borde de adentro del parpado de abajo brillaba) al lado del ojo, de la boca o del pelo el
  // "alrededor" sale solo del lado de la piel, que es mas claro que el borde mojado y rojo del parpado: lo tomaba por surco y lo
  // aclaraba. Con menos de 90 % de las lecturas anchas en piel la luz dentro del surco se apaga de a poco (nada con 60 % o menos)
  kCav *= nTry > 0.0 ? smoothstep(0.6, 0.9, nOk / nTry) : 1.0;
  float q0 = L0 / lRef;
  float cav0 = 1.0 - kCav * skin0 * smoothstep(0.35, 0.6, q0) * (1.0 - clamp(q0, 0.6, 1.0));
  float3 acc = wC * c0 * pre0 * cav0, wsum = wC;
  [unroll] for (int j = 0; j < 32; j++) {
    float3 w = kW[kSmG[j]] * sW[j];
    float qj = sL[j] / lRef;
    acc += w * sE[j] * (1.0 - kCav * smoothstep(0.35, 0.6, qj) * (1.0 - clamp(qj, 0.6, 1.0)));
    wsum += w;
  }
  // la composicion multiplica despues por la textura entera (pigmento x surco): se le saca el surco de este pixel, que ya se conto al entrar
  // (14/12) y la parte de la textura que ya entro con la luz (pre0) se saca: la composicion multiplica por la textura entera
  float3 sss = acc / max(wsum, 1e-6) / cav0 / pre0;
  float3 o = lerp(c0, sss, nearK * skin0);
  if (v5) o = PesSk41Freno(o, saturate(inAlb.SampleLevel(sPoint, uv, 0).xyz), IniParams.Load(int2(805, 0)).y * nearK * skin0);
  if (any(isnan(o)) || any(isinf(o))) o = c0;
  if (dbgOn) {
    float3 d = 0.0;
    if (dbgS == 16) {   // alcance por zona: azul 0.78 (hueso cerca) .. verde 1.0 (como la base) .. amarillo 1.15 .. rojo 1.35 (cartilago fino)
      float rz = wS / max(wS0, 1e-3);
      d = rz < 1.0 ? lerp(float3(0.10, 0.20, 0.95), float3(0.15, 0.85, 0.20), saturate((rz - 0.78) / 0.22))
        : (rz < 1.15 ? lerp(float3(0.15, 0.85, 0.20), float3(1.0, 0.92, 0.15), (rz - 1.0) / 0.15) : lerp(float3(1.0, 0.92, 0.15), float3(0.95, 0.12, 0.10), saturate((rz - 1.15) / 0.20)));
      if (thB <= 0.0) d *= frac((pos.x + pos.y) / 8.0) < 0.5 ? 1.0 : 0.45;   // rayado = sin mapa horneado en este pixel (usa el grosor del G-buffer, y100)
    } else if (dbgS == 17) {   // SSS contra luz directa: cambio relativo de la luz del pixel (20 % = color pleno)
      float l0 = Lum(c0), l1 = Lum(o); float q = (l1 - l0) / max(0.5 * (l0 + l1), 1e-4);
      d = lerp(float3(0.22, 0.22, 0.22), q > 0.0 ? float3(0.95, 0.12, 0.10) : float3(0.10, 0.25, 0.95), saturate(abs(q) * 5.0));
    } else {            // capas del perfil que se resuelven (de 0.22 a 2.7 mm): mas capas = mas cerca
      float nL = 0.0; [unroll] for (int gd = 1; gd < 6; gd++) nL += fG[gd] > 0.5 ? 1.0 : 0.0;
      d = nL < 0.5 ? float3(0.55, 0.20, 0.80) : (nL < 1.5 ? float3(0.10, 0.20, 0.95) : (nL < 2.5 ? float3(0.0, 0.90, 0.95) : (nL < 3.5 ? float3(0.15, 0.85, 0.20) : (nL < 4.5 ? float3(1.0, 0.92, 0.15) : float3(0.95, 0.12, 0.10)))));
      if (capS < 0.999) d = float3(1.0, 1.0, 1.0);   // tan cerca que el perfil se encoge para no pasar de 110 px
    }
    return float4(d, 1);
  }
  return float4(o, 1);
}
