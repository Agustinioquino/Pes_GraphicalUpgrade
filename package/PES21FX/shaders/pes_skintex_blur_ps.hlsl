// PES21 FX (13/12 tc7k1c) SSS EN LA TEXTURA - difusion de la luz de la piel en el atlas de 4 cuadros de 512 (ver pes_skintex_gs.hlsli).
// La suma de 6 gaussianas de la piel (d'Eon y Luebke 2007, varianzas 0.0064 / 0.0484 / 0.187 / 0.567 / 1.99 / 7.41 mm2) se arma
// encadenando gaussianas separables: cada una sale de la anterior con la varianza que falta, y se suma al resultado con su peso por
// color (rojo lejos, verde medio, azul casi nada). El radio va en milimetros REALES de piel: alfa = mm por texel en ese punto (mismo
// resultado de cerca y de lejos, sin depender de la pantalla). Solo dentro del cuadro de cada jugador y solo con texels de piel.
// b0: x,y direccion (1,0 / 0,1), z sigma en mm, w modo (0 = pasada H, 1 = pasada V que tambien suma al resultado, 2 = inicio)
//     g_bW.rgb = peso de esta gaussiana por color
Texture2D<float4> g_stSrc : register(t0);
cbuffer PESSkinTexBlur : register(b0) { float4 g_bDir; float4 g_bW; }
// (15/12 tc7k1c) g_bW.w = lado del cuadro de cada jugador en texels (0 = 512, la cara; el cuerpo usa 1024)
struct PSIn { float4 pos : SV_Position; float2 uv : TEXCOORD0; };
void main(PSIn i, out float4 o0 : SV_Target0, out float4 o1 : SV_Target1) {
  int2 p = int2(i.pos.xy);
  const int kStSlot = g_bW.w > 0.5 ? (int)(g_bW.w + 0.5) : 512;
  int2 org = (p / kStSlot) * kStSlot, hi = org + (kStSlot - 1);
  float4 c = g_stSrc.Load(int3(p, 0));
  o1 = 0.0;
  if (c.a <= 0.0) { o0 = 0.0; return; }
  if (g_bDir.w > 1.5) { o0 = float4(c.rgb * g_bW.rgb, c.a); return; }
  float sig = g_bDir.z / c.a;   // texels
  float3 r = c.rgb;
  if (sig > 0.3) {
    float st = sig * 0.5;   // 13 lecturas = +-3 sigma
    float3 acc = 0.0; float ws = 0.0;
    [unroll] for (int k = -6; k <= 6; k++) {
      float x = k * st;
      int2 q = clamp(p + int2(round(g_bDir.xy * x)), org, hi);
      float4 t = g_stSrc.Load(int3(q, 0));
      if (t.a <= 0.0) continue;   // fuera de la piel (borde de la isla de UV): no oscurece
      float w = exp(-0.5 * (k * 0.5) * (k * 0.5));
      acc += w * t.rgb; ws += w;
    }
    r = acc / max(ws, 1e-6);
  }
  o0 = float4(r, c.a);
  o1 = float4(r * g_bW.rgb, 0.0);
}
