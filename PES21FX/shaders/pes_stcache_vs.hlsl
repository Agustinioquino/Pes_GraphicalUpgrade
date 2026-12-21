// PES21 FX (03/12 sg9jj5, paso 3) - cache del estadio, llenado: 320 x 180 PUNTOS de la imagen de este cuadro (Draw de 57.600 vertices,
// lista de puntos, sin buffer de vertices). Cada punto lee la profundidad y la luz de un pixel, lo lleva al mundo y, si esta fuera de
// la cancha, se dibuja en el panorama en la direccion en que se lo ve desde el medio de la cancha. La mezcla (alfa) lo promedia en el
// tiempo. Ver pes_stcache.hlsli. t0 profundidad, t1 normal, t2 albedo, t3 luz difusa, t4 material, t120 parametros; b2 escena (crudo).
cbuffer cScene : register(b2) { float4 c[30]; };
Texture2D<float4> inDepth : register(t0);
Texture2D<float4> inNrm   : register(t1);
Texture2D<float4> inAlb   : register(t2);
Texture2D<float4> inDif   : register(t3);
Texture2D<float4> inMat   : register(t4);
Texture1D<float4> IniParams : register(t120);
SamplerState sPoint : register(s0);
#include "pes_stcache.hlsli"
struct VSOut { float4 pos : SV_Position; float4 col : COLOR0; float2 dst : TEXCOORD0; };

VSOut main(uint vid : SV_VertexID) {
  VSOut o; o.pos = float4(4.0, 4.0, 4.0, 1.0); o.col = 0.0; o.dst = 0.0;   // fuera del cuadro: el punto no se dibuja
  float ix = (float)(vid % 320u), iy = (float)(vid / 320u);
  float fr = IniParams.Load(int2(155, 0)).y;
  // cada cuadro otro lugar dentro de su celda (la grilla barre toda la imagen en pocos cuadros)
  float2 jit = frac(float2(0.7548776662, 0.5698402910) * fr + frac(52.9829189 * frac(dot(float2(ix, iy), float2(0.06711056, 0.00583715)))));
  float2 uv = (float2(ix, iy) + jit) / float2(320.0, 180.0);
  float d0 = inDepth.SampleLevel(sPoint, uv, 0).x;
  float4 cx, cy, cz; PESStBasis(cx, cy, cz);
  float2 sC = uv * float2(2, -2) + float2(-1, 1);
  if (d0 < 1e-6) {
    // cielo, solo bien arriba (mas de 30 grados: mas abajo, desde otro lugar de la cancha ahi puede haber tribuna): "visto y vacio"
    float3 dw = PESStDirToWorld(float3((sC - c[28].xy) * c[21].xy, 1.0), cx, cy, cz);
    dw = normalize(dw + 1e-6);
    if (dw.y > 0.5) {
      float2 p = PESStUV(dw);
      o.pos = float4(p.x * 2.0 - 1.0, 1.0 - p.y * 2.0, 0.5, 1.0); o.col = float4(0.0, 0.0, 0.0, 0.03); o.dst = float2(0.0, 0.0);
    }
    return o;
  }
  float z = c[21].z / (d0 - c[21].w);
  uint ty = ((uint)(inNrm.SampleLevel(sPoint, uv, 0).z * 1023.0 + 0.5)) & 15u;
  float3 pW = PESStToWorld(float3((sC - c[28].xy) * c[21].xy * z, z), cx, cy, cz);
  float3 rel = pW - kStC; float dist = length(rel);
  bool keep = z > 2.0 && z < 700.0 && ty != 3u                              // ni pasto
    && !(abs(pW.x) < kStPitch.x && abs(pW.z) < kStPitch.y)                   // ni lo que esta dentro de la cancha (jugadores, arcos)
    && pW.y > -3.0 && pW.y < 150.0 && abs(pW.x) < 500.0 && abs(pW.z) < 500.0 && dist > 20.0;
  if (!keep) return o;
  float3 alb = inAlb.SampleLevel(sPoint, uv, 0).xyz;
  float3 L = alb * max(inDif.SampleLevel(sPoint, uv, 0).xyz, 0.0);
  // los carteles LED emiten (misma cuenta que pes_ssgi_ps, 541)
  { float4 P541 = IniParams.Load(int2(541, 0)); if (all(P541 == 0.0)) P541 = float4(1, 0, 0, 1);
    float4 LD = IniParams.Load(int2(141, 0));
    float4 gm = inMat.SampleLevel(sPoint, uv, 0);
    if (P541.w > 0.5 && P541.x > 0.001 && LD.x > 0.5 && abs(gm.x - 0.99215686) < 0.0025 && abs(gm.y - 0.00392157) < 0.0018 && gm.z < 0.002)
      L += alb * ((LD.y > 0.0 ? LD.y : 1.0) * 2500.0 * c[23].z) * saturate(P541.x); }
  // se guarda sin la exposicion de este cuadro (la camara la cambia sola): el que lee la vuelve a poner
  L = min(L / max(c[23].z * 2500.0, 1e-6), 64.0);
  if (!all(L == L)) return o;
  float2 p = PESStUV(rel / dist);
  o.pos = float4(p.x * 2.0 - 1.0, 1.0 - p.y * 2.0, 0.5, 1.0);
  o.col = float4(L, 0.10); o.dst = float2(dist, 0.10);
  return o;
}
