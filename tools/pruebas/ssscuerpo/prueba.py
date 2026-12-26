#!/usr/bin/env python3
# Prueba sin el juego del SSS en la textura del cuerpo: compila como C++ el MISMO texto de pes_bodyslot.hlsli y pes_bodytex_sel_cs.hlsl y lo
# corre con jugadores que se mueven, dibujos en otro orden cada cuadro, pausa, corte de camara y huesos del cuadro anterior que faltan.
# Uso: python3 tools/pruebas/ssscuerpo/prueba.py   (necesita g++)
import os, re, subprocess, sys, tempfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')
V = os.path.join(R, 'package', 'PES21FX', 'shaders')
lee = lambda n: open(os.path.join(V, n), encoding='latin-1').read()
slot, sel = lee('pes_bodyslot.hlsli'), lee('pes_bodytex_sel_cs.hlsl')
def cxx(t):
    t = re.sub(r'cbuffer \w+ : register\(\w+\) \{(.*?)\n?\}', lambda m: m[1], t, flags=re.S)
    t = re.sub(r' : register\(\w+\)', '', t); t = t.replace('groupshared ', 'static ').replace('[numthreads(1, 1, 1)]', '').replace('[unroll] ', '').replace('[loop] ', '').replace('out float dist)', 'float& dist)')
    t = t.replace('out float weight', 'float& weight').replace('.xyz', '.xyz()').replace('float2 PesBtCell(int slot) { return float2(slot & 1, slot >> 1) * 0.5; }', '')
    return re.sub(r'(?<![\w.])(\d+\.\d+|\d+e-?\d+)(?![\w.])', r'\1f', t)
src = r'''
#include <cmath>
#include <cstdio>
#include <algorithm>
#include <vector>
#include <random>
typedef unsigned uint;
struct float3 { float x, y, z; float3() {} float3(float a, float b, float c) : x(a), y(b), z(c) {} };
struct float4 { float x, y, z, w; float4() {} float4(float a, float b, float c, float d) : x(a), y(b), z(c), w(d) {} float4(float3 a, float d) : x(a.x), y(a.y), z(a.z), w(d) {} float3 xyz() const { return float3(x, y, z); } };
struct uint4 { uint v[4]; uint& operator[](uint i) { return v[i]; } };
inline float3 operator-(float3 a, float3 b) { return float3(a.x - b.x, a.y - b.y, a.z - b.z); }
inline float dot(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline float dot(float4 a, float4 b) { return a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w; }
inline float length(float3 a) { return sqrtf(dot(a, a)); }
inline float clamp(float a, float b, float c) { return std::min(std::max(a, b), c); }
inline bool isfinite(float3 a) { return std::isfinite(a.x + a.y + a.z); } inline bool all(bool b) { return b; }
inline uint min(uint a, uint b) { return a < b ? a : b; } inline float min(float a, float b) { return a < b ? a : b; }
template<class T> struct Buffer { std::vector<T> v; T& operator[](uint i) { return v.at(i); } };
template<class T> using RWStructuredBuffer = Buffer<T>; template<class T> using StructuredBuffer = Buffer<T>;
#define PES_BT_LOOKUP
#undef isfinite
namespace sh {
''' + cxx(slot) + '\n#define main csmain\n#define x_ x\nstruct U4 { uint x; }; ' + cxx(sel).replace('#include "pes_bodyslot.hlsli"', '').replace('uint4 g_selN;', 'U4 g_selN;') + r'''
}
#undef main
using namespace sh;
struct J { float3 p, q; float vx, vz; };   // ahora, cuadro anterior
int main() {
  std::mt19937 rng(7); auto U = [&](float a, float b) { return std::uniform_real_distribution<float>(a, b)(rng); };
  int malos = 0; auto bien = [&](bool ok, const char* q, double v) { printf("%s  %s (%.4g)\n", ok ? "BIEN" : "MAL ", q, v); if (!ok) malos++; };
  for (int fps : { 60, 9 }) for (int modo = 0; modo < 2; modo++) {   // modo 1: el juego no da los huesos del cuadro anterior
    if (modo && fps == 9) continue;   // sin huesos anteriores y a 9 FPS no hay forma de reconocer a uno que corre (el juego si los da)
    g_rec.v.assign(1024 * REC_F4, float4(0, 0, 0, 0)); g_list.v.assign(26, float4(0, 0, 0, 0)); for (int i = 0; i < 12; i++) g_list[i].w = -1;
    std::vector<J> js(23); for (auto& j : js) { j.p = j.q = float3(U(-25, 25), 1, U(-25, 25)); j.vx = U(-8, 8); j.vz = U(-8, 8); }
    js[0].p = js[0].q = float3(0, 1, 6); js[1].p = js[1].q = float3(0.5f, 1, 6.2f); js[0].vx = js[1].vx = 6; js[0].vz = js[1].vz = 0;   // dos que corren pegados
    float camx = 0, dt = 1.f / fps; int nf = fps * 20;
    int cruzados = 0, usos = 0, cortes = 0, dueno[12], perdidosQuieto = 0; float peso[12] = {}, salto = 0; std::fill(dueno, dueno + 12, -1); double cubre = 0; int cercaN = 0;
    for (int f = 0; f < nf; f++) {
      const bool pausa = f > nf / 2 && f < nf / 2 + fps * 2, corte = f == nf * 3 / 4;
      for (size_t k = 0; k < js.size(); k++) { auto& j = js[k]; if (pausa) continue;   // en pausa el juego no toca "anterior"
        j.q = j.p; j.p.x += j.vx * dt; j.p.z += j.vz * dt; if (fabsf(j.p.x) > 30) j.vx = -j.vx; if (fabsf(j.p.z) > 30) j.vz = -j.vz; }
      if (js[0].vx != js[1].vx) js[1].vx = js[0].vx;
      camx += pausa ? 0.f : 1.5f * dt; if (corte) camx -= 20;
      struct D { int j, part; }; std::vector<D> ds; for (int j = 0; j < (int)js.size(); j++) for (int p : { 0, 0, 1, 2 }) ds.push_back({ j, p });
      std::shuffle(ds.begin(), ds.end(), rng);
      // dibujo: el PS y el GS buscan su lugar con la lista del cuadro anterior
      int de[12]; std::fill(de, de + 12, -1);
      pesBtList.v = g_list.v;
      for (auto& d : ds) { const J& j = js[d.j];
        g_btBone[0].w = j.p.x; g_btBone[1].w = j.p.y; g_btBone[2].w = j.p.z; g_btBone[96].w = modo ? 0 : j.q.x; g_btBone[97].w = modo ? 0 : j.q.y; g_btBone[98].w = modo ? 0 : j.q.z;
        float w; int s = PesBtSlot(d.part, w); if (s < 0) continue; s += d.part * 4; usos++;
        if (de[s] >= 0 && de[s] != d.j) cruzados++;      // dos cuerpos en el mismo cuadro del atlas
        if (w > 0 && dueno[s] != d.j) cruzados++;          // lee la luz que guardo otro
        de[s] = d.j; }
      for (int s = 0; s < 12; s++) dueno[s] = de[s];
      // Present
      for (size_t i = 0; i < ds.size(); i++) { const J& j = js[ds[i].j]; float4* r = &g_rec[((i + f * 97) % 1024) * REC_F4];
        r[0] = float4(1, 0, 0, -camx); r[1] = float4(0, 1, 0, -1); r[2] = float4(0, 0, 1, 0); r[4].w = j.p.x; r[5].w = j.p.y; r[6].w = j.p.z;
        r[7].w = modo ? 0 : j.q.x; r[8].w = modo ? 0 : j.q.y; r[9].w = modo ? 0 : j.q.z; g_selRec[i >> 2][i & 3] = (uint)((i + f * 97) % 1024) | ds[i].part << 16; }
      g_selN.x = (uint)ds.size(); g_selT.x = dt; csmain();
      cortes += (int)g_list[24].z; if (pausa) perdidosQuieto += (int)g_list[24].z;
      for (int s = 0; s < 12; s++) { float w = std::max(g_list[s].w, 0.f); if (!corte) salto = std::max(salto, fabsf(w - peso[s])); peso[s] = w; }
      int cerca = 0; for (auto& j : js) if (length(float3(j.p.x - camx, 0, j.p.z)) < 17) cerca++; cerca = std::min(cerca, 4);
      int act = 0; for (int s = 0; s < 4; s++) act += peso[s] > 0; if (cerca) { cubre += std::min(act, cerca) / (double)cerca; cercaN++; }
    }
    printf("\n%d FPS, %s huesos del cuadro anterior: %d usos\n", fps, modo ? "SIN" : "con", usos);
    bien(cruzados == 0, "ningun cuerpo usa la luz de otro", cruzados); bien(usos > nf, "hay cuerpos con SSS", usos / (double)nf);
    bien(cortes == 0, "cuerpos perdidos estando dibujados", cortes); bien(perdidosQuieto == 0, "perdidos en pausa", perdidosQuieto);
    bien(salto <= dt / 0.3f + 1e-3f, "cambio de peso mas grande en un cuadro", salto); bien(cubre / cercaN > 0.9, "parte de los 4 mas cercanos con SSS", cubre / cercaN);
  }
  printf(malos ? "\nHAY %d MAL\n" : "\nTODO BIEN\n", malos); return malos != 0;
}
'''
d = tempfile.mkdtemp(); f = os.path.join(d, 'p.cpp'); open(f, 'w', encoding='latin-1').write(src)
r = subprocess.run(['g++', '-std=c++20', '-O1', '-w', '-o', d + '/p', f], capture_output=True, text=True)
if r.returncode: print(r.stderr[:4000]); sys.exit(2)
sys.exit(subprocess.run([d + '/p']).returncode)
