#include "pes_luzeje.hlsli"
// PES21 (23/11 ru34vc) SOMBRAS DE CONTACTO v3 (x526 = 1; usa la fila 52 como la v2: x fuerza, y largo m, z suavidad, w on)
// Agustin 23/11: "las sombras de contacto estan mal". La v2 (17/10) marchaba 12 pasos con t^2 en METROS: en un primer plano un rayo de
// 35 cm cubre cientos de pixeles y los pasos quedan separados 30-40 px (se saltea dedos, pelo, el borde de la camiseta: sombra cortada
// o con escalones), de lejos los primeros pasos caen en el mismo pixel; la profundidad del rayo se interpolaba lineal (no en 1/z);
// se quedaba con el PRIMER choque (a veces uno debil) y el grosor tenia un corte seco (sombra fantasma con la silueta de lo que esta
// delante, borde duro). La v3, al estilo de las sombras en pantalla de Bend Studio (Days Gone, SIGGRAPH 2023):
//  - el rayo se mide en PIXELES de pantalla: como mucho z526 px (96), repartidos parejo en y526 pasos (16): el mismo detalle cerca y lejos
//  - profundidad del rayo correcta con la perspectiva (se interpola 1/z)
//  - se queda con la oclusion MAS FUERTE del recorrido y con un borde suave del grosor (sin siluetas fantasma)
//  - grosor que crece con la distancia (w526 escala), arranque separado segun la precision de la profundidad
// Devuelve 1 = al sol, 0 = sombra plena. Am / Bm (ndc -> uv) y pxUV (tamano de un pixel en uv) los calcula quien llama FUERA de ramas.
static float g_cs3Steps = 0.0;
// (07/12) datos para las vistas de diagnostico x526 = 3..7 (los llena la v4; los lee PESContactDbgColor)
static float g_cs4Rcv = 0.0;   // receptor: 1 piel, 2 tela, 3 otro personaje, 4 pasto / resto (v3)
static float g_cs4Occ = 0.0;   // oclusor de la sombra mas fuerte: 1 piel, 2 pelo, 3 tela, 4 otro
static float g_cs4Dist = 0.0;  // metros hasta ese oclusor
static float g_cs4State = 0.0; // 1 corrio, 2 rayo de menos de 1 px, 3 lejos de la camara
static float g_cs4Px = 0.0;    // largo del rayo en pantalla (px)   // (24/11 ru34vc n) > 0: pasos fijos para quien llama (focos de noche: 8, barato)
// (06/12 q17n7i) SOMBRAS DE CONTACTO v4 (x526 = 2) SOLO EN LOS PERSONAJES (matType 0); el pasto y lo demas siguen con la v3 igual que antes.
// Agustin 06/12: "la sombra de contacto hay que mejorarla y afinarla, faltan sombras que el sol proyectaria sobre el cuerpo, usar el sss
// tambien, dependiendo el material". La v3 elegia el grosor y el largo por el RECEPTOR: en la piel el rayo llegaba a 3 cm (40 % como mucho)
// y en la tela a 10 cm con 5 cm de grosor: la manga no hacia sombra en el brazo, el brazo no la hacia en el torso, la cabeza no la hacia en
// el cuello. La v4:
//  - el rayo llega hasta 30 cm en la piel y 35 cm en la tela (y52 manda si es mas corto)
//  - el grosor sale del material del OCLUSOR (el que tapa): piel 7 cm, pelo 6 cm, tela 9 cm, otros (pelota, botin) 20 cm
//  - cada par receptor / oclusor tiene su distancia maxima: piel tapada por piel o pelo = las reglas de la cara (y539 cm, x539 de fuerza:
//    sin manchas en el rostro); piel tapada por tela (manga, cuello) 25 cm; tela por tela (pliegues) 12 cm; tela por piel (brazo en el
//    torso) 30 cm; lo demas el largo entero
//  - pasos mas juntos cerca del punto (t^1.5) y al menos 20 pasos y 128 px
//  - la penumbra crece con la distancia real al oclusor (en metros, no en fraccion del rayo)
//  - en la piel, el borde de la sombra toma el tono rojizo de la luz que pasa por debajo de la piel (PESContactTint3, lo aplica quien llama)
// (26/12 tc7k1c, Agustin: "revisa la sombra de contacto antes") z539 MARGENES SEGUN EL ZOOM. El arranque del rayo y lo que se le pide al que
// tapa crecian con los METROS a la camara, sin mirar el lente: a 30 m el rayo de la piel arrancaba a 4 cm y mide 3 cm (nunca tapaba nada), y
// el pie tenia que estar 6.5 cm delante del pasto. Las repeticiones usan mucho zoom (el pixel mide 2 a 4 mm igual que de cerca): el margen
// sigue ahora lo que mide el pixel. Lente ancho (0.30 o mas): sin cambio. z539 = 0 como antes, 1 = segun el zoom
float PESContactZoom() {
  return lerp(1.0, clamp(abs(g_psScene.m_projectionParam.y) / 0.30, 0.15, 1.0), saturate(IniParams.Load(int2(539,0)).z));
}
// (26/12) estadio, publico y carteles no traen marca de material (1.0; la piel, la ropa y el pelo si): solo de cerca. De lejos el rayo saltaba de una butaca o una
// persona a otra y dejaba puntitos sueltos. Con zoom el limite se aleja igual que se achica el pixel. Solo tipo 0: los botines y la pelota (tipo 1) y el pasto (3) no tienen marca y no se limitan. (Antes preguntaba por el tipo 2, que son las calcomanias del pasto)
float PESContactLejos(float skinTag) { return skinTag > 0.998 ? min(15.0 / PESContactZoom(), 80.0) : 80.0; }
float PESContactShadow4(float2 sC, float2 uvC, float2 Am, float2 Bm, float2 pxUV, float3 Lc, float skinTag, float jit, float4 CS, float4 C3)
{
  float csK = max(CS.x, 0.0);
  float lenM = clamp(CS.y > 0 ? CS.y : 0.35, 0.05, 1.5);
  float soft = saturate(CS.z);
  float nSt = g_cs3Steps > 0.0 ? g_cs3Steps : clamp(max(C3.y, 20.0), 8.0, 32.0);
  float maxPx = clamp(max(C3.z, 128.0), 16.0, 256.0);
  float thkK = C3.w > 0 ? C3.w : 1.0;
  float4 pp = g_psScene.m_projectionParam; float2 cco = g_psScene.m_cameraCenterOffset.xy;
  float dC = g_DepthTexture.SampleLevel(g_samplerPoint_Wrap_s, uvC, 0).x;
  float zC = pp.z / (dC - pp.w);
  float zSgn = zC < 0.0 ? -1.0 : 1.0, zA = abs(zC);
  const float farZ = PESContactLejos(skinTag);
  bool clothR = abs(skinTag - 0.9607843) < 0.002;
  bool skinR  = abs(skinTag - 0.98039) < 0.003;
  g_cs4Rcv = skinR ? 1.0 : (clothR ? 2.0 : 3.0);
  if (zA < 0.1 || zA > farZ) { g_cs4State = 3.0; return 1.0; }
  float4 C9 = IniParams.Load(int2(539,0));
  if (all(C9 == 0.0)) C9 = float4(0.4, 3.0, 0.0, 1.0);
  bool faceRule = skinR && C9.w > 0.5;
  float faceLen = clamp(C9.y > 0.2 ? C9.y : 3.0, 0.5, 15.0) * 0.01;
  float faceK = saturate(C9.x >= 0.0 ? C9.x : 0.4);
  float len = skinR ? min(lenM, 0.30) : min(lenM, 0.35);
  float3 Pv = float3((sC - cco) * pp.xy * zC, zC);
  float zoomK = PESContactZoom();   // (26/12) z539
  float3 P0 = Pv + Lc * (0.004 + 0.0012 * zA * zoomK);
  float3 P1 = P0 + Lc * len;
  float z0s = P0.z * zSgn, z1s = P1.z * zSgn;
  if (z1s < 0.05) { float k = (z0s - 0.05) / max(z0s - z1s, 1e-5); P1 = P0 + (P1 - P0) * saturate(k); }
  float lenR = length(P1 - P0);
  float2 u0 = Am * (P0.xy / (P0.z * pp.xy) + cco) + Bm;
  float2 u1 = Am * (P1.xy / (P1.z * pp.xy) + cco) + Bm;
  float pxLen = length((u1 - u0) / max(pxUV, 1e-7));
  g_cs4Px = pxLen;
  if (pxLen < 1.0) { g_cs4State = 2.0; return 1.0; }
  g_cs4State = 1.0;
  float tMax = min(1.0, maxPx / pxLen);
  float iz0 = 1.0 / P0.z, iz1 = 1.0 / P1.z;
  float occ = 0.0;
  [loop] for (float i = 0.0; i < nSt; i += 1.0) {
    float t = pow((i + jit) / nSt, 1.5) * tMax;
    float2 uv = lerp(u0, u1, t);
    if (any(uv < 0.0) || any(uv > 1.0)) break;
    float zR = 1.0 / lerp(iz0, iz1, t);
    float zS = pp.z / (g_DepthTexture.SampleLevel(g_samplerPoint_Wrap_s, uv, 0).x - pp.w);
    float zSa = abs(zS);
    float dz = (zR - zS) * zSgn;
    float bias = 0.002 + 0.0006 * zSa * zoomK;
    // (08/12, Agustin: "en el rostro marcar mas las sombras, agregar definicion y detalle") en la piel basta con que el oclusor este 6 mm
    // mas cerca de la camara (antes 2 cm: la aleta de la nariz, el labio, el parpado y las arrugas hondas no llegaban a tapar)
    if (dz <= bias || (zC - zS) * zSgn <= (skinR ? 0.006 + 0.0010 * zA * zoomK : lerp(0.008, 0.02, zoomK) + 0.0015 * zA * zoomK)) continue;
    // material del oclusor
    uint mtS = (uint)(g_NormalTexture.SampleLevel(g_samplerPoint_Wrap_s, uv, 0).z * 1023 + 0.5) & 15;
    float tagS = g_SpecularTexture.SampleLevel(g_samplerPoint_Wrap_s, uv, 0).z;
    if (mtS == 3) continue;                                   // el pasto no tapa a los jugadores
    bool skinO  = mtS == 0 && abs(tagS - 0.98039) < 0.003;
    bool hairO  = mtS == 0 && abs(tagS - 0.98823529) < 0.0015;
    bool clothO = mtS == 0 && abs(tagS - 0.9607843) < 0.002;
    float thBase = skinO ? (skinR ? 0.045 : 0.07) : (hairO ? 0.06 : (clothO ? 0.09 : 0.20));   // (08/12) piel sobre piel: mas fino = rasgos mas definidos, sin parches
    float thick = thBase * thkK + 0.004 * zSa;
    if (dz >= thick) continue;
    float s = t * iz1 * zR;                                   // fraccion del rayo en el mundo (t es en pantalla)
    float dist = s * lenR;                                    // metros desde el punto hasta el oclusor
    float maxD = lenR, wK = 1.0;
    if (skinR && (skinO || hairO) && faceRule) { maxD = faceLen; wK = faceK; }
    else if (skinR && clothO) maxD = 0.25;
    else if (clothR && clothO) maxD = 0.12;
    else if (clothR && skinO) maxD = 0.30;
    float dW = saturate((maxD - dist) / max(0.3 * maxD, 1e-4));   // se apaga suave al llegar a la distancia del par
    if (dW <= 0.0) continue;
    float inA = saturate((dz - bias) / max(0.2 * thick, 1e-4));
    float outA = saturate((thick - dz) / max(0.35 * thick, 1e-4));
    float pen = 1.0 - 0.85 * soft * saturate(dist / 0.30);    // penumbra segun la distancia real al oclusor
    float oN = inA * outA * pen * dW * wK;
    if (oN > occ) { occ = oN; g_cs4Occ = skinO ? 1.0 : (hairO ? 2.0 : (clothO ? 3.0 : 4.0)); g_cs4Dist = dist; }
    if (occ > 0.98) break;
  }
  float fade = saturate((farZ - zA) / (0.25 * farZ));
  float2 eM = saturate(min(uvC, 1.0 - uvC) * 10.0);
  return 1.0 - saturate(occ * fade * csK * eM.x * eM.y);
}
// (06/12 q17n7i) en la piel, con la v4: el borde de la sombra de contacto se tine de rojo (la luz entra por la piel iluminada y sale del lado
// a la sombra), lo mas fuerte en la media sombra y nada a pleno sol o en sombra plena. Con la v3 devuelve el mismo valor que antes
float3 PESContactTint3(float cs, bool skin)
{
  if (!skin || IniParams.Load(int2(526,0)).x < 1.5) return cs.xxx;
  // (08/12 hilo maestro cara: "el naranja es del sss") con la piel v5 el borde rojizo lo pone la difusion medida (pes_sss_real) sobre esta
  // misma sombra: sumar aca otro tinte rojo era contarlo dos veces (borde naranja ancho en nariz, mandibula y cuello)
  if (PesSkinV5()) return cs.xxx;
  float m = 4.0 * cs * (1.0 - cs);
  return saturate(cs.xxx + m * float3(0.22, 0.05, 0.0));
}
// (07/12 q17n7i) VISTAS DE DIAGNOSTICO de la sombra de contacto (x526 = 3..7 corren la v4 y pintan; w12 = 4 sigue como antes):
//  3 cuanto oscurece: rojo, mas rojo = mas sombra
//  4 que la proyecta (material del oclusor): rosa piel, amarillo pelo, azul tela, verde otro (pelota, botin); brillo = cuanto oscurece
//  5 distancia al oclusor: azul pegado (0 cm), verde 10 cm, amarillo 20 cm, rojo 30 cm o mas; brillo = cuanto oscurece
//  6 regla que usa cada punto (receptor): rosa piel, azul tela, gris otro del personaje, verde pasto / resto (v3);
//    magenta = el rayo mide menos de 1 px (lejos, no hace nada), negro = no corrio (a la sombra o sin sol)
//  7 largo del rayo en pantalla: negro 0 px, blanco 128 px o mas (cuanto detalle puede ver la sombra)
float3 PESContactDbgColor0(float3 base, float cs)
{
  float m = IniParams.Load(int2(526,0)).x;
  float a = saturate((1.0 - cs) * 3.0);
  if (m < 3.5) return lerp(base, float3(10.0, 0.0, 0.0), a);
  if (m < 4.5) {
    float3 c = g_cs4Occ < 1.5 ? float3(1.0, 0.45, 0.6) : (g_cs4Occ < 2.5 ? float3(1.0, 0.9, 0.1) : (g_cs4Occ < 3.5 ? float3(0.15, 0.35, 1.0) : float3(0.2, 1.0, 0.2)));
    return lerp(base * 0.25, c * 6.0, a);
  }
  if (m < 5.5) {
    float d = saturate(g_cs4Dist / 0.30);
    float3 c = d < 0.33 ? lerp(float3(0, 0.2, 1), float3(0, 1, 0), d / 0.33) : (d < 0.66 ? lerp(float3(0, 1, 0), float3(1, 1, 0), (d - 0.33) / 0.33) : lerp(float3(1, 1, 0), float3(1, 0, 0), (d - 0.66) / 0.34));
    return lerp(base * 0.25, c * 6.0, a);
  }
  if (m < 6.5) {
    if (g_cs4State < 0.5) return float3(0.0, 0.0, 0.0);
    if (g_cs4State > 1.5 && g_cs4State < 2.5) return float3(5.0, 0.0, 5.0);
    float3 c = g_cs4Rcv < 1.5 ? float3(1.0, 0.45, 0.6) : (g_cs4Rcv < 2.5 ? float3(0.15, 0.35, 1.0) : (g_cs4Rcv < 3.5 ? float3(0.5, 0.5, 0.5) : float3(0.2, 1.0, 0.2)));
    return c * 4.0 * (1.0 - 0.6 * a);
  }
  return saturate(g_cs4Px / 128.0).xxx * 6.0;
}
// (15/12 tc7k1c) las vistas x526 = 3..7 NO se veian en la imagen final: la composicion (619b) multiplicaba este color por el albedo, la
// oclusion y el SSS de la piel. Ahora la composicion las muestra tal cual (buffer de luz / PES_DBG_K, como w12 = 4); los colores de
// arriba estaban pensados x 6 para pasar por el albedo: se escalan a la escala de las vistas v3 (PES_DBG_K)
float3 PESContactDbgColor(float3 base, float cs) { return PESContactDbgColor0(base, cs) * (16.0 / 6.0); }   // 16 = PES_DBG_K (pes_dbgview.hlsli; no todos los que incluyen este archivo lo incluyen)
// (26/12 tc7k1c, Agustin: "las sombras de contacto deben ser rehechas para funcionar de otra forma y mejor") CONTACTO v5, x526 = 2.25, SOLO PERSONAJES.
// La v2, la v3 y la v4 siguen un rayo y preguntan si quedo DETRAS de lo que se ve: necesitan arrancar separadas de la superficie, y ahi se perdia justo el
// contacto. La v5 mira ANGULOS (Therrien, Levesque y Gilet 2023, "Screen Space Indirect Lighting with Visibility Bitmask"): cada cosa vecina tapa un arco,
// desde su borde de adelante hasta el de atras (segun su grueso real), y hay sombra si el sol cae dentro de ese arco. Toma el contacto desde el primer
// pixel, el borde se ablanda solo y lo que pasa por delante lejos no deja silueta. Con los rayos (800) prendidos, piel y tela solo cuentan hasta 6 cm (los
// rayos descartan lo que esta a menos de 1 a 3 cm); el pelo, la pelota y los botines, que no estan en los rayos, cuentan enteros. Sin ruido.
// La otra mitad, el contacto A LA SOMBRA, vive en la composicion (pes_contacto_amb.hlsli)
bool PESContactV5() { float x = IniParams.Load(int2(526,0)).x; return x > 2.1 && x < 2.5; }
float PESContactShadow5(float2 sC, float2 uvC, float2 Am, float2 Bm, float2 pxUV, float3 Lc, float skinTag, float4 CS, float4 C3)
{
  float4 pp = g_psScene.m_projectionParam; float2 cco = g_psScene.m_cameraCenterOffset.xy;
  float dC = g_DepthTexture.SampleLevel(g_samplerPoint_Wrap_s, uvC, 0).x;
  float zC = pp.z / (dC - pp.w), zA = abs(zC); const float farZ = PESContactLejos(skinTag);
  bool clothR = abs(skinTag - 0.9607843) < 0.002, skinR = abs(skinTag - 0.98039) < 0.003;
  g_cs4Rcv = skinR ? 1.0 : (clothR ? 2.0 : 3.0);
  if (zA < 0.1 || zA > farZ) { g_cs4State = 3.0; return 1.0; }
  float3 Pv = float3((sC - cco) * pp.xy * zC, zC), V = -normalize(Pv);
  float cosL = dot(Lc, V);
  if (abs(cosL) > 0.995) return 1.0;                            // el sol justo detras de la camara o de frente: nada que ver en pantalla
  float zoomK = PESContactZoom(), soft = saturate(CS.z), thkK = C3.w > 0 ? C3.w : 1.0;
  float lenM = min(clamp(CS.y > 0 ? CS.y : 0.35, 0.05, 1.5), skinR ? 0.30 : 0.35);
  bool rays = IniParams.Load(int2(800,0)).x > 0.5 && IniParams.Load(int2(801,0)).x > 0.5;
  float4 C9 = IniParams.Load(int2(539,0)); if (all(C9 == 0.0)) C9 = float4(0.4, 3.0, 0.0, 1.0);
  float faceLen = clamp(C9.y > 0.2 ? C9.y : 3.0, 0.5, 15.0) * 0.01, faceK = saturate(C9.x >= 0.0 ? C9.x : 0.4);
  float3 P1 = Pv + Lc * lenM; float zSgn = zC < 0.0 ? -1.0 : 1.0;
  if (P1.z * zSgn < 0.05) P1 = Pv + Lc * lenM * saturate((zA - 0.05) / max(zA - P1.z * zSgn, 1e-5));
  float2 u1 = Am * (P1.xy / (P1.z * pp.xy) + cco) + Bm;
  float pxLen = length((u1 - uvC) / max(pxUV, 1e-7)); g_cs4Px = pxLen;
  if (pxLen < 1.5) { g_cs4State = 2.0; return 1.0; }
  g_cs4State = 1.0;
  float tMax = min(1.0, 320.0 / pxLen), occ = 0.0;           // (27/12) eran 128 px: en un primer plano, 3 o 4 cm
  const float err = 0.0010 + 0.0004 * zA * zoomK;               // lo que puede errar la profundidad, en metros
  float2 AmS = abs(Am) > 1e-9 ? Am : 1e-9;
  [loop] for (int i = 0; i < 18; i++) {
    float t = max(pow((i + 0.5) / 18.0, 1.6) * tMax, (i + 1.0) / pxLen);   // al menos un pixel nuevo por paso: pegado al punto no se saltea nada
    if (t > tMax) break;
    float2 uv = lerp(uvC, u1, t);
    if (any(uv < 0.0) || any(uv > 1.0)) break;
    float zS = pp.z / (g_DepthTexture.SampleLevel(g_samplerPoint_Wrap_s, uv, 0).x - pp.w);
    float3 D = float3(((uv - Bm) / AmS - cco) * pp.xy * zS, zS) - Pv; float dl = length(D);
    if (dl < 2.0 * err || dl > 1.5 * lenM) continue;
    float w = lerp(0.02, 0.09, soft) + err / dl;                 // ancho del borde (en coseno del angulo)
    float inA = smoothstep(0.5 * w, 2.0 * w, dot(D, V) / dl - cosL);
    if (inA <= 0.001) continue;
    uint mtS = (uint)(g_NormalTexture.SampleLevel(g_samplerPoint_Wrap_s, uv, 0).z * 1023 + 0.5) & 15;
    if (mtS == 3) continue;
    float tagS = g_SpecularTexture.SampleLevel(g_samplerPoint_Wrap_s, uv, 0).z;
    bool skinO = mtS == 0 && abs(tagS - 0.98039) < 0.003, hairO = mtS == 0 && abs(tagS - 0.98823529) < 0.0015, clothO = mtS == 0 && abs(tagS - 0.9607843) < 0.002;
    float thick = (skinO ? (skinR ? 0.045 : 0.07) : hairO ? 0.05 : clothO ? 0.04 : 0.16) * thkK;
    float3 Dk = D - V * thick;                                   // el borde de atras de lo que tapa
    float outA = smoothstep(-w, w, cosL - dot(normalize(Dk), V));
    float maxD = lenM, wK = 1.0;
    if (skinR && (skinO || hairO) && C9.w > 0.5) { maxD = faceLen; wK = faceK; }
    if (rays && (skinO || clothO)) maxD = min(maxD, 0.06);
    float oN = inA * outA * wK * saturate((maxD - dl) / (0.4 * maxD));
    if (oN > occ) { occ = oN; g_cs4Occ = skinO ? 1.0 : (hairO ? 2.0 : (clothO ? 3.0 : 4.0)); g_cs4Dist = dl; }
    if (occ > 0.98) break;
  }
  float2 eM = saturate(min(uvC, 1.0 - uvC) * 10.0);
  return 1.0 - saturate(occ * saturate((farZ - zA) / (0.25 * farZ)) * max(CS.x, 0.0) * eM.x * eM.y);
}
float PESContactShadow3(float2 sC, float2 uvC, float2 Am, float2 Bm, float2 pxUV, float3 Lc, int matType, float skinTag, float jit)
{
  float4 CS = IniParams.Load(int2(52,0)), C3 = IniParams.Load(int2(526,0));
  float csK = max(CS.x, 0.0);
  if (csK <= 0.0) return 1.0;
  g_cs4Rcv = 4.0; g_cs4State = 1.0;
  if (PESContactV5() && matType == 0) return PESContactShadow5(sC, uvC, Am, Bm, pxUV, Lc, skinTag, CS, C3);   // (26/12) v5
  if (C3.x > 1.5 && matType == 0) return PESContactShadow4(sC, uvC, Am, Bm, pxUV, Lc, skinTag, jit, CS, C3);   // (06/12) v4 en los personajes
  float lenM = clamp(CS.y > 0 ? CS.y : 0.35, 0.05, 1.5);
  float soft = saturate(CS.z);
  float nSt = g_cs3Steps > 0.0 ? g_cs3Steps : clamp(C3.y > 0 ? C3.y : 16.0, 8.0, 32.0);
  float maxPx = clamp(C3.z > 0 ? C3.z : 96.0, 16.0, 256.0);
  float thkK = C3.w > 0 ? C3.w : 1.0;
  float4 pp = g_psScene.m_projectionParam; float2 cco = g_psScene.m_cameraCenterOffset.xy;
  float dC = g_DepthTexture.SampleLevel(g_samplerPoint_Wrap_s, uvC, 0).x;
  float zC = pp.z / (dC - pp.w);
  float zSgn = zC < 0.0 ? -1.0 : 1.0, zA = abs(zC);
  // (23/11 ru34vc f) 538 SOMBRA LARGA EN EL PASTO (Agustin: la sombra de los jugadores en el pasto "un poco borrosa, dentada, se pierde
  // a lo lejos el detalle"): de lejos el shadow map tiene pocos texeles por jugador. En el pasto el rayo se alarga a y538 metros (toda la
  // sombra de un jugador, no solo el contacto) y hasta z538 px en pantalla, con las hojas sin tapar: la sombra de lo que se ve en pantalla
  // sale con el detalle de la pantalla y se suma (la mas oscura de las dos) a la del shadow map. Se apaga a w538 metros de la camara.
  float4 C8 = IniParams.Load(int2(538,0));
  bool longT = matType == 3 && C8.x > 0.5;
  float farZ = longT ? clamp(C8.w > 1.0 ? C8.w : 120.0, 20.0, 250.0) : (matType == 0 ? PESContactLejos(skinTag) : 80.0);
  if (zA < 0.1 || zA > farZ) return 1.0;
  bool cloth = (matType == 0) && (abs(skinTag - 0.9607843) < 0.002);
  float len = cloth ? min(lenM, 0.10) : lenM;
  if (longT) { len = max(len, clamp(C8.y > 0.1 ? C8.y : 2.0, 0.3, 6.0)); maxPx = max(maxPx, clamp(C8.z > 8.0 ? C8.z : 160.0, 16.0, 400.0)); }
  float thBase = (cloth ? 0.05 : (longT ? 0.25 : 0.12)) * thkK;   // un jugador visto de frente tiene ~25 cm de grueso detras de lo que se ve
  // (23/11 19:20 ru34vc g) 539 LA CARA. Agustin: "que no sean manchas negras sobre el rostro". En la piel el rayo de 35 cm y el grosor de 12 cm
  // hacian que la nariz, la ceja, el pelo y la oreja dejaran parches enteros a la sombra (la v3 toma lo MAS oscuro del recorrido). En la piel:
  // rayo corto (y539 cm, 3), grosor de 2.5 cm (solo tapan rasgos finos pegados), penumbra ancha y como mucho x539 de oscuridad (0.4): el
  // shadow map y la sombra propia de la cabeza ya hacen las sombras grandes de la cara; esto solo marca el contacto.
  bool skinR = (matType == 0) && (abs(skinTag - 0.98039) < 0.003);
  float4 C9 = IniParams.Load(int2(539,0));
  if (all(C9 == 0.0)) C9 = float4(0.4, 3.0, 0.0, 1.0);   // fila sin cargar (DLL anterior): el ajuste igual va, con sus valores de fabrica
  float skinK = 1.0;
  if (skinR && C9.w > 0.5) {
    len = min(len, clamp(C9.y > 0.2 ? C9.y : 3.0, 0.5, 15.0) * 0.01);
    thBase = 0.025 * thkK;
    soft = max(soft, 0.8);
    skinK = saturate(C9.x >= 0.0 ? C9.x : 0.4);
    if (skinK <= 0.001) return 1.0;
  }
  bool turfSkip = matType == 3 && (IniParams.Load(int2(299,0)).w > 0.5 || longT);
  // (01/12 sg9jj5) 555.y LOS RECORTES Y EL POLVO HACEN SOMBRA EN EL PASTO: los recortes que vuelan (pes_clip_vs, PS de las hojas 18afff)
  // quedan en el G-buffer como cancha (tipo 3) y el salto de arriba los ignoraba como a las hojas: el manojo que salta no dejaba sombra
  // en el pasto del mod (captura del 30/11: con el pasto del juego si). Ahora solo se ignora lo de tipo 3 que esta a la altura de las
  // hojas (hasta 30 cm sobre la cancha); lo que esta mas arriba tapa. Fila vacia = prendido, w555 = 0 o y555 = 0 = como antes
  float4 C55 = IniParams.Load(int2(555,0));
  bool clipOcc = turfSkip && (all(C55 == 0.0) || (C55.w > 0.5 && C55.y > 0.5));
  float3 upC = normalize(PesLuzEje(g_psScene.m_view, 1));
  if (dot(upC, Lc) < 0.0) upC = -upC;                                   // como el resto: la luz siempre arriba
  float3 Pv = float3((sC - cco) * pp.xy * zC, zC);
  float zoomK = PESContactZoom();   // (26/12) z539
  float3 P0 = Pv + Lc * (0.004 + 0.0012 * zA * zoomK);
  float3 P1 = P0 + Lc * len;
  // que el final del rayo no pase detras de la camara
  float z0s = P0.z * zSgn, z1s = P1.z * zSgn;
  if (z1s < 0.05) { float k = (z0s - 0.05) / max(z0s - z1s, 1e-5); P1 = P0 + (P1 - P0) * saturate(k); }
  float2 u0 = Am * (P0.xy / (P0.z * pp.xy) + cco) + Bm;
  float2 u1 = Am * (P1.xy / (P1.z * pp.xy) + cco) + Bm;
  float pxLen = length((u1 - u0) / max(pxUV, 1e-7));
  if (pxLen < 1.0) return 1.0;
  float tMax = min(1.0, maxPx / pxLen);            // el rayo en pantalla no pasa de maxPx pixeles
  float iz0 = 1.0 / P0.z, iz1 = 1.0 / P1.z;
  float occ = 0.0;
  [loop] for (float i = 0.0; i < nSt; i += 1.0) {
    float t = (i + jit) / nSt * tMax;
    float2 uv = lerp(u0, u1, t);
    if (any(uv < 0.0) || any(uv > 1.0)) break;
    float zR = 1.0 / lerp(iz0, iz1, t);            // profundidad del rayo en ese punto de la pantalla
    float zS = pp.z / (g_DepthTexture.SampleLevel(g_samplerPoint_Wrap_s, uv, 0).x - pp.w);
    float zSa = abs(zS);
    float dz = (zR - zS) * zSgn;                   // > 0: el rayo paso por detras de lo que ve la camara
    float bias = 0.002 + 0.0006 * zSa * zoomK;
    float thick = thBase + 0.004 * zSa;
    if (dz > bias && dz < thick && (zC - zS) * zSgn > lerp(0.008, 0.02, zoomK) + 0.0015 * zA * zoomK) {
      [branch] if (turfSkip) {                     // (como la v2) en la cancha las hojas no tapan la cancha
        uint mtS = (uint)(g_NormalTexture.SampleLevel(g_samplerPoint_Wrap_s, uv, 0).z * 1023 + 0.5) & 15;
        if (mtS == 3) {
          if (!clipOcc) continue;
          float2 nS = (uv - Bm) / (abs(Am) > 1e-9 ? Am : 1e-9);                                         // de vuelta a pantalla (ndc) para la altura del oclusor
          float3 PvS = float3((nS - cco) * pp.xy * zS, zS);
          if (g_psScene.m_eyepos.y + dot(PvS, upC) < 0.30) continue;          // hojas y recortes en el piso: no tapan
        }
      }
      float inA = saturate((dz - bias) / max(0.2 * thick, 1e-4));     // entra suave detras del borde visible
      float outA = saturate((thick - dz) / max(0.35 * thick, 1e-4));  // y se va suave al final del grosor (sin silueta fantasma)
      float pen = 1.0 - soft * saturate(t / max(tMax, 1e-4));        // lejos del pixel = penumbra
      if (longT) pen = 1.0 - 0.45 * soft * saturate(t / max(tMax, 1e-4));   // (538) la sombra larga: mas firme, el borde lo suaviza el TAA
      occ = max(occ, inA * outA * pen);
      if (occ > 0.98) break;
    }
  }
  float fade = saturate((farZ - zA) / (0.25 * farZ));
  float2 eM = saturate(min(uvC, 1.0 - uvC) * 10.0);
  return 1.0 - saturate(occ * fade * csK * skinK * eM.x * eM.y);
}
