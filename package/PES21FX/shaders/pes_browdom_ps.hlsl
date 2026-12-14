// PES21 FX (13/12 hilo cejas, Agustin: "las cejas con hebras no tienen translucidez", "mejora con la dll") - MAPA DE OPACIDAD DE LAS CEJAS.
// Lo dibuja la DLL (hooks.cpp BrowAtlas) en lugar de meter las hebras en la profundidad del atlas de sombra: textura R16F a media
// resolucion del atlas (headshadow.cpp), mezcla aditiva. Cada hebra suma su densidad optica (-ln de la luz que deja pasar en ese
// texel). Las pasadas del sol (pes_headshadow.hlsli, t60) multiplican la luz por exp(-densidad): la piel de abajo recibe la luz que
// cruzan los pelos (antes todo o nada con el 1/3 de pelos que entraban al azar en la profundidad) y las hebras la mitad (las de arriba
// tapan a las de abajo). Solo suma lo que esta delante de la piel de su cabeza visto desde el sol (t0 = profundidad del atlas, sin
// las hebras): las cejas del otro lado de la cabeza no oscurecen la frente que da al sol.
Texture2D<float> tAtlasDepth : register(t0);
Texture1D<float4> IniParams : register(t120);
struct GSOut {
  float4 pos : SV_Position;
  float3 nrmV : TEXCOORD0;
  float3 col : TEXCOORD1;
  float3 tw : TEXCOORD2;
  float2 motion : TEXCOORD3;
  float3 viewV : TEXCOORD4;
  float3 col2 : TEXCOORD5;
  float3 tanV : TEXCOORD6;
  float3 posV : TEXCOORD7;
};
float main(GSOut i) : SV_Target0
{
  float4 G = IniParams.Load(int2(560, 0));
  float range = G.w > 1.5 ? max(G.x, 0.1) + max(G.y, 0.1) : 2.0 * max(IniParams.Load(int2(316, 0)).w, 0.1);
  bool rev = ((int)(IniParams.Load(int2(317, 0)).w + 0.5) & 1) != 0;
  // el mapa es la mitad del atlas: el texel del atlas de este pixel = 2 x (el mas lejano del sol de los 4: en el borde de la piel la hebra entra)
  int2 a = int2(i.pos.xy * 2.0);
  float d = tAtlasDepth.Load(int3(a, 0)), d1 = tAtlasDepth.Load(int3(a + int2(1, 0), 0)), d2 = tAtlasDepth.Load(int3(a + int2(0, 1), 0)), d3 = tAtlasDepth.Load(int3(a + int2(1, 1), 0));
  float skin = rev ? min(min(d, d1), min(d2, d3)) : max(max(d, d1), max(d2, d3));
  float tol = 0.008 / range;                                   // 8 mm: la hebra puede quedar apenas detras de la piel tramada del atlas
  float z = i.pos.z;
  if (rev ? (z < skin - tol) : (z > skin + tol)) discard;     // detras de la piel (otro lado de la cabeza)
  return i.col.x;
}
