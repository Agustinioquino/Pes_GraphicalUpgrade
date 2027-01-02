// PES21 FX (23/12 tc7k1c, Agustin: "si es eso, como podemos automatizar este proceso?") - relieve (normal) de las caras convertidas de otros juegos.
// Defecto: la normal viene en BC1 / BC3 con X en el rojo y el alfa en 255, asi que X e Y comparten el bloque de color (5 y 6 bits, una sola recta
// por bloque de 4x4): de cerca el brillo marca escalones. Las de Konami llevan X en el alfa y salen limpias.
// Arreglo: difundir sin alejarse del dato mas que el error de la compresion, bajar el grano fino hasta el de una cara de Konami y guardar en BC5.
// Sin dependencias del juego ni de D3D: se prueba en tools/pruebas/caranormal.
#pragma once
#include "bcmips.h"

namespace caranormal {

constexpr float kTolX = 8.0f, kTolY = 6.0f, kSoft = 0.8f, kBase = 2.5f;   // tolerancia (de 255) del rojo de 5 bits y del verde de 6; suavizado y separacion del grano, en texeles
constexpr float kGrainX = 3.7f, kGrainY = 4.8f;                           // grano medido en las caras genericas de Konami
constexpr int kVersion = 1;

struct Img { unsigned w = 0, h = 0; std::vector<float> x, y; };

// top = nivel 0 (BC1 o BC3). false = la normal esta sana (X en el alfa) o no es una normal
inline bool Decode(const uint8_t* top, unsigned w, unsigned h, bool bc3, Img& o) {
    const unsigned bs = bc3 ? 16 : 8, bw = w / 4, bh = h / 4;
    if (bc3) { size_t low = 0; for (size_t i = 0; i < (size_t)bw * bh; i++) if (std::min(top[i * bs], top[i * bs + 1]) < 250) low++; if (low * 50 > (size_t)bw * bh) return false; }
    o.w = w; o.h = h; o.x.resize((size_t)w * h); o.y.resize((size_t)w * h); double mx = 0, my = 0, mb = 0;
    for (unsigned by = 0; by < bh; by++) for (unsigned bx = 0; bx < bw; bx++) { uint8_t px[16][4]; bcmips::Decode(top + ((size_t)by * bw + bx) * bs, bc3, px);
        for (int i = 0; i < 16; i++) { const size_t at = (size_t)(by * 4 + i / 4) * w + bx * 4 + i % 4; o.x[at] = px[i][0]; o.y[at] = px[i][1]; mx += px[i][0]; my += px[i][1]; mb += px[i][2]; } }
    const double n = (double)w * h; mx /= n; my /= n; (void)mb;
    return std::fabs(mx - 127.0) < 24.0 && std::fabs(my - 127.0) < 24.0;   // una normal plana promedia 127; con otro promedio no se toca
}

inline void Blur(std::vector<float>& a, unsigned w, unsigned h, float s, std::vector<float>& t) {
    const int r = (int)(3.0f * s + 1.0f); float k[16]; float sum = 0; for (int i = 0; i <= r; i++) { k[i] = std::exp(-(float)(i * i) / (2.0f * s * s)); sum += i ? 2.0f * k[i] : k[i]; } for (int i = 0; i <= r; i++) k[i] /= sum;
    t.resize(a.size()); std::vector<float> line(w + 2 * r);
    for (unsigned y = 0; y < h; y++) { const float* p = &a[(size_t)y * w]; for (int i = 0; i < r; i++) { line[i] = p[0]; line[w + r + i] = p[w - 1]; } memcpy(&line[r], p, w * sizeof(float));
        float* d = &t[(size_t)y * w]; const float* c = &line[r]; for (unsigned x = 0; x < w; x++) d[x] = c[x] * k[0]; for (int i = 1; i <= r; i++) { const float q = k[i]; const float* l = c - i; const float* g = c + i; for (unsigned x = 0; x < w; x++) d[x] += q * (l[x] + g[x]); } }
    for (unsigned y = 0; y < h; y++) { float* d = &a[(size_t)y * w]; const float* c = &t[(size_t)y * w]; for (unsigned x = 0; x < w; x++) d[x] = c[x] * k[0];
        for (int i = 1; i <= r; i++) { const float q = k[i]; const float* u = &t[(size_t)std::max(0, (int)y - i) * w]; const float* v = &t[(size_t)std::min((int)h - 1, (int)y + i) * w]; for (unsigned x = 0; x < w; x++) d[x] += q * (u[x] + v[x]); } }
}
inline std::vector<float> Half(const std::vector<float>& a, unsigned w, unsigned h) { std::vector<float> o((size_t)(w / 2) * (h / 2)); for (unsigned y = 0; y < h / 2; y++) for (unsigned x = 0; x < w / 2; x++) { const float* p = &a[(size_t)y * 2 * w + x * 2]; o[(size_t)y * (w / 2) + x] = 0.25f * (p[0] + p[1] + p[w] + p[w + 1]); } return o; }
// grano fino en el centro de la textura (la cara), llevado a 1024 para que valga igual con texturas grandes
inline float Grain(std::vector<float> a, unsigned w, unsigned h) {
    while (w > 1024 && h > 1024) { a = Half(a, w, h); w /= 2; h /= 2; }
    std::vector<float> b = a, t; Blur(b, w, h, 2.0f, t); double s = 0, s2 = 0; size_t n = 0;
    for (unsigned y = h * 3 / 10; y < h * 7 / 10; y++) for (unsigned x = w * 3 / 10; x < w * 7 / 10; x++) { const float d = a[(size_t)y * w + x] - b[(size_t)y * w + x]; s += d; s2 += (double)d * d; n++; }
    return n ? (float)std::sqrt(std::max(0.0, s2 / n - (s / n) * (s / n))) : 0.0f; }

struct Info { float before[2] = {}, after[2] = {}, keep[2] = { 1, 1 }; };
// strength 0 = solo quita los escalones; 1 = ademas baja el grano hasta el de Konami; mas de 1 = todavia mas liso
inline void Fix(Img& im, float strength, Info* info) {
    std::vector<float> t;
    for (int c = 0; c < 2; c++) {
        std::vector<float>& a = c ? im.y : im.x; const std::vector<float> o = a; const float tol = c ? kTolY : kTolX; const float g0 = Grain(o, im.w, im.h);
        for (int it = 0; it < 12; it++) { Blur(a, im.w, im.h, kSoft, t); for (size_t i = 0; i < a.size(); i++) a[i] = std::min(std::max(a[i], o[i] - tol), o[i] + tol); }
        const float g1 = Grain(a, im.w, im.h), want = c ? kGrainY : kGrainX; const float fit = g1 > want ? want / g1 : 1.0f; float keep = 1.0f + (fit - 1.0f) * strength; keep = std::min(1.0f, std::max(strength > 1.0f ? 0.15f : 0.4f, keep));   // con piso: en caras muy marcadas (pelo pintado, barba) no borrar el relieve
        if (keep < 0.995f) { std::vector<float> b = a; Blur(b, im.w, im.h, kBase, t); for (size_t i = 0; i < a.size(); i++) a[i] = b[i] + (a[i] - b[i]) * keep; }
        if (info) { info->before[c] = g0; info->after[c] = Grain(a, im.w, im.h); info->keep[c] = keep; } }
}

inline void Bc4(const float p[16], uint8_t out[8]) {
    float lo = p[0], hi = p[0]; for (int i = 1; i < 16; i++) { lo = std::min(lo, p[i]); hi = std::max(hi, p[i]); }
    int e0 = (int)std::min(255.0f, std::ceil(hi)), e1 = (int)std::max(0.0f, std::floor(lo)); if (e0 <= e1) { if (e0 < 255) e0 = e1 + 1; else e1 = e0 - 1; }
    out[0] = (uint8_t)e0; out[1] = (uint8_t)e1; uint64_t bits = 0; const float s = 7.0f / (float)(e0 - e1);
    for (int i = 0; i < 16; i++) { const int q = std::min(7, std::max(0, (int)((p[i] - (float)e1) * s + 0.5f))); const int ix = q == 7 ? 0 : q == 0 ? 1 : 8 - q; bits |= (uint64_t)ix << (3 * i); }
    memcpy(out + 2, &bits, 6); }
inline std::vector<std::vector<uint8_t>> EncodeBC5(Img im) {   // todos los niveles
    std::vector<std::vector<uint8_t>> out;
    for (;;) { std::vector<uint8_t> lv(bcmips::LevelBytes(im.w, im.h, true)); size_t at = 0;
        for (unsigned y = 0; y < im.h; y += 4) for (unsigned x = 0; x < im.w; x += 4, at += 16) { float a[16], b[16];
            for (unsigned j = 0; j < 4; j++) for (unsigned i = 0; i < 4; i++) { const size_t k = (size_t)std::min(y + j, im.h - 1) * im.w + std::min(x + i, im.w - 1); a[j * 4 + i] = im.x[k]; b[j * 4 + i] = im.y[k]; }
            Bc4(a, &lv[at]); Bc4(b, &lv[at + 8]); }
        out.push_back(std::move(lv)); if (im.w <= 1 || im.h <= 1) break;
        im.x = Half(im.x, im.w, im.h); im.y = Half(im.y, im.w, im.h); im.w /= 2; im.h /= 2; }
    return out;
}

// archivo DDS (cabecera DX10); tag queda en los campos reservados para saber con que ajuste se hizo
inline std::vector<uint8_t> MakeDds(const std::vector<std::vector<uint8_t>>& lv, unsigned w, unsigned h, uint32_t dxgi, uint32_t tag) {
    uint32_t q[37] = {}; q[0] = 0x20534444; q[1] = 124; q[2] = 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x80000; q[3] = h; q[4] = w; q[5] = (uint32_t)lv[0].size(); q[7] = (uint32_t)lv.size();
    q[8] = 0x31584650; q[9] = tag; q[19] = 32; q[20] = 4; q[21] = 0x30315844; q[27] = 0x401008; q[32] = dxgi; q[33] = 3; q[35] = 1;
    size_t n = sizeof q; for (auto& l : lv) n += l.size(); std::vector<uint8_t> o(n); memcpy(o.data(), q, sizeof q); size_t at = sizeof q; for (auto& l : lv) { memcpy(&o[at], l.data(), l.size()); at += l.size(); } return o; }
inline bool DdsTag(const std::vector<uint8_t>& d, uint32_t tag) { uint32_t q[10]; if (d.size() < 148) return false; memcpy(q, d.data(), sizeof q); return q[0] == 0x20534444 && q[8] == 0x31584650 && q[9] == tag; }

}  // namespace caranormal
