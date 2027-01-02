// PES21 FX - pasto al jugar (02/01 u0pb22, fila 917 = 1): TARJETAS DE MATAS, como el pasto de cerca del juego original. Agustin: "jugando se podria
// colocar una alternativa mas liviana pero que no sea pasto plano si no algo similar al 3d para reacciones de la luz, sombras"; "un pasto con
// haircards o algo asi como hace el juego original cuando estas cerca".
// Cada instancia = 16 matas de una celda de 2 m (las anota pes_grass_cull_cs, pasada 7); cada mata = 2 tarjetas cruzadas. Lugar, tamano, giro
// y dibujo de cada mata se calculan UNA vez al cargar y quedan fijos en t122 (8 bytes por mata): por cuadro solo se cortan las listas. La cantidad por m2 depende SOLO de la distancia en metros (ni del giro ni del zoom): cada mata tiene su puesto fijo en la cancha y
// las ultimas se hunden de a poco. El viento es el de las hojas 3D (filas 494 / 495) y mueve la punta. Mismos recursos que 498b30 (cb2 escena, cb4 pelota y uv de la cancha, t8 desgaste, t9 pisadas, t121 lista)
cbuffer cVSScene : register(b2) { float4 cb2[21]; }
cbuffer cVSMaterial : register(b4) { float4 cb4[5]; }
cbuffer cVSCarta : register(b5) { float4 cb5[15]; }   // [0]: x primera instancia | y mitad del alto de la pantalla (px) | z limite (px/m) | w alto de la mata (m); [1]: x edad de la pelota (Presents)
SamplerState g_samplerLinear_Clamp_s : register(s11);
Texture2D<float4> PESWearMap : register(t8);
Texture2D<float4> PESFlatMap : register(t9);
StructuredBuffer<float4> PESGrassInst : register(t121);   // x, z del centro de la celda | z numero de celda | w trozo de 16 matas
StructuredBuffer<uint2> PESCartaMatas : register(t122);   // x lugar en la celda (16 + 16 bits) | y tres numeros al azar de 8 bits y, arriba, 1 = sobre la cal
Texture1D<float4> IniParams : register(t120);
#include "pes_grass.hlsli"
#include "pes_grass_carta.hlsli"

// viento unico del mod, la misma racha que las hojas 3D (PESGrassWindU de 498b30) con menos pasos: corrimiento de la punta por metro de alto
float2 Wind(float2 root, float hb, float2 wd, float D, float t, float W) {
  float a = dot(root, wd) - D, c = dot(root, float2(-wd.y, wd.x));
  float g = smoothstep(0.38, 0.80, 0.65 * PESGnoise(float2(a * 0.11, c * 0.035 + 1.7)) + 0.35 * PESGnoise(float2(a * 0.42, c * 0.16 + 7.3)));
  float s = sin(t * (5.0 + 4.0 * hb) + hb * 6.2832 + a * 1.3);
  return (wd * (0.03 + g * (0.34 + 0.10 * sin(t * (1.1 + 0.9 * hb) + hb * 17.0) + 0.05 * s)) + float2(-wd.y, wd.x) * (0.04 * g * s)) * W * (0.6 + 0.8 * hb);
}
void main(uint vid : SV_VertexID, uint iid : SV_InstanceID,
  out float4 o0 : SV_Position0,
  out float4 o1 : TEXCOORD0,                    // x columnas (centradas en 0) | y alto 0 raiz .. 1 punta | z medio ancho en columnas | w azar de la tarjeta
  out nointerpolation float4 o2 : TEXCOORD1,    // x 1 = sobre la cal | y azar de la mata | z 1 = atlas de hojas sueltas, 0 = hojas agrupadas | w variante del atlas
  out float4 o3 : TEXCOORD2,                    // xy ahora, zw cuadro anterior (clip)
  out float4 o4 : TEXCOORD3,                    // x w de ahora | y w del cuadro anterior | z contraste raiz / punta | w aplastado
  out nointerpolation float3 o5 : TEXCOORD4,    // normal (vista), la misma en las dos caras y casi vertical: ninguna queda negra
  out float4 o6 : TEXCOORD5)                    // w = cuanto manda el suelo del pixel (cal lejos) | xyz pie de cada hoja en el suelo (clip x, y, w): de ahi sale el color, asi la cal queda con el borde parejo
{
  o0 = float4(0.0, 0.0, -1.0, 1.0); o1 = 0.0; o2 = 0.0; o3 = 0.0; o4 = float4(1.0, 1.0, 0.0, 0.0); o5 = float3(0.0, 1.0, 0.0); o6 = float4(0.0, 0.0, 1.0, 0.0);
  float4 I = PESGrassInst[iid + (uint)(cb5[0].x + 0.5)];
  uint clump = (vid >> 3) & 15u, card = (vid >> 2) & 1u, cor = vid & 3u;
  float rank = I.w * 16.0 + (float)clump;
  uint2 M = PESCartaMatas[(uint)(I.z + 0.5) * PES_CARTA_MAX + (uint)(rank + 0.5)];
  float2 root = I.xy + (float2(M.x & 0xFFFFu, M.x >> 16) / 65536.0 - 0.5) * PES_CARTA_CELDA;
  float r0 = (float)(M.y & 255u) / 255.0, r1 = (float)((M.y >> 8) & 255u) / 255.0, r2 = (float)((M.y >> 16) & 255u) / 255.0;
  float3 eye = cb2[20].xyz;
  float dist = max(length(float3(root.x, 0.0, root.y) - eye), 0.3), pf = abs(cb2[5].y) * cb5[0].y, p = pf / dist;
  float dens = PESCartaDens(dist), n = dens * PES_CARTA_CELDA * PES_CARTA_CELDA;
  float keep = saturate((n - rank) / (0.15 * n)) * PESCartaNear(dist, pf / max(cb5[0].z, 1.0))
    * saturate(55.5 - abs(root.x)) * saturate(37.0 - abs(root.y));   // el borde de la cancha tambien entra de a poco
  if (keep < 0.02) return;
  // pisadas, rastro y pelota: la mata se acuesta
  float2 uv = root * cb4[1].xy + cb4[1].zw;
  float3 fl = PESFlatMap.SampleLevel(g_samplerLinear_Clamp_s, uv, 0).xyz; float wear = saturate(PESWearMap.SampleLevel(g_samplerLinear_Clamp_s, uv, 0).x);
  float crush = saturate(max(fl.x, fl.y));
  if (cb5[1].x < 2.5 && cb4[3].y < 0.30) crush = max(crush, 1.0 - smoothstep(0.07, 0.20, length(root - cb4[3].xz)));
  float H = cb5[0].w * lerp(0.75, 1.15, r0);
  float grow = clamp(3.0 / max(cb5[0].w * p, 0.01), 1.0, PES_CARTA_CRECE);   // de lejos no menos de ~3 px de alto
  float h = H * grow * keep * (1.0 - 0.75 * crush) * (1.0 - 0.6 * wear);
  float w = 0.11 * pow(120.0 / dens, 0.45) * lerp(0.85, 1.15, r1);
  // ancho de una hoja: 13 mm, o lo que mida ~1.6 px, en escalones de a 2 (cada mata salta en su propio momento: no se ve nadar el dibujo)
  float lv = floor(max(log2(max(1.6 / p, 0.013) / 0.013), 0.0) + r2), cw = 0.013 * exp2(lv);
  float a = (r0 * 7.0 + r1) * 6.2831853 + (float)card * (1.2 + 0.7 * r2);
  float2 dir = float2(cos(a), sin(a)), nrm = float2(-dir.y, dir.x);
  float lean = lerp(0.15, 0.60, card == 0u ? r2 : frac(r2 + 0.47)) * (card == 0u ? 1.0 : -1.0);   // las dos tarjetas abren hacia lados opuestos: volumen visto de arriba
  float sx = (cor & 1u) ? 1.0 : -1.0, ty = (cor & 2u) ? 1.0 : 0.0;
  float2 c2 = float2(r1, r2) - 0.5;
  float3 P3 = float3(root.x, -0.004, root.y);
  P3.xz += dir * (sx * 0.5 * w) + nrm * (lean * h * ty) + c2 * (0.25 * h * ty);
  P3.y += (h + 0.004) * ty;
  float2 wn = 0.0, wp = 0.0;
  float4 R4 = IniParams.Load(int2(494, 0)), Q8 = IniParams.Load(int2(108, 0));
  if (ty > 0.5 && R4.z > 0.0 && Q8.y > 0.001) {   // reloj del juego: en la pausa no se mueve, en camara lenta va lento
    float4 T = IniParams.Load(int2(23, 0)), T1 = IniParams.Load(int2(157, 0)); float dt = T.z - T.w; if (dt < 0.0) dt += 10000.0;
    dt = min(dt, 0.25) * (T1.w > 0.5 ? clamp(T1.z, 0.0, 2.0) : 1.0);
    float2 wd = R4.xy * rsqrt(max(dot(R4.xy, R4.xy), 1e-8)); float t = IniParams.Load(int2(495, 0)).z;
    float W = saturate(Q8.y) * min(clamp(R4.z / 2.0, 0.25, 2.0) * clamp(IniParams.Load(int2(509, 0)).w > 0.5 ? IniParams.Load(int2(509, 0)).x : IniParams.Load(int2(503, 0)).z, 0.0, 3.0), 3.0);
    wn = Wind(root, r1, wd, R4.w, t, W) * h * (1.0 - crush); wp = Wind(root, r1, wd, R4.w - R4.z * dt, t - dt, W) * h * (1.0 - crush);
  }
  float3 P0 = P3; P3.xz += wn; P0.xz += wp;
  float4 P = float4(P3, 1.0);
  float4 v = float4(dot(P, cb2[8]), dot(P, cb2[9]), dot(P, cb2[10]), dot(P, cb2[11]));
  o0 = float4(dot(v, cb2[4]), dot(v, cb2[5]), dot(v, cb2[6]), dot(v, cb2[7]));
  o1 = float4(sx * 0.5 * w / cw, ty, 0.5 * w / cw, frac(r0 * 13.7 + (float)card * 0.37));
  float pw = p * lerp(0.75, 1.25, frac(r2 * 5.3));
  o2 = float4((float)(M.y >> 24), r1, pw > 330.0 ? 1.0 : 0.0, floor(frac(r0 * 41.3 + (float)card * 0.5) * 16.0));
  float4 F = float4(root.x + dir.x * sx * 0.5 * w, 0.0, root.y + dir.y * sx * 0.5 * w, 1.0), Fv = float4(dot(F, cb2[8]), dot(F, cb2[9]), dot(F, cb2[10]), dot(F, cb2[11]));
  o6 = float4(dot(Fv, cb2[4]), dot(Fv, cb2[5]), dot(Fv, cb2[7]), 1.0 - smoothstep(2.0, 5.0, 0.12 * p * abs(eye.y) / dist));   // alto en pantalla de una linea de 12 cm
  float4 Pp = float4(P0, 1.0);
  o3 = float4(o0.xy, dot(Pp, cb2[16]), dot(Pp, cb2[17]));
  float calmK = smoothstep(40.0, 520.0, p);
  o4 = float4(o0.w, dot(Pp, cb2[19]), keep * calmK, crush);
  // la cara de arriba de cada tarjeta: una mira a un lado de la mata y la otra al opuesto (una mas al sol, la otra menos: volumen), fija en la cancha: al
  // girar o mover la camara no salta. El promedio es la normal del suelo. Solo con la camara muy baja se corre hacia ella, de a poco (nunca de espaldas)
  // (02/01, Agustin en el juego: "un pasto poligonal raro") calm: de lejos la mata tiene la luz y el color de la cancha (no dibuja un moteado que tape las
  // franjas); su volumen entra de a poco al acercarse. Inclinacion chica: con 0.34 cada tarjeta se leia como una cara de papel arrugado
  float calm = smoothstep(40.0, 520.0, p);
  float3 N = normalize(float3(0.0, 1.0, 0.0) + float3(nrm.x, 0.0, nrm.y) * (lean > 0.0 ? -0.12 : 0.12) * (calm * (1.0 - crush)) + float3(c2.x, 0.0, c2.y) * (0.08 * calm));
  float3 Ve = (eye - float3(root.x, 0.0, root.y)) / dist; N = normalize(N + Ve * max(0.10 - dot(N, Ve), 0.0));
  o5 = float3(dot(N, cb2[8].xyz), dot(N, cb2[9].xyz), dot(N, cb2[10].xyz));
}
