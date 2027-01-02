// PES21 FX (06/12 55gg2s) - PESTANAS CON HEBRAS 3D (w562 = 2). v3 13/12 (hilo 68b8mw), Agustin: "esas texturas y modelo 3d nuevo
// tenes que acomodarlo para que se sienta mas natural en caida cantidad. reactividad. grosor" + "toma mas de inspiracion las
// pestanas originales del juego y investiga en la web modelos 3d de ojos con pestana". Misma cuenta que tools/pestanas/lash_v3.py
// (vista previa comparativa). Lo nuevo:
//  - PERFIL DE LA ORIGINAL (t26, lo arma la DLL una sola vez por textura, lash3d.cpp LashProfile): R = cobertura pintada, G = largo
//    pintado hacia abajo, B = corrimiento al pico de MECHON pintado mas cercano. Asi cada cara copia sus pestanas originales: los
//    mechones caen donde el juego pinta mechones, hay mas o menos pelos segun lo pintado y miden lo pintado. Sin perfil (todavia no
//    leido o formato raro) se usa la textura directo como antes (sin mechones de la original).
//  - CAIDA (13/12 23:39, Agustin: "que las pestanas nuevas respeten la posicion y orientacion de los vertices de los eye lash
//    originales"): cada pelo es una curva en el espacio UV de la tira del juego y se dibuja SOBRE la tira. Cada celda de la malla
//    (triangulo con 2 vertices en su fila de arriba) dibuja el tramo de cada pelo que cruza sus filas con su propio mapa UV ->
//    posicion: el pelo copia la posicion, la inclinacion y los quiebres de la malla original de esa cara (y su parpadeo y gestos).
//    Dentro de la tira: abanico hacia la sien en el rabillo y hacia la nariz en el lagrimal; las puntas de un mechon se acercan al
//    mechon pintado; ~8 % de pelos sueltos que se cruzan. Fuera de la tira solo 0.1 mm de volumen. A = 1 - distancia en v a la fila
//    de raices de la banda (canal nuevo del perfil).
//  - COLOR (13/12 23:42, Agustin: "el color un poco mas natural"): castano oscuro en lugar de casi negro, punta mas clara y translucida.
//  - CANTIDAD: arriba ~5.2 por mm, abajo ~3.6 (anatomia: 90-160 arriba en 5-6 filas, 75-80 abajo en 3-4) x lo pintado de la
//    original en ese lugar; mas ralas en el lagrimal. Filas: raices hasta 0.5 mm hacia el ojo (arriba) / 0.25 mm (abajo).
//  - GROSOR: tallo de 0.11 mm arriba / 0.075 mm abajo, parejo hasta el 60 % y punta muy afinada en el ultimo 40 %.
// Distinto de las hebras del 04/11 (pes_lash_gs, fila 368, seguian el trazo PINTADO de la textura densa).
//  - la DLL dibuja la tira de pestanas del juego (VS 66917213: parpadeo y gestos; sigue los huesos) con este GS y el PS de las hebras
//    (pes_brow_ps: G-buffer de la cara con normal de tubo, brillo de pelo, marca de pelo = luz, sombras y contraluz del juego).
//  - cada triangulo que tiene un lado en la fila de RAICES de su banda (arriba del lado no hay pelo pintado, abajo si) planta pelos
//    a lo largo de ese lado. Sirve para cualquier trazado de UV de cualquier cara (cada cara trae su face_eyelash_alp propia).
// Fila 562: w = 2 hebras | y = curva (1 = la de la vista previa) | x = cantidad (0 = la de la vista previa; 1 = +25 %...) |
// z = sombra de contacto. (08/12) Se dibujan con el ojo de 30 px o mas en pantalla; mas chico se ve la tira del juego (pes_lashhair_near.hlsli). Con PES_SHADOW: la sombra del pelo sobre el ojo / parpado.
// (14/12 07:43, Agustin: "que sea un modelo 3d real y no un plano en textura, fijate que algunos pelos quedaron flotando") v4:
// la v3 dibujaba cada pelo por tramos SOBRE cada celda de la tira (el plano de la textura) y cada celda extrapolaba solo su
// triangulo de arriba: entre filas el tramo no empalmaba (pelos cortados / flotando) y todos quedaban en la sabana de la tira.
// Ahora cada pelo es un TUBO 3D ENTERO que dibuja solo la celda de su raiz: raiz pegada al borde de la tira (el borde del parpado),
// sale en la direccion de la tira original en ese lugar (respeta posicion / orientacion de la original y sigue parpadeo y gestos),
// cada pelo con su propio angulo de salida (filas a distinta altura) y abanico, y se curva en 3D hacia arriba (abajo: hacia abajo)
// cada vez mas hacia la punta. Bandas pintadas que empiezan en medio de la tira (pelos flotando de la original) no plantan pelos.
#define PES_SEG4 8           // tramos por pelo (el pelo entero en una celda)
#define PES_HPI 2            // pelos por instancia: 2 x 18 vertices x 24 escalares = 864 (tope 1024)
#define PES_INST 17          // hasta 34 lugares de pelo por celda (111009: 33 como mucho)
#define PES_ANG_UP 0.45      // cuanto gira la punta en todo el largo (radianes: ~26 grados arriba, ~17 abajo)
#define PES_ANG_LO 0.35
// (14/12 07:55, Agustin: "las pestanas de abajo no me convencen, mira las originales y adaptalas al 3d tomando eso como inspiracion")
// las de abajo originales: mechones en cuna (4-7 pelos que se juntan en la punta) cada ~1.5 mm, inclinados hacia la sien, tupidas
#define PES_LO_KEEP 1.6      // cantidad abajo (antes 0.85)
#define PES_LO_CLUMP 0.35    // se suma a la fuerza del mechon (0.45..0.65 -> 0.80..0.95)
#define PES_LO_SLANT 0.35    // inclinacion hacia la sien (u = 0)
#define PES_ELEV_UP 0.12     // desvio del angulo de salida entre pelos (filas)
#define PES_ELEV_LO 0.08
// (14/12 07:02, Agustin: "se ven pobres, pequenas, de baja calidad y poca cantidad") v3b: mas pelos, mas largos (pasan el borde de
// la tira, que cortaba las puntas), mas gruesos y con la punta despegada de la tira (volumen). Misma cuenta en tools/pestanas/lash_v3.py.
#define PES_DENS 2.4         // v3d 07:05 "la original es mejor": entre v3 (2.7) y v3c (1.7)
#define PES_EXT_UP 1.00      // (v4) de frente el tubo 3D curvado hacia arriba se ve mas largo que el plano
#define PES_EXT_LO 1.15      // (14/12 07:55) abajo como la original: mas largas, en mechones y tupidas
#define PES_W_UP 0.000085    // medio ancho en la raiz: se lee de frente (v3 0.000055)
#define PES_W_LO 0.000065    // (v3 0.000037)
#define PES_CURL_UP 0.18
#define PES_CURL_LO 0.08
#define PES_KSLOT 267.0      // lugares de pelo por unidad de u (5.2 por mm x ~19 mm de parpado x 1.35 x 2 de margen)
cbuffer cVSScene : register(b2)
{
  float4 m_projectionView[4];
  float4 m_projection[4];
  float4 m_view[4];
  float4 m_shadowProjection[4];
  float4 m_shadowProjection2[4];
  float4 m_eyepos;
  float4 m_projectionParam;
  float4 m_viewportSize;
  float4 m_exposure;
  float4 m_fogParam[3];
  float4 m_fogColor;
  float4 m_cameraCenterOffset;
  float4 m_shadowMapResolutions;
}
Texture1D<float4> IniParams : register(t120);
#include "pes_lashhair_near.hlsli"
#ifdef PES_SHADOW
cbuffer cPSSystem : register(b0)
{
  struct { float4 m_param; float4 m_renderInfo; float4 m_renderBuffer; float4 m_dominantLightDir; float4 m_timeParam; } g_psSystem;
}
#include "pes_brow_light.hlsli"
float3 PesShadowL(float vz) {
  return PesBrowLightDir(m_view[0].xyz, m_view[1].xyz, m_view[2].xyz, g_psSystem.m_dominantLightDir.xyz, vz);
}
#endif
Texture2D<float4> tLash : register(t0);      // la textura de pestanas de ESTA cara (solo para hallar raices y largo)
Texture2D<float4> tProf : register(t26);     // (13/12) perfil de esa textura armado por la DLL (R cobertura, G largo, B mechon, A = 1 - distancia a la fila de raices)
SamplerState sLin : register(s0);

struct LashV {   // salida del VS 66917213 (en este orden)
  float4 pos : SV_Position0;
  float4 c1 : COLOR0;
  float2 uv : TEXCOORD0;
  float2 ww : TEXCOORD9;
  float3 tng : TEXCOORD5;
  float3 btg : TEXCOORD6;
  float3 nrm : TEXCOORD7;
  float4 clipCP : TEXCOORD8;
};

struct GSOut {   // igual que la entrada de pes_brow_ps.hlsl
  float4 pos : SV_Position;
  float3 nrmV : TEXCOORD0;
  float3 col : TEXCOORD1;
  float3 tw : TEXCOORD2;
  float2 motion : TEXCOORD3;
  float3 viewV : TEXCOORD4;
  float3 col2 : TEXCOORD5;
  float3 tanV : TEXCOORD6;
};

uint PesHash(uint v) { uint s = v * 747796405u + 2891336453u; uint w = ((s >> ((s >> 28u) + 4u)) ^ s) * 277803737u; return (w >> 22u) ^ w; }
float PesRnd(inout uint s) { s = PesHash(s); return (float)(s & 0xffffff) / 16777216.0; }
float PesGauss(inout uint s) { float a = PesRnd(s), b = PesRnd(s); return (a + b - 1.0) * 1.73; }   // ~N(0,1) barato

float4 ProjV(float3 p) {
  float4 h = float4(p, 1);
  return float4(dot(h, m_projection[0]), dot(h, m_projection[1]), dot(h, m_projection[2]), dot(h, m_projection[3]));
}
float3 UnprojV(float4 c) {
  float3 r0 = m_projection[0].xyz, r1 = m_projection[1].xyz, r3 = m_projection[3].xyz;
  float3 b = float3(c.x - m_projection[0].w, c.y - m_projection[1].w, c.w - m_projection[3].w);
  float3 c0 = cross(r1, r3), c1 = cross(r3, r0), c2 = cross(r0, r1);
  float det = dot(r0, c0);
  if (abs(det) < 1e-12) return float3(0, 0, 0);
  return (c0 * b.x + c1 * b.y + c2 * b.z) / det;
}
// (07/12, Agustin: "las hebras no siguen donde estan las pestanas originales, entonces no se ven") la mascara de pelos esta en el
// ALFA (BC3, comun 512x256 con mips; la propia de 111009 512x512 con 1 mip, leidas en la PC). Por si alguna cara trae una textura
// sin alfa (BC1 / BC4: alfa = 1 en toda la textura, y entonces ninguna fila pasaria como raices): si en dos lugares que siempre
// estan vacios (el hueco entre las bandas y la esquina de abajo) el alfa es 1, la mascara se lee del rojo
static bool g_useR;
float LA(float2 uv, float mip) { float4 t = tLash.SampleLevel(sLin, uv, mip); return g_useR ? t.r : t.a; }
// alfa promedio de la tira en (u0..u1, v): lo pintado, sin el detalle de cada pelo. (07/12) la textura PROPIA de las caras reales
// (111009: 512x512 BC3) trae UN SOLO mip: el mip 2 no existe y 4 muestras puntuales caian entre pelos -> la fila de raices no se
// encontraba. Ahora 12 muestras a lo ancho x 2 alturas (sirve con o sin mips)
float BandA(float u0, float u1, float v) {
  float a = 0;
  [unroll] for (int k = 0; k < 12; k++) {
    float u = lerp(u0, u1, (k + 0.5) / 12.0);
    a += LA(float2(u, v - 0.003), 2) + LA(float2(u, v + 0.003), 2);
  }
  return a / 24.0;
}
// lo mismo alrededor de un pelo (+-0.012 de u)
float SpotA(float u, float v) {
  float a = 0;
  [unroll] for (int k = 0; k < 6; k++) a += LA(float2(u + (k - 2.5) * 0.004, v), 2);
  return a / 6.0;
}

[instance(PES_INST)]
[maxvertexcount(PES_HPI * (PES_SEG4 + 1) * 2)]
void main(triangle LashV v[3], uint pid : SV_PrimitiveID, uint inst : SV_GSInstanceID, inout TriangleStream<GSOut> outS)
{
  float4 P = IniParams.Load(int2(562, 0));
  float4 P75 = IniParams.Load(int2(75, 0));
  if (P.w < 1.5) return;
  bool prof = tProf.SampleLevel(sLin, float2(0.5, 0.5), 0).a > 0.25;   // con perfil A >= 0.51; sin textura puesta = 0
  g_useR = tLash.SampleLevel(sLin, float2(0.5, 0.379), 2).a > 0.99 && tLash.SampleLevel(sLin, float2(0.97, 0.985), 2).a > 0.99;
  // la celda: triangulo con dos vertices en su fila de arriba (las bandas de la textura cuelgan desde arriba)
  float vmin = min(v[0].uv.y, min(v[1].uv.y, v[2].uv.y));
  uint ia = 3, ib = 3, ic = 3;
  [unroll] for (uint i = 0; i < 3; i++) { if (abs(v[i].uv.y - vmin) < 0.004) { if (ia == 3) ia = i; else ib = i; } else ic = i; }
  if (ib == 3 || ic == 3) return;
  float uA = v[ia].uv.x, uB = v[ib].uv.x;
  if (abs(uB - uA) < 1e-4) return;
  float u0 = min(uA, uB), u1 = max(uA, uB);
  float dvT = v[ic].uv.y - vmin;
  if (dvT < 0.02) return;
  float vBot = vmin + dvT;
  // sin perfil (textura todavia no leida por la DLL o formato raro): solo las celdas de la raiz, como antes (arriba vacio, abajo pintado)
  if (!prof && (BandA(u0, u1, vmin - 0.012) > 0.12 || BandA(u0, u1, vmin + 0.25 * dvT) < 0.08)) return;
  float3 P0 = UnprojV(v[0].pos), P1 = UnprojV(v[1].pos), P2 = UnprojV(v[2].pos);
  float zc = (P0.z + P1.z + P2.z) / 3.0;
  if (zc < 0.03) return;
  float vpH = m_viewportSize.y > 16.0 ? m_viewportSize.y : 1080.0;
  // (08/12 esonaq) la regla es la misma que deja ver la tira original (pes_lashhair_near.hlsli): donde no hay hebras esta la tira
  if (!PesLashHairNear(zc, P75.z)) return;
  // mapa uv -> vista de la celda
  float2 uv0 = v[0].uv;
  float3 e1 = P1 - P0, e2 = P2 - P0;
  float2 d1 = v[1].uv - uv0, d2 = v[2].uv - uv0;
  float det = d1.x * d2.y - d2.x * d1.y;
  if (abs(det) < 1e-10) return;
  float3 dPdu = (e1 * d2.y - e2 * d1.y) / det;
  float3 dPdv = (e2 * d1.x - e1 * d2.x) / det;
  float lenU = length(dPdu), lenV = length(dPdv);
  float3 fn = normalize(cross(dPdu, dPdv));                        // normal de la celda (el poco volumen fuera de la tira)
  float3 upV = float3(m_view[0].y, m_view[1].y, m_view[2].y);
  bool lower = dot(dPdv / max(lenV, 1e-9), upV) < -0.15;           // la tira de abajo cuelga hacia abajo de la cabeza
  float3 nV = normalize(v[0].nrm + v[1].nrm + v[2].nrm);           // normal de la malla (la luz de las hebras, como la tira)
  float3 nL = dot(nV, -P0) < 0.0 ? -nV : nV;                       // del lado de la camara (si no, sale negra)
  float asp = lenV / max(lenU, 1e-9);                              // de v a u con la misma distancia sobre la tira
  int k0 = (int)ceil(u0 * PES_KSLOT), k1 = (int)ceil(u1 * PES_KSLOT);
  float pxV0 = 2.0 * abs(zc) / (max(abs(m_projection[1].y), 1e-4) * vpH);   // metros por pixel
  float amount = clamp(1.0 + 0.25 * P.x, 0.5, 2.0);
  float spread = clamp(P.y, 0.0, 3.0) / 0.74;                      // y562 (su ini: 0.74) = cuanto se abren en abanico / se cruzan
#ifdef PES_SHADOW
  float3 Ls = PesShadowL(zc);
  // (13/12 23:53, Agustin: "que tome bien el sol y no se mezcle mal con otras sombras") la sombra solo cae donde el parpado MIRA a
  // la luz (lado visible, nL): si el parpado le da la espalda al sol ya esta en sombra y no se oscurece dos veces. Entra suave desde
  // que la luz roza la piel (0.10) hasta 0.45 de N.L.
  float nlS = dot(Ls, nL);
  float nl = max(nlS, 0.0);
  float sunK = smoothstep(0.10, 0.45, nlS);
  if (dot(Ls, Ls) < 0.5 || nlS < 0.10) return;
#endif
  // movimiento de pantalla de la celda (para el TAA / desenfoque)
  float4 cp = (v[0].clipCP + v[1].clipCP + v[2].clipCP) / 3.0;
  float2 ww = (v[0].ww + v[1].ww + v[2].ww) / 3.0;
  float4 q = cp / ww.xxyy;
  q = q * 0.5 + 0.5;
  q = q.zwxy * float4(1, -1, 1, -1) + float4(0, 1, 0, 1);
  float2 motion = q.zw - q.xy;
  [loop] for (uint h = 0; h < PES_HPI; h++) {
    int k = k0 + (int)(inst * PES_HPI + h);
    if (k >= k1) break;
    uint seed = PesHash((uint)k * 7919u + (lower ? 104729u : 0u) + 17u);   // el mismo pelo desde cualquier celda
    float uR = (k + 0.5 + (PesRnd(seed) - 0.5) * 0.8) / PES_KSLOT;
    float vS = vmin + 0.5 * dvT;
    float vTop = vmin; float cov = 0.32; float vLen0 = 0.04; float off = 0.0;
    if (prof) {
      float dist = 1.0 - tProf.SampleLevel(sLin, float2(uR, vS), 0).a;
      if (dist <= 0.0) continue;                                   // fuera de las bandas pintadas
      vTop = vS - dist;                                            // fila de raices de la banda
      if (!(vTop <= vmin + 0.03 && vmin - vTop < 0.06)) continue;  // (v4) solo la celda de la raiz dibuja (el pelo entero)
      // y solo bandas que empiezan en el BORDE de la tira (parpado): arriba de la raiz tiene que haber hueco sin pintar
      if (vTop > 0.04 && tProf.SampleLevel(sLin, float2(uR, vTop - 0.04), 0).r > 0.10) continue;
      float4 pt = tProf.SampleLevel(sLin, float2(uR, vTop + 0.03), 0);
      cov = pt.r; vLen0 = max(pt.g * 0.5 + 0.02, 0.04); off = (pt.b - 0.5) / 16.0;
    } else {
      cov = SpotA(uR, vmin + 0.035);
      float ph = 0.0;
      [loop] for (int s2 = 1; s2 <= 24; s2++) { if (SpotA(uR, vmin + 0.02 * s2) < 0.05) break; ph = 0.02 * s2; }
      vLen0 = max(ph, 0.04);
    }
    float keep = (lower ? PES_LO_KEEP : 1.0) * clamp(cov / 0.32, 0.45, 1.35) * amount / PES_DENS;
    keep *= 1.0 - (lower ? 0.3 : 0.6) * saturate((uR - 0.78) / 0.2);   // lagrimal: mas ralas (abajo menos: la original sigue con mechones)
    if (PesRnd(seed) > keep) continue;
    bool stray = PesRnd(seed) < 0.08;                              // pelos sueltos que se cruzan
    uint cs = PesHash((uint)round((uR + off) * 400.0) * 31u + (lower ? 1u : 0u));   // semilla del mechon
    float lenC = 0.85 + 0.3 * PesRnd(cs);
    float clumpS = 0.45 + 0.2 * PesRnd(cs);
    if (lower) clumpS = min(clumpS + PES_LO_CLUMP, 0.95);           // abajo: mechones en cuna como la original
    float medial = saturate((uR - 0.75) / 0.25);
    float vLenS = (1.0 - (lower ? 0.25 : 0.45) * medial) * vLen0 * lenC * (0.78 + 0.3 * PesRnd(seed)) * (stray ? 0.75 : 1.0);   // largo pintado
    float Lm = vLenS * (lower ? PES_EXT_LO : PES_EXT_UP) * lenV;   // largo en metros
    float wB = (lower ? PES_W_LO : PES_W_UP) * (0.8 + 0.4 * PesRnd(seed));   // medio ancho en la raiz
    wB *= clamp(Lm / 0.003, 0.5, 1.0);                              // los cortos (lagrimal) tambien mas finos: no quedan puntos
    float fanS = (uR - 0.5) * 2.0;                                 // -1 rabillo .. +1 lagrimal
    float fan = sign(fanS) * pow(abs(fanS), 1.4) * 0.30 * spread;
    float twist = PesGauss(seed) * (stray ? 0.3 : 0.12) * spread;
    float elev = PesGauss(seed) * (lower ? PES_ELEV_LO : PES_ELEV_UP) * (stray ? 2.0 : 1.0);
    float ang = (lower ? PES_ANG_LO : PES_ANG_UP) * (0.75 + 0.5 * PesRnd(seed)) * clamp(P.y / 0.74, 0.5, 2.0);
    float depth = PesRnd(seed) * (lower ? 0.00025 : 0.0004);       // filas: raices un poco mas adentro del borde
    float tone = floor(PesRnd(seed) * 8.0);
    // LOD estable: un pelo mas fino que el minimo (~1.2 px) queda solo con probabilidad de su ancho (los que quedan engordan)
    if (P75.z < 0.5 && PesRnd(seed) > clamp(wB / max(pxV0 * 0.6, 1e-9) * 1.6, 0.4, 1.0)) continue;
    // color: castano oscuro; el de la textura de la cara si lo trae (con la mascara en .r no hay color)
    float3 baseCol = float3(0.085, 0.058, 0.044);
    if (!g_useR) { float3 tc = tLash.SampleLevel(sLin, float2(uR, vTop + 0.06), 2).rgb;
      float lum = dot(tc, float3(0.2126, 0.7152, 0.0722));
      if (lum > 0.005 && lum < 0.35) baseCol = lerp(baseCol, tc, 0.6); }
    // el tubo: raiz en el borde de la tira, sale con la direccion de la tira (dPdv) + su angulo propio, gira en 3D hacia cdir
    float3 tL = dPdu / max(lenU, 1e-9), d0 = dPdv / max(lenV, 1e-9);
    float3 dir0 = normalize(d0 * cos(elev) + fn * sin(elev) + tL * (0.55 * fan + 0.45 * twist - (lower ? PES_LO_SLANT : 0.0)));
    float3 cdir = lower ? -upV : upV;
    cdir = cdir - dir0 * dot(cdir, dir0);
    cdir = dot(cdir, cdir) > 1e-6 ? normalize(cdir) : fn;
    float3 pull = stray ? float3(0, 0, 0) : tL * (off * clumpS * lenU);   // las puntas de un mechon se juntan
    float3 root = P0 + dPdu * (uR - uv0.x) + dPdv * (max(vTop, vmin) - uv0.y) - fn * (0.3 * depth);
    float3 pts[PES_SEG4 + 1];
    pts[0] = root;
    float3 pc = root;
    [unroll] for (uint j = 1; j <= PES_SEG4; j++) {
      float tm = ((float)j - 0.5) / PES_SEG4, t = (float)j / PES_SEG4;
      float a = ang * pow(tm, 1.5);
      pc += normalize(dir0 * cos(a) + cdir * sin(a)) * (Lm / PES_SEG4);
      pts[j] = pc + pull * smoothstep(0.3, 1.0, t);
    }
    [unroll] for (uint ring = 0; ring <= PES_SEG4; ring++) {
      float t = (float)ring / PES_SEG4;
      float3 pp = pts[ring];
      float3 tanR = normalize(pts[min(ring + 1, PES_SEG4)] - pts[ring > 0 ? ring - 1 : 0]);
      // tallo parejo hasta el 60 % y punta muy afinada (ultimo 40 %)
      float wid = max(wB * pow(saturate((1.0 - t) / 0.4), 0.7) * (1.0 - 0.12 * t), 0.000004);
      float pxV = 2.0 * abs(pp.z) / (max(abs(m_projection[1].y), 1e-4) * vpH);
      float cv = P75.z > 0.5 ? 1.0 : saturate(wid / max(pxV * 0.75, 1e-9));
      wid = max(wid, pxV * (P75.z > 0.5 ? 1.25 : 0.6));   // medio ancho: minimo ~1.2 px (el TAA lo afina)
#ifdef PES_SHADOW
      { float hgt = 0.0004 + t * Lm * 0.35;                        // la sombra cae sobre el ojo / parpado, corrida segun la luz
        pp = pp - Ls * (hgt / max(nl, 0.25)); wid = wid * 1.4 + hgt * 0.04; }   // (13/12) menos ancha: antes 1.8 (se apilaban)
#endif
      float3 V = normalize(-pp);
      float3 sideV = normalize(cross(tanR, V) + 1e-6);
      [unroll] for (int sd = -1; sd <= 1; sd += 2) {
        GSOut o;
        float side = (float)sd;
        o.pos = ProjV(pp + sideV * wid * side);
        o.nrmV = nL;
        o.col = baseCol * 0.8; o.col2 = baseCol * float3(2.1, 1.95, 1.8);   // raiz oscura, punta castana clara
#ifdef PES_SHADOW
        // (13/12 23:53, Agustin: "sombras de las pestanas sin mucha opacidad") 100 + fuerza: pes_browsh_ps toma esta rama solo para
        // pestanas (las cejas siguen igual). Fuerza = sol sobre el parpado x cobertura del pelo (uno fino tapa menos luz).
        o.tw = float3(t, side, 100.0 + saturate(sunK * (0.35 + 0.65 * saturate(wB / max(pxV * 0.75, 1e-9)))));
#else
        o.tw = float3(t, side, clamp(cv, 0.02, 0.98) + 2.0 * tone + 64.0);   // (14/12) + 64 = capa 4: marca de PESTANA para pes_brow_ps (transmision)
#endif
        o.motion = motion;
        o.viewV = V;
        o.tanV = tanR;
        outS.Append(o);
      }
    }
    outS.RestartStrip();
  }
}
