// Prueba del COLOR NUEVO (src/colornuevo.h, fila 896) sin el juego. La curva por canal de aca es una de forma parecida (no la del juego): se prueba la mezcla.
//   g++ -std=c++17 -O2 -I src tools/pruebas/color/color_test.cpp -o color_test && ./color_test
#include "colornuevo.h"
#include <cstdio>
using namespace fx::colornuevo;
static double Tone(double x) { return x <= 0 ? 0 : (std::min)(1.0, x * (2.51 * x + 0.03) / (x * (2.43 * x + 0.59) + 0.14)); }
static double Hue(const double* c) { return std::atan2(std::sqrt(3.0) * (c[1] - c[2]), 2 * c[0] - c[1] - c[2]) * 57.29578; }
int main() {
    int mal = 0; auto ok = [&](bool b, const char* t, double v) { printf("%s %s (%.4f)\n", b ? "bien" : "MAL ", t, v); if (!b) mal++; };
    const double col[6][3] = { { .52, .30, .21 }, { .25, .13, .08 }, { .07, .12, .03 }, { .35, .55, .75 }, { .8, .8, .78 }, { .5, .05, .05 } };
    double giroV = 0, giroN = 0, salto = 0, pasa = 0, baja = 0, gris = 0;
    for (auto& b : col) {
        double prev[3] = { 0, 0, 0 }, h0 = 0;
        for (int i = 0; i <= 600; i++) {
            const double e = std::exp2(-7.0 + i / 60.0); double l[3], p[3], o[3]; for (int k = 0; k < 3; k++) { l[k] = b[k] * e; p[k] = Tone(l[k]); }
            Merge(l, p, Tone(Lum(l)), 0.6, o);
            if (i == 0) h0 = Hue(l);
            if (&b == &col[0] || &b == &col[1]) { const double s = (std::max)(o[0], (std::max)(o[1], o[2])) - (std::min)(o[0], (std::min)(o[1], o[2])); if (s > 0.03) { giroV = (std::max)(giroV, std::fabs(Hue(p) - h0)); giroN = (std::max)(giroN, std::fabs(Hue(o) - h0)); } }
            const double tp = (std::max)(p[0], (std::max)(p[1], p[2]));
            for (int k = 0; k < 3; k++) { pasa = (std::max)(pasa, o[k] - tp); if (i) { salto = (std::max)(salto, std::fabs(o[k] - prev[k])); baja = (std::max)(baja, Lum(prev) - Lum(o)); } }
            for (int k = 0; k < 3; k++) prev[k] = o[k];
        }
    }
    for (int i = 0; i <= 200; i++) { const double y = i / 40.0, l[3] = { y, y, y }, t = Tone(y), p[3] = { t, t, t }; double o[3]; Merge(l, p, t, 0.6, o); for (double c : o) gris = (std::max)(gris, std::fabs(c - t)); }
    ok(giroN < giroV * 0.6, "el tono de la piel gira menos que con la curva por canal", giroN / giroV);
    ok(pasa < 1e-6, "ningun canal pasa del que ya habia", pasa);
    ok(salto < 0.02, "sin saltos entre brillos vecinos", salto);
    ok(baja < 1e-4, "mas luz nunca oscurece", baja);
    ok(gris < 1e-6, "un gris queda igual", gris);
    printf(mal ? "%d MAL\n" : "TODO BIEN\n", mal); return mal;
}
