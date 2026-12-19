// PES21 FX (03/12 08uxdh) - PIEL v5, fila 616. Agustin: "rehace o borra el shader mejoras de piel, da una alternativa mejor".
// Medido en su sesion de las 20:38: con "Mejoras de piel" apagada la cara le gusto mas (la dejo en 0). Esa casilla apagaba TAMBIEN la
// marca de piel del G-buffer, asi que se iba todo junto: lo malo (los retoques de color, translucidez, rugosidad y brillo encima de la
// textura de Konami) y lo bueno (el SSS, la contraluz, el brillo de piel).
// La v5 hace lo que hacen los motores de esta generacion (Unreal 5 / MetaHuman, RE Engine, Decima): el MATERIAL queda como lo
// pinto el artista (textura, normal, rugosidad y brillo de Konami, sin retoques) y la piel se logra con la LUZ:
//   1) dispersion de Burley en milimetros reales sobre la luz difusa (una sola, sin la capa roja extra) y, de lejos, la piel
//      pre-integrada; las dos se reparten con LA MISMA medida (antes a media distancia se sumaban: piel encerada en la camara de TV);
//   2) brillo de doble lobulo (UE5: rugosidad x0.75 y x1.30, mezcla 0.85) sobre el brillo del juego, sin el Fresnel inventado
//      del borde (el del juego ya lo trae: el borde salia dos veces mas brillante, efecto cera);
//   3) contraluz por grosor como hasta ahora.
// Fila 616: x on (fila vacia = prendida), y peso del lobulo ancho (0.85 = UE5), w piel grasa (sebo: 0 = el material de Konami), z diagnostico (1 = verde donde la v5 usa la
// dispersion en pantalla, rojo donde usa la pre-integrada). Con la v5 prendida "Mejoras de piel" (w) no cambia nada.
#ifndef PES_SKIN5_HLSLI
#define PES_SKIN5_HLSLI

bool PesSkinV5() { float4 p = IniParams.Load(int2(616, 0)); return all(p == 0.0) || p.x > 0.5; }
// (08/12 vn3y3i, Agustin: "aumenta la distancia de renderizado de detalles de sss, sombras y demas") FILA 570 DISTANCIA DEL DETALLE:
// multiplica la distancia hasta la que corren los detalles de cerca que se cortaban por metros (oclusion direccional 556 de 8 m,
// micro sombras 88 de 25 m y su largo maximo, pliegues 524 de 30 m, pelusa 554 de 40 m, linea de agua del ojo de 6 m, sombra fina y
// micro sombra de los focos sobre la cara de 6-8 m). x = cuantas veces (1 = como antes, 2 = el doble; 1..4), w on. Fila vacia = 2.
// Las distancias son las equivalentes (corregidas por el zoom de las repeticiones). El SSS en pantalla no cambia: se corta donde
// su perfil (3 mm) queda mas chico que medio pixel, y ahi sigue la piel pre-integrada.
float PesDetMul() { float4 D = IniParams.Load(int2(570, 0)); if (all(D == 0.0)) return 2.0; if (D.w < 0.5) return 1.0; return clamp(D.x, 1.0, 4.0); }
// distancia equivalente (lente de transmision normal, medio campo 0.30) dividida por la fila 570
float PesDetDist(float zA, float projY) { return zA * min(1.0, abs(projY) / 0.30) / PesDetMul(); }

// cuanto de la difusion de la piel resuelve la pasada de Burley en pantalla (0 = nada: pre-integrada; 1 = toda).
// mpp = metros por pixel a esa distancia. Alcance = 3 veces el camino libre del rojo de una piel media (1.25 mm) x ancho (x95)
float PesV5NearK(float mpp) {
  float w = IniParams.Load(int2(95, 0)).x; w = w > 0.0 ? w : 1.0;
  return smoothstep(0.4, 1.2, 3.0 * 0.00125 * w / max(mpp, 1e-7));
}

// GGX con visibilidad de Smith correlacionada (la de UE5). a = alfa (rugosidad al cuadrado)
float PesGgxDV(float nh, float nl, float nv, float a) {
  float a2 = a * a;
  float d = nh * nh * (a2 - 1.0) + 1.0;
  nl = max(nl, 1e-3); nv = max(nv, 1e-3);
  float V = 0.5 / max(nl * sqrt(nv * nv * (1.0 - a2) + a2) + nv * sqrt(nl * nl * (1.0 - a2) + a2), 1e-5);
  return a2 / max(3.14159 * d * d, 1e-7) * V;
}
// doble lobulo de la piel sobre el lobulo del juego: cuanto cambia la forma (misma energia: cada lobulo GGX integra lo mismo,
// asi que el brillo total de la cara no sube ni baja; solo se reparte en un centro mas fino y una cola mas ancha)
float PesV5DualRatio(float nh, float nl, float nv, float a) {
  a = clamp(a, 0.002, 1.0);
  float y = IniParams.Load(int2(616, 0)).y;
  float m = y > 0.0 ? saturate(y) : 0.85;
  float base = PesGgxDV(nh, nl, nv, a);
  float dual = m * PesGgxDV(nh, nl, nv, min(a * 1.69, 1.0)) + (1.0 - m) * PesGgxDV(nh, nl, nv, a * 0.5625);
  return clamp(dual / max(base, 1e-6), 0.0, 4.0);
}
// (08/12 hilo maestro cara, Agustin: "renovar el aspecto"; eligio "brillo de piel de dos capas") CAPA DE SEBO APARTE. Con la v5 el
// doble lobulo solo REPARTE el brillo del juego (misma energia) y la grasa de w616 solo baja la rugosidad del material: la piel grasa
// no tenia el reflejo fino y vivo de la pelicula de aceite / sudor que flota ENCIMA de la piel (dos interfaces: aire-sebo y sebo-piel).
// Esta es esa segunda capa: un GGX propio, liso (rugosidad 0.16), con el Fresnel del sebo (indice 1.47 -> F0 0.036), que se suma al
// brillo de la piel. Donde hay sebo lo dice la propia rugosidad del G-buffer: la zona T con grasa (w616) y el sudor la bajan de ~0.42
// (piel seca) a 0.24 o menos; ahi la capa esta entera, en la mejilla seca casi nada. Fila 522 (vacia = prendida): x fuerza (1),
// y rugosidad de la capa (0.16). Devuelve el brillo sin el color de la luz (lo pone quien llama, como el lobulo fino de antes)
float PesV5Coat(float3 n, float3 V, float3 H, float nl, float alphaG) {
  float4 Q = IniParams.Load(int2(522, 0)); bool def = all(Q == 0.0);
  float k = def ? 1.0 : saturate(Q.x);
  if (!PesSkinV5() || k <= 0.0 || nl <= 0.0) return 0.0;
  // (14/12 tc7k1c, prueba de cara 13/12: frente y nariz con rayas de brillo de mas) 0.16 -> 0.24: la pelicula de sebo real no es un espejo
  // (los poros y la grasa irregular la abren: ~0.2-0.3 en las medidas de piel grasa); el pico baja a la mitad y el brillo se reparte
  float rC = def || Q.y <= 0.0 ? 0.24 : clamp(Q.y, 0.06, 0.45);
  float rG = sqrt(max(alphaG, 1e-6));
  float oil = smoothstep(0.42, 0.24, rG);
  if (oil <= 0.0) return 0.0;
  float aC = rC * rC;
  float F = 0.036 + 0.964 * pow(1.0 - saturate(dot(V, H)), 5.0);
  return PesGgxDV(saturate(dot(n, H)), nl, saturate(dot(n, V)), aC) * F * nl * oil * 0.5 * k;
}
// (04/12 08uxdh, Agustin: "piel grasa") cuanto sebo tiene la piel: w616 (0 = el material de Konami tal cual, 1 = bien grasa)
float PesV5Oil() { return saturate(IniParams.Load(int2(616, 0)).w); }
// (04/12 08uxdh, Agustin: "sol de calidad da brillos raros": manchas naranjas rayadas en el lagrimal, el borde de la nariz y el labio)
// contraluz por grosor MEDIDO (atlas / shadow map) con la piel v5. Antes la densidad era w64 x (1.25 - mapa fino): en las zonas pintadas
// como finas quedaba en 7.5 por metro = 2 cm de carne dejaban pasar el 70 % del rojo, o sea el grosor medido no contaba y todo lo fino de
// espaldas al sol se encendia. Ahora el grosor manda: w64 x 20 por metro (30 = 2 mm pasa 25 % del rojo, 4 mm 6 %, 1 cm nada); el mapa
// pintado solo dice DONDE puede haber contraluz. Los numeros son de ajuste propio (Jimenez 2010 no da unidades), sin probar en el juego.
// (08/12 vn3y3i, Agustin con referencias: oreja a contraluz roja-naranja encendida, "mejorar la contraluz del sss y el efecto rojizo")
// 20 -> 8 por metro: con 20 una oreja de 4 mm dejaba pasar 6 % del rojo y casi no se veia; la piel real a 650 nm se apaga ~0.25 por mm
// (mu_eff de tejido), o sea 4 mm de oreja dejan pasar ~35 % del rojo. Con 8: 2 mm 50 %, 4 mm 32 %, 1 cm 6 %, la mejilla (2 cm o mas) nada.
// Verde y azul siguen muriendo en el primer milimetro: la oreja sale roja-naranja, no blanca
float PesV5TransDens(float w64, float thin) { return PesSkinV5() ? w64 * 8.0 : w64 * (1.25 - thin); }
// (08/12) "fino" con el grosor MEDIDO: el mapa pintado de cada cara no siempre marca la oreja (con la cara de Messi la oreja no se encendia
// con el sol detras). Donde el atlas mide menos de 5-14 mm cuenta como fina aunque el mapa no lo diga. Parpados y labios (5ce3 los deja en
// 0.15: detras estan el ojo y los dientes) siguen sin contraluz
// (09/12, video de Agustin 04:16: motas rojas en la oreja del arquero con el sol detras) el corte "thin > 0.17" era un escalon sobre
// el valor pintado del mapa, que en la oreja ronda ese numero con el ruido de la compresion: pixel si / pixel no = motas. Ahora entra
// en rampa (0.10 a 0.30) y el grosor medido tambien en rampa
float PesV5ThinT(float thin, float thickM) { if (!PesSkinV5()) return thin; return max(thin, 0.75 * smoothstep(0.10, 0.30, thin) * smoothstep(0.014, 0.005, thickM)); }
// el mapa mide mal el grosor donde la piel esta casi de canto a la luz (rayas): ahi se suma el error probable (0.6 mm x pendiente, tope 6 mm)
float PesV5TransThick(float thickM, float cBack) { if (!PesSkinV5()) return thickM; float c = clamp(cBack, 0.1, 1.0); return thickM + min(0.0006 * sqrt(1.0 - c * c) / c, 0.006); }
// la luz que atraviesa sale solo por la piel de espaldas a la luz (del lado iluminado el grosor medido es 0 y daba el maximo)
float PesV5BackLo(float lo) { return PesSkinV5() ? 0.0 : lo; }
// (06/12 08uxdh, capturas de Agustin de las 08:40: el borde de adentro del parpado de abajo, el lagrimal, la comisura y el fondo de la
// nariz brillaban naranja) con la v5 la contraluz por grosor medido sale solo donde la piel esta marcada bien fina (orejas, aletas de la
// nariz): entra desde 0.30 de "fino" y a 0.60 esta entera (las orejas pasan de 0.6). Lo marcado a medias se enciende mucho menos. La cara
// (5ce3) deja parpados y labios en 0.15 (sin contraluz) porque detras estan el ojo y los dientes: ahi la luz no atraviesa (el atlas de
// grosor de la cabeza no ve el ojo y media 2 mm)
float PesV5TransZone(float thin) { return PesSkinV5() ? smoothstep(0.30, 0.60, thin) : 1.0; }
// (06/12 08uxdh, Agustin: "y a las sombras", "a la absorcion de la piel") oclusion de color: en un pliegue o un poro la luz que llega
// al fondo rebota antes en las paredes, que son piel, y cada rebote se queda con el verde y el azul; por eso el fondo de una arruga de
// verdad es rojizo y no gris. Formula de varios rebotes de Jimenez 2016 (GTAO, la que usa Unreal) con el color de la propia piel
float3 PesV5OccColor(float vis, float3 alb) {
  float3 a = 2.0404 * alb - 0.3324, b = -4.7951 * alb + 0.6417, c = 2.7552 * alb + 0.6903;
  return max(vis, ((vis * a + b) * vis + c) * vis);
}
// (06/12 08uxdh, Agustin con referencias: dedos y orejas a contraluz, "le falta detalle") la luz que atraviesa algo fino no sale
// pareja para todos lados: sigue mas o menos hacia donde iba (piel: g de 0.3 a 0.5 para poca carne). Mirando hacia el sol a traves de
// una oreja o de los dedos se ve mucho mas que de costado (Henyey-Greenstein, g = 0.35 x z95 en lo fino). Y en el BORDE de lo fino
// (la silueta del dedo o de la oreja con el sol detras) la luz cruza muy poca carne: ahi sale un filo claro amarillo-naranja, como en
// la foto de la mano. Ese filo usa 0.35 del grosor medido. Los dos con z95 (0 = apagado; la DLL lee hasta la fila 616)
#ifdef PES_COMMON_HLSLI   // usa el perfil de transmision de pes_common (las pasadas del sol); la cara y el SSS no la necesitan
float3 PesV5TransFwd(float3 Tt, float sD, float3 V, float3 L, float3 n, float thin, float rawNdotL, float backL) {
  if (!PesSkinV5()) return Tt * backL;
  float k = saturate(IniParams.Load(int2(95, 0)).z);
  float c = dot(V, -L);
  float g = 0.35 * k * smoothstep(0.3, 0.8, thin);
  float hg = (1.0 - g * g) / pow(max(1.0 + g * g - 2.0 * g * c, 1e-4), 1.5);
  float e = 1.0 - saturate(abs(dot(n, V))); e *= e; e *= e;
  float rim = k * e * smoothstep(0.2, 0.8, c) * (1.0 - saturate(rawNdotL * 2.0)) * smoothstep(0.4, 0.9, thin) * PesV5TransZone(thin);
  return Tt * backL * hg + PESTransColor(PESSkinTransmittance(sD * 0.35), IniParams.Load(int2(34, 0)).z) * rim;
}
#endif
// (09/12 wn91iz, Agustin: "el sss aplicado en las demas partes del cuerpo", "aprovechar el trm") FILA 618 LA MISMA PIEL EN TODO EL CUERPO.
// De lejos (camara de TV) la difusion de la piel es la pre-integrada de las pasadas del sol, y su ancho salia de la translucidez del
// G-buffer (el TRM): el cuerpo de TorsoBody trae ~0.14-0.30 y la cara 0.3 o mas, asi que brazos, piernas y cuello tenian la mitad o
// menos de difusion que la cara con el mismo sol (borde de sombra duro y gris en el brazo, suave y calido en la cara). En la piel real la
// dermis difunde igual en todo el cuerpo: el ancho lo cambia la curvatura (fila 62), no el grosor. El TRM sigue mandando lo que es de
// el: la contraluz (cuanta luz cruza lo fino) y, de cerca, el ancho extra de lo fino (y100). Aca el ancho de la pre-integrada tiene
// un piso de piel (x618, 0 = 0.30 = el valor del cuerpo de TorsoBody); la barba y el pelo pintados (translucidez 0) siguen sin piel.
// Fila 618 (vacia = prendida): x piso (0 = 0.30), y melanina en el perfil de cerca (0 = 1; pes_sss_real), w on.
// (12/12 tc7k1c) z618 = metodo de la contraluz (0 = medida en el modelo, pes_skintsm; 1 = el anterior): no cuenta para "fila vacia"
bool PesSk618On() { float4 Q = IniParams.Load(int2(618, 0)); return PesSkinV5() && (all(Q.xyw == 0.0) || Q.w > 0.5); }
float PesSkScatT(float trans) {
  float t = saturate(trans);
  if (!PesSk618On()) return t;
  float f = IniParams.Load(int2(618, 0)).x;
  return max(t, f > 0.0 ? saturate(f) : 0.30);
}
#endif
