// PES21 FX (22/12) - movimiento del pelo en vivo: lo que lee cada VS que dibuja el pelo. La cuenta se hace una vez por cuadro en la placa
// (pes_hairsim*_cs.hlsl) y queda guardada en t114: por nodo, cuanto se corre el pelo respecto del peinado en este cuadro y en el anterior, y
// cuanto gira. Se suma a la posicion de REPOSO, antes de los huesos: sirve igual para las sombras, el G-buffer y el vector de movimiento.
// El numero de nodo viene en el modelo (juego41.py / build3.py) en los lugares de hueso que no se usan (peso 0) y, con 2 huesos, 4 bits en R.
// Fila 806 z: 1 = se mueve. Modelos de antes, otros jugadores, otra cara o fila en 0: exacto como el juego.
#ifndef PES_HAIRSIM_VS_HLSLI
#define PES_HAIRSIM_VS_HLSLI
StructuredBuffer<uint4> g_pesHairSim : register(t114);
// numero de nodo del vertice (0 = no se mueve). bi pasa a 0 donde el peso es 0 (ahi no hay un hueso, hay un numero)
uint PesHairSimId(inout uint4 bi, float4 bw, float4 col)
{
  uint id = 0;
  if (col.z > 0.002 && col.z < 0.2373 && col.y < 79.5 / 255.0)          // solo hebras de la cabeza del modelo (B 1..60, G 0..79)
    id = bw.y > 0.0 ? (bi.z | (bi.w << 8) | ((uint)round(col.x * 255.0) << 16)) : (bi.y | (bi.z << 8) | (bi.w << 16));
  bi = uint4(bi.x, bw.y > 0.0 ? bi.y : 0u, bw.z > 0.0 ? bi.z : 0u, bw.w > 0.0 ? bi.w : 0u);
  if (id == 0 || IniParams.Load(int2(806, 0)).z < 0.5) return 0;
  uint4 h = g_pesHairSim[0]; if (h.w != 1u) return 0;
  float3 d = float3(g_vsObject.m_world._m30, g_vsObject.m_world._m31, g_vsObject.m_world._m32) - asfloat(h.xyz);
  return dot(d, d) < 0.09 ? id : 0;                                            // el pelo de ese jugador (origen del modelo a menos de 30 cm)
}
float3 PesHairSimV(uint a, uint b) { return float3((int)(a << 16) >> 16, (int)a >> 16, (int)(b << 16) >> 16) * (1.0 / 400000.0); }
float3 PesHairSimTurn(float3 s, float3 v) { float c = sqrt(saturate(1.0 - dot(s, s))); return v * c + cross(s, v) + s * (dot(s, v) / (1.0 + c)); }
void PesHairSimMove(uint id, inout float3 p, inout float3 q, inout float3 n, inout float3 t)       // p actual, q anterior, n normal, t costado
{
  if (id == 0) return;
  uint4 o = g_pesHairSim[id]; p += PesHairSimV(o.x, o.y); q += PesHairSimV(o.z, o.w);
  uint r = (o.y >> 16) | (o.w & 0xffff0000u); float3 s = float3(r & 1023u, (r >> 10) & 1023u, (r >> 20) & 1023u) / 511.0 - 1.0;
  n = PesHairSimTurn(s, n); t = PesHairSimTurn(s, t);
}
#endif
