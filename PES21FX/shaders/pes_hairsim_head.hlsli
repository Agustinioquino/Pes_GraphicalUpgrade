// estructuras de pes_hairsim.hlsli (las usan el calculo en la placa y la DLL, mismo orden)
#ifndef PES_HAIRSIM_HEAD_HLSLI
#define PES_HAIRSIM_HEAD_HLSLI
struct HsStrand {            // 28 datos por hebra (112 bytes)
  uint first; uint n; uint cid; float Lt;
  float w1; float zw; float kc; float ei;            // frecuencia (rad/s), freno (z x w1), union del mechon, rigidez EI / masa
  float kws; float rndr; float trec; float ydeg;     // agarre del aire, ritmo de vuelta, vuelta en movimiento (s), giro que se recuerda (rad)
  float3 phc; float phz;                               // fases del viento
  float3 nt; float near;                               // normal de la piel bajo la punta, 1 = apoyada
  float3 axis; float pa;                               // eje propio del mechon, 1 = hebra parada
  float flf; float lenF; float2 pad; };
struct HsState { float3 th; float ex; float3 om; float vx; float3 to; float pad; float3 xp; float pad2; };   // 64 bytes por nodo (el tramo j vive en el nodo j)
struct HsHead { float3 r0; float3 r1; float3 r2; float3 p; };                                                  // cabeza -> mundo (filas y corrimiento)
struct HsEnv { HsHead h0; HsHead h1; HsHead h2; float3 wdir; float wbase; float wgust; float wturb; float t; float dt; float zk; float mem; float calm; float rev; float flip; };   // rev = la repeticion va para atras, flip = recien cambio de sentido
#endif
