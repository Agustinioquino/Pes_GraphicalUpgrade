// PES21 FX (22/12 tc7k1c) - PUENTE DX12: LUZ DE AMBIENTE CON RAYOS ("Lumen" de verdad), pasada 1. Lo compila dxc (cs_6_5) con la DLL.
// Agustin 22/12: "tenemos que mejorar la luz lumen hacerla real, acomodar las sombras y la luz apoyarse de los rayos".
// Media resolucion (pixel p = 2 x h). Desde cada punto de los jugadores cercanos y del pasto que los rodea salen g_amb.z rayos repartidos segun
// el coseno: a = cuanto de la luz de ambiente tapan los cuerpos (brazo contra el torso, menton sobre el cuello, piernas, pie en el pasto);
// rgb = la luz del sol que rebota en esos cuerpos y llega aca (relativa al sol: se multiplica por el color del sol en la composicion).
// (23/12) El pasto al sol devuelve luz a los cuerpos y la composicion la suma como si todo el piso estuviera al sol. Un rayo que llega al piso donde
// un cuerpo tapa el sol descuenta esa parte: rgb puede salir NEGATIVO (g_ambF.w = cuanto, fila 810 y). Es lo que mas se ve a contraluz.
// Sin ruido de tiempo (Agustin: "ten en cuenta como puede vibrar no queremos eso"): 16 x N direcciones fijas repartidas en un cuadro de 4 x 4
// pixeles; la pasada 2 (pes_rtambf_cs) promedia justo ese cuadro.
//   t0 escena, t1 geometria, t2 profundidad, t4 albedo a media resolucion (raiz cuadrada; vale si g_amb.w = 1) -> u2
#include "pes_rt_inc.hlsli"
RaytracingAccelerationStructure g_scene : register(t0);
Texture2D<float4> g_alb : register(t4);
RWTexture2D<float4> g_out : register(u2);
// (23/12) segundo rebote: la luz de ambiente (relativa al sol) que tiene una parte a la sombra y devuelve con su color. Sin rayos de mas
// (24/12) segun hacia donde mira lo que devuelve: arriba recibe cielo (0.15), abajo el pasto al sol. El promedio sigue en 0.10
static const float kSky2 = 0.15;
static const float kTurf = 0.15;   // cuanta luz del sol devuelve el pasto (casi gris: el tinte verde lo pone la composicion)
static const uint kBayer[16] = { 0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5 };

// color de lo que se toca: si ese punto se ve en pantalla, el suyo; si no, una tela / piel media. Devuelve w = cuanto se le cree
float3 AlbedoAt(float3 H, float3 n, int2 lo, int2 hi) {
  const float3 mid = float3(0.22, 0.20, 0.18);
  if (g_amb.w == 0) return mid;
  const float4 c = float4(dot(gs_m[0], float4(H, 1.0)), dot(gs_m[1], float4(H, 1.0)), 0.0, dot(gs_m[3], float4(H, 1.0)));
  if (c.w < 0.05 || dot(n, gs_eye - H) <= 0.0) return mid;
  const float2 s = g_vpXY + float2(c.x / c.w * 0.5 + 0.5, 0.5 - c.y / c.w * 0.5) * g_vpWH;
  const int2 q = int2(floor(s));
  if (any(q < lo) || any(q > hi)) return mid;
  const float d = g_depth[q]; if (IsSky(d)) return mid;
  const float ok = 1.0 - smoothstep(0.04, 0.10, abs(1.0 / max(gs_iz.x * d + gs_iz.y, 1e-6) - c.w));   // la malla de sombras y la que se ve difieren 1 a 2 cm
  if (ok <= 0.0) return mid;
  float3 a = g_alb[uint2(q) >> 1].xyz; a *= a;
  return lerp(mid, a, ok);
}

[numthreads(8, 8, 1)]
void main(uint3 id : SV_DispatchThreadID, uint gi : SV_GroupIndex) {
  if (gi == 0) RtSetup();
  GroupMemoryBarrierWithGroupSync();
  if (any(id.xy >= g_amb.xy)) return;
  const int2 p = int2(id.xy) * 2;
  const int2 lo = int2(g_vpXY), hi = min(int2(g_vpXY + g_vpWH), int2(g_dim)) - 1;
  const float d = any(p < lo) || any(p > hi) ? 0.0 : g_depth[p];
  if (IsSky(d)) { g_out[id.xy] = 0.0; return; }
  const float3 P = WorldAt(p, d), toEye = gs_eye - P; const float dist = length(toEye);
  if (!RtOk(P) || !RtOk(gs_eye) || !RtOk(gs_sun.xyz)) { g_out[id.xy] = 0.0; return; }
  const float fade = g_k * (1.0 - smoothstep(0.9 * g_maxView, 1.05 * g_maxView, dist));
  if (fade <= 0.003) { g_out[id.xy] = 0.0; return; }
  const float3 V = -toEye / max(dist, 1e-6), L = gs_sun.xyz;
  // el punto de partida va sobre la MISMA malla que se traza: un rayo cortito desde la camara la busca alrededor de lo que se ve. La tela
  // simulada y la de sombras difieren 1 a 2 cm, y el pelo tapa la cabeza: sin esto el cuerpo se taparia a si mismo
  float3 O = P, N; float tmin; bool on = false;
  { RayDesc r; r.Origin = gs_eye; r.Direction = V; r.TMin = max(dist - 0.10, 0.0); r.TMax = dist + 0.05;
    RayQuery<RAY_FLAG_FORCE_OPAQUE | RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES> q; q.TraceRayInline(g_scene, RAY_FLAG_NONE, 0xFF, r); q.Proceed();
    if (q.CommittedStatus() == COMMITTED_TRIANGLE_HIT) { on = true; N = TriNormal(q.CommittedPrimitiveIndex(), -V); O = gs_eye + V * q.CommittedRayT() + N * (0.002 + 0.0004 * min(dist, 40.0)); tmin = 0.002; } }
  const bool ground = !on && P.y < 0.06;
  const float bias = max(0.006, 0.0015 * min(dist, 40.0));   // (24/12) tope: con teleobjetivo salia de 13 cm
  if (ground) { N = float3(0, 1, 0); O.y = max(O.y, 0.0) + 0.005; tmin = 0.0; }        // el pasto: plano, desde el piso
  else if (!on) { N = NormalAt(p, P, toEye, lo, hi); O = P + N * bias; tmin = 0.0; }   // lo que no esta en la escena (pelota, arco, un jugador lejano)
  if (!RtOk(O) || !RtOk(N)) { g_out[id.xy] = 0.0; return; }
  const float s = N.z >= 0.0 ? 1.0 : -1.0, a = -1.0 / (s + N.z), b = N.x * N.y * a;
  const float3 T = float3(1.0 + s * N.x * N.x * a, s * b, -s * N.x), B = float3(b, s + N.y * N.y * a, -N.y);
  const uint n = clamp(g_amb.z, 1u, 8u); const uint j = kBayer[(id.y & 3) * 4 + (id.x & 3)];
  const float len = g_ambF.x; float occ = 0.0, loss = 0.0; float3 bl = 0.0, blA = 0.0;
  const bool turf = !ground && L.y >= 0.03 && g_ambF.w > 0.0;
  [loop] for (uint i = 0; i < n; i++) {
    const float u = (float(j + 16 * i) + 0.5) / float(16 * n), st = sqrt(u), ct = sqrt(1.0 - u);
    float sn, cs; sincos(float(j + 16 * i) * 2.3999632, sn, cs);
    RayDesc r; r.Origin = O; r.Direction = T * (cs * st) + B * (sn * st) + N * ct; r.TMax = len;
    r.TMin = on || ground ? tmin : 0.02 / max(ct, 0.1);
    if (r.Direction.y < -1e-3) r.TMax = min(len, O.y / -r.Direction.y);   // hasta el piso: del otro lado no hay nada
    if (r.TMax <= r.TMin) continue;
    RayQuery<RAY_FLAG_FORCE_OPAQUE | RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES> q; q.TraceRayInline(g_scene, RAY_FLAG_NONE, 0xFF, r); q.Proceed();
    if (q.CommittedStatus() != COMMITTED_TRIANGLE_HIT) {
      const float tf = r.Direction.y < -1e-3 ? O.y / -r.Direction.y : len;   // llego al pasto sin tocar a nadie: esta a la sombra de un cuerpo?
      if (!turf || tf <= 0.0 || tf >= len) continue;
      RayDesc rg; rg.Origin = O + r.Direction * tf; rg.Origin.y = 0.004; rg.Direction = L; rg.TMin = 0.0; rg.TMax = g_maxDist;
      RayQuery<RAY_FLAG_FORCE_OPAQUE | RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES | RAY_FLAG_ACCEPT_FIRST_HIT_AND_END_SEARCH> qg; qg.TraceRayInline(g_scene, RAY_FLAG_NONE, 0xFF, rg); qg.Proceed();
      if (qg.CommittedStatus() == COMMITTED_TRIANGLE_HIT) loss += 1.0 - smoothstep(0.66 * len, len, tf);
      continue;
    }
    const float t = q.CommittedRayT();
    float w = 1.0 - smoothstep(0.66 * len, len, t);
    if (!on && !ground) w *= smoothstep(0.02, 0.045, t * ct + bias);
    if (w <= 0.0) continue;
    occ += w;
    const float3 hn = TriNormal(q.CommittedPrimitiveIndex(), -r.Direction); const float nl = dot(hn, L);
    if (L.y < 0.03) continue;
    const float3 H = O + r.Direction * t; if (!RtOk(hn)) continue;
    const float Ea = lerp(0.6 * kTurf * L.y, kSky2, 0.5 + 0.5 * hn.y); float E = 0.0;
    if (nl > 0.02) {
    RayDesc rs; rs.Origin = H + hn * 0.004; rs.Direction = L; rs.TMin = 0.004; rs.TMax = g_maxDist;
    RayQuery<RAY_FLAG_FORCE_OPAQUE | RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES | RAY_FLAG_ACCEPT_FIRST_HIT_AND_END_SEARCH> qs; qs.TraceRayInline(g_scene, RAY_FLAG_NONE, 0xFF, rs); qs.Proceed();
    if (qs.CommittedStatus() != COMMITTED_TRIANGLE_HIT) E += nl;
    }
    const float3 al = AlbedoAt(H, hn, lo, hi); bl += w * E * al; blA += w * Ea * al;
  }
  // (26/12 tc7k1c, Agustin: "en el interior de la boca apoyando la oclusion y sombras de dedos") en un hueco cerrado lo que hay alrededor tampoco ve el
  // cielo: su luz de ambiente baja con lo tapado que esta el punto. Antes la boca, el puno y la axila recibian la misma que una parte abierta
  bl += blA * (g_pad.y < 0.5 ? 1.0 - 0.8 * smoothstep(0.35, 1.0, occ / float(n)) : 1.0);
  bl -= loss * L.y * kTurf * g_ambF.w;
  g_out[id.xy] = float4(bl, occ) * (fade / float(n));
}
