// PES21 FX (19/12 kwjiz1) - PUENTE DX12, prueba 1: SOMBRA DEL SOL CON TRAZADO DE RAYOS (rtshadow.cpp + src/rt/pes_rtshadow_cs.hlsl)
// Un dispositivo D3D12 propio arma una escena de rayos con los triangulos de la pasada de sombras de los jugadores mas cercanos, en el
// MUNDO, y traza por pixel un rayo hacia el sol. La visibilidad (1 = al sol) llega en t64 a las 5 pasadas del sol (a748 / b8a2 / d514 /
// de64 / e9c1) y se mezcla aca con la sombra dinamica (despues de la sombra por personaje, antes de nubes / techo / mascara del estadio).
//   800 (ini): x = 1 prende (fila vacia = apagado), y fuerza 0..1 (0 = 1), z = 1 vista de prueba (solo la sombra de rayos, sin el mapa del
//              juego), w miles de triangulos (0 = 300)
//   810 (ini): x cuanto reemplaza a la sombra borrosa del juego en el pasto, pegado a la de los rayos (0 = entero, 0..1, negativo = nada, solo suma)
//   801 (DLL): x = 1 hay mascara (22/12: siempre la de este cuadro, o blanca si no se trazo), y modo, z ms de GPU, w miles de triangulos
#ifndef PES_RTSHADOW_HLSLI
#define PES_RTSHADOW_HLSLI
Texture2D<float2> PESRtShadow : register(t64);
#ifndef PES_RT_DBG
#define PES_RT_DBG
static float2 g_pesRtDbg = float2(1.0, -1.0);   // (22/12 tc7k1c) vista 14 "rayos contra el mapa": x sombra del mapa del juego, y la de los rayos (-1 = no hubo)
#endif
// (31/12) fila 912: cuanto cubren los rayos a este pixel de jugador (0 = no se trazo, no entro en la escena o esta lejos: ahi sigue el atlas)
float PESRtCover(float2 uv) {
  if (IniParams.Load(int2(912, 0)).x < 0.5 || IniParams.Load(int2(800, 0)).x < 0.5 || IniParams.Load(int2(801, 0)).x < 0.5) return 0.0;
  uint w, h; PESRtShadow.GetDimensions(w, h); if (w < 16 || h < 16) return 0.0;
  const float y = PESRtShadow.Load(int3(min((int2)(uv * float2(w, h)), int2(w, h) - 1), 0)).y, f = IniParams.Load(int2(800, 0)).y;
  return saturate((y - 0.51) / 0.49) * (f > 0.0 ? saturate(f) : 1.0);
}
float PESRtShadowApply(float xMap, float2 uv) {
  float4 U = IniParams.Load(int2(800, 0)); g_pesRtDbg = float2(xMap, -1.0);
  if (U.x < 0.5 || IniParams.Load(int2(801, 0)).x < 0.5) return xMap;
  uint w, h; PESRtShadow.GetDimensions(w, h);
  if (w < 16 || h < 16) return xMap;                               // neutra 1x1 (no hubo trazado este cuadro)
  const float2 m = PESRtShadow.Load(int3(min((int2)(uv * float2(w, h)), int2(w, h) - 1), 0)); const float v = IniParams.Load(int2(894, 0)).w > 0.5 ? m.x : sqrt(saturate(m.x));   // (24/12) el juego eleva esto al cuadrado: sin la raiz la penumbra salia mas dura y mas oscura que la real (w894 = 1: como antes)
  g_pesRtDbg.y = v;
  if (U.z > 0.5) return v;                                         // vista de prueba: solo los rayos
  float k = U.y > 0.0 ? saturate(U.y) : 1.0;
  const float R = IniParams.Load(int2(810, 0)).x, rep = R > 0.0 ? saturate(R) : (R < 0.0 ? 0.0 : 1.0), vk = lerp(1.0, v, k);
  const float my = IniParams.Load(int2(912, 0)).x < 0.5 ? m.y : m.y > 0.5 ? 0.0 : m.y / 0.49;   // (31/12) con la fila 912 la mitad de arriba es la cobertura de los jugadores
  return lerp(min(xMap, vk), vk, my * rep * k);
}
#endif
