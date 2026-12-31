#ifndef PES_HAIR_DETAIL_HLSLI
#define PES_HAIR_DETAIL_HLSLI
// PES21 FX (14/12, hilo "Mejorar el pelo real de las caras") - MATERIAL DEL PELO EN EL G-BUFFER con las hebras reales prendidas
// (fila 638, x = 1 apaga; fila 639.x = 1 la pone la DLL cuando el buffer de hebras esta vivo: hairtan.cpp).
// Agustin: "pensa en los materiales de los pelos, y su reaccion a la luz, mejorando el detalle".
//  - la normal ya NO se tuerce hacia la banda de brillo (PESHairAniso): la banda la hace la pasada del sol con la direccion real de
//    cada hebra (pes_hair_bsdf.hlsli) y la normal queda para lo que es: el volumen del peinado con cualquier luz (sol, focos, cielo)
//  - TEXTURA DEL PELO SIN EMBORRONAR: las tarjetas de pelo se ven casi siempre de canto o estiradas (en la cara 55649 la textura trae
//    104 texeles por mm a lo largo de la hebra y 27 a traves) y el juego elige el nivel de la textura por el eje MAS estirado: lee
//    todo 4 a 8 veces mas borroso de lo que hace falta y los pelos pintados desaparecen. Aca se lee con el nivel del eje fino y
//    6 muestras a lo largo del eje estirado (filtro anisotropico hecho a mano, hasta 8x): color y alfa conservan los pelos
//  - RELIEVE DE HEBRA: cada pelo o mechon pintado se toma como un cilindro (el brillo del color = altura) y la normal se inclina a
//    traves de la hebra: toma luz y sombra propias con todas las luces, tambien de noche con los focos
//  - CONTRASTE ENTRE HEBRAS: el color de cada pelo pintado se separa un poco del promedio de sus vecinos (pelos claros y oscuros
//    mezclados, como el pelo real, que nunca es de un solo tono)
// Relieve y contraste solo de cerca (menos de ~1.6 mm por pixel); la lectura de la textura, siempre. w638 = cuanto (0 = 1).
bool PesHairNewOn() { return IniParams.Load(int2(638, 0)).x < 0.5 && IniParams.Load(int2(639, 0)).x > 0.5; }

struct PesHairGeo
{
  float3 across;   // en la vista: hacia donde crece la coordenada de la textura que cruza las hebras
  float lodA;      // nivel de la textura segun los texeles por pixel A TRAVES de las hebras
  float nearK;     // 1 de cerca .. 0 de lejos
  float2 dxT, dyT; // derivadas de pantalla del uv, en texeles
};
// FUERA de ramas (usa derivadas). v3 = unitario hacia la camara en la vista (TEXCOORD1), svz = SV_Position.z,
// alongV = las hebras corren a lo largo de v, Tu / Bv = tangente y binormal del modelo (solo si las derivadas no sirven)
PesHairGeo PesHairGeom(Texture2D<float4> tex, float2 uv, float3 v3, float svz, float4 projParam, bool alongV, float3 Tu, float3 Bv)
{
  PesHairGeo g;
  uint tw, th; tex.GetDimensions(tw, th);
  float2 ts = float2(max(tw, 1u), max(th, 1u));
  float2 ux = ddx(uv), uy = ddy(uv);
  g.dxT = ux * ts; g.dyT = uy * ts;
  float fU = length(float2(g.dxT.x, g.dyT.x)), fV = length(float2(g.dxT.y, g.dyT.y));
  g.lodA = log2(max(alongV ? fU : fV, 1e-4));
  float3 e = normalize(v3);
  float zl = projParam.z / (svz - projParam.w);
  float3 P = e * (zl / (abs(e.z) > 1e-3 ? e.z : 1e-3));
  float3 Px = ddx(P), Py = ddy(P);
  float dj = ux.x * uy.y - ux.y * uy.x;
  float3 A = (alongV ? (Px * uy.y - Py * ux.y) : (Py * ux.x - Px * uy.x)) * (dj < 0.0 ? -1.0 : 1.0);   // dP/du o dP/dv, con su signo
  float al = dot(A, A);
  float3 Am = normalize(alongV ? Tu : Bv);
  g.across = (abs(dj) > 1e-12 && al > 1e-20) ? A * rsqrt(al) : Am;
  g.nearK = saturate((1.6 - length(Px) * 1000.0) / 0.8);
  return g;
}
// lectura del color + alfa del pelo. Sin hebras reales: la de siempre (nivel lodIso + bias entre capLo y capHi)
float4 PesHairTex(Texture2D<float4> tex, SamplerState s, float2 uv, PesHairGeo g, float lodIso, float bias, float capLo, float capHi)
{
  if (!PesHairNewOn()) return tex.SampleLevel(s, uv, clamp(lodIso + bias, capLo, capHi));
  float lx = length(g.dxT), ly = length(g.dyT);
  float2 maj = lx >= ly ? g.dxT : g.dyT;
  float lmaj = max(lx, ly), lmin = max(min(lx, ly), 1e-4);
  float ratio = min(lmaj / lmin, 8.0);
  float lod = clamp(log2(max(lmaj / ratio, 1e-4)) + bias, capLo, capHi);
  uint tw, th; tex.GetDimensions(tw, th);
  float2 st = maj / float2(max(tw, 1u), max(th, 1u));
  float4 c = 0;
  [unroll] for (int i = 0; i < 6; i++) c += tex.SampleLevel(s, uv + st * ((i + 0.5) / 6.0 - 0.5), lod);
  return c / 6.0;
}
// relieve y contraste de hebra. Sin derivadas adentro (se puede llamar dentro de un if)
void PesHairDetail(Texture2D<float4> tex, SamplerState s, float2 uv, PesHairGeo g, bool alongV, inout float3 N, inout float3 alb)
{
  if (!PesHairNewOn()) return;
  float det = IniParams.Load(int2(638, 0)).w; det = det > 0.0 ? det : 1.0;
  float k = g.nearK * det;
  if (k <= 0.0) return;
  uint tw, th; tex.GetDimensions(tw, th);
  float lodD = clamp(g.lodA, 0.0, 8.0);
  float2 o = exp2(lodD + 0.5) / float2(max(tw, 1u), max(th, 1u));
  float2 ax = alongV ? float2(o.x, 0.0) : float2(0.0, o.y);
  const float3 kL = float3(0.299, 0.587, 0.114);
  float l0 = dot(tex.SampleLevel(s, uv, lodD).xyz, kL);
  float lp = dot(tex.SampleLevel(s, uv + ax, lodD).xyz, kL);
  float lm = dot(tex.SampleLevel(s, uv - ax, lodD).xyz, kL);
  float mean = (l0 + lp + lm) / 3.0;
  float gr = clamp((lp - lm) / max(mean, 0.04), -1.0, 1.0);
  N = normalize(N - g.across * gr * 0.55 * k);
  alb *= clamp(1.0 + (l0 - mean) / max(mean, 0.04) * 0.8 * k, 0.6, 1.5);
}
#endif
