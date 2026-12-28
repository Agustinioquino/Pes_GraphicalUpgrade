// PES21 FX (27/12 tc7k1c) - REBOTE DEL ESTADIO DEL PROPIO MOTOR (fila 908). Agustin paso los hallazgos del hilo de decompilacion ("ok tenemo rayos y
// cambios de luz pasalo al otro hilo a ber que puede hacer con eso"): el juego ya calcula en vivo la luz que rebota en el estadio (Enlighten, con el sol,
// los focos y el cielo) y la reparte en una pasada de pantalla desde las sondas del estadio. En vez de sumar otro rebote encima, esto regula ESE.
//   PluginEnlighten::vf8 0x1416f9b30 arma en su pila un bloque con las 5 texturas de volumen y la fuerza (+0x54, enlightenOutputScale del estadio) y llama
//   a EnlightenPppiRenderer::vf5 0x141796240, que lo manda a la placa. Se cambia SOLO la entrada 5 de la vtable (0x142a320e0): sin tocar codigo, y el
//   bloque vive un cuadro, asi que no queda nada escrito en el juego. Sin costo de placa: es la misma pasada con otro numero.
// Fila 908: x fuerza (0 = la del juego, 1 = igual, 2 = el doble, negativo = sin rebote del motor)
//          y cada cuantos cuadros se lo obliga a recalcular (0 = como el juego: 3 cuadros cuando cambia una luz; 1 a 3 = siempre). Agustin 27/12 21:29:
//            "deberias usar el del juego forzarlo a recalcularse siempre que pueda, y apoyar con raytracing o otras formas"
//            El motor (0x1416f6490) compara la huella de TODAS las luces; se le cambia la que devuelve el sol (DirectionalLightSource::vf14, entrada 14
//            de su vtable 0x142a0add8), que solo se usa para eso: la luz en si no se toca. Cuesta procesador: medir los ms por cuadro
//          z los rayos de apoyo (619b, 0 = se suman enteros encima, 1 = solo la diferencia contra el centro de la cancha), w la escribe la DLL: 1 = hay rebote del motor
// El sol libre y el sol por estadio (858 / 903) mueven el sol del motor: el rebote los sigue solo (el motor recalcula cuando cambia una luz).
#include "core.h"
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstring>

namespace fx {

static const unsigned kStampRb = 0x62787C6A;
static const uintptr_t kPppiSlot5 = 0x142a320e0ull + 5 * 8, kPppiVf5 = 0x141796240ull;
typedef void(__fastcall* PppiFn)(void*, void*, char*);
static PppiFn o_pppi = nullptr;
static std::atomic<float> s_mul{1.0f}, s_last{-1.0f};
static std::atomic<int> s_calls{0}, s_bad{0};

static const uintptr_t kSolSlot14 = 0x142a0add8ull + 14 * 8, kSolVf14 = 0x1421ca0b0ull;
typedef unsigned long long(__fastcall* HuellaFn)(void*);
static HuellaFn o_huella = nullptr;
static std::atomic<unsigned long long> s_sal{0};
static std::atomic<int> s_huellas{0}, s_viva{0};
// la sal va multiplicada por la direccion de la luz: el motor junta las huellas con XOR y dos soles con la misma sal se anularian
static unsigned long long __fastcall hk_huella(void* sol) {
    const unsigned long long s = s_sal.load(std::memory_order_relaxed); s_huellas.fetch_add(1, std::memory_order_relaxed);
    return s ? o_huella(sol) ^ (s * 0x9E3779B97F4A7C15ull * (((unsigned long long)(uintptr_t)sol >> 3) | 1ull)) : o_huella(sol);
}
static void __fastcall hk_pppi(void* self, void* view, char* data) {
    s_calls.fetch_add(1, std::memory_order_relaxed); s_viva.store(60, std::memory_order_relaxed);
    if (data) {
        float v; memcpy(&v, data + 0x54, 4);
        if (std::isfinite(v) && v >= 0.0f && v < 1000.0f) { s_last.store(v, std::memory_order_relaxed); const float m = s_mul.load(std::memory_order_relaxed); if (m != 1.0f) { v *= m; memcpy(data + 0x54, &v, 4); } }
        else s_bad.fetch_add(1, std::memory_order_relaxed);
    }
    o_pppi(self, view, data);
}
static bool SlotIs(uintptr_t slot, uintptr_t fn) { __try { return *(const uintptr_t*)slot == fn; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }
static void InstallRb() {
    if (!g_cfg.motorPatch) { Log("rebote del motor: parches en memoria apagados (motor = 0): queda el del juego"); return; }
    HMODULE mod = GetModuleHandleW(nullptr); auto dos = (const IMAGE_DOS_HEADER*)mod; auto nt = (const IMAGE_NT_HEADERS64*)((const char*)mod + dos->e_lfanew);
    if ((uintptr_t)mod != 0x140000000ull || nt->FileHeader.TimeDateStamp != kStampRb || !SlotIs(kPppiSlot5, kPppiVf5)) { Log("rebote del motor: exe distinto o entrada ocupada: queda el del juego"); return; }
    DWORD old; void** s = (void**)kPppiSlot5; o_pppi = (PppiFn)kPppiVf5;
    if (!VirtualProtect(s, 8, PAGE_READWRITE, &old)) { Log("rebote del motor: no se pudo cambiar la entrada: queda el del juego"); return; }
    InterlockedExchangePointer(s, (void*)&hk_pppi); VirtualProtect(s, 8, old, &old);
    bool h = false;
    if (SlotIs(kSolSlot14, kSolVf14)) { void** q = (void**)kSolSlot14; o_huella = (HuellaFn)kSolVf14;
        if (VirtualProtect(q, 8, PAGE_READWRITE, &old)) { InterlockedExchangePointer(q, (void*)&hk_huella); VirtualProtect(q, 8, old, &old); h = true; } }
    Log("rebote del motor: enganchado (fila 908)%s", h ? "" : ", sin poder forzar el recalculo (y908)");
}
// Present: la fuerza pedida, y cada 30 s si el estadio de verdad tiene este rebote
void ReboteMotorPresent() {
    static bool tried = false; const float x = g_cfg.live[908][0];
    if (!tried) { tried = true; InstallRb(); }
    s_mul.store(g_cfg.bypass || x == 0.0f || !std::isfinite(x) ? 1.0f : x < 0.0f ? 0.0f : (std::min)(x, 8.0f), std::memory_order_relaxed);
    // y: la sal cambia cada N cuadros y el motor ve "otra luz". En 0 vuelve la huella real (un recalculo mas y listo)
    { const float y = g_cfg.live[908][1]; static unsigned long long n = 0, sal = 0; ++n;
      if (g_cfg.bypass || !(y >= 0.5f)) s_sal.store(0, std::memory_order_relaxed);
      else { const unsigned long long c = (unsigned long long)(std::min)(y + 0.5f, 600.0f); if (n % c == 0 || !s_sal.load(std::memory_order_relaxed)) s_sal.store(++sal, std::memory_order_relaxed); } }
    { const int v = s_viva.load(std::memory_order_relaxed); if (v > 0) s_viva.store(v - 1, std::memory_order_relaxed); g_cfg.live[908][3] = v > 0 && s_mul.load() > 0.0f && s_last.load() > 0.0f ? 1.0f : 0.0f; }
    static double logT = 0.0; static int was = -1; const double t = Now(); if (!o_pppi || t - logT < 30.0) return; logT = t;
    const int c = s_calls.exchange(0), b = s_bad.exchange(0), hu = s_huellas.exchange(0); if (!c && was == 0) return; was = c ? 1 : 0;
    if (c) Log("rebote del motor (30 s): %d pasadas, fuerza del estadio %.3f x %.2f (fila 908), recalculo forzado cada %.0f cuadros (0 = no), %d consultas de la luz del sol%s", c, s_last.load(), s_mul.load(), g_cfg.live[908][1], hu, b ? ", con valores raros sin tocar" : "");
    else Log("rebote del motor (30 s): esta escena no usa el rebote del motor (el estadio no trae sus datos): la fila 908 no cambia nada");
}

}  // namespace fx
