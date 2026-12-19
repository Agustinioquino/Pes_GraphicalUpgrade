// PES21 FX (15/12 tc7k1c) SSS en la textura del cuerpo: MEDIDA de la distancia de cada cuerpo a la camara (para elegir los 4 mas
// cercanos). La DLL repite el dibujo de la piel del cuerpo con este GS sobre una textura de 64 x 1: cada cuerpo del cuadro tiene su
// columna (b8 x) y uno de cada 16 triangulos deja ahi su distancia (w del clip, metros); la mezcla MIN deja la menor.
cbuffer PESBodyTexMeasure : register(b8) { float4 g_btM; }
struct BodyV {
  float4 pos : SV_Position0;
  float4 c1 : COLOR0;
  float2 uv : TEXCOORD0;
  float2 ww : TEXCOORD9;
  float4 o3 : TEXCOORD4;
  float4 o4 : TEXCOORD5;
  float4 o5 : TEXCOORD6;
  float4 nrm : TEXCOORD7;
  float4 clipCP : TEXCOORD8;
  float4 pR : TEXCOORD10;
  float4 pV : TEXCOORD12;
};
struct MOut { float4 pos : SV_Position; float d : TEXCOORD0; };
[maxvertexcount(1)]
void main(triangle BodyV v[3], uint pid : SV_PrimitiveID, inout PointStream<MOut> s) {
  if ((pid & 15u) != 0u) return;
  float w = min(v[0].pos.w, min(v[1].pos.w, v[2].pos.w));
  if (w <= 0.01) return;   // detras de la camara
  // fuera de la pantalla (con margen): no cuenta
  float2 n = v[0].pos.xy / v[0].pos.w; if (any(abs(n) > 1.3)) return;
  MOut o; o.pos = float4((g_btM.x + 0.5) / 64.0 * 2.0 - 1.0, 0.0, 0.5, 1.0); o.d = w;
  s.Append(o);
}
