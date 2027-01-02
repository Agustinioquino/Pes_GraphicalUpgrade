// PES21 FX (23/12 tc7k1c) - mipmaps para una textura BC1 / BC3 que trae solo el nivel grande (caras convertidas de otros juegos).
// Sin dependencias del juego ni de D3D: se prueba en tools/pruebas/mipmaps. El nivel 0 no se toca; se arman los demas promediando de a 2x2.
#pragma once
#include <cstdint>
#include <cstring>
#include <vector>
#include <algorithm>
#include <cmath>

namespace bcmips {

inline void Color565(uint16_t v, int o[3]) { const int r = v >> 11, g = (v >> 5) & 63, b = v & 31; o[0] = (r << 3) | (r >> 2); o[1] = (g << 2) | (g >> 4); o[2] = (b << 3) | (b >> 2); }
inline uint16_t To565(const float c[3]) {
    auto q = [](float v, int m) { return (int)std::clamp(v * (float)m / 255.0f + 0.5f, 0.0f, (float)m); };
    return (uint16_t)((q(c[0], 31) << 11) | (q(c[1], 63) << 5) | q(c[2], 31)); }

// paletas de un bloque: igual que la placa
inline void ColorPal(const uint8_t* b, bool bc3, int p[4][4]) {
    uint16_t c0, c1; memcpy(&c0, b, 2); memcpy(&c1, b + 2, 2); Color565(c0, p[0]); Color565(c1, p[1]); for (int k = 0; k < 4; k++) p[k][3] = 255;
    const bool four = bc3 || c0 > c1;
    for (int k = 0; k < 3; k++) { p[2][k] = four ? (2 * p[0][k] + p[1][k] + 1) / 3 : (p[0][k] + p[1][k]) / 2; p[3][k] = four ? (p[0][k] + 2 * p[1][k] + 1) / 3 : 0; }
    if (!four) p[3][3] = 0; }
inline void AlphaPal(int a0, int a1, int p[8]) { p[0] = a0; p[1] = a1;
    if (a0 > a1) for (int k = 1; k < 7; k++) p[k + 1] = ((7 - k) * a0 + k * a1 + 3) / 7; else { for (int k = 1; k < 5; k++) p[k + 1] = ((5 - k) * a0 + k * a1 + 2) / 5; p[6] = 0; p[7] = 255; } }
inline void Decode(const uint8_t* b, bool bc3, uint8_t px[16][4]) {
    int al[16]; const uint8_t* cb = b;
    if (bc3) { int ap[8]; AlphaPal(b[0], b[1], ap); uint64_t bits = 0; memcpy(&bits, b + 2, 6); for (int i = 0; i < 16; i++) al[i] = ap[(bits >> (3 * i)) & 7]; cb = b + 8; }
    int p[4][4]; ColorPal(cb, bc3, p); uint32_t ix; memcpy(&ix, cb + 4, 4);
    for (int i = 0; i < 16; i++) { const int* c = p[(ix >> (2 * i)) & 3]; px[i][0] = (uint8_t)c[0]; px[i][1] = (uint8_t)c[1]; px[i][2] = (uint8_t)c[2]; px[i][3] = (uint8_t)(bc3 ? al[i] : c[3]); } }

inline int ColorFit(const uint8_t px[16][4], bool bc3, uint16_t c0, uint16_t c1, uint8_t out[8]) {
    if (!bc3 && c0 < c1) std::swap(c0, c1);
    memcpy(out, &c0, 2); memcpy(out + 2, &c1, 2); int p[4][4]; ColorPal(out, bc3, p); const int n = (!bc3 && c0 == c1) ? 1 : 4; uint32_t ix = 0; int err = 0;
    for (int i = 0; i < 16; i++) { int best = 1 << 30, bk = 0; for (int k = 0; k < n; k++) { int e = 0; for (int j = 0; j < 3; j++) { const int d = px[i][j] - p[k][j]; e += d * d; } if (e < best) { best = e; bk = k; } } ix |= (uint32_t)bk << (2 * i); err += best; }
    memcpy(out + 4, &ix, 4); return err; }
inline void EncodeColor(const uint8_t px[16][4], bool bc3, uint8_t out[8]) {
    float m[3] = {}; for (int i = 0; i < 16; i++) for (int j = 0; j < 3; j++) m[j] += px[i][j] / 16.0f;
    float cv[6] = {}; for (int i = 0; i < 16; i++) { const float d[3] = { px[i][0] - m[0], px[i][1] - m[1], px[i][2] - m[2] }; cv[0] += d[0] * d[0]; cv[1] += d[0] * d[1]; cv[2] += d[0] * d[2]; cv[3] += d[1] * d[1]; cv[4] += d[1] * d[2]; cv[5] += d[2] * d[2]; }
    float a[3] = { cv[0] + 0.1f, cv[3] + 0.11f, cv[5] + 0.09f };   // eje principal: iteracion de potencias
    if (cv[1] < 0 && cv[0] < cv[3]) a[0] = -a[0]; else if (cv[1] < 0) a[1] = -a[1]; if ((cv[3] > cv[0] ? cv[4] * a[1] : cv[2] * a[0]) < 0) a[2] = -a[2];
    for (int it = 0; it < 6; it++) { const float v[3] = { cv[0] * a[0] + cv[1] * a[1] + cv[2] * a[2], cv[1] * a[0] + cv[3] * a[1] + cv[4] * a[2], cv[2] * a[0] + cv[4] * a[1] + cv[5] * a[2] };
        const float l = std::sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]); if (l < 1e-6f) break; for (int j = 0; j < 3; j++) a[j] = v[j] / l; }
    { const float l = std::sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]); for (float& v : a) v /= l; }
    float lo = 1e9f, hi = -1e9f; for (int i = 0; i < 16; i++) { float t = 0; for (int j = 0; j < 3; j++) t += (px[i][j] - m[j]) * a[j]; lo = std::min(lo, t); hi = std::max(hi, t); }
    float e0[3], e1[3]; for (int j = 0; j < 3; j++) { e0[j] = m[j] + a[j] * hi; e1[j] = m[j] + a[j] * lo; }
    int best = ColorFit(px, bc3, To565(e0), To565(e1), out);
    for (int pass = 0; pass < 2 && best > 0; pass++) {   // minimos cuadrados con los indices elegidos
        uint16_t c0, c1; memcpy(&c0, out, 2); memcpy(&c1, out + 2, 2); if (c0 == c1) break; uint32_t ix; memcpy(&ix, out + 4, 4); static const float kW[4] = { 1.0f, 0.0f, 2.0f / 3.0f, 1.0f / 3.0f };
        float aa = 0, ab = 0, bb = 0, x[3] = {}, y[3] = {}; for (int i = 0; i < 16; i++) { const float w = kW[(ix >> (2 * i)) & 3], u = 1.0f - w; aa += w * w; ab += w * u; bb += u * u; for (int j = 0; j < 3; j++) { x[j] += w * px[i][j]; y[j] += u * px[i][j]; } }
        const float det = aa * bb - ab * ab; if (std::fabs(det) < 1e-4f) break; for (int j = 0; j < 3; j++) { e0[j] = (x[j] * bb - y[j] * ab) / det; e1[j] = (y[j] * aa - x[j] * ab) / det; }
        uint8_t t[8]; const int e = ColorFit(px, bc3, To565(e0), To565(e1), t); if (e >= best) break; best = e; memcpy(out, t, 8); } }
inline void EncodeAlpha(const uint8_t px[16][4], uint8_t out[8]) {
    int lo = 255, hi = 0; for (int i = 0; i < 16; i++) { lo = std::min<int>(lo, px[i][3]); hi = std::max<int>(hi, px[i][3]); }
    out[0] = (uint8_t)hi; out[1] = (uint8_t)lo; uint64_t bits = 0; if (hi > lo) { int p[8]; AlphaPal(hi, lo, p);
        for (int i = 0; i < 16; i++) { int b = 1 << 30, bk = 0; for (int k = 0; k < 8; k++) { const int d = std::abs(px[i][3] - p[k]); if (d < b) { b = d; bk = k; } } bits |= (uint64_t)bk << (3 * i); } }
    memcpy(out + 2, &bits, 6); }

inline size_t LevelBytes(unsigned w, unsigned h, bool bc3) { return (size_t)std::max(1u, (w + 3) / 4) * std::max(1u, (h + 3) / 4) * (bc3 ? 16 : 8); }

// top = nivel 0 sin relleno entre filas. Devuelve todos los niveles (el 0 es el mismo dato). w y h: potencia de 2, 4 o mas
inline std::vector<std::vector<uint8_t>> Build(std::vector<uint8_t>&& top, unsigned w, unsigned h, bool bc3) {
    std::vector<std::vector<uint8_t>> out; const unsigned bs = bc3 ? 16 : 8; unsigned cw = std::max(1u, w / 2), ch = std::max(1u, h / 2);
    std::vector<uint8_t> cur((size_t)cw * ch * 4);
    for (unsigned by = 0; by < h / 4; by++) for (unsigned bx = 0; bx < w / 4; bx++) {   // el nivel 1 sale directo de los bloques (sin guardar el 0 descomprimido)
        uint8_t px[16][4]; Decode(&top[((size_t)by * (w / 4) + bx) * bs], bc3, px);
        for (int y = 0; y < 2; y++) for (int x = 0; x < 2; x++) { uint8_t* d = &cur[((size_t)(by * 2 + y) * cw + bx * 2 + x) * 4]; const int i = y * 8 + x * 2;
            for (int k = 0; k < 4; k++) d[k] = (uint8_t)((px[i][k] + px[i + 1][k] + px[i + 4][k] + px[i + 5][k] + 2) / 4); } }
    out.push_back(std::move(top));
    for (;;) {
        std::vector<uint8_t> lv(LevelBytes(cw, ch, bc3)); size_t at = 0;
        for (unsigned y = 0; y < ch; y += 4) for (unsigned x = 0; x < cw; x += 4, at += bs) {
            uint8_t px[16][4]; for (unsigned j = 0; j < 4; j++) for (unsigned i = 0; i < 4; i++) memcpy(px[j * 4 + i], &cur[((size_t)std::min(y + j, ch - 1) * cw + std::min(x + i, cw - 1)) * 4], 4);
            if (bc3) { EncodeAlpha(px, &lv[at]); EncodeColor(px, true, &lv[at + 8]); } else EncodeColor(px, false, &lv[at]); }
        out.push_back(std::move(lv)); if (cw == 1 && ch == 1) break;
        const unsigned nw = std::max(1u, cw / 2), nh = std::max(1u, ch / 2); std::vector<uint8_t> nx((size_t)nw * nh * 4);
        for (unsigned y = 0; y < nh; y++) for (unsigned x = 0; x < nw; x++) for (int k = 0; k < 4; k++) { int s = 0;
            for (unsigned j = 0; j < 2; j++) for (unsigned i = 0; i < 2; i++) s += cur[((size_t)std::min(y * 2 + j, ch - 1) * cw + std::min(x * 2 + i, cw - 1)) * 4 + k]; 
            nx[((size_t)y * nw + x) * 4 + k] = (uint8_t)((s + 2) / 4); }
        cur.swap(nx); cw = nw; ch = nh; }
    return out;
}

}  // namespace bcmips
