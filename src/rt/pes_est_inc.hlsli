// PES21 FX (24/12 tc7k1c) - EL ESTADIO EN LOS RAYOS: lo que comparten las dos cuentas (rtestadio.cpp). La geometria es la del propio juego: los
// triangulos que dibuja al cargar para la sombra del estadio (tribunas, techo, torres), en el mundo. No cambia en todo el partido, asi que
// se calcula UNA vez por sol, de a poco, y despues leerla casi no cuesta. Sin azar: nada vibra.
#ifndef PES_EST_INC
#define PES_EST_INC
cbuffer EstConst : register(b0) {
  float4 g_reg;    // zona de la cancha: x y z minimos del mundo, ancho en x, largo en z (metros)
  float4 g_sun;    // hacia el sol en el mundo, w = tangente de su radio (0.27 grados)
  uint4  g_n;      // x y tamano del mapa (o del volumen), z desde donde sigue esta tanda, w cuantos
  uint4  g_m;      // x rayos por punto del volumen, y z libres, w triangulos
};
RaytracingAccelerationStructure g_scene : register(t0);
ByteAddressBuffer g_nrm : register(t1);   // una normal por triangulo, 10 bits por eje (InstanceID = primer triangulo del pedazo)
static const float kFar = 500.0;
#define EST_RAY RayQuery<RAY_FLAG_FORCE_OPAQUE | RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES>
#define EST_ANY RayQuery<RAY_FLAG_FORCE_OPAQUE | RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES | RAY_FLAG_ACCEPT_FIRST_HIT_AND_END_SEARCH>
bool Blocked(float3 o, float3 d, float tmin) {
  RayDesc r; r.Origin = o; r.Direction = d; r.TMin = tmin; r.TMax = kFar;
  EST_ANY q; q.TraceRayInline(g_scene, RAY_FLAG_NONE, 0xFF, r); q.Proceed();
  return q.CommittedStatus() == COMMITTED_TRIANGLE_HIT;
}
float3 TriN(uint i) { const uint v = g_nrm.Load(i * 4); return normalize(float3(v & 1023u, (v >> 10) & 1023u, (v >> 20) & 1023u) / 511.5 - 1.0); }
void Basis(float3 n, out float3 t, out float3 b) {
  const float s = n.z >= 0.0 ? 1.0 : -1.0, a = -1.0 / (s + n.z), c = n.x * n.y * a;
  t = float3(1.0 + s * n.x * n.x * a, s * c, -s * n.x); b = float3(c, s + n.y * n.y * a, -n.y);
}
#endif
