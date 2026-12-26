// Prueba FUERA del juego del horneado por cara de la DLL (src/skinbake_core.cpp, el mismo codigo): lee una malla exportada por
// exportar_malla.py (cabecera "SKB1", nv, nt, npiezas, tieneN; P, N, UV, T, piezas) y escribe el RGBA8 res x res crudo.
// g++ -O2 -std=c++17 -I../../../src main.cpp ../../../src/skinbake_core.cpp -o probar
#include "skinbake_core.h"
#include <cstdio>
#include <cstring>
#include <cstdlib>
int main(int argc, char** argv) {
    if (argc < 3) { fprintf(stderr, "uso: probar malla.skb salida.rgba [res=256] [rayos=64]\n"); return 1; }
    FILE* f = fopen(argv[1], "rb"); if (!f) { perror(argv[1]); return 1; }
    char mg[4]; unsigned h[4]; if (fread(mg, 1, 4, f) != 4 || memcmp(mg, "SKB1", 4) || fread(h, 4, 4, f) != 4) { fprintf(stderr, "cabecera\n"); return 1; }
    fx::skinbake::Mesh m; m.P.resize(h[0] * 3); m.UV.resize(h[0] * 2); m.T.resize(h[1] * 3); m.pieceTri.resize(h[2]);
    if (fread(m.P.data(), 4, m.P.size(), f) != m.P.size()) return 1;
    if (h[3]) { m.N.resize(h[0] * 3); if (fread(m.N.data(), 4, m.N.size(), f) != m.N.size()) return 1; }
    if (fread(m.UV.data(), 4, m.UV.size(), f) != m.UV.size() || fread(m.T.data(), 4, m.T.size(), f) != m.T.size()) return 1;
    if (h[2] && fread(m.pieceTri.data(), 4, h[2], f) != h[2]) return 1;
    fclose(f);
    const int res = argc > 3 ? atoi(argv[3]) : 256, nray = argc > 4 ? atoi(argv[4]) : 64;
    std::vector<uint8_t> out; fx::skinbake::Stats st;
    if (!fx::skinbake::Bake(m, res, nray, out, &st)) { fprintf(stderr, "sin datos\n"); return 2; }
    FILE* o = fopen(argv[2], "wb"); fwrite(out.data(), 1, out.size(), o); fclose(o);
    printf("vertices %d soldados %d triangulos %d texeles %d piezas dadas vuelta %d rayos %d | grosor mm p5/50/95 %.1f %.1f %.1f | curv 1/m p5/50/95 %.1f %.1f %.1f | %.0f ms\n",
           st.verts, st.welded, st.tris, st.texels, st.flipped, st.rays, st.thickP5, st.thickP50, st.thickP95, st.curvP5, st.curvP50, st.curvP95, st.ms);
    return 0;
}
