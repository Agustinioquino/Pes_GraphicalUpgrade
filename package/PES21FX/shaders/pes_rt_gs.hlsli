// PES21 FX (22/12 tc7k1c) - RAYOS: junta las mallas de los jugadores cercanos (rtshadow.cpp). El juego cambia cada cuadro de buffer los huesos
// (b6), asi que un dibujo no se puede reconocer de un cuadro al otro. Por eso la eleccion se hace ACA, por lugar: cada triangulo de la pasada de
// sombras vuelve al mundo con la inversa de la cascada y pasa solo si esta al lado de una de las personas elegidas. Salen todos seguidos en un buffer.
//   PES_RT_TEX = 1: el VS trae TEXCOORD0 antes de la posicion (4ee98934, ad793f52); 0: solo la posicion (c6ef0c75, fc4ae056)
//   PES_RT_ALL = 1: sin elegir (el primer triangulo de cada malla, para saber donde esta)
cbuffer RtCas : register(b10) { float4 g_m[4]; };                       // el b2 del juego: m_projectionView de la cascada (mundo -> recorte)
cbuffer RtPer : register(b11) { float4 g_n; float4 g_p[32]; float4 g_q[16]; };   // g_n.x personas de esta cascada: x y z en el mundo, w = radio al cuadrado; g_n.y las que NO entran y estan pegadas (solo si no hay lugar)
struct V {
#if PES_RT_TEX
  float2 t : TEXCOORD0;
#endif
  float4 p : SV_Position; };
struct O { float4 w : WPOS; };
float3 PESRtWorld(float4 c) {
  const float3 c0 = cross(g_m[1].xyz, g_m[2].xyz), c1 = cross(g_m[2].xyz, g_m[0].xyz), c2 = cross(g_m[0].xyz, g_m[1].xyz);
  const float det = dot(g_m[0].xyz, c0); const float3 q = c.xyz / (abs(c.w) > 1e-6 ? c.w : 1.0) - float3(g_m[0].w, g_m[1].w, g_m[2].w);
  return abs(det) > 1e-20 ? (c0 * q.x + c1 * q.y + c2 * q.z) / det : float3(0, -1000, 0);
}
[maxvertexcount(3)]
void main(triangle V v[3], inout TriangleStream<O> s) {
  float3 w[3]; w[0] = PESRtWorld(v[0].p); w[1] = PESRtWorld(v[1].p); w[2] = PESRtWorld(v[2].p);
  bool on = PES_RT_ALL;
#if !PES_RT_ALL
  const float3 m = (w[0] + w[1] + w[2]) / 3.0; const int n = (int)g_n.x;
  [loop] for (int i = 0; i < n && !on; i++) { const float3 d = m - g_p[i].xyz; on = d.x * d.x + d.z * d.z < g_p[i].w && abs(d.y) < 2.6; }
  if (on && g_n.y > 0.5) {   // sin lugar para todos: cada triangulo es de la persona que tiene mas cerca, asi los elegidos salen enteros
    float a = 1e9, b = 1e9; [loop] for (int j = 0; j < n; j++) { const float2 d = m.xz - g_p[j].xz; a = min(a, dot(d, d)); }
    const int q = (int)g_n.y; [loop] for (int k2 = 0; k2 < q; k2++) { const float2 d = m.xz - g_q[k2].xz; b = min(b, dot(d, d)); }
    on = a <= b; }
#endif
  if (!on) return;
  [unroll] for (int k = 0; k < 3; k++) { O o; o.w = float4(w[k], 1.0); s.Append(o); }
}
