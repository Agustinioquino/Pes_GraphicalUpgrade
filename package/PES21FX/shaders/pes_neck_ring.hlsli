#ifndef PES_NECK_RING_HLSLI
#define PES_NECK_RING_HLSLI
// PES21 FX (14/12 azl302) - ULTIMO ANILLO DEL CUELLO de las caras, la union nueva con el torso.
// Agustin 14/12: "la union esta muy arriba, deberia unirse con las ultimas caras del cuello" y "arregla lo que cambie el shader
// ahora que la union es distinta". El borde de abajo del cuello de la cara (face_high mallas 0 y 4) es un anillo de 24 vertices
// IGUAL en todas las caras reales medidas (52836, 7511, 55649: < 0.4 mm; la 55649 trae 48 = los 24 + los puntos medios). Baja en
// V adelante hasta el esternon (y 1.385) y atras queda en 1.525. El torso del modelo unico (cuerpo_u) termina justo ahi, soldado
// vertice a vertice (misma posicion, normal y pesos: tools/fox/torso/cuello/soldar_cuello.py).
// Antes cada shader tenia su propio anillo del collar de TorsoBody (y ~1.51-1.56, series en cos del angulo): todo lo que se
// apagaba, hundia o pintaba "en la union" pasa a medirse desde este anillo.
// Media vuelta (x >= 0; el otro lado es igual) por angulo alrededor del eje vertical que pasa por (x 0, z 0.0565):
// (angulo en radianes: 0 adelante, pi atras; alto y en m; radio en m), en el reposo.
static const float3 kPesNeckRing[13] = {
  float3(0.0000, 1.3854, 0.0937), float3(0.3194, 1.4310, 0.0798), float3(0.7583, 1.4715, 0.0748), float3(1.1102, 1.4866, 0.0889),
  float3(1.2410, 1.4907, 0.1015), float3(1.3280, 1.4975, 0.1017), float3(1.5004, 1.5159, 0.0989), float3(1.6932, 1.5303, 0.0982),
  float3(1.8891, 1.5447, 0.1012), float3(2.0976, 1.5500, 0.1060), float3(2.3377, 1.5426, 0.1033), float3(2.6673, 1.5309, 0.1015),
  float3(3.1416, 1.5249, 0.0934) };
// (alto del anillo, radio del anillo) en el angulo de este punto de reposo; rho = radio del punto
float2 PesNeckRingAt(float3 rest, out float rho) {
  float2 w = float2(abs(rest.x), rest.z - 0.0565); rho = max(length(w), 1e-5);
  float th = atan2(w.x, w.y);
  float3 a = kPesNeckRing[0], b = kPesNeckRing[1];
  [unroll] for (int i = 1; i < 12; i++) { if (th > kPesNeckRing[i].x) { a = kPesNeckRing[i]; b = kPesNeckRing[i + 1]; } }
  return lerp(a.yz, b.yz, saturate((th - a.x) / max(b.x - a.x, 1e-4)));
}
// alto sobre el anillo (m; negativo = debajo)
float PesNeckRingH(float3 rest) { float rho; return rest.y - PesNeckRingAt(rest, rho).x; }
// cuanto mas afuera del anillo (m; negativo = adentro)
float PesNeckRingOut(float3 rest) { float rho; float2 R = PesNeckRingAt(rest, rho); return rho - R.y; }
// distancia al anillo por abajo y por afuera (0 en el anillo, arriba o adentro); para fundidos alrededor de la union
float PesNeckRingDist(float3 rest) {
  float rho; float2 R = PesNeckRingAt(rest, rho);
  return length(float2(max(rho - R.y, 0.0), min(rest.y - R.x, 0.0)));
}
#endif
