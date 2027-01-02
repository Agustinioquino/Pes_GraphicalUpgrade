// Prueba de src/caranormal.h con texturas reales: g++ -O2 -std=c++17 -I../../../src prueba.cpp -o /tmp/cn && /tmp/cn <salida o -> <x_nrm.dds...>
#include "caranormal.h"
#include <chrono>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <string>
int main(int n, char** v) {
    int bad = 0; const std::string out = n > 1 ? v[1] : "-";
    for (int k = 2; k < n; k++) {
        std::ifstream f(v[k], std::ios::binary); std::vector<uint8_t> d((std::istreambuf_iterator<char>(f)), {}); uint32_t q[37]; if (d.size() < 148) { printf("%s: no se pudo leer\n", v[k]); bad++; continue; } memcpy(q, d.data(), sizeof q);
        const std::string name = std::string(v[k]).substr(std::string(v[k]).find_last_of('/') + 1); const bool bc3 = q[21] == 0x35545844, bc1 = q[21] == 0x31545844;
        if (!bc3 && !bc1) { printf("%-24s otro formato: no se toca\n", name.c_str()); continue; }
        caranormal::Img im; const auto t0 = std::chrono::steady_clock::now(); if (!caranormal::Decode(&d[128], q[4], q[3], bc3, im)) { printf("%-24s sana (X en el alfa): no se toca\n", name.c_str()); continue; }
        const caranormal::Img o = im; caranormal::Info s; caranormal::Fix(im, 1.0f, &s); const caranormal::Img r = im; auto lv = caranormal::EncodeBC5(im); auto dds = caranormal::MakeDds(lv, q[4], q[3], 83, 0x1234);
        const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
        double m0 = 0, m1 = 0; for (size_t i = 0; i < o.x.size(); i++) { m0 += o.x[i]; m1 += r.x[i]; } const double shift = std::fabs(m0 - m1) / (double)o.x.size();
        size_t want = 0; for (unsigned w = q[4], h = q[3];; w /= 2, h /= 2) { want += bcmips::LevelBytes(std::max(1u, w), std::max(1u, h), true); if (w <= 1 && h <= 1) break; }
        const bool ok = shift < 0.5 && dds.size() == want + 148 && caranormal::DdsTag(dds, 0x1234) && s.after[0] <= s.before[0] && s.after[1] <= s.before[1]; if (!ok) bad++;
        printf("%-24s %4u px: grano %.1f / %.1f -> %.1f / %.1f (queda %.0f %% / %.0f %%), promedio movido %.2f, %zu niveles, %.0f ms %s\n", name.c_str(), q[4], s.before[0], s.before[1], s.after[0], s.after[1], s.keep[0] * 100, s.keep[1] * 100, shift, lv.size(), ms, ok ? "bien" : "MAL");
        if (out != "-") { std::ofstream w(out + "/" + name, std::ios::binary); w.write((const char*)dds.data(), (std::streamsize)dds.size()); }
    }
    puts(bad ? "HAY FALLAS" : "TODO BIEN"); return bad != 0;
}
