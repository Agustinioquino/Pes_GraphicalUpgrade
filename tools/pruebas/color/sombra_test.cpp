// PES21 FX (26/12 tc7k1c) - por que la piel a la sombra sale mas roja que la real, con la MISMA cuenta de src/filmtone.cpp (sin el juego).
// Piel media medida (Xiao 2017, lineal 0.41 / 0.24 / 0.18), al sol y a la sombra (1/6 de luz), con y sin los tintes del 619b y con y906 = 0 / 1.
//   python3 -c "s=open('src/filmtone.cpp').read(); open('/tmp/film.inc','w').write(s[s.index('struct M3 {'):s.index('static double PQDecode')])"
//   g++ -std=c++17 -Isrc -I/tmp -o /tmp/sombra tools/pruebas/color/sombra_test.cpp && /tmp/sombra       (sale con 1 si algo no da)
#include <algorithm>
#include <cmath>
#include <cstdio>
#include "colornuevo.h"
#include "film.inc"
using namespace fx;
int main() {
    const M3 s2ap1 = Mul(kXYZ2AP1, Mul(kD65toD60, kSRGB2XYZ)), ap12s = Inv(s2ap1), ap12ap0 = Mul(kXYZ2AP0, Inv(kXYZ2AP1)), ap02ap1 = Inv(ap12ap0), x = Inv(kXYZ2AP1);
    const double Yv[3] = { x.m[1][0], x.m[1][1], x.m[1][2] }; const FilmP f{ 0.88, 0.55, 0.26, 0.0, 0.04 };
    auto curva = [&](double luz, bool tinte, double oscuro, double K, double* n) {
        double c[3] = { 0.41 * luz, 0.24 * luz, 0.18 * luz }; if (tinte) { c[0] *= 1.10; c[1] *= 0.95; c[2] *= 0.86; }
        Ap(WhiteBalance(K, 0), c, c); const double Y0 = colornuevo::Lum(c); for (double& v : c) v = (std::max)(Y0 + (v - Y0) * 1.1, 0.0);
        const double Y = colornuevo::Lum(c), g[3] = { Y, Y, Y }; double o[3], t[3];
        Film(c, f, s2ap1, ap12ap0, ap02ap1, ap12s, Yv, o); Film(g, f, s2ap1, ap12ap0, ap02ap1, ap12s, Yv, t);
        for (double& v : o) v = (std::min)((std::max)(v, 0.0), 1.0);
        const double ty = colornuevo::Lum(t); colornuevo::Merge(c, o, ty, colornuevo::SoftSombra(0.6, ty, oscuro), n);
    };
    double r[2][2][2]; int mal = 0;   // [sombra][tinte][906 y]
    for (int s = 0; s < 2; s++) for (int ti = 0; ti < 2; ti++) for (int os = 0; os < 2; os++) {
        double n[3]; curva(s ? 0.62 / 6.0 : 0.62, s && ti, os, 7000.0, n); r[s][ti][os] = n[0] / n[1];
        printf("%s  tintes %s  y906 = %d : rojo / verde %.2f  verde / azul %.2f  luz %.4f\n", s ? "sombra" : "sol   ", s && ti ? "si" : "no", os, n[0] / n[1], n[1] / n[2], colornuevo::Lum(n)); }
    if (std::fabs(r[0][0][1] - r[0][0][0]) > 0.02) { puts("MAL: al sol cambia"); mal = 1; }
    if (r[1][0][1] > 1.89) { puts("MAL: la sombra sigue mas roja que la piel real"); mal = 1; }
    // la curva no puede tener saltos: con la luz bajando de a poco, el tono y la luminancia cambian de a poco
    double an[3]; curva(2.0, false, 1.0, 7000.0, an);
    for (double l = 1.98; l > 0.002; l *= 0.99) { double n[3]; curva(l, false, 1.0, 7000.0, n); if (colornuevo::Lum(n) > colornuevo::Lum(an) + 1e-9 || std::fabs(n[0] / n[1] - an[0] / an[1]) > 0.02) { printf("MAL: salto en %.4f\n", l); mal = 1; break; } std::copy(n, n + 3, an); }
    puts(mal ? "MAL" : "OK"); return mal;
}
