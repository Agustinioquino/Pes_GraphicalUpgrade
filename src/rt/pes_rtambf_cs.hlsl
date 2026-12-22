// PES21 FX (22/12 tc7k1c) - PUENTE DX12: LUZ DE AMBIENTE CON RAYOS, pasada 2: el promedio. Pesos 1 2 3 4 3 2 1 en cada eje = dos veces un
// cuadro de 4: anula justo el reparto de 4 x 4 de la pasada 1. Solo mezcla pixeles de la misma superficie (1 / z es lineal sobre un plano).
//   t2 profundidad, t5 crudo -> u3 (media resolucion, lo lee la composicion en t65)
#include "pes_rt_inc.hlsli"
Texture2D<float4> g_raw : register(t5);
RWTexture2D<float4> g_out : register(u3);
groupshared float4 gs_v[196]; groupshared float gs_z[196]; groupshared uint gs_any;
float Grad(float a, float c, float b) {   // a = antes, b = despues; el lado con el salto mas chico (0 = cielo, no sirve)
  if (a <= 0.0 && b <= 0.0) return 0.0;
  if (a <= 0.0) return b - c;
  if (b <= 0.0) return c - a;
  return abs(b - c) < abs(c - a) ? b - c : c - a;
}
[numthreads(8, 8, 1)]
void main(uint3 id : SV_DispatchThreadID, uint3 gid : SV_GroupID, uint3 gt : SV_GroupThreadID, uint gi : SV_GroupIndex) {
  if (gi == 0) { RtSetup(); gs_any = 0; }
  GroupMemoryBarrierWithGroupSync();
  const int2 lo = int2(g_vpXY), hi = min(int2(g_vpXY + g_vpWH), int2(g_dim)) - 1, base = int2(gid.xy) * 8 - 3;
  for (uint k = gi; k < 196; k += 64) {
    const int2 h = base + int2(k % 14, k / 14), p = h * 2;
    const bool in_ = all(h >= 0) && all(h < int2(g_amb.xy)) && all(p >= lo) && all(p <= hi);
    const float d = in_ ? g_depth[p] : 0.0; const float4 v = in_ ? g_raw[h] : 0.0;
    gs_v[k] = v; gs_z[k] = IsSky(d) ? 0.0 : gs_iz.x * d + gs_iz.y;
    if (any(v > 0.0005)) InterlockedOr(gs_any, 1u);
  }
  GroupMemoryBarrierWithGroupSync();
  if (any(id.xy >= g_amb.xy)) return;
  const int2 c = int2(gt.xy) + 3; const float z = gs_z[c.y * 14 + c.x];
  if (gs_any == 0 || z <= 0.0) { g_out[id.xy] = 0.0; return; }   // lejos de los jugadores no hay nada que promediar
  const float2 g = float2(Grad(gs_z[c.y * 14 + c.x - 1], z, gs_z[c.y * 14 + c.x + 1]), Grad(gs_z[(c.y - 1) * 14 + c.x], z, gs_z[(c.y + 1) * 14 + c.x]));
  const float tol = 0.008 * z; float4 sum = 0.0; float ws = 0.0;
  [loop] for (int y = -3; y <= 3; y++) [loop] for (int x = -3; x <= 3; x++) {
    const int k2 = (c.y + y) * 14 + c.x + x; const float zs = gs_z[k2];
    if (zs <= 0.0) continue;
    const float w = float((4 - abs(x)) * (4 - abs(y))) * saturate(2.0 - abs(zs - (z + dot(g, float2(x, y)))) / tol);
    sum += gs_v[k2] * w; ws += w;
  }
  g_out[id.xy] = sum / ws;   // el del centro siempre entra: ws >= 16
}
