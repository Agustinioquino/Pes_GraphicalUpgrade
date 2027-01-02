// PES21 FX (22/12 tc7k1c) - PUENTE DX12: lo que comparten las pasadas de rayos (sombra del sol, luz de ambiente). Una sola copia de cada cuenta.
//   g_geo: bytes 0..479 = b2 del G-buffer de este cuadro (c0..c3 = m_projectionView, fila j en los bytes 16 j); 480..495 = hacia el sol en el
//   mundo; desde 512 los vertices en el mundo (3 por triangulo, 16 bytes cada uno)
#ifndef PES_RT_INC
#define PES_RT_INC
cbuffer RtConst : register(b0) {
  uint2  g_dim;       // ancho, alto de la profundidad
  float2 g_vpXY;      // recuadro de la vista dentro de la textura (el Editar dibuja en una parte)
  float2 g_vpWH;
  float  g_coneTan;   // tangente del radio angular del sol
  float  g_maxDist;   // largo maximo del rayo en metros
  float  g_maxView;   // hasta que distancia de la camara valen los rayos (la ultima persona elegida); se apagan de a poco desde el 90 %
  float  g_k;         // fuerza de la entrada / salida segun el tamano de los jugadores en pantalla
  float2 g_pad;       // x = borde como antes (w894), y = 1: sin el detalle de cerca (w857, para comparar)
  uint4  g_amb;       // luz de ambiente: ancho y alto de su textura (media resolucion), rayos por pixel, 1 = hay albedo
  float4 g_ambF;      // x largo de los rayos de ambiente en metros, y cuanto pesa este cuadro contra el anterior (1 = sin anterior), z cual de las dos camaras guardadas es la de este, w cuanto se descuenta el pasto que un cuerpo deja a la sombra (0 = nada)
  float4 g_ext;       // (31/12) x = 1: la mascara lleva tambien la cobertura de cada pixel de jugador (fila 912)
};
ByteAddressBuffer g_geo : register(t1);
Texture2D<float> g_depth : register(t2);

groupshared float4 gs_inv[4];
groupshared float4 gs_m[4];    // m_projectionView por filas
groupshared float3 gs_eye;
groupshared float4 gs_sun;
groupshared float4 gs_w;       // fila w de m_projectionView (profundidad de vista)
groupshared float  gs_px;      // pixeles por metro a 1 m
groupshared float2 gs_iz;      // 1 / profundidad de vista = x * profundidad + y (la z del recorte es A w + B)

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
// (02/01 tc7k1c) un rayo con NaN o infinito no esta definido en DXR (puede colgar la placa): se mira antes de trazar. Por bits, el compilador no lo saca
bool RtOk(float3 a) { return all((asuint(a) & 0x7f800000u) != 0x7f800000u); }
bool IsSky(float d) { return d <= 0.0 || d >= 1.0; }

// camara y sol del cuadro: una vez por grupo (el hilo 0), despues GroupMemoryBarrierWithGroupSync
void RtSetup() {
  float4x4 M = float4x4(asfloat(g_geo.Load4(0)), asfloat(g_geo.Load4(16)), asfloat(g_geo.Load4(32)), asfloat(g_geo.Load4(48)));
  float4x4 I = Inverse4(M);
  gs_inv[0] = I[0]; gs_inv[1] = I[1]; gs_inv[2] = I[2]; gs_inv[3] = I[3];
  gs_m[0] = M[0]; gs_m[1] = M[1]; gs_m[2] = M[2]; gs_m[3] = M[3];
  float4 e = float4(I[0].z, I[1].z, I[2].z, I[3].z);   // ojo: el punto cuyo recorte es (0, 0, z, 0)
  gs_eye = abs(e.w) > 1e-12 ? e.xyz / e.w : float3(0, 0, 0);
  gs_sun = asfloat(g_geo.Load4(480));
  gs_w = M[3];
  gs_px = length(M[1].xyz) * 0.5 * g_vpWH.y;
  const float A = dot(M[2].xyz, M[3].xyz) / max(dot(M[3].xyz, M[3].xyz), 1e-12), Bz = M[2].w - A * M[3].w;
  gs_iz = abs(Bz) > 1e-12 ? float2(1.0, -A) / Bz : float2(0, 0);
}
// normal: de las dos diferencias (adelante / atras) en x y en y, la mas corta (no cruzar bordes de profundidad)
float3 NormalAt(int2 p, float3 P, float3 toEye, int2 lo, int2 hi) {
  const int2 px1 = min(p + int2(1, 0), hi), px0 = max(p - int2(1, 0), lo), py1 = min(p + int2(0, 1), hi), py0 = max(p - int2(0, 1), lo);
  float3 ax1 = WorldAt(px1, g_depth[px1]) - P, ax0 = P - WorldAt(px0, g_depth[px0]);
  float3 ay1 = WorldAt(py1, g_depth[py1]) - P, ay0 = P - WorldAt(py0, g_depth[py0]);
  if (px1.x == p.x) ax1 = ax0; if (px0.x == p.x) ax0 = ax1; if (py1.y == p.y) ay1 = ay0; if (py0.y == p.y) ay0 = ay1;
  float3 ax = dot(ax1, ax1) < dot(ax0, ax0) ? ax1 : ax0;
  float3 ay = dot(ay1, ay1) < dot(ay0, ay0) ? ay1 : ay0;
  float3 N = cross(ax, ay); const float nl = length(N);
  N = nl > 1e-12 ? N / nl : normalize(toEye);
  return dot(N, toEye) < 0.0 ? -N : N;
}
float TriEdge(uint prim) {   // (26/12) el lado mas largo: que tan fina es la malla en ese punto
  const uint o = 512 + prim * 48;
  const float3 a = asfloat(g_geo.Load3(o)), b = asfloat(g_geo.Load3(o + 16)), c = asfloat(g_geo.Load3(o + 32)), x = b - a, y = c - b, z = a - c;
  return sqrt(max(dot(x, x), max(dot(y, y), dot(z, z))));
}
float3 TriNormal(uint prim, float3 toward) {   // normal de la cara, del lado de "toward"
  const uint o = 512 + prim * 48;
  const float3 a = asfloat(g_geo.Load3(o)), b = asfloat(g_geo.Load3(o + 16)), c = asfloat(g_geo.Load3(o + 32));
  float3 n = cross(b - a, c - a); const float l = length(n);
  n = l > 1e-12 ? n / l : toward;
  return dot(n, toward) < 0.0 ? -n : n;
}
#endif
