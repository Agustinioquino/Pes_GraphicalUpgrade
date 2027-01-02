// PES21 FX (08/12 esonaq) pestanas con hebras 3D (w562 = 2): UNA sola regla para "esta tira va con hebras" que comparten el GS de las
// hebras (pes_lashhair_gs) y el GS que deja pasar la tira original del juego (pes_lashpass_gs). Agustin 08/12: "por ahora las
// pestanas no se ven" / "las pestanas con hebras": la tira original se ocultaba SIEMPRE (PS que descarta) y las hebras solo salen con
// el ojo grande en pantalla -> de lejos no quedaba nada. Ahora: ojo de menos de 30 px (19 mm de ancho) = la tira del juego tal cual;
// de 30 px para arriba = solo las hebras. z75 >= 2.5 (diagnostico) = hebras siempre.
// Necesita m_projection / m_viewportSize (cVSScene, b2) declarados antes.
static const float kPesLashNearPx = 30.0;
bool PesLashHairNear(float zc, float p75z) {
  if (p75z >= 2.5) return true;
  if (zc < 0.03) return false;
  float vpH = m_viewportSize.y > 16.0 ? m_viewportSize.y : 1080.0;
  float ppm = abs(m_projection[1].y) * vpH * 0.5 / zc;            // pixeles por metro a esa distancia
  return ppm * 0.019 >= kPesLashNearPx;
}
