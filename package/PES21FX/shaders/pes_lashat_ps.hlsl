// PES21 FX (03/12 55gg2s) pestanas 3D en el atlas de sombra (ver pes_lashat_gs.hlsl): solo profundidad; el alfa de la textura de
// pestanas de esa cara (t0 del dibujo del juego) decide por pixel con un tramado fijo en el atlas, asi una punta translucida
// (alfa 0.3) tapa ~30 % de los texeles y el PCF de la pasada del sol la convierte en sombra parcial (penumbra real, no placa negra).
// 562.z = cuanto tapan (1 = lo del alfa; 0.5 = la mitad)
Texture2D<float4> tLash : register(t0);
SamplerState sLash : register(s15);
Texture1D<float4> IniParams : register(t120);
float Bayer4(uint2 p) {
  const float m[16] = { 0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5 };
  return (m[(p.y & 3) * 4 + (p.x & 3)] + 0.5) / 16.0;
}
void main(float4 pos : SV_Position, float2 uv : TEXCOORD0)
{
  float a = tLash.Sample(sLash, uv).a * saturate(IniParams.Load(int2(562, 0)).z);
  if (a <= Bayer4(uint2(pos.xy))) discard;
}
