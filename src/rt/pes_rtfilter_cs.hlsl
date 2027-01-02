// PES21 FX (22/12 tc7k1c) - PUENTE DX12: SOMBRA DEL SOL CON TRAZADO DE RAYOS, pasada 2: la penumbra. Lo compila dxc como la pasada 1.
//   t3 rayo crudo (x visibilidad, y ancho de la penumbra en pixeles, z 1 / profundidad de vista, w pasto) -> u0 mascara RG8:
//      x = sombra de los rayos; y = cuanto REEMPLAZA a la del juego en el pasto (fila 810). La del mapa es borrosa y se pasa unos centimetros del
//      contorno: pegado a una sombra trazada (menos de 16 cm) manda la de los rayos y se ve el borde nitido. Mas lejos el mapa queda igual (el arco,
//      un jugador que no entro). La sombra de la cabeza no se reemplaza: el pelo no esta en los rayos.
// Sin ruido: las muestras son siempre las mismas, la sombra no hierve. Donde los vecinos opinan igual no se toca nada. El radio es el
// fisico (distancia al que tapa x 0.27 grados del sol), desde 1 pixel: pegado al botin nitida, la de la cabeza en el piso mas blanda.
// Solo se mezclan pixeles de la misma superficie: 1 / z es lineal en pantalla sobre un plano, se compara contra ese plano.
// (24/12 tc7k1c, Agustin: "podes revisar como las sombras se desenfocan ... tiene que ser real con penumbra en las sombras mas lejanas") El radio tenia
// tope de 8 pixeles: de cerca la sombra de la cabeza quedaba casi tan dura como la del botin. Ahora, donde la penumbra mide mas de 1 pixel, se tiran
// rayos fijos a todo el disco del sol: el ancho sale solo, sin tope, tambien donde dos sombras se juntan. En pantalla chica sigue el promedio de antes
// (ademas alisa el borde). g_pad.x = 1: como antes, para comparar (w894).
#include "pes_rt_inc.hlsli"
#include "pes_rt_sun.hlsli"
Texture2D<float4> g_raw : register(t3);
RWTexture2D<unorm float2> g_mask : register(u0);
static const float2 kDir[8] = { float2(1, 0), float2(0.7071, 0.7071), float2(0, 1), float2(-0.7071, 0.7071), float2(-1, 0), float2(-0.7071, -0.7071), float2(0, -1), float2(0.7071, -0.7071) };
static const float kRing[6] = { 1.5, 4.0, 8.0, 15.0, 26.0, 42.0 };
float Grad(float a, float c, float b) {   // a = antes, b = despues; el lado con el salto mas chico (0 = cielo, no sirve)
  if (a <= 0.0 && b <= 0.0) return 0.0;
  if (a <= 0.0) return b - c;
  if (b <= 0.0) return c - a;
  return abs(b - c) < abs(c - a) ? b - c : c - a;
}
bool Piso(float w) { return w < 0.0 || w > 5.0; }          // (31/12) entre 0 y 1 = cobertura de un jugador (fila 912), no es piso
float Low(float w) { return 1.0 - smoothstep(1.30, 1.50, w - 10.0); }   // 0 = lo que tapa esta a la altura de la cabeza
float Replace(int2 p, float4 c, int2 lo, int2 hi) {
  if (!Piso(c.w)) return 0.0;
  if (c.w > 5.0) return Low(c.w) * (1.0 - c.x);
  if (gs_px * c.z * 0.16 < 1.0) return 0.0;                  // 16 cm son menos de un pixel
  const float3 P = WorldAt(p, g_depth[p]); float r = 0.0, head = 0.0;
  [loop] for (int k = 0; k < 40; k++) {
    const float m = 0.032 * float((k >> 3) + 1); const float2 d = kDir[k & 7] * m;
    const float4 W = float4(P.x + d.x, P.y, P.z + d.y, 1.0); const float cw = dot(gs_m[3], W); if (cw < 0.05) continue;
    const float2 s = g_vpXY + float2(dot(gs_m[0], W) / cw * 0.5 + 0.5, 0.5 - dot(gs_m[1], W) / cw * 0.5) * g_vpWH; const int2 q = int2(floor(s));
    if (any(q < lo) || any(q > hi)) continue;
    const float4 v = g_raw[q]; if (v.w < 5.0) continue;
    const float w = saturate((0.176 - m) / 0.096); r = max(r, w * Low(v.w)); head = max(head, w * (1.0 - Low(v.w)));
  }
  return r * (1.0 - head) * -c.w;
}
[numthreads(8, 8, 1)]
void main(uint3 id : SV_DispatchThreadID, uint gi : SV_GroupIndex) {
  if (gi == 0) RtSetup();
  GroupMemoryBarrierWithGroupSync();
  if (any(id.xy >= g_dim)) return;
  const int2 p = int2(id.xy);
  const float4 c = g_raw[p];
  if (c.z <= 0.0) { g_mask[p] = float2(1.0, 0.0); return; }
  const int2 lo = int2(g_vpXY), hi = min(int2(g_vpXY + g_vpWH), int2(g_dim)) - 1;
  float rep = Replace(p, c, lo, hi); float covS = Piso(c.w) ? 0.0 : 2.0 * c.w, covN = 2.0;
  const float2 g = float2(Grad(g_raw[max(p - int2(1, 0), lo)].z, c.z, g_raw[min(p + int2(1, 0), hi)].z),
                          Grad(g_raw[max(p - int2(0, 1), lo)].z, c.z, g_raw[min(p + int2(0, 1), hi)].z));
  const float tol = 0.012 * c.z;
  float R = c.y, mn = c.x, mx = c.x;
  // hasta donde puede llegar una penumbra aca: la de algo a 4 m; en el pasto se estira con el sol bajo
  const bool old = g_pad.x > 0.5; const float big = old ? 0.0 : g_coneTan * gs_px * c.z * 4.0, st = old || !Piso(c.w) ? 1.0 : 1.0 / clamp(gs_sun.y, 0.35, 1.0);
  const int nk = big * st > 26.0 ? 48 : big * st > 15.0 ? 40 : big * st > 8.0 ? 32 : 24;
  [loop] for (int k = 0; k < nk; k++) {
    const float rr = kRing[k >> 3]; const int2 o = int2(round(kDir[k & 7] * rr)), q = p + o;
    if (any(q < lo) || any(q > hi)) continue;
    const float4 s = g_raw[q];
    if (s.z <= 0.0 || abs(s.z - (c.z + dot(g, float2(o)))) > tol) continue;
    if (k < 16 && !Piso(s.w)) { covS += s.w; covN += 1.0; }           // cobertura promediada con los vecinos de la misma superficie: sin serrucho en el contorno
    if (max(s.y, c.y) * st + 1.5 < rr) continue;                  // esa penumbra (la suya o la mia) no llega hasta ahi
    mn = min(mn, s.x); mx = max(mx, s.x); R = max(R, s.y);
  }
  // fila 912: hasta 0.5 es el reemplazo en el pasto; de 0.5 a 1, cuanto cubren los rayos a este jugador (pes_rtshadow.hlsli lo separa)
  if (g_ext.x > 0.5) rep = Piso(c.w) ? rep * 0.49 : 0.51 + 0.49 * saturate(covS / covN);
  if (mx - mn < 0.004) { g_mask[p] = float2(c.x, rep); return; }
  float ray = -1.0; const float kr = old ? 0.0 : smoothstep(0.8, 1.6, R);
  [branch] if (kr > 0.0) {
    const float3 P = WorldAt(p, g_depth[p]), L = gs_sun.xyz, T = normalize(cross(L, abs(L.y) < 0.99 ? float3(0, 1, 0) : float3(1, 0, 0))), B = cross(T, L);
    const RtSur sur = RtSurface(p, P, lo, hi); const float fade = g_k * (1.0 - smoothstep(0.9 * g_maxView, 1.05 * g_maxView, sur.dist)); const int n = R > 24.0 ? 48 : R > 12.0 ? 32 : 16; float a = 0.0;
    [loop] for (int j = 0; j < n; j++) { float sn, cs, tt; sincos((float)j * 2.3999632, sn, cs); a += RtBlock(sur, normalize(L + (T * cs + B * sn) * (sqrt(((float)j + 0.5) / (float)n) * g_coneTan)), tt); }
    ray = 1.0 - fade * a / (float)n;
    if (kr >= 1.0) { g_mask[p] = float2(ray, rep); return; }
  }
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
  g_mask[p] = float2(ray < 0.0 ? sum / w : lerp(sum / w, ray, kr), rep);
}
