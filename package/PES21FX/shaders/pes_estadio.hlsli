// PES21 FX (24/12 tc7k1c) - EL ESTADIO EN LOS RAYOS (rtestadio.cpp). Agustin: "darle sombras reales, iluminacion global, mejores sombras en el estadio".
// La DLL junta una vez los triangulos con que el juego hace la sombra del estadio y con la RTX calcula: t66 = cuanto sol le llega a cada punto de la
// cancha (borde nitido cerca y ancho lejos), t67 = la luz de alrededor (cuanto cielo dejan ver las tribunas y cuanto sol devuelven). Todo fijo en el
// mundo: no depende de la camara y no vibra. Sin datos (otro sol, estadio sin leer) queda lo del juego.
//   890 (ini): x = 1 prende, y fuerza de la sombra del estadio (0 = 1, negativo = la del juego), z vista de prueba (1 solo esta sombra, 2 donde difiere de la
//              del juego, 3 cielo que se ve, 4 rebote), w cuanto del "sol falso" que el juego deja a la sombra se saca (0 = nada, 1 = todo)
//   891 (ini): x fuerza del cielo tapado (0 = 1, negativo = nada), y fuerza del rebote (0 = 1, negativo = nada), z ms de placa por cuadro mientras calcula (0 = 1.5), w = 1 lo calcula de nuevo
//   892 (DLL): xyz hacia el sol con que se calculo, w cuanto vale el mapa del sol (entra de a poco)
//   893 (DLL): x cuanto vale el volumen de luz, y miles de triangulos, z ms de placa en total, w estado
// Se incluye despues de declarar IniParams.
#ifndef PES_ESTADIO_HLSLI
#define PES_ESTADIO_HLSLI
Texture2D<float> PESEstSolT : register(t66);
Texture2D<float4> PESEstLuzT : register(t67);   // 36 pisos uno debajo del otro (6 direcciones x 6 alturas)
static const float4 kEstReg = float4(-62.0, -44.0, 124.0, 88.0);   // igual que rtestadio.cpp
float PESEstBorde(float2 xz, float m) { const float2 e = min(xz - kEstReg.xy, kEstReg.xy + kEstReg.zw - xz); return saturate(min(e.x, e.y) / m); }   // 0 afuera, 1 desde m metros adentro
// sol que deja pasar el estadio en el punto Pw (mundo); juego = lo que dice el mapa del juego
float PESEstSol(float juego, float3 Pw) {
  const float4 U = IniParams.Load(int2(890, 0)), S = IniParams.Load(int2(892, 0));
  if (U.x < 0.5 || U.y < 0.0 || S.w <= 0.001 || S.y < 0.05) return juego;
  uint w = 0, h = 0; PESEstSolT.GetDimensions(w, h);
  if (w < 16 || h < 16) return juego;
  const float2 xz = Pw.xz - S.xz * (max(Pw.y, 0.0) / S.y);            // el punto del piso de su mismo rayo de sol
  const float k = PESEstBorde(xz, 3.0) * saturate(S.w) * (U.y > 0.0 ? saturate(U.y) : 1.0) * saturate((30.0 - Pw.y) / 10.0);
  if (k <= 0.0) return juego;
  const float2 tc = (xz - kEstReg.xy) / kEstReg.zw * float2(w, h) - 0.5, fl = floor(tc), f = tc - fl; const int2 a = int2(fl), lim = int2(w - 1, h - 1);
  const float v = lerp(lerp(PESEstSolT.Load(int3(clamp(a, 0, lim), 0)), PESEstSolT.Load(int3(clamp(a + int2(1, 0), 0, lim), 0)), f.x),
                       lerp(PESEstSolT.Load(int3(clamp(a + int2(0, 1), 0, lim), 0)), PESEstSolT.Load(int3(clamp(a + int2(1, 1), 0, lim), 0)), f.x), f.y);
  return lerp(juego, v, k);
}
static const float kEstY[6] = { 0.1, 1.0, 2.2, 4.5, 9.0, 16.0 };       // igual que pes_est_luz_cs
float4 PESEstCubo(uint2 dim, float2 xz, float y, float3 n) {
  int l = 0; [unroll] for (int i = 1; i < 5; i++) if (y >= kEstY[i]) l = i;
  const float fy = saturate((y - kEstY[l]) / (kEstY[l + 1] - kEstY[l]));
  const float2 tc = clamp((xz - kEstReg.xy) / kEstReg.zw * float2(dim) - 0.5, 0.0, float2(dim) - 1.0), fl = floor(tc), f = tc - fl; const int2 a = int2(fl), b = min(a + 1, int2(dim) - 1);
  const float3 w = n * n; const int3 ax = int3(n.x < 0.0 ? 1 : 0, n.y < 0.0 ? 3 : 2, n.z < 0.0 ? 5 : 4); float4 r = 0.0;
  [unroll] for (int k = 0; k < 3; k++) { [unroll] for (int j = 0; j < 2; j++) { const int s = (ax[k] * 6 + l + j) * (int)dim.y;
      const float q = w[k] * (j ? fy : 1.0 - fy);
      [branch] if (q > 0.0)   // (01/01 costo) sin leer lo que pesa 0 (la cancha mira recto para arriba y esta a la altura 0: 4 lecturas en vez de 24)
      r += q * lerp(lerp(PESEstLuzT.Load(int3(a.x, a.y + s, 0)), PESEstLuzT.Load(int3(b.x, a.y + s, 0)), f.x), lerp(PESEstLuzT.Load(int3(a.x, b.y + s, 0)), PESEstLuzT.Load(int3(b.x, b.y + s, 0)), f.x), f.y); } }
  return r;
}
// luz de alrededor en Pw con normal Nw: rgb = sol que devuelven las tribunas (relativo al sol), a = cielo que se ve contra el del centro de la cancha
// (1 = igual que en el centro). Devuelve false sin datos. crudo = el cielo sin comparar
// centro = lo que devuelven las tribunas en el centro de la cancha con la misma normal (908 z)
bool PESEstLuz(float3 Pw, float3 Nw, out float4 o, out float crudo, out float3 centro) {
  o = float4(0, 0, 0, 1); crudo = 1.0; centro = 0.0;
  const float on = IniParams.Load(int2(893, 0)).x;
  if (IniParams.Load(int2(890, 0)).x < 0.5 || on <= 0.001) return false;
  uint2 d = 0; PESEstLuzT.GetDimensions(d.x, d.y); d.y /= 36;
  const float k = PESEstBorde(Pw.xz, 3.0) * saturate(on) * saturate((20.0 - Pw.y) / 5.0);
  if (d.x < 8 || d.y < 8 || k <= 0.0) return false;
  const float y = clamp(Pw.y, 0.1, 15.9); const float4 v = PESEstCubo(d, Pw.xz, y, Nw), c = PESEstCubo(d, float2(0.0, 0.0), y, Nw);
  o = float4(v.rgb * k, lerp(1.0, (v.a + 0.08) / (c.a + 0.08), k)); crudo = v.a; centro = c.rgb * k;
  { const float4 G = IniParams.Load(int2(909, 0)); if (G.y > 0.5) { o.rgb *= saturate(G.z); centro *= saturate(G.z); } }   // 909: el sol se movio y todavia se esta calculando
  return true;   // + 0.08: mirando al piso casi no hay cielo en ningun lado
}
#endif
