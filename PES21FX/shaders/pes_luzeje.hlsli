#ifndef PES_LUZEJE_HLSLI
#define PES_LUZEJE_HLSLI
// Se incluye despues de declarar IniParams. SOLO para pasadas de luz; en geometria m_view es mundo -> camara y el eje es la fila.
// (24/12, Agustin: "visto desde arriba en algunos angulos el pasto se ve rojo") EJES DEL MUNDO EN LA VISTA para las 5 pasadas del sol. Aca m_view
// es camara -> mundo (la decompilacion de PluginSunlight::vf8 y la de643 original: x del mundo = dot(p, _m00_m10_m20_m30)), asi que el eje i del
// mundo es la COLUMNA i. Se leian las filas: al bajar la camara la altura del sol salia entre 0 y 85 grados segun el rumbo (con el sol a 40) y cerca
// de 0 la atmosfera (x121) lo pintaba rojo; ademas el N.L de la cancha bajaba y el pasto quedaba apagado. La composicion ya estaba bien desde el
// 13/12 (fila 628). x628 = 1: como antes, en las dos
float3 PesLuzEje(float4x4 M, int i)
{
  float3 f = i == 0 ? float3(M._m00, M._m01, M._m02) : (i == 1 ? float3(M._m10, M._m11, M._m12) : float3(M._m20, M._m21, M._m22));
  float3 c = i == 0 ? float3(M._m00, M._m10, M._m20) : (i == 1 ? float3(M._m01, M._m11, M._m21) : float3(M._m02, M._m12, M._m22));
  return IniParams.Load(int2(628, 0)).x > 0.5 ? f : c;
}
#endif
