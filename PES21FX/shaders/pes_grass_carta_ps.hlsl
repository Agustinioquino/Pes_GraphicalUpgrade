// PES21 FX - tarjetas de matas al jugar (fila 917, pes_grass_carta_vs.hlsl): PS corto y SECO (sin pelicula de agua, rocio ni gotas). Escribe el mismo
// G-buffer que 18afff0f79d9aaa5: la luz, el contraluz y la sombra del sol y de los jugadores las pone la pasada de luces como en el suelo.
// Forma: de cerca, el atlas de hojas sueltas de las tarjetas de la repeticion (t11); donde una hoja mide menos de ~1 px, las mismas hojas agrupadas de a
// varias, sin textura. Color, franjas, cal y desgaste = el suelo ya dibujado (copia de RT0 en t10) leido al pie de cada hoja; RT2.w queda el de la base (mezcla de la DLL)
cbuffer cPSSystem : register(b0) { float4 m_param; float4 m_renderInfo; float4 m_renderBuffer; }
Texture1D<float4> IniParams : register(t120);
SamplerState g_samplerLinear_Wrap_s : register(s10);
Texture2D<float4> PESNatAtlas : register(t11);
Texture2D<float4> PESBaseRT0 : register(t10);
Texture2D<float4> PESBaseRT4 : register(t44);
Texture2D<float4> PESBaseRT1 : register(t45);   // copia de RT1: los 4 bits bajos de z son el tipo de material (3 = cancha; jugadores, pelota y arcos, otros)
#include "pes_grass.hlsli"

// hojas dibujadas: dos hileras corridas media columna; cada hoja con su alto, su curva y su claridad. x = tapado (0..1), y = claridad, z = alto en la hoja
float3 Blades(float4 v1) {
  float fw = max(fwidth(v1.x), 1e-3); float3 best = float3(0.0, 1.0, 0.0);
  [unroll] for (int k = 0; k < 2; k++) {
    float x = v1.x + 0.5 * (float)k, id = floor(x), f = x - id - 0.5;
    if (abs(id + 0.5 - 0.5 * (float)k) > v1.z - 0.35) continue;   // la hoja entera tiene que entrar en la tarjeta
    float2 s = float2(id + 31.0 * (float)k, v1.w * 97.0);
    float ra = PESGh21(s * 0.731 + 2.3), rb = PESGh21(s * 1.317 + 5.9);
    float t = v1.y / lerp(k == 0 ? 0.62 : 0.45, k == 0 ? 1.0 : 0.80, ra);
    if (t >= 1.0) continue;
    float cov = saturate((0.30 * (1.0 - t * t) - abs(f - (rb - 0.5) * 0.40 * t * t)) / fw + 0.5);
    if (cov > best.x) best = float3(cov, 0.86 + 0.28 * frac(ra * 7.7 + rb), t);
  }
  return best;
}
bool Turf(int2 p) { return ((uint)(PESBaseRT1.Load(int3(p, 0)).z * 1023.0 + 0.5) & 15u) == 3u; }
bool Grass(float3 c, float line_) {
  float mx = max(c.x, max(c.y, c.z)), mn = min(c.x, min(c.y, c.z));
  return (c.y >= c.x * 0.97 && c.y > c.z * 1.15) || (line_ > 0.5 && mn > 0.70 * mx);
}
void main(float4 v0 : SV_Position0, float4 v1 : TEXCOORD0, nointerpolation float4 v2 : TEXCOORD1, float4 v3 : TEXCOORD2, float4 v4 : TEXCOORD3, nointerpolation float3 v5 : TEXCOORD4, float4 v6 : TEXCOORD5,
  out float4 o0 : SV_Target0, out float4 o1 : SV_Target1, out float4 o2 : SV_Target2, out float4 o3 : SV_Target3, out float4 o4 : SV_Target4)
{
  float2 uc = float2(saturate(v1.x / max(2.0 * v1.z, 1e-3) + 0.5), v1.y), gx = ddx(uc), gy = ddy(uc); float3 b = Blades(v1);
  [branch] if (v2.z > 0.5) {   // 8 dibujos de hoja media (columnas 2, 3, 6 y 7, filas 0 y 1), espejados la mitad; raiz abajo (w105 la da vuelta, como 18afff)
    float q = v2.w; bool mir = q > 7.5; q = fmod(q, 8.0); float2 tS = float2(0.125, 0.25), o = float2((fmod(q, 2.0) + (fmod(floor(q * 0.5), 2.0) > 0.5 ? 6.0 : 2.0)), floor(q * 0.25));
    float2 uu = clamp(float2(mir ? 1.0 - uc.x : uc.x, IniParams.Load(int2(105, 0)).w > 0.5 ? uc.y : 1.0 - uc.y), 0.01, 0.99);
    float4 a = PESNatAtlas.SampleGrad(g_samplerLinear_Wrap_s, (o + uu) * tS, gx * tS * 0.7, gy * tS * 0.7);
    float2 dd = max(abs(gx), abs(gy)) * 512.0; b.x = saturate(a.w * (1.0 + 0.12 * log2(max(max(dd.x, dd.y), 1.0)))) + 0.2;   // corte 0.3, el de 18afff
    b.y = clamp(a.x / 0.53 * (0.7 + 0.3 * a.y / 0.41), 0.5, 1.4);
  }
  if (b.x < 0.5) discard;
  float2 rn = v6.xy / max(v6.z, 0.01); bool rOk = v6.z > 0.01 && all(abs(rn) < 1.0); float2 ruv = rn * float2(0.5, -0.5) + 0.5;
  // suelo: el del pie de la hoja si ahi se ve la cancha; si lo tapa un jugador o la pelota, el que hay detras de este pixel, y si tampoco, el mas
  // cercano de 4 alrededor. Por tipo de material, no por color: una media verde o un botin blanco no cuentan como pasto ni como cal
  // v6.w: donde una linea mide pocos px de alto (camara muy baja o lejos) manda el suelo de este pixel: la cal queda entera, no cortada por las matas
  float3 g = float3(0.085, 0.160, 0.035); uint bw = 0, bh = 0; PESBaseRT0.GetDimensions(bw, bh);
  if (bw > 0) { float2 rb = float2(bw, bh);
    float3 gP = PESBaseRT0.Load(int3(int2(clamp(v0.xy, 0.0, rb - 1.0)), 0)).xyz, gR = rOk ? PESBaseRT0.Load(int3(int2(clamp(ruv * rb, 0.0, rb - 1.0)), 0)).xyz : gP;
    uint mw = 0, mh = 0; PESBaseRT1.GetDimensions(mw, mh);
    if (mw == bw && mh == bh) {
      int2 pP = int2(clamp(v0.xy, 0.0, rb - 1.0)), pR = rOk ? int2(clamp(ruv * rb, 0.0, rb - 1.0)) : pP; bool tP = Turf(pP), tR = Turf(pR);
      if (tP && tR) g = lerp(gR, gP, v6.w); else if (tR) g = gR; else if (tP) g = gP;
      else { const int2 O[4] = { int2(10, 2), int2(-10, 2), int2(24, 4), int2(-24, 4) }; bool hit = false;
        [loop] for (int i = 0; i < 4 && !hit; i++) { int2 q = clamp(pR + O[i], int2(0, 0), int2(bw, bh) - 1); if (Turf(q)) { g = PESBaseRT0.Load(int3(q, 0)).xyz; hit = true; } }
        if (!hit) discard; }
    } else g = (!Grass(gR, v2.x) && Grass(gP, v2.x)) ? gP : gR; }
  // luz por altura: raiz a la sombra de la mata, punta clara y apenas mas amarilla. Promedio de lo que se ve ~1: la cancha no cambia de tono
  float mx = max(g.x, max(g.y, g.z)), chalk = smoothstep(0.62, 0.78, min(g.x, min(g.y, g.z)) / max(mx, 1e-3)) * smoothstep(0.10, 0.25, mx);
  float y = v1.y, k = v4.z * (1.0 - 0.6 * chalk) * (1.0 - 0.5 * v4.w);
  float3 tone = (0.93 + 0.18 * y) * lerp(1.0, b.y, 0.6) * lerp(0.98, 1.02, v2.y) * lerp(float3(1.0, 1.0, 1.0), float3(1.06, 1.02, 0.88), y * y * (1.0 - chalk));
  o0 = float4(saturate(g * lerp(float3(1.0, 1.0, 1.0), tone, k)), 1.0);
  if ((int)(IniParams.Load(int2(107, 0)).w + 0.5) == 14) o0.xyz = float3(1.0 - y, y, 0.0);   // vista de prueba: raiz roja, punta verde (si alguna esta al reves se ve aca)
  // normal octaedrica de 11 bits + translucidez (empaquetado del juego, como 18afff)
  float3 N = normalize(v5); N /= abs(N.x) + abs(N.y) + abs(N.z);
  float2 e = N.z < 0.0 ? N.xy : (1.0 - abs(N.yx)) * (N.xy >= 0.0 ? float2(1.0, 1.0) : float2(-1.0, -1.0));
  uint2 q = (uint2)(2047.0 * saturate(e * 0.5 + 0.5)); uint tr = (uint)(saturate(0.30 * (0.45 + 1.0 * y) * (1.0 - chalk) * lerp(0.6, 1.0, v4.z)) * 63.0 + 0.5);
  o1 = float4((float)(q.x >> 1), (float)(q.y >> 1), (float)((tr << 4) | 3u), (float)(((q.x & 1u) << 1) | (q.y & 1u))) * float4(0.000977517106, 0.000977517106, 0.000977517106, 0.333333343);
  float wet = PESGround().x;   // con lluvia, un poco de brillo para no quedar mas mate que la base
  o2 = float4(lerp(0.74, 0.45, wet), lerp(0.07, 0.20, wet) * (0.5 + 0.5 * y), 0.0, 0.0);
  float4 s = float4(v3.xy / v4.x, v3.zw / v4.y) * 0.5;
  o3 = float4(m_renderBuffer.xy * ((s.xy - s.zw) * float2(1.0, -1.0)), 0.0, 0.0);
  o4 = float4(0.0, 0.0, 0.0, 1.0);
  uint lw = 0, lh = 0; PESBaseRT4.GetDimensions(lw, lh);
  if (lw > 0) { float2 rl = float2(lw, lh); const float3 L = float3(0.2126, 0.7152, 0.0722);
    float3 lP = PESBaseRT4.Load(int3(int2(clamp(v0.xy, 0.0, rl - 1.0)), 0)).xyz, lR = rOk ? PESBaseRT4.Load(int3(int2(clamp(ruv * rl, 0.0, rl - 1.0)), 0)).xyz : lP;
    o4.xyz = max(dot(lR, L) >= 0.6 * dot(lP, L) ? lR : lP, 0.0) * lerp(1.0, 0.92 + 0.14 * y, k); }
}
