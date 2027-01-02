// PES21 FX - (13/12 hpl6ke) BOKEH CON LA LENTE REAL DEL MOTOR: el desenfoque de profundidad del juego (PluginDepthOfField) ya
// calcula una lente fisica con los datos de la camara; el "Bokeh real (lente)" del mod usaba un radio fijo a mano (y137) y no la miraba.
//
// Lo que hace el exe (CONFIRMADO, decompilado 1.07.02 + bytes leidos de la base Ghidra con exe.py, 13/12):
//  - fox::gr::PluginDepthOfField::vf8 (0x1416ae200, plugin, ?, vista): camara = vista+0x4a0. Distancia focal f = cam+0xfc (mm) * 0.001
//    -> plugin+0x80 (m). Si plugin+0x90 = 0 (la camara manda): numero f N = cam+0x110 -> plugin+0x84 y distancia de enfoque cam+0xf4
//    -> plugin+0x6c (m) (FUN_1416ae460). Coeficiente del circulo de confusion plugin+0x8c = f^2 / (N (fd - f)) (lente delgada).
//    plugin+0x74 = cam+0x12c, plugin+0x78 = cam+0x130, plugin+0x70 = 100. Con el DOF prendido (DAT_14374f844 y DAT_14374f83c) arma
//    plugin+0x68 = FUN_1416ae160 (escala del desenfoque en px) y dibuja (composicion final = PS b9d609bc416e6858, reemplazado por el mod).
//  - Lente delgada: diametro del circulo de confusion en el sensor c(z) = f^2 / (N (fd - f)) * |z - fd| / z. El alto del sensor sale de
//    la misma camara: 2 f tan(fovY / 2). Radio en pantalla (fraccion del alto) = c / (2 * 2 f tan(fovY/2)) = K |z - fd| / z / (4 tan(fovY/2))
//    con K = f / (N (fd - f)). Lejos (z -> infinito) tiende a K / (4 tan(fovY/2)).
//
// Que hace esto: gancho en PluginDepthOfField::vf8; despues del original lee f, N, fd del plugin y publica la fila 632 (era 630) (la escribe la DLL,
// no va al ini): x = K (0 = sin dato), y = fd (m), z = N, w = 1 si el dato es de los ultimos 0.5 s. El PS b9d609bc (Bokeh real, x137) con
// w137 = 0 calcula el radio de cada pixel con la profundidad real y esta lente (y137 queda como tope); w137 = 1 = el radio a mano de antes.
// Reconstruccion nuestra; no es el fuente de Konami.
#include "core.h"
#include <MinHook.h>
#include <atomic>
#include <cmath>
#include <cstring>

namespace fx {

static const unsigned kStamp = 0x62787C6A;
static const uintptr_t kDofVf8 = 0x1416ae200ull;   // fox::gr::PluginDepthOfField::vf8
// mov [rsp+8],rbx / mov [rsp+10h],rbp / mov [rsp+18h],rsi / push rdi / sub rsp,20h / mov rbx,[r8+4A0h]
static const unsigned char kSig[] = { 0x48, 0x89, 0x5c, 0x24, 0x08, 0x48, 0x89, 0x6c, 0x24, 0x10, 0x48, 0x89, 0x74, 0x24, 0x18, 0x57,
                                      0x48, 0x83, 0xec, 0x20, 0x49, 0x8b, 0x98, 0xa0, 0x04, 0x00, 0x00 };
static const uintptr_t kDofOn1 = 0x14374f844ull, kDofOn2 = 0x14374f83cull;   // el vf8 solo dibuja con los dos prendidos

typedef void(__fastcall* Vf8Fn)(void*, void*, void*);
static Vf8Fn o_vf8 = nullptr;
static bool s_tried = false, s_hookOk = false;
static std::atomic<int> s_calls{0}, s_good{0}, s_on{0};
static std::atomic<double> s_lastT{-100.0};
struct Lens { float f, N, fd, K, scale68, p78; bool on; };
static Lens s_lens{}; static std::atomic<bool> s_have{false};

static bool Readable(const void* p, size_t n) {
    MEMORY_BASIC_INFORMATION mi{};
    if (!p || !VirtualQuery(p, &mi, sizeof mi) || mi.State != MEM_COMMIT || (mi.Protect & (PAGE_NOACCESS | PAGE_GUARD))) return false;
    return (uintptr_t)p + n <= (uintptr_t)mi.BaseAddress + mi.RegionSize;
}
static bool ReadLens(void* plugin, Lens& L) {
    __try {
        const char* p = (const char*)plugin;
        L.fd = *(volatile float*)(p + 0x6c); L.f = *(volatile float*)(p + 0x80); L.N = *(volatile float*)(p + 0x84);
        L.scale68 = *(volatile float*)(p + 0x68); L.p78 = *(volatile float*)(p + 0x78);
        L.on = *(volatile unsigned char*)kDofOn1 != 0 && *(volatile int*)kDofOn2 != 0;
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
static void __fastcall hk_vf8(void* plugin, void* a2, void* view) {
    o_vf8(plugin, a2, view);
    s_calls.fetch_add(1, std::memory_order_relaxed);
    Lens L{};
    if (!plugin || !ReadLens(plugin, L)) return;
    // solo valores con sentido: lente de 5 mm a 2 m, f/0.7 a f/64, enfoque mas alla de la lente y a menos de 5 km
    bool ok = std::isfinite(L.f) && std::isfinite(L.N) && std::isfinite(L.fd) && L.f > 0.005f && L.f < 2.0f && L.N > 0.7f && L.N < 64.0f &&
              L.fd > L.f * 1.01f && L.fd < 5000.0f;
    if (!ok) return;
    L.K = L.f / (L.N * (L.fd - L.f));
    s_lens = L; s_have = true; s_lastT = Now();
    s_good.fetch_add(1, std::memory_order_relaxed); if (L.on) s_on.fetch_add(1, std::memory_order_relaxed);
}
static void Install() {
    s_tried = true;
    if (!g_cfg.motorPatch) { Log("bokeh del motor: parches en memoria apagados (motor = 0): bokeh con el radio a mano"); return; }
    HMODULE mod = GetModuleHandleW(nullptr);
    auto dos = (const IMAGE_DOS_HEADER*)mod; auto nt = (const IMAGE_NT_HEADERS64*)((const char*)mod + dos->e_lfanew);
    if ((uintptr_t)mod != 0x140000000ull || nt->FileHeader.TimeDateStamp != kStamp) { Log("bokeh del motor: exe distinto: sin gancho (radio a mano)"); return; }
    if (!Readable((const void*)kDofVf8, sizeof kSig) || memcmp((const void*)kDofVf8, kSig, sizeof kSig) != 0) { Log("bokeh del motor: firma de PluginDepthOfField::vf8 distinta: sin gancho"); return; }
    if (MH_CreateHook((void*)kDofVf8, (void*)&hk_vf8, (void**)&o_vf8) == MH_OK && MH_EnableHook((void*)kDofVf8) == MH_OK) { s_hookOk = true; Log("bokeh del motor: gancho en PluginDepthOfField::vf8 ok"); }
    else Log("bokeh del motor: no se pudo enganchar 0x1416ae200");
}

// Present: publica la fila 632 (era 630) y cada 30 s anota la lente que usa el juego
void DofPresent() {
    if (!s_tried) Install();
    float* Q = g_cfg.live[632];
    const double t = Now();
    const bool fresh = s_have.load() && t - s_lastT.load() < 0.5;
    if (fresh) { const Lens L = s_lens; Q[0] = L.K; Q[1] = L.fd; Q[2] = L.N; Q[3] = 1.0f; }
    else { Q[3] = 0.0f; }
    static double logT = 0.0;
    if (t - logT >= 30.0) {
        logT = t;
        const int c = s_calls.exchange(0), g = s_good.exchange(0), on = s_on.exchange(0);
        if (c || s_hookOk) {
            const Lens L = s_lens;
            Log("bokeh del motor (30 s): PluginDepthOfField %d llamadas, %d con lente valida, %d con el DOF prendido | ultima: f %.0f mm, f/%.1f, enfoque %.2f m, K %.5f, escala del juego %.2f, cam+0x130 %.2f | %s",
                c, g, on, L.f * 1000.0f, L.N, L.fd, L.K, L.scale68, L.p78,
                fresh ? "el bokeh usa la lente del juego (w137 = 0)" : (s_hookOk ? "sin dato fresco: el bokeh usa el radio a mano" : "sin gancho"));
        }
    }
}

}  // namespace fx
