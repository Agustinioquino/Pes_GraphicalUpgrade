// PES21 FX (24/12 q6o44g, Agustin: "hay como un tiron cuando cargo la cara de Messi de cerca") QUE PASO EN CADA TIRON. Solo mide y escribe en el
// registro: cuando un cuadro tarda mas de 45 ms y mas del doble de lo normal, una linea dice cuanto fue del mod (y en que parte), cuanto del juego,
// cuanto de esperar a la placa, cuanto se leyo del disco y cuanta memoria de video entro en ese cuadro. Asi se sabe si el tiron es del mod o de
// la carga del propio juego sin tener que adivinar. Cuesta unos microsegundos por cuadro. Tope: 20 lineas por minuto.
#include "core.h"
#include <intrin.h>
#include <atomic>
#include <algorithm>
#include <cstdio>
#include <string>

namespace fx {
bool VramNow(double& useMB, double& budMB);
namespace {
constexpr int kTr = 24;
struct Tramo { const char* n; double ms; };
Tramo s_tr[kTr]; int s_trN = 0;                 // tramos de Present de mas de 1 ms de este cuadro (solo el hilo de Present)
double s_ant = 0, s_normal = 16.0, s_vram = 0, s_min = 0; int s_enMin = 0; uint64_t s_leido = 0; double s_ms = 0;
double Ms(uint64_t ciclos) {                    // ciclos del procesador a ms (se calibra solo con el reloj)
    static uint64_t c0 = __rdtsc(); static double t0 = Now(); const double t = Now();
    if (t - t0 > 0.5) s_ms = (t - t0) * 1000.0 / (double)(__rdtsc() - c0);
    return s_ms * (double)ciclos;
}
}
TironTramo::TironTramo(const char* nombre) : n(nombre), t0(Now()) {}
TironTramo::~TironTramo() { const double ms = (Now() - t0) * 1000.0; if (ms > 1.0 && s_trN < kTr) s_tr[s_trN++] = { n, ms }; }

void TironPresent(uint64_t entra, uint64_t antes, uint64_t despues) {
    const double t = Now(), dt = s_ant > 0 ? (t - s_ant) * 1000.0 : 0.0; s_ant = t;
    const double mod = Ms(antes - entra), espera = Ms(despues - antes);
    IO_COUNTERS io{}; GetProcessIoCounters(GetCurrentProcess(), &io); const uint64_t leido = io.ReadTransferCount - s_leido; s_leido = io.ReadTransferCount;
    static int cada = 0; double v = s_vram, b = 0;
    const bool tiron = dt > 45.0 && dt > 2.2 * s_normal && dt < 3000.0;   // mas de 3 s es una pantalla de carga
    if (tiron || ++cada >= 30) { cada = 0; VramNow(v, b); }
    if (tiron) {
        if (t - s_min > 60.0) { s_min = t; s_enMin = 0; }
        if (s_enMin++ < 20) {
            std::string p; char x[96]; for (int i = 0; i < s_trN; i++) { snprintf(x, sizeof x, "%s%s %.0f", i ? ", " : "", s_tr[i].n, s_tr[i].ms); p += x; }
            Log("TIRON de %.0f ms (lo normal %.0f): Present del mod %.0f ms [%s], espera a la placa %.0f, el resto (juego y dibujos) %.0f; disco %.1f MB, memoria de la placa %+.0f MB (%.0f de %.0f)",
                dt, s_normal, mod, p.empty() ? "nada de mas de 1 ms" : p.c_str(), espera, (std::max)(0.0, dt - mod - espera), leido / 1048576.0, v - s_vram, v, b);
        }
    } else if (dt > 1.0 && dt < 200.0) s_normal += 0.03 * (dt - s_normal);
    s_vram = v; s_trN = 0;
}
}   // namespace fx
