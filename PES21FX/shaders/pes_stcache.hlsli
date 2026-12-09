// PES21 FX (03/12 sg9jj5, paso 3) - CACHE DEL ESTADIO para el rebote de luz. Agustin: "utilizar un sistema de iluminacion global real",
// "usando metodos similares a el lumen", "se que no se puede usar rt en dx11 pero conseguir un resultado similar estaria bien".
// Lumen traza primero en la pantalla y, cuando el rayo se sale de lo que se ve, sigue contra una copia de la escena guardada en el
// mundo (surface cache); recien al final cae al cielo. El rebote del mod (pes_ssgi_ps) solo tenia el primer paso y con un radio de
// pocos metros: las tribunas iluminadas (30 % del hemisferio de un jugador parado) no le devolvian nada. Aca esta el segundo paso:
// un PANORAMA DEL ESTADIO guardado en el mundo, visto desde el medio de la cancha (256 x 128, direccion -> luz que sale de la tribuna,
// el techo, los carteles y el publico, y a que distancia estan). Lo llena la DLL (ssgi.cpp) en cada cuadro con 57.600 puntos de la
// imagen ya iluminada (pes_stcache_vs / _ps): cada punto fuera de la cancha se anota en su direccion y se promedia en el tiempo, asi
// que el panorama recuerda la tribuna que la camara ya no mira. El rebote le pregunta con 2 rayos por pixel la parte del hemisferio
// que la pantalla no cubrio (corrigiendo la posicion: no es lo mismo estar en un corner que en el medio).
//   569 (ini): x on (fila vacia = on), y fuerza (0 = 0.7) | 610 (DLL): x = 1 si el panorama esta al dia
// Quien incluye esto declara antes: cbuffer cScene { float4 c[30]; } (b2 crudo) y, con PES_STCACHE_LOOKUP, inStRad / inStDist / sLinear.
#ifndef PES_STCACHE_HLSLI
#define PES_STCACHE_HLSLI
static const float3 kStC = float3(0.0, 1.5, 0.0);     // centro del panorama: el medio de la cancha, a 1.5 m del piso
static const float2 kStPitch = float2(55.0, 36.5);    // media cancha mas el borde (x a lo largo, z a lo ancho): adentro no es "estadio"
// vista de PosV <- mundo con la camara de ESTE cuadro: V = P^-1 PV (la cuenta de headshadow.cpp; c[0..3] = PV, c[4..7] = P, por filas)
void PESStBasis(out float4 cx, out float4 cy, out float4 cz) {
  cz = c[3];
  cx = (c[0] - c[4].z * c[3] - float4(0, 0, 0, c[4].w)) / (abs(c[4].x) > 1e-6 ? c[4].x : 1e-6);
  cy = (c[1] - c[5].z * c[3] - float4(0, 0, 0, c[5].w)) / (abs(c[5].y) > 1e-6 ? c[5].y : 1e-6);
  if (c[21].x * c[4].x < 0.0) cx = -cx;                // PosV arma x / y con projectionParam: mismo eje, quiza otro signo
  if (c[21].y * c[5].y < 0.0) cy = -cy;
}
float3 PESStDirToWorld(float3 v, float4 cx, float4 cy, float4 cz) {
  float3 c0 = cross(cy.xyz, cz.xyz), c1 = cross(cz.xyz, cx.xyz), c2 = cross(cx.xyz, cy.xyz);
  float det = dot(cx.xyz, c0); det = abs(det) > 1e-8 ? det : 1e-8;
  return (c0 * v.x + c1 * v.y + c2 * v.z) / det;
}
float3 PESStToWorld(float3 pv, float4 cx, float4 cy, float4 cz) { return PESStDirToWorld(pv - float3(cx.w, cy.w, cz.w), cx, cy, cz); }
// direccion desde el centro -> uv del panorama: u = vuelta alrededor de la cancha, v = 0 arriba (cenit) .. 1 abajo
float2 PESStUV(float3 d) { return float2(atan2(d.z, d.x) * 0.15915494 + 0.5, acos(clamp(d.y, -1.0, 1.0)) * 0.31830989); }

#ifdef PES_STCACHE_LOOKUP
// luz del estadio que le llega al punto pW del mundo desde la direccion dW (sin exposicion). 0 = cielo, cancha o sin dato.
// inStRad: rgb = luz x confianza, a = confianza (0 = nunca visto). inStDist: x = distancia x confianza, y = confianza
float3 PESStRadiance(float3 pW, float3 dW) {
  // la cancha primero: esa luz ya la ponen el rebote del pasto (w42) y el rebote de pantalla
  bool pitch = false;
  if (dW.y < -1e-3 && pW.y > 0.0) { float2 h = pW.xz - dW.xz * (pW.y / dW.y); pitch = abs(h.x) < kStPitch.x && abs(h.y) < kStPitch.y; }
  float2 dT = inStDist.SampleLevel(sLinear, float2(0.5, 0.5), 8.0).xy;
  if (pitch || dT.y < 0.002) return 0.0;
  float R = clamp(dT.x / dT.y, 40.0, 200.0);            // distancia media a las tribunas
  float3 q = pW - kStC;
  float2 uvh = 0.0; bool ok = true;
  [unroll] for (int it = 0; it < 3; it++) {
    float b = dot(q, dW), disc = b * b - (dot(q, q) - R * R);
    float t = -b + sqrt(max(disc, 0.0));
    if (disc <= 0.0 || t <= 0.0) ok = false;
    float3 hd = normalize(q + dW * max(t, 0.01) + 1e-5);
    uvh = PESStUV(hd);
    float2 dd = inStDist.SampleLevel(sLinear, uvh, 3.0).xy;
    if (it < 2 && dd.y > 0.02) R = clamp(dd.x / dd.y, 25.0, 400.0);   // la distancia real en esa direccion: se corrige el punto
  }
  if (!ok) return 0.0;
  float4 f = inStRad.SampleLevel(sLinear, uvh, 2.5);
  float3 L = f.rgb;
  float miss = 1.0 - saturate(f.a);
  // lo que la camara todavia no vio: el promedio de la zona y, si tampoco, la tribuna de enfrente a la misma altura
  float4 g = inStRad.SampleLevel(sLinear, uvh, 5.0);
  float4 m = inStRad.SampleLevel(sLinear, float2(frac(uvh.x + 0.5), uvh.y), 4.0);
  float3 Lf = g.a > 0.05 ? g.rgb / g.a : (m.a > 0.05 ? m.rgb / m.a : float3(0, 0, 0));
  return L + miss * 0.7 * Lf;
}
#endif
#endif
