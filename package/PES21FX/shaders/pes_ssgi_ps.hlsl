// PES21 FX - rebote de luz en pantalla (SSGI) temporal, paso 1 (21/10): a media resolucion, antes de la composicion.
// Para cada pixel se toman 8 muestras de la imagen iluminada (albedo x luz difusa) en un disco de radio fijo en metros,
// con un patron que gira cada cuadro; el paso 2 (pes_ssgi_tp_ps.hlsl) las acumula en el tiempo reproyectando con la camara
// del cuadro anterior: 8 muestras por cuadro rinden como ~100 y el radio puede ser mayor sin ruido.
//   t0 profundidad, t1 normal del G-buffer, t2 albedo, t3 luz difusa; b2 escena (registros crudos); t120 parametros.
//   Salida RGBA16F: rgb = luz indirecta (misma escala que el SSGI de la composicion antes de la fuerza w9), a = profundidad lineal.
//   153: x on | y radio extra (x el radio w10) | z cuadros de historia | w fuerza propia del acumulado (0 = usa w9)
cbuffer cScene : register(b2) { float4 c[30]; };   // 0-3 proj*vista, 8-10 vista, 20 ojo, 21 projectionParam, 28 cameraCenterOffset
cbuffer cPSSystem : register(b0) { float4 m_param; float4 m_renderInfo; float4 m_renderBuffer; float4 m_dominantLightDir; float4 m_timeParam; };
Texture2D<float4> inDepth : register(t0);
Texture2D<float4> inNrm   : register(t1);
Texture2D<float4> inAlb   : register(t2);
Texture2D<float4> inDif   : register(t3);
Texture2D<float4> inMat   : register(t4);   // (23/11 ru34vc i) material del G-buffer (carteles LED), lo enlaza la DLL; sin enlazar = 0
Texture1D<float4> IniParams : register(t120);
// (01/12 sg9jj5, Agustin: "la iluminacion global al maximo") 553 REBOTE DE VARIOS SALTOS: la historia del rebote (el resultado acumulado
// del cuadro anterior, pes_ssgi_tp_ps) y la camara de ese cuadro; la DLL las enlaza desde el 01/12 (sin enlazar = ceros = un solo salto)
Texture2D<float4> inHist  : register(t5);
cbuffer cPrevMB : register(b3) { float4 qP[30]; };
static float g_mbK = 0.0;
SamplerState sPoint : register(s0);
SamplerState sLinear : register(s1);
// (03/12 sg9jj5, paso 3) CACHE DEL ESTADIO (pes_stcache.hlsli): panorama del estadio guardado en el mundo; lo enlaza la DLL (ssgi.cpp)
Texture2D<float4> inStRad  : register(t6);   // rgb = luz x confianza, a = confianza
Texture2D<float4> inStDist : register(t7);   // x = distancia x confianza, y = confianza
#define PES_STCACHE_LOOKUP 1
#include "pes_stcache.hlsli"

float LinZ(float2 uv) { return c[21].z / (inDepth.SampleLevel(sPoint, uv, 0).x - c[21].w); }
float3 PosV(float2 uv, float z) {
  float2 sC = uv * float2(2, -2) + float2(-1, 1);
  return float3((sC - c[28].xy) * c[21].xy * z, z);
}
float3 DecN(float2 uv) {
  float4 nb = inNrm.SampleLevel(sPoint, uv, 0);
  uint3 q = (uint3)(float3(1023, 1023, 3) * nb.xyw);
  float2 e = float2((q.x << 1) | (q.z >> 1), (q.y << 1) | (q.z & 1)) * 0.00097703957 - 1;
  float3 n = float3(e.xy, 1 - abs(e.x) - abs(e.y));
  if (n.z < 0) n.xy = (1 - abs(e.yx)) * (e.xy >= 0 ? 1 : -1);
  n = normalize(n); n.z = -n.z;
  return n;
}

// (27/10) v2 (x315 = 1): estimador fisico del rebote. Cada muestra representa un trozo de superficie del mundo (el area del
// disco en pantalla repartida entre las muestras, pasada a metros con la profundidad de la muestra y su inclinacion respecto de la
// vista) y aporta L x cos x cos x area / (pi d^2), como un factor de forma: un plano brillante que llena medio cielo da el 100 %
// de su luz, nunca mas. La v1 pesaba las muestras con una caida fija y rendia entre 3 y 10 veces menos (por eso casi no se veia).
// Ademas: 8 muestras cerca (radio R) + 4 lejos (anillo R..y315 x R) para el rebote largo de la tribuna y la cancha iluminadas,
// prueba de visibilidad (2 puntos a lo largo del rayo: lo que tapa un jugador no le llega al de atras), sin cielo, y la cancha
// (normal arriba, altura < 0.3 m) queda fuera si esta prendido "Rebote de luz del pasto" (w42), que ya la pone con el verde
// medido del estadio y la sombra del sol del mundo (asi no se cuenta dos veces).
//   315: x v2 on | y alcance lejano (x R, 0 = sin anillo lejano; 4) | z fuerza del anillo lejano (1) | w rebote por material (26/12)
float2 UVofV(float3 P) {
  float2 sC = P.xy / (max(P.z, 1e-3) * c[21].xy) + c[28].xy;
  return float2(sC.x * 0.5 + 0.5, 0.5 - sC.y * 0.5);
}
float3 ToWorldDir(float3 v) { return float3(dot(v, float3(c[8].x, c[9].x, c[10].x)), dot(v, float3(c[8].y, c[9].y, c[10].y)), dot(v, float3(c[8].z, c[9].z, c[10].z))); }

// (01/11) devuelve rgb = luz x factor de forma, a = factor de forma (para no pasar del 100 % del hemisferio al sumar)
// (02/11 b) tope del factor de forma de una muestra: 0.35 cerca; menor en el anillo lejano de los pixeles lejanos (camara alejada),
// donde 4 muestras con areas enormes caian en carteles o reflectores y salian puntos que vibraban (Agustin: "pasa cuando la camara se aleja")
static float g_ffCap = 0.35;
// (09/12 hkc1ax, Agustin: "el SSGI causa franjas oscuras") RUIDO SIN FRANJAS: antes el giro de las muestras salia del ruido de
// gradiente entrelazado (IGN) en el MISMO lugar de la pantalla todos los cuadros (solo cambiaba un desfase comun) y el radio de cada
// muestra era el mismo para todos los pixeles: la diagonal del IGN quedaba fija y la acumulacion en el tiempo no la borraba (se ve en
// la vista de diagnostico del rebote como rayas diagonales sobre la cara). Ahora el IGN se corre de lugar cada cuadro (5.588238 px por
// cuadro, Jimenez 2014) y el radio de cada pixel sale de un hash propio (pcg): el patron cambia de verdad y la historia lo promedia.
static float g_rj = 0.0, g_rj2 = 0.0;   // desfase del radio por pixel (cercanas, anillo lejano)
uint PESPcg(uint v) { uint st = v * 747796405u + 2891336453u; uint w = ((st >> ((st >> 28u) + 4u)) ^ st) * 277803737u; return (w >> 22u) ^ w; }
float PESIgn(float2 p) { return frac(52.9829189 * frac(dot(p, float2(0.06711056, 0.00583715)))); }
float4 SampleV2(float2 uv, float2 uvS, float3 Pc, float3 Nc, float areaPx, bool skipTurf) {
  if (any(uvS < 0.0) || any(uvS > 1.0)) return 0.0;
  float dS = inDepth.SampleLevel(sPoint, uvS, 0).x;
  if (dS < 1e-6) return 0.0;                                        // cielo: lo pone la luz de cielo (x47)
  float zS = LinZ(uvS);
  if (zS < 0.1) return 0.0;
  float3 Ps = PosV(uvS, zS);
  float3 dv = Ps - Pc; float dist2 = dot(dv, dv); float dist = sqrt(dist2) + 1e-4; float3 dir = dv / dist;
  float cosC = saturate(dot(Nc, dir));
  if (cosC <= 0.0) return 0.0;
  float3 Ns = DecN(uvS);
  float cosS = saturate(dot(Ns, -dir));
  if (cosS <= 0.0) return 0.0;
  if (skipTurf) {
    float3 nW = ToWorldDir(Ns);
    float hW = c[20].y + ToWorldDir(Ps).y;
    if (nW.y > 0.85 && hW < 0.3) {                                  // la cancha: la pone w42
      if (IniParams.Load(int2(315, 0)).w < 0.001) return 0.0;
      float3 aL = inAlb.SampleLevel(sPoint, uvS, 0).xyz;            // (26/12) w315: menos la cal, que rebota blanco y w42 no la conoce
      float mxL = max(aL.r, max(aL.g, aL.b)), mnL = min(aL.r, min(aL.g, aL.b));
      if (mxL < 0.30 || mnL < 0.60 * mxL) return 0.0;
    }
  }
  // visibilidad: dos puntos del segmento, proyectados; si la escena esta claramente delante, el rebote esta tapado
  [unroll] for (int k = 1; k <= 2; k++) {
    float3 Pm = lerp(Pc, Ps, k / 3.0);
    float2 uvM = UVofV(Pm);
    if (inDepth.SampleLevel(sPoint, uvM, 0).x < 1e-6) continue;     // cielo: no tapa
    float zM = LinZ(uvM);
    if (zM > 0.05 && zM < Pm.z - (0.15 + 0.03 * Pm.z)) return 0.0;
  }
  // area en metros que representa la muestra: pixeles x (metros por pixel a esa profundidad)^2 / inclinacion respecto de la vista
  float mpp = 2.0 * abs(c[21].x) * zS * m_renderBuffer.z;          // metros por pixel (resolucion completa) a la profundidad zS
  float cosV = max(saturate(dot(Ns, -normalize(Ps))), 0.25);
  float area = areaPx * mpp * mpp / cosV;
  float ff = cosC * cosS * area / (3.14159265 * max(dist2, 0.04));
  float3 albS = inAlb.SampleLevel(sPoint, uvS, 0).xyz;
  // (26/12 tc7k1c, Agustin: "no todas las superficies tienen el mismo rebote, ni todas las superficies rechazan o retienen la luz igual") w315
  // REBOTE POR MATERIAL (0 = como antes, 1 = natural). Cuanto devuelve la tela, la piel o la cal ya sale de su color. Faltaba lo que no es
  // color: el metal no difunde (devuelve su tono como reflejo, mas cuanto mas pulido), el cuero, la goma y la pelota suman un reflejo blanco
  // que depende de lo liso, y el cesped retiene parte de la luz entre las hojas y suma el brillo blanco de la cera
  float kMt = saturate(IniParams.Load(int2(315, 0)).w);
  if (kMt > 0.001) {
    uint tyS = (uint)(inNrm.SampleLevel(sPoint, uvS, 0).z * 1023.0 + 0.5) & 15u;
    float3 rS = albS;
    if (tyS == 1u) {
      float4 gmS = inMat.SampleLevel(sPoint, uvS, 0);
      float mtS = saturate(gmS.z), glS = 1.0 - saturate(gmS.x);
      rS = albS * (1.0 - mtS) + lerp(float3(0.04, 0.04, 0.04), albS, mtS) * (0.3 + 0.7 * glS);
    } else if (tyS == 3u) rS = albS * 0.80 + 0.02;
    albS = lerp(albS, rS, kMt);
  }
  float3 Ls = albS * inDif.SampleLevel(sPoint, uvS, 0).xyz;
  // (23/11 ru34vc i) 541 LOS CARTELES LED REBOTAN: un LED emite (la composicion le suma su luz propia, 141), pero esa luz no estaba en la
  // luz difusa que lee el rebote: el cartel no teñia a los jugadores ni al pasto de al lado. Aca se suma con la misma cuenta que la
  // composicion (albedo x brillo y141 x 2500 x exposicion), por x541. De noche y en la sombra es lo que mas se nota.
  { float4 P541 = IniParams.Load(int2(541, 0)); if (all(P541 == 0.0)) P541 = float4(1, 0, 0, 1);
    float4 LD = IniParams.Load(int2(141, 0));
    if (P541.w > 0.5 && P541.x > 0.001 && LD.x > 0.5) {
      float4 gm = inMat.SampleLevel(sPoint, uvS, 0);
      if (abs(gm.x - 0.99215686) < 0.0025 && abs(gm.y - 0.00392157) < 0.0018 && gm.z < 0.002)
        Ls += albS * ((LD.y > 0.0 ? LD.y : 1.0) * 2500.0 * c[23].z) * saturate(P541.x);
    } }
  // (01/12 sg9jj5) 553: la superficie que rebota no solo devuelve la luz directa que le llega: tambien la que ya le llego rebotada (la
  // historia del rebote en ese punto, reproyectada con la camara del cuadro anterior). Asi el rebote da dos, tres saltos con el costo de
  // uno: el verde del pasto al sol que sube por las piernas llega tambien a la cara y a la camiseta del lado de la sombra, la tribuna
  // iluminada aclara la sombra del fondo. Converge solo (cada salto x albedo x factor de forma < 1). x553 cuanto (1 = fisico), w on
  if (g_mbK > 0.0) {
    float3 pW = c[20].xyz + float3(dot(Ps, float3(c[8].x, c[9].x, c[10].x)), dot(Ps, float3(c[8].y, c[9].y, c[10].y)), dot(Ps, float3(c[8].z, c[9].z, c[10].z)));
    float4 hp = float4(pW, 1.0); float cw = dot(qP[3], hp);
    if (cw > 0.05) {
      float2 uvP = (float2(dot(qP[0], hp), dot(qP[1], hp)) / cw + qP[28].xy) * float2(0.5, -0.5) + 0.5;
      if (all(uvP > 0.002) && all(uvP < 0.998)) {
        float4 h = inHist.SampleLevel(sLinear, uvP, 0);
        if (h.w > 0.0 && abs(h.w - cw) < 0.04 * cw + 0.05) Ls += albS * min(max(h.rgb, 0.0), 4.0 * max(inDif.SampleLevel(sPoint, uvS, 0).xyz, 0.05)) * g_mbK;
      }
    }
  }
  ff = min(ff, g_ffCap);                                               // una sola muestra nunca aporta mas de un tercio
  return float4(Ls * ff, ff);
}

float4 mainV2(float4 pos, float2 uv, float z0, float Rg, float fr0, float rot, float pxm) {
  float4 P315 = IniParams.Load(int2(315, 0)), P42 = IniParams.Load(int2(42, 0));
  { float4 P553 = IniParams.Load(int2(553, 0)); float mb = all(P553 == 0.0) ? 1.0 : (P553.w > 0.5 ? clamp(P553.x, 0.0, 2.0) : 0.0);
    g_mbK = (qP[21].z != 0.0 && IniParams.Load(int2(155, 0)).x > 0.5) ? 0.9 * mb : 0.0; }   // sin historia (corte, primer cuadro): un salto
  float3 Pc = PosV(uv, z0);
  float3 Nc = DecN(uv);
  // (01/11) superficies finas de dos caras (red del arco, carteles, pelo): el G-buffer trae la normal de la cara de atras
  // (mirando hacia el fondo) y el pixel recibia la luz de todo lo que tiene detras -> red casi blanca. Se da vuelta hacia la camara.
  if (dot(Nc, -normalize(Pc)) < -0.2) Nc = -Nc;
  bool skipTurf = P42.w > 0.5;
  float rPx = min(Rg * pxm, 320.0);
  float4 acc = 0;
  if (rPx >= 3.0) {
    // (31/10) x336 = muestras cercanas por cuadro (8 = como antes, hasta 16: menos ruido y mas definido)
    float x336 = IniParams.Load(int2(336, 0)).x;
    int nN = (int)clamp(x336 > 0.5 ? x336 : 8.0, 4.0, 16.0);
    float aNear = 3.14159265 * rPx * rPx / nN;
    [loop] for (int i = 0; i < nN; i++) {
      float fr = sqrt(frac((i + 0.5) / nN + g_rj));   // (09/12) radio por pixel (antes fr0 * 0.37, igual en toda la pantalla)
      float ang = i * 2.39996323 + rot;
      acc += SampleV2(uv, uv + float2(cos(ang), sin(ang)) * fr * rPx * m_renderBuffer.zw, Pc, Nc, aNear, skipTurf);
    }
  }
  float kFar = P315.y > 0 ? P315.y : 0.0;
  if (kFar > 1.01) {
    float rIn = Rg * pxm, rOut = min(Rg * kFar * pxm, 640.0);
    if (rOut > rIn + 4.0) {
      float aFar = 3.14159265 * (rOut * rOut - rIn * rIn) / 4.0;
      float4 accF = 0;
      g_ffCap = lerp(0.08, 0.2, saturate(rPx / 24.0));   // (02/11 c) tope 0.2 en el anillo lejano (antes 0.35)
      [unroll] for (int j = 0; j < 4; j++) {
        float u = frac((j + 0.5) / 4.0 + g_rj2);   // (09/12) por pixel
        float rr = sqrt(rIn * rIn + u * (rOut * rOut - rIn * rIn));
        float ang = j * 1.5707963 + rot * 1.37 + 0.4;
        accF += SampleV2(uv, uv + float2(cos(ang), sin(ang)) * rr * m_renderBuffer.zw, Pc, Nc, aFar, skipTurf);
      }
      acc += accF * (P315.z > 0 ? P315.z : 1.0);
    }
  }
  // (01/11) conservacion de energia: los factores de forma de todo el hemisferio suman 1 como maximo. En pantalla las muestras
  // del fondo (lejos y grandes) se solapan vistas desde el pixel y la suma pasaba de 2 (la red saturaba a blanco).
  acc.rgb /= max(acc.a, 1.0);
  // (03/12 sg9jj5, paso 3) REBOTE TIPO LUMEN: lo que el trazado en pantalla no cubrio del hemisferio (1 - la suma de los factores de
  // forma) se le pregunta al cache del estadio con 2 rayos repartidos por coseno (la historia los promedia): las tribunas, el techo
  // y los carteles iluminados le devuelven luz al jugador y a la cancha aunque esten fuera del cuadro o lejos del radio del rebote.
  // La cancha no (ya la pone w42) ni el cielo (luz de cielo). 569: x on, y fuerza (0 = 0.7). Fila vacia = prendido
  { float4 P569 = IniParams.Load(int2(569, 0)); bool on9 = all(P569 == 0.0) || P569.x > 0.5;
    float missG = 1.0 - saturate(acc.a);
    if (on9 && IniParams.Load(int2(610, 0)).x > 0.5 && missG > 0.02) {
      float4 bx, by, bz; PESStBasis(bx, by, bz);
      float3 pW = PESStToWorld(Pc, bx, by, bz);
      float3 nW = PESStDirToWorld(Nc, bx, by, bz);
      if (abs(pW.x) < 62.0 && abs(pW.z) < 43.0 && pW.y > -1.0 && pW.y < 30.0 && dot(nW, nW) > 1e-6) {   // en la cancha y sus bordes
        nW = normalize(nW);
        float3 t1 = normalize(cross(nW, abs(nW.y) < 0.9 ? float3(0, 1, 0) : float3(1, 0, 0))), t2 = cross(nW, t1);
        float hN = rot * 0.15915494;
        float3 sumS = 0;
        [unroll] for (int rs = 0; rs < 2; rs++) {
          float u1 = frac(hN * 7.31 + (rs + 0.5) * 0.5), u2 = frac(hN + rs * 0.5 + fr0 * 0.37);
          float rr = sqrt(u1), ph = 6.2831853 * u2;
          float3 dW = normalize(t1 * (rr * cos(ph)) + t2 * (rr * sin(ph)) + nW * sqrt(max(1.0 - u1, 0.0)));
          sumS += PESStRadiance(pW + nW * 0.05, dW);
        }
        float kS = (all(P569 == 0.0) || P569.y <= 0.0) ? 0.7 : min(P569.y, 3.0);
        acc.rgb += missG * 0.5 * kS * sumS * max(c[23].z * 2500.0, 0.0);
      }
    }
  }
  return float4(acc.rgb, z0);
}

// (02/11) "Completa" sin pagar 4 veces (Agustin: la caida de FPS es el rebote; "que mantenga la calidad pero se renderice de una
// forma mejor, para ahorrar rendimiento y evitar el ruido"). Con z337 = 1 y una DLL que lo soporta (155.z = 1 + fase) este paso
// corre a media resolucion (costo de "Media") pero cada pixel calcula un pixel EXACTO de la resolucion completa, uno distinto de
// cada bloque de 2x2 en cada cuadro (fase 0..3). El paso 2 (pes_ssgi_tp_ps) lo reconstruye a resolucion completa con la
// profundidad de cada pixel y lo acumula en el tiempo: a los 4 cuadros cada pixel tiene su propio valor (definicion de Completa).
static const int2 kSSGIPhase[4] = { int2(0, 0), int2(1, 1), int2(1, 0), int2(0, 1) };

float4 main(float4 pos : SV_Position, float2 uvIn : TEXCOORD0) : SV_Target0 {
  float2 uv = uvIn;
  float ph155 = IniParams.Load(int2(155, 0)).z;
  if (ph155 > 0.5) {
    float FW, FH; inDepth.GetDimensions(FW, FH);
    float2 pf = floor(pos.xy) * 2.0 + kSSGIPhase[((int)(ph155 + 0.5) - 1) & 3] + 0.5;
    pf = min(pf, float2(FW, FH) - 0.5);
    uv = pf / float2(FW, FH);
    pos.xy = pf;                                                // el patron de giro de las muestras, por pixel de la resolucion completa
  }
  float d0 = inDepth.SampleLevel(sPoint, uv, 0).x;
  if (d0 < 1e-6) return 0.0;                                    // cielo
  float z0 = LinZ(uv);
  float zMax = IniParams.Load(int2(337, 0)).y; zMax = zMax > 1.0 ? zMax : 90.0;   // (31/10) y337 distancia maxima
  if (z0 < 0.1 || z0 > zMax) return float4(0, 0, 0, max(z0, 0.0));
  float4 P10 = IniParams.Load(int2(10, 0)), P153 = IniParams.Load(int2(153, 0)), P155 = IniParams.Load(int2(155, 0));
  float Rg = (P10.w > 0 ? P10.w : 1.6) * (P153.y > 0 ? P153.y : 1.5);
  float3 Pc = PosV(uv, z0);
  float3 Nc = DecN(uv);
  float pxm = 1.0 / max(2.0 * abs(c[21].x) * z0 * m_renderBuffer.z, 1e-5);   // pixeles (resolucion completa) por metro
  float rPx = min(Rg * pxm, 320.0);
  if (rPx < 3.0 && IniParams.Load(int2(315, 0)).x <= 0.5) return float4(0, 0, 0, z0);
  float fr0 = frac(P155.y * 0.618034);
  // (09/12 hkc1ax) IGN corrido de lugar cada cuadro + radio por pixel con pcg (ver PESPcg): sin rayas diagonales fijas
  float fi = fmod(P155.y, 64.0);
  float rot = 6.2831853 * PESIgn(pos.xy + 5.588238 * fi);
  { uint hh = PESPcg((uint)pos.x + (uint)pos.y * 4099u + (uint)P155.y * 6151u);
    g_rj = (hh & 0xffffu) * (1.0 / 65536.0); g_rj2 = (hh >> 16) * (1.0 / 65536.0); }
  if (IniParams.Load(int2(315, 0)).x > 0.5) return mainV2(pos, uv, z0, Rg, fr0, rot, pxm);
  float3 acc = 0;
  [unroll] for (int i = 0; i < 8; i++) {
    float fr = 0.08 + 0.92 * sqrt(frac((i + 0.5) / 8.0 + fr0 * 0.37));
    float ang = i * 2.39996323 + rot;
    float2 uvS = uv + float2(cos(ang), sin(ang)) * fr * rPx * m_renderBuffer.zw;
    if (any(uvS < 0.0) || any(uvS > 1.0)) continue;
    float zS = LinZ(uvS);
    float3 Ps = PosV(uvS, zS);
    float3 dv = Ps - Pc; float dist = length(dv) + 1e-4; float3 dir = dv / dist;
    float cosC = saturate(dot(Nc, dir));
    float cosS = saturate(dot(DecN(uvS), -dir));
    float fall = 1.0 / (1.0 + 4.0 * (dist / Rg) * (dist / Rg));
    float3 Ls = inAlb.SampleLevel(sPoint, uvS, 0).xyz * inDif.SampleLevel(sPoint, uvS, 0).xyz;
    acc += Ls * (cosC * cosS * fall);
  }
  return float4(acc * (2.2 / 8.0), z0);
}
