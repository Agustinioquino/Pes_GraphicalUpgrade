// PES21 FX (23/12 tc7k1c) SSS en la textura del cuerpo: elige que cuerpos tienen lugar en el atlas (ver pes_bodyslot.hlsli). La DLL copia
// en cada dibujo de la piel del cuerpo la vista (b5) y el hueso 0 de ahora y del cuadro anterior (b6), y en el Present corre este pase:
// los 4 mas cercanos de cada parte (brazos, muslos, torso) hasta 20 m. Todo en la placa: la lista queda lista para el cuadro que sigue,
// sin el atraso de leerla desde la CPU.
#include "pes_bodyslot.hlsli"
#define REC_MAX 160
#define REC_F4  12
#define DIST_IN  18.0
#define DIST_OUT 20.0
#define FADE_S   0.3
cbuffer PESBtSel : register(b0) {
  uint4 g_selN;                 // x = dibujos anotados
  float4 g_selT;                // x = segundos del cuadro
  uint4 g_selPart[REC_MAX / 4]; // parte de cada dibujo
}
Buffer<float4> g_rec : register(t0);        // por dibujo: 0..3 m_viewWorld, 4..6 hueso 0, 7..9 hueso 0 del cuadro anterior
RWStructuredBuffer<float4> g_list : register(u0);   // 0..11 lista (lugar, peso); 12..23 (distancia, se va, 0, 0); 24, 25 numeros para el registro

groupshared float3 gsNow[REC_MAX]; groupshared float3 gsPrev[REC_MAX]; groupshared float gsDist[REC_MAX]; groupshared bool gsFree[REC_MAX];

[numthreads(1, 1, 1)]
void main() {
  uint n = min(g_selN.x, REC_MAX); float dt = clamp(g_selT.x, 0.001, 0.25);
  float minD = 1e4; float lost = 0.0, active = 0.0, fresh = 0.0, bad = 0.0;
  for (uint i = 0; i < n; i++) {
    uint r = i * REC_F4;
    float3 now = float3(g_rec[r + 4].w, g_rec[r + 5].w, g_rec[r + 6].w);
    float4 p = float4(now, 1.0);   // la vista: columnas de m_viewWorld, como el VS 1c02
    float3 v = float3(dot(g_rec[r], p), dot(g_rec[r + 1], p), dot(g_rec[r + 2], p));
    // un dibujo que no llego a copiarse queda en cero (la DLL borra la tabla en cada cuadro)
    bool ok = dot(g_rec[r].xyz, g_rec[r].xyz) > 1e-6 && all(isfinite(v)) && dot(now, now) > 1e-8;
    gsNow[i] = now; gsPrev[i] = float3(g_rec[r + 7].w, g_rec[r + 8].w, g_rec[r + 9].w); gsDist[i] = ok ? length(v) : 1e4; gsFree[i] = ok;
    if (!ok) bad += 1.0; else minD = min(minD, gsDist[i]);
  }
  for (uint part = 0; part < 3; part++) {
    uint s, k, b = part * PES_BT_SLOTS;
    float3 pos[PES_BT_SLOTS]; float w[PES_BT_SLOTS]; float dist[PES_BT_SLOTS];
    for (s = 0; s < PES_BT_SLOTS; s++) { float4 L = g_list[b + s]; pos[s] = L.xyz; w[s] = L.w; dist[s] = 1e4; }
    // 1) los que ya tenian lugar: el mismo cuerpo en este cuadro
    for (s = 0; s < PES_BT_SLOTS; s++) {
      if (w[s] < 0.0) continue;
      int best = -1; float bd = 1.0;
      for (k = 0; k < n; k++) {
        if (!gsFree[k] || ((g_selPart[k >> 2][k & 3]) != part)) continue;
        float d = PesBtDiff(gsNow[k], gsPrev[k], pos[s]);
        if (d < bd) { bd = d; best = (int)k; }
      }
      if (best < 0) { if (w[s] > 0.0) lost += 1.0; w[s] = -1.0; continue; }   // ya no se dibuja
      pos[s] = gsNow[best]; dist[s] = gsDist[best];
      // las demas mallas de esa parte del mismo cuerpo van al mismo lugar
      for (k = 0; k < n; k++) if ((g_selPart[k >> 2][k & 3]) == part && length(gsNow[k] - pos[s]) < 0.02) gsFree[k] = false;
    }
    // 2) el mas cercano de los que esperan
    int cand = -1;
    for (k = 0; k < n; k++) if (gsFree[k] && (g_selPart[k >> 2][k & 3]) == part && gsDist[k] < DIST_IN && (cand < 0 || gsDist[k] < gsDist[cand])) cand = (int)k;
    // 3) pesos: sube, o baja el que se aleja o el mas lejano si otro lo pasa con 20 % de ventaja
    int lejos = -1, freeN = 0;
    for (s = 0; s < PES_BT_SLOTS; s++) { if (w[s] < 0.0) freeN++; else if (lejos < 0 || dist[s] > dist[lejos]) lejos = (int)s; }
    for (s = 0; s < PES_BT_SLOTS; s++) {
      if (w[s] < 0.0) continue;
      bool leave = dist[s] > DIST_OUT || (freeN == 0 && cand >= 0 && (int)s == lejos && gsDist[cand] < 0.8 * dist[s]);
      if (leave) { w[s] -= dt / FADE_S; if (w[s] <= 0.0) w[s] = -1.0; }
      else w[s] = min(1.0, w[s] + dt / FADE_S);
    }
    // 4) lugares libres para los que esperan. Entran con peso 0: su luz recien se guarda en el cuadro que sigue
    for (s = 0; s < PES_BT_SLOTS; s++) {
      if (w[s] >= 0.0) continue;
      cand = -1;
      for (k = 0; k < n; k++) if (gsFree[k] && (g_selPart[k >> 2][k & 3]) == part && gsDist[k] < DIST_IN && (cand < 0 || gsDist[k] < gsDist[cand])) cand = (int)k;
      if (cand < 0) break;
      pos[s] = gsNow[cand]; dist[s] = gsDist[cand]; w[s] = 0.0; fresh += 1.0;
      for (k = 0; k < n; k++) if ((g_selPart[k >> 2][k & 3]) == part && length(gsNow[k] - pos[s]) < 0.02) gsFree[k] = false;
    }
    for (s = 0; s < PES_BT_SLOTS; s++) { g_list[b + s] = float4(pos[s], w[s]); g_list[12 + b + s] = float4(dist[s], 0.0, 0.0, 0.0); if (w[s] > 0.0) active += 1.0; }
  }
  g_list[24] = float4(minD, active, lost, fresh);
  g_list[25] = float4(n, bad, 0.0, 0.0);
}
