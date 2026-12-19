// PES21 FX (15/12 q6o44g) MAPA DE OPACIDAD DE 4 CAPAS DEL PELO CON HEBRAS: lo dibuja la DLL (hooks.cpp HairDomReplay) repitiendo el
// dibujo del pelo marcado como modelo con hebras (hairtan.cpp) con el VS del juego (2f1af485 / db8b4ecb) y el b2 de la caja de cada
// cabeza (headshadow.cpp, m_viewportSize.z = -1: pes_hairpx.hlsli ensancha a un texel del mapa con su cobertura en o1.w).
// RGBA16F a media resolucion del atlas, mezcla aditiva: cada hebra suma su cobertura en la capa que le toca segun cuanto mas lejos del
// sol esta que lo primero que ve el sol en el atlas (t0 = profundidad del atlas, con el pelo): 0-2, 2-6, 6-14 y 14-40 mm (fila 721 y).
// Lo lee pes_hairdom.hlsli en las pasadas del sol (t63). Solo entradas que estan en los dos VS (posicion y color), en el mismo orden.
Texture2D<float> tAtlasDepth : register(t0);
Texture1D<float4> IniParams : register(t120);

float4 main(float4 v0 : SV_Position0, float4 v1 : COLOR0) : SV_Target0
{
  float4 G = IniParams.Load(int2(560, 0));
  float range = G.w > 1.5 ? max(G.x, 0.1) + max(G.y, 0.1) : 2.0 * max(IniParams.Load(int2(316, 0)).w, 0.1);
  bool rev = ((int)(IniParams.Load(int2(317, 0)).w + 0.5) & 1) != 0;
  float4 P721 = IniParams.Load(int2(721, 0));
  float last = P721.y > 0.0 ? clamp(P721.y, 15.0, 200.0) * 0.001 : 0.040;
  int2 a = int2(v0.xy) * 2;                                    // el mapa es la mitad del atlas
  float d0 = tAtlasDepth.Load(int3(a, 0)), d1 = tAtlasDepth.Load(int3(a + int2(1, 0), 0));
  float d2 = tAtlasDepth.Load(int3(a + int2(0, 1), 0)), d3 = tAtlasDepth.Load(int3(a + int2(1, 1), 0));
  float first = rev ? max(max(d0, d1), max(d2, d3)) : min(min(d0, d1), min(d2, d3));   // lo mas cercano al sol
  float dz = (rev ? (first - v0.z) : (v0.z - first)) * range;  // metros detras de eso (negativo = el atlas no lo tenia: capa 0)
  if (dz > last) discard;                                      // pelo del otro lado de la cabeza
  float c = saturate(v1.w);                                    // cobertura de la hebra en este texel (pes_hairpx.hlsli)
  if (dz < 0.002) return float4(c, 0, 0, 0);
  if (dz < 0.006) return float4(0, c, 0, 0);
  if (dz < 0.014) return float4(0, 0, c, 0);
  return float4(0, 0, 0, c);
}
