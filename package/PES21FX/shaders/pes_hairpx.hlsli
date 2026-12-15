// (15/12 q6o44g) HEBRAS FINAS A UN PIXEL CON TRANSPARENCIA (Agustin 12:2x: "me gusta lo q me propusiste" = primero el ensanche a un
// pixel). Solo para el pelo con hebras dentro del modelo (color de vertice B = numero de hebra 1..60, build3.py); las tarjetas del juego
// (B = 0.5) y cualquier otro pelo no cambian.
// Por que: una hebra real mide 0.3-0.4 mm de ancho; a mas de ~70 cm de la camara es mas fina que un pixel y la rasterizacion la dibuja a
// saltos (aparece y desaparece entre cuadros = titila, se ve "borrosa" o rota). Como en el pelo de hebras de Frostbite (2019): cada cinta
// se abre en pantalla hasta un pixel de ancho y la diferencia se paga con transparencia (la trama de alfa que el pelo ya usa: o1.w),
// asi cada hebra cubre en promedio lo que cubriria de verdad y el TAA la junta sin titilar.
// De paso, de cerca la cinta vista de canto (que hoy casi desaparece) se abre al ancho real de un pelo redondo.
// Fila 646: z = 1 apaga (todo como antes), w = ancho minimo en pixeles (0 = 1).
// Lado de cada vertice: build3 / strands3 / fill ponen el vertice izquierdo en -T con la normal inclinada a -T: lado = signo(N . T).
// Necesita: g_vsScene (b2, m_projection y m_viewportSize) e IniParams (t120) declarados antes del include.

float2 PesHpxD(float3 d, float4 cp, float2 hv)   // pixeles por metro que se mueve el punto en pantalla si se corre d (vista) un metro
{
  float4x4 P = g_vsScene.m_projection;
  float2 dc = float2(dot(d, P._m00_m10_m20), dot(d, P._m01_m11_m21));
  float dw = dot(d, P._m03_m13_m23);
  return (dc - cp.xy / cp.w * dw) / cp.w * hv;
}

// cp = posicion de recorte (x, y, z, w); tV = costado de la cinta (vista), bV = largo de la hebra (vista); devuelve el factor de cobertura
float PesHairPxWiden(inout float4 cp, float3 tV, float3 bV, float3 nObj, float4 tObj, float4 col)
{
  if (!(col.z > 0.002 && col.z < 0.25)) return 1.0;
  float4 P646 = IniParams.Load(int2(646, 0));
  if (P646.z > 0.5 || cp.w < 0.02) return 1.0;
  float2 vp = g_vsScene.m_viewportSize.xy;
  if (vp.x < 16.0 || vp.y < 16.0) vp = float2(1920.0, 1080.0);
  float2 hv = 0.5 * vp;
  float ppm = abs(g_vsScene.m_projection._m11) * hv.y / cp.w;   // pixeles por metro a esta distancia
  float2 sB = PesHpxD(bV, cp, hv);
  float lB = length(sB);
  if (lB < 0.05 * ppm) return 1.0;   // hebra que apunta a la camara: no hay costado claro
  float2 perp = float2(-sB.y, sB.x) / lB;
  float along = dot(PesHpxD(tV, cp, hv), perp);
  // medio ancho real estimado: ~0.17 mm (0.38 arriba / 0.29 costados, raiz6 PES_ANCHO 0.72) y la punta afinada (R = raiz a punta)
  float hw = 0.17e-3 * lerp(1.0, 0.3, smoothstep(0.7, 1.0, saturate(col.x)));
  float trueH = hw * ppm;                                   // medio ancho de un pelo redondo en pantalla
  float tgtH = 0.5 * (P646.w > 0.0 ? clamp(P646.w, 0.5, 3.0) : 1.0);
  float want = max(trueH, tgtH);
  float push = clamp(want - hw * abs(along), 0.0, 2.0);
  float side = dot(nObj, tObj.xyz) >= 0.0 ? 1.0 : -1.0;
  float sgn = side * (along >= 0.0 ? 1.0 : -1.0);
  cp.xy += perp * (push * sgn) / hv * cp.w;
  return max(saturate(trueH / want), 0.1);
}
