// PES21 FX (19/12 kwjiz1, rehecho 22/12 tc7k1c) - PUENTE DX12: SOMBRA DEL SOL CON TRAZADO DE RAYOS, pasada 1 (DXR 1.1, RayQuery en compute)
// Lo compila dxc (cs_6_5) al armar la DLL (CMakeLists.txt) y queda dentro de la d3d11.dll (rtshadow.cpp). NO va con los shaders del
// paquete: fxc no conoce RayQuery.
//   t0 escena de rayos (TLAS de 1 instancia identidad; BLAS = triangulos en el MUNDO de la pasada de sombras de los jugadores cercanos)
//   t1 geometria: bytes 0..479 = b2 del G-buffer de este cuadro (c0..c3 = m_projectionView, fila j en los bytes 16 j); 480..495 = hacia el sol
//      en el mundo (sale de la vista de la luz de la cascada, pes_rt_pack_cs); desde 512 los vertices
//   t2 profundidad del juego copiada a R32F
//   u1 salida: x visibilidad 0..1, y ancho de la penumbra en pixeles (0 = al sol), z 1 / profundidad de vista (0 = cielo o fuera de la vista),
//      w solo en el pasto: al sol = -(fuerza de los rayos ahi), en sombra = 10 + altura en metros del que tapa; 0 en todo lo demas
//      (31/12, fila 912) sobre un jugador que SI esta en la escena de rayos: 0.01..1 = cuanto valen los rayos ahi
// Un rayo por pixel al CENTRO del sol, siempre el mismo (Agustin: "ten en cuenta como puede vibrar no queremos eso"): la penumbra la
// hace la pasada 2 (pes_rtfilter_cs) con la distancia al que tapa.
#include "pes_rt_inc.hlsli"
#include "pes_rt_sun.hlsli"   // g_scene y el rayo
RWTexture2D<float4> g_raw : register(u1);

[numthreads(8, 8, 1)]
void main(uint3 id : SV_DispatchThreadID, uint gi : SV_GroupIndex) {
  if (gi == 0) RtSetup();
  GroupMemoryBarrierWithGroupSync();
  if (any(id.xy >= g_dim)) return;
  int2 p = int2(id.xy);
  const int2 lo = int2(g_vpXY), hi = min(int2(g_vpXY + g_vpWH), int2(g_dim)) - 1;
  float d = any(p < lo) || any(p > hi) ? 0.0 : g_depth[p];
  if (IsSky(d)) { g_raw[p] = float4(1, 0, 0, 0); return; }
  float3 P = WorldAt(p, d);
  if (!RtOk(P) || !RtOk(gs_eye) || !RtOk(gs_sun.xyz)) { g_raw[p] = float4(1, 0, 0, 0); return; }
  float3 toEye = gs_eye - P; const float dist = length(toEye);
  const float vz = max(dot(gs_w, float4(P, 1.0)), 0.01), iz = 1.0 / vz;
  const float fade = g_k * (1.0 - smoothstep(0.9 * g_maxView, 1.05 * g_maxView, dist));
  const float3 L = gs_sun.xyz;
  if (fade <= 0.003 || L.y < 0.03) { g_raw[p] = float4(1, 0, iz, 0); return; }
  const RtSur sur = RtSurface(p, P, lo, hi); const bool ground = sur.ground;
  float t; const float w = RtBlock(sur, L, t); const bool hit = t >= 0.0;
  const float cov = g_ext.x > 0.5 && sur.on ? clamp(fade, 0.01, 1.0) : 0.0;
  if (!hit) { g_raw[p] = float4(1, 0, iz, ground ? -fade : cov); return; }
  g_raw[p] = float4(1.0 - w * fade, w > 0.003 ? t * g_coneTan * gs_px * iz : 0.0, iz, ground ? 10.0 + clamp(P.y + t * L.y, 0.0, 5.0) : cov);
}
