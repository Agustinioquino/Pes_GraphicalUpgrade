// PES21 FX (22/12 tc7k1c) - PUENTE DX12: LUZ DE AMBIENTE CON RAYOS, el promedio. Se compila dos veces:
//   PASO 1: t5 crudo -> u3. Pesos 1 2 3 4 3 2 1 en cada eje = dos veces un cuadro de 4: anula justo el reparto de 4 x 4 del trazado.
//   PASO 2: lo mismo salteando de a uno, y despues se junta con lo del cuadro anterior en el mismo punto del mundo. En la prueba sin el juego,
//   con la camara corrida menos de un pixel, los cuerpos cambiaban 1.7 % por cuadro (tiemblan); asi 0.35 %, menos que la imagen exacta.
//   El cuadro anterior solo vale si ahi habia la misma superficie y la diferencia es chica: lo que cambia de verdad pasa entero y no deja estela.
// Solo mezcla pixeles de la misma superficie (1 / z es lineal sobre un plano).
//   t2 profundidad, t5 entrada, t6 / t7 luz y 1 / z del cuadro anterior -> u3 salida (paso 2: lo que lee la composicion en t65), u4 / u5 para el
//   cuadro que viene, u6 camara de los dos cuadros (64 bytes cada una, g_ambF.z dice cual es la de este)
#include "pes_rt_inc.hlsli"
#ifndef PASO
#define PASO 1
#endif
#define LADO (8 + 6 * PASO)
Texture2D<float4> g_in : register(t5);
RWTexture2D<float4> g_out : register(u3);
groupshared float4 gs_v[LADO * LADO]; groupshared float gs_z[LADO * LADO]; groupshared uint gs_any;
#if PASO == 2
Texture2D<float4> g_hist : register(t6);
Texture2D<float> g_histZ : register(t7);
RWTexture2D<float4> g_histOut : register(u4);
RWTexture2D<float> g_histZOut : register(u5);
RWByteAddressBuffer g_cam : register(u6);
groupshared float4 gs_p[4];   // m_projectionView del cuadro anterior
groupshared uint gs_cut;       // 1 = corte de camara (otra direccion o se corrio mas de 1 m): no se usa el cuadro anterior
#endif
float Grad(float a, float c, float b) {   // a = antes, b = despues; el lado con el salto mas chico (0 = cielo, no sirve)
  if (a <= 0.0 && b <= 0.0) return 0.0;
  if (a <= 0.0) return b - c;
  if (b <= 0.0) return c - a;
  return abs(b - c) < abs(c - a) ? b - c : c - a;
}
[numthreads(8, 8, 1)]
void main(uint3 id : SV_DispatchThreadID, uint3 gid : SV_GroupID, uint3 gt : SV_GroupThreadID, uint gi : SV_GroupIndex) {
  if (gi == 0) {
    RtSetup(); gs_any = 0;
#if PASO == 2
    const uint now = g_ambF.z > 0.5 ? 64u : 0u, old = 64u - now;
    for (uint r = 0; r < 4; r++) gs_p[r] = asfloat(g_cam.Load4(old + r * 16));
    const float4 E = float4(gs_eye, 1.0);
    const float mv = max(abs(dot(gs_p[3], E)), max(abs(dot(gs_p[0], E)) / max(length(gs_p[0].xyz), 1e-6), abs(dot(gs_p[1], E)) / max(length(gs_p[1].xyz), 1e-6)));
    gs_cut = (mv < 1.0 && dot(gs_p[3].xyz, gs_m[3].xyz) > 0.97 * length(gs_p[3].xyz) * length(gs_m[3].xyz)) ? 0u : 1u;   // (NaN = corte)
    if (all(gid == 0)) for (uint q = 0; q < 4; q++) g_cam.Store4(now + q * 16, asuint(gs_m[q]));
#endif
  }
  GroupMemoryBarrierWithGroupSync();
  const int2 lo = int2(g_vpXY), hi = min(int2(g_vpXY + g_vpWH), int2(g_dim)) - 1, base = int2(gid.xy) * 8 - 3 * PASO;
  for (uint k = gi; k < LADO * LADO; k += 64) {
    const int2 h = base + int2(k % LADO, k / LADO), p = h * 2;
    const bool in_ = all(h >= 0) && all(h < int2(g_amb.xy)) && all(p >= lo) && all(p <= hi);
    const float d = in_ ? g_depth[p] : 0.0; const float4 v = in_ ? g_in[h] : 0.0;
    gs_v[k] = v; gs_z[k] = IsSky(d) ? 0.0 : gs_iz.x * d + gs_iz.y;
    if (any(abs(v) > 0.0005)) InterlockedOr(gs_any, 1u);
  }
  GroupMemoryBarrierWithGroupSync();
  if (any(id.xy >= g_amb.xy)) return;
  const int2 c = int2(gt.xy) + 3 * PASO; const float z = gs_z[c.y * LADO + c.x];
  float4 res = 0.0;
  if (gs_any != 0 && z > 0.0) {   // lejos de los jugadores no hay nada que promediar
    const float2 g = float2(Grad(gs_z[c.y * LADO + c.x - 1], z, gs_z[c.y * LADO + c.x + 1]), Grad(gs_z[(c.y - 1) * LADO + c.x], z, gs_z[(c.y + 1) * LADO + c.x]));
    const float tol = 0.008 * z; float4 sum = 0.0; float ws = 0.0;
    [loop] for (int y = -3; y <= 3; y++) [loop] for (int x = -3; x <= 3; x++) {
      const int2 o = int2(x, y) * PASO; const int k2 = (c.y + o.y) * LADO + c.x + o.x; const float zs = gs_z[k2];
      if (zs <= 0.0) continue;
      const float w = float((4 - abs(x)) * (4 - abs(y))) * saturate(2.0 - abs(zs - (z + dot(g, float2(o)))) / tol);
      sum += gs_v[k2] * w; ws += w;
    }
    res = sum / ws;   // el del centro siempre entra: ws >= 16
  }
#if PASO == 2
  [branch] if (gs_cut == 0 && g_ambF.y < 0.999 && z > 0.0) {
    const int2 p = int2(id.xy) * 2; const float4 W = float4(WorldAt(p, g_depth[p]), 1.0);
    const float3 q = float3(dot(gs_p[0], W), dot(gs_p[1], W), dot(gs_p[3], W));   // el mismo punto del mundo en la camara de antes; q.z = profundidad de vista
    if (q.z > 0.05) {
      const float2 px = g_vpXY + float2(q.x / q.z * 0.5 + 0.5, 0.5 - q.y / q.z * 0.5) * g_vpWH, hp = (px - 0.5) * 0.5;
      const int2 b = int2(floor(hp)); const float2 f = hp - float2(b); float4 hs = 0.0; float hw = 0.0;
      [unroll] for (int i = 0; i < 4; i++) {
        const int2 o = int2(i & 1, i >> 1), t = b + o;
        if (any(t < 0) || any(t >= int2(g_amb.xy))) continue;
        const float zo = g_histZ[t]; if (zo <= 0.0 || abs(zo * q.z - 1.0) > 0.02) continue;   // otra superficie
        const float w = (o.x ? f.x : 1.0 - f.x) * (o.y ? f.y : 1.0 - f.y); hs += g_hist[t] * w; hw += w;
      }
      if (hw > 0.1) {
        hs /= hw; const float3 dc = abs(res.xyz - hs.xyz); const float df = max(abs(res.w - hs.w), 3.0 * max(dc.x, max(dc.y, dc.z)));
        res = lerp(hs, res, lerp(g_ambF.y, 1.0, smoothstep(0.08, 0.25, df)));
      }
    }
  }
  g_histOut[id.xy] = res; g_histZOut[id.xy] = z;
#endif
  g_out[id.xy] = res;
}
