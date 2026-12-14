#ifndef PES_HAIR_DETAIL_HLSLI
#define PES_HAIR_DETAIL_HLSLI
// PES21 FX (14/12, hilo "Mejorar el pelo real de las caras") - MATERIAL DEL PELO EN EL G-BUFFER con las hebras reales prendidas
// (fila 638, x = 1 apaga; fila 639.x = 1 la pone la DLL cuando el buffer de hebras esta vivo: hairtan.cpp).
// Agustin: "pensa en los materiales de los pelos, y su reaccion a la luz, mejorando el detalle".
//  - la normal ya NO se tuerce hacia la banda de brillo (PESHairAniso): la banda la hace la pasada del sol con la direccion real de
//    cada hebra (pes_hair_bsdf.hlsli) y la normal queda para lo que es: el volumen del peinado con cualquier luz (sol, focos, cielo)
//  - RELIEVE DE HEBRA: cada pelo pintado en la textura se toma como un cilindro (el brillo del color = altura) y la normal se inclina
//    a traves de la hebra: los mechones pintados toman luz y sombra propias con todas las luces, tambien de noche con los focos
//  - CONTRASTE ENTRE HEBRAS: el color de cada pelo pintado se separa un poco del promedio de sus vecinos (pelos claros y oscuros
//    mezclados, como el pelo real, que nunca es de un solo tono)
// Solo de cerca (cuando la textura se ve casi 1 a 1); de lejos no cambia nada. w638 = cuanto (0 = 1).
bool PesHairNewOn() { return IniParams.Load(int2(638, 0)).x < 0.5 && IniParams.Load(int2(639, 0)).x > 0.5; }
// tex = textura del pelo, lod = nivel con que se la esta leyendo, alongV = las hebras corren a lo largo de v,
// Tu / Bv = tangente y binormal del modelo en la vista. Sin derivadas adentro (se puede llamar dentro de un if).
void PesHairDetail(Texture2D<float4> tex, SamplerState s, float2 uv, float lod, bool alongV, float3 Tu, float3 Bv, inout float3 N, inout float3 alb)
{
  if (!PesHairNewOn()) return;
  float det = IniParams.Load(int2(638, 0)).w; det = det > 0.0 ? det : 1.0;
  float nearK = saturate(2.5 - lod) * det;
  if (nearK <= 0.0) return;
  uint tw, th; tex.GetDimensions(tw, th);
  float lodD = max(lod, 0.0);
  float2 o = exp2(lodD + 0.5) / float2(max(tw, 1u), max(th, 1u));
  float2 ax = alongV ? float2(o.x, 0.0) : float2(0.0, o.y);
  const float3 kL = float3(0.299, 0.587, 0.114);
  float l0 = dot(tex.SampleLevel(s, uv, lodD).xyz, kL);
  float lp = dot(tex.SampleLevel(s, uv + ax, lodD).xyz, kL);
  float lm = dot(tex.SampleLevel(s, uv - ax, lodD).xyz, kL);
  float mean = (l0 + lp + lm) / 3.0;
  float g = clamp((lp - lm) / max(mean, 0.04), -1.0, 1.0);
  N = normalize(N - normalize(alongV ? Tu : Bv) * g * 0.55 * nearK);
  alb *= clamp(1.0 + (l0 - mean) / max(mean, 0.04) * 0.8 * nearK, 0.6, 1.5);
}
#endif
