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
// (04/12 08uxdh, Agustin: "piel grasa") cuanto sebo tiene la piel: w616 (0 = el material de Konami tal cual, 1 = bien grasa)
float PesV5Oil() { return saturate(IniParams.Load(int2(616, 0)).w); }
#endif
