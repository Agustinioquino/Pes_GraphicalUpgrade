// PES21 FX (22/12 tc7k1c) - el albedo del G-buffer a media resolucion (raiz cuadrada, RGBA8) para el rebote de luz con rayos (rtshadow.cpp ->
// src/rt/pes_rtamb_cs.hlsl). Pixel 2 x h, el mismo que mira el rayo.
Texture2D<float4> t : register(t0);
float4 main(float4 p : SV_Position) : SV_Target { return float4(sqrt(saturate(t.Load(int3(int2(p.xy) * 2, 0)).xyz)), 1.0); }
