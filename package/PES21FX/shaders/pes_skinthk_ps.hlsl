// PES21 FX (14/12 tc7k1c) buffer de grosor y curvatura horneados de la piel (skinthk.cpp, pes_skinthk.hlsli). Repite el dibujo de la
// piel de la cara (5ce3 / ce188) con la profundidad del juego en modo IGUAL: copia el texel del mapa horneado (t0, puesto por la DLL)
// en el pixel de pantalla. Firma de entrada = la de 5ce3 (pes_skinthkb_ps.hlsl = la de ce188, con PES_FACE_UV2).
SamplerState g_samplerLinear_Clamp_s : register(s11);
Texture2D<float4> g_PesThkMap : register(t0);
Texture2D<float4> pesFaceA : register(t23);     // (19/12 tc7k1c) quinta textura de ESTA cara (facegen): R cavidad; sigue puesta del dibujo de la piel
Texture2D<float4> pesFaceB : register(t24);     //   A = 1 si existe
Texture1D<float4> IniParams : register(t120);   // queda puesta por el dibujo de la piel que se repite (5ce3 / ce188)
// (15/12 tc7k1c, Agustin 11:11: "por ahora solo para messi para que se peguen?") PELUSA CON PELOS PEGADOS A LA PIEL. Solo caras con
// mapa propio (hoy Messi): el campo de pelos del vello se arma aca, en las UV de la cara, asi los pelos se mueven con la piel.
// Medidas reales del vello facial: ~4 pelos por mm2, 1-2 mm, 0.03 mm de grueso, caen hacia abajo (+v de la cara = hacia abajo,
// medido en el face_high de Messi: 340 mm por unidad de UV). Va en A: 0.62 + 0.26 x (campo / 6), campo con promedio 1; la composicion
// (619b) lo lee y reparte la pelusa en pelitos. Fila 652: x pelos por mm2 (0 = 4), y largo mm (0 = 1.5), z grueso micras (0 = 30), w = 1 apaga
float PesFuzzField(float2 uv) {
  float4 P = IniParams.Load(int2(652, 0));
  if (P.w > 0.5) return 1.0;
  float den = P.x > 0.0 ? P.x : 4.0, len = P.y > 0.0 ? P.y : 1.5, thk = (P.z > 0.0 ? P.z : 30.0) * 0.001;
  float2 q = uv * 340.0;                                             // mm sobre la cara (x de costado, y hacia abajo)
  float pxMM = max(length(ddx(q)), length(ddy(q)));                  // mm por pixel
  float farF = smoothstep(0.5 * len, 1.2 * len, pxMM);
  if (farF > 0.999) return 1.0;
  float cell = 1.0 / sqrt(den);
  float2 c0 = floor(q / cell);
  float w = max(thk, 0.75 * pxMM), h = 0.0;
  [unroll] for (int jy = -4; jy <= 1; jy++) [unroll] for (int jx = -1; jx <= 1; jx++) {
    float2 cc = c0 + float2(jx, jy);
    float3 rr = frac(sin(float3(dot(cc, float2(127.1, 311.7)), dot(cc, float2(269.5, 183.3)), dot(cc, float2(419.2, 371.9)))) * 43758.5453);
    float2 root = (cc + rr.xy) * cell;
    // (19/12 tc7k1c, Agustin: "la pelusa no se peina correctamente") todos caian derecho hacia abajo con +-20 grados al azar: se veia
    // despeinado. El vello de la cara sigue un flujo: baja y se abre desde la linea media hacia la mandibula y la oreja (u 0.5 = linea
    // media de la cara). Ahora la direccion sale de ese flujo (hasta ~50 grados hacia afuera en el costado) y el azar baja a +-9 grados
    float ang = clamp((root.x / 340.0 - 0.5) * 3.0, -0.9, 0.9) + (rr.z - 0.5) * 0.30;
    float2 dir = float2(sin(ang), cos(ang));
    float l = len * (0.6 + 0.8 * frac(rr.x * 7.13 + rr.z));          // 0.6..1.4 del largo
    float2 dq = q - root;
    float t = clamp(dot(dq, dir) / l, 0.0, 1.0);
    float2 side = float2(dir.y, -dir.x);
    float bend = (frac(rr.y * 3.7) - 0.5) * 0.12 * l * t * t;        // un poco curvo (19/12: era 0.25)
    float d = abs(dot(dq, side) - bend) + max(abs(dot(dq, dir) - t * l), 0.0);
    float tip = 1.0 - 0.6 * t;                                        // la punta es mas fina
    h += saturate(1.0 - d / (0.5 * w * tip + 1e-4)) * (thk * tip / w);
  }
  return lerp(min(h / max(den * len * thk * 0.26, 1e-4), 6.0), 1.0, farF);   // promedio 1 (medido)
}
void main(
  float4 v0 : SV_Position0,
  float4 v1 : COLOR0,
#ifdef PES_FACE_UV2
  float4 v2in : TEXCOORD0,
#else
  float2 v2 : TEXCOORD0,
  float2 w2 : TEXCOORD9,
#endif
  float4 v3 : TEXCOORD4,
  float4 v4 : TEXCOORD5,
  float4 v5 : TEXCOORD6,
  float4 v6 : TEXCOORD7,
  float4 v7 : TEXCOORD8,
#ifdef PES_FACE_UV2
  float2 w2 : TEXCOORD9,
#endif
  float4 pR : TEXCOORD10,
  float4 pD : TEXCOORD11,
  out float4 o0 : SV_Target0)
{
#ifdef PES_FACE_UV2
  float2 v2 = v2in.zw;
#endif
  float4 t = g_PesThkMap.SampleLevel(g_samplerLinear_Clamp_s, v2.xy, 0);
  // (22/12 q6o44g) OREJA: en la malla del juego la oreja es maciza y esta pegada a la cabeza, asi que el rayo de grosor media de 13 a 27 mm
  // donde el cartilago real tiene de 2 a 7 mm: a contraluz no se encendia. Dentro de la zona de la oreja (UV comun de las caras, la misma
  // elipse que pes_facegen) se guarda el dibujo del mapa pero llevado a esos milimetros. Sirve igual para el sol del partido y el Editar
  if (t.w > 0.5) {
    float dO = length((float2(abs(v2.x - 0.5), v2.y) - float2(0.36, 0.46)) / float2(0.048, 0.110));
    float mm = t.x * t.x * 30.0;
    t.x = sqrt(lerp(mm, min(mm, 2.0 + 0.18 * mm), smoothstep(1.0, 0.8, dO)) / 30.0);
  }
  // (14/12 q6o44g) A entre 0.6 y 0.9 = mapa PROPIO de la cara (skinown.cpp): B trae la oclusion; se deja pasar como 0.75
  // (15/12 tc7k1c) ahora 0.62..0.88 con los pelos de la pelusa adentro (sigue entre 0.6 y 0.9)
  o0 = float4(t.xyz, t.w > 0.5 ? (t.w < 0.9 ? 0.62 + 0.26 * saturate(PesFuzzField(v2.xy) / 6.0) : 1.0) : 0.0);
  // (19/12 tc7k1c, Agustin: "haz que la textura generada quinta sirva para otras cosas", "micro sombras para que realmente hagan un
  // cambio visual") caras SIN mapa propio: la cavidad de la quinta textura de esta cara (R de t23; con la piel v5 casi no se usaba)
  // viaja en B y se marca A = 0.95 (sigue contando como cara comun: > 0.9). La leen las pasadas del sol y la composicion
  // (PesThkCav / PesThkMicro / PesThkSpecOcc en pes_skinthk.hlsli). Sin quinta textura (x68 apagado o cara sin regla) queda como antes
  if (t.w >= 0.9 && IniParams.Load(int2(68, 0)).x > 0.5) {
    float4 FB = pesFaceB.SampleLevel(g_samplerLinear_Clamp_s, v2.xy, 0);
    if (FB.a > 0.5) { o0.z = saturate(pesFaceA.SampleLevel(g_samplerLinear_Clamp_s, v2.xy, 0).r); o0.w = 0.95; }
  }
}
