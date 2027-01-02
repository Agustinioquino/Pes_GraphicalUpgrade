// PES21 FX - GTAO (07/12 mlg551, rendimiento): prepasada a resolucion completa que guarda, por pixel, la profundidad lineal
// (R32F, la misma cuenta que LinZ() del GTAO) y la marca de pasto del G-buffer (R8: 1 = pasto). El GTAO y su desenfoque leen
// esto en cada muestra en vez de la profundidad D32S8 + division y del G-buffer de normales. El resultado no cambia.
//   t0 profundidad, t1 normal del G-buffer; b2 escena.
// (31/12 tc7k1c, rendimiento) tercera salida (RG16_SNORM): la normal geometrica (la de NgAt() del GTAO) en octaedro. El GTAO la reconstruia
// en cada pixel para el y para 16 vecinos (84 lecturas de profundidad, mas que la propia busqueda de horizontes); asi son 33.
// (0, 0) = sin vecinos validos: seria una normal que mira hacia el fondo, que nunca se ve.
cbuffer cPSScene : register(b2) {
  float4x4 m_projectionView; float4x4 m_projection; float4x4 m_view; float4x4 m_shadowProjection; float4x4 m_shadowProjection2;
  float4 m_eyepos; float4 m_projectionParam; float4 m_viewportSize; float4 m_exposure; float4 m_fogParam[3]; float4 m_fogColor;
  float4 m_cameraCenterOffset; float4 m_shadowMapResolutions;
};
Texture2D<float4> inDepth : register(t0);
Texture2D<float4> inNrm   : register(t1);
cbuffer cPSSystem : register(b0) { float4 m_param; float4 m_renderInfo; float4 m_renderBuffer; float4 m_dominantLightDir; float4 m_timeParam; };
#include "pes_vista.hlsli"
SamplerState sPoint : register(s0);
struct LZOut { float z : SV_Target0; float turf : SV_Target1; float2 ng : SV_Target2; };
float LinZ(float2 uv) { return m_projectionParam.z / (inDepth.SampleLevel(sPoint, uv, 0).x - m_projectionParam.w); }
float3 PosV(float2 uv, float z) { return float3((PesUvAPant(uv) - m_cameraCenterOffset.xy) * m_projectionParam.xy * z, z); }
float2 OctN(float2 uv, float z0) {   // la misma cuenta que NgAt() de pes_gtao_ps.hlsl
  if (z0 < 0.05 || z0 > 300.0) return 0.0;
  float2 pxn = m_renderBuffer.zw; float3 Pc = PosV(uv, z0);
  float zL = LinZ(uv - float2(pxn.x, 0)), zR = LinZ(uv + float2(pxn.x, 0)), zU = LinZ(uv - float2(0, pxn.y)), zD = LinZ(uv + float2(0, pxn.y));
  float3 dx = abs(zR - z0) < abs(z0 - zL) ? PosV(uv + float2(pxn.x, 0), zR) - Pc : Pc - PosV(uv - float2(pxn.x, 0), zL);
  float3 dy = abs(zD - z0) < abs(z0 - zU) ? PosV(uv + float2(0, pxn.y), zD) - Pc : Pc - PosV(uv - float2(0, pxn.y), zU);
  float3 n = cross(dx, dy); float tolN = 0.05 * z0;
  if (!(dot(n, n) > 1e-14 && min(abs(zR - z0), abs(z0 - zL)) < tolN && min(abs(zD - z0), abs(z0 - zU)) < tolN)) return 0.0;
  n = normalize(n); if (dot(n, Pc) > 0) n = -n;
  float2 e = n.xy / (abs(n.x) + abs(n.y) + abs(n.z));
  if (n.z < 0) e = (1 - abs(e.yx)) * (e.xy >= 0 ? 1 : -1);
  return e;
}
LZOut main(float4 pos : SV_Position, float2 uv : TEXCOORD0) {
  LZOut o;
  o.z = m_projectionParam.z / (inDepth.SampleLevel(sPoint, uv, 0).x - m_projectionParam.w);
  o.turf = ((((uint)(inNrm.SampleLevel(sPoint, uv, 0).z * 1023.0 + 0.5)) & 15u) == 3u) ? 1.0 : 0.0;
  o.ng = OctN(uv, o.z);
  return o;
}
