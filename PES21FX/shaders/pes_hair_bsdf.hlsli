#ifndef PES_HAIR_BSDF_HLSLI
#define PES_HAIR_BSDF_HLSLI
#include "pes_hair41.hlsli"    // (24/12 q6o44g) la cuenta de la vista previa aprobada, ahora tambien en la luz del juego (fila 899.w)
#include "pes_hairdom.hlsli"   // (15/12 q6o44g) mapa de opacidad de 4 capas del pelo con hebras (t63, fila 721)
// PES21 FX (14/12, hilo "Mejorar el pelo real de las caras") - LUZ DEL SOL SOBRE EL PELO COMO FIBRAS. Agustin: "quiero que se vea como
// hair strand real que reaccione al sol como lo puede hacer el pelo real", "al ser 3d permitir que la luz lo atraviese como pelo
// real", "pensa en los materiales de los pelos, y su reaccion a la luz, mejorando el detalle".
// Como lo hacen Unreal (Hair shading model, Karis 2016), Frostbite y Decima: cada pixel de pelo es un manojo de cilindros con una
// DIRECCION (la guarda la DLL en t61, hairtan.cpp + pes_hairtan.hlsli) y la luz hace tres cosas (Marschner 2003):
//   R   = reflejo en la cuticula: blanco, angosto, corrido hacia la raiz. Es la banda de brillo que cruza los mechones.
//   TT  = la luz entra por un lado de la fibra y sale por el otro: se ve con el sol DETRAS, con el color del pelo (halo del contorno).
//   TRT = entra, rebota adentro y sale: segundo brillo, mas ancho, del color del pelo y corrido hacia la punta.
// + luz que se dispersa entre muchas fibras (la parte "difusa": mas en el pelo claro, casi nada en el negro)
// + sombra en VOLUMEN: la luz se apaga de a poco al entrar en el pelo (ley de Beer con el grosor real medido en el atlas de la cabeza,
//   t30) en vez de la sombra todo o nada de una tarjeta sobre otra; y lo mismo para la luz que lo atraviesa desde atras.
// El pigmento (t61.z) manda cuanto absorbe: el pelo negro casi no deja pasar luz, el rubio se enciende.
// Salidas en las unidades de la pasada del sol: dif va al buffer de luz difusa (la composicion lo multiplica por el color del pelo),
// spc al de brillo (blanco). Fila 638: x = 1 apaga (pelo como antes), y brillo (0 = 1), z luz que atraviesa (0 = 1).
// Fila 339 (contraluz del pelo, la de siempre): x fuerza, y densidad, z grosor maximo en cm, w on. Fila 645.w = 1: sin la translucidez real (14/12).
Texture2D<float4> g_PesHairStrand : register(t61);

// (19/12 q6o44g) milimetros por pixel en este punto del pelo (lo pone cada pasada del sol con PesHairPxSet; 0 = no se sabe = de cerca)
static float g_pesHairMmPx = 0.0;
void PesHairPxSet(float mm) { g_pesHairMmPx = mm; }

struct PesHairS { float3 T; float pig; float jit; bool ok; bool model; int cls; float cielo; };   // model: el pelo es de un modelo con hebras reales (lo marca la DLL, hairtan.cpp)

PesHairS PesHairStrandAt(float2 uvG, SamplerState sp)
{
  PesHairS h;
  float4 s = g_PesHairStrand.SampleLevel(sp, uvG, 0);
  bool on = IniParams.Load(int2(638, 0)).x < 0.5 && IniParams.Load(int2(639, 0)).x > 0.5;
  h.ok = on && s.w > 0.002;
  float2 e = s.xy * 2.0 - 1.0;
  float3 n = float3(e, 1.0 - abs(e.x) - abs(e.y));
  if (n.z < 0.0) n.xy = (1.0 - abs(e.yx)) * float2(e.x >= 0.0 ? 1.0 : -1.0, e.y >= 0.0 ? 1.0 : -1.0);
  h.T = normalize(float3(n.xy, -n.z) + float3(0, 1e-5, 0));   // la pasada de luz usa la vista con z al reves que el G-buffer (igual que la normal)
  h.pig = s.z;
  float wv = s.w * 255.0; h.model = wv > 128.5;
  h.jit = saturate((wv - (h.model ? 129.0 : 1.0)) / 126.0);
  // (24/12) clase del pelo y cuanto cielo le llega (byte de abajo de z, pes_hairtan.hlsli); -1 = sin dato. Se lee el pixel exacto: no se puede interpolar
  h.cls = -1; h.cielo = 1.0;
  [branch] if (h.model) {
    uint tw = 0, th = 0; g_PesHairStrand.GetDimensions(tw, th);
    float4 e0 = g_PesHairStrand.Load(int3(min((uint2)(saturate(uvG) * float2(tw, th)), uint2(tw - 1, th - 1)), 0));
    uint v = (uint)(e0.z * 65535.0 + 0.5), c = v & 255u;
    if (e0.w > 128.5 / 255.0 && c < 255u) { h.cls = (int)(c / 51u); h.cielo = (float)(c % 51u) / 50.0; h.pig = (float)(v >> 8) / 255.0; }
  }
  return h;
}

static const float PES_HB_PI = 3.14159265;
float PesHbG(float B, float th) { return exp(-0.5 * th * th / (B * B)) / (2.5066283 * B); }
float PesHbF(float c) { const float F0 = 0.04652; float m = 1.0 - saturate(c); float m2 = m * m; return F0 + (1.0 - F0) * m2 * m2 * m; }   // n = 1.55

// h = hebra (t61), N = normal del G-buffer, V = hacia la camara, L = hacia el sol, lightC = color del sol x exposicion.
// shadowAll = sombra final de la pasada (estadio + cabeza + contacto), shadowEng = solo la del shadow map del motor.
// trans = translucidez del G-buffer (trm del pelo: puntas y mechones finos), roughG = rugosidad del G-buffer.
// smThk = grosor medido con el shadow map del juego en metros (< 0 = no hay), maxThk = grosor maximo de pelo (m),
// atThk = grosor medido en el atlas de la cabeza en metros (< 0 = fuera del atlas).
// (21/12 q6o44g, Agustin: "sigue sin convencerme el brillo de la luz. las sombras. la luz absorbida") LUZ FISICA DEL PELO: la misma cuenta
// que mi vista previa (tools/pelo/hebras_modelo/prev4.py hair_light2, HMOD 4), sin los agregados a ojo de PesHairLight (halo de contorno,
// destellos por hebra, difusa de Kajiya, colores de melanina fijos):
// - ABSORCION de la melanina sacada del COLOR del pelo como PBRT (Chiang 2016, SigmaAFromReflectance con beta_n 0.3): cada paso por
//   adentro de una fibra absorbe exp(-sigma_a 2 cos gt / cos tt) (TT) y el doble (TRT).
// - R / TT / TRT de Marschner con la forma de Karis (Unreal), Fresnel con eta 1.55, lobulos corridos por las escamas de cada hebra.
// - SOMBRA EN VOLUMEN (Zinke 2008 simplificado): n = pelos cruzados hacia el sol (mapa de opacidad de 4 capas). Por los huecos llega
//   exp(-n) derecho; cruzando pelos llega exp(-n (1 - Tf)) por canal (Tf = lo que una fibra deja seguir hacia adelante), mas abierto.
// - Dispersion multiple de vuelta (el color del pelo) y HACIA ADELANTE a contraluz (mas capa de canto = mas pelos cruzados hacia la camara).
// - El tinte de la luz que cruza se baja a 0.45 (y 0.3 en la de vuelta): el color de la textura YA es el de la dispersion multiple; sin eso el
//   castano queda naranja (medido en la vista previa: con esto el menton da el mismo color que la foto de Messi 2026).
// C = color del pelo lineal x 2.2 (como la vista previa), visSk = sol sin la sombra propia del pelo, n = pelos cruzados hacia el sol.
// Salidas en las unidades de PesHairLight: difRel se multiplica por el color del pelo (la vista previa / 2.2), spcW va al brillo, ambC al ambiente.
// Fila 802: x = 2 la prende en el pelo de modelos con hebras (pasada propia y pelo grueso de las 5 pasadas del sol); x = 1 luz de antes.
bool PesHairPhysOn() { return IniParams.Load(int2(802, 0)).x > 1.5 && IniParams.Load(int2(645, 0)).w < 0.5; }
float3 PesHairPhysAlbedo(float pig)          // pelo grueso de las pasadas del sol: no tienen el color, solo el pigmento (t61.z): tono de Messi
{
  float lum = max(pig * pig, 0.004);
  float3 cH = float3(1.49, 0.876, 0.80), cB = float3(1.93, 0.77, 0.52);   // pelo de la cabeza / barba y cejas (medido en hair_parts_bsm), luminancia 1
  return saturate(2.2 * lum * lerp(cH, cB, saturate((pig - 0.095) / 0.085)));
}
// (21/12 q6o44g) fibra SUELTA (pelusa de la cara): sin la dispersion multiple de un peinado (back / fwdC: el color de la textura sale de
// muchos pelos juntos); queda solo lo de una fibra: reflejo (R), lo que la cruza (TT) y el reflejo interno (TRT). Lo prende pes_hairown.
static bool g_pesHbFibre = false;
// (21/12 noche q6o44g, Agustin: "basate en la tecnologia strand hair de fc27", "luz pasando entre mechones", "y con otros colores de
// pelo?") DISPERSION DOBLE de Zinke 2008 (la de Frostbite y Unreal) y COLOR POR MELANINA (Chiang 2016), igual que hair_light3 de la vista
// previa (prev4.py, tablas de doble_disp.py con escamas de 0.07):
// - absorcion = eumelanina + feomelanina; la cantidad sale del brillo del color de la hebra (las diferencias entre hebras) x 1.3 (calibrado
//   contra las fotos de Messi 2026 al sol y adentro: saturacion 0.37, pelo / piel 0.044); feomelanina / eumelanina 0 en el pelo y 0.25 en la barba (g_pesHbBeard).
// - lo que llega por los huecos: exp(-n) con los lobulos finos; lo que cruzo pelos (Poisson): exp(-n (1 - a_f)) - exp(-n), tenido y abierto.
// - parte LOCAL de vuelta (A_b, Delta_b, sigma_b de Zinke): el color del peinado, con forma (no un difuso).
// - ambiente: color de la dispersion multiple + 14 % de reflejo blanco del cielo en la cuticula (en pelo oscuro pesa mas que el color).
// a_f, a_b, alfa y beta: ajuste de la tabla de la fibra (error < 0.004; beta adelante fija 0.075).
static float g_pesHbBeard = 0.0;
float3 PesHbG3(float3 B, float3 th) { return exp(-0.5 * th * th / (B * B)) / (2.5066283 * B); }
float3 PesHbSigmaMel(float3 C, float beardW)
{
  float Y = clamp(dot(C, float3(0.2126, 0.7152, 0.0722)), 0.02, 0.98);
  float sY = log(Y) / 5.88841475; sY *= sY;
  float r = lerp(0.0, 0.25, saturate(beardW));
  float ce = 1.3 * sY / (0.697 + r * 0.4);
  return ce * (float3(0.419, 0.697, 1.37) + r * float3(0.187, 0.4, 1.05));
}
void PesHairPhys(float3 T, float3 N, float3 V, float3 L, float3 C, float jit, float rough, float visSk, float n,
                 out float3 difRel, out float3 spcW, out float3 ambC)
{
  C = clamp(C, 0.02, 0.98);
  float3 lc = log(C) / 5.88841475;
  float3 sa = g_pesHbFibre ? lc * lc : PesHbSigmaMel(C, g_pesHbBeard);    // sigma_a por radio de fibra
  float sL = clamp(dot(T, L), -1.0, 1.0), sV = clamp(dot(T, V), -1.0, 1.0), VoL = dot(V, L);
  float cD = max(cos(0.5 * abs(asin(sV) - asin(sL))), 0.05);
  float cTt = sqrt(clamp(1.0 - (sV / 1.55) * (sV / 1.55), 0.05, 1.0));
  float3 Lp = L - sL * T, Vp = V - sV * T;
  float cPhi = clamp(dot(Lp, Vp) * rsqrt(dot(Lp, Lp) * dot(Vp, Vp) + 1e-8), -1.0, 1.0);
  float cHalf = sqrt(saturate(0.5 + 0.5 * cPhi));
  float r = rough + (jit - 0.5) * 0.05, shf = 0.07 + (jit - 0.5) * 0.02;
  float aR = -2.0 * shf, aT = shf, aTR = 4.0 * shf;
  float BR = r * r, BT = 0.5 * r * r, BTR = 2.0 * r * r;
  float npp = 1.19 / cD + 0.36 * cD, ia = 1.0 / npp;
  float hh = saturate(cHalf * (1.0 + ia * (0.6 - 0.8 * cPhi)));
  float cGt = sqrt(saturate(1.0 - (hh * ia) * (hh * ia))), cGt2 = sqrt(1.0 - 0.25 * ia * ia);
  float3 absT = exp(-sa * (2.0 * cGt / cTt)), absTR = exp(-sa * (4.0 * cGt2 / cTt));
  // la fibra entera (doble_disp.py): cuanto sigue adelante / vuelve, corrimiento y ancho de cada lado
  float3 af = 0.044 + 0.835 * exp(-2.066 * sa);
  float3 ab = 0.0376 + 0.062 * exp(-3.75 * sa);
  float3 alf = -0.134 + 0.19 * exp(-0.286 * pow(sa, 2.23));
  float3 alb = -0.127 + 0.228 * exp(-2.88 * pow(sa, 1.25));
  float3 btb = 0.108 + 0.121 * exp(-1.87 * pow(sa, 1.94));
  const float btf = 0.075;
  n = max(n, 0.0);
  float Tg = exp(-n) * visSk;                                              // por los huecos, sin desviarse
  float3 Tsc = max(exp(-n * (1.0 - af)) - exp(-n), 0.0) * visSk;           // cruzando 1, 2, 3... pelos (Poisson): tenido
  float sf2 = n * btf * btf, kAz = 1.0 - exp(-n);
  float fT = PesHbF(cD * sqrt(saturate(1.0 - hh * hh))), fTR = PesHbF(cD * 0.5), fR = PesHbF(sqrt(saturate(0.5 + 0.5 * VoL)));
  float NR = 0.25 * cHalf, NT = exp(-3.65 * cPhi - 3.98), NTR = exp(17.0 * cPhi - 16.78);
  float th = sL + sV;
  float R0 = PesHbG(BR * 1.41421356 * max(cHalf, 0.05), th - aR) * NR * fR;
  float T0 = PesHbG(BT, th - aT) * NT * (1.0 - fT) * (1.0 - fT);
  float U0 = PesHbG(BTR, th - aTR) * NTR * (1.0 - fTR) * (1.0 - fTR) * fTR;
  float bR1 = sqrt((BR * 1.41421356 * max(cHalf, 0.05)) * (BR * 1.41421356 * max(cHalf, 0.05)) + sf2);
  float R1 = PesHbG(bR1, th - aR) * (NR * (1.0 - kAz) + 0.159 * kAz) * fR;
  float T1 = PesHbG(sqrt(BT * BT + sf2), th - aT) * (NT * (1.0 - kAz) + 0.131 * kAz) * (1.0 - fT) * (1.0 - fT);
  float U1 = PesHbG(sqrt(BTR * BTR + sf2), th - aTR) * (NTR * (1.0 - kAz) + 0.120 * kAz) * (1.0 - fTR) * (1.0 - fTR) * fTR;
  float3 spec = PES_HB_PI * (R0 * Tg + R1 * Tsc);                         // reflejo en la cuticula: del color del sol
  float3 inner = PES_HB_PI * ((T0 * absT + U0 * absTR) * Tg + (T1 * absT + U1 * absTR) * Tsc);
  // parte LOCAL de vuelta (Zinke 2008 ec. 11-14)
  float3 af2 = af * af, q1 = max(1.0 - af2, 1e-3), ab3 = ab * ab * ab;
  float3 Ab = ab * af2 / q1 + ab3 * af2 / (q1 * q1 * q1);
  float3 Db = alb * (1.0 - 2.0 * ab * ab / (q1 * q1)) + alf * (2.0 * q1 * q1 + 4.0 * af2 * ab * ab) / (q1 * q1 * q1);
  float3 Sb = (1.0 + 0.7 * af2) * (ab * sqrt(2.0 * btf * btf + btb * btb) + ab3 * sqrt(2.0 * btf * btf + 3.0 * btb * btb)) / (ab + ab3 * (2.0 * btf + 3.0 * btb));
  float cd2 = cD * cD;
  float3 fb = 2.0 * Ab * PesHbG3(Sb, th - Db) / (PES_HB_PI * cd2);
  float3 fbs = 2.0 * Ab * PesHbG3(sqrt(Sb * Sb + sf2), th - Db) / (PES_HB_PI * cd2);
  float3 back = PES_HB_PI * 0.7 * (Tg * fb + Tsc * PES_HB_PI * fbs);
  if (g_pesHbFibre) back = 0.0;
  difRel = (inner + back) / C;
  spcW = spec / 2.2;
  float3 aO = exp(-0.5 * min(n, 1.5) * (1.0 - af));                      // el cielo tambien cruza pelos
  ambC = g_pesHbFibre ? aO : aO * (exp(-5.88841475 * sqrt(sa)) + 0.14) / C;
}

void PesHairLight(PesHairS h, float3 N, float3 V, float3 L, float3 lightC, float shadowAll, float shadowEng, float trans, float roughG,
                  float smThk, float maxThk, float atThk, out float3 dif, out float3 spc)
{
  float4 P = IniParams.Load(int2(638, 0));
  float4 HT = IniParams.Load(int2(339, 0));
  float gR = P.y > 0.0 ? P.y : 1.0;
  float gT = (P.z > 0.0 ? P.z : 1.0) * (HT.w > 0.5 ? HT.x : 0.0);
  float lum = max(h.pig * h.pig, 0.004);
  float thin = saturate(trans * 1.6);
  float dark = 0.6 + 0.8 * (1.0 - h.pig);                                   // el pigmento oscuro absorbe mas por milimetro
  float densK = (HT.y > 0.5 ? HT.y : 25.0) / 25.0;
  // la fibra va apoyada en la superficie del peinado
  float3 T = normalize(h.T - N * dot(h.T, N) * 0.5);
  // (19/12 q6o44g, Agustin: "un resultado mas realista, que llegue hasta mas lejos") DE LEJOS un pixel junta muchas hebras (una hebra mide
  // ~0.35 mm): el reflejo de cada una, fino y distinto, queda como puntos sueltos que el antialiasing borra y el pelo se ve apagado y sin
  // forma. Lo que se ve de verdad a distancia es la suma: bandas de brillo mas anchas y suaves que siguen el peinado. farK = 0 de cerca
  // (menos de 0.5 mm por pixel) .. 1 desde 2.5 mm por pixel: lobulos mas anchos con la misma energia y menos diferencia entre hebras.
  // Solo modelos con hebras; w645 = 1: como antes.
  bool mdl0 = h.model && IniParams.Load(int2(645, 0)).w < 0.5;
  float farK = mdl0 ? saturate((g_pesHairMmPx - 0.5) / 2.0) : 0.0;
  h.jit = lerp(h.jit, 0.5, 0.7 * farK);

  // --- sombra en volumen ---
  float own = smThk >= 0.0 ? 1.0 - smoothstep(maxThk * 0.6, maxThk, smThk) : 1.0;   // lo que tapa el sol esta lejos (tribuna, otro jugador): no es pelo
  float visS = shadowAll;
  float visTT;
  float od = -1.0, odK = 0.0;          // profundidad optica del pelo que cruzo la luz hasta este punto (-1 = sin medir) y cuanto vale esa medida
  if (atThk >= 0.0) {
    float tk = max(atThk - 0.002, 0.0);
    visS = max(visS, shadowEng * exp(-tk * 420.0 * dark * densK));
    od = tk * 300.0 * (1.2 - 0.5 * thin) * dark * densK; odK = (1.0 - smoothstep(0.03, 0.06, atThk)) * own;
    visTT = exp(-od) * odK;
  } else if (smThk >= 0.0) {
    od = smThk * 25.0 * densK * (1.3 - 0.6 * thin) * dark; odK = own;
    visTT = exp(-od) * odK;
  } else {
    visTT = 0.3 * thin;
  }
  // (15/12 q6o44g) MODELO CON HEBRAS + MAPA DE OPACIDAD DE 4 CAPAS (pes_hairdom.hlsli): el pelo que cruza la luz se cuenta hebra por hebra
  // (huecos, mechones sueltos y capas reales) en lugar de "grosor x densidad fija". 0.17 de cobertura por mm (medido en la v10) x 1.45 =
  // la misma profundidad optica media que la cuenta de arriba; la sombra propia con 2.47 (= 420 / 1000 / 0.17). odK sigue igual.
  if (h.model && IniParams.Load(int2(645, 0)).w < 0.5) {
    float cvD = PesHairDomCov();
    if (cvD >= 0.0) {
      float kD = dark * densK;
      od = cvD * 1.45 * (1.2 - 0.5 * thin) * kD;
      if (odK <= 0.0) odK = own;
      visS = max(shadowAll, shadowEng * exp(-cvD * 2.47 * kD));
      visTT = exp(-od) * odK;
    }
  }
  // (15/12 q6o44g, Agustin con el pelo de hebras en el modelo: "no reacciona a la luz como deberia") con hebras de verdad cada fibra le hace
  // sombra a la de abajo y casi todo el peinado quedaba en sombra dura: negro y sin dibujo entre hebras (sin el mod se veia mas claro).
  // En el pelo real la luz que choca con una fibra sigue hacia adelante y alumbra a las de abajo (dispersion multiple, Zinke 2008): la
  // sombra propia del pelo cae de a poco con el pelo cruzado (od), no de golpe. Solo cuando lo que tapa el sol es el propio pelo (odK:
  // tribuna u otro jugador siguen dando sombra entera). w645 = 1: como antes.
  // (Agustin 08:34: "por ahora esto solo para la cara de messi", "apoyate del dll") solo en pelo de un modelo con hebras reales
  // (15/12, visto en mi vista previa: el pelo salia canoso) los REFLEJOS (R, TRT) son luz DIRECTA del sol: usan la sombra sin aflojar (visD).
  // La sombra gradual de abajo vale solo para la luz dispersada entre fibras (difusa), que es la que de verdad llega a las hebras hundidas.
  float visD = visS;
  if (h.model && IniParams.Load(int2(645, 0)).w < 0.5 && od >= 0.0) {
    float afS = 0.22 + 0.55 * h.pig * h.pig;
    // (Agustin 08:30: "se siente como si el pelo fuera plano, no pelos individuales con cambios de traspaso de la luz") cada hebra queda
    // a otra hondura del mechon: la que asoma recibe casi todo el sol y la de al lado, mas hundida, bastante menos (h.jit = numero de hebra)
    float odJ = od * (0.35 + 1.30 * h.jit);
    visS = max(visS, odK * exp(-odJ * (1.0 - afS)) * 0.85);
  }

  // (21/12 q6o44g) LUZ FISICA (802.x = 2): misma cuenta que la vista previa; reemplaza todo lo de abajo en el pelo de modelos con hebras
  if (h.model && PesHairPhysOn()) {
    float cvP = PesHairDomCov();
    float nP = cvP >= 0.0 ? cvP * 1.5 : (od >= 0.0 ? od : 0.3);              // 0.17 de cobertura por mm (v10) x 1.5 = 0.26 pelos por mm (vista previa)
    float visSk = (cvP >= 0.0 || od >= 0.0) ? lerp(shadowAll, shadowEng, saturate(odK)) : shadowAll;   // la sombra propia del pelo la pone nP
    float3 dR, sW, aC;
    g_pesHbBeard = saturate((h.pig - 0.095) / 0.085);                     // barba / cejas: mas feomelanina (mismo corte que PesHairPhysAlbedo)
    PesHairPhys(T, N, V, L, PesHairPhysAlbedo(h.pig), h.jit, 0.30 + 0.16 * farK, visSk, nP, dR, sW, aC);
    dif = lightC * dR * (P.z > 0.0 ? P.z : 1.0);
    spc = lightC * sW * gR;
    float dbgP = IniParams.Load(int2(641, 0)).y;
    if (dbgP > 0.5 && dbgP < 1.5) { dif = T * 0.5 + 0.5; spc = 0.0; } else if (dbgP > 1.5 && dbgP < 2.5) { dif = float3(h.pig, h.jit, 0.0); spc = 0.0; }
    return;
  }
  // --- los tres lobulos (Marschner con la aproximacion de Karis) ---
  float rough = clamp(roughG, 0.24, 0.6) + (h.jit - 0.5) * 0.08 + 0.16 * farK;
  float shift = 0.035 + (h.jit - 0.5) * 0.05;                               // inclinacion de las escamas de la cuticula, distinta en cada hebra
  float a0 = -2.0 * shift, a1 = shift, a2 = 4.0 * shift;
  float r2 = rough * rough;
  float B0 = r2, B1 = r2 * 0.5, B2 = r2 * 2.0;
  float VoL = dot(V, L);
  float sL = clamp(dot(T, L), -1.0, 1.0), sV = clamp(dot(T, V), -1.0, 1.0);
  float thL = asin(sL), thV = asin(sV);
  float cD = max(cos(0.5 * abs(thV - thL)), 0.05);
  float3 Lp = L - sL * T, Vp = V - sV * T;
  float cPhi = dot(Lp, Vp) * rsqrt(dot(Lp, Lp) * dot(Vp, Vp) + 1e-4);
  float cHalf = sqrt(saturate(0.5 + 0.5 * cPhi));
  float R, TT, TRT;
  // (15/12 q6o44g, Agustin 12:12 sobre mi vista previa: "parece canoso mas que le este dando la luz real", "lo mismo pasa con las cejas")
  // El reflejo blanco (R) salia ancho y fuerte: sobre pelo castano deja manchas grises = canas. En el pelo real ese reflejo es una
  // linea fina y lo que mas se ve es el segundo reflejo, que sale con el color del pelo. En modelos con hebras reales (pelo, barba y
  // cejas 3D del modelo): R al 60 % del ancho con la misma altura y al 45 % de fuerza, y el segundo reflejo (TRT) x 1.5.
  bool mdl = h.model && IniParams.Load(int2(645, 0)).w < 0.5;
  float nwR = mdl ? 0.6 : 1.0;
  { float Mp = PesHbG(B0 * nwR * 1.41421356 * max(cHalf, 0.05), sL + sV - a0) * nwR;
    R = Mp * 0.25 * cHalf * PesHbF(sqrt(saturate(0.5 + 0.5 * VoL))); }
  { float Mp = PesHbG(B1, sL + sV - a1);
    float np = 1.19 / cD + 0.36 * cD, a = 1.0 / np;
    float hh = cHalf * (1.0 + a * (0.6 - 0.8 * cPhi));
    float f = PesHbF(cD * sqrt(saturate(1.0 - hh * hh)));
    TT = Mp * exp(-3.65 * cPhi - 3.98) * (1.0 - f) * (1.0 - f); }
  { float Mp = PesHbG(B2, sL + sV - a2);
    float f = PesHbF(cD * 0.5);
    TRT = Mp * exp(17.0 * cPhi - 16.78) * (1.0 - f) * (1.0 - f) * f; }
  // color de lo que cruza la fibra, relativo al color del pelo (la composicion multiplica la luz difusa por ese color)
  float relTT = 1.4 * pow(lum, 0.25);
  float relTRT = clamp(pow(lum, 0.8 / cD - 1.0), 0.5, 2.5);

  // --- luz dispersada entre fibras: envuelve mas en el pelo claro y sigue la direccion de las hebras (Kajiya) ---
  float w = 0.10 + 0.20 * h.pig;   // (2a vuelta, Agustin: "antes no se veia mejor?") menos envolvente: el peinado conserva su volumen
  // (15/12 q6o44g, Agustin 12:20: "toma lo que sirva para el sombreado, la reaccion a la luz") NORMAL DE FIBRA (Karis 2016, pelo de Unreal):
  // una fibra es un cilindro, no tiene una cara; la luz difusa entre fibras se calcula con la normal que mira a la camara alrededor de la
  // hebra, no con la de la cinta (que es plana y gira al azar de una hebra a otra: salpicado claro / oscuro, "pelo plano"). En modelos
  // con hebras reales se mezcla mitad y mitad: la cinta deja de leerse como tira y el volumen del peinado (normal del modelo) se conserva.
  float3 Nd = N;
  if (mdl) { float3 Nf = V - T * dot(V, T); Nd = normalize(lerp(N, Nf * rsqrt(max(dot(Nf, Nf), 1e-4)), 0.5)); }
  float wrapN = saturate((dot(Nd, L) + w) / (1.0 + w));
  float kaj = sqrt(saturate(1.0 - sL * sL));
  float Dms = wrapN * lerp(1.0, kaj, 0.45) * (0.80 + 0.40 * h.jit);   // hebras claras y oscuras mezcladas

  float tt = PES_HB_PI * TT * relTT * visTT * gT;
  // (14/12, Agustin: "podes aplicarle translucidez real de la luz ... al pelo de la cabeza?") TRANSLUCIDEZ REAL DEL PELO. Hasta aca la luz
  // que cruza era solo la que pasa DERECHO por una fibra (TT): un halo fino con el sol justo detras, y del mismo color que el pelo de
  // frente. En el pelo real pasan dos cosas mas (Zinke 2008 "dual scattering", lo que usan Unreal Groom y Frostbite):
  //   1. la luz que choca con una fibra no se pierde: una parte sigue hacia adelante, mas abierta, y vuelve a chocar. Despues de varias
  //      fibras llega como un resplandor ANCHO que enciende el mechon entero del lado contrario al sol, no solo el contorno;
  //   2. cada fibra que cruza le saca mas azul que rojo (melanina): lo que sale es mas CALIDO y saturado que el color del pelo
  //      (el borde dorado / cobrizo del pelo castano a contraluz). Cuanto mas pelo cruzo, mas calido y mas apagado.
  // Usa la misma medida de pelo cruzado (atlas de la cabeza t30 o shadow map del juego) que la sombra en volumen. w645 = 1: como antes.
  float3 ttC = 1.0;
  if (IniParams.Load(int2(645, 0)).w < 0.5 && od >= 0.0) {
    float nf = min(od, 3.0);
    float af = 0.22 + 0.55 * h.pig * h.pig;                                // parte de la luz que sigue hacia adelante en cada fibra (pelo claro: mucha)
    // (19/12 q6o44g, Agustin: "mejora la luz que la cruza", "transpaso de la luz") en modelos con hebras: el pelo castano oscuro deja
    // seguir bastante mas luz roja hacia adelante de lo que daba la cuenta (0.25): con 0.36 + 0.46 pig^2 el mechon a contraluz se enciende
    // mas hondo (2-3 fibras mas) antes de apagarse.
    if (mdl0) af = 0.36 + 0.46 * h.pig * h.pig;
    float visMS = (exp(-od * (1.0 - af)) - exp(-od)) * odK;                // llega dispersada (la directa ya esta en visTT)
    float Bm = sqrt(B1 * B1 + 0.05 * nf);                                  // cada fibra abre mas el lobulo
    float Nm = saturate(0.5 - 0.5 * cPhi);                                 // del lado contrario al sol alrededor de la fibra
    // despues de varias fibras la luz sale abierta alrededor de la hebra, no solo justo del lado contrario al sol: el resplandor se ve
    // tambien con el sol de costado / tres cuartos atras, que es como casi siempre esta en la cancha
    float NmW = mdl0 ? lerp(Nm * Nm, Nm, saturate(nf * 0.6)) * 1.5 : Nm * Nm;
    // color de lo que cruza UNA fibra: cerca de la raiz cuadrada del color del pelo (Karis 2016), o sea bastante mas claro que el pelo visto
    // de frente cuando el pelo es oscuro. La cuenta de antes lo dejaba mas oscuro que el propio pelo: en castano casi no se veia el halo.
    float relR = max(relTT, min(0.8 * rsqrt(lum), 4.5));
    tt = tt * (relR / relTT) + PES_HB_PI * 0.35 * PesHbG(Bm, sL + sV - a1) * NmW * relR * visMS * gT;
    float3 sig = lerp(float3(-0.42, 0.0, 0.95), float3(-0.30, 0.0, 0.62), h.pig);   // absorcion relativa al verde: eumelanina (oscuro) .. feomelanina (claro)
    ttC = exp(-sig * (0.18 + 0.24 * nf));
  }
  // (15/12 q6o44g, Agustin 11:56: "un poco de ese estilo de como la luz afecta al pelo en el FC") HALO DE CONTORNO, lo que
  // mas marca el pelo de hebras de los juegos actuales (pelo de hebras de Frostbite, grooms de Unreal): 1. las hebras del CONTORNO del
  // peinado (vistas de canto, poco pelo detras) se encienden con el sol de costado o de atras, no solo a contraluz perfecto: un halo
  // suave que despega la cabeza del fondo.
  // Solo modelos con hebras reales; w645 = 1: como antes. Fuerzas moderadas (pedido: "un poco").
  float sheen = 0.0;
  if (h.model && IniParams.Load(int2(645, 0)).w < 0.5) {
    float fr = 1.0 - saturate(abs(dot(N, V))); fr = fr * fr * fr;          // hebra de canto = contorno del peinado
    float back = saturate(0.5 - 0.5 * VoL);                                // 0 sol detras de la camara .. 1 sol de frente a la camara
    float visR = od >= 0.0 ? lerp(1.0, exp(-od * 0.5), odK) : 1.0;          // poco pelo entre el sol y la hebra
    float relH = min(0.8 * rsqrt(lum), 4.5);
    // (19/12 q6o44g, Agustin: "mejora la luz que la cruza", contraluz) 0.28 -> 0.75: con 0.28 el pelo castano a contraluz quedaba casi negro
    // con puntitos blancos del reflejo; con 0.75 el borde se enciende calido y del color del pelo (vista pelo_v12_cuatro_luces_contraluz_calida).
    tt += 0.75 * fr * (0.25 + 0.75 * back) * visR * relH * shadowEng * gT;
    // (la banda de brillo ancha se saco: en mi vista previa dejaba el pelo castano canoso; queda solo el halo de contorno)
  }
  tt = tt / (1.0 + 0.35 * tt);                                             // a contraluz perfecto no quema: el color del pelo se sigue viendo
  // (15/12 q6o44g, Agustin 11:52: "un color mas realista con la luz del sol cuando pega en distintas partes del pelo ... donde hay mas pelo
  // la luz absorbe mas y se oscurece") COLOR SEGUN CUANTO PELO CRUZO EL SOL. La luz que llega a una hebra hundida en el peinado ya choco
  // con otras: cada choque le saca mas azul que rojo (melanina), asi que ahi el pelo se ve mas oscuro, mas calido y mas saturado. La hebra
  // que asoma (od cerca de 0: puntas, borde, nacimiento, mechones finos) recibe el sol casi entero: mas clara y con el color del sol.
  // Misma medida de pelo cruzado (od) que la sombra en volumen. Solo modelos con hebras reales; w645 = 1: como antes.
  float3 msC = 1.0;
  if (h.model && IniParams.Load(int2(645, 0)).w < 0.5 && od >= 0.0) {
    float nfD = min(od * (0.35 + 1.30 * h.jit), 3.0);
    float3 sigD = lerp(float3(-0.42, 0.0, 0.95), float3(-0.30, 0.0, 0.62), h.pig);
    // (Agustin 11:53: "me gusta el color igual ahora pero mejorandolo un poco") suave: el color del pelo de la textura sigue mandando
    msC = exp(-sigD * 0.21 * nfD) * lerp(1.0 + 0.15 * thin, 0.94, saturate(nfD / 2.0));
    msC = lerp(1.0, msC, odK);
  }
  // (Agustin 11:53: "le falta un poco del efecto de la melanina en el pelo") MELANINA POR HEBRA: en una cabeza real no todas las fibras
  // tienen la misma carga de pigmento: unas salen algo mas claras y calidas, otras mas oscuras y frias. Cada hebra del modelo (h.jit, su
  // numero propio) corre su color por la misma curva de absorcion de la melanina. Con el promedio en 1: el color del pelo no cambia.
  if (h.model && IniParams.Load(int2(645, 0)).w < 0.5) {
    float3 sigH = lerp(float3(-0.42, 0.0, 0.95), float3(-0.30, 0.0, 0.62), h.pig);
    float mj = (h.jit - 0.5) * 0.55;
    msC *= exp(-sigH * mj) * (1.0 - 0.35 * mj);
  }
  // (Agustin 11:55: "reflejos") LOS DOS REFLEJOS DEL PELO REAL, hebra por hebra. El primero (R) rebota en la cuticula: blanco, del color
  // del sol. El segundo (TRT) entra a la fibra, rebota adentro y sale corrido hacia la punta: sale TENIDO por la melanina (dorado /
  // cobrizo en castano) y con destellos, porque cada fibra es un poco eliptica y lo manda a un angulo propio. Con cintas que son
  // hebras de verdad se le da a cada una su fuerza (destellos) y su tinte; el promedio queda como estaba.
  float3 trtC = 1.0; float glR = 1.0;
  if (h.model && IniParams.Load(int2(645, 0)).w < 0.5) {
    float3 sigT = lerp(float3(-0.42, 0.0, 0.95), float3(-0.30, 0.0, 0.62), h.pig);
    float g = frac(h.jit * 7.31 + 0.37);                                   // otro numero al azar de la misma hebra
    trtC = exp(-sigT * 0.45) * (0.55 + 1.5 * g * g) * 1.5;                 // dos pasadas por la fibra: mas calido; destellos; x 1.5 (ver R)
    glR = (0.80 + 0.40 * h.jit) * 0.45;
    { float bk = saturate(0.5 - 0.5 * VoL); glR *= 1.0 - 0.85 * bk * bk; }   // (19/12) a contraluz el reflejo blanco se apaga: no mas puntitos blancos
  }
  dif = lightC * (Dms * visS * msC + PES_HB_PI * TRT * relTRT * visD * gR * trtC + tt * ttC);
  spc = lightC * (PES_HB_PI * (R * glR + sheen) * visD * gR * 1.6);
  // === (24/12 q6o44g) fila 899.w, LA LUZ QUE ATRAVIESA LAS HEBRAS, en la luz del juego. Agustin: "me gustaba la idea de que la luz pase directamente a las
  // hebras como hacen los juegos mas modernos ... una alternativa que se apoye de mapas y que tambien realmente la luz atraviese". La cuenta aprobada en la
  // vista previa (reflejo de la cuticula, luz que cruza la fibra, segundo reflejo con color y dispersion doble de Zinke) solo corria en la pasada propia
  // (802), que volvia a dibujar el pelo. Aca corre en el pixel que el juego YA dibujo, con su sol, su sombra y su exposicion: no hay segundo dibujo, ni
  // lista que se pierda, ni luz de al lado. MAPAS: direccion, pigmento, clase y cielo de cada hebra (t61) y pelos cruzados hacia el sol (4 capas, t63).
  // Sale entera por el brillo porque ya trae el color del pelo. w: 0 = la de siempre, 1 = toda esta, en el medio mezcla
  float k41 = saturate(IniParams.Load(int2(899, 0)).w);
  [branch] if (k41 > 0.0 && h.model && h.cls >= 0) {
    g_pesHairDomFino = true; float c41 = PesHairDomCov(); g_pesHairDomFino = false;
    float n41 = c41 >= 0.0 ? c41 : (od >= 0.0 ? od : 1.6 * (1.0 - h.cielo));
    float vis41 = (c41 >= 0.0 || od >= 0.0) ? lerp(shadowAll, shadowEng, saturate(odK)) : shadowAll;   // la sombra del propio pelo ya la pone n41
    float ks41 = lerp(PesHairBrillo41(round(h.jit * 60.0), h.cls), 1.0, 0.5 * farK) * gR;
    float3 s41 = PesHairSol41(T, V, L, PesHairSigma41(max(h.pig * h.pig, 0.0015).xxx, h.cls), h.jit, (h.cls == 2 ? 0.46 : 0.42) + 0.16 * farK, ks41, vis41, n41);
    // (26/12 noche tc7k1c) FRENO: en su partido (w899 = 1, Messi de dia) pelo, cejas y barba salieron blancos. La cuenta sola da hasta 10 veces el brillo del
    // pelo de siempre (medido en CPU: hebra castana 0.13, a contraluz 0.32, contra 0.03 de color). Se queda con su color y su reparto hebra por hebra, pero
    // ninguna hebra puede quedar mas de 1.8 veces mas clara (ni menos de 0.6) que con la luz de siempre. z899 no se toca
    { const float3 LW4 = float3(0.2126, 0.7152, 0.0722); float lN = max(dot(lightC * s41, LW4), 1e-7), lA = max(dot(dif, LW4) * max(h.pig * h.pig, 0.0015) + dot(spc, LW4), 1e-7);
      s41 *= clamp(lN / lA, 0.6, 1.8) * lA / lN; }
    dif *= 1.0 - k41; spc = lerp(spc, lightC * s41, k41);
  }
  // (14/12, pedido del hilo padre para las pruebas por tema) VISTAS DE DIAGNOSTICO, fila 641.y: 1 = direccion de cada hebra en color
  // (vista de la pasada de luz, 0.5 + 0.5 T), 2 = pigmento (rojo) y numero de hebra (verde), 3 = solo la luz de fibras (R + TT + TRT,
  // sin la difusa entre fibras). Van al buffer de luz difusa (la composicion las multiplica por el color del pelo) y sin brillo.
  float dbgV = IniParams.Load(int2(641, 0)).y;
  if (dbgV > 0.5) {
    if (dbgV < 1.5) { dif = T * 0.5 + 0.5; spc = 0.0; }
    else if (dbgV < 2.5) { dif = float3(h.pig, h.jit, 0.0); spc = 0.0; }
    else { dif = lightC * (PES_HB_PI * TRT * relTRT * visD * gR * trtC + tt * ttC); }
  }
}
#endif
