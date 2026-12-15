// PES21 FX (14/12 tc7k1c) GROSOR Y CURVATURA HORNEADOS POR CARA, EN EL JUEGO. Agustin: "mejora esos mapas para que funcionen con
// todas las faces y de mejor manera" + "que el resultado sea preciso distintivo, con grosor real, unos mapas bien hechos".
// El mapa generico (textures\pes_skin_thick.dds) sale de la plantilla de Konami: en una cara con otra malla (Dream Patch, caras
// convertidas, 111009...) las orejas, la nariz y los labios no caen en el mismo lugar y el grosor no es el de esa cara. Aca cada cara
// se hornea con SU malla: expr.cpp ya lee de la GPU las mallas de la piel de la cara (posicion de reposo, normales, indices) y ahora
// tambien las UV; cada pieza se guarda (SkinBakeAddPiece). En el G-buffer, cada dibujo de la piel (skinthk.cpp) avisa que malla es,
// con que textura de la cara y con que buffer de indices (SkinBakeForDraw): las mallas dibujadas en el mismo cuadro con la misma
// textura y el mismo buffer son la misma cabeza (el LOD cambia el conjunto y se hornea aparte). Cuando el conjunto queda quieto
// ~10 cuadros, un hilo aparte (prioridad baja) hornea con skinbake_core.cpp (rayos por vertice entre TODAS las piezas de esa cabeza:
// ~130 ms por cara) un mapa de 256 x 256 en las UV que usa el PS de la repeticion (5ce3: TEXCOORD0; ce188: TEXCOORD1 = .zw) y desde
// el cuadro siguiente esa cara usa su mapa en vez del generico. Hasta entonces, o si algo falla, sigue el generico.
// Fila 642.w = 1: apagado (solo el mapa generico).
#include "core.h"
#include "skinbake_core.h"
#include <d3d11.h>
#include <algorithm>
#include <condition_variable>
#include <deque>
#include <memory>
#include <mutex>
#include <thread>

namespace fx {
namespace {

constexpr int kRes = 256, kRays = 64;
constexpr size_t kPieceCap = 96u << 20;   // tope de memoria de las piezas guardadas
constexpr size_t kGroupCap = 96;          // mapas por cara en memoria (256 KB cada uno)

struct Piece { int id = 0; std::vector<float> P, N, UV0, UV1; std::vector<uint32_t> T; size_t bytes = 0; };
struct Group {
    uint64_t sig = 0; std::vector<int> ids; bool uv1 = false;
    int state = 0;   // 0 en cola, 1 listo para subir, 2 listo (srv), 3 fallo
    ID3D11Texture2D* tex = nullptr; ID3D11ShaderResourceView* srv = nullptr;
    UINT lastUse = 0; skinbake::Stats st; std::vector<uint8_t> rgba; int nPieces = 0;
};
struct KeyState { std::vector<int> ids; uint64_t pend = 0, cur = 0; int stable = 0; bool uv1 = false; UINT lastFrame = 0; };
struct Job { Group* g = nullptr; std::vector<std::shared_ptr<const Piece>> pieces; bool uv1 = false; };

std::mutex s_mx;
std::unordered_map<int, std::shared_ptr<const Piece>> s_pieces; size_t s_pieceBytes = 0; bool s_capLogged = false;
std::unordered_map<uint64_t, Group*> s_groups;
std::unordered_map<uint64_t, KeyState> s_keys;
std::vector<Group*> s_upload;
struct Ret { IUnknown* o; UINT frame; }; std::vector<Ret> s_ret;
UINT s_frame = 0;
std::atomic<int> s_drawFace{0}, s_drawGen{0}, s_baked{0}, s_failed{0};
double s_logT = 0; int s_bakeLogs = 0;

std::mutex s_qmx; std::condition_variable s_qcv; std::deque<Job> s_jobs; bool s_thrOn = false;

uint64_t Fnv1(uint64_t h, uint64_t v) { for (int i = 0; i < 8; i++) { h ^= (v >> (8 * i)) & 255; h *= 0x100000001b3ULL; } return h; }

void Worker() {
    SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_BELOW_NORMAL);
    for (;;) {
        Job j;
        { std::unique_lock<std::mutex> lk(s_qmx); s_qcv.wait(lk, [] { return !s_jobs.empty(); }); j = std::move(s_jobs.front()); s_jobs.pop_front(); }
        skinbake::Mesh m; size_t base = 0;
        for (const auto& p : j.pieces) {
            const size_t nv = p->P.size() / 3;
            const std::vector<float>& uv = (j.uv1 && p->UV1.size() == nv * 2) ? p->UV1 : p->UV0;
            if (uv.size() != nv * 2 || !nv) continue;
            m.pieceTri.push_back((uint32_t)(m.T.size() / 3));
            m.P.insert(m.P.end(), p->P.begin(), p->P.end());
            m.UV.insert(m.UV.end(), uv.begin(), uv.end());
            if (p->N.size() == nv * 3) m.N.insert(m.N.end(), p->N.begin(), p->N.end()); else m.N.insert(m.N.end(), nv * 3, 0.0f);
            for (uint32_t t : p->T) m.T.push_back((uint32_t)(t + base));
            base += nv;
        }
        std::vector<uint8_t> rgba; skinbake::Stats st;
        bool ok = false;
        try { ok = !m.T.empty() && skinbake::Bake(m, kRes, kRays, rgba, &st); } catch (...) { ok = false; }
        std::lock_guard<std::mutex> lk(s_mx);
        j.g->st = st; j.g->nPieces = (int)j.pieces.size();
        if (ok) { j.g->rgba = std::move(rgba); j.g->state = 1; s_upload.push_back(j.g); }
        else { j.g->state = 3; s_failed++; }
    }
}

void Enqueue(Group* g, std::vector<std::shared_ptr<const Piece>>&& pieces) {   // con s_mx tomado
    {
        std::lock_guard<std::mutex> lk(s_qmx);
        Job j; j.g = g; j.pieces = std::move(pieces); j.uv1 = g->uv1; s_jobs.push_back(std::move(j));
        if (!s_thrOn) { s_thrOn = true; std::thread(Worker).detach(); }
    }
    s_qcv.notify_one();
}

void RetireLater(IUnknown* o) { if (o) s_ret.push_back({ o, s_frame }); }

}   // namespace

bool SkinBakeOn() { return g_cfg.live[642][0] < 0.5f && g_cfg.live[642][3] < 0.5f; }

void SkinBakeAddPiece(int id, const float* ps, UINT nv, const uint32_t* tri, size_t nIdx, UINT vmin, const float* uv0, const float* uv1, const float* nrm) {
    if (id <= 0 || !ps || !nv || !tri || nIdx < 3 || !uv0) return;
    auto p = std::make_shared<Piece>(); p->id = id;
    p->P.assign(ps, ps + (size_t)nv * 3);
    p->UV0.assign(uv0, uv0 + (size_t)nv * 2);
    if (uv1) p->UV1.assign(uv1, uv1 + (size_t)nv * 2);
    if (nrm) p->N.assign(nrm, nrm + (size_t)nv * 3);
    p->T.reserve(nIdx - nIdx % 3);
    for (size_t i = 0; i + 2 < nIdx; i += 3) {
        const uint32_t a = tri[i] - vmin, b = tri[i + 1] - vmin, c = tri[i + 2] - vmin;
        if (tri[i] < vmin || tri[i + 1] < vmin || tri[i + 2] < vmin || a >= nv || b >= nv || c >= nv || a == b || b == c || a == c) continue;
        p->T.push_back(a); p->T.push_back(b); p->T.push_back(c);
    }
    if (p->T.empty()) return;
    p->bytes = (p->P.size() + p->UV0.size() + p->UV1.size() + p->N.size() + p->T.size()) * 4;
    std::lock_guard<std::mutex> lk(s_mx);
    auto it = s_pieces.find(id);
    if (it != s_pieces.end()) { s_pieceBytes -= it->second->bytes; s_pieces.erase(it); }
    if (s_pieceBytes + p->bytes > kPieceCap) {
        if (!s_capLogged) { s_capLogged = true; Log("piel, grosor por cara: tope de %u MB de mallas guardadas: las caras nuevas usan el mapa generico", (unsigned)(kPieceCap >> 20)); }
        return;
    }
    s_pieceBytes += p->bytes; s_pieces[id] = std::move(p);
}

void SkinBakeForget(int id) {
    std::lock_guard<std::mutex> lk(s_mx);
    auto it = s_pieces.find(id);
    if (it != s_pieces.end()) { s_pieceBytes -= it->second->bytes; s_pieces.erase(it); }
}

ID3D11ShaderResourceView* SkinBakeForDraw(int meshId, const void* tex, const void* ib, bool uv1) {
    if (meshId <= 0 || !SkinBakeOn()) { s_drawGen++; return nullptr; }
    const uint64_t key = Fnv1(Fnv1(Fnv1(0xcbf29ce484222325ULL, (uint64_t)(uintptr_t)tex), (uint64_t)(uintptr_t)ib), uv1 ? 1 : 0);
    std::lock_guard<std::mutex> lk(s_mx);
    KeyState& k = s_keys[key];
    if (k.lastFrame != s_frame) { k.lastFrame = s_frame; k.ids.clear(); }
    if (std::find(k.ids.begin(), k.ids.end(), meshId) == k.ids.end() && k.ids.size() < 64) k.ids.push_back(meshId);
    k.uv1 = uv1;
    if (k.cur) {
        auto it = s_groups.find(k.cur);
        if (it != s_groups.end() && it->second->state == 2 && it->second->srv && std::find(it->second->ids.begin(), it->second->ids.end(), meshId) != it->second->ids.end()) {
            it->second->lastUse = s_frame; s_drawFace++; return it->second->srv;
        }
    }
    s_drawGen++; return nullptr;
}

void SkinBakePresent() {
    std::lock_guard<std::mutex> lk(s_mx);
    // 1) conjuntos de mallas de cada cabeza dibujados en este cuadro
    for (auto it = s_keys.begin(); it != s_keys.end();) {
        KeyState& k = it->second;
        if (s_frame - k.lastFrame > 3600) { it = s_keys.erase(it); continue; }
        if (k.lastFrame == s_frame && !k.ids.empty()) {
            std::vector<int> ids = k.ids; std::sort(ids.begin(), ids.end());
            uint64_t sig = Fnv1(0x9e3779b97f4a7c15ULL, k.uv1 ? 1 : 0); for (int id : ids) sig = Fnv1(sig, (uint64_t)(uint32_t)id);
            if (sig != k.pend) { k.pend = sig; k.stable = 0; }
            else if (k.cur != sig && ++k.stable >= 10) {
                auto g = s_groups.find(sig);
                if (g != s_groups.end()) k.cur = sig;   // ya horneado antes (otro LOD que vuelve)
                else {
                    std::vector<std::shared_ptr<const Piece>> pcs; std::vector<int> have;
                    for (int id : ids) { auto p = s_pieces.find(id); if (p != s_pieces.end()) { pcs.push_back(p->second); have.push_back(id); } }
                    // todas las piezas leidas, o 2 s esperando las que faltan (mallas que expr no guarda): se hornea con las que hay
                    if (!pcs.empty() && (pcs.size() == ids.size() || k.stable >= 120)) {
                        Group* gr = new Group(); gr->sig = sig; gr->ids = have; gr->uv1 = k.uv1; gr->lastUse = s_frame;
                        s_groups[sig] = gr; k.cur = sig;
                        Enqueue(gr, std::move(pcs));
                    }
                }
            }
        }
        ++it;
    }
    // 2) mapas horneados: a la GPU (en el hilo del juego)
    for (Group* g : s_upload) {
        if (g->state != 1 || !g_dev.dev) continue;
        D3D11_TEXTURE2D_DESC td{}; td.Width = kRes; td.Height = kRes; td.MipLevels = 1; td.ArraySize = 1; td.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        td.SampleDesc.Count = 1; td.Usage = D3D11_USAGE_IMMUTABLE; td.BindFlags = D3D11_BIND_SHADER_RESOURCE;
        D3D11_SUBRESOURCE_DATA sd{}; sd.pSysMem = g->rgba.data(); sd.SysMemPitch = kRes * 4;
        if (SUCCEEDED(g_dev.dev->CreateTexture2D(&td, &sd, &g->tex)) && SUCCEEDED(g_dev.dev->CreateShaderResourceView(g->tex, nullptr, &g->srv))) { g->state = 2; s_baked++; }
        else { if (g->tex) g->tex->Release(); g->tex = nullptr; g->srv = nullptr; g->state = 3; s_failed++; }
        g->rgba.clear(); g->rgba.shrink_to_fit();
        if (s_bakeLogs < 80) {
            s_bakeLogs++;
            char ids[160]; int n = 0; for (size_t i = 0; i < g->ids.size() && n < (int)sizeof ids - 12; i++) n += snprintf(ids + n, sizeof ids - n, "%s%d", i ? "," : "", g->ids[i]);
            Log("piel, grosor por cara: %s (mallas %s, %d piezas, UV %d): %d vertices (%d soldados), %d triangulos, %d texeles; grosor mm p5/50/95 %.1f %.1f %.1f, curvatura 1/m p5/50/95 %.0f %.0f %.0f; %.0f ms",
                g->state == 2 ? "horneada" : "NO se pudo subir", ids, g->nPieces, g->uv1 ? 1 : 0, g->st.verts, g->st.welded, g->st.tris, g->st.texels,
                g->st.thickP5, g->st.thickP50, g->st.thickP95, g->st.curvP5, g->st.curvP50, g->st.curvP95, g->st.ms);
        }
    }
    s_upload.clear();
    // 3) tope de mapas: los que hace mas tiempo que no se usan (y no son los actuales de nadie) se sueltan 300 cuadros despues
    if (s_groups.size() > kGroupCap) {
        std::vector<std::pair<UINT, uint64_t>> old;
        for (auto& kv : s_groups) {
            bool cur = false; for (auto& ks : s_keys) if (ks.second.cur == kv.first) { cur = true; break; }
            if (!cur && kv.second->state >= 2) old.push_back({ kv.second->lastUse, kv.first });
        }
        std::sort(old.begin(), old.end());
        for (size_t i = 0; i < old.size() && s_groups.size() > kGroupCap; i++) {
            Group* g = s_groups[old[i].second]; RetireLater(g->srv); RetireLater(g->tex); delete g; s_groups.erase(old[i].second);
        }
    }
    for (size_t i = 0; i < s_ret.size();) { if (s_frame - s_ret[i].frame > 300) { s_ret[i].o->Release(); s_ret[i] = s_ret.back(); s_ret.pop_back(); } else i++; }
    s_frame++;
    const double t = Now();
    if (t - s_logT > 30.0) {
        s_logT = t;
        const int df = s_drawFace.exchange(0), dg = s_drawGen.exchange(0), b = s_baked.exchange(0), f = s_failed.exchange(0);
        if (df || dg || b || f) Log("piel, grosor por cara (30 s): %d dibujos con el mapa de su propia cara, %d con el generico; %d caras horneadas, %d fallidas; %d mapas en memoria, %d mallas guardadas (%.1f MB)",
                                   df, dg, b, f, (int)s_groups.size(), (int)s_pieces.size(), s_pieceBytes / 1048576.0);
    }
}

}   // namespace fx
