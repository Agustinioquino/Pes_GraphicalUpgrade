// PES21 FX (24/12 tc7k1c) - COLOR NUEVO (fila 896): una sola curva que cuida la piel. Funciones puras, sin D3D: las usa filmtone.cpp y las prueba
// tools/pruebas/color (sin el juego).
// Por que: la curva de Unreal 4 / ACES 1 (filmtone.cpp, Film) trabaja canal por canal. En la piel al sol el rojo llega arriba antes que el verde y el
// azul: se aplana (mancha quemada) y el tono se corre a amarillo. Encima el 5f32 le sumaba calido en lo claro (6 y) y el croma de la LUT (633 y).
// Medido 24/12 en Messi al sol: rojo al tope en el 58 % de la mejilla, 0 en la vista original.
// Como: la MISMA curva (pendiente, pie, hombro del estadio) se aplica a la luminancia y el color se conserva; se mezcla con la version por canal
// (que da el color rico de los medios); lo muy claro va hacia el blanco de a poco y ningun canal pasa de su luminancia mas lo que entra en pantalla.
#pragma once
#include <algorithm>
#include <cmath>
namespace fx { namespace colornuevo {
static const double kLum[3] = { 0.2126, 0.7152, 0.0722 };
inline double Lum(const double* c) { return c[0] * kLum[0] + c[1] * kLum[1] + c[2] * kLum[2]; }
inline double Smooth(double a, double b, double x) { const double t = (std::min)((std::max)((x - a) / (b - a), 0.0), 1.0); return t * t * (3.0 - 2.0 * t); }
// lleva el canal mas alto por debajo de 1 achicando el croma, sin tocar la luminancia. knee = desde donde empieza (lineal)
inline void FitGamut(double* c, double knee) {
    const double Y = (std::min)((std::max)(Lum(c), 0.0), 1.0), mx = (std::max)(c[0], (std::max)(c[1], c[2]));
    if (mx > knee && mx > Y + 1e-9) {
        const double top = knee + (1.0 - knee) * (1.0 - std::exp(-(mx - knee) / (1.0 - knee)));   // entra en `knee` con pendiente 1
        const double k = (std::min)((std::max)((top - Y) / (mx - Y), 0.0), 1.0);
        for (int i = 0; i < 3; i++) c[i] = Y + (c[i] - Y) * k;
    }
    const double mn = (std::min)(c[0], (std::min)(c[1], c[2]));
    if (mn < 0.0 && Y > 0.0) { const double k = Y / (Y - mn); for (int i = 0; i < 3; i++) c[i] = Y + (c[i] - Y) * k; }
    for (int i = 0; i < 3; i++) c[i] = (std::min)((std::max)(c[i], 0.0), 1.0);
}
// (26/12 tc7k1c) fila 906 y: cuanto se conserva el tono en lo OSCURO. El pie de la curva por canal es una potencia: agranda la diferencia entre
// canales cuanto mas oscuro. Con piel media real (R/G 1.71) y y896 = 0.6 salia 1.89 al sol y 2.03 a la sombra (1/6 de luz); la real no
// cambia (tools/pruebas/color/sombra_test.cpp). oscuro = 1: a la sombra manda la luminancia (1.85, lo que ponen el balance y la saturacion)
inline double SoftSombra(double soft, double toneY, double oscuro) { return soft + ((std::max)(soft, 1.0) - soft) * oscuro * (1.0 - Smooth(0.03, 0.16, toneY)); }
// lin = escena lineal BT.709 (ya con balance, exposicion y saturacion); perCh = la curva por canal de siempre; toneY = la curva aplicada a un gris de
// esa luminancia; soft = cuanto se conserva el color (0 = por canal, 1 = solo luminancia). Todo lineal de pantalla 0..1
inline void Merge(const double* lin, const double* perCh, double toneY, double soft, double* out) {
    const double Y = (std::max)(Lum(lin), 1e-9), T = (std::min)((std::max)(toneY, 0.0), 1.0);
    double keep[3]; for (int i = 0; i < 3; i++) keep[i] = lin[i] * (T / Y);
    const double white = 0.55 * Smooth(0.35, 1.0, T);   // lo muy claro se va hacia el blanco, como una pelicula o una camara
    for (int i = 0; i < 3; i++) keep[i] = T + (keep[i] - T) * (1.0 - white);
    for (int i = 0; i < 3; i++) out[i] = perCh[i] + (keep[i] - perCh[i]) * soft;
    // la luminancia la pone la curva sobre la luminancia: el mismo claro para una piel, un gris o un pasto con la misma luz
    const double Yo = (std::max)(Lum(out), 1e-9), Yt = Yo + (T - Yo) * soft;
    for (int i = 0; i < 3; i++) out[i] *= Yt / Yo;
    // el canal mas alto nunca llega mas arriba que con la curva por canal: el tono se conserva sin acercar el rojo de la piel al tope
    const double top = (std::max)(perCh[0], (std::max)(perCh[1], perCh[2])), mx = (std::max)(out[0], (std::max)(out[1], out[2])), Y2 = Lum(out);
    if (mx > top && mx > Y2 + 1e-9) { const double k = (std::min)((std::max)((top - Y2) / (mx - Y2), 0.0), 1.0); for (int i = 0; i < 3; i++) out[i] = Y2 + (out[i] - Y2) * k; }
    FitGamut(out, 0.80);
}
} }
