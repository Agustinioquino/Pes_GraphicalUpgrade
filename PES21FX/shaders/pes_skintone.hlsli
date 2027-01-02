// PES21 FX - tono de piel por jugador (24/10 c): transformacion del color de la piel en Oklab.
// La paleta del juego (6 colores) solo cambia el brillo (mismo matiz y saturacion en los 6): por eso pasar de un color a
// otro con una ganancia por canal se veia como "mas brillo". Ahora la DLL (skintone.cpp) arma por jugador tres numeros a
// partir de una escala de piel real (la luminosidad de los 6 colores del juego y el matiz / saturacion de una escala de
// tonos de piel medida): kL multiplica la luminosidad de Oklab y (m0, m1) giran y escalan el matiz y la saturacion
// (ab' = kC * R(dh) * ab). Asi se conserva el detalle de la textura (poros, venas, rubor) y cambia el tono de verdad.
// Tabla de la DLL (t120): 194 = (entradas, activo, distancia maxima en m, -); por entrada i (hasta 20): 195 + 3i = posicion
// del personaje en el mundo (su raiz), 196 + 3i = (kL, m0, m1, 1 = tono propio / 0 = tapon: un personaje sin tono propio
// cerca de uno con tono, para que no se lo lleve) para la cara, 197 + 3i = lo mismo para el cuerpo (con la correccion
// "cuerpo como la cara" compuesta; w = 2: "solo el torso", el resto del cuerpo queda como el juego). El VS de la piel elige la entrada mas cercana al dibujo y la pasa al PS en o6.w
// (1000 + i; cualquier otro valor = sin tono propio).
#ifndef PES_SKINTONE_HLSLI
#define PES_SKINTONE_HLSLI

float3 PesLinToOklab(float3 c) {
  c = max(c, 0.0);
  float l = 0.4122214708 * c.r + 0.5363325363 * c.g + 0.0514459929 * c.b;
  float m = 0.2119034982 * c.r + 0.6806995451 * c.g + 0.1073969566 * c.b;
  float s = 0.0883024619 * c.r + 0.2817188376 * c.g + 0.6299787005 * c.b;
  l = pow(max(l, 1e-9), 1.0 / 3.0); m = pow(max(m, 1e-9), 1.0 / 3.0); s = pow(max(s, 1e-9), 1.0 / 3.0);
  return float3(0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
                1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
                0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s);
}
float3 PesOklabToLin(float3 L) {
  float l_ = L.x + 0.3963377774 * L.y + 0.2158037573 * L.z;
  float m_ = L.x - 0.1055613458 * L.y - 0.0638541728 * L.z;
  float s_ = L.x - 0.0894841775 * L.y - 1.2914855480 * L.z;
  float l = l_ * l_ * l_, m = m_ * m_ * m_, s = s_ * s_ * s_;
  return float3( 4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
                -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
                -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s);
}
// P = (kL, m0, m1): luminosidad x kL; ab' = (a m0 - b m1, a m1 + b m0)
float3 PesSkinApply(float3 c, float3 P) {
  float3 lab = PesLinToOklab(c);
  lab.x *= P.x;
  lab.yz = float2(lab.y * P.y - lab.z * P.z, lab.y * P.z + lab.z * P.y);
  return saturate(PesOklabToLin(lab));
}
// entrada de la tabla que eligio el VS (o6.w = 1000 + i) si tiene tono propio, o -1
int PesSkinEntry(float code) {
  float4 H = IniParams.Load(int2(194, 0));
  int i = (int)round(code) - 1000;
  if (!(H.y > 0.5 && i >= 0 && i < (int)(H.x + 0.5))) return -1;
  return IniParams.Load(int2(196 + 3 * i, 0)).w > 0.5 ? i : -1;
}
float3 PesSkinParams(int i) { return IniParams.Load(int2(196 + 3 * i, 0)).xyz; }       // cara (y cabeza)
float3 PesSkinParamsBody(int i) { return IniParams.Load(int2(197 + 3 * i, 0)).xyz; }   // cuerpo
// para el VS: un punto del personaje en el mundo. w194 dice como sacarlo (la DLL lo comprueba cada 30 s copiando los bloques
// de constantes de unos dibujos y se queda con la manera que cae sobre algun personaje): 0 = hueso 0 x m_world, 1 = hueso 0
// de la segunda paleta, 2 = traslacion de m_world, 3 = inversa de m_view x m_viewWorld x hueso 0 (no depende de m_world)
float3 PesSkinPoint(float4x4 W, float4x4 VW, float4x4 V, float3 b0, float3 b0b, bool sk) {
  float mode = IniParams.Load(int2(194, 0)).w;
  if (!sk) b0 = float3(0, 0, 0);
  float4 p = float4(b0, 1.0);
  if (mode > 2.5) {
    float3 v = float3(dot(p, VW._m00_m10_m20_m30), dot(p, VW._m01_m11_m21_m31), dot(p, VW._m02_m12_m22_m32));
    float3 d = v - float3(V._m30, V._m31, V._m32);
    return float3(dot(d, float3(V._m00, V._m01, V._m02)), dot(d, float3(V._m10, V._m11, V._m12)), dot(d, float3(V._m20, V._m21, V._m22)));
  }
  if (mode > 0.5 && mode < 1.5 && sk) return b0b;
  if (mode > 0.5) return float3(W._m30, W._m31, W._m32);
  return float3(dot(p, W._m00_m10_m20_m30), dot(p, W._m01_m11_m21_m31), dot(p, W._m02_m12_m22_m32));
}
// para el VS: la entrada mas cercana (en el plano del piso) a un punto del personaje, o -1
int PesSkinNearest(float3 wp) {
  float4 H = IniParams.Load(int2(194, 0));
  int best = -1;
  if (H.y > 0.5 && H.x > 0.5) {
    float bd = H.z * H.z;
    int n = min((int)(H.x + 0.5), 20);
    [loop] for (int i = 0; i < n; i++) {
      float3 p = IniParams.Load(int2(195 + 3 * i, 0)).xyz;
      float2 d = wp.xz - p.xz;
      float d2 = dot(d, d);
      if (d2 < bd) { bd = d2; best = i; }
    }
  }
  return best;
}
// (24/10 g) "solo el torso": cuanto de torso es un punto del cuerpo en reposo (1 en el torso, 0 en brazos, cuello y piernas).
// Costuras medidas en los modelos de TorsoBody v11 (arm.fmdl, neck.fmdl, pants_in/out_sub.fmdl): el anillo donde el brazo se
// une al torso es casi un plano (centro (0.263, 1.370, 0.020), normal (0.761, -0.643, -0.084), radio 4-5 cm); el del cuello
// esta inclinado (adelante mas bajo: 1.478, atras 1.55) y se sigue con su altura segun el angulo alrededor del cuello. Con
// esto el 99 % del torso da 1 y el 99 % de brazos y cuello da 0; en la costura queda una franja de ~1 cm de transicion.
float PesSS(float a, float b, float x) { float t = saturate((x - a) / (b - a)); return t * t * (3.0 - 2.0 * t); }
#include "pes_neck_ring.hlsli"   // (14/12 azl302) la union del torso con la cara es el ULTIMO anillo del cuello (antes: collar de TorsoBody)
// (02/11) a0 / a1: donde empieza y termina el fundido a lo largo del brazo desde la costura del hombro (m). Solo el torso = -4..4 mm
// (la costura); y320 = 3 "torso, espalda y hombros" = 8..14 cm: el hombro (que en TorsoBody es parte de arm.fmdl) se mete con el
// torso y el fundido queda tapado por la manga; el cuello igual que "solo el torso"
// cuanto de brazo es un punto (1 en el brazo pasado a0..a1 desde la costura del hombro, 0 en el torso)
float PesArmPart(float3 v, float a0, float a1) {
  float3 p = float3(abs(v.x), v.y, v.z);
  const float3 cA = float3(0.2631, 1.3704, 0.0195), nA = float3(0.7611, -0.6432, -0.0839);
  float3 qa = p - cA; float sA = dot(qa, nA); float rA = length(qa - sA * nA);
  return PesSS(a0, a1, sA) * (1.0 - PesSS(0.11, 0.13, rA));
}
float PesTorsoMaskA(float3 v, float a0, float a1) {
  float3 p = float3(abs(v.x), v.y, v.z);
  float arm = PesArmPart(v, a0, a1);
  // (14/12 azl302) cuello = arriba del ultimo anillo del cuello de la cara (antes: el anillo inclinado del collar de TorsoBody,
  // 1.478 adelante / 1.55 atras); el torso soldado llega hasta ese anillo y todo el es torso
  float neck = PesSS(-0.004, 0.004, PesNeckRingH(v)) * (1.0 - PesSS(0.01, 0.03, PesNeckRingOut(v)));
  return (1.0 - arm) * (1.0 - neck) * PesSS(0.86, 0.90, p.y) * (1.0 - PesSS(1.561, 1.569, p.y));
}
float PesTorsoMask(float3 v) { return PesTorsoMaskA(v, -0.004, 0.004); }
// (07/11) y320 = 4 "pecho y espalda": Agustin no quiere deformaciones en las uniones de brazos y piernas ni en el torso que queda
// sobre el short, pero tampoco que el pecho o la espalda atraviesen la camiseta (normal y ajustada). Solo se mete lo que mira
// adelante o atras (normal del cuerpo con |z| grande; los costados y la axila no), lejos de las costuras: se suelta en los ultimos
// 9 cm del torso antes del hombro (llega a 0 a 3.5 cm), en los ultimos 6 cm antes del anillo del cuello (0 a 2.5 cm; el cuello lo
// hunde z352) y debajo de 1.12 m (0 en 1.02 m: la cintura y lo que asoma sobre el short quedan enteros)
float PesTorsoChestBack(float3 v, float3 n) {
  float3 p = float3(abs(v.x), v.y, v.z);
  n *= rsqrt(max(dot(n, n), 1e-8));
  float fb = PesSS(0.35, 0.75, abs(n.z));
  float arm = PesArmPart(v, -0.09, -0.035);
  // (14/12 azl302) los ultimos 6 cm antes del ULTIMO anillo del cuello de la cara (la union soldada) no se meten
  float neck = PesSS(-0.06, -0.025, PesNeckRingH(v)) * (1.0 - PesSS(0.02, 0.05, PesNeckRingOut(v)));
  return fb * (1.0 - arm) * (1.0 - neck) * PesSS(1.02, 1.12, p.y) * (1.0 - PesSS(1.561, 1.569, p.y));
}
// (27/10) torso bajo la camiseta (fila 320): el torso de TorsoBody (y mas con la musculatura / esculpido) es mas grueso que el cuerpo para
// el que el juego hizo las camisetas ajustadas: en el menu del jugador y en partido asomaba por la tela en el escote, el costado y la axila
// (parches de piel sin sombrear). x320 mm que se mete el torso hacia adentro por su normal (fuera del cuello y los brazos, con la misma
// mascara del torso), w320 on. (27/10 c) z320 lo pone la DLL: 1 = hay camisetas en escena; sin camiseta (menu Apariencia / Fisico,
// tecla 4 de Sider) el torso queda entero y no hay escalon en la costura con el brazo y el cuello
// (27/10 e) y320 = 0 (lo normal): se mete TODA la piel bajo la camiseta (torso, hombros, brazo hasta el codo, cuello hasta el escote) con la misma
// cantidad a los dos lados de las costuras: ya no hay escalon con el cuello ni con el brazo (lo que no gusto con 8 mm). Se apaga de a
// poco y sin costura visible: en el cuello de 1.42 a 1.50 m (la union con la cara queda igual), en el brazo de 20 a 30 cm desde el
// hombro (manga corta; manos enteras) y debajo de la cintura (0.90 a 0.80 m, tapado por el short). y320 = 1: solo el torso (como antes), 2: preciso (abajo)
float PesTorsoInsetSmooth(float3 rest) {
  float3 q = float3(abs(rest.x), rest.y, rest.z);
  float sA = dot(q - float3(0.263, 1.370, 0.020), float3(0.761, -0.643, -0.084));   // a lo largo del brazo desde la costura del hombro
  float arm = 1.0 - smoothstep(0.20, 0.30, sA) * smoothstep(0.17, 0.22, q.x);   // solo del costado para afuera (la cintura no)
  float neck = smoothstep(0.01, 0.09, PesNeckRingDist(rest));   // (14/12 azl302) 0 en el ultimo anillo del cuello (soldado), entero a 9 cm (antes 1.42..1.50 m)
  float hip = smoothstep(0.80, 0.90, q.y);
  return arm * neck * hip;
}
// (31/10) y320 = 2, PRECISO: lo que asoma la piel por la camiseta medido en partido (cuerpo.cpp + pes_body_measure_cs.hlsl, w327),
// en una grilla en el reposo del cuerpo (t124, el ultimo elemento = celdas con algo). Solo se hunde donde asoma y lo que asoma (+1.5 mm);
// el resto queda entero. Sin mapa todavia (nunca se midio un partido): como y320 = 0 con x320 mm
Buffer<float> g_torsoNeed : register(t124);
#define PES_NEED_NX 32
#define PES_NEED_NY 64
#define PES_NEED_NZ 32
float PesTorsoNeedAt(int3 c) {
  c = clamp(c, int3(0, 0, 0), int3(PES_NEED_NX - 1, PES_NEED_NY - 1, PES_NEED_NZ - 1));
  return g_torsoNeed.Load((c.z * PES_NEED_NY + c.y) * PES_NEED_NX + c.x);
}
float PesTorsoNeed(float3 rest) {
  float3 g = (float3(abs(rest.x), rest.y, rest.z) - float3(0.0, 0.84, -0.20)) / float3(0.015, 0.0125, 0.0125) - 0.5;
  if (any(g < -1.0) || g.x > PES_NEED_NX || g.y > PES_NEED_NY || g.z > PES_NEED_NZ) return 0.0;
  int3 c = (int3)floor(g); float3 f = g - c;
  float a = lerp(lerp(PesTorsoNeedAt(c), PesTorsoNeedAt(c + int3(1, 0, 0)), f.x), lerp(PesTorsoNeedAt(c + int3(0, 1, 0)), PesTorsoNeedAt(c + int3(1, 1, 0)), f.x), f.y);
  float b = lerp(lerp(PesTorsoNeedAt(c + int3(0, 0, 1)), PesTorsoNeedAt(c + int3(1, 0, 1)), f.x), lerp(PesTorsoNeedAt(c + int3(0, 1, 1)), PesTorsoNeedAt(c + int3(1, 1, 1)), f.x), f.y);
  return lerp(a, b, f.z);
}
// (31/10 b) camiseta por jugador: detras del mapa (t124) la DLL deja la lista de los personajes que tienen camiseta, armada con
// los dibujos de la camiseta (PS 7e64 / a41e / c7ae) de hace 2-3 cuadros: [N+1] cantidad, [N+2] 1 = vale, [N+5+4i] origen del
// modelo en el mundo (inversa(m_view) x m_viewWorld, igual que pes_body_assign_cs.hlsl) y tipo. Un personaje sin camiseta en
// la lista (festejo sin camiseta, modelo del menu sin ropa) queda con el torso entero aunque otros tengan camiseta.
#define PES_SHIRT_BASE (PES_NEED_NX * PES_NEED_NY * PES_NEED_NZ + 1)
float3 PesCharOrigin(float4x4 VW, float4x4 V) {
  float3 d = float3(VW._m30, VW._m31, VW._m32) - float3(V._m30, V._m31, V._m32);
  return float3(dot(d, float3(V._m00, V._m01, V._m02)), dot(d, float3(V._m10, V._m11, V._m12)), dot(d, float3(V._m20, V._m21, V._m22)));
}
// 1 = lleva camiseta (o no hay lista: vale la fila 320.z), 0 = este personaje no
// (01/01 tc7k1c, rendimiento) la lista se recorre UNA vez por vertice: antes PesTorsoInset, PesTorsoRegrow y PesTorsoTight la recorrian 4 veces, en
// todos los vertices de todas las mallas de la sombra. Mismo resultado: la primera entrada a menos de 60 cm (la lista llega 2-3 cuadros tarde: un pique)
static bool s_chShirtOk = false; static float s_chShirtHas = 1.0, s_chShirtTyp = -1.0;
void PesCharShirtFind(float3 org) {
  if (s_chShirtOk) return;
  s_chShirtOk = true; s_chShirtHas = 1.0; s_chShirtTyp = -1.0;
  if (g_torsoNeed.Load(PES_SHIRT_BASE + 1) < 0.5) return;
  int n = min((int)(g_torsoNeed.Load(PES_SHIRT_BASE) + 0.5), 64);
  if (n <= 0) return;
  s_chShirtHas = 0.0;
  [loop] for (int i = 0; i < n; i++) {
    int b = PES_SHIRT_BASE + 4 + 4 * i;
    float3 p = float3(g_torsoNeed.Load(b), g_torsoNeed.Load(b + 1), g_torsoNeed.Load(b + 2));
    float2 dd = org.xz - p.xz;
    if (dot(dd, dd) < 0.36 && abs(org.y - p.y) < 1.0) { s_chShirtHas = 1.0; s_chShirtTyp = g_torsoNeed.Load(b + 3); break; }
  }
}
float PesCharHasShirt(float3 org) { PesCharShirtFind(org); return s_chShirtHas; }
// (01/11) tipo de camiseta del personaje: -1 = no esta en la lista (o no hay lista), 0..2 = PS de la camiseta, +4 = ajustada
float PesCharShirtType(float3 org) { PesCharShirtFind(org); return s_chShirtTyp; }
// (06/12 r6b39o) Agustin: "que el torso en el pecho no se renderice al tener la remera, para evitar que se traspase"; despues
// "la union del cuello tampoco se dibuja con la remera puesta", "sin el torso dibujado con la camisa no se ve el hueco" y "no
// todo, la parte de abajo si, y los hombros". Con camiseta no se dibujan: el pecho y la espalda (lo que mira adelante o atras) y
// la union con el cuello de la cara, toda la vuelta (el pedacito del torso que sube 2 cm sobre el anillo y hasta y595 cm abajo).
// Se siguen dibujando la parte de abajo (debajo de w595 m), los hombros (10 cm desde la costura) y los costados. Medido: el cuello
// de la cara (face_high malla 0) baja hasta el borde del cuello de shirt_* (adelante 5.8 cm bajo el anillo, costados 1.1-1.9,
// atras 3.1): lo que deja ver la camiseta lo tapa el cuello de la cara, como en el juego original. Devuelve cuanto de este
// vertice (reposo) se deja de dibujar (el PS lo descarta con > 0.75). Solo en mallas que la DLL conoce (known = t127 con datos:
// torso de TorsoBody o del modelo unico; un cuello suelto como neck.fmdl no tiene datos y no se toca); |x| < 30 cm (manos fuera).
// Fila 595: x on, y cm de la union bajo el anillo (4), w cintura en m (1.10); z sin uso. El personaje tiene que estar en la lista
// de camisetas a menos de 30 cm (la lista de PesCharHasShirt acepta 60 cm por el atraso de 2-3 cuadros; aca menos, para no
// vaciar el torso de uno sin camiseta abrazado a otro)
// (23/12 vcc50i) fila 879: BRAZO BAJO LA MANGA LARGA. Agustin: "los brazos atraviesan las mangas largas y las mangas de arquero".
// Con manga larga, camiseta interior o manga de arquero el juego no carga el brazo (solo el pedacito de piel de la muneca que trae
// el fmdl de la manga); el cuerpo propio (cuerpo_u malla 4) lo dibuja siempre y asoma por la tela (en reposo hasta 9-14 mm, mas
// con el biceps, el giro del antebrazo y el relieve). La DLL (cuerpo.cpp KitClsPresent) mira cada malla del kit y, si es una manga
// larga, el tipo del personaje en la lista de camisetas lleva + 0.25. Aca: en ese personaje no se dibuja la piel que rodea el eje
// del brazo desde 1.6 cm de la costura del hombro (lo de antes queda: es el borde del torso, que llega a 0.6 cm) hasta 39 cm (lo de despues es la muneca
// que el juego si muestra: el pedacito de la manga ocupa 39.5 a 43 cm y la mano empieza en 43). Devuelve cuanto se oculta (el PS
// descarta con v5.w > 3, igual que el pecho bajo la camiseta). x879 on; y879 = 1: prueba, se le saca el brazo a todo personaje que
// este en la lista de camisetas (para ver que el mecanismo anda aunque la DLL no reconozca la manga). A menos de 30 cm de la lista.
float PesArmSleeveHide(float3 rest, float3 org) {
  float4 A = IniParams.Load(int2(879, 0));
  if (A.x < 0.5) return 0.0;
  float3 p = float3(abs(rest.x), rest.y, rest.z);
  const float3 cA = float3(0.2631, 1.3704, 0.0195), nA = float3(0.7611, -0.6432, -0.0839);
  float3 qa = p - cA; float sA = dot(qa, nA); float rA = length(qa - sA * nA);
  float arm = PesSS(0.008, 0.016, sA) * (1.0 - PesSS(0.385, 0.395, sA)) * (1.0 - PesSS(0.11, 0.13, rA));
  if (arm <= 0.0) return 0.0;
  if (IniParams.Load(int2(320, 0)).z < 0.5) return 0.0;   // la DLL: no hay camisetas en escena
  if (g_torsoNeed.Load(PES_SHIRT_BASE + 1) < 0.5) return 0.0;
  int cnt = min((int)(g_torsoNeed.Load(PES_SHIRT_BASE) + 0.5), 64);
  float dmin = 0.09, typ = -1.0;
  [loop] for (int i = 0; i < cnt; i++) {
    int b = PES_SHIRT_BASE + 4 + 4 * i;
    float3 q = float3(g_torsoNeed.Load(b), g_torsoNeed.Load(b + 1), g_torsoNeed.Load(b + 2));
    float2 dd = org.xz - q.xz; float d2 = dot(dd, dd);
    if (abs(org.y - q.y) < 1.0 && d2 < dmin) { dmin = d2; typ = g_torsoNeed.Load(b + 3); }
  }
  if (typ < 0.0) return 0.0;
  if (A.y < 0.5 && frac(typ) < 0.125) return 0.0;   // sin manga larga: el brazo se ve
  return arm;
}
float PesTorsoHideBody(float3 rest, float3 n, bool known, float3 org);
float PesTorsoHide(float3 rest, float3 n, bool known, float3 org) {
  return max(PesTorsoHideBody(rest, n, known, org), PesArmSleeveHide(rest, org));
}
float PesTorsoHideBody(float3 rest, float3 n, bool known, float3 org) {
  if (!known) return 0.0;
  float4 H = IniParams.Load(int2(595, 0));
  if (H.x < 0.5) return 0.0;
  if (rest.y <= min(H.w > 0.5 ? H.w : 1.10, 1.30 - (H.y > 0.0 ? H.y : 4.0) * 0.01)) return 0.0;   // (01/01) debajo de la cintura y de la union del cuello da 0 siempre
  if (IniParams.Load(int2(320, 0)).z < 0.5) return 0.0;   // la DLL: no hay camisetas en escena
  if (g_torsoNeed.Load(PES_SHIRT_BASE + 1) < 0.5) return 0.0;
  int cnt = min((int)(g_torsoNeed.Load(PES_SHIRT_BASE) + 0.5), 64);
  float dmin = 1e9;
  [loop] for (int i = 0; i < cnt; i++) {
    int b = PES_SHIRT_BASE + 4 + 4 * i;
    float3 q = float3(g_torsoNeed.Load(b), g_torsoNeed.Load(b + 1), g_torsoNeed.Load(b + 2));
    float2 dd = org.xz - q.xz;
    if (abs(org.y - q.y) < 1.0) dmin = min(dmin, dot(dd, dd));
  }
  if (dmin > 0.09) return 0.0;
  float3 p = float3(abs(rest.x), rest.y, rest.z);
  n *= rsqrt(max(dot(n, n), 1e-8));
  float fb = PesSS(0.30, 0.60, abs(n.z));                     // pecho / espalda (los costados quedan)
  float dU = (H.y > 0.0 ? H.y : 4.0) * 0.01;
  // (14/12 azl302) union = ULTIMO anillo del cuello de la cara (soldada); y595 cm debajo de ese anillo, toda la vuelta
  float uni = PesSS(-dU - 0.01, -dU, PesNeckRingH(rest)) * (1.0 - PesSS(0.05, 0.08, PesNeckRingOut(rest)));
  float wy = H.w > 0.5 ? H.w : 1.10;
  float tor = (1.0 - PesArmPart(rest, -0.004, 0.004)) * (1.0 - PesSS(0.30, 0.33, p.x));
  return tor * max(fb * (1.0 - PesArmPart(rest, -0.10, -0.06)) * PesSS(wy, wy + 0.05, p.y), uni);
}
// (02/11) y351 / z351: brazos de tamano original. Agustin: con el achicado del fpk (2 mm + el corrimiento del hombro) y los insets
// de las filas 320 / 351 el brazo que se ve debajo de la manga queda angosto. Desde z351 cm del hombro (fundido de 6 cm antes) el
// brazo no se mete y recupera lo que le saco el fpk; el hombro y la parte alta bajo la manga siguen como estaban (la ropa simulada
// igual choca con el brazo original, y349). y351 = cuanto (0..1), z351 = desde donde (cm a lo largo del brazo; 0 = 12 cm).
// (02/11 b) Agustin: con "solo el torso" los brazos igual se achicaban (achicado del fpk 2 mm + fila 351 hasta z351 cm del hombro).
// Con y320 = 1 el brazo desde 3-8 cm del hombro y con y320 = 3 desde 8-14 cm queda con su tamano original: no se mete y recupera
// lo del fpk, con o sin camiseta ajustada
float PesArmKeep(float3 rest) {
  float4 T = IniParams.Load(int2(320, 0));
  if (T.w < 0.5) return 0.0;
  if (T.y > 0.5 && T.y < 1.5) return PesArmPart(rest, 0.03, 0.08);   // junto a la costura el torso esta achicado (axila 14 mm): sin escalon
  if (T.y > 3.5) return 0.0;   // (07/11) pecho y espalda: el brazo no se toca
  if (T.y > 2.5) return PesArmPart(rest, 0.08, 0.14);
  return 0.0;
}
float PesArmRestore(float3 rest) {
  float4 K = IniParams.Load(int2(351, 0));
  float keep = PesArmKeep(rest);
  if (K.y <= 0.0) return keep;
  float3 q = float3(abs(rest.x), rest.y, rest.z);
  float sA = dot(q - float3(0.2631, 1.3704, 0.0195), float3(0.7611, -0.6432, -0.0839));
  float s1 = (K.z > 0.5 ? clamp(K.z, 4.0, 30.0) : 12.0) * 0.01;
  return max(keep, saturate(K.y) * smoothstep(s1 - 0.06, s1, sA) * smoothstep(0.17, 0.22, q.x));
}
// (01/11) fila 351: la camiseta ajustada no la simula el mod de ropa (queda pegada a la animacion, la piel no la puede empujar):
// en los jugadores con camiseta ajustada el torso, los hombros y el brazo bajo la manga se meten x351 mm mas (mismo fundido que
// y320 = 0: sin escalon en las costuras; cuello y cintura intactos). w351 on.
void PesTorsoTight(inout float3 mP, float3 mN, float3 rest, float3 org) {
  float4 K = IniParams.Load(int2(351, 0));
  if (K.w < 0.5 || K.x <= 0.0) return;
  if (rest.y <= 0.80) return;   // (01/01) las dos mascaras valen 0 ahi abajo: sin buscar al personaje
  if (PesCharShirtType(org) < 3.5) return;
  float4 T = IniParams.Load(int2(320, 0));   // (07/11) con y320 = 4 la ajustada se mete solo en pecho y espalda (sin tocar uniones)
  float mm = min(K.x, 15.0) * (T.y > 3.5 ? PesTorsoChestBack(rest, mN) : PesTorsoInsetSmooth(rest)) * (1.0 - PesArmRestore(rest));
  if (mm <= 0.0) return;
  mP -= mN * rsqrt(max(dot(mN, mN), 1e-8)) * (mm * 0.001);
}
void PesTorsoInset(inout float3 mP, float3 mN, float3 rest, float3 org) {
  float4 T = IniParams.Load(int2(320, 0));
  if (T.w < 0.5 || T.z < 0.5) return;
  if (rest.y <= 0.80) return;   // (01/01) todas las mascaras (y la grilla medida) valen 0 ahi abajo: sin buscar al personaje
  if (PesCharHasShirt(org) < 0.5) return;
  float mm;
  // (31/10 b) piso: x320 con el fundido de siempre (lo que Agustin confirmo que tapa), tambien en modo preciso: el mapa solo
  // suma donde lo medido pide mas (el menu Apariencia pone otra camiseta y otra pose que el partido medido)
  float base = 0.0;
  // (02/11) y320 = 3: torso, espalda y hombros (Agustin: con "solo el torso" el hombro asomaba por la remera)
  // (02/11 d) "solo el torso": pecho y espalda enteros, pero se suelta en los 4.5 cm del torso junto a la costura del hombro y la axila
  // (con x320 9 mm quedaba un escalon: el brazo mas grueso que el torso en la union; Agustin: lo que atraviesa es pecho y espalda)
  if (T.x > 0.0) base = T.x * (T.y > 3.5 ? PesTorsoChestBack(rest, mN) : (T.y > 0.5 && T.y < 1.5) ? PesTorsoMask(rest) * (1.0 - PesArmPart(rest, -0.05, -0.005)) : (T.y > 2.5 ? PesTorsoMaskA(rest, 0.08, 0.14) : PesTorsoInsetSmooth(rest)));
  mm = base;
  if (T.y > 1.5 && T.y < 2.5 && g_torsoNeed.Load(PES_NEED_NX * PES_NEED_NY * PES_NEED_NZ) > 0.5) {
    float need = PesTorsoNeed(rest);
    float m2 = (need + 1.5 * saturate(need)) * (1.0 - smoothstep(1.42, 1.50, rest.y));   // el anillo del cuello sigue soldado a la cara
    m2 = min(m2, max(T.x, 0.0) + 4.0);   // la medicion exagera en algunos puntos (piel equivocada mas cercana): tope = x320 + 4 mm (con la malla achicada, x320 0: 4 mm)
    mm = max(mm, m2);
  }
  mm *= 1.0 - PesArmRestore(rest);
  if (mm <= 0.0) return;
  float3 n = mN * rsqrt(max(dot(mN, mN), 1e-8));
  mP -= n * (min(mm, 25.0) * 0.001);
}
// (01/11) fila 349: cuanto se achico la malla de TorsoBody en ese punto (build_torso_fpk.py 9 14 2 5: pecho 9, axila 14, brazo 2,
// espalda 5 mm; panza debajo de 1.18 m intacta; cuello: z349 cm intactos desde el anillo y 3 cm de fundido, 0 = el fpk viejo de
// 2.5 cm). rest / n = reposo y normal de la malla achicada. Ajustado contra el modelo: error medio 0.5 mm, maximo 3.4 mm.
// Sirve para devolverle el tamano original al torso de los jugadores sin camiseta (x349) y para que la ropa choque con el torso
// original aunque se dibuje el achicado (y349, pes_body_cs.hlsl).
float PesShrinkSS(float x) { x = saturate(x); return x * x * (3.0 - 2.0 * x); }
float PesTorsoShrinkMM(float3 rest, float3 n) {
  float4 R = IniParams.Load(int2(349, 0));
  float3 p = float3(abs(rest.x), rest.y, rest.z);
  if (p.y < 1.18 || p.y > 1.75) return 0.0;
  n *= rsqrt(max(dot(n, n), 1e-8));
  float front = PesShrinkSS((n.z + 0.3) / 0.6);
  float base = 5.0 + 4.0 * front;
  float3 da = p - float3(0.2329, 1.3372, 0.0181);
  float wx = exp(-0.5 * dot(da, da) / (0.025 * 0.025));
  float belly = PesShrinkSS((p.y - 1.18) / 0.10);
  // distancia al anillo del cuello (14/12 azl302: el ULTIMO anillo del cuello de la cara, donde el torso esta soldado; antes el
  // collar de TorsoBody, hasta 12 cm mas arriba adelante): en el anillo el torso no se achica, asi la union no se abre
  float dn = PesNeckRingDist(rest);
  float n0 = R.z > 0.5 ? R.z * 0.01 : 0.0, n1 = R.z > 0.5 ? n0 + 0.09 : 0.025;   // (16/11) 0.03 -> 0.09: el torso nuevo (cuerpo_a/b/c, torso_shrink_suave.py) funde el cuello de 3 a 11 cm; medido con z349 1.8: media 0.2 mm, sobra max 1.7 mm (antes 7.9)
  float t = (base + (14.0 - base) * wx) * belly * PesShrinkSS((dn - n0) / (n1 - n0));
  float sA = dot(p - float3(0.2631, 1.3704, 0.0195), float3(0.7611, -0.6432, -0.0839));   // a lo largo del brazo desde el hombro
  if (sA > 0.0) { float own = 2.0 * (1.0 - PesShrinkSS((sA - 0.15) / 0.07)); t = lerp(t, own, PesShrinkSS(sA / 0.025)); }
  return t;
}
// VS de la piel: jugador SIN camiseta (lista por jugador de la fila 320, cuerpo.cpp) -> el torso y el brazo alto vuelven al tamano original
void PesTorsoRegrow(inout float3 mP, float3 mN, float3 rest, float3 org) {
  float4 R = IniParams.Load(int2(349, 0));
  if (R.w < 0.5) return;
  if (rest.y < 1.18 || rest.y > 1.75) return;   // (01/01) PesTorsoShrinkMM y la mascara de pecho valen 0 afuera: sin buscar al personaje
  // con camiseta (o sin lista): solo el brazo debajo de la manga (y351 / z351); sin camiseta: todo x349
  // (15/11, Agustin: "evita que se deforme el torso y los brazos") z327: tambien CON camiseta el torso vuelve a su tamano original
  // (la tela simulada se aparta de la piel real al dibujarse, x256 = 2). La camiseta ajustada no se simula: ahi queda el achicado.
  // (28/11) Agustin: la espalda del arquero atravesaba la camiseta en la previa ("que no atraviese, sin deformaciones notorias").
  // Medido: en reposo el torso nuevo entra en todas las camisetas (13-16 mm de holgura), pero entre los omoplatos y en el pecho
  // alto un tercio de la piel sigue a otros huesos que la tela: al llevar los hombros adelante se separan. Ahi, CON camiseta
  // (no ajustada), z327 ya no devuelve el tamano original (queda el achicado: 5 mm espalda, 9 pecho) y se mete 3 mm mas.
  // Mascara de pecho y espalda (PesTorsoChestBack: lejos del cuello, de la axila y del hombro) desde 1.24 m: todo bajo la tela
  float hasShirt = PesCharHasShirt(org), shType = PesCharShirtType(org);
  float up = (hasShirt > 0.5 && shType >= 0.0 && shType < 3.5) ? PesTorsoChestBack(rest, mN) * PesSS(1.24, 1.32, rest.y) : 0.0;
  float kS = PesArmRestore(rest);
  // (16/11, Agustin: manchas oscuras en la remera con la luz normal del Editar; con z327 = 0 se van) el torso de tamano completo queda
  // pegado a la tela y la sombra fina de los focos del Editar lo toma como si tapara la remera. En la pasada de SOMBRA (VS c6ef0c75,
  // PES_SHADOW_VS) y solo en escena de menu (w255) el torso con camiseta proyecta achicado; lo que se ve no cambia. Partido igual
  bool pesShNoZ327 = false;
#ifdef PES_SHADOW_VS
  pesShNoZ327 = IniParams.Load(int2(255, 0)).w > 0.5;
#endif
  { float z327 = IniParams.Load(int2(327, 0)).z; if (z327 > 0.0 && !pesShNoZ327 && shType < 3.5) kS = max(kS, saturate(z327) * (1.0 - up)); }
  float k = hasShirt > 0.5 ? kS : max(saturate(R.x), PesArmRestore(rest));
  float mm = PesTorsoShrinkMM(rest, mN) * k - 3.0 * up;
  if (mm == 0.0) return;
  mP += mN * rsqrt(max(dot(mN, mN), 1e-8)) * (mm * 0.001);
}
// (02/11 c) z352: CUELLO COMPLETO DE LA CARA (Agustin: "respetar el cuello completo, asi nos ahorramos problemas de costura").
// Medido en 3 caras reales: el cuello de Konami sigue debajo del anillo del torso pero ADENTRO del TorsoBody (1-4 mm en el primer
// cm, 3-8 a 1-2 cm, 5-10 a 2-4 cm, 7-18 mm mas abajo). Con TorsoBody_cuello 1.19 (CUELLO_COMPLETO: la cara ya no se corta) el
// torso de los jugadores con camiseta se hunde z352 mm desde el anillo hasta 6 cm abajo (fundido hasta 12 cm, solo alrededor
// del cuello): se ve el cuello entero de la cara y la costura queda bajo la camiseta. Sin camiseta solo 5 mm en el primer
// centimetro (fundido a 2.5 cm): el borde del torso queda debajo del cuello de la cara, sin labio. z352 = 0: apagado (usar con 1.18b)
// (14/12 azl302) APAGADO: el torso esta soldado al ultimo anillo del cuello de la cara (mismos vertices, normales y pesos). Hundir el
// torso junto al cuello abriria una rendija en la union. z352 ya no hace nada.
void PesNeckSink(inout float3 mP, float3 mN, float3 rest, float3 org) {
  return;
#if 0   // lo de antes (collar de TorsoBody)
  float4 K = IniParams.Load(int2(352, 0));
  if (K.z <= 0.0) return;
  float3 p = float3(abs(rest.x), rest.y, rest.z);
  float2 w = float2(p.x, p.z - 0.035); float rho = max(length(w), 1e-5); float c1 = w.y / rho;
  float c2 = 2.0 * c1 * c1 - 1.0, c3 = (4.0 * c1 * c1 - 3.0) * c1, c4 = 2.0 * c2 * c2 - 1.0;
  float rr = 0.07043 - 0.00015 * c1 - 0.01002 * c2 + 0.00154 * c3 + 0.00102 * c4;
  float yy = 1.53524 - 0.01994 * c1 - 0.01021 * c2 + 0.00642 * c3 - 0.00158 * c4;
  float hb = yy - p.y;                                     // cuanto debajo del anillo del cuello (m)
  float nk = PesSS(-0.004, -0.001, hb) * (1.0 - PesSS(rr + 0.04, rr + 0.07, rho));
  if (nk <= 0.0) return;
  float4 T = IniParams.Load(int2(320, 0));
  bool shirt = T.z > 0.5 && PesCharHasShirt(org) > 0.5;
  float full = min(K.z, 25.0);
  // (16/11, Agustin: en el escote en V el cuello se ve en parches claros y oscuros SOLO con la luz del editor) con z352 = 9 el torso
  // y el cuello de la cara (1-18 mm adentro del torso) quedan cruzados en el escote. Con la luz normal del menu (plana, de frente)
  // no se nota; la luz de prueba viene de arriba y rasante y las dos pieles, que miran distinto, quedan una clara y otra oscura.
  // Solo en escena de menu (w255) con la luz de prueba prendida (x297) y con camiseta: el torso se hunde 20 mm, queda todo debajo
  // del cuello de la cara y no hay cruce. En partido y con la luz apagada, z352 tal cual
  if (shirt && IniParams.Load(int2(255, 0)).w > 0.5 && IniParams.Load(int2(297, 0)).x > 0.5) full = max(full, 20.0);
  float mm = shirt ? full * (1.0 - PesSS(0.06, 0.12, hb)) : min(full, 5.0) * (1.0 - PesSS(0.005, 0.025, hb));
  mP -= mN * rsqrt(max(dot(mN, mN), 1e-8)) * (mm * nk * 0.001);
#endif
}
// el VS del cuerpo la manda en la parte fraccionaria del codigo del jugador (o6.w = 1000 + i + 0.4 * torso)
// (06/12 r6b39o) parte fraccionaria negativa (-0.02 - 0.4 * torso): el VS no pudo ponerle la base esculpida a este vertice (otra
// malla con la misma cantidad de indices que TorsoBody: el modelo unico). round() sigue dando el jugador (|frac| <= 0.42)
float PesSkinTorso(float code) { float f = code - round(code); return saturate((f < 0.0 ? -f - 0.02 : f) / 0.4); }
bool PesSkinVarMiss(float code) { return code - round(code) < -0.01; }
// (24/10 e) medicion del color de la piel (variantes con PES_HL_ACC, solo en el menu Fisico): suma de albedo en punto fijo
// (x 4095) y cantidad de pixeles, por lugar del buffer (slot * 16: r, g, b, n)
#ifdef PES_HL_ACC
void PesSkinAccum(RWByteAddressBuffer buf, uint slot, float3 c) {
  uint3 q = (uint3)(saturate(c) * 4095.0 + 0.5); uint d;
  buf.InterlockedAdd(slot * 16 + 0, q.x, d); buf.InterlockedAdd(slot * 16 + 4, q.y, d); buf.InterlockedAdd(slot * 16 + 8, q.z, d);
  buf.InterlockedAdd(slot * 16 + 12, 1u, d);
}
#endif
#endif
