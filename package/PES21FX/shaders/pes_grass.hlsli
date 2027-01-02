// PES21 FX - pasto v3 (19/10): funciones compartidas entre la base de la cancha (5e92 / c956), las hojas 3D
// (498b VS + 18af PS) y lo que haga falta. Se incluye DESPUES de declarar IniParams.
//   104: x on | y tipo (0 corto, 1 medio, 2 largo) | z alto | w desgaste (0 profesional .. 1 potrero)
//   105: x patron de corte (0 del juego, 1 franjas a lo largo, 2 a lo ancho, 3 damero, 4 diagonal, 5 rombos, 6 circulos)
//        y ancho de la franja (m) | z contraste del corte | w raiz del atlas (0 abajo, 1 arriba)
//   106: x variacion de color por zonas | y sombra entre hojas | z brillo | w relieve por hoja
//   107: x desgaste en las zonas de uso | y amarillo seco | z pelado (tierra) | w depuracion
#ifndef PES_GRASS_HLSLI
#define PES_GRASS_HLSLI

float PESGh21(float2 p) { p = frac(p * float2(123.34, 456.21)); p += dot(p, p + 45.32); return frac(p.x * p.y); }
float PESGnoise(float2 p) {
  float2 i = floor(p), f = frac(p); f = f * f * (3.0 - 2.0 * f);
  return lerp(lerp(PESGh21(i), PESGh21(i + float2(1, 0)), f.x), lerp(PESGh21(i + float2(0, 1)), PESGh21(i + 1.0), f.x), f.y);
}

// uv de la cancha -> metros desde el centro. La textura de la cancha (4096x2048) cubre unos 140 x 79 m: la cancha
// de 105 x 68 ocupa u 0.125..0.875 y v 0.07..0.93 (medido en el mapa de lineas del juego). u = largo (x del mundo).
float2 PESPitchMeters(float2 uv) { return (uv - 0.5) * float2(140.0, 79.0); }

float PESBandSign(float a, float w) { return frac(floor(a / w) * 0.5) < 0.25 ? 1.0 : -1.0; }

// patron de corte: el "grano" (vector hacia donde esta peinada la hoja, espacio mundo: x largo de la cancha, z ancho,
// y arriba) para el punto pm (metros). gIn = el del juego (textura de grano). lean = inclinacion (0.55 = la del juego)
float3 PESMowGrain(float2 pm, float3 gIn, float pat, float widthM, float lean)
{
  int p = (int)(pat + 0.5);
  if (p <= 0) return gIn;
  float w = max(widthM, 0.5);
  float2 dir = float2(1.0, 0.0); float s = 1.0;
  if (p == 1) { dir = float2(1.0, 0.0); s = PESBandSign(pm.y, w); }                 // franjas a lo largo: bandas apiladas en z
  else if (p == 2) { dir = float2(0.0, 1.0); s = PESBandSign(pm.x, w); }            // a lo ancho: bandas apiladas en x
  else if (p == 3) { dir = normalize(float2(PESBandSign(pm.y, w), PESBandSign(pm.x, w))); }   // damero (como el del juego)
  else if (p == 4) { float2 d = float2(0.70710678, 0.70710678); dir = d; s = PESBandSign(dot(pm, float2(0.70710678, -0.70710678)), w); }
  else if (p == 5) { // rombos: dos cortes diagonales cruzados
    float s1 = PESBandSign(dot(pm, float2(0.70710678, -0.70710678)), w), s2 = PESBandSign(dot(pm, float2(0.70710678, 0.70710678)), w);
    dir = normalize(float2(0.70710678, 0.70710678) * s1 + float2(0.70710678, -0.70710678) * s2); }
  else { float r = max(length(pm), 0.01); dir = float2(-pm.y, pm.x) / r; s = PESBandSign(r, w); }   // circulos concentricos
  float2 g = dir * s * lean;
  return normalize(float3(g.x, 1.0, g.y));
}

// desgaste: wear 0 = cancha profesional .. 1 = potrero. Devuelve x = desgaste de color (seco, 0..1), y = pelado (tierra, 0..1).
// Las manchas van en metros del mundo (wxz) asi la base y las hojas coinciden; las zonas de mas uso (bocas de arco,
// circulo central) se marcan en metros de la cancha (pm).
// live = desgaste en vivo (mapa que pinta la DLL con los jugadores, 0..1): seca y, al maximo, pela (z115)
// (26/10 f) w292: desgaste en vivo mas visible: el mapa sube muy lento (una pasada de un jugador ~0.01, uno parado ~0.02/s; a los pocos
// minutos casi todo queda < 0.15 = 9-15% de paja, imperceptible). 1 - exp(-5 x): 0.1 -> 0.39, 0.15 -> 0.53, 0.3 -> 0.78
// (12/11) x431 desgaste real: curva PROGRESIVA en S (una pasada suelta casi no se ve; donde se insiste sube rapido y despues se satura): 0.1 -> 0.10,
// 0.2 -> 0.35, 0.3 -> 0.65, 0.45 -> 0.97. El mapa ahora sube por las acciones (frenadas, giros, remates, barridas), no por estar parado
float PESWearLiveCurve(float live) {
  if (IniParams.Load(int2(431, 0)).x > 0.5) { float c = saturate(live * 2.2); return c * c * (3.0 - 2.0 * c); }
  return IniParams.Load(int2(292, 0)).w > 0.5 ? 1.0 - exp(-5.0 * saturate(live)) : saturate(live); }
// (12/11, Agustin: "un slider para probar el desgaste en vivo") x437 PRUEBA. (12/11 15:02, Agustin: "desgasta partes de la cancha que no
// se tocaron aun") ya no pinta un partido fijo: AGRANDA al instante el desgaste que ya hay en el mapa del partido (solo donde se piso o se
// jugo), mas en las zonas que mas se gastan (bocas de arco, punto penal, circulo central, laterales) y en parches (ruido). 0 = como esta;
// 1 = lo pisado ~4x mas gastado; 2 = ~9x (lo poco pisado ya seco, lo mucho pelado). No toca el mapa: al volver a 0 queda lo que habia.
// uv = la del mapa (pm se saca de ahi), wxz = metros del mundo
float PESWearTest(float live, float2 uv, float2 wxz) {
  float t = IniParams.Load(int2(437, 0)).x;
  if (t < 0.001 || live < 1e-4) return live;
  float2 pm = PESPitchMeters(uv), a = abs(pm);
  float gm = exp(-((a.x - 49.5) * (a.x - 49.5) / 9.0 + pm.y * pm.y / 30.0));   // boca del arco (area chica)
  float pk = exp(-((a.x - 41.5) * (a.x - 41.5) / 40.0 + pm.y * pm.y / 70.0));  // punto penal / medialuna
  float cc = exp(-(pm.x * pm.x / 70.0 + pm.y * pm.y / 45.0));                  // circulo central
  float wg = 0.45 * exp(-(a.y - 27.0) * (a.y - 27.0) / 30.0) * step(a.x, 52.5);  // carriles de los laterales
  float use = saturate(gm + 0.8 * pk + 0.75 * cc + wg) * step(a.x, 53.5) * step(a.y, 35.0);
  float n = PESGnoise(wxz * 0.7 + 2.3) * 0.6 + PESGnoise(wxz * 2.9 + 8.1) * 0.4;
  float amp = 1.0 + clamp(t, 0.0, 2.0) * (2.5 + 2.0 * use) * (0.7 + 0.6 * n);
  return saturate(live * amp);
}
// (12/11, Agustin: "el brillo del pasto al mover la camara se nota bastante mas que al estar quieto") x436 BRILLO ESTABLE (0 = como antes,
// 1 = natural, 2 = mas filtrado). PESTipS = smoothstep de los efectos de la punta (cera, rocio, punta encendida) que, cuando un pixel ya cubre
// buena parte de la hoja (aa -> 1), pasa a su PROMEDIO sobre la hoja: lo mismo que deja el TAA con la camara quieta, sin prenderse y
// apagarse pixel a pixel al moverla
float PESStableK() { return clamp(IniParams.Load(int2(436, 0)).x, 0.0, 2.0); }
float PESTipS(float a, float b, float x, float aa) { return lerp(smoothstep(a, b, x), saturate(1.0 - 0.5 * (a + b)), aa); }
bool PESWearLiveOn(float4 LW) { return LW.w > 0.5 || IniParams.Load(int2(437, 0)).x > 0.001; }
// (12/11 20:30, Agustin: "y otras dos mejoras visuales del propio cesped") dos cosas que pasan en una cancha real a medida que se juega,
// con el mismo mapa de desgaste en vivo (live = PESWearTest del mapa; 0 = nadie piso ahi) y fijas en el mundo (wxz en metros):
// z443 LINEAS GASTADAS: donde se juega mucho (bocas de arco, area, circulo) los tapones raspan la cal: la linea se corta en manchones de
// 3-25 cm que dejan ver el pasto de abajo y el resto queda mas fino. Devuelve cuanto queda de la pintura (1 = entera). Misma cuenta en la
// base (5e92 / c956) y en las hojas pintadas (498b30): el borde de cada raspon coincide
float PESLineWearK(float2 wxz, float live) {
  float k = clamp(IniParams.Load(int2(443, 0)).z, 0.0, 2.0);
  if (k < 0.001 || live < 1e-4 || !PESWearLiveOn(IniParams.Load(int2(115, 0)))) return 1.0;
  float a = saturate(PESWearLiveCurve(live) * k * 1.2);
  if (a < 0.005) return 1.0;
  float n = PESGnoise(wxz * 4.5 + 2.9) * 0.55 + PESGnoise(wxz * 13.0 + 7.3) * 0.30 + PESGnoise(wxz * 31.0 + 0.7) * 0.15;
  float off = 1.0 - smoothstep(a * 0.62 - 0.05, a * 0.62 + 0.05, n);   // raspado (los manchones crecen con el desgaste; a tope ~60 %: la linea se sigue leyendo)
  return saturate((1.0 - 0.88 * off) * (1.0 - 0.25 * a));
}
// w443 FRANJAS QUE SE BORRAN DONDE SE JUEGA: el pasto pisado una y otra vez queda acostado para cualquier lado (remolinos de ~40 cm): las
// franjas del corte se pierden en las zonas de mucho juego y quedan manchas claras y oscuras sueltas, que cambian con la camara como las
// franjas. g = grano (hacia donde esta peinada la hoja, espacio mundo); base (5e92 / c956) y hojas (498b30) con la misma cuenta
float3 PESTrampleGrain(float3 g, float2 wxz, float live) {
  float k = clamp(IniParams.Load(int2(443, 0)).w, 0.0, 2.0);
  if (k < 0.001 || live < 1e-4 || !PESWearLiveOn(IniParams.Load(int2(115, 0)))) return g;
  // (03/12, Agustin: "el desgaste en vista gameplay real") el pasto pisado se acuesta desde las primeras pasadas: con la curva vieja hacian
  // falta ~15 pasadas por el mismo lugar (live 0.12) y en la camara de juego no se veia nada hasta el final del partido. Ahora 50 % con ~4
  // pasadas (live ~0.04) y entero con ~12. Es lo primero que se ve de lejos en una cancha real: las franjas se rompen donde se juega
  float t = saturate(k * max(smoothstep(0.03, 0.50, PESWearLiveCurve(live)), smoothstep(0.008, 0.11, live)));
  if (t < 0.001) return g;
  float an = (PESGnoise(wxz * 2.2 + 4.1) * 0.65 + PESGnoise(wxz * 6.3 + 1.7) * 0.35) * 12.566;
  float L = length(g.xz) * (0.75 + 0.5 * PESGnoise(wxz * 3.7 + 9.3));
  float3 gR = normalize(float3(cos(an) * L, max(g.y, 0.2), sin(an) * L));
  return normalize(lerp(g, gR, t));
}
float2 PESWear(float2 pm, float2 wxz, float wear, float areas, float bald, float live)
{
  float col = 0.0, bare = 0.0;
  if (wear > 0.001) {
    float n1 = PESGnoise(wxz * 0.22 + 3.1), n2 = PESGnoise(wxz * 0.9 + 7.7), n3 = PESGnoise(wxz * 3.3 + 1.3);
    float n = n1 * 0.55 + n2 * 0.3 + n3 * 0.15;
    float2 ga = abs(pm) - float2(52.5 - 5.0, 0.0);
    float goal = exp(-dot(ga * ga, float2(1.0 / 36.0, 1.0 / 81.0)));
    float centre = exp(-dot(pm * pm, float2(1.0 / 81.0, 1.0 / 49.0)));
    float use = saturate(goal + centre * 0.8) * saturate(areas);
    float k = saturate(wear * (0.6 + 0.8 * use));
    col = saturate((n - 0.5 + k * 0.9) * 1.6);
    float thr = 1.0 - k * 0.7 * saturate(bald);
    bare = smoothstep(thr - 0.12, thr + 0.02, n + use * 0.25) * (bald > 0.001 ? 1.0 : 0.0);
  }
  float4 LW = IniParams.Load(int2(115, 0));
  // (27/10 n) tanda 11, y329: desgaste mas visible. El del partido (w115) sube muy lento y el fijo (w104) suele estar en 0: Agustin no lo notaba.
  // Multiplica el seco y el pelado de los dos (base y hojas a la vez, misma funcion)
  float wearK = 1.0 + clamp(IniParams.Load(int2(329, 0)).y, 0.0, 3.0);
  col = saturate(col * wearK); bare = saturate(bare * wearK);
  if (PESWearLiveOn(LW) && live > 0.001) {
    float n4 = PESGnoise(wxz * 2.1 + 4.4);                       // el pisoteo no es parejo
    float lv = saturate(PESWearLiveCurve(live) * (0.8 + 0.4 * n4));
    // (12/11) x431 desgaste real, por etapas: hasta ~40 % solo mas corto (PESWearLiveHeight) y apenas mas apagado; despues seco (verde paja, no
    // amarillo: "el color raro del desgaste") y desde ~80 % la tierra asoma por manchas (el ruido n4 hace el borde irregular)
    if (IniParams.Load(int2(431, 0)).x > 0.5) {
      // (12/11, Agustin: "el desgaste no que se borre el pasto, que cambie su color, su tamano", "tiene que parecer real") el gastado no es
      // una mancha pareja: se rompe en parches de ~10 cm (unas matas aguantan, otras no) y la tierra solo asoma al final, en motas chicas
      // ENTRE las hojas (ruido de ~3 cm), nunca como un claro liso
      float n5 = PESGnoise(wxz * 9.0 + 1.9), n6 = PESGnoise(wxz * 37.0 + 5.3);
      float lvR = saturate(PESWearLiveCurve(live) * (0.60 + 0.50 * n4 + 0.40 * n5));
      col = saturate(col + smoothstep(0.25, 0.85, lvR) * 0.45 * wearK);
      // (03/12) pisoteo temprano: el pasto pisado queda un poco mas palido y apagado (algo de paja) antes de secarse del todo;
      // parejo por zona (sin el ruido de 10 cm, que de lejos se promedia), asi los carriles donde se juega se leen desde la camara de juego
      col = saturate(col + 0.16 * smoothstep(0.008, 0.12, live) * (0.7 + 0.6 * n4));
      bare = max(bare, smoothstep(0.88 / wearK, 1.0, lvR) * smoothstep(0.35, 0.65, n6) * 0.7 * saturate(LW.z));
    } else {
    col = saturate(col + lv * 0.6 * wearK);   // (02/11 paso 6) 0.9 -> 0.6: con live ~0.1 ya habia 70 % de paja
    bare = max(bare, smoothstep(0.7 / wearK, 1.0, lv) * saturate(LW.z));   // (02/11 paso 6) pelado desde mas desgaste (antes 0.55)
    }
  }
  return float2(col, bare);
}
float PESWearLiveHeight(float live) { float4 LW = IniParams.Load(int2(115, 0));
  if (PESWearLiveOn(LW) && IniParams.Load(int2(431, 0)).x > 0.5) return 1.0 - 0.55 * smoothstep(0.0, 0.6, PESWearLiveCurve(live));   // (12/11) desgaste real: primero mas corto (hasta 45 % del alto)
  return PESWearLiveOn(LW) ? 1.0 - 0.45 * PESWearLiveCurve(live) : 1.0; }

// variacion de color por zonas (manchas de 2-6 m mas verdes / mas palidas, y detalle de 0.5 m): multiplicador rgb
float3 PESGrassZones(float2 wxz, float k)
{
  // (12/11 20:40, Agustin: dos mejoras del pasto en general) y444 MEZCLA DE VARIEDADES: una cancha real se siembra con dos o tres pastos
  // (raigras y poa): manchones finos de 20-50 cm de uno mas oscuro y azulado entre otro mas claro y amarillento. Misma cuenta en la base y
  // en las hojas (cada hoja toma el de su raiz), fijo en el mundo. 0 = como antes
  float kMix = clamp(IniParams.Load(int2(444, 0)).y, 0.0, 2.0);
  float3 tMix = float3(1.0, 1.0, 1.0);
  if (kMix > 0.001) {
    float nM = PESGnoise(wxz * 2.6 + 11.3) * 0.6 + PESGnoise(wxz * 6.1 + 3.9) * 0.4;
    float sp = smoothstep(0.42, 0.62, nM);
    tMix = lerp(float3(1.0, 1.0, 1.0), lerp(float3(0.92, 0.96, 1.04), float3(1.06, 1.04, 0.90), sp), saturate(0.7 * kMix));
  }
  if (k <= 0.001) return tMix;
  float m1 = PESGnoise(wxz * 0.045), m2 = PESGnoise(wxz * 0.16 + 5.3), m3 = PESGnoise(wxz * 0.85 + 1.7);
  float macro = (m1 * 0.55 + m2 * 0.3 + m3 * 0.15) - 0.5;
  float hue = m2 - 0.5;
  float3 t = (1.0 + macro * 0.28 * k) * lerp(float3(1.0, 1.0, 1.0), float3(1.10, 1.0, 0.82), hue * 0.9 * k);
  return t * tMix;
}

// color seco (amarillo pajizo) y tierra, con la luminancia del pasto
float3 PESDryTint(float3 c, float dry) {
  float l = dot(c, float3(0.2126, 0.7152, 0.0722));
  return lerp(c, l * float3(1.22, 1.05, 0.52), saturate(dry));
}
float3 PESDirt(float2 wxz) {
  float n = PESGnoise(wxz * 6.0 + 2.2) * 0.5 + PESGnoise(wxz * 23.0) * 0.5;
  return float3(0.34, 0.26, 0.16) * (0.75 + 0.5 * n);
}
// (20/10) estado del suelo: x = humedo (0..1), y = seco (0..1). z110: 0 automatico (lluvia del partido via Sider -> humedo),
// 1 normal, 2 humedo, 3 seco; w110 fuerza. La DLL publica en 114.x el estado automatico (0 normal, 1 humedo, 2 seco)
float2 PESGround()
{
  float4 Q = IniParams.Load(int2(110, 0)); float4 L = IniParams.Load(int2(114, 0));
  int m = (int)(Q.z + 0.5); float wet = 0.0, dry = 0.0;
  if (m == 0) { int a = (int)(L.x + 0.5); wet = a == 1 ? 1.0 : 0.0; dry = a == 2 ? 1.0 : 0.0; }
  else if (m == 2) wet = 1.0; else if (m == 3) dry = 1.0;
  float k = Q.w > 0.001 ? saturate(Q.w) : 1.0;
  return float2(wet * k, dry * k);
}
// pasto mojado: mas oscuro y saturado, brillo de agua; seco: pajizo y mate. c albedo, spec = o2.y, rough = o2.x
void PESGroundLook(inout float3 c, inout float spec, inout float rough, float2 g)
{
  if (g.x > 0.001) { c = lerp(c, pow(max(c, 1e-4), 1.25) * 0.72, g.x); spec = lerp(spec, saturate(spec * 2.2 + 0.25), g.x); rough = lerp(rough, max(0.14, rough * 0.6), g.x); }
  if (g.y > 0.001) { c = PESDryTint(c, g.y * 0.4); spec = lerp(spec, spec * 0.7, g.y); }
}
// (28/11 yo8viw) AGUA EN LA CANCHA (Agustin 22:41: "agrega mas efectos"). Devuelve x = humedad extra del RIEGO (0..1), y = CHARCO (0..1)
// para el punto xz (metros del mundo, centro de la cancha en 0).
//  547 CHARCOS con lluvia: el agua se junta en los bajos (ruido suave de ~z547 m, mas en el medio y en las areas, donde la cancha se
//      gasta). Solo con el suelo mojado (lluvia, PESGround().x): mas lluvia = mas charcos. x cantidad, y brillo del agua, z tamano m, w on.
//  548 RIEGO antes del partido: arcos mojados de los aspersores (en grilla, ~22 m), oscuros y brillantes, que se secan con los minutos
//      reales de partido (fila 10 x, la escribe la DLL). Solo sin lluvia. x cantidad, y minutos hasta secarse, w on.
// Fila sin cargar (DLL anterior): todo 0 = apagado.
float PESWn(float2 p) { float2 i = floor(p), f = frac(p); f = f * f * (3.0 - 2.0 * f);
  return lerp(lerp(PESGh21(i), PESGh21(i + float2(1, 0)), f.x), lerp(PESGh21(i + float2(0, 1)), PESGh21(i + float2(1, 1)), f.x), f.y); }
float2 PESWaterAt(float2 xz)
{
  float2 r = 0.0;
  float wet = PESGround().x;
  float4 C = IniParams.Load(int2(547, 0));
  if (C.w > 0.5 && wet > 0.001 && C.x > 0.0) {
    float sz = clamp(C.z > 0.0 ? C.z : 3.0, 0.5, 20.0);
    float n = 0.65 * PESWn(xz / sz + 17.3) + 0.35 * PESWn(xz / (0.37 * sz) - 5.1);
    float zone = saturate(1.0 - length(xz / float2(52.0, 34.0)));                       // el medio de la cancha mas gastado
    float goal = saturate(1.0 - length(float2(abs(xz.x) - 46.0, xz.y) / float2(9.0, 12.0)));   // las areas
    float th = 1.0 - 0.30 * saturate(wet * clamp(C.x, 0.0, 2.0)) * (0.55 + 0.45 * max(zone, goal));
    r.y = smoothstep(th, th + 0.12, n) * saturate(wet * 1.5);   // (29/11) borde mas suave (antes 0.05: corte duro que "borraba" el pasto)
  }
  float4 R = IniParams.Load(int2(548, 0));
  if (R.w > 0.5 && R.x > 0.0 && wet < 0.05) {
    float mins = max(IniParams.Load(int2(10, 0)).x, 0.0);
    float dryM = clamp(R.y > 0.0 ? R.y : 8.0, 0.5, 120.0);
    float left = exp(-mins / dryM);
    if (left > 0.01) {
      const float sp = 22.0, rad = 13.0;
      float2 c = (floor(xz / sp) + 0.5) * sp;
      float m = 0.0;
      [unroll] for (int j = 0; j < 4; j++) {                              // los 4 aspersores mas cercanos
        float2 o = float2((j & 1) ? 0.5 : -0.5, (j & 2) ? 0.5 : -0.5) * sp;
        float2 q = c + o - sign(o) * 0.0;
        float2 dq = xz - (floor(q / sp) * sp + 0.5 * sp * 0.0 + q - floor(q / sp) * sp);
        float d = length(xz - q);
        float ang = atan2(xz.y - q.y, xz.x - q.x);
        float reach = rad * (0.82 + 0.18 * PESWn(float2(ang * 2.0, q.x * 0.13 + q.y * 0.07)));   // borde irregular (viento al regar)
        float ring = smoothstep(reach, reach - 2.5, d) * (0.55 + 0.45 * smoothstep(0.2 * reach, 0.75 * reach, d));   // mas agua lejos del pico
        m = max(m, ring);
      }
      m *= 0.75 + 0.25 * PESWn(xz * 0.6);
      r.x = saturate(m * clamp(R.x, 0.0, 2.0) * left);
    }
  }
  return r;
}
// Aplica el agua (riego como suelo mojado, charco como espejo oscuro) al albedo / brillo / rugosidad de la base o de la hoja
void PESWaterLook(inout float3 c, inout float spec, inout float rough, float2 w)
{
  if (w.x > 0.001) PESGroundLook(c, spec, rough, float2(w.x, 0.0));
  if (w.y > 0.001) { float kb = clamp(IniParams.Load(int2(547, 0)).y, 0.0, 2.0);
    // (29/11, Agustin: "el efecto de reflejo esta mal") el charco era un espejo (rugosidad 0.03): el motor solo tiene el cielo para reflejar
    // (no hay reflejo en pantalla), asi que se veia una mancha celeste sin el estadio. Ahora es pasto empapado: mas oscuro, brillo mojado
    // suave y ancho, sin espejo
    c = lerp(c, c * 0.55, w.y); spec = lerp(spec, saturate(0.30 + 0.20 * kb), w.y); rough = lerp(rough, 0.22, w.y); }
}
// (13/11 tanda 2) x448 PISADAS VISIBLES DE LEJOS: el pasto pisado (crush = mapa pes_flat, 0..1) se ve desde la camara de juego: seco = hojas
// acostadas que muestran el enves (mas claro y con mas brillo, mas en rasante), mojado = mas oscuro y mate. Mas fuerte de lejos (donde no hay
// hojas 3D que lo muestren). col = albedo, spec = brillo (o2.y en los PS), pxm = px/m del punto, graz = 0 desde arriba .. 1 rasante,
// wet = humedad 0..1. Lo usan la base (5e92 / c956) y el VS 498b30. 0 = como antes
void PESCrushLook(inout float3 col, inout float spec, float crush, float pxm, float graz, float wet) {
  float k = clamp(IniParams.Load(int2(448, 0)).x, 0.0, 2.0);
  float a = saturate(crush) * k * lerp(0.35, 1.0, 1.0 - smoothstep(110.0, 400.0, pxm));
  if (a < 0.001) return;
  float dry = 1.0 - saturate(wet);
  col  *= lerp(1.0 - 0.10 * a, 1.0 + a * (0.10 + 0.08 * graz), dry);
  spec *= lerp(1.0 - 0.40 * a, 1.0 + a * (0.35 + 0.25 * graz), dry);
}
// sol en espacio mundo (lo publica la DLL en 111: xyz hacia el sol, w altura en grados); (0,1,0) si todavia no hay dato
float3 PESSunWorld() { float4 L = IniParams.Load(int2(111, 0)); return dot(L.xyz, L.xyz) > 0.5 ? L.xyz : float3(0.0, 1.0, 0.0); }
// (04/11) sol del cielo en mundo (fila 312 de la DLL, no gira con la camara en repeticiones); si no hay, el de la luz (111)
float3 PESSunSky() { float4 S = IniParams.Load(int2(312, 0)); return (S.w > 0.5 && S.y > 0.0) ? normalize(S.xyz) : PESSunWorld(); }
// (26/12 u0pb22, Agustin: "darle el color de el patron del suelo mas notorio y mas adaptado al entorno luz", "los colores entre patrones suele
// ser distinto", "no viendose desde ciertos angulos y alturas") z57 FRANJAS CON EL SOL (0 = como antes, 1 = natural). La tabla del juego solo
// mira la camara. Cada franja es pasto peinado para un lado: sus hojas muestran la cara ancha N (perpendicular a la hoja, para el lado de
// donde viene). Si el sol y la camara estan del mismo lado de esa cara se ve luz reflejada; si estan en lados opuestos, la que cruza la hoja
// (55 %). Se compara con la franja vecina (peinada al reves), asi el promedio de las dos no cambia: con el sol atras o de frente el patron se
// da vuelta, como en la cancha. Aparte cada franja tiene su tono propio, que no depende de la camara ni de la altura.
// g = grano (mundo), V = hacia el ojo, S = hacia el sol. Devuelve x = luz de esta franja contra la vecina (-1..1), y = tono propio (-1..1)
float PESMowFace(float3 N, float3 V, float3 S) {
  float a = dot(N, S), b = dot(N, V);
  return abs(a * b) * (a * b > 0.0 ? 1.0 : 0.55);
}
float2 PESMowSun(float3 g, float3 V, float3 S) {
  float s = length(g.xz);
  if (s < 0.02) return float2(0.0, 0.0);
  float2 d = g.xz / s; float c = sqrt(saturate(1.0 - s * s));
  float f1 = PESMowFace(float3(-d.x * c, s, -d.y * c), V, S), f2 = PESMowFace(float3(d.x * c, s, d.y * c), V, S);
  return float2((f1 - f2) / (f1 + f2 + 0.5), dot(d, float2(0.8, 0.6))) * saturate(s / 0.15);   // 0.5 = las hojas que no siguen el peinado
}
// (01/01 u0pb22, Agustin: "no me gusta el efecto de pasto mojado o como se ve el pasto 3d ... en sombra y como se ve el corte") CANCHA PINTADA
// (fila 917). La DLL publica en w917 el limite en px/m y en y917 el limite en metros (0 = sin ese limite; 0 / 0 = como antes). s = 0 cerca, 1 =
// ahi ya no hay hojas y la base dibuja todo. La MISMA s para hojas (o9.z del VS) y base: franjas, brillo seco y mezcla de color entran juntos
float PESFarS(float pxm, float dist) {
  float4 P = IniParams.Load(int2(917, 0));
  return max(P.w > 1.0 ? P.w / max(pxm, 0.01) : 0.0, P.y > 0.5 ? dist / P.y : 0.0);
}
// (02/01) y917 = 1: la DLL dibuja tarjetas de matas (pes_grass_carta_*) hasta w917 px/m. 0 = hay tarjetas, 1 = ya no (las matas se hunden en los ultimos
// 8 m, misma cuenta que PESCartaNear): ahi entra el relieve de la base (PESPaintRelief)
float PESCardRest(float pxm, float dist) {
  float4 P = IniParams.Load(int2(917, 0));
  if (P.w < 1.0 || abs(P.y - 1.0) > 0.5) return 0.0;
  float D0 = dist * pxm / P.w; return 1.0 - saturate((D0 - dist) / min(8.0, 0.3 * D0));
}
// fuerza de las franjas del corte: la de z57; si esta en 0, entra sola hacia la cancha pintada
float PESMowK(float s) { float k = clamp(IniParams.Load(int2(57, 0)).z, 0.0, 2.0); return (k > 0.001 || abs(IniParams.Load(int2(917, 0)).y - 1.0) < 0.01) ? k : 0.6 * smoothstep(0.35, 1.0, s); }   // (02/01) con las tarjetas de matas las franjas son las de la repeticion
// cesped seco de lejos: mate. Con lluvia o suelo mojado no toca nada
void PESDryFar(inout float spec, inout float rough, float s) {
  float a = IniParams.Load(int2(114, 0)).x, k = smoothstep(0.15, 0.6, s) * (1.0 - saturate(PESGround().x)) * (abs(a - 1.0) < 0.5 ? 0.0 : 1.0);
  if (k < 0.001) return;
  spec = lerp(spec, min(spec, 0.10), k); rough = lerp(rough, max(rough, 0.70), k);
}
// m = PESMowSun, sunV = 1 al sol, 0 en la sombra (ahi queda solo el tono propio), k = PESMowK. Multiplica el albedo
float3 PESMowTone(float2 m, float sunV, float k) {
  if (k < 0.001) return float3(1.0, 1.0, 1.0);
  float c = m.x * sunV * (IniParams.Load(int2(114, 0)).w > 0.5 ? saturate(IniParams.Load(int2(414, 0)).w * 1.2) : 0.0);
  float l = c + 0.20 * m.y * (1.0 - saturate(abs(c) / 0.20));   // cuando el sol no separa las franjas las separa su tono
  return clamp(1.0 + 0.35 * k * l, 0.55, 1.6) * (1.0 + k * clamp(0.8 * m.y + 0.4 * c, -1.0, 1.0) * float3(0.07, 0.0, -0.11));   // cada franja con su tono (una mas amarilla, la vecina mas azulada) desde cualquier angulo
}
// (12/11, Agustin, captura 21.20.40: "el pasto super cercano se ve mucho mas brillante que el demas, puedes hacer que el pasto de lejos
// mantenga ese brillo y color") las hojas 3D salian ~1.6-1.9 veces mas claras que las tarjetas y el suelo por un error de cuenta (su
// oclusion iba como 0.84..1 y el atlas la guarda como la mitad: el PS la duplica). Arreglado eso, x433 = BRILLO DEL NATURAL: una sola
// ganancia para el suelo (5e92 / c956), las tarjetas y las hojas 3D (0 / sin la linea = 1.6, lo que tenian las hojas 3D), con hombro suave
// arriba de 0.75 para que el sol fuerte no lo lave. Solo el natural con el pasto v3
bool PESNatOn() { return IniParams.Load(int2(104, 0)).x > 0.5 && IniParams.Load(int2(407, 0)).x < 0.5 && IniParams.Load(int2(412, 0)).z < 0.5; }
float PESNatGain() { if (!PESNatOn()) return 1.0; float g = IniParams.Load(int2(433, 0)).x; return g > 0.05 ? clamp(g, 0.5, 2.5) : 1.6; }
float3 PESNatShoulder(float3 c) { return c - max(c - 0.75, 0.0) * 0.6; }
// (12/11 23:45, Agustin: dentro de la sombra del estadio las puntas cercanas salian 1.3-4.5 veces mas claras y mas amarillas que el pasto en
// sombra) w447 SOMBRA REAL EN LAS PUNTAS: visibilidad del sol en este pixel (1 = al sol, 0 = sombra entera del estadio, de los jugadores o de
// las nubes) leida en t = copia de la DLL del RT2 de la pasada del sol del cuadro anterior (.w = visibilidad limpia: e9c13 / b8a2 / 7dbbc) en
// la posicion que este pixel tenia en ese cuadro. px = SV_Position.xy, mv = o3.xy (px de ahora - px del cuadro anterior, lo mismo que lee el
// TAA), rb = m_renderBuffer.xy, pxm = px/m del punto (de la pantalla; 0 = no se sabe). Si el pixel cae en sombra se mira una cruz y gana lo
// mas soleado: (13/11, segunda lectura) la cruz cubre ~0.21 m (lo que se mueve en un cuadro la sombra de un jugador que corre a ~9 m/s, en
// diagonal), minimo 1.5 px a 1080p y maximo 64 px: el atraso de un cuadro y lo que destapa un jugador que se mueve quedan como antes (al
// sol), sin una franja apagada detras de cada sombra que corre; el borde de una sombra real conserva ~0.21 m de puntas como antes. Sin la textura enlazada (DLL vieja, editor,
// corte de camara), con w447 = 0 o de noche = 1 (como antes). Los VS que incluyen este archivo no la llaman
float PESSunVisGate(Texture2D<float4> t, float2 px, float2 mv, float2 rb, float pxm) {
  float k = saturate(IniParams.Load(int2(447, 0)).w);
  if (k < 0.001 || IniParams.Load(int2(114, 0)).w < 0.5) return 1.0;
  uint w = 0, h = 0; t.GetDimensions(w, h);
  if (w == 0 || h == 0) return 1.0;
  float2 d = float2(w, h);
  if (rb.x < 1.0 || rb.y < 1.0) rb = d;
  float2 p = (px - mv) * (d / rb);
  if (any(p < 0.0) || any(p >= d)) return 1.0;   // fuera de la pantalla en el cuadro anterior: como antes
  // (06/12) la copia puede ser de UN canal (R8: el juego guarda ahi la sombra del sol; leida como float4 da y = z = 0 y w = 1 en todos
  // lados): entonces la visibilidad es .x. Con cuatro canales sigue siendo .w (la visibilidad limpia que escriben los PS del sol)
  float4 m4 = t.Load(int3(p, 0));
  bool one = m4.y == 0.0 && m4.z == 0.0 && m4.w >= 0.999;
  float m = one ? m4.x : m4.w;
  if (m < 0.999) {
    float hb = IniParams.Load(int2(63, 0)).z;   // media altura de la pantalla (px), la de los px/m
    float rS = 0.21 * max(pxm, 0.0) * d.y / (hb > 1.0 ? 2.0 * hb : 1080.0);   // px/m de la pantalla -> px de la copia
    float r = clamp(max(1.5 * d.y / 1080.0, rS), 1.0, 64.0);
    float2 hi = d - 1.0;
    float4 qa = t.Load(int3(clamp(p + float2(r, 0.0), 0.0, hi), 0)), qb = t.Load(int3(clamp(p - float2(r, 0.0), 0.0, hi), 0));
    float mx = one ? max(qa.x, qb.x) : max(qa.w, qb.w);
    float4 qc = t.Load(int3(clamp(p + float2(0.0, r), 0.0, hi), 0)), qd = t.Load(int3(clamp(p - float2(0.0, r), 0.0, hi), 0));
    float my = one ? max(qc.x, qd.x) : max(qc.w, qd.w);
    m = max(m, max(mx, my));
  }
  // un canal: .x trae tambien la sombra entre hojas del sol (x313, 0.6-1 a pleno sol) y el piso de x440: al sol entero desde 0.6
  return lerp(1.0, smoothstep(0.1, one ? 0.6 : 0.9, saturate(m)), k);
}
#ifdef PES_SUNWORLD
// ===== (09/12 wn91iz) w447 v2: SOMBRA DEL SOL EN EL MUNDO (fila 617: x radio del filtro en texeles, 0 = 1.5; y altura del pie en cm, 0 = 1;
// w on; fila vacia = prendido) =====
// Agustin 09/12: "las sombras del pasto del estadio se ven con delay y lag al rotar camaras". PESSunVisGate lee la sombra de PANTALLA del
// cuadro anterior corrida con la velocidad: al girar queda atrasada. Aca el punto del pasto se lleva a la vista de la ultima composicion
// (b2 de 619b copiado por la DLL, V = P^-1 PV como PESViewBasis / las capsulas) y se mira en las MISMAS texturas de la pasada del sol del
// juego (b8a2): cascadas (t3, m_shadowProjection / m_shadowProjection2, profundidad invertida: guardado > referencia = tapado) y sombra
// precalculada del estadio (t4 momentos de Chebyshev + t5 mascara, proyeccion b5 m_localParam). Como el mapa y las matrices son del mismo
// cuadro, la sombra queda pegada al piso con cualquier giro de camara. Sin datos validos devuelve -1 y queda la copia de pantalla.
#include "pes_sunroof.hlsli"   // b10, t38, t39, PESSWBil y PESSWRoofVis (22/12 tc7k1c: compartido con 619b)
Texture2D<float> PESSWCas : register(t37);     // t3 de la pasada del sol (atlas 1 x 3 de cascadas)
bool PESSWBasis(out float4 cx, out float4 cy, out float4 cz) {
  float4 c0 = g_pesSW[44], c1 = g_pesSW[45], c3 = g_pesSW[47];
  float4 p0 = g_pesSW[48], p1 = g_pesSW[49];   // columnas 0 y 1 de m_projection
  cz = c3;
  cx = (c0 - p0.z * cz - float4(0, 0, 0, p0.w)) / (abs(p0.x) > 1e-6 ? p0.x : 1e-6);
  cy = (c1 - p1.z * cz - float4(0, 0, 0, p1.w)) / (abs(p1.y) > 1e-6 ? p1.y : 1e-6);
  float4 pp = g_pesSW[65];   // m_projectionParam de la composicion
  if (pp.x * p0.x < 0.0) cx = -cx;
  if (pp.y * p1.y < 0.0) cy = -cy;
  float3 L = float3(dot(cx.xyz, cx.xyz), dot(cy.xyz, cy.xyz), dot(cz.xyz, cz.xyz));
  float3 D = abs(float3(dot(cx.xyz, cy.xyz), dot(cx.xyz, cz.xyz), dot(cy.xyz, cz.xyz)));
  bool sameCam = all(abs(g_pesSW[21] - pp) <= 1e-3 * (abs(pp) + 1.0));   // la pasada del sol y la composicion con la misma camara
  return all(abs(L - 1.0) < 0.06) && all(D < 0.06) && sameCam;
}
// fraccion TAPADA de un filtro bilineal de 2 x 2 (como SampleCmpLevelZero LESS lineal: referencia < guardado = tapado)
float PESSWCmp(float2 tc, float ref, int2 lo, int2 hi) {
  float2 fl = floor(tc); float2 f = tc - fl; int2 i0 = (int2)fl;
  float4 d = float4(PESSWCas.Load(int3(clamp(i0, lo, hi), 0)), PESSWCas.Load(int3(clamp(i0 + int2(1, 0), lo, hi), 0)),
                    PESSWCas.Load(int3(clamp(i0 + int2(0, 1), lo, hi), 0)), PESSWCas.Load(int3(clamp(i0 + int2(1, 1), lo, hi), 0)));
  float4 o = float4(ref < d.x, ref < d.y, ref < d.z, ref < d.w);
  return lerp(lerp(o.x, o.y, f.x), lerp(o.z, o.w, f.x), f.y);
}
// cascadas, igual que b8a2: eleccion de la cascada, uv del atlas y referencia; visibilidad = (1 - tapado)^2 como el juego
float PESSWCascades(float3 pv, float radT) {
  uint w = 0, h = 0; PESSWCas.GetDimensions(w, h);
  float res = g_pesSW[29].x;
  if (w == 0 || h == 0 || res < 1.0) return 1.0;
  float4 p = float4(pv, 1.0);
  float3 b = float3(dot(p, g_pesSW[12]), dot(p, g_pesSW[13]), dot(p, g_pesSW[14]));
  float4 Q0 = g_pesSW[16], Q1 = g_pesSW[17], Q2 = g_pesSW[18], Q3 = g_pesSW[19];   // columnas de m_shadowProjection2
  float bound = 1.0 - 9.0 / res;
  float3 c0 = float3(b.xy, Q0.w * (1.0 + b.z));
  float3 c1 = float3(b.xy * Q3.x + float2(Q0.x, Q1.x), Q0.w * (1.0 + b.z * Q3.x + Q2.x));
  float3 c2 = float3(b.xy * Q3.y + float2(Q0.y, Q1.y), Q0.w * (1.0 + b.z * Q3.y + Q2.y));
  bool in0 = all(abs(c0.xy) <= bound) && c0.z >= 0.0, in1 = all(abs(c1.xy) <= bound) && c1.z >= 0.0, in2 = all(abs(c2.xy) <= bound) && c2.z >= 0.0;
  if (!in0 && !in1 && !in2) return 1.0;
  float k = in0 ? 0.0 : (in1 ? 1.0 : 2.0);
  float3 q = in0 ? c0 : (in1 ? c1 : c2);
  float2 ht = float2(0.5 / res, 0.5 / (3.0 * res));
  float2 uv = float2(min(1.0 - 2.0 * ht.x, q.x * 0.5 + 0.5) + ht.x, k / 3.0 + min(1.0 - 2.0 * ht.y, (1.0 - (q.y * 0.5 + 0.5)) / 3.0) + ht.y);
  float ref = max(q.z, 1e-6);
  float2 tc = uv * float2(w, h) - 0.5;
  int ch = (int)(h / 3);
  int2 lo = int2(0, (int)k * ch), hi = int2((int)w - 1, (int)k * ch + ch - 1);   // sin pasar a la cascada vecina
  float r = radT > 0.0 ? clamp(radT, 0.5, 4.0) : 1.5;
  float occ = 0.25 * (PESSWCmp(tc + float2(-0.5, -0.5) * r, ref, lo, hi) + PESSWCmp(tc + float2(0.5, -0.5) * r, ref, lo, hi)
                    + PESSWCmp(tc + float2(-0.5, 0.5) * r, ref, lo, hi) + PESSWCmp(tc + float2(0.5, 0.5) * r, ref, lo, hi));
  float x = 1.0 - occ;
  return x * x;
}
// visibilidad del sol en el punto Pw (mundo) o -1 = sin datos (la llamada usa la copia de pantalla de antes)
float PESSunVisWorld(float3 Pw) {
  float4 R = IniParams.Load(int2(617, 0));
  if (!(all(R == 0.0) || R.w > 0.5)) return -1.0;
  uint w = 0, h = 0; PESSWCas.GetDimensions(w, h);
  if (w == 0 || h == 0) return -1.0;
  float4 cx, cy, cz;
  if (!PESSWBasis(cx, cy, cz)) return -1.0;
  float3 Pf = Pw;
  if (Pf.y < 0.30) Pf.y = R.y > 0.0 ? R.y * 0.01 : 0.01;   // al pie, como z314 de b8a2: la hoja recibe la sombra del suelo bajo ella
  float3 pv = float3(dot(cx.xyz, Pf) + cx.w, dot(cy.xyz, Pf) + cy.w, dot(cz.xyz, Pf) + cz.w);
  if (pv.z < 0.05) return -1.0;
  float roof = PESSWRoofVis(pv);
  float m33 = g_pesSW[19].w;   // sesgo del motor (m_shadowProjection2._m33): corrimiento por la normal del piso y en z, como b8a2
  float3 up = normalize(float3(cx.y, cy.y, cz.y) + 1e-6);
  float3 pb = pv + up * (-m33 * 0.5); pb.z += m33;
  return min(PESSWCascades(pb, R.x), roof);
}
// como PESSunVisGate pero primero con la sombra en el mundo (Pw = punto del pasto en el mundo)
float PESSunVisGateW(Texture2D<float4> t, float2 px, float2 mv, float2 rb, float pxm, float3 Pw) {
  float k = saturate(IniParams.Load(int2(447, 0)).w);
  if (k < 0.001 || IniParams.Load(int2(114, 0)).w < 0.5) return 1.0;
  float m = PESSunVisWorld(Pw);
  if (m < 0.0) return PESSunVisGate(t, px, mv, rb, pxm);
  return lerp(1.0, smoothstep(0.05, 0.95, saturate(m)), k);
}
#endif
// (12/11, Agustin: "los efectos de translucidez y de mojado en algunas puntas se mantienen hasta cierta distancia y se actualizan lo mas en
// vivo posible") lo que las hojas de cerca suman por hoja (la luz del sol que atraviesa la lamina a contraluz, las puntas encendidas, el
// brillo humedo de algunas puntas) el suelo lo lleva como PROMEDIO de la copa: mismo tono de cerca y de lejos, calculado en cada cuadro con
// el sol, la camara y la humedad de ese momento. V = del punto al ojo (mundo). pxm = px/m del punto: se apaga por debajo de z433 px/m
// (0 = 10). y433 = cuanto (0 = nada). spec / rough = o2.y / o2.x
// (12/11 23:45) sunV = PESSunVisGate del suelo (w447): en la sombra del estadio o de los jugadores la copa no lleva la luz que atraviesa las
// hojas ni las puntas al sol fuerte (como un dia nublado), igual que las hojas de cerca; 1 = como antes
void PESNatCanopy(inout float3 c, inout float spec, inout float rough, float3 V, float pxm, float sunV) {
  float4 P = IniParams.Load(int2(433, 0));
  if (P.y < 0.001 || !PESNatOn()) return;
  float lim = P.z > 0.5 ? clamp(P.z, 2.0, 200.0) : 10.0;
  float kY = saturate(P.y) * smoothstep(lim * 0.5, lim, pxm);
  if (kY < 0.001) return;
  float4 P414 = IniParams.Load(int2(414, 0)), P114 = IniParams.Load(int2(114, 0));
  float day = P114.w > 0.5 ? 1.0 : 0.0;
  float sunK = saturate(P414.w * 1.2) * day * sunV;
  float3 S = PESSunSky();
  float back = saturate(0.5 - 0.5 * dot(normalize(V.xz + 1e-5), normalize(S.xz + 1e-5)));   // mirando hacia el sol = contraluz
  float tx = 0.32 * sunK * (0.28 + 0.82 * back) * clamp(IniParams.Load(int2(413, 0)).w, 0.0, 2.0);   // media de la transmision a lo largo de la hoja
  c = lerp(c, c * float3(1.26, 1.36, 0.86), saturate(tx * 0.95) * kY);
  c *= lerp(float3(1.0, 1.0, 1.0), float3(1.05, 1.06, 0.95), 0.5 * clamp(IniParams.Load(int2(295, 0)).z, 0.0, 2.0) * kY * lerp(0.3 * sunV, 1.0, saturate(P414.w) * sunV));   // puntas; (13/11 tanda 2) w447: en la sombra entera nada (antes quedaba el piso 0.3)
  // puntas mojadas (x329: una de cada ~8 hojas, mas con la cancha humeda, en invierno y al amanecer): brillo promedio
  float2 g = PESGround();
  float dewK = (1.0 + 0.8 * g.x) * (1.0 - 0.85 * g.y) * (abs(P114.z - 1.0) < 0.5 ? 1.4 : 1.0);
  float dew = 0.12 * dewK * clamp(IniParams.Load(int2(329, 0)).x, 0.0, 2.0) * kY;
  spec = saturate(spec + 0.45 * dew); rough = lerp(rough, 0.12, saturate(dew));
}
// manojos pintados: la misma cuenta que los de las hojas (498b30, w886), de ~9 px, fijos a la cancha (sin ruido por pixel ni por cuadro)
float PESPaintClump(float2 w, float pxm) {
  float4 P = IniParams.Load(int2(886, 0)); float a = clamp(P.x, 0.0, 1.5) * clamp(P.w, 0.0, 2.0) * smoothstep(12.0, 28.0, pxm);
  if (a < 0.001) return 1.0;
  float lM = log2(clamp(4.5 / max(pxm, 4.0), 0.03, 1.2) / 0.03), l0 = floor(lM), fM = smoothstep(0.0, 1.0, lM - l0), mT = 0.0;
  float2 sM = PESSunSky().xz; sM /= max(length(sM), 1e-3);
  [unroll] for (int i = 0; i < 2; i++) {
    float2 q = w / (0.03 * exp2(l0 + (float)i)) + 17.3 * (l0 + (float)i);
    float hA = PESGnoise(q), hB = PESGnoise(q + sM * 0.8);
    mT += (i == 0 ? 1.0 - fM : fM) * (0.7 * (hA - 0.5) + 1.3 * (hA - hB));
  }
  mT = clamp(mT * 1.3, -1.0, 1.0);
  return max(1.0 + a * (mT * (mT > 0.0 ? 0.45 : 0.27) - 0.015), 0.5);
}
// (02/01 u0pb22, Agustin: "que no sea pasto plano si no algo similar al 3d") RELIEVE BARATO de la base mas alla de las tarjetas: 3 pasos de altura a lo
// largo de la vista sobre matas de ~5 px (las de adelante tapan a las de atras) y la sombra de la mata vecina hacia el sol. Multiplica el albedo
float PESRelN(float2 p, float l0, float fM) {
  float s = 0.03 * exp2(l0); return lerp(PESGnoise(p / s + 17.3 * l0), PESGnoise(p / (2.0 * s) + 17.3 * (l0 + 1.0)), fM);
}
float PESPaintRelief(float2 w, float pxm, float3 V, float sunV) {
  float a = smoothstep(5.0, 14.0, pxm); if (a < 0.001) return 1.0;
  float lM = log2(clamp(4.5 / max(pxm, 4.0), 0.03, 1.2) / 0.03), l0 = floor(lM), fM = smoothstep(0.0, 1.0, lM - l0), cell = 0.03 * exp2(lM);
  float2 d = V.xz / max(V.y, 0.25) * (0.45 * cell), sM = PESSunSky().xz; sM /= max(length(sM), 1e-3);
  float zP = 1.0, nP = PESRelN(w + d, l0, fM), z = zP;
  [unroll] for (int i = 1; i <= 3; i++) {   // del ojo al suelo; cruce interpolado para que no se vean los escalones
    float zi = 1.0 - (float)i / 3.0, n = PESRelN(w + d * zi, l0, fM);
    if (n >= zi) { float e0 = max(zP - nP, 0.0), e1 = n - zi; z = lerp(zP, zi, e0 / max(e0 + e1, 1e-4)); break; }
    zP = zi; nP = n; z = zi;
  }
  float sh = saturate((PESRelN(w + d * z + sM * (0.8 * cell), l0, fM) - z) * 1.5) * lerp(0.4, 1.0, saturate(sunV));
  return lerp(1.0, (0.70 + 0.62 * z) * (1.0 - 0.28 * sh), a);
}
// (25/10) cesped lejano en la base de la cancha: donde una hoja ya no mide en pantalla (mas alla del nivel medio del pasto
// 3D), la base toma el aspecto del cesped visto de lejos en vez de una textura plana: matas claras / oscuras de 8 y 22 cm
// (atenuadas con el tamano del pixel para que no titilen), cobertura segun el angulo de vista (rasante = se ven las puntas,
// mas claras y amarillas; desde arriba = raices en sombra) y un poco mas de saturacion y brillo rasante.
//   c albedo, spec = o2.y, V = hacia el ojo (mundo), wxz = posicion en el mundo, pxm = pixeles por metro,
//   k fuerza (0..1, ya con el fundido por distancia), clump = matas (z61), cover = cobertura (w61)
void PESFarTurf(inout float3 c, inout float spec, float3 V, float2 wxz, float pxm, float k, float clump, float cover)
{
  if (k <= 0.001) return;
  float px = 1.0 / max(pxm, 1.0);                       // metros por pixel
  float f1 = saturate(1.0 - px / 0.10), f2 = saturate(1.0 - px / 0.30);
  float n1 = PESGnoise(wxz * 12.0 + 7.3) - 0.5, n2 = PESGnoise(wxz * 4.5 + 2.9) - 0.5;
  float n3 = PESGnoise(wxz * 1.6 + 11.0) - 0.5;         // manchas de 60 cm: siempre visibles
  float mat = (n1 * 0.45 * f1 + n2 * 0.35 * f2 + n3 * 0.2) * clamp(clump, 0.0, 2.0);
  float graz = 1.0 - saturate(V.y);                     // 0 desde arriba, 1 rasante
  float cov = saturate(0.30 + 0.70 * pow(graz, 0.7)) * clamp(cover, 0.0, 1.5);
  const float3 LW = float3(0.2126, 0.7152, 0.0722);
  float l = dot(c, LW);
  float3 tips = c * float3(1.08, 1.10, 0.90) * 1.08;    // puntas al aire: mas claras y un poco mas amarillas
  float3 roots = c * 0.74;                              // raices en sombra entre hojas
  float3 g = lerp(roots, tips, cov);
  g *= 1.0 + mat * 0.9;
  g = lerp(dot(g, LW).xxx, g, 1.10);                    // algo mas saturado que la textura plana
  c = lerp(c, saturate(g), k);
  spec = lerp(spec, saturate(spec * (1.0 + 0.5 * graz) + 0.03 * graz), k);
}

// (25/10 b) color del pasto, el mismo para la base y las hojas (fila 112): x matiz (giro del tono en grados, -60..60),
// y verde (acerca el tono a un verde de cesped sano con la misma claridad; negativo = lo aleja), z contraste (alrededor
// del gris medio del cesped). Se aplica despues de la correccion del amarillo (29) y antes del desgaste / cesped lejano.
// (13/11 tanda 2) x = c.rb / c.g. Debajo del verde medio (o del otro lado del empuje) x * rtK como antes; pasado el verde medio el empuje
// se apaga de a poco hasta 0 a 2|d|: el promedio llega igual, los colores no se cruzan, lo calido casi no cambia
float2 PESNatMap(float2 x, float2 ref, float2 rtK) {
  float2 d = ref * (rtK - 1.0), y = x * rtK, s = sign(d), u = (x - ref) * s;   // u > 0: pasado ref en la direccion del empuje
  float2 z = x + d * saturate(1.0 - u / max(2.0 * abs(d), 1e-5));
  return (u > 0.0) ? z : y; }
// (14/11, paso 3 del plan de optimizacion) la parte del color del pasto que no depende del pixel (filas 112 / 456: giro del tono, el verde
// medio despues de cada ajuste, los empujes rt de y112 / w112 y el color elegido de x456, con sus senos, cosenos y divisiones) se calcula
// UNA vez (PESGrassColorGradePrep) y se aplica a cada color con PESGrassColorGradeApply. El PS de las hojas (18afff) la aplicaba hasta 4
// veces por pixel y la recalculaba entera cada vez. Mismas cuentas en el mismo orden: PESGrassColorGrade queda igual que antes
struct PESCGP { float4 C, C456; bool pre456, skip, natR; float ca, sa; float3 rtY, rtW, gCur, tP; float2 natRefW; };
PESCGP PESGrassColorGradePrep()
{
  PESCGP g;
  g.C = IniParams.Load(int2(112, 0));
  g.C456 = IniParams.Load(int2(456, 0));   // (12/11 22:56) color del pasto elegible (ver el final)
  g.pre456 = g.C456.x > 0.5 && g.C456.y > 0.001;
  g.skip = abs(g.C.x) < 0.01 && abs(g.C.y) < 0.001 && abs(g.C.z) < 0.001 && g.C.w < 0.001 && !g.pre456;
  const float3 LW = float3(0.2126, 0.7152, 0.0722);
  const float3 gRef = float3(0.40, 1.0, 0.25);
  // (13/11, segunda lectura) gCur = el verde medio del pasto tal como queda despues de x / y / w112: x456 mide su corrimiento desde aca
  // (antes lo media desde gRef y se sumaba al "Verde natural" w112 0.5: "Verano" / "Oliva" dejaban la cancha color paja)
  float3 gCur = gRef;
  g.ca = 1.0; g.sa = 0.0;
  if (abs(g.C.x) > 0.01) {
    float a = radians(clamp(g.C.x, -60.0, 60.0)); g.ca = cos(a); g.sa = sin(a);
    if (g.pre456) {
      float yR = dot(gCur, LW), iR = dot(gCur, float3(0.596, -0.274, -0.322)), qR = dot(gCur, float3(0.211, -0.523, 0.312));
      float2 iqR = float2(iR * g.ca - qR * g.sa, iR * g.sa + qR * g.ca);
      gCur = max(float3(yR + 0.956 * iqR.x + 0.621 * iqR.y, yR - 0.272 * iqR.x - 0.647 * iqR.y, yR - 1.106 * iqR.x + 1.703 * iqR.y), 1e-3);
      gCur /= gCur.g;
    }
  }
  // (12/11 20:50, Agustin: "la opcion de color del pasto para que funcione bien con este nuevo pasto natural") natural: "Verde" y "Verde
  // natural" ya no llevan cada pixel al MISMO color: se calcula el corrimiento que necesita el verde medio del pasto (r/g 0.40, b/g 0.25)
  // y se aplica igual a todos los colores, con la claridad de cada uno (PESGrassColorGradeApply)
  g.natR = PESNatOn();
  float2 natRef = gRef.rb;   // (13/11) donde esta el verde medio (r/g, b/g) antes del w112: si el y112 ya lo movio, el w112 parte de ahi
  g.rtY = float3(1.0, 1.0, 1.0);
  if (abs(g.C.y) > 0.001) {
    float3 gg = float3(0.19, 0.42, 0.10);
    if (g.natR) {
      float3 rt = max(lerp(gRef, gg / gg.g, clamp(g.C.y, -1.0, 1.0) * 0.6), 0.02) / gRef;
      gCur *= rt;
      natRef *= rt.rb;   // el verde medio (kS = 1) cae justo en ref * rt
      g.rtY = rt;
    } else {
      float3 g2 = gg * (dot(gCur, LW) / dot(gg, LW)); gCur = max(lerp(gCur, g2, clamp(g.C.y, -1.0, 1.0) * 0.6), 1e-3); gCur /= gCur.g;
    }
  }
  // (27/10 n) tanda 11, w112 "verde natural": acerca la cromatica a (0.78, 1, 0.42) conservando la luminancia; 1 = casi todo
  g.rtW = float3(1.0, 1.0, 1.0);
  if (g.C.w > 0.001) {
    float3 t = float3(0.78, 1.0, 0.42);
    if (g.natR) {
      float3 rt = lerp(gRef, t, clamp(g.C.w, 0.0, 1.0) * 0.85) / gRef;
      gCur *= rt;
      g.rtW = rt;
    } else {
      float3 tt = t * (dot(gCur, LW) / dot(t, LW)); gCur = max(lerp(gCur, tt, clamp(g.C.w, 0.0, 1.0) * 0.85), 1e-3); gCur /= gCur.g;
    }
  }
  g.natRefW = natRef; g.gCur = gCur;
  // (12/11 22:56) x456 COLOR DEL PASTO: 0 como esta, 1 natural al sol, 2 ingles (azulado profundo), 3 esmeralda, 4 oliva, 5 lima, 6 verano
  // (amarillento), 7 personalizado (z456 tono en grados: 90 amarillento, 120 verde puro, 150 azulado; w456 saturacion 0..1.5)
  g.tP = gRef;
  if (g.pre456) {
    int pI = (int)round(clamp(g.C456.x, 0.0, 7.0));
    if (pI == 1) g.tP = float3(0.62, 1.0, 0.34);
    else if (pI == 2) g.tP = float3(0.30, 1.0, 0.34);
    else if (pI == 3) g.tP = float3(0.17, 1.0, 0.44);
    else if (pI == 4) g.tP = float3(0.74, 1.0, 0.20);
    else if (pI == 5) g.tP = float3(0.56, 1.0, 0.07);
    else if (pI == 6) g.tP = float3(0.86, 1.0, 0.30);
    else if (pI == 7) {
      float hD = g.C456.z > 1.0 ? clamp(g.C456.z, 60.0, 180.0) : 112.0, sD = g.C456.w > 0.001 ? clamp(g.C456.w, 0.05, 1.5) : 0.75;
      float3 hc = saturate(abs(frac(hD / 360.0 + float3(0.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0) - 1.0);   // tono puro (rojo en 0)
      hc = max(lerp(float3(1.0, 1.0, 1.0), hc, min(sD, 1.0)), 0.0); hc /= max(hc.g, 1e-3);
      if (sD > 1.0) hc = max(lerp(float3(1.0, 1.0, 1.0), hc, sD), 0.02);   // mas de 1: aun mas saturado
      g.tP = max(hc, 0.02);
    }
  }
  return g;
}
void PESGrassColorGradeApply(PESCGP g, inout float3 c)
{
  if (g.skip) return;
  const float3 LW = float3(0.2126, 0.7152, 0.0722);
  const float3 gRef = float3(0.40, 1.0, 0.25);
  float l = dot(c, LW);
  if (abs(g.C.x) > 0.01) {
    float3 yiq = float3(l, dot(c, float3(0.596, -0.274, -0.322)), dot(c, float3(0.211, -0.523, 0.312)));
    float2 iq = float2(yiq.y * g.ca - yiq.z * g.sa, yiq.y * g.sa + yiq.z * g.ca);
    c = max(float3(yiq.x + 0.956 * iq.x + 0.621 * iq.y, yiq.x - 0.272 * iq.x - 0.647 * iq.y, yiq.x - 1.106 * iq.x + 1.703 * iq.y), 0.0);
  }
  // (12/11) el tono del natural solo mueve lo que tiene color: gris / blanco (lineas de cal, bordes de linea) quedan como estan
  float mxC = max(c.r, max(c.g, c.b)), mnC = min(c.r, min(c.g, c.b));
  float kS = saturate(((mxC - mnC) / max(mxC, 1e-3) - 0.12) * 5.0);
  if (abs(g.C.y) > 0.001) {
    if (g.natR) {
      float3 rtK = lerp(float3(1.0, 1.0, 1.0), g.rtY, kS);
      float gN = max(c.g, 1e-4);
      float3 cn = c; cn.rb = gN * PESNatMap(c.rb / gN, gRef.rb, rtK.rb);   // (13/11 tanda 2) rt.g = 1: el verde no cambia
      c = max(cn * (dot(c, LW) / max(dot(cn, LW), 1e-5)), 0.0);
    } else {
      float3 gg = float3(0.19, 0.42, 0.10);
      gg *= l / dot(gg, LW);
      c = max(lerp(c, gg, clamp(g.C.y, -1.0, 1.0) * 0.6), 0.0);
    }
  }
  if (abs(g.C.z) > 0.001) { float k = 1.0 + clamp(g.C.z, -0.8, 1.0); c = max((c - 0.18) * k + 0.18, 0.0); }
  if (g.C.w > 0.001) {
    if (g.natR) {
      float3 rtK = lerp(float3(1.0, 1.0, 1.0), g.rtW, kS);
      float gN = max(c.g, 1e-4);
      float3 cn = c; cn.rb = gN * PESNatMap(c.rb / gN, g.natRefW, rtK.rb);   // (13/11 tanda 2) rt.g = 1: el verde no cambia
      c = max(cn * (dot(c, LW) / max(dot(cn, LW), 1e-5)), 0.0);
    } else {
      float3 t = float3(0.78, 1.0, 0.42);
      t *= l / dot(t, LW); c = max(lerp(c, t, clamp(g.C.w, 0.0, 1.0) * 0.85), 0.0);
    }
  }
  // x456: cambia SOLO el tono del verde (el corrimiento que lleva el verde medio al elegido, con la misma claridad de cada color) y solo en
  // lo que es verde: las hojas secas / paja, la tierra del desgaste y el gris / blanco de las lineas quedan como estan
  if (g.pre456) {
    float lP = dot(c, LW);
    float rgP = c.r / max(c.g, 1e-4), bgP = c.b / max(c.g, 1e-4);
    float mxP = max(c.r, max(c.g, c.b)), mnP = min(c.r, min(c.g, c.b));
    float kSP = saturate(((mxP - mnP) / max(mxP, 1e-3) - 0.12) * 5.0);
    float kG = kSP * smoothstep(1.02, 0.80, rgP) * smoothstep(1.10, 0.85, bgP) * step(mnP + 1e-4, c.g);   // verde (no paja, tierra ni gris)
    float3 rtP = lerp(float3(1.0, 1.0, 1.0), clamp(g.tP / g.gCur, 0.25, 4.0), saturate(g.C456.y) * kG);
    rtP.r = min(rtP.r, max(max(g.tP.r, 0.95) * c.g / max(c.r, 1e-4), 1.0));   // (13/11) un verde nunca termina con mas rojo que verde
    rtP.b = min(rtP.b, max(max(g.tP.b, 0.95) * c.g / max(c.b, 1e-4), 1.0));   // ni con mas azul que verde (x112 alto + Esmeralda / Ingles)
    float3 cP = c * rtP; c = max(cP * (lP / max(dot(cP, LW), 1e-5)), 0.0);
  }
}
void PESGrassColorGrade(inout float3 c) { PESGrassColorGradeApply(PESGrassColorGradePrep(), c); }
#endif
