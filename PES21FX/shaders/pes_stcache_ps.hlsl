// PES21 FX (03/12 sg9jj5, paso 3) - cache del estadio, llenado: cada punto escribe su luz y su distancia; la mezcla del target
// (color x alfa + lo anterior x (1 - alfa)) las promedia en el tiempo. Target 0: rgb = luz x confianza, a = confianza.
// Target 1: x = distancia x confianza, y = confianza de la distancia (el cielo no anota distancia). Ver pes_stcache.hlsli
struct PSIn { float4 pos : SV_Position; float4 col : COLOR0; float2 dst : TEXCOORD0; };
struct PSOut { float4 c0 : SV_Target0; float4 c1 : SV_Target1; };
PSOut main(PSIn i) {
  PSOut o;
  o.c0 = i.col;
  o.c1 = float4(i.dst.x, 1.0, 0.0, i.dst.y);
  return o;
}
