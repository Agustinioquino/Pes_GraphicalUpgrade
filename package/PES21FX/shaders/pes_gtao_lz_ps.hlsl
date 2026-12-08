// PES21 FX - GTAO (07/12 mlg551, rendimiento): prepasada a resolucion completa que guarda, por pixel, la profundidad lineal
// (R32F, la misma cuenta que LinZ() del GTAO) y la marca de pasto del G-buffer (R8: 1 = pasto). El GTAO y su desenfoque leen
// esto en cada muestra en vez de la profundidad D32S8 + division y del G-buffer de normales. El resultado no cambia.
//   t0 profundidad, t1 normal del G-buffer; b2 escena.
cbuffer cPSScene : register(b2) {
  float4x4 m_projectionView; float4x4 m_projection; float4x4 m_view; float4x4 m_shadowProjection; float4x4 m_shadowProjection2;
  float4 m_eyepos; float4 m_projectionParam; float4 m_viewportSize; float4 m_exposure; float4 m_fogParam[3]; float4 m_fogColor;
  float4 m_cameraCenterOffset; float4 m_shadowMapResolutions;
};
Texture2D<float4> inDepth : register(t0);
Texture2D<float4> inNrm   : register(t1);
SamplerState sPoint : register(s0);
struct LZOut { float z : SV_Target0; float turf : SV_Target1; };
LZOut main(float4 pos : SV_Position, float2 uv : TEXCOORD0) {
  LZOut o;
  o.z = m_projectionParam.z / (inDepth.SampleLevel(sPoint, uv, 0).x - m_projectionParam.w);
  o.turf = ((((uint)(inNrm.SampleLevel(sPoint, uv, 0).z * 1023.0 + 0.5)) & 15u) == 3u) ? 1.0 : 0.0;
  return o;
}
