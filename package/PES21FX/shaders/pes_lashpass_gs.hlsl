// PES21 FX (08/12 esonaq) pestanas con hebras 3D (w562 = 2): GS puesto en el dibujo de la TIRA ORIGINAL del juego (VS 66917213, PS
// del juego f0d74b9c). Antes la tira se dibujaba con un PS que descartaba todo (pes_lashhide_ps) y, como las hebras solo salen con
// el ojo grande en pantalla, de lejos no quedaba ninguna pestana (Agustin 08/12: "por ahora las pestanas no se ven"). Ahora cada
// triangulo de la tira pasa TAL CUAL (mismos datos al PS del juego: color, alfa tramado, G-buffer) salvo donde el GS de las hebras
// dibuja (misma regla, pes_lashhair_near.hlsli, con la misma profundidad del triangulo).
cbuffer cVSScene : register(b2)
{
  float4 m_projectionView[4];
  float4 m_projection[4];
  float4 m_view[4];
  float4 m_shadowProjection[4];
  float4 m_shadowProjection2[4];
  float4 m_eyepos;
  float4 m_projectionParam;
  float4 m_viewportSize;
  float4 m_exposure;
  float4 m_fogParam[3];
  float4 m_fogColor;
  float4 m_cameraCenterOffset;
  float4 m_shadowMapResolutions;
}
Texture1D<float4> IniParams : register(t120);
#include "pes_lashhair_near.hlsli"

struct LashV {   // salida del VS 66917213 (en este orden) = entrada del PS del juego
  float4 pos : SV_Position0;
  float4 c1 : COLOR0;
  float2 uv : TEXCOORD0;
  float2 ww : TEXCOORD9;
  float3 tng : TEXCOORD5;
  float3 btg : TEXCOORD6;
  float3 nrm : TEXCOORD7;
  float4 clipCP : TEXCOORD8;
};

// igual que UnprojV de pes_lashhair_gs.hlsl (la misma profundidad del triangulo: las dos mitades de la regla coinciden)
float3 UnprojV(float4 c) {
  float3 r0 = m_projection[0].xyz, r1 = m_projection[1].xyz, r3 = m_projection[3].xyz;
  float3 b = float3(c.x - m_projection[0].w, c.y - m_projection[1].w, c.w - m_projection[3].w);
  float3 c0 = cross(r1, r3), c1 = cross(r3, r0), c2 = cross(r0, r1);
  float det = dot(r0, c0);
  if (abs(det) < 1e-12) return float3(0, 0, 0);
  return (c0 * b.x + c1 * b.y + c2 * b.z) / det;
}

[maxvertexcount(3)]
void main(triangle LashV v[3], inout TriangleStream<LashV> outS)
{
  float4 P = IniParams.Load(int2(562, 0));
  float4 P75 = IniParams.Load(int2(75, 0));
  if (P.w >= 1.5 && P.w < 2.5) {
    float zc = (UnprojV(v[0].pos).z + UnprojV(v[1].pos).z + UnprojV(v[2].pos).z) / 3.0;
    if (PesLashHairNear(zc, P75.z)) return;   // aca van las hebras
  }
  outS.Append(v[0]); outS.Append(v[1]); outS.Append(v[2]);
  outS.RestartStrip();
}
