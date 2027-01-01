// "Juego" falso para la prueba: 60 cuadros por segundo + otro hilo que llama sin parar a la funcion LuzDelSol (como los hilos
// del juego). Lee ordenes por stdin y contesta por stdout: ver | http METODO RUTA QUERY | salir. En Windows el gancho es
// MinHook de verdad y los fallos son SEH de verdad (src/vivo_plat_win.cpp, el mismo archivo que va al juego).
#include "../../../src/vivo_base.h"
#include <cstdio>
#include <cstring>
#include <thread>
#include <atomic>
#include <mutex>
#include <chrono>
#include <iostream>
#include <sstream>
#ifdef _WIN32
#include <windows.h>
#include "MinHook.h"
#define NOINLINE __declspec(noinline)
#else
#define NOINLINE __attribute__((noinline))
#endif
float g_filas[16][4] = {{1, 2, 3, 4}};
static std::atomic<int> g_modo{8};
namespace vivo_plat { int Modo() { return g_modo; } bool ExePermiteGanchos() { return true; } }
static volatile float g_uno = 1.0f;
NOINLINE float LuzDelSol(float hora) { float l = hora > 6 && hora < 19 ? 1.0f : 0.05f; for (int i = 0; i < 3; i++) l *= g_uno; return l; }
// el cargador de archivos del juego (FUN_1415acfc0): mismos argumentos y mismos lugares del objeto que lee el monitor de archivos
struct Cargador { alignas(8) uint8_t b[0x240]; char nombre[256]; };
static std::atomic<uint64_t> g_abiertos{0};
NOINLINE uint64_t AbrirArchivo(uint8_t* ld, void* paquetes, const char* ruta, int id, void*) {
    Cargador* c = (Cargador*)ld; static const char kCpk[] = "C:\\Juego\\Data\\dt36_g4.cpk"; g_abiertos++;
    auto pon = [&](int o, uint64_t v) { memcpy(ld + o, &v, 8); };
    snprintf(c->nombre, sizeof c->nombre, "%s", ruta ? ruta : "");
    const bool falta = ruta && strstr(ruta, "no_esta"), roto = ruta && strstr(ruta, "roto"), esta = paquetes && !falta && !roto;
    int donde = esta ? 7 : 0; memcpy(ld + 0x190, &donde, 4);
    pon(0x198, ruta ? (uint64_t)c->nombre : 0); pon(0x1b0, esta ? (uint64_t)kCpk : (uint64_t)c->nombre);
    pon(0x1b8, 2048); pon(0x1c0, 1000); pon(0x1a8, 5000 + (uint64_t)id * 0);
    return roto ? 0xffffffffull : 0;
}
#ifdef _WIN32
static uint64_t (*volatile g_abrir)(uint8_t*, void*, const char*, int, void*) = AbrirArchivo;
static uint64_t DirAbrir() { return (uint64_t)&AbrirArchivo - (uint64_t)GetModuleHandleW(nullptr); }
#else
static std::atomic<uint64_t (*)(uint8_t*, void*, const char*, int, void*)> g_abrir{AbrirArchivo};
static uint64_t DirAbrir() { return 0x15acfc0; }
#endif
static uint64_t Abrir(const char* ruta, int id, bool paquetes) { static thread_local Cargador c; uint64_t (*f)(uint8_t*, void*, const char*, int, void*) = g_abrir; return f(c.b, paquetes ? &c : nullptr, ruta, id, nullptr); }
#ifdef _WIN32
static float (*volatile g_luz)(float) = LuzDelSol;
namespace vivo_plat {
void* Device() { return nullptr; } void* Contexto() { return nullptr; }
float Fila(int f, int c) { return (f >= 0 && f < 16 && c >= 0 && c < 4) ? g_filas[f][c] : 0; }
void FilaSet(int f, int c, float v) { if (f >= 0 && f < 16 && c >= 0 && c < 4) g_filas[f][c] = v; }
void LogLinea(const char* s) { printf("LOG %s\n", s); fflush(stdout); }
double Ahora() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
}
static LONG CALLBACK Veh(EXCEPTION_POINTERS* e) { if (e->ExceptionRecord->ExceptionCode == EXCEPTION_ACCESS_VIOLATION) vivo::FalloEnDireccion((uint64_t)e->ExceptionRecord->ExceptionAddress, e->ExceptionRecord->ExceptionCode); return EXCEPTION_CONTINUE_SEARCH; }
static uint64_t DirLuz() { return (uint64_t)&LuzDelSol - (uint64_t)GetModuleHandleW(nullptr); }
#else
static std::atomic<float (*)(float)> g_luz{LuzDelSol};
void* JuegoGanchoSlot(uint64_t dir) { return dir == 0x141234000ull ? (void*)&g_luz : dir == 0x1415acfc0ull ? (void*)&g_abrir : nullptr; }
static uint64_t DirLuz() { return 0x1234000; }
#endif
static float Luz(float h) { float (*f)(float) = g_luz; return f(h); }

int main(int, char** argv) {
#ifdef _WIN32
    MH_Initialize(); AddVectoredExceptionHandler(0, Veh);
#endif
    vivo::Iniciar(argv[1]);
    std::atomic<bool> fin{false}; std::atomic<uint64_t> llamadas{0}, raras{0};
    std::thread sim([&] { while (!fin) { float v = Luz(12); llamadas++; if (!(v >= 0 && v <= 8)) raras++; if (llamadas % 64 == 0) std::this_thread::yield(); } });
    std::mutex mx; std::string texto; std::atomic<int> cuadro{0};
    std::thread dibujo([&] { std::vector<vivo::TextoCuadro> d; while (!fin) { vivo::Cuadro(); vivo::TomarDibujos(d); { std::lock_guard<std::mutex> lk(mx); texto = "-"; for (auto& x : d) if (!x.rect) { texto = x.s; break; } } cuadro++; std::this_thread::sleep_for(std::chrono::milliseconds(16)); } });
    printf("LISTO %llx %llx\n", (unsigned long long)DirLuz(), (unsigned long long)DirAbrir()); fflush(stdout);
    std::string l;
    while (std::getline(std::cin, l)) {
        while (!l.empty() && (l.back() == '\r' || l.back() == '\n')) l.pop_back();
        if (l == "salir") break;
        if (l.rfind("modo ", 0) == 0) { g_modo = atoi(l.c_str() + 5); printf("R {}\n"); }
        else if (l.rfind("abrir ", 0) == 0) { const uint64_t a = g_abiertos; const uint64_t r = l[6] == '#' ? Abrir(nullptr, atoi(l.c_str() + 7), true) : Abrir(l.c_str() + 6, -1, l[7] != ':'); printf("R {\"r\":%llu,\"veces\":%llu}\n", (unsigned long long)r, (unsigned long long)(g_abiertos - a)); }
        else if (l.rfind("fila ", 0) == 0) { int f = 0, c = 0; float v = 0; const int n = sscanf(l.c_str() + 5, "%d %d %f", &f, &c, &v); if (n == 3) g_filas[f][c] = v; printf("R {\"viva\":%g,\"guardar\":%g}\n", g_filas[f][c], vivo::FilaParaGuardar(f, c, g_filas[f][c])); }
        else if (l.rfind("panel ", 0) == 0) { int f = 0, c = 0; float v = 0; sscanf(l.c_str() + 6, "%d %d %f", &f, &c, &v); vivo::AnotarFila("panel", f, c, g_filas[f][c], v); g_filas[f][c] = v; printf("R {}\n"); }
        else if (l == "raro") { const uint64_t r = Abrir("/Assets/raro_\xff\xfe\xf1.bin", -1, true); printf("R {\"r\":%llu}\n", (unsigned long long)r); }   // nombre que no es UTF-8
        else if (l.rfind("rafaga ", 0) == 0) {   // 4 hilos de carga a la vez
            const int n = atoi(l.c_str() + 7); std::vector<std::thread> v; std::atomic<int> malos{0};
            for (int h = 0; h < 4; h++) v.emplace_back([&, h] { char b[96]; for (int i = 0; i < n; i++) { snprintf(b, sizeof b, "/Assets/rafaga/h%d/%05d.ftex", h, i); if (Abrir(b, -1, true) != 0) malos++; if (i % 8 == 7) std::this_thread::sleep_for(std::chrono::milliseconds(1)); } });
            for (auto& t : v) t.join();
            printf("R {\"malos\":%d}\n", malos.load());
        }
        else if (l == "ver") { std::lock_guard<std::mutex> lk(mx); printf("R {\"luz\":%.3f,\"texto\":\"%s\",\"cuadro\":%d,\"llamadas\":%llu,\"raras\":%llu,\"vivo\":%s}\n", Luz(12), texto.c_str(), cuadro.load(), (unsigned long long)llamadas.load(), (unsigned long long)raras.load(), vivo::Json().c_str()); }
        else { std::istringstream is(l); std::string h, m, r, q; is >> h >> m >> r >> q; int c = 0; std::string o = vivo::Http(m, r, q, "", c); printf("R %s\n", o.c_str()); }
        fflush(stdout);
    }
    fin = true; sim.join(); dibujo.join(); puts("FIN"); return 0;
}
