// PES21 FX (13/12 tc7k1c) SSS EN LA TEXTURA (GPU Gems 3 cap. 14, d'Eon y Luebke). Agustin: "hace el sss en textura".
// La DLL (skintex.cpp) repite el dibujo de la piel de la cara (VS faab87ee / 455eb97b del mod) con este GS, que despliega cada
// triangulo sobre su UV dentro del cuadro de 512 x 512 de ese jugador (atlas 1024 x 1024, 4 cuadros). El PS (pes_skintex_ps) guarda
// ahi la luz del sol que llega a cada punto de la piel (con la sombra propia del atlas t30 y la del estadio). En el Present la luz se
// difunde en milimetros reales con los 6 perfiles de la piel (pes_skintex_blur_ps) y la cara la lee en el cuadro siguiente (5ce3).
// b8 = cuadro de este jugador: xy origen (0..1 del atlas), z escala, w valido
cbuffer PESSkinTexSlot : register(b8) { float4 g_stSlot; }

#ifdef PES_ST_VS_B
struct FaceV {   // salida del VS 455eb97b (cara animada): la UV de la cara en TEXCOORD0.zw (como ce188)
  float4 pos : SV_Position0;
  float4 c1 : COLOR0;
  float4 uv4 : TEXCOORD0;
  float4 o3 : TEXCOORD4;
  float4 o4 : TEXCOORD5;
  float4 o5 : TEXCOORD6;
  float4 nrm : TEXCOORD7;
  float4 clipCP : TEXCOORD8;
  float2 ww : TEXCOORD9;
  float4 pR : TEXCOORD10;
  float4 pD : TEXCOORD11;
  float4 pV : TEXCOORD12;
};
float2 FaceUV(FaceV v) { return v.uv4.zw; }
#else
struct FaceV {   // salida del VS faab87ee (cabeza)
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
  float4 pD : TEXCOORD11;
  float4 pV : TEXCOORD12;
};
float2 FaceUV(FaceV v) { return v.uv; }
#endif

struct STOut {
  float4 pos : SV_Position;   // lugar en el atlas (la UV de la cara)
  float4 cp  : TEXCOORD0;     // posicion en el clip de la camara (para la vista de la luz y del atlas de sombras)
  float3 pG  : TEXCOORD1;     // posicion en la vista del juego (para el signo de los ejes de la normal)
  float3 nG  : TEXCOORD2;     // normal suave del vertice en la vista del juego
};

[maxvertexcount(3)]
void main(triangle FaceV v[3], inout TriangleStream<STOut> s) {
  float2 u0 = FaceUV(v[0]), u1 = FaceUV(v[1]), u2 = FaceUV(v[2]);
  // fuera del cuadro 0..1 (otra parte de la textura) o detras de la camara: no va
  float2 lo = min(u0, min(u1, u2)), hi = max(u0, max(u1, u2));
  if (any(hi < 0.0) || any(lo > 1.0)) return;
  if (min(v[0].pos.w, min(v[1].pos.w, v[2].pos.w)) <= 0.01) return;
  [unroll] for (int i = 0; i < 3; i++) {
    STOut o;
    float2 uv = (i == 0) ? u0 : ((i == 1) ? u1 : u2);
    o.pos = float4((g_stSlot.xy + saturate(uv) * g_stSlot.z) * float2(2.0, -2.0) + float2(-1.0, 1.0), 0.5, 1.0);
    o.cp = v[i].pos; o.pG = v[i].pV.xyz; o.nG = v[i].nrm.xyz;
    s.Append(o);
  }
}
