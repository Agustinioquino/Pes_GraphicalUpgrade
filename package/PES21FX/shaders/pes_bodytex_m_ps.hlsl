// PES21 FX (15/12 tc7k1c) SSS en la textura del cuerpo: medida de la distancia (ver pes_bodytex_m_gs.hlsl)
struct MOut { float4 pos : SV_Position; float d : TEXCOORD0; };
float4 main(MOut i) : SV_Target0 { return float4(i.d, 0.0, 0.0, 0.0); }
