// PES21 FX (22/12 tc7k1c) - LUZ DE AMBIENTE CON RAYOS EN LA COMPOSICION (619b, t65). La calcula rtshadow.cpp + src/rt/pes_rtamb_cs / pes_rtambf_cs
// a media resolucion: a = cuanto de la luz de ambiente tapan los cuerpos cercanos, rgb = sol que rebota en ellos (relativo al color del sol; negativo = pasto que un cuerpo deja a la sombra y no devuelve sol, y810).
//   808 (ini): x = 1 prende (fila vacia = apagado), y fuerza de la oclusion (0 = 1), z fuerza del rebote (0 = 1, negativo = nada), w rayos (0 = 4)
//   809 (DLL): x fuerza segun el tamano en pantalla (0 = nada en este cuadro), y alcance en metros, z ms de GPU, w = 1 con el color de cada cosa
#ifndef PES_RTAMB_HLSLI
#define PES_RTAMB_HLSLI
Texture2D<float4> PESRtAmb : register(t65);
// (23/12) la oclusion fina del juego (pliegues, costuras) con lo que tapan los cuerpos (rayos): manda la mas honda y la fina suma la mitad (raiz).
// Donde los rayos no ven nada (v = 1) queda la del juego tal cual, y nunca aclara
float3 PESRtOcc(float3 fina, float3 v) { return fina * min(v / sqrt(clamp(fina, 1e-4, 1.0)), 1.0); }   // = min(fina, v x raiz(fina)); fina puede pasar de 1 (reparto 655)
// los 4 de media resolucion de alrededor (el pixel 2 x h de cada uno), solo de la misma superficie. depth y prm = los de la composicion
float4 PESRtAmbAt(Texture2D<float4> depth, float4 prm, uint2 px) {
  uint w = 0, h = 0; PESRtAmb.GetDimensions(w, h);
  if (w < 16 || h < 16) return 0.0;
  const int2 lim = int2(w, h) - 1, b = int2(px >> 1); const float2 f = float2(px & 1) * 0.5;
  const float zc = prm.z / (depth.Load(int3(px, 0)).x - prm.w);
  float4 sum = 0.0, best = 0.0; float ws = 0.0, bd = 1e9;
  [unroll] for (int i = 0; i < 4; i++) {
    const int2 o = int2(i & 1, i >> 1), q = min(b + o, lim);
    const float dz = abs(prm.z / (depth.Load(int3(q * 2, 0)).x - prm.w) - zc) / max(zc, 0.05);
    const float4 v = PESRtAmb.Load(int3(q, 0));
    const float k = (o.x ? f.x : 1.0 - f.x) * (o.y ? f.y : 1.0 - f.y) * saturate(2.0 - dz / 0.01);
    sum += v * k; ws += k;
    if (dz < bd) { bd = dz; best = v; }
  }
  return ws > 0.05 ? sum / ws : (bd < 0.04 ? best : 0.0);   // un borde fino: el mas parecido; si ninguno se parece, nada
}
#endif
