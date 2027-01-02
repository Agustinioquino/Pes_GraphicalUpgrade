// PES21 FX (22/12 tc7k1c) - RAYOS: triangulo de relleno que vuelve al principio la cuenta de la salida de vertices, una vez por cuadro (rtshadow.cpp).
// w = -1: pes_rt_pack_cs lo saltea
float4 main(uint id : SV_VertexID) : WPOS { return float4(0.0, 0.0, 0.0, -1.0); }
