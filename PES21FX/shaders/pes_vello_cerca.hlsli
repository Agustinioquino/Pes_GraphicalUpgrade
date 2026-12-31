// PES21 FX (03/12 t9v02e, Agustin: "mejorar el pelo"; capturas 12:26: cejas y barba en manchas de bloques en primerisimo plano)
// VELLO DE CERCA. En primerisimo plano un texel de la textura de la cara (1024 px para toda la cabeza, ~0.3 mm) ocupa 6 a 8 pixeles:
// la ceja y la barba PINTADAS se ven como manchas con el borde de los bloques de compresion, y las tarjetas de la barba / el pelo
// recortan su alfa (estirado, con forma de mancha) con la trama fija de 8x8 del juego (el puntillado). Cuando la textura se agranda
// (mas de ~1.2 pixeles por texel) esto agrega pelos finos con direccion, fijos a la textura (no titilan ni se corren con la camara):
//  - cara (5ce3 / ce188): sobre la mascara del vello pintado (fhMask) pelos sueltos oscuros y la piel entre ellos apenas mas clara,
//    que PROMEDIAN el color pintado (de lejos queda igual); la base se lee 1 mip mas arriba para borrar el borde de los bloques.
//  - tarjetas del pelo y la barba (02f1 / c75f): el umbral del recorte pasa de la trama 8x8 de la pantalla a un "campo de pelos"
//    (0 en el centro de cada pelo, 1 entre pelos): donde el alfa es alto queda todo, donde baja quedan solo los pelos, finos.
// Fila 611: x fuerza (0..1), y densidad de pelos de la cara (3 = normal), z largo de los pelos de la cara en mm, w on.
// Fila vacia = prendido (1, 3, 2.5).
// Sin DLL nueva: solo shaders + filas del ini.
#ifndef PES_VELLO_CERCA_HLSLI
#define PES_VELLO_CERCA_HLSLI

float PesVcHash(float2 p) { p = frac(p * float2(123.34, 456.21)); p += dot(p, p + 45.32); return frac(p.x * p.y); }

// x fuerza, y pelos por mm, z largo mm; x = 0 -> apagado
float3 PesVcParams()
{
  float4 P = IniParams.Load(int2(611, 0));
  if (all(P == 0)) return float3(1.0, 3.0, 2.5);
  if (P.w < 0.5) return float3(0, 0, 0);
  return float3(saturate(P.x), clamp(P.y, 0.5, 8.0), clamp(P.z, 0.5, 12.0));
}

// pixeles de pantalla por texel del mip 0 (log2 sin tope: < 0 = la textura se agranda)
float PesVcMag(Texture2D<float4> tex, SamplerState s, float2 uv)
{
  return exp2(-tex.CalculateLevelOfDetailUnclamped(s, uv));
}

// direccion de los pelos en la uv (unitaria): la de la forma pintada a escala grande (tensor de estructura de la luminancia en los
// mips 3 y 4, perpendicular al gradiente: la ceja larga y angosta da pelos a lo largo); donde no hay forma clara, hacia abajo de la
// textura (barba). Escala grande a proposito: a escala fina la direccion cambia de un pixel a otro y los pelos salian ondulados
float2 PesVcDir(Texture2D<float4> tex, SamplerState s, float2 uv, float2 ts)
{
  float3 J = 0;
  float3 W = float3(0.2126, 0.7152, 0.0722);
  [unroll] for (int k = 0; k < 2; k++) {
    float lv = k == 0 ? 3.0 : 4.0;
    float2 o = (k == 0 ? 10.0 : 20.0) / ts;
    float gx = dot(tex.SampleLevel(s, uv + float2(o.x, 0), lv).xyz - tex.SampleLevel(s, uv - float2(o.x, 0), lv).xyz, W);
    float gy = dot(tex.SampleLevel(s, uv + float2(0, o.y), lv).xyz - tex.SampleLevel(s, uv - float2(0, o.y), lv).xyz, W);
    J += float3(gx * gx, gy * gy, gx * gy);
  }
  float tr = J.x + J.y;
  float df = sqrt((J.x - J.y) * (J.x - J.y) + 4.0 * J.z * J.z);
  float coh = tr > 1e-7 ? saturate(df / tr) : 0.0;
  coh *= saturate(tr * 200.0);                                  // gradientes casi nulos (barba pareja): sin direccion propia
  float ang = 0.5 * atan2(2.0 * J.z, J.x - J.y);               // direccion del gradiente
  float2 d = float2(-sin(ang), cos(ang));                       // los pelos van perpendiculares
  float2 down = float2(0.0, 1.0);
  if (dot(d, down) < 0.0) d = -d;
  return normalize(lerp(down, d, coh * coh) + float2(1e-4, 0));
}

// una capa de pelos: p en mm sobre la textura, dir unitaria, sp separacion mm, L largo mm, dens 0..1 (que celdas tienen pelo).
// Devuelve x = cobertura del pelo (con borde suave de 1 pixel), y = distancia al centro normalizada (0 centro .. 1 entre pelos)
// dpx / dpy = derivadas de p en pantalla (se toman al entrar, fuera de ramas): el borde de 1 pixel sin fwidth dentro de un if
float2 PesVcLayer(float2 p, float2 dpx, float2 dpy, float2 dir, float sp, float L, float dens, float seed)
{
  float2 per = float2(-dir.y, dir.x);
  float s = dot(p, per) / sp, a = dot(p, dir);
  float aa = max(abs(dot(dpx, per)) + abs(dot(dpy, per)), 1e-5) / sp;
  float id = floor(s);
  float r1 = PesVcHash(float2(id, seed)), r2 = PesVcHash(float2(id, seed + 7.7));
  float aL = a / L + r1 * 3.7;                                  // pelos corridos al azar a lo largo
  float seg = floor(aL), t = frac(aL);
  float r3 = PesVcHash(float2(id + seg * 17.0, seed + 3.1));
  float c = 0.5 + (r2 - 0.5) * 0.45 + (t - 0.5) * (r3 - 0.5) * 0.5;   // centro del pelo dentro de la celda, apenas inclinado
  float d = abs(frac(s) - c);
  float taper = sqrt(saturate(sin(3.14159 * saturate(t * 1.15)))); // raiz gruesa, punta fina
  float w = 0.22 * taper;                                       // medio ancho en celdas (pelo ~45 % de la separacion)
  float on = step(r3, dens);
  float cov = saturate((w - d) / aa + 0.5) * on;
  float dist = on > 0.5 ? saturate(d / max(w * 2.2, 1e-3)) : 1.0;
  return float2(cov, dist);
}

// CARA: alb = albedo ya leido, fh = mascara del vello pintado (0..1), uv = uv de la difusa. Devuelve el albedo con pelos.
// Pelos SUELTOS (no un rayado continuo): celdas de 1.25 mm con 6 pelos posibles cada una (centro, largo, giro +-14 grados al azar,
// fijos a la textura); cada pixel mira las 9 celdas de alrededor y se queda con el pelo mas cubriente. Cuantos pelos de cada celda
// existen sale de la mascara (fh) y de y611. Pelo = color pintado x 0.45; la piel entre pelos se aclara lo justo para que el color
// medio no cambie (de lejos, al irse el detalle, queda el color pintado). Probado fuera del juego sobre la captura 12:26:48.
float3 PesVcFace(Texture2D<float4> tex, SamplerState s, float2 uv, float3 alb, float fh, out float detW)
{
  detW = 0.0;
  const float mmPerUv = 300.0;                                  // ~30 cm de cabeza por vuelta de textura (como el borrado de la ceja)
  float2 p = uv * mmPerUv, dpx = ddx(p), dpy = ddy(p);
  float aa = max(max(length(dpx), length(dpy)), 1e-4);          // mm por pixel
  float mag = PesVcMag(tex, s, uv);
  float3 P = PesVcParams();
  if (P.x <= 0.0 || fh < 0.02) return alb;
  detW = saturate((mag - 1.2) / 1.8) * P.x;
  if (detW < 0.002) return alb;
  uint tw, th; tex.GetDimensions(tw, th);
  float2 dir0 = PesVcDir(tex, s, uv, float2(max(tw, 1u), max(th, 1u)));
  // base sin el borde de los bloques de compresion: 1 mip mas arriba (el color medio del trazo)
  float3 base = lerp(alb, tex.SampleLevel(s, uv, 1.0).xyz, detW);
  const float C = 1.25, wmm = 0.045;                             // celda (mm), medio ancho de la raiz (mm)
  const int K = 6;
  float keep = saturate(fh * 0.5 * P.y / 3.0);                  // y611 = 3 -> la mitad de los pelos donde la mascara es plena
  float cov = 0.0;
  float2 ci = floor(p / C);
  [unroll] for (int oy = -1; oy <= 1; oy++)
  [unroll] for (int ox = -1; ox <= 1; ox++) {
    float2 c = ci + float2(ox, oy);
    [unroll] for (int k = 0; k < K; k++) {
      float r3 = PesVcHash(float2(c.x * 1.7 + k, c.y * 0.9 + 11.0));
      if (r3 >= keep) continue;
      float r1 = PesVcHash(float2(c.x + k * 0.137, c.y + 3.1)), r2 = PesVcHash(float2(c.x + 5.3, c.y + k * 0.291));
      float r4 = PesVcHash(float2(c.x + k * 2.3, c.y * 1.3 + 7.0)), r5 = PesVcHash(float2(c.x + k, c.y + k * 3.3));
      float a = (r4 - 0.5) * 0.5, ca = cos(a), sa = sin(a);
      float2 d = float2(dir0.x * ca - dir0.y * sa, dir0.x * sa + dir0.y * ca);
      float L = P.z * (0.6 + 0.6 * r5);
      float2 q = p - (c + float2(r1, r2)) * C;
      float t = dot(q, d) / L + 0.5;                            // 0 raiz .. 1 punta
      if (t < -0.02 || t > 1.02) continue;
      float tc = saturate(t);
      float dist = length(q - d * ((tc - 0.5) * L));
      float w = wmm * (0.4 + 0.6 * sqrt(1.0 - tc));             // se afina hacia la punta
      cov = max(cov, saturate((w - dist) / aa + 0.5));
    }
  }
  cov *= 0.9;
  float cm = min(float(K) * (P.z * 0.9) * (2.0 * wmm * 0.8) / (C * C) * keep * 0.9, 0.9);   // cobertura media esperada
  const float dk = 0.45;
  float lt = clamp((1.0 - cm * dk) / (1.0 - cm), 1.0, 1.7);
  float kf = lerp(lt, dk, cov);
  float3 col = base * lerp(1.0, kf, saturate(fh * 1.2));
  return lerp(alb, col, detW);
}

// TARJETAS (pelo / barba). Se llama una vez fuera de ramas (derivadas): x = cuanto entra (0 lejos .. 1 cerca), y = campo de pelos
// (0 en el centro de un pelo, 1 entre pelos). acrossU de PESStrand: el alfa cambia a lo ancho de u -> los pelos corren a lo largo de v
float2 PesVcCard(Texture2D<float4> tex, SamplerState s, float2 uv, bool acrossU)
{
  uint tw, th; tex.GetDimensions(tw, th);
  float2 ts = float2(max(tw, 1u), max(th, 1u));
  float2 p = uv * ts, dpx = ddx(p), dpy = ddy(p);              // en texeles de la tarjeta
  float mag = PesVcMag(tex, s, uv);
  float3 P = PesVcParams();
  float wM = saturate((mag - 1.5) / 1.5) * P.x;
  if (wM < 0.002) return float2(0, 1);
  float2 dir = acrossU ? float2(0, 1) : float2(1, 0);
  float2 l1 = PesVcLayer(p, dpx, dpy, dir, 0.75, 60.0, 1.0, 2.1);
  float2 l2 = PesVcLayer(p + 0.31, dpx, dpy, dir, 0.55, 45.0, 0.8, 8.3);
  return float2(wM, min(l1.y, l2.y));
}
// umbral del recorte: el de la trama del juego (ditherT, de 0 a tMax) de lejos, el campo de pelos de cerca
float PesVcThresh(float2 vc, float ditherT, float tMax) { return lerp(ditherT, (0.08 + 0.92 * vc.y) * tMax, vc.x); }
#endif
