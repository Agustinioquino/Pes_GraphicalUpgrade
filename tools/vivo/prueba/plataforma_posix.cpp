// Prueba del codigo en vivo en Linux (contenedor de Claude): el MISMO src/vivo_base.cpp que va en el juego, con lo de
// Windows cambiado por dlopen / senales. Sirve para probar recarga, estado, variables, ganchos y fallos sin el juego.
#include "../../../src/vivo_base.h"
#include <dlfcn.h>
#include <dirent.h>
#include <sys/stat.h>
#include <sys/mman.h>
#include <signal.h>
#include <setjmp.h>
#include <link.h>
#include <time.h>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <map>

extern float g_filas[16][4];
extern void* JuegoGanchoSlot(uint64_t dir);   // juego_falso.cpp: el "exe" llama a sus funciones por puntero

namespace vivo_plat {
void* Cargar(const std::string& r, std::string& err) { void* h = dlopen(r.c_str(), RTLD_NOW | RTLD_LOCAL); if (!h) err = dlerror(); return h; }
void* Simbolo(void* l, const char* n) { return dlsym(l, n); }
void Liberar(void* l) { if (l) dlclose(l); }
bool Fecha(const std::string& r, uint64_t& mt, uint64_t& tam) { struct stat st; if (stat(r.c_str(), &st)) return false; mt = (uint64_t)st.st_mtim.tv_sec * 1000000000ull + st.st_mtim.tv_nsec; tam = st.st_size; return true; }
bool Copiar(const std::string& de, const std::string& a) { std::ifstream i(de, std::ios::binary); std::ofstream o(a, std::ios::binary); o << i.rdbuf(); return (bool)i && (bool)o; }
std::vector<std::string> Listar(const std::string& c, const char* ext) {
    std::vector<std::string> v; DIR* d = opendir(c.c_str()); if (!d) return v;
    while (dirent* e = readdir(d)) { std::string n = e->d_name; size_t L = strlen(ext); if (n.size() > L && n.compare(n.size() - L, L, ext) == 0) v.push_back(n); }
    closedir(d); return v;
}
void CrearCarpeta(const std::string& c) { mkdir(c.c_str(), 0755); }
static thread_local sigjmp_buf t_jb; static thread_local unsigned t_cod; static thread_local uint64_t t_rip;
static void OnSig(int s, siginfo_t*, void* uc) { t_cod = s == SIGSEGV ? 0xC0000005u : (s == SIGFPE ? 0xC0000094u : 0xC000001Du); t_rip = ((ucontext_t*)uc)->uc_mcontext.gregs[REG_RIP]; siglongjmp(t_jb, 1); }
bool Protegido(void (*fn)(void*), void* arg, unsigned& cod, uint64_t& rip) {
    struct sigaction sa{}, o1, o2, o3; sa.sa_sigaction = OnSig; sa.sa_flags = SA_SIGINFO | SA_NODEFER;
    sigaction(SIGSEGV, &sa, &o1); sigaction(SIGFPE, &sa, &o2); sigaction(SIGILL, &sa, &o3);
    bool ok = true;
    if (sigsetjmp(t_jb, 1) == 0) fn(arg); else { ok = false; cod = t_cod; rip = t_rip; }
    sigaction(SIGSEGV, &o1, nullptr); sigaction(SIGFPE, &o2, nullptr); sigaction(SIGILL, &o3, nullptr);
    return ok;
}
void* MemEjecutable(size_t b) { void* p = mmap(nullptr, 4096, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); return p == MAP_FAILED ? nullptr : p; }
static void* s_detour;
int Gancho(uint64_t dir, void* detour, void** orig) { void** slot = (void**)JuegoGanchoSlot(dir); if (!slot) return 1; *orig = *slot; s_detour = detour; return 0; }
int GanchoPrender(uint64_t dir) {
    if (!*(uint64_t*)((uint8_t*)s_detour - 8)) { LogLinea("gancho prendido SIN destino: en el juego seria un cierre"); abort(); }   // el error que encontro la prueba en Windows
    *(void**)JuegoGanchoSlot(dir) = s_detour; return 0;
}
uint64_t ExeBase() { return 0x140000000ull; }
void* Device() { return nullptr; } void* Contexto() { return nullptr; }
float Fila(int f, int c) { return (f >= 0 && f < 16 && c >= 0 && c < 4) ? g_filas[f][c] : 0; }
void FilaSet(int f, int c, float v) { if (f >= 0 && f < 16 && c >= 0 && c < 4) g_filas[f][c] = v; }
void LogLinea(const char* s) { fprintf(stdout, "  LOG %s\n", s); fflush(stdout); }
double Ahora() { timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
struct Busca { void* lib; uint64_t ini, fin; };
bool RangoDeModulo(void* lib, uint64_t& ini, uint64_t& fin) {
    link_map* lm = nullptr; if (dlinfo(lib, RTLD_DI_LINKMAP, &lm) || !lm) return false;
    Busca b{nullptr, 0, 0}; b.ini = lm->l_addr;
    dl_iterate_phdr([](dl_phdr_info* i, size_t, void* d) { Busca* b = (Busca*)d; if (i->dlpi_addr != b->ini) return 0;
        uint64_t hi = 0; for (int k = 0; k < i->dlpi_phnum; k++) if (i->dlpi_phdr[k].p_type == PT_LOAD) hi = std::max<uint64_t>(hi, i->dlpi_phdr[k].p_vaddr + i->dlpi_phdr[k].p_memsz);
        b->fin = b->ini + hi; return 1; }, &b);
    ini = b.ini; fin = b.fin; return fin > ini;
}
}
