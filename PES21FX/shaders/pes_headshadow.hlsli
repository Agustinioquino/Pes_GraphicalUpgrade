// PES21 FX (27/10 c) - sombra propia de la cabeza: atlas de sombras de alta resolucion (t30, headshadow.cpp) de hasta 3 cabezas.
// Cada cabeza tiene una caja ortografica alineada con el sol (medio lado A.w metros): la DLL vuelve a dibujar en el atlas lo que
// el juego manda a la cascada mas cercana de su pasada de sombras, con esa proyeccion. Aca se lee el atlas con la misma caja en
// espacio de vista y se devuelve la visibilidad (1 = al sol, 0 = en sombra), que multiplica la sombra del shadow map del juego.
//   309 (ini): x prendido, y fuerza, z suavidad (texels del atlas), w sesgo (texels de profundidad)
//   310 (DLL): x cantidad de cabezas, yzw direccion hacia el sol en vista | 316: xyz eje derecha de la caja en vista, w medio lado
//   317, 811, 812, 561 (DLL): centro de cada caja en vista (la de m_projection: V = P^-1 PV); 317.w bits: 1 z invertida, 2 / 4 signo de P0 / P5, 8 vista reflejada
#ifndef PES_HEADSHADOW_HLSLI
#define PES_HEADSHADOW_HLSLI
// (22/12 tc7k1c) fila del centro de cada caja: 317, 811, 812, 561. Antes 317 + i: con dos o mas cajas la DLL pisaba 318 (ojos) y 319 (luz de prueba)
#ifndef PES_HS_CEN
#define PES_HS_CEN(i) ((i) == 0 ? 317 : (i) == 3 ? 561 : 810 + (i))
#endif
#include "pes_hsview.hlsli"   // (23/12) la caja y el punto en la misma camara
Texture2D<float> PESHeadShadow : register(t30);
// (13/12 hilo cejas) MAPA DE OPACIDAD DE LAS CEJAS CON HEBRAS (headshadow.cpp + pes_browdom_ps, media resolucion del atlas, misma uv):
// densidad optica de los pelos que cruza la luz del sol. Sin enlazar vale 0 (= como antes)
Texture2D<float> PESHeadDOM : register(t60);

// (03/12 sg9jj5) SOMBRA POR PERSONAJE. Agustin: "mejorar las sombras de jugador sobre los kits y sobre el estadio", "sombras mas duras o
// con mas penumbras dependiendo su distancia", "revisa las sombras ... cuando el jugador se encuentra en una zona donde hay sombra",
// "metodos de renderizado de motor moderno como unreal". Con la DLL nueva (fila 560.w = 2) las cajas son del CUERPO ENTERO de los 4
// jugadores mas cercanos (2.4 m, 2048 px, 1.17 mm por texel; frente 560.x m hacia el sol, fondo 560.y m hacia atras: llega al piso).
// Tres clases de receptor:
//   0 = piel y pelo: cerca de la CABEZA (filas 563..566, a menos de ~25 cm del centro de la cara) las reglas de la cara de siempre
//       (penumbra ancha, deja pasar 25-45 % de luz, fuerza y309); en brazos, piernas y cuello bajo, sombra entera como la tela
//       (Agustin: "el kit debe dar una sombra mas real sobre el cuerpo con respecto a el angulo de la luz o el sol")
//   1 = tela y resto del personaje: sombra entera, penumbra fisica (2 mm en el contacto, + 1.2 cm por metro hasta el oclusor), sesgo de 2 cm
//   2 = piso y todo lo demas: igual que 1, sin sesgo de tela
// Arreglos de fondo (valen para las tres):
//   - caja vacia (el jugador no entro en la cascada que la DLL repite): la caja no cuenta. Antes borraba la sombra del mapa
//   - un personaje que no esta dibujado en el atlas (otra cascada) no pierde su sombra del mapa
//   - la caja refina solo la sombra dinamica (PESCharShadowEarly, antes de nubes / techo / mascara): antes pisaba la sombra del
//     techo y la de las nubes y el jugador parado en la sombra del estadio quedaba con la cabeza y el pecho al sol
//   559 (ini): x on (fila vacia = on), y penumbra (1 = fisica), z tope de dibujos (DLL), w sombra fina en el piso
static const float2 kPesHsPD[16] = { float2(-0.613, 0.617), float2(0.170, -0.040), float2(-0.299, 0.791), float2(0.645, 0.493),
    float2(-0.651, 0.718), float2(0.421, 0.027), float2(-0.817, -0.271), float2(-0.705, -0.668), float2(0.977, -0.108),
    float2(0.063, -0.966), float2(0.507, -0.856), float2(0.402, 0.744), float2(-0.329, -0.115), float2(-0.051, 0.358),
    float2(0.743, -0.415), float2(-0.290, -0.640) };
// dPx / dPy = derivadas de pantalla de Pv (plano del receptor; 0 = sin corregir). inBox = peso de la caja (1 adentro, con el fundido)
// peso de las reglas de la cara para un punto de piel / pelo: 1 cerca de la cabeza de algun jugador con caja, 0 en el resto del cuerpo.
// Con la DLL vieja (cajas de cabeza) siempre 1
float PESCharFaceW(float3 Pv) {
  if (IniParams.Load(int2(560, 0)).w < 1.5) return 1.0;
  int n = (int)(IniParams.Load(int2(310, 0)).x + 0.5);
  int hsFl = (int)(IniParams.Load(int2(317, 0)).w + 0.5);
  Pv = PesHsPoint(Pv * float3((hsFl & 2) ? -1.0 : 1.0, (hsFl & 4) ? -1.0 : 1.0, 1.0));
  float w = 0.0, any = 0.0;
  [unroll] for (int i = 0; i < 4; i++) {
    float4 H = IniParams.Load(int2(563 + i, 0));
    if (i < n && H.w > 0.5) { any = 1.0; w = max(w, 1.0 - smoothstep(0.21, 0.30, length(Pv - H.xyz))); }
  }
  return any > 0.5 ? w : 1.0;
}
// (03/12 sg9jj5) 614 DIAGNOSTICO de la sombra por personaje (x614 = 1; lo prende solo la serie de fotos automaticas, capturas\comparar.txt):
// que camino toma cada pixel. 0 = fuera de toda caja, 1 = dentro de una caja con el cuadro del atlas vacio, 2 = el atlas tiene algo pero
// no a este receptor (mas de 25 cm delante de lo dibujado), 3 = usa el atlas. PESCharShadowEarly lo pinta: 1 rayas horizontales de 4 cm,
// 2 rayas verticales, 3 solo la sombra del atlas (sin el mapa del juego), 0 como siempre.
static float g_pesHsDbg = 0.0;
// (12/12 tc7k1c) cuanto sol recibe el lado iluminado del personaje de este pixel: 1 salvo que lo que tapa el sol en el mapa del juego
// este lejos (techo, tribuna): ahi el otro lado de la oreja tampoco recibe sol. Lo usa pes_skintsm (la luz que cruza la piel)
static float g_pesTsmSun = 1.0;
static float g_pesRtCov = 0.0;   // (31/12) fila 912: cuanto cubren los rayos a este pixel (PESRtCover)
float PESCharShadowCore(float3 Pv, float nDotL, SamplerState smp, int kind, float faceW, float3 dPx, float3 dPy, out float inBox) {
  inBox = 0.0; g_pesHsDbg = 0.0;
  float4 U = IniParams.Load(int2(309, 0));
  float4 I = IniParams.Load(int2(310, 0));
  int n = (int)(I.x + 0.5);
  if (U.x < 0.5 || n <= 0) return 1.0;
  float4 A = IniParams.Load(int2(316, 0));
  float4 G = IniParams.Load(int2(560, 0));
  bool v2 = G.w > 1.5;                                            // DLL nueva: cajas de cuerpo entero
  float4 V2 = IniParams.Load(int2(559, 0));
  float penK = (all(V2 == 0.0) || V2.y <= 0.0) ? 1.0 : V2.y;
  // (24/12 tc7k1c) x894: el mismo sol que los rayos (0.0047 m de radio por metro, antes 0.012 = 2.5 veces mas ancho: quedaba un borde blando por fuera del duro)
  float4 PS894 = IniParams.Load(int2(894, 0)); float penS = PS894.w > 0.5 ? 0.012 : 0.0047 * (PS894.x > 0.0 ? clamp(PS894.x, 0.25, 6.0) : 1.0);
  int hsFl = (int)(IniParams.Load(int2(317, 0)).w + 0.5);         // bit 0 z invertida, bits 1 / 2: signo de P0 / P5 de m_projection
  float3 sg = float3((hsFl & 2) ? -1.0 : 1.0, (hsFl & 4) ? -1.0 : 1.0, 1.0);
  Pv = PesHsPoint(Pv * sg); dPx = PesHsDir(dPx * sg); dPy = PesHsDir(dPy * sg);
  float3 L = normalize(I.yzw), R = normalize(A.xyz); float hf = max(A.w, 0.1);
  float3 Up = cross(L, R) * ((hsFl & 8) ? -1.0 : 1.0);            // (27/10 f) bit 8: la vista es un reflejo, el producto cruz sale al reves
  float front = v2 ? max(G.x, 0.1) : hf, back = v2 ? max(G.y, 0.1) : hf, range = front + back;
  float slotPx = v2 ? max(G.z, 256.0) : 1024.0, atlasTx = 0.5 / slotPx;   // un texel del atlas en uv
  float uvPerM = 0.25 / hf;                                        // la caja (2 hf metros) ocupa medio atlas
  bool rev = (hsFl & 1) != 0;
  // pendiente del receptor en la caja: metros de profundidad por metro en x / y (Isidoro 2006). Tela, piso y piel del cuerpo; en la
  // cara no (faceW = 1: queda como siempre)
  float2 gR = 0.0;
  {
    float3 a = float3(dot(dPx, R), dot(dPx, Up), dot(dPx, -L)), b = float3(dot(dPy, R), dot(dPy, Up), dot(dPy, -L));
    float det = a.x * b.y - a.y * b.x;
    if (abs(det) > 1e-12) gR = clamp(float2(a.z * b.y - b.z * a.y, b.z * a.x - a.z * b.x) / det, -4.0, 4.0);
    if (kind == 0) gR *= 1.0 - faceW;
  }
  float soft = max(U.z, 0.0);
  float slope = 0.5 + 1.5 * (1.0 - saturate(nDotL));
  // sesgo en METROS (antes en fracciones de una caja de 1.8 m: w309 x 1.76 mm). Tela: + 2 cm: la ropa que se ve esta simulada
  // (cloth-mod) y la de la pasada de sombras no, pueden estar a mas de 1 cm una de otra y la camiseta se manchaba sola. La sombra
  // del brazo sobre el torso o del menton sobre el pecho (a mas de 2 cm) no cambia
  // (24/12 vcc50i, Agustin: "las sombras bajo la remera que no estan") con la fila 883 activa la prenda del atlas es la MISMA que se ve (la DLL la
  // repite desde el G-buffer con la tela simulada): el margen baja de 2 cm a y882 mm (0 = 8) y el ruedo da sombra sobre el short
  float4 K2 = IniParams.Load(int2(882, 0));
  float kitB = lerp(0.020, (K2.y > 0.0 ? clamp(K2.y, 1.0, 20.0) : 8.0) * 0.001, saturate(IniParams.Load(int2(883, 0)).x));
  bool kitDbg = kind == 1 && K2.w > 0.5;                           // vista de prueba: damero donde la sombra es nueva (con 2 cm no estaba)
  float biasM = max(U.w, 0.0) * 0.00176 * slope + (kind == 1 ? kitB : 0.0);
  float rot = 6.2831853 * frac(52.9829189 * frac(dot(Pv.xy * 731.0 + Pv.z * 113.0, float2(0.06711056, 0.00583715))) + IniParams.Load(int2(155, 0)).y * 0.618034);
  // (28/12 tc7k1c, Agustin: "los parpadeso son de la sombra propia de cabeza") el disco de lecturas giraba distinto en cada pixel Y en cada cuadro
  // (contador 155 y): la penumbra de la nariz, el menton y el cuello cambiaba de un cuadro al otro y la nitidez lo agrandaba. y894: 0 = como antes,
  // 1 = el mismo disco siempre (sin ruido en el tiempo ni por pixel), 2 = lo mismo con 32 lecturas (penumbra mas lisa, cuesta mas)
  const bool hsQuiet = PS894.y > 0.5, hsFine = PS894.y > 1.5;
  if (hsQuiet) rot = 0.0;
  float2 cs = float2(cos(rot), sin(rot));
  float searchM = kind == 0 ? lerp(0.05, 0.03, faceW) : 0.05;                         // radio de busqueda del oclusor = radio maximo del filtro
  // (08/12 vn3y3i, prueba automatica de Agustin 07:00 ARG: en "sombra del sol que llega" la cara de Messi sale toda blanca: nariz, cejas y
  // pelo no proyectaban nada; con el SSS apagado la imagen cambiaba < 1 %) SOMBRA PROPIA DE LA CARA FISICA. Las reglas de la cara (penumbra
  // de 1.2 cm en lo pegado, 25-45 % de luz que pasa, fuerza y309) se pusieron el 28-29/11 porque la sombra salia negra y dura: hacian a mano
  // lo que hace la piel. Desde piel v5 el SSS en pantalla (pes_sss_real, perfil medido de 6 capas) difunde la luz del borde de la sombra de
  // verdad (rojo hasta ~2-3 mm, verde y azul menos de 1 mm): sumar las dos cosas borraba la sombra. Con v5: sombra entera, penumbra
  // fisica del sol (la misma de la tela, apenas mas ancha por el texel del atlas) y el borde blando y rojizo lo pone el SSS.
  // z523 0 = fisica (fila vacia), 1 = como antes
  bool facePhys = kind == 0 && IniParams.Load(int2(523, 0)).z < 0.5 && (all(IniParams.Load(int2(616, 0)) == 0.0) || IniParams.Load(int2(616, 0)).x > 0.5);
  float vis = 1.0;
  [unroll] for (int i = 0; i < 4; i++) {
    if (i >= n || (!v2 && i >= 3)) break;
    float4 C = IniParams.Load(int2(PES_HS_CEN(i), 0));
    float3 d = Pv - C.xyz;
    float x = dot(d, R) / hf, y = dot(d, Up) / hf, zM = dot(d, -L), z = (zM + front) / range;
    if (abs(x) > 1.0 || abs(y) > 1.0 || z < 0.0 || z > 1.0) continue;
    g_pesHsDbg = max(g_pesHsDbg, 1.0);
    float2 q = float2(i & 1, i >> 1) * 0.5;
    float2 uv = float2((x * 0.5 + 0.5) * 0.5, (0.5 - y * 0.5) * 0.5) + q;
    float2 lo = q + atlasTx, hi = q + 0.5 - atlasTx;               // sin salir del cuadro de esta caja
    // 0) la caja tiene algo dibujado? (9 muestras: el centro, 4 a 20 cm y 4 a 42 cm: de pie, agachado o tirado). Vacia = el jugador no entro en la cascada repetida
    float sC = 1.0;
    { float2 uc = q + 0.25;
      [unroll] for (int c9 = 0; c9 < 9; c9++) {
        float2 o9 = c9 == 0 ? float2(0, 0) : (c9 < 5 ? 0.14 * float2((c9 & 1) ? 1.0 : -1.0, (c9 & 2) ? 1.0 : -1.0) : 0.42 * float2(c9 == 5 ? 1.0 : (c9 == 6 ? -1.0 : 0.0), c9 == 7 ? 1.0 : (c9 == 8 ? -1.0 : 0.0)));
        float s9 = PESHeadShadow.SampleLevel(smp, uc + o9 * uvPerM, 0); if (rev) s9 = 1.0 - s9; sC = min(sC, s9); } }
    if (sC > 0.9999) continue;
    g_pesHsDbg = max(g_pesHsDbg, 2.0);
    // 1) oclusor medio y el mas cercano al sol en el disco de busqueda
    float bSum = 0.0, bN = 0.0, sMin = 1.0;
    [unroll] for (int b8 = 0; b8 < 8; b8++) {
      float2 o = kPesHsPD[b8 * 2]; o = float2(o.x * cs.x - o.y * cs.y, o.x * cs.y + o.y * cs.x) * searchM;
      float s = PESHeadShadow.SampleLevel(smp, clamp(uv + float2(o.x, -o.y) * uvPerM, lo, hi), 0);
      if (rev) s = 1.0 - s;
      float sM = s * range - front;                                // metros desde el centro de la caja, hacia atras
      sMin = min(sMin, sM);
      float zR = zM + clamp(dot(gR, o), -0.12, 0.12);
      if (sM + biasM < zR) { bSum += sM; bN += 1.0; }
    }
    // un personaje que no esta en el atlas (ni el ni nada delante suyo): esta caja no sabe nada de el
    if (kind != 2) {
      float s0 = PESHeadShadow.SampleLevel(smp, clamp(uv, lo, hi), 0); if (rev) s0 = 1.0 - s0;
      if (min(sMin, s0 * range - front) > zM + 0.25) continue;
    }
    g_pesHsDbg = 3.0;
    float lit = 1.0, lit2 = 0.0;
    if (bN > 0.0) {
      float dBlk = max(zM - bSum / bN, 0.0);                       // metros entre el receptor y lo que lo tapa
      float rM, nearF = 0.0, farF = 0.0;
      if (kind == 0) {
        // (28/11 ru34vc r) rasgo pegado (nariz sobre el labio, ceja sobre el parpado): penumbra mas ancha y sin sombra plena
        nearF = 1.0 - smoothstep(0.02, 0.06, dBlk);
        rM = clamp(soft * (0.006 + 0.06 * dBlk), 0.004 + max(0.008 * nearF, 0.004 * (1.0 - smoothstep(0.06, 0.20, dBlk))), 0.03);
        farF = 1.0 - smoothstep(0.06, 0.20, dBlk);
        // piel del cuerpo (brazos, piernas): penumbra fisica como la tela, apenas mas blanda en el contacto (la luz se difunde en la piel)
        rM = lerp(clamp(penK * (0.003 + penS * dBlk), 0.003, searchM), rM, faceW);
        if (facePhys) { rM = clamp(penK * (0.002 + penS * dBlk), 0.0025, searchM); nearF = 0.0; farF = 0.0; }   // (08/12) sin luz que pasa: la pone el SSS
      } else {
        // penumbra fisica del sol (0.53 grados = 0.9 cm por metro) con algo de bruma: dura en el contacto, abierta lejos
        rM = clamp(penK * (0.0015 + penS * dBlk), 0.002, searchM);
      }
      lit = 0.0;
      [unroll] for (int k = 0; k < 16; k++) {
        float2 o = kPesHsPD[k]; o = float2(o.x * cs.x - o.y * cs.y, o.x * cs.y + o.y * cs.x) * rM;
        float s = PESHeadShadow.SampleLevel(smp, clamp(uv + float2(o.x, -o.y) * uvPerM, lo, hi), 0);
        if (rev) s = 1.0 - s;
        float zR = zM + clamp(dot(gR, o), -0.12, 0.12);
        lit += (s * range - front + biasM > zR) ? 1.0 : 0.0;
        if (kitDbg) lit2 += (s * range - front + biasM + 0.020 - kitB > zR) ? 1.0 : 0.0;
      }
      if (hsFine) {                                               // segundo disco: el mismo girado 97 grados y a 0.75 del radio
        [unroll] for (int k2 = 0; k2 < 16; k2++) {
          float2 o = kPesHsPD[k2]; o = float2(o.x * -0.1219 - o.y * 0.9925, o.x * 0.9925 + o.y * -0.1219) * (0.75 * rM);
          float s = PESHeadShadow.SampleLevel(smp, clamp(uv + float2(o.x, -o.y) * uvPerM, lo, hi), 0);
          if (rev) s = 1.0 - s;
          float zR = zM + clamp(dot(gR, o), -0.12, 0.12);
          lit += (s * range - front + biasM > zR) ? 1.0 : 0.0;
          if (kitDbg) lit2 += (s * range - front + biasM + 0.020 - kitB > zR) ? 1.0 : 0.0;
        }
        lit *= 0.5; lit2 *= 0.5;
      }
      lit /= 16.0;
      // (29/11 ru34vc u) solo piel y pelo: la sombra de la propia cabeza deja pasar luz (se difunde bajo la piel, el pelo es ralo)
      if (kind == 0) lit = lerp(lit, 1.0, faceW * max(0.45 * nearF, 0.25 * farF));
      // (13/12 tc7k1c) linea dura en la frente y el costado de la nariz: en el terminador (N.L cerca de 0) lo que tapa es la propia piel a pocos mm;
      // ahi la caida la da la curva de la piel (luz que se dispersa), no un corte de sombra. w626 = 1 vuelve al corte.
      if (facePhys && IniParams.Load(int2(626, 0)).w < 0.5) lit = lerp(lit, 1.0, (1.0 - smoothstep(0.004, 0.020, dBlk)) * (1.0 - smoothstep(0.05, 0.30, nDotL)));
      // (15/12 tc7k1c, Agustin: "el uniforme como tiene pocos poligonos las sombras se ven mal") SOMBRA DEL KIT EN TRIANGULOS: la luz usa la
      // normal suave de la tela, pero la sombra sale de la malla plana; en el terminador (N.L cerca de 0) cada triangulo de la camiseta que
      // mira apenas de espaldas al sol se tapa a si mismo y la sombra sale con la forma de los poligonos ("shadow terminator", Hanika 2021).
      // Lo que tapa a menos de 3-5 cm en esa franja es la propia tela del mismo pliegue: ahi la caida la da la normal suave (N.L), no un
      // corte. La manga sobre el brazo, el brazo sobre el torso o el menton sobre el pecho (mas de 5 cm) no cambian. w626 = 1 vuelve al corte.
      if (kind == 1 && IniParams.Load(int2(626, 0)).w < 0.5) lit = lerp(lit, 1.0, (1.0 - smoothstep(0.030, 0.050, dBlk)) * (1.0 - smoothstep(0.08, 0.40, nDotL)));
      if (kitDbg && lit2 / 16.0 - lit > 0.2) lit = ((frac(Pv.x * 40.0) < 0.5) != (frac(Pv.y * 40.0) < 0.5)) ? 0.0 : 1.0;
    }
    // (13/12 hilo cejas, Agustin: "las cejas con hebras no tienen translucidez") la luz que CRUZA los pelos de la ceja: exp(-densidad del
    // mapa de opacidad). La piel de abajo recibe toda la atenuacion; una hebra (delante de la piel del atlas, que ya no tiene hebras)
    // la mitad: en promedio la mitad de los pelos estan encima de ella. 5 lecturas en un disco de 2 mm (borde blando de la fibra)
    if (kind == 0) {
      float s0d = PESHeadShadow.SampleLevel(smp, clamp(uv, lo, hi), 0); if (rev) s0d = 1.0 - s0d;
      float kD = (zM < s0d * range - front - 0.0015) ? 0.5 : 1.0;
      float dD = 0.0;
      [unroll] for (int kd = 0; kd < 5; kd++) {
        float2 o = kd == 0 ? float2(0, 0) : kPesHsPD[kd * 3]; o = float2(o.x * cs.x - o.y * cs.y, o.x * cs.y + o.y * cs.x) * 0.002;
        dD += PESHeadDOM.SampleLevel(smp, clamp(uv + float2(o.x, -o.y) * uvPerM, lo, hi), 0);
      }
      lit *= exp(-max(dD * 0.2, 0.0) * kD);
    }
    // fundido del borde: cajas de cabeza 60-100 % del medio lado (como siempre); cajas de cuerpo 88-100 % y 30 cm antes del fondo
    float m = max(abs(x), abs(y));
    float edge = v2 ? (1.0 - saturate((m - 0.88) / 0.12)) * saturate((1.0 - z) * range / 0.3) : 1.0 - saturate((m - 0.6) / 0.4);
    vis = min(vis, lerp(1.0, lit, edge));
    inBox = max(inBox, edge);
  }
  return kind == 0 ? lerp(1.0, vis, facePhys ? 1.0 : lerp(1.0, saturate(U.y), faceW)) : vis;
}
// (02/11) vis = visibilidad del atlas; inBox = 1 dentro de la caja de alguna cabeza (con el fundido del borde)
float PESHeadShadowAt2(float3 Pv, float nDotL, SamplerState smp, out float inBox) { return PESCharShadowCore(Pv, nDotL, smp, 0, PESCharFaceW(Pv), 0.0, 0.0, inBox); }
float PESHeadShadowAt(float3 Pv, float nDotL, SamplerState smp) { float ib; return PESHeadShadowAt2(Pv, nDotL, smp, ib); }
// sombra final del sol (rgb) a partir de la del mapa del estadio: fuera de la caja mapa x atlas, dentro solo el atlas.
// Queda para las pasadas sin filtro propio (1f62, 230d); las otras cinco usan PESCharShadowEarly
float3 PESHeadShadowMix(float3 mapShadow, float3 Pv, float nDotL, SamplerState smp) {
  float ib; float v = PESHeadShadowAt2(Pv, nDotL, smp, ib);
  // (03/12) "dentro de la caja manda el atlas" solo cerca de la cabeza; en el resto de la caja de cuerpo entero, mapa x atlas
  float k = ib * saturate(IniParams.Load(int2(309, 0)).y) * PESCharFaceW(Pv);
  return lerp(mapShadow * v, v.xxx, k);
}
// (03/12) refina la sombra DINAMICA del juego (xMap = visibilidad del shadow map ya filtrada, antes del cuadrado del juego, de las
// nubes, del techo y de la mascara). El juego eleva esa visibilidad al cuadrado: aca se devuelve la raiz de la visibilidad final
// buscada. blkM = metros hasta el oclusor mas lejano que vio el filtro del mapa (-1 = no se sabe): si esta mas alla del frente de la
// caja (otra cascada, algo fuera del atlas) manda el minimo de los dos. keepK = cuanto de la sombra de contacto se descarta despues
// (piel y pelo, como hacia la mezcla vieja)
float PESCharShadowEarly(float xMap, float3 Pv, float nDotL, SamplerState smp, int kind, float blkM, float3 dPx, float3 dPy, out float keepK) {
  keepK = 0.0;
  float4 U = IniParams.Load(int2(309, 0));
  // (03/12 b) diagnostico: franjas de 25 cm de profundidad en todo lo que NO usa una caja (prueba que el modo llega al shader)
  bool hsDbg = IniParams.Load(int2(614, 0)).x > 0.5;
  float hsBand = hsDbg ? (frac(Pv.z * 2.0) < 0.5 ? 0.80 : 1.0) : 1.0;
  if (U.x < 0.5 || IniParams.Load(int2(310, 0)).x < 0.5) return xMap * hsBand;
  // (31/12 tc7k1c, Agustin: "seguir implementando opciones del direct x 12 ... mejorar las sombras") SOMBRA PROPIA CON RAYOS: el 30/12 se midio que
  // el parpadeo de la cara viene de este atlas (cuerpo y ropa mal ubicados, cambian cada cuadro) y que los rayos del puente DX12 (fila 800) ya dan la
  // sombra de un personaje sobre si mismo sin depender de el. x912 = 1: donde los rayos CUBREN a este pixel (g_pesRtCov, lo pone la pasada del sol con
  // PESRtCover antes de llamar aca) el atlas no se aplica. Pixel por pixel: el jugador que no entro en la escena de rayos, el cuadro sin trazado, el corte
  // de camara y el jugador lejano se quedan con el atlas, nunca sin sombra. El pelo no esta en los rayos: su sombra fina la sigue dando pes_hairdom
  const float rtc = g_pesRtCov;
  if (rtc > 0.995) return xMap * hsBand;
  float4 V2 = IniParams.Load(int2(559, 0)); bool v2e = all(V2 == 0.0);
  float4 G = IniParams.Load(int2(560, 0));
  bool fine = (v2e || V2.x > 0.5) && G.w > 1.5;                    // reglas de tela / piso: solo con las cajas de cuerpo entero
  if (!fine) kind = 0;
  else if (kind == 2 && !v2e && V2.w < 0.5) return xMap;           // w559 = 0: el piso se queda con la sombra del mapa
  float fW = (kind == 0 && fine) ? PESCharFaceW(Pv) : 1.0;
  float ib; float v = PESCharShadowCore(Pv, nDotL, smp, kind, fW, dPx, dPy, ib);
  if (hsDbg) {                                                     // (03/12) diagnostico (ver arriba)
    if (g_pesHsDbg > 2.5) {                                        // usa el atlas: damero de 2 cm; rayas diagonales si manda el oclusor lejano del mapa (farK)
      float frD = G.w > 1.5 ? max(G.x, 0.1) : max(IniParams.Load(int2(316, 0)).w, 0.1);
      bool farD = blkM > 0.0 && (blkM - frD) / 0.5 > 0.5;
      bool cel = farD ? (frac((Pv.x + Pv.y) * 25.0) < 0.5) : ((frac(Pv.x * 25.0) < 0.5) != (frac(Pv.y * 25.0) < 0.5));
      return sqrt(saturate(v)) * (cel ? 0.6 : 1.0);
    }
    if (g_pesHsDbg > 1.5) return frac(Pv.x * 12.5) < 0.5 ? 0.0 : 1.0;   // el atlas no tiene a este receptor: rayas verticales de 8 cm
    if (g_pesHsDbg > 0.5) return frac(Pv.y * 12.5) < 0.5 ? 0.0 : 1.0;   // cuadro del atlas vacio: rayas horizontales de 8 cm
    return xMap * hsBand;                                          // fuera de toda caja: franjas de profundidad
  }
  float m2 = xMap * xMap;
  float front = G.w > 1.5 ? max(G.x, 0.1) : max(IniParams.Load(int2(316, 0)).w, 0.1);
  float farK = blkM > 0.0 ? saturate((blkM - front) / 0.5) : 0.0;
  g_pesTsmSun = lerp(1.0, m2, farK);
  float k = kind == 0 ? ib * lerp(1.0, saturate(U.y), fW) : ib;
  // (15/12 tc7k1c, prueba tema_sombras 15/12 de Agustin: "la sombra propia de la cabeza no hace nada") con la tarjeta prendida el pelo y la
  // barba quedaban MAS CLAROS que apagada: dentro de la caja se descartaba entera la sombra de contacto de la piel y el pelo (keepK) y el
  // atlas, aunque no viera ese detalle fino (nariz sobre la mejilla, mechon sobre la frente), la reemplazaba por luz. Ahora la de contacto se
  // descarta solo donde el atlas YA da sombra (para no oscurecer dos veces); donde el atlas ve sol, el detalle de contacto se queda
  keepK = kind == 0 ? fW * k * (1.0 - saturate(v)) * (1.0 - rtc) : 0.0;
  return lerp(sqrt(saturate(lerp(m2 * v, lerp(v, min(v, m2), farK), k))), xMap, rtc);
}
#endif
