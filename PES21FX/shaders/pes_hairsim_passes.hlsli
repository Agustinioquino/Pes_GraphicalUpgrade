// PES21 FX (22/12) - movimiento del pelo en vivo, en la placa (cuentas en pes_hairsim.hlsli; DLL: hairsim.cpp). Una vez por cuadro, y todas las
// pasadas que dibujan el pelo (sombras, G-buffer, mapa de opacidad, pasada propia) leen el mismo resultado (pes_hairsim_vs.hlsli, t114).
//  0 = borra las sumas de los mechones, 1 = suma el giro de cada hebra en su mechon, 2 = un paso de cada hebra madre,
//  3 = corrimiento de cada nodo de las madres respecto del peinado, guardado en un lugar (2 en vivo y 18 para repeticiones hacia atras),
//  5 = mezcla de dos lugares (camara lenta, hacia atras) mas la diferencia que se absorbe al cambiar de fuente, 4 = corrimiento y giro de cada nodo de los pelos que se dibujan
#include "pes_hairsim_head.hlsli"
cbuffer PESHairSim : register(b0) { float4 g_hsC[15]; uint4 g_hsN; float4 g_hsO; uint4 g_hsM; float4 g_hsX; }   // N: hebras, mechones, nodos que se dibujan, 1 = arranca del peinado. O: jugador en el mundo, 1 = anda. M: lugares a y b, lugar donde guardar, nodos de las madres. X: mezcla, cuanto queda de la diferencia, 1 = tomarla ahora, 2 = corte
uint HsS16(float v) { return (uint)(int)round(clamp(v * 400000.0, -32767.0, 32767.0)) & 0xffffu; }                  // +-8.19 cm en 16 bits
uint2 HsPack(float3 v) { return uint2(HsS16(v.x) | (HsS16(v.y) << 16), HsS16(v.z)); }
float3 HsUnpack(uint2 q) { return float3((int)(q.x << 16) >> 16, (int)q.x >> 16, (int)(q.y << 16) >> 16) * 2.5e-6; }
#if HS_PASS <= 2
RWStructuredBuffer<int> g_hsSum : register(u1);                       // 3 enteros por mechon y tramo, 1/65536 de radian
#endif
#if HS_PASS >= 1 && HS_PASS <= 4
StructuredBuffer<HsStrand> g_hsStrand : register(t0);
StructuredBuffer<float4> g_hsNode : register(t1);
#endif
#if HS_PASS >= 1 && HS_PASS <= 3
RWStructuredBuffer<HsState> g_hsState : register(u0);
#endif
#if HS_PASS == 0
[numthreads(64, 1, 1)] void main(uint3 id : SV_DispatchThreadID) { if (id.x < g_hsN.y * 39u) g_hsSum[id.x] = 0; }
#elif HS_PASS == 1
[numthreads(64, 1, 1)] void main(uint3 id : SV_DispatchThreadID) {
  uint i = id.x; if (i >= g_hsN.x || g_hsN.w) return; HsStrand S = g_hsStrand[i];
  [loop] for (uint j = 0; j + 1 < S.n; j++) { int3 v = int3(round(clamp(g_hsState[S.first + j].th, -8.0, 8.0) * 65536.0)); uint b = (S.cid * 13u + j) * 3u, o;
    InterlockedAdd(g_hsSum[b], v.x, o); InterlockedAdd(g_hsSum[b + 1], v.y, o); InterlockedAdd(g_hsSum[b + 2], v.z, o); } }
#elif HS_PASS == 2
Buffer<uint> g_hsCount : register(t2);                                // hebras de cada mechon
#define HS_NODE(i) g_hsNode[i]
#define HS_STATE(i) g_hsState[i]
float3 HsMean(uint c, int j) { uint b = (c * 13u + (uint)j) * 3u; return float3(g_hsSum[b], g_hsSum[b + 1], g_hsSum[b + 2]) * (1.0 / 65536.0 / max((float)g_hsCount[c], 1.0)); }
#define HS_MEAN(c, j) HsMean(c, j)
#include "pes_hairsim.hlsli"
HsHead HsH(int k) { HsHead h; h.r0 = g_hsC[k].xyz; h.r1 = g_hsC[k + 1].xyz; h.r2 = g_hsC[k + 2].xyz; h.p = g_hsC[k + 3].xyz; return h; }
[numthreads(64, 1, 1)] void main(uint3 id : SV_DispatchThreadID) {
  HsEnv E; E.h0 = HsH(0); E.h1 = HsH(4); E.h2 = HsH(8); E.wdir = g_hsC[12].xyz; E.wbase = g_hsC[12].w; E.wgust = g_hsC[13].x; E.wturb = g_hsC[13].y; E.t = g_hsC[13].z; E.dt = g_hsC[13].w; E.zk = g_hsC[14].x; E.mem = g_hsC[14].y; E.calm = g_hsC[14].z; uint rv = (uint)g_hsC[14].w; E.rev = (float)(rv & 1u); E.flip = (float)(rv >> 1);
  if (id.x < g_hsN.x) HsStep(g_hsStrand[id.x], E, g_hsN.w != 0); }
#elif HS_PASS == 3
RWStructuredBuffer<uint2> g_hsSave : register(u2);
#include "pes_hairsim_rod.hlsli"
[numthreads(64, 1, 1)] void main(uint3 id : SV_DispatchThreadID) {
  if (id.x >= g_hsN.x) return; HsStrand S = g_hsStrand[id.x]; float3 c = 0.0, x0 = g_hsNode[S.first].xyz, X = x0; uint o = g_hsM.z * g_hsM.w; g_hsSave[o + S.first] = 0u;
  [loop] for (uint j = 0; j + 1 < S.n; j++) { uint a = S.first + j; float3 x1 = g_hsNode[a + 1].xyz; HsState q = g_hsState[a]; c += q.th; X += HsRod(c, x1 - x0) * (1.0 + q.ex); x0 = x1; g_hsSave[o + a + 1] = HsPack(any(isnan(X)) ? float3(0.0, 0.0, 0.0) : X - x1); } }
#elif HS_PASS == 5
StructuredBuffer<uint2> g_hsSave : register(t4);
RWStructuredBuffer<uint2> g_hsDif : register(u1);
RWStructuredBuffer<float4> g_hsOff : register(u2);
[numthreads(64, 1, 1)] void main(uint3 id : SV_DispatchThreadID) {
  uint i = id.x, n = g_hsM.w; if (i >= n) return; float3 v = lerp(HsUnpack(g_hsSave[g_hsM.x * n + i]), HsUnpack(g_hsSave[g_hsM.y * n + i]), g_hsX.x);
  if (g_hsX.z > 1.5) g_hsDif[i] = 0u; else if (g_hsX.z > 0.5) g_hsDif[i] = HsPack(g_hsOff[i].xyz - v);
  g_hsOff[i] = float4(v + HsUnpack(g_hsDif[i]) * g_hsX.y, 0.0); }
#else
// cada pelo que se dibuja es mezcla de 3 hebras madre (pelo_hijos.py _mover: el primero de cada 3 es la madre misma): se corre con la misma mezcla
struct HsChild { uint pa; uint bw; };                                 // madre | segunda << 16, tercera | peso 2 << 16 | peso 3 << 24
StructuredBuffer<HsChild> g_hsChild : register(t2);
Buffer<uint> g_hsCNode : register(t3);                                // pelo (17 bits) | lugar a lo largo (15 bits)
StructuredBuffer<float4> g_hsOff : register(t4);
RWStructuredBuffer<uint4> g_hsOut : register(u0);                     // xyz actual y anterior en 16 bits (+-8.19 cm) + giro del pelo en 10 10 10
void HsAdd(uint p, float f, float w, inout float3 d, inout float3 T, inout float3 D) {
  HsStrand S = g_hsStrand[p]; float u = f * (float)(S.n - 1); uint j = min((uint)u, S.n - 2); float t = u - (float)j; uint a = S.first + j;
  float3 o0 = g_hsOff[a].xyz, o1 = g_hsOff[a + 1].xyz; d += w * lerp(o0, o1, t); T += w * (g_hsNode[a + 1].xyz - g_hsNode[a].xyz); D += w * (o1 - o0); }
[numthreads(64, 1, 1)] void main(uint3 id : SV_DispatchThreadID) {
  uint i = id.x; if (i >= g_hsN.z) return;
  if (i == 0) { g_hsOut[0] = uint4(asuint(g_hsO.xyz), g_hsO.w > 0.5 ? 1u : 0u); return; }                        // lugar 0: de quien es y si anda
  uint q = g_hsCNode[i]; HsChild C = g_hsChild[q & 0x1ffffu]; float f = (float)(q >> 17) / 32767.0, g = 1.0 - 0.4 * f;
  float wa = (float)((C.bw >> 16) & 255u) / 255.0 * g, wb = (float)(C.bw >> 24) / 255.0 * g; float3 d = 0.0, T = 0.0, D = 0.0;
  HsAdd(C.pa & 0xffffu, f, 1.0 - wa - wb, d, T, D); if (wa > 0.0) HsAdd(C.pa >> 16, f, wa, d, T, D); if (wb > 0.0) HsAdd(C.bw & 0xffffu, f, wb, d, T, D);
  float3 a = normalize(T + float3(0.0, 1e-9, 0.0)), b = normalize(T + D + float3(0.0, 1e-9, 0.0)), s = cross(a, b); if (dot(a, b) < 0.0) s = normalize(s + float3(1e-6, 0.0, 0.0));
  if (any(isnan(d)) || any(isnan(s)) || dot(d, d) > 0.0067) { d = 0.0; s = 0.0; }                                       // un numero roto nunca llega a la pantalla
  uint3 r = (uint3)round(saturate(s * 0.5 + 0.5) * 1022.0); uint rr = r.x | (r.y << 10) | (r.z << 20);
  uint4 o; o.x = HsS16(d.x) | (HsS16(d.y) << 16); o.y = HsS16(d.z) | ((rr & 0xffffu) << 16);
  uint4 v = g_hsOut[i]; bool nuevo = g_hsN.w != 0; o.z = nuevo ? o.x : v.x; o.w = ((nuevo ? o.y : v.y) & 0xffffu) | (rr & 0xffff0000u);
  g_hsOut[i] = o; }
#endif
