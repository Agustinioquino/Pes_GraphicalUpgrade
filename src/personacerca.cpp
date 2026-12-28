// PES21 FX (27/12 tc7k1c) - PERSONAS PEGADAS A LA CAMARA SIN PARPADEAR (fila 910). Agustin 26/12 06:49: "al hacer zoom o mover la camara, alguans
// cosas se descargan, o se mueven ... como no deberian"; en los videos del 27/12 el arbitro y un jugador cercano estaban en un cuadro y en el siguiente no.
// El juego lo hace a proposito en las camaras de repeticion (Baja, Alta, Caminando): SceneCharacterNode::vf2 (0x141a269f0) esconde ENTERA a la persona
// cuyo cuerpo queda a menos de (plano cercano + 0.78 x su radio) de la camara, con la cuenta 0x1419b0720 (bool, rcx = datos de la camara, rdx = punto,
// xmm2 = radio). Un solo limite, sin margen: con la camara moviendose cerca de ese limite la persona entra y sale cuadro por cuadro.
// Aca se la sigue escondiendo en el mismo lugar, pero para volver tiene que alejarse x910 metros mas. No se toca nada del juego en memoria.
// Fila 910: x metros de margen para volver (0 = como el juego)
#include "core.h"
#include <MinHook.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstring>
#include <mutex>

namespace fx {

static const unsigned kStampPc = 0x62787C6A;
static const uintptr_t kCerca = 0x1419b0720ull;
static const unsigned char kCercaA[9] = { 0x48,0x83,0xec,0x38,0x0f,0x29,0x74,0x24,0x20 }, kCercaB[10] = { 0x45,0x32,0xc0,0x0f,0x28,0xf2,0x83,0x79,0x10,0x01 };   // +0 y +0x18
typedef bool(__fastcall* CercaFn)(void*, const float*, float);
static CercaFn o_cerca = nullptr;
static std::atomic<float> s_margen{0.0f};
static std::atomic<int> s_frame{0}, s_escond{0}, s_sost{0}, s_vueltas{0};
struct Oculta { float p[3]; int f; };
static std::mutex s_ocMx; static Oculta s_oc[8] = {};   // las escondidas en los ultimos cuadros, por lugar (el nodo no llega como dato)

static bool __fastcall hk_cerca(void* cam, const float* p, float r) {
    const bool juego = o_cerca(cam, p, r); const float m = s_margen.load(std::memory_order_relaxed);
    if (!(m > 0.0f) || !p || !std::isfinite(p[0] + p[1] + p[2])) return juego;
    const int f = s_frame.load(std::memory_order_relaxed);
    std::lock_guard<std::mutex> lk(s_ocMx);
    Oculta* o = nullptr; Oculta* libre = &s_oc[0]; float mejor = 0.6f * 0.6f;   // la misma persona de un cuadro al otro se corre mucho menos que 60 cm
    for (auto& q : s_oc) {
        if (q.f < libre->f) libre = &q;
        if (q.f <= 0 || f - q.f > 3 || f < q.f) continue;
        const float dx = q.p[0] - p[0], dy = q.p[1] - p[1], dz = q.p[2] - p[2], d = dx * dx + dy * dy + dz * dz;
        if (d < mejor) { mejor = d; o = &q; }
    }
    bool esc = juego;
    if (!esc && o) { esc = o_cerca(cam, p, r + m); if (esc) s_sost.fetch_add(1, std::memory_order_relaxed); else { o->f = 0; s_vueltas.fetch_add(1, std::memory_order_relaxed); } }
    if (esc) { s_escond.fetch_add(1, std::memory_order_relaxed); Oculta* w = o ? o : libre; memcpy(w->p, p, 12); w->f = f; }
    return esc;
}
static bool Bytes(uintptr_t a, const unsigned char* b, size_t n) { __try { return memcmp((const void*)a, b, n) == 0; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }
static void InstallPc() {
    if (!g_cfg.motorPatch) return;
    HMODULE mod = GetModuleHandleW(nullptr); auto dos = (const IMAGE_DOS_HEADER*)mod; auto nt = (const IMAGE_NT_HEADERS64*)((const char*)mod + dos->e_lfanew);
    if ((uintptr_t)mod != 0x140000000ull || nt->FileHeader.TimeDateStamp != kStampPc || !Bytes(kCerca, kCercaA, sizeof kCercaA) || !Bytes(kCerca + 0x18, kCercaB, sizeof kCercaB)) {
        Log("personas pegadas a la camara: exe distinto: queda como el juego"); return; }
    if (MH_CreateHook((void*)kCerca, (void*)&hk_cerca, (void**)&o_cerca) == MH_OK && MH_EnableHook((void*)kCerca) == MH_OK) Log("personas pegadas a la camara: enganchado (fila 910)");
    else Log("personas pegadas a la camara: no se pudo enganchar 0x1419b0720: queda como el juego");
}
void PersonaCercaPresent() {
    static bool tried = false; if (!tried) { tried = true; InstallPc(); }
    s_frame.fetch_add(1, std::memory_order_relaxed);
    const float x = g_cfg.live[910][0]; s_margen.store(g_cfg.bypass || !std::isfinite(x) || x <= 0.0f ? 0.0f : (std::min)(x, 2.0f), std::memory_order_relaxed);
    static double logT = 0.0; const double t = Now(); if (t - logT < 30.0) return; logT = t;
    const int e = s_escond.exchange(0), s = s_sost.exchange(0), v = s_vueltas.exchange(0);
    if (e || v) Log("personas pegadas a la camara (30 s): %d veces escondidas, %d de esas por el margen (sin el habrian vuelto en ese cuadro), %d vueltas; margen %.2f m (x910)", e, s, v, s_margen.load());
}

}  // namespace fx
