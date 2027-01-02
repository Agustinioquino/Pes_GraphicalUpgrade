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
  uint4 g_selRec[REC_MAX / 4];  // por dibujo EJECUTADO en este cuadro: lugar en g_rec | parte << 16
}
Buffer<float4> g_rec : register(t0);        // por dibujo: 0..3 m_viewWorld, 4..6 hueso 0, 7..9 hueso 0 del cuadro anterior
RWStructuredBuffer<float4> g_list : register(u0);   // 0..11 lista (lugar, peso); 12..23 (distancia, se va, 0, 0); 24, 25 numeros para el registro

groupshared float3 gsNow[REC_MAX]; groupshared float3 gsPrev[REC_MAX]; groupshared float gsDist[REC_MAX]; groupshared bool gsFree[REC_MAX];

uint PartOf(uint k) { return g_selRec[k >> 2][k & 3] >> 16; }
// el dibujo sin lugar mas cercano de una parte (DIST_IN como mucho): x = cual, REC_MAX = ninguno. El numero de "ninguno" nunca se usa como
// indice: el compilador de shaders (fxc) mira los dos lados de cada condicion y rechaza un indice -1 aunque no se llegue a usar
uint Nearest(uint part, uint n, out float dist) {
  uint best = REC_MAX; dist = DIST_IN;
  [loop] for (uint k = 0; k < n; k++) if (gsFree[k] && PartOf(k) == part && gsDist[k] < dist) { dist = gsDist[k]; best = k; }
  return best;
}
// las demas mallas de esa parte del mismo cuerpo van al mismo lugar
void Claim(uint part, uint n, float3 p) {
  [loop] for (uint k = 0; k < n; k++) if (PartOf(k) == part && length(gsNow[k] - p) < 0.02) gsFree[k] = false;
}

[numthreads(1, 1, 1)]
void main() {
  uint n = min(g_selN.x, REC_MAX); float dt = clamp(g_selT.x, 0.001, 0.25);
  float minD = 1e4; float lost = 0.0, active = 0.0, fresh = 0.0, bad = 0.0, lostA = 0.0, lostB = 0.0;
  [loop] for (uint i = 0; i < n; i++) {
    uint r = (g_selRec[i >> 2][i & 3] & 0xffff) * REC_F4;
    float3 now = float3(g_rec[r + 4].w, g_rec[r + 5].w, g_rec[r + 6].w);
    float4 p = float4(now, 1.0);   // la vista: columnas de m_viewWorld, como el VS 1c02
    float3 v = float3(dot(g_rec[r], p), dot(g_rec[r + 1], p), dot(g_rec[r + 2], p));
    bool ok = dot(g_rec[r].xyz, g_rec[r].xyz) > 1e-6 && all(isfinite(v)) && dot(now, now) > 1e-8;
    gsNow[i] = now; gsPrev[i] = float3(g_rec[r + 7].w, g_rec[r + 8].w, g_rec[r + 9].w); gsDist[i] = ok ? length(v) : 1e4; gsFree[i] = ok;
    if (!ok) bad += 1.0; else minD = min(minD, gsDist[i]);
  }
  [loop] for (uint part = 0; part < 3; part++) {
    uint s, b = part * PES_BT_SLOTS;
    float3 pos[PES_BT_SLOTS]; float w[PES_BT_SLOTS]; float dist[PES_BT_SLOTS];
    for (s = 0; s < PES_BT_SLOTS; s++) { float4 L = g_list[b + s]; pos[s] = L.xyz; w[s] = L.w; dist[s] = 1e4; }
    // 1) los que ya tenian lugar: el mismo cuerpo en este cuadro
    for (s = 0; s < PES_BT_SLOTS; s++) {
      if (w[s] < 0.0) continue;
      uint best = REC_MAX; float bd = 1.0; float3 bp = pos[s]; float bdist = 1e4, na = 9.0, nb = 9.0;
      [loop] for (uint k = 0; k < n; k++) {
        if (!gsFree[k] || PartOf(k) != part) continue;
        na = min(na, length(gsPrev[k] - pos[s])); nb = min(nb, length(gsNow[k] - pos[s]));   // para el registro si se pierde
        float d = PesBtDiff(gsNow[k], gsPrev[k], pos[s]);
        if (d < bd) { bd = d; best = k; bp = gsNow[k]; bdist = gsDist[k]; }
      }
      if (best == REC_MAX) { if (w[s] > 0.0) { lost += 1.0; lostA += na; lostB += nb; } w[s] = -1.0; continue; }   // ya no se dibuja
      pos[s] = bp; dist[s] = bdist;
      Claim(part, n, bp);
    }
    // 2) el mas cercano de los que esperan
    float candD; uint cand = Nearest(part, n, candD);
    // 3) pesos: sube, o baja el que se aleja o el mas lejano si otro lo pasa con 20 % de ventaja
    uint lejos = PES_BT_SLOTS, freeN = 0; float lejosD = -1.0;
    for (s = 0; s < PES_BT_SLOTS; s++) { if (w[s] < 0.0) freeN++; else if (dist[s] > lejosD) { lejosD = dist[s]; lejos = s; } }
    for (s = 0; s < PES_BT_SLOTS; s++) {
      if (w[s] < 0.0) continue;
      bool leave = dist[s] > DIST_OUT || (freeN == 0 && cand != REC_MAX && s == lejos && candD < 0.8 * lejosD);
      if (leave) { w[s] -= dt / FADE_S; if (w[s] <= 0.0) w[s] = -1.0; }
      else w[s] = min(1.0, w[s] + dt / FADE_S);
    }
    // 4) lugares libres para los que esperan. Entran con peso 0: su luz recien se guarda en el cuadro que sigue
    for (s = 0; s < PES_BT_SLOTS; s++) {
      if (w[s] >= 0.0) continue;
      cand = Nearest(part, n, candD);
      if (cand == REC_MAX) break;
      float3 np = gsNow[min(cand, REC_MAX - 1)];
      pos[s] = np; dist[s] = candD; w[s] = 0.0; fresh += 1.0;
      Claim(part, n, np);
    }
    for (s = 0; s < PES_BT_SLOTS; s++) { g_list[b + s] = float4(pos[s], w[s]); g_list[12 + b + s] = float4(dist[s], 0.0, 0.0, 0.0); if (w[s] > 0.0) active += 1.0; }
  }
  g_list[24] = float4(minD, active, lost, fresh);
  g_list[25] = float4(n, bad, lostA, lostB);
}
