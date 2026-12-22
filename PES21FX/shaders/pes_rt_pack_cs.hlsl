// PES21 FX (19/12 kwjiz1, rehecho 22/12 tc7k1c) - PUENTE DX12 (rtshadow.cpp): el D3D11 del juego no abre BUFFERS creados en D3D12 (log de
// Agustin 19/12 11:29: OpenSharedResource1 0x80070057), asi que la geometria cruza como TEXTURA RGBA32F de 4096 de ancho: texel i = float4 i
// del buffer de rayos (0..29 = b2 del G-buffer con m_projectionView en 0..3, 30 = hacia el sol en el mundo, 32.. = vertices en el mundo).
// Los vertices llegan en el RECORTE de su cascada (la salida del VS del juego tal cual, con su b2 puesto): aca vuelven al mundo con la
// inversa de m_projectionView de esa cascada, copiada en la misma lista. Antes se cambiaba el b2 por una identidad y salian en la vista de
// la LUZ (m_viewWorld de la pasada de sombras ya la trae): los rayos chocaban contra gente corrida de lugar.
cbuffer RtPack : register(b0) { uint g_total; uint g_n; uint2 g_pad; uint4 g_r[256]; };   // malla: destino, origen en g_so, vertices, cascada (g_pv)
Buffer<float4> g_so : register(t0);
Buffer<float4> g_sceneB2 : register(t1);
Buffer<float4> g_pv : register(t2);   // 8 float4 por cascada: 0..3 m_projectionView (mundo -> recorte), 4..7 m_view (mundo -> luz)
RWTexture2D<float4> g_out : register(u0);
[numthreads(256, 1, 1)]
void main(uint3 id : SV_DispatchThreadID) {
  const uint i = id.x;
  if (i >= 32u + g_total) return;
  float4 o;
  if (i == 30u) {   // la luz mira a lo largo de +z de su vista: el sol esta del otro lado (y siempre arriba)
    float3 s = -g_pv[g_r[0].w * 8u + 6u].xyz; const float l = length(s);
    s = l > 1e-4 ? s / l : float3(0, 0, 0); o = float4(s.y < 0.0 ? -s : s, 1.0);
  } else if (i < 32u) o = i < 30u ? g_sceneB2[i] : float4(0, 0, 0, 0);
  else {
    const uint v = i - 32u; uint a = 0u, b = g_n;   // malla con el ultimo destino <= v
    [loop] while (b - a > 1u) { const uint m = (a + b) >> 1; if (g_r[m].x <= v) a = m; else b = m; }
    const uint4 r = g_r[a]; const float4 c = g_so[r.y + (v - r.x)];
    const float4 r0 = g_pv[r.w * 8u], r1 = g_pv[r.w * 8u + 1u], r2 = g_pv[r.w * 8u + 2u];
    const float3 c0 = cross(r1.xyz, r2.xyz), c1 = cross(r2.xyz, r0.xyz), c2 = cross(r0.xyz, r1.xyz);
    const float det = dot(r0.xyz, c0); const float3 q = c.xyz / (abs(c.w) > 1e-6 ? c.w : 1.0) - float3(r0.w, r1.w, r2.w);
    o = float4(abs(det) > 1e-20 ? (c0 * q.x + c1 * q.y + c2 * q.z) / det : float3(0, -1000, 0), 1.0);
  }
  g_out[uint2(i & 4095u, i >> 12)] = o;
}
