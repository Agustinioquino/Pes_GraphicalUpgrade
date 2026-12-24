"""Prueba sin el juego de la lista de camisetas por personaje (src/cuerpo.cpp ShSample / ShAssign / ShBuild): toma el codigo de verdad, lo compila con
datos inventados de 22 jugadores y cuenta cuantas veces el shader (busca a menos de 30 cm, el mas cercano) no encuentra al jugador o le da el tipo de otro.
Uso: python3 prueba.py   (necesita g++)"""
import os, re, subprocess, tempfile
R = os.path.dirname(os.path.abspath(__file__)); s = open(os.path.join(R, "../../../src/cuerpo.cpp"), encoding="latin-1").read()
a = s.index("static const int kShHist"); b = s.index("static void ShUpload()")
src = s[a:b].replace("extern std::atomic<float> g_camPV[16];", "")
main = r'''
#include <atomic>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
typedef unsigned DWORD; typedef unsigned UINT;
constexpr int kCharSlots = 64, kParamCount = 889; static const UINT kShMax = 64, kShTail = 4 + 4 * kShMax, kShStages = 8;
struct CharInfo { void* node; }; struct { float live[889][4]; } g_cfg; static float s_shList[kShTail];
std::atomic<float> g_camPV[16]; static float g_pos[22][3];
int CharSnapshot(CharInfo* o, bool* al) { for (int i = 0; i < 64; i++) { al[i] = i < 22; o[i].node = i < 22 ? (void*)g_pos[i] : nullptr; } return 22; }
bool CharNodeWorldPos(void* n, float* o) { memcpy(o, n, 12); return true; }
''' + src + r'''
static float rnd() { return rand() / (float)RAND_MAX; }
static float type(int i) { return i % 3 == 0 ? 0.25f : 0.0f; }
int look(const float* L, int n, const float* p, float t) { float dm = 0.09f; int r = 1; for (int i = 0; i < n; i++) { const float* q = L + 4 * i; float dx = q[0] - p[0], dz = q[2] - p[2], d = dx * dx + dz * dz; if (d < dm) { dm = d; r = fabsf(q[3] - t) < 0.01f ? 0 : 2; } } return r; }
// lag: el dibujo que se ejecuta despues del Present usa el lugar de ahora (0) o el de un cuadro antes (1)
void run(float step, int lag, bool execMoves) {
    for (auto& S : s_shNode) S = ShNode(); s_shUn = 0; s_shNo = 16; srand(7);
    for (int i = 0; i < 22; i++) { g_pos[i][0] = rnd() * 100 - 50; g_pos[i][1] = 0; g_pos[i][2] = rnd() * 60 - 30; }
    std::vector<std::vector<float>> drawn; int oldBad = 0, miss = 0, wrong = 0, tot = 0; float hist[4][66] = {};
    auto move = [&](float k) { for (int i = 0; i < 22; i++) { float an = rnd() * 6.2832f; g_pos[i][0] += cosf(an) * step * k; g_pos[i][2] += sinf(an) * step * k; } };
    for (int f = 0; f < 600; f++) {
        move(1.0f); memcpy(hist[f % 4], g_pos, sizeof g_pos);
        ShSample(false);                                          // Present: leer lo dibujado hace 2 cuadros
        std::vector<float> old; if (f > 4) { const std::vector<float>& D = drawn[drawn.size() - 2]; old = D; ShAssign((const float(*)[4])D.data(), 22, s_shNo - 1); }
        s_shNo++; if (execMoves) { move(1.0f); memcpy(hist[f % 4], g_pos, sizeof g_pos); }
        ShSample(true); bool ok = ShBuild();
        const float* P = lag ? hist[(f + 3) % 4] : hist[f % 4]; std::vector<float> d(88);
        for (int i = 0; i < 22; i++) { memcpy(&d[4 * i], P + 3 * i, 12); d[4 * i + 3] = type(i); }
        if (f > 10) for (int i = 0; i < 22; i++) { tot++; int r = ok ? look(s_shList + 4, (int)s_shList[0], P + 3 * i, type(i)) : 1; miss += r == 1; wrong += r == 2; oldBad += look(old.data(), 22, P + 3 * i, type(i)) != 0; }
        drawn.push_back(d);
    }
    printf("paso %4.2f m por cuadro, dibujo %s%s: antes falla %5.1f %%, ahora no lo encuentra %4.1f %%, tipo de otro %4.1f %%\n", step, lag ? "un cuadro atras" : "al dia", execMoves ? ", se mueve entre Present y ejecucion" : "", 100.0 * oldBad / tot, 100.0 * miss / tot, 100.0 * wrong / tot);
}
// (24/12) la placa atrasada: en cada cuadro la lectura solo llega con probabilidad 1 - perdida y con el atraso "age"; la camiseta interior (que marca
// manga larga) falta en 1 de cada 3 lecturas. Antes = la ultima lista que llego, quieta en su lugar
void lost(float step, float perdida, int age) {
    for (auto& S : s_shNode) S = ShNode(); s_shUn = 0; s_shNo = 16; srand(7);
    float dir[22]; for (int i = 0; i < 22; i++) { g_pos[i][0] = rnd() * 100 - 50; g_pos[i][1] = 0; g_pos[i][2] = rnd() * 60 - 30; dir[i] = rnd() * 6.2832f; }
    std::vector<std::vector<float>> drawn; std::vector<float> old(88, 1e6f); int oldBad = 0, bad = 0, tot = 0;
    for (int f = 0; f < 900; f++) {
        for (int i = 0; i < 22; i++) { dir[i] += (rnd() - 0.5f) * 0.4f; g_pos[i][0] += cosf(dir[i]) * step; g_pos[i][2] += sinf(dir[i]) * step; }
        std::vector<float> d(88); for (int i = 0; i < 22; i++) { memcpy(&d[4 * i], g_pos[i], 12); d[4 * i + 3] = type(i) > 0 && rnd() < 0.67f ? 0.25f : 0.0f; }
        drawn.push_back(d); ShSample(false);
        if (f >= age && rnd() > perdida) { old = drawn[f - age]; ShAssign((const float(*)[4])old.data(), 22, s_shNo - age); }
        s_shNo++; ShSample(true); bool ok = ShBuild();
        if (f > 60) for (int i = 0; i < 22; i++) { tot++; bad += !ok || look(s_shList + 4, (int)s_shList[0], g_pos[i], type(i)) != 0; oldBad += look(old.data(), 22, g_pos[i], type(i)) != 0; }
    }
    printf("paso %4.2f m, se pierde %2.0f %% de las lecturas, atraso %d: antes falla %5.1f %%, ahora %4.1f %%\n", step, 100 * perdida, age, 100.0 * oldBad / tot, 100.0 * bad / tot);
}
int main() { for (float v : { 0.0f, 0.13f, 0.5f }) { lost(v, 0.83f, 2); lost(v, 0.0f, 4); lost(v, 0.5f, 7); } for (float v : { 0.0f, 0.13f, 0.5f, 2.0f, 6.0f }) { run(v, 0, false); run(v, 1, false); run(v, 0, true); } }
'''
d = tempfile.mkdtemp(); p = os.path.join(d, "t.cpp"); open(p, "w", encoding="latin-1").write(main)
subprocess.run(["g++", "-std=c++20", "-O1", "-w", p, "-o", os.path.join(d, "t")], check=True); print(subprocess.run([os.path.join(d, "t")], check=True, capture_output=True, text=True).stdout)
