// PES21 FX (31/12 tc7k1c) - LAS PASADAS DEL PROPIO MOTOR: lista, costo de cada una y apagado de prueba. Agustin 31/12 17:33: "sacate todas las dudas
// y no solo de las sombras, del sistema de z buffer, de la luz, de el ambient oclussion...", 17:20: "el rendimiento en mi 4060 es muy malo".
// Leido en el exe (hallazgos/20261231_render_completo.cpp.md): cada cuadro es una lista de "RenderPlugin". Administrador *(0x14374ced8): +0x10 cantidad,
// +0x18 tabla de punteros. Pasada: +0x30 prioridad, +0x38 nombre (objeto con char* adentro), +0x40 bit propio, +0x44 tipo de vista, +0x48 prendida,
// +0x4c fase, +0x50 nombre del padre, +0x58 primera hija, +0x28 siguiente. Las ejecuta una por una FUN_14168d060(pasada, cuadro, vista).
// GET  /api/pasadas            lista (solo lectura, sin gancho)
// GET  /api/pasadas?medir=60   mide 60 cuadros: ms de placa y de procesador de cada pasada, propios (sin las hijas) y totales
// POST /api/pasadas?off=NOMBRE solo dentro de una prueba y solo las que el propio juego prende y apaga; off= las devuelve; el fin de la prueba tambien
// El gancho se pone recien en el primer pedido de medida: sin pedidos esto no toca nada.
#include "core.h"
#include "MinHook.h"
#include <algorithm>
#include <cstring>
#include <map>
#include <string>
#include <vector>

namespace fx {
namespace {
const unsigned kStampPs = 0x62787C6A;
const uintptr_t kMgr = 0x14374ced8ull, kRun = 0x14168d060ull, kDg = 0x143751ac0ull;
// las que el juego (o su gr_init.lua) prende y apaga solo: apagarlas pasa por su propio camino de "inactiva"
const char* const kOffOk[] = { "AMBIENTOBSCURANCE_SSAO", "DEPTH_OF_FIELD", "MOTION_BLUR", "SUBSURFACE_SCATTER", "LOCALREFLECTION_TRACE",
    "LOCALREFLECTION_RESOLVE", "GLOBAL_VOLUMETRIC_FOG", "HAIR_RECONSTRUCTION_MODEL" };
const int kOffN = int(sizeof kOffOk / sizeof kOffOk[0]);

struct PlugInfo { unsigned char* p; char name[48]; int prio, phase, view, on; unsigned char* first; };
bool ExeOk() {
    static const bool ok = [] { HMODULE m = GetModuleHandleW(nullptr); auto dos = (const IMAGE_DOS_HEADER*)m; auto nt = (const IMAGE_NT_HEADERS64*)((const char*)m + dos->e_lfanew);
        return (uintptr_t)m == 0x140000000ull && nt->FileHeader.TimeDateStamp == kStampPs; }();
    return ok;
}
bool Copy48(const char* s, char* d) {   // dentro de __try
    if ((uintptr_t)s < 0x10000ull) return false;
    int i = 0; for (; i < 47 && s[i]; i++) { if ((unsigned char)s[i] < 0x20 || (unsigned char)s[i] > 0x7e) return false; d[i] = s[i]; }
    d[i] = 0; return i > 0;
}
bool PlugName(unsigned char* p, char* d) {
    __try { char** o = *(char***)(p + 0x38); return (uintptr_t)o >= 0x10000ull && Copy48(*o, d); } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
int PlugList(PlugInfo* L, int cap) {
    int n = 0; if (!ExeOk()) return 0;
    __try {
        unsigned char* m = *(unsigned char**)kMgr; if ((uintptr_t)m < 0x10000ull) return 0;
        const int c = *(int*)(m + 0x10); unsigned char** t = *(unsigned char***)(m + 0x18);
        if (c <= 0 || c > 512 || (uintptr_t)t < 0x10000ull) return 0;
        for (int i = 0; i < c && n < cap; i++) {
            unsigned char* p = t[i]; if ((uintptr_t)p < 0x10000ull) continue;
            PlugInfo& q = L[n]; if (!PlugName(p, q.name)) continue;
            q.p = p; memcpy(&q.prio, p + 0x30, 4); memcpy(&q.view, p + 0x44, 4); q.on = p[0x48]; memcpy(&q.phase, p + 0x4c, 4); memcpy(&q.first, p + 0x58, 8); n++; }
    } __except (EXCEPTION_EXECUTE_HANDLER) { return n; }
    return n;
}
bool PlugByte(unsigned char* p, int put, unsigned char* old) {
    __try { *old = p[0x48]; if (put >= 0) p[0x48] = (unsigned char)put; return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}

// ---- medida: marca de tiempo antes y despues de cada pasada, en el mismo contexto en que dibuja el motor
const int kFr = 4, kRec = 512;
struct Rec { char name[48]; int parent; void* view; bool gpu; double cpu; };
struct Slot { ID3D11Query* dis = nullptr; ID3D11Query* a[kRec] = {}; ID3D11Query* b[kRec] = {}; Rec r[kRec] = {}; std::atomic<int> n{0}; int age = 0; bool busy = false; unsigned ped = 0; };
struct Acc { double gT = 0, gO = 0, cT = 0, cO = 0; int calls = 0, noGpu = 0; std::vector<void*> views; };
Slot* s_sl = nullptr; std::atomic<int> s_cur{-1}; std::atomic<int> s_over{0};
std::atomic<int> s_want{0}; std::atomic<bool> s_list{false}; std::atomic<int> s_ready{0};
bool s_fin = true; int s_left = 0, s_done = 0, s_lost = 0, s_state = 0; double s_gpuFrame = 0; double s_cpuFrame = 0; int s_cpuFrames = 0;
std::map<std::string, Acc>* s_acc = new std::map<std::string, Acc>;
std::mutex s_txMx; std::string* s_txt = new std::string;
thread_local int t_parent = -1;
std::atomic<unsigned> s_ped{0}; unsigned s_enCurso = 0; ID3D11Device* s_devQ = nullptr;   // numero de pedido (uno vencido no contesta al siguiente); el dispositivo de las consultas
using RunFn = void (*)(unsigned char*, void*, void*);
RunFn o_run = nullptr;

unsigned char* EngineCtx() {
    __try { unsigned char* dg = *(unsigned char**)kDg; if ((uintptr_t)dg < 0x10000ull) return nullptr;
        unsigned char* w = *(unsigned char**)(dg + 0x198); if ((uintptr_t)w < 0x10000ull) return nullptr;
        unsigned char* c = *(unsigned char**)(w + 0x10); return (uintptr_t)c < 0x10000ull ? nullptr : c; } __except (EXCEPTION_EXECUTE_HANDLER) { return nullptr; }
}
bool VtOfImm(unsigned char* c, uintptr_t* fn) {   // la tabla de funciones de c: su Flush (111) tiene que vivir en el mismo modulo que la del inmediato
    __try { *fn = (*(uintptr_t**)c)[111]; return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
ID3D11DeviceContext* CtxOk() {
    unsigned char* c = EngineCtx(); if (!c) return nullptr;
    if ((ID3D11DeviceContext*)c == g_dev.imm) return g_dev.imm;
    static thread_local unsigned char* good = nullptr; static thread_local unsigned char* bad = nullptr;
    if (c == good) return (ID3D11DeviceContext*)c; if (c == bad) return nullptr;
    uintptr_t f = 0, g = 0; HMODULE mf = nullptr, mg = nullptr;
    const DWORD fl = GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT;
    if (VtOfImm(c, &f) && VtOfImm((unsigned char*)g_dev.imm, &g) && GetModuleHandleExW(fl, (LPCWSTR)f, &mf) && GetModuleHandleExW(fl, (LPCWSTR)g, &mg) && mf && mf == mg) { good = c; return (ID3D11DeviceContext*)c; }
    bad = c; return nullptr;
}
double Qpc() { static LARGE_INTEGER f = [] { LARGE_INTEGER x; QueryPerformanceFrequency(&x); return x; }(); LARGE_INTEGER t; QueryPerformanceCounter(&t); return double(t.QuadPart) * 1000.0 / double(f.QuadPart); }

void hk_run(unsigned char* p, void* fr, void* vw) {
    const int cur = s_cur.load(std::memory_order_acquire);
    if (cur < 0) { o_run(p, fr, vw); return; }
    Slot& S = s_sl[cur]; const int i = S.n.fetch_add(1);
    if (i >= kRec) { s_over++; o_run(p, fr, vw); return; }
    Rec& r = S.r[i]; if (!PlugName(p, r.name)) strcpy_s(r.name, "?");
    r.parent = t_parent; r.view = vw; ID3D11DeviceContext* c = CtxOk(); r.gpu = c != nullptr;
    const int up = t_parent; t_parent = i;
    if (c) c->End(S.a[i]);
    const double t0 = Qpc();
    o_run(p, fr, vw);
    r.cpu = Qpc() - t0;
    if (c) c->End(S.b[i]);
    t_parent = up;
}
bool Ready() {
    if (s_state) return s_state == 1;
    s_state = -1; s_devQ = g_dev.dev;
    if (!g_cfg.motorPatch || !ExeOk()) { Log("pasadas del motor: exe distinto o parches en memoria apagados: sin medida"); return false; }
    s_sl = new Slot[kFr]; D3D11_QUERY_DESC q = {};
    for (int f = 0; f < kFr; f++) { q.Query = D3D11_QUERY_TIMESTAMP_DISJOINT; if (FAILED(g_dev.dev->CreateQuery(&q, &s_sl[f].dis))) return false;
        q.Query = D3D11_QUERY_TIMESTAMP; for (int i = 0; i < kRec; i++) if (FAILED(g_dev.dev->CreateQuery(&q, &s_sl[f].a[i])) || FAILED(g_dev.dev->CreateQuery(&q, &s_sl[f].b[i]))) return false; }
    if (MH_CreateHook((void*)kRun, (void*)&hk_run, (void**)&o_run) != MH_OK || MH_EnableHook((void*)kRun) != MH_OK) { Log("pasadas del motor: no se pudo enganchar 0x14168d060"); return false; }
    Log("pasadas del motor: enganchado 0x14168d060 (solo mide cuando se lo piden)"); s_state = 1; return true;
}
bool ReadSlot(Slot& S) {
    D3D11_QUERY_DATA_TIMESTAMP_DISJOINT d = {}; ID3D11DeviceContext* c = g_dev.imm; const bool late = ++S.age > 30;
    if (c->GetData(S.dis, &d, sizeof d, D3D11_ASYNC_GETDATA_DONOTFLUSH) != S_OK) { if (late) s_lost++; return late; }
    const int n = (std::min)(S.n.load(), kRec); static UINT64 A[kRec], B[kRec]; static double g[kRec], gk[kRec], ck[kRec];
    for (int i = 0; i < n; i++) { g[i] = -1; gk[i] = ck[i] = 0; if (!S.r[i].gpu) continue;
        const bool ok = c->GetData(S.a[i], &A[i], 8, D3D11_ASYNC_GETDATA_DONOTFLUSH) == S_OK && c->GetData(S.b[i], &B[i], 8, D3D11_ASYNC_GETDATA_DONOTFLUSH) == S_OK;
        if (!ok) { if (!late) return false; continue; }
        if (!d.Disjoint && d.Frequency && B[i] >= A[i]) g[i] = double(B[i] - A[i]) * 1000.0 / double(d.Frequency); }
    if (d.Disjoint || !d.Frequency) { s_lost++; return true; }
    if (S.ped != s_enCurso) return true;   // es de un pedido anterior
    double top = 0;
    for (int i = 0; i < n; i++) { const int p = S.r[i].parent; if (p >= 0 && p < n) { ck[p] += S.r[i].cpu; if (g[i] > 0) gk[p] += g[i]; } else if (g[i] > 0) top += g[i]; }
    for (int i = 0; i < n; i++) { Acc& a = (*s_acc)[S.r[i].name]; a.calls++; a.cT += S.r[i].cpu; a.cO += (std::max)(0.0, S.r[i].cpu - ck[i]);
        if (g[i] >= 0) { a.gT += g[i]; a.gO += (std::max)(0.0, g[i] - gk[i]); } else a.noGpu++;
        if (std::find(a.views.begin(), a.views.end(), S.r[i].view) == a.views.end() && a.views.size() < 16) a.views.push_back(S.r[i].view); }
    s_gpuFrame += top; s_done++; return true;
}

// ---- apagado de prueba. OJO: si el juego APAGA una de estas mientras esta apagada por la prueba no se nota (el byte ya es 0) y al devolverla queda prendida
// hasta su proxima orden (cambio de camara). Si la PRENDE se ve en el cuadro siguiente y se vuelve a apagar
std::atomic<unsigned> s_off{0}; unsigned s_offNow = 0; int s_engine[kOffN] = {};
void OffPresent() {
    const unsigned want = s_off.load(); if (!want && !s_offNow) return;
    static PlugInfo L[256]; const int n = PlugList(L, 256);
    for (int k = 0; k < kOffN; k++) { const unsigned b = 1u << k; const bool w = (want & b) != 0, was = (s_offNow & b) != 0; if (!w && !was) continue;
        for (int i = 0; i < n; i++) { if (strcmp(L[i].name, kOffOk[k])) continue; unsigned char old = 0;
            if (w) { if (!PlugByte(L[i].p, 0, &old)) continue; if (!was) s_engine[k] = old; else if (old) s_engine[k] = old;   // el juego la volvio a prender en el medio
                if (!was) Log("pasadas del motor: %s apagada para la prueba (estaba %s)", kOffOk[k], old ? "prendida" : "apagada"); }
            else if (s_engine[k]) { PlugByte(L[i].p, s_engine[k], &old); Log("pasadas del motor: %s devuelta", kOffOk[k]); }
        } }
    s_offNow = want;
}
std::string Text(bool medida) {
    static PlugInfo L[256]; const int n = PlugList(L, 256); std::vector<PlugInfo> v(L, L + n);
    std::stable_sort(v.begin(), v.end(), [](const PlugInfo& a, const PlugInfo& b) { return a.phase != b.phase ? a.phase < b.phase : a.prio < b.prio; });
    auto parent = [&](const PlugInfo& q) -> std::string { char d[48]; return PlugName(q.p + 0x18, d) ? std::string(d) : std::string(); };   // +0x50 = +0x38 + 0x18
    char b[320]; std::string t;
    if (medida) { const int f = (std::max)(1, s_done); snprintf(b, sizeof b, "# cuadros medidos %d, perdidos %d, sin lugar %d; placa en las pasadas del motor %.2f ms por cuadro; cuadro completo %.2f ms (de Present a Present, con esperas)\n", s_done, s_lost, s_over.load(), s_gpuFrame / f, s_cpuFrames ? s_cpuFrame / s_cpuFrames : 0.0); t += b; }
    t += medida ? "pasada\tpadre\tprioridad\tfase\tprendida\tplaca_propio_ms\tplaca_total_ms\tcpu_propio_ms\tcpu_total_ms\tveces_por_cuadro\tvistas\tsin_marca\n" : "pasada\tpadre\tprioridad\tfase\tprendida\n";
    for (auto& q : v) { snprintf(b, sizeof b, "%s\t%s\t%d\t%d\t%d", q.name, parent(q).c_str(), q.prio, q.phase, q.on); t += b;
        if (medida) { const int f = (std::max)(1, s_done); auto it = s_acc->find(q.name); Acc z; const Acc& a = it == s_acc->end() ? z : it->second;
            snprintf(b, sizeof b, "\t%.3f\t%.3f\t%.3f\t%.3f\t%.2f\t%d\t%d", a.gO / f, a.gT / f, a.cO / f, a.cT / f, double(a.calls) / f, (int)a.views.size(), a.noGpu); t += b; }
        t += "\n"; }
    return t;
}
}   // namespace

void PasadasPresent() {   // hilo de Present, contexto inmediato
    if (!g_dev.imm || !g_dev.dev) return;
    OffPresent();
    if (s_list.exchange(false)) { const std::string t = Text(false); { std::lock_guard<std::mutex> lk(s_txMx); *s_txt = t; } s_ready = 1; }
    if (s_state == 1 && s_devQ != g_dev.dev) { s_state = -1; s_cur.store(-1); Log("pasadas del motor: cambio el dispositivo de video: sin medida hasta reiniciar"); }
    if (const int w = s_want.exchange(0); w > 0) { s_enCurso = s_ped.load(); if (Ready()) { s_left = w; s_done = s_lost = 0; s_over = 0; s_gpuFrame = s_cpuFrame = 0; s_cpuFrames = 0; s_acc->clear(); }
        else { std::lock_guard<std::mutex> lk(s_txMx); s_txt->clear(); s_ready = 1; } }
    if (s_state != 1) return;
    const int cur = s_cur.load(); static double last = 0; const double now = Qpc();
    if (cur >= 0) { s_cur.store(-1, std::memory_order_release); g_dev.imm->End(s_sl[cur].dis); s_sl[cur].age = 0; if (last > 0) { s_cpuFrame += now - last; s_cpuFrames++; } }
    last = now; bool any = false;
    for (int f = 0; f < kFr; f++) if (s_sl[f].busy) { if (ReadSlot(s_sl[f])) s_sl[f].busy = false; else any = true; }
    if (s_left > 0) {
        for (int f = 0; f < kFr; f++) if (!s_sl[f].busy) { Slot& S = s_sl[f]; S.busy = true; S.ped = s_enCurso; S.age = 0; S.n = 0; g_dev.imm->Begin(S.dis); s_cur.store(f, std::memory_order_release); s_left--; any = true; break; }
        if (!any) s_left = 0;
        s_fin = false;
    } else if (!any && !s_fin) { s_fin = true; if (s_enCurso != s_ped.load()) return; const std::string t = Text(true); { std::lock_guard<std::mutex> lk(s_txMx); *s_txt = t; } s_ready = 1; }
}
std::string PasadasPedir(int cuadros) {   // hilo del panel: 0 = solo la lista
    static std::mutex one; std::lock_guard<std::mutex> lk1(one);
    ++s_ped; s_ready = 0; if (cuadros > 0) s_want = (std::min)(cuadros, 200); else s_list = true;
    for (int i = 0; i < 2500 && !s_ready.load(); i++) Sleep(10);   // 25 s: menos que los 30 s que dura una prueba sin pedidos
    if (!s_ready.load()) { ++s_ped; s_want = 0; s_list = false; return ""; } std::lock_guard<std::mutex> lk(s_txMx); return *s_txt;
}
bool PasadasOff(const std::string& names) {   // separadas por coma; vacio = devolver todas
    unsigned m = 0; size_t i = 0;
    while (i < names.size()) { size_t e = names.find(',', i); if (e == std::string::npos) e = names.size(); const std::string n = names.substr(i, e - i); i = e + 1; bool ok = false;
        for (int k = 0; k < kOffN; k++) if (n == kOffOk[k]) { m |= 1u << k; ok = true; }
        if (!ok) return false; }
    s_off = m; return true;
}
}  // namespace fx
