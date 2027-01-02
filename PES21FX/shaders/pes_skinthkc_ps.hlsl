// PES21 FX (15/12 tc7k1c) GROSOR, CURVATURA Y CAVIDAD HORNEADOS DE BRAZOS Y MANOS (tools/sss_mapas/hornear_grosor_cuerpo.py ->
// textures\pes_body_thick_arm.dds, en la UV de la textura arm). Agustin 15/12: "estos sss tienen mapa para el grosor de la piel?".
// Como pes_skinthk_ps (la cara) con la firma del PS de la piel del cuerpo aa7d1833 (VS 1c02a92a): la DLL repite cada dibujo de brazos y
// manos sobre el buffer de grosor (t62 de las pasadas del sol y de la composicion), profundidad IGUAL, el mapa en t0.
// A = 0.663 donde hay piel: cuenta como "mapa propio" (oclusion horneada en la luz de ambiente, fila 645) con la pelusa pareja (619b).
SamplerState g_samplerLinear_Clamp_s : register(s11);
Texture2D<float4> g_PesThkMap : register(t0);
void main(
  float4 v0 : SV_Position0,
  float4 v1 : COLOR0,
  float2 v2 : TEXCOORD0,
  float2 w2 : TEXCOORD9,
  float4 v3 : TEXCOORD4,
  float4 v4 : TEXCOORD5,
  float4 v5 : TEXCOORD6,
  float4 v6 : TEXCOORD7,
  float4 v7 : TEXCOORD8,
  float4 pR : TEXCOORD10,
  out float4 o0 : SV_Target0)
{
  float4 t = g_PesThkMap.SampleLevel(g_samplerLinear_Clamp_s, v2.xy, 0);
  o0 = float4(t.xyz, t.w > 0.3 ? 0.663 : 0.0);
}
