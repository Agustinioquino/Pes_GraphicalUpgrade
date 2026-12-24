// PES21 FX (12/12 tc7k1c) - LUZ DEL SOL QUE CRUZA LA PIEL, MEDIDA EN EL MODELO (mapa del sol por personaje, t30).
// Agustin (12/12, con 16 capturas y dos pruebas automaticas de tema SSS): "falla en la contraluz, en la translucidez", "que mida
// correctamente el grosor de la piel para el sss", "hace que la dispersion reaccione a la luz y a la camara", "aprovecha las
// propiedades del modelo, los lados de los vertices y demas para calcular mejor".
//
// QUE HABIA: un solo grosor por pixel (9 lecturas del atlas PROMEDIADAS, cada una recortada) -> una transmitancia -> y encima
// mascaras a mano (zona pintada como fina, de espaldas al sol, filo del borde). El promedio mezclaba lecturas que caian fuera de la
// silueta (grosor 0) con las de adentro: manchas naranjas de borde duro en la punta de la nariz, la aleta y el lagrimal, y la oreja
// casi no se encendia (medido en la prueba del 12/12 con el sol detras: solo una mancha en la punta de la nariz).
//
// QUE HACE ESTO (mapas de sombra translucidos, Dachsbacher y Stamminger 2003, con el perfil de piel de d'Eon y Luebke 2007):
// el atlas es la malla del jugador vista DESDE EL SOL: cada texel (1.17 mm) es un punto de piel que SI recibe el sol, con su
// profundidad real. Para el punto que se esta pintando (del lado de la sombra) se leen 19 puntos de ese lado iluminado alrededor
// suyo y, para CADA UNO, la distancia real a traves de la carne hasta aca. Cada lectura aporta lo que dice el perfil de difusion de
// la piel a esa distancia (las tres capas anchas de la dermis: 0.75, 1.4 y 2.7 mm, mas una cola de tejido profundo de 5 mm que es
// la que enciende una oreja entera). Sale solo, sin mascaras:
//   - una lamina fina (oreja, aleta de la nariz, dedos, borde del labio) deja pasar luz segun su grosor en cada punto: 2 mm 38 % del
//     rojo, 3 mm 21 %, 5 mm 9 %, 12 mm menos de 1 %; la mejilla, la frente y el cuello (2 cm o mas) nada;
//   - una superficie ancha pasando el borde de la sombra propia no se enciende (simulado: esfera de 8 cm, 0.05 % a 1 mm del borde):
//     se van las manchas naranjas;
//   - lo que cae fuera de la silueta no cuenta como "grosor cero": simplemente no hay piel iluminada ahi.
// Reacciona a la LUZ (el atlas se dibuja con la direccion real del sol, tambien con el sol libre cuando las sombras lo siguen) y a la
// CAMARA: la luz que cruza poca carne sigue hacia adelante (Henyey-Greenstein, g = 0.35 x z95): mirando hacia el sol se ve 1.7 veces
// mas que de costado y 3 veces mas que con el sol a la espalda.
// Solo en piel que le da la espalda al sol: la piel de frente al sol que esta a la sombra de otra cosa (bajo el pelo, la ceja, la
// nariz) recibe la luz de al lado por la dispersion en pantalla (pes_sss_real), no de aca.
// Parpados y labios de la cara (translucidez <= 0.15 que deja 5ce3: detras estan el ojo y los dientes, que el atlas no ve) quedan
// afuera, como antes. Si lo que tapa el sol esta lejos (techo, tribuna: g_pesTsmSun de pes_headshadow) el lado "iluminado" tampoco
// recibe sol y no pasa nada.
// Controles: z64 fuerza (1 = fisica), z34 color, z95 cuanto sigue hacia adelante, z618 = 1 vuelve al metodo anterior (para comparar).
// (14/12 q6o44g) z645 = 1: sin la correccion de motas del borde de la sombra (ver en el bucle de lecturas).
// Necesita antes: pes_common.hlsli, pes_headshadow.hlsli (PESHeadShadow, PESCharFaceW, g_pesTsmSun) y pes_skinthick.hlsli.
#ifndef PES_SKINTSM_HLSLI
#define PES_SKINTSM_HLSLI
// (22/12 tc7k1c) fila del centro de cada caja: 317, 811, 812, 561. Antes 317 + i: con dos o mas cajas la DLL pisaba 318 (ojos) y 319 (luz de prueba)
#ifndef PES_HS_CEN
#define PES_HS_CEN(i) ((i) == 0 ? 317 : (i) == 3 ? 561 : 810 + (i))
#endif
#include "pes_skin5.hlsli"

// REGLA de la boca (Agustin 02/11): el interior de la boca no cambia. La DLL pone en t43 la mascara del interior de la boca (mouthmask.cpp:
// profundidad del dibujo de la boca; hooks.cpp la da a las 5 pasadas del sol desde el 12/12). Sin la mascara (DLL anterior, x374 = 0) o
// donde marca boca visible, queda la contraluz de antes, identica. Necesita g_DepthTexture declarada antes de incluir
Texture2D<float> pesTsmMouth : register(t43);
bool PesTsmMouthPx(float2 pos) {
  uint mmW = 0, mmH = 0; pesTsmMouth.GetDimensions(mmW, mmH);
  if (mmW == 0) return true;
  uint2 mmP = min((uint2)pos, uint2(mmW - 1, mmH - 1));
  float mmZ = pesTsmMouth.Load(int3(mmP, 0)), mmD = g_DepthTexture.Load(int3(mmP, 0)).x;
  return mmZ > 0.0 && abs(mmZ - mmD) <= 1e-6 + 2e-4 * abs(mmD);
}
bool PesTsmOn() { return PesSkinV5() && IniParams.Load(int2(618, 0)).z < 0.5 && IniParams.Load(int2(560, 0)).w > 1.5; }

// las cuatro capas: desvio en METROS, peso por color (las tres primeras son las capas 4, 5 y 6 del perfil medido; la cuarta es la
// cola de tejido profundo, de ajuste propio: la suma de gaussianas medida se corta a ~8 mm y una oreja de 4 mm quedaba en 3 %)
static const float  kTsS[4] = { 0.00075299, 0.00141067, 0.00272213, 0.0050 };
static const float3 kTsW[4] = { float3(0.113, 0.007, 0.007), float3(0.358, 0.004, 0.000), float3(0.078, 0.000, 0.000), float3(0.100, 0.012, 0.000) };
static const float  kTsN[4] = { 2.0, 5.0, 6.0, 6.0 };
// 19 lecturas: de que capa es cada una y a cuantos desvios cae (cuantiles de la gaussiana en el plano del sol)
static const int   kTsG[19] = { 0, 0,  1, 1, 1, 1, 1,  2, 2, 2, 2, 2, 2,  3, 3, 3, 3, 3, 3 };
static const float kTsQ[19] = { 0.7585, 1.6651,  0.4590, 0.8446, 1.1774, 1.5518, 2.1460,
                                0.4172, 0.7585, 1.0383, 1.3232, 1.6651, 2.2293,  0.4172, 0.7585, 1.0383, 1.3232, 1.6651, 2.2293 };

// Pv = posicion en la vista del atlas (la misma que recibe PESSkinThickAtlas); nl = N.L de la piel; cVL = dot(V, -L) (1 = mirando
// hacia el sol); thin = translucidez del G-buffer x 1.6. Devuelve, por color, que fraccion de la luz del sol sale por este punto
// despues de cruzar la piel (se multiplica por el color del sol y despues por la textura, como la contraluz de antes)
float3 PESSkinSunScatter(float3 Pv, SamplerState smp, float nl, float cVL, float thin) {
  float4 U = IniParams.Load(int2(309, 0));
  float4 I = IniParams.Load(int2(310, 0));
  int n = (int)(I.x + 0.5);
  float4 G = IniParams.Load(int2(560, 0));
  if (U.x < 0.5 || n <= 0 || G.w < 1.5) return 0.0;
  float kBack = smoothstep(0.15, -0.05, nl);          // solo la piel de espaldas al sol
  if (kBack <= 0.0) return 0.0;
  float faceW = PESCharFaceW(Pv);                      // 1 cerca de una cabeza (ahi valen las zonas de parpados y labios)
  // (13/12) el grosor lo mide el modelo: en la cara 5ce3 deja par el valor de translucidez donde el atlas ve todo lo que hay detras y
  // impar en parpados y labios (ojo y dientes fuera del atlas). Par = cruza segun el grosor medido, sin importar el TRM; impar = como antes
  float zF = smoothstep(0.24, 0.32, thin);
  { float4 Q625 = IniParams.Load(int2(625, 0));
    if (thin < 0.999 && (all(Q625 == 0.0) || Q625.y < 0.5) && ((uint)(thin * (63.0 / 1.6) + 0.5) & 1u) == 0u) zF = 1.0; }
  float zone = lerp(1.0, zF, faceW);
  if (zone <= 0.0) return 0.0;
  float4 A = IniParams.Load(int2(316, 0));
  int hsFl = (int)(IniParams.Load(int2(317, 0)).w + 0.5);
  Pv.x *= (hsFl & 2) ? -1.0 : 1.0; Pv.y *= (hsFl & 4) ? -1.0 : 1.0;
  Pv = PesHsPoint(Pv);
  float3 L = normalize(I.yzw), R = normalize(A.xyz); float hf = max(A.w, 0.1);
  float3 Up = cross(L, R) * ((hsFl & 8) ? -1.0 : 1.0);
  bool rev = (hsFl & 1) != 0;
  float front = max(G.x, 0.1), range = front + max(G.y, 0.1);
  float atlasTx = 0.5 / max(G.z, 256.0);
  float uvPerM = 0.25 / hf;
  // la caja de mas peso, como PESSkinThickAtlas
  float best = 0.0, zM0 = 0.0; float2 uv0 = 0.0, q0 = 0.0;
  [unroll] for (int i = 0; i < 4; i++) {
    if (i >= n) break;
    float3 d = Pv - IniParams.Load(int2(PES_HS_CEN(i), 0)).xyz;
    float x = dot(d, R) / hf, y = dot(d, Up) / hf, zM = dot(d, -L), z = (zM + front) / range;
    if (abs(x) > 1.0 || abs(y) > 1.0 || z < 0.0 || z > 1.0) continue;
    float e = 1.0 - saturate((max(abs(x), abs(y)) - 0.88) / 0.12);
    if (e > best) { best = e; q0 = float2(i & 1, i >> 1) * 0.5; uv0 = float2((x * 0.5 + 0.5) * 0.5, (0.5 - y * 0.5) * 0.5) + q0; zM0 = zM; }
  }
  if (best <= 0.0) return 0.0;
  float2 lo = q0 + atlasTx, hi = q0 + 0.5 - atlasTx;
  float rot = 6.2831853 * frac(52.9829189 * frac(dot(Pv.xy * 731.0 + Pv.z * 113.0, float2(0.06711056, 0.00583715))) + IniParams.Load(int2(155, 0)).y * 0.618034);
  float3 M = 0.0;
  bool fixT = IniParams.Load(int2(645, 0)).z < 0.5;                    // z645 = 1: la cuenta de antes (para comparar)
  float txU = 2.0 * atlasTx, texM = txU / uvPerM;                      // un texel del atlas, en uv y en metros
  [unroll] for (int j = 0; j < 19; j++) {
    int g = kTsG[j];
    float a = rot + j * 2.3999632;
    float2 o = float2(cos(a), sin(a)) * (kTsQ[j] * kTsS[g]);          // metros en el plano de la caja (derecha, arriba)
    float2 uvT = uv0 + float2(o.x, -o.y) * uvPerM;
    if (any(uvT < lo) || any(uvT > hi)) continue;                      // fuera del cuadro de esta caja
    float s = PESHeadShadow.SampleLevel(smp, uvT, 0);
    if (rev) s = 1.0 - s;
    if (s > 0.9999) continue;                                          // ahi el sol no toca nada: no hay piel iluminada
    // distancia a lo largo del sol entre ese punto iluminado y este (medio milimetro de holgura: la malla de la pasada de sombras)
    float dz = max(abs(zM0 - (s * range - front)) - 0.0005, 0.0);
    // la lectura ya se eligio con la gaussiana de su capa en el plano del sol: solo falta lo que pesa la profundidad
    float var = kTsS[g] * kTsS[g], wE = 1.0;
    if (fixT) {
      // (14/12 q6o44g, Agustin: "la idea es que no se vean esas motas rojas") MOTAS ROJAS EN EL BORDE DE LA SOMBRA PROPIA (mejilla, sien,
      // cuello con el sol de atras al costado; vistas en la copia en CPU de esta cuenta, tools/pelo/hebras_modelo/prev3.py). Un texel
      // del atlas (1.17 mm) sobre piel que el sol roza cubre centimetros de profundidad pero guarda UNA sola: la lectura acertaba o
      // erraba la profundidad de este punto de a saltos de un texel = motas a pleno rojo cada ~1 cm de piel. Dos cambios por lectura:
      // 1) reparte su luz en la profundidad que cubre su texel (dzT, diferencia con el vecino del lado mas suave para no confundir un
      //    borde de silueta con una pendiente): gaussiana ensanchada con la misma energia (varianza + dzT^2 / 12);
      // 2) la piel que el sol apenas roza (menos de ~25 grados) no cuenta como entrada: ese borde ya lo hace la dispersion en
      //    pantalla (pes_sss_real) y aca se sumaba dos veces. Orejas, aletas y dedos (el sol les pega de lleno por detras) no cambian.
      float sxp = PESHeadShadow.SampleLevel(smp, clamp(uvT + float2(txU, 0.0), lo, hi), 0), sxm = PESHeadShadow.SampleLevel(smp, clamp(uvT - float2(txU, 0.0), lo, hi), 0);
      float syp = PESHeadShadow.SampleLevel(smp, clamp(uvT + float2(0.0, txU), lo, hi), 0), sym = PESHeadShadow.SampleLevel(smp, clamp(uvT - float2(0.0, txU), lo, hi), 0);
      if (rev) { sxp = 1.0 - sxp; sxm = 1.0 - sxm; syp = 1.0 - syp; sym = 1.0 - sym; }
      float dxT = min(sxp > 0.9999 ? 1e3 : abs(sxp - s), sxm > 0.9999 ? 1e3 : abs(sxm - s));
      float dyT = min(syp > 0.9999 ? 1e3 : abs(syp - s), sym > 0.9999 ? 1e3 : abs(sym - s));
      if (dxT > 100.0) dxT = 0.0;
      if (dyT > 100.0) dyT = 0.0;
      float dzT = length(float2(dxT, dyT)) * range;                    // metros de profundidad que cubre este texel
      float v2 = var + dzT * dzT / 12.0;
      wE = sqrt(var / v2) * smoothstep(0.12, 0.45, texM / sqrt(texM * texM + dzT * dzT));
      var = v2;
    }
    M += kTsW[g] * (exp(-dz * dz / (2.0 * var)) / kTsN[g] * wE);
  }
  // hacia adelante: lo que cruza poca carne sale mas hacia donde iba
  float gF = 0.35 * saturate(IniParams.Load(int2(95, 0)).z);
  float hg = (1.0 - gF * gF) / pow(max(1.0 + gF * gF - 2.0 * gF * clamp(cVL, -1.0, 1.0), 1e-4), 1.5);
  float kS = clamp(IniParams.Load(int2(64, 0)).z, 0.0, 2.5);
  return M * (kBack * zone * hg * kS);   // el fundido del borde de la caja lo pone quien llama (pesHsIn)
}
#endif
