// (15/12 vsm0dc, Agustin: "pliegues segun la accion ... solo para argentina primero"; "apoyate de dll") PLIEGUES SEGUN LA POSE
// de cada jugador sobre la remera (shirt_out). La DLL (pliegues.cpp) mide en el esqueleto, por jugador: brazo izquierdo / derecho
// alejado del costado, torso doblado hacia adelante y giro del torso, y lo manda en las filas 724..756. Aca se elige el jugador mas
// cercano (como el sudor, pes_sweat2.hlsli) y se suman los relieves de textures\pes_pliegues_remera.dds (t47, 5 rebanadas sobre la
// isla de la remera en la UV2: u 0..0.5, v 0..0.5): 0 brazo izq, 1 brazo der, 2 doblado, 3 giro izq, 4 giro der.
//   723 (ini / menu): x = 1 apaga, y fuerza (0 = 1), z = 1 en todas las camisetas (0 = solo la tela 2 = Argentina),
//       w prueba sin partido: 1 brazo izq, 2 brazo der, 3 doblado, 4 giro izq, 5 giro der (0 = la pose real)
//   724 (DLL): x jugadores en la tabla, y 1 si la DLL la llena
//   725..756 (DLL): x, z del jugador en el mundo; z = brazo izq + 256 * brazo der (0..255); w = doblado + 256 * giro (giro 0..255 = -1..1)
// Va despues del tejido (pesKnit) y antes de las arrugas dinamicas; necesita pes_sweat2.hlsli (PesSwWorld) incluido antes.
Texture2DArray<float4> pesShirtPose : register(t47);

float4 PesShirtPoseOf(float4 svPos, float3 toEye, out float hit) {
  hit = 0.0;
  float4 H = IniParams.Load(int2(724, 0));
  if (H.x < 0.5 || H.y < 0.5) return 0;
  float ok; float3 wp = PesSwWorld(svPos, toEye, ok);
  if (ok < 0.5) return 0;
  int n = min((int)(H.x + 0.5), 32);
  float bd = 1.21; float4 best = 0;
  [loop] for (int i = 0; i < n; i++) {
    float4 E = IniParams.Load(int2(725 + i, 0));
    float2 dd = wp.xz - E.xy; float d2 = dot(dd, dd);
    if (d2 < bd) { bd = d2; best = E; hit = 1.0; if (d2 < 0.2) break; }
  }
  if (hit < 0.5) return 0;
  float aR = floor(best.z / 256.0), aL = best.z - 256.0 * aR;
  float tw = floor(best.w / 256.0), fl = best.w - 256.0 * tw;
  return float4(aL / 255.0, aR / 255.0, fl / 255.0, tw / 255.0 * 2.0 - 1.0);
}

void PesShirtPoseFolds(float2 uv2, float4 svPos, float3 toEye, float pattern, float print, SamplerState s, inout float3 n) {
  float4 C = IniParams.Load(int2(723, 0));
  if (C.x > 0.5) return;
  if (C.z < 0.5 && abs(pattern - 2.0) > 0.25) return;
  if (any(uv2 < 0.0) || any(uv2 > 0.5)) return;
  float hit; float4 p = PesShirtPoseOf(svPos, toEye, hit);
  int test = (int)(C.w + 0.5);
  if (test >= 1 && test <= 5) { p = 0; hit = 1.0;
    if (test == 1) p.x = 1; else if (test == 2) p.y = 1; else if (test == 3) p.z = 1; else if (test == 4) p.w = 1; else p.w = -1; }
  if (hit < 0.5) return;
  float w[5] = { p.x, p.y, p.z, saturate(p.w), saturate(-p.w) };
  float2 uv = uv2 * 2.0, d = 0;
  [unroll] for (int k = 0; k < 5; k++) if (w[k] > 0.02) d += (pesShirtPose.Sample(s, float3(uv, k)).xy * 2.0 - 1.0) * w[k];
  float g = (C.y > 0.0 ? C.y : 1.0) * (1.0 - 0.75 * saturate(print));   // bajo el escudo / sponsor / numeros (pesPrint) casi no se pliega: manda el relieve del estampado
  n = normalize(float3(n.xy + d * g, max(n.z, 0.001)));
}
