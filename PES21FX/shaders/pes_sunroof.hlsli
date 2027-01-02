// PES21 FX (22/12 tc7k1c) - SOMBRA PRECALCULADA DEL ESTADIO (tribunas y techo) leida con las texturas y matrices de la pasada del sol que copia la
// DLL (grass.cpp SwNoteSun). Salio tal cual de pes_grass.hlsli (09/12 wn91iz) para que la composicion 619b use la MISMA cuenta en el rebote de luz
// con rayos: a la sombra de la tribuna no rebota sol. Se incluye despues de declarar IniParams.
#ifndef PES_SUNROOF_HLSLI
#define PES_SUNROOF_HLSLI
#include "pes_estadio.hlsli"   // (24/12) la sombra del estadio con rayos
cbuffer PESSunWorldCB : register(b10) { float4 g_pesSW[74]; }   // [0..29] b2 de la pasada del sol, [30..43] su b5, [44..73] b2 de 619b
Texture2D<float4> PESSWRoof : register(t38);   // t4 (momentos de la sombra precalculada del estadio)
Texture2D<float4> PESSWMask : register(t39);   // t5 (mascara de esa sombra)
float4 PESSWBil(Texture2D<float4> t, float2 uv, uint w, uint h) {
  float2 tc = uv * float2(w, h) - 0.5; float2 fl = floor(tc); float2 f = tc - fl; int2 i0 = (int2)fl, lim = int2(w - 1, h - 1);
  float4 a = t.Load(int3(clamp(i0, 0, lim), 0)), b = t.Load(int3(clamp(i0 + int2(1, 0), 0, lim), 0));
  float4 c = t.Load(int3(clamp(i0 + int2(0, 1), 0, lim), 0)), d = t.Load(int3(clamp(i0 + int2(1, 1), 0, lim), 0));
  return lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y);
}
// sombra precalculada del estadio, igual que b8a2 (pesRoofN: sin su piso), con la alineacion de w337 (PESShadowAlign) y el m_view de la pasada del sol
// juego = lo que dice solo el mapa del juego (para las vistas de prueba)
float PESSWRoofVis2(float3 pv, out float juego) {
  juego = 1.0;
  uint w = 0, h = 0; PESSWRoof.GetDimensions(w, h);
  if (w < 2 || h < 2) return 1.0;
  float on = IniParams.Load(int2(337, 0)).w; float3 pa = pv;
  if (on > 0.5) {
    float sg = on > 1.5 ? -1.0 : 1.0;
    float3 V0 = g_pesSW[8].xyz, V1 = g_pesSW[9].xyz, V2 = g_pesSW[10].xyz;   // (mv._m00, _m10, _m20) ... como PESShadowAlign
    float3 qa;
    qa.x = (V0.x * V0.x + V1.x * V0.y + V2.x * V0.z) * pv.x + (V0.x * V1.x + V1.x * V1.y + V2.x * V1.z) * pv.y + (V0.x * V2.x + V1.x * V2.y + V2.x * V2.z) * pv.z;
    qa.y = (V0.y * V0.x + V1.y * V0.y + V2.y * V0.z) * pv.x + (V0.y * V1.x + V1.y * V1.y + V2.y * V1.z) * pv.y + (V0.y * V2.x + V1.y * V2.y + V2.y * V2.z) * pv.z;
    qa.z = (V0.z * V0.x + V1.z * V0.y + V2.z * V0.z) * pv.x + (V0.z * V1.x + V1.z * V1.y + V2.z * V1.z) * pv.y + (V0.z * V2.x + V1.z * V2.y + V2.z * V2.z) * pv.z;
    pa = sg * qa;
  }
  float4 L4 = g_pesSW[43];
  float4 r7 = pa.x * g_pesSW[39] + pa.y * g_pesSW[40] + pa.z * g_pesSW[41] + g_pesSW[42];
  if (abs(r7.w) < 1e-6) return 1.0;
  float3 q = r7.xyz / r7.w;
  float2 uv = saturate(float2(0.5 * q.x + 0.5, -0.5 * q.y + 0.5));
  float2 m = PESSWBil(PESSWRoof, uv, w, h).xy;
  float d = exp2(28.8539009 * (1.0 - (L4.z + q.z)));
  float v = 1.0;
  if (m.x < d) { float var = max(m.y - m.x * m.x, 0.0); float dd = d - m.x; v = var / max(dd * dd + var, 1e-12); v = saturate((v - 0.001 - L4.w) / max(1.0 - L4.w, 1e-4)); }
  uint mw = 0, mh = 0; PESSWMask.GetDimensions(mw, mh);
  float mk = (mw > 0 && mh > 0) ? PESSWBil(PESSWMask, uv, mw, mh).x : 1.0;
  juego = v * mk;
  v = PESEstSol(v, g_pesSW[20].xyz + float3(dot(pv, g_pesSW[8].xyz), dot(pv, g_pesSW[9].xyz), dot(pv, g_pesSW[10].xyz)));   // (24/12) la misma que usa la pasada del sol
  return v * mk;
}
float PESSWRoofVis(float3 pv) { float j; return PESSWRoofVis2(pv, j); }
#endif
