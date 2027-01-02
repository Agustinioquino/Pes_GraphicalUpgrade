// (31/12 vcc50i, Agustin: "la tela mojada nunca funciono") CAMISETA TRANSPIRADA / MOJADA rehecha.
// POR QUE NO SE VEIA: PesSwShirt (pes_sweat2.hlsli) ponia las manchas en (0.75, 0.30) espalda, (0.25, 0.24) pecho y (0.08 / 0.42, 0.16)
// axilas de la UV del kit. MEDIDO en shirt_out.fmdl: la remera ocupa u 0.344..0.656; la ESPALDA va arriba (v 0.02..0.45) y el FRENTE
// abajo (v 0.59..0.90), las dos centradas en u = 0.5. Tres de las cuatro manchas caian FUERA de la remera y la cuarta en un costado
// de la cintura de atras. Ademas solo oscurecia el color (sin brillo ni tela pegada) y el borde llevaba ruido inventado.
// AHORA: zonas medidas sobre el modelo (columna, cintura, esternon, panza, 4 axilas, nuca y escote), sin ruido, que crecen con el
// sudor de ESE jugador hasta mojar toda la remera; la tela mojada es mas oscura, mas brillante y se pega (usa los pliegues mojados
// que el juego ya trae en la rebanada 1 de g_tex_normal_array). La lluvia moja todo, mas lo que mira hacia arriba.
// Fila 763: x 1 = este sistema (0 = el de antes), y oscurecido (1 natural), z brillo (1 natural), w tela pegada (1 natural)
// Usa las filas de SUDOR 2: w458 cuanto se marca la camiseta, y458 lluvia, x459 / y459 sudor y lluvia de prueba, z459 = 2 muestra las zonas.
#ifndef PES_TELA_MOJADA_HLSLI
#define PES_TELA_MOJADA_HLSLI
static float pesTmWet = 0.0;    // mojado de este pixel (0..1); lo deja PesTmMojado para el brillo y los pliegues
static float pesTmPega = 0.0;   // cuanto se pega la tela (fila 763 w)

// 1 en el centro, 0 en el borde, negativo afuera (sin raiz: el borde sale blando)
float PesTmGota(float2 uv, float2 c, float2 r) { float2 d = (uv - c) / r; return 1.0 - dot(d, d); }

float PesTmZona(float2 uv, float s) {
  float g = lerp(0.55, 1.9, s);                                                        // la mancha crece con el sudor
  float m = -1.0;
  m = max(m,       PesTmGota(uv, float2(0.500, 0.335), float2(0.050, 0.105) * g));     // columna, entre los omoplatos
  m = max(m, 0.9 * PesTmGota(uv, float2(0.500, 0.165), float2(0.075, 0.055) * g));     // cintura, atras
  m = max(m, 0.9 * PesTmGota(uv, float2(0.505, 0.665), float2(0.055, 0.075) * g));     // esternon
  m = max(m, 0.6 * PesTmGota(uv, float2(0.505, 0.760), float2(0.070, 0.050) * g));     // panza (aparece mas tarde)
  m = max(m, 0.95 * PesTmGota(uv, float2(0.350, 0.615), float2(0.035, 0.050) * g));    // axilas, lado del frente
  m = max(m, 0.95 * PesTmGota(uv, float2(0.660, 0.615), float2(0.035, 0.050) * g));
  m = max(m, 0.95 * PesTmGota(uv, float2(0.362, 0.335), float2(0.035, 0.050) * g));    // axilas, lado de la espalda
  m = max(m, 0.95 * PesTmGota(uv, float2(0.640, 0.335), float2(0.035, 0.050) * g));
  m = max(m, 0.8 * PesTmGota(uv, float2(0.495, 0.432), float2(0.060, 0.025) * g));     // nuca
  m = max(m, 0.8 * PesTmGota(uv, float2(0.510, 0.598), float2(0.050, 0.022) * g));     // escote
  return m;
}

// P = PesSwPlayer (sudor, calor, lluvia, encontrado); uvK = UV del kit; upK = cuanto mira hacia arriba (-1..1)
float PesTmMojado(float4 P, float2 uvK, float upK, float4 T, out float zoneDbg) {
  float4 B = IniParams.Load(int2(458, 0));
  float s = saturate((P.x - 0.10) / 0.90);                       // la tela tarda un poco mas que la piel en marcarse
  float m = PesTmZona(uvK, s);
  zoneDbg = saturate(m);
  float wet = smoothstep(0.0, 0.60, m) * saturate(s * 3.0);
  wet = max(wet, 0.85 * saturate((s - 0.80) * 5.0));             // empapado: toda la remera
  float rain = P.z * saturate(B.y) * lerp(0.55, 1.0, saturate(upK * 0.75 + 0.45));
  float w = saturate(max(wet * saturate(B.w), rain));
  pesTmWet = w; pesTmPega = w * saturate(T.w);
  return w;
}

// tela mojada: mas oscura y con el color mas intenso (no gris)
float3 PesTmColor(float3 c, float w, float4 T) {
  float l = dot(c, float3(0.3, 0.59, 0.11));
  return max(0.0, lerp(l.xxx, c, 1.0 + 0.18 * w)) * (1.0 - min(0.26 * max(T.y, 0.0), 0.6) * w);
}

// el agua alisa la tela: menos rugosa y con mas brillo
void PesTmMaterial(inout float rough, inout float spec) {
  float4 T = IniParams.Load(int2(763, 0));
  float k = pesTmWet * clamp(T.z, 0.0, 2.0);
  rough *= 1.0 - 0.35 * saturate(k);
  spec *= 1.0 + 0.60 * k;
}
#endif
