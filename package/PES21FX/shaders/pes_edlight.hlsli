// PES21 FX (22/12 q6o44g, Agustin: el pelo "no reacciona a la luz como deberia") LUZ DE PRUEBA DEL EDITAR: de donde viene, de que color y con que
// fuerza. Salio tal cual de pes_ssss_inc.hlsli (la pasada que ilumina la piel) para que la pasada propia del pelo (pes_hairown.hlsli) use LA
// MISMA luz: antes el pelo no la conocia y solo copiaba la claridad de la piel de al lado. Filas: ver pes_ssss_inc.hlsli
#ifndef PES_EDLIGHT_HLSLI
#define PES_EDLIGHT_HLSLI
#ifndef PES_ED_VIEW
#define PES_ED_VIEW m_view
#endif
float PesEdLum(float3 c) { return dot(c, float3(0.2126, 0.7152, 0.0722)); }
// (08/11) color por temperatura en kelvin (aprox. de Tanner Helland), luminancia 1: 1800 vela, 3200 lampara, 5600 sol / flash, 9000 sombra
float3 PesKelvin(float K) {
  float t = clamp(K, 1000.0, 15000.0) / 100.0;
  float r = t <= 66.0 ? 1.0 : saturate(1.2929 * pow(t - 60.0, -0.1332));
  float gg = t <= 66.0 ? saturate(0.3901 * log(t) - 0.6318) : saturate(1.1298 * pow(t - 60.0, -0.0755));
  float b = t >= 66.0 ? 1.0 : (t <= 19.0 ? 0.0 : saturate(0.5432 * log(t - 10.0) - 1.1962));
  float3 c = float3(r, gg, b);
  return c / max(PesEdLum(c), 1e-4);
}
float3 PesTint(float warm) {   // azul frio .. naranja, luminancia 1
  float3 t = lerp(float3(0.80, 0.88, 1.00), float3(1.00, 0.62, 0.32), saturate(warm));
  return t / max(PesEdLum(t), 1e-4);
}

// (08/11, Agustin: "al rotar no cambia la luz") z378 = 1: la luz queda fija en el MUNDO (rumbo medido en la cancha, altura sobre el
// suelo real); al girar la camara alrededor de la cara la luz se queda donde estaba. 0 = como antes, pegada a la camara. El mundo
// pasa a la vista con las columnas de m_view (igual que la luz real en pes_brow_light.hlsli)
static bool g_lightWorld = false;
float3 PesDirL(float az, float el, float zSgn) {   // rumbo 0 = de frente (hacia la camara), 90 = desde la derecha
  float ca = cos(radians(az)), sa = sin(radians(az)), ce = cos(radians(el)), se = sin(radians(el));
  float3 Lc = float3(ce * sa, se, -ce * ca * zSgn);
  if (g_lightWorld) {
    float3 W = float3(ce * sa, se, ce * ca);
    float3 Lv = float3(dot(W, PES_ED_VIEW._m00_m10_m20), dot(W, PES_ED_VIEW._m01_m11_m21), dot(W, PES_ED_VIEW._m02_m12_m22));
    if (dot(Lv, Lv) > 0.25) Lc = Lv;   // m_view vacio (sin escena): queda la de la camara
  }
  return normalize(Lc);
}

struct PesEd { int preset; float az, el, inten, warm, keep, skyK, gndK, shMul, specMul, pSpotD, pSpotA; bool tower2, nearSun; int tlMode; };
PesEd PesEdLuz() {
  float4 E = IniParams.Load(int2(297, 0)), E2 = IniParams.Load(int2(298, 0)), E5 = IniParams.Load(int2(378, 0)), E6 = IniParams.Load(int2(379, 0));
  g_lightWorld = E5.z > 0.5;
  // --- preset o manual ---
  // (01/11) 4 = estudio: luz principal con los sliders manuales (rumbo, altura, intensidad, calidez, sombra) + relleno del
  // lado opuesto (y319, sin sombra, apenas frio) + recorte desde atras (z319, contorno del pelo, orejas y mandibula), sin
  // relleno de cielo ni rebote del suelo: la luz la controla uno, como en una sesion de fotos de piel
  int preset = (int)(E.y + 0.5);
  float az = E.z, el = E.w, inten = E2.x > 0 ? E2.x : 1.1, warm = E2.y, keep = E2.z;
  if (preset == 1) { az = 50; el = 45; inten = 1.1; warm = 0.62; keep = 0.55; }   // (27/10 c) 2.5 quemaba la cara: el tonemap del editor expone para la luz de estudio        // dia: sol alto, calido
  else if (preset == 2) { az = 70; el = 12; inten = 0.9; warm = 0.95; keep = 0.45; }   // tarde: sol bajo, naranja
  else if (preset == 3) { az = -40; el = 60; inten = 0.8; warm = 0.15; keep = 0.35; }  // noche: torre alta, blanca azulada
  // (04/11) presets de clima para comparar con capturas (pedido de Agustin). skyK / gndK = relleno de cielo y suelo (x sol),
  // shMul = cuanto oscurece la sombra trazada, specMul = brillo (piel mojada con lluvia), tower2 = segunda torre con sombra
  float skyK = 0.16, gndK = 0.05, shMul = 1.0, specMul = 1.0; bool tower2 = false;
  if (preset == 5)      { az = 20;  el = 70; inten = 0.28; warm = 0.45; keep = 0.75; skyK = 0.70; gndK = 0.08; shMul = 0.15; }   // nublado: cielo cubierto, luz de arriba casi sin sombra (04/11 b: mas plana, en la captura se parecia al dia)
  else if (preset == 6) { az = 20;  el = 70; inten = 0.20; warm = 0.30; keep = 0.62; skyK = 0.60; gndK = 0.04; shMul = 0.10; specMul = 2.5; }   // lluvia: cubierto, frio, piel mojada
  else if (preset == 7) { az = 30;  el = 78; inten = 1.25; warm = 0.58; keep = 0.50; }   // mediodia: sol casi vertical (cuencas de los ojos oscuras)
  else if (preset == 8) { az = 165; el = 10; inten = 1.00; warm = 0.95; keep = 0.45; }   // atardecer a contraluz: sol bajo detras del jugador
  else if (preset == 9) { az = -45; el = 35; inten = 0.70; warm = 0.15; keep = 0.35; tower2 = true; }   // noche con dos torres opuestas (dos sombras)
  // (08/11, Agustin: "mas opciones de luz, como un sol cercano para los contraluz, un foco de estadio cercano, una fuente de luz
  // fuerte y otra apagada") 10 = sol cercano a contraluz (foco calido a 3 m detras del jugador: borde encendido y caida real),
  // 11 = foco de estadio cercano (torre blanca fria a 5 m, alta, cono de 40 grados), 12 = una luz fuerte y la otra apagada
  // (una sola luz dura, sin relleno de cielo ni suelo y casi sin la luz de estudio del juego: lado en sombra casi negro)
  float pSpotD = 0.0, pSpotA = 0.0;
  if (preset == 10)      { az = 170; el = 20; inten = 1.60; warm = 0.80; keep = 0.35; skyK = 0.08; gndK = 0.05; pSpotD = 3.0; pSpotA = 70.0; }
  else if (preset == 11) { az = -35; el = 45; inten = 1.40; warm = 0.12; keep = 0.30; skyK = 0.04; gndK = 0.03; pSpotD = 5.0; pSpotA = 40.0; }
  else if (preset == 12) { az = 55;  el = 30; inten = 1.80; warm = 0.55; keep = 0.04; skyK = 0.0;  gndK = 0.0; }
  // (04/11 q, Agustin: "en el preset del dia por que no me permites rotar el sol") en los presets el Rumbo gira el sol alrededor del
  // jugador: se suma al rumbo del preset (0 = el del preset)
  if (preset != 0 && preset != 4) az += E.z;
  if (preset == 0 && E5.x > 0.0) skyK = E5.x;   // (07/11) cielo en el manual
  if (preset == 0 && E6.z > 0.0) gndK = E6.z * 0.05 / 0.5;   // (07/11 c) rebote del suelo en el manual (0.5 = como los presets)
  // (09/11, Agustin: "una opcion de timelapse para fingir que la luz pase un ciclo de dia y noche") w392 = ciclo de dia y noche
  // (1 = 30 s, 2 = 1 min, 3 = 2 min, 4 = 5 min por vuelta). Reloj: w393 lo escribe la DLL en cada cuadro (segundos, vuelve a 0
  // cada hora; los cuatro periodos dividen 3600, sin salto). Amanece a la derecha de la pantalla, mediodia alto y de frente,
  // atardece a la izquierda (calido y bajo), y de noche una luna fria, baja y debil. El color, la fuerza, la luz de estudio que
  // queda y el cielo van con la altura del sol; en el horizonte se funden sol y luna sin salto
  int tlMode = (int)(IniParams.Load(int2(392, 0)).w + 0.5);
  if (tlMode >= 1 && tlMode <= 4) {
    // (10/11, Agustin: "el timelapse en 30s es poco natural, se pierde detalle") vueltas de 2 / 5 / 10 / 20 minutos
    float tlPer = tlMode == 1 ? 120.0 : (tlMode == 2 ? 300.0 : (tlMode == 3 ? 600.0 : 1200.0));
    float tlT = frac(IniParams.Load(int2(393, 0)).w / tlPer);
    float sD = sin(6.2831853 * tlT);                      // > 0 de dia
    float dayK = smoothstep(-0.10, 0.10, sD);
    float sUp = saturate(sD);
    // (09/11 e, Agustin: "no es suave, ni la luz recorre como si fuera un timelapse") la misma orbita que el sol real de la DLL
    // (solluz.cpp): fija en el MUNDO (al girar la camara el sol se queda en el cielo), sale por un costado, arco hasta 65 grados
    // al mediodia y se pone por el otro; de noche la luna hace el mismo arco. En el horizonte la fuerza baja a 0 (abajo), asi el
    // cambio sol -> luna no salta
    float tA = 6.2831853 * tlT, oCa = cos(tA), oSa = sin(tA);
    float3 orb = float3(oCa, oSa * 0.9063078, oSa * 0.4226183);
    if (oSa < 0.0) orb = -orb;
    float orbFade = smoothstep(0.005, 0.20, orb.y);
    az = degrees(atan2(orb.x, orb.z)); el = max(degrees(asin(saturate(orb.y))), 1.0);
    float tWarmDay = lerp(0.98, 0.55, smoothstep(0.0, 0.6, sUp));
    warm  = lerp(0.12, tWarmDay, dayK);
    inten = lerp(0.22, lerp(0.55, 1.25, smoothstep(0.0, 0.5, sUp)), dayK);
    // (10/11, Agustin: "los negros no son negros del todo") de noche casi no queda luz de estudio ni de cielo: manda la luna
    keep  = lerp(0.05, lerp(0.40, 0.55, sUp), dayK);
    skyK  = lerp(0.03, 0.16, dayK); gndK = lerp(0.0, 0.05, dayK) * (0.3 + 0.7 * sUp);
    inten *= lerp(0.04, 1.0, orbFade);
    pSpotD = 0.0; pSpotA = 0.0; g_lightWorld = true;
  }
  // (09/11, Agustin: "una opcion que coloque un sol cercano y permita cambiar sus angulos y posicion") w378 = 1: la luz principal
  // de CUALQUIER preset pasa a ser un sol cercano con posicion: rumbo (z297) y altura (w297) tal cual los sliders (no sumados al
  // preset), a y377 metros del jugador con un cono de z377 grados. Color e intensidad siguen siendo los del preset
  // (09/11 b, Agustin: "la luz de sol cercano no se ve como un sol") antes heredaba el cono del foco (45 grados: recortaba la cara
  // como una linterna), el color y la fuerza del preset (de noche, azul y debil). Un sol es: luz que baña todo (sin cono),
  // calida y fuerte, sombra nitida del tamano del sol (0.53 grados), poco relleno de estudio y el resplandor / los haces en el
  // aire hacia el sol. Rumbo, altura y distancia siguen siendo los sliders
  bool nearSun = E5.w > 0.5;
  if (nearSun) {
    // (09/11 c, Agustin: "que funcione como funciona el sol de los partidos de dia") rayos paralelos como el sol del partido: sin
    // posicion ni distancia (la direccion es la misma en toda la cara); solo rumbo y altura
    az = E.z; el = E.w; pSpotD = 0.0; pSpotA = 0.0;
    warm = 0.72; inten = max(inten, 1.6); keep = min(keep, 0.30); skyK = min(skyK, 0.12);
  }
  // (09/11, Agustin: "que sea mas facil de decidir... una opcion de sol por detras para probar el sss") z392 = de donde viene la
  // luz, en pocas opciones y siempre respecto de la camara (lo que se ve en pantalla): 1 de frente, 2 de costado, 3 desde atras
  // (contraluz: orejas, nariz y borde de la cara encendidos = SSS), 4 desde arriba. 0 = la del preset / los sliders
  { int qd = (int)(IniParams.Load(int2(392, 0)).z + 0.5);
    if (qd >= 1 && qd <= 4 && !(tlMode >= 1 && tlMode <= 4)) {
      g_lightWorld = false;
      if (qd == 1)      { az = 25.0;  el = 20.0; }
      else if (qd == 2) { az = 90.0;  el = 20.0; }
      else if (qd == 3) { az = 165.0; el = 12.0; }
      else              { az = 10.0;  el = 78.0; }
    } }
  PesEd o;
  o.preset = preset; o.az = az; o.el = el; o.inten = inten; o.warm = warm; o.keep = keep; o.skyK = skyK; o.gndK = gndK; o.shMul = shMul; o.specMul = specMul;
  o.pSpotD = pSpotD; o.pSpotA = pSpotA; o.tower2 = tower2; o.nearSun = nearSun; o.tlMode = tlMode;
  return o;
}
// color de la luz principal (sin la referencia S)
float3 PesEdColor(PesEd e) {
  float K = IniParams.Load(int2(386, 0)).x;   // (08/11) x386 kelvin de la principal (0 = calidez)
  return (e.preset == 0 && K >= 1000.0 && !e.nearSun ? PesKelvin(K) : PesTint(e.warm)) * e.inten;
}
// (22/12 q6o44g) la exposicion guardada para la luz Manual (en su ini -1.9 con intensidad 7) tambien bajaba los presets, que ya traen su
// intensidad: el "Dia" quedaba 3.7 veces mas oscuro y parecia que la piel no tomaba la luz. Ahora solo vale en Manual
float PesEdEv(int preset) { return preset == 0 ? exp2(clamp(IniParams.Load(int2(381, 0)).x, -6.0, 6.0)) : 1.0; }
float3 PesEdCielo(PesEd e) {   // cielo sobre lo iluminado (sin S)
  if (e.preset == 5 || e.preset == 6) return float3(0.80, 0.85, 0.95) * e.inten * e.skyK;
  return lerp(float3(0.55, 0.70, 1.00), float3(0.35, 0.50, 1.00), saturate(e.warm)) * e.inten * e.skyK;
}
#endif
