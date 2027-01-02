// PES21 FX (03/12 55gg2s) PESTANAS 3D en el ATLAS de sombra de las cabezas (headshadow.cpp, t30). Agustin: "esas pestanas con sombras
// reales" (sobre el ojo y el parpado). La tira de pestanas del juego (VS 66917213, ya curvada y en capas por el VS: fila 562) se
// dibuja otra vez, por cabeza, en el atlas: este GS pasa cada triangulo de la vista de la camara a la caja de la cabeza (la misma
// cuenta que las cejas: PesAtlasClip) y el PS (pes_lashat_ps) descarta segun el alfa de la textura de pestanas DE ESA CARA (t0 del
// dibujo), con un tramado estable: la pasada del sol (b8a2 / e9c1, PESHeadShadowMix) lee el atlas para el parpado Y el ojo (el ojo
// tambien esta en el G-buffer), con el PCF del atlas como penumbra. No toca la boca ni otra malla.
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
cbuffer PESAtlasBox : register(b12) { float4x4 g_pesAtlasPV; }

struct LashV {   // salida del VS 66917213 (en este orden)
  float4 pos : SV_Position0;
  float4 c1 : COLOR0;
  float2 uv : TEXCOORD0;
  float2 ww : TEXCOORD9;
  float3 tng : TEXCOORD5;
  float3 btg : TEXCOORD6;
  float3 nrm : TEXCOORD7;
  float4 clipCP : TEXCOORD8;
};
struct AtOut { float4 pos : SV_Position; float2 uv : TEXCOORD0; };

float3 UnprojV(float4 c) {   // clip de la camara -> vista (filas x, y, w de la proyeccion)
  float3 r0 = m_projection[0].xyz, r1 = m_projection[1].xyz, r3 = m_projection[3].xyz;
  float3 b = float3(c.x - m_projection[0].w, c.y - m_projection[1].w, c.w - m_projection[3].w);
  float3 c0 = cross(r1, r3), c1 = cross(r3, r0), c2 = cross(r0, r1);
  float det = dot(r0, c0);
  if (abs(det) < 1e-12) return float3(0, 0, 0);
  return (c0 * b.x + c1 * b.y + c2 * b.z) / det;
}
void PesAtlasBasis(out float4 cx, out float4 cy, out float4 cw) {   // igual que pes_brow_gs.hlsli
  float4 PV0 = m_projectionView[0], PV1 = m_projectionView[1], PV2 = m_projectionView[2], PV3 = m_projectionView[3];
  float4 P0 = m_projection[0], P2 = m_projection[2], P3 = m_projection[3], P1 = m_projection[1];
  // (06/12 a4dd8m) antes estaba TRASPUESTA (columna .w de cada registro): devolvia un punto basura a cientos de metros con escala
  // hasta x360 (cintas gigantes en el atlas = sombra mal y posible TDR). Igual que pes_face_tess.hlsli (registro k = fila k del clip)
  cw = PV3;
  cx = (PV0 - P0.z * cw - float4(0, 0, 0, P0.w)) / (abs(P0.x) > 1e-6 ? P0.x : 1e-6);
  cy = (PV1 - P1.z * cw - float4(0, 0, 0, P1.w)) / (abs(P1.y) > 1e-6 ? P1.y : 1e-6);
}
float4 PesAtlasClip(float3 pv) {
  float4 cx, cy, cw; PesAtlasBasis(cx, cy, cw);
  float3x3 R = float3x3(cx.xyz, cy.xyz, cw.xyz);
  float3 q = pv - float3(cx.w, cy.w, cw.w);
  float3 c0 = cross(R[1], R[2]), c1 = cross(R[2], R[0]), c2 = cross(R[0], R[1]);
  float det = dot(R[0], c0); det = abs(det) > 1e-8 ? det : 1e-8;
  float3 w = (c0 * q.x + c1 * q.y + c2 * q.z) / det;
  float4 c = mul(float4(w, 1.0), g_pesAtlasPV);
  c.z += 9.99999975e-005 * c.w;
  return c;
}

[maxvertexcount(3)]
void main(triangle LashV v[3], inout TriangleStream<AtOut> outS)
{
  [unroll] for (int i = 0; i < 3; i++) {
    AtOut o;
    o.pos = PesAtlasClip(UnprojV(v[i].pos));
    o.uv = v[i].uv;
    outS.Append(o);
  }
}
