// (23/12 vcc50i) Leer un archivo CON EL LECTOR DEL PROPIO JUEGO, para el menu nuevo (PES21Menu): escudos y minifaces tal como los ve
// el menu Editar, vengan de un cpk de Konami, de un cpk del parche o de una carpeta de Sider. Agustin 23/12 07:39 UTC: "ves por eso
// deberia estar en el juego" / "para leer los archivos cpk directamente dle jueg".
// NO engancha nada. Solo llama, cuando el panel lo pide (GET /api/archivo?ruta=), a cuatro funciones del juego:
//
// Leido en el C (c_14149e2d0.c) y en los bytes del exe 1.07.02 (volcado de la PC, 23/12):
//   sys::File (vtable 0x142977b70, 0x98 bytes) = pedido de archivo de Konami; lo usan 119 lugares (BootsList.bin, GloveList.bin, sonido...).
//   0x1414ae800 bool Existe(const char* ruta)          busca la ruta en el binder del juego (criFsBinder_Find); no lee nada.
//   0x1414ae230 Ctor(obj, const char* ruta, u32* tag)  arma el pedido (tag = monton de memoria del juego donde va el buffer; +0x10).
//   0x1414af010 Encolar(obj)                           lo pasa al hilo FileReadProcessThread.
//   0x1414af040 Soltar(obj)                            lo cancela si hace falta y lo borra (o lo deja en la lista que borra 0x1414a0370).
//   0x1414ae310 Dtor(obj)                              destructor base (libera el buffer con el tag).
//   vtable propia: [0] destructor(obj, flags) ; [1] aviso(obj, datos, tamano): lo llama el hilo FilePostProcessThread (0x1414aecae:
//   rdx = [obj+0x50], r8 = [obj+0x48]) entre los estados 7 y 8.
//   Estado en obj+8: 2 en cola, 3 leyendo, 5 / 6 / 7 post, 8 LISTO, 1 ERROR (obj+0xb: 3 = no existe, 4 = sin memoria).
//   OJO: un pedido de un archivo que NO existe termina en estado 1 y queda anotado en el hilo lector (0x1414b6830) = el camino de
//   "error de lectura" del juego. Por eso SIEMPRE se pregunta antes con Existe y, si no esta, no se pide.
#include "core.h"
#include <atomic>
#include <mutex>
#include <vector>
#include <string>
#include <cstring>
#include <malloc.h>

namespace fx {

static const uintptr_t kExiste = 0x1414ae800ull, kCtor = 0x1414ae230ull, kEncolar = 0x1414af010ull, kSoltar = 0x1414af040ull, kDtor = 0x1414ae310ull;
static const uintptr_t kGestor = 0x143713270ull, kBinder = 0x143713348ull;
static const unsigned kStamp = 0x62787C6A;
static const unsigned char kSigExiste[] = { 0x48, 0x8b, 0xc4, 0x55, 0x48, 0x8d, 0x68, 0xa1, 0x48, 0x81, 0xec, 0xa0, 0x00, 0x00, 0x00, 0x48, 0xc7, 0x45, 0xff, 0xfe, 0xff, 0xff, 0xff };
static const unsigned char kSigCtor[] = { 0x48, 0x89, 0x4c, 0x24, 0x08, 0x55, 0x56, 0x57, 0x48, 0x83, 0xec, 0x30, 0x48, 0xc7, 0x44, 0x24, 0x20, 0xfe, 0xff, 0xff, 0xff, 0x48, 0x89, 0x5c };
static const unsigned char kSigEncolar[] = { 0x40, 0x53, 0x48, 0x83, 0xec, 0x20, 0x48, 0x8b, 0xd9, 0xe8, 0x52, 0x14, 0xff, 0xff, 0x45, 0x33, 0xc0, 0x48, 0x8b, 0xcb, 0xb2, 0x08 };
static const unsigned char kSigSoltar[] = { 0x48, 0x89, 0x5c, 0x24, 0x18, 0x48, 0x89, 0x74, 0x24, 0x20, 0x57, 0x48, 0x83, 0xec, 0x20, 0x48, 0x8b, 0xf9, 0xe8, 0x69, 0xf3, 0xff, 0xff };
static const unsigned char kSigDtor[] = { 0x40, 0x57, 0x48, 0x83, 0xec, 0x30, 0x48, 0xc7, 0x44, 0x24, 0x20, 0xfe, 0xff, 0xff, 0xff, 0x48, 0x89, 0x5c, 0x24, 0x48, 0x48, 0x8b, 0xd9 };

static bool Readable(const void* p, size_t n) {
    MEMORY_BASIC_INFORMATION mbi; const unsigned char* a = (const unsigned char*)p; const unsigned char* fin = a + n;
    while (a < fin) {
        if (!VirtualQuery(a, &mbi, sizeof mbi) || mbi.State != MEM_COMMIT || (mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) || !mbi.Protect) return false;
        a = (const unsigned char*)mbi.BaseAddress + mbi.RegionSize;
    }
    return true;
}

static const size_t kTope = 16u * 1024 * 1024;   // ningun escudo ni miniface pasa de esto (la mas grande vista: 5,6 MB)
static const unsigned kTag = 0x14;               // el mismo monton que usa tmpdb para BootsList.bin con este mismo pedido

struct Recibo {                       // lo comparten el que pide y el pedido; vive hasta que los dos lo sueltan
    std::atomic<int> refs{2};
    std::mutex mx; std::vector<unsigned char> bytes; bool llego = false;
};
static void ReciboSuelta(Recibo* r) { if (r && r->refs.fetch_sub(1) == 1) delete r; }

struct Pedido {                       // sys::File del juego (0x98 bytes) + lo nuestro detras
    void** vt; unsigned char resto[0xa0 - 8];
    Recibo* recibo;
};
static void* __fastcall PedidoDtor(Pedido* p, unsigned flags) {
    Recibo* r = p->recibo; p->recibo = nullptr;
    ((void(__fastcall*)(void*))kDtor)(p);          // deja la vtable base y libera el buffer del juego
    ReciboSuelta(r);
    if (flags & 1) _aligned_free(p);
    return p;
}
static void __fastcall PedidoAviso(Pedido* p, const void* datos, unsigned long long tam) {
    Recibo* r = p->recibo; if (!r) return;
    std::lock_guard<std::mutex> lk(r->mx);
    if (datos && tam && tam <= kTope && Readable(datos, (size_t)tam)) { r->bytes.assign((const unsigned char*)datos, (const unsigned char*)datos + tam); r->llego = true; }
}
static void* s_vt[2] = { (void*)&PedidoDtor, (void*)&PedidoAviso };

static std::atomic<int> s_listo{0};   // 0 sin mirar, 1 se puede, -1 exe distinto
// un pedido por vez. No es un mutex a proposito: si una funcion del juego falla, el panel ataja la excepcion sin correr destructores y un
// mutex quedaria tomado y trabaria el panel entero. Asi solo queda apagado este lector (contesta "no se pudo") y el resto del panel sigue.
static std::atomic<bool> s_ocupado{false};
struct Turno { bool mio; Turno() : mio(!s_ocupado.exchange(true)) {} ~Turno() { if (mio) s_ocupado = false; } };
static std::atomic<unsigned> s_nPed{0}, s_nOk{0}, s_nNoEsta{0}, s_nFallo{0};

static bool SigOk(uintptr_t a, const unsigned char* sig, size_t n) { return Readable((const void*)a, n) && memcmp((const void*)a, sig, n) == 0; }
static bool Listo() {
    int v = s_listo.load(); if (v) return v > 0;
    HMODULE mod = GetModuleHandleW(nullptr); auto dos = (const IMAGE_DOS_HEADER*)mod; auto nt = (const IMAGE_NT_HEADERS*)((const unsigned char*)mod + dos->e_lfanew);
    bool ok = (uintptr_t)mod == 0x140000000ull && nt->FileHeader.TimeDateStamp == kStamp
        && SigOk(kExiste, kSigExiste, sizeof kSigExiste) && SigOk(kCtor, kSigCtor, sizeof kSigCtor) && SigOk(kEncolar, kSigEncolar, sizeof kSigEncolar)
        && SigOk(kSoltar, kSigSoltar, sizeof kSigSoltar) && SigOk(kDtor, kSigDtor, sizeof kSigDtor);
    Log(ok ? "archivos del juego: listo (lector del juego para el menu nuevo, solo cuando el panel lo pide)" : "archivos del juego: exe distinto, no se usa");
    s_listo = ok ? 1 : -1; return ok;
}
// el juego ya armo su sistema de archivos? (gestor de pedidos y binder creados)
static bool JuegoArmado() {
    if (!Readable((const void*)kGestor, 8) || !Readable((const void*)kBinder, 8)) return false;
    const uintptr_t g = *(const uintptr_t*)kGestor, b = *(const uintptr_t*)kBinder;
    return g && b && Readable((const void*)g, 0x110) && Readable((const void*)b, 0x190) && *(const uintptr_t*)(b + 0x188) != 0;
}
// solo imagenes de los simbolos del menu, con nombre simple: nada de subir carpetas ni de otras zonas del juego
static bool RutaBuena(const std::string& r) {
    static const char kPre[] = "cpk_dat/common/render/symbol/";
    if (r.size() < sizeof kPre + 4 || r.size() > 120 || r.compare(0, sizeof kPre - 1, kPre) != 0) return false;
    for (char c : r) if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-' || c == '/' || c == '.')) return false;
    if (r.find("..") != std::string::npos || r.find("//") != std::string::npos) return false;
    const std::string ext = r.substr(r.size() - 4);
    return ext == ".dds" || ext == ".png";
}
static bool LlamaExiste(const char* ruta) {
    __try { return ((unsigned char(__fastcall*)(const char*))kExiste)(ruta) != 0; }
    __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}

// 0 = leido; 1 = no existe; 2 = ruta no permitida; 3 = el juego no esta listo / exe distinto; 4 = fallo o tardo mas de 3 s
int GameFileExists(const std::string& ruta) {
    if (!RutaBuena(ruta)) return 2;
    if (!Listo() || !JuegoArmado()) return 3;
    Turno t; if (!t.mio) return 4;
    return LlamaExiste(ruta.c_str()) ? 0 : 1;
}
int GameFileRead(const std::string& ruta, std::vector<unsigned char>& out) {
    out.clear();
    if (!RutaBuena(ruta)) return 2;
    if (!Listo() || !JuegoArmado()) return 3;
    Turno t; if (!t.mio) return 4;
    s_nPed++;
    if (!LlamaExiste(ruta.c_str())) { s_nNoEsta++; return 1; }
    if (*(const unsigned char*)(*(const uintptr_t*)kGestor) != 0) { s_nFallo++; return 3; }   // el juego tiene la carga frenada (0x1414af010 la daria por lista sin leer)
    Pedido* p = (Pedido*)_aligned_malloc(sizeof(Pedido), 16); if (!p) { s_nFallo++; return 4; }
    memset(p, 0, sizeof *p);
    Recibo* r = new Recibo;
    unsigned tag = kTag;
    ((void*(__fastcall*)(void*, const char*, unsigned*, void*))kCtor)(p, ruta.c_str(), &tag, nullptr);
    p->recibo = r; p->vt = s_vt;
    ((void(__fastcall*)(void*))kEncolar)(p);
    int est = 0;
    for (int i = 0; i < 300; i++) { est = *((volatile unsigned char*)p + 8); if (est == 8 || est == 1) break; Sleep(10); }
    int res = 4;
    { std::lock_guard<std::mutex> lr(r->mx); if (est == 8 && r->llego) { out.swap(r->bytes); res = 0; } }
    const int err = *((unsigned char*)p + 0xb);
    ((void(__fastcall*)(void*))kSoltar)(p);        // desde aca el pedido es del juego: no tocarlo mas
    ReciboSuelta(r);
    if (res == 0) s_nOk++; else { s_nFallo++; Log("archivos del juego: '%s' no se pudo leer (estado %d, error %d)", ruta.c_str(), est, err); }
    return res;
}
void GameFileStats(unsigned& ped, unsigned& ok, unsigned& noEsta, unsigned& fallo) { ped = s_nPed; ok = s_nOk; noEsta = s_nNoEsta; fallo = s_nFallo; }

} // namespace fx
