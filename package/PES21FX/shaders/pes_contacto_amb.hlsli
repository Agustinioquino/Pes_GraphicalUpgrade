// PES21 (26/12 tc7k1c) CONTACTO A LA SOMBRA (la otra mitad de la v5 de pes_contact3.hlsli, x526 = 2.25). Agustin: "las sombras de contacto deben ser rehechas
// para funcionar de otra forma y mejor". Las versiones anteriores solo le sacaban luz al SOL: en un jugador de espaldas al sol (casi todo a la sombra) no habia nada
// que sacar y por eso "no hacen nada". Ahi la luz llega del cielo y del estadio, de todos lados: donde la manga toca el brazo, el cuello la remera, el short el
// muslo o la mano el cuerpo, entra menos. Se cuenta por pixel que parte del cielo queda libre alrededor, a 7 cm como mucho, con la mascara de visibilidad de
// Therrien, Levesque y Gilet 2023 (cada vecino tapa solo su grueso, no todo lo de atras: sin halos detras de brazos y manos). 3 cortes x 2 lados x 5 lecturas,
// direcciones fijas (sin ruido ni titileo).
// (27/12, Agustin: "la sombra de contacto esta siendo mal ejecutada no?") SI: los 7 cm se cortaban en 40 pixeles. En un primer plano 40 pixeles son 1 a 2 cm: la
// sombra quedaba pegada al borde y no se veia. Ahora llega a 160 pixeles, con 8 lecturas por lado, y tambien la reciben los botines y la pelota. Solo personajes y pelota; el pasto ya tiene la suya (536). Nunca en la boca, los ojos ni el pelo (lo decide quien llama)
float PESContactAmb(float2 uvC, float3 P, float3 N, float R, bool skinR) {
  const float2 px = g_psSystem.m_renderBuffer.zw; const float3 pp = g_psScene.m_projectionParam.xyz; const float2 cco = g_psScene.m_cameraCenterOffset.xy;
  const float pxW = 2.0 * abs(pp.y) * abs(P.z) * px.y;            // metros que mide un pixel
  const float rPx = min(R / max(pxW, 1e-6), 160.0);
  if (rPx < 2.5) return 1.0;
  const float3 V = -normalize(P); float acc = 0.0, wS = 0.0; const float err = 0.0012 + 0.6 * pxW;
  [loop] for (int s = 0; s < 3; s++) {
    float2 d; sincos((s + 0.5) * 1.04719755, d.y, d.x);
    float3 T = float3(d * px * float2(2.0, -2.0) * pp.xy * P.z, 0.0); T = normalize(T - V * dot(T, V));
    const float2 nS = float2(dot(N, T), dot(N, V)); const float nL = length(nS);
    if (nL < 0.05) continue;
    const float sn = nS.x / nL, cn = nS.y / nL; uint bits = 0u;
    [loop] for (int j = 0; j < 16; j++) {
      const float sd = j < 8 ? 1.0 : -1.0, k = (float)(j % 8) + 1.0;
      const float2 uv = uvC + d * px * (sd * max(rPx * pow(k / 8.0, 1.5), k));
      if (any(uv < 0.0) || any(uv > 1.0)) continue;
      const float zS = PESLinZ(uv); const float3 D = float3(((uv * float2(2, -2) + float2(-1, 1)) - cco) * pp.xy * zS, zS) - P; const float dl = length(D);
      if (dl > 2.0 * R || dot(D, N) < 0.10 * dl + err) continue;    // lo que esta en el mismo plano no tapa
      if (((uint)(inGBufferNormal.SampleLevel(g_samplerPoint_Clamp_s, uv, 0).z * 1023 + 0.5) & 15) == 3) continue;
      const float2 a = normalize(float2(dot(D, T), dot(D, V))), b = normalize(float2(dot(D, T), dot(D, V) - (skinR ? 0.05 : 0.04)));
      // angulo contra la normal, llevado a 0..1 con el peso del coseno
      float ua = a.x * cn - a.y * sn, ub = b.x * cn - b.y * sn;
      if (a.x * sn + a.y * cn < 0.0) ua = ua < 0.0 ? -1.0 : 1.0;
      if (b.x * sn + b.y * cn < 0.0) ub = ub < 0.0 ? -1.0 : 1.0;
      ub = lerp(ua, ub, saturate(2.0 - dl / R));                    // se va suave con la distancia
      const float lo = 0.5 + 0.5 * min(ua, ub), hi = 0.5 + 0.5 * max(ua, ub);
      const uint i0 = (uint)min(lo * 32.0, 31.0), nb = min((uint)((hi - lo) * 32.0 + 0.5), 32u - i0);
      if (nb > 0u) bits |= (0xFFFFFFFFu >> (32u - nb)) << i0;
    }
    acc += (1.0 - countbits(bits) / 32.0) * nL; wS += nL;
  }
  return wS > 0.05 ? saturate(acc / wS) : 1.0;
}
