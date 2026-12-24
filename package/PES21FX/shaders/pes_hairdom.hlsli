// PES21 FX (15/12 q6o44g) MAPA DE OPACIDAD DE 4 CAPAS DEL PELO CON HEBRAS (deep opacity maps, como el pelo de hebras de Frostbite 2019).
// Agustin 12:20 "me gusta lo q me propusiste" = paso 3 del orden (despues del ensanche a un pixel y la normal doblada).
// Antes: la luz que cruza el pelo hasta una hebra salia de "grosor x densidad fija" (distancia entre lo primero que ve el sol en el atlas
// y este punto, por una constante): todo el peinado igual de denso, sin huecos ni mechones sueltos.
// Ahora: la DLL (headshadow.cpp / hooks.cpp HairDomReplay) repite cada dibujo del pelo marcado como modelo con hebras sobre un RGBA16F a
// media resolucion del atlas de sombras (misma uv), con pes_hairdom_ps: cada hebra suma lo que cubre de ese texel (ensanchada a un texel
// con su cobertura, pes_hairpx.hlsli) en una de 4 capas segun cuanto mas lejos del sol esta que lo primero del atlas: 0-2, 2-6, 6-14 y
// 14-40 mm. Aca se suma lo que esta delante del punto (las capas enteras de delante y la parte de la suya) = cobertura de pelo cruzada.
// Medido en la v10 de Messi: ~0.17 de cobertura por mm de pelo; x 1.45 da la misma profundidad optica media que la cuenta vieja.
// Fila 721: x fuerza (0 = 1), y fondo de la ultima capa en mm (0 = 40), w = 1 apaga (cuenta vieja). Sin enlazar (t63) = cuenta vieja.
// Necesita pes_headshadow.hlsli (t30, filas 309 / 310 / 316 / 317..319 / 560 / 561) e IniParams antes.
#ifndef PES_HAIRDOM_HLSLI
#define PES_HAIRDOM_HLSLI
// (22/12 tc7k1c) fila del centro de cada caja: 317, 811, 812, 561. Antes 317 + i: con dos o mas cajas la DLL pisaba 318 (ojos) y 319 (luz de prueba)
#ifndef PES_HS_CEN
#define PES_HS_CEN(i) ((i) == 0 ? 317 : (i) == 3 ? 561 : 810 + (i))
#endif
Texture2D<float4> PESHairDOM : register(t63);

static float3 g_pesHairDomPv = float3(0, 0, 0);   // punto (vista) del pelo que va a iluminar PesHairLight; lo pone PesHairDomSet
static bool g_pesHairDomSet = false;
static bool g_pesHairDomFino = false;   // (22/12) lo prende la pasada propia con la luz v41: cada texel con SU frente, interpolado, y margen de 1 mm
void PesHairDomSet(float3 Pv) { g_pesHairDomPv = Pv; g_pesHairDomSet = true; }

float PesHairDomLayerB(int k, float last) { return k == 0 ? 0.0 : (k == 1 ? 0.002 : (k == 2 ? 0.006 : (k == 3 ? 0.014 : last))); }

// cobertura de pelo cruzada por el sol hasta g_pesHairDomPv (-1 = no hay mapa / fuera de las cajas)
float4 PesHairDomBilin(float2 uv, uint dw)   // bilineal a mano (sin sampler propio)
{
  float2 t = uv * float(dw) - 0.5; int2 i0 = int2(floor(t)); float2 f = t - float2(i0);
  int mx = int(dw) - 1; int2 a = clamp(i0, 0, mx), b = clamp(i0 + 1, 0, mx);
  float4 c00 = PESHairDOM.Load(int3(a.x, a.y, 0)), c10 = PESHairDOM.Load(int3(b.x, a.y, 0)), c01 = PESHairDOM.Load(int3(a.x, b.y, 0)), c11 = PESHairDOM.Load(int3(b.x, b.y, 0));
  return lerp(lerp(c00, c10, f.x), lerp(c01, c11, f.x), f.y);
}

// (22/12 q6o44g) lo mismo que la cuenta de abajo, pero cada uno de los 4 texeles vecinos usa su propia profundidad de adelante antes de
// interpolar (con una sola para los 4 el borde del peinado quedaba con mas sol del que pasa: +12 % a contraluz). Medido contra el mapa de
// 0.35 mm de la vista previa (tools/pelo/medir/probar_sombra_pelo.py): error medio por pelo 0.041 contra 0.055, y no hace falta un mapa mas grande.
float PesHairDomFino(float2 uv, uint dw, bool rev, float zM, float front, float range, float last)
{
  float2 t = uv * float(dw) - 0.5; int2 i0 = int2(floor(t)); float2 f = t - float2(i0); int mx = int(dw) - 1; float c = 0.0;
  [unroll] for (int j = 0; j < 4; j++) {
    int2 o = int2(j & 1, j >> 1), x = clamp(i0 + o, 0, mx), a = x * 2;
    float w = (o.x ? f.x : 1.0 - f.x) * (o.y ? f.y : 1.0 - f.y);
    float s0 = PESHeadShadow.Load(int3(a, 0)), s1 = PESHeadShadow.Load(int3(a + int2(1, 0), 0));
    float s2 = PESHeadShadow.Load(int3(a + int2(0, 1), 0)), s3 = PESHeadShadow.Load(int3(a + int2(1, 1), 0));
    float s = rev ? 1.0 - max(max(s0, s1), max(s2, s3)) : min(min(s0, s1), min(s2, s3));
    if (s > 0.9999) continue;                                    // nada dibujado en ese texel: pasa el sol
    float dz = max(zM - (s * range - front) - 0.001, 0.0);
    float4 Ly = PESHairDOM.Load(int3(x, 0));
    [unroll] for (int k = 0; k < 4; k++) {
      float b0 = PesHairDomLayerB(k, last), b1 = PesHairDomLayerB(k + 1, last);
      c += w * Ly[k] * saturate((dz - b0) / (b1 - b0));
    }
  }
  return c;
}

float PesHairDomCov()
{
  if (!g_pesHairDomSet) return -1.0;
  float4 P721 = IniParams.Load(int2(721, 0));
  if (P721.w > 0.5) return -1.0;
  uint dw = 0, dh = 0; PESHairDOM.GetDimensions(dw, dh);
  if (dw < 16) return -1.0;
  float4 U = IniParams.Load(int2(309, 0)), I = IniParams.Load(int2(310, 0));
  int n = (int)(I.x + 0.5);
  if (U.x < 0.5 || n <= 0) return -1.0;
  float4 A = IniParams.Load(int2(316, 0)), G = IniParams.Load(int2(560, 0));
  bool v2 = G.w > 1.5;
  int hsFl = (int)(IniParams.Load(int2(317, 0)).w + 0.5);
  float3 Pv = g_pesHairDomPv;
  Pv.x *= (hsFl & 2) ? -1.0 : 1.0; Pv.y *= (hsFl & 4) ? -1.0 : 1.0;
  Pv = PesHsPoint(Pv);
  float3 L = normalize(I.yzw), R = normalize(A.xyz); float hf = max(A.w, 0.1);
  float3 Up = cross(L, R) * ((hsFl & 8) ? -1.0 : 1.0);
  bool rev = (hsFl & 1) != 0;
  float front = v2 ? max(G.x, 0.1) : hf, range = v2 ? front + max(G.y, 0.1) : 2.0 * hf;
  float last = P721.y > 0.0 ? clamp(P721.y, 15.0, 200.0) * 0.001 : 0.040;
  float best = 0.0, cov = -1.0;
  [unroll] for (int i = 0; i < 4; i++) {
    if (i >= n || (!v2 && i >= 3)) break;
    float3 d = Pv - IniParams.Load(int2(PES_HS_CEN(i), 0)).xyz;
    float x = dot(d, R) / hf, y = dot(d, Up) / hf, zM = dot(d, -L);
    float m = max(abs(x), abs(y));
    if (m > 1.0 || (zM + front) / range < 0.0 || (zM + front) / range > 1.0) continue;
    float e = v2 ? 1.0 - saturate((m - 0.88) / 0.12) : 1.0 - saturate((m - 0.6) / 0.4);
    if (e <= best) continue;
    float2 q = float2(i & 1, i >> 1) * 0.5;
    float2 uv = float2((x * 0.5 + 0.5) * 0.5, (0.5 - y * 0.5) * 0.5) + q;
    if (g_pesHairDomFino) { best = e; cov = PesHairDomFino(uv, dw, rev, zM, front, range, last); continue; }
    // lo primero que ve el sol: el mas cercano de los 4 texeles del atlas de este texel del mapa (igual que pes_hairdom_ps)
    int2 a = int2(floor(uv * float(dw))) * 2;
    float s0 = PESHeadShadow.Load(int3(a, 0)), s1 = PESHeadShadow.Load(int3(a + int2(1, 0), 0));
    float s2 = PESHeadShadow.Load(int3(a + int2(0, 1), 0)), s3 = PESHeadShadow.Load(int3(a + int2(1, 1), 0));
    float s = rev ? max(max(s0, s1), max(s2, s3)) : min(min(s0, s1), min(s2, s3));
    if (rev) s = 1.0 - s;
    if (s > 0.9999) continue;                                    // nada dibujado ahi
    // (15/12 q6o44g, Agustin 22:57: "el pelo no se ve brillando como pasaba en las previews") metros detras de lo primero que ve el sol,
    // MENOS 2 mm: la hebra no se tapa a si misma ni la tapan las de su misma capa de arriba (las vistas previas y la cuenta vieja usaban
    // ese margen: atThk - 0.002). Sin el, las hebras de la superficie quedaban a media sombra y perdian el brillo directo del sol.
    float dz = max(zM - (s * range - front) - 0.002, 0.0);
    float4 Ly = PesHairDomBilin(uv, dw);
    float c = 0.0;
    [unroll] for (int k = 0; k < 4; k++) {
      float b0 = PesHairDomLayerB(k, last), b1 = PesHairDomLayerB(k + 1, last);
      c += Ly[k] * saturate((dz - b0) / (b1 - b0));
    }
    best = e; cov = c;
  }
  return cov < 0.0 ? -1.0 : cov * (P721.x > 0.0 ? P721.x : 1.0);
}

// (22/12 q6o44g, Agustin 23:04: "la sombra del pelo" de la piel no le gusta) LUZ QUE CRUZA EL PELO Y LLEGA A LA PIEL, CON SU COLOR.
// Medido con tools/pelo/medir/probar_sombra_piel.py: cuanta sombra hace el pelo sobre la piel ya coincide con la vista previa (0.14 contra
// 0.11 en la cabeza); lo que faltaba es que la parte que pasa por adentro de los pelos sale calida: sombra gris en vez de castana.
// La vista previa usa exp(-n (1 - a)) con a = cuanto sigue de largo la luz por color (melanina de Messi: 0.53 / 0.38 / 0.18) en vez de
// exp(-n). Aca se devuelve el cociente para multiplicar la sombra que ya esta (v): n sale de la propia sombra, con tope en los pelos que
// de verdad hay delante (mapa de 4 capas), asi la sombra de la nariz sobre el bigote no se aclara. x806 = fuerza (0 = como antes, 1 = medido).
float3 PesHairPielTinte(float3 Pv, float v)
{
  float k = saturate(IniParams.Load(int2(806, 0)).x);
  if (k <= 0.0 || v > 0.995) return 1.0;
  float3 p0 = g_pesHairDomPv; bool s0 = g_pesHairDomSet, f0 = g_pesHairDomFino;
  g_pesHairDomPv = Pv; g_pesHairDomSet = true; g_pesHairDomFino = true;
  float c = PesHairDomCov();
  g_pesHairDomPv = p0; g_pesHairDomSet = s0; g_pesHairDomFino = f0;
  if (c <= 0.0) return 1.0;                                     // sin pelo de hebras delante (o sin mapa)
  return exp(min(c, -log(max(v, 1e-3))) * float3(0.53, 0.38, 0.18) * k);
}
#endif
