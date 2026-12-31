// PES21 FX (16/11) - vistas de diagnostico del cuerpo sin camiseta (fila 519, nunca se guarda: kDebugParams).
// Agustin: "una vista debug para el torso para ver a traves, para ver costuras" + "y las texturas?".
//  x519 = 1: el torso se ve a traves (se saltean y519 de cada 4 pixeles en un patron fijo de 2x2; el TAA lo promedia y queda
//            como un torso translucido): se ve lo que queda debajo (el cuello entero de la cara, el principio del brazo).
//  z519 = 1: cuadricula de costuras. Cada pieza de un color (torso azul, brazo verde, mano / pierna amarillo, cara rojo) con una
//            cuadricula de 32 x 32 en la UV de su textura: donde la cuadricula se corta o cambia de tamano hay una costura de textura.
//  z519 = 2: solo la textura. El color de la textura tal cual se lee, sin los retoques de tono del mod (con la luz del juego).
//  z519 = 3 / 4 / 5 (20/12, aa7d): normal final, tension por grupo, fuerza del relieve.
//  z519 = 6 (20/12 b, Agustin: "revisando el uv de la pierna y de la media"): piel = DENSIDAD de la UV medida sobre la posicion de reposo
//            (texeles de su textura por cm: azul 8 o menos, verde 16, rojo 32 o mas) con la cuadricula encima y en blanco donde la celda
//            esta ESTIRADA (un lado mas de 1.3 veces el otro); kit (camiseta, short, MEDIAS) = cuadricula de la UV1 con color por u / v.
//  z519 = 7 (20/12 b): kit = cuadricula de la UV2 (la del relieve / dibujo de la tela); piel en gris para que se vea la media.
// Lo usan el PS de la piel del cuerpo (aa7d), el de la cara (5ce3 / ce188) y (6 / 7, 1) los 3 PS del kit. Ningun otro dibujo lo lee.

float4 PesDbgCuerpo() { return IniParams.Load(int2(519, 0)); }

// true = este pixel del torso se saltea (x519 = 1); px = SV_Position.xy
bool PesDbgSeeThrough(float4 D, float2 px) {
  if (D.x < 0.5) return false;
  uint2 q = (uint2)px & 1u;
  float t = (q.x == 0 ? (q.y == 0 ? 0.125 : 0.625) : (q.y == 0 ? 0.875 : 0.375));   // Bayer 2x2
  return t < clamp(D.y > 0.0 ? D.y : 0.5, 0.25, 0.75);
}

// color de la vista z519 (o el que habia si esta apagada); pieza: 0 torso, 1 brazo, 2 mano / pierna, 3 cara
float3 PesDbgColor(float4 D, float3 col, float3 tex, float2 uv, int pieza) {
  int m = (int)(D.z + 0.5);
  if (m == 2) return tex;
  if (m != 1) return col;
  float3 c = pieza == 0 ? float3(0.15, 0.40, 1.0) : pieza == 1 ? float3(0.15, 0.85, 0.25) : pieza == 2 ? float3(0.95, 0.80, 0.10) : float3(0.95, 0.15, 0.10);
  float2 g = frac(uv * 32.0);
  int2 k = (int2)floor(uv * 32.0);
  float ch = ((k.x + k.y) & 1) ? 1.0 : 0.45;
  float2 e = min(g, 1.0 - g) / max(fwidth(uv * 32.0), 1e-4);   // linea fina en el borde de cada celda
  float ln = 1.0 - saturate(min(e.x, e.y) - 0.5);
  return lerp(c * ch, float3(1.0, 1.0, 1.0), ln * 0.85);
}

// (20/12 b) cuadricula de 32 x 32 sobre una UV: celdas en damero del color c y linea blanca fina en cada borde
float3 PesDbgGrid(float2 uv, float3 c) {
  float2 g = frac(uv * 32.0);
  int2 k = (int2)floor(uv * 32.0);
  float ch = ((k.x + k.y) & 1) ? 1.0 : 0.45;
  float2 e = min(g, 1.0 - g) / max(fwidth(uv * 32.0), 1e-4);
  float ln = 1.0 - saturate(min(e.x, e.y) - 0.5);
  return lerp(c * ch, float3(1.0, 1.0, 1.0), ln * 0.85);
}
// (20/12 b) z519 = 6 en la piel: densidad y estiramiento de la UV. dUx / dUy = derivadas de pantalla de la uv, dPx / dPy = de la posicion de
// REPOSO (m; pR del VS del cuerpo), texW = ancho de la textura de color. J = d(uv) / d(superficie): sus dos valores singulares son las uv por
// metro en la direccion que mas y que menos estira; densidad = la media geometrica, estiramiento = el cociente.
float3 PesDbgUvDensity(float2 uv, float2 dUx, float2 dUy, float3 dPx, float3 dPy, float texW, bool hasP) {
  float3 grid = PesDbgGrid(uv, float3(0.5, 0.5, 0.5));
  float a = length(dPx);
  if (!hasP || a < 1e-8) return grid * 0.4;
  float3 e1 = dPx / a; float b = dot(dPy, e1); float c = length(dPy - b * e1);
  if (c < 1e-8) return grid * 0.4;
  float2 j1 = dUx / a, j2 = (dUy - dUx * (b / a)) / c;   // J = dU * inversa([[a, b], [0, c]])
  float E = dot(j1, j1), F = dot(j1, j2), G = dot(j2, j2);
  float dt = max(E * G - F * F, 0.0), hm = 0.5 * (E + G), ds = sqrt(max(hm * hm - dt, 0.0));
  float s1 = sqrt(max(hm + ds, 1e-12)), s2 = sqrt(max(hm - ds, 1e-12));
  float dens = sqrt(s1 * s2) * texW * 0.01;               // texeles por cm
  float an = s1 / max(s2, 1e-6);                          // 1 = celda cuadrada
  float q = clamp(log2(max(dens, 1e-3) / 16.0), -1.0, 1.0);   // -1 = 8 por cm, 0 = 16, +1 = 32
  float3 heat = q < 0.0 ? lerp(float3(0.10, 0.85, 0.20), float3(0.10, 0.25, 1.00), -q) : lerp(float3(0.10, 0.85, 0.20), float3(1.00, 0.15, 0.08), q);
  float3 col = PesDbgGrid(uv, heat);
  return lerp(col, float3(1.0, 1.0, 1.0), 0.75 * saturate((an - 1.3) / 0.7));
}
// (31/12 vcc50i) VISTA DE DEBUG DE LOS MUSCULOS DE LA PIERNA (w884 = modo; el VS manda un numero 0..1 en v1.x: pes_limbs.hlsli PesLegDbg).
// pierna = este pixel es de la pierna nueva; a = el numero (negativo = piel bajo la media). El resto del cuerpo queda en gris oscuro.
float3 PesDbgCalor(float t) {
  t = saturate(t);
  return t < 0.5 ? lerp(float3(0.04, 0.07, 0.30), float3(0.95, 0.85, 0.10), t * 2.0) : lerp(float3(0.95, 0.85, 0.10), float3(1.00, 0.10, 0.05), t * 2.0 - 1.0);
}
float3 PesDbgMusculo(int m, bool pierna, float a, float3 col) {
  float l = dot(col, float3(0.30, 0.59, 0.11));
  if (!pierna) return float3(l, l, l) * 0.35;
  if (a < -0.05) return float3(0.10, 0.10, 0.10);
  if (m == 2) {   // un color por musculo (tono = numero de musculo por la razon aurea: vecinos bien distintos)
    if (a < 0.01) return float3(0.20, 0.20, 0.20);
    float hue = frac(floor(saturate(a) * 16.0) * 0.618034);
    return saturate(abs(frac(hue + float3(0.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0) - 1.0) * 0.85 + 0.10;
  }
  if (m == 3) { float t = (a - 0.5) * 2.0; return t >= 0.0 ? lerp(float3(0.55, 0.55, 0.55), float3(1.00, 0.12, 0.05), saturate(t)) : lerp(float3(0.55, 0.55, 0.55), float3(0.05, 0.20, 1.00), saturate(-t * 2.0)); }
  if (m == 7) return a <= 0.001 ? float3(0.90, 0.08, 0.05) : lerp(float3(0.08, 0.25, 0.08), float3(0.10, 0.95, 0.20), saturate((a - 0.15) / 0.85));
  return PesDbgCalor(a);
}
// (20/12 b) z519 = 6 / 7 / 1 en los PS del kit (medias, short, camiseta): cuadricula de la UV1 (6 con color por u / v, 1 como la piel) o de la UV2 (7)
float3 PesDbgKit(float4 D, float3 col, float4 uv) {
  int m = (int)(D.z + 0.5);
  if (m == 1) return PesDbgGrid(uv.xy, float3(0.85, 0.35, 0.95));
  if (m == 6) return PesDbgGrid(uv.xy, float3(frac(uv.x), frac(uv.y), 0.35));
  if (m == 7) return PesDbgGrid(uv.zw, float3(0.30, 0.75, 0.95));
  return col;
}

