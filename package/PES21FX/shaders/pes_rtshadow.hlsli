// PES21 FX (19/12 kwjiz1) - PUENTE DX12, prueba 1: SOMBRA DEL SOL CON TRAZADO DE RAYOS (rtshadow.cpp + src/rt/pes_rtshadow_cs.hlsl)
// Un dispositivo D3D12 propio arma una escena de rayos con los triangulos de la pasada de sombras de los jugadores cercanos (los mismos
// dibujos que repite la sombra por personaje, en el MUNDO) y traza, por pixel, rayos hacia el disco del sol. La visibilidad (1 = al sol)
// llega en t64 a las 5 pasadas del sol (a748 / b8a2 / d514 / de64 / e9c1) y se mezcla aca con la sombra dinamica (despues de la sombra
// por personaje, antes de nubes / techo / mascara del estadio).
//   800 (ini): x = 1 prende (fila vacia = apagado), y fuerza 0..1 (0 = 1), z = 1 vista de prueba (solo la sombra de rayos, sin el mapa del
//              juego), w rayos por pixel (0 = 1, max 4)
//   801 (DLL): x = 1 hay mascara valida, y modo (1 = mismo cuadro, 2 = cuadro anterior), z ms de GPU del trazado, w miles de triangulos
#ifndef PES_RTSHADOW_HLSLI
#define PES_RTSHADOW_HLSLI
Texture2D<float> PESRtShadow : register(t64);
float PESRtShadowApply(float xMap, float2 uv) {
  float4 U = IniParams.Load(int2(800, 0));
  if (U.x < 0.5 || IniParams.Load(int2(801, 0)).x < 0.5) return xMap;
  uint w, h; PESRtShadow.GetDimensions(w, h);
  if (w < 16 || h < 16) return xMap;                               // neutra 1x1 (no hubo trazado este cuadro)
  float v = PESRtShadow.Load(int3(min((int2)(uv * float2(w, h)), int2(w, h) - 1), 0)).x;
  if (U.z > 0.5) return v;                                         // vista de prueba: solo los rayos
  float k = U.y > 0.0 ? saturate(U.y) : 1.0;
  return min(xMap, lerp(1.0, v, k));
}
#endif
