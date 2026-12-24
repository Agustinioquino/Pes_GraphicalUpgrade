// PES21 FX (22/12, hilo tc7k1c) - REVISION DE SISTEMAS, BOTON "HACE ALGO?" DE CADA TARJETA Y TEXTURAS DE TRABAJO A LA VISTA.
//
// Pedido de Agustin (22/12 21:03 UTC): "quiero que todo se pueda tocar en vivo desde el menu insert y se considere para las vistas debugs que
// hasta ahora parece que no te sirvieron pq solo acarreamos errores". Lo que fallaba: las vistas mostraban colores y numeros, pero nadie decia
// "esto esta prendido y NO esta haciendo nada". Asi pasaron dias la sombra por personaje sin cuerpo (03/12 al 22/12), la pasada propia del pelo
// con 0 dibujos (22/12), los rayos corriendo 1 de cada 20 cuadros.
//
//  1) REVISION: cada 2 s compara lo que esta PRENDIDO con lo que de verdad CORRIO en esos 2 s (los contadores de g_dbgCnt, los rayos, el pelo,
//     la VRAM, los shaders que no compilaron). Si algo prendido no corre en 3 ventanas seguidas (6 s) es un error: sale en rojo en Diagnostico,
//     en el registro ("revision: NO HACE NADA: ...") y, si x807 = 1, en pantalla. Solo lee contadores: no dibuja ni mide nada en la placa.
//  2) "HACE ALGO?": da vuelta el interruptor de UNA tarjeta (A B A B A), fotografia el cuadro cada vez y dice que parte de la imagen cambia de
//     verdad, descontando lo que cambia solo (ruido, camara). Marca en pantalla las zonas que cambiaron. No guarda nada.
//  3) TEXTURAS DE TRABAJO (y807, nunca se guarda): la textura que el sistema usa por dentro, tal cual, en una esquina.
#include "core.h"
#include <imgui.h>
#include <dxgi1_4.h>
#include <cmath>
#include <cstdio>
#include <cstdarg>
#include <algorithm>
#include <map>
#include <set>
#include <string>
#include <vector>

namespace fx {

// la usa tambien tiron.cpp: fuera del namespace sin nombre
bool VramNow(double& useMB, double& budMB) {
    static IDXGIAdapter3* a3 = nullptr; static bool tried = false;
    if (!tried && g_dev.dev) { tried = true; IDXGIDevice* dd = nullptr; IDXGIAdapter* ad = nullptr;
        if (SUCCEEDED(g_dev.dev->QueryInterface(__uuidof(IDXGIDevice), (void**)&dd)) && dd) { if (SUCCEEDED(dd->GetAdapter(&ad)) && ad) { ad->QueryInterface(__uuidof(IDXGIAdapter3), (void**)&a3); ad->Release(); } dd->Release(); } }
    DXGI_QUERY_VIDEO_MEMORY_INFO q = {}; if (!a3 || FAILED(a3->QueryVideoMemoryInfo(0, DXGI_MEMORY_SEGMENT_GROUP_LOCAL, &q)) || !q.Budget) return false;
    useMB = q.CurrentUsage / 1048576.0; budMB = q.Budget / 1048576.0; return true;
}

namespace {
// ---------------------------------------------------------------- 1) revision
struct Snap { unsigned c[kDcN] = {}; RtStatus rt; unsigned hair = 0, hairSim = 0; unsigned long long geoD = 0, geoP = 0; unsigned simOut = 0; int simSt = 0; float simH = 0; int grass = 0; double t = 0; int frames = 0; };
std::mutex s_mx; std::vector<RevItem> s_items;                      // lo ultimo, para el menu y las capturas
Snap s_prev; bool s_have = false; int s_frames = 0;
std::map<std::string, int> s_badRun; std::set<std::string> s_badNow; int s_logLines = 0; double s_nextSum = 0;
std::atomic<int> s_nBad{0};

std::string F(const char* fmt, ...) { char b[640]; va_list ap; va_start(ap, fmt); vsnprintf(b, sizeof b, fmt, ap); va_end(ap); return b; }

struct Raw { std::string key; int level; std::string text; };   // level 2 = prendido y no corre (hay que confirmarlo en 3 ventanas)

void Evaluate() {
    Snap n; for (int k = 0; k < kDcN; k++) n.c[k] = g_dbgCnt[k].load(); RtShadowGetStatus(n.rt); n.hair = g_hairOwnTotal.load(); n.hairSim = g_hairSimTotal.load(); n.t = Now(); n.frames = s_frames;
    n.geoD = g_hairGeoDibujos.load(); n.geoP = g_hairGeoPelos.load(); { std::lock_guard<std::mutex> lk(g_hairSimDbgMx); n.simOut = g_hairSimDbg.fuera; n.simSt = g_hairSimDbg.estado; n.simH = g_hairSimDbg.alto; }
    if (!s_have) { s_prev = n; s_have = true; return; }
    const int fr = std::max(1, n.frames - s_prev.frames); unsigned d[kDcN]; for (int k = 0; k < kDcN; k++) d[k] = n.c[k] - s_prev.c[k];
    auto L = [](int i, int c) { return g_cfg.live[i][c]; };
    std::vector<Raw> r; std::vector<std::string> off;
    const bool comp = d[kDcComp] > 0, sun = d[kDcSunMeas] > 0 && (g_sunProbe.mask & 0x1ffu);
    if (g_cfg.bypass) r.push_back({ "bypass", 1, TRS("\"Ver original\" esta puesto: el mod entero esta apagado") });
    else if (!comp) r.push_back({ "escena", 0, TRS("No hay partido ni editor en pantalla: no hay nada que revisar") });
    else {
        r.push_back({ "escena", 0, F(TRS("Escena: %s"), TRS(sun ? "partido o repeticion, con sol" : "sin sol con mapa de sombras (el Editar, noche o techo cerrado)")) });
        // rayos
        const RtStatus& a = n.rt;
        if (!a.on) off.push_back(TRS("rayos RTX"));
        else if (!a.fail.empty()) r.push_back({ "rayos", 2, F(TRS("Rayos RTX: no arrancaron: %s"), a.fail.c_str()) });
        else if (!sun) r.push_back({ "rayos", 0, TRS("Rayos RTX: en espera, en esta escena no hay sol") });
        else {
            const unsigned all_ = a.runs - s_prev.rt.runs, runs = all_ - (std::min)(all_, a.empty - s_prev.rt.empty); unsigned w[4], tot = 0; for (int i = 0; i < 4; i++) { w[i] = a.why[i] - s_prev.rt.why[i]; tot += w[i]; }
            static const char* kW[4] = { "camara abierta", "no llego la camara del cuadro", "no llegaron las mallas de los jugadores", "la imagen del sol es de otro tamano" };
            int iw = 0; for (int i = 1; i < 4; i++) if (w[i] > w[iw]) iw = i;
            if (!runs && tot && iw == 0) r.push_back({ "rayos", 0, F(TRS("Rayos RTX: en espera a proposito, el jugador mas cercano mide %.0f px (se trazan desde %.0f px)"), a.nearPx, a.minPx) });
            else if (!runs) r.push_back({ "rayos", 2, F(TRS("Rayos RTX: prendidos y no trazan (%s)"), TRS(tot ? kW[iw] : "ninguna pasada del sol los pidio")) });
            else { const float pc = 100.0f * runs / fr; const bool lleno = a.full != s_prev.rt.full;
                r.push_back({ "rayos", pc < 90.0f && w[0] == 0 || a.ms > 2.5f || lleno ? 1 : 0, F(TRS("Rayos RTX: %u de %d cuadros, %.1f ms, %d jugadores, %u triangulos%s%s%s"), runs, fr, a.ms, a.people, a.tris, lleno ? TRS(". Se lleno el lugar: a algun jugador le falta parte de la sombra") : "", pc < 90.0f && w[0] == 0 ? TRS(". Faltan cuadros: la sombra puede parpadear") : "", a.ms > 2.5f ? TRS(". Caro: baja los triangulos") : "") }); }
        }
        // luz de ambiente con los mismos rayos: tambien sin sol (la oclusion)
        if (!a.amb) off.push_back(TRS("luz de ambiente con rayos"));
        else if (!a.fail.empty() || !a.ambFail.empty()) r.push_back({ "rayosluz", 2, F(TRS("Luz de ambiente con rayos: no arranco: %s"), (a.fail.empty() ? a.ambFail : a.fail).c_str()) });
        else if (!sun) r.push_back({ "rayosluz", 0, TRS("Luz de ambiente con rayos: en espera, en esta escena no hay pasada del sol") });
        else { const unsigned ar = a.ambRuns - s_prev.rt.ambRuns;
            if (!ar && a.k <= 0.0f) r.push_back({ "rayosluz", 0, TRS("Luz de ambiente con rayos: en espera a proposito (camara abierta)") });
            else if (!ar) r.push_back({ "rayosluz", 2, TRS("Luz de ambiente con rayos: prendida y no traza") });
            else r.push_back({ "rayosluz", !a.albedo || a.ambMs > 2.0f ? 1 : 0, F(TRS("Luz de ambiente con rayos: %u de %d cuadros, %.1f ms%s"), ar, fr, a.ambMs, !a.albedo ? TRS(". El rebote va sin el color de la ropa") : a.ambMs > 2.0f ? TRS(". Caro: baja los rayos por punto") : "") }); }
        // sombra por personaje (atlas)
        if (L(309, 0) < 0.5f) off.push_back(TRS("sombra por personaje"));
        else if (sun) {
            int hc[4]; HeadShadowCounts(hc);
            if (hc[0] > 0 && !hc[1]) r.push_back({ "atlas", 2, F(TRS("Sombra por personaje: %d jugadores a la vista y ninguno con sombra fina (sin cascada %d, fuera del tope de dibujos %d)"), hc[0], hc[2], hc[3]) });
            else if (!d[kDcSmDraw]) r.push_back({ "atlas", 0, TRS("Sombra por personaje: en espera, no hay jugadores cerca") });
            else if (!d[kDcHsReplay]) r.push_back({ "atlas", 2, TRS("Sombra por personaje: prendida y no se dibuja nadie en su mapa") });
            else if (!d[kDcHsBody]) r.push_back({ "atlas", 2, TRS("Sombra por personaje: solo entran la cabeza y el pelo, el cuerpo y la ropa no") });
            else r.push_back({ "atlas", 0, F(TRS("Sombra por personaje: %.0f mallas por cuadro, %.0f de cuerpo y ropa"), (double)d[kDcHsReplay] / fr, (double)d[kDcHsBody] / fr) });
        }
        // efectos de pantalla: uno por composicion
        struct Fx { const char* key; const char* name; int idx, c, dc; } fxs[] = { { "ssss", "SSS de pantalla", 95, 3, kDcSsss }, { "gtao", "Oclusion GTAO", 132, 0, kDcGtao }, { "ssgi", "Rebote de luz (SSGI)", 153, 0, kDcSsgi } };
        const float w12 = L(12, 3); const bool lightView = (w12 > 2.5f && w12 < 4.5f) || (w12 > 5.5f && w12 < 10.5f) || (w12 > 11.5f && w12 < 14.5f) || w12 < -0.5f;
        for (auto& e : fxs) {
            if (L(e.idx, e.c) < 0.5f) { off.push_back(TRS(e.name)); continue; }
            if (!d[e.dc]) { if (e.dc == kDcSsss && lightView) continue; r.push_back({ e.key, 2, F(TRS("%s: prendido y no corre"), TRS(e.name)) }); }
            else r.push_back({ e.key, 0, F(TRS("%s: corre"), TRS(e.name)) });
        }
        // SSS en textura: con sol y caras / cuerpos en pantalla
        if (L(626, 0) > 0.5f) off.push_back(TRS("SSS de la cara en textura"));
        else if (sun && d[kDcFaceDraw]) r.push_back(!d[kDcFaceAtlas] ? Raw{ "skintex", 1, TRS("SSS de la cara en textura: hay caras y ninguna lo usa (puede ser que esten lejos)") } : Raw{ "skintex", 0, F(TRS("SSS de la cara en textura: %.0f caras"), L(626, 2)) });
        if (L(722, 0) > 0.5f) off.push_back(TRS("SSS del cuerpo en textura"));
        else if (sun && d[kDcBodyDraw]) r.push_back(!d[kDcBodyAtlas] ? Raw{ "bodytex", 1, TRS("SSS del cuerpo en textura: hay cuerpos y ninguno lo usa (puede ser que esten lejos)") } : Raw{ "bodytex", 0, F(TRS("SSS del cuerpo en textura: %.0f cuerpos"), L(722, 2)) });
        // pelo con hebras propias
        if (L(802, 0) < 0.5f) off.push_back(TRS("pasada propia del pelo"));
        else { const bool vis = PresentNo() - g_hairStrandFrame.load() < 60; const unsigned hd = n.hair - s_prev.hair;
            if (vis && !hd) r.push_back({ "pelo", 2, TRS("Pelo con hebras: hay un pelo de hebras en pantalla y su pasada no lo dibuja") });
            else if (vis) r.push_back({ "pelo", 0, F(TRS("Pelo con hebras: %.0f mallas por cuadro"), (double)hd / fr) }); }
        // pelo que se mueve (806 z): que siga pegado a la cabeza, no solo que corra (Agustin 22/12: "verificar el funcionamiento, pegado a la cabeza")
        if (L(806, 2) < 0.5f) off.push_back(TRS("movimiento del pelo"));
        else if (PresentNo() - g_hairStrandFrame.load() < 60) { const unsigned hs = n.hairSim - s_prev.hairSim;
            if (n.simSt == 2 && n.simOut != s_prev.simOut) r.push_back({ "pelomov", 2, F(TRS("Movimiento del pelo: la cabeza llego fuera de lugar (%.2f m de alto), el pelo queda pegado y quieto"), n.simH) });
            else if (!hs) r.push_back({ "pelomov", 1, TRS("Movimiento del pelo: hay un pelo de hebras en pantalla y no se esta moviendo (falta la pose de ese jugador)") });
            else r.push_back({ "pelomov", 0, F(TRS("Movimiento del pelo: corre, cabeza a %.2f m del piso del jugador"), n.simH) }); }
        // hebras que salen de las tarjetas (640): medido en la placa
        if (n.geoD > s_prev.geoD) r.push_back(n.geoP == s_prev.geoP ? Raw{ "pelotar", 1, TRS("Hebras desde tarjetas: se dibujan y no sale ningun pelo") } : Raw{ "pelotar", 0, F(TRS("Hebras desde tarjetas: %.0f mil pelos por dibujo"), (double)(n.geoP - s_prev.geoP) / (double)(n.geoD - s_prev.geoD) / 1000.0) });
        if (L(93, 3) > 0.5f && sun && g_grassDbg.why && !g_grassDbg.patches) r.push_back({ "pasto", 1, F(TRS("Pasto del mod: no se dibuja (%s)"), g_grassDbg.why) });
    }
    {   int nErr; { std::lock_guard<std::mutex> lk(g_errMutex); nErr = (int)g_compileErrors.size(); } nErr = std::max(nErr, g_failedCount.load());
        if (nErr > 0) r.push_back({ "shaders", 2, F(TRS("%d shaders no compilaron: su efecto falta aunque este prendido (el detalle esta en el registro)"), nErr) }); }
    {   int wd = 0, wt = 0; if (ShaderWarmStatus(wd, wt) && wt > 0) r.push_back({ "cache", 1, F(TRS("Compilando shaders en segundo plano: %d de %d. Se puede seguir jugando; los cambios aparecen al terminar"), wd, wt) }); }
    {   const int nv = DebugActiveCount(); if (nv > 0) r.push_back({ "vistas", 1, F(TRS("Hay %d vistas de depuracion prendidas: lo que se ve no es la imagen final"), nv) }); }
    {   double u = 0, b = 0; if (VramNow(u, b)) { const double pc = 100.0 * u / b; r.push_back({ "vram", pc > 92.0 ? 2 : pc > 85.0 ? 1 : 0, F(TRS("Memoria de la placa: %.1f de %.1f GB (%.0f %%)%s"), u / 1024.0, b / 1024.0, pc, pc > 92.0 ? TRS(". Al limite: puede haber tirones") : "") }); } }
    if (!off.empty()) { std::string t; for (auto& o : off) t += (t.empty() ? "" : ", ") + o; r.push_back({ "apagados", 3, F(TRS("Apagados: %s"), t.c_str()) }); }

    // un 2 se confirma en 3 ventanas seguidas (al entrar al partido todo arranca de a poco); mientras tanto es un aviso
    std::vector<RevItem> out; std::set<std::string> bad; std::map<std::string, std::string> txt;
    std::map<std::string, int> run2;
    for (auto& x : r) { int lv = x.level; if (lv == 2) { const int k = (s_badRun.count(x.key) ? s_badRun[x.key] : 0) + 1; run2[x.key] = k; if (k < 3) lv = 1; else { bad.insert(x.key); txt[x.key] = x.text; } } out.push_back({ lv, x.text }); if (lv != 2) txt[x.key] = x.text; }
    s_badRun.swap(run2);
    std::stable_sort(out.begin(), out.end(), [](const RevItem& a, const RevItem& b) { auto o = [](int l) { return l == 2 ? 0 : l == 1 ? 1 : l == 0 ? 2 : 3; }; return o(a.level) < o(b.level); });
    for (auto& k : bad) if (!s_badNow.count(k) && s_logLines < 80) { s_logLines++; Log("revision: NO HACE NADA: %s", txt[k].c_str()); }
    for (auto& k : s_badNow) if (!bad.count(k) && s_logLines < 80) { s_logLines++; Log("revision: ya no falla '%s'%s%s", k.c_str(), txt.count(k) ? ": " : "", txt.count(k) ? txt[k].c_str() : ""); }
    s_badNow.swap(bad); s_nBad = (int)s_badNow.size();
    if (comp && !g_cfg.bypass && n.t > s_nextSum) { s_nextSum = n.t + 120.0; std::string t; for (auto& o : out) t += F("%s[%s] %s", t.empty() ? "" : " | ", o.level == 2 ? "MAL" : o.level == 1 ? "aviso" : o.level == 0 ? "bien" : "-", o.text.c_str()); Log("revision (cada 2 min): %s", t.substr(0, 1500).c_str()); }
    { std::lock_guard<std::mutex> lk(s_mx); s_items.swap(out); }
    s_prev = n;
}

// ---------------------------------------------------------------- 2) "Hace algo?"
constexpr int kGW = 192, kGH = 108, kPhases = 5, kSettle = 14;       // 14 cuadros: el antialiasing temporal y las historias (GTAO, SSGI) llegan a su valor
struct CardTest {
    bool on = false; std::string id, title; int idx = -1, comp = 0; float saved = 0, alt = 0; bool wasOn = false, slider = false; int phase = 0, wait = 0, pend = 0; double t0 = 0; bool ctl = false; std::vector<float> g[kPhases + 1];   // g[kPhases] = control
} s_ct;
struct CardRes { int level = 1; std::string txt; double t = 0; }; std::map<std::string, CardRes> s_cres; std::vector<unsigned char> s_hot; double s_hotT = -100;
ID3D11Texture2D* s_st = nullptr; UINT s_stW = 0, s_stH = 0; DXGI_FORMAT s_stF = DXGI_FORMAT_UNKNOWN;

float Half(uint16_t h) { const int e = (h >> 10) & 31, m = h & 1023; const float s = (h & 0x8000) ? -1.0f : 1.0f; if (!e) return s * m * 5.9604645e-8f; if (e == 31) return 0.0f; return s * ldexpf(1.0f + m / 1024.0f, e - 15); }
void Px(const unsigned char* row, UINT x, float& r, float& g, float& b) {
    switch (s_stF) {
    case DXGI_FORMAT_B8G8R8A8_UNORM: case DXGI_FORMAT_B8G8R8A8_UNORM_SRGB: case DXGI_FORMAT_B8G8R8A8_TYPELESS: case DXGI_FORMAT_B8G8R8X8_UNORM: b = row[x * 4] / 255.0f; g = row[x * 4 + 1] / 255.0f; r = row[x * 4 + 2] / 255.0f; break;
    case DXGI_FORMAT_R10G10B10A2_UNORM: case DXGI_FORMAT_R10G10B10A2_TYPELESS: { const uint32_t p = ((const uint32_t*)row)[x]; r = (p & 1023) / 1023.0f; g = ((p >> 10) & 1023) / 1023.0f; b = ((p >> 20) & 1023) / 1023.0f; break; }
    case DXGI_FORMAT_R16G16B16A16_FLOAT: case DXGI_FORMAT_R16G16B16A16_TYPELESS: { const uint16_t* q = (const uint16_t*)row + x * 4; r = std::clamp(Half(q[0]), 0.0f, 1.0f); g = std::clamp(Half(q[1]), 0.0f, 1.0f); b = std::clamp(Half(q[2]), 0.0f, 1.0f); break; }
    default: r = row[x * 4] / 255.0f; g = row[x * 4 + 1] / 255.0f; b = row[x * 4 + 2] / 255.0f; break; }
}
bool StageFor(ID3D11Texture2D* frame) {
    D3D11_TEXTURE2D_DESC d; frame->GetDesc(&d);
    if (s_st && s_stW == d.Width && s_stH == d.Height && s_stF == d.Format) return true;
    if (s_st) { s_st->Release(); s_st = nullptr; }
    D3D11_TEXTURE2D_DESC sd = d; sd.Usage = D3D11_USAGE_STAGING; sd.BindFlags = 0; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ; sd.MiscFlags = 0;
    if (d.MipLevels != 1 || d.ArraySize != 1 || d.SampleDesc.Count != 1 || FAILED(g_dev.dev->CreateTexture2D(&sd, nullptr, &s_st))) { s_st = nullptr; return false; }
    s_stW = d.Width; s_stH = d.Height; s_stF = d.Format; return true;
}
// cada celda = promedio de 9 pixeles repartidos en la celda (una ceja o un borde fino tambien cuentan)
void ReadGrid(const D3D11_MAPPED_SUBRESOURCE& m, std::vector<float>& o) {
    o.assign((size_t)kGW * kGH * 3, 0.0f);
    for (int gy = 0; gy < kGH; gy++) for (int sy = 0; sy < 3; sy++) { const UINT y = std::min(s_stH - 1, (UINT)((gy + (sy + 0.5f) / 3.0f) * s_stH / kGH)); const unsigned char* row = (const unsigned char*)m.pData + (size_t)y * m.RowPitch;
        for (int gx = 0; gx < kGW; gx++) for (int sx = 0; sx < 3; sx++) { const UINT x = std::min(s_stW - 1, (UINT)((gx + (sx + 0.5f) / 3.0f) * s_stW / kGW)); float r, g, b; Px(row, x, r, g, b);
            float* p = &o[(size_t)(gy * kGW + gx) * 3]; p[0] += r / 9.0f; p[1] += g / 9.0f; p[2] += b / 9.0f; } }
}
void CardEnd(int level, const std::string& txt) {
    CardTest& t = s_ct; if (!t.on) return;
    if (t.idx >= 0 && fabsf(g_cfg.live[t.idx][t.comp] - t.alt) < 1e-6f) g_cfg.live[t.idx][t.comp] = t.saved;
    if (t.ctl) { g_cfg.live[12][3] = 0.0f; t.ctl = false; }
    CardRes& r = s_cres[t.id]; r.level = level; r.txt = txt; r.t = Now(); t.on = false; if (s_st) { s_st->Release(); s_st = nullptr; }
    Log("tarjeta '%s' (%c%d, %g contra %g): %s", t.title.c_str(), "xyzw"[t.comp], t.idx, t.saved, t.alt, txt.c_str());
}
void CardJudge() {
    CardTest& t = s_ct; const size_t nc = (size_t)kGW * kGH; std::vector<float> dif(nc), noi(nc);
    for (size_t i = 0; i < nc; i++) { float dd = 0, nn = 0;
        for (int k = 0; k < 3; k++) { const size_t j = i * 3 + k; const float a0 = t.g[0][j], b0 = t.g[1][j], a1 = t.g[2][j], b1 = t.g[3][j], a2 = t.g[4][j];
            dd = std::max(dd, fabsf((a0 + a1 + a2) / 3.0f - (b0 + b1) * 0.5f)); nn = std::max({ nn, fabsf(a0 - a1), fabsf(a1 - a2), fabsf(b0 - b1) }); }
        dif[i] = dd; noi[i] = nn; }
    std::vector<float> s = noi; std::nth_element(s.begin(), s.begin() + nc / 2, s.end()); const float med = s[nc / 2];
    s_hot.assign(nc, 0); int nHot = 0; float mx = 0; double zone[9] = {};
    // cambia = mas de 3 niveles de 255 y mas de lo que la celda se movio sola entre dos fotos iguales
    for (size_t i = 0; i < nc; i++) if (dif[i] > 0.012f && dif[i] > 1.2f * noi[i]) { s_hot[i] = 1; nHot++; mx = std::max(mx, dif[i]); zone[(i / kGW) * 3 / kGH * 3 + (i % kGW) * 3 / kGW] += dif[i]; }
    static const char* kZ[9] = { "arriba a la izquierda", "arriba", "arriba a la derecha", "a la izquierda", "en el centro", "a la derecha", "abajo a la izquierda", "abajo", "abajo a la derecha" };
    int z = 0; for (int i = 1; i < 9; i++) if (zone[i] > zone[z]) z = i;
    const float pc = 100.0f * nHot / nc; const bool moving = med > 0.02f;
    if (nHot >= 6) { s_hotT = Now(); const char* fuerte = mx > 0.15f ? "fuerte" : mx > 0.05f ? "medio" : "leve";
        CardEnd(0, F(TRS("Si: cambia el %.1f %% de la pantalla, sobre todo %s (cambio %s, hasta %.0f %%)%s"), pc, TRS(kZ[z]), TRS(fuerte), mx * 100.0f, moving ? TRS(". La imagen se movia: con la repeticion en pausa es mas exacto") : "")); }
    else if (moving) CardEnd(1, TRS("La imagen se mueve y no se puede comparar: pausa la repeticion y proba de nuevo"));
    else if (!t.ctl && fabsf(g_cfg.live[12][3]) < 0.5f) { t.ctl = true; t.phase = kPhases; t.wait = 0; t.pend = 0; g_cfg.live[12][3] = 10.0f; return; }   // nada cambia: antes de culpar a la tarjeta, ver si la imagen responde a algo (en pausa el juego puede repetir el mismo cuadro)
    else if (t.ctl && [&] { int n = 0; const auto &a = t.g[kPhases - 1], &b = t.g[kPhases]; for (size_t i = 0; i < a.size() && i < b.size(); i++) if (fabsf(a[i] - b[i]) > 0.02f) n++; return n < (int)a.size() / 50; }()) CardEnd(1, TRS("La imagen esta congelada: en esta pausa no responde a ningun ajuste. Proba en camara lenta o con el partido corriendo"));
    else if (t.slider) CardEnd(1, F(TRS("Con %g y con %g la imagen es igual en esta toma (en algunos ajustes 0 es el valor normal)"), t.saved, t.alt));
    else CardEnd(2, TRS("No cambia nada en esta toma. Si lo que toca esta tarjeta esta en pantalla, no esta andando"));
}
void CardTick(ID3D11Texture2D* frame) {
    CardTest& t = s_ct; if (!t.on) return;
    if (!frame || !g_dev.dev || !g_dev.imm || g_cfg.bypass) { CardEnd(1, TRS("No se pudo leer la imagen")); return; }
    if (Now() - t.t0 > 20.0) { CardEnd(1, TRS("Tardo demasiado: cortada")); return; }
    if (t.pend > 0) {
        if (++t.pend < 3) return;
        D3D11_MAPPED_SUBRESOURCE m;
        if (s_st && SUCCEEDED(g_dev.imm->Map(s_st, 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m))) { ReadGrid(m, t.g[t.phase]); g_dev.imm->Unmap(s_st, 0); t.pend = 0; t.phase++; t.wait = 0;
            if (t.phase >= kPhases) { CardJudge(); return; }   // con el control en marcha phase pasa de kPhases a kPhases + 1 y se juzga otra vez
            g_cfg.live[t.idx][t.comp] = (t.phase & 1) ? t.alt : t.saved; }
        return;
    }
    if (++t.wait < (t.phase == 0 ? 2 : kSettle)) return;
    if (!StageFor(frame)) { CardEnd(1, TRS("No se pudo leer la imagen")); return; }
    g_dev.imm->CopyResource(s_st, frame); t.pend = 1;
}
}   // namespace

void CardTestStart(const std::string& id, int idx, int comp) {   // con g_cfgMutex tomado (menu)
    if (s_ct.on || MenuTestActive() || g_cfg.bypass) return;
    for (auto& g : g_cfg.groups) { if (g.id != id) continue;
        CardTest t; t.id = id; t.title = g.title;
        auto alt = [&](const MenuSlider& sl) { t.slider = true; t.idx = sl.idx; t.comp = sl.comp; t.saved = g_cfg.live[sl.idx][sl.comp]; const float lo = std::min(sl.lo, sl.hi), hi = std::max(sl.lo, sl.hi);
            if (!sl.optVals.empty() || !sl.options.empty()) { const float o0 = sl.optVals.empty() ? 0.0f : sl.optVals[0], o1 = sl.optVals.empty() ? (float)(sl.options.size() - 1) : sl.optVals.back(); t.alt = fabsf(t.saved - o0) < 1e-4f ? o1 : o0; }
            else t.alt = lo <= 0.0f && fabsf(t.saved) > 0.02f * (hi - lo) ? 0.0f : t.saved > 0.5f * (lo + hi) ? lo : hi; };   // la barra a cero; si ya esta en cero, a la otra punta
        if (idx >= 0) { for (auto& sl : g.sliders) if (sl.ext.empty() && sl.idx == idx && sl.comp == comp && !FindDebugParam(idx, comp)) { alt(sl); t.title = g.title + ": " + sl.label; break; } }
        else if (g.tIdx >= 0) { t.idx = g.tIdx; t.comp = g.tComp; t.saved = g_cfg.live[t.idx][t.comp]; t.wasOn = t.saved > 0.5f; t.alt = t.wasOn ? 0.0f : g.tLast > 0.5f ? g.tLast : 1.0f; }
        else for (auto& sl : g.sliders) { if (!sl.ext.empty() || FindDebugParam(sl.idx, sl.comp)) continue;
            alt(sl); break; }
        if (t.idx < 0 || t.idx >= kParamCount || fabsf(t.alt - t.saved) < 1e-6f) return;
        t.on = true; t.t0 = Now(); s_ct = t; s_cres.erase(id); return; }
}
bool CardTestActive() { return s_ct.on; }
bool CardTestInfo(const std::string& id, std::string& txt, int& level) {
    if (s_ct.on && s_ct.id == id) { txt = F(TRS("Probando: la doy vuelta dos veces y comparo la imagen... %d de %d"), std::min(s_ct.phase + 1, kPhases), kPhases); level = 3; return true; }
    auto it = s_cres.find(id); if (it == s_cres.end() || Now() - it->second.t > 60.0) return false;
    txt = it->second.txt; level = it->second.level; return true;
}

void RevisionPresent(ID3D11Texture2D* frame) {
    s_frames++;
    static double next = 0; const double nw = Now();
    if (nw >= next) { next = nw + 2.0; std::lock_guard<std::mutex> lk(g_cfgMutex); if (!s_ct.on) Evaluate(); }
    if (s_ct.on) { std::lock_guard<std::mutex> lk(g_cfgMutex); CardTick(frame); }
}
void RevisionItems(std::vector<RevItem>& o) { std::lock_guard<std::mutex> lk(s_mx); o = s_items; }
std::string RevisionText() {
    std::vector<RevItem> v; RevisionItems(v); std::string t;
    for (auto& x : v) { t += x.level == 2 ? "MAL    " : x.level == 1 ? "AVISO  " : x.level == 0 ? "BIEN   " : "       "; t += x.text; t += "\r\n"; }
    return t.empty() ? std::string("todavia sin medir\r\n") : t;
}

// ---------------------------------------------------------------- 3) en pantalla: avisos, zonas que cambiaron y texturas de trabajo
bool RevisionHudWanted() { return g_cfg.live[807][1] > 0.5f || (g_cfg.live[807][0] > 0.5f && s_nBad.load() > 0) || Now() - s_hotT < 4.0; }
void RevisionHudDraw(bool menuOpen) {   // hilo del Present, dentro del cuadro de ImGui
    const ImGuiViewport* vp = ImGui::GetMainViewport(); const float k = std::max(0.6f, vp->Size.y / 1080.0f); const double hot = Now() - s_hotT;
    if (hot < 4.0 && s_hot.size() == (size_t)kGW * kGH) {   // las celdas que cambiaron con la tarjeta
        ImDrawList* dl = ImGui::GetBackgroundDrawList(); const float cw = vp->Size.x / kGW, ch = vp->Size.y / kGH; const int al = (int)(110.0 * std::min(1.0, (4.0 - hot) / 1.0));
        for (int y = 0; y < kGH; y++) for (int x = 0; x < kGW;) { if (!s_hot[y * kGW + x]) { x++; continue; } int e = x; while (e < kGW && s_hot[y * kGW + e]) e++;
            dl->AddRectFilled(ImVec2(vp->Pos.x + x * cw, vp->Pos.y + y * ch), ImVec2(vp->Pos.x + e * cw, vp->Pos.y + (y + 1) * ch), IM_COL32(255, 40, 200, al)); x = e; } }
    const ImGuiWindowFlags wf = ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoInputs | ImGuiWindowFlags_NoNav | ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoFocusOnAppearing | ImGuiWindowFlags_NoBringToFrontOnFocus | ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoMove;
    if (g_cfg.live[807][0] > 0.5f && s_nBad.load() > 0) {
        std::vector<RevItem> v; RevisionItems(v);
        ImGui::SetNextWindowPos(ImVec2(vp->Pos.x + vp->Size.x * 0.5f, vp->Pos.y + vp->Size.y - 14.0f * k), ImGuiCond_Always, ImVec2(0.5f, 1.0f)); ImGui::SetNextWindowBgAlpha(0.74f);
        if (ImGui::Begin("##pes21fx_revision", nullptr, wf)) { ImGui::SetWindowFontScale(0.92f); for (auto& x : v) if (x.level == 2) ImGui::TextColored(ImVec4(0.98f, 0.45f, 0.38f, 1), "%s", x.text.c_str()); }
        ImGui::End(); }
    static ID3D11ShaderResourceView* held = nullptr; if (held) { held->Release(); held = nullptr; }   // la del cuadro anterior ya se dibujo
    const int tv = (int)(g_cfg.live[807][1] + 0.5f); if (tv < 1 || tv > 7) return;
    static const struct { const char* n; const char* w; } kT[7] = {
        { "Mapa de la sombra por personaje", "4 cuadros, uno por jugador. Tiene que verse el jugador ENTERO en rojo mas oscuro (mas oscuro o mas claro = distancia al sol). Si solo aparece una cabeza suelta o esta vacio, falla." },
        { "Mascara de los rayos RTX", "La pantalla vista por los rayos: rojo = al sol, negro = sombra. Toda roja = no se trazo nada (camara abierta) o falla." },
        { "SSS de la cara en textura", "La luz de cada cara desplegada en su textura, ya difuminada. 4 cuadros = 4 caras. Negro = sin caras cerca." },
        { "SSS del cuerpo en textura", "La luz de los brazos, piernas y torso desplegada, ya difuminada. Negro = sin cuerpos cerca." },
        { "Oclusion GTAO", "Cuanto cierra cada rincon: claro = abierto, oscuro = rincon." },
        { "Rebote de luz (SSGI)", "La luz que rebota de una superficie a otra. Negro = apagado o sin rebote." },
        { "Luz de ambiente con rayos", "Solo el sol que rebota en los jugadores cercanos, con su color. Negro = nada rebota, camara abierta o apagada." } };
    ID3D11ShaderResourceView* v = tv == 1 ? HeadShadowDepthSRV() : tv == 2 ? RtShadowMaskSRV() : tv == 3 ? SkinTexDbgSRV(false) : tv == 4 ? SkinTexDbgSRV(true) : tv == 5 ? GTAODbgSRV() : tv == 6 ? SSGIDbgSRV() : RtShadowAmbSRV();
    float w = 0, h = 0; char inf[80] = "";
    if (v) { v->AddRef(); held = v; ID3D11Resource* r = nullptr; v->GetResource(&r); ID3D11Texture2D* t2 = nullptr; if (r) { r->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&t2); r->Release(); }
        if (t2) { D3D11_TEXTURE2D_DESC d; t2->GetDesc(&d); t2->Release(); w = (float)d.Width; h = (float)d.Height; snprintf(inf, sizeof inf, "%u x %u", d.Width, d.Height); } }
    ImGui::SetNextWindowPos(ImVec2(menuOpen ? vp->Pos.x + vp->Size.x - 14.0f * k : vp->Pos.x + 14.0f * k, vp->Pos.y + vp->Size.y - 14.0f * k), ImGuiCond_Always, ImVec2(menuOpen ? 1.0f : 0.0f, 1.0f)); ImGui::SetNextWindowBgAlpha(0.80f);
    if (ImGui::Begin("##pes21fx_textura", nullptr, wf)) { ImGui::SetWindowFontScale(0.92f); const float bw = 520.0f * k; ImGui::PushTextWrapPos(bw + 10.0f * k);
        ImGui::TextColored(ImVec4(0.55f, 0.90f, 0.70f, 1), "%s  %s", TRS(kT[tv - 1].n), inf); ImGui::TextUnformatted(TRS(kT[tv - 1].w));
        if (v && w > 0 && h > 0) ImGui::Image((ImTextureID)(uintptr_t)v, ImVec2(std::min(bw, bw * w / h), std::min(bw * h / w, bw)));
        else ImGui::TextColored(ImVec4(0.98f, 0.45f, 0.38f, 1), "%s", TRS("Todavia no existe: el sistema esta apagado o no corrio nunca"));
        ImGui::PopTextWrapPos(); }
    ImGui::End();
}
}   // namespace fx
