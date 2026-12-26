// PES21 FX (04/11) - grosor REAL de la piel para la transmision a contraluz, medido con el atlas de sombras propio del mod (t30,
// headshadow.cpp / pes_headshadow.hlsli). El atlas guarda, por cada cabeza cercana, la profundidad a lo largo de la MISMA luz que
// usan las pasadas del sol (fila 310 yzw, sacada del LightCB), a ~1.8 mm por texel, en una caja de 1.8 m alrededor de cabeza,
// hombros, brazos y torso. Grosor = distancia entre lo primero que ve el sol y este pixel (Jimenez 2010), coherente con cualquier
// sol_parche / sombra_parche (el shadow map del juego no: con el receptor girado daba manchas naranjas de borde duro, 04/11).
// Agustin (04/11): "quiero que el shadder lea el grosor de piel real" / "que el sss permita la translucidez de la luz real, y con
// forma real dependiendo la cara y brazos, piernas de la luz".
// (04/11 b) + caja de las PIERNAS del jugador mas cercano (cuarto cuadrante del atlas, fila 363: centro y medio lado propios, mismos
// ejes): la caja de la cabeza se funde desde la cadera para abajo. Y si el atlas esta vacio en ese punto (lo que no entro en la
// cascada que la DLL repite) la caja no cuenta: antes daba 2 mm = contraluz maxima.
// Necesita pes_headshadow.hlsli antes (PESHeadShadow, filas 309/310/316/317..319, 363).
#ifndef PES_SKINTHICK_HLSLI
#define PES_SKINTHICK_HLSLI
// (22/12 tc7k1c) fila del centro de cada caja: 317, 811, 812, 561. Antes 317 + i: con dos o mas cajas la DLL pisaba 318 (ojos) y 319 (luz de prueba)
#ifndef PES_HS_CEN
#define PES_HS_CEN(i) ((i) == 0 ? 317 : (i) == 3 ? 561 : 810 + (i))
#endif

// una caja: grosor en metros (9 muestras cada 2.6 mm, cada una recortada a 8 cm, piso de 2 mm, como la del shadow map del juego);
// devuelve el peso de la caja (1 adentro, con el fundido del borde, 0 afuera o sin nada dibujado en el atlas en ese punto).
// (03/12) front / range = metros de caja hacia el sol / fondo total (cajas de cuerpo entero de la DLL nueva; antes hf / 2 hf)
float PESSkThkBox(float3 Pv, float3 C, float hf, int quad, float3 R, float3 Up, float3 L, bool rev, SamplerState smp, float front, float range, float atlasTx, bool v2, out float thk) {
  thk = 0.08;
  float3 d = Pv - C;
  float x = dot(d, R) / hf, y = dot(d, Up) / hf, zM = dot(d, -L), z = (zM + front) / range;
  if (abs(x) > 1.0 || abs(y) > 1.0 || z < 0.0 || z > 1.0) return 0.0;
  float m = max(abs(x), abs(y));
  float edge = v2 ? 1.0 - saturate((m - 0.88) / 0.12) : 1.0 - saturate((m - 0.6) / 0.4);
  float2 q = float2(quad & 1, quad >> 1) * 0.5;
  float2 uv = float2((x * 0.5 + 0.5) * 0.5, (0.5 - y * 0.5) * 0.5) + q;
  float2 lo = q + atlasTx, hi = q + 0.5 - atlasTx;
  const float tx = 0.00264 * 0.25 / hf;   // 2.6 mm en uv del atlas (1.5 texeles de las cajas viejas)
  float t = 0.0, wT = 0.0, sMin = 1.0;
  [unroll] for (int ty = -1; ty <= 1; ty++) [unroll] for (int tx2 = -1; tx2 <= 1; tx2++) {
    float wk = (tx2 == 0 && ty == 0) ? 2.0 : ((tx2 == 0 || ty == 0) ? 1.0 : 0.5);
    float s = PESHeadShadow.SampleLevel(smp, clamp(uv + float2(tx2, ty) * tx, lo, hi), 0);
    if (rev) s = 1.0 - s;
    sMin = min(sMin, s);
    t += wk * min(max(zM - (s * range - front) - 0.002, 0.0), 0.08); wT += wk;   // 2 mm de sesgo
  }
  if (sMin > 0.9999) return 0.0;   // nada dibujado ahi (valor de limpieza): no hay grosor que medir
  thk = max(t / wT, 0.002);
  return edge;
}

// grosor en metros con la caja de mas peso (cajas 317..319 y 561, o piernas 363 con la DLL vieja); inBox = su peso (0 = afuera de todas)
float PESSkinThickAtlas(float3 Pv, SamplerState smp, out float inBox) {
  inBox = 0.0;
  float thk = 0.08;
  float4 U = IniParams.Load(int2(309, 0));
  float4 I = IniParams.Load(int2(310, 0));
  int n = (int)(I.x + 0.5);
  if (U.x < 0.5 || n <= 0) return thk;
  float4 A = IniParams.Load(int2(316, 0));
  float4 G = IniParams.Load(int2(560, 0));
  bool v2 = G.w > 1.5;
  int hsFl = (int)(IniParams.Load(int2(317, 0)).w + 0.5);
  Pv.x *= (hsFl & 2) ? -1.0 : 1.0; Pv.y *= (hsFl & 4) ? -1.0 : 1.0;
  Pv = PesHsPoint(Pv);
  float3 L = normalize(I.yzw), R = normalize(A.xyz); float hf = max(A.w, 0.1);
  float3 Up = cross(L, R) * ((hsFl & 8) ? -1.0 : 1.0);
  bool rev = (hsFl & 1) != 0;
  float front = v2 ? max(G.x, 0.1) : hf, range = v2 ? front + max(G.y, 0.1) : 2.0 * hf;
  float atlasTx = 0.5 / (v2 ? max(G.z, 256.0) : 1024.0);
  [unroll] for (int i = 0; i < 4; i++) {
    if (i >= n || (!v2 && i >= 3)) break;
    float tk; float e = PESSkThkBox(Pv, IniParams.Load(int2(PES_HS_CEN(i), 0)).xyz, hf, i, R, Up, L, rev, smp, front, range, atlasTx, v2, tk);
    if (e > inBox) { inBox = e; thk = tk; }
  }
  float4 B = IniParams.Load(int2(363, 0));
  if (!v2 && B.w > 0.05 && inBox < 0.999) {
    float tk; float e = PESSkThkBox(Pv, B.xyz, B.w, 3, R, Up, L, rev, smp, B.w, 2.0 * B.w, atlasTx, false, tk);
    if (e > inBox) { inBox = e; thk = tk; }
  }
  return thk;
}

#endif
