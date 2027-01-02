// PES21 FX (19/12 kwjiz1, rehecho 22/12 tc7k1c) - PUENTE DX12 (rtshadow.cpp): el D3D11 del juego no abre BUFFERS creados en D3D12 (log de
// Agustin 19/12 11:29: OpenSharedResource1 0x80070057), asi que la geometria cruza como TEXTURA RGBA32F de 4096 de ancho: texel i = float4 i
// del buffer de rayos (0..29 = b2 del G-buffer con m_projectionView en 0..3, 30 = hacia el sol en el mundo, 32.. = vertices en el mundo).
// Los vertices ya llegan en el mundo, elegidos y todos seguidos (pes_rt_gs.hlsli). El buffer empieza cada cuadro en cero: donde w = 0 no hay mas.
// Los lugares que sobran son triangulos sin area, los tres vertices en el primer punto que entro: ningun rayo los toca y no agrandan la caja de la
// escena. (Con x = NaN, que segun DXR es un triangulo inactivo, la prueba en WARP daba sombra en toda la caja de los jugadores.)
cbuffer RtPack : register(b0) { uint g_total; uint g_sunPv; uint g_max; uint g_pad; };   // lugares de este cuadro, cascada del sol, tamano del buffer
Buffer<float4> g_so : register(t0);
Buffer<float4> g_sceneB2 : register(t1);
Buffer<float4> g_pv : register(t2);   // 8 float4 por cascada: 0..3 m_projectionView (mundo -> recorte), 4..7 m_view (mundo -> luz)
RWTexture2D<float4> g_out : register(u0);
RWBuffer<uint> g_cnt : register(u1);  // cuantos vertices entraron (la DLL lo lee unos cuadros despues)
bool Sano(float4 c) { return c.w > 0.5 && all(abs(c.xyz) < 1e4) && all((asuint(c.xyz) & 0x7f800000u) != 0x7f800000u); }
[numthreads(256, 1, 1)]
void main(uint3 id : SV_DispatchThreadID) {
  const uint i = id.x;
  if (i == 31u) { uint a = 0u, b = g_max; [loop] while (a < b) { const uint m = (a + b) >> 1; if (g_so[m].w != 0.0) a = m + 1u; else b = m; } g_cnt[0] = a; }
  if (i >= 32u + g_total) return;
  float4 o = float4(0, 0, 0, 0);
  if (i < 30u) o = g_sceneB2[i];
  else if (i == 30u) {   // la luz mira a lo largo de +z de su vista: el sol esta del otro lado (y siempre arriba)
    float3 s = -g_pv[g_sunPv * 8u + 6u].xyz; const float l = length(s);
    s = l > 1e-4 ? s / l : float3(0, 0, 0); o = float4(s.y < 0.0 ? -s : s, 1.0);
  } else if (i >= 32u) { const uint v = i - 32u, t = v / 3u * 3u;   /* (02/01) un vertice roto no llega a la escena de rayos, y se lleva a su triangulo entero: con uno solo quedaba una raya hasta otro jugador */
    o = Sano(g_so[t]) && Sano(g_so[t + 1u]) && Sano(g_so[t + 2u]) ? float4(g_so[v].xyz, 1.0) : float4(all(abs(g_so[3].xyz) < 1e4) ? g_so[3].xyz : float3(0, 0, 0), 0.0); }
  g_out[uint2(i & 4095u, i >> 12)] = o;
}
