// PES21 FX (06/12 55gg2s) - PESTANAS CON HEBRAS 3D (w562 = 2). Agustin sobre la tira 3D del 03/12: "se ve mal, muchos pelos muy
// comprimido baja resolucion, pelo muy largo" -> "podrias darle volumen 3d?" -> vista previa con hebras (157 pelos) "perfecto".
// Distinto de las hebras del 04/11 (pes_lash_gs, fila 368, seguian el trazo PINTADO de la textura densa): aca la textura solo sirve
// para encontrar la RAIZ de cada banda y el largo pintado; cada pelo es una hebra procedural (tools/pestanas/vista_previa_3d.py):
//  - la DLL dibuja la tira de pestanas del juego (VS 66917213: parpadeo y gestos; sigue los huesos) con este GS y el PS de las hebras
//    (pes_brow_ps: G-buffer de la cara con normal de tubo, brillo de pelo, marca de pelo = luz, sombras y contraluz del juego);
//    la tira plana original NO se ve (la DLL la dibuja con un PS que descarta).
//  - cada triangulo que tiene un lado en la fila de RAICES de su banda (arriba del lado no hay pelo pintado, abajo si) planta pelos
//    a lo largo de ese lado: arriba ~1 lugar cada 0.29 mm con mechones de 1-3, abajo 1 cada 0.42 mm (casi siempre de a uno).
//    Asi sirve para cualquier trazado de UV de cualquier cara (cada cara trae su face_eyelash_alp propia).
//  - el pelo sale como la tira, se aleja un poco de la cara y se curva hacia arriba (abajo: hacia abajo) en el plano de la tira;
//    cada uno con su angulo; las puntas de un mechon se juntan; largo = 0.75 del largo pintado de esa cara x perfil.
//  - grosor real (0.10 mm arriba, 0.07 abajo) afinado hasta la punta; mas fino que el pixel = cobertura (sin centelleo).
// Fila 562: w = 2 hebras | y = curva (1 = la de la vista previa) | x = cantidad (0 = la de la vista previa; 1 = +25 %...) |
// z = sombra de contacto. (08/12) Se dibujan con el ojo de 30 px o mas en pantalla; mas chico se ve la tira del juego (pes_lashhair_near.hlsli). Con PES_SHADOW: la sombra del pelo sobre el ojo / parpado.
#define PES_SEG 6
#define PES_HPI 3            // pelos por instancia: 3 x 14 vertices x 24 escalares = 1008 (tope 1024)
#define PES_INST 12          // lugares por triangulo (12 x 0.29 mm = 3.5 mm de lado de raiz)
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
[maxvertexcount(PES_HPI * (PES_SEG + 1) * 2)]
void main(triangle LashV v[3], uint pid : SV_PrimitiveID, uint inst : SV_GSInstanceID, inout TriangleStream<GSOut> outS)
{
  float4 P = IniParams.Load(int2(562, 0));
  float4 P75 = IniParams.Load(int2(75, 0));
  if (P.w < 1.5) return;
  // el lado de raices: dos vertices con la v mas chica del triangulo (las bandas de la textura cuelgan desde arriba)
  g_useR = tLash.SampleLevel(sLin, float2(0.5, 0.379), 2).a > 0.99 && tLash.SampleLevel(sLin, float2(0.97, 0.985), 2).a > 0.99;
  float vmin = min(v[0].uv.y, min(v[1].uv.y, v[2].uv.y));
  uint ia = 3, ib = 3, ic = 3;
  [unroll] for (uint i = 0; i < 3; i++) { if (abs(v[i].uv.y - vmin) < 0.004) { if (ia == 3) ia = i; else ib = i; } else ic = i; }
  if (ib == 3 || ic == 3) return;                                  // un solo vertice arriba: no es lado de raices
  float uA = v[ia].uv.x, uB = v[ib].uv.x;
  if (abs(uB - uA) < 1e-4) return;
  float u0 = min(uA, uB), u1 = max(uA, uB);
  float vTip = v[ic].uv.y;
  float dvT = vTip - vmin;
  if (dvT < 0.02) return;
  // raiz de verdad: arriba del lado no hay pelo pintado y abajo si (si arriba hay pelo, es una fila del medio de la tira)
  if (BandA(u0, u1, vmin - 0.012) > 0.12 || BandA(u0, u1, vmin + 0.25 * dvT) < 0.08) return;
  float3 P0 = UnprojV(v[0].pos), P1 = UnprojV(v[1].pos), P2 = UnprojV(v[2].pos);
  float zc = (P0.z + P1.z + P2.z) / 3.0;
  if (zc < 0.03) return;
  float vpH = m_viewportSize.y > 16.0 ? m_viewportSize.y : 1080.0;
  // (07/12) por TAMANO EN PANTALLA, no por metros: las tomas de TV y las repeticiones ven la cara de cerca con zoom desde mas de
  // y75 (2 m en su ini) y ahi la tira ya estaba oculta y las hebras se cortaban. Un ojo de menos de ~12 px de ancho no las dibuja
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
  float lenRoot = length(dPdu) * (u1 - u0);                        // metros de lado de raiz
  float3 PA = (ia == 0 ? P0 : (ia == 1 ? P1 : P2)), PB = (ib == 0 ? P0 : (ib == 1 ? P1 : P2));
  float3 nA = v[ia].nrm, nB = v[ib].nrm;
  // largo pintado (en v) de esta parte de la tira: hasta donde el alfa promedio se corta
  float vPaint = 0.0;
  [loop] for (int s = 1; s <= 24; s++) { float vv = vmin + 0.02 * s; if (BandA(u0, u1, vv) < 0.06) break; vPaint = 0.02 * s; }
  vPaint = max(vPaint, 0.04);
  float paintLen = length(dPdv) * vPaint;                          // metros
  // arriba o abajo: la tira sale hacia arriba de la cabeza (arriba de la vista) o hacia abajo
  float3 upV = float3(m_view[0].y, m_view[1].y, m_view[2].y);
  float3 dS = normalize(dPdv);
  bool lower = dot(dS, upV) < -0.15;
  float spacing = lower ? 0.00042 : 0.00029;
  spacing /= clamp(1.0 + 0.25 * P.x, 0.5, 2.0);                    // x562 = cantidad
  uint nSlots = (uint)clamp(round(lenRoot / spacing), 1.0, (float)PES_INST);
  if (inst >= nSlots) return;
  uint seed = PesHash(pid * 7919u + inst * 104729u + 17u);
  float uS = (inst + 0.5 + (PesRnd(seed) - 0.5) * 0.7) / (float)nSlots;   // 0..1 a lo largo del lado
  float3 root0 = lerp(PA, PB, uS);
  float3 n = normalize(lerp(nA, nB, uS));                          // normal de la malla (hacia afuera de la cara)
  float uTex = lerp(uA, uB, uS);
  // perfil a lo largo del parpado: la textura ya pinta mas largas las del centro / afuera; este pelo toma su largo pintado
  float paintHere = 0.0;
  [loop] for (int s2 = 1; s2 <= 24; s2++) { float vv = vmin + 0.02 * s2; if (SpotA(uTex, vv) < 0.05) break; paintHere = 0.02 * s2; }
  float baseLen = lerp(paintLen, length(dPdv) * max(paintHere, 0.04), 0.5) * 0.75;   // Agustin: "pelo muy largo" -> 0.75 de lo pintado
  // distancia / LOD por pelo (estable)
  float pxV0 = 2.0 * abs(root0.z) / (max(abs(m_projection[1].y), 1e-4) * vpH);   // metros por pixel
  float3 dirLid = normalize((ia < ib ? 1.0 : -1.0) * (PB - PA));  // a lo largo del parpado (signo cualquiera; solo para el angulo)
  float3 sideHead = normalize(dS - n * dot(dS, n));                // "arriba" del parpado en el plano de la cara (abajo para las de abajo)
  uint nH = 1;
  { float r = PesRnd(seed); nH = lower ? (r < 0.25 ? 2u : 1u) : (r < 0.4 ? 1u : (r < 0.8 ? 2u : 3u)); }
  float lean = PesGauss(seed) * 0.15;
  float3 clumpTip = 0; bool haveTip = false;
  float3 baseCol = float3(0.045, 0.034, 0.028);
  if (!g_useR) { float3 tc = tLash.SampleLevel(sLin, float2(uTex, vmin + 0.3 * vPaint), 2).rgb;   // color de la cara si la textura lo trae (con la mascara en .r no hay color)
    float lum = dot(tc, float3(0.2126, 0.7152, 0.0722));
    if (lum > 0.005 && lum < 0.35) baseCol = tc; }
  float4 cp = v[ia].clipCP * (1.0 - uS) + v[ib].clipCP * uS;
  float2 ww = v[ia].ww * (1.0 - uS) + v[ib].ww * uS;
  float4 q = cp / ww.xxyy;
  q = q * 0.5 + 0.5;
  q = q.zwxy * float4(1, -1, 1, -1) + float4(0, 1, 0, 1);
  float2 motion = q.zw - q.xy;
  float curlK = clamp(P.y, 0.0, 3.0);
#ifdef PES_SHADOW
  float3 Ls = PesShadowL(root0.z);
  float nl = abs(dot(Ls, n));
  if (dot(Ls, Ls) < 0.5 || nl < 0.08) return;
#endif
  [loop] for (uint h = 0; h < nH; h++) {
    float L = baseLen * lerp(0.7, 1.12, PesRnd(seed)) * (lower ? 1.0 : 1.0);
    float wB = (lower ? 0.000035 : 0.0000525) * lerp(0.85, 1.15, PesRnd(seed));   // medio ancho en la raiz (0.07 / 0.105 mm)
    float depth = PesRnd(seed) * (lower ? 0.00015 : 0.00035);       // filas de raices: un poco hacia adentro del parpado
    float3 root = root0 + dirLid * (h * 0.4 * spacing) - n * depth + dS * 0.0002;
    float jit = PesGauss(seed) * 0.22, twist = PesGauss(seed) * 0.18;
    float curl = lerp(0.55, 1.05, PesRnd(seed)) * (lower ? 0.5 : 1.0) * curlK;
    float tone = floor(PesRnd(seed) * 8.0);
    // LOD estable: un pelo mas fino que el minimo (~1.2 px) queda solo con probabilidad de su ancho (los que quedan engordan)
    if (P75.z < 0.5 && PesRnd(seed) > clamp(wB / max(pxV0 * 0.6, 1e-9) * 1.6, 0.4, 1.0)) continue;
    float3 p = root, dPrev = dS;
    float3 pts[PES_SEG + 1]; float3 tans[PES_SEG + 1];
    pts[0] = root;
    [unroll] for (uint k = 0; k < PES_SEG; k++) {
      float t = (k + 0.5) / PES_SEG;
      float3 d = dS + sideHead * (curl * 0.9 * pow(t, 1.6)) + n * (0.3 * t + jit * 0.35) + dirLid * (lean * t + twist * (0.4 + t));
      d = normalize(d);
      p += d * L / PES_SEG;
      if (haveTip && t > 0.45) p += (clumpTip - p) * 0.06 * (t - 0.45) * PES_SEG / 6.0;
      pts[k + 1] = p; tans[k] = d;
    }
    tans[PES_SEG] = tans[PES_SEG - 1];
    if (!haveTip) { clumpTip = pts[PES_SEG]; haveTip = true; }
    float3 nL = dot(n, -root) < 0.0 ? -n : n;                      // normal del lado de la camara (si no, sale negra)
    [unroll] for (uint ring = 0; ring <= PES_SEG; ring++) {
      float t = (float)ring / (float)PES_SEG;
      float3 pp = pts[ring];
      float wid = max(wB * pow(1.0 - t, 0.85), 0.000006);
      float pxV = 2.0 * abs(pp.z) / (max(abs(m_projection[1].y), 1e-4) * vpH);
      float cov = P75.z > 0.5 ? 1.0 : saturate(wid / max(pxV * 0.75, 1e-9));
      wid = max(wid, pxV * (P75.z > 0.5 ? 1.25 : 0.6));   // medio ancho: minimo ~1.2 px (el TAA lo afina)
#ifdef PES_SHADOW
      { float hgt = abs(dot(pp - root, n)) + L * 0.04 * t;         // la sombra cae sobre el ojo / parpado, corrida segun la luz
        pp = pp - Ls * (hgt / max(nl, 0.25)); wid = wid * 1.8 + hgt * 0.05; }
#endif
      float3 V = normalize(-pp);
      float3 tanR = ring < PES_SEG ? tans[ring] : tans[PES_SEG - 1];
      float3 sideV = normalize(cross(tanR, V) + 1e-6);
      [unroll] for (int sd = -1; sd <= 1; sd += 2) {
        GSOut o;
        float side = (float)sd;
        o.pos = ProjV(pp + sideV * wid * side);
        o.nrmV = nL;
        o.col = baseCol * 0.9; o.col2 = baseCol * float3(1.6, 1.45, 1.35);   // raiz casi negra, punta castano oscuro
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
