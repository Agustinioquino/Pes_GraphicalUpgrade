// PES21 FX (31/12 tc7k1c) - SOMBRA DEL ESTADIO DEL PROPIO MOTOR (fila 913). Agustin 31/12 17:21: "mas opciones de mezclar las sombras originales del
// motor y recalcularlas en tiempo real o con mejor calidad". Leido por el hilo de decompilacion (28/12, hallazgos/20261228_parametros_sombras_sol_materiales):
// la sombra de las tribunas sobre la cancha NO sale de las cascadas: es una sombra aparte ("PrecomputeShadow") que el juego dibuja UNA vez, corrida una
// fraccion de pixel en cada pasada (Halton), y promedia. Solo la rehace cuando alguien marca "sucio" en su administrador (DAT_143756950, 0xb0 bytes):
//   +0x7c radio del desenfoque, +0x9c cantidad de pasadas (4 de fabrica), +0xa0 prendida, +0xa1 sucio.
// Aca NO se engancha nada: se escriben esos numeros del administrador (los mismos que escribe el archivo de luz del estadio) y se marca "sucio".
// Fila 913: x pasadas (0 = las del juego; 16 = borde mas limpio; cuesta solo mientras se rehace)
//           y desenfoque (0 y 1 = el del estadio, 0.5 = la mitad: mas nitida; 2 = el doble)
//           z rehacerla cada N cuadros (0 = como el juego: solo al entrar o cambiar la hora; sirve con el sol libre / el sol por estadio en movimiento)
//           w la escribe la DLL: 1 = el estadio tiene esta sombra prendida
// Si el estadio carga de nuevo sus valores (otro partido, otra hora) se toman esos como base. Con la fila en 0 vuelve todo a lo del estadio.
#include "core.h"
#include <algorithm>
#include <cmath>
#include <cstring>

namespace fx {

static const unsigned kStampSm = 0x62787C6A;
static const uintptr_t kAdmPtr = 0x143756950ull;
struct SmVals { float blur; unsigned n; unsigned char on; };
static bool SmRead(SmVals& v, unsigned char*& adm) {
    __try {
        adm = *(unsigned char**)kAdmPtr; if (!adm || (uintptr_t)adm < 0x10000ull || ((uintptr_t)adm & 7)) return false;
        memcpy(&v.blur, adm + 0x7c, 4); memcpy(&v.n, adm + 0x9c, 4); v.on = adm[0xa0]; return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
static bool SmWrite(unsigned char* adm, const SmVals* v, bool dirty) {
    __try { if (v) { memcpy(adm + 0x7c, &v->blur, 4); memcpy(adm + 0x9c, &v->n, 4); } if (dirty) adm[0xa1] = 1; return true; }
    __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
static bool SmSane(const SmVals& v) { return std::isfinite(v.blur) && v.blur >= 0.0f && v.blur <= 64.0f && v.n >= 1 && v.n <= 256 && v.on <= 1; }

void SombraMotorPresent() {
    static int state = 0;   // 0 sin mirar, 1 listo, -1 no se puede
    static SmVals base{}, put{}; static bool haveBase = false, wrote = false; static unsigned long long frame = 0; static int redo = 0, bad = 0;
    g_cfg.live[913][3] = 0.0f; ++frame;
    if (state == 0) {
        HMODULE mod = GetModuleHandleW(nullptr); auto dos = (const IMAGE_DOS_HEADER*)mod; auto nt = (const IMAGE_NT_HEADERS64*)((const char*)mod + dos->e_lfanew);
        state = (g_cfg.motorPatch && (uintptr_t)mod == 0x140000000ull && nt->FileHeader.TimeDateStamp == kStampSm) ? 1 : -1;
        Log(state > 0 ? "sombra del estadio del motor: lista (fila 913)" : "sombra del estadio del motor: exe distinto o parches en memoria apagados: queda la del juego");
    }
    if (state < 0) return;
    SmVals cur{}; unsigned char* adm = nullptr;
    if (!SmRead(cur, adm)) { haveBase = false; wrote = false; return; }
    if (!SmSane(cur)) { ++bad; haveBase = false; wrote = false; return; }
    // lo que hay no es lo que puse: lo cargo el estadio (otro partido u otra hora) -> base nueva
    if (!haveBase || !wrote || cur.blur != put.blur || cur.n != put.n) { base = cur; haveBase = true; wrote = false; }
    g_cfg.live[913][3] = cur.on ? 1.0f : 0.0f;
    const float x = g_cfg.live[913][0], y = g_cfg.live[913][1], z = g_cfg.live[913][2];
    SmVals want = base;
    if (!g_cfg.bypass) {
        if (std::isfinite(x) && x >= 0.5f) want.n = (unsigned)(std::min)(x + 0.5f, 64.0f);
        if (std::isfinite(y) && y > 0.0f) want.blur = (std::min)(base.blur * (std::min)(y, 8.0f), 64.0f);
    }
    if (want.blur != cur.blur || want.n != cur.n) {
        if (SmWrite(adm, &want, true)) { put = want; wrote = want.blur != base.blur || want.n != base.n; ++redo; }
    } else if (!g_cfg.bypass && std::isfinite(z) && z >= 0.5f && cur.on) {
        // el motor toma la cantidad de pasadas en cada una (FUN_1416c0410 copia +0x9c) y arranca de cero al rehacer: nunca antes de terminar el promedio
        const unsigned long long c = (std::max)((unsigned long long)(std::min)(z + 0.5f, 600.0f), 2ull * want.n + 4ull);
        if (frame % c == 0 && SmWrite(adm, nullptr, true)) ++redo;
    }
    static double logT = 0.0; const double t = Now(); if (t - logT < 30.0) return; logT = t;
    if (redo || bad || wrote) Log("sombra del estadio del motor (30 s): %s, del estadio %u pasadas y desenfoque %.2f, ahora %u y %.2f (fila 913), rehecha %d veces%s",
        cur.on ? "prendida" : "APAGADA en este estadio (la fila 913 no cambia nada)", base.n, base.blur, cur.n, cur.blur, redo, bad ? ", hubo valores raros sin tocar" : "");
    redo = 0; bad = 0;
}

}  // namespace fx
