// PES21 FX (19/12 kwjiz1, rehecho 22/12 tc7k1c) - PUENTE DX12: SOMBRA DEL SOL CON TRAZADO DE RAYOS, pasada 1 (DXR 1.1, RayQuery en compute)
// Lo compila dxc (cs_6_5) al armar la DLL (CMakeLists.txt) y queda dentro de la d3d11.dll (rtshadow.cpp). NO va con los shaders del
// paquete: fxc no conoce RayQuery.
//   t0 escena de rayos (TLAS de 1 instancia identidad; BLAS = triangulos en el MUNDO de la pasada de sombras de los jugadores cercanos)
//   t1 geometria: bytes 0..479 = b2 del G-buffer de este cuadro (c0..c3 = m_projectionView, fila j en los bytes 16 j); 480..495 = hacia el sol
//      en el mundo (sale de la vista de la luz de la cascada, pes_rt_pack_cs); desde 512 los vertices
//   t2 profundidad del juego copiada a R32F
//   u1 salida: x visibilidad 0..1, y ancho de la penumbra en pixeles (0 = al sol), z 1 / profundidad de vista (0 = cielo o fuera de la vista)
// Un rayo por pixel al CENTRO del sol, siempre el mismo (Agustin: "ten en cuenta como puede vibrar no queremos eso"): la penumbra la
// hace la pasada 2 (pes_rtfilter_cs) con la distancia al que tapa.
cbuffer RtConst : register(b0) {
  uint2  g_dim;       // ancho, alto de la profundidad
  float2 g_vpXY;      // recuadro de la vista dentro de la textura (el Editar dibuja en una parte)
  float2 g_vpWH;
  float  g_coneTan;   // tangente del radio angular del sol
  float  g_maxDist;   // largo maximo del rayo en metros
  float  g_maxView;   // hasta que distancia de la camara valen los rayos (la ultima persona elegida); se apagan de a poco desde el 75 %
  float  g_k;         // fuerza de la entrada / salida segun el tamano de los jugadores en pantalla
  float2 g_pad;
};
RaytracingAccelerationStructure g_scene : register(t0);
ByteAddressBuffer g_geo : register(t1);
Texture2D<float> g_depth : register(t2);
RWTexture2D<float4> g_raw : register(u1);

groupshared float4 gs_inv[4];
groupshared float3 gs_eye;
groupshared float4 gs_sun;
groupshared float4 gs_w;       // fila w de m_projectionView (profundidad de vista)
groupshared float  gs_px;      // pixeles por metro a 1 m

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
  float2 uv = (float2(p) + 0.5 - g_vpXY) / g_vpWH;
  float4 c = float4(uv.x * 2.0 - 1.0, 1.0 - uv.y * 2.0, d, 1.0);
  float4 h = float4(dot(gs_inv[0], c), dot(gs_inv[1], c), dot(gs_inv[2], c), dot(gs_inv[3], c));
  return h.xyz / h.w;
}
bool IsSky(float d) { return d <= 0.0 || d >= 1.0; }

[numthreads(8, 8, 1)]
void main(uint3 id : SV_DispatchThreadID, uint gi : SV_GroupIndex) {
  if (gi == 0) {
    float4x4 M = float4x4(asfloat(g_geo.Load4(0)), asfloat(g_geo.Load4(16)), asfloat(g_geo.Load4(32)), asfloat(g_geo.Load4(48)));
    float4x4 I = Inverse4(M);
    gs_inv[0] = I[0]; gs_inv[1] = I[1]; gs_inv[2] = I[2]; gs_inv[3] = I[3];
    float4 e = float4(I[0].z, I[1].z, I[2].z, I[3].z);   // ojo: el punto cuyo recorte es (0, 0, z, 0)
    gs_eye = abs(e.w) > 1e-12 ? e.xyz / e.w : float3(0, 0, 0);
    gs_sun = asfloat(g_geo.Load4(480));
    gs_w = M[3];
    gs_px = length(M[1].xyz) * 0.5 * g_vpWH.y;
  }
  GroupMemoryBarrierWithGroupSync();
  if (any(id.xy >= g_dim)) return;
  int2 p = int2(id.xy);
  const int2 lo = int2(g_vpXY), hi = min(int2(g_vpXY + g_vpWH), int2(g_dim)) - 1;
  float d = any(p < lo) || any(p > hi) ? 0.0 : g_depth[p];
  if (IsSky(d)) { g_raw[p] = float4(1, 0, 0, 0); return; }
  float3 P = WorldAt(p, d);
  float3 toEye = gs_eye - P; const float dist = length(toEye);
  const float vz = max(dot(gs_w, float4(P, 1.0)), 0.01), iz = 1.0 / vz;
  const float fade = g_k * (1.0 - smoothstep(0.75 * g_maxView, g_maxView, dist));
  const float3 L = gs_sun.xyz;
  if (fade <= 0.003 || L.y < 0.03) { g_raw[p] = float4(1, 0, iz, 0); return; }
  // normal: de las dos diferencias (adelante / atras) en x y en y, la mas corta (no cruzar bordes de profundidad)
  const int2 px1 = min(p + int2(1, 0), hi), px0 = max(p - int2(1, 0), lo), py1 = min(p + int2(0, 1), hi), py0 = max(p - int2(0, 1), lo);
  float3 ax1 = WorldAt(px1, g_depth[px1]) - P, ax0 = P - WorldAt(px0, g_depth[px0]);
  float3 ay1 = WorldAt(py1, g_depth[py1]) - P, ay0 = P - WorldAt(py0, g_depth[py0]);
  if (px1.x == p.x) ax1 = ax0; if (px0.x == p.x) ax0 = ax1; if (py1.y == p.y) ay1 = ay0; if (py0.y == p.y) ay0 = ay1;
  float3 ax = dot(ax1, ax1) < dot(ax0, ax0) ? ax1 : ax0;
  float3 ay = dot(ay1, ay1) < dot(ay0, ay0) ? ay1 : ay0;
  float3 N = cross(ax, ay); const float nl = length(N);
  N = nl > 1e-12 ? N / nl : normalize(toEye);
  if (dot(N, toEye) < 0.0) N = -N;
  // el piso y las hojas del pasto (menos de 4 cm): normal hacia arriba, asi la sombra no se llena de puntitos con cada hoja
  const bool ground = P.y < 0.04;
  if (ground) N = float3(0, 1, 0);
  const float NL = dot(N, L);
  const float bias = max(0.006, 0.0015 * dist);
  RayDesc ray; ray.Origin = P + N * bias + L * (0.5 * bias); ray.Direction = L; ray.TMax = g_maxDist;
  // la ropa que se ve (simulada) y la de la pasada de sombras no son la misma malla: difieren 1 a 2 cm. Sobre el jugador el rayo arranca a
  // 2 cm de altura; mas abajo que eso manda el mapa del juego
  ray.TMin = ground ? 0.0 : 0.02 / max(NL, 0.1);
  RayQuery<RAY_FLAG_FORCE_OPAQUE | RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES> q;
  q.TraceRayInline(g_scene, RAY_FLAG_NONE, 0xFF, ray);
  q.Proceed();
  if (q.CommittedStatus() != COMMITTED_TRIANGLE_HIT) { g_raw[p] = float4(1, 0, iz, 0); return; }
  const float t = q.CommittedRayT();
  // choque cercano: cuenta segun la altura sobre la superficie (la propia curva del cuerpo y las caras planas del modelo no son sombra);
  // de espaldas al sol lo cercano no cuenta (ahi la luz directa ya es 0)
  const float near = ground ? 1.0 : smoothstep(0.02, 0.045, t * NL + bias);
  const float w = lerp(near, 1.0, smoothstep(0.35, 0.7, t));
  g_raw[p] = float4(1.0 - w * fade, w > 0.003 ? t * g_coneTan * gs_px * iz : 0.0, iz, 0);
}
