// PES21 FX (24/12 tc7k1c) - EL ESTADIO EN LOS RAYOS, 1: el sol sobre la cancha. Cuanto del disco del sol se ve desde cada punto del piso (3 cm), con
// las tribunas y el techo de verdad: borde nitido cerca de lo que tapa y ancho lejos (a 50 m, medio metro), como en la realidad.
// Lo que esta mas arriba (jugadores, pelota) lee el punto del piso al que apunta su mismo rayo de sol: entre medio no hay estadio.
// 9 rayos por punto (centro y borde del disco); donde no opinan igual, 64 mas. Siempre los mismos: sin ruido. Lo compila dxc (cs_6_5).
#include "pes_est_inc.hlsli"
RWTexture2D<unorm float> g_out : register(u0);
[numthreads(8, 8, 1)]
void main(uint3 id : SV_DispatchThreadID) {
  const uint2 p = id.xy + uint2(0, g_n.z);
  if (any(p >= g_n.xy)) return;
  const float2 xz = g_reg.xy + (float2(p) + 0.5) / float2(g_n.xy) * g_reg.zw;
  const float3 O = float3(xz.x, 0.01, xz.y), L = g_sun.xyz; float3 T, B; Basis(L, T, B);
  uint hit = Blocked(O, L, 0.0) ? 1 : 0;
  [loop] for (uint i = 0; i < 8; i++) { float s, c; sincos(i * 0.78539816, s, c); hit += Blocked(O, normalize(L + (T * c + B * s) * (g_sun.w * 0.97)), 0.0) ? 1 : 0; }
  if (hit == 0 || hit == 9) { g_out[p] = hit ? 0.0 : 1.0; return; }
  uint h2 = 0;
  [loop] for (uint k = 0; k < 64; k++) { float s, c; sincos(k * 2.3999632, s, c); const float r = sqrt((float(k) + 0.5) / 64.0) * g_sun.w; h2 += Blocked(O, normalize(L + (T * c + B * s) * r), 0.0) ? 1 : 0; }
  g_out[p] = 1.0 - float(h2) / 64.0;
}
