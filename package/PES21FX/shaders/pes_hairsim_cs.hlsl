// PES21 FX (22/12) - movimiento del pelo en vivo, en la placa (ver pes_hairsim.hlsli). Se compila 4 veces con HS_PASS:
//  0 = borra las sumas de los mechones, 1 = suma el giro de cada hebra en su mechon, 2 = un paso de cada hebra, 3 = corrimiento de cada nodo
//      respecto del peinado (para dibujar), en el cuadro actual y el anterior
#ifndef HS_PASS
#define HS_PASS 2
#endif
#include "pes_hairsim_head.hlsli"
cbuffer PESHairSim : register(b0) { HsEnv g_hs; uint4 g_hsN; }     // N: hebras, mechones, 1 = arrancar del peinado, 1 = cuadro nuevo
StructuredBuffer<HsStrand> g_hsStrand : register(t0);
StructuredBuffer<float4> g_hsNode : register(t1);
Buffer<uint> g_hsCount : register(t2);                                // hebras de cada mechon
RWStructuredBuffer<HsState> g_hsState : register(u0);
RWStructuredBuffer<int> g_hsSum : register(u1);                       // 3 enteros por mechon y tramo, 1/65536 de radian
RWStructuredBuffer<float4> g_hsOff : register(u2);                    // xyz = corrimiento actual, el anterior va en la segunda mitad
#define HS_NODE(i) g_hsNode[i]
#define HS_STATE(i) g_hsState[i]
float3 HsMean(uint c, int j) { uint b = (c * 13u + (uint)j) * 3u; return float3(g_hsSum[b], g_hsSum[b + 1], g_hsSum[b + 2]) * (1.0 / 65536.0 / max((float)g_hsCount[c], 1.0)); }
#define HS_MEAN(c, j) HsMean(c, j)
#include "pes_hairsim.hlsli"
#if HS_PASS == 0
[numthreads(64, 1, 1)] void main(uint3 id : SV_DispatchThreadID) { if (id.x < g_hsN.y * 39u) g_hsSum[id.x] = 0; }
#elif HS_PASS == 1
[numthreads(64, 1, 1)] void main(uint3 id : SV_DispatchThreadID) {
  uint i = id.x + id.y * 4096u; if (i >= g_hsN.x || g_hsN.z) return; HsStrand S = g_hsStrand[i];
  [loop] for (uint j = 0; j + 1 < S.n; j++) { int3 v = int3(round(clamp(g_hsState[S.first + j].th, -8.0, 8.0) * 65536.0)); uint b = (S.cid * 13u + j) * 3u, o;
    InterlockedAdd(g_hsSum[b], v.x, o); InterlockedAdd(g_hsSum[b + 1], v.y, o); InterlockedAdd(g_hsSum[b + 2], v.z, o); } }
#elif HS_PASS == 2
[numthreads(64, 1, 1)] void main(uint3 id : SV_DispatchThreadID) { uint i = id.x + id.y * 4096u; if (i < g_hsN.x) HsStep(g_hsStrand[i], g_hs, g_hsN.z != 0); }
#else
[numthreads(64, 1, 1)] void main(uint3 id : SV_DispatchThreadID) {
  uint i = id.x + id.y * 4096u; if (i >= g_hsN.x) return; HsStrand S = g_hsStrand[i]; uint half_, st; g_hsOff.GetDimensions(half_, st); half_ /= 2u;
  float3 c = 0.0, x0 = g_hsNode[S.first].xyz, X = x0; g_hsOff[S.first] = 0.0; g_hsOff[half_ + S.first] = 0.0;
  [loop] for (uint j = 0; j + 1 < S.n; j++) { uint a = S.first + j; float3 x1 = g_hsNode[a + 1].xyz; HsState q = g_hsState[a]; c += q.th; X += HsRod(c, x1 - x0) * (1.0 + q.ex); x0 = x1;
    float4 v = float4(X - x1, 0.0); if (any(isnan(v)) || dot(v.xyz, v.xyz) > 0.0064) v = 0.0;             // nunca mas de 8 cm
    g_hsOff[half_ + a + 1] = g_hsN.z ? v : g_hsOff[a + 1]; g_hsOff[a + 1] = v; } }
#endif
