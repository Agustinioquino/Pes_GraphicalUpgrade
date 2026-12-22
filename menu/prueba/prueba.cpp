// prueba fuera del juego: lee una base real y escribe los JSON para compararlos con los de la vista previa
#include "menudatos.h"
#include <zlib.h>
#include <cstdio>
#include <fstream>
#include <vector>
namespace fx { bool InflateZlib(const uint8_t* in, size_t n, std::vector<uint8_t>& out, size_t expect) {
    out.resize(expect ? expect : n * 20); uLongf k = out.size(); if (uncompress(out.data(), &k, in, n) != Z_OK) return false; out.resize(k); return true; } }
int main(int c, char** v) {
    std::string e; if (!fx::MdLoad(v[1], &e)) { printf("fallo: %s\n", e.c_str()); return 1; }
    printf("%s\n", fx::MdResumenJson().c_str());
    std::ofstream(std::string(v[2]) + "/arbol.json") << fx::MdArbolJson();
    std::ofstream(std::string(v[2]) + "/listas.json") << fx::MdListasJson();
    std::string j = "["; for (int i = 3; i < c; i++) { if (i > 3) j += ","; j += fx::MdJugadorJson((uint32_t)atoi(v[i])); } std::ofstream(std::string(v[2]) + "/jug.json") << j + "]";
    return 0;
}
