// PES21 FX (19/12 kwjiz1, rehecho 22/12 tc7k1c) - PUENTE DX12: SOMBRA DEL SOL CON TRAZADO DE RAYOS, pasada 1 (DXR 1.1, RayQuery en compute)
// Lo compila dxc (cs_6_5) al armar la DLL (CMakeLists.txt) y queda dentro de la d3d11.dll (rtshadow.cpp). NO va con los shaders del
// paquete: fxc no conoce RayQuery.
//   t0 escena de rayos (TLAS de 1 instancia identidad; BLAS = triangulos en el MUNDO de la pasada de sombras de los jugadores cercanos)
//   t1 geometria: bytes 0..479 = b2 del G-buffer de este cuadro (c0..c3 = m_projectionView, fila j en los bytes 16 j); 480..495 = hacia el sol
//      en el mundo (sale de la vista de la luz de la cascada, pes_rt_pack_cs); desde 512 los vertices
//   t2 profundidad del juego copiada a R32F
//   u1 salida: x visibilidad 0..1, y ancho de la penumbra en pixeles (0 = al sol), z 1 / profundidad de vista (0 = cielo o fuera de la vista),
//      w solo en el pasto: al sol = -(fuerza de los rayos ahi), en sombra = 10 + altura en metros del que tapa; 0 en todo lo demas
// Un rayo por pixel al CENTRO del sol, siempre el mismo (Agustin: "ten en cuenta como puede vibrar no queremos eso"): la penumbra la
// hace la pasada 2 (pes_rtfilter_cs) con la distancia al que tapa.
#include "pes_rt_inc.hlsli"
RaytracingAccelerationStructure g_scene : register(t0);
RWTexture2D<float4> g_raw : register(u1);

[numthreads(8, 8, 1)]
void main(uint3 id : SV_DispatchThreadID, uint gi : SV_GroupIndex) {
  if (gi == 0) RtSetup();
  GroupMemoryBarrierWithGroupSync();
  if (any(id.xy >= g_dim)) return;
  int2 p = int2(id.xy);
  const int2 lo = int2(g_vpXY), hi = min(int2(g_vpXY + g_vpWH), int2(g_dim)) - 1;
  float d = any(p < lo) || any(p > hi) ? 0.0 : g_depth[p];
  if (IsSky(d)) { g_raw[p] = float4(1, 0, 0, 0); return; }
  float3 P = WorldAt(p, d);
  float3 toEye = gs_eye - P; const float dist = length(toEye);
  const float vz = max(dot(gs_w, float4(P, 1.0)), 0.01), iz = 1.0 / vz;
  const float fade = g_k * (1.0 - smoothstep(0.9 * g_maxView, 1.05 * g_maxView, dist));
  const float3 L = gs_sun.xyz;
  if (fade <= 0.003 || L.y < 0.03) { g_raw[p] = float4(1, 0, iz, 0); return; }
  // el piso y las hojas del pasto (menos de 4 cm): normal hacia arriba, asi la sombra no se llena de puntitos con cada hoja
  const bool ground = P.y < 0.04;
  // sobre un jugador el rayo sale de la MISMA malla que se traza (un rayo cortito desde la camara la busca alrededor de lo que se ve): la ropa que
  // se ve y la de la pasada de sombras difieren 1 a 2 cm. Prueba de Agustin 22/12 20:48: saliendo de lo que se ve habia que tirar todo lo cercano, y
  // con el sol rasante se perdia la sombra del hombro sobre el pecho y de la mano sobre el short
  float3 N = float3(0, 1, 0), O = P; bool on = false;
  if (!ground) {
    const float3 V = -toEye / max(dist, 1e-6); RayDesc r; r.Origin = gs_eye; r.Direction = V; r.TMin = max(dist - 0.10, 0.0); r.TMax = dist + 0.05;
    RayQuery<RAY_FLAG_FORCE_OPAQUE | RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES> qs; qs.TraceRayInline(g_scene, RAY_FLAG_NONE, 0xFF, r); qs.Proceed();
    if (qs.CommittedStatus() == COMMITTED_TRIANGLE_HIT) { on = true; N = TriNormal(qs.CommittedPrimitiveIndex(), -V); O = gs_eye + V * qs.CommittedRayT(); }
    else N = NormalAt(p, P, toEye, lo, hi);
  }
  const float NL = dot(N, L);
  // (24/12) las mallas livianas de los jugadores de lejos (pes_rt_gs) tienen triangulos mas grandes: el margen crece con la distancia
  // (24/12, prueba con teleobjetivo a 90 m) en el pasto el margen crecia sin tope con la distancia: a 90 m el rayo salia de 13 cm de altura y se perdia
  // la sombra pegada al botin (1 de cada 6 puntos). El piso es plano: alcanzan 6 mm siempre. En lo demas, tope a los 40 m como en las mallas
  const float bias = on ? 0.002 + 0.0003 * min(dist, 40.0) : ground ? 0.006 : max(0.006, 0.0015 * min(dist, 40.0));
  // cuan lejos SE VE (pixeles por metro), no los metros: con zoom, un jugador a 90 m ocupa lo mismo que uno a 4 m y lleva la malla entera
  const float distS = min(min(dist, 40.0), vz * 1000.0 / max(gs_px, 1.0));
  RayDesc ray; ray.Origin = (ground ? float3(O.x, max(O.y, 0.0), O.z) : O) + N * bias + L * (0.5 * bias); ray.Direction = L; ray.TMax = g_maxDist;
  // lo que no esta en la malla (pelo, pelota, un borde): el rayo arranca a 2 cm de altura; mas abajo que eso manda el mapa del juego
  // una cara de espaldas al sol no se mira de cerca (el rayo cruza su propio cuerpo): ahi la luz directa ya es 0 y manda el mapa del juego
  const bool back = on && NL < 0.02;
  ray.TMin = back ? 0.35 : on ? 0.002 : ground ? 0.0 : 0.02 / max(NL, 0.1);
  float t = 0.0, w = 0.0; bool hit = false;
  {
    RayQuery<RAY_FLAG_FORCE_OPAQUE | RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES> q;
    q.TraceRayInline(g_scene, RAY_FLAG_NONE, 0xFF, ray); q.Proceed();
    if (q.CommittedStatus() == COMMITTED_TRIANGLE_HIT) {
      hit = true; t = q.CommittedRayT();
      // choque cercano. Sobre la malla cuenta desde 1 a 3 cm (los pliegues de la tela no); en una cara casi de costado al sol recien desde 5 a 12 cm
      // y de a poco: ahi las caras planas del modelo se tapan solas y se verian los triangulos. Fuera de la malla cuenta segun la altura sobre la superficie
      const float near = ground ? 1.0 : back ? 0.0 : on ? smoothstep(0.01, 0.03, t / (1.0 + 0.05 * distS)) * lerp(smoothstep(0.05, 0.12, t) * smoothstep(0.02, 0.08, NL), 1.0, smoothstep(0.05, 0.2, NL)) : smoothstep(0.02, 0.045, t * NL + bias);
      w = lerp(near, 1.0, smoothstep(0.35, 0.7, t));
    }
  }
  if (hit && w < 0.99 && t < 0.35) {   // lo primero que toca no cuenta entero: puede haber otro cuerpo mas lejos que si
    ray.TMin = 0.35;
    RayQuery<RAY_FLAG_FORCE_OPAQUE | RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES> q;
    q.TraceRayInline(g_scene, RAY_FLAG_NONE, 0xFF, ray); q.Proceed();
    if (q.CommittedStatus() == COMMITTED_TRIANGLE_HIT) { const float t2 = q.CommittedRayT(), w2 = smoothstep(0.35, 0.7, t2); if (w2 > w) { w = w2; t = t2; } }
  }
  if (!hit) { g_raw[p] = float4(1, 0, iz, ground ? -fade : 0.0); return; }
  g_raw[p] = float4(1.0 - w * fade, w > 0.003 ? t * g_coneTan * gs_px * iz : 0.0, iz, ground ? 10.0 + clamp(P.y + t * L.y, 0.0, 5.0) : 0.0);
}
