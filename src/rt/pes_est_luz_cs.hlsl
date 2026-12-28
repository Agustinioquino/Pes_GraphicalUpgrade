// PES21 FX (24/12 tc7k1c) - EL ESTADIO EN LOS RAYOS, 2: la luz que llega de alrededor ("Lumen" del estadio). Un volumen de puntos sobre la cancha;
// en cada uno, para 6 direcciones: a = cuanto cielo se ve (lo demas lo tapan tribunas y techo), rgb = el sol que devuelven las tribunas (relativo al
// sol, en la misma unidad que la luz de ambiente de los jugadores, pes_rtamb_cs). El rebote del pasto NO va: ya lo suma la composicion.
// Ancho x largo x (6 alturas de cada una de las 6 direcciones: +x -x +y -y +z -z). Rayos fijos repartidos en la esfera. dxc cs_6_5.
#include "pes_est_inc.hlsli"
RWTexture2D<float4> g_out : register(u1);   // el D3D11 solo comparte texturas planas: los 36 pisos van uno debajo del otro
static const float kY[6] = { 0.1, 1.0, 2.2, 4.5, 9.0, 16.0 };   // igual que en pes_estadio.hlsli
static const float3 kStand = float3(0.24, 0.22, 0.20);          // gradas, cemento y gente: gris apenas calido
static const float kSky = 0.15, kTurf = 0.15;
[numthreads(32, 1, 1)]
void main(uint3 id : SV_DispatchThreadID) {
  const uint i = id.x + g_n.z, nx = g_n.x, nz = g_n.y;
  if (id.x >= g_n.w || i >= nx * nz * 6) return;
  const uint3 c = uint3(i % nx, (i / nx) % nz, i / (nx * nz));
  const float2 xz = g_reg.xy + (float2(c.xy) + 0.5) / float2(nx, nz) * g_reg.zw;
  const float3 P = float3(xz.x, kY[c.z], xz.y), L = g_sun.xyz;
  float4 acc[6]; float ws[6]; { [unroll] for (uint a = 0; a < 6; a++) { acc[a] = 0.0; ws[a] = 0.0; } }
  const uint n = max(g_m.x, 32u);
  [loop] for (uint k = 0; k < n; k++) {
    const float y = 1.0 - 2.0 * (float(k) + 0.5) / float(n), r = sqrt(max(1.0 - y * y, 0.0)); float s, co; sincos(k * 2.3999632, s, co);
    const float3 d = float3(co * r, y, s * r); float4 v = 0.0;
    RayDesc rd; rd.Origin = P; rd.Direction = d; rd.TMin = 0.0; rd.TMax = d.y < -1e-4 ? min(kFar, P.y / -d.y) : kFar;   // hacia abajo, hasta el piso
    EST_RAY q; q.TraceRayInline(g_scene, RAY_FLAG_NONE, 0xFF, rd); q.Proceed();
    if (q.CommittedStatus() == COMMITTED_TRIANGLE_HIT) {
      float3 hn = TriN(q.CommittedInstanceID() + q.CommittedPrimitiveIndex()); if (dot(hn, d) > 0.0) hn = -hn;
      const float3 H = P + d * q.CommittedRayT(); const float nl = dot(hn, L);
      float E = lerp(0.6 * kTurf * L.y, kSky, 0.5 + 0.5 * hn.y);
      if (nl > 0.02 && !Blocked(H + hn * 0.02, L, 0.01)) E += nl;
      // (27/12 tc7k1c, 909 x) SEGUNDO REBOTE: lo que la tribuna recibe de otra tribuna o del techo. Un rayo mas por golpe, repartido como llega la luz
      // (coseno) con una sucesion fija: sin azar, no vibra. Con 512 golpes por punto alcanza. Solo suma si pega en una parte con sol o con cielo
      if (g_m.y > 0u) {
        const float u1 = frac((float(k) + 0.5) * 0.7548777), u2 = frac((float(k) + 0.5) * 0.5698403), r1 = sqrt(u1); float s1, c1; sincos(u2 * 6.2831853, s1, c1);
        float3 tt, bb; Basis(hn, tt, bb); const float3 d2 = normalize(tt * (r1 * c1) + bb * (r1 * s1) + hn * sqrt(max(1.0 - u1, 1e-4)));
        RayDesc r2; r2.Origin = H + hn * 0.02; r2.Direction = d2; r2.TMin = 0.01; r2.TMax = kFar;
        EST_RAY q2; q2.TraceRayInline(g_scene, RAY_FLAG_NONE, 0xFF, r2); q2.Proceed();
        if (q2.CommittedStatus() == COMMITTED_TRIANGLE_HIT) {
          float3 h2 = TriN(q2.CommittedInstanceID() + q2.CommittedPrimitiveIndex()); if (dot(h2, d2) > 0.0) h2 = -h2;
          const float3 H2 = r2.Origin + d2 * q2.CommittedRayT(); const float n2 = dot(h2, L);
          if (n2 > 0.02 && !Blocked(H2 + h2 * 0.02, L, 0.01)) E += n2 * dot(kStand, float3(0.2126, 0.7152, 0.0722));
        }
      }
      v = float4(kStand * E, 0.0);
    } else if (d.y >= 0.0) v.w = 1.0;
    const float w[6] = { max(d.x, 0.0), max(-d.x, 0.0), max(d.y, 0.0), max(-d.y, 0.0), max(d.z, 0.0), max(-d.z, 0.0) };
    [unroll] for (uint a = 0; a < 6; a++) { acc[a] += v * w[a]; ws[a] += w[a]; }
  }
  [unroll] for (uint e = 0; e < 6; e++) g_out[uint2(c.x, c.y + (e * 6 + c.z) * nz)] = acc[e] / max(ws[e], 1e-4);
}
