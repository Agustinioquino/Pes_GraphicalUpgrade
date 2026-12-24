// prueba de src/bcmips.h con texturas DDS de verdad: g++ -O2 -std=c++20 -I src tools/pruebas/mipmaps/prueba.cpp -o /tmp/mip && /tmp/mip a.dds ...
#include "bcmips.h"
#include <cstdio>
#include <chrono>
int main(int n, char** v) {
    int bad = 0;
    for (int f = 1; f < n; f++) {
        FILE* fp = fopen(v[f], "rb"); if (!fp) { printf("no abre %s\n", v[f]); return 1; } std::vector<uint8_t> d; { uint8_t b[65536]; size_t r; while ((r = fread(b, 1, sizeof b, fp)) > 0) d.insert(d.end(), b, b + r); } fclose(fp);
        uint32_t h, w, cc, dx = 0; memcpy(&h, &d[12], 4); memcpy(&w, &d[16], 4); memcpy(&cc, &d[84], 4); size_t off = 128; if (cc == 0x30315844) { memcpy(&dx, &d[128], 4); off = 148; }
        const bool bc3 = cc == 0x35545844 || dx == 77 || dx == 78, bc1 = cc == 0x31545844 || dx == 71 || dx == 72; if (!bc3 && !bc1) { printf("%s: formato %x/%u, no va\n", v[f], cc, dx); continue; }
        std::vector<uint8_t> top(d.begin() + off, d.begin() + off + bcmips::LevelBytes(w, h, bc3)), top0 = top;
        auto t = std::chrono::steady_clock::now(); auto lv = bcmips::Build(std::move(top), w, h, bc3); const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t).count();
        // promedio de cada nivel contra el nivel 0, y error medio del nivel 1 contra el promedio exacto de 2x2
        auto mean = [&](const std::vector<uint8_t>& b, unsigned lw, unsigned lh, double m[4]) { m[0] = m[1] = m[2] = m[3] = 0; size_t c = 0; for (size_t i = 0; i + (bc3 ? 16 : 8) <= b.size(); i += bc3 ? 16 : 8) { uint8_t p[16][4]; bcmips::Decode(&b[i], bc3, p); for (auto& q : p) { for (int k = 0; k < 4; k++) m[k] += q[k]; c++; } } for (int k = 0; k < 4; k++) m[k] /= c; };
        double m0[4], m1[4]; mean(lv[0], w, h, m0); double worst = 0; for (size_t l = 1; l < lv.size() && (w >> l) >= 32; l++) { mean(lv[l], w >> l, h >> l, m1); for (int k = 0; k < 4; k++) worst = std::max(worst, std::fabs(m1[k] - m0[k])); }
        double e = 0; size_t c = 0; const unsigned bs = bc3 ? 16 : 8, w1 = w / 2;
        for (unsigned y = 0; y < h / 2; y += 3) for (unsigned x = 0; x < w1; x += 3) { uint8_t p[16][4], q[16][4]; bcmips::Decode(&lv[1][((size_t)(y / 4) * (w1 / 4) + x / 4) * bs], bc3, p); bcmips::Decode(&lv[0][((size_t)(y * 2 / 4) * (w / 4) + x * 2 / 4) * bs], bc3, q);
            const int i = (y * 2 % 4) * 4 + x * 2 % 4; for (int k = 0; k < 4; k++) { const double a = (q[i][k] + q[i + 1][k] + q[i + 4][k] + q[i + 5][k]) / 4.0; e += std::fabs(a - p[(y % 4) * 4 + x % 4][k]); c++; } }
        e /= c; size_t want = 1; for (unsigned s = std::max(w, h); s > 1; s /= 2) want++; const bool ok = lv[0] == top0 && lv.size() == want && worst < 1.5 && e < 3.0; if (!ok) bad++;
        printf("%s: %ux%u %s, %zu niveles, %.0f ms, promedio se corre (hasta 32 px) %.2f, error del nivel 1 %.2f de 255 -> %s\n", v[f], w, h, bc3 ? "BC3" : "BC1", lv.size(), ms, worst, e, ok ? "BIEN" : "MAL");
    }
    puts(bad ? "HAY ERRORES" : "TODO BIEN"); return bad;
}
