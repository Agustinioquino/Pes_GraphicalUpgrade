// PES21 FX (13/12 tc7k1c) - DISPERSION EN LA PENUMBRA DEL SOL SOBRE LA PIEL (penumbra scattering, Penner 2011 / d'Eon 2007)
// Agustin: "el sol de calidad mejoralo y mejora el sss con eso tambien". El borde de una sombra sobre la piel no es gris: la luz que
// entra del lado al sol viaja por dentro del tejido y sale del lado a la sombra, mas lejos en rojo que en verde y azul. Antes era un
// tinte fijo (pen x (0.10, -0.02, -0.04)) igual para una sombra de 1 mm (nariz, parpado) que para una de 5 cm (gorra, otro jugador).
// Ahora:
//  1) el ANCHO REAL de la penumbra de este pixel sale de la pendiente de la sombra en pantalla (lo que hizo el filtro del juego / el
//     PCSS con el disco del sol de "Sol de calidad" / el atlas de la cabeza), pasada a metros con la distancia: sombra dura = penumbra
//     angosta, sombra lejana = ancha;
//  2) el borde se modela como una rampa suave de ese ancho y se le suma la difusion de la piel con el perfil medido de d'Eon (6
//     gaussianas, 0.08 a 2.72 mm, pesos por canal): cada canal sale con su propio borde. Con penumbra ancha casi no cambia nada; con
//     sombra dura (nariz sobre la mejilla, contacto) aparece el filo rojizo de ~2-3 mm que se ve en las fotos;
//  3) la energia se conserva (los pesos de cada canal suman 1): no aclara ni oscurece la sombra, solo mueve la luz por el borde.
// 625 (ini): x fuerza del ancho de la difusion (0 = 1), w on. Fila vacia (DLL vieja: la fila no llega) = prendido
#ifndef PES_SKINPEN_HLSLI
#define PES_SKINPEN_HLSLI
bool PesPenScOn() { float4 Q = IniParams.Load(int2(625, 0)); return all(Q == 0.0) || Q.w > 0.5; }
// (13/12) con el SSS en la textura activo (z626 = cuadros en uso, lo pone la DLL) la cara ya trae la difusion del borde de la sombra:
// cerca de esas cabezas no se suma la de pantalla (contaria dos veces)
bool PesSkTexActive() { return IniParams.Load(int2(626, 0)).z > 0.5; }
float PesPenScLog(float x, float s) { return 1.0 / (1.0 + exp(-x / max(s, 1e-6))); }
// sh = sombra del sol del pixel (0..1), shG = largo del gradiente de sh en pantalla (por pixel, calculado fuera de las ramas),
// zV = distancia en vista (m), vpW = ancho de la vista en px, prjX = m_projectionParam.x
// trans = translucidez del G-buffer (la de cada piel, ya con el nivel corregido en la cara): "no todas las pieles son iguales" (Agustin
// 13/12). Piel oscura = mas melanina = la luz recorre menos (Aliaga y Jarabo 2026): el borde rojizo se angosta; piel clara, mas ancho
float3 PesPenumbraScatter(float sh, float shG, float zV, float vpW, float prjX, float trans) {
  float4 Q = IniParams.Load(int2(625, 0));
  float k = ((all(Q == 0.0) || Q.x <= 0.0) ? 1.0 : min(Q.x, 2.0)) * clamp(0.6 + 3.0 * trans, 0.6, 1.3);
  float t = clamp(sh, 1e-3, 1.0 - 1e-3);
  float mpp = 2.0 * abs(prjX) * max(zV, 0.05) / max(vpW, 1.0);           // metros por pixel a esta distancia
  float slope = shG / max(mpp, 1e-6);                                       // cambio de la sombra por metro
  float w = clamp(0.399 / max(slope, 1e-3), 0.0002, 0.05);                  // desvio de la penumbra (m): pendiente de una gaussiana
  float x = log(t / (1.0 - t)) * 0.5513 * w;                                // donde esta el pixel dentro del borde (m, + = hacia el sol)
  static const float sg[6] = { 0.00008, 0.00022, 0.00043, 0.00075, 0.00141, 0.00272 };   // d'Eon 2007 (desvios en m)
  float v[6];
  [unroll] for (int i = 0; i < 6; i++) { float s2 = sg[i] * k; v[i] = PesPenScLog(x, 0.5513 * sqrt(w * w + s2 * s2)); }
  float R = 0.233 * v[0] + 0.100 * v[1] + 0.118 * v[2] + 0.113 * v[3] + 0.358 * v[4] + 0.078 * v[5];
  float G = 0.455 * v[0] + 0.336 * v[1] + 0.198 * v[2] + 0.007 * v[3] + 0.004 * v[4];
  float B = 0.649 * v[0] + 0.344 * v[1] + 0.007 * v[3];
  return saturate(float3(R, G, B));
}
#endif
