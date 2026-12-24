// PES21Menu --mirar <segundos>: COMPROBACION EN EL JUEGO ANDANDO, SOLO LECTURA (23/12).
// Agustin 23/12 (textual): "segui segui necesitamos saber todos los datos de editar jugadoor" / "segui con lo que falta".
// Lo leido en el decompilado (hallazgos/20261223_editar_botones_y_recarga.md) todavia no se vio en el juego. Este modo NO abre el
// menu, no toma el foco, no escribe ni llama nada en el juego: abre el proceso solo para leer (ReadProcessMemory desde afuera; una
// direccion mala devuelve error, no rompe nada) y anota en mirar_editar.txt, al lado del programa:
//   - el jugador en edicion (edit::Manager [exe+0x38040a8] +0xe0),
//   - la copia de apariencia que guarda el visor (edit::ModelView [exe+0x38040d0] -> [[+0x78]+0x90] = Impl, +0x430, 0x48 B) con los
//     128 datos por nombre, y cada dato que cambia mientras se mueve una fila,
//   - las marcas del visor: +0x328 partes pendientes, +0x32c partes cargadas, +0x31c pedidos, +0x320 hechos.
// Si el primer dato de la copia (id del jugador) coincide con el jugador en edicion, la cadena de punteros leida del codigo es buena.
#include <winsock2.h>
#include <windows.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
namespace fs = std::filesystem;

namespace {
struct Dato { uint16_t bit; uint8_t ancho; const char* nombre; };
const Dato kAp[128] = {
#include "editar_tabla.inc"
};
uint32_t Campo(const unsigned char* r, const Dato& d) {
    uint64_t v = 0; const unsigned o = d.bit >> 3; for (unsigned i = 0; i < 8 && o + i < 0x48; i++) v |= (uint64_t)r[o + i] << (8 * i);
    v >>= d.bit & 7; return d.ancho >= 32 ? (uint32_t)v : (uint32_t)(v & ((1ull << d.ancho) - 1));
}
const char* Parte(uint32_t b) {
    switch (b) { case 0x1: return "cara"; case 0x2: return "ojos"; case 0x4: return "pelo"; case 0x8: return "fisico"; case 0x40: return "botines / guantes";
        case 0x80: return "manga / interior"; case 0x100: return "medias"; case 0x200: return "camiseta afuera"; default: return b >= 0x800 && b <= 0x20000 ? "uniforme" : "interna"; }
}
void Partes(FILE* f, uint32_t m) { bool p = true; for (uint32_t b = 1; b; b <<= 1) if (m & b) { fprintf(f, "%s%s (0x%x)", p ? "" : ", ", Parte(b), b); p = false; } if (p) fputs("ninguna", f); }
}

int MirarEditar(HWND juego, int segundos, const fs::path& salida) {
    FILE* f = _wfopen(salida.c_str(), L"w"); if (!f) return 2;
    fputs("\xEF\xBB\xBF", f);
    fprintf(f, "Comprobacion de Editar jugador en el juego andando (solo lectura), %d segundos\n", segundos);
    DWORD pid = 0; if (juego) GetWindowThreadProcessId(juego, &pid);
    HANDLE pr = pid ? OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, FALSE, pid) : nullptr;
    if (!pr) { fputs("NO pude abrir el juego para leer (¿esta abierto?)\n", f); fclose(f); return 3; }
    auto lee = [&](uintptr_t a, void* o, size_t n) { SIZE_T k = 0; return a > 0x10000 && ReadProcessMemory(pr, (LPCVOID)a, o, n, &k) && k == n; };
    const uintptr_t exe = 0x140000000ull;
    { uint32_t lfa = 0, sello = 0; const bool ok = lee(exe + 0x3c, &lfa, 4) && lfa < 0x1000 && lee(exe + lfa + 8, &sello, 4);
      fprintf(f, "sello del exe: %08X (%s)\n", sello, ok && sello == 0x62787C6A ? "es el 1.07.02 que estudie" : "NO es el exe estudiado: no sigo");
      if ((!ok || sello != 0x62787C6A) && !GetEnvironmentVariableW(L"PES21MENU_PRUEBA_MIRAR", nullptr, 0)) { fclose(f); CloseHandle(pr); return 4; } }
    unsigned char ap[0x48] = {}, ant[0x48] = {}; bool tengo = false; uint32_t fl[4] = {}, fla[4] = { ~0u, ~0u, ~0u, ~0u }, jug = 0, juga = ~0u; uintptr_t impA = 0;
    int cambios = 0, lecturas = 0, buenas = 0, coincide = 0; uint32_t vistas328 = 0; int estado = -1;
    const DWORD t0 = GetTickCount();
    while ((int)(GetTickCount() - t0) < segundos * 1000) {
        const double t = (GetTickCount() - t0) / 1000.0; lecturas++;
        if (WaitForSingleObject(pr, 0) == WAIT_OBJECT_0) { fprintf(f, "%7.2f s: el juego se cerro\n", t); break; }
        uintptr_t mgr = 0, vt = 0, mv = 0, vtv = 0, p78 = 0, imp = 0; struct { uint16_t clase, cero; uint32_t id; } k{};
        jug = lee(exe + 0x38040a8, &mgr, 8) && lee(mgr, &vt, 8) && vt == exe + 0x2ba6ac0 && lee(mgr + 0xe0, &k, 8) && k.clase != 0xFFFF && k.id != 0xFFFFFFFF ? k.id : 0;
        if (jug != juga) { fprintf(f, "%7.2f s: jugador en edicion: %u%s\n", t, jug, mgr ? "" : " (el gestor de edicion no existe: no estas en Editar)"); juga = jug; }
        const bool visor = lee(exe + 0x38040d0, &mv, 8) && mv && lee(mv, &vtv, 8) && vtv == exe + 0x2ba7c68 && lee(mv + 0x78, &p78, 8) && p78 && lee(p78 + 0x90, &imp, 8) && imp
                        && lee(imp + 0x430, ap, 0x48) && lee(imp + 0x31c, &fl[0], 4) && lee(imp + 0x320, &fl[1], 4) && lee(imp + 0x328, &fl[2], 4) && lee(imp + 0x32c, &fl[3], 4);
        const int e = !mv ? 0 : !visor ? 1 : 2;
        if (e != estado) { fprintf(f, "%7.2f s: visor del jugador: %s\n", t, e == 0 ? "no existe todavia" : e == 1 ? "existe pero NO pude seguir sus punteros (lo leido no coincide)" : "leido"); estado = e; }
        if (!visor) { tengo = false; Sleep(50); continue; }
        buenas++; const uint32_t idCopia = Campo(ap, kAp[0]); if (jug && idCopia == jug) coincide++;
        if (!tengo || imp != impA) {
            fprintf(f, "%7.2f s: copia de apariencia del visor (jugador %u; %s con el jugador en edicion)\n", t, idCopia, jug && idCopia == jug ? "COINCIDE" : "no coincide");
            for (int i = 0; i < 128; i++) fprintf(f, "      %3d = %-5u %s\n", i, Campo(ap, kAp[i]), kAp[i].nombre);
            fputs("      partes cargadas: ", f); Partes(f, fl[3]); fputs("\n", f);
            memcpy(ant, ap, 0x48); memcpy(fla, fl, sizeof fl); tengo = true; impA = imp; continue;
        }
        if (memcmp(ant, ap, 0x48)) {
            for (int i = 0; i < 128; i++) { const uint32_t a = Campo(ant, kAp[i]), b = Campo(ap, kAp[i]); if (a != b) { fprintf(f, "%7.2f s: CAMBIO dato %3d  %u -> %u   %s\n", t, i, a, b, kAp[i].nombre); cambios++; } }
            memcpy(ant, ap, 0x48);
        }
        if (fl[2] != fla[2]) { vistas328 |= fl[2]; if (fl[2] & ~fla[2]) { fprintf(f, "%7.2f s: partes pendientes: ", t); Partes(f, fl[2]); fputs("\n", f); } else if (!fl[2]) fprintf(f, "%7.2f s: partes pendientes: ninguna (terminó)\n", t); }
        if (fl[3] != fla[3]) { fprintf(f, "%7.2f s: partes cargadas: ", t); Partes(f, fl[3]); fputs("\n", f); }
        if ((fl[0] ^ fla[0]) & 0x20000020) fprintf(f, "%7.2f s: pedidos 0x%08x, hechos 0x%08x\n", t, fl[0], fl[1]);
        memcpy(fla, fl, sizeof fl); fflush(f); Sleep(2);
    }
    fprintf(f, "\nRESUMEN: %d lecturas, %d con el visor leido, %d con el id de la copia igual al jugador en edicion, %d cambios de datos anotados, partes pendientes vistas: ", lecturas, buenas, coincide, cambios);
    Partes(f, vistas328); fputs("\n", f);
    fclose(f); CloseHandle(pr); return 0;
}
