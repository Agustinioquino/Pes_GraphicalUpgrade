#!/usr/bin/env python3
# Prueba sin el juego de pes_hsview.hlsli: compila como C++ el MISMO texto del shader y mide cuanto se corre la sombra por personaje cuando la
# DLL escribio las cajas con la camara de hace unos cuadros y la camara gira, se corre o hace zoom. Uso: python3 tools/pruebas/sombracamara/prueba.py
import os, re, subprocess, sys, tempfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')
t = open(os.path.join(R, 'package', 'PES21FX', 'shaders', 'pes_hsview.hlsli'), encoding='latin-1').read()
t = re.sub(r'(?<![\w.])(\d+\.\d+|\d+e-?\d+)(?![\w.])', r'\1f', t)
src = r'''
#include <cmath>
#include <cstdio>
#include <algorithm>
#include <random>
using std::max; using std::abs;
struct float3 { float x, y, z; float3() {} float3(float a, float b, float c) : x(a), y(b), z(c) {} };
struct f4 { float x, y, z, w; float3 xyz; f4() {} f4(float a, float b, float c, float d) : x(a), y(b), z(c), w(d), xyz(a, b, c) {} };
typedef f4 float4;
f4 operator*(float k, f4 a) { return f4(a.x * k, a.y * k, a.z * k, a.w * k); } f4 operator-(f4 a, f4 b) { return f4(a.x - b.x, a.y - b.y, a.z - b.z, a.w - b.w); } f4 operator/(f4 a, float k) { return f4(a.x / k, a.y / k, a.z / k, a.w / k); }
float3 operator+(float3 a, float3 b) { return float3(a.x + b.x, a.y + b.y, a.z + b.z); } float3 operator-(float3 a, float3 b) { return float3(a.x - b.x, a.y - b.y, a.z - b.z); } float3 operator-(float3 a, double k) { return float3(a.x - k, a.y - k, a.z - k); }
float dot(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; } float len(float3 a) { return sqrtf(dot(a, a)); }
struct float3x3 { float m[3][3]; float3x3() {} float3x3(float a, float b, float c, float d, float e, float f, float g, float h, float i) : m{ { a, b, c }, { d, e, f }, { g, h, i } } {} };
float3 mul(float3x3 M, float3 v) { return float3(M.m[0][0] * v.x + M.m[0][1] * v.y + M.m[0][2] * v.z, M.m[1][0] * v.x + M.m[1][1] * v.y + M.m[1][2] * v.z, M.m[2][0] * v.x + M.m[2][1] * v.y + M.m[2][2] * v.z); }
float3 mul(float3 v, float3x3 M) { return float3(M.m[0][0] * v.x + M.m[1][0] * v.y + M.m[2][0] * v.z, M.m[0][1] * v.x + M.m[1][1] * v.y + M.m[2][1] * v.z, M.m[0][2] * v.x + M.m[1][2] * v.y + M.m[2][2] * v.z); }
struct float4x4 { f4 r[4]; f4& operator[](int i) { return r[i]; } }; float4x4 transpose(float4x4 a) { return a; }   // r[i] = registro ci: en HLSL (por columnas) eso es la fila i de la traspuesta
struct { float4x4 m_projectionView, m_projection; } g_psScene;
struct int2 { int x, y; int2(int a, int b) : x(a), y(b) {} }; f4 g_row[3]; struct { f4 Load(int2 p) { return g_row[p.x - 854]; } } IniParams;
''' + t + r'''
struct Cam { float3 r[3]; float3 e; float px, py; bool mirror; };
Cam cam(float yaw, float pit, float3 e, float fov, bool mirror) { Cam c; c.e = e; c.mirror = mirror; const float cy = cosf(yaw), sy = sinf(yaw), cp = cosf(pit), sp = sinf(pit);
  c.r[2] = float3(sy * cp, sp, cy * cp); c.r[0] = float3(cy, 0, -sy); c.r[1] = float3(-sy * sp, cp, -cy * sp); c.py = 1 / tanf(fov / 2); c.px = c.py * 9 / 16 * (mirror ? -1 : 1); return c; }
float3 toV(const Cam& c, float3 w) { const float3 d = w - c.e; return float3(dot(c.r[0], d), dot(c.r[1], d), dot(c.r[2], d)); }
f4 vrow(const Cam& c, int i) { return f4(c.r[i].x, c.r[i].y, c.r[i].z, -dot(c.r[i], c.e)); }
void setNow(const Cam& c) { auto& P = g_psScene.m_projection; P[0] = f4(c.px, 0, 0.0007f, 0); P[1] = f4(0, c.py, -0.0004f, 0); P[2] = f4(0, 0, 0, 0.1f); P[3] = f4(0, 0, 1, 0);   // con el corrimiento de medio pixel del antialiasing
  auto& M = g_psScene.m_projectionView; const f4 z = vrow(c, 2); auto add = [](f4 a, f4 b) { return f4(a.x + b.x, a.y + b.y, a.z + b.z, a.w + b.w); };
  M[0] = add(c.px * vrow(c, 0), 0.0007f * z); M[1] = add(c.py * vrow(c, 1), -0.0004f * z); M[2] = f4(0, 0, 0, 0.1f); M[3] = z; }
int main() {
  std::mt19937 rng(3); auto U = [&](float a, float b) { return std::uniform_real_distribution<float>(a, b)(rng); }; int bad = 0;
  struct { const char* n; float yaw, pit, step, zoom; } K[] = { { "quieta", 0, 0, 0, 1 }, { "giro lento (0.3 grados por cuadro)", .3f, 0, 0, 1 }, { "giro rapido (4 grados por cuadro)", 4, 1, 0, 1 }, { "paneo (15 cm por cuadro)", 0, 0, .15f, 1 }, { "zoom y giro", 1, .5f, .05f, 1.05f } };
  for (auto& k : K) { float mb = 0, ma = 0, md = 0;
    for (int i = 0; i < 20000; i++) { const bool mir = i & 1; const float y = U(-3, 3), p = U(-.5f, .3f), f = U(.1f, 1); const float3 e(U(-50, 50), U(.5f, 20), U(-30, 30));
      const Cam o = cam(y, p, e, f, mir), n = cam(y + 2 * k.yaw * .01745f, p + 2 * k.pit * .01745f, e + float3(2 * k.step, 0, k.step), f / k.zoom, mir);   // la DLL va 2 cuadros atras
      for (int j = 0; j < 3; j++) g_row[j] = vrow(o, j);
      const float d = U(2, 15); const float3 w = n.e + float3(n.r[2].x * d + n.r[0].x * U(-1, 1), n.r[2].y * d + n.r[1].y * U(-1, 1), n.r[2].z * d);
      setNow(n); g_pesHsPrep = false; const float3 a = toV(n, w), b = toV(o, w), c = PesHsPoint(a);
      mb = max(mb, len(a - b)); ma = max(ma, len(c - b));
      const float3 L(0.36f, 0.48f, 0.8f); const float3 Lo(dot(o.r[0], L), dot(o.r[1], L), dot(o.r[2], L)), Ln(dot(n.r[0], L), dot(n.r[1], L), dot(n.r[2], L)); md = max(md, len(PesHsDirNow(Lo) - Ln)); md = max(md, len(PesHsDir(Ln) - Lo)); }
    const bool ok = ma < 0.0005f && md < 0.0005f; bad += !ok; printf("%s  camara %-36s la sombra se corria hasta %7.1f mm, ahora %.3f mm; sol %.6f\n", ok ? "BIEN" : "MAL ", k.n, mb * 1000, ma * 1000, md); }
  for (auto& r : g_row) r = f4(0, 0, 0, 0); g_pesHsPrep = false; g_pesHsR = float3x3(1, 0, 0, 0, 1, 0, 0, 0, 1); g_pesHsT = float3(0, 0, 0); const float3 q = PesHsPoint(float3(1, 2, 3)); const bool same = q.x == 1 && q.y == 2 && q.z == 3; bad += !same;
  printf("%s  con las filas en 0 queda como antes\n%s\n", same ? "BIEN" : "MAL ", bad ? "HAY FALLAS" : "TODO BIEN"); return bad;
}
'''
d = tempfile.mkdtemp(); p = os.path.join(d, 'p.cpp'); open(p, 'w').write(src)
r = subprocess.run(['g++', '-std=c++17', '-O2', '-fpermissive', '-w', p, '-o', os.path.join(d, 'p')]); sys.exit(r.returncode or subprocess.run([os.path.join(d, 'p')]).returncode)
