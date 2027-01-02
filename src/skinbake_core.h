// PES21 FX (14/12 tc7k1c) HORNEADO DE GROSOR Y CURVATURA DE UNA CARA, sin D3D (se compila igual en Windows y en Linux para probarlo
// fuera del juego: tools/sss_mapas/probar_horneado_dll). Lo usa skinbake.cpp con la malla de piel que lee expr.cpp de la GPU.
// Mismo metodo que tools/sss_mapas/hornear_grosor_curvatura.py (el mapa generico de la plantilla de Konami), pero por vertice:
//   grosor local = rayos hacia adentro en cono coseno alrededor de -normal (Fibonacci, 0.2 mm adentro), distancia al primer choque con
//   cualquier pieza de la piel (tope 30 mm: la cabeza es abierta atras), media de exp(-d / 6 mm) vuelta a distancia;
//   curvatura media con signo (1/m, convexo > 0) por diferencia de normales en el anillo, suavizada;
//   despues se pintan en las UV de la cara (las que usa el PS que repite el dibujo) y se corre el borde 6 texeles (costuras).
// Salida RGBA8: R = raiz(grosor / 30 mm), G = 0.5 + 0.5 curvatura / 100, B = cavidad (-curvatura / 60), A = 255 donde hay dato.
#pragma once
#include <cstdint>
#include <vector>

namespace fx { namespace skinbake {

struct Mesh {
    std::vector<float> P;            // 3 por vertice, metros (espacio del modelo, reposo)
    std::vector<float> N;            // 3 por vertice (normal del modelo) o vacio
    std::vector<float> UV;           // 2 por vertice (UV de la textura de la cara, v hacia abajo como en D3D)
    std::vector<uint32_t> T;         // 3 indices por triangulo
    std::vector<uint32_t> pieceTri;  // primer triangulo de cada pieza (para orientar cada pieza por separado); vacio = una sola
};

struct Stats {
    int verts = 0, welded = 0, tris = 0, texels = 0, flipped = 0, rays = 0;
    float thickP5 = 0, thickP50 = 0, thickP95 = 0;   // mm, por vertice soldado
    float curvP5 = 0, curvP50 = 0, curvP95 = 0;      // 1/m
    double ms = 0;
};

constexpr float kTMax = 0.030f, kLRef = 0.006f, kCurvMax = 100.0f;

// res x res x 4 bytes en rgba. false = malla sin datos utiles (sin triangulos o sin UV)
bool Bake(const Mesh& m, int res, int nray, std::vector<uint8_t>& rgba, Stats* st);

}}   // namespace fx::skinbake
