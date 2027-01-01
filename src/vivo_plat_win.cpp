// vivo_plat_win.cpp - codigo en vivo: lo de Windows puro (cargar DLL, SEH, MinHook). SIN core.h a proposito: este mismo
// archivo se prueba en un Windows real con un juego falso (tools/vivo/prueba/prueba_win.py, CI "vivo") antes de ir al juego.
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <psapi.h>
#include <cstdio>
#include "MinHook.h"
#include "vivo_base.h"

static std::wstring W(const std::string& s) {
    if (s.empty()) return L"";
    int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0);
    std::wstring w(n, L'\0'); MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), &w[0], n);
    for (auto& c : w) if (c == L'/') c = L'\\';
    return w;
}
static std::string U8(const std::wstring& w) {
    if (w.empty()) return "";
    int n = WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), nullptr, 0, nullptr, nullptr);
    std::string s(n, '\0'); WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), &s[0], n, nullptr, nullptr); return s;
}

namespace vivo_plat {
void* Cargar(const std::string& ruta, std::string& err) {
    HMODULE h = LoadLibraryExW(W(ruta).c_str(), nullptr, LOAD_WITH_ALTERED_SEARCH_PATH);
    if (!h) { char b[64]; snprintf(b, sizeof b, "LoadLibrary error %lu", GetLastError()); err = b; }
    return h;
}
void* Simbolo(void* lib, const char* n) { return (void*)GetProcAddress((HMODULE)lib, n); }
void Liberar(void* lib) { if (lib) FreeLibrary((HMODULE)lib); }
bool Fecha(const std::string& ruta, uint64_t& mt, uint64_t& tam) {
    WIN32_FILE_ATTRIBUTE_DATA a{};
    if (!GetFileAttributesExW(W(ruta).c_str(), GetFileExInfoStandard, &a)) return false;
    mt = ((uint64_t)a.ftLastWriteTime.dwHighDateTime << 32) | a.ftLastWriteTime.dwLowDateTime;
    tam = ((uint64_t)a.nFileSizeHigh << 32) | a.nFileSizeLow; return true;
}
bool Copiar(const std::string& de, const std::string& a) { return CopyFileW(W(de).c_str(), W(a).c_str(), FALSE) != 0; }
std::vector<std::string> Listar(const std::string& carpeta, const char* ext) {
    std::vector<std::string> out; WIN32_FIND_DATAW fd;
    HANDLE h = FindFirstFileW((W(carpeta) + L"\\*" + W(ext)).c_str(), &fd);
    if (h == INVALID_HANDLE_VALUE) return out;
    do { if (!(fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)) out.push_back(U8(fd.cFileName)); } while (FindNextFileW(h, &fd));
    FindClose(h); return out;
}
void CrearCarpeta(const std::string& c) { CreateDirectoryW(W(c).c_str(), nullptr); }
static thread_local unsigned t_cod; static thread_local uint64_t t_rip;
static int Filtro(EXCEPTION_POINTERS* e) {
    t_cod = e->ExceptionRecord->ExceptionCode; t_rip = (uint64_t)e->ExceptionRecord->ExceptionAddress;
    // las de depuracion / avisos (OutputDebugString, nombres de hilo) no son fallos
    if (t_cod == 0x40010006 || t_cod == 0x4001000A || t_cod == 0x406D1388) return EXCEPTION_CONTINUE_SEARCH;
    return EXCEPTION_EXECUTE_HANDLER;
}
bool Protegido(void (*fn)(void*), void* arg, unsigned& cod, uint64_t& rip) {
    __try { fn(arg); return true; }
    __except (Filtro(GetExceptionInformation())) { cod = t_cod; rip = t_rip; return false; }
}
void* MemEjecutable(size_t bytes) {   // una pagina de trampolines (256 de 16 bytes), cerca no hace falta: el jmp es absoluto
    static uint8_t* s_pag = nullptr; static size_t s_usado = 0;
    bytes = (bytes + 15) & ~size_t(15);
    if (!s_pag || s_usado + bytes > 4096) { s_pag = (uint8_t*)VirtualAlloc(nullptr, 4096, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE); s_usado = 0; if (!s_pag) return nullptr; }
    void* p = s_pag + s_usado; s_usado += bytes; return p;
}
static void AvisoMH(const char* q, uint64_t dir, MH_STATUS r) { char b[160]; snprintf(b, sizeof b, "[vivo] %s 0x%llx: %s", q, (unsigned long long)dir, MH_StatusToString(r)); LogLinea(b); }
int Gancho(uint64_t dir, void* detour, void** orig) {
    // regla: no enganchar dos veces lo mismo. Si la funcion ya empieza con un salto, la tiene otro (Sider, cloth-mod, PCC) o es un puente a la zona protegida
    MEMORY_BASIC_INFORMATION mi{};
    if (!VirtualQuery((void*)dir, &mi, sizeof mi) || mi.State != MEM_COMMIT || !(mi.Protect & (PAGE_EXECUTE | PAGE_EXECUTE_READ | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY))) { AvisoMH("no es codigo:", dir, MH_ERROR_NOT_EXECUTABLE); return 100; }
    if (mi.Protect != PAGE_EXECUTE) { const uint8_t* b = (const uint8_t*)dir; if (b[0] == 0xE9 || b[0] == 0xEB || (b[0] == 0xFF && b[1] == 0x25)) { AvisoMH("ya hay un salto (otro mod o puente):", dir, MH_ERROR_ALREADY_CREATED); return 101; } }
    MH_STATUS r = MH_CreateHook((void*)dir, detour, orig);
    if (r != MH_OK) { AvisoMH("MH_CreateHook", dir, r); return (int)r; }
    return 0;
}
int GanchoPrender(uint64_t dir) {
    MH_STATUS r = MH_EnableHook((void*)dir);
    if (r != MH_OK) { AvisoMH("MH_EnableHook", dir, r); MH_RemoveHook((void*)dir); return (int)r; }
    return 0;
}
uint64_t ExeBase() { return (uint64_t)GetModuleHandleW(nullptr); }
bool RangoDeModulo(void* lib, uint64_t& ini, uint64_t& fin) {
    MODULEINFO mi{}; if (!GetModuleInformation(GetCurrentProcess(), (HMODULE)lib, &mi, sizeof mi)) return false;
    ini = (uint64_t)mi.lpBaseOfDll; fin = ini + mi.SizeOfImage; return true;
}
}  // namespace vivo_plat

