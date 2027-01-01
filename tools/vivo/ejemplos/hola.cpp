// hola.cpp - primer modulo en vivo. No toca nada del juego: escribe un cartel en la pantalla.
// Con "python vivo.py mirar" andando: cambiar una linea, guardar, y en 2 o 3 segundos se ve sin cerrar el juego.
#include "vivo_api.h"
#include <stdio.h>

static const VivoHost* H;
struct Estado { int veces; };          // sobrevive a la recarga
static Estado* E;
static float g_ancho = 420.0f;         // variable con nombre: python vivo.py var hola.ancho 600

static void Cuadro(void*) {
    char t[160]; snprintf(t, sizeof t, "Codigo en vivo: version %d, cuadro %llu", E->veces, (unsigned long long)H->cuadro());
    H->rect(24, 24, 24 + g_ancho, 60, 0xC0204080);      // <- CAMBIAR EL COLOR (0xAARRGGBB) Y GUARDAR
    H->texto(36, 33, 0xFFFFFFFF, t);
}
static int Entrar(const VivoHost* h) {
    H = h;
    E = (Estado*)h->estado("e", sizeof(Estado)); E->veces++;
    h->var_float("ancho", &g_ancho, 100, 1600, "ancho del cartel en pixeles");
    h->al_cuadro(Cuadro, 0);
    return 0;
}
static const VivoModulo M = { VIVO_API_VERSION, "hola", "cartel de ejemplo", Entrar, 0 };
VIVO_EXPORTA const VivoModulo* vivo_modulo(void) { return &M; }
