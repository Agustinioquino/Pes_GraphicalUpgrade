// PES21 FX - funciones compartidas (se incluye con #include "pes_common.hlsli" DESPUES de declarar IniParams)
// Curva del dia, perfil de transmision de la piel y tamano angular del sol.
#ifndef PES_COMMON_HLSLI
#define PES_COMMON_HLSLI

// ---------------------------------------------------------------- curva del dia (slots 65..67)
// x65 on | y65 sol al amanecer | z65 sol a media manana | w65 sol al mediodia      (multiplicadores de intensidad)
// x66 ambiente amanecer | y66 ambiente mediodia | z66 niebla amanecer | w66 niebla mediodia
// x67 calidez al amanecer | y67 "hora azul" (sol en el horizonte) | z67 angulo del amanecer (grados) | w67 angulo del mediodia
struct PESDay { float sun; float amb; float fog; float warm; float blue; float t; float on; };

PESDay PESDayCurve(float sinElev, float dayK)
{
  PESDay d; d.sun = 1; d.amb = 1; d.fog = 1; d.warm = 0; d.blue = 0; d.t = 1; d.on = 0;
  float4 A = IniParams.Load(int2(65,0));
  if (A.x < 0.5 || dayK <= 0.001) return d;
  float4 B = IniParams.Load(int2(66,0));
  float4 C = IniParams.Load(int2(67,0));
  float elev = degrees(asin(saturate(sinElev)));
  float a0 = clamp(C.z, 1.0, 40.0);
  float a1 = clamp(C.w, a0 + 5.0, 90.0);
  float t = saturate((elev - a0) / (a1 - a0));
  float ts = t * t * (3.0 - 2.0 * t);
  float sun = (t < 0.5) ? lerp(A.y, A.z, smoothstep(0.0, 0.5, t)) : lerp(A.z, A.w, smoothstep(0.5, 1.0, t));
  // con el sol pegado al horizonte la luz directa se apaga de a poco (atmosfera)
  sun *= lerp(0.55, 1.0, smoothstep(0.0, a0, elev));
  d.on = dayK;
  d.t = ts;
  d.sun = lerp(1.0, max(sun, 0.0), dayK);
  d.amb = lerp(1.0, max(lerp(B.x, B.y, ts), 0.0), dayK);
  d.fog = lerp(1.0, max(lerp(B.z, B.w, ts), 0.0), dayK);
  d.warm = saturate(C.x) * (1.0 - ts) * dayK;
  d.blue = saturate(C.y) * (1.0 - smoothstep(0.0, a0, elev)) * dayK;
  return d;
}

// contraste de dia (20/10): x109 (0..1) sube el sol y baja la luz ambiente a la vez, solo con sol real (kSun):
// en las capturas automaticas el lado en sombra de los jugadores quedaba casi tan claro como el lado al sol
float PESDaySunMul(float kSun) { float k = saturate(IniParams.Load(int2(109,0)).x) * saturate(kSun); return 1.0 + 0.5 * k; }
// (20/10) ganancia de la luz ambiente calibrada por el medidor de luz de la DLL (125.x; 1 = sin cambio)
float PESAmbGain() { float g = IniParams.Load(int2(125,0)).x; return g > 0.05 ? g : 1.0; }
// (12/12 tc7k1c) ganancia del ambiente SOLO de la piel (lightmeter.cpp, 623.x): la piel de espaldas al sol llegaba casi tan clara
// como la que mira al sol (cara plana de dia). 1 = sin cambio; la fila la escribe la DLL (sin DLL nueva queda en 0 -> 1)
// (13/12 tc7k1c, Agustin: "los colores de la piel a veces se ven apagados y los brazos mucho mas apagados") el medidor pedia un
// objetivo de cara fisica (9 : 1) y bajaba el ambiente de la piel hasta 0.44 (luz.txt 12/12 20:00-20:12): la piel a la sombra
// quedaba gris y saltaba entre 0.44 y 1.29 segun la toma. Ahora es solo un retoque: entre 0.85 y 1.1
float PESSkinAmbGain() { float g = IniParams.Load(int2(623,0)).x; return g > 0.05 ? clamp(g, 0.85, 1.1) : 1.0; }
float PESDayAmbMul(float kSun) { float k = saturate(IniParams.Load(int2(109,0)).x) * saturate(kSun); return 1.0 - 0.4 * k; }

// tinte calido del sol: 0 = blanco calido, 1 = naranja de atardecer (conserva la luminancia)
float3 PESWarmTint(float3 c, float warm)
{
  const float3 LW = float3(0.2126, 0.7152, 0.0722);
  float3 tint = lerp(float3(1.0, 1.0, 1.0), float3(1.0, 0.72, 0.46), warm);
  return c * tint * (dot(c, LW) / max(dot(c * tint, LW), 1e-4));
}
// PES21 atmosfera fisica (20/10): transmitancia del sol por la atmosfera (Rayleigh + Mie con la masa de aire de
// Kasten-Young), normalizada al cenit: con el sol alto no cambia el color del archivo de luz y, al bajar, vira a naranja
// y luego a rojo como de verdad (la curva del dia a mano solo llega a naranja). Solo el color: la intensidad la sigue
// llevando la curva del dia. 121: x on | y turbiedad (2 aire limpio .. 8 bruma) | z fuerza
float3 PESAtmoSunTint(float sinElev, float turb)
{
  float e = saturate(sinElev); float elevDeg = degrees(asin(e));
  float m = 1.0 / (e + 0.50572 * pow(elevDeg + 6.07995, -1.6364));          // masa de aire relativa (1 al cenit, ~38 en el horizonte)
  float3 tauR = float3(5.8e-6, 13.5e-6, 33.1e-6) * 8000.0;                   // Rayleigh vertical (680 / 550 / 440 nm)
  float3 tauM = (0.02 * max(turb - 1.0, 0.0)) * float3(0.92, 1.0, 1.1);      // Mie (aerosoles): casi gris
  float3 T = exp(-(tauR + tauM) * m);
  float3 Tz = exp(-(tauR + tauM));
  return T / max(Tz, 1e-4);
}
float3 PESSunTintFinal(float3 c, float warm, float sinElev, float kSun)
{
  float4 AT = IniParams.Load(int2(121,0));
  if (AT.x < 0.5) return PESWarmTint(c, warm);
  const float3 LW = float3(0.2126, 0.7152, 0.0722);
  float3 Tn = PESAtmoSunTint(sinElev, AT.y > 0.5 ? AT.y : 2.5);
  float3 t = c * Tn * (dot(c, LW) / max(dot(c * Tn, LW), 1e-4));
  return lerp(c, t, saturate(AT.z > 0.0 ? AT.z : 1.0) * saturate(kSun));
}
// (12/11 23:50, Agustin: "en las sombras que no cambie el color a otro") color del sol tal como lo deja PESSunColor en las pasadas del
// sol, solo los pasos de color (z4 realismo con el sol bajo, calidez de la curva del dia, atmosfera fisica x121; la intensidad no) y con
// luminancia 1. c = color del archivo de luz (m_lightColor0, en la composicion pLc_color), sinE = seno de la altura del sol. Lo usa la
// composicion (619, x447: la sombra del pasto con el mismo verde que al sol). Si cambia el color en PESSunColor, cambiarlo aca tambien
float3 PESSunChroma(float3 c, float sinE)
{
  const float3 LW = float3(0.2126, 0.7152, 0.0722);
  float4 S4c = IniParams.Load(int2(4,0));
  float kSc = saturate((c.r / max(c.b, 1e-4) - 0.85) * 4.0);              // sol real (luz calida); de noche las torres casi no cambian
  float lowC = 1.0 - smoothstep(0.10, 0.60, sinE);
  float3 tintC = lerp(float3(1.0, 0.962, 0.905), float3(1.0, 0.80, 0.60), lowC);
  float kC = (S4c.z > 0 ? saturate(S4c.z) : 0.0) * kSc;
  float3 rC = lerp(c, dot(c, LW) * tintC / dot(tintC, LW), kC);
  PESDay dyC = PESDayCurve(sinE, kSc);
  rC = PESSunTintFinal(rC, dyC.warm, sinE, kSc);
  return rC / max(dot(rC, LW), 1e-5);
}
// tinte azulado de la luz ambiente en la hora azul
float3 PESBlueTint(float3 c, float blue)
{
  const float3 LW = float3(0.2126, 0.7152, 0.0722);
  float3 tint = lerp(float3(1.0, 1.0, 1.0), float3(0.72, 0.82, 1.0), blue);
  return c * tint * (dot(c, LW) / max(dot(c * tint, LW), 1e-4));
}

// ---------------------------------------------------------------- cielo fisico (21/10, slots 149 / 150)
// Dispersion de Rayleigh y de Mie (aerosoles segun la turbiedad y121: espesor optico 0.09 x (T - 1)) integrada a lo largo
// del rayo de vista en una atmosfera esferica, con la transmitancia hacia el sol por masa de aire local (Kasten-Young) y
// el ozono en el camino del sol (azul del cenit al atardecer), mas un termino de dispersion multiple aproximado (fuente
// isotropica azulada). Mismo modelo que la DLL (config.cpp, PhysSky) para el color de la luz de cielo (150).
// Devuelve la radiancia del cielo en la direccion d (mundo, Y arriba) con el sol en s, RELATIVA a la de una superficie
// blanca iluminada de frente por el sol que llega al suelo: en la convencion del juego (luz = albedo x color del sol)
// basta multiplicar por la luminancia del sol del juego.
static const float3 PES_SKY_BR = float3(5.802e-6, 13.558e-6, 33.1e-6);   // Rayleigh por metro (680 / 550 / 440 nm)
static const float3 PES_SKY_BO = float3(0.650e-6, 1.881e-6, 0.085e-6);   // ozono por metro (densidad pico; columna ~15 km)
static const float3 PES_SUN_TOA = float3(1.1099, 0.9762, 0.9125);        // sol fuera de la atmosfera (5778 K), luminancia 1
float PESAirMass(float sinE)
{
  float e = degrees(asin(saturate(sinE)));
  return 1.0 / (max(sinE, 0.0) + 0.50572 * pow(e + 6.07995, -1.6364));
}
float3 PESSunGroundPhys(float sinE, float turb)   // color del sol al llegar al suelo (sin normalizar)
{
  float m = PESAirMass(sinE);
  float aod = 0.09 * max(turb - 1.0, 0.1);
  return PES_SUN_TOA * exp(-(PES_SKY_BR * 8000.0 + aod + PES_SKY_BO * 15000.0) * m);
}
float3 PESSkyPhys(float3 d, float3 s, float turb, int N)
{
  const float Re = 6360e3, Ra = 6460e3, HR = 8000.0, HM = 1200.0;
  const float3 LW = float3(0.2126, 0.7152, 0.0722);
  float aod = 0.09 * max(turb - 1.0, 0.1);
  float bMe = aod / HM, bMs = bMe * 0.9;
  d = normalize(float3(d.x, max(d.y, 1e-4), d.z));                     // bajo el horizonte: el del horizonte
  float3 p0 = float3(0.0, Re + 20.0, 0.0);
  float b = dot(p0, d), c = dot(p0, p0) - Ra * Ra;
  float tmax = -b + sqrt(max(b * b - c, 0.0));
  float mu = dot(d, s);
  float PR = 0.0596831 * (1.0 + mu * mu);
  const float g = 0.8;
  float PM = 0.1193662 * (1.0 - g * g) * (1.0 + mu * mu) / ((2.0 + g * g) * pow(max(1.0 + g * g - 2.0 * g * mu, 1e-4), 1.5));
  const float3 msTint = float3(0.80, 1.0, 1.42);
  float3 L = 0.0, tau = 0.0; float prev = 0.0;
  [loop] for (int i = 0; i < N; i++) {
    float f1 = (i + 1.0) / N;
    float t1 = tmax * f1 * f1;                                        // pasos mas cortos cerca de la camara
    float t = 0.5 * (prev + t1), ds = t1 - prev; prev = t1;
    float3 p = p0 + d * t; float r = length(p); float h = max(r - Re, 0.0);
    float rR = exp(-h / HR), rM = exp(-h / HM);
    float3 dtau = (PES_SKY_BR * rR + bMe * rM) * ds;
    float3 Tv = exp(-(tau + 0.5 * dtau));
    float sinE = dot(p / r, s);
    float m = PESAirMass(sinE);
    float3 Ts = sinE > -0.05 ? exp(-(PES_SKY_BR * HR * rR + bMe * HM * rM + PES_SKY_BO * 15000.0) * m) : 0.0;
    float psi = (0.15 + 0.25 * (max(sinE, 0.0) + 0.15)) * 0.1114085;   // (luz del cielo + rebote del suelo) / 4 pi x 1.4
    L += ((PES_SKY_BR * rR * PR + bMs * rM * PM) * Ts + (PES_SKY_BR * rR + bMs * rM) * dot(Ts, LW) * msTint * psi) * Tv * ds;
    tau += dtau;
  }
  return 3.14159265 * L * PES_SUN_TOA / max(dot(PESSunGroundPhys(s.y, turb), LW), 1e-6);
}

// ---------------------------------------------------------------- piel: transmision (perfil de Jimenez 2010)
// d = grosor que atraviesa la luz, ya escalado (0 = nada, ~1 = ya casi no pasa luz). Devuelve cuanta luz pasa por canal.
float3 PESSkinTransmittance(float d)
{
  float dd = -d * d;
  return float3(0.233, 0.455, 0.649) * exp(dd / 0.0064)
       + float3(0.100, 0.336, 0.344) * exp(dd / 0.0484)
       + float3(0.118, 0.198, 0.000) * exp(dd / 0.187)
       + float3(0.113, 0.007, 0.007) * exp(dd / 0.567)
       + float3(0.358, 0.004, 0.000) * exp(dd / 1.99)
       + float3(0.078, 0.000, 0.000) * exp(dd / 7.41);
}

// (25/10) color de la contraluz: la transmitancia fisica (perfil de Jimenez) es casi rojo puro y despues la composicion la
// multiplica por el albedo de la piel, que ya es rojizo: orejas y nariz quedaban naranja saturado. Como en los perfiles de
// subsuperficie de los motores nuevos (tinte de transmision + albedo), k lleva el color hacia un rosado calido con el mismo
// brillo, y el albedo pone el resto. k = 0: rojo fisico puro.
float3 PESTransColor(float3 T, float k)
{
  const float3 lw = float3(0.2126, 0.7152, 0.0722);
  const float3 tint = float3(1.0, 0.56, 0.40);
  float3 warm = dot(T, lw) / dot(tint, lw) * tint;
  return lerp(T, warm, saturate(k));
}

// (25/10) brillo fino de la piel por zona (doble lobulo como Unreal / MetaHuman): la rugosidad del lobulo fino sale de la del
// pixel (G-buffer de la cara, que ya trae zona T, poros, sudor y Toksvig) en vez de 0.18 fijo: nariz y frente brillan mas
// fino, mejillas mas mate, y de lejos los poros no titilan. k = w5 (0 = como antes). Devuelve la rugosidad perceptual.
float PESSkinSharpRough(float roughG, float k)
{
  float r = clamp(roughG * 0.45, 0.12, 0.32);
  return lerp(0.18, r, saturate(k));
}
// (12/11, piel v2 w124) visibilidad de Smith-GGX correlacionada (Heitz 2014, la de UE5 / Filament) del lobulo fino. Sin v2 queda el
// 0.25 fijo de antes, que es el valor justo solo de frente: con luz rasante y en el borde de la cara el brillo quedaba corto. La
// usan las 7 pasadas del sol y pes_skinlight (focos), asi el brillo fino es el mismo con cualquier luz
float PESSkinVis(float nl, float nv, float a4)
{
  if (IniParams.Load(int2(124, 0)).w < 0.5) return 0.25;
  nl = max(nl, 1e-3); nv = max(nv, 1e-3);
  return min(0.5 / max(nl * sqrt(nv * nv * (1.0 - a4) + a4) + nv * sqrt(nl * nl * (1.0 - a4) + a4), 1e-4), 1.0);
}
// oclusion del lobulo fino: el piso de 0.3 hacia brillar el fondo de pliegues y comisuras aunque la cara bajara ahi la
// intensidad especular (cavidades x35 / t23). Con k = 1 el piso se apaga solo donde la intensidad cae casi a cero.
float PESSkinSharpOcc(float specInt, float k)
{
  return saturate(specInt * 2 + 0.3 * lerp(1.0, saturate(specInt * 6.0), saturate(k)));
}

// ---------------------------------------------------------------- sol con tamano angular (Karis 2013)
// La rugosidad efectiva crece con el disco del sol; se devuelve la rugosidad nueva y la normalizacion de energia.
float PESSunWidenAlpha(float alpha, float sunDeg, out float energy)
{
  float r = radians(max(sunDeg, 0.0)) * 0.5;
  float a2 = saturate(alpha + 0.5 * r);
  energy = (alpha * alpha) / max(a2 * a2, 1e-6);
  return a2;
}

// ---------------------------------------------------------------- nubes volumetricas (slots 83..86)
// x83 on | y83 cobertura 0..1 | z83 densidad | w83 altura de la base (m)
// x84 espesor (m) | y84 viento (m/s) | z84 direccion del viento (grados) | w84 tamano de las nubes (m)
// x85 luz del sol en la nube | y85 luz ambiente en la nube | z85 sombra de nubes en el suelo 0..1 | w85 pasos (calidad)
// x86 forma: 0 cumulo .. 1 estrato | y86 invertir eje vertical | z86 invertir adelante/atras | w86 tiempo propio (0 = reloj del juego)
float PESHash1(float3 p)
{
  p = frac(p * 0.3183099 + float3(0.1, 0.17, 0.23));
  p *= 17.0;
  return frac(p.x * p.y * p.z * (p.x + p.y + p.z));
}
float PESNoise3(float3 x)
{
  float3 i = floor(x); float3 f = frac(x); f = f * f * (3.0 - 2.0 * f);
  return lerp(lerp(lerp(PESHash1(i + float3(0,0,0)), PESHash1(i + float3(1,0,0)), f.x),
                   lerp(PESHash1(i + float3(0,1,0)), PESHash1(i + float3(1,1,0)), f.x), f.y),
              lerp(lerp(PESHash1(i + float3(0,0,1)), PESHash1(i + float3(1,0,1)), f.x),
                   lerp(PESHash1(i + float3(0,1,1)), PESHash1(i + float3(1,1,1)), f.x), f.y), f.z);
}
float PESFbm3(float3 p, int oct)
{
  float a = 0.5, s = 0.0, n = 0.0;
  [loop] for (int i = 0; i < oct; i++) { s += a * PESNoise3(p); n += a; p = p * 2.03 + 11.7; a *= 0.5; }
  return s / max(n, 1e-4);
}
struct PESCloudParams { float on; float cover; float dens; float hBase; float thick; float3 wind; float scale; float shape; float t; float sh; float shK; };
PESCloudParams PESCloudLoad(float tGame)
{
  PESCloudParams c;
  float4 A = IniParams.Load(int2(83,0)), B = IniParams.Load(int2(84,0)), D = IniParams.Load(int2(86,0));
  c.on = A.x; c.cover = saturate(A.y); c.dens = A.z > 0 ? A.z : 1.0;
  c.hBase = A.w > 100.0 ? A.w : 1500.0;
  c.thick = B.x > 100.0 ? B.x : 1200.0;
  float ang = radians(B.z);
  c.wind = float3(cos(ang), 0.0, sin(ang)) * max(B.y, 0.0);
  c.scale = B.w > 100.0 ? B.w : 2500.0;
  c.shape = saturate(D.x);
  // (21/10) tiempo de las nubes: el reloj del juego que acumula la DLL (157.x: la pausa congela las nubes y la camara lenta
  // las frena); con una DLL vieja, el tiempo que pasa el juego al shader
  float4 CKt = IniParams.Load(int2(157,0));
  c.t = D.w > 0.0 ? D.w : (CKt.y > 0.5 ? CKt.x : tGame);
  // (21/10) sombras de nubes sin dibujar las nubes en el cielo (152: x on | y cobertura | z fuerza | w tamano en m): para el
  // cielo pintado del estadio o el cielo fisico. Con las nubes volumetricas prendidas manda su capa (y su fuerza z85).
  float4 S2 = IniParams.Load(int2(152,0)), Q85c = IniParams.Load(int2(85,0));
  c.sh = (A.x > 0.5 || S2.x > 0.5) ? 1.0 : 0.0;
  c.shK = A.x > 0.5 ? Q85c.z : S2.z;
  if (A.x < 0.5 && S2.x > 0.5) { c.cover = saturate(S2.y); c.scale = S2.w > 100.0 ? S2.w : 2500.0; c.shape = 0.0; }
  return c;
}
// densidad en un punto del mundo (m): 0 = aire, ~1 = nube densa. hN = altura relativa dentro de la capa (0 base .. 1 tope)
float PESCloudDensity(float3 pW, PESCloudParams c, int oct)
{
  float hN = saturate((pW.y - c.hBase) / c.thick);
  float3 q = (pW + c.wind * c.t) / c.scale;
  q += float3(0.0, c.t * 0.0012, c.t * 0.0005);   // evolucion lenta de la forma, ademas del viento (21/10: 3.3x mas lenta)
  q.y *= lerp(2.5, 1.2, c.shape);                 // cumulos: mas altos que anchos; estratos: capas chatas
  float base = PESFbm3(q, oct);
  // perfil vertical: base plana y tope redondeado (cumulo) o capa uniforme (estrato)
  float prof = lerp(smoothstep(0.0, 0.12, hN) * (1.0 - smoothstep(0.45, 1.0, hN)), smoothstep(0.0, 0.08, hN) * (1.0 - smoothstep(0.7, 1.0, hN)), c.shape);
  float cov = lerp(0.72, 0.30, c.cover);          // umbral: mas cobertura = umbral mas bajo
  float d = saturate((base - cov) / max(1.0 - cov, 0.05)) * prof;
  // erosion en los bordes con detalle fino
  if (d > 0.001 && oct >= 4) { float det = PESFbm3(q * 6.3 + 3.1, 2); d = saturate(d - (1.0 - d) * det * 0.35); }
  return d * c.dens;
}
// (26/10) sol estable en el mundo (hacia el sol) para el cielo, el disco del sol, los rayos y las sombras de nubes. La DLL lo
// publica en 312 (w > 0.5): en la previa y en las repeticiones el motor gira la luz de toma en toma y este no gira (es el del
// juego normal o, hasta tenerlo, el del archivo del cielo). Sin dato: sunLight (el sol de la luz de este cuadro).
float3 PESSunStable(float3 sunLight) { float4 S = IniParams.Load(int2(312, 0)); return (S.w > 0.5 && S.y > 0.0) ? normalize(S.xyz) : sunLight; }
// sombra de nubes sobre un punto del mundo: transmitancia 0..1 a lo largo de la direccion del sol (2 muestras en la capa)
float PESCloudShadow(float3 pW, float3 sunW, PESCloudParams c)
{
  if (c.sh < 0.5 || sunW.y < 0.03) return 1.0;
  float tb = (c.hBase - pW.y) / sunW.y;
  float3 p0 = pW + sunW * (tb + c.thick * 0.25 / sunW.y);
  float3 p1 = pW + sunW * (tb + c.thick * 0.60 / sunW.y);
  float3 p2 = pW + sunW * (tb + c.thick * 0.85 / sunW.y);
  float d = PESCloudDensity(p0, c, 3) + PESCloudDensity(p1, c, 3) + PESCloudDensity(p2, c, 3);
  return exp(-d * 3.0);   // 18/10 b: mas opaca (antes 1.6 con 2 muestras: casi no se notaba)
}


// ---------------------------------------------------------------- tono de piel (20/10, 140)
// Indice de melanina 0 (piel muy clara) .. 1 (piel muy oscura) desde el albedo lineal de la piel: la luminancia de la piel
// real va de ~0.47 (muy clara) a ~0.065 (muy oscura); en escala logaritmica, como la percibe el ojo.
float PESMelanin(float3 alb) {
  float L = dot(alb, float3(0.2126, 0.7152, 0.0722));
  return saturate(log2(0.47 / max(L, 1e-3)) / 2.85);
}
// Lugar de la piel ("skin locus"): todas las pieles humanas caen en una franja angosta de cromaticidad (R > G > B, matiz
// ~20-25 grados) que se corre de rosado-palido a marron-calido con la melanina (mediciones de reflectancia, p. ej. la base
// de Weyrich 2006). Las texturas del juego y la luz del estadio a veces la sacan de esa franja (naranja, amarillo, gris
// verdoso). Se acerca la cromaticidad al lugar de la piel PARA ESA MISMA CLARIDAD (el tono propio de cada jugador se
// conserva) y solo en pixeles que ya parecen piel (barba, cejas y pelo pintados quedan como estan).
float3 PESSkinLocus(float3 alb, float k) {
  float sum = alb.r + alb.g + alb.b;
  if (sum < 0.03 || k <= 0.0) return alb;
  float L = dot(alb, float3(0.2126, 0.7152, 0.0722));
  float m = PESMelanin(alb);
  const float3 cL = float3(0.437, 0.310, 0.253), cM = float3(0.493, 0.301, 0.206), cD = float3(0.522, 0.289, 0.189);
  float3 tgt = m < 0.5 ? lerp(cL, cM, m * 2.0) : lerp(cM, cD, m * 2.0 - 1.0);
  float3 c = alb / sum;
  float w = saturate(k) * saturate(1.0 - length(c - tgt) / 0.15);
  // (27/10) los labios no son piel para esto: su rosado (azul tan alto como el verde, en la piel el azul queda ~20 % abajo)
  // caia dentro de la franja y se corria hacia el tono de la cara: labios marrones
  w *= 1.0 - smoothstep(0.88, 0.98, c.b / max(c.g, 1e-4));
  float3 o = lerp(c, tgt, w) * sum;
  return o * (L / max(dot(o, float3(0.2126, 0.7152, 0.0722)), 1e-4));
}
#include "pes_skin5.hlsli"   // (03/12 08uxdh) piel v5 (fila 616)
#endif

// (31/10) sombra alineada por shader (w337): el motor arma m_shadowProjection con la vista -> mundo al reves ([R | c] en vez
// de [R^T | c]), por eso la sombra del sol gira con la camara (en TV R es simetrica y no se nota). En vez de corregir el
// cbuffer desde la DLL (sombra_parche 1, que tocaba subidas que no eran la escena), se corrige el punto antes de proyectarlo:
// p' = R^T R^T p, con R = 3x3 de m_view (filas de memoria = columnas en HLSL). Se aplica al mismo p (en vista, ya con el
// desplazamiento z de m_shadowProjection2._m33) que el juego multiplica por m_shadowProjection.
// (03/11) w337 = 2 (v2): el signo. Con los registros del 03/11 (estadio 29, m_view y m_shadowProjection del mismo cuadro y la
// matriz de los oclusores b2 c8..c10 = mundo -> luz, que coincide con el sol de la atmosfera) la 3x3 del motor es
// S = -(L R): con R^T R^T sale -(L R^T), el punto ESPEJADO alrededor de la camara en el espacio de la luz. Por eso la prueba del
// 31/10 daba sombras de jugadores "del otro lado" y la del piso "a cualquier lado". La correcta es p' = -R^T R^T p (= L R^T).
// Las comparaciones anteriores (log 27/10) usaban |coseno| y no veian el signo.
float3 PESShadowAlign(float3 p, float4x4 mv, float on) {
  if (on < 0.5) return p;
  float sgn = on > 1.5 ? -1.0 : 1.0;
  float3 V0 = float3(mv._m00, mv._m10, mv._m20), V1 = float3(mv._m01, mv._m11, mv._m21), V2 = float3(mv._m02, mv._m12, mv._m22);   // filas de R
  float3 q;
  q.x = (V0.x * V0.x + V1.x * V0.y + V2.x * V0.z) * p.x + (V0.x * V1.x + V1.x * V1.y + V2.x * V1.z) * p.y + (V0.x * V2.x + V1.x * V2.y + V2.x * V2.z) * p.z;
  q.y = (V0.y * V0.x + V1.y * V0.y + V2.y * V0.z) * p.x + (V0.y * V1.x + V1.y * V1.y + V2.y * V1.z) * p.y + (V0.y * V2.x + V1.y * V2.y + V2.y * V2.z) * p.z;
  q.z = (V0.z * V0.x + V1.z * V0.y + V2.z * V0.z) * p.x + (V0.z * V1.x + V1.z * V1.y + V2.z * V1.z) * p.y + (V0.z * V2.x + V1.z * V2.y + V2.z * V2.z) * p.z;
  return sgn * q;
}
// (24/11 ru34vc p) 544 PIEL v3: contraluz con fuerza real. Agustin 05:56: "falta el detalle de contraluz con el sss tambien". Con z64 bajo
// la luz que cruza orejas, nariz y dedos casi no se veia; con v3 la transmision por el grosor medido va al menos a 1 (la real) y, como
// se suma a la luz difusa antes de la pasada de SSS, sale difundida con las dos capas (roja profunda incluida). Sin v3: z64 tal cual
// (28/11 ru34vc t) Agustin 19:15 video: con la contraluz al maximo (z64 2.5) la sien bajo el pelo y la frente se ponian naranjas:
// el grosor medido ahi es el aire entre el pelo y la piel. Con v3/v4 la contraluz solo pasa por las zonas finas del mapa de SSS
// (orejas, aletas de la nariz, labios, parpados): en las gruesas (frente, sien, mejilla) el peso es 0 en vez de 0.35 (5 pasadas del
// sol, pes_skinlight, pes_ssss_inc).
// (29/11 ru34vc u) Agustin: 'la contraluz no es notoria'. Con v3/v4 la transmision por las zonas finas empieza con el sol de costado
// (dot(L,-n) desde -0.3 en vez de 0): el borde de la oreja y la aleta de la nariz se encienden rojizos con el sol lateral, no solo de atras.
// (28/11 ru34vc s) 544 piel v3/v4 prendida (fila sin cargar = si)
bool PesSkinV3On() { float4 p = IniParams.Load(int2(544,0)); return all(p == 0.0) || p.x > 0.5; }
float PesV3Trans(float z64) { float4 p = IniParams.Load(int2(544,0)); return (all(p == 0.0) || p.x > 0.5) ? max(z64, 0.6) : z64; }   // (28/11 r) 1 -> 0.6: con 1 las manchas naranjas de grosor mal medido (sien bajo el pelo) se triplicaban
