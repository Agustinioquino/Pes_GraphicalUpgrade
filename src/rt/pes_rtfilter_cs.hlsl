// PES21 FX (22/12 tc7k1c) - PUENTE DX12: SOMBRA DEL SOL CON TRAZADO DE RAYOS, pasada 2: la penumbra. Lo compila dxc como la pasada 1.
//   t3 rayo crudo (x visibilidad, y ancho de la penumbra en pixeles, z 1 / profundidad de vista) -> u0 mascara R8
// Sin ruido: las muestras son siempre las mismas, la sombra no hierve. Donde los vecinos opinan igual no se toca nada. El radio es el
// fisico (distancia al que tapa x 0.27 grados del sol), entre 1 y 8 pixeles: pegado al botin nitida, la de la cabeza en el piso mas blanda.
// Solo se mezclan pixeles de la misma superficie: 1 / z es lineal en pantalla sobre un plano, se compara contra ese plano.
cbuffer RtConst : register(b0) { uint2 g_dim; float2 g_vpXY; float2 g_vpWH; float g_coneTan; float g_maxDist; float g_maxView; float g_k; float2 g_pad; };
Texture2D<float4> g_raw : register(t3);
RWTexture2D<unorm float> g_mask : register(u0);
static const float2 kDir[8] = { float2(1, 0), float2(0.7071, 0.7071), float2(0, 1), float2(-0.7071, 0.7071), float2(-1, 0), float2(-0.7071, -0.7071), float2(0, -1), float2(0.7071, -0.7071) };
static const float kRing[3] = { 1.5, 4.0, 8.0 };
float Grad(float a, float c, float b) {   // a = antes, b = despues; el lado con el salto mas chico (0 = cielo, no sirve)
  if (a <= 0.0 && b <= 0.0) return 0.0;
  if (a <= 0.0) return b - c;
  if (b <= 0.0) return c - a;
  return abs(b - c) < abs(c - a) ? b - c : c - a;
}
[numthreads(8, 8, 1)]
void main(uint3 id : SV_DispatchThreadID) {
  if (any(id.xy >= g_dim)) return;
  const int2 p = int2(id.xy);
  const float4 c = g_raw[p];
  if (c.z <= 0.0) { g_mask[p] = 1.0; return; }
  const int2 lo = int2(g_vpXY), hi = min(int2(g_vpXY + g_vpWH), int2(g_dim)) - 1;
  const float2 g = float2(Grad(g_raw[max(p - int2(1, 0), lo)].z, c.z, g_raw[min(p + int2(1, 0), hi)].z),
                          Grad(g_raw[max(p - int2(0, 1), lo)].z, c.z, g_raw[min(p + int2(0, 1), hi)].z));
  const float tol = 0.012 * c.z;
  float R = c.y, mn = c.x, mx = c.x;
  [loop] for (int k = 0; k < 24; k++) {
    const float rr = kRing[k >> 3]; const int2 o = int2(round(kDir[k & 7] * rr)), q = p + o;
    if (any(q < lo) || any(q > hi)) continue;
    const float4 s = g_raw[q];
    if (s.z <= 0.0 || abs(s.z - (c.z + dot(g, float2(o)))) > tol) continue;
    if (max(s.y, c.y) + 1.5 < rr) continue;                  // esa penumbra (la suya o la mia) no llega hasta ahi
    mn = min(mn, s.x); mx = max(mx, s.x); R = max(R, s.y);
  }
  if (mx - mn < 0.004) { g_mask[p] = c.x; return; }
  R = clamp(R, 1.0, 8.0);
  float sum = c.x, w = 1.0;
  [loop] for (int i = 0; i < 28; i++) {
    float sn, cs; sincos((float)i * 2.3999632, sn, cs);
    const int2 o = int2(round(float2(cs, sn) * (sqrt(((float)i + 0.5) / 28.0) * (R + 0.35)))), q = p + o;
    if (any(q < lo) || any(q > hi)) continue;
    const float4 s = g_raw[q];
    if (s.z <= 0.0 || abs(s.z - (c.z + dot(g, float2(o)))) > tol) continue;
    sum += s.x; w += 1.0;
  }
  g_mask[p] = sum / w;
}
