// PES21 (28/11 yo8viw) 546 EL PASTO CON LOS FOCOS DE NOCHE. Agustin 22:41: "sigo mejorando la luz, haz que el pasto acompane".
// De dia el pasto tiene su luz propia (contraluz del sol, cielo 314 / 436, cera 151), pero de noche cada torre lo iluminaba como a
// una pared: sin luz que cruce las hojas ni brillo de la carpeta. Aca, por cada torre (lo llama PesFocoNight, una vez por foco):
//  1) LUZ QUE CRUZA LAS HOJAS: con la torre DETRAS del pasto (mirando hacia el foco) las hojas dejan pasar la luz y se encienden en
//     verde (la luz se suma a la difusa: el color de la hoja la tine). Mas de costado / rasante (se ve mas espesor de hoja). x546 fuerza.
//  2) BRILLO DE LA CARPETA: un lobulo ancho hacia cada torre (la cera de las hojas), por eso de noche cada torre deja su propia mancha
//     clara en el pasto, como en la tele. y546 fuerza, z546 lo concentrado (4 = ancho, 16 = chico).
// Respeta la sombra de ese foco (shadow map, si el foco la tiene): detras de un jugador no se enciende. w546 = on. Fila sin cargar
// (DLL anterior): apagado. Solo el pasto (material 3) y solo las torres (lo de cerca ya salio antes en PesFocoNight).
// Usa PesFocoAtt (pes_foco_noche.hlsli): incluir despues de esa funcion.

void PesGrassFoco(float3 P, int mat, inout float3 dif, inout float3 spe)
{
  if (mat != 3) return;
  float4 G = IniParams.Load(int2(546, 0));
  if (G.w < 0.5) return;
  float lP = length(P);
  if (!(lP > 1e-3 && lP < 400.0)) return;
  float3 l;
  float A = PesFocoAtt(P, l);
  if (A <= 0.0) return;
  float lit = 1.0;
#ifdef PES_FOCO_SOMBRA
  {
    float4 Sh = mul(float4(P, 1.0), g_psScene.m_shadowProjection);
    if (Sh.w > 1e-4) {
      float3 q = Sh.xyz / Sh.w;
      if (all(q.xy > 0.0) && all(q.xy < 1.0) && q.z > 0.0 && q.z < 1.0) {
        float k = saturate((dot(g_psLight.m_lightSourceDir.xyz, -l) - g_psMaterial.m_materials[6].x) * g_psMaterial.m_materials[6].y);
        lit = 1.0 - g_ShadowTexture.SampleCmpLevelZero(g_samplerComparisonLess_Linear_Clmap_s, q.xy, q.z).x * k * k;
      }
    }
  }
#endif
  if (lit <= 0.001) return;
  float3 Vc = -P / lP;                                                   // hacia la camara
  float3 up = normalize(float3(g_psScene.m_view._m10, g_psScene.m_view._m11, g_psScene.m_view._m12));
  if (dot(up, Vc) < 0.0) up = -up;                                       // la carpeta mira a la camara (de arriba)
  float3 C = max(g_psLight.m_lightSourceColor.xyz, 0.0) * g_psScene.m_exposure.z;
  float hL = saturate(dot(up, l));                                       // altura del foco sobre este punto
  // 1) contraluz: el foco del otro lado de la hoja; rasante se ve mas espesor
  float back = saturate(dot(-Vc, l));
  float graz = 1.0 - saturate(dot(up, Vc));
  float tr = (back * back * (0.45 + 0.55 * graz) + 0.08) * (0.3 + 0.7 * hL);
  dif += A * C * g_psLight.m_lightSourceParam3.y * (0.55 * clamp(G.x, 0.0, 3.0) * tr * lit);
  // 2) brillo de la carpeta hacia la torre (lobulo ancho, mas fuerte rasante: Fresnel)
  float3 H = normalize(l + Vc);
  float sp = clamp(G.z > 0.0 ? G.z : 6.0, 1.0, 64.0);
  float sh = pow(saturate(dot(up, H)), sp) * (sp + 2.0) * 0.125 * (0.04 + 0.96 * pow(graz, 5.0)) * hL;
  spe = min(spe + A * C * g_psLight.m_lightSourceParam3.x * (0.35 * clamp(G.y, 0.0, 3.0) * sh * lit), 10000.0);
}
