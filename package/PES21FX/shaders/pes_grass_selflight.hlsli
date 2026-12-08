// PES21 FX - luz propia del pasto cercano (08/12, Agustin: "mejoraria el aspecto visual si el pasto se ilumina asi mismo?";
// pasado desde el hilo de optimizacion). Solo cuentas: este archivo no lee el ini ni texturas, recibe todo por parametro.
// Se monta en la pasada a pantalla completa de la fase 1 del hilo de optimizacion (hoja + baricentricas en VRAM -> la cuenta de
// 18afff / blade3d una vez por pixel). Hasta entonces nadie lo incluye: no cambia nada en el juego.
//
// Tres partes, todas en el espacio del mundo, con vectores normalizados:
//   N = normal de la cara de la hoja que se ve, T = a lo largo de la hoja (raiz -> punta), V = del punto al ojo, L = hacia el sol.
// 1) PESBladeTransmit: luz del sol que atraviesa la lamina. Beer-Lambert por el grosor (la hoja de pasto mide 0.2-0.4 mm; el
//    camino dentro de la lamina crece con 1 / |N.L|), concentrada hacia el sol (contraluz) y un poco difusa (la lamina dispersa).
//    Color: la clorofila deja pasar verde amarillento (absorbe rojo y azul): coeficiente por canal.
// 2) PESBladeWaxSpec: brillo alargado de la cutícula (cera). La hoja es un cilindro chato: su brillo es una franja a lo largo
//    (Kajiya-Kay con T), no un punto. Fresnel de la cera (n ~1.45, F0 ~0.034).
// 3) PESTuftSunVis: sombra del sol dentro de la mata. El sol que llega a una altura relH atraviesa la parte de la mata que esta
//    encima, en la direccion del sol: camino = (1 - relH) * alto / sin(elevacion). Transmision = exp(-densidad de hojas * camino),
//    con una parte que pasa entre hojas sin tocar ninguna (huecos). Sol alto: llega hondo; sol rasante: solo las puntas.
// Todo se multiplica por sunVis (la visibilidad del sol de la sombra proyectada, w447): a la sombra de un jugador o del estadio
// no hay contraluz, ni brillo del sol, ni sombra de la mata (ya esta toda en sombra).

#ifndef PES_GRASS_SELFLIGHT_HLSLI
#define PES_GRASS_SELFLIGHT_HLSLI

// sigmaPerMm: absorcion por mm de lamina por canal (verde pasa mas). thickMm: grosor de la hoja.
// Devuelve la luz que sale por la cara que se ve, por unidad de luz del sol (multiplicar por el color del sol y el albedo de la hoja)
float3 PESBladeTransmit(float3 N, float3 V, float3 L, float thickMm, float3 sigmaPerMm, float sunVis)
{
  float nl = dot(N, L);
  // la cara que se ve tiene el sol detras (nl < 0 con N mirando al ojo): solo entonces hay luz que atraviesa
  float back = saturate(-nl);
  if (back <= 0.0 || sunVis <= 0.0) return 0.0;
  float path = thickMm / max(back, 0.15);             // camino dentro de la lamina (oblicuo = mas largo), tope a 1 / 0.15
  float3 tr = exp(-sigmaPerMm * path);
  float fwd = pow(saturate(dot(-V, L)), 6.0);          // de frente al sol: el halo brillante del contraluz
  float dif = 0.35;                                    // parte difusa (la lamina dispersa hacia todos lados)
  return tr * back * (dif + (1.0 - dif) * fwd) * sunVis;
}

// exp: dureza de la franja (40-120 para hoja fresca), wet 0..1 sube la fuerza y la dureza (rocio / riego)
float PESBladeWaxSpec(float3 N, float3 T, float3 V, float3 L, float expo, float wet, float sunVis)
{
  if (sunVis <= 0.0) return 0.0;
  float3 H = normalize(L + V);
  float th = dot(T, H);
  float sinTH = sqrt(saturate(1.0 - th * th));
  float e = lerp(expo, expo * 3.0, saturate(wet));
  float band = pow(sinTH, e);
  float vh = saturate(dot(V, H));
  float F = 0.034 + (1.0 - 0.034) * pow(1.0 - vh, 5.0);   // cera, n ~1.45
  float nl = saturate(dot(N, L));                          // solo la cara al sol brilla
  float nv = saturate(abs(dot(N, V)));
  return band * F * nl * (e + 2.0) / 8.0 / max(nv + nl - nv * nl, 0.1) * lerp(1.0, 2.0, saturate(wet)) * sunVis;
}

// relH: altura en la hoja 0 (raiz) .. 1 (punta). bladeHm: alto de la mata en metros. sunElevSin: seno de la elevacion del sol.
// leafArea: area de hojas por m2 de suelo y por m de alto (pasto de cancha ~40-80). gap: parte del sol que pasa por huecos (0.1-0.25)
// side: 0..1, la cara de la hoja que mira al sol (1) recibe el sol antes que la de atras (0)
float PESTuftSunVis(float relH, float bladeHm, float sunElevSin, float leafArea, float gap, float side, float sunVis)
{
  if (sunVis <= 0.0) return 0.0;
  float above = (1.0 - saturate(relH)) * bladeHm;
  float path = above / max(sunElevSin, 0.08);              // camino del sol dentro de la mata hasta este punto
  float g = 0.5 * lerp(0.7, 1.0, 1.0 - saturate(side));   // G de hojas casi verticales: proyeccion ~0.5; la cara al sol algo menos
  float vis = gap + (1.0 - gap) * exp(-leafArea * g * path);
  return saturate(vis) * sunVis;
}

#endif
