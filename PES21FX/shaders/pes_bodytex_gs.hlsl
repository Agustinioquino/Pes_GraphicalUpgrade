// PES21 FX (15/12 tc7k1c) SSS EN LA TEXTURA DEL CUERPO. Agustin (15/12): "quiero que el sss se aplique a las partes del cuerpo".
// Igual que la cara (pes_skintex_gs.hlsli, GPU Gems 3 cap. 14), con el VS de la piel del cuerpo 1c02a92a: la DLL (skintex.cpp) repite
// cada dibujo de brazos, manos, muslos y torso de los 4 cuerpos mas cercanos con este GS, que despliega cada triangulo sobre su UV en
// el cuadro de 1024 x 1024 de ese jugador (atlas 2048 x 2048). Cada parte usa su propia textura (y su propia UV), asi que el cuadro se
// reparte: brazos y manos arriba (1024 x 668), muslos abajo a la izquierda, torso (v 0..0.5) abajo a la derecha, con 12 texels de
// separacion (la difusion no cruza de una parte a otra).
// b8: g_btDst = lugar de esta parte en el atlas (xy origen, zw tamano, 0..1); g_btSrc = parte de la UV que entra (xy origen, zw tamano)
// (23/12) g_btDst = lugar en el PRIMER cuadro; el cuadro de este cuerpo sale de su lugar en la cancha (pes_bodyslot.hlsli)
cbuffer PESBodyTexPart : register(b8) { float4 g_btDst; float4 g_btSrc; float4 g_btInfo; }   // g_btInfo.z = parte (0 brazos, 1 muslos, 2 torso)
#define PES_BT_LOOKUP
#include "pes_bodyslot.hlsli"

struct BodyV {   // salida del VS 1c02a92a (piel del cuerpo)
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

struct STOut {
  float4 pos : SV_Position;   // lugar en el atlas (la UV de la parte)
  float4 cp  : TEXCOORD0;     // posicion en el clip de la camara
  float3 pG  : TEXCOORD1;     // posicion en la vista del juego
  float3 nG  : TEXCOORD2;     // normal suave del vertice en la vista del juego
};

[maxvertexcount(3)]
void main(triangle BodyV v[3], inout TriangleStream<STOut> s) {
  float btW; int btS = PesBtSlot((int)(g_btInfo.z + 0.5), btW);
  if (btS < 0) return;   // este cuerpo no tiene cuadro
  float2 btO = g_btDst.xy + PesBtCell(btS);
  float2 q0 = (v[0].uv - g_btSrc.xy) / g_btSrc.zw, q1 = (v[1].uv - g_btSrc.xy) / g_btSrc.zw, q2 = (v[2].uv - g_btSrc.xy) / g_btSrc.zw;
  float2 lo = min(q0, min(q1, q2)), hi = max(q0, max(q1, q2));
  if (any(hi < 0.0) || any(lo > 1.0)) return;   // fuera de la parte de la UV que entra
  if (min(v[0].pos.w, min(v[1].pos.w, v[2].pos.w)) <= 0.01) return;
  [unroll] for (int i = 0; i < 3; i++) {
    STOut o;
    float2 q = (i == 0) ? q0 : ((i == 1) ? q1 : q2);
    o.pos = float4((btO + saturate(q) * g_btDst.zw) * float2(2.0, -2.0) + float2(-1.0, 1.0), 0.5, 1.0);
    o.cp = v[i].pos; o.pG = v[i].pV.xyz; o.nG = v[i].nrm.xyz;
    s.Append(o);
  }
}
