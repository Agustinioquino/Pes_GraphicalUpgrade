// PES21 FX (06/12 55gg2s) - PESTANAS CON HEBRAS 3D (w562 = 2). v3 13/12 (hilo 68b8mw), Agustin: "esas texturas y modelo 3d nuevo
// tenes que acomodarlo para que se sienta mas natural en caida cantidad. reactividad. grosor" + "toma mas de inspiracion las
// pestanas originales del juego y investiga en la web modelos 3d de ojos con pestana". Misma cuenta que tools/pestanas/lash_v3.py
// (vista previa comparativa). Lo nuevo:
//  - PERFIL DE LA ORIGINAL (t26, lo arma la DLL una sola vez por textura, lash3d.cpp LashProfile): R = cobertura pintada, G = largo
//    pintado hacia abajo, B = corrimiento al pico de MECHON pintado mas cercano. Asi cada cara copia sus pestanas originales: los
//    mechones caen donde el juego pinta mechones, hay mas o menos pelos segun lo pintado y miden lo pintado. Sin perfil (todavia no
//    leido o formato raro) se usa la textura directo como antes (sin mechones de la original).
//  - CAIDA: salen a ~75 grados de la piel (hacia afuera de la cara) y despues curvan hacia arriba (abajo: hacia abajo, menos);
//    abanico hacia la sien en el rabillo y hacia la nariz en el lagrimal; los del mismo mechon comparten curva y largo y sus puntas
//    se juntan; ~8 % de pelos sueltos que se cruzan (como en las texturas del juego).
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
#define PES_SEG 8
#define PES_HPI 2            // pelos por instancia: 2 x 18 vertices x 24 escalares = 864 (tope 1024)
#define PES_INST 18          // hasta 36 pelos por triangulo (lado de raiz de ~2 mm x 5.2 por mm x lo pintado x cantidad)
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
Texture2D<float4> tProf : register(t26);     // (13/12) perfil de esa textura armado por la DLL (R cobertura, G largo, B mechon, A = 1)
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

// (13/12 v3) lecturas del perfil de la original (t26, lo arma la DLL); sin perfil, lo mismo leido de la textura (mas caro, sin mechones)
static bool g_prof;
float ProfCov(float u, float v) { return g_prof ? tProf.SampleLevel(sLin, float2(u, v), 0).r : SpotA(u, v); }
float ProfLen(float u, float v) {   // largo pintado desde (u, v) hacia abajo, en v
  if (g_prof) return tProf.SampleLevel(sLin, float2(u, v), 0).g * 0.5;
  float ph = 0.0;
  [loop] for (int s = 1; s <= 24; s++) { if (SpotA(u, v + 0.02 * s) < 0.05) break; ph = 0.02 * s; }
  return ph;
}
float ProfClump(float u, float v) { return g_prof ? (tProf.SampleLevel(sLin, float2(u, v), 0).b - 0.5) / 16.0 : 0.0; }

[instance(PES_INST)]
[maxvertexcount(PES_HPI * (PES_SEG + 1) * 2)]
void main(triangle LashV v[3], uint pid : SV_PrimitiveID, uint inst : SV_GSInstanceID, inout TriangleStream<GSOut> outS)
{
  float4 P = IniParams.Load(int2(562, 0));
  float4 P75 = IniParams.Load(int2(75, 0));
  if (P.w < 1.5) return;
  g_prof = tProf.SampleLevel(sLin, float2(0.5, 0.5), 0).a > 0.5;
  g_useR = tLash.SampleLevel(sLin, float2(0.5, 0.379), 2).a > 0.99 && tLash.SampleLevel(sLin, float2(0.97, 0.985), 2).a > 0.99;
  // el lado de raices: dos vertices con la v mas chica del triangulo (las bandas de la textura cuelgan desde arriba)
  float vmin = min(v[0].uv.y, min(v[1].uv.y, v[2].uv.y));
  uint ia = 3, ib = 3, ic = 3;
  [unroll] for (uint i = 0; i < 3; i++) { if (abs(v[i].uv.y - vmin) < 0.004) { if (ia == 3) ia = i; else ib = i; } else ic = i; }
  if (ib == 3 || ic == 3) return;                                  // un solo vertice arriba: no es lado de raices
  float uA = v[ia].uv.x, uB = v[ib].uv.x;
  if (abs(uB - uA) < 1e-4) return;
  float u0 = min(uA, uB), u1 = max(uA, uB), um = 0.5 * (u0 + u1);
  float dvT = v[ic].uv.y - vmin;
  if (dvT < 0.02) return;
  // raiz de verdad: arriba del lado no hay pelo pintado y abajo si (si arriba hay pelo, es una fila del medio de la tira)
  if (g_prof) { if (ProfCov(um, vmin - 0.012) > 0.12 || ProfCov(um, vmin + 0.25 * dvT) < 0.08) return; }
  else if (BandA(u0, u1, vmin - 0.012) > 0.12 || BandA(u0, u1, vmin + 0.25 * dvT) < 0.08) return;
  float3 P0 = UnprojV(v[0].pos), P1 = UnprojV(v[1].pos), P2 = UnprojV(v[2].pos);
  float zc = (P0.z + P1.z + P2.z) / 3.0;
  if (zc < 0.03) return;
  float vpH = m_viewportSize.y > 16.0 ? m_viewportSize.y : 1080.0;
  // (08/12 esonaq) la regla es la misma que deja ver la tira original (pes_lashhair_near.hlsli): donde no hay hebras esta la tira
  if (!PesLashHairNear(zc, P75.z)) return;
  // mapa uv -> vista del triangulo
  float2 uv0 = v[0].uv, uv1 = v[1].uv, uv2 = v[2].uv;
  float3 e1 = P1 - P0, e2 = P2 - P0;
  float2 d1 = uv1 - uv0, d2 = uv2 - uv0;
  float det = d1.x * d2.y - d2.x * d1.y;
  if (abs(det) < 1e-10) return;
  float3 dPdu = (e1 * d2.y - e2 * d1.y) / det;
  float3 dPdv = (e2 * d1.x - e1 * d2.x) / det;
  float lenU = length(dPdu), lenV = length(dPdv);
  float lenRoot = lenU * (u1 - u0);                                // metros de lado de raiz
  float3 PA = (ia == 0 ? P0 : (ia == 1 ? P1 : P2)), PB = (ib == 0 ? P0 : (ib == 1 ? P1 : P2));
  float3 nA = v[ia].nrm, nB = v[ib].nrm;
  // arriba o abajo: la tira sale hacia arriba de la cabeza (arriba de la vista) o hacia abajo
  float3 upV = float3(m_view[0].y, m_view[1].y, m_view[2].y);
  float3 dS = normalize(dPdv);
  bool lower = dot(dS, upV) < -0.15;
  float3 alongU = dPdu / max(lenU, 1e-9);                          // hacia u = 1 (lagrimal en el trazado del juego)
  // CANTIDAD: pelos por mm (anatomia) x lo pintado de la original aca x x562; mas ralas en el lagrimal
  float covHere = g_prof ? ProfCov(um, vmin + 0.035) : BandA(u0, u1, vmin + 0.035);
  float perMm = (lower ? 3.6 : 5.2) * clamp(covHere / 0.32, 0.45, 1.35) * clamp(1.0 + 0.25 * P.x, 0.5, 2.0);
  perMm *= 1.0 - 0.6 * saturate((um - 0.78) / 0.2);
  uint N = (uint)clamp(round(lenRoot * 1000.0 * perMm), 1.0, (float)(PES_INST * PES_HPI));
  if (inst * PES_HPI >= N) return;
  float pxV0 = 2.0 * abs(zc) / (max(abs(m_projection[1].y), 1e-4) * vpH);   // metros por pixel
  float3 baseCol = float3(0.045, 0.034, 0.028);
  if (!g_useR) { float3 tc = tLash.SampleLevel(sLin, float2(um, vmin + 0.06), 2).rgb;   // color de la cara si la textura lo trae (con la mascara en .r no hay color)
    float lum = dot(tc, float3(0.2126, 0.7152, 0.0722));
    if (lum > 0.005 && lum < 0.35) baseCol = tc; }
  float curlK = clamp(P.y, 0.0, 3.0);
#ifdef PES_SHADOW
  float3 Ls = PesShadowL(zc);
  if (dot(Ls, Ls) < 0.5) return;
#endif
  [loop] for (uint h = 0; h < PES_HPI; h++) {
    uint i = inst * PES_HPI + h;
    if (i >= N) break;
    uint seed = PesHash(pid * 7919u + i * 104729u + 17u);
    float uS = saturate((i + 0.5 + (PesRnd(seed) - 0.5) * 0.8) / (float)N);   // 0..1 a lo largo del lado
    float3 root0 = lerp(PA, PB, uS);
    float3 n = normalize(lerp(nA, nB, uS));                        // normal de la malla (hacia afuera de la cara)
    float uTex = lerp(uA, uB, uS);
    float Lp = max(ProfLen(uTex, vmin + 0.01), 0.04) * lenV;       // largo pintado de la original en este lugar (m)
    float off = ProfClump(uTex, vmin + 0.01);                      // hasta el pico del mechon pintado (en u)
    bool stray = PesRnd(seed) < 0.08;                              // pelos sueltos que se cruzan
    uint cs = PesHash((uint)round((uTex + off) * 400.0) * 31u + (lower ? 1u : 0u));   // semilla del mechon (comparten curva / largo)
    float curlC = (0.75 + 0.5 * PesRnd(cs)) * (lower ? 0.45 : 1.0) * curlK;
    float lenC = 0.85 + 0.3 * PesRnd(cs);
    float clumpS = 0.75 + 0.25 * PesRnd(cs);
    float medial = saturate((uTex - 0.75) / 0.25);
    float L = (1.0 - 0.45 * medial) * Lp * lenC * (0.78 + 0.3 * PesRnd(seed)) * (stray ? 0.75 : 1.0);
    float wB = (lower ? 0.000037 : 0.000055) * (0.8 + 0.4 * PesRnd(seed));   // medio ancho en la raiz (0.075 / 0.11 mm)
    float depth = pow(PesRnd(seed), 0.8) * (lower ? 0.00025 : 0.0005);       // filas de raices hacia el ojo
    float3 root = root0 - n * depth + dS * 0.00015;
    float3 sideHead = normalize(dS - n * dot(dS, n));              // "arriba" del parpado en el plano de la cara (abajo para las de abajo)
    float fanS = (uTex - 0.5) * 2.0;                               // -1 rabillo .. +1 lagrimal
    float fan = sign(fanS) * pow(abs(fanS), 1.4) * 0.55;
    float jit = PesGauss(seed) * (stray ? 0.35 : 0.16);
    float twist = PesGauss(seed) * (stray ? 0.45 : 0.14);
    float lift = 0.22 + 0.08 * PesGauss(seed);                     // sale ~75 grados de la piel
    float tone = floor(PesRnd(seed) * 8.0);
    // LOD estable: un pelo mas fino que el minimo (~1.2 px) queda solo con probabilidad de su ancho (los que quedan engordan)
    if (P75.z < 0.5 && PesRnd(seed) > clamp(wB / max(pxV0 * 0.6, 1e-9) * 1.6, 0.4, 1.0)) continue;
    float3 tipOff = alongU * (off * lenU);                         // a lo largo del parpado hasta el pico del mechon
    float3 p = root;
    float3 pts[PES_SEG + 1]; float3 tans[PES_SEG + 1];
    pts[0] = root;
    [unroll] for (uint k = 0; k < PES_SEG; k++) {
      float t = (k + 0.5) / PES_SEG;
      float3 d = dS + n * (lift * pow(1.0 - t, 1.5) + jit * 0.3) + sideHead * (curlC * 0.95 * pow(t, 1.7))
               + alongU * (fan * (0.25 + t) + twist * (0.3 + t));
      d = normalize(d);
      p += d * L / PES_SEG;
      if (!stray) { float s = saturate((t - 0.3) / 0.7); p += tipOff * (clumpS * s * s * (3.0 - 2.0 * s) * 2.2 / PES_SEG); }
      pts[k + 1] = p; tans[k] = d;
    }
    tans[PES_SEG] = tans[PES_SEG - 1];
    float3 nL = dot(n, -root) < 0.0 ? -n : n;                      // normal del lado de la camara (si no, sale negra)
    // movimiento de pantalla de la raiz (para el TAA / desenfoque)
    float4 cp = v[ia].clipCP * (1.0 - uS) + v[ib].clipCP * uS;
    float2 ww = v[ia].ww * (1.0 - uS) + v[ib].ww * uS;
    float4 q = cp / ww.xxyy;
    q = q * 0.5 + 0.5;
    q = q.zwxy * float4(1, -1, 1, -1) + float4(0, 1, 0, 1);
    float2 motion = q.zw - q.xy;
#ifdef PES_SHADOW
    float nl = abs(dot(Ls, n));
    if (nl < 0.08) continue;
#endif
    [unroll] for (uint ring = 0; ring <= PES_SEG; ring++) {
      float t = (float)ring / (float)PES_SEG;
      float3 pp = pts[ring];
      // tallo parejo hasta el 60 % y punta muy afinada (ultimo 40 %)
      float wid = max(wB * pow(saturate((1.0 - t) / 0.4), 0.7) * (1.0 - 0.12 * t), 0.000004);
      float pxV = 2.0 * abs(pp.z) / (max(abs(m_projection[1].y), 1e-4) * vpH);
      float cov = P75.z > 0.5 ? 1.0 : saturate(wid / max(pxV * 0.75, 1e-9));
      wid = max(wid, pxV * (P75.z > 0.5 ? 1.25 : 0.6));   // medio ancho: minimo ~1.2 px (el TAA lo afina)
#ifdef PES_SHADOW
      { float hgt = abs(dot(pp - root, n)) + L * 0.04 * t;         // la sombra cae sobre el ojo / parpado, corrida segun la luz
        pp = pp - Ls * (hgt / max(nl, 0.25)); wid = wid * 1.8 + hgt * 0.05; }
#endif
      float3 V = normalize(-pp);
      float3 tanR = tans[ring];
      float3 sideV = normalize(cross(tanR, V) + 1e-6);
      [unroll] for (int sd = -1; sd <= 1; sd += 2) {
        GSOut o;
        float side = (float)sd;
        o.pos = ProjV(pp + sideV * wid * side);
        o.nrmV = nL;
        o.col = baseCol * 0.85; o.col2 = baseCol * float3(1.75, 1.55, 1.4);   // raiz casi negra, punta castana (mas clara al afinarse)
#ifdef PES_SHADOW
        o.tw = float3(t, side, 0.6);
#else
        o.tw = float3(t, side, clamp(cov, 0.02, 0.98) + 2.0 * tone);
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
