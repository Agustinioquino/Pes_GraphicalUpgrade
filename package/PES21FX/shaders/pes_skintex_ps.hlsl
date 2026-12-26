// PES21 FX (13/12 tc7k1c) SSS EN LA TEXTURA - luz del sol en la UV de la cara (ver pes_skintex_gs.hlsli).
// Cada texel del cuadro del jugador guarda la luz difusa del sol que llega a ese punto de la piel, en las MISMAS unidades que la
// pasada del sol (PESSunColor x exposicion x N.L x sombra), y en alfa los milimetros de piel por texel (para difundir en mm reales).
// Sombra: atlas propio de las cabezas (t30, nariz, cejas, orejas, pelo) x shadow map del estadio (t3, gradas y techos; sin lo que
// esta a menos de 25 cm, que ya lo da el atlas). La luz del cielo no entra: la difusion sola de la luz directa es la que se ve.
#define cmp -
Texture1D<float4> IniParams : register(t120);
cbuffer cPSScene : register(b2)
{

  struct
  {
    float4x4 m_projectionView;
    float4x4 m_projection;
    float4x4 m_view;
    float4x4 m_shadowProjection;
    float4x4 m_shadowProjection2;
    float4 m_eyepos;
    float4 m_projectionParam;
    float4 m_viewportSize;
    float4 m_exposure;
    float4 m_fogParam[3];
    float4 m_fogColor;
    float4 m_cameraCenterOffset;
    float4 m_shadowMapResolutions;
  } g_psScene : packoffset(c0);

}
cbuffer cPSLight : register(b3)
{

  struct
  {
    float4 m_lightDir0;
    float4 m_lightColor0;
    float4 m_lightColor1;
    float4 m_lightSourcePos;
    float4 m_lightSourceColor;
    float4 m_lightSourceDir;
    float4 m_lightSourceParam1;
    float4 m_lightSourceParam2;
    float4 m_lightSourceParam3;
    float4 m_lightPos0;
    float4 m_lightParam2;
  } g_psLight : packoffset(c0);

}
Texture2D<float4> g_ShadowTexture : register(t3);
SamplerState g_stPoint : register(s0);
SamplerComparisonState g_stCmp : register(s1);
// (15/12 tc7k1c) b9 = x metros que no cuentan como sombra del mapa del estadio (0 = 25 cm: la cabeza ya esta en el atlas t30; el cuerpo
// usa 3 cm: la manga, el short y el otro brazo si hacen sombra), y 1 = cuerpo (sin el atlas de las cabezas fuera de su caja)
cbuffer PESSkinTexPs : register(b9) { float4 g_stPs; }
#include "pes_common.hlsli"
#include "pes_headshadow.hlsli"

float3 PESSunColor() {
  float3 c = g_psLight.m_lightColor0.xyz;
  float4 S = IniParams.Load(int2(4,0));      // z4 = realismo del sol (0 = original), w4 = intensidad
  bool sunReal = S.z > 0;
  float3 L = normalize(g_psLight.m_lightDir0.xyz);
  float elev = saturate(abs(dot(L, float3(g_psScene.m_view._m10, g_psScene.m_view._m11, g_psScene.m_view._m12))));
  // (24/12) esta pasada corre en el dibujo de la cara (geometria) con la luz de la pasada del sol: la z de una y otra es contraria y la altura
  // cambiaba con la camara. Se usa el sol real del mundo (629); x628 = 1 = como antes
  { float4 R = IniParams.Load(int2(629, 0)); if (IniParams.Load(int2(628, 0)).x < 0.5 && dot(R.xyz, R.xyz) > 0.5) elev = saturate(abs(normalize(R.xyz).y)); }
  float low = 1 - smoothstep(0.10, 0.60, elev);
  float3 tint = lerp(float3(1.0, 0.962, 0.905), float3(1.0, 0.80, 0.60), low);
  const float3 LW = float3(0.2126, 0.7152, 0.0722);
  float lum = dot(c, LW);
  float warmO = c.r / max(c.b, 1e-4);
  float k = (sunReal ? saturate(S.z) : 0.0) * saturate((warmO - 0.85) * 4.0);   // de noche (luz fria de estadio) casi no toca
  float3 res = lerp(c, lum * tint / dot(tint, LW), k);
  res *= (S.w > 0 ? lerp(1.0, S.w, k) : 1.0);
  // PES21 curva del dia (18/10): intensidad y calidez del sol segun su altura (solo sol real, no torres)
  { PESDay dy = PESDayCurve(elev, saturate((warmO - 0.85) * 4.0)); res *= dy.sun; res = PESSunTintFinal(res, dy.warm, elev, saturate((warmO - 0.85) * 4.0)); }   // (20/10) atmosfera fisica x121
  res *= PESDaySunMul(saturate((warmO - 0.85) * 4.0));   // PES21 contraste de dia (x109)
  // PES21 atmosfera (17/10): con el sol bajo el archivo de luz deja el sol muy apagado; y54 lo compensa (solo sol real,
  // no luz de torres), proporcional a lo bajo que esta.
  float4 ATM = IniParams.Load(int2(54,0));
  if (ATM.w > 0.5) { float lowS = 1.0 - smoothstep(0.05, 0.40, elev); float kSun = saturate((warmO - 0.85) * 4.0);
    res *= 1.0 + max(ATM.y, 0.0) * lowS * kSun; }
  return res;
}

// sombra del estadio con el shadow map del juego (las 3 cascadas, mismo armado que la pasada del sol a748), 4 lecturas
float PESSkTexMapShadow(float3 r6) {
  float res = g_psScene.m_shadowMapResolutions.x;
  if (res < 1.0) return 1.0;
  r6.z += g_psScene.m_shadowProjection2._m33;
  float4 p = float4(r6, 1.0);
  float3 s = float3(dot(p, g_psScene.m_shadowProjection._m00_m10_m20_m30), dot(p, g_psScene.m_shadowProjection._m01_m11_m21_m31), dot(p, g_psScene.m_shadowProjection._m02_m12_m22_m32));
  float3 c0 = float3(s.xy, g_psScene.m_shadowProjection2._m30 * (1.0 + s.z));
  float3 c1 = float3(s.xy * g_psScene.m_shadowProjection2._m03 + g_psScene.m_shadowProjection2._m00_m01, 0.0);
  c1.z = g_psScene.m_shadowProjection2._m30 * (1.0 + s.z * g_psScene.m_shadowProjection2._m03 + g_psScene.m_shadowProjection2._m02);
  float3 c2 = float3(s.xy * g_psScene.m_shadowProjection2._m13 + g_psScene.m_shadowProjection2._m10_m11, 0.0);
  c2.z = g_psScene.m_shadowProjection2._m30 * (1.0 + s.z * g_psScene.m_shadowProjection2._m13 + g_psScene.m_shadowProjection2._m12);
  float bound = 1.0 - 6.0 / res; bound *= bound;
  float cas = -1.0; float3 c = 0.0; float casS = 1.0;
  if (all(c0.xy * c0.xy <= bound) && c0.z >= 0.0) { cas = 0.0; c = c0; casS = 1.0; }
  else if (all(c1.xy * c1.xy <= bound) && c1.z >= 0.0) { cas = 1.0; c = c1; casS = g_psScene.m_shadowProjection2._m03; }
  else if (all(c2.xy * c2.xy <= bound) && c2.z >= 0.0) { cas = 2.0; c = c2; casS = g_psScene.m_shadowProjection2._m13; }
  if (cas < 0.0) return 1.0;
  float2 tx = float2(0.5 / res, 0.5 / (3.0 * res));
  float2 uv = float2(min(c.x * 0.5 + 0.5, 1.0 - 2.0 * tx.x), cas / 3.0 + min((0.5 - 0.5 * c.y) / 3.0, 1.0 / 3.0 - 2.0 * tx.y)) + tx;
  // sin lo que esta a menos de 25 cm (la cabeza y el pelo del mismo jugador: ya estan, mas finos, en el atlas)
  float refPerM = max(length(g_psScene.m_shadowProjection._m02_m12_m22) * abs(g_psScene.m_shadowProjection2._m30) * abs(casS), 1e-6);
  float ref = max(1e-6, c.z) + (g_stPs.x > 0.0 ? g_stPs.x : 0.25) * refPerM;
  float2 o = float2(1.0 / res, 1.0 / (3.0 * res));
  float occ = g_ShadowTexture.SampleCmpLevelZero(g_stCmp, uv + float2(-0.5, -0.5) * o, ref).x + g_ShadowTexture.SampleCmpLevelZero(g_stCmp, uv + float2(0.5, -0.5) * o, ref).x
            + g_ShadowTexture.SampleCmpLevelZero(g_stCmp, uv + float2(-0.5, 0.5) * o, ref).x + g_ShadowTexture.SampleCmpLevelZero(g_stCmp, uv + float2(0.5, 0.5) * o, ref).x;
  return 1.0 - occ * 0.25;
}

struct STOut {
  float4 pos : SV_Position;
  float4 cp  : TEXCOORD0;
  float3 pG  : TEXCOORD1;
  float3 nG  : TEXCOORD2;
};
float4 main(STOut i) : SV_Target0 {
  float4 I = IniParams.Load(int2(310, 0));
  // posicion en la vista armada como en la pasada del sol (profundidad del clip -> metros)
  float2 ndc = i.cp.xy / i.cp.w; float d = i.cp.z / i.cp.w;
  float z = g_psScene.m_projectionParam.z / (d - g_psScene.m_projectionParam.w);
  float3 r6 = float3((ndc - g_psScene.m_cameraCenterOffset.xy) * g_psScene.m_projectionParam.xy * z, z);
  float zs = z < 0.0 ? -1.0 : 1.0;
  float3 Pv = r6 * float3((g_psScene.m_projectionParam.x < 0.0 ? -1.0 : 1.0) * zs, (g_psScene.m_projectionParam.y < 0.0 ? -1.0 : 1.0) * zs, zs);   // vista del atlas
  // milimetros de piel por texel (alfa: estiramiento de la UV, para difundir en mm reales en cualquier zona de la cara)
  float mm = 500.0 * (length(ddx(Pv)) + length(ddy(Pv)));
  // la normal del vertice esta en la vista del juego: mismos ejes que Pv salvo el signo de cada uno (constante en el cuadro). El signo
  // sale de comparar la posicion y sus derivadas en las dos vistas (nunca cero a la vez)
  float3 sg = sign(Pv * i.pG + 1.0e4 * (ddx(Pv) * ddx(i.pG) + ddy(Pv) * ddy(i.pG)));
  sg = (sg == 0.0) ? 1.0 : sg;
  float3 N = normalize(i.nG * sg);
  float3 L = normalize(PesHsDirNow(I.yzw));   // (23/12) el sol en la vista de este cuadro, como N
  float nl = dot(N, L);
  float3 E = 0.0;
  if ((int)(I.x + 0.5) > 0 && nl > 0.0) {
    float vis = PESHeadShadowAt(Pv, nl, g_stPoint);
    vis *= PESSkTexMapShadow(r6);
    E = PESSunColor() * g_psScene.m_exposure.zzz * (nl * vis);
  }
  return float4(E, clamp(mm, 0.02, 20.0));
}
