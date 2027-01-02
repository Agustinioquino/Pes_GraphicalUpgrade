// PES21 FX (24/12 tc7k1c) - UN RAYO AL SOL, para las dos pasadas (pes_rtshadow_cs: el rayo al centro; pes_rtfilter_cs: los rayos a todo el disco del sol
// en la penumbra). Salio tal cual de pes_rtshadow_cs: las mismas reglas en las dos o la penumbra no coincide con la sombra.
#ifndef PES_RT_SUN
#define PES_RT_SUN
RaytracingAccelerationStructure g_scene : register(t0);
struct RtSur { float3 N, O; float dist, NL, bias, fino; bool on, ground, back; };
// de donde salen los rayos de este pixel
RtSur RtSurface(int2 p, float3 P, int2 lo, int2 hi) {
  RtSur s; float3 toEye = gs_eye - P; s.dist = length(toEye); const float3 L = gs_sun.xyz; const float dist = s.dist;
  // el piso y las hojas del pasto (menos de 4 cm): normal hacia arriba, asi la sombra no se llena de puntitos con cada hoja
  const bool ground = P.y < 0.04;
  // sobre un jugador el rayo sale de la MISMA malla que se traza (un rayo cortito desde la camara la busca alrededor de lo que se ve): la ropa que
  // se ve y la de la pasada de sombras difieren 1 a 2 cm. Prueba de Agustin 22/12 20:48: saliendo de lo que se ve habia que tirar todo lo cercano, y
  // con el sol rasante se perdia la sombra del hombro sobre el pecho y de la mano sobre el short
  float3 N = float3(0, 1, 0), O = P; bool on = false;
  // (26/12 tc7k1c, Agustin: "sombras de dedos") desde que distancia cuenta lo que tapa: el lado del triangulo de donde sale el rayo. La tela tiene
  // triangulos de 2 cm o mas y queda como estaba (1 a 3 cm); los dedos, las orejas y los labios son mucho mas finos y perdian su sombra pegada
  s.fino = 0.02;
  if (!ground) {
    const float3 V = -toEye / max(dist, 1e-6); RayDesc r; r.Origin = gs_eye; r.Direction = V; r.TMin = max(dist - 0.10, 0.0); r.TMax = dist + 0.05;
    RayQuery<RAY_FLAG_FORCE_OPAQUE | RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES> qs; qs.TraceRayInline(g_scene, RAY_FLAG_NONE, 0xFF, r); qs.Proceed();
    if (qs.CommittedStatus() == COMMITTED_TRIANGLE_HIT) { on = true; N = TriNormal(qs.CommittedPrimitiveIndex(), -V); O = gs_eye + V * qs.CommittedRayT(); if (g_pad.y < 0.5) s.fino = clamp(TriEdge(qs.CommittedPrimitiveIndex()), 0.005, 0.02); }
    else N = NormalAt(p, P, toEye, lo, hi);
  }
  const float NL = dot(N, L);
  // (24/12) las mallas livianas de los jugadores de lejos (pes_rt_gs) tienen triangulos mas grandes: el margen crece con la distancia
  // (24/12, prueba con teleobjetivo a 90 m) en el pasto el margen crecia sin tope con la distancia: a 90 m el rayo salia de 13 cm de altura y se perdia
  // la sombra pegada al botin (1 de cada 6 puntos). El piso es plano: alcanzan 6 mm siempre. En lo demas, tope a los 40 m como en las mallas
  const float bias = on ? 0.002 + 0.0003 * min(dist, 40.0) : ground ? 0.006 : max(0.006, 0.0015 * min(dist, 40.0));
  s.N = N; s.NL = NL; s.bias = bias; s.on = on; s.ground = ground; s.O = (ground ? float3(O.x, max(O.y, 0.0), O.z) : O) + N * bias + L * (0.5 * bias);
  // una cara de espaldas al sol no se mira de cerca (el rayo cruza su propio cuerpo): ahi la luz directa ya es 0 y manda el mapa del juego
  s.back = on && NL < 0.02; return s;
}
// cuanto tapa lo que encuentra el rayo hacia D (0 = nada, 1 = entero); t = a que distancia
float RtBlock(RtSur s, float3 D, out float t) {
  RayDesc ray; ray.Origin = s.O; ray.Direction = D; ray.TMax = g_maxDist; const float dist = s.dist, NL = s.NL; const bool on = s.on, ground = s.ground, back = s.back;
  // lo que no esta en la malla (pelo, pelota, un borde): el rayo arranca a 2 cm de altura; mas abajo que eso manda el mapa del juego
  ray.TMin = back ? 0.35 : on ? 0.002 : ground ? 0.0 : 0.02 / max(NL, 0.1);
  float w = 0.0; bool hit = false; t = 0.0;
  if (!RtOk(ray.Origin) || !RtOk(D)) { t = -1.0; return 0.0; }
  {
    RayQuery<RAY_FLAG_FORCE_OPAQUE | RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES> q;
    q.TraceRayInline(g_scene, RAY_FLAG_NONE, 0xFF, ray); q.Proceed();
    if (q.CommittedStatus() == COMMITTED_TRIANGLE_HIT) {
      hit = true; t = q.CommittedRayT();
      // choque cercano. Sobre la malla cuenta desde 1 a 3 cm (los pliegues de la tela no); en una cara casi de costado al sol recien desde 5 a 12 cm
      // y de a poco: ahi las caras planas del modelo se tapan solas y se verian los triangulos. Fuera de la malla cuenta segun la altura sobre la superficie
      const float near = ground ? 1.0 : back ? 0.0 : on ? smoothstep(0.5 * s.fino, 1.5 * s.fino, t / (1.0 + 0.05 * min(dist, 40.0))) * lerp(smoothstep(0.05, 0.12, t) * smoothstep(0.02, 0.08, NL), 1.0, smoothstep(0.05, 0.2, NL)) : smoothstep(0.02, 0.045, t * NL + s.bias);
      w = lerp(near, 1.0, smoothstep(0.35, 0.7, t));
    }
  }
  if (hit && w < 0.99 && t < 0.35) {   // lo primero que toca no cuenta entero: puede haber otro cuerpo mas lejos que si
    ray.TMin = 0.35;
    RayQuery<RAY_FLAG_FORCE_OPAQUE | RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES> q;
    q.TraceRayInline(g_scene, RAY_FLAG_NONE, 0xFF, ray); q.Proceed();
    if (q.CommittedStatus() == COMMITTED_TRIANGLE_HIT) { const float t2 = q.CommittedRayT(), w2 = smoothstep(0.35, 0.7, t2); if (w2 > w) { w = w2; t = t2; } }
  }
  if (!hit) t = -1.0;
  return w;
}
#endif
