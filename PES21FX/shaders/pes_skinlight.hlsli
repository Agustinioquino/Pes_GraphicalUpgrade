// PES21 FX (03/11) - modelo de piel compacto para las pasadas del sol que no tienen el bloque completo de las 7 grandes
// (a748 / b8a2 / d514 / de64 / e9c1 / 1f62 / 230d): d0e9d81c (sol sin sombra: el editor la usa para las caras y en el partido
// cubre una parte de la escena) y 7dbbc922 (sol con mascara de pantalla + nubes). Sin esto, en esas pasadas la piel salia con la
// luz del material comun del juego (borde duro, brillo de cera, sin contraluz): la cara se veia distinta segun el modo.
// Mismas formulas y filas que las 7 grandes (3, 5, 34, 76, 95, 103), sin lo que necesita el shadow map (grosor real, penumbra).
// Agustin (03/11): "la piel en general en todos los menus y modos".
#ifndef PES_SKINLIGHT_HLSLI
#define PES_SKINLIGHT_HLSLI

float3 PesSkSoftTerm(float nl, float3 w) {
  w = max(w, 1e-3);
  float3 x = nl.xxx;
  float3 s = (x + w) * (x + w) / (4.0 * w);
  return x >= w ? x : (x > -w ? s : 0.0);
}

// piel del G-buffer: material 0, translucidez > 0 y la marca 250/255 (o2.z de la cara / el cuerpo)
bool PesSkIsSkin(int matType, float trans, float skinTag) {
  bool on = IniParams.Load(int2(95,0)).w > 0.5 || IniParams.Load(int2(3,0)).z > 0.5;
  return on && matType == 0 && trans > 0.004 && abs(skinTag - 0.98039) < 0.003;
}

// difusa: terminador suave por canal (el rojo entra un poco mas en la sombra); con la SSSS (w95) el borde queda angosto porque
// la difusion de verdad la hace esa pasada en milimetros
// zView = distancia en metros: de cerca la SSSS resuelve la difusion (borde angosto); de lejos (menos de un pixel de SSSS) queda
// la piel pre-integrada entera, como en las 7 grandes
// curvatura en pantalla (cuanto gira la normal por metro), igual que pesCurv de las 7 grandes: radio de 2 cm = 1, frente = 0.2.
// Usa derivadas: llamarla FUERA de los if (flujo uniforme)
float PesSkCurv(float3 n, float zView) {
  float mpp = max(abs(zView) * abs(g_psScene.m_projectionParam.x) * 2.0 / max(g_psScene.m_viewportSize.x, 1.0), 1e-6);
  return saturate(length(fwidth(n)) / mpp * 0.02);
}

// curv: PesSkCurv; con la fila 62 (x on, w fuerza) la difusion sigue la curvatura real (Penner 2011): mas en nariz, orejas y
// labios, menos en frente y mejillas. Es lo que le queda a la piel de lejos, donde la SSSS no llega a un pixel
float3 PesSkDiffuse(float rawNdotL, float trans, float transFloor, float zView, float curv) {
  bool uni = IniParams.Load(int2(95,0)).w > 0.5;
  float4 P3 = IniParams.Load(int2(3,0));
  float wd = uni ? 1.5 : (P3.x > 0 ? P3.x : 1.0);
  float3 w = PesSkScatT(trans) * wd * float3(1.0, 0.6, 0.45);   // (09/12 wn91iz) fila 618: piso de piel (el cuerpo difunde como la cara)
  { float4 Q62 = IniParams.Load(int2(62,0)); if (Q62.x > 0.5 && Q62.w > 0.0) w *= lerp(1.0, 0.45 + 1.4 * curv, saturate(Q62.w)); }
  w = min(w * 0.12, float3(0.22, 0.11, 0.07));
  if (uni) {
    float mpp = max(abs(zView) * abs(g_psScene.m_projectionParam.x) * 2.0 / max(g_psScene.m_viewportSize.x, 1.0), 1e-6);
    float rPx = 0.006 * max(IniParams.Load(int2(95,0)).x, 0.3) / mpp;
    w *= PesSkinV5() ? 1.0 - PesV5NearK(mpp) : 1.0 - 0.85 * saturate((rPx - 1.0) / 5.0);   // (03/12 08uxdh) piel v5: la misma medida que la pasada de Burley
  }
  float3 d = saturate(PesSkSoftTerm(rawNdotL, w));
  return max(d, min(transFloor, 0.03).xxx);
}

// contraluz direccional (orejas, aletas de la nariz, labios con el sol detras); sin shadow map
float3 PesSkTrans(float3 n, float3 V, float3 L, float trans) {
  float4 P5 = IniParams.Load(int2(5,0)), P34 = IniParams.Load(int2(34,0)), P76 = IniParams.Load(int2(76,0));
  float sssV2 = P76.x > 0.0 ? P76.x : 1.0;
  float3 Lt = normalize(L + n * 0.3);
  float thin = saturate(trans * 1.6);
  if (P34.w > 0.5) {
    float fwd = pow(saturate(dot(V, -Lt)), 4.0);
    float back = saturate(dot(-n, L));
    float3 sigT = float3(1.0, 3.6, 6.5) * (P34.y > 0 ? P34.y : 1.0);
    float3 Tr = exp(-(1.15 - thin) * sigT) * thin;
    float thinGate = lerp(smoothstep(0.45, 0.85, thin), 1.0, PesSkinV5() ? 0.0 : saturate(P76.y));   // (04/12 08uxdh) piel v5: la piel gruesa no deja pasar luz (sin el naranja de y76)
    return PESTransColor(Tr * fwd * (0.6 + 0.4 * back) * thinGate * P5.x * 1.6 * sssV2, P34.z);
  }
  float3 tO = thin * smoothstep(0.45, 0.85, thin) * pow(saturate(dot(V, -Lt)), 3.0) * float3(1.0, 0.24, 0.10) * P5.x;
  return PESTransColor(tO, P34.z);
}

// (04/12 08uxdh) la misma con el grosor MEDIDO en el atlas: con la piel v5 el grosor manda (PesV5TransDens / Thick / BackLo en pes_skin5.hlsli)
float3 PesSkTransThickM(float thickM, float3 n, float3 L, float rawNdotL, float trans) {
  float4 P64 = IniParams.Load(int2(64, 0));
  float thin = saturate(trans * 1.6);
  float dens = PesV5TransDens(P64.w > 0 ? P64.w : 30.0, thin);
  float3 Tt = PESTransColor(PESSkinTransmittance(PesV5TransThick(thickM, dot(L, -n)) * dens), IniParams.Load(int2(34, 0)).z);
  float backL = smoothstep(PesV5BackLo((all(IniParams.Load(int2(544,0)) == 0.0) || IniParams.Load(int2(544,0)).x > 0.5) ? -0.30 : 0.0), 0.35, dot(L, -n)) * (1.0 - saturate(rawNdotL * 3.0)) * lerp((all(IniParams.Load(int2(544,0)) == 0.0) || IniParams.Load(int2(544,0)).x > 0.5) ? 0.0 : 0.35, 1.0, smoothstep(0.25, 0.75, PesV5ThinT(thin, thickM))) * PesV5TransZone(PesV5ThinT(thin, thickM));   // (06/12) v5: sin contraluz en lo poco fino (parpados, labios)
  return Tt * backL * PesV3Trans(P64.z) * 0.8;   // (24/11 ru34vc p) 544 v3: contraluz real
}
// (04/11 b) contraluz por GROSOR (la de las 5 grandes del sol): densidad del mapa de SSS, perfil de Jimenez, color z34, y solo la
// piel de espaldas a la luz. Con el grosor del atlas (7dbbc) o el estimado por la forma (PesSkThickCurv, sin atlas)
float3 PesSkTransThick(float thickM, float3 n, float3 L, float rawNdotL, float trans) {
  // (06/12 08uxdh, Agustin: "que se apliquen a los rostros de manera correcta y dependiendo los tipos de escenas") con la piel v5 los
  // focos de noche (9ce9 / d503 / d0e9) y el grosor estimado por la forma usaban todavia la densidad vieja (w64 x (1.25 - fino) = 7.5 por
  // metro en lo fino: 2 cm de carne dejaban pasar el 70 % del rojo), la que el 04/12 se saco del sol por las manchas naranjas. Ahora
  // de noche vale lo mismo que de dia: el grosor manda, sin contraluz en parpados y labios
  if (PesSkinV5()) return PesSkTransThickM(thickM, n, L, rawNdotL, trans);
  float4 P64 = IniParams.Load(int2(64, 0));
  float thin = saturate(trans * 1.6);
  float dens = (P64.w > 0 ? P64.w : 30.0) * (1.25 - thin);
  float3 Tt = PESTransColor(PESSkinTransmittance(thickM * dens), IniParams.Load(int2(34, 0)).z);
  float backL = smoothstep((all(IniParams.Load(int2(544,0)) == 0.0) || IniParams.Load(int2(544,0)).x > 0.5) ? -0.30 : 0.0, 0.35, dot(L, -n)) * (1.0 - saturate(rawNdotL * 3.0)) * lerp((all(IniParams.Load(int2(544,0)) == 0.0) || IniParams.Load(int2(544,0)).x > 0.5) ? 0.0 : 0.35, 1.0, smoothstep(0.25, 0.75, PesV5ThinT(thin, thickM))) * PesV5TransZone(PesV5ThinT(thin, thickM));   // (06/12) v5: sin contraluz en lo poco fino (parpados, labios)
  return Tt * backL * PesV3Trans(P64.z) * 0.8;   // (24/11 ru34vc p) 544 v3: contraluz real
}

// (04/11 entrecejo) curvatura CONVEXA para el grosor de la contraluz: Agustin vio una linea dura del entrecejo por la nariz, en el
// editor y en el partido, con la luz de atras. PesSkCurv no tiene signo y el pliegue entre la nariz y la mejilla (concavo) contaba
// como piel fina igual que el borde de la oreja. Aca solo cuenta donde las normales se abren (dn . dP > 0). P = posicion en la vista
// en el mismo espacio que n. Usa derivadas: llamarla FUERA de los if
float PesSkCurvConvex(float3 n, float3 P) {
  float3 dPx = ddx(P), dPy = ddy(P);
  float num = dot(ddx(n), dPx) + dot(ddy(n), dPy);
  float den = dot(dPx, dPx) + dot(dPy, dPy);
  return saturate(0.02 * max(num, 0.0) / max(den, 1e-12));
}

// (04/11 b) grosor ESTIMADO por la forma donde no hay atlas (editor / sin pasada de sombras / jugadores lejanos): el radio de
// curvatura (curv 1 = 2 cm) da el ancho del tejido que cruza la luz (oreja, aleta de la nariz, dedos: finos; frente, mejilla:
// gruesos) y el mapa de SSS del juego lo afina donde la piel es delgada. Metros
float PesSkThickCurv(float trans, float curv) {
  float thin = saturate(trans * 1.6);
  float r = 0.02 / max(curv, 0.15);
  return clamp(r * lerp(1.2, 0.35, smoothstep(0.45, 0.9, thin)), 0.004, 0.08);
}

// brillo: el del juego escalado (w3), con el color del sol y el Fresnel de piel (fila 103), mas el lobulo fino GGX por zona (y5, w5)
float3 PesSkSpec(float3 specGame, float3 n, float3 V, float3 L, float roughG, float specInt, float3 lightC, float shadow) {
  float4 P3 = IniParams.Load(int2(3,0)), P5 = IniParams.Load(int2(5,0)), Q103 = IniParams.Load(int2(103,0));
  float3 r1 = specGame * (P3.w > 0 ? P3.w : 1.0);
  if (Q103.w > 0.5) {
    float rim = pow(1.0 - saturate(dot(n, V)), 4.0);
    float3 sunN = PESSunColor(); float sl = max(dot(sunN, float3(0.3, 0.59, 0.11)), 1e-4); sunN /= sl;
    float lumS = dot(r1, float3(0.3, 0.59, 0.11));
    r1 = lerp(r1, lumS * sunN, saturate(Q103.x));
    r1 *= lerp(1.0, lerp(0.55, 1.7, rim), PesSkinV5() ? 0.0 : saturate(Q103.y)) * (Q103.z > 0 ? Q103.z : 1.0);
  }
  float3 H = normalize(L + V);
  float nl = saturate(dot(n, L));
  // (04/12 08uxdh) piel v5: doble lobulo sobre el brillo del juego, igual que en las pasadas del sol (sin el lobulo fino sumado). Si la pasada no
  // trae brillo del juego (specGame 0) queda el lobulo fino de antes, si no la piel se quedaria sin brillo
  if (PesSkinV5() && any(specGame > 0.0)) { float aG = max(roughG, 0.02); return r1 * PesV5DualRatio(saturate(dot(n, H)), nl, saturate(dot(n, V)), aG * aG) + PesV5Coat(n, V, H, nl, aG * aG) * lightC * shadow; }   // (08/12) + capa de sebo
  float rS = PESSkinSharpRough(roughG, P5.w); float a2 = rS * rS; float a4 = a2 * a2;
  float nh = saturate(dot(n, H));
  float dd = nh * nh * (a4 - 1) + 1;
  float D = a4 / (3.14159 * dd * dd);
  float F = 0.028 + 0.972 * pow(1 - saturate(dot(V, H)), 5);
  // (12/11) piel v2 (w124): visibilidad de Smith correlacionada (Heitz 2014, la de UE5) en vez del 0.25 fijo. De frente da lo mismo
  // (nl = nv = 1 -> 0.25); con la luz o la camara rasantes el lobulo fino crece como en la piel real (borde de la cara, sol bajo)
  // en lugar de apagarse con N.L. Tope 1.0 para que un pixel casi de canto no explote
  float vis = PESSkinVis(nl, saturate(dot(n, V)), a4);   // (12/11) Smith con piel v2, 0.25 sin ella (pes_common)
  r1 += D * F * nl * vis * P5.y * lightC * shadow * PESSkinSharpOcc(specInt, P5.w);
  return r1;
}
#ifdef PES_SK_FACESHADOW   // el archivo declara pesMouthMask (t43) y g_DepthTexture antes de incluir
// (10/11) SOMBRA FINA DE CADA FOCO SOBRE LA CARA. Agustin: "todas las luces deberian afectar al sss y las sombras faciales",
// "asi tambien como sombras del estadio o de demas objetos". Los focos (luces de estudio del editor, focos del partido) no
// proyectaban ninguna sombra propia sobre la piel: la nariz no sombreaba la mejilla, ni el pelo la frente, ni el menton el cuello.
// Trazado corto en pantalla desde la piel hacia la luz (como las sombras de contacto del sol, fila 52: w on, x fuerza, y largo,
// z suavidad), con el grosor de los rasgos de una cara. La sombra queda en la luz difusa que despues difunde la SSSS (borde
// difuminado y rojizo). PesSkUvMap usa derivadas: llamarla FUERA de los if
// REGLA de la boca: el interior de la boca no cambia. Sin la mascara de la DLL (t43 vacio) o donde marca boca, no hay sombra nueva
float4 PesSkUvMap(float4 clipP, float4 uvP) {
  float2 sC = clipP.xy / clipP.w, uvC = uvP.xy / uvP.w;
  float2 dS = float2(ddx(sC.x), ddy(sC.y)), dU = float2(ddx(uvC.x), ddy(uvC.y));
  dS = (abs(dS) < 1e-9) ? 1e-9 : dS;
  float2 Am = dU / dS;
  return float4(Am, uvC - Am * sC);
}
// boca visible (o sin mascara de la DLL): ahi todo queda como antes (regla de la boca)
bool PesSkMouthPx(float2 pos) {
  uint mmW = 0, mmH = 0; pesMouthMask.GetDimensions(mmW, mmH);
  if (mmW == 0) return true;
  uint2 mmP = min((uint2)pos, uint2(mmW - 1, mmH - 1));
  float mmZ = pesMouthMask.Load(int3(mmP, 0)), mmD = g_DepthTexture.Load(int3(mmP, 0)).x;
  return mmZ > 0.0 && abs(mmZ - mmD) <= 1e-6 + 2e-4 * abs(mmD);
}
// (12/11) PLANO DEL RECEPTOR para los trazados cortos de abajo (Agustin: "vibran los dientes", "manchas raras en la piel, a
// ciertas distancias peor"). El trazado comparaba cada paso solo contra la profundidad del pixel de partida: en las superficies que
// se ven de costado (paladar, lengua, muelas, mejilla de perfil a media distancia) la propia superficie, unos pixeles mas alla, ya
// queda "delante" del rayo y se tapaba a si misma (acne). Ese grano cambia con el corrimiento del TAA en cada cuadro: dientes que
// vibran y manchas que aparecen segun la distancia. Ahora un oclusor tiene que estar ademas delante del PLANO de la superficie del
// pixel (pendiente medida en la profundidad con la diferencia mas chica de cada lado, asi un borde no la arruina). Lo que tapa de
// verdad (labio, nariz, menton, diente de adelante) esta centimetros delante del plano y sigue sombreando.
// Devuelve dz/dsC (metros por unidad de pantalla -1..1) en x e y. Sin derivadas: se puede llamar dentro de los if
float PesSkLinZ(float2 uv) { return g_psScene.m_projectionParam.z / (g_DepthTexture.SampleLevel(g_samplerPoint_Wrap_s, uv, 0).x - g_psScene.m_projectionParam.w); }
float2 PesSkZSlope(float4 AB, float2 sC, float zC) {
  float2 st = 2.0 / max(g_psScene.m_viewportSize.xy, 1.0);   // un pixel en coordenadas de pantalla
  float2 uv0 = AB.xy * sC + AB.zw, du = float2(AB.x * st.x, 0.0), dv = float2(0.0, AB.y * st.y);
  float gxp = PesSkLinZ(uv0 + du) - zC, gxm = zC - PesSkLinZ(uv0 - du);
  float gyp = PesSkLinZ(uv0 + dv) - zC, gym = zC - PesSkLinZ(uv0 - dv);
  float2 g = float2(abs(gxp) < abs(gxm) ? gxp : gxm, abs(gyp) < abs(gym) ? gyp : gym);
  return clamp(g, -0.05, 0.05) / st;   // tope 5 cm por pixel (cielo / fondo del editor)
}
// (10/11 e) SOMBRA DE CADA LUZ DENTRO DE LA BOCA. Agustin: "el problema es las sombras del interior de la boca, la oclusion, que
// brilla mucho la parte de adentro, asi como la lengua y los dientes". Los focos (26 a 76 en el editor) y el sol sin shadow map
// iluminaban el interior de la boca, la lengua y los dientes como si no hubiera labios: luz directa y brillo enteros en el fondo.
// La luz solo entra por la abertura: desde cada pixel de la boca VISIBLE (mascara de la DLL) se traza hacia la luz en el buffer
// de profundidad; si un labio, la mejilla o un diente de adelante queda en el camino, ese pixel no recibe esa luz. Con la luz
// del lado de la camara el rayo sale por la abertura y la boca se ilumina; desde arriba el labio de arriba sombrea los dientes.
// w388 (profundidad dentro de la boca) = fuerza; 0 = como antes. Multiplica la difusa y el brillo de esa luz
float PesSkMouthShadow(float4 AB, float4 clipP, float2 pos, float zC, float3 L) {
  float K = saturate(IniParams.Load(int2(388, 0)).w);
  if (K <= 0.0) return 1.0;
  uint mmW = 0, mmH = 0; pesMouthMask.GetDimensions(mmW, mmH);
  if (mmW == 0) return 1.0;
  uint2 mmP = min((uint2)pos, uint2(mmW - 1, mmH - 1));
  float mmZ = pesMouthMask.Load(int3(mmP, 0)), mmD = g_DepthTexture.Load(int3(mmP, 0)).x;
  if (!(mmZ > 0.0 && abs(mmZ - mmD) <= 1e-6 + 2e-4 * abs(mmD))) return 1.0;   // solo la boca visible
  float zSgn = zC < 0.0 ? -1.0 : 1.0, zA = abs(zC);
  if (zA < 0.05 || zA > 8.0) return 1.0;
  float2 sC = clipP.xy / clipP.w;
  float3 Pv = float3((sC - g_psScene.m_cameraCenterOffset.xy) * g_psScene.m_projectionParam.xy * zC, zC);
  float3 Lc = normalize(L);
  float2 px = (sC * 0.5 + 0.5) * g_psScene.m_viewportSize.xy;
  float ign = frac(52.9829189 * frac(dot(px, float2(0.06711056, 0.00583715))));
  float3 Q = Pv + Lc * (0.0015 + 0.0006 * zA);
  float2 gS = 0.0; bool gSok = false;   // (12/11) plano del receptor: se lee recien con el primer candidato a sombra (casi nunca)
  float occ = 0.0;
  [loop] for (int mi = 0; mi < 8; mi++) {
    float t = (mi + ign) / 8.0 * 0.045;                    // 4.5 cm: de la garganta a los labios
    float3 R = Q + Lc * t;
    float RzA = R.z * zSgn;
    if (RzA < 0.05) break;
    float2 uv = AB.xy * (R.xy / (R.z * g_psScene.m_projectionParam.xy) + g_psScene.m_cameraCenterOffset.xy) + AB.zw;
    if (any(uv < 0.0) || any(uv > 1.0)) break;
    float zS = g_psScene.m_projectionParam.z / (g_DepthTexture.SampleLevel(g_samplerPoint_Wrap_s, uv, 0).x - g_psScene.m_projectionParam.w);
    float dz = (R.z - zS) * zSgn;
    if (dz > 0.0012 + 0.0004 * RzA && dz < 0.03 + 0.5 * t && (zC - zS) * zSgn > 0.002) {
      if (!gSok) { gS = PesSkZSlope(AB, sC, zC); gSok = true; }
      float zP = zC + dot(gS, R.xy / (R.z * g_psScene.m_projectionParam.xy) + g_psScene.m_cameraCenterOffset.xy - sC);
      if ((zP - zS) * zSgn > 0.0015 + 0.0005 * RzA + 0.1 * t) { occ = saturate(dz / 0.004); break; }
    }
  }
  return 1.0 - 0.85 * K * occ * saturate((8.0 - zA) / 3.0);
}
// (10/11 d) CONTRALUZ DE COSTADO EN LOS FOCOS. PesSkTrans solo se ve con la luz casi detras de la cabeza mirando a la camara; con
// un foco de costado la oreja, la aleta de la nariz y los dedos quedaban opacos. Se suma la contraluz por GROSOR de las pasadas
// del sol (PesSkTransThick con el grosor estimado por la forma, fila 64: x on, z fuerza, w densidad), que no depende de donde
// esta la camara: la luz cruza la piel fina que le da la espalda. curvT = PesSkCurvConvex (fuera de los if)
float3 PesSkTransAll(float3 n, float3 V, float3 L, float nl, float trans, float curvT, float2 pos) {
  float3 t = PesSkTrans(n, V, L, trans);
  float4 P64 = IniParams.Load(int2(64, 0));
  if (P64.x > 0.5 && P64.z > 0.0 && !PesSkMouthPx(pos)) t = max(t, PesSkTransThick(PesSkThickCurv(trans, curvT), n, L, nl, trans));
  return t;
}
// (13/11, micro sombras v4, Agustin: "tiene que ser reactivo") MICRO SOMBRA DE CADA FOCO SOBRE LA PIEL: la misma sombra de relieve
// con direccion de pes_microsh.hlsli (619b / f807, el sol), pero hacia ESTE foco: los focos del estadio de noche y las luces del
// editor tambien dejan su sombra chica del lado contrario en poros y arrugas, y cada foco la suya. Version liviana (hay hasta 76
// focos por cuadro): 5 pasos, la forma lisa sale del promedio de las normales del propio camino, sin ruido (estable sin TAA).
// Fila 88 (x fuerza, y on, w largo, z suavidad). Nada en la boca (regla). Necesita g_NormalTexture (t0) declarada antes
float3 PesSkDecN(float2 uv) {
  float4 nb = g_NormalTexture.SampleLevel(g_samplerPoint_Wrap_s, uv, 0);
  uint3 q = (uint3)(float3(1023, 1023, 3) * nb.xyw);
  float2 e = float2((q.x << 1) | (q.z >> 1), (q.y << 1) | (q.z & 1)) * 0.00097703957 - 1;
  float3 n = float3(e.xy, 1 - abs(e.x) - abs(e.y));
  if (n.z < 0) n.xy = (1 - abs(e.yx)) * (e.xy >= 0 ? 1 : -1);
  n = normalize(n); n.z = -n.z;
  return n;
}
float PesSkMicroShadow(float4 AB, float4 clipP, float2 pos, float zC, float3 L, float nl, float3 lightC) {
  float4 MS = IniParams.Load(int2(88,0));
  float zSgn = zC < 0.0 ? -1.0 : 1.0, zA = abs(zC);
  if (MS.y < 0.5 || MS.x <= 0.0 || nl < 0.03 || zA < 0.1 || PesDetDist(zA, g_psScene.m_projectionParam.y) > 6.0 || dot(lightC, 0.3333.xxx) * nl < 0.01) return 1.0;   // (08/12) 570
  if (PesSkMouthPx(pos)) return 1.0;
  float pxm = g_psScene.m_viewportSize.x / max(2.0 * abs(g_psScene.m_projectionParam.x) * zA, 1e-5);   // pixeles por metro
  float rBase = 0.006 * (MS.w > 0.001 ? clamp(MS.w, 0.25, 4.0) : 1.0);
  float R = max(rBase, 5.0 / pxm);
  float farK = saturate((3.0 * PesDetMul() * rBase - R) / (1.5 * PesDetMul() * rBase) + 1.0);   // (08/12) 570: hasta 3 x 570 largos
  if (farK < 0.01) return 1.0;
  float2 sC = clipP.xy / clipP.w;
  float3 P0 = float3((sC - g_psScene.m_cameraCenterOffset.xy) * g_psScene.m_projectionParam.xy * zC, zC);
  float3 Lc = normalize(L);
  float3 n0 = PesSkDecN(AB.xy * sC + AB.zw);
  // direccion hacia la luz apoyada en la superficie (primera pasada con la normal del pixel; la forma lisa se afina abajo)
  float3 e0 = Lc - n0 * dot(n0, Lc);
  if (dot(e0, e0) < 0.004) return 1.0;
  e0 = normalize(e0);
  float3 nS[5]; float3 nSum = n0; int cnt = 0;
  [unroll] for (int i = 0; i < 5; i++) {
    float t = R * (i + 0.65) * 0.2;
    float3 Q = P0 + e0 * t;
    float2 uv = AB.xy * (Q.xy / (Q.z * g_psScene.m_projectionParam.xy) + g_psScene.m_cameraCenterOffset.xy) + AB.zw;
    bool ok = Q.z * zSgn > 0.06 && !any(uv < 0.0) && !any(uv > 1.0) && cnt == i;
    if (ok) { float zS = PesSkLinZ(uv); ok = abs(zS - Q.z) < 0.6 * R + 0.002; }   // borde de la cara u otra superficie: hasta ahi
    nS[i] = n0;
    if (ok) { nS[i] = PesSkDecN(uv); nSum += nS[i]; cnt++; }
  }
  if (cnt < 2) return 1.0;
  float3 Ns = normalize(nSum);
  float nsl = dot(Ns, Lc);
  if (nsl <= 0.02) return 1.0;
  float3 Lp = Lc - Ns * nsl; float lpl = length(Lp);
  if (lpl < 0.06) return 1.0;
  float3 e = Lp / lpl; float tanE = nsl / lpl;
  float sPrev = clamp(-dot(n0, e) / max(dot(n0, Ns), 0.25), -3.0, 3.0), h = 0.0, tPrev = 0.0, worst = -1.0;
  [unroll] for (int j = 0; j < 5; j++) {
    if (j < cnt) {
      float t = R * (j + 0.65) * 0.2;
      float sl = clamp(-dot(nS[j], e) / max(dot(nS[j], Ns), 0.25), -3.0, 3.0);
      h += 0.5 * (sl + sPrev) * (t - tPrev);
      worst = max(worst, h / t - tanE);
      sPrev = sl; tPrev = t;
    }
  }
  float soft = MS.z > 0.001 ? clamp(MS.z, 0.25, 3.0) : 1.0;
  float vis = 1.0 - smoothstep(0.0, 0.30 * soft, worst);
  return lerp(1.0, lerp(0.5, 1.0, vis), saturate(MS.x) * farK * smoothstep(0.03, 0.2, nl));
}
float PesSkFaceShadow0(float4 AB, float4 clipP, float2 pos, float zC, float3 L, float nl, float3 lightC);
float PesSkFaceShadow(float4 AB, float4 clipP, float2 pos, float zC, float3 L, float nl, float3 lightC) {
#ifdef PES_SK_NO_MICRO   // pasadas del sol (7dbbc / d0e9): la micro sombra del sol ya la pone la composicion (619b / f807), no dos veces
  return PesSkFaceShadow0(AB, clipP, pos, zC, L, nl, lightC);
#else
  return PesSkFaceShadow0(AB, clipP, pos, zC, L, nl, lightC) * PesSkMicroShadow(AB, clipP, pos, zC, L, nl, lightC);
#endif
}
float PesSkFaceShadow0(float4 AB, float4 clipP, float2 pos, float zC, float3 L, float nl, float3 lightC) {
  float4 CS = IniParams.Load(int2(52,0));
  float zSgn = zC < 0.0 ? -1.0 : 1.0, zA = abs(zC);
  // solo donde hay luz que quitar (con 26 a 48 focos por cuadro en el editor, los que casi no aportan no trazan)
  float zDf = PesDetDist(zA, g_psScene.m_projectionParam.y);   // (08/12) 570: distancia del detalle
  if (CS.w < 0.5 || CS.x <= 0.0 || nl < 0.03 || zA < 0.1 || zDf > 8.0 || dot(lightC, 0.3333.xxx) * nl < 0.004) return 1.0;   // (10/11 b) 76 focos en el editor: solo trazan los que se ven
  if (PesSkMouthPx(pos)) return 1.0;
  float2 sC = clipP.xy / clipP.w;
  float3 Pv = float3((sC - g_psScene.m_cameraCenterOffset.xy) * g_psScene.m_projectionParam.xy * zC, zC);
  float3 Lc = normalize(L);
  float len = clamp(CS.y > 0.0 ? CS.y : 0.35, 0.05, 0.25);
  float soft = saturate(CS.z);
  float2 px = (sC * 0.5 + 0.5) * g_psScene.m_viewportSize.xy;
  float ign = frac(52.9829189 * frac(dot(px, float2(0.06711056, 0.00583715))));
  float bias = (0.004 + 0.0012 * zA) * (0.6 + 0.4 / max(nl, 0.12));
  float3 Q = Pv + Lc * bias;
  float2 gS = 0.0; bool gSok = false;   // (12/11) plano del receptor, solo con el primer candidato (con 76 focos importa)
  float occ = 0.0;
  [loop] for (int ci = 0; ci < 6; ci++) {
    float f = (ci + ign) / 6.0;
    float t = f * f * len;
    float3 R = Q + Lc * t;
    float RzA = R.z * zSgn;
    if (RzA < 0.1) break;
    float2 uv = AB.xy * (R.xy / (R.z * g_psScene.m_projectionParam.xy) + g_psScene.m_cameraCenterOffset.xy) + AB.zw;
    if (any(uv < 0.0) || any(uv > 1.0)) break;
    float zS = g_psScene.m_projectionParam.z / (g_DepthTexture.SampleLevel(g_samplerPoint_Wrap_s, uv, 0).x - g_psScene.m_projectionParam.w);
    float dz = (R.z - zS) * zSgn;
    float thick = 0.035 + 0.25 * t + 0.0015 * RzA;
    if (dz > 0.002 + 0.0006 * RzA && dz < thick && (zC - zS) * zSgn > 0.008 + 0.0015 * zA) {
      if (!gSok) { gS = PesSkZSlope(AB, sC, zC); gSok = true; }
      float zP = zC + dot(gS, R.xy / (R.z * g_psScene.m_projectionParam.xy) + g_psScene.m_cameraCenterOffset.xy - sC);
      if ((zP - zS) * zSgn > 0.003 + 0.0008 * RzA + 0.1 * t) { occ = (1.0 - soft * f) * saturate(dz / (0.35 * thick)); break; }
    }
  }
  // junto al terminador la sombra la da la propia forma (y la difunde la SSSS): el trazado entra de a poco, sin escalones
  occ *= smoothstep(0.03, 0.22, nl) * saturate((8.0 - zDf) / 3.0);
  return 1.0 - saturate(occ * CS.x);
}
#endif
#endif
