// PES21 FX (20/12, hilo "Mejorar el pelo real de las caras") - PASADA PROPIA DEL PELO CON HEBRAS (fila 802, hairown.cpp).
// Agustin: "no se siente como strand hair real ... realmente a la luz, el desarrollo de cada hebra, el color, la definicion, la barba".
// Por que hacia falta: el juego dibuja las hebras del modelo en su G-buffer, que guarda UN dato por pixel y no tiene transparencia; la
// hebra de Messi mide 0.3 mm y de cerca ocupa menos de un pixel, asi que el juego la pintaba con una trama de puntos (alfa por tramado)
// que despues el antialiasing borroneaba: se perdia la forma de cada pelo, su color y la luz que lo cruza.
// Como lo hacen los motores con pelo de hebras (Frostbite, FC): el pelo grueso (mas de medio pixel de cobertura) queda opaco en el
// G-buffer y recibe la luz de siempre; el resto de cada hebra se dibuja APARTE, despues de la composicion, con su cobertura real como
// transparencia y su propia luz de fibra (pes_hair_bsdf.hlsli: R, TT, TRT, mapa de opacidad de 4 capas, sombra del sol).
// La DLL repite el MISMO dibujo del pelo (VS del juego con sus huesos copiados en el G-buffer) despues de la composicion (619b partido,
// f807 editor). Solo se repiten los dibujos que la DLL marco en el G-buffer (b12): a ninguno le puede faltar la parte fina.
//   - profundidad: la prueba del hardware contra la profundidad del juego (hairown.cpp); aca ademas a mano con t11 (por si no hay vista)
//   - luz del sol: la copia del sol de la composicion (b13: direccion en la vista de la luz y color); sombra = mascara del sol (t14).
//     En el editor b13 va en cero (no hay sol del juego: el juego ilumina con un mapa de estudio)
//   - luz del MOTOR (Agustin: "aprovecha mas el motor"), nada de valores fijos:
//       sol = el mismo color que le dan las pasadas del sol al pelo (PESSunColor: archivo de luz + curva del dia + atmosfera + exposicion)
//       ambiente = CUANTA luz: la que el juego le dio a lo que dibujo al lado (pelo grueso o piel, hacia la raiz de la hebra; t9 de la
//         composicion sin la parte del sol, con la misma cuenta de 619b: 1 / (1 + 3 sombra^2 n.l)), asi la hebra fina no queda con otra
//         luz que la gruesa (en el editor es toda la luz del mapa de estudio). DE DONDE viene: la sonda de luz del jugador (655,
//         config.cpp UpdatePlayerSkySH: cielo fisico + tribunas + pasto al sol), normalizada como 619b; sin sonda, el cielo como luz (525).
//         Sin nada dibujado al lado (hebra suelta contra el fondo): la sonda / el cielo con el color del sol (0.22 con tinte sin datos).
//         Todo x oclusion horneada de la hebra (G del color de vertice)
//       niebla = la bruma del estadio de la composicion (volumen t12, curva del dia, x11), para que el pelo fino quede en el mismo aire
// Fila 802: x = 1 prende (fila vacia = apagado), y fuerza del ambiente 0 = 1, z fuerza de la cobertura 0 = 1, w = 1 vista de prueba (solo la pasada, magenta)
// (21/12) x = 2: prendida y con la LUZ FISICA del pelo (pes_hair_bsdf.hlsli PesHairPhys) tambien en el pelo grueso de las 5 pasadas del sol
// Fila 803 la escribe la DLL (informativa): x = 1 la pasada dibujo hace menos de medio segundo, y = 1 marca suspendida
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
cbuffer cPSSystem : register(b0)   // de la composicion
{
  struct
  {
    float4 m_param;
    float4 m_renderInfo;
    float4 m_renderBuffer;
    float4 m_dominantLightDir;
    float4 m_timeParam;
  } g_psSystem : packoffset(c0);
}
cbuffer cPSMaterial : register(b4)   // copia del material del dibujo del pelo (tinte editable)
{
  struct { float4 m_materials[8]; } g_psMaterial : packoffset(c0);
}
cbuffer PESLightCopyC : register(b13)   // la deja la composicion: hacia el sol (vista de la luz) y color
{
  float4 pLc_dir;
  float4 pLc_color;
}
SamplerState g_samplerPoint_Clamp_s : register(s9);
SamplerState g_samplerLinear_Wrap_s : register(s10);
SamplerState g_samplerLinear_Clamp_s : register(s11);
Texture2D<float4> g_tex_diffuse : register(t44);   // textura del pelo (t0 del dibujo, la enlaza hairown.cpp)
#ifdef PES_HT_SHELL
Texture2D<float4> g_tex_diffuse2 : register(t45);  // t5 del dibujo
#endif
Texture2D<float4> inGBufferNormal : register(t0);   // de la composicion: normal y tipo de material
Texture2D<float4> inGBufferMaterial : register(t1); // de la composicion: marca de pelo (252/255) / piel (250/255)
Texture2D<float4> inAlbedo : register(t8);         // de la composicion: color sin luz de cada pixel
Texture2D<float4> inLightDiffuse : register(t9);    // de la composicion: luz difusa que el juego le dio a cada pixel
Texture2D<float4> inLightSpecular : register(t10);  // de la composicion: brillo (en el editor, el del mapa de estudio)
Texture2D<float4> inDepth : register(t11);          // de la composicion
Texture2D<float4> inFogVolume : register(t12);      // de la composicion: volumen de la bruma del estadio
Texture2D<float4> inShadow : register(t14);         // de la composicion: sombra del sol en pantalla
Texture1D<float4> IniParams : register(t120);

#include "pes_common.hlsli"
#include "pes_headshadow.hlsli"   // t30 (lo enlaza hairown.cpp): lo usa el mapa de opacidad de 4 capas (pes_hairdom.hlsli)
#include "pes_hair_bsdf.hlsli"
#include "pes_hair41.hlsli"   // (22/12) la luz de la vista previa aprobada
#include "pes_vista.hlsli"    // (22/12) parte de la textura que ocupa la escena (b5, visor del Editar)
#define PES_ED_VIEW g_psScene.m_view
#include "pes_edlight.hlsli"  // (22/12) la MISMA luz de prueba del Editar que ilumina la piel
Texture2D<float4> inScene : register(t47);   // (22/12 noche) la imagen ya compuesta antes de esta pasada (hairown.cpp SceneCopy): el pelo como lo pinta el juego
Texture2D<float4> g_edRef : register(t46);   // su intensidad de referencia (1x1, ssss.cpp); vacia en el partido
float PesHoAnchoPx() { float2 k = PesVistaK(); return k.x < 0.999 ? max(g_psSystem.m_renderBuffer.x * k.x, 1.0) : max(g_psScene.m_viewportSize.x, 1.0); }

// --- datos del motor que usa la composicion 619b (copias exactas; si cambian alla, cambiarlas aca) ---
float3 PesMvAx(int i) {   // ejes del mundo vistos desde la camara (fila 628)
  bool viejo = IniParams.Load(int2(628, 0)).x > 0.5;
  float3 r = i == 0 ? float3(g_psScene.m_view._m00, g_psScene.m_view._m01, g_psScene.m_view._m02) : (i == 1 ? float3(g_psScene.m_view._m10, g_psScene.m_view._m11, g_psScene.m_view._m12) : float3(g_psScene.m_view._m20, g_psScene.m_view._m21, g_psScene.m_view._m22));
  float3 c = i == 0 ? float3(g_psScene.m_view._m00, g_psScene.m_view._m10, g_psScene.m_view._m20) : (i == 1 ? float3(g_psScene.m_view._m01, g_psScene.m_view._m11, g_psScene.m_view._m21) : float3(g_psScene.m_view._m02, g_psScene.m_view._m12, g_psScene.m_view._m22));
  return viejo ? r : c;
}
void PESViewBasis(out float4 cx, out float4 cy, out float4 cz) {
  float4x4 PV = g_psScene.m_projectionView, P = g_psScene.m_projection;
  cz = float4(PV[0][3], PV[1][3], PV[2][3], PV[3][3]);
  cx = (float4(PV[0][0], PV[1][0], PV[2][0], PV[3][0]) - P[2][0] * cz - float4(0, 0, 0, P[3][0])) / (abs(P[0][0]) > 1e-6 ? P[0][0] : 1e-6);
  cy = (float4(PV[0][1], PV[1][1], PV[2][1], PV[3][1]) - P[2][1] * cz - float4(0, 0, 0, P[3][1])) / (abs(P[1][1]) > 1e-6 ? P[1][1] : 1e-6);
  if (g_psScene.m_projectionParam.x * P[0][0] < 0.0) cx = -cx;
  if (g_psScene.m_projectionParam.y * P[1][1] < 0.0) cy = -cy;
}
float3 PESViewDirToWorld(float3 v, float4 cx, float4 cy, float4 cz) {
  float3 c0 = cross(cy.xyz, cz.xyz), c1 = cross(cz.xyz, cx.xyz), c2 = cross(cx.xyz, cy.xyz);
  float det = dot(cx.xyz, c0); det = abs(det) > 1e-8 ? det : 1e-8;
  return (c0 * v.x + c1 * v.y + c2 * v.z) / det;
}
float3 PESViewToWorld(float3 pv, float4 cx, float4 cy, float4 cz) { return PESViewDirToWorld(pv - float3(cx.w, cy.w, cz.w), cx, cy, cz); }
bool PESSkySHOn() { return IniParams.Load(int2(525,0)).x > 0.5 && IniParams.Load(int2(533,0)).w > 0.5; }
float3 PESSkySH(float3 n, float3 up, float3 Ld) {
  float3 h = Ld - up * dot(Ld, up);
  h = dot(h, h) > 1e-8 ? normalize(h) : normalize(cross(up, abs(up.x) < 0.9 ? float3(1, 0, 0) : float3(0, 0, 1)));
  float3 sd = cross(up, h);
  float x = dot(n, h), y = dot(n, up), z = dot(n, sd);
  float4 a = IniParams.Load(int2(527,0)), b = IniParams.Load(int2(528,0)), c = IniParams.Load(int2(529,0)), d = IniParams.Load(int2(530,0));
  float4 e = IniParams.Load(int2(531,0)), f = IniParams.Load(int2(532,0)), g = IniParams.Load(int2(533,0));
  float3 E = a.xyz * 0.282095
           + float3(a.w, b.x, b.y) * (0.488603 * y) + float3(b.z, b.w, c.x) * (0.488603 * z) + float3(c.y, c.z, c.w) * (0.488603 * x)
           + d.xyz * (1.092548 * x * y) + float3(d.w, e.x, e.y) * (1.092548 * y * z) + float3(e.z, e.w, f.x) * (0.315392 * (3.0 * y * y - 1.0))
           + float3(f.y, f.z, f.w) * (1.092548 * x * z) + g.xyz * (0.546274 * (x * x - z * z));
  return max(E, 0.0);
}
int PESProbeFind(float3 pW) {
  int n = (int)(IniParams.Load(int2(656, 0)).x + 0.5);
  int best = -1; float bd = 1e9;
  [loop] for (int i = 0; i < 8; i++) {
    if (i >= n) break;
    float4 C = IniParams.Load(int2(664 + 8 * i, 0));
    if (C.w <= 0.0) continue;
    float2 dh = pW.xz - C.xz; float d2 = dot(dh, dh);
    if (d2 < C.w * C.w && pW.y > C.y - 1.4 && pW.y < C.y + 1.2 && d2 < bd) { bd = d2; best = i; }
  }
  return best;
}
float3 PESProbeSky(int i, float3 n) {   // n en el MUNDO (y arriba); irradiancia relativa al sol
  int b = 657 + 8 * i;
  float4 a = IniParams.Load(int2(b, 0)), bb = IniParams.Load(int2(b + 1, 0)), c = IniParams.Load(int2(b + 2, 0)), d = IniParams.Load(int2(b + 3, 0));
  float4 e = IniParams.Load(int2(b + 4, 0)), f = IniParams.Load(int2(b + 5, 0)), g = IniParams.Load(int2(b + 6, 0));
  float x = n.x, y = n.y, z = n.z;
  float3 E = a.xyz * 0.282095
           + float3(a.w, bb.x, bb.y) * (0.488603 * y) + float3(bb.z, bb.w, c.x) * (0.488603 * z) + float3(c.y, c.z, c.w) * (0.488603 * x)
           + d.xyz * (1.092548 * x * y) + float3(d.w, e.x, e.y) * (1.092548 * y * z) + float3(e.z, e.w, f.x) * (0.315392 * (3.0 * y * y - 1.0))
           + float3(f.y, f.z, f.w) * (1.092548 * x * z) + g.xyz * (0.546274 * (x * x - z * z));
  return max(E, 0.0);
}
float3 PESProbeSkyAvg(int i) { return max(IniParams.Load(int2(657 + 8 * i, 0)).xyz * 0.282095, 0.0); }
// color del sol como PESSunColor de las pasadas del sol (a748 y las otras 4), con el color del archivo de luz que copia la composicion
// (pLc_color = m_lightColor0) y la altura del sol medida con el "arriba" del mundo de esta camara
float3 PesHoSunColor(float3 c, float elev) {
  float4 S = IniParams.Load(int2(4,0));
  bool sunReal = S.z > 0;
  float low = 1 - smoothstep(0.10, 0.60, elev);
  float3 tint = lerp(float3(1.0, 0.962, 0.905), float3(1.0, 0.80, 0.60), low);
  const float3 LW = float3(0.2126, 0.7152, 0.0722);
  float lum = dot(c, LW);
  float warmO = c.r / max(c.b, 1e-4);
  float k = (sunReal ? saturate(S.z) : 0.0) * saturate((warmO - 0.85) * 4.0);
  float3 res = lerp(c, lum * tint / dot(tint, LW), k);
  res *= (S.w > 0 ? lerp(1.0, S.w, k) : 1.0);
  { PESDay dy = PESDayCurve(elev, saturate((warmO - 0.85) * 4.0)); res *= dy.sun; res = PESSunTintFinal(res, dy.warm, elev, saturate((warmO - 0.85) * 4.0)); }
  res *= PESDaySunMul(saturate((warmO - 0.85) * 4.0));
  float4 ATM = IniParams.Load(int2(54,0));
  if (ATM.w > 0.5) { float lowS = 1.0 - smoothstep(0.05, 0.40, elev); float kSun = saturate((warmO - 0.85) * 4.0);
    res *= 1.0 + max(ATM.y, 0.0) * lowS * kSun; }
  return res;
}
// bruma del estadio en el punto (uv de pantalla, profundidad lineal z): xyz luz de la bruma, w lo que deja pasar. Misma cuenta que el
// final de la composicion (volumen t12 + atmosfera x54 + curva del dia)
float4 PesHoFog(float2 uv, float z, float3 Ld, float3 upV, bool cmpOn) {
  float lz = g_psScene.m_fogParam[2].y * log2(max(z, 1e-4)) * 0.693147182 + g_psScene.m_fogParam[2].z;
  lz = min(g_psScene.m_fogParam[2].w, max(0, lz));
  float4 r1, r2, r3;
  r1.xz = float2(0.0146484403, 0.0146484403) * uv.xx + float2(0.015625, 0.015625);
  r1.yw = g_psScene.m_fogParam[1].xx * uv.yy + g_psScene.m_fogParam[1].yy;
  r2.x = min(g_psScene.m_fogParam[2].w, max(0, 1 + lz));
  r2.y = floor(lz); r2.w = floor(r2.x);
  r2.xy = float2(0.03125, 0.03125) * r2.yw;
  r2.zw = frac(r2.xy);
  r3.xz = g_psScene.m_fogParam[1].zz * r2.zw;
  r3.yw = floor(r2.xy);
  r2.xz = float2(32, 32); r2.yw = g_psScene.m_fogParam[1].ww;
  r1 = r2 * r3 + r1;
  float fr = frac(lz);
  float4 F = inFogVolume.Sample(g_samplerLinear_Wrap_s, r1.xy) * (1.0 - fr) + inFogVolume.Sample(g_samplerLinear_Wrap_s, r1.zw) * fr;
  if (cmpOn && dot(Ld, Ld) > 1e-6) {
    float3 sc = max(pLc_color.xyz, 0.0);
    float kSun = saturate((sc.r / max(sc.b, 1e-4) - 0.85) * 4.0);
    float sunUp = saturate(abs(dot(Ld, upV)));
    float4 ATM = IniParams.Load(int2(54,0));
    if (ATM.w > 0.5) {
      float lowS = 1.0 - smoothstep(0.05, 0.40, sunUp);
      float fl = dot(F.xyz, float3(0.3, 0.5, 0.2));
      float3 fc = lerp(F.xyz, fl.xxx, saturate(ATM.x) * kSun);
      float3 warm = float3(1.0, 0.70, 0.46);
      F.xyz = lerp(fc, fl * warm / dot(warm, float3(0.3, 0.5, 0.2)), saturate(ATM.z) * lowS * kSun);
    }
    PESDay dy = PESDayCurve(sunUp, kSun);
    if (dy.on > 0.0) {
      float T = saturate(F.w);
      float T2 = pow(max(T, 1e-4), max(dy.fog, 0.05));
      F.xyz *= (1.0 - T2) / max(1.0 - T, 1e-4);
      F.w = T2;
      F.xyz = PESBlueTint(F.xyz, dy.blue * 0.6);
    }
  }
  return F;
}

float3 PesHoTint(float3 c)   // mismo tinte del pelo editable que 02f1d510 / pes_hairtan
{
  if (g_psMaterial.m_materials[3].w != 0.0) return c;
  float3 s = g_psMaterial.m_materials[4].xyz + c - c * g_psMaterial.m_materials[4].xyz;
  float3 m = g_psMaterial.m_materials[3].xyz;
  float3 lo = 2.0 * s * m, hi = 1.0 - 2.0 * (1.0 - s) * (1.0 - m);
  float3 o = float3(s.x < 0.5 ? lo.x : hi.x, s.y < 0.5 ? lo.y : hi.y, s.z < 0.5 ? lo.z : hi.z);
  return g_psMaterial.m_materials[5].xyz * o;
}

// normal del G-buffer del pixel ip (misma decodificacion que PESDecN de 619b), en la vista de la pasada de luz (z al reves)
float3 PesHoGbN(int2 ip) {
  float4 nb = inGBufferNormal.Load(int3(ip, 0));
  uint3 q = (uint3)(float3(1023, 1023, 3) * nb.xyw);
  float2 e = float2((q.x << 1) | (q.z >> 1), (q.y << 1) | (q.z & 1)) * 0.00097703957 - 1;
  float3 n = float3(e.xy, 1 - abs(e.x) - abs(e.y));
  if (n.z < 0) n.xy = (1 - abs(e.yx)) * (e.xy >= 0 ? 1 : -1);
  n = normalize(n); return float3(n.xy, -n.z);
}
// la luz de ambiente que el juego le dio a lo que dibujo cerca de la hebra (hacia su raiz): 7 lecturas FIJAS a lo largo de la hebra en
// pantalla (0, 2, 4, 8, 14, 24 y 40 px; nada al azar, no vibra), solo pelo grueso (pesa 1) o piel (pesa 0.4) a la profundidad que
// tendria la hebra ahi. La parte del sol se saca con la misma cuenta que 619b (655: ambiente = difusa / (1 + k sombra^2 n.l), k = w613
// o 3). Devuelve xyz = luz (rgb del pelo; la piel solo aporta brillo, su rojo es de la dispersion), w = cuanto se encontro (0..1);
// spc = brillo del juego en el pelo grueso de al lado (lo usa el editor, que no tiene sol propio)
float4 PesHoAmbNear(float2 px, float2 dR, float zH, float dzdp, float3 L, bool sunOn, out float3 spcN) {
  static const float kT[7] = { 0.0, 2.0, 4.0, 8.0, 14.0, 24.0, 40.0 };
  static const float3 LW = float3(0.2126, 0.7152, 0.0722);
  float4 PAN = IniParams.Load(int2(613, 0));
  float kR = PAN.w > 0.01 ? min(PAN.w, 12.0) : 3.0;
  int2 mx = int2(max(g_psSystem.m_renderBuffer.xy, 1.0)) - 1;
  float3 aH = 0.0; float wH = 0.0, lS = 0.0, wS = 0.0; spcN = 0.0;
  [unroll] for (int k = 0; k < 7; k++) {
    int2 ip = clamp(int2(px + dR * kT[k]), int2(0, 0), mx);
    float d = inDepth.Load(int3(ip, 0)).x;
    float zk = g_psScene.m_projectionParam.z / (d - g_psScene.m_projectionParam.w);
    float zE = abs(zH) + clamp(dzdp * kT[k], -0.05, 0.05);
    float tol = 0.012 + 0.0012 * kT[k];
    float wz = 1.0 - smoothstep(0.5 * tol, tol, abs(abs(zk) - zE));
    uint qz = (uint)(inGBufferNormal.Load(int3(ip, 0)).z * 1023 + 0.5);
    float mz = inGBufferMaterial.Load(int3(ip, 0)).z;
    bool hairK = (qz & 15) == 0 && (abs(mz - 0.98823529) < 0.0015 || abs(mz - 0.98431373) < 0.0015);
    bool skinK = (qz & 15) == 0 && abs(mz - 0.98039216) < 0.003;
    // (22/12) la referencia buena es la PIEL (su sol es color x coseno y se puede restar); la del pelo grueso trae brillos: casi no pesa
    float w = wz * (hairK ? 0.12 : (skinK ? 1.0 : 0.0)) / (1.0 + 0.06 * kT[k]);
    if (w > 1e-4) {
      float3 Ld = max(inLightDiffuse.Load(int3(ip, 0)).xyz, 0.0);
      float nl = 0.0, shK = 0.0;
      if (sunOn) { nl = saturate(dot(PesHoGbN(ip), L)); shK = saturate(inShadow.Load(int3(ip, 0)).x); shK *= shK; }
      float3 A = Ld / (1.0 + kR * shK * nl);
      lS += w * dot(A, LW); wS += w;
      if (hairK) { aH += w * A; wH += w; spcN += w * max(inLightSpecular.Load(int3(ip, 0)).xyz, 0.0); }
    }
  }
  if (wS < 1e-4) return float4(0, 0, 0, 0);
  float lum = lS / wS;
  float3 tint = float3(1, 1, 1);
  if (wH > 1e-4) { float3 cH = aH / wH; tint = cH / max(dot(cH, LW), 1e-5); spcN /= wH; }
  return float4(lum * tint, saturate(wS / 0.6));
}

// (23/12, Agustin: "errores de la luz que quedaron") EL PELO YA COMPUESTO MAS CERCANO, para el ancla (w805). Esta pasada pinta sobre todo la parte
// fina de la hebra, que el G-buffer NO dibujo: en ese pixel la imagen compuesta es el pasto, la tribuna o la piel de atras, no pelo, y el ancla
// tomaba ese color. Ahora se camina hacia la raiz (las mismas 7 lecturas fijas de PesHoAmbNear) y solo valen pixeles de pelo o de piel a la
// profundidad de la hebra. Pelo: su color ya iluminado, llevado al albedo de esta hebra. Piel (barba, nacimiento): solo CUANTA luz le llego
// (compuesta / albedo), con el albedo de la hebra; su rojo es de la piel y no pasa. w = cuanto se encontro (0..1)
float4 PesHoSceneNear(float2 px, float2 dR, float zH, float dzdp, float3 albS) {
  static const float kT[7] = { 0.0, 2.0, 4.0, 8.0, 14.0, 24.0, 40.0 };
  static const float3 LW = float3(0.2126, 0.7152, 0.0722);
  int2 mx = int2(max(g_psSystem.m_renderBuffer.xy, 1.0)) - 1;
  float lS = max(dot(albS, LW), 1e-4);
  float3 cH = 0.0; float wH = 0.0, eK = 0.0, wK = 0.0;
  [unroll] for (int k = 0; k < 7; k++) {
    int2 ip = clamp(int2(px + dR * kT[k]), int2(0, 0), mx);
    float d = inDepth.Load(int3(ip, 0)).x;
    float zk = g_psScene.m_projectionParam.z / (d - g_psScene.m_projectionParam.w);
    float zE = abs(zH) + clamp(dzdp * kT[k], -0.05, 0.05);
    float tol = 0.012 + 0.0012 * kT[k];
    float w = (1.0 - smoothstep(0.5 * tol, tol, abs(abs(zk) - zE))) / (1.0 + 0.06 * kT[k]);
    uint qz = (uint)(inGBufferNormal.Load(int3(ip, 0)).z * 1023 + 0.5);
    float mz = inGBufferMaterial.Load(int3(ip, 0)).z;
    bool hairK = (qz & 15) == 0 && (abs(mz - 0.98823529) < 0.0015 || abs(mz - 0.98431373) < 0.0015);
    bool skinK = (qz & 15) == 0 && abs(mz - 0.98039216) < 0.003;
    if (w > 1e-4 && (hairK || skinK)) {
      float3 sc = max(inScene.Load(int3(ip, 0)).xyz, 0.0);
      float lA = max(dot(inAlbedo.Load(int3(ip, 0)).xyz, LW), 1e-3);
      if (hairK) { cH += w * sc * clamp(lS / lA, 0.6, 1.5); wH += w; }
      else { eK += w * dot(sc, LW) / lA; wK += w; }
    }
  }
  float3 cK = albS * (eK / max(wK, 1e-4));
  float kH = saturate(wH / 0.25);                                         // con pelo al lado manda el pelo; la piel completa lo que falta
  float wT = wH + wK;
  if (wT < 1e-4) return float4(0, 0, 0, 0);
  float3 o = wH > 1e-4 ? (wK > 1e-4 ? lerp(cK, cH / wH, kH) : cH / wH) : cK;
  return float4(o, saturate(wT / 0.4));
}

float4 main(
  float4 v0 : SV_Position0,
  float4 v1 : COLOR0,
#ifdef PES_HT_SHELL
  float4 v2 : TEXCOORD0,
#else
  float2 v2 : TEXCOORD0,
  float2 w2 : TEXCOORD6,
#endif
  float4 v3 : TEXCOORD1,
  float4 v4 : TEXCOORD2,
  float4 v5 : TEXCOORD3,
  float4 v6 : TEXCOORD4) : SV_Target0
{
  float4 P = IniParams.Load(int2(802, 0));
  // derivadas primero (antes de cualquier descarte): direccion de la hebra en pantalla y profundidad
  float tip = saturate(v1.x);
  float zH = g_psScene.m_projectionParam.z / (v0.z - g_psScene.m_projectionParam.w);
  float3 Vg = normalize(v3.xyz), Ng = normalize(v6.xyz), Tg = normalize(v5.xyz);
  float3 Pp = Vg * (zH / (abs(Vg.z) > 1e-3 ? Vg.z : 1e-3));
  float2 gTip = float2(ddx(tip), ddy(tip));
  float3 dTip = gTip.x * ddx(Pp) + gTip.y * ddy(Pp);
  float2 gZ = float2(ddx(abs(zH)), ddy(abs(zH)));

  bool strand = v1.z > 0.5 / 255.0 && v1.z < 0.25;
  // (21/12) PELUSA de la cara (B = 61..63): el G-buffer (02f1 / c75f) no la dibuja, asi que aca va entera (cualquier cobertura)
  bool pel = v1.z > 60.5 / 255.0 && v1.z < 0.25;
  float cov = saturate(v1.w) * (P.z > 0.0 ? P.z : 1.0);
  // solo la parte fina de la hebra: lo que tiene media cobertura o mas ya quedo opaco en el G-buffer con la luz de siempre
  // (22/12) con la luz fisica (802.x = 2) TODOS los pelos toman la luz de aca: el que el G-buffer ya dejo opaco (0.66 de pixel o mas) se pinta
  // encima entero (alli queda por la profundidad y las sombras), asi no hay dos clases de pelo con dos luces
  bool h41 = PesHairPhysOn();
  if (!strand || (v1.w >= 0.66 && !pel && !h41) || cov < 0.004) discard;
  if (h41 && !pel && v1.w >= 0.66) cov = 1.0;

  // profundidad a mano (respaldo de la prueba del hardware): la hebra pasa si esta delante (o casi encima, 1.5 mm) de lo opaco del juego
  float2 uvS = g_psSystem.m_renderBuffer.zw * v0.xy;   // igual que la composicion
  float dS = inDepth.SampleLevel(g_samplerPoint_Clamp_s, uvS, 0).x;
  float zS = g_psScene.m_projectionParam.z / (dS - g_psScene.m_projectionParam.w);
  if (abs(zH) > abs(zS) + 0.0015) discard;

  // direcciones de la fibra en la vista del G-buffer (las arma el VS del juego): v3 hacia la camara, v5 largo, v6 normal de la cinta
  if (dot(Tg, dTip) < 0.0) Tg = -Tg;
  // a la vista de la pasada de luz (z al reves, igual que la normal del G-buffer)
  float3 V = float3(Vg.xy, -Vg.z), N = float3(Ng.xy, -Ng.z), T = float3(Tg.xy, -Tg.z);
  bool sunOn = dot(pLc_dir.xyz, pLc_dir.xyz) > 1e-8 && dot(pLc_color.xyz, pLc_color.xyz) > 1e-10;   // en el editor no hay sol del juego
  float3 L = sunOn ? normalize(pLc_dir.xyz) : float3(0, 1, 0);
  // (21/12, Agustin: "la pelusa no deberia renderizarse todo el tiempo") la pelusa solo se dibuja donde se ve en la vida real: de cerca
  // (hasta 0.35 mm por pixel entera, nada desde 0.7: primeros planos) y con el sol del otro lado de la cara (contraluz o rasante) y sin
  // sombra encima. De frente, de lejos, a la sombra o en el editor (sin sol del juego) se descarta antes de calcular la luz.
  float kPel = 1.0;
  [branch] if (pel) {
    float mmP = 2000.0 * abs(g_psScene.m_projectionParam.x) * abs(zH) / PesHoAnchoPx();
    float bkP = saturate(0.5 - 0.5 * dot(V, L));                         // 0 sol detras de la camara .. 1 sol de frente a la camara
    kPel = (1.0 - smoothstep(0.35, 0.7, mmP)) * (sunOn ? smoothstep(0.4, 0.8, bkP) * smoothstep(0.05, 0.5, inShadow.SampleLevel(g_samplerPoint_Clamp_s, uvS, 0).x) : 0.0);
    if (P.w > 0.5) kPel = 1.0;                                           // w802 = 1 (magenta): toda, para ver donde esta
    if (kPel < 0.01) discard;
  }

#ifdef PES_HT_SHELL
  float3 alb = g_tex_diffuse2.SampleLevel(g_samplerLinear_Clamp_s, v2.zw, 0).xyz;
#else
  float3 alb = PesHoTint(g_tex_diffuse.SampleLevel(g_samplerLinear_Clamp_s, v2.xy, 0).xyz);
#endif
  if (pel && !h41) alb = saturate(alb * 1.8);   // el vello casi no tiene pigmento: mas claro que la barba de la misma textura
  float pig = sqrt(saturate(dot(alb, float3(0.299, 0.587, 0.114))));
  float t2 = tip * tip; pig = saturate(pig * (1.0 + 0.45 * t2) + 0.06 * t2);

  PesHairS h; h.T = T; h.pig = pig; h.jit = saturate(v1.z * 255.0 / 60.0); h.ok = true; h.model = true; h.cls = -1; h.cielo = 1.0;   // clase: la cuenta 41 va aparte, mas abajo
  // punto en la vista del atlas de cabezas (como las pasadas del sol): para el mapa de opacidad de 4 capas y el grosor
  float zs = zH < 0.0 ? -1.0 : 1.0;
  float2 sc = PesUvAPant(uvS);   // (22/12) la vista del Editar no llena la textura (pes_vista.hlsli)
  float3 hsP = float3((sc - g_psScene.m_cameraCenterOffset.xy) * g_psScene.m_projectionParam.xy * zH, zH);
  hsP *= float3((g_psScene.m_projectionParam.x < 0.0 ? -1.0 : 1.0) * zs, (g_psScene.m_projectionParam.y < 0.0 ? -1.0 : 1.0) * zs, zs);
  PesHairDomSet(hsP);
  PesHairPxSet(2000.0 * abs(g_psScene.m_projectionParam.x) * abs(zH) / PesHoAnchoPx());

  bool cmpOn = IniParams.Load(int2(11, 0)).w > 0.5;
  float3 upV = normalize(PesMvAx(1)); if (sunOn && dot(L, upV) < 0.0) upV = -upV;   // como la composicion: "arriba" del lado del sol
  float elev = saturate(abs(dot(L, upV)));
  float sh = inShadow.SampleLevel(g_samplerPoint_Clamp_s, uvS, 0).x;
  float3 lightC = sunOn ? PesHoSunColor(pLc_color.xyz, elev) * g_psScene.m_exposure.zzz : float3(0, 0, 0);   // el mismo sol que el pelo opaco
  // (22/12 q6o44g, Agustin: el pelo "no reacciona a la luz como deberia") LUZ DE PRUEBA DEL EDITAR: el juego no manda sol en el visor y el
  // pelo solo copiaba la claridad de la piel de al lado: no tenia brillo, ni lado en sombra, ni contraluz. Ahora toma la direccion, el
  // color y la fuerza de la misma luz que la piel. Sin mapa de sombra: el lado de atras se apaga con la normal del peinado y adentro del
  // pelo con lo hundida que esta la hebra (cielo41)
  bool edOn = !sunOn && IniParams.Load(int2(297, 0)).x > 0.5 && IniParams.Load(int2(44, 0)).w < 0.5 && IniParams.Load(int2(255, 0)).w > 0.5;
  float edS = edOn ? g_edRef.Load(int3(0, 0, 0)).x : 0.0; edOn = edOn && edS > 1e-6;
  float3 edAmb = 0.0;
  [branch] if (edOn) {
    PesEd ed = PesEdLuz();
    float vz = zH < 0.0 ? -1.0 : 1.0, evE = PesEdEv(ed.preset);
    L = PesDirL(ed.az, ed.el, vz);
    lightC = PesEdColor(ed) * (edS * evE);
    float nlE = dot(N, L), up = N.y * 0.5 + 0.5, wr = nlE * 0.5 + 0.5;
    sh = lerp(1.0, smoothstep(-0.35, 0.25, nlE), saturate(IniParams.Load(int2(298, 0)).w * ed.shMul));
    edAmb = (edS * 0.65 * ed.keep * lerp(0.45, 1.0, wr * wr)).xxx + (PesEdCielo(ed) * up + float3(1.00, 0.72, 0.50) * (ed.inten * ed.gndK * (1.0 - up))) * (edS * evE);
  }
  bool luzOn = sunOn || edOn;
  float3 dif = 0.0, spc = 0.0;
  int cl41; float cielo41; PesHairClase(v1.y, cl41, cielo41);
  float3 sa41 = pel ? float3(0.05, 0.08, 0.13) : PesHairSigma41(alb, cl41);   // pelusa: casi sin pigmento
  float3 sol41 = 0.0;
  [branch] if (luzOn && h41) {   // (22/12) la cuenta de la vista previa aprobada (pes_hair41.hlsli)
    g_pesHairDomFino = true;
    float cv41 = sunOn ? PesHairDomCov() : -1.0, far41 = saturate((g_pesHairMmPx - 0.5) / 2.0), nH = round(v1.z * 255.0);
    float jt41 = lerp(pel ? 0.17 + 0.33 * (nH - 61.0) : saturate((nH - 0.5) / 60.0), 0.5, 0.7 * far41);
    float n41 = cv41 >= 0.0 ? cv41 : 1.6 * (1.0 - cielo41);              // sin mapa: segun que tan adentro del peinado esta
    float gR41 = IniParams.Load(int2(638, 0)).y;
    sol41 = lightC * PesHairSol41(T, V, L, sa41, jt41, (cl41 == 2 ? 0.46 : 0.42) + 0.16 * far41, (pel ? 1.0 : lerp(PesHairBrillo41(nH, cl41), 1.0, 0.5 * far41)) * (gR41 > 0.0 ? gR41 : 1.0), sh, n41);
  } else if (luzOn) PesHairLight(h, N, V, L, lightC, sh, sh, 0.3, 0.35, -1.0, 0.12, -1.0, dif, spc);

  // DE DONDE viene el ambiente: la sonda del jugador (655) segun hacia donde mira la hebra (normal doblada de la cinta, v10)
  float3 Erel = float3(0.22, 0.22, 0.22) * float3(0.85, 0.95, 1.10);   // sin datos del motor
  float3 avgRel = Erel; bool dirOn = false;
  { float4 P655 = IniParams.Load(int2(655, 0));
    [branch] if (P655.w < 0.5 && IniParams.Load(int2(656, 0)).w > 0.5 && abs(zH) > 0.1 && abs(zH) < 80.0) {
      float3 PvP = float3((sc - g_psScene.m_cameraCenterOffset.xy) * g_psScene.m_projectionParam.xy * zH, zH);   // misma cuenta que la composicion
      float4 bx, by, bz; PESViewBasis(bx, by, bz);
      int prb = PESProbeFind(PESViewToWorld(PvP, bx, by, bz));
      if (prb >= 0) {
        float3 nW = PESViewDirToWorld(N, bx, by, bz); nW = dot(nW, nW) > 1e-8 ? normalize(nW) : float3(0, 1, 0);
        float4 TB6 = IniParams.Load(int2(158, 0));
        float3 gC = (TB6.y > 0.01 ? TB6.xyz * 1.35 : float3(0.10, 0.17, 0.05)) * IniParams.Load(int2(656, 0)).y;   // pasto al sol, relativo al sol
        float dn = saturate(0.5 - 0.5 * dot(N, upV));   // cuanto del piso ve
        Erel = PESProbeSky(prb, nW) + gC * dn * 0.75;   // 0.75 = parte del pasto al sol alrededor (fija: sin vibrar)
        avgRel = PESProbeSkyAvg(prb) + gC * 0.5 * 0.75;
        dirOn = true;
      } } }
  if (!dirOn && PESSkySHOn()) { Erel = PESSkySH(N, upV, L); avgRel = PESSkySH(upV, upV, L) * 0.6 + PESSkySH(-upV, upV, L) * 0.4; dirOn = true; }   // el cielo como luz (525)
  const float3 LW = float3(0.2126, 0.7152, 0.0722);
  float3 shape = Erel / max(dot(avgRel, LW), 1e-4);                       // como mP655: cuanto y de que color segun hacia donde mira
  shape = clamp(lerp(dot(shape, LW).xxx, shape, 0.75), 0.15, 2.5);
  // CUANTA luz de ambiente: la que el juego le dio al pelo grueso / la piel de al lado (asi lo fino y lo grueso no se separan)
  float2 dR = dot(gTip, gTip) > 1e-12 ? -normalize(gTip) : float2(0, 0);   // hacia la raiz
  float dzdp = dot(gZ, dR);
  float3 spcN;
  float4 nr = PesHoAmbNear(v0.xy, dR, zH, dzdp, L, sunOn, spcN);
  float3 ambAbs = lightC * Erel;                                          // sin nada al lado: la sonda con el sol del motor
  float3 ambNear = dot(nr.xyz, LW) * (dirOn ? shape : nr.xyz / max(dot(nr.xyz, LW), 1e-5));
  // oclusion horneada entre hebras (G: 0..115 pelo / cejas, 140..255 barba), la MISMA cuenta que 02f1 / c75f le hacen al color del pelo
  // grueso en el G-buffer (sol y ambiente; w645 = 1 apagada): asi la hebra fina, la barba incluida, queda del mismo tono que la gruesa
  float aoM = cielo41;
  float occ = IniParams.Load(int2(645, 0)).w < 0.5 ? (0.45 + 0.55 * aoM) * 1.08 : 1.0;
  float ak = P.y > 0.0 ? min(P.y, 3.0) : 1.0;
  if (edOn) { ambAbs = edAmb; ambNear = edAmb; }   // (22/12) lo de al lado ya trae la lampara: el relleno sale de la cuenta de la luz de prueba
  float3 amb = lerp(ambAbs, ambNear, nr.w) * ak;
  if (!luzOn) spc = spcN * nr.w * saturate(pig * 1.5 + 0.2);            // editor: el brillo del mapa de estudio que tiene el pelo grueso de al lado
  float3 col = alb * occ * (dif + amb) + spc;
  // (21/12) pelusa: fibra casi transparente (vello sin pigmento): de su ambiente queda poco (sin dispersion multiple) y tapa solo 35 %
  // de lo de abajo: de frente casi no se ve, a contraluz cada pelito enciende con lo que lo cruza (TT)
  if (h41) {   // (22/12) sol + ambiente con los numeros de la vista previa; el ambiente va casi neutro (en las fotos el pelo en sombra es gris, no azul)
    float3 am41 = lerp(ambAbs, ambNear, nr.w) * ak; am41 = lerp(am41, dot(am41, LW).xxx, pel ? 0.0 : (cl41 == 0 ? 0.95 : 0.90));
    col = sol41 + am41 * (pel ? (exp(-5.88841475 * sqrt(sa41)) + 0.139) * 0.256 : PesHairCielo41(sa41, cl41, cielo41)) + (luzOn ? 0.0 : spc * cielo41);
    if (pel) cov *= kPel;                                                // el ancho del modelo ya trae lo transparente del vello
  } else
  if (pel) { col = alb * occ * (dif + amb * 0.25) + spc; cov *= 0.35 * kPel; col /= 0.35; }   // kPel: se apaga de a poco (no de golpe)

  // (22/12 noche, prueba en el juego: con la pasada en 1, 2 o 3 el pelo y la barba salian grises / blancos con halo; apagada (0) castano
  // natural) ANCLA AL JUEGO: el color sale del pelo tal como lo ilumina el juego en este pixel (albedo x luz difusa t9 + brillo t10), y de la
  // cuenta propia solo cuanto mas claro u oscuro es cada pelo (entre 0.6 y w805, 0 = 1.15). w805 negativo = sin ancla (como antes)
  bool ancla = false;
  // (22/12 22 h) probado en su partido: con el ancla la coronilla salio CIAN (L46 h148, meta L15 h62): APAGADA por defecto, solo con w805 > 0
  { float tp = IniParams.Load(int2(805, 0)).w;
    if (tp > 0.0) {
      // (22/12) alb x t9 dio CIAN en su partido (t9 sobre el pelo llega casi vacio; la composicion le pone su luz por otro lado).
      // (23/12) la referencia es el pelo YA COMPUESTO mas cercano hacia la raiz (PesHoSceneNear), no este pixel: aca puede haber pasto o piel.
      // Sin pelo ni piel al lado no hay de donde sacar la luz: la hebra se apaga de a poco en vez de salir blanca
      float4 cRef = PesHoSceneNear(v0.xy, dR, zH, dzdp, alb * occ);
      float lR = max(dot(cRef.xyz, LW), 1e-6), lC = dot(col, LW);
      col = cRef.xyz * clamp(lC / lR, 0.6, max(tp, 0.6)); cov *= cRef.w; ancla = true; } }   // la imagen compuesta ya trae la bruma
  float3 colD = col;
  // bruma del estadio (la composicion ya la puso en lo de atras: la hebra fina tiene que quedar en el mismo aire)
  float4 F = PesHoFog(uvS, abs(zH), sunOn ? L : float3(0, 0, 0), upV, cmpOn);
  float fogK = cmpOn ? saturate(IniParams.Load(int2(11, 0)).x) : 1.0;
  if (!ancla) col = col * lerp(1.0, F.w, fogK) + F.xyz * fogK;
  if (P.w > 0.5) col = float3(1.0, 0.0, 1.0) * (0.3 + 0.7 * (sunOn ? sh : nr.w));
  // (22/12 22 h) VISTAS DE LO QUE EL JUEGO TIENE EN EL PIXEL DEL PELO (para no adivinar otra vez), w802: 2 = luz difusa t9, 3 = brillo t10,
  // 4 = albedo de la hebra, 5 = albedo x t9 (lo que usaba el ancla), 6 = la cuenta propia sin bruma. Pintadas opacas (cobertura 1)
  // (22/12 22:40) en su partido las 5 salieron iguales casi negras: estan en las unidades de la escena (luz ya multiplicada por la exposicion),
  // donde un albedo de 0.1 o una luz chica no se ve. 2..6 = el dato escalado por el sol de la escena (albedo x |sol|); 12..16 = el MISMO dato
  // en MAPA DE CALOR de su brillo en escala log (negro = 0 exacto, azul 2^-14 .. verde 2^-7 .. rojo 2^0 y mas, contra el brillo del sol),
  // para ver si llega vacio o solo chico; 7 = el sol de la escena (lightC), 8 = la imagen compuesta bajo la hebra (t47); 9 = la referencia del ancla (el pelo compuesto mas
  // cercano; negro = no encontro); 17 / 18 / 19 su calor
  int dv = (int)(P.w + 0.5);
  if ((dv >= 2 && dv <= 9) || (dv >= 12 && dv <= 19)) {
    int2 ipD = int2(v0.xy); int q = dv >= 12 ? dv - 10 : dv;
    float3 t9D = max(inLightDiffuse.Load(int3(ipD, 0)).xyz, 0.0), t10D = max(inLightSpecular.Load(int3(ipD, 0)).xyz, 0.0);
    float sunL = max(dot(lightC, LW), 1e-6);
    float3 o = q == 2 ? t9D : (q == 3 ? t10D : (q == 4 ? alb * sunL : (q == 5 ? alb * occ * t9D : (q == 6 ? colD : (q == 7 ? lightC : (q == 8 ? max(inScene.Load(int3(ipD, 0)).xyz, 0.0) : PesHoSceneNear(v0.xy, dR, zH, dzdp, alb * occ).xyz))))));
    if (dv >= 12) {
      float l = dot(o, LW);
      float k = saturate((log2(max(l / sunL, 1e-12)) + 14.0) / 14.0);
      o = l <= 0.0 ? float3(0, 0, 0) : (k < 0.5 ? lerp(float3(0, 0, 1), float3(0, 1, 0), k * 2.0) : lerp(float3(0, 1, 0), float3(1, 0, 0), k * 2.0 - 1.0));
      o *= sunL * 0.6;   // que se vea con la exposicion de la escena
    }
    return float4(o, 1.0);
  }
  return float4(col * cov, cov);   // premultiplicado: mezcla ONE / INV_SRC_ALPHA sobre la imagen compuesta
}
