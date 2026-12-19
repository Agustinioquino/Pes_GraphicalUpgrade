// PES21 FX (14/12 tc7k1c) GROSOR Y CURVATURA HORNEADOS DE LA PIEL DE LA CARA. Agustin: "al sss le faltan mapas para un resultado preciso
// y de mayor calidad como un depth map, y otros mapas" -> eligio "grosor y curvatura horneados".
// tools/sss_mapas/hornear_grosor_curvatura.py hornea desde los face_high.fmdl del juego (plantilla de cara de Konami) en las UV de la
// cara: R = raiz(grosor local / 30 mm) (rayos hacia adentro, como el "thickness" de Substance / la translucidez local de Frostbite),
// G = curvatura media (0.5 = plana, +-100 1/m), B = cavidad, A = hay dato. La DLL (skinthk.cpp) repite el dibujo de la piel de la cara
// (5ce3 / ce188) con pes_skinthk_ps sobre una textura del tamano del G-buffer (profundidad IGUAL) y las 5 pasadas del sol la leen en t62.
// Sirve donde el grosor medido con la luz (shadow map / atlas de cabezas) no llega: sol libre, Editar, fuera de la caja de la cabeza
// (la vista de grosor w12 = 3 lo marcaba en magenta) y para que la medida no salte al mover la camara.
// Fila 642: x = 1 apaga, y = mezcla con la medida del sol cuando hay (0 = 0.5; negativo = solo la medida), z = curvatura horneada en
// vez de la de pantalla (0 = 1; negativo = la de pantalla), w = 1 sin el horneado de cada cara (la DLL usa solo el mapa de la plantilla).
// (14/12 v2) skinbake.cpp hornea en el juego cada cara con SU malla (mismo metodo, por vertice) y la DLL pone ese mapa en t0 de la
// repeticion en vez del generico: el buffer de pantalla (t62) ya trae el grosor de esa cara. Este archivo no cambia por eso.
#ifndef PES_SKINTHK_HLSLI
#define PES_SKINTHK_HLSLI
Texture2D<float4> g_PesSkinThk : register(t62);

float4 PesThkLoad(float2 uvG) {
  float4 P = IniParams.Load(int2(642,0));
  if (P.x > 0.5) return float4(0, 0.5, 0, 0);
  uint w = 0, h = 0; g_PesSkinThk.GetDimensions(w, h);
  if (w == 0 || h == 0) return float4(0, 0.5, 0, 0);
  float4 t = g_PesSkinThk.Load(int3(int2(saturate(uvG) * float2(w, h)), 0));
  return t.w > 0.5 ? t : float4(0, 0.5, 0, 0);
}
// grosor en metros (0 = sin dato)
float PesThkThick(float2 uvG) {
  float4 t = PesThkLoad(uvG);
  return t.w > 0.5 ? max(t.x * t.x * 0.030, 0.0015) : 0.0;
}
float PesThkMix() { float y = IniParams.Load(int2(642,0)).y; return y < 0.0 ? 0.0 : (y > 0.0 ? saturate(y) : 0.5); }
// curvatura de 0..1 como pesCurv (radio de 2 cm = 1): la horneada en vez de la de pantalla (que tiembla con el normal de los poros)
float PesThkCurv(float2 uvG, float curvScreen) {
  float4 t = PesThkLoad(uvG); float z = IniParams.Load(int2(642,0)).z;
  if (t.w < 0.5 || z < 0.0) return curvScreen;
  float baked = saturate(abs(t.y * 2.0 - 1.0) * 100.0 / 50.0);
  return lerp(curvScreen, baked, z > 0.0 ? saturate(z) : 1.0);
}
// (14/12 q6o44g) OCLUSION HORNEADA de la cara, solo con mapa propio (PES21FX\\mapas_piel\\<id>.dds, skinown.cpp: A = 0.75, B = oclusion
// 0 abierto .. 1 tapado). Factor para la luz del sol sobre la piel: aletas y base de la nariz, cuenca del ojo, pliegue de la oreja,
// comisuras. Fila 645: x = 1 apaga, y fuerza (0 = 0.55; negativo = sin oclusion).
float PesThkOcc(float2 uvG) {
  float4 Q = IniParams.Load(int2(645,0));
  if (Q.x > 0.5 || Q.y < 0.0) return 1.0;
  float4 t = PesThkLoad(uvG);
  if (t.w < 0.6 || t.w > 0.9) return 1.0;
  return 1.0 - saturate(t.z) * saturate(Q.y > 0.0 ? Q.y : 0.55);
}
// (15/12 q6o44g, Agustin: "algo que pueda agregar ambient oclusion?") la misma oclusion horneada sobre la LUZ DE AMBIENTE de la piel
// (composicion 619b: cielo, rebote del pasto, SSGI), que es donde una oclusion de ambiente corresponde de verdad: un hueco tapa mas
// cielo que sol. Mas fuerte que sobre el sol (x 1.45, tope 1). Solo caras con mapa propio; x645 = 1 o y645 negativo la apagan.
float PesThkOccAmb(float2 uvG) {
  float4 Q = IniParams.Load(int2(645,0));
  if (Q.x > 0.5 || Q.y < 0.0) return 1.0;
  float4 t = PesThkLoad(uvG);
  // (19/12 tc7k1c) caras comunes con la cavidad de la quinta textura (A = 0.95): cuencas, aletas de la nariz y comisuras tambien tapan
  // cielo. Mas suave que el mapa propio (la cavidad sale de las texturas, no de la malla). Va con las micro sombras (y88 on, x88 fuerza)
  if (t.w > 0.92 && t.w < 0.98) { float4 M = IniParams.Load(int2(88,0)); return (M.y > 0.5 && M.x > 0.0) ? 1.0 - saturate(t.z) * 0.45 * saturate(M.x * 1.4) : 1.0; }
  if (t.w < 0.6 || t.w > 0.9) return 1.0;
  return 1.0 - saturate(t.z) * saturate((Q.y > 0.0 ? Q.y : 0.55) * 1.45);
}
// (19/12 tc7k1c, Agustin: "micro sombras para que realmente hagan un cambio visual", "haz que la textura generada quinta sirva para otras
// cosas", "piensa en las sombras que le faltan a la cara, el brillo y el borde brillo"). Las micro sombras 88 marchaban 6 mm en pantalla:
// a la resolucion del juego no ven un pliegue de la cara. Ahora la cavidad viene de un mapa en las UV de la cara: el propio (A 0.62..0.88,
// B = oclusion horneada) o la quinta textura de esa cara (A = 0.95, B = cavidad). 0 = abierto .. 1 = hueco; 0 sin dato.
float PesThkCav(float2 uvG) {
  float4 t = PesThkLoad(uvG);
  return (t.w > 0.6 && t.w < 0.98) ? saturate(t.z) : 0.0;
}
// Micro sombra del sol segun el ANGULO de la luz (Chan 2018, "Material advances in Call of Duty WWII": sombra = sat(N.L + 2 ao^2 - 1)):
// con el sol de frente el hueco se ilumina entero, con el sol rasante se cierra. Es lo que da relieve a la cara con sol de costado.
// El piso es rojizo (la luz que cruza la piel rellena el hueco), no negro. y88 on, x88 fuerza (0.5 del ini = 0.7 de la cuenta).
// En caras con mapa propio va a la mitad: PesThkOcc ya les baja el sol parejo.
float3 PesThkMicro(float2 uvG, float nl) {
  float4 M = IniParams.Load(int2(88,0));
  if (M.y < 0.5 || M.x <= 0.0) return 1.0;
  float4 t = PesThkLoad(uvG);
  if (t.w < 0.6 || t.w > 0.98) return 1.0;
  float ao = 1.0 - 0.6 * saturate(t.z) * saturate(M.x * 1.4) * (t.w < 0.9 ? 0.5 : 1.0);
  float ms = saturate(saturate(nl) + 2.0 * ao * ao - 1.0);
  return lerp(float3(0.40, 0.26, 0.23), float3(1.0, 1.0, 1.0), ms);
}
// Brillo: dentro de un hueco (pliegue de la aleta de la nariz, lagrimal, comisura) no entra el reflejo del sol ni del cielo; sin esto
// esos pliegues brillan como piel aceitosa. Mismo interruptor (y88 / x88)
float PesThkSpecOcc(float2 uvG) {
  float4 M = IniParams.Load(int2(88,0));
  if (M.y < 0.5 || M.x <= 0.0) return 1.0;
  return 1.0 - 0.7 * smoothstep(0.15, 0.8, PesThkCav(uvG)) * saturate(M.x * 1.4);
}
#endif
