// PES21 FX (14/12, hilo "Mejorar el pelo real de las caras") - BUFFER DE HEBRAS DEL PELO, pixel shader (hairtan.cpp lo usa al repetir
// cada dibujo del pelo del juego: c75f6047 = cascara / pelo con la textura de la cara, 02f1d510 = tarjetas de pelo y barba).
// Agustin: "quiero que se vea como hair strand real que reaccione al sol como lo puede hacer el pelo real".
// Guarda, para el pixel de pelo que se ve, lo que la luz necesita y el G-buffer del juego no tiene:
//   xy = DIRECCION DE LA HEBRA en la vista (octaedro). No sale del modelo sino de la TEXTURA: se mide hacia donde corren los pelos
//        pintados (tensor de estructura sobre 9 muestras de color + alfa) y esa direccion de la textura se lleva a la superficie con
//        las derivadas de pantalla de la posicion y del uv (no depende de como venga la tangente del modelo). Asi el brillo sigue
//        cada mechon pintado, sus ondas y sus cruces, no el rectangulo de la tarjeta.
//   z  = pigmento: raiz de la luminancia del color del pelo (cuanto absorbe la fibra: negro casi todo, rubio poco)
//   w  = numero de hebra (1..255): corre el brillo de cada pelo un poco distinto, como la cuticula real; 0 = pixel sin pelo
// Fila 638: w = detalle de hebras (0 = 1).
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
cbuffer cPSMaterial : register(b4)
{
  struct
  {
    float4 m_materials[8];
  } g_psMaterial : packoffset(c0);
}
SamplerState g_samplerLinear_Clamp_s : register(s11);
Texture2D<float4> g_tex_diffuse : register(t0);
#ifdef PES_HT_SHELL
Texture2D<float4> g_tex_diffuse2 : register(t5);
#endif
Texture1D<float4> IniParams : register(t120);
#include "pes_hair41.hlsli"
// (15/12 q6o44g) b13 lo pone hairtan.cpp: x = 1 este dibujo es de un MODELO CON HEBRAS reales (hoy solo Messi); sin buffer = 0
cbuffer cPesHtFlag : register(b13) { float4 g_pesHtFlag; }

float PesHtHash(float2 p) { p = frac(p * float2(123.34, 456.21)); p += dot(p, p + 45.32); return frac(p.x * p.y); }
float2 PesHtOct(float3 n)
{
  n /= (abs(n.x) + abs(n.y) + abs(n.z) + 1e-6);
  float2 e = n.z >= 0.0 ? n.xy : (1.0 - abs(n.yx)) * float2(n.x >= 0.0 ? 1.0 : -1.0, n.y >= 0.0 ? 1.0 : -1.0);
  return e * 0.5 + 0.5;
}
// lo que la textura "dice" de las hebras: brillo del color + alfa (los pelos pintados se ven en los dos)
float PesHtF(float2 uv, float lod)
{
  float4 c = g_tex_diffuse.SampleLevel(g_samplerLinear_Clamp_s, uv, lod);
  return dot(c.xyz, float3(0.299, 0.587, 0.114)) + 0.75 * c.w;
}
// mismo tinte del pelo editable que 02f1d510 (color del material sobre la textura gris)
float3 PesHtTint(float3 c)
{
  if (g_psMaterial.m_materials[3].w != 0.0) return c;
  float3 s = g_psMaterial.m_materials[4].xyz + c - c * g_psMaterial.m_materials[4].xyz;
  float3 m = g_psMaterial.m_materials[3].xyz;
  float3 lo = 2.0 * s * m, hi = 1.0 - 2.0 * (1.0 - s) * (1.0 - m);
  float3 o = float3(s.x < 0.5 ? lo.x : hi.x, s.y < 0.5 ? lo.y : hi.y, s.z < 0.5 ? lo.z : hi.z);
  return g_psMaterial.m_materials[5].xyz * o;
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
  float2 uv = v2.xy;
  uint tw, th; g_tex_diffuse.GetDimensions(tw, th);
  float2 ts = float2(max(tw, 1u), max(th, 1u));
  // nivel de la textura por su eje FINO (las tarjetas van estiradas: por el eje estirado los pelos pintados se borran)
  float2 dxT = ddx(uv) * ts, dyT = ddy(uv) * ts;
  float lod = log2(max(min(length(float2(dxT.x, dyT.x)), length(float2(dxT.y, dyT.y))), 1e-4));
  float det = IniParams.Load(int2(638, 0)).w; det = det > 0.0 ? det : 1.0;

  // --- hacia donde corren los pelos pintados: tensor de estructura con 9 muestras (4 gradientes de 2x2) ---
  float lodS = clamp(lod + 0.5, 0.5, 7.0);
  float2 o = exp2(lodS) / ts;
  float f00 = PesHtF(uv + float2(-o.x, -o.y), lodS), f10 = PesHtF(uv + float2(0, -o.y), lodS), f20 = PesHtF(uv + float2(o.x, -o.y), lodS);
  float f01 = PesHtF(uv + float2(-o.x, 0), lodS),    f11 = PesHtF(uv, lodS),                   f21 = PesHtF(uv + float2(o.x, 0), lodS);
  float f02 = PesHtF(uv + float2(-o.x, o.y), lodS),  f12 = PesHtF(uv + float2(0, o.y), lodS),  f22 = PesHtF(uv + float2(o.x, o.y), lodS);
  float2 g0 = float2(f10 + f11 - f00 - f01, f01 + f11 - f00 - f10);
  float2 g1 = float2(f20 + f21 - f10 - f11, f11 + f21 - f10 - f20);
  float2 g2 = float2(f11 + f12 - f01 - f02, f02 + f12 - f01 - f11);
  float2 g3 = float2(f21 + f22 - f11 - f12, f12 + f22 - f11 - f21);
  float jxx = g0.x * g0.x + g1.x * g1.x + g2.x * g2.x + g3.x * g3.x;
  float jyy = g0.y * g0.y + g1.y * g1.y + g2.y * g2.y + g3.y * g3.y;
  float jxy = g0.x * g0.y + g1.x * g1.y + g2.x * g2.y + g3.x * g3.y;
  float tr = jxx + jyy;
  float coh = sqrt((jxx - jyy) * (jxx - jyy) + 4.0 * jxy * jxy) / (tr + 1e-6);   // 1 = todas las muestras de acuerdo
  float ang = 0.5 * atan2(2.0 * jxy, jxx - jyy + 1e-9);                         // direccion en que mas cambia = a traves de las hebras
  float2 dt = float2(-sin(ang), cos(ang));                                       // a lo largo de las hebras (en texeles)
  bool alongV = jxx >= jyy;                                                      // sin dato claro: las hebras corren a lo largo de v o de u
  float2 d0 = alongV ? float2(0, 1) : float2(1, 0);
  if (dot(dt, d0) < 0.0) dt = -dt;
  float conf = saturate(coh * 1.6 - 0.2) * smoothstep(0.0004, 0.004, tr);
  dt = normalize(lerp(d0, dt, conf));
  float2 duv = dt / ts;                                                          // la misma direccion en unidades de uv

  // --- esa direccion sobre la superficie: P(u, v) con las derivadas de pantalla (v3 = unitario hacia la camara, en la vista) ---
  float3 e = normalize(v3.xyz);
  float zl = g_psScene.m_projectionParam.z / (v0.z - g_psScene.m_projectionParam.w);
  float3 P = e * (zl / (abs(e.z) > 1e-3 ? e.z : 1e-3));
  float3 Px = ddx(P), Py = ddy(P);
  float2 ux = ddx(uv), uy = ddy(uv);
  float dj = ux.x * uy.y - ux.y * uy.x;
  float3 Pu = Px * uy.y - Py * ux.y, Pv = Py * ux.x - Px * uy.x;                // (x 1 / dj: el signo no importa para una direccion)
  float3 T = Pu * duv.x + Pv * duv.y;
  float tl = dot(T, T);
  // sin derivadas utiles (triangulo de canto o uv degenerado): la tangente / binormal del modelo
  float3 Tm = normalize(alongV ? v5.xyz : v4.xyz);
  T = (abs(dj) > 1e-12 && tl > 1e-20) ? T * rsqrt(tl) : Tm;
  // la hebra vive en la superficie: se le quita lo que le quede de la normal (ruido de las derivadas de la profundidad)
  float3 N = normalize(v6.xyz);
  float3 dTip = ddx(saturate(v1.x)) * Px + ddy(saturate(v1.x)) * Py;   // hacia donde crece raiz -> punta en pantalla (solo sirve en hebras del modelo)
  T = T - N * dot(T, N) * 0.85;
  T = normalize(T + Tm * 1e-4);

  // --- numero de hebra: una franja cada ~3 texeles a traves de las hebras + lo que la textura tenga pintado ahi ---
  float sAcross = alongV ? uv.x * ts.x : uv.y * ts.y, sAlong = alongV ? uv.y * ts.y : uv.x * ts.x;
  float k = sAcross / 3.0;
  float fade = saturate(1.5 - fwidth(k) * 1.5);                                  // una hebra mas chica que un pixel no titila
  float h = PesHtHash(float2(floor(k), 5.3 + floor(sAlong / 160.0)));
  float fine = PesHtF(uv, max(lod, 0.0));
  float mean9 = (f00 + f10 + f20 + f01 + f11 + f21 + f02 + f12 + f22) / 9.0;
  float jit = saturate(0.5 + ((h - 0.5) * 0.7 * fade + (fine - mean9) * 1.6) * det);

  // --- pigmento ---
#ifdef PES_HT_SHELL
  float3 col = g_tex_diffuse2.SampleLevel(g_samplerLinear_Clamp_s, v2.zw, max(lod, 0.0)).xyz;
#else
  float3 col = PesHtTint(g_tex_diffuse.SampleLevel(g_samplerLinear_Clamp_s, uv, max(lod, 0.0)).xyz);
#endif
  float pig = sqrt(saturate(dot(col, float3(0.299, 0.587, 0.114))));

  // (15/12 q6o44g, Agustin: "enfoque pelo real de hebras", "la punta ... la mejor reaccion a la luz") MODELO CON HEBRAS REALES (bandera de la
  // DLL en b13): el color de vertice del modelo (hair_high v9 de Messi, build3.py) trae R = lugar a lo largo de la hebra (0 raiz, 1 punta; desde la v11 viene en A y el VS lo pasa en x)
  // y B = numero al azar de la hebra (0..60 / 255). El numero de hebra sale de ahi (cada cinta es UNA hebra, no una franja de la textura)
  // y la punta, mas fina y con menos pigmento (el sol la aclara), deja pasar mas luz. Un modelo sin ese color (B = 0 en todo) queda como antes.
  if (g_pesHtFlag.x > 0.5 && v1.z > 0.5 / 255.0 && v1.z < 0.25) {
    jit = saturate(v1.z * 255.0 / 60.0);
    // (19/12 q6o44g, Agustin: "en el juego el pelo se renderiza como si fuera pelo normal hair cards por eso no se ve el paseo de la luz")
    // ERROR ENCONTRADO: la direccion de la hebra salia de la textura (arriba), pero en el modelo con hebras cada cinta tiene el MISMO uv
    // a lo largo (solo cambia de un borde al otro): el uv no dice hacia donde corre la hebra, las derivadas quedan degeneradas y la
    // direccion caia al azar entre el costado de la cinta (v4) y el largo (v5). Con el costado, el brillo y la luz que cruza se
    // calculaban como si la hebra fuera de lado a lado: una tarjeta plana. Ahora la hebra usa el largo real del modelo (v5 = largo de
    // la hebra en la vista, lo arma el VS) orientado de la raiz a la punta (por como crece v1.x en pantalla). Vale para pelo y barba.
    float3 Ts = normalize(v5.xyz);
    if (dot(Ts, dTip) < 0.0) Ts = -Ts;
    T = normalize(Ts - N * dot(Ts, N) + Ts * 1e-4);
    float tip = saturate(v1.x); tip *= tip;
    pig = saturate(pig * (1.0 + 0.45 * tip) + 0.06 * tip);
  }
  // (24/12 q6o44g) z en 16 bits: arriba el pigmento de siempre (lo que ya leen los demas, cambia menos de 0.4 %), abajo la clase del pelo (0..4) y
  // cuanto cielo le llega (0..50), para la luz de ambiente del pelo (fda6, fila 899)
  uint pes16 = (uint)(saturate(pig) * 255.0 + 0.5) << 8;
  if (g_pesHtFlag.x > 0.5 && v1.z > 0.5 / 255.0 && v1.z < 0.25) { int clA; float ciA; PesHairClase(v1.y, clA, ciA); pes16 |= (uint)clA * 51u + (uint)(ciA * 50.0 + 0.5); }
  else pes16 |= 255u;                                                            // sin dato (tarjetas del juego)
  pig = (float)pes16 / 65535.0;
  // w: 1..127 = numero de hebra de un pelo de tarjetas, 129..255 = lo mismo en un modelo con hebras reales (0 = sin pelo)
  return float4(PesHtOct(T), pig, (1.0 + 126.0 * jit + (g_pesHtFlag.x > 0.5 ? 128.0 : 0.0)) / 255.0);
}
