// PES21 FX (19/12 kwjiz1) - PUENTE DX12, PRUEBA 1: SOMBRA DEL SOL CON TRAZADO DE RAYOS (DXR 1.1, RayQuery en compute)
// Lo compila dxc (cs_6_5) al armar la DLL (CMakeLists.txt) y queda dentro de la d3d11.dll (rtshadow.cpp). NO va con los shaders del
// paquete: fxc no conoce RayQuery.
// Entradas (todas las escribe el D3D11 del juego en recursos compartidos con un dispositivo D3D12 propio):
//   t0 escena de rayos (TLAS de 1 instancia identidad; BLAS = triangulos en el MUNDO de la pasada de sombras de los jugadores cercanos)
//   t1 buffer compartido: bytes 0..511 = copia del b2 de la pasada del sol (c0..c3 = m_projectionView, fila j en los bytes 16 j)
//   t2 profundidad del juego copiada a R32F (la misma que lee la pasada del sol)
//   u0 salida: visibilidad del sol 0..1 (1 = al sol) a resolucion de pantalla
// Por pixel: punto en el mundo con la inversa de m_projectionView, normal por diferencias con los vecinos, origen corrido 1-2 cm
// sobre la superficie y hacia el sol, N rayos dentro del disco del sol (0.27 grados) y promedio.
cbuffer RtConst : register(b0) {
  float3 g_sunW;      // direccion HACIA el sol en el mundo (normalizada)
  float  g_coneTan;   // tangente del radio angular del sol (penumbra)
  uint2  g_dim;       // ancho, alto de la profundidad
  uint   g_frame;     // cuadro (ruido que cambia cada cuadro: lo limpia el TAA del juego)
  uint   g_rays;      // rayos por pixel (1..4)
  float  g_maxDist;   // largo maximo del rayo en metros
  float  g_biasN;     // corrimiento sobre la normal en metros (a 10 m de la camara; crece con la distancia)
  float  g_biasT;     // TMin del rayo en metros
  float  g_maxView;   // solo pixeles a menos de esta distancia de la camara (m)
};
RaytracingAccelerationStructure g_scene : register(t0);
ByteAddressBuffer g_geo : register(t1);
Texture2D<float> g_depth : register(t2);
RWTexture2D<unorm float> g_mask : register(u0);

groupshared float4 gs_inv[4];
groupshared float3 gs_eye;

float4x4 Inverse4(float4x4 a) {   // cofactores (misma formula que gl-matrix mat4.invert; verificada contra numpy)
  float a00 = a[0][0], a01 = a[0][1], a02 = a[0][2], a03 = a[0][3], a10 = a[1][0], a11 = a[1][1], a12 = a[1][2], a13 = a[1][3];
  float a20 = a[2][0], a21 = a[2][1], a22 = a[2][2], a23 = a[2][3], a30 = a[3][0], a31 = a[3][1], a32 = a[3][2], a33 = a[3][3];
  float b00 = a00 * a11 - a01 * a10, b01 = a00 * a12 - a02 * a10, b02 = a00 * a13 - a03 * a10, b03 = a01 * a12 - a02 * a11;
  float b04 = a01 * a13 - a03 * a11, b05 = a02 * a13 - a03 * a12, b06 = a20 * a31 - a21 * a30, b07 = a20 * a32 - a22 * a30;
  float b08 = a20 * a33 - a23 * a30, b09 = a21 * a32 - a22 * a31, b10 = a21 * a33 - a23 * a31, b11 = a22 * a33 - a23 * a32;
  float det = b00 * b11 - b01 * b10 + b02 * b09 + b03 * b08 - b04 * b07 + b05 * b06;
  float id = abs(det) > 1e-30 ? 1.0 / det : 0.0;
  return float4x4(
    a11 * b11 - a12 * b10 + a13 * b09, a02 * b10 - a01 * b11 - a03 * b09, a31 * b05 - a32 * b04 + a33 * b03, a22 * b04 - a21 * b05 - a23 * b03,
    a12 * b08 - a10 * b11 - a13 * b07, a00 * b11 - a02 * b08 + a03 * b07, a32 * b02 - a30 * b05 - a33 * b01, a20 * b05 - a22 * b02 + a23 * b01,
    a10 * b10 - a11 * b08 + a13 * b06, a01 * b08 - a00 * b10 - a03 * b06, a30 * b04 - a31 * b02 + a33 * b00, a21 * b02 - a20 * b04 - a23 * b00,
    a11 * b07 - a10 * b09 - a12 * b06, a00 * b09 - a01 * b07 + a02 * b06, a31 * b01 - a30 * b03 - a32 * b00, a20 * b03 - a21 * b01 + a22 * b00) * id;
}

float3 WorldAt(int2 p, float d) {
  float2 uv = (float2(p) + 0.5) / float2(g_dim);
  float4 c = float4(uv.x * 2.0 - 1.0, 1.0 - uv.y * 2.0, d, 1.0);
  float4 h = float4(dot(gs_inv[0], c), dot(gs_inv[1], c), dot(gs_inv[2], c), dot(gs_inv[3], c));
  return h.xyz / h.w;
}
bool IsSky(float d) { return d <= 0.0 || d >= 1.0; }
uint Hash(uint x) { x ^= x >> 16; x *= 0x7feb352d; x ^= x >> 15; x *= 0x846ca68b; x ^= x >> 16; return x; }

[numthreads(8, 8, 1)]
void main(uint3 id : SV_DispatchThreadID, uint gi : SV_GroupIndex) {
  if (gi == 0) {
    float4x4 M = float4x4(asfloat(g_geo.Load4(0)), asfloat(g_geo.Load4(16)), asfloat(g_geo.Load4(32)), asfloat(g_geo.Load4(48)));
    float4x4 I = Inverse4(M);
    gs_inv[0] = I[0]; gs_inv[1] = I[1]; gs_inv[2] = I[2]; gs_inv[3] = I[3];
    // ojo: el punto cuyo recorte es (0, 0, z, 0)
    float4 e = float4(I[0].z, I[1].z, I[2].z, I[3].z);
    gs_eye = abs(e.w) > 1e-12 ? e.xyz / e.w : float3(0, 0, 0);
  }
  GroupMemoryBarrierWithGroupSync();
  if (any(id.xy >= g_dim)) return;
  int2 p = int2(id.xy);
  float d = g_depth[p];
  if (IsSky(d)) { g_mask[p] = 1.0; return; }
  float3 P = WorldAt(p, d);
  float3 toEye = gs_eye - P; float dist = length(toEye);
  if (dist > g_maxView) { g_mask[p] = 1.0; return; }
  // normal: de las dos diferencias (adelante / atras) en x y en y, la mas corta (no cruzar bordes de profundidad)
  int2 dm = int2(g_dim) - 1;
  int2 px1 = min(p + int2(1, 0), dm), px0 = max(p - int2(1, 0), 0), py1 = min(p + int2(0, 1), dm), py0 = max(p - int2(0, 1), 0);
  float3 ax1 = WorldAt(px1, g_depth[px1]) - P, ax0 = P - WorldAt(px0, g_depth[px0]);
  float3 ay1 = WorldAt(py1, g_depth[py1]) - P, ay0 = P - WorldAt(py0, g_depth[py0]);
  float3 ax = dot(ax1, ax1) < dot(ax0, ax0) ? ax1 : ax0;
  float3 ay = dot(ay1, ay1) < dot(ay0, ay0) ? ay1 : ay0;
  float3 N = cross(ax, ay); float nl = length(N);
  N = nl > 1e-12 ? N / nl : normalize(toEye);
  if (dot(N, toEye) < 0.0) N = -N;
  float3 L = normalize(g_sunW);
  if (dot(N, L) < -0.05) { g_mask[p] = 0.0; return; }   // de espaldas al sol: la luz difusa ya es 0, no hace falta el rayo
  float bias = g_biasN * max(1.0, dist / 10.0);
  float3 O = P + N * bias + L * (0.5 * bias);
  // base del disco del sol
  float3 up = abs(L.y) < 0.95 ? float3(0, 1, 0) : float3(1, 0, 0);
  float3 T = normalize(cross(up, L)), B = cross(L, T);
  uint rays = clamp(g_rays, 1u, 4u);
  uint seed = Hash(id.x * 1973u + id.y * 9277u + g_frame * 26699u);
  float vis = 0.0;
  for (uint i = 0; i < rays; i++) {
    seed = Hash(seed + i * 0x9e3779b9u);
    float u1 = (seed & 0xffff) / 65535.0, u2 = (seed >> 16) / 65535.0;
    float r = sqrt(u1) * g_coneTan, a = u2 * 6.2831853;
    float3 dir = normalize(L + T * (r * cos(a)) + B * (r * sin(a)));
    RayDesc ray; ray.Origin = O; ray.Direction = dir; ray.TMin = g_biasT; ray.TMax = g_maxDist;
    RayQuery<RAY_FLAG_ACCEPT_FIRST_HIT_AND_END_SEARCH | RAY_FLAG_FORCE_OPAQUE | RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES> q;
    q.TraceRayInline(g_scene, RAY_FLAG_NONE, 0xFF, ray);
    q.Proceed();
    vis += q.CommittedStatus() == COMMITTED_TRIANGLE_HIT ? 0.0 : 1.0;
  }
  g_mask[p] = vis / (float)rays;
}
