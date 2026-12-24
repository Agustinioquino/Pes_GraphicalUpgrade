// Cuanto cambia la carne de la pierna entre una imagen y la siguiente (src/piernadin.h Step + Carne), con y sin el freno por juego lento.
// Lee los clips de ref.js como prueba.cpp. uso: g++ -O2 -std=c++17 -o saltos saltos.cpp ; ./saltos <salida>/clips.txt
// "camara lenta": 10 imagenes por segundo con el juego a un cuarto de velocidad: el rebote tiene que quedar entero.
#include "../../../src/piernadin.h"
#include <cstdio>
#include <vector>
using namespace fx::pdin;
struct Clip { int nf, cic, fps, cuadros; std::vector<float> M; };
int main(int argc, char** argv) {
    if (argc < 2) return 2;
    FILE* f = fopen(argv[1], "r"); if (!f) return 2;
    std::vector<Clip> C; char name[128]; Clip c;
    while (fscanf(f, " clip %127s %d %d %d %d", name, &c.nf, &c.cic, &c.fps, &c.cuadros) == 5) { c.M.resize((size_t)c.nf * 48); for (float& v : c.M) if (fscanf(f, "%f", &v) != 1) return 2; C.push_back(c); }
    fclose(f); printf("%d clips\n%-28s %14s %14s %10s %10s\n", (int)C.size(), "", "salto antes mm", "salto ahora mm", "p95 a/d", "freno");
    const struct { const char* n; float img, vel; } V[] = { { "60 por segundo", 60, 1 }, { "30 por segundo", 30, 1 }, { "15 por segundo", 15, 1 }, { "8 por segundo", 8, 1 }, { "5 por segundo", 5, 1 }, { "10 por seg, camara lenta 1/4", 10, 0.25f } };
    for (auto& v : V) { std::vector<float> d[2]; double sf = 0; int nfr = 0, malos = 0;
        for (auto& q : C) for (int m = 0; m < 2; m++) { St s; Reset(s); float an[2][NM][3] = {}; const float h = v.vel / v.img, dur = (float)q.cuadros / q.fps, pre = q.cic ? 3.0f * dur : 0.5f; int i = 0;
            for (float t = -pre; t < dur; t += h, i++) { float u = t * q.fps, k; int a, b;
                if (q.cic) { u = fmodf(fmodf(u, (float)q.cuadros) + q.cuadros, (float)q.cuadros); a = (int)u; k = u - a; b = (a + 1) % q.cuadros; a %= q.cuadros; }
                else { u = std::clamp(u, 0.0f, (float)(q.nf - 1)); a = (int)u; k = u - a; b = (std::min)(a + 1, q.nf - 1); }
                In in{}; in.ok[0] = in.ok[1] = true; in.sinFreno = m == 0; M34* B[4] = { &in.th[0], &in.sh[0], &in.th[1], &in.sh[1] };
                for (int j = 0; j < 4; j++) for (int e = 0; e < 12; e++) B[j]->m[e] = q.M[(size_t)a * 48 + j * 12 + e] * (1 - k) + q.M[(size_t)b * 48 + j * 12 + e] * k;
                Out o; Step(s, in, h, false, o);
                for (int sd = 0; sd < 2; sd++) { if (m) { sf += o.fr[sd]; nfr++; }
                    for (int g = 0; g < NM; g++) { float w[4]; Carne(o.jig[sd][g], o.jgo[sd][g], o.eje[sd][g], 1, 1, w); if (!(fabsf(w[0]) < 1)) malos++;
                        const float e[3] = { w[0] - an[sd][g][0], w[1] - an[sd][g][1], w[2] - an[sd][g][2] }; memcpy(an[sd][g], w, 12); if (t >= 0 && i > 1) d[m].push_back(1000 * Len(e)); } } } }
        double me[2]; float p[2]; for (int m = 0; m < 2; m++) { double x = 0; for (float y : d[m]) x += y; me[m] = x / d[m].size(); std::sort(d[m].begin(), d[m].end()); p[m] = d[m][d[m].size() * 95 / 100]; }
        printf("%-28s %14.2f %14.2f %5.1f/%-5.1f %7.2f  %s\n", v.n, me[0], me[1], p[0], p[1], sf / nfr, malos ? "NUMEROS ROTOS" : ""); }
}
