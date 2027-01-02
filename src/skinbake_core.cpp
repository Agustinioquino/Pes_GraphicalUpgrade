// PES21 FX (14/12 tc7k1c) horneado de grosor y curvatura de una cara (ver skinbake_core.h). Sin D3D ni Windows.
#include "skinbake_core.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include <unordered_map>

namespace fx { namespace skinbake {
namespace {

struct V3 { float x, y, z; };
inline V3 operator-(V3 a, V3 b) { return { a.x - b.x, a.y - b.y, a.z - b.z }; }
inline V3 operator+(V3 a, V3 b) { return { a.x + b.x, a.y + b.y, a.z + b.z }; }
inline V3 operator*(V3 a, float s) { return { a.x * s, a.y * s, a.z * s }; }
inline float Dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline V3 Cross(V3 a, V3 b) { return { a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x }; }
inline float Len(V3 a) { return std::sqrt(Dot(a, a)); }
inline V3 Norm(V3 a) { const float l = Len(a); return l > 1e-20f ? a * (1.0f / l) : V3{ 0, 0, 0 }; }
inline float Comp(const V3& a, int k) { return k == 0 ? a.x : (k == 1 ? a.y : a.z); }

// BVH de triangulos (corte por la mediana del eje mas largo de los centros; hojas de hasta 4): primer choque de un rayo
struct Bvh {
    struct Node { float lo[3], hi[3]; int left = 0, first = 0, count = 0; };   // hoja si count > 0
    std::vector<Node> nodes; std::vector<int> idx; std::vector<V3> cen;
    const std::vector<V3>* P = nullptr; const std::vector<uint32_t>* T = nullptr;

    void Bounds(int first, int count, float lo[3], float hi[3]) const {
        for (int k = 0; k < 3; k++) { lo[k] = 1e30f; hi[k] = -1e30f; }
        for (int i = first; i < first + count; i++) {
            const int t = idx[i];
            for (int c = 0; c < 3; c++) {
                const V3& p = (*P)[(*T)[(size_t)t * 3 + c]];
                for (int k = 0; k < 3; k++) { lo[k] = (std::min)(lo[k], Comp(p, k)); hi[k] = (std::max)(hi[k], Comp(p, k)); }
            }
        }
    }
    void Rec(int ni, int first, int count, int depth) {
        Node n; Bounds(first, count, n.lo, n.hi); n.first = first; n.count = count;
        if (count <= 4 || depth >= 48) { nodes[ni] = n; return; }
        float clo[3] = { 1e30f, 1e30f, 1e30f }, chi[3] = { -1e30f, -1e30f, -1e30f };
        for (int i = first; i < first + count; i++) for (int k = 0; k < 3; k++) { clo[k] = (std::min)(clo[k], Comp(cen[idx[i]], k)); chi[k] = (std::max)(chi[k], Comp(cen[idx[i]], k)); }
        int ax = 0; for (int k = 1; k < 3; k++) if (chi[k] - clo[k] > chi[ax] - clo[ax]) ax = k;
        if (chi[ax] - clo[ax] < 1e-9f) { nodes[ni] = n; return; }
        const int mid = first + count / 2;
        std::nth_element(idx.begin() + first, idx.begin() + mid, idx.begin() + first + count, [&](int a, int b) { return Comp(cen[a], ax) < Comp(cen[b], ax); });
        const int left = (int)nodes.size(); nodes.push_back(Node()); nodes.push_back(Node());
        n.count = 0; n.left = left; nodes[ni] = n;
        Rec(left, first, mid - first, depth + 1);
        Rec(left + 1, mid, first + count - mid, depth + 1);
    }
    void Build(const std::vector<V3>& p, const std::vector<uint32_t>& t) {
        P = &p; T = &t; const int nt = (int)(t.size() / 3);
        idx.resize(nt); cen.resize(nt);
        for (int i = 0; i < nt; i++) { idx[i] = i; cen[i] = (p[t[(size_t)i * 3]] + p[t[(size_t)i * 3 + 1]] + p[t[(size_t)i * 3 + 2]]) * (1.0f / 3.0f); }
        nodes.clear(); nodes.reserve((size_t)nt * 2 + 1); nodes.push_back(Node());
        if (nt) Rec(0, 0, nt, 0);
    }
    static bool Box(const Node& n, const V3& o, const V3& inv, float tmax) {
        float t0 = 0.0f, t1 = tmax;
        for (int k = 0; k < 3; k++) {
            float a = (n.lo[k] - Comp(o, k)) * Comp(inv, k), b = (n.hi[k] - Comp(o, k)) * Comp(inv, k);
            if (a > b) std::swap(a, b);
            t0 = (std::max)(t0, a); t1 = (std::min)(t1, b);
            if (t0 > t1) return false;
        }
        return true;
    }
    // distancia al primer triangulo (cualquier lado), o tmax si no choca
    float Hit(const V3& o, const V3& d, float tmax) const {
        if (nodes.empty() || idx.empty()) return tmax;
        auto sinv = [](float x) { return 1.0f / (std::fabs(x) > 1e-12f ? x : (x < 0 ? -1e-12f : 1e-12f)); };
        const V3 inv = { sinv(d.x), sinv(d.y), sinv(d.z) };
        int st[96]; int sp = 0; st[sp++] = 0; float best = tmax;
        while (sp) {
            const Node& n = nodes[st[--sp]];
            if (!Box(n, o, inv, best)) continue;
            if (n.count) {
                for (int i = n.first; i < n.first + n.count; i++) {
                    const int t = idx[i];
                    const V3& a = (*P)[(*T)[(size_t)t * 3]]; const V3& b = (*P)[(*T)[(size_t)t * 3 + 1]]; const V3& c = (*P)[(*T)[(size_t)t * 3 + 2]];
                    const V3 e1 = b - a, e2 = c - a, p = Cross(d, e2); const float det = Dot(e1, p);
                    if (std::fabs(det) < 1e-18f) continue;
                    const float id = 1.0f / det; const V3 s = o - a; const float u = Dot(s, p) * id;
                    if (u < 0.0f || u > 1.0f) continue;
                    const V3 q = Cross(s, e1); const float v = Dot(d, q) * id;
                    if (v < 0.0f || u + v > 1.0f) continue;
                    const float tt = Dot(e2, q) * id;
                    if (tt > 1e-5f && tt < best) best = tt;
                }
            } else if (sp + 2 <= 96) { st[sp++] = n.left + 1; st[sp++] = n.left; }
        }
        return best;
    }
};

float Pct(std::vector<float> v, float p) {
    if (v.empty()) return 0.0f;
    const size_t k = (size_t)std::lround(p * (float)(v.size() - 1));
    std::nth_element(v.begin(), v.begin() + k, v.end()); return v[k];
}

}   // namespace

bool Bake(const Mesh& m, int res, int nray, std::vector<uint8_t>& rgba, Stats* st) {
    const auto t0 = std::chrono::steady_clock::now();
    Stats S;
    const size_t nv = m.P.size() / 3, nt = m.T.size() / 3;
    S.verts = (int)nv; S.tris = (int)nt;
    if (!nv || !nt || m.UV.size() < nv * 2 || res < 16 || nray < 4) { if (st) *st = S; return false; }
    const bool hasN = m.N.size() >= nv * 3;

    // 1) soldar posiciones iguales (costuras de UV / de normales): la topologia y los rayos van sobre la malla soldada.
    //    Coordenadas relativas al centro (precision de float en triangulos de 1 mm a 1.7 m del origen)
    double cx = 0, cy = 0, cz = 0; for (size_t v = 0; v < nv; v++) { cx += m.P[v * 3]; cy += m.P[v * 3 + 1]; cz += m.P[v * 3 + 2]; }
    cx /= (double)nv; cy /= (double)nv; cz /= (double)nv;
    std::vector<uint32_t> wid(nv); std::vector<V3> W; W.reserve(nv);
    {
        std::unordered_map<uint64_t, uint32_t> map; map.reserve(nv * 2);
        const double q = 2e-5;   // 0.02 mm
        for (size_t v = 0; v < nv; v++) {
            const long long kx = std::llround(m.P[v * 3] / q), ky = std::llround(m.P[v * 3 + 1] / q), kz = std::llround(m.P[v * 3 + 2] / q);
            const uint64_t key = ((uint64_t)kx & 0x1FFFFFull) | (((uint64_t)ky & 0x1FFFFFull) << 21) | (((uint64_t)kz & 0x1FFFFFull) << 42);
            auto it = map.find(key);
            if (it != map.end()) { wid[v] = it->second; continue; }
            const uint32_t w = (uint32_t)W.size(); map.emplace(key, w); wid[v] = w;
            W.push_back({ (float)(m.P[v * 3] - cx), (float)(m.P[v * 3 + 1] - cy), (float)(m.P[v * 3 + 2] - cz) });
        }
    }
    const size_t nw = W.size(); S.welded = (int)nw;
    std::vector<uint32_t> TW(nt * 3); for (size_t i = 0; i < nt * 3; i++) TW[i] = m.T[i] < nv ? wid[m.T[i]] : 0;

    // 2) normales por vertice soldado (promedio por area). Cada pieza se orienta sola: con las normales del modelo si las hay (las de
    //    la malla del juego apuntan afuera), si no hacia afuera del centro de la malla
    std::vector<V3> NW(nw, V3{ 0, 0, 0 }); std::vector<V3> NM; if (hasN) { NM.assign(nw, V3{ 0, 0, 0 }); for (size_t v = 0; v < nv; v++) NM[wid[v]] = NM[wid[v]] + V3{ m.N[v * 3], m.N[v * 3 + 1], m.N[v * 3 + 2] }; }
    {
        std::vector<uint32_t> starts = m.pieceTri; if (starts.empty() || starts[0] != 0) starts.insert(starts.begin(), 0u);
        starts.push_back((uint32_t)nt);
        for (size_t p = 0; p + 1 < starts.size(); p++) {
            const size_t a0 = (std::min)((size_t)starts[p], nt), a1 = (std::min)((size_t)starts[p + 1], nt);
            double vote = 0;
            for (size_t t = a0; t < a1; t++) {
                const V3 &a = W[TW[t * 3]], &b = W[TW[t * 3 + 1]], &c = W[TW[t * 3 + 2]]; const V3 fn = Cross(b - a, c - a);
                if (hasN) vote += Dot(Norm(fn), Norm(NM[TW[t * 3]] + NM[TW[t * 3 + 1]] + NM[TW[t * 3 + 2]]));
                else vote += Dot(Norm(fn), Norm((a + b + c) * (1.0f / 3.0f)));
            }
            const float sg = vote < 0 ? -1.0f : 1.0f; if (vote < 0) S.flipped++;
            for (size_t t = a0; t < a1; t++) {
                const V3 &a = W[TW[t * 3]], &b = W[TW[t * 3 + 1]], &c = W[TW[t * 3 + 2]]; const V3 fn = Cross(b - a, c - a) * sg;
                for (int k = 0; k < 3; k++) NW[TW[t * 3 + k]] = NW[TW[t * 3 + k]] + fn;
            }
        }
        for (size_t w = 0; w < nw; w++) { NW[w] = Norm(NW[w]); if (Dot(NW[w], NW[w]) < 0.5f && hasN) NW[w] = Norm(NM[w]); }
    }

    // 3) curvatura media con signo por vertice soldado: promedio en el anillo de (n_j - n_i).(p_j - p_i) / |p_j - p_i|^2 (esfera de
    //    radio r = 1/r, convexo > 0), suavizada 3 veces con los vecinos (como la bola de 6 mm del horneado de la plantilla)
    std::vector<float> H(nw, 0.0f);
    {
        std::vector<uint32_t> cnt(nw + 1, 0);
        for (size_t t = 0; t < nt; t++) for (int k = 0; k < 3; k++) { cnt[TW[t * 3 + k]] += 2; }
        std::vector<uint32_t> off(nw + 1, 0); for (size_t w = 0; w < nw; w++) off[w + 1] = off[w] + cnt[w];
        std::vector<uint32_t> nb(off[nw]); std::vector<uint32_t> fill(off.begin(), off.end() - 1);
        for (size_t t = 0; t < nt; t++) for (int k = 0; k < 3; k++) {
            const uint32_t a = TW[t * 3 + k], b = TW[t * 3 + (k + 1) % 3], c = TW[t * 3 + (k + 2) % 3];
            nb[fill[a]++] = b; nb[fill[a]++] = c;
        }
        for (size_t w = 0; w < nw; w++) {   // vecinos sin repetir
            std::sort(nb.begin() + off[w], nb.begin() + off[w + 1]);
            const auto e = std::unique(nb.begin() + off[w], nb.begin() + off[w + 1]);
            cnt[w] = (uint32_t)(e - (nb.begin() + off[w]));
        }
        for (size_t w = 0; w < nw; w++) {
            double s = 0; int n = 0;
            for (uint32_t i = off[w]; i < off[w] + cnt[w]; i++) {
                const uint32_t j = nb[i]; if (j == w) continue;
                const V3 dp = W[j] - W[w]; const float l2 = Dot(dp, dp); if (l2 < 1e-12f) continue;
                s += Dot(NW[j] - NW[w], dp) / l2; n++;
            }
            H[w] = n ? (float)(s / n) : 0.0f;
        }
        std::vector<float> H2(nw);
        for (int it = 0; it < 3; it++) {
            for (size_t w = 0; w < nw; w++) {
                double s = H[w]; int n = 1;
                for (uint32_t i = off[w]; i < off[w] + cnt[w]; i++) if (nb[i] != w) { s += H[nb[i]]; n++; }
                H2[w] = (float)(s / n);
            }
            H.swap(H2);
        }
    }

    // 4) grosor local por vertice soldado
    std::vector<float> TH(nw, kTMax);
    {
        Bvh bvh; bvh.Build(W, TW);
        std::vector<V3> loc(nray);
        for (int k = 0; k < nray; k++) {
            const float kk = (float)k + 0.5f, r = std::sqrt(kk / (float)nray) * 0.92f, ph = kk * 2.399963f;
            loc[k] = { r * std::cos(ph), r * std::sin(ph), std::sqrt((std::max)(1.0f - r * r, 0.0f)) };
        }
        const float floorE = std::exp(-kTMax / kLRef);
        for (size_t w = 0; w < nw; w++) {
            const V3 n = NW[w]; if (Dot(n, n) < 0.5f) continue;
            const V3 h = std::fabs(n.x) < 0.9f ? V3{ 1, 0, 0 } : V3{ 0, 1, 0 };
            const V3 t1 = Norm(Cross(n, h)), t2 = Cross(n, t1);
            const V3 o = W[w] - n * 0.0002f;
            double acc = 0;
            for (int k = 0; k < nray; k++) {
                const V3 d = t1 * loc[k].x + t2 * loc[k].y - n * loc[k].z;
                const float dist = (std::min)(bvh.Hit(o, d, kTMax), kTMax);
                acc += std::exp(-dist / kLRef);
            }
            S.rays += nray;
            TH[w] = -kLRef * std::log((std::max)((float)(acc / nray), floorE));
        }
    }

    // 5) pintar en las UV (centro de cada texel dentro del triangulo; si dos triangulos caen en el mismo texel, promedio)
    const size_t np = (size_t)res * res;
    std::vector<float> sT(np, 0.0f), sC(np, 0.0f), sN(np, 0.0f);
    for (size_t t = 0; t < nt; t++) {
        const uint32_t i0 = m.T[t * 3], i1 = m.T[t * 3 + 1], i2 = m.T[t * 3 + 2]; if (i0 >= nv || i1 >= nv || i2 >= nv) continue;
        const float ax = m.UV[i0 * 2] * res, ay = m.UV[i0 * 2 + 1] * res, bx = m.UV[i1 * 2] * res, by = m.UV[i1 * 2 + 1] * res, qx = m.UV[i2 * 2] * res, qy = m.UV[i2 * 2 + 1] * res;
        if (!(std::isfinite(ax) && std::isfinite(ay) && std::isfinite(bx) && std::isfinite(by) && std::isfinite(qx) && std::isfinite(qy))) continue;
        const float d = (by - qy) * (ax - qx) + (qx - bx) * (ay - qy); if (std::fabs(d) < 1e-9f) continue;
        int x0 = (int)std::floor((std::min)({ ax, bx, qx })), x1 = (int)std::ceil((std::max)({ ax, bx, qx }));
        int y0 = (int)std::floor((std::min)({ ay, by, qy })), y1 = (int)std::ceil((std::max)({ ay, by, qy }));
        x0 = (std::max)(x0, 0); y0 = (std::max)(y0, 0); x1 = (std::min)(x1, res - 1); y1 = (std::min)(y1, res - 1);
        if (x1 < x0 || y1 < y0 || (x1 - x0) > res / 2 || (y1 - y0) > res / 2) continue;   // triangulos que cruzan media textura = UV rota
        const float t0v = TH[wid[i0]], t1v = TH[wid[i1]], t2v = TH[wid[i2]], c0 = H[wid[i0]], c1 = H[wid[i1]], c2 = H[wid[i2]];
        for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) {
            const float px = x + 0.5f, py = y + 0.5f;
            const float l0 = ((by - qy) * (px - qx) + (qx - bx) * (py - qy)) / d, l1 = ((qy - ay) * (px - qx) + (ax - qx) * (py - qy)) / d, l2 = 1.0f - l0 - l1;
            if (l0 < -1e-4f || l1 < -1e-4f || l2 < -1e-4f) continue;
            const size_t k = (size_t)y * res + x;
            sT[k] += l0 * t0v + l1 * t1v + l2 * t2v; sC[k] += l0 * c0 + l1 * c1 + l2 * c2; sN[k] += 1.0f;
        }
    }
    std::vector<uint8_t> msk(np, 0); std::vector<float> fT(np, 0.0f), fC(np, 0.0f);
    for (size_t k = 0; k < np; k++) if (sN[k] > 0) { msk[k] = 1; fT[k] = sT[k] / sN[k]; fC[k] = sC[k] / sN[k]; S.texels++; }
    if (!S.texels) { if (st) *st = S; return false; }

    // 6) suavizado 3x3 solo con texeles con dato y borde corrido 6 texeles (costuras de UV con filtro bilineal)
    auto blur = [&](std::vector<float>& f) {
        std::vector<float> o(f);
        for (int y = 0; y < res; y++) for (int x = 0; x < res; x++) {
            const size_t k = (size_t)y * res + x; if (!msk[k]) continue;
            float s = 0, w = 0;
            for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) {
                const int xx = x + dx, yy = y + dy; if (xx < 0 || yy < 0 || xx >= res || yy >= res) continue;
                const size_t kk = (size_t)yy * res + xx; if (!msk[kk]) continue;
                const float ww = (dx ? 1.0f : 2.0f) * (dy ? 1.0f : 2.0f); s += ww * f[kk]; w += ww;
            }
            o[k] = s / w;
        }
        f.swap(o);
    };
    blur(fT); blur(fC);
    std::vector<uint8_t> mk(msk);
    for (int it = 0; it < 6; it++) {
        std::vector<uint8_t> m2(mk); std::vector<float> T2(fT), C2(fC);
        for (int y = 0; y < res; y++) for (int x = 0; x < res; x++) {
            const size_t k = (size_t)y * res + x; if (mk[k]) continue;
            float s1 = 0, s2 = 0; int n = 0;
            const int ox[4] = { 1, -1, 0, 0 }, oy[4] = { 0, 0, 1, -1 };
            for (int j = 0; j < 4; j++) {
                const int xx = x + ox[j], yy = y + oy[j]; if (xx < 0 || yy < 0 || xx >= res || yy >= res) continue;
                const size_t kk = (size_t)yy * res + xx; if (!mk[kk]) continue;
                s1 += fT[kk]; s2 += fC[kk]; n++;
            }
            if (n) { T2[k] = s1 / n; C2[k] = s2 / n; m2[k] = 1; }
        }
        mk.swap(m2); fT.swap(T2); fC.swap(C2);
    }

    // 7) RGBA8
    rgba.assign(np * 4, 0);
    for (size_t k = 0; k < np; k++) {
        if (!mk[k]) { rgba[k * 4 + 1] = 128; continue; }
        const float R = std::sqrt((std::min)((std::max)(fT[k] / kTMax, 0.0f), 1.0f));
        const float G = (std::min)((std::max)(0.5f + 0.5f * fC[k] / kCurvMax, 0.0f), 1.0f);
        const float B = (std::min)((std::max)(-fC[k] / 60.0f, 0.0f), 1.0f);
        rgba[k * 4] = (uint8_t)(R * 255.0f + 0.5f); rgba[k * 4 + 1] = (uint8_t)(G * 255.0f + 0.5f); rgba[k * 4 + 2] = (uint8_t)(B * 255.0f + 0.5f); rgba[k * 4 + 3] = 255;
    }
    S.thickP5 = Pct(TH, 0.05f) * 1000.0f; S.thickP50 = Pct(TH, 0.5f) * 1000.0f; S.thickP95 = Pct(TH, 0.95f) * 1000.0f;
    S.curvP5 = Pct(H, 0.05f); S.curvP50 = Pct(H, 0.5f); S.curvP95 = Pct(H, 0.95f);
    S.ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
    if (st) *st = S;
    return true;
}

}}   // namespace fx::skinbake
