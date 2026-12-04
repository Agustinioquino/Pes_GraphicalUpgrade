// PES21 FX (10/11) - SUBSURFACE SCATTERING REAL, version nueva (Agustin: "crealo como una version totalmente nueva como subsurface
// scattering real"; "no me gusta como detecta a la piel, como se lee con la luz, como la luz le afecta, como las sombras le afectan").
// Pasada 2 de ssss.cpp. Es la dispersion en pantalla de Unreal 5 / Disney (Christensen y Burley 2015; Golubev 2018), escrita de cero:
//
//  1) QUE ES PIEL: la marca del G-buffer Y que no sea pelo pintado en la textura (PesSkinK: barba, bigote, cejas), ni el interior de
//     la boca (mascara con profundidad). El pelo no se difunde ni presta luz.
//  2) LA LUZ VIAJA EN 3D, no en la pantalla: cada muestra se pesa con el perfil de difusion evaluado en la DISTANCIA REAL en
//     milimetros entre los dos puntos de la superficie (posiciones reconstruidas con la profundidad). No hay plano ni tolerancias:
//     lo que esta lejos de verdad (otra parte de la cara detras de un borde, el cuello bajo el menton) recibe poco porque el perfil
//     cae con la distancia; de costado (piel rasante) la luz no se estira de mas.
//  3) CUANTO VIAJA CADA COLOR sale del color de la piel en ese punto (camino libre medio / s(albedo)), canal por canal: piel clara
//     difunde mas, piel oscura menos; el rojo llega ~2 veces mas lejos que el verde y ~4 que el azul.
//  4) LA SOMBRA: lo que se difunde es la luz que llega (irradiancia, con la sombra adentro, sin la textura). El borde de una sombra
//     se ablanda y se enrojece solo, del ancho que da la piel, y los poros y arrugas de la textura quedan nitidos (la composicion
//     multiplica por el albedo despues). El brillo (especular) no pasa por aca.
//  5) ENERGIA: los pesos se normalizan por canal: no aclara ni oscurece, solo mueve la luz.
//  Muestreo: 30 muestras por pixel (10 por canal) repartidas segun el propio perfil (importancia), giradas por pixel y, con x331, por
//  cuadro (el TAA las junta). Fila 95: w on, x ancho (1 = real), y fuerza (1 = real). y100 = lo fino difunde algo mas ancho.

#include "pes_skin5.hlsli"   // (03/12 08uxdh) piel v5 (fila 616)
// perfil de Burley sin constantes: R(r) = (e^(-r/d) + e^(-r/3d)) / (d r)
float3 PesSssR(float r, float3 d) { r = max(r, 1e-3); return (exp(-r / d) + exp(-r / (3.0 * d))) / (d * r); }
float3 PesSssPos(float2 uv, float z) {
  float2 pp = ((uv * float2(2, -2) + float2(-1, 1)) - m_cameraCenterOffset.xy) * m_projectionParam.xy;
  return float3(pp * z, z);
}
static const float kSssX[7] = { 0.1235, 0.4046, 0.7455, 1.1713, 1.7253, 2.4885, 3.6408 };   // (10/11 c) perfil cortado en 4.5 d (83 % de la energia): la cola lejana casi no pesa y sus lecturas dispersas eran lo caro   // (10/11 b) 7 por canal: en el editor la pasada costaba 3.5 ms con 10   // cuantiles del perfil (r / d)

float4 main(float4 pos : SV_Position, float2 uv : TEXCOORD0) : SV_Target0 {
  float4 P = IniParams.Load(int2(95,0));
  float3 c0 = inLight.SampleLevel(sPoint, uv, 0).xyz;
  if (P.w < 0.5 || !IsSkin(uv)) return float4(c0, 1);
  uint mmW2 = 0, mmH2 = 0; inMouth.GetDimensions(mmW2, mmH2);
  if (PesMouthAt(pos.xy, mmW2, mmH2)) return float4(c0, 1);   // el interior de la boca queda como sin SSS (regla de la boca)
  float skin0 = PesSkinK(uv);
  if (skin0 <= 0.0) return float4(c0, 1);
  float z0 = LinZ(uv);
  float2 rb; { uint lw, lh; inLight.GetDimensions(lw, lh); rb = 1.0 / float2(max(lw, 1u), max(lh, 1u)); }
  float pxm = 1.0 / max(2.0 * abs(m_projectionParam.x) * abs(z0) * m_renderBuffer.z, 1e-5);   // pixeles por metro a esta distancia
  // (04/12 08uxdh) aca habia una vista de diagnostico con el ancho en 2.95 o mas (la cara salia VERDE): el deslizador llega a 6 y su
  // texto recomienda 2 a 3, asi que subir el ancho rompia la piel. El diagnostico es z616
  // alcance por canal desde el albedo (mm)
  float widthScale = (P.x > 0 ? P.x : 1.0);
  uint tq = (uint)(inNrm.SampleLevel(sPoint, uv, 0).z * 1023.0 + 0.5);
  float thinK = smoothstep(0.08, 0.70, (float)(tq >> 4) / 63.0);
  widthScale *= lerp(1.0, lerp(0.9, 1.25, thinK), saturate(IniParams.Load(int2(100,0)).y));
  float3 alb = saturate(inAlb.SampleLevel(sPoint, uv, 0).xyz);
  float3 sA = 1.85 - alb + 7.0 * pow(abs(alb - 0.8), 3.0);
  float3 dmm = (dot(alb, 1.0) > 0.012) ? float3(1.66, 1.17, 0.80) / max(sA, 0.5) : float3(1.5, 0.75, 0.40);
  dmm = max(dmm * widthScale, 0.05);
  float mmToPx = 0.001 * pxm;
  float reach = dmm.r * 3.0 * mmToPx;
  float4 P544 = IniParams.Load(int2(544,0));
  bool sssV3 = all(P544 == 0.0) || P544.x > 0.5;
  // (24/11 ru34vc o) v3: arranca antes (media distancia: la cara de la tele ya tiene SSS, antes salia plastica hasta ocupar el doble)
  float reachMin = sssV3 ? 0.4 : 0.6;
  bool v5 = PesSkinV5();
  float nearK5 = PesV5NearK(1.0 / max(pxm, 1e-5));   // (03/12 08uxdh) piel v5: la MISMA medida con la que las pasadas del sol apagan la pre-integrada
  if (v5 && IniParams.Load(int2(616, 0)).z > 0.5) return float4(lerp(float3(0.5, 0, 0), float3(0, 0.5, 0), nearK5) * (0.3 + Lum(c0)), 1);   // diagnostico z616
  if (v5 ? nearK5 <= 0.0 : reach < reachMin) return float4(c0, 1);   // de lejos el disco no llega a un pixel: lo resuelve la piel pre-integrada de las luces
  float nearK = v5 ? nearK5 : smoothstep(reachMin, sssV3 ? 1.2 : 1.6, reach);
  // (24/11 ru34vc o) v3 FUNCIONAMIENTO: donde la luz que llega es pareja alrededor (mejilla al sol, frente a la sombra entera) difundir no
  // cambia nada (los pesos conservan la energia): 4 lecturas al alcance del rojo y, si nada se aparta mas de 2 %, se sale. Las 21 + 6
  // lecturas quedan para los bordes de sombra, los pliegues y los rasgos: la mayor parte de la piel en pantalla no paga el disco.
  // (03/12 08uxdh) piel v5: la salida rapida miraba solo a 1.5 veces el alcance del rojo, pero mas de la mitad del perfil (51 %) queda mas lejos:
  // un pixel a 2-3 alcances de un borde de sombra salia sin difundir y el de al lado si (escalon). Ahora 8 lecturas a 1.2 y 3 alcances,
  // por canal
  if (v5) {
    float dv = 0.0; float3 cm = max(c0, 1e-4);
    // (04/12 08uxdh) ERROR propio del 03/12: con 'e < 4' el anillo de cerca miraba solo media vuelta y el de lejos la otra media (un borde
    // de sombra arriba del pixel a 2 alcances no se veia). Ahora 4 lecturas a 1.2 alcances y 8 a 4.5 (la cola roja llega mas lejos), toda la vuelta
    [unroll] for (int e = 0; e < 12; e++) {
      float a = (e < 4 ? e * 1.5707963 : e * 0.7853982) + 0.3926991;
      float rr = min(dmm.r * (e < 4 ? 1.2 : 4.5) * mmToPx, 160.0);
      float2 uvE = saturate(uv + float2(cos(a), sin(a)) * rr * rb);
      float3 d3 = abs(inLight.SampleLevel(sPoint, uvE, 0).xyz - c0) / cm;
      dv = max(dv, max(d3.r, max(d3.g, d3.b)) * (IsSkin(uvE) ? 1.0 : 0.0));
    }
    if (dv <= 0.02) return float4(c0, 1);
  } else if (sssV3) {
    float l0 = Lum(c0), dv = 0.0; float rr = dmm.r * 1.5 * mmToPx;
    [unroll] for (int e = 0; e < 4; e++) {
      float2 o = float2(e == 0 ? 1 : (e == 1 ? -1 : 0), e == 2 ? 1 : (e == 3 ? -1 : 0)) * rr * rb;
      dv = max(dv, abs(Lum(inLight.SampleLevel(sPoint, saturate(uv + o), 0).xyz) - l0));
    }
    if (dv <= 0.02 * max(l0, 1e-4)) return float4(c0, 1);
  }
  float3 P0 = PesSssPos(uv, z0);
  float rot = 6.2831853 * frac(52.9829189 * frac(dot(pos.xy, float2(0.06711056, 0.00583715))) + (IniParams.Load(int2(331, 0)).x > 0.5 ? frac(m_timeParam.z * 7.31) : 0.0));
  // el pixel del centro: una muestra a la distancia de medio pixel (el perfil diverge en 0)
  float rC = 0.35 / max(mmToPx, 1e-4);
  float3 acc = 0, wsum = 0;
  { float3 pdfC = PesSssR(rC, dmm); float3 wC = PesSssR(rC, dmm) / max(dot(pdfC, 1.0 / 3.0), 1e-9); acc = wC * c0; wsum = wC; }
  // (10/11 c) de muy cerca (camara libre con zoom) el disco pasaba de 200 px y cada lectura caia lejos de la anterior (3.5 ms):
  // el disco no pasa de 110 px (a zoom 0.26 queda del tamano real); mas cerca que eso se encoge todo junto (misma forma)
  float capS = min(1.0, 110.0 / max(3.6408 * dmm.r * mmToPx, 1e-4));
  [unroll] for (int i = 0; i < 21; i++) {
    int ch = i % 3;
    float dch = ch == 0 ? dmm.r : (ch == 1 ? dmm.g : dmm.b);
    float rmm = kSssX[i / 3] * dch * capS;
    float a = rot + i * 2.3999632;
    float2 uvS = uv + float2(cos(a), sin(a)) * (rmm * mmToPx) * rb;
    if (any(uvS < 0.0) || any(uvS > 1.0) || !IsSkin(uvS)) continue;
    float skS = PesSkinK(uvS);
    if (skS <= 0.0) continue;
    float dRaw = inDepth.SampleLevel(sPoint, uvS, 0).x;   // una sola lectura de profundidad: posicion y prueba de boca visible
    if (mmW2 > 0) { float mz = inMouth.Load(int3(min((uint2)(uvS / rb), uint2(mmW2 - 1, mmH2 - 1)), 0)); if (mz > 0.0 && abs(mz - dRaw) <= 1e-6 + 2e-4 * abs(dRaw)) continue; }
    float3 Ps = PesSssPos(uvS, m_projectionParam.z / (dRaw - m_projectionParam.w));
    float r3 = max(length(Ps - P0) * 1000.0, rmm);          // distancia real entre los dos puntos de la piel, mm
    float pdf = dot(PesSssR(rmm / capS, dmm), 1.0 / 3.0);          // con que densidad se eligio este punto (mezcla de los tres canales)
    // (30/11 sg9jj5) de muy cerca (capS < 1) el disco se encoge entero: el peso va con la distancia real en la misma escala que el
    // muestreo (r3 / capS). Antes se pesaba con r3 sin escalar: el centro pesaba de mas y en los primeros planos la piel casi no difundia
    float3 w = PesSssR(r3 / capS, dmm) / max(pdf, 1e-9) * skS;
    acc += w * inLight.SampleLevel(sPoint, uvS, 0).xyz;
    wsum += w;
  }
  float3 sss = acc / max(wsum, 1e-6);
  // (04/12 08uxdh, Agustin: "el sss se ve pobre") LA COLA DEL PERFIL. El disco de arriba corta el perfil en 4.5 d (83 % de la energia) y al
  // normalizar devuelve el 17 % que falta al mismo lugar: la luz roja no pasaba de ~4.5 mm y en sus fotos prender / apagar el SSS casi no
  // cambiaba la cara. Ese 17 % es justo el rojo que viaja lejos (hasta ~1.2 cm, la distancia visible que da Epic para piel clara) y el que
  // entibia las sombras pegadas a la luz. Cinco lecturas mas, solo para el rojo, en los cuantiles 0.85 a 0.98 del mismo perfil de Burley
  // (r / d = 3 ln(0.75 / (1 - q))), cada una con la masa de su tramo; la energia se conserva (lo que no cae en piel queda en el lugar).
  if (v5) {
    static const float kTx[5] = { 4.83, 5.76, 7.11, 8.79, 10.87 };
    static const float kTm[5] = { 0.04, 0.04, 0.04, 0.02, 0.02 };
    float aT = 0.0, wT = 0.0;
    [unroll] for (int j = 0; j < 5; j++) {
      float rmm = min(kTx[j] * dmm.r * capS, 220.0 / max(mmToPx, 1e-4));
      float a = rot + 1.0471976 + j * 2.3999632;
      float2 uvS = uv + float2(cos(a), sin(a)) * (rmm * mmToPx) * rb;
      if (any(uvS < 0.0) || any(uvS > 1.0) || !IsSkin(uvS)) continue;
      float skS = PesSkinK(uvS); if (skS <= 0.0) continue;
      float dRaw = inDepth.SampleLevel(sPoint, uvS, 0).x;
      if (mmW2 > 0) { float mz = inMouth.Load(int3(min((uint2)(uvS / rb), uint2(mmW2 - 1, mmH2 - 1)), 0)); if (mz > 0.0 && abs(mz - dRaw) <= 1e-6 + 2e-4 * abs(dRaw)) continue; }
      float3 Ps = PesSssPos(uvS, m_projectionParam.z / (dRaw - m_projectionParam.w));
      float r3 = max(length(Ps - P0) * 1000.0, rmm);
      float g = PesSssR(r3 / capS, dmm.rrr).x / max(PesSssR(rmm / capS, dmm.rrr).x, 1e-9) * skS * kTm[j];   // distancia real contra la del disco: <= 1
      aT += g * inLight.SampleLevel(sPoint, uvS, 0).r; wT += g;
    }
    sss.r = (0.83 * sss.r + aT) / (0.83 + wT);
  }
  // (24/11 ru34vc o) v3 VISUAL: SEGUNDA CAPA, la dermis profunda (d'Eon y Luebke 2007: la piel son varias capas; la profunda, con
  // sangre, solo devuelve rojo y lo lleva ~3 veces mas lejos). Seis lecturas mas, solo para el rojo, con el perfil a 3 veces el alcance:
  // un resplandor rojo suave alrededor de los bordes de sombra (nariz sobre la mejilla, menton sobre el cuello) y en las orejas, que la
  // capa de arriba sola no da. Pesa 22 % del rojo (z544, 0.22); el verde y el azul no cambian.
  if (sssV3 && !v5) {   // (03/12 08uxdh) piel v5: sin la capa roja extra (la dispersion de Burley por canal ya lleva el rojo mas lejos)
    float deepK = (P544.z > 0.0 ? saturate(P544.z) : 0.15);   // (24/11 q) 0.22 -> 0.15
    float dR = dmm.r * 2.0 * capS;   // (24/11 q) 3 -> 2 veces: la capa profunda no arrastra la sombra de la nariz al labio
    float aR = 0.0, wR = 0.0;
    { float wc = PesSssR(rC, dR.xxx).x; aR = wc * c0.r; wR = wc; }
    [unroll] for (int j = 0; j < 6; j++) {
      float rmm = kSssX[j] * dR;
      float a = rot + 1.0471976 + j * 2.3999632;
      float2 uvS = uv + float2(cos(a), sin(a)) * (rmm * mmToPx) * rb;
      if (any(uvS < 0.0) || any(uvS > 1.0) || !IsSkin(uvS)) continue;
      float skS = PesSkinK(uvS); if (skS <= 0.0) continue;
      float dRaw = inDepth.SampleLevel(sPoint, uvS, 0).x;
      if (mmW2 > 0) { float mz = inMouth.Load(int3(min((uint2)(uvS / rb), uint2(mmW2 - 1, mmH2 - 1)), 0)); if (mz > 0.0 && abs(mz - dRaw) <= 1e-6 + 2e-4 * abs(dRaw)) continue; }
      float3 Ps = PesSssPos(uvS, m_projectionParam.z / (dRaw - m_projectionParam.w));
      float r3 = max(length(Ps - P0) * 1000.0, rmm);
      float w = PesSssR(r3, dR.xxx).x / max(PesSssR(rmm, dR.xxx).x, 1e-9) * skS;
      aR += w * inLight.SampleLevel(sPoint, uvS, 0).r; wR += w;
    }
    sss.r = lerp(sss.r, aR / max(wR, 1e-6), deepK * saturate(wR / max(wR + 1e-3, 1e-6)));
  }
  // (24/11 ru34vc m) 544 PIEL v3. Agustin 05:53: "mejora el sss y el trabajo de las sombras de la cara, un 200%". Con y95 < 1 quedaba
  // mezclada la luz sin difundir (borde de sombra nitido y gris encima del difuso): con v3 la dispersion va ENTERA, como la piel real
  // (los pesos ya conservan la energia: no aclara ni oscurece, solo mueve la luz). y95 vale solo con v3 apagada. Fila sin cargar = v3 on
  float k = ((sssV3 || v5) ? 1.0 : saturate(P.y)) * nearK * skin0;
  float3 o = lerp(c0, sss, k);
  if (any(isnan(o)) || any(isinf(o))) o = c0;
  return float4(o, 1);
}
