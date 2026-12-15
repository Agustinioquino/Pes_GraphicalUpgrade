// PES21 FX (14/12 tc7k1c) buffer de grosor y curvatura horneados de la piel (skinthk.cpp, pes_skinthk.hlsli). Repite el dibujo de la
// piel de la cara (5ce3 / ce188) con la profundidad del juego en modo IGUAL: copia el texel del mapa horneado (t0, puesto por la DLL)
// en el pixel de pantalla. Firma de entrada = la de 5ce3 (pes_skinthkb_ps.hlsl = la de ce188, con PES_FACE_UV2).
SamplerState g_samplerLinear_Clamp_s : register(s11);
Texture2D<float4> g_PesThkMap : register(t0);
void main(
  float4 v0 : SV_Position0,
  float4 v1 : COLOR0,
#ifdef PES_FACE_UV2
  float4 v2in : TEXCOORD0,
#else
  float2 v2 : TEXCOORD0,
  float2 w2 : TEXCOORD9,
#endif
  float4 v3 : TEXCOORD4,
  float4 v4 : TEXCOORD5,
  float4 v5 : TEXCOORD6,
  float4 v6 : TEXCOORD7,
  float4 v7 : TEXCOORD8,
#ifdef PES_FACE_UV2
  float2 w2 : TEXCOORD9,
#endif
  float4 pR : TEXCOORD10,
  float4 pD : TEXCOORD11,
  out float4 o0 : SV_Target0)
{
#ifdef PES_FACE_UV2
  float2 v2 = v2in.zw;
#endif
  float4 t = g_PesThkMap.SampleLevel(g_samplerLinear_Clamp_s, v2.xy, 0);
  // (14/12 q6o44g) A entre 0.6 y 0.9 = mapa PROPIO de la cara (skinown.cpp): B trae la oclusion; se deja pasar como 0.75
  o0 = float4(t.xyz, t.w > 0.5 ? (t.w < 0.9 ? 0.75 : 1.0) : 0.0);
}
