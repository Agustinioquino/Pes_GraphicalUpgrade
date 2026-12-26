// PES21 FX (23/12 tc7k1c, Agustin: "las sombras dan problemas al mover la camara") - LA CAMARA DE ESTE CUADRO EN LA SOMBRA POR PERSONAJE
// La DLL (headshadow.cpp) escribe en el Present, para el cuadro que viene, el centro de cada caja, la cabeza y la direccion del sol EN LA VISTA de
// la camara, pero la unica camara que conoce ahi es la que leyo de la placa: la de hace 1 a 3 cuadros. Con la camara quieta es la misma; con la
// camara girando el punto (vista de ahora) y la caja (vista de antes) no hablan de lo mismo y la sombra se corre: 2 grados por cuadro a 6 m son
// 20 cm. Ahora la DLL dice CON QUE vista hizo la cuenta (filas 854..856: mundo -> vista) y aca el punto pasa a esa misma vista:
//   P(vista vieja) = Vieja x inversa(Actual) x P.   Actual sale de m_projectionView y m_projection de ESTE dibujo (b2), como en la DLL.
// Filas en 0 (DLL anterior, x857 = 1) o un b2 que no da ejes de largo 1: queda como antes. Necesita antes IniParams y g_psScene (b2).
#ifndef PES_HSVIEW_HLSLI
#define PES_HSVIEW_HLSLI
static float3x3 g_pesHsR = float3x3(1, 0, 0, 0, 1, 0, 0, 0, 1);   // vista de ahora -> vista de la DLL
static float3 g_pesHsT = float3(0, 0, 0);
static bool g_pesHsPrep = false;
void PesHsPrep() {
  if (g_pesHsPrep) return;
  g_pesHsPrep = true;
  const float4 o0 = IniParams.Load(int2(854, 0)), o1 = IniParams.Load(int2(855, 0)), o2 = IniParams.Load(int2(856, 0));
  const float4x4 M = transpose(g_psScene.m_projectionView), Q = transpose(g_psScene.m_projection);   // fila i = registro ci (como lo lee la DLL)
  const float px = abs(Q[0].x) > 1e-6 ? Q[0].x : 1e-6, py = abs(Q[1].y) > 1e-6 ? Q[1].y : 1e-6;
  const float4 v0 = (M[0] - Q[0].z * M[3] - float4(0, 0, 0, Q[0].w)) / px;
  const float4 v1 = (M[1] - Q[1].z * M[3] - float4(0, 0, 0, Q[1].w)) / py;
  const float4 v2 = M[3];
  const float3 l = float3(dot(v0.xyz, v0.xyz), dot(v1.xyz, v1.xyz), dot(v2.xyz, v2.xyz)) - 1.0;
  if (dot(o2.xyz, o2.xyz) > 0.5 && max(abs(l.x), max(abs(l.y), abs(l.z))) < 0.02) {
    g_pesHsR = float3x3(dot(o0.xyz, v0.xyz), dot(o0.xyz, v1.xyz), dot(o0.xyz, v2.xyz),
                        dot(o1.xyz, v0.xyz), dot(o1.xyz, v1.xyz), dot(o1.xyz, v2.xyz),
                        dot(o2.xyz, v0.xyz), dot(o2.xyz, v1.xyz), dot(o2.xyz, v2.xyz));
    g_pesHsT = float3(o0.w, o1.w, o2.w) - mul(g_pesHsR, float3(v0.w, v1.w, v2.w));
  }
}
float3 PesHsPoint(float3 P) { PesHsPrep(); return mul(g_pesHsR, P) + g_pesHsT; }   // un punto (con los signos del atlas ya puestos)
float3 PesHsDir(float3 d) { PesHsPrep(); return mul(g_pesHsR, d); }                // una direccion o derivada
float3 PesHsDirNow(float3 d) { PesHsPrep(); return mul(d, g_pesHsR); }             // al reves: del sol de la DLL a la vista de ahora
#endif
