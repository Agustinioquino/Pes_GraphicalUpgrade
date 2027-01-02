// PES21 FX (27/10) - cuello de las caras reales fundido con el torso de TorsoBody (fila 322; brazos.cpp enlaza torso_N en t29).
// Las caras reales traen un pedazo de cuello que el modulo de Sider (TorsoBody_cuello.lua) corta en el borde del torso y cuya
// textura funde con un color FIJO por tono. Ese color no es el que el torso tiene en pantalla (textura propia del usuario,
// tono propio del jugador, "cuerpo del color de la cara"): quedaba una franja de otro color con el borde marcado.
// Aca, en los PS de la cara (5ce3 / ce188), la franja de los ultimos y322 mm del cuello sobre la union toma el color medio del
// propio torso_N justo abajo de la union (adelante el escote, atras la nuca), conservando el detalle de la cara (poros,
// vello: se corrige el promedio, no el texel), y despues lleva el tono del CUERPO del jugador (no el de la cara). Asi el
// cuello termina en el color exacto con el que se dibuja el torso. x322 prendido, y322 alto de la franja (mm), z322 cuanto,
// w322 = 1 pinta la franja de rojo (diagnostico).
// Borde del torso por angulo alrededor del cuello: serie en cos(k * angulo) ajustada al anillo LOOP de TorsoBody_cuello.lua
// 1.14 (48 puntos; error maximo 3 mm): y = 1.53392 - 0.02134 c1 - 0.0075 c2 + 0.00721 c3 - 0.0029 c4.

#include "pes_neck_ring.hlsli"
// peso de la franja (1 en la union, 0 a 'ramp' metros arriba); rest = posicion de reposo (x, y, z) del vertice
// (14/12 azl302) la union es el ULTIMO anillo del cuello de la cara (pes_neck_ring.hlsli), ya no el collar de TorsoBody
float PesCollarW(float3 rest, float ramp) {
  if (rest.y > 1.70 || rest.y < 1.36) return 0.0;
  if (PesNeckRingOut(rest) > 0.04) return 0.0;
  float h = PesNeckRingH(rest);
  return 1.0 - smoothstep(0.0, max(ramp, 0.003), h);
}
// color medio (lineal) del torso de TorsoBody justo abajo de la union, segun el angulo: escote y nuca del atlas del torso,
// mip de 128 px. (14/12 azl302) union nueva: escote en la punta de la V (anillo en uv 0.25 / 0.174 -> 1.5 cm abajo, v 0.185;
// antes v 0.10) y nuca (anillo en v 0.051 -> v 0.056; antes 0.05), medidos en el cuerpo_u soldado
float3 PesCollarTorso(Texture2D<float4> torso, SamplerState s, float3 rest) {
  float2 w = float2(abs(rest.x), rest.z - 0.0565); float r = max(length(w), 1e-4); float c1 = w.y / r;
  float3 f = torso.SampleLevel(s, float2(0.25, 0.185), 5.0).xyz, b = torso.SampleLevel(s, float2(0.75, 0.056), 5.0).xyz;
  return lerp(b, f, 0.5 + 0.5 * c1);
}
// promedio de la cara en ese punto (mip de 64 px, ya fundido por el modulo de Sider) -> factor por canal para llevarlo al torso
float3 PesCollarRatio(Texture2D<float4> face, SamplerState s, float2 uv, float3 target) {
  uint fw = 0, fh = 0; face.GetDimensions(fw, fh);
  float mip = max(log2(max((float)fw, 64.0)) - 6.0, 0.0);
  float3 mean = face.SampleLevel(s, uv, mip).xyz;
  return clamp(target / max(mean, 0.002), 0.25, 4.0);
}
// (27/10 d) VS de la cabeza (faab87ee / 455eb97b): la base del cuello de la cara se hunde por debajo de la piel del torso.
// El corte del modulo de Sider (48 puntos, hasta 3 mm de error) dejaba un borde serruchado de cuello apoyado sobre el pecho y
// el trapecio. Hundido y323 mm hacia adentro (por su normal) abajo de la union y fundido hasta z323 mm arriba, el torso tapa ese
// borde y la union visible pasa a ser el borde liso del torso. Solo la cara del partido (no la sombra). y323 = 0 apagado.
// (14/12 azl302) APAGADO: con el torso soldado al ultimo anillo del cuello, la base del cuello de la cara ES el borde del torso
// (mismos vertices). Hundirla abriria una rendija en la union. y323 ya no hace nada.
float3 PesCollarSink(float3 rest, float3 n) {
  return float3(0, 0, 0);
#if 0   // lo de antes (collar de TorsoBody)
  float4 C = IniParams.Load(int2(322, 0)), S = IniParams.Load(int2(323, 0));
  if (C.x < 0.5 || S.y <= 0.0) return float3(0, 0, 0);
  float w = PesCollarW(rest, (S.z > 0.0 ? S.z : 12.0) * 0.001);
  if (w <= 0.0) return float3(0, 0, 0);
  return -n * rsqrt(max(dot(n, n), 1e-8)) * (min(S.y, 15.0) * 0.001 * w);
#endif
}
