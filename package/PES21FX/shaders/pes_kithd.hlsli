// (13/12 359zia) KIT EN ALTA SOLO CERCA: el kit y el brillo en 4K de kits_hd (DLL, kits_hd.cpp) llegan en t45 / t46 en vez de pisar
// t0 / t2. Fila 634 la escribe la DLL cada cuadro (no va al ini):
//   x = distancia real a la camara (m) hasta donde se usa la 4K = la del jugador numero "jugadores_4k" mas cercano (kits_hd.ini),
//       nunca mas lejos que "distancia_4k"; 0 = ningun jugador cerca: todo con la textura del juego
//   y = ancho del paso suave (m), z = jugadores que entran (informativo), w = 1 limite activo (0 / fila vacia = sin limite)
// El mismo factor (pesKitNear) baja las normales y el material propios (escudo, detalles, dorsal) de los jugadores lejanos.
#ifndef PES_KITHD_HLSLI
#define PES_KITHD_HLSLI
Texture2D<float4> pesKitBsm4k : register(t45);   // kit en 4K (UV del kit)
Texture2D<float4> pesKitSrm4k : register(t46);   // brillo en 4K (UV del kit)
static float pesKitNear = 1.0;
bool PesKitHdTex(Texture2D<float4> t) { float w, h; t.GetDimensions(w, h); return w > 1.5; }
float PesKitHdNear(float3 toEye)
{
  float4 R = IniParams.Load(int2(634, 0));
  if (R.w < 0.5) return 1.0;
  return saturate((R.x - length(toEye)) / max(R.y, 0.05));
}
// misma lectura que el juego (SampleBias) con los gradientes calculados afuera de la rama
float4 PesKitDiffuse(Texture2D<float4> g, SamplerState s, float2 uv, float bias)
{
  float4 c = g.SampleBias(s, uv, bias);
  float2 dx = ddx(uv) * exp2(bias), dy = ddy(uv) * exp2(bias);
  if (pesKitNear > 0.001 && PesKitHdTex(pesKitBsm4k)) c = lerp(c, pesKitBsm4k.SampleGrad(s, uv, dx, dy), pesKitNear);
  return c;
}
float2 PesKitSrm(Texture2D<float4> g, SamplerState s, float2 uv, float bias)
{
  float2 c = g.SampleBias(s, uv, bias).xy;
  float2 dx = ddx(uv) * exp2(bias), dy = ddy(uv) * exp2(bias);
  if (pesKitNear > 0.001 && PesKitHdTex(pesKitSrm4k)) c = lerp(c, pesKitSrm4k.SampleGrad(s, uv, dx, dy).xy, pesKitNear);
  return c;
}
#endif
