// modulo de la prueba automatica (prueba.py le cambia lineas y lo recompila con el "juego" andando). No va al juego.
#include "vivo_api.h"
#include <stdio.h>
static const VivoHost* H;
struct Estado { int veces; };
static Estado* E;
static float g_brillo = 1.0f;
static volatile int* volatile g_nulo = 0;
static float (*LuzOriginal)(float);
static float MiLuz(float hora) {
    return vivo_protegido([&] {
#ifdef FALLA_GANCHO
        *g_nulo = 1;
#endif
        return LuzOriginal(hora) * g_brillo * 0.80f;
    }, [&] { return LuzOriginal(hora); });
}
static void Cuadro(void*) {
#ifdef FALLA_CUADRO
    *g_nulo = 1;
#endif
    char t[64]; snprintf(t, sizeof t, "v%d", E->veces); H->texto(28, 24, 0xFFFFFFFF, t);
}
static int Entrar(const VivoHost* h) {
    H = h; E = (Estado*)h->estado("e", sizeof(Estado)); E->veces++;
    h->var_float("brillo", &g_brillo, 0, 4, "prueba");
    int r = h->gancho(VIVO_LUZ, (void*)MiLuz, (void**)&LuzOriginal);
    if (r) { h->log("gancho: %d", r); return 1; }
#ifdef FILAS
    h->fila_set(0, 0, 10); h->fila_set(0, 1, 20); h->fila_set(0, 2, 30);
#endif
    h->al_cuadro(Cuadro, 0); return 0;
}
static const VivoModulo M = { VIVO_API_VERSION, "prueba", "prueba", Entrar, 0 };
VIVO_EXPORTA const VivoModulo* vivo_modulo(void) { return &M; }
