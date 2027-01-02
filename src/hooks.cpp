// PES21 FX - ganchos de D3D11: reemplazo de shaders por hash, parametros en t120, reglas por shader y Present.
#include "core.h"
#include <MinHook.h>
#include <d3d11_1.h>
#include <d3dcompiler.h>
#include <ScreenGrab.h>
#include <wincodec.h>
#include <algorithm>
#include <cmath>
#include <dxgi1_2.h>
#include <DDSTextureLoader.h>
#include <WICTextureLoader.h>
#include <algorithm>
#include <set>
#include <unordered_set>
#include <condition_variable>
#include <thread>
#include <intrin.h>
#include <cwctype>

namespace fx {

DeviceState g_dev;
std::atomic<int> g_replacedCount{0}, g_failedCount{0};
static void ReloadPump();   // (22/12 tc7k1c) recarga de shaders sin parar el juego (abajo, con ReloadShaders)
std::vector<std::string> g_compileErrors;
std::mutex g_errMutex;

// ---------------------------------------------------------------- hash igual al de 3DMigoto (FNV-1 de 64 bits, base cero)
// (07/11) PS de la camiseta: 0 / 1 / 2 = 7e64 / a41e / c7ae (los de siempre); + 8 = variante sin SV_IsFrontFace (de lejos o
// del arbitro, sin confirmar: se anota la primera vez que se dibuja). -1 = no es camiseta
static int ShirtPSKind(uint64_t h) {
    switch (h) {
    case 0x7e647d9c43b453f9ULL: return 0;
    case 0xa41e7343f874154fULL: return 1;
    case 0xc7ae89b63e889007ULL: return 2;
    case 0xad33f4525eda9dbaULL: return 8 + 0;
    case 0xc4ab9c1533939fedULL: return 8 + 1;
    case 0xbb02fed5bcfdd140ULL: return 8 + 2;
    default: return -1;
    }
}
static void ShirtPSNoteNew(uint64_t h, UINT verts) {
    static std::atomic<int> seen[3];
    const int k = h == 0xad33f4525eda9dbaULL ? 0 : h == 0xc4ab9c1533939fedULL ? 1 : 2;
    if (seen[k].fetch_add(1) == 0) Log("torso bajo la camiseta: camiseta con el PS %016llx (variante de lejos / arbitro), %u indices", (unsigned long long)h, verts);
}

static uint64_t Fnv64(const void* data, size_t len) {
    const uint8_t* p = (const uint8_t*)data; uint64_t h = 0;
    for (size_t i = 0; i < len; i++) { h *= 0x100000001b3ULL; h ^= p[i]; }
    return h;
}

// ---------------------------------------------------------------- compilador
using PFN_D3DCompile = HRESULT(WINAPI*)(LPCVOID, SIZE_T, LPCSTR, const D3D_SHADER_MACRO*, ID3DInclude*, LPCSTR, LPCSTR, UINT, UINT, ID3DBlob**, ID3DBlob**);
using PFN_D3DCreateBlob = HRESULT(WINAPI*)(SIZE_T, ID3DBlob**);
static PFN_D3DCompile s_compile = nullptr;
static PFN_D3DCreateBlob s_createBlob = nullptr;

std::wstring ShaderPath(uint64_t hash, const char* type) {
    wchar_t b[64]; swprintf(b, 64, L"%016llx-%hs_replace.txt", (unsigned long long)hash, type);
    return g_cfg.baseDir + L"shaders\\" + b;
}

static std::set<std::pair<uint64_t, char>> s_available;   // shaders que tenemos en la carpeta
static std::mutex s_availMx;   // (22/12 tc7k1c) la leen los hilos de carga del juego (Register) mientras una recarga la rehace

static void ScanShaderFolder() {
    std::set<std::pair<uint64_t, char>> av;
    WIN32_FIND_DATAW fd;
    HANDLE h = FindFirstFileW((g_cfg.baseDir + L"shaders\\*_replace.txt").c_str(), &fd);
    if (h == INVALID_HANDLE_VALUE) { std::lock_guard<std::mutex> lk(s_availMx); s_available.clear(); Log("no hay shaders en la carpeta shaders"); return; }
    do {
        std::wstring n = fd.cFileName;
        if (n.size() < 20 || n[16] != L'-') continue;
        uint64_t hash = wcstoull(n.substr(0, 16).c_str(), nullptr, 16);
        wchar_t t = n[17];   // 'p' / 'v' / 'c'
        av.insert({hash, (char)t});
    } while (FindNextFileW(h, &fd));
    FindClose(h);
    Log("shaders propios en la carpeta: %d", (int)av.size());
    std::lock_guard<std::mutex> lk(s_availMx); s_available.swap(av);
}

static bool ReadFileA(const std::wstring& path, std::string& out) {
    HANDLE h = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr);
    if (h == INVALID_HANDLE_VALUE) return false;
    DWORD sz = GetFileSize(h, nullptr), rd = 0;
    out.resize(sz);
    BOOL ok = sz ? ReadFile(h, out.data(), sz, &rd, nullptr) : TRUE;
    CloseHandle(h);
    return ok && rd == sz;
}

// cache de shaders compilados: shaders\cache\<hash>-<tipo>_<hash del fuente>.cso (si cambias el .txt se recompila solo)
static std::wstring CachePath(uint64_t hash, const char* type, uint64_t srcHash) {
    wchar_t b[96]; swprintf(b, 96, L"%016llx-%hs_%016llx.cso", (unsigned long long)hash, type, (unsigned long long)srcHash);
    return g_cfg.baseDir + L"shaders\\cache\\" + b;
}

// #include "pes_common.hlsli" dentro de un shader: se busca en la carpeta shaders
struct PesInclude : public ID3DInclude {
    HRESULT __stdcall Open(D3D_INCLUDE_TYPE, LPCSTR file, LPCVOID, LPCVOID* data, UINT* bytes) override {
        std::wstring w; for (const char* c = file; *c; c++) w.push_back((wchar_t)(unsigned char)*c);
        std::string src;
        if (!ReadFileA(g_cfg.baseDir + L"shaders\\" + w, src)) { Log("include no encontrado: shaders\\%s", file); return E_FAIL; }
        char* buf = (char*)malloc(src.size() + 1); if (!buf) return E_OUTOFMEMORY;
        memcpy(buf, src.data(), src.size()); buf[src.size()] = 0;
        *data = buf; *bytes = (UINT)src.size();
        return S_OK;
    }
    HRESULT __stdcall Close(LPCVOID data) override { free((void*)data); return S_OK; }
};
static PesInclude s_include;
// (22/12 tc7k1c) hash de los includes DE VERDAD: los #include "..." del archivo y los de adentro de esos. Antes la llave llevaba TODOS los .hlsli
// de la carpeta: tocar uno solo (pes_hairown.hlsli, 18:30 de hoy) mandaba a compilar los 87 shaders y el juego quedaba congelado.
static uint64_t IncludesHash(const std::string& src) {
    std::unordered_set<std::string> seen; std::vector<std::string> todo; uint64_t h = 0;
    auto scan = [&](const std::string& t) { size_t p = 0; while ((p = t.find("#include", p)) != std::string::npos) { p += 8; const size_t nl = t.find('\n', p), q = t.find('"', p); if (q == std::string::npos || (nl != std::string::npos && q > nl)) continue;
        const size_t e = t.find('"', q + 1); if (e == std::string::npos) break; std::string f = t.substr(q + 1, e - q - 1); p = e + 1; if (seen.insert(f).second) todo.push_back(f); } };
    scan(src);
    while (!todo.empty()) {
        const std::string f = todo.back(); todo.pop_back(); std::wstring w; for (char c : f) w.push_back((wchar_t)(unsigned char)c); std::string inc;
        if (!ReadFileA(g_cfg.baseDir + L"shaders\\" + w, inc)) { h += Fnv64(f.data(), f.size()) * 3; continue; }
        h += (Fnv64(inc.data(), inc.size()) ^ (Fnv64(f.data(), f.size()) << 1)) * 0x9E3779B97F4A7C15ULL;   // suma: el orden no importa
        scan(inc);
    }
    return h;
}
// un shader se compila una sola vez aunque lo pidan dos hilos (el de la carga del juego y el que prepara la cache): el segundo espera y lo lee
static std::mutex s_busyMx; static std::condition_variable s_busyCv; static std::unordered_set<std::wstring> s_busy;
struct CompileTurn { std::wstring k; explicit CompileTurn(const std::wstring& key) : k(key) { std::unique_lock<std::mutex> lk(s_busyMx); s_busyCv.wait(lk, [&] { return !s_busy.count(k); }); s_busy.insert(k); }
    ~CompileTurn() { { std::lock_guard<std::mutex> lk(s_busyMx); s_busy.erase(k); } s_busyCv.notify_all(); } };
static bool CacheExists(const std::wstring& cpath) { return GetFileAttributesW(cpath.c_str()) != INVALID_FILE_ATTRIBUTES; }
static ID3DBlob* CacheRead(const std::wstring& cpath) {
    std::string bin; ID3DBlob* b = nullptr;
    if (!s_createBlob || !ReadFileA(cpath, bin) || bin.size() < 32 || memcmp(bin.data(), "DXBC", 4) || *(const uint32_t*)(bin.data() + 24) != bin.size()) return nullptr;   // cortado (PC apagada o juego cerrado a la mitad): no sirve
    if (FAILED(s_createBlob(bin.size(), &b)) || !b) return nullptr;
    memcpy(b->GetBufferPointer(), bin.data(), bin.size()); return b;
}
// quiet: el hilo que prepara la cache no anota errores (los anota el que de verdad usa el shader)
static ID3DBlob* CompileCached(const std::string& src, const char* name, const char* profile, const std::wstring& cpath, bool quiet, bool count) {
    if (ID3DBlob* b = CacheRead(cpath)) return b;
    CompileTurn turn(cpath);
    if (ID3DBlob* b = CacheRead(cpath)) return b;   // lo termino el otro hilo mientras esperaba
    ID3DBlob *code = nullptr, *err = nullptr;
    HRESULT hr = s_compile(src.data(), src.size(), name, nullptr, &s_include, "main", profile, D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &code, &err);
    if (FAILED(hr)) {
        if (!quiet) {
            std::string e = err ? std::string((const char*)err->GetBufferPointer(), err->GetBufferSize()) : "error desconocido";
            Log("ERROR compilando %s:\n%s", name, e.c_str());
            { std::lock_guard<std::mutex> lk(g_errMutex); g_compileErrors.push_back(std::string(name) + ": " + e.substr(0, 300)); }
            if (count) g_failedCount++;
        }
        if (err) err->Release();
        if (code) code->Release();
        return nullptr;
    }
    if (err) err->Release();
    CreateDirectoryW((g_cfg.baseDir + L"shaders\\cache").c_str(), nullptr);
    const std::wstring tmp = cpath + L".tmp"; bool ok = false;   // se escribe aparte y se renombra: nunca queda uno a medias con el nombre bueno
    HANDLE h = CreateFileW(tmp.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, 0, nullptr);
    if (h != INVALID_HANDLE_VALUE) { DWORD wr = 0; ok = WriteFile(h, code->GetBufferPointer(), (DWORD)code->GetBufferSize(), &wr, nullptr) && wr == code->GetBufferSize(); CloseHandle(h); }
    if (!ok || !MoveFileExW(tmp.c_str(), cpath.c_str(), MOVEFILE_REPLACE_EXISTING)) DeleteFileW(tmp.c_str());
    return code;
}
// fuente y archivo de cache de un reemplazo del juego (0 = no esta)
static uint64_t ReplSource(uint64_t hash, const char* type, std::string& src) {
    if (!ReadFileA(ShaderPath(hash, type), src)) return 0;
    uint64_t k = Fnv64(src.data(), src.size()) ^ 0x5045533231465831ULL;
    if (src.find("#include") != std::string::npos) k ^= IncludesHash(src);
    return k ? k : 1;
}
static ID3DBlob* CompileFile(uint64_t hash, const char* type, const char* profile, uint64_t* keyOut = nullptr) {
    if (!s_compile) return nullptr;
    std::string src; const uint64_t k = ReplSource(hash, type, src); if (keyOut) *keyOut = k;
    if (!k) return nullptr;
    char name[64]; snprintf(name, sizeof(name), "%016llx-%s_replace.txt", (unsigned long long)hash, type);
    return CompileCached(src, name, profile, CachePath(hash, type, k), false, true);
}

// shaders propios por nombre (generadores): shaders\<file>, con #include y cache como los demas
// (08/11) shader escrito en el codigo (vidrio del menu): sin archivo ni cache
ID3DBlob* CompileSourceShader(const char* name, const char* src, const char* profile) {
    if (!s_compile || !src) return nullptr;
    ID3DBlob *code = nullptr, *err = nullptr;
    HRESULT hr = s_compile(src, strlen(src), name, nullptr, nullptr, "main", profile, D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &code, &err);
    if (FAILED(hr)) {
        std::string e = err ? std::string((const char*)err->GetBufferPointer(), err->GetBufferSize()) : "error desconocido";
        Log("ERROR compilando %s:\n%s", name, e.c_str());
        { std::lock_guard<std::mutex> lk(g_errMutex); g_compileErrors.push_back(std::string(name) + ": " + e.substr(0, 300)); }
        if (err) err->Release(); if (code) code->Release();
        return nullptr;
    }
    if (err) err->Release();
    return code;
}
static uint64_t NamedHash(const wchar_t* file) { uint64_t h = 0; for (const wchar_t* p = file; *p; p++) h = h * 31 + *p; return h; }
static std::wstring NamedCache(const wchar_t* file, const char* profile, const std::string& src) {
    uint64_t k = Fnv64(src.data(), src.size()) ^ 0x50455346414345ULL;
    if (src.find("#include") != std::string::npos) k ^= IncludesHash(src);
    return CachePath(NamedHash(file), profile, k);
}
ID3DBlob* CompileNamedShader(const wchar_t* file, const char* profile) {
    if (!s_compile) return nullptr;
    std::string src;
    if (!ReadFileA(g_cfg.baseDir + L"shaders\\" + file, src)) { Log("shader %ls: no encontrado", file); return nullptr; }
    char name[96]; snprintf(name, sizeof(name), "%ls", file);
    return CompileCached(src, name, profile, NamedCache(file, profile, src), false, false);
}

// ---------------------------------------------------------------- (22/12 tc7k1c) preparar la cache sin parar el juego
// Agustin: "evita errores". Al cambiar un shader (o al abrir el juego despues de instalar) todo lo que falta en la cache se compila en hilos
// aparte de baja prioridad; recien cuando esta completo se cambian los shaders en uso. El juego no espera a nadie.
struct WarmJob { std::string src, name, profile; std::wstring cpath; };
static std::atomic<int> s_warmDone{0}, s_warmTotal{0}, s_warmLive{0}; static std::atomic<bool> s_warmBusy{false};
static std::vector<WarmJob> s_warmJobs; static std::atomic<size_t> s_warmNext{0}; static double s_warmT = 0;
bool ShaderWarmStatus(int& done, int& total) { done = s_warmDone.load(); total = s_warmTotal.load(); return s_warmBusy.load(); }
static DWORD WINAPI WarmWorker(LPVOID) {
    for (;;) {
        const size_t i = s_warmNext.fetch_add(1); if (i >= s_warmJobs.size()) break;
        const WarmJob& j = s_warmJobs[i];
        if (ID3DBlob* b = CompileCached(j.src, j.name.c_str(), j.profile.c_str(), j.cpath, true, false)) b->Release();
        s_warmDone++;
    }
    if (s_warmLive.fetch_sub(1) == 1) {   // el ultimo cierra
        if (!s_warmJobs.empty()) Log("shaders: %d preparados en segundo plano en %.1f s", (int)s_warmJobs.size(), Now() - s_warmT);
        s_warmJobs.clear(); s_warmBusy.store(false);
    }
    return 0;
}
static DWORD WINAPI WarmMain(LPVOID) {   // junta lo que falta (lee la carpeta: por eso tampoco va en el hilo del dibujo) y reparte
    std::vector<WarmJob> v; WIN32_FIND_DATAW fd; const std::wstring dir = g_cfg.baseDir + L"shaders\\";
    std::set<std::pair<uint64_t, char>> av; { std::lock_guard<std::mutex> lk(s_availMx); av = s_available; }
    for (auto& a : av) {
        const char* t = a.second == 'p' ? "ps" : a.second == 'v' ? "vs" : a.second == 'c' ? "cs" : nullptr; if (!t) continue;
        WarmJob j; const uint64_t k = ReplSource(a.first, t, j.src); if (!k) continue;
        j.cpath = CachePath(a.first, t, k); if (CacheExists(j.cpath)) continue;
        char nm[64]; snprintf(nm, sizeof nm, "%016llx-%s_replace.txt", (unsigned long long)a.first, t); j.name = nm; j.profile = std::string(t) + "_5_0"; v.push_back(std::move(j));
    }
    // los que el mod pide por nombre (pes_*_ps.hlsl, la variante del pasto): solo los que ya se usaron alguna vez (hay algo de ellos en la cache)
    auto named = [&](const std::wstring& n, const std::string& t) {
        WarmJob j; j.profile = t + "_5_0"; wchar_t pre[64]; swprintf(pre, 64, L"%016llx-%hs_*.cso", (unsigned long long)NamedHash(n.c_str()), j.profile.c_str());
        WIN32_FIND_DATAW fc; HANDLE hc = FindFirstFileW((dir + L"cache\\" + pre).c_str(), &fc); if (hc == INVALID_HANDLE_VALUE) return; FindClose(hc);
        if (!ReadFileA(dir + n, j.src)) return;
        j.cpath = NamedCache(n.c_str(), j.profile.c_str(), j.src); if (CacheExists(j.cpath)) return;
        for (wchar_t c : n) j.name.push_back((char)c); v.push_back(std::move(j)); };
    for (const wchar_t* mask : { L"pes_*.hlsl", L"*_replace.txt" }) {
        HANDLE f = FindFirstFileW((dir + mask).c_str(), &fd); if (f == INVALID_HANDLE_VALUE) continue;
        do { const std::wstring n = fd.cFileName; std::string t;   // (el comodin de Windows tambien trae .hlsli)
            if (n.size() > 8 && n.compare(n.size() - 5, 5, L".hlsl") == 0 && n[n.size() - 8] == L'_') { t.push_back((char)n[n.size() - 7]); t.push_back((char)n[n.size() - 6]); }
            else if (n.size() > 20 && n[16] == L'-') { t.push_back((char)n[17]); t.push_back((char)n[18]); }
            if (t == "ps" || t == "vs" || t == "gs" || t == "hs" || t == "ds" || t == "cs") named(n, t);
        } while (FindNextFileW(f, &fd));
        FindClose(f);
    }
    std::sort(v.begin(), v.end(), [](const WarmJob& a, const WarmJob& b) { return a.src.size() > b.src.size(); });   // los largos primero
    const int hw = (int)std::thread::hardware_concurrency(), nt = (std::min)((int)v.size(), (std::clamp)(hw / 2 - 1, 1, 4));
    s_warmJobs.swap(v); s_warmNext.store(0); s_warmDone.store(0); s_warmTotal.store((int)s_warmJobs.size()); s_warmT = Now();
    if (!s_warmJobs.empty()) Log("shaders: faltan %d en la cache, se compilan en segundo plano (%d hilos)", (int)s_warmJobs.size(), nt);
    s_warmLive.store(1);
    for (int i = 1; i < nt; i++) { s_warmLive++; if (HANDLE h = CreateThread(nullptr, 0, WarmWorker, nullptr, 0, nullptr)) { SetThreadPriority(h, THREAD_PRIORITY_BELOW_NORMAL); CloseHandle(h); } else s_warmLive--; }
    return WarmWorker(nullptr);
}
// el paquete trae los shaders ya compilados en un solo archivo (shaders\\cache_lista.bin: "PESC", cantidad, y por cada uno largo del nombre
// de 16 bits, nombre, tamano de 32 bits, datos). El nombre lleva el hash de la fuente: si la fuente de la PC es otra, ese no se usa. Se reparte y se borra
static void CacheUnpack() {
    const std::wstring file = g_cfg.baseDir + L"shaders\\cache_lista.bin"; std::string d; if (!ReadFileA(file, d)) return;
    size_t p = 8; int n = 0, wr = 0; uint32_t cnt = 0; bool bad = d.size() < 8 || memcmp(d.data(), "PESC", 4); if (!bad) memcpy(&cnt, d.data() + 4, 4);
    const std::wstring dir = g_cfg.baseDir + L"shaders\\cache\\"; CreateDirectoryW(dir.c_str(), nullptr);
    for (; !bad && n < (int)cnt; n++) {
        uint16_t nl = 0; uint32_t sz = 0; if (p + 2 > d.size()) { bad = true; break; } memcpy(&nl, d.data() + p, 2); p += 2;
        if (nl < 8 || nl > 80 || p + nl + 4 > d.size()) { bad = true; break; }
        std::wstring nm; for (int i = 0; i < nl; i++) { const char c = d[p + i]; if (!isalnum((unsigned char)c) && c != '_' && c != '-' && c != '.') bad = true; nm.push_back((wchar_t)c); } p += nl;
        memcpy(&sz, d.data() + p, 4); p += 4; if (bad || p + sz > d.size() || nm.compare(nm.size() - 4, 4, L".cso")) { bad = true; break; }
        if (!CacheExists(dir + nm)) { const std::wstring tmp = dir + nm + L".tmp"; HANDLE h = CreateFileW(tmp.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, 0, nullptr);
            if (h != INVALID_HANDLE_VALUE) { DWORD w = 0; const bool ok = WriteFile(h, d.data() + p, sz, &w, nullptr) && w == sz; CloseHandle(h); if (ok && MoveFileExW(tmp.c_str(), (dir + nm).c_str(), MOVEFILE_REPLACE_EXISTING)) wr++; else DeleteFileW(tmp.c_str()); } }
        p += sz;
    }
    Log("shaders ya compilados del paquete: %d, %d nuevos en la cache%s", n, wr, bad ? " (el archivo esta cortado: el resto se compila aca)" : "");
    DeleteFileW(file.c_str());
}
static bool WarmStart() {
    if (!s_compile || s_warmBusy.exchange(true)) return false;
    HANDLE h = CreateThread(nullptr, 0, WarmMain, nullptr, 0, nullptr);
    if (!h) { s_warmBusy.store(false); return false; }
    SetThreadPriority(h, THREAD_PRIORITY_BELOW_NORMAL); CloseHandle(h); return true;
}

// ---------------------------------------------------------------- tabla de shaders creados por el juego
static std::unordered_map<void*, ShaderEntry> s_shaders;   // nodos estables: los punteros a ShaderEntry no se invalidan
static std::unordered_map<void*, void*> s_replToObj;         // 19/10: nuestro shader de reemplazo -> shader del juego (para cuando
                                                            // alguien vuelve a enlazar el reemplazo, p.ej. al restaurar estado)
static std::shared_mutex s_shMutex;
static std::vector<IUnknown*> s_deferredRelease;
static std::mutex s_releaseMutex;
// (08/11 e) cierres en CCommandList::LUCDeferDeletion (siempre la entrada 6 de la tabla de listas del juego, en el editor): una lista
// grabada por el juego guarda punteros a todo lo que se enlazo en ella (nuestros shaders, vistas, buffers) y les baja el uso al
// liberarse. En el editor esas listas viven mucho (el visor no se vuelve a grabar cada cuadro), asi que soltar un recurso nuestro
// "al cuadro siguiente" o "a los 240 cuadros" puede dejarle a la lista un puntero muerto. Todo lo nuestro se suelta a los 30 s.
struct Aged { IUnknown* p; double t; };
static std::vector<Aged> s_aged;
void DeferRelease(IUnknown* p) { if (!p) return; std::lock_guard<std::mutex> lk(s_releaseMutex); s_aged.push_back({ p, Now() }); }

std::vector<const ShaderEntry*> AllShaders() {
    std::shared_lock<std::shared_mutex> lk(s_shMutex);
    std::vector<const ShaderEntry*> v; v.reserve(s_shaders.size());
    for (auto& kv : s_shaders) v.push_back(&kv.second);
    return v;
}
const ShaderEntry* FindShaderByHash(uint64_t h) {
    std::shared_lock<std::shared_mutex> lk(s_shMutex);
    for (auto& kv : s_shaders) if (kv.second.hash == h && kv.second.dev == g_dev.dev) return &kv.second;
    return nullptr;
}
static const ShaderEntry* FindShader(void* p) {
    if (!p) return nullptr;
    std::shared_lock<std::shared_mutex> lk(s_shMutex);
    auto it = s_shaders.find(p);
    if (it != s_shaders.end()) return &it->second;
    auto r = s_replToObj.find(p);   // es uno de nuestros reemplazos (lo volvio a enlazar un restore)
    if (r != s_replToObj.end()) { it = s_shaders.find(r->second); if (it != s_shaders.end()) return &it->second; }
    return nullptr;
}

// ---------------------------------------------------------------- recursos con nombre (copias de cbuffers, referencias, texturas)
struct NamedRes { ID3D11Buffer* buf = nullptr; ID3D11ShaderResourceView* srv = nullptr; bool failed = false; int copied = -1; bool cleared = false; };
static std::atomic<int> s_presentNo{0};
int PresentNo() { return s_presentNo.load(); }   // (23/10) numero de cuadro (sube en cada Present): camhook.cpp, medidor
static std::map<std::string, NamedRes> s_named;
static std::mutex s_namedMutex;

void NamedSetSRV(const std::string& name, ID3D11ShaderResourceView* v) {
    std::lock_guard<std::mutex> lk(s_namedMutex); auto& r = s_named[name];
    if (r.srv == v) return; if (v) v->AddRef(); if (r.srv) r.srv->Release(); r.srv = v; r.failed = false;
}
// (27/10 c) recurso detras de un SRV guardado por regla (ref_srv): la sombra de la cabeza compara el DSV de la pasada de sombras con "ShadowMap"
// (13/12 tc7k1c) SSS en la textura: el cbuffer de la luz del sol (copia propia) y el shadow map del estadio, con AddRef
ID3D11Buffer* NamedCBGet(const std::string& name) { std::lock_guard<std::mutex> lk(s_namedMutex); auto it = s_named.find(name); if (it == s_named.end() || !it->second.buf) return nullptr; it->second.buf->AddRef(); return it->second.buf; }
ID3D11ShaderResourceView* NamedSRVGet(const std::string& name) { std::lock_guard<std::mutex> lk(s_namedMutex); auto it = s_named.find(name); if (it == s_named.end() || !it->second.srv) return nullptr; it->second.srv->AddRef(); return it->second.srv; }
ID3D11Resource* NamedSRVResource(const std::string& name) {
    ID3D11ShaderResourceView* v = nullptr;
    { std::lock_guard<std::mutex> lk(s_namedMutex); auto it = s_named.find(name); if (it == s_named.end() || !it->second.srv) return nullptr; v = it->second.srv; v->AddRef(); }
    ID3D11Resource* r = nullptr; v->GetResource(&r); v->Release();
    if (r) r->Release();   // sin referencia propia: solo se compara el puntero
    return r;
}
static ID3D11ShaderResourceView* FileTexture(const std::string& rel) {
    // rel = "file:textures\\algo.dds" -> se carga una sola vez;  "gen:gris|blanco|negro|normal" -> textura neutra 4x4
    std::lock_guard<std::mutex> lk(s_namedMutex);
    auto& r = s_named[rel];
    if (r.srv || r.failed || !g_dev.dev) return r.srv;
    if (rel.rfind("gen:", 0) == 0) {
        uint32_t px = rel == "gen:blanco" ? 0xffffffffu : rel == "gen:negro" ? 0xff000000u : rel == "gen:normal" ? 0xffff8080u : 0xff808080u;   // RGBA8 (A en el byte alto)
        uint32_t data[16]; for (auto& d0 : data) d0 = px;
        D3D11_TEXTURE2D_DESC td{}; td.Width = td.Height = 4; td.MipLevels = 1; td.ArraySize = 1; td.Format = DXGI_FORMAT_R8G8B8A8_UNORM; td.SampleDesc.Count = 1; td.Usage = D3D11_USAGE_IMMUTABLE; td.BindFlags = D3D11_BIND_SHADER_RESOURCE;
        D3D11_SUBRESOURCE_DATA sd{ data, 16, 0 }; ID3D11Texture2D* t = nullptr;
        if (SUCCEEDED(g_dev.dev->CreateTexture2D(&td, &sd, &t))) { g_dev.dev->CreateShaderResourceView(t, nullptr, &r.srv); t->Release(); }
        if (!r.srv) r.failed = true;
        return r.srv;
    }
    std::string p = rel.substr(5);
    int n = MultiByteToWideChar(CP_UTF8, 0, p.c_str(), -1, nullptr, 0);
    std::wstring wp(n ? n - 1 : 0, L'\0'); if (n) MultiByteToWideChar(CP_UTF8, 0, p.c_str(), -1, wp.data(), n);
    HRESULT hr;
    bool png = wp.size() > 4 && _wcsicmp(wp.c_str() + wp.size() - 4, L".png") == 0;
    if (png) { EnsureComInit(); hr = DirectX::CreateWICTextureFromFileEx(g_dev.dev, nullptr, (g_cfg.baseDir + wp).c_str(), 0, D3D11_USAGE_DEFAULT, D3D11_BIND_SHADER_RESOURCE, 0, 0, DirectX::WIC_LOADER_IGNORE_SRGB, nullptr, &r.srv); }
    else hr = DirectX::CreateDDSTextureFromFile(g_dev.dev, (g_cfg.baseDir + wp).c_str(), nullptr, &r.srv);
    Log("textura %s: %s (0x%08x)", p.c_str(), SUCCEEDED(hr) ? "ok" : "NO SE PUDO CARGAR", (unsigned)hr);
    if (FAILED(hr)) { r.srv = nullptr; r.failed = true; }
    return r.srv;
}

ID3D11ShaderResourceView* FileTextureAny(const std::string& rel) { return FileTexture(rel); }
// 19/10 inspector: lee un cbuffer copiado por regla (copy_cb) -> floats. Se llama en Present (contexto inmediato):
// copia a staging y lee la copia del cuadro anterior (sin esperar a la GPU).
bool NamedCBRead(const std::string& name, std::vector<float>& out, int* frameOut) {
    // 19/10 c: anillo de staging por nombre, lectura sin esperar (DO_NOT_WAIT) de una copia de hace 1-3 cuadros.
    // (26/10) Antes se copiaba y se leia "la de hace 2 llamadas" en CADA llamada: con 2-3 lecturas por cuadro (pupila, sol en
    // mundo, log) esa copia era del mismo cuadro, casi nunca estaba lista y se devolvia la ultima lectura buena, que podia
    // quedar vieja un minuto entero (log: direccion del sol fija en vista mientras la camara se movia; la fila 111 y el pasto
    // con el sol girando). Ahora se copia una vez por cuadro, cada copia lleva su numero de cuadro, se devuelve la mas nueva
    // que ya este lista y frameOut dice de que cuadro es (para no mezclar el sol de un cuadro con la camara de otro).
    struct Ring { ID3D11Buffer* st[4] = {}; int frame[4] = { -1, -1, -1, -1 }; int i = 0; UINT bytes = 0; std::vector<float> last; int lastFrame = -1; };
    static std::map<std::string, Ring> rings;
    ID3D11Buffer* src = nullptr; UINT bytes = 0;
    { std::lock_guard<std::mutex> lk(s_namedMutex); auto it = s_named.find(name); if (it == s_named.end() || !it->second.buf) return false; src = it->second.buf; D3D11_BUFFER_DESC d; src->GetDesc(&d); bytes = d.ByteWidth; src->AddRef(); }
    Ring& r = rings[name];
    if (r.bytes != bytes) { for (auto*& b : r.st) { if (b) b->Release(); b = nullptr; } for (int& f : r.frame) f = -1; r.bytes = bytes; r.last.clear(); r.lastFrame = -1; }
    for (auto*& b : r.st) if (!b) { D3D11_BUFFER_DESC d{}; d.ByteWidth = bytes; d.Usage = D3D11_USAGE_STAGING; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ; g_dev.dev->CreateBuffer(&d, nullptr, &b); }
    bool ok = false;
    if (g_dev.imm && r.st[0] && r.st[1] && r.st[2] && r.st[3]) {
        const int now = s_presentNo.load();
        // la mas nueva que ya este lista (sin la de este cuadro, que recien se copia abajo)
        for (int k = 1; k <= 4; k++) {
            int j = (r.i - k + 4) % 4;
            if (r.frame[j] < 0 || r.frame[j] <= r.lastFrame) break;   // de aca para atras todo es igual o mas viejo que lo leido
            D3D11_MAPPED_SUBRESOURCE m{};
            if (SUCCEEDED(g_dev.imm->Map(r.st[j], 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m))) {
                r.last.assign((const float*)m.pData, (const float*)m.pData + bytes / 4); g_dev.imm->Unmap(r.st[j], 0); r.lastFrame = r.frame[j]; break; }
        }
        if (!r.last.empty()) { out = r.last; ok = true; }
        int prev = (r.i + 3) % 4;
        if (r.frame[prev] != now) { g_dev.imm->CopyResource(r.st[r.i], src); r.frame[r.i] = now; r.i = (r.i + 1) % 4; }   // una copia por cuadro
    }
    if (frameOut) *frameOut = r.lastFrame;
    src->Release();
    return ok;
}
// (21/10) cuadros desde la ultima copia de un cbuffer con nombre (-1 = nunca se copio)
int NamedAge(const std::string& name) {
    std::lock_guard<std::mutex> lk(s_namedMutex);
    auto it = s_named.find(name); if (it == s_named.end() || !it->second.buf || it->second.copied < 0) return -1;
    return s_presentNo.load() - it->second.copied;
}
const Rule* RuleForHash(uint64_t h) { auto it = g_cfg.rules.find(h); return it == g_cfg.rules.end() ? nullptr : &it->second; }
std::atomic<int> g_drawOrder{0};
std::atomic<int> g_lightAltFrames{0};   // (20/10) cuadros en que el sol llego por una variante no reemplazada de la luz
std::atomic<int> g_aliasDraws{0};   // dibujos redirigidos por alias en el cuadro (diagnostico)   // numero de orden del dibujo dentro del cuadro (se reinicia en Present)
// (25/10) luz diferida: cuales de las 21 variantes de la pasada corren en cada cuadro. 0..6 = sol con reemplazo de siempre
// (filtro de sombras, color del sol, piel); 7 = sol sin sombra (d0e9) y 8 = sol con mascara de pantalla (7dbbc), con
// reemplazo desde el 25/10; 9..20 = luces de foco / punto (torres, sin reemplazo). Si al mover la camara el juego pasa de
// unas a otras, el log lo deja escrito ("luz del sol: variantes ...").
static const uint64_t kSunPass[21] = {
    0xa748f426e9b978ccULL, 0xb8a29991599380d3ULL, 0xd51409f5f8d54cbdULL, 0xde643fcb8d6a6beaULL, 0xe9c13241d7bc9625ULL,
    0x1f623dbab7ee8019ULL, 0x230d92c927f58da3ULL,
    0xd0e9d81c09b3da66ULL, 0x7dbbc922c9ae74c5ULL,
    0x03b955fa0df6521bULL, 0x142c18270479a113ULL, 0x16c135a014d253b2ULL, 0x2a809f328b164023ULL, 0x5ae81b14fd75960eULL,
    0x68d58aa84c0256f5ULL, 0x7bd80690738f243fULL, 0x9ce9d8463800b399ULL, 0xc33576f12dd818bfULL, 0xca8a31c98b1584acULL,
    0xd5037e255559ea13ULL, 0xf9f5dc3e044ba823ULL };
SunProbe g_sunProbe; std::atomic<unsigned> g_dbgCnt[kDcN];
// (20/12, Agustin: "vistas debugs de materiales texturas cargadas, que valores se le dan") las texturas que tiene puestas el PS en un dibujo
// de cara (0) o de cuerpo (1): tamano, mips y formato de cada ranura. Lo pide la prueba Debug (g_dbgTexReq) y lo lee con DbgTexText()
// (20/12, Agustin: "modelos separado por nombre") inventario de UN cuadro: cada modelo que se dibuja (cantidad de indices + VS + PS), cuantas
// veces, si el mod le cambia el shader y, si se lo reconoce, que es. Lo pide la prueba Debug (g_dbgInvReq = 1) y lo lee DbgInvText()
std::atomic<int> g_dbgInvReq{0}; static std::mutex s_invMx; static std::string s_invText;
struct InvKey { uint64_t vs, ps; UINT idx; int kind; bool repl; unsigned n; uint64_t px = 0; int nq = 0, nqOk = 0; };
// (20/12, Agustin: "ten en cuenta los modelos que no se ven, que estan abajo de") cada dibujo del cuadro anotado (solo el contexto inmediato) lleva
// una consulta de oclusion: cuantos pixeles pasaron la prueba de profundidad. 0 = el modelo se dibuja entero pero queda tapado (o fuera de cuadro)
static const int kInvQ = 768; static ID3D11Query* s_invQ[kInvQ] = {}; static int s_invQKey[kInvQ]; static int s_invQN = 0; static int s_invWait = 0;
thread_local int t_invIdx = -1;
static std::vector<InvKey> s_inv; static std::atomic<int> s_invState{0};
static const char* DbgModelName(UINT idx, uint64_t vs, uint64_t ps) {
    if (idx == 65280) return "boca (interior)";
    if (ps == 0x5ce3ed8702271bc1ULL) return "cara: piel";
    if (ps == 0xce188ae110354aeaULL) return "cara: piel (de cerca, con gestos)";
    const int bp = BodyTexPartOf(idx);
    if (bp == 0) return "brazo / mano";
    if (bp == 1) return "pierna (muslo)";
    if (bp == 2) return "torso";
    if (ps == 0xaa7d1833f6a11481ULL) return "piel del cuerpo (otra parte)";
    if (vs == 0x1c02a92ab4ae3362ULL) return "cuerpo (VS de la piel del cuerpo)";
    if (idx == 9990 || idx == 9714 || idx == 8640) return "botin";
    if (idx == 7284 || idx == 6006 || idx == 7512 || idx == 5550) return "remera (cuello / torso)";
    return "";
}
static void DbgInvNote(uint64_t vs, uint64_t ps, UINT idx, int kind, bool repl) {
    std::lock_guard<std::mutex> lk(s_invMx); t_invIdx = -1;
    for (size_t i = 0; i < s_inv.size(); i++) { auto& e = s_inv[i]; if (e.vs == vs && e.ps == ps && e.idx == idx && e.kind == kind) { e.n++; t_invIdx = (int)i; return; } }
    if (s_inv.size() < 1500) { InvKey k; k.vs = vs; k.ps = ps; k.idx = idx; k.kind = kind; k.repl = repl; k.n = 1; s_inv.push_back(k); t_invIdx = (int)s_inv.size() - 1; }
}
static ID3D11Query* DbgInvQBegin(ID3D11DeviceContext* c) {
    const int ki = t_invIdx; t_invIdx = -1;
    if (ki < 0 || c != g_dev.imm || s_invState.load(std::memory_order_relaxed) != 1 || s_invQN >= kInvQ || !g_dev.dev) return nullptr;
    ID3D11Query*& q = s_invQ[s_invQN]; if (!q) { D3D11_QUERY_DESC d = { D3D11_QUERY_OCCLUSION, 0 }; if (FAILED(g_dev.dev->CreateQuery(&d, &q))) { q = nullptr; return nullptr; } }
    s_invQKey[s_invQN++] = ki; c->Begin(q); return q;
}
static void DbgInvPresent() {   // cuadro 1: empieza a anotar; despues espera las consultas de oclusion (hasta 12 cuadros) y arma el texto
    const int st = s_invState.load();
    if (st == 1) { s_invState = 2; s_invWait = 0; return; }
    if (st == 2) { bool all = true;
        { std::lock_guard<std::mutex> lk(s_invMx);
          for (int i = 0; i < s_invQN; i++) { const int ki = s_invQKey[i]; if (ki < 0) continue; UINT64 px = 0; const HRESULT hr = g_dev.imm->GetData(s_invQ[i], &px, sizeof px, D3D11_ASYNC_GETDATA_DONOTFLUSH);
              if (hr == S_OK) { if (ki < (int)s_inv.size()) { s_inv[ki].px += px; s_inv[ki].nqOk++; } s_invQKey[i] = -1; } else all = false; } }
        if (!all && ++s_invWait < 12) return;
        { std::lock_guard<std::mutex> lk(s_invMx); for (int i = 0; i < s_invQN; i++) { const int ki = s_invQKey[i]; if (ki >= 0 && ki < (int)s_inv.size()) s_inv[ki].nq++; } }
        s_invState = 0; std::lock_guard<std::mutex> lk(s_invMx);
        std::vector<InvKey> v = s_inv; s_inv.clear();
        std::sort(v.begin(), v.end(), [](const InvKey& a, const InvKey& b) { const bool na = DbgModelName(a.idx, a.vs, a.ps)[0] != 0, nb = DbgModelName(b.idx, b.vs, b.ps)[0] != 0; if (na != nb) return na; return a.idx > b.idx; });
        std::string o; char b[300]; unsigned tot = 0, totRepl = 0; for (auto& e : v) { tot += e.n; if (e.repl) totRepl += e.n; }
        snprintf(b, sizeof b, "MODELOS DIBUJADOS EN UN CUADRO: %u dibujos, %u combinaciones distintas (modelo + shaders), %u con un shader del mod\r\n  indices  veces  tipo  VS                PS                mod  pixeles           que es\r\n", tot, (unsigned)v.size(), totRepl); o += b;
        { int hid = 0; for (auto& e : v) if (e.nqOk && !e.px) hid++; snprintf(b, sizeof b, "  pixeles = los que pasaron la prueba de profundidad en su destino (pantalla o mapa de sombra); TAPADO = se dibuja pero no deja ver ni un pixel (%d combinaciones)\r\n", hid); o += b; }
        int shown = 0;
        for (auto& e : v) { if (e.idx < 600 && !DbgModelName(e.idx, e.vs, e.ps)[0]) continue; if (shown++ >= 160) { o += "  (mas, cortado)\r\n"; break; }
            const char* nm = DbgModelName(e.idx, e.vs, e.ps);
            char pxs[48]; if (e.nqOk) snprintf(pxs, sizeof pxs, e.px ? "%llu px" : "TAPADO (0 px)", (unsigned long long)e.px); else snprintf(pxs, sizeof pxs, "px sin medir");
            snprintf(b, sizeof b, "  %7u  %5u  %s  %016llx  %016llx  %s  %-16s  %s\r\n", e.idx, e.n, e.kind == 1 ? "idx " : e.kind == 2 ? "inst" : "otro", (unsigned long long)e.vs, (unsigned long long)e.ps, e.repl ? "si " : "no ", pxs, nm[0] ? nm : "?"); o += b; }
        o += "  (se listan los modelos de 600 indices o mas y todos los reconocidos; '?' = sin nombre conocido: el numero de indices identifica la malla)\r\n";
        s_invText = o; return; }
    if (st == 0 && g_dbgInvReq.exchange(0)) { std::lock_guard<std::mutex> lk(s_invMx); s_inv.clear(); s_invQN = 0; s_invState = 1; }
}
std::string DbgInvText() { std::lock_guard<std::mutex> lk(s_invMx); return s_invText; }
std::atomic<int> g_dbgTexReq{0}; static std::mutex s_dbgTexMx; static std::string s_dbgTex[2];
static const char* DbgFmtName(DXGI_FORMAT f, char* tmp, size_t n) {
    switch ((int)f) { case 71: return "BC1"; case 72: return "BC1 sRGB"; case 74: return "BC2"; case 77: return "BC3"; case 78: return "BC3 sRGB"; case 80: return "BC4"; case 83: return "BC5"; case 95: return "BC6H"; case 98: return "BC7"; case 99: return "BC7 sRGB";
    case 28: return "RGBA8"; case 29: return "RGBA8 sRGB"; case 87: return "BGRA8"; case 91: return "BGRA8 sRGB"; case 10: return "RGBA16F"; case 2: return "RGBA32F"; case 24: return "RGB10A2"; case 26: return "R11G11B10F"; case 34: return "RG16F";
    case 41: return "R32F"; case 54: return "R16F"; case 56: return "R16"; case 61: return "R8"; case 49: return "RG8"; case 39: case 40: case 43: return "profundidad 32"; case 44: case 45: case 46: return "profundidad 24"; }
    snprintf(tmp, n, "formato %d", (int)f); return tmp;
}
static void DbgTexNote(ID3D11DeviceContext* c, int which, UINT idxCount, uint64_t psHash, uint64_t vsHash) {
    static const struct { int slot; const char* n; } kMod[] = { { 21, "piel real color" }, { 23, "quinta textura / cavidad" }, { 24, "piel real normal" }, { 26, "SSGI" }, { 27, "GTAO" }, { 29, "venas" }, { 30, "sombra por personaje (atlas)" },
        { 43, "mascara de la boca" }, { 47, "pliegues de la remera" }, { 48, "SSS en textura (difundida)" }, { 49, "SSS en textura (luz)" }, { 62, "grosor / cavidad de la piel" }, { 63, "opacidad del pelo" }, { 64, "rayos" },
        { 120, "parametros del mod" }, { 123, "musculos / rebote" }, { 126, "datos por vertice del cuerpo" }, { 127, "variantes del cuerpo" } };
    std::string o; char b[300], t[32];
    snprintf(b, sizeof b, "  %s: PS %016llx, VS %016llx, %u indices\r\n", which ? "CUERPO (ultimo dibujo de brazo / pierna / torso)" : "CARA (ultimo dibujo de piel de la cara)", (unsigned long long)psHash, (unsigned long long)vsHash, idxCount); o += b;
    auto one = [&](int slot, const char* name) {
        ID3D11ShaderResourceView* v = nullptr; c->PSGetShaderResources((UINT)slot, 1, &v); if (!v) return;
        ID3D11Resource* r = nullptr; v->GetResource(&r); ID3D11Texture2D* tx = nullptr; if (r) r->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&tx);
        if (tx) { D3D11_TEXTURE2D_DESC d; tx->GetDesc(&d); const double mb = (double)d.Width * d.Height * ((int)d.Format >= 70 && (int)d.Format <= 84 && (int)d.Format != 77 && (int)d.Format != 78 && (int)d.Format != 83 ? 0.5 : (int)d.Format >= 70 && (int)d.Format <= 99 ? 1.0 : 4.0) * (d.MipLevels > 1 ? 1.33 : 1.0) / 1048576.0;
            const std::string org = which == 0 ? FaceGenOrigin(v) : std::string();
            snprintf(b, sizeof b, "    t%-3d %5u x %-5u %2u mips  %-12s ~%5.1f MB  %s%s%s\r\n", slot, d.Width, d.Height, d.MipLevels, DbgFmtName(d.Format, t, sizeof t), mb, name, org.empty() ? "" : " | ", org.c_str()); o += b; tx->Release(); }
        else { snprintf(b, sizeof b, "    t%-3d (no es una textura 2D)  %s\r\n", slot, name); o += b; }
        if (r) r->Release(); v->Release(); };
    for (int sl = 0; sl < 16; sl++) one(sl, "(del juego)");
    for (auto& m : kMod) one(m.slot, m.n);
    std::lock_guard<std::mutex> lk(s_dbgTexMx); s_dbgTex[which & 1] = o;
}
std::string DbgTexText() { std::lock_guard<std::mutex> lk(s_dbgTexMx); std::string o = s_dbgTex[0] + s_dbgTex[1]; return o.empty() ? "  (todavia no se dibujo ninguna cara ni cuerpo desde que empezo el paso)\r\n" : o; }
static std::atomic<int> s_sunDraws[21];
static inline void SunPassNote(uint64_t h) {
    for (int i = 0; i < 21; i++) if (kSunPass[i] == h) { s_sunDraws[i].fetch_add(1, std::memory_order_relaxed); return; }
}
static inline int SunPassIndex(uint64_t h) { for (int i = 0; i < 9; i++) if (kSunPass[i] == h) return i; return -1; }   // solo las del sol
// (26/10) ancho de la vista mas grande en la que corrio una pasada del sol (cuadro anterior y este)
static std::atomic<UINT> s_sunVpMaxPrev{0}, s_sunVpMaxCur{0}; static std::atomic<int> s_sunSmallSkips{0};
static bool SunPassSmallView(ID3D11DeviceContext* c, uint64_t h) {
    D3D11_VIEWPORT vp[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT n = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE;
    c->RSGetViewports(&n, vp);
    if (!n) return false;
    UINT w = (UINT)vp[0].Width, hgt = (UINT)vp[0].Height;
    UINT cur = s_sunVpMaxCur.load(); while (w > cur && !s_sunVpMaxCur.compare_exchange_weak(cur, w)) {}
    UINT ref = (std::max)(s_sunVpMaxPrev.load(), s_sunVpMaxCur.load());
    bool tooSmall = ref > 0 && w * 4 < ref * 3;
    { static std::mutex mx; static std::set<uint64_t> seen; uint64_t key = h ^ ((uint64_t)w << 1) ^ ((uint64_t)hgt << 20); bool first;
      { std::lock_guard<std::mutex> lk(mx); first = seen.size() < 40 && seen.insert(key).second; }
      if (first) Log("luz del sol: %08llx en una vista de %ux%u (la mas grande vista: %u)%s", (unsigned long long)(h >> 32), w, hgt, ref, tooSmall ? " -> vista chica: no se copia el sol" : ""); }
    if (tooSmall) s_sunSmallSkips++;
    return tooSmall;
}
static std::string SunPassList(uint32_t mask, const int* n) {
    std::string r; char b[48];
    for (int i = 0; i < 21; i++) if (mask & (1u << i)) { snprintf(b, sizeof(b), "%s%08llx%s x%d", r.empty() ? "" : ", ", (unsigned long long)(kSunPass[i] >> 32), i == 7 ? " (sol sin sombra)" : i == 8 ? " (sol con mascara)" : i > 8 ? " (foco)" : "", n ? n[i] : 0); r += b; }
    return r.empty() ? "ninguna" : r;
}
// (27/10) registro del sol: ajustes. Al empezar, los del sol / luz / sombras; despues cada valor que cambia (menu, teclas, recarga del ini)
static void SunSettingsPresent() {
    static double next = 0; double t = Now(); if (t < next) return; next = t + 1.0;
    static float prev[kParamCount][4]; static bool first = true;
    static const int kSunRows[] = { 4, 20, 21, 30, 34, 44, 47, 53, 54, 64, 83, 85, 87, 101, 102, 109, 111, 121, 134, 150, 151, 152, 296, 312, 313, 314, 450 };
    const char* cn = "xyzw";
    if (first) {
        first = false; memcpy(prev, g_cfg.live, sizeof(prev));
        for (int r : kSunRows) SunLog("ajuste al empezar: fila %d = x %.3f  y %.3f  z %.3f  w %.3f", r, g_cfg.live[r][0], g_cfg.live[r][1], g_cfg.live[r][2], g_cfg.live[r][3]);
        return;
    }
    // filas que escribe la DLL sola (tiempos, sol medido, tabla de tonos de piel, vista, cuadro): no son ajustes
    auto autoRow = [](int r) { return r == 10 || r == 23 || r == 24 || r == 44 || r == 63 || r == 93 || (r >= 111 && r <= 114) || r == 157 || r == 159
                                      || (r >= 192 && r <= 254) || r == 255 || r == 257 || (r >= 264 && r <= 284) || r == 312 || r == 452 || r == 453 || (r >= 460 && r <= 493) || r == 494 || r == 495 || r == 498 || r == 504 || r == 509 || r == 511 || (r >= 656 && r <= 720); };   // (15/12) 656..720 sondas de luz por jugador   // (13/11 tanda 2) 498 camara   // (13/11) 460-493 sudor 2   // (12/11) 452 / 453 sol libre
    // y por si falta alguna: un valor que cambia 5 segundos seguidos se toma como automatico y no se anota mas
    static unsigned char streak[kParamCount][4]; static bool muted[kParamCount][4];
    int lines = 0;
    for (int r = 0; r < kParamCount; r++) for (int c = 0; c < 4; c++) {
        float v = g_cfg.live[r][c];
        if (v == prev[r][c]) { streak[r][c] = 0; continue; }
        float was = prev[r][c]; prev[r][c] = v;
        if (autoRow(r) || muted[r][c]) continue;
        if (++streak[r][c] >= 5) { muted[r][c] = true; SunLog("ajuste: %c%d cambia solo (lo mueve la DLL): no se anota mas", cn[c], r); continue; }
        if (lines++ < 40) SunLog("ajuste: %c%d %.3f -> %.3f", cn[c], r, was, v);
    }
    if (lines > 40) SunLog("ajuste: %d cambios mas en este segundo (no anotados)", lines - 40);
}
int SceneShadowFixStats(int* skipped); void SceneShadowFixRejects(int* r3);   // (mas abajo, junto a los ganchos de Map / Unmap)
static void SunPassPresent() {
    SunSettingsPresent();
    static uint32_t lastMask = 0xffffffffu; static int lines = 0; static double nextSum = 0;
    static int frames = 0, framesOrig = 0, framesNone = 0, switches = 0, sums = 0;
    int n[21]; uint32_t mask = 0;
    for (int i = 0; i < 21; i++) { n[i] = s_sunDraws[i].exchange(0, std::memory_order_relaxed); if (n[i]) mask |= 1u << i; }
    s_sunVpMaxPrev = s_sunVpMaxCur.exchange(0);
    frames++; if (!(mask & 0x1ffu)) framesNone++; else if (!(mask & 0x7fu)) framesOrig++;
    // solo cambian las del sol (los focos de noche entran y salen todo el tiempo); los cuadros sin ninguna pasada del sol
    // (uno suelto cada tanto) van solo al resumen de 10 s, si no llenaban el tope de lineas en un minuto
    if ((mask & 0x1ffu) && (mask & 0x1ffu) != lastMask) {
        if (lastMask != 0xffffffffu) switches++;
        if (lines < 200) { lines++; Log("luz del sol: variantes en el cuadro %d: %s", s_presentNo.load(), SunPassList(mask, n).c_str()); }
        lastMask = mask & 0x1ffu;
    }
    // (26/10) sol en mundo cuadro a cuadro contra el sol del archivo del cielo y contra la camara: en las repeticiones el sol de
    // la luz se aleja del cielo (log de 7894072). Si la direccion de la luz respecto de la camara queda fija mientras la camara
    // gira, el motor arma la luz por camara (iluminacion de repeticion); si salta solo en los cortes, es un preset por toma.
    static int dFrames = 0, dOff = 0, dJumps = 0, dLines = 0, dLastF = -1; static bool dWasOff = false;
    static float dMax = 0, azMin = 1e9f, azMax = -1e9f, camMin = 1e9f, camMax = -1e9f, relMin = 1e9f, relMax = -1e9f, dPrev[3] = {};
    static float resMin = 1e9f, resMax = -1e9f, upMin = 1e9f, upMax = -1e9f;   // (27/10) modelo: rumbo de la luz = rumbo del cielo + 2 x (camara + 90)
    { std::vector<float> L, S, K; int lf = -1, sf = -2;
      if (NamedCBRead("LightCB", L, &lf) && L.size() >= 4 && NamedCBRead("SceneCB", S, &sf) && S.size() >= 64 && lf == sf && lf != dLastF
          && NamedAge("SkyMatCB") >= 0 && NamedAge("SkyMatCB") <= 30 && NamedCBRead("SkyMatCB", K) && K.size() >= 16) {
          dLastF = lf;
          const float* M = &S[32]; float w[3], k[3] = { K[12], K[13], K[14] };
          for (int i = 0; i < 3; i++) w[i] = M[4 * i] * L[0] + M[4 * i + 1] * L[1] + M[4 * i + 2] * L[2];   // (24/12) mundo = M l (con M^T la medida inventaba 35 a 139 grados de diferencia con el cielo)
          float wn = sqrtf(w[0] * w[0] + w[1] * w[1] + w[2] * w[2]), kn = sqrtf(k[0] * k[0] + k[1] * k[1] + k[2] * k[2]);
          if (wn > 1e-6f && kn > 1e-6f) {
              for (int i = 0; i < 3; i++) { w[i] /= wn; k[i] /= kn; }
              if (w[1] < 0) { w[0] = -w[0]; w[1] = -w[1]; w[2] = -w[2]; }
              float dev = acosf(std::clamp(w[0] * k[0] + w[1] * k[1] + w[2] * k[2], -1.0f, 1.0f)) * 57.2958f;
              float az = atan2f(w[2], w[0]) * 57.2958f, cam = atan2f(M[10], M[2]) * 57.2958f;   // columna 2 = eje z de la camara en el mundo
              float rel = fmodf(az - cam + 540.0f, 360.0f) - 180.0f;
              // (27/10) log del 26/10 22:01: la luz del motor se separa del cielo 2 x (rumbo de la camara + 90) y la altura no cambia
              float res = fmodf(az - (atan2f(k[2], k[0]) * 57.2958f + 2.0f * (cam + 90.0f)) + 1080.0f, 360.0f) - 180.0f;
              resMin = (std::min)(resMin, res); resMax = (std::max)(resMax, res); upMin = (std::min)(upMin, w[1] - k[1]); upMax = (std::max)(upMax, w[1] - k[1]);
              if (dFrames > 0 && acosf(std::clamp(w[0] * dPrev[0] + w[1] * dPrev[1] + w[2] * dPrev[2], -1.0f, 1.0f)) * 57.2958f > 3.0f) dJumps++;
              for (int i = 0; i < 3; i++) dPrev[i] = w[i];
              SunWatchFrame(w, dev, lf);
              {   SunProbe& sp = g_sunProbe; sp.ok = true; sp.frame = lf; sp.t = Now(); for (int i = 0; i < 3; i++) { sp.w[i] = w[i]; sp.k[i] = k[i]; }   // (08/12 xkjcco) para la seccion Debug
                  sp.alt = asinf(std::clamp(w[1], -1.0f, 1.0f)) * 57.2958f; sp.az = az; sp.skyAlt = asinf(std::clamp(k[1], -1.0f, 1.0f)) * 57.2958f; sp.skyAz = atan2f(k[2], k[0]) * 57.2958f;
                  sp.dev = dev; sp.cam = cam; sp.mask = mask & 0x1ffu; DbgCnt(kDcSunMeas);
                  for (int i = 0; i < 4; i++) { sp.col[i] = L.size() >= 8 ? L[4 + i] : 0.0f; sp.ex[i] = S.size() >= 80 ? S[76 + i] : 0.0f; } }
              // (27/10) registro del sol: estado una vez por segundo (pedido de Agustin: todo lo del sol y la luz en un txt)
              { static double nextSt = 0; double tn = Now();
                if (tn >= nextSt) { nextSt = tn + 1.0;
                    float ex[4] = {}; if (S.size() >= 80) for (int i = 0; i < 4; i++) ex[i] = S[76 + i];
                    float c0[4] = {}, c1[4] = {}; for (int i = 0; i < 4; i++) { if (L.size() >= 8) c0[i] = L[4 + i]; if (L.size() >= 12) c1[i] = L[8 + i]; }
                    float skyAz = atan2f(k[2], k[0]) * 57.2958f;
                    SunLog("estado: cuadro %d | luz del juego en mundo (%.3f, %.3f, %.3f) altura %.1f rumbo %.0f | sol del cielo (%.3f, %.3f, %.3f) altura %.1f rumbo %.0f | diferencia %.1f grados (resto del modelo 2x %.0f) | camara rumbo %.0f, luz respecto de la camara %.0f | luz en vista (%.3f, %.3f, %.3f) | color del sol (%.3f, %.3f, %.3f | %.3f) color 1 (%.3f, %.3f, %.3f | %.3f) | exposicion (%.3f, %.3f, %.3f, %.3f) | pasadas: %s",
                        lf, w[0], w[1], w[2], asinf(std::clamp(w[1], -1.0f, 1.0f)) * 57.2958f, az, k[0], k[1], k[2], asinf(std::clamp(k[1], -1.0f, 1.0f)) * 57.2958f, skyAz,
                        dev, res, cam, rel, L[0], L[1], L[2], c0[0], c0[1], c0[2], c0[3], c1[0], c1[1], c1[2], c1[3], ex[0], ex[1], ex[2], ex[3], SunPassList(mask & 0x1ffu, n).c_str());
                } }   // (26/10) quien escribe el sol de las repeticiones (sunwatch.cpp)
              dFrames++; dMax = (std::max)(dMax, dev); if (dev > 5.0f) dOff++;
              azMin = (std::min)(azMin, az); azMax = (std::max)(azMax, az); camMin = (std::min)(camMin, cam); camMax = (std::max)(camMax, cam);
              relMin = (std::min)(relMin, rel); relMax = (std::max)(relMax, rel);
              bool off = dev > 5.0f;
              if (off != dWasOff && dLines < 300) { dLines++;
                  Log("luz del sol: cuadro %d, el sol de la luz %s del sol del cielo (%.1f grados; luz en mundo %.3f %.3f %.3f, rumbo %.0f, camara %.0f, luz respecto de la camara %.0f)",
                      lf, off ? "se separa" : "vuelve al", dev, w[0], w[1], w[2], az, cam, rel); }
              dWasOff = off;
          } } }
    double t = Now();
    if (t > nextSum) {
        if (nextSum > 0 && dFrames > 0 && sums <= 120)
            Log("luz del sol (10 s): %d cuadros medidos, %d con la luz a mas de 5 grados del cielo (maximo %.1f), %d saltos de mas de 3 grados entre cuadros; rumbo de la luz %.0f..%.0f, de la camara %.0f..%.0f, luz respecto de la camara %.0f..%.0f",
                dFrames, dOff, dMax, dJumps, azMin, azMax, camMin, camMax, relMin, relMax);
        if (nextSum > 0 && dFrames > 0 && sums <= 120 && dMax > 5.0f)
            Log("luz del sol (10 s): rumbo de la luz menos (rumbo del cielo + 2 x (camara + 90)) %.1f..%.1f grados; altura de la luz menos la del cielo %.3f..%.3f",
                resMin, resMax, upMin, upMax);
        resMin = upMin = 1e9f; resMax = upMax = -1e9f;
        dFrames = dOff = dJumps = 0; dMax = 0; azMin = camMin = relMin = 1e9f; azMax = camMax = relMax = -1e9f;
        if (nextSum > 0 && frames > 0 && framesNone < frames && sums++ < 120)
            Log("luz del sol (10 s): %d cuadros, %d solo con el sol sin sombra / con mascara (d0e9 / 7dbbc), %d sin pasada de sol, %d cambios de variante, LightCB desde la copia alternativa %d, pasadas del sol en vista chica (sin copiar) %d",
                frames, framesOrig, framesNone, switches, g_lightAltFrames.exchange(0), s_sunSmallSkips.exchange(0));
        // direccion del sol que usa la luz (m_lightDir0, espacio de vista) contra la direccion con la que se arma el shadow map
        // (la recta en la que las coordenadas x / y de m_shadowProjection no cambian). Si no coinciden, el lado iluminado y la
        // sombra proyectada no concuerdan. Tambien las dos en espacio mundo (deberian quedar quietas al mover la camara).
        { std::vector<float> L, S; int lf = -1, sf = -2;
          if (sums <= 120 && NamedCBRead("LightCB", L, &lf) && L.size() >= 4 && NamedCBRead("SceneCB", S, &sf) && S.size() >= 64 && lf == sf) {
              auto nrm = [](float* v) { float n = sqrtf(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]); if (n > 1e-8f) { v[0] /= n; v[1] /= n; v[2] /= n; } return n; };
              float l[3] = { L[0], L[1], L[2] }; float a[3] = { S[48], S[49], S[50] }, b[3] = { S[52], S[53], S[54] };
              float d[3] = { a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0] };
              if (nrm(l) > 1e-8f && nrm(d) > 1e-8f) {
                  float c = fabsf(l[0] * d[0] + l[1] * d[1] + l[2] * d[2]); float ang = acosf((std::min)(c, 1.0f)) * 57.2958f;
                  const float* M = &S[32];
                  auto toW = [&](const float* v, float* w) { for (int i = 0; i < 3; i++) w[i] = M[4 * i] * v[0] + M[4 * i + 1] * v[1] + M[4 * i + 2] * v[2]; if (w[1] < 0) { w[0] = -w[0]; w[1] = -w[1]; w[2] = -w[2]; } };
                  float lw[3], dw[3]; toW(l, lw); toW(d, dw);
                  Log("luz del sol: direccion de la luz (vista %.3f %.3f %.3f | mundo %.3f %.3f %.3f) y del shadow map (mundo %.3f %.3f %.3f): %.1f grados entre las dos",
                      l[0], l[1], l[2], lw[0], lw[1], lw[2], dw[0], dw[1], dw[2], ang);
              } } }
        if (sums <= 120 && g_cfg.motorPatch && (g_cfg.motorShadowFix == 2 || g_cfg.motorShadowFix == 4)) { int sk = 0, fx = SceneShadowFixStats(&sk); int rj[3]; SceneShadowFixRejects(rj); Log("sombra_parche (10 s): m_shadowProjection corregida en %d subidas del cbuffer de escena, %d sin tocar (sin sombra o sin rotacion; de esas, no era la escena %d, sombra no ortogonal %d; buffers con ventana descartados %d)", fx, sk, rj[0], rj[1], rj[2]); }
        nextSum = t + 10.0; frames = framesOrig = framesNone = switches = 0;
    }
}
std::string NamedOrigin(ID3D11ShaderResourceView* v) {
    std::lock_guard<std::mutex> lk(s_namedMutex);
    for (auto& kv : s_named) if (kv.second.srv == v) return kv.first.rfind("file:", 0) == 0 ? "archivo del mod: " + kv.first.substr(5) : "recurso del mod: " + kv.first;
    if (v == g_dev.paramSRV) return "parametros del mod (t120)";
    return "";
}
static void ReleaseNamed() {
    std::lock_guard<std::mutex> lk(s_namedMutex);
    for (auto& kv : s_named) { if (kv.second.buf) kv.second.buf->Release(); if (kv.second.srv) kv.second.srv->Release(); }
    s_named.clear();
}

// ---------------------------------------------------------------- texturas de parametros (t120)
static bool CreateParamTex(ID3D11Texture1D** tex, ID3D11ShaderResourceView** srv) {
    if (!g_dev.dev) return false;
    D3D11_TEXTURE1D_DESC d{}; d.Width = kParamCount; d.MipLevels = 1; d.ArraySize = 1;
    d.Format = DXGI_FORMAT_R32G32B32A32_FLOAT; d.Usage = D3D11_USAGE_DYNAMIC;
    d.BindFlags = D3D11_BIND_SHADER_RESOURCE; d.CPUAccessFlags = D3D11_CPU_ACCESS_WRITE;
    if (FAILED(g_dev.dev->CreateTexture1D(&d, nullptr, tex))) return false;
    return SUCCEEDED(g_dev.dev->CreateShaderResourceView(*tex, nullptr, srv));
}

// (12/11, Agustin: "agregues por slider la posibilidad de probar las versiones viejas, hasta anteayer, con un selector en slider, es para
// grabar un video") z437 VERSION DEL PASTO para comparar: 0 = la actual; 1 = 12/11 madrugada (antes de: reparto sin filas, hojas sueltas
// altas, base menos saturada, pelota asentada, sombra suave, TAA nuevo, puntas humedas / encendidas al azar, hojas medianas de cerca);
// 2 = 11/11 noche (antes de: hojas angostas, mismo alto y brillo a toda distancia, viento nuevo, brillo estable, cielo en el pasto, el sol
// en las puntas, desgaste real); 3 = 11/11 tarde (natural nuevo con hojas 3D, todavia de ~9 cm, sin relleno de atlas ni corte parejo,
// con la luz propia vieja); 4 = 10/11, anteayer (atlas viejo, sin hojas 3D). Cada cosa nueva vuelve a su valor "como antes" (su control
// en 0) en la GPU y en las cuentas del pasto de la DLL, SIN tocar g_cfg.live ni el ini: volver a 0 deja todo como estaba. Lo que cambio
// en el codigo sin control propio (p. ej. el brillo parejo de las hojas 3D) queda como hoy: es la vista mas cercana a cada version
struct GrassVerOv { int ver, r, c; float v; };
static const GrassVerOv kGrassVer[] = {
    // >= 1: lo de 12/11 02:00 en adelante
    {1, 438, 0, 0.0f}, {1, 438, 1, 0.0f}, {1, 438, 3, 0.0f}, {1, 437, 1, 0.0f},
    {1, 439, 0, 0.0f}, {1, 439, 2, 0.0f}, {1, 439, 3, 0.0f},
    {1, 440, 0, 0.0f}, {1, 440, 1, 0.0f}, {1, 440, 2, 0.0f}, {1, 440, 3, 0.0f},
    {1, 442, 0, 0.0f}, {1, 442, 1, 0.0f}, {1, 442, 2, 0.0f}, {1, 442, 3, 0.0f},   // (12/11 20:00-20:30) reaccion a la pelota, pelota asentada, lineas y franjas gastadas
    {1, 443, 0, 0.0f}, {1, 443, 1, 0.0f}, {1, 443, 2, 0.0f}, {1, 443, 3, 0.0f},
    {1, 444, 0, 0.0f}, {1, 444, 1, 0.0f},
    {1, 445, 0, 0.0f}, {1, 445, 1, 0.0f}, {1, 445, 2, 0.0f}, {1, 445, 3, 0.0f},
    {1, 447, 3, 0.0f},   // (12/11 23:45) w447 sombra real en las puntas
    {1, 447, 0, 0.0f}, {1, 456, 0, 0.0f},   // (13/11) x447 sombra con el mismo verde, x456 color del pasto elegido
    {1, 449, 0, 0.0f}, {1, 449, 1, 0.0f}, {1, 449, 2, 0.0f}, {1, 449, 3, 0.0f},   // (13/11) desenfoque de movimiento y TAA nuevos (como antes)
    {1, 454, 0, 0.0f}, {1, 454, 1, 0.0f}, {1, 454, 2, 0.0f}, {1, 454, 3, 0.0f},
    {1, 446, 0, 0.0f}, {1, 446, 1, 0.0f}, {1, 446, 2, 0.0f}, {1, 446, 3, 0.0f},   // (13/11 tanda 2) pelota v2, zona, malla, TAA
    {1, 447, 1, 0.0f}, {1, 447, 2, 0.0f}, {1, 448, 0, 0.0f}, {1, 448, 1, 0.0f}, {1, 448, 2, 0.0f},   // cielo en la sombra, pisadas v2, 448
    {1, 496, 0, 0.0f}, {1, 496, 1, 0.0f}, {1, 496, 2, 0.0f}, {1, 497, 0, 0.0f}, {1, 497, 1, 0.0f},   // luz de cerca, TAA del pasto
    {1, 507, 0, 0.0f},   // (13/11 siguiente) x507 el pasto acompana a la pelota
    {1, 506, 0, 0.0f}, {1, 506, 1, 0.0f},   // (13/11 siguiente) x506 sol en las puntas segun su altura, y506 rayos en algunas hojas
    {1, 505, 0, 0.0f},   // (13/11) x505 botines en el pasto (como antes)
    {1, 512, 0, 0.0f}, {1, 512, 1, 0.0f}, {1, 512, 2, 0.0f},   // (14/11) contraluz con el color de la hoja, verde siempre verde, menos paja desde arriba
    {1, 513, 0, 0.0f}, {1, 513, 1, 0.0f}, {1, 513, 2, 0.0f}, {1, 513, 3, 0.0f},   // (14/11) hondura de la mata, contacto, cielo en la sombra, cera
    // >= 2: 12/11 00:00 - 01:40
    {2, 432, 0, 0.0f}, {2, 432, 3, 0.0f}, {2, 433, 0, 1.0f}, {2, 433, 1, 0.0f}, {2, 433, 3, 0.0f},
    {2, 436, 0, 0.0f}, {2, 436, 1, 0.0f}, {2, 436, 2, 0.0f}, {2, 436, 3, 0.0f}, {2, 431, 0, 0.0f},
    // >= 3: 11/11 18:30 - 23:59 (luz propia nueva y290, corte parejo w108, 28 mm w296, relleno / variacion / desparejas, ancho w425)
    {3, 290, 1, 1.0f}, {3, 108, 3, 0.0f}, {3, 296, 3, 90.0f}, {3, 403, 1, 0.0f}, {3, 403, 2, 0.0f}, {3, 403, 3, 0.0f}, {3, 425, 3, 1.0f},
    // >= 4: antes del natural nuevo (11/11 15:20): atlas viejo y sin hojas 3D
    {4, 412, 2, 1.0f}, {4, 410, 2, 0.0f},
};
static int GrassVer() { const float z = g_cfg.live[437][2]; return z > 0.5f ? (int)std::clamp(z + 0.5f, 1.0f, 4.0f) : 0; }
float GrassLive(int r, int c) {
    const int ver = GrassVer();
    float v = g_cfg.live[r][c];
    if (ver > 0) for (const GrassVerOv& o : kGrassVer) if (o.r == r && o.c == c && ver >= o.ver) v = o.v;
    return v;
}

static void UploadParams() {
    if (!g_dev.imm || !g_dev.paramTex) return;
    static float p[kParamCount][4], q[kParamCount][4];
    struct Ov { int set; int idx, comp; float v; };
    std::vector<Ov> ovs;
    {
        std::lock_guard<std::mutex> lk(g_cfgMutex);
        memcpy(p, g_cfg.live, sizeof(p));
        { const int ver = GrassVer(); if (ver > 0) for (const GrassVerOv& o : kGrassVer) if (ver >= o.ver) p[o.r][o.c] = o.v; }   // (12/11) z437 version del pasto
        if (p[139][0] > 0.5f) p[104][0] = 1.0f;   // (20/10) pasto v5: necesita el pasto v3 (x104) prendido en la GPU
        p[258][0] = (g_cfg.motorPatch && g_cfg.motorSunFix && g_cfg.motorShadowFix == 0) ? 1.0f : 0.0f;   // (02/11) x258: la luz esta corregida y el shadow map no (los shaders del sol no miden grosor con el)
        if (g_cfg.camNoDof && FreeCamActive()) { p[41][3] = 2.0f; p[137][0] = 0.0f; }   // (14/11 h) camara libre sin desenfoque: w41 = 2 deja el CoC en 0 (993cea4b), sin bokeh
        // (15/11, Agustin: "permitirme apagar o prender el desenfoque de movimiento") camara libre sin desenfoque de movimiento: el PS de la
        // composicion del desenfoque (24943e55, nuestro reemplazo) con x138 = 1 e y138 = 0 escribe cero = nada que mezclar. Solo en la GPU: el ini no cambia
        if (g_cfg.camNoMblur && FreeCamActive()) { p[138][0] = 1.0f; p[138][1] = 0.0f; }
        p[147][3] = 1.0f;   // (20/10) w147: esta DLL iguala la cabeza de las caras genericas con la cara (reglas PS + VS)
        p[393][3] = g_tlClock;   // (10/11) fase guardada del ciclo (solluz.cpp) x periodo; antes el reloj (s mod 3600)   // (09/11) w393: reloj en segundos (vuelve a 0 cada hora) para el ciclo de dia y noche de la luz del editor (w392)
        p[393][2] = g_solRealActivo;   // (09/11) z393 = 1: el sol real del motor esta prendido en el editor (el shader deja de imitarlo)
        for (auto& kv : g_cfg.rules) {
            if (kv.second.paramSet < 0) continue;
            for (auto& a : kv.second.actions) if (a.kind == RuleAction::SetParam) {
                float v = a.value;
                if (!a.var.empty()) { auto it = g_cfg.vars.find(a.var); v = it == g_cfg.vars.end() ? 0.f : it->second; }
                ovs.push_back({kv.second.paramSet, a.idx, a.comp, v});
            }
        }
    }
    D3D11_MAPPED_SUBRESOURCE m;
    if (SUCCEEDED(g_dev.imm->Map(g_dev.paramTex, 0, D3D11_MAP_WRITE_DISCARD, 0, &m))) { memcpy(m.pData, p, sizeof(p)); g_dev.imm->Unmap(g_dev.paramTex, 0); }
    // textura de parametros para las parcelas lejanas del pasto (la variante minima del juego): igual que la normal
    // con la marca w60 = 1 -> el VS del pasto las escala para que cubran su celda de 3 m
    if (!g_dev.grassTex) CreateParamTex(&g_dev.grassTex, &g_dev.grassSRV);
    if (g_dev.grassTex) { memcpy(q, p, sizeof(q)); q[63][3] = 1.0f;
        if (SUCCEEDED(g_dev.imm->Map(g_dev.grassTex, 0, D3D11_MAP_WRITE_DISCARD, 0, &m))) { memcpy(m.pData, q, sizeof(q)); g_dev.imm->Unmap(g_dev.grassTex, 0); } }
    int maxSet = -1; for (auto& o : ovs) maxSet = (std::max)(maxSet, o.set);
    // (25/10 d) los hilos de dibujo leen altSRV sin lock (ParamSRVFor): con lugar reservado, agregar texturas no mueve el arreglo
    if (g_dev.altSRV.capacity() < 64) { g_dev.altSRV.reserve(64); g_dev.altTex.reserve(64); }
    for (int s = 0; s <= maxSet && s < 64; s++) {
        while ((int)g_dev.altTex.size() <= s) {
            ID3D11Texture1D* t = nullptr; ID3D11ShaderResourceView* v = nullptr;
            if (!CreateParamTex(&t, &v)) return;
            g_dev.altTex.push_back(t); g_dev.altSRV.push_back(v);
        }
        memcpy(q, p, sizeof(q));
        for (auto& o : ovs) if (o.set == s) q[o.idx][o.comp] = o.v;
        if (SUCCEEDED(g_dev.imm->Map(g_dev.altTex[s], 0, D3D11_MAP_WRITE_DISCARD, 0, &m))) { memcpy(m.pData, q, sizeof(q)); g_dev.imm->Unmap(g_dev.altTex[s], 0); }
    }
}

// ---------------------------------------------------------------- estado por contexto
struct CtxState { const ShaderEntry* ps = nullptr; const ShaderEntry* vs = nullptr; const ShaderEntry* cs = nullptr; ID3D11Device* dev = nullptr; bool devKnown = false; ID3D11Buffer* lastHairCB = nullptr; uint64_t lastFace = 0; bool clothCS = false; ID3D11DepthStencilView* shadowDSV = nullptr; bool gameShadow = false; int est = 0; int hsCas = -1; const void* hsB2 = nullptr; bool hsWorld = false; const void* kitB2 = nullptr; UINT kitB2o = 0; int hsOrd = 0; int kitSeen = 0; SpCtx sp; };   // hs*: (22/12) cascada y b2 con que se armo el b2 del atlas en esta grabacion
   // shadowDSV: (27/10 c) el DSV puesto es el shadow map del sol del juego (sombra de la cabeza)   // clothCS: el CS puesto es el simulador del mod de ropa (diagnostico en Dispatch)   // lastHairCB: b11 de la ultima cara dibujada en este contexto (la boca la hereda)
static std::unordered_map<ID3D11DeviceContext*, CtxState> s_ctx;
static std::shared_mutex s_ctxMutex;
// (14/11 0kygek) ~30 llamadas por dibujo: el ultimo contexto de cada hilo queda en cache (sin candado ni busqueda). Seguro porque
// unordered_map no mueve sus nodos al crecer y s_ctx nunca borra entradas: la referencia sigue valida para siempre
static CtxState& Ctx(ID3D11DeviceContext* c) {
    thread_local ID3D11DeviceContext* t_lastC = nullptr; thread_local CtxState* t_lastS = nullptr;
    if (c == t_lastC && t_lastS) return *t_lastS;
    CtxState* s;
    { std::shared_lock<std::shared_mutex> lk(s_ctxMutex); auto it = s_ctx.find(c); s = it != s_ctx.end() ? &it->second : nullptr; }
    if (!s) { std::unique_lock<std::shared_mutex> lk(s_ctxMutex); s = &s_ctx[c]; }
    t_lastC = c; t_lastS = s; return *s;
}

// ---------------------------------------------------------------- originales
using PFN_CreateVS = HRESULT(STDMETHODCALLTYPE*)(ID3D11Device*, const void*, SIZE_T, ID3D11ClassLinkage*, ID3D11VertexShader**);
using PFN_CreatePS = HRESULT(STDMETHODCALLTYPE*)(ID3D11Device*, const void*, SIZE_T, ID3D11ClassLinkage*, ID3D11PixelShader**);
using PFN_CreateCS = HRESULT(STDMETHODCALLTYPE*)(ID3D11Device*, const void*, SIZE_T, ID3D11ClassLinkage*, ID3D11ComputeShader**);
using PFN_CreateDC = HRESULT(STDMETHODCALLTYPE*)(ID3D11Device*, UINT, ID3D11DeviceContext**);
using PFN_SetPS = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11PixelShader*, ID3D11ClassInstance* const*, UINT);
using PFN_SetVS = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11VertexShader*, ID3D11ClassInstance* const*, UINT);
using PFN_SetCS = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11ComputeShader*, ID3D11ClassInstance* const*, UINT);
using PFN_DrawIdx = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, UINT, INT);
using PFN_Draw = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, UINT);
using PFN_DrawIdxInst = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, UINT, UINT, INT, UINT);
using PFN_DrawInst = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, UINT, UINT, UINT);
using PFN_Present = HRESULT(STDMETHODCALLTYPE*)(IDXGISwapChain*, UINT, UINT);
using PFN_Resize = HRESULT(STDMETHODCALLTYPE*)(IDXGISwapChain*, UINT, UINT, UINT, DXGI_FORMAT, UINT);
using PFN_D3D11CreateDevice = HRESULT(WINAPI*)(IDXGIAdapter*, D3D_DRIVER_TYPE, HMODULE, UINT, const D3D_FEATURE_LEVEL*, UINT, UINT, ID3D11Device**, D3D_FEATURE_LEVEL*, ID3D11DeviceContext**);
using PFN_D3D11CreateDeviceAndSwapChain = HRESULT(WINAPI*)(IDXGIAdapter*, D3D_DRIVER_TYPE, HMODULE, UINT, const D3D_FEATURE_LEVEL*, UINT, UINT, const DXGI_SWAP_CHAIN_DESC*, IDXGISwapChain**, ID3D11Device**, D3D_FEATURE_LEVEL*, ID3D11DeviceContext**);

static PFN_CreateVS o_CreateVS; static PFN_CreatePS o_CreatePS; static PFN_CreateCS o_CreateCS; static PFN_CreateDC o_CreateDC;
static PFN_SetPS o_SetPS[2]; static PFN_SetVS o_SetVS[2]; static PFN_SetCS o_SetCS[2];
static PFN_DrawIdx o_DrawIdx[2]; static PFN_Draw o_Draw[2]; static PFN_DrawIdxInst o_DrawIdxInst[2]; static PFN_DrawInst o_DrawInst[2];
using PFN_DrawIdxInstInd = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11Buffer*, UINT);
static PFN_DrawIdxInstInd o_DrawIdxInstInd[2];   // (25/10) DrawIndexedInstancedIndirect: lo usa el pasto v3 (lista de parcelas en la GPU)
static PFN_Present o_Present; static PFN_Resize o_Resize;
using PFN_ClearDSV = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11DepthStencilView*, UINT, FLOAT, UINT8);
static PFN_ClearDSV o_ClearDSV[2];
// (25/10 e) listas de comandos: los dibujos de la piel grabados en un contexto diferido cuentan cuando su lista se ejecuta
using PFN_ExecCL = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11CommandList*, BOOL);
using PFN_FinishCL = HRESULT(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, BOOL, ID3D11CommandList**);
static PFN_ExecCL o_ExecCL[2]; static PFN_FinishCL o_FinishCL[2];
// (26/10 g) cambios de targets y ClearState: la emision pendiente del pasto (despues de la base de la cancha) sale antes.
// (27/10 c) OMSetRenderTargets tambien dice si el DSV puesto es el shadow map del sol (sombra de la cabeza)
using PFN_OMSetRT = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, ID3D11RenderTargetView* const*, ID3D11DepthStencilView*);
using PFN_OMSetRTU = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, ID3D11RenderTargetView* const*, ID3D11DepthStencilView*, UINT, UINT, ID3D11UnorderedAccessView* const*, const UINT*);
using PFN_ClearState = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*);
static PFN_OMSetRT o_OMSetRT[2]; static PFN_OMSetRTU o_OMSetRTU[2]; static PFN_ClearState o_ClearState[2];
// (25/10 e) diagnostico de la ropa contra el cuerpo: en el despacho del simulador del mod de ropa se copia su lista de
// instancias (t18: matriz de mundo de cada prenda) para comparar con los personajes del lote (cada 20 s, ver cuerpo.cpp)
using PFN_Dispatch = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, UINT, UINT);
static PFN_Dispatch o_Dispatch[2];
template<int V> static void STDMETHODCALLTYPE hk_Dispatch(ID3D11DeviceContext* c, UINT x, UINT y, UINT z) { PerfDrawScope pds_(c, false);
    if (g_bodyDiagArmed.load(std::memory_order_relaxed) && Ctx(c).clothCS) BodyNoteClothDispatch(c, x);
    { CtxState& cd_ = Ctx(c); GpuShaderProfCS(c, cd_.cs, cd_.sp); }   // (31/12) perfil por shader: computo
    o_Dispatch[V](c, x, y, z);
}
template<int V> static void STDMETHODCALLTYPE hk_OMSetRT(ID3D11DeviceContext* c, UINT n, ID3D11RenderTargetView* const* v, ID3D11DepthStencilView* d) { PerfDrawScope pds_(c, false);
    GrassBaseFlush(c, 1, 0, v ? n : 0, v, d);
    o_OMSetRT[V](c, n, v, d); MotorDepthDiagRT(n, v, d);
    { CtxState& cs_ = Ctx(c); cs_.shadowDSV = HeadShadowBind(n, v, d); cs_.gameShadow = HeadShadowIsGameRes(d); cs_.est = EstadioBind(n, v, d); cs_.hsCas = -1; cs_.kitB2 = nullptr; }
}
template<int V> static void STDMETHODCALLTYPE hk_OMSetRTU(ID3D11DeviceContext* c, UINT n, ID3D11RenderTargetView* const* v, ID3D11DepthStencilView* d, UINT us, UINT un, ID3D11UnorderedAccessView* const* u, const UINT* ic) { PerfDrawScope pds_(c, false);
    if (n != D3D11_KEEP_RENDER_TARGETS_AND_DEPTH_STENCIL) GrassBaseFlush(c, 1, 0, v ? n : 0, v, d);   // solo UAVs: los targets no cambian
    o_OMSetRTU[V](c, n, v, d, us, un, u, ic); if (n != D3D11_KEEP_RENDER_TARGETS_AND_DEPTH_STENCIL) MotorDepthDiagRT(n, v, d);
    if (n != D3D11_KEEP_RENDER_TARGETS_AND_DEPTH_STENCIL) { { CtxState& cs_ = Ctx(c); cs_.shadowDSV = HeadShadowBind(n, v, d); cs_.gameShadow = HeadShadowIsGameRes(d); cs_.est = EstadioBind(n, v, d); cs_.hsCas = -1; cs_.kitB2 = nullptr; } }
}
template<int V> static void STDMETHODCALLTYPE hk_ClearState(ID3D11DeviceContext* c) { PerfDrawScope pds_(c, false);
    GrassBaseFlush(c, 5, 0);
    o_ClearState[V](c);
}
// (27/10) quien llena el cbuffer de la luz del sol. El log del 26/10 22:01 muestra que el motor arma m_lightDir0 con el rumbo
// del sol del cielo + 2 x (rumbo de la camara + 90): con la camara de TV casi no se nota y con otras camaras el sol (y su
// shadow map) pega de otro lado. La busqueda en memoria del sol en mundo (sunwatch.cpp) no encontro donde lo guarda el
// motor, asi que se va por el otro lado: el b3 de las pasadas del sol es LightCB; cada Map / UpdateSubresource de ese
// buffer anota la pila de llamadas del exe (hasta 10 marcos) y, al Unmap, lo que se escribio en m_lightDir0. Cada 30 s el
// log resume las pilas distintas ("luz: llena el cbuffer ...") para buscar la funcion en el volcado del exe (tools/re).
// [PES21FX] luz_rastrear = 1 lo prende ((08/11) apagado por defecto: la investigacion termino en sol_parche y costaba CPU en cada Map). Hasta 64 pilas por segundo (por si el buffer es un anillo compartido).
using PFN_Map = HRESULT(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11Resource*, UINT, D3D11_MAP, UINT, D3D11_MAPPED_SUBRESOURCE*);
using PFN_Unmap = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11Resource*, UINT);
using PFN_UpdSub = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11Resource*, UINT, const D3D11_BOX*, const void*, UINT, UINT);
static PFN_Map o_Map[2]; static PFN_Unmap o_Unmap[2]; static PFN_UpdSub o_UpdSub[2];
static std::atomic<ID3D11Resource*> s_ltBuf{nullptr};
static std::atomic<UINT> s_ltLen{0}, s_ltOff{0};
static std::atomic<int> s_ltBudget{64};
static std::atomic<bool> s_ltDone{false};   // tras 20 resumenes (10 min) se deja de rastrear
struct LtRec { uintptr_t fr[10]; int n = 0, count = 0, kind = 0; float l[3] = {}; bool haveL = false; };
static std::mutex s_ltMx; static std::vector<LtRec> s_ltRecs; static int s_ltMaps = 0, s_ltSkipped = 0;
static thread_local const void* t_ltMapped = nullptr; static thread_local int t_ltRec = -1;
static uintptr_t s_ltExeLo = 0, s_ltExeHi = 0;
static thread_local uintptr_t t_ltSrc = 0;
// la subida del juego (0x1417ae7ea): Map(buffer, 0, WRITE_DISCARD) en 0x1417ae856 y despues memcpy(mapeado, [rsp+48], n);
// desde el Map se lee ese origen en el marco del llamador (solo si el retorno tiene los bytes de 1.07.02). (27/10) en la PC
// el retorno inmediato del gancho no era el exe (hay otra capa entre el juego y Map): se desenrolla la pila con la tabla de
// excepciones hasta el marco cuyo retorno es 0x1417ae85a; ahi Rsp es el del llamador
static std::atomic<int> s_ltSrcOk{0}, s_ltSrcMiss{0}, s_ltArmReq{0};
static uintptr_t LightTraceSrc() {
    static const unsigned char kSig[9] = { 0x85, 0xc0, 0x78, 0x34, 0x45, 0x8b, 0x44, 0x34, 0x18 };
    if (!s_ltExeLo) return 0;
    const DWORD64 target = s_ltExeLo + (0x1417ae85aull - 0x140000000ull);
    if (target + 9 > s_ltExeHi || memcmp((const void*)target, kSig, 9) != 0) return 0;
    CONTEXT c; RtlCaptureContext(&c);
    for (int i = 0; i < 16 && c.Rip; i++) {
        DWORD64 img = 0; PRUNTIME_FUNCTION fe = RtlLookupFunctionEntry(c.Rip, &img, nullptr);
        if (!fe) { c.Rip = *(const DWORD64*)c.Rsp; c.Rsp += 8; }
        else { void* hd = nullptr; DWORD64 ef = 0; RtlVirtualUnwind(UNW_FLAG_NHANDLER, img, c.Rip, fe, &c, &hd, &ef, nullptr); }
        if (c.Rip == target) { s_ltSrcOk++; return *(const uintptr_t*)(c.Rsp + 0x48); }
    }
    s_ltSrcMiss++;
    return 0;
}
static int LightTraceNote(int kind) {   // kind 0 = Map, 1 = UpdateSubresource; devuelve el indice de la pila
    if (!s_ltExeLo) { HMODULE m = GetModuleHandleW(nullptr); auto* dh = (IMAGE_DOS_HEADER*)m; auto* nh = (IMAGE_NT_HEADERS*)((char*)m + dh->e_lfanew);
        s_ltExeLo = (uintptr_t)m; s_ltExeHi = s_ltExeLo + nh->OptionalHeader.SizeOfImage; }
    LtRec r; r.kind = kind;
    { std::lock_guard<std::mutex> lk(s_ltMx); s_ltMaps++; }
    if (s_ltBudget.fetch_sub(1, std::memory_order_relaxed) <= 0) { std::lock_guard<std::mutex> lk(s_ltMx); s_ltSkipped++; return -1; }
    void* bt[48]; USHORT n = RtlCaptureStackBackTrace(2, 48, bt, nullptr);
    for (USHORT i = 0; i < n && r.n < 10; i++) { uintptr_t a = (uintptr_t)bt[i]; if (a >= s_ltExeLo && a < s_ltExeHi) r.fr[r.n++] = a; }
    std::lock_guard<std::mutex> lk(s_ltMx);
    for (size_t i = 0; i < s_ltRecs.size(); i++) {
        auto& e = s_ltRecs[i];
        if (e.n == r.n && e.kind == kind && !memcmp(e.fr, r.fr, sizeof(uintptr_t) * r.n)) { e.count++; return (int)i; }
    }
    if (s_ltRecs.size() >= 24) return -1;
    r.count = 1; s_ltRecs.push_back(r); return (int)s_ltRecs.size() - 1;
}
static bool LightTraceRead(const void* data, UINT off, float* l) {   // sin objetos con destructor: __try
    __try { memcpy(l, (const char*)data + off, 3 * sizeof(float)); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
static void LightTraceValue(int rec, const void* data) {   // los primeros 3 floats de la ventana de LightCB (m_lightDir0)
    if (rec < 0 || !data) return;
    float l[3]; if (!LightTraceRead(data, s_ltOff.load(std::memory_order_relaxed), l)) return;
    std::lock_guard<std::mutex> lk(s_ltMx);
    if (rec < (int)s_ltRecs.size()) { memcpy(s_ltRecs[rec].l, l, sizeof l); s_ltRecs[rec].haveL = true; }
}
static void LightTraceSummary() {   // en Present
    static double next = 0; double t = Now();
    s_ltBudget.store(64, std::memory_order_relaxed);   // por cuadro
    if (!g_cfg.lightTrace || t < next) return;
    bool first = next == 0; next = t + 30.0; if (first) return;
    static int sums = 0; if (sums >= 20) { s_ltDone.store(true); s_ltBuf.store(nullptr); return; }
    std::lock_guard<std::mutex> lk(s_ltMx);
    if (s_ltRecs.empty()) { if (sums++ < 3) Log("luz: en 30 s nadie lleno el cbuffer de la luz con Map / UpdateSubresource (buffer %p, %u bytes desde %u)", (void*)s_ltBuf.load(), s_ltLen.load(), s_ltOff.load()); return; }
    sums++;
    Log("luz: el cbuffer de la luz (buffer %p, ventana %u bytes desde %u) se lleno %d veces en 30 s (%d sin pila por el tope); pilas distintas %zu",
        (void*)s_ltBuf.load(), s_ltLen.load(), s_ltOff.load(), s_ltMaps, s_ltSkipped, s_ltRecs.size());
    for (auto& e : s_ltRecs) {
        std::string st; char b[24];
        for (int i = 0; i < e.n; i++) { snprintf(b, sizeof b, "%s+0x%llx", i ? " <- " : "", (unsigned long long)(e.fr[i] - s_ltExeLo + 0x140000000ull)); st += b; }
        if (e.haveL) Log("  llena el cbuffer (%s, %d veces, m_lightDir0 %.3f %.3f %.3f): %s", e.kind ? "UpdateSubresource" : "Map", e.count, e.l[0], e.l[1], e.l[2], st.c_str());
        else Log("  llena el cbuffer (%s, %d veces): %s", e.kind ? "UpdateSubresource" : "Map", e.count, st.c_str());
    }
    Log("luz: origen de la copia encontrado %d veces, no encontrado %d; pedidos de vigilancia %d", s_ltSrcOk.exchange(0), s_ltSrcMiss.exchange(0), s_ltArmReq.exchange(0));
    s_ltRecs.clear(); s_ltMaps = s_ltSkipped = 0;
}
// ---------------------------------------------------------------- la sombra que gira con la camara (27/10, sombra_parche 1)
// Registro de e85da3e (sombra_parche 3): m_shadowProjection (b2 c12..c15) toma la posicion en VISTA y el motor la arma con la
// vista -> mundo equivocada: usa A = [R | c] (las filas de la rotacion de la camara como columnas, c = posicion de la camara)
// en vez de la inversa real B = [R^T | c]. Con A el shadow map da exactamente el sol del cielo (0.0-0.6 grados en las 4 tomas);
// la cuenta del shader le pasa la posicion en vista y la luz queda en R^T R^T sol (hasta 89 grados; 0 solo si R es
// simetrica: camara de TV). Arreglo: S' = S A^-1 B = S C con C = R^T R^T (solo rotacion, la traslacion se cancela), con R la
// 3x3 de m_view (c8..c10) del mismo buffer. Se corrige el cbuffer de escena al subirlo (Unmap / UpdateSubresource); el buffer
// se aprende de la regla copy_cb = 2 SceneCB. Si m_shadowProjection esta en cero o es la misma vista (pasadas sin sombra) no
// se toca.
static std::atomic<ID3D11Resource*> s_scBuf[8]; static std::atomic<UINT> s_scOff[8];
static std::atomic<int> s_scFixed{0}, s_scSkipped{0};
static thread_local void* t_scMapped = nullptr; static thread_local ID3D11Resource* t_scRes = nullptr; static thread_local UINT t_scOffMap = 0;
// (27/10 b) primera prueba en partido: sombras corridas "a cualquier lado". Solo se aprenden buffers enteros (sin ventana: un
// anillo compartido tendria otros cbuffers en ese desplazamiento) y del tamano de cPSScene; y antes de tocar se verifica que
// sea de verdad la escena (m_eyepos = posicion de la camara sacada de m_view) y que S sea una proyeccion ortogonal de luz.
static std::atomic<int> s_scRejWin{0}, s_scRejEye{0}, s_scRejOrtho{0};
static void SceneCBLearn(ID3D11Resource* b, UINT off, UINT len) {
    if (off != 0 || len < 352 || len > 4096) { s_scRejWin++; return; }
    for (int i = 0; i < 8; i++) { ID3D11Resource* e = s_scBuf[i].load(std::memory_order_relaxed); if (e == b) return; }
    for (int i = 0; i < 8; i++) { ID3D11Resource* exp = nullptr; if (s_scBuf[i].compare_exchange_strong(exp, b)) { s_scOff[i].store(0); Log("sombra_parche: cbuffer de escena %d = %p (%u bytes)", i, (void*)b, len); return; } }
}
static int SceneCBIndex(ID3D11Resource* b) {
    if (!b) return -1;
    for (int i = 0; i < 8; i++) if (s_scBuf[i].load(std::memory_order_relaxed) == b) return i;
    return -1;
}
static bool SceneShadowFix(float* p) {   // p = c0 del cbuffer de escena; sin objetos con destructor: __try
    __try {
        float V[3][3], S[3][3];
        for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) { V[i][j] = p[32 + i * 4 + j]; S[i][j] = p[48 + i * 4 + j]; }
        float same = 0, mag = 0;
        for (int i = 0; i < 3; i++) {
            float n = V[i][0] * V[i][0] + V[i][1] * V[i][1] + V[i][2] * V[i][2];
            if (n < 0.96f || n > 1.04f) return false;   // m_view no es una rotacion
            for (int j = 0; j < 3; j++) { same += fabsf(S[i][j] - V[i][j]); mag += fabsf(S[i][j]); }
        }
        if (mag < 1e-6f || same < 1e-3f) return false;   // sin sombra en esta pasada (cero o la vista copiada)
        // es la escena? la posicion de la camara sacada de m_view (-R^T t) tiene que ser m_eyepos (c20)
        float t[3] = { p[35], p[39], p[43] }, eye[3] = { p[80], p[81], p[82] }, de = 0;
        for (int j = 0; j < 3; j++) { float c = -(V[0][j] * t[0] + V[1][j] * t[1] + V[2][j] * t[2]); de += (c - eye[j]) * (c - eye[j]); }
        if (!(de < 0.25f)) { s_scRejEye++; return false; }
        // S: proyeccion ortogonal de la luz (filas x / y del mismo largo y perpendiculares)
        float n0 = sqrtf(S[0][0] * S[0][0] + S[0][1] * S[0][1] + S[0][2] * S[0][2]), n1 = sqrtf(S[1][0] * S[1][0] + S[1][1] * S[1][1] + S[1][2] * S[1][2]);
        float d01 = S[0][0] * S[1][0] + S[0][1] * S[1][1] + S[0][2] * S[1][2];
        // y nada de rotaciones / vistas sueltas (largo ~1) ni matrices con perspectiva (fila 3 distinta de 0 0 0 1): en algunas
        // pasadas c12 no es la sombra del sol y corregirla corria cosas del estadio
        bool affine = fabsf(p[60]) < 1e-4f && fabsf(p[61]) < 1e-4f && fabsf(p[62]) < 1e-4f && fabsf(p[63] - 1.0f) < 1e-3f;
        if (!(affine && n0 > 1e-4f && n0 < 0.6f && n1 > 1e-4f && fabsf(n0 - n1) < 0.15f * n0 && fabsf(d01) < 0.1f * n0 * n1)) { s_scRejOrtho++; return false; }
        float C[3][3];   // C = R^T R^T: C[i][j] = sum_k R[k][i] R[j][k]
        for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) C[i][j] = V[0][i] * V[j][0] + V[1][i] * V[j][1] + V[2][i] * V[j][2];
        for (int r = 0; r < 3; r++) {
            float o[3];
            for (int j = 0; j < 3; j++) o[j] = S[r][0] * C[0][j] + S[r][1] * C[1][j] + S[r][2] * C[2][j];
            for (int j = 0; j < 3; j++) p[48 + r * 4 + j] = o[j];
        }
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
static bool SceneFixOn() { return g_cfg.motorPatch && (g_cfg.motorShadowFix == 2 || g_cfg.motorShadowFix == 4); }   // (31/10) solo el modo 2: el 1 corrige en el exe (exepatch.cpp)
int SceneShadowFixStats(int* skipped) { if (skipped) *skipped = s_scSkipped.exchange(0); return s_scFixed.exchange(0); }
void SceneShadowFixRejects(int* r3) { r3[0] = s_scRejEye.exchange(0); r3[1] = s_scRejOrtho.exchange(0); r3[2] = s_scRejWin.exchange(0); }

template<int V> static HRESULT STDMETHODCALLTYPE hk_Map(ID3D11DeviceContext* c, ID3D11Resource* r, UINT sub, D3D11_MAP t, UINT f, D3D11_MAPPED_SUBRESOURCE* m) {
    HRESULT hr = o_Map[V](c, r, sub, t, f, m);
    if (SUCCEEDED(hr) && m && m->pData && t != D3D11_MAP_READ && SceneFixOn()) { int i = SceneCBIndex(r); if (i >= 0) { t_scMapped = m->pData; t_scRes = r; t_scOffMap = s_scOff[i].load(); } }
    if (r && r == s_ltBuf.load(std::memory_order_relaxed) && g_cfg.lightTrace && SUCCEEDED(hr) && m) {
        t_ltRec = LightTraceNote(0); t_ltMapped = m->pData; t_ltSrc = t_ltRec >= 0 ? LightTraceSrc() : 0; }   // con el mismo tope por cuadro que las pilas
    return hr;
}
template<int V> static void STDMETHODCALLTYPE hk_Unmap(ID3D11DeviceContext* c, ID3D11Resource* r, UINT sub) {
    if (t_scMapped && r == t_scRes) {
        if (SceneShadowFix((float*)((char*)t_scMapped + t_scOffMap))) s_scFixed++; else s_scSkipped++;
        t_scMapped = nullptr; t_scRes = nullptr; }
    if (t_ltMapped && r == s_ltBuf.load(std::memory_order_relaxed)) {
        LightTraceValue(t_ltRec, t_ltMapped);
        // (27/10) si lo copiado es la luz en espacio de vista (no el sol del cielo en mundo, que tambien pasa por este buffer),
        // se vigila quien escribe su origen: ahi se arma la luz que gira con la camara
        float l[3]; const float* S = g_cfg.live[312];
        if (t_ltSrc && LightTraceRead(t_ltMapped, 0, l)) {
            float n = sqrtf(l[0] * l[0] + l[1] * l[1] + l[2] * l[2]), d = fabsf(l[0] * S[0] + l[1] * S[1] + l[2] * S[2]);
            if (n > 0.98f && n < 1.02f && S[3] > 0.5f && d < 0.999f * n) { s_ltArmReq++; SunWatchRequestArm(t_ltSrc); }
        }
        t_ltMapped = nullptr; t_ltRec = -1; t_ltSrc = 0; }
    o_Unmap[V](c, r, sub);
}
template<int V> static void STDMETHODCALLTYPE hk_UpdSub(ID3D11DeviceContext* c, ID3D11Resource* r, UINT sub, const D3D11_BOX* box, const void* d, UINT rp, UINT dp) {
    if (d && SceneFixOn()) {
        int i = SceneCBIndex(r);
        if (i >= 0) {
            D3D11_BUFFER_DESC bd; ((ID3D11Buffer*)r)->GetDesc(&bd);
            UINT lo = box ? box->left : 0, hi = box ? box->right : bd.ByteWidth, off = s_scOff[i].load();
            if (off >= lo && off + 256 <= hi && hi - lo <= 65536) {
                static thread_local std::vector<char> tmp; tmp.assign((const char*)d, (const char*)d + (hi - lo));
                if (SceneShadowFix((float*)(tmp.data() + (off - lo)))) { s_scFixed++; o_UpdSub[V](c, r, sub, box, tmp.data(), rp, dp); return; }
                s_scSkipped++;
            }
        }
    }
    if (r && r == s_ltBuf.load(std::memory_order_relaxed) && g_cfg.lightTrace) { int i = LightTraceNote(1); if (!box) LightTraceValue(i, d); }
    o_UpdSub[V](c, r, sub, box, d, rp, dp);
}
template<int V> static void STDMETHODCALLTYPE hk_ExecCL(ID3D11DeviceContext* c, ID3D11CommandList* l, BOOL r) {
    GrassBaseFlush(c, 4, 0);   // (26/10 g) lo pendiente de este contexto va antes que la lista
    BodyOnExecute(c, l); BodyTexOnExecute(c, l);
    GrassOnExecuteCL(c, l);   // (26/10 d) pasto: demora grabacion -> ejecucion, listas anidadas
    GpuShaderProfExec(c, Ctx(c).sp);   // (13/11) perfil por shader: lo que sigue es la lista diferida
    if (c == g_dev.imm) { BodyShirtRefresh(); HeadShadowOrdExec(l); }   // (24/12 vcc50i) ropa en el atlas: orden real de las listas
    const uint64_t rt0 = __rdtsc();
    RtShadowBeforeExec(c, l);   // (22/12 tc7k1c) rayos: si la lista trae la pasada del sol se traza aca, en el mismo cuadro
    if (c == g_dev.imm) MarcaSuma("FUERA de Present: trazar rayos", __rdtsc() - rt0);
    const uint64_t pe0 = g_perfOn.load(std::memory_order_relaxed) ? __rdtsc() : 0;   // (13/11) rendimiento: CPU del driver al ejecutar la lista
    o_ExecCL[V](c, l, r);
    if (pe0) PerfExecTicks(__rdtsc() - pe0);
}
template<int V> static HRESULT STDMETHODCALLTYPE hk_FinishCL(ID3D11DeviceContext* c, BOOL r, ID3D11CommandList** l) {
    GrassBaseFlush(c, 3, 0);   // (26/10 g) la base pendiente se emite dentro de esta lista
    GpuShaderProfFinish(c, Ctx(c).sp);   // (13/11 v3) perfil por shader: cierra la cadena de marcas de esta lista
    if (g_perfOn.load(std::memory_order_relaxed)) PerfFinishList();
    HRESULT hr = o_FinishCL[V](c, r, l);
    if (FAILED(hr)) {   // (08/11) un FinishCommandList fallido dejaba el lock de la entrada del juego tomado (cuelgues del editor)
        static std::atomic<int> nf{0};
        if (nf++ < 20) { ID3D11Device* d = nullptr; c->GetDevice(&d); HRESULT rr = d ? d->GetDeviceRemovedReason() : S_OK; if (d) d->Release();
            Log("FinishCommandList fallo: hr 0x%08x (contexto %p, dispositivo 0x%08x)", (unsigned)hr, (void*)c, (unsigned)rr);
            if (FAILED(rr)) OnDeviceLost((unsigned)rr); }   // (08/11 e) placa reiniciada (TDR): aviso y cierre ordenado
    }
    if (SUCCEEDED(hr) && l && *l) { BodyOnFinish(c, *l); BodyTexOnFinish(c, *l); }
    RtShadowOnFinish(c, (SUCCEEDED(hr) && l) ? *l : nullptr); Ctx(c).hsCas = -1;   // (22/12 tc7k1c) rayos: lo capturado viaja con su lista
    { CtxState& ck_ = Ctx(c); HeadShadowOrdFinish((SUCCEEDED(hr) && l) ? *l : nullptr, ck_.hsOrd); ck_.hsOrd = 0; ck_.kitB2 = nullptr; ck_.kitSeen = 0; }   // (24/12 vcc50i)
    GrassOnFinishCL(c, (SUCCEEDED(hr) && l) ? *l : nullptr);   // (26/10 d) pasto: la grabacion termino (siempre, aunque falle)
    return hr;
}
// cejas (18/10): para dibujar las hebras hace falta saber si el juego usa profundidad invertida (limpia a 0) o normal (limpia a 1)
std::atomic<int> g_depthClearZero{0}, g_depthClearOne{0};
template<int V> static void STDMETHODCALLTYPE hk_ClearDSV(ID3D11DeviceContext* c, ID3D11DepthStencilView* v, UINT f, FLOAT d, UINT8 st) { PerfDrawScope pds_(c, false);
    if (f & D3D11_CLEAR_DEPTH) { if (d < 0.5f) g_depthClearZero++; else g_depthClearOne++; if (const int hc_ = HeadShadowOnClear(c, v, d)) { if (c == g_dev.imm) HeadShadowOrdRun(hc_ == 2 ? 8 : 1); else { CtxState& co_ = Ctx(c); co_.hsOrd |= hc_ == 2 ? 8 : (co_.hsOrd & 2) ? 5 : 1; } } }   // (27/10 c) el atlas de la cabeza se limpia con el shadow map del juego
    GrassBaseFlush(c, 2, 0);   // (26/10 g) antes de borrar la profundidad de la pasada
    if (f & D3D11_CLEAR_DEPTH) MotorDepthDiagClear(v, d);
    o_ClearDSV[V](c, v, f, d, st);
}

// ---------------------------------------------------------------- registro de shaders
static const Rule* RuleFor(uint64_t h) {
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    auto it = g_cfg.rules.find(h);
    return it == g_cfg.rules.end() ? nullptr : &it->second;
}
static const std::vector<const Rule*>* PairRulesFor(uint64_t h) {   // (20/10) [rule <ps> vs <vs>]
    // (25/10 d) la lista no se modifica nunca despues de crearla y no se libera (son pocas y solo cambian al recargar): los hilos
    // de dibujo la recorren sin lock, y reasignar un std::vector mientras otro hilo lo recorre podia leer memoria liberada
    std::vector<const Rule*> out;
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    for (auto& kv : g_cfg.pairRules) if (kv.first.first == h) out.push_back(&kv.second);
    return out.empty() ? nullptr : new std::vector<const Rule*>(std::move(out));
}

static ID3D11DeviceChild* BuildReplacement(ID3D11Device* dev, uint64_t h, char type, uint64_t* keyOut = nullptr) {
    if (keyOut) *keyOut = 0;
    if (!dev || !g_cfg.optReplace) return nullptr;
    { std::lock_guard<std::mutex> lk(s_availMx); if (!s_available.count({h, type})) return nullptr; }
    const char* t = type == 'p' ? "ps" : type == 'v' ? "vs" : "cs";
    const char* prof = type == 'p' ? "ps_5_0" : type == 'v' ? "vs_5_0" : "cs_5_0";
    ID3DBlob* b = CompileFile(h, t, prof, keyOut);
    if (!b) return nullptr;
    ID3D11DeviceChild* out = nullptr; HRESULT hr = E_FAIL;
    if (type == 'p') hr = o_CreatePS(dev, b->GetBufferPointer(), b->GetBufferSize(), nullptr, (ID3D11PixelShader**)&out);
    else if (type == 'v') hr = o_CreateVS(dev, b->GetBufferPointer(), b->GetBufferSize(), nullptr, (ID3D11VertexShader**)&out);
    else hr = o_CreateCS(dev, b->GetBufferPointer(), b->GetBufferSize(), nullptr, (ID3D11ComputeShader**)&out);
    b->Release();
    if (FAILED(hr)) { Log("ERROR creando el shader %016llx-%s (0x%08x)", (unsigned long long)h, t, (unsigned)hr); return nullptr; }
    g_replacedCount++;
    Log("shader propio activo: %016llx-%s", (unsigned long long)h, t);
    return out;
}

// (25/10) el simulador del mod de ropa (cloth_sim.hlsl, que compila el mod al arrancar): se reconoce por los nombres de sus
// recursos en la reflexion del bytecode. Al ponerlo se le enlazan los parametros (t120) y la tabla de la musculatura (t121).
static bool HasBytes(const void* code, SIZE_T len, const char* s) {
    const size_t n = strlen(s); const char* c = (const char*)code;
    if (!code || len < n) return false;
    for (SIZE_T i = 0; i + n <= len; i++) if (c[i] == s[0] && !memcmp(c + i, s, n)) return true;
    return false;
}
static void Register(ID3D11Device* dev, void* obj, const void* code, SIZE_T len, char type) {
    if (!obj || !code) return;
    ShaderEntry e; e.hash = Fnv64(code, len); e.type = type; e.dev = dev;
    if (type == 'c' && HasBytes(code, len, "g_legSkin") && HasBytes(code, len, "g_boneCache")) {
        e.clothSim = true;
        Log("ropa: simulador del mod de ropa reconocido (%016llx): recibe los parametros de PES21 FX y la tabla de la musculatura", (unsigned long long)e.hash);
    }
    e.code = std::make_shared<std::vector<uint8_t>>((const uint8_t*)code, (const uint8_t*)code + len);
    e.repl = BuildReplacement(dev, e.hash, type, &e.srcKey);
    e.rule = RuleFor(e.hash);
    if (type == 'p') e.pairRules = PairRulesFor(e.hash);
    std::unique_lock<std::shared_mutex> lk(s_shMutex);
    auto it = s_shaders.find(obj);
    if (it != s_shaders.end()) {   // el juego libero un shader y la direccion se reutilizo
        if (it->second.repl) { std::lock_guard<std::mutex> lk2(s_releaseMutex); s_deferredRelease.push_back(it->second.repl); s_replToObj.erase(it->second.repl); }
        it->second = e;
    } else s_shaders.emplace(obj, e);
    if (e.repl) s_replToObj[e.repl] = obj;
}

static HRESULT STDMETHODCALLTYPE hk_CreateVS(ID3D11Device* d, const void* c, SIZE_T n, ID3D11ClassLinkage* l, ID3D11VertexShader** o) {
    HRESULT hr = o_CreateVS(d, c, n, l, o); if (SUCCEEDED(hr) && o) Register(d, *o, c, n, 'v'); return hr; }
static HRESULT STDMETHODCALLTYPE hk_CreatePS(ID3D11Device* d, const void* c, SIZE_T n, ID3D11ClassLinkage* l, ID3D11PixelShader** o) {
    HRESULT hr = o_CreatePS(d, c, n, l, o); if (SUCCEEDED(hr) && o) Register(d, *o, c, n, 'p'); return hr; }
static HRESULT STDMETHODCALLTYPE hk_CreateCS(ID3D11Device* d, const void* c, SIZE_T n, ID3D11ClassLinkage* l, ID3D11ComputeShader** o) {
    HRESULT hr = o_CreateCS(d, c, n, l, o); if (SUCCEEDED(hr) && o) Register(d, *o, c, n, 'c'); return hr; }

// (20/10) formatos de entrada: se anota cada input layout que crea el juego (elementos con semantica, formato, slot y
// offset) para poder describir la malla de un dibujo (el pasto, para armar una malla propia)
struct ILElem { std::string sem; UINT idx, fmt, slot, off, cls, step; };
static std::map<void*, std::vector<ILElem>> s_layouts; static std::mutex s_layoutMutex;
typedef HRESULT(STDMETHODCALLTYPE* PFN_CreateIL)(ID3D11Device*, const D3D11_INPUT_ELEMENT_DESC*, UINT, const void*, SIZE_T, ID3D11InputLayout**);
static PFN_CreateIL o_CreateIL = nullptr;
static HRESULT STDMETHODCALLTYPE hk_CreateIL(ID3D11Device* d, const D3D11_INPUT_ELEMENT_DESC* e, UINT n, const void* bc, SIZE_T bn, ID3D11InputLayout** o) {
    HRESULT hr = o_CreateIL(d, e, n, bc, bn, o);
    if (SUCCEEDED(hr) && o && *o && e && n > 0 && n < 32) {
        std::vector<ILElem> v; for (UINT i = 0; i < n; i++) v.push_back({ e[i].SemanticName ? e[i].SemanticName : "?", e[i].SemanticIndex, (UINT)e[i].Format, e[i].InputSlot, e[i].AlignedByteOffset, (UINT)e[i].InputSlotClass, e[i].InstanceDataStepRate });
        std::lock_guard<std::mutex> lk(s_layoutMutex); if (s_layouts.size() < 4096) s_layouts[*o] = v;
    }
    return hr;
}
bool InputLayoutInfo(ID3D11InputLayout* il, std::vector<InputElemInfo>& out) {   // (25/10) cuerpo.cpp: formato de la malla de la piel
    std::lock_guard<std::mutex> lk(s_layoutMutex); auto it = s_layouts.find(il); if (it == s_layouts.end()) return false;
    out.clear(); for (auto& e : it->second) if (!e.cls) out.push_back({ e.sem, e.idx, e.fmt, e.slot, e.off });
    return true;
}
bool InputLayoutInfoFull(ID3D11InputLayout* il, std::vector<InputElemInfoFull>& out) {   // (25/12 tc7k1c) cuadro.cpp
    std::lock_guard<std::mutex> lk(s_layoutMutex); auto it = s_layouts.find(il); if (it == s_layouts.end()) return false;
    out.clear(); for (auto& e : it->second) out.push_back({ e.sem, e.idx, e.fmt, e.slot, e.off, e.cls, e.step });
    return true;
}
std::string DescribeInputLayout(ID3D11InputLayout* il) {
    std::lock_guard<std::mutex> lk(s_layoutMutex); auto it = s_layouts.find(il); if (it == s_layouts.end()) return "(layout no anotado)";
    std::string r; for (auto& e : it->second) { char b[128]; snprintf(b, sizeof(b), "%s%u fmt %u slot %u off %u%s; ", e.sem.c_str(), e.idx, e.fmt, e.slot, e.off, e.cls ? " (instancia)" : ""); r += b; }
    return r;
}
// (20/10) LOD de texturas como lo hacen los drivers: todos los samplers lineales del juego pasan a anisotropico N
// ([PES21FX] aniso = 16) y reciben un sesgo de mip global (mip_bias, negativo = mas nitido). Los samplers "point"
// (G-buffer, profundidad) y los de comparacion (sombras) no se tocan.
typedef HRESULT(STDMETHODCALLTYPE* PFN_CreateSS)(ID3D11Device*, const D3D11_SAMPLER_DESC*, ID3D11SamplerState**);
static PFN_CreateSS o_CreateSS = nullptr; static std::atomic<int> s_ssUpgraded{0};
static HRESULT STDMETHODCALLTYPE hk_CreateSS(ID3D11Device* d, const D3D11_SAMPLER_DESC* sd, ID3D11SamplerState** o) {
    if (sd && (g_cfg.aniso > 1 || g_cfg.mipBias != 0.0f)) {
        D3D11_SAMPLER_DESC m = *sd; bool changed = false;
        bool point = m.Filter == D3D11_FILTER_MIN_MAG_MIP_POINT || m.Filter == D3D11_FILTER_MIN_MAG_POINT_MIP_LINEAR;
        bool cmpF = (m.Filter & 0x80) != 0;   // D3D11_FILTER_COMPARISON_*
        bool linear = !point && !cmpF && m.Filter < D3D11_FILTER_MINIMUM_MIN_MAG_MIP_POINT;
        if (linear && m.MaxLOD > 0.0f) {
            if (g_cfg.aniso > 1 && (m.Filter != D3D11_FILTER_ANISOTROPIC || m.MaxAnisotropy < (UINT)g_cfg.aniso)) { m.Filter = D3D11_FILTER_ANISOTROPIC; m.MaxAnisotropy = (UINT)g_cfg.aniso; changed = true; }
            if (g_cfg.mipBias != 0.0f) { m.MipLODBias += g_cfg.mipBias; changed = true; }
        }
        if (changed) { HRESULT hr = o_CreateSS(d, &m, o); if (SUCCEEDED(hr)) { if (s_ssUpgraded.fetch_add(1) == 0) Log("samplers: anisotropico %dx y sesgo de mip %.2f forzados", g_cfg.aniso, g_cfg.mipBias); return hr; } }
    }
    return o_CreateSS(d, sd, o);
}
static void HookContext(ID3D11DeviceContext* c, int v);
static HRESULT STDMETHODCALLTYPE hk_CreateDC(ID3D11Device* d, UINT f, ID3D11DeviceContext** o) {
    HRESULT hr = o_CreateDC(d, f, o); if (SUCCEEDED(hr) && o && *o) HookContext(*o, 1); return hr; }

// ---------------------------------------------------------------- bind de shaders
static inline ID3D11ShaderResourceView* ParamSRVFor(const ShaderEntry* e) {
    // (25/10 d) el puntero a la regla se lee una sola vez: al recargar la configuracion ReloadShaders lo cambia (o lo deja en null)
    // mientras los hilos de dibujo lo usan
    const Rule* r = e ? e->rule : nullptr;
    if (r && r->paramSet >= 0 && r->paramSet < (int)g_dev.altSRV.size()) return g_dev.altSRV[r->paramSet];
    return g_dev.paramSRV;
}

// los parametros (t120) se enlazan justo antes de cada dibujo (BeforeDraw), igual que 3DMigoto,
// asi no se pierden si el juego limpia todos los slots entre pasadas
template<int V> static void STDMETHODCALLTYPE hk_SetPS(ID3D11DeviceContext* c, ID3D11PixelShader* s, ID3D11ClassInstance* const* ci, UINT n) { PerfDrawScope pds_(c, false);
    const ShaderEntry* e = FindShader(s);
    Ctx(c).ps = e;
    if (e && e->repl) e->seen = PresentNo();   // (30/11) la prueba completa lista los shaders del mod que estan en pantalla
    if (e && e->repl && !g_cfg.bypass && e->hash != g_shaderOff.load(std::memory_order_relaxed)) { o_SetPS[V](c, (ID3D11PixelShader*)e->repl, ci, n); return; }
    o_SetPS[V](c, s, ci, n);
}
template<int V> static void STDMETHODCALLTYPE hk_SetVS(ID3D11DeviceContext* c, ID3D11VertexShader* s, ID3D11ClassInstance* const* ci, UINT n) { PerfDrawScope pds_(c, false);
    const ShaderEntry* e = FindShader(s);
    Ctx(c).vs = e;
    if (e && e->repl) e->seen = PresentNo();
    if (e && e->repl && !g_cfg.bypass && e->hash != g_shaderOff.load(std::memory_order_relaxed)) { o_SetVS[V](c, (ID3D11VertexShader*)e->repl, ci, n); return; }
    o_SetVS[V](c, s, ci, n);
}
// (25/10) pasto v3: la DLL enlaza los shaders de un dibujo del juego (entradas + objetos tal como estaban puestos) desde otro
// dibujo, de modo que BeforeDraw los vea como ese dibujo (reglas, t120). Devuelve lo que habia (con referencias a los
// objetos) para volver a ponerlo con la misma funcion; quien llama libera vsObj / psObj devueltos.
ShaderBind BindShadersRaw(ID3D11DeviceContext* c, const ShaderBind& b) {
    int V = c->GetType() == D3D11_DEVICE_CONTEXT_DEFERRED ? 1 : 0;
    PFN_SetVS fv = o_SetVS[V] ? o_SetVS[V] : (o_SetVS[0] ? o_SetVS[0] : o_SetVS[1]);
    PFN_SetPS fp = o_SetPS[V] ? o_SetPS[V] : (o_SetPS[0] ? o_SetPS[0] : o_SetPS[1]);
    CtxState& s = Ctx(c);
    ShaderBind old; old.vs = s.vs; old.ps = s.ps; old.vsObj = nullptr; old.psObj = nullptr;
    c->VSGetShader(&old.vsObj, nullptr, nullptr); c->PSGetShader(&old.psObj, nullptr, nullptr);
    s.vs = b.vs; s.ps = b.ps;
    if (fv) fv(c, b.vsObj, nullptr, 0); else c->VSSetShader(b.vsObj, nullptr, 0);
    if (fp) fp(c, b.psObj, nullptr, 0); else c->PSSetShader(b.psObj, nullptr, 0);
    return old;
}
template<int V> static void STDMETHODCALLTYPE hk_SetCS(ID3D11DeviceContext* c, ID3D11ComputeShader* s, ID3D11ClassInstance* const* ci, UINT n) { PerfDrawScope pds_(c, false);
    const ShaderEntry* e = FindShader(s);
    CatalogCS(e);
    Ctx(c).clothCS = e && e->clothSim; Ctx(c).cs = e;
    if (e && e->repl && !g_cfg.bypass) {
        o_SetCS[V](c, (ID3D11ComputeShader*)e->repl, ci, n);
        if (e->dev == g_dev.dev && g_dev.paramSRV) { ID3D11ShaderResourceView* v = g_dev.paramSRV; c->CSSetShaderResources(120, 1, &v); }
        return;
    }
    o_SetCS[V](c, s, ci, n);
    // (25/10) simulador del mod de ropa: parametros (t120: escena de menu, fuerza) y zonas de la musculatura (t121). Es fisica,
    // no un shader reemplazado: no depende de "Ver original". Sin esto el simulador lee ceros y esas mejoras quedan apagadas.
    if (e && e->clothSim && e->dev == g_dev.dev && g_dev.paramSRV) {
        // (25/10) t122..t124: el cuerpo real de cada personaje (cuerpo.cpp) para que la tela choque con la piel
        ID3D11ShaderResourceView* v[5] = { g_dev.paramSRV, MuscleClothSRV(), nullptr, nullptr, nullptr };
        BodyClothSRVs(v + 2);
        c->CSSetShaderResources(120, 5, v);
        BodySimSeen();
    }
}

// ---------------------------------------------------------------- reglas antes de cada dibujo
// lo que una regla enlaza se devuelve a como estaba despues del dibujo (como "post ps-t20 = ..." en 3DMigoto)
struct Saved { bool ps; bool srv; int slot; IUnknown* prev; };
static const int kSavedMax = 64;   // (02/11) 24 -> 64: con los grupos del brazo (t26/t30/t36/t123) los dibujos del brazo pasaban de 24 y lo enlazado despues no se devolvia (se filtraba al dibujo siguiente: la boca tomaba texturas ajenas)
struct DrawScope { CaraPielScope caraPiel; Saved s[kSavedMax]; int n = 0; FaceGenExtra brow; std::string faceId; bool skip = false; ID3D11PixelShader* restorePS = nullptr; LodIA lod; GlassScope glass; RingScope ring; FaceTessScope tess; bool hdMesh = false; bool mouth = false; bool lash3d = false; bool lashPass = false; UINT lCnt = 0, lStart = 0; INT lBase = 0; UINT mCnt = 0, mStart = 0; INT mBase = 0; bool hairTan = false, hairShell = false, hairGeo = false; UINT hCnt = 0, hStart = 0; INT hBase = 0; bool skinThk = false, skinThkB = false, skinThkC = false; UINT kCnt = 0, kStart = 0; INT kBase = 0; int kMesh = 0; bool wire = false; ID3D11RasterizerState* wireRS = nullptr; int stSlot = -1; bool stVsB = false; UINT stCnt = 0, stStart = 0; INT stBase = 0; int btPart = -1; UINT btCnt = 0, btStart = 0; INT btBase = 0; };   // wire: vista en alambre del Motor (motorlink.cpp)   // tess: teselacion de la cara (facetess.cpp)   // glass: vidrio de los menus (glass.cpp)   // lod.count > 0: dibujar con la geometria de LOD0 (lod.cpp)

static void Remember(ID3D11DeviceContext* c, DrawScope& d, bool ps, bool srv, int slot) {
    if (d.n >= kSavedMax) {   // (26/10 d) 12 -> 24, (02/11) -> 64: lo que no entra no se devolveria
        static std::atomic<bool> s_full{false};
        if (!s_full.exchange(true)) Log("AVISO: un dibujo enlazo mas de %d recursos del mod; lo que sigue no se devuelve", kSavedMax);
        return;
    }
    if (d.n == 24) { static std::atomic<int> s_over{0}; if (s_over.fetch_add(1) < 3) Log("recursos por dibujo: un dibujo paso de 24 (slot %c t%d): con la DLL anterior esto quedaba enlazado para el dibujo siguiente", ps ? 'P' : 'V', slot); }
    Saved& s = d.s[d.n++]; s.ps = ps; s.srv = srv; s.slot = slot; s.prev = nullptr;
    if (srv) { ID3D11ShaderResourceView* v = nullptr; if (ps) c->PSGetShaderResources(slot, 1, &v); else c->VSGetShaderResources(slot, 1, &v); s.prev = v; }
    else { ID3D11Buffer* b = nullptr; if (ps) c->PSGetConstantBuffers(slot, 1, &b); else c->VSGetConstantBuffers(slot, 1, &b); s.prev = b; }
}
// (03/11) registro: maximo de recursos del mod enlazados en un dibujo (cada 30 s, aunque no pase del tope) y control de la boca
static std::atomic<int> s_resMax{0}, s_resDraws{0}, s_resOver24{0};
static std::atomic<uint64_t> s_resMaxPS{0}, s_resMaxVS{0};
static std::atomic<int> s_mouthDraws{0}, s_mouthOk{0}, s_mouthOther{0}, s_mouthNoRule{0};
static void ResNote(ID3D11DeviceContext* c, int n) {
    if (n <= 0) return;
    s_resDraws.fetch_add(1, std::memory_order_relaxed);
    if (n > 24) s_resOver24.fetch_add(1, std::memory_order_relaxed);
    int m = s_resMax.load(std::memory_order_relaxed);
    while (n > m) { if (s_resMax.compare_exchange_weak(m, n)) { CtxState& cs = Ctx(c); s_resMaxPS = cs.ps ? cs.ps->hash : 0; s_resMaxVS = cs.vs ? cs.vs->hash : 0; break; } }
}
// (03/11, Agustin: "con barba aveces se muestran las texturas de los brazos como pasaba antes") 1 cuadro de cada 30, ANTES de
// enlazar nada: si t0..t3 del PS ya tienen una textura que solo pone la DLL (brazos de TorsoBody, grupos del brazo, venas, boca),
// es una filtracion del dibujo anterior. Y cada cambio de t0 por ArmsTextureFor se anota por PS (por si un dibujo que no es brazo
// se reconoce como brazo por su cantidad de indices).
extern thread_local UINT t_drawVerts;
static std::atomic<int> s_leakDraws{0}, s_leakChecked{0}, s_armSwapDraws{0};
static const char* LeakName(ID3D11ShaderResourceView* v) {
    if (!v) return nullptr;
    switch (ArmsModTextureKind(v)) { case 1: return "arm_N_bsm (brazo de TorsoBody)"; case 2: return "thigh_N_bsm (muslo de TorsoBody)"; case 3: return "torso_N_bsm (torso de TorsoBody)"; case 4: return "referencia de tono del brazo"; default: break; }
    static const char* kF[] = { "file:textures\\pes_arm_anat_n.dds", "file:textures\\pes_arm_anat_c.dds", "file:textures\\pes_arm_anat_g.dds", "file:textures\\pes_veins_arm.dds",
        "file:textures\\pes_oral_bsm.dds", "file:textures\\pes_oral_nrm.dds", "file:textures\\pes_oral_srm.dds", "file:textures\\pes_oral_trm.dds" };
    for (const char* f : kF) if (FileTextureAny(f) == v) return f + 14;
    return nullptr;
}
static void LeakCheck(ID3D11DeviceContext* c, const ShaderEntry* ps, const ShaderEntry* vs) {
    if ((s_presentNo.load(std::memory_order_relaxed) % 30) != 0) return;
    s_leakChecked.fetch_add(1, std::memory_order_relaxed);
    ID3D11ShaderResourceView* v[4] = {}; c->PSGetShaderResources(0, 4, v);
    int hit = -1; const char* name = nullptr;
    for (int i = 0; i < 4 && hit < 0; i++) if (const char* n = LeakName(v[i])) { hit = i; name = n; }
    for (auto* x : v) if (x) x->Release();
    if (hit < 0) return;
    s_leakDraws.fetch_add(1, std::memory_order_relaxed);
    static std::mutex mx; static std::vector<uint64_t> seen;
    const uint64_t key = ((ps ? ps->hash : 0) * 31 + (vs ? vs->hash : 0)) * 8 + hit;
    std::lock_guard<std::mutex> lk(mx);
    if (seen.size() >= 40) return;
    for (uint64_t k : seen) if (k == key) return;
    seen.push_back(key);
    Log("FILTRACION: dibujo PS %016llX VS %016llX (%u indices) llega con %s en t%d antes de que la DLL enlace nada (la dejo puesta otro dibujo)",
        (unsigned long long)(ps ? ps->hash : 0), (unsigned long long)(vs ? vs->hash : 0), t_drawVerts, name, hit);
}
static void ArmSwapNote(const ShaderEntry* ps, UINT idx) {
    s_armSwapDraws.fetch_add(1, std::memory_order_relaxed);
    static std::mutex mx; static std::vector<uint64_t> seen;
    const uint64_t key = (ps ? ps->hash : 0) * 131071ULL + idx;
    std::lock_guard<std::mutex> lk(mx);
    if (seen.size() >= 24) return;
    for (uint64_t k : seen) if (k == key) return;
    seen.push_back(key);
    Log("brazos: t0 cambiado por la textura de TorsoBody en dibujo PS %016llX (%u indices)", (unsigned long long)(ps ? ps->hash : 0), idx);
}
void ResourcesLogPresent() {
    static double s_next = 0; static int s_lines = 0;
    double t = Now(); if (t < s_next || s_lines >= 40) return;
    s_next = t + 30.0;
    int draws = s_resDraws.exchange(0), mouth = s_mouthDraws.exchange(0);
    if (!draws && !mouth && !s_leakDraws.load() && !s_armSwapDraws.load()) return;
    s_lines++;
    Log("recursos por dibujo (30 s): %d dibujos con recursos del mod, maximo %d de %d (PS %016llX VS %016llX), mas de 24: %d | boca 63fab: %d dibujos, t0..t3 del mod %d, otra textura %d, sin regla %d",
        draws, s_resMax.exchange(0), kSavedMax, (unsigned long long)s_resMaxPS.load(), (unsigned long long)s_resMaxVS.load(), s_resOver24.exchange(0),
        mouth, s_mouthOk.exchange(0), s_mouthOther.exchange(0), s_mouthNoRule.exchange(0));
    Log("filtraciones (30 s): %d de %d dibujos revisados llegan con una textura del mod en t0..t3; t0 cambiado por brazos de TorsoBody en %d dibujos",
        s_leakDraws.exchange(0), s_leakChecked.exchange(0), s_armSwapDraws.exchange(0));
    BocaJugLog();
}
static void MouthCheck(ID3D11DeviceContext* c, const ShaderEntry* ps) {
    s_mouthDraws.fetch_add(1, std::memory_order_relaxed);
    if (!ps->rule) { s_mouthNoRule.fetch_add(1, std::memory_order_relaxed); return; }
    static const char* kF[4] = { "file:textures\\pes_oral_bsm.dds", "file:textures\\pes_oral_nrm.dds", "file:textures\\pes_oral_srm.dds", "file:textures\\pes_oral_trm.dds" };
    ID3D11ShaderResourceView* v[4] = {}; c->PSGetShaderResources(0, 4, v);
    bool ok = true;
    for (int i = 0; i < 4; i++) { if (v[i] != FileTexture(kF[i])) ok = false; if (v[i]) v[i]->Release(); }
    (ok ? s_mouthOk : s_mouthOther).fetch_add(1, std::memory_order_relaxed);
}
static void Restore(ID3D11DeviceContext* c, DrawScope& d) {
    ResNote(c, d.n);
    for (int i = d.n - 1; i >= 0; i--) {
        Saved& s = d.s[i];
        if (s.srv) { auto* v = (ID3D11ShaderResourceView*)s.prev; if (s.ps) c->PSSetShaderResources(s.slot, 1, &v); else c->VSSetShaderResources(s.slot, 1, &v); }
        else { auto* b = (ID3D11Buffer*)s.prev; if (s.ps) c->PSSetConstantBuffers(s.slot, 1, &b); else c->VSSetConstantBuffers(s.slot, 1, &b); }
        if (s.prev) s.prev->Release();
    }
    d.n = 0;
}

extern thread_local UINT t_drawVerts; extern thread_local int t_drawKind; extern thread_local UINT t_drawStart; extern thread_local INT t_drawBase; extern thread_local bool t_lodNoted;   // (definidas mas abajo)
static void RunRuleActions(ID3D11DeviceContext* c, const Rule* rule, bool ps, uint64_t hash, DrawScope& d);
static void RunRule(ID3D11DeviceContext* c, const ShaderEntry* e, DrawScope& d) { RunRuleActions(c, e->rule, e->type == 'p', e->hash, d); }
static void RunRuleActions(ID3D11DeviceContext* c, const Rule* rule, bool ps, uint64_t hash, DrawScope& d) {
    if (!rule) return;   // (25/10 d) una recarga pudo dejar la regla en null entre la comprobacion y esta llamada
    // (26/10) la pasada del sol tambien corre para una vista chica (otra camara del juego, mas chica que la principal): su
    // m_lightDir0 esta en el espacio de ESA camara y, copiada a LightCB, el sol de la composicion / el cielo / el pasto / la
    // fila 111 quedaba fijo respecto de la otra camara y giraba con la principal (log: 50-75 grados contra el shadow map).
    // Solo se copian el sol y su shadow map desde la vista mas grande de las pasadas del sol.
    bool sunSmall = false;
    if (ps && SunPassIndex(hash) >= 0) sunSmall = SunPassSmallView(c, hash);
    for (auto& a : rule->actions) {
        if (sunSmall && (a.kind == RuleAction::CopyCB || a.kind == RuleAction::RefSRV) && (a.name == "LightCB" || a.name == "LightCBAlt" || a.name == "ShadowMap")) continue;
        switch (a.kind) {
        case RuleAction::CopyCB: {
            // (20/10) con ID3D11DeviceContext1 el juego puede enlazar una ventana (first/num constantes) de un buffer grande:
            // se copia solo esa ventana; si el enlace es el buffer entero (lo normal) se copia todo como antes
            ID3D11Buffer* src = nullptr; UINT first = 0, num = 0;
            ID3D11DeviceContext1* c1 = nullptr;
            if (SUCCEEDED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1)) && c1) {
                if (ps) c1->PSGetConstantBuffers1(a.slot, 1, &src, &first, &num); else c1->VSGetConstantBuffers1(a.slot, 1, &src, &first, &num);
                c1->Release();
            } else { if (ps) c->PSGetConstantBuffers(a.slot, 1, &src); else c->VSGetConstantBuffers(a.slot, 1, &src); }
            if (!src) break;
            D3D11_BUFFER_DESC sd; src->GetDesc(&sd);
            UINT off = first * 16, len = sd.ByteWidth;
            bool window = num && (off > 0 || num * 16 < sd.ByteWidth);
            if (window) len = off < sd.ByteWidth ? (std::min)(num * 16, sd.ByteWidth - off) & ~15u : 0;
            if (!len) { src->Release(); break; }
            if (a.name == "SceneCB") SceneCBLearn(src, window ? off : 0, sd.ByteWidth);   // (27/10) sombra_parche 1: el buffer que se corrige al subirlo
            if (a.name == "LightCB" && !s_ltDone.load(std::memory_order_relaxed)) { s_ltBuf.store(src, std::memory_order_relaxed); s_ltOff.store(window ? off : 0); s_ltLen.store(len); }   // (27/10) rastreo de quien la llena
            std::lock_guard<std::mutex> lk(s_namedMutex);
            auto& r = s_named[a.name];
            if (r.buf) { D3D11_BUFFER_DESC dd; r.buf->GetDesc(&dd); if (dd.ByteWidth != len) { r.buf->Release(); r.buf = nullptr; } }
            if (!r.buf && g_dev.dev) {
                D3D11_BUFFER_DESC nd = {}; nd.ByteWidth = len;
                nd.Usage = D3D11_USAGE_DEFAULT; nd.CPUAccessFlags = 0; nd.MiscFlags = 0; nd.BindFlags = D3D11_BIND_CONSTANT_BUFFER; nd.StructureByteStride = 0;
                g_dev.dev->CreateBuffer(&nd, nullptr, &r.buf);
            }
            if (r.buf) {
                if (window) { D3D11_BOX bx = { off, 0, 0, off + len, 1, 1 }; c->CopySubresourceRegion(r.buf, 0, 0, 0, 0, src, 0, &bx); }
                else c->CopyResource(r.buf, src);
                r.copied = s_presentNo.load(); r.cleared = false;
            }
            src->Release();
            break; }
        case RuleAction::RefSRV: {
            ID3D11ShaderResourceView* v = nullptr;
            if (ps) c->PSGetShaderResources(a.slot, 1, &v); else c->VSGetShaderResources(a.slot, 1, &v);
            if (!v) break;
            std::lock_guard<std::mutex> lk(s_namedMutex);
            auto& r = s_named[a.name];
            if (r.srv != v) { if (r.srv) r.srv->Release(); r.srv = v; } else v->Release();
            break; }
        case RuleAction::BindCB: {
            ID3D11Buffer* b = nullptr;
            { std::lock_guard<std::mutex> lk(s_namedMutex); auto it = s_named.find(a.name); if (it != s_named.end()) b = it->second.buf; }
            if (b) { Remember(c, d, ps, false, a.slot); if (ps) c->PSSetConstantBuffers(a.slot, 1, &b); else c->VSSetConstantBuffers(a.slot, 1, &b); }
            break; }
        case RuleAction::BindSRV: {
            if ((a.onlyIdx && t_drawVerts != a.onlyIdx) || (a.skipIdx && t_drawVerts == a.skipIdx)) break;   // (04/11) boca propia por jugador
            ID3D11ShaderResourceView* v = nullptr;
            if (a.name.rfind("file:", 0) == 0) v = FileTexture(a.name);
            else { std::lock_guard<std::mutex> lk(s_namedMutex); auto it = s_named.find(a.name); if (it != s_named.end()) v = it->second.srv; }
            // (24/12 q6o44g) t25 (zonas) va en la regla DESPUES de facegen: aca ya se sabe de que cara es
            if (ps && a.slot == 25 && !d.faceId.empty()) { ID3D11ShaderResourceView* z4[4]; if (SkinOwnZonas(d.faceId, z4) && z4[1]) v = z4[1]; }
            if (v) { Remember(c, d, ps, true, a.slot); if (ps) c->PSSetShaderResources(a.slot, 1, &v); else c->VSSetShaderResources(a.slot, 1, &v); }
            break; }
        case RuleAction::EventTurf: OnTurfDrawn(); break;
        case RuleAction::FaceGen: {
            if (!ps) break;
            ID3D11ShaderResourceView *fa = nullptr, *fb = nullptr; FaceGenExtra ex;
            bool fgFound = FaceGenLookup(c, &fa, &fb, &ex);
            // (20/10) LOD de caras: anotar la malla de este dibujo y, con LOD0 forzado, cambiarla por la de mas detalle
            if (g_lodAny && ex.key && t_drawVerts > 0) { const ShaderEntry* vse = Ctx(c).vs; t_lodNoted = true; LodNoteFace(c, ex.key, ex.t0, ex.id, vse ? vse->hash : 0, hash, t_drawVerts, t_drawStart, t_drawBase, &d.lod); }
            // (04/11) la boca que sigue es de esta cara (bocajug.cpp); sin identidad (cara pendiente) = 0, nunca la cara anterior
            Ctx(c).lastFace = (fgFound && !ex.id.empty()) ? strtoull(ex.id.c_str(), nullptr, 16) : 0;
            if (fgFound) {
                d.faceId = ex.id;   // (04/11 m) teselacion por jugador: la regla de la cara (VS, Expr) corre despues de esta (PS)
                // 19/10 c: la boca hereda este b11; se retiene con AddRef porque la entrada de cara puede liberarse (partido nuevo,
                // recarga de tipos de pelo) antes del dibujo de la boca -> puntero colgado -> el driver se caia (nvwgf2umx 0xc0000005)
                if (ex.hairCB) { CtxState& cs = Ctx(c); if (cs.lastHairCB != ex.hairCB) { ex.hairCB->AddRef(); if (cs.lastHairCB) cs.lastHairCB->Release(); cs.lastHairCB = ex.hairCB; } }
                // (04/11) caras en alta (caras_hd.cpp): t0 bsm, t1 normal, t2 srm, t3 trm reescaladas, si existen en PES21FX\caras_hd
                if (!ex.id.empty()) { ID3D11ShaderResourceView* hd[4];
                    if (CarasHdGet(ex.id, hd)) for (int i = 0; i < 4; i++) if (hd[i]) { Remember(c, d, true, true, i); c->PSSetShaderResources(i, 1, &hd[i]); } }
                // (24/12 q6o44g) mapas de piel propios de esta cara en lugar de los comunes: t22 piel fina / sangre, t28 y t42 poros (skinown.cpp, fila 897)
                if (!ex.id.empty()) { ID3D11ShaderResourceView* z4[4]; if (SkinOwnZonas(ex.id, z4)) { static const UINT sl4[4] = { 22, 25, 28, 42 };
                    for (int i = 0; i < 4; i++) if (z4[i]) { Remember(c, d, true, true, sl4[i]); c->PSSetShaderResources(sl4[i], 1, &z4[i]); } } }
                Remember(c, d, true, true, a.slot); c->PSSetShaderResources(a.slot, 1, &fa);
                Remember(c, d, true, true, a.idx);  c->PSSetShaderResources(a.idx, 1, &fb);
                // 18/10 pelo: parametros del tipo de pelo de ESTA cara (PES21FX_hair.ini) en b11
                if (ex.hairCB) { Remember(c, d, true, false, 11); c->PSSetConstantBuffers(11, 1, &ex.hairCB); }
                // cejas con hebras v2 (04/11): el mapa de pelo en t26 (lo usa el diagnostico "semillas sobre la cara") y se anota este
                // dibujo para repetirlo con el GS de hebras apenas termine (BrowStrands). Ya no se enlaza el UAV de semillas de la v1.
                // (13/12 tc7k1c, Agustin: "hace el sss en textura") SSS en la textura (skintex.cpp): b8 = cuadro de esta cara en el atlas, t48 / t49 =
                // luz difundida / sin difundir del cuadro anterior; y se anota el dibujo para repetirlo desplegado en su UV apenas termine
                { const ShaderEntry* svs = Ctx(c).vs;
                  if (t_drawKind == 1 && !g_cfg.bypass && svs && svs->repl && (svs->hash == 0xfaab87ee4ef8b783ULL || svs->hash == 0x455eb97bc2c3a958ULL) && (hash == 0x5ce3ed8702271bc1ULL || hash == 0xce188ae110354aeaULL)) {
                    ID3D11Buffer* scb = nullptr; ID3D11ShaderResourceView* sb = nullptr; ID3D11ShaderResourceView* se = nullptr;
                    FaceSelNote(c, ex.id);   // (19/12) medir la distancia de esta cara aunque no tenga cejas con hebras (sin medida el SSS en textura no la elige)
                    const int sl = SkinTexPick(ex.id, &scb, &sb, &se); DbgCnt(kDcFaceDraw); if (sl >= 0) DbgCnt(kDcFaceDrawTex);
                    if (scb) { Remember(c, d, true, false, 8); c->PSSetConstantBuffers(8, 1, &scb); }
                    if (sl >= 0) { Remember(c, d, true, true, 48); c->PSSetShaderResources(48, 1, &sb); Remember(c, d, true, true, 49); c->PSSetShaderResources(49, 1, &se);
                      d.stSlot = sl; d.stVsB = svs->hash == 0x455eb97bc2c3a958ULL; d.stCnt = t_drawVerts; d.stStart = t_drawStart; d.stBase = t_drawBase; }
                    if ((g_dbgTexReq.load(std::memory_order_relaxed) & 1) && (g_dbgTexReq.fetch_and(~1) & 1)) DbgTexNote(c, 0, t_drawVerts, Ctx(c).ps ? Ctx(c).ps->hash : 0, svs->hash); } }
                const ShaderEntry* bvs = Ctx(c).vs;
                if (t_drawKind == 1 && bvs && bvs->repl && !g_cfg.bypass && BrowWanted(c, ex, bvs->hash)) {
                    Remember(c, d, true, true, 26); c->PSSetShaderResources(26, 1, &ex.seedMap);
                    if (ex.browMap) { Remember(c, d, true, true, 44); c->PSSetShaderResources(44, 1, &ex.browMap); }   // (07/11) borrar la ceja pintada bajo las hebras (fila 382)
                    d.brow = ex; d.brow.browVS = bvs->hash; d.brow.browCount = t_drawVerts; d.brow.browStart = t_drawStart; d.brow.browBase = t_drawBase;
                }
            }
            break; }
        case RuleAction::Expr: {   // (31/10) expresiones faciales: donde esta sk_head en la paleta de esta malla (expr.cpp)
            if (ps) break;
            // solo DrawIndexed (con otro tipo de dibujo count 0 -> cbuffer "sin dato")
            const float* hc = nullptr; int hd = -1;
            ID3D11ShaderResourceView* shp = nullptr; ID3D11ShaderResourceView* shw = nullptr; ID3D11ShaderResourceView* seam = nullptr;
            ID3D11Buffer* wrb = nullptr; const ShaderEntry* fp0 = Ctx(c).ps; const bool skinPs0 = fp0 && fp0->repl && (fp0->hash == 0x5ce3ed8702271bc1ULL || fp0->hash == 0xce188ae110354aeaULL);
            // (08/11 p) cara con mas poligonos (caramalla.cpp): volcado de la piel de la cara / dibujo con la malla subdividida (nunca la boca)
            if (t_drawKind == 1 && !d.lod.count && !(fp0 && fp0->hash == 0x63fab7735eee149cULL) && ((skinPs0 && !d.faceId.empty()) || g_caraMallaAny.load(std::memory_order_relaxed))) {
                LodIA L; ID3D11ShaderResourceView* hp = nullptr;
                if (CaraMallaDraw(c, skinPs0 ? d.faceId : std::string(), t_drawVerts, t_drawStart, t_drawBase, &L, &hp)) {
                    d.lod = L; d.hdMesh = true; if (hp) { Remember(c, d, false, true, 114); c->VSSetShaderResources(114, 1, &hp); } }
            }
            if (ID3D11Buffer* b = ExprBufferForDraw(c, t_drawKind == 1 ? t_drawVerts : 0, t_drawStart, t_drawBase, &hc, &hd, &shp, &shw, &seam, false, &wrb, skinPs0)) { Remember(c, d, false, false, a.slot); c->VSSetConstantBuffers(a.slot, 1, &b); }
            if (skinPs0) d.kMesh = ExprLastMeshId();   // (14/12 tc7k1c) grosor horneado por cara (skinbake.cpp): que malla de la piel es
            ID3D11Buffer* wrPl = skinPs0 ? WrPlayerBuffer(d.faceId) : nullptr;   // (10/11) arrugas por jugador (PS b13 / DS b9); sin valores: nulo = como todos
            if (skinPs0) { Remember(c, d, true, false, 13); c->PSSetConstantBuffers(13, 1, &wrPl); }
            if (wrb) { Remember(c, d, true, false, 12); c->PSSetConstantBuffers(12, 1, &wrb); }   // (08/11) pesos de arrugas del juego suavizados (PS b12 PESWrSmooth)
            if (shp) { Remember(c, d, false, true, 118); c->VSSetShaderResources(118, 1, &shp); }   // (04/11) gestos esculpidos de esta malla
            if (ID3D11ShaderResourceView* bd = ExprBoneDeltaSrv()) { Remember(c, d, false, true, 115); c->VSSetShaderResources(115, 1, &bd); }   // (08/11) gestos en la paleta (t115)
            if (shw) { Remember(c, d, true, true, 31); c->PSSetShaderResources(31, 1, &shw); }      // (04/11) arrugas esculpidas de la sonrisa (PS de la cara)
            // (04/11 b) teselacion de la cara en primeros planos (facetess.cpp): solo piel de la cara (nunca la boca, los ojos ni las
            // pestanas: expr.cpp no les da pesos de borde), con DrawIndexed y el PS de la cara con reemplazo (los parametros t120 del dibujo)
            { const ShaderEntry* fp = Ctx(c).ps; const bool skin = fp && (fp->hash == 0x5ce3ed8702271bc1ULL || fp->hash == 0xce188ae110354aeaULL);
              if (skin && t_drawKind == 1 && !seam) FaceTessNote(0); }   // (04/11 d) registro: piel de la cara sin teselar
            if (seam && t_drawKind == 1 && Ctx(c).ps && Ctx(c).ps->hash != 0x63fab7735eee149cULL) {
                ID3D11ShaderResourceView* prm = nullptr; c->VSGetShaderResources(120, 1, &prm);
                if (!prm) FaceTessNote(1);
                bool tessOn = false;
                if (prm) { if (FaceTessBegin(c, hash, seam, prm, d.tess, d.faceId, wrb, wrPl)) { tessOn = true; Remember(c, d, false, true, 119); c->VSSetShaderResources(119, 1, &seam);
                    d.tess.cnt = t_drawVerts; d.tess.start = t_drawStart; d.tess.base = t_drawBase; } prm->Release(); }
                // (08/11 g) sin teselar tambien: el VS lee el peso de borde (t119) para no aplicar los gestos de la paleta en el borde de la
                // pieza (pes_expr.hlsli PesBoneDeltaEdge: las uniones entre piezas de la cara no se abren)
                if (!tessOn) { Remember(c, d, false, true, 119); c->VSSetShaderResources(119, 1, &seam); }
            }
            if (hc && FreeCamWantsHead()) ExprCaptureHead(c, hc, hd);   // (1/11) camara libre "seguir la cara": matriz de sk_head de este dibujo
            break; }
        case RuleAction::Beard: {   // (04/11 c) barba que sigue los huesos de la cara (expr.cpp BeardForDraw, pes_beard.hlsli)
            if (ps) break;
            ID3D11Buffer* b = nullptr; ID3D11ShaderResourceView* pl = nullptr; ID3D11ShaderResourceView* bd = nullptr;
            if (BeardForDraw(c, t_drawKind == 1 ? t_drawVerts : 0, t_drawStart, t_drawBase, &b, &pl, &bd) && b) {
                Remember(c, d, false, false, a.slot); c->VSSetConstantBuffers(a.slot, 1, &b);
                if (pl && bd) { Remember(c, d, false, true, 116); c->VSSetShaderResources(116, 1, &pl); Remember(c, d, false, true, 117); c->VSSetShaderResources(117, 1, &bd); }
                if (ID3D11ShaderResourceView* dv = ExprBoneDeltaSrv()) { Remember(c, d, false, true, 115); c->VSSetShaderResources(115, 1, &dv); }   // (08/11) gestos en la paleta (t115)
            }
            break; }
        case RuleAction::SetParam: break;   // ya resuelto con la textura de parametros alternativa
        }
    }
}

static std::atomic<bool> g_shirtSeen{false};   // (27/10 c) se dibujo una camiseta desde el ultimo Present
static std::atomic<bool> s_firstRule{false};
thread_local bool t_sparseGrass = false;
// (09/11, hilo boca/oclusion) DIAGNOSTICO del recuadro de la boca con el SSS (w95): un cuadro cada 10 s se anotan, en orden, los
// dibujos de la malla de la boca (65280 indices) y de la cara / boca / composicion del editor, con su profundidad y su mezcla, para
// ver si algun dibujo de la boca escribe profundidad delante de la piel sin pintar color. Solo lectura (no cambia nada del dibujo).
static std::atomic<int> s_mdState{0}; static std::atomic<int> s_mdSeq{0}; static double s_mdLast = 0;
static void MouthDrawDiag(ID3D11DeviceContext* c, uint64_t psh, uint64_t vsh, UINT idx) {
    if (s_mdState.load(std::memory_order_relaxed) != 1) return;
    const bool face = psh == 0x5ce3ed8702271bc1ULL || psh == 0xce188ae110354aeaULL || psh == 0x63fab7735eee149cULL || psh == 0xf807e74d5b900a15ULL || psh == 0x619b86cb5691cdceULL;
    const int seq = s_mdSeq.fetch_add(1, std::memory_order_relaxed);
    if (!(face || idx == 65280u)) return;
    static std::atomic<int> s_lines{0}; if (s_lines.fetch_add(1) > 2000) return;   // tope de toda la sesion
    ID3D11RenderTargetView* rt[8] = {}; ID3D11DepthStencilView* dsv = nullptr; c->OMGetRenderTargets(8, rt, &dsv);
    int nrt = 0; for (auto* r : rt) if (r) { nrt++; r->Release(); }
    ID3D11DepthStencilState* dss = nullptr; UINT ref = 0; c->OMGetDepthStencilState(&dss, &ref);
    D3D11_DEPTH_STENCIL_DESC dd{}; bool hasDss = dss != nullptr; if (dss) { dss->GetDesc(&dd); dss->Release(); } else { dd.DepthEnable = TRUE; dd.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ALL; dd.DepthFunc = D3D11_COMPARISON_LESS; }
    ID3D11BlendState* bs = nullptr; float bf[4]; UINT sm = 0; c->OMGetBlendState(&bs, bf, &sm);
    D3D11_BLEND_DESC bd{}; if (bs) { bs->GetDesc(&bd); bs->Release(); } else { bd.RenderTarget[0].RenderTargetWriteMask = 0xF; }
    ID3D11RasterizerState* rs = nullptr; c->RSGetState(&rs); D3D11_RASTERIZER_DESC rd{}; if (rs) { rs->GetDesc(&rd); rs->Release(); }
    Log("dibujo boca diag #%d ps %016llx vs %016llx idx %u rtv %d dsv %d | prof %s%d escribe %d func %d | mezcla rt0 %d mascara %x %x %x | bias %d cull %d",
        seq, (unsigned long long)psh, (unsigned long long)vsh, idx, nrt, dsv ? 1 : 0, hasDss ? "" : "(defecto) ", dd.DepthEnable ? 1 : 0, (int)dd.DepthWriteMask, (int)dd.DepthFunc,
        bd.RenderTarget[0].BlendEnable ? 1 : 0, bd.RenderTarget[0].RenderTargetWriteMask, bd.RenderTarget[1].RenderTargetWriteMask, bd.RenderTarget[2].RenderTargetWriteMask,
        rs ? rd.DepthBias : 0, rs ? (int)rd.CullMode : 0);
    if (dsv) dsv->Release();
}
static void MouthDrawDiagPresent() {
    const double t = Now();
    if (s_mdState.load() == 1) { s_mdState = 0; s_mdLast = t; return; }
    if (t - s_mdLast > 10.0) { s_mdSeq = 0; s_mdState = 1; Log("dibujo boca diag: cuadro nuevo"); }
}
// (13/11 tanda 2) D2: prueba de la fila 498 (camara, config.cpp) contra la velocidad que usa el TAA del juego (1a753492, t2). Cada 10 s
// (TaaVelProbeArm) el dibujo del TAA, en el contexto que sea, copia el texel del centro del area usada a una textura propia de 1 x 1; cuatro
// Presents despues (la lista del cuadro ya se ejecuto) el contexto inmediato la pasa a un staging y la lee sin esperar. Solo el log "camara:"
static std::mutex s_tvMx; static std::atomic<int> s_tvArm{0};
static ID3D11Texture2D* s_tvMid = nullptr; static ID3D11Texture2D* s_tvStage = nullptr;
static DXGI_FORMAT s_tvResFmt = DXGI_FORMAT_UNKNOWN, s_tvFmt = DXGI_FORMAT_UNKNOWN;
static int s_tvState = 0, s_tvPres = 0, s_tvTries = 0;   // 0 nada pendiente, 1 copiado en el dibujo del TAA, 2 en el staging (falta leer)
static float s_tvScale = 1.0f, s_tvH = 0.0f;              // escala de la uv del TAA (cb5[11].x) y alto del area usada (texels)
static ID3D11Device* s_tvDev = nullptr;                    // dispositivo de s_tvMid / s_tvStage (otro = se sueltan)
void TaaVelProbeArm(float uvScale) {
    std::lock_guard<std::mutex> lk(s_tvMx);
    if (s_tvState != 0 && PresentNo() - s_tvPres > 6) s_tvState = 0;   // copia vieja que nadie leyo (prueba abandonada): se descarta
    if (s_tvState != 0) return;
    s_tvScale = (uvScale > 0.0f && uvScale <= 4.0f) ? uvScale : 1.0f; s_tvArm.store(1);
}
// config.cpp se rindio (3 s sin dato o SceneCB vieja): sin esto el pedido seguia armado y el proximo dibujo del TAA, segundos despues,
// dejaba una copia que la prueba siguiente leia como propia (log con la velocidad de otro momento)
void TaaVelProbeCancel() {
    std::lock_guard<std::mutex> lk(s_tvMx);
    s_tvArm.store(0); s_tvState = 0;
}
static void TaaVelProbeDraw(ID3D11DeviceContext* c) {
    int one = 1; if (!s_tvArm.compare_exchange_strong(one, 0) || !g_dev.dev) return;
    ID3D11ShaderResourceView* v = nullptr; c->PSGetShaderResources(2, 1, &v); if (!v) return;
    D3D11_SHADER_RESOURCE_VIEW_DESC vd; v->GetDesc(&vd); ID3D11Resource* r = nullptr; v->GetResource(&r); v->Release();
    if (!r) return;
    D3D11_RESOURCE_DIMENSION dim = D3D11_RESOURCE_DIMENSION_UNKNOWN; r->GetType(&dim);
    if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D && vd.ViewDimension == D3D11_SRV_DIMENSION_TEXTURE2D) {
        D3D11_TEXTURE2D_DESC td; ((ID3D11Texture2D*)r)->GetDesc(&td);
        std::lock_guard<std::mutex> lk(s_tvMx);
        if (s_tvDev != g_dev.dev) { if (s_tvMid) s_tvMid->Release(); if (s_tvStage) s_tvStage->Release(); s_tvMid = nullptr; s_tvStage = nullptr; s_tvDev = g_dev.dev; s_tvState = 0; }
        if (s_tvState == 0 && td.SampleDesc.Count == 1 && td.Width > 0 && td.Height > 0 && vd.Texture2D.MostDetailedMip < td.MipLevels) {
            if (!s_tvMid || !s_tvStage || s_tvResFmt != td.Format) {
                if (s_tvMid) s_tvMid->Release(); if (s_tvStage) s_tvStage->Release(); s_tvMid = nullptr; s_tvStage = nullptr;
                D3D11_TEXTURE2D_DESC d = {}; d.Width = d.Height = 1; d.MipLevels = d.ArraySize = 1; d.Format = td.Format; d.SampleDesc.Count = 1; d.Usage = D3D11_USAGE_DEFAULT;
                if (FAILED(g_dev.dev->CreateTexture2D(&d, nullptr, &s_tvMid))) s_tvMid = nullptr;
                d.Usage = D3D11_USAGE_STAGING; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
                if (s_tvMid && FAILED(g_dev.dev->CreateTexture2D(&d, nullptr, &s_tvStage))) s_tvStage = nullptr;
                s_tvResFmt = td.Format;
            }
            if (s_tvMid && s_tvStage) {
                const UINT mip = vd.Texture2D.MostDetailedMip;
                const UINT w = (std::max)(td.Width >> mip, 1u), h = (std::max)(td.Height >> mip, 1u);
                const float sc = (std::min)(s_tvScale, 1.0f);
                const UINT x = (std::min)((UINT)(w * sc * 0.5f), w - 1), y = (std::min)((UINT)(h * sc * 0.5f), h - 1);
                D3D11_BOX bx = { x, y, 0, x + 1, y + 1, 1 };
                c->CopySubresourceRegion(s_tvMid, 0, 0, 0, 0, r, D3D11CalcSubresource(mip, 0, td.MipLevels), &bx);
                s_tvFmt = vd.Format; s_tvH = (float)h * sc; s_tvState = 1; s_tvPres = PresentNo(); s_tvTries = 0;
            }
        }
    }
    r->Release();
}
// Present (config.cpp, fila 498): true una sola vez cuando el valor esta (v en px por cuadro tal como lo lee el TAA, hAct = alto del area
// usada; fmt = formato de la vista, v queda en 0 si no es float de 16 / 32 bits)
bool TaaVelProbeRead(float v[2], float* hAct, int* fmt) {
    std::lock_guard<std::mutex> lk(s_tvMx);
    if (!g_dev.imm || !s_tvMid || !s_tvStage || s_tvState == 0 || s_tvDev != g_dev.dev) return false;
    if (s_tvState == 1) { if (PresentNo() - s_tvPres < 4) return false; g_dev.imm->CopyResource(s_tvStage, s_tvMid); s_tvState = 2; return false; }   // (13/11 tanda 2) 4 Presents: con 3 cuadros en cola la lista ya corrio
    D3D11_MAPPED_SUBRESOURCE m{};
    if (FAILED(g_dev.imm->Map(s_tvStage, 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m))) { if (++s_tvTries > 60) s_tvState = 0; return false; }
    auto half = [](unsigned short x) { unsigned sg = (x >> 15) & 1, e = (x >> 10) & 31, mt = x & 1023; float f; if (e == 0) f = ldexpf((float)mt, -24); else if (e == 31) f = 0.f; else f = ldexpf((float)(mt | 1024), (int)e - 25); return sg ? -f : f; };
    v[0] = v[1] = 0.0f;
    if (s_tvFmt == DXGI_FORMAT_R16G16_FLOAT || s_tvFmt == DXGI_FORMAT_R16G16B16A16_FLOAT) { const unsigned short* q = (const unsigned short*)m.pData; v[0] = half(q[0]); v[1] = half(q[1]); }
    else if (s_tvFmt == DXGI_FORMAT_R32G32_FLOAT || s_tvFmt == DXGI_FORMAT_R32G32B32_FLOAT || s_tvFmt == DXGI_FORMAT_R32G32B32A32_FLOAT) { const float* q = (const float*)m.pData; v[0] = q[0]; v[1] = q[1]; }
    g_dev.imm->Unmap(s_tvStage, 0);
    *hAct = s_tvH; *fmt = (int)s_tvFmt; s_tvState = 0;
    return true;
}
// (13/11 tanda 2) D11: el ajuste de la camara del desenfoque de movimiento (y449 / z449) una vez por cuadro en un compute de un hilo
// (shaders\pes_mbfit_cs.hlsl, el mismo codigo que hacia cada pixel de 24943e55) en vez de en cada pixel. Justo antes de ese dibujo, en su
// contexto y con sus entradas (t1 velocidad, s8, b0), al u0 de una textura de 2 x 1 que el PS lee en t3; el estado de compute del juego se
// devuelve. Sin la textura (no compilo, x138 / 449 apagados) el PS hace el ajuste como antes
static std::mutex s_mbMx; static ID3D11Device* s_mbDev = nullptr; static bool s_mbTried = false;
static ID3D11ComputeShader* s_mbCS = nullptr; static ID3D11Texture2D* s_mbTex = nullptr;
static ID3D11UnorderedAccessView* s_mbUAV = nullptr; static ID3D11ShaderResourceView* s_mbSRV = nullptr;
static ID3D11ShaderResourceView* MBFitBeforeDraw(ID3D11DeviceContext* c) {
    if (!g_dev.dev || g_cfg.live[138][0] < 0.5f || g_cfg.live[138][1] <= 0.0f || (GrassLive(449, 1) <= 0.0f && GrassLive(449, 2) <= 0.0f)) return nullptr;
    if (g_cfg.camNoMblur && FreeCamActive()) return nullptr;   // (15/11) camara libre sin desenfoque de movimiento: el PS escribe cero (y138 = 0 en la GPU)
    {
        std::lock_guard<std::mutex> lk(s_mbMx);
        if (s_mbDev != g_dev.dev) {
            if (s_mbSRV) s_mbSRV->Release(); if (s_mbUAV) s_mbUAV->Release(); if (s_mbTex) s_mbTex->Release(); if (s_mbCS) s_mbCS->Release();
            s_mbSRV = nullptr; s_mbUAV = nullptr; s_mbTex = nullptr; s_mbCS = nullptr; s_mbDev = g_dev.dev; s_mbTried = false;
        }
        if (!s_mbTried) {
            s_mbTried = true;
            if (ID3DBlob* b = CompileNamedShader(L"pes_mbfit_cs.hlsl", "cs_5_0")) { if (FAILED(g_dev.dev->CreateComputeShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_mbCS))) s_mbCS = nullptr; b->Release(); }
            D3D11_TEXTURE2D_DESC td = {}; td.Width = 2; td.Height = 1; td.MipLevels = 1; td.ArraySize = 1; td.Format = DXGI_FORMAT_R32G32B32A32_FLOAT; td.SampleDesc.Count = 1;
            td.Usage = D3D11_USAGE_DEFAULT; td.BindFlags = D3D11_BIND_UNORDERED_ACCESS | D3D11_BIND_SHADER_RESOURCE;
            if (s_mbCS && SUCCEEDED(g_dev.dev->CreateTexture2D(&td, nullptr, &s_mbTex)) && s_mbTex) {
                if (FAILED(g_dev.dev->CreateUnorderedAccessView(s_mbTex, nullptr, &s_mbUAV))) s_mbUAV = nullptr;
                if (FAILED(g_dev.dev->CreateShaderResourceView(s_mbTex, nullptr, &s_mbSRV))) s_mbSRV = nullptr;
            } else s_mbTex = nullptr;
            Log("desenfoque: ajuste de la camara en compute (pes_mbfit_cs.hlsl) %s", (s_mbCS && s_mbUAV && s_mbSRV) ? "listo" : "NO disponible (el PS hace el ajuste como antes)");
        }
        if (!s_mbCS || !s_mbUAV || !s_mbSRV) return nullptr;
    }
    ID3D11DeviceContext1* c1 = nullptr;
    if (FAILED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1)) || !c1) return nullptr;
    ID3D11ShaderResourceView* vel = nullptr; c->PSGetShaderResources(1, 1, &vel);
    ID3D11SamplerState* smp = nullptr; c->PSGetSamplers(8, 1, &smp);
    ID3D11Buffer* b0 = nullptr; UINT f0 = 0, n0 = 0; c1->PSGetConstantBuffers1(0, 1, &b0, &f0, &n0);
    ID3D11ShaderResourceView* out = nullptr;
    if (vel && smp && b0) {
        // estado de compute del juego
        ID3D11ComputeShader* pcs = nullptr; c->CSGetShader(&pcs, nullptr, nullptr);
        ID3D11ShaderResourceView* pT1 = nullptr; c->CSGetShaderResources(1, 1, &pT1);
        ID3D11SamplerState* pS8 = nullptr; c->CSGetSamplers(8, 1, &pS8);
        ID3D11Buffer* pB0 = nullptr; UINT pf0 = 0, pn0 = 0; c1->CSGetConstantBuffers1(0, 1, &pB0, &pf0, &pn0);
        ID3D11UnorderedAccessView* pU0 = nullptr; c->CSGetUnorderedAccessViews(0, 1, &pU0);
        c->CSSetShader(s_mbCS, nullptr, 0);
        c->CSSetShaderResources(1, 1, &vel); c->CSSetSamplers(8, 1, &smp);
        if (n0) c1->CSSetConstantBuffers1(0, 1, &b0, &f0, &n0); else c->CSSetConstantBuffers(0, 1, &b0);
        c->CSSetUnorderedAccessViews(0, 1, &s_mbUAV, nullptr);
        c->Dispatch(1, 1, 1);
        // devolver (primero el u0: la textura se lee enseguida en t3 del PS)
        c->CSSetUnorderedAccessViews(0, 1, &pU0, nullptr);
        c->CSSetShader(pcs, nullptr, 0);
        c->CSSetShaderResources(1, 1, &pT1); c->CSSetSamplers(8, 1, &pS8);
        if (pB0 && pn0) c1->CSSetConstantBuffers1(0, 1, &pB0, &pf0, &pn0); else c->CSSetConstantBuffers(0, 1, &pB0);
        if (pcs) pcs->Release(); if (pT1) pT1->Release(); if (pS8) pS8->Release(); if (pB0) pB0->Release(); if (pU0) pU0->Release();
        out = s_mbSRV;
    }
    if (vel) vel->Release(); if (smp) smp->Release(); if (b0) b0->Release();
    c1->Release();
    return out;
}
thread_local UINT t_drawVerts = 0; thread_local int t_drawKind = 0; thread_local UINT t_drawStart = 0; thread_local INT t_drawBase = 0; thread_local bool t_lodNoted = false; thread_local LodIA t_grassSub;   // (20/10) DrawIndexed en curso (LOD de caras)   // vertices del dibujo en curso (para "solo esta capa" del inspector)   // el dibujo en curso es una parcela lejana del pasto (lo marca GrassOnDraw)
static inline bool BeforeDraw(ID3D11DeviceContext* c, DrawScope& d) {
    if (!g_dev.dev) return false;
    CtxState& s = Ctx(c);
    if (!s.devKnown) {   // nuestros recursos (t120, copias) son del dispositivo del juego: nunca mezclar con otro
        ID3D11Device* cd = nullptr; c->GetDevice(&cd);
        s.dev = cd; if (cd) cd->Release();
        s.devKnown = true;
    }
    if (s.dev != g_dev.dev) return false;
    if (g_motorWire.load(std::memory_order_relaxed)) d.wire = MotorWireBegin(c, &d.wireRS, (s.vs ? s.vs->hash : 0) ^ ((uint64_t)t_drawVerts << 20) ^ ((uint64_t)t_drawStart << 40) ^ (uint64_t)(uint32_t)t_drawBase);   // (11/11 3icxbh) Motor en tiempo real: geometria del G-buffer en alambre (y429); se devuelve en FX_DRAW
    if (t_drawKind == 1 && !g_cfg.bypass) CaraPielBegin(c, s.ps, s.vs, t_drawVerts, t_drawStart, t_drawBase, d.caraPiel);   // (24/12) caras convertidas: se dibujan como piel
    const ShaderEntry *ps = s.ps, *vs = s.vs;
    if (s_invState.load(std::memory_order_relaxed) == 1) DbgInvNote(vs ? vs->hash : 0, ps ? ps->hash : 0, t_drawVerts, t_drawKind, (vs && vs->repl) || (ps && ps->repl));   // (20/12) inventario de modelos (prueba Debug)
    GpuShaderProfDraw(c, ps, vs, s.sp);   // (13/11) perfil por shader del medidor (solo con x375, 120 cuadros por minuto; v3 tambien en las listas diferidas)
    // (27/10 b) brazos, manos, muslos y torso de TorsoBody del tono de la cara (brazos.cpp, filas 321 / 327): son las texturas
    // del cuerpo, no un shader, asi que valen tambien con "Ver original" (el shader original lee el mismo t0)
    LeakCheck(c, ps, vs);
    MouthDrawDiag(c, ps ? ps->hash : 0, vs ? vs->hash : 0, t_drawKind == 1 ? t_drawVerts : 0u);   // (09/11) diagnostico del recuadro de la boca
    if (vs) if (ID3D11ShaderResourceView* at = ArmsTextureFor(c, vs->hash, t_drawVerts)) { ArmSwapNote(ps, t_drawVerts); Remember(c, d, true, true, 0); c->PSSetShaderResources(0, 1, &at); }
    if (vs) if (ID3D11ShaderResourceView* tt = ArmsTorsoForArm()) { Remember(c, d, true, true, 46); c->PSSetShaderResources(46, 1, &tt); }   // (16/11) franja alta del brazo de cara real: tono del torso (PS aa7d t46)
    if (g_cfg.bypass) return d.n > 0;
    if (g_skinDiagArmed.load(std::memory_order_relaxed)) SkinDiagDraw(c, ps ? ps->hash : 0, vs ? vs->hash : 0, t_drawVerts);   // (24/10) skintone.cpp
    if (g_toneChkArmed.load(std::memory_order_relaxed)) SkinToneCheckDraw(c, ps ? ps->hash : 0, vs ? vs->hash : 0);   // (24/10 c) punto de los dibujos de piel
    if (UiHideShouldSkip(c, ps ? ps->hash : 0)) { d.skip = true; return d.n > 0; }   // (08/11 e) x392: menus del juego ocultos (sin vidrio ni aro)
    { ID3D11PixelShader* edge_ = nullptr;
      if (ID3D11ShaderResourceView* bg_ = EditorBgFor(c, ps ? ps->hash : 0, &edge_)) { Remember(c, d, true, true, 8); c->PSSetShaderResources(8, 1, &bg_); }
      else if (!edge_ && MotorUiSkipGameDraw(c, ps ? ps->hash : 0)) { d.skip = true; return d.n > 0; }   // (15/11 b) menu propio del Motor: sin la interfaz del juego
      if (edge_ && !d.restorePS) { c->PSGetShader(&d.restorePS, nullptr, nullptr); c->PSSetShader(edge_, nullptr, 0); } }   // (10/11 m042wp) borde del jugador sin el gris del fondo del juego   // (08/11 qk2yxa) x424: fondo del visor del editor negro / imagen propia
    // (30/11 sg9jj5) prueba completa: el shader del mod que se esta probando se pinta de magenta (donde dibuja en la pantalla)
    if (ps && ps->hash == g_shaderHi.load(std::memory_order_relaxed)) if (ID3D11PixelShader* hp = PruebaHighlightPS()) { if (!d.restorePS) c->PSGetShader(&d.restorePS, nullptr, nullptr); c->PSSetShader(hp, nullptr, 0); }
    GlassBeforeDraw(c, ps ? ps->hash : 0, vs ? vs->hash : 0, t_drawVerts, d.glass);   // (24/10) vidrio de los menus: GS + PS propios (se devuelven en FX_DRAW)
    RingBeforeDraw(c, ps ? ps->hash : 0, vs ? vs->hash : 0, d.ring);   // (24/10 c) aro del musculo: variante de la piel / dibujo extra encima del jugador
    // 19/10: PS sin registrar (lo creo otra DLL, p.ej. cloth-mod): si el ini lo declara "como = <hash>", se trata como ese shader
    // (nuestro reemplazo + sus reglas) solo durante este dibujo
    if (!ps && vs && g_cfg.optRules) {
        ID3D11PixelShader* raw = nullptr; c->PSGetShader(&raw, nullptr, nullptr);
        if (raw) {
            uint64_t fp = InspectFingerprint(c, vs); uint64_t al = InspectAliasFor(fp, vs->hash, t_drawVerts);
            const ShaderEntry* e = al ? FindShaderByHash(al) : nullptr;
            { static std::mutex mx; static std::set<uint64_t> seen; bool first; { std::lock_guard<std::mutex> lk(mx); first = seen.insert(fp).second; }
              if (first && seen.size() < 300) Log("alias: huella %016llx (VS %016llx, %u vertices, %s) -> como %016llx: entrada %s, reemplazo %s", (unsigned long long)fp, (unsigned long long)vs->hash, t_drawVerts, c->GetType() == D3D11_DEVICE_CONTEXT_DEFERRED ? "diferido" : "inmediato", (unsigned long long)al, e ? "si" : "NO", (e && e->repl) ? "si" : "NO"); }
            if (e && e->repl && !g_cfg.bypass) { d.restorePS = raw; c->PSSetShader((ID3D11PixelShader*)e->repl, nullptr, 0); ps = e; g_aliasDraws++; }
            else raw->Release();
        }
    }
    if (!ps && !vs) { static std::atomic<int> n{0}; if (n < 20 && t_drawVerts >= 2000) { n++; Log("alias: dibujo con PS y VS sin registrar (%u vertices): no se puede redirigir", t_drawVerts); } return false; }
    bool pr = ps && ps->repl, vr = vs && vs->repl;
    if (pr || vr) {
        // si el PS tiene parametros propios (p.ej. w5 = $pes_push) los ven el PS y el VS de ese dibujo
        const Rule* psr = ps ? ps->rule : nullptr;
        ID3D11ShaderResourceView* v = (psr && psr->paramSet >= 0) ? ParamSRVFor(ps) : ParamSRVFor(vs);
        if (v) {
            if (pr) c->PSSetShaderResources(120, 1, &v);
            if (vr) { ID3D11ShaderResourceView* vv = (t_sparseGrass && g_dev.grassSRV) ? g_dev.grassSRV : v; c->VSSetShaderResources(120, 1, &vv); }
        }
        t_sparseGrass = false;
    }
    if (ps && (ps->hash == 0x5ce3ed8702271bc1ULL || ps->hash == 0xce188ae110354aeaULL)) {   // (24/12) tambien ce188: la cara de cerca no se contaba. 18/10 c: diagnostico de la cara: cuantos dibujos llegan aca y con que
        g_stFaceDraws++; if (ps->rule) g_stFaceRule++;
        if (c->GetType() == D3D11_DEVICE_CONTEXT_DEFERRED) g_stFaceCtxDef++;
    }
    if (ps) SunPassNote(ps->hash);   // (25/10) variantes de la luz del sol por cuadro (log)
    if (ps && InEngineAA()) NoteEngineAAPs(ps->hash);   // (13/12 hpl6ke) que PS dibuja el TAA del juego (resumen en camhook.cpp)
    if (ps && (ps->hash == 0x1a7534929602c747ULL || ps->hash == 0xe44826863f298e9dULL) && s_tvArm.load(std::memory_order_relaxed)) TaaVelProbeDraw(c);   // (13/11 tanda 2) prueba de la fila 498 (cada 10 s)
    if (ps) GrassDiagState(c, ps->hash);   // (26/10 f) stencil de las pasadas del sol y de la base (log, 3 veces cada una)
    if (!g_cfg.optRules) { RingFaceBind(c, d.ring); return false; }
    if ((ps && ps->rule) || (vs && vs->rule)) {
        if (!s_firstRule.exchange(true)) Log("primer dibujo con regla");
    }
    if (ps && ps->rule) RunRule(c, ps, d);
    // (13/11 tanda 2) D11: ajuste de la camara del desenfoque (y449 / z449) hecho una vez en compute, en t3 de 24943e55 (se devuelve despues del
    // dibujo). Sin ajuste se pone t3 vacio: lo que el juego dejo ahi no llega al PS (que entonces hace el ajuste como antes)
    if (ps && ps->hash == 0x24943e559ce781b9ULL && ps->repl && !g_cfg.bypass) { ID3D11ShaderResourceView* fit = MBFitBeforeDraw(c); Remember(c, d, true, true, 3); c->PSSetShaderResources(3, 1, &fit); }
    // (04/11) pelo y barba en alta (caras_hd.cpp): PS del pelo c75f6047, barba 02f1d510, composicion 4a848614, sombra 213f9f12.
    // Solo cambia un slot si tiene la misma textura del juego que se volco (nunca la boca 63fab773, que no esta en la lista)
    if (ps && (ps->hash == 0xc75f6047d5817df9ULL || ps->hash == 0x02f1d51037669342ULL || ps->hash == 0x4a8486141c44a44dULL || ps->hash == 0x213f9f126b6af9c4ULL)) {
        ID3D11ShaderResourceView* hd[4]; CarasHdHair(c, ps->hash, hd);
        for (int i = 0; i < 4; i++) if (hd[i]) { Remember(c, d, true, true, i); c->PSSetShaderResources(i, 1, &hd[i]); } }
    // (13/12 359zia) kits en alta y normales propios por separado (kits_hd.cpp): t0 / t2 en 4K si hay archivo, t40 escudo, t41 detalles,
    // t42 material del kit, t43 normal del dorsal, t44 material del dorsal (vacios si no hay archivo). 5529 = short: volcado y 4K (sus
    // numeros de pierna van como atlas; el PS del short todavia no lee t40..t44)
    if (ps && (ps->hash == 0x7e647d9c43b453f9ULL || ps->hash == 0xc7ae89b63e889007ULL || ps->hash == 0xa41e7343f874154fULL || ps->hash == 0x55297925e0c66085ULL) && !g_cfg.bypass) {
        int ks[8]; ID3D11ShaderResourceView* kv[8]; int kn = KitsHdDraw(c, ps->hash, ks, kv);
        for (int i = 0; i < kn; i++) { Remember(c, d, true, true, ks[i]); c->PSSetShaderResources(ks[i], 1, &kv[i]); } }
    // (14/12 q6o44g) buffer de hebras del pelo (hairtan.cpp): el mismo dibujo del pelo se repite despues con pes_hairtan_ps (HairStrandReplay)
    if (ps && ps->repl && (ps->hash == 0xc75f6047d5817df9ULL || ps->hash == 0x02f1d51037669342ULL) && t_drawKind == 1 && !g_cfg.bypass && (HairStrandOn() || HairGeoOn())) { d.hairTan = true; d.hairShell = ps->hash == 0xc75f6047d5817df9ULL; d.hairGeo = !d.hairShell && HairGeoOn() && Ctx(c).vs && Ctx(c).vs->hash == 0x2f1af4854fb6f6ffULL; d.hCnt = t_drawVerts; d.hStart = t_drawStart; d.hBase = t_drawBase; }
    // (14/12 tc7k1c) grosor y curvatura horneados de la piel de la cara (skinthk.cpp): el dibujo de la piel se repite con pes_skinthk_ps
    if (ps && ps->repl && (ps->hash == 0x5ce3ed8702271bc1ULL || ps->hash == 0xce188ae110354aeaULL) && t_drawKind == 1 && !g_cfg.bypass && SkinThkOn() && Ctx(c).vs && Ctx(c).vs->repl && (Ctx(c).vs->hash == 0xfaab87ee4ef8b783ULL || Ctx(c).vs->hash == 0x455eb97bc2c3a958ULL)) { d.skinThk = true; d.skinThkB = ps->hash == 0xce188ae110354aeaULL; d.kCnt = t_drawVerts; d.kStart = t_drawStart; d.kBase = t_drawBase; }
    // y las 5 pasadas del sol lo leen en t61 (pes_hair_bsdf.hlsli); sin buffer va vacio y el pelo se ilumina como antes
    if (ps && ps->repl && (ps->hash == 0xa748f426e9b978ccULL || ps->hash == 0xb8a29991599380d3ULL || ps->hash == 0xd51409f5f8d54cbdULL || ps->hash == 0xde643fcb8d6a6beaULL || ps->hash == 0xe9c13241d7bc9625ULL)) { ID3D11ShaderResourceView* hs = HairStrandSRV(); Remember(c, d, true, true, 61); c->PSSetShaderResources(61, 1, &hs); ID3D11ShaderResourceView* tk = SkinThkSRV(); Remember(c, d, true, true, 62); c->PSSetShaderResources(62, 1, &tk); }
    // (24/12 q6o44g) la pasada final tambien: nitidez solo en las hebras y en su direccion (fila 898); y la luz global, para el ambiente del pelo (fila 899)
    if (ps && ps->repl && (ps->hash == 0x0f5c2b9995c3a601ULL || ps->hash == 0xfda6da09737592b1ULL || ps->hash == 0x619b86cb5691cdceULL) && !g_cfg.bypass) { ID3D11ShaderResourceView* hs = HairStrandSRV(); Remember(c, d, true, true, 61); c->PSSetShaderResources(61, 1, &hs); }
    // (15/12 q6o44g) la composicion (619b) lee el mismo buffer en t62 para la oclusion horneada sobre la luz de ambiente de la piel (PesThkOccAmb)
    if (ps && ps->repl && ps->hash == 0x619b86cb5691cdceULL) { ID3D11ShaderResourceView* tk = SkinThkSRV(); Remember(c, d, true, true, 62); c->PSSetShaderResources(62, 1, &tk); }
    // (24/12 tc7k1c) el estadio en los rayos (rtestadio.cpp): t66 / t67 en la composicion y en las dos pasadas del sol que usan la sombra del estadio
    if (ps && ps->repl && !g_cfg.bypass && EstadioOn()) { if (ps->hash == 0xb8a29991599380d3ULL || ps->hash == 0xe9c13241d7bc9625ULL) { EstadioNoteSun(); EstadioBindPS(c); } else if (ps->hash == 0x619b86cb5691cdceULL) EstadioBindPS(c); }
    // (22/12 tc7k1c) luz de ambiente con rayos (rtshadow.cpp, fila 808) en t65, y la sombra del estadio para el rebote (b10, t38, t39)
    if (ps && ps->repl && ps->hash == 0x619b86cb5691cdceULL && !g_cfg.bypass) if (ID3D11ShaderResourceView* av = RtShadowAmbForComp(c)) {
        Remember(c, d, true, true, 65); c->PSSetShaderResources(65, 1, &av); }
    // (02/01) esa sombra del estadio tambien la usa la luz en el aire (335): va aunque los rayos esten apagados
    if (ps && ps->repl && ps->hash == 0x619b86cb5691cdceULL && !g_cfg.bypass && (RtShadowAmbOn() || GrassAirRoofOn())) {
        ID3D11Buffer* rcb = nullptr; ID3D11ShaderResourceView* rv[2] = {}; GrassSunPassGet(&rcb, rv);   // sin datos van vacios: el shader lo ve y no suma rebote
        Remember(c, d, true, false, 10); c->PSSetConstantBuffers(10, 1, &rcb);
        for (int i_ = 0; i_ < 2; i_++) { Remember(c, d, true, true, 38 + i_); c->PSSetShaderResources(38 + i_, 1, &rv[i_]); }
        if (rcb) rcb->Release(); for (auto* x_ : rv) if (x_) x_->Release(); }
    if (ps && ps->hash == 0x63fab7735eee149cULL) MouthCheck(c, ps);
    // (04/11 boca) mascara del interior de la boca: el mismo dibujo se repite despues con el PS de la mascara (MouthMaskReplay)
    if (ps && ps->hash == 0x63fab7735eee149cULL && t_drawKind == 1 && MouthMaskOn()) { d.mouth = true; d.mCnt = t_drawVerts; d.mStart = t_drawStart; d.mBase = t_drawBase; }   // (03/11) la boca tiene sus 4 texturas del mod? (log 'recursos por dibujo')
    // (04/11) boca propia por jugador (bocajug.cpp): misma malla, vertices del perfil de caras.ini (boca = ...) para la boca de esa cara
    if (ps && ps->hash == 0x63fab7735eee149cULL && t_drawKind == 1 && !d.lod.count) {
        LodIA L; ID3D11ShaderResourceView* bsm = nullptr;
        const uint64_t lf = Ctx(c).lastFace; Ctx(c).lastFace = 0;   // una boca por cara: la siguiente boca sin cara nueva queda comun
        if (BocaJugDraw(c, lf, t_drawVerts, t_drawStart, L, &bsm)) { d.lod = L; if (bsm) { Remember(c, d, true, true, 0); c->PSSetShaderResources(0, 1, &bsm); } }
    }
    if (vs && vs->rule) RunRule(c, vs, d);
    // (13/11) x505 botines en el pasto: pes_feet (pies cerca de la camara, pitchwear.cpp) en t10 del VS del pasto; vacio mientras no hay
    // compute (lo que el juego dejo en t10 no llega al pasto); se devuelve despues del dibujo. Sin x505 no se toca nada
    if (vs && vs->repl && vs->hash == 0x498b30bad256e8edULL) { bool ftWant = false; ID3D11ShaderResourceView* fv = PitchFeetSRV(&ftWant);
        if (ftWant) {
            static std::atomic<bool> s_ftProbe{false};
            if (!s_ftProbe.exchange(true)) { ID3D11ShaderResourceView* o = nullptr; c->VSGetShaderResources(10, 1, &o); D3D11_SHADER_RESOURCE_VIEW_DESC od = {}; if (o) { o->GetDesc(&od); o->Release(); }
                Log("botines en el pasto: t10 del VS del pasto antes de enlazar %s (dimension %d); pes_feet %s", o ? "OCUPADO" : "vacio", (int)od.ViewDimension, fv ? "enlazado" : "todavia no (se enlaza vacio)"); }
            Remember(c, d, false, true, 10); c->VSSetShaderResources(10, 1, &fv); } }
    // (20/10) reglas por pareja PS + VS: p.ej. la piel del cuerpo (aa7d1833) cuando dibuja la cabeza de una cara generica (VS faab87ee)
    if (ps && vs) if (const std::vector<const Rule*>* prs = ps->pairRules) for (const Rule* pr : *prs) if (pr->vsCond == vs->hash) RunRuleActions(c, pr, true, ps->hash, d);
    // (2/11) recortes de pasto / tierra (pitchwear.cpp): el PS de las hojas lee el atlas de PARTICULAS (textures\pes_debris.dds, mismo formato)
    if (PitchClipDrawActive()) {
        if (ID3D11ShaderResourceView* a = FileTexture("file:textures\\pes_debris.dds")) { Remember(c, d, true, true, 8); c->PSSetShaderResources(8, 1, &a); }
        if (ID3D11ShaderResourceView* b = FileTexture("file:textures\\pes_debris_n.dds")) { Remember(c, d, true, true, 9); c->PSSetShaderResources(9, 1, &b); }
    }
    // (25/10) manos de TorsoBody (manos.cpp): datos por vertice de la mano en t126 del VS (cuaterniones duales + correctivas)
    if (vs && vs->repl) {
        bool arm = false, hand = false;
        ID3D11ShaderResourceView* hv = HandDataFor(vs->hash, t_drawVerts, t_drawStart, t_drawBase); hand = hv != nullptr;
        if (!hv) hv = LimbDataFor(vs->hash, t_drawVerts, t_drawStart, t_drawBase, &arm);   // (26/10, v12.7) brazos y piernas
        if (hv) { Remember(c, d, false, true, 126); c->VSSetShaderResources(126, 1, &hv); }
        // (31/10) torso bajo la camiseta preciso: mapa de lo que asoma (cuerpo.cpp) en t124 del VS de la piel y de su sombra
        // (08/11) gestos del publico: buffer pes_crowdface en t30 de los 6 VS del publico (sin tocar PES21FX_rules.ini)
        if (ID3D11ShaderResourceView* cf = PublicoSRVFor(vs->hash)) { Remember(c, d, false, true, 30); c->VSSetShaderResources(30, 1, &cf); }
        // (14/11 sk9ema) banderin del corner: la tela simulada (pes_flag) en t111 de sus dos VS; sin tela (opcion apagada) no se enlaza nada
        // y el reemplazo hace lo del juego
        if (ID3D11ShaderResourceView* bf = BanderinSRVFor(vs->hash)) { Remember(c, d, false, true, 111); c->VSSetShaderResources(111, 1, &bf); }
        if (vs->hash == 0x1c02a92ab4ae3362ULL || vs->hash == 0xc6ef0c7519ec95a5ULL) if (ID3D11ShaderResourceView* nv = TorsoNeedSRV()) { Remember(c, d, false, true, 124); c->VSSetShaderResources(124, 1, &nv); }
        if (arm && vs->hash == 0x1c02a92ab4ae3362ULL) {   // (02/11) grupos musculares del brazo
            if (ID3D11ShaderResourceView* an = ArmAnatTexture(0)) { Remember(c, d, true, true, 26); c->PSSetShaderResources(26, 1, &an); }
            if (ID3D11ShaderResourceView* ac = ArmAnatTexture(1)) { Remember(c, d, true, true, 30); c->PSSetShaderResources(30, 1, &ac); }
            if (ID3D11ShaderResourceView* ag = ArmAnatTexture(2)) { Remember(c, d, true, true, 36); c->PSSetShaderResources(36, 1, &ag); }   // (02/11 b) grupos
        }
        // (02/11) venas por esfuerzo: la tabla de esfuerzo (musculo.cpp) en t123 del VS de la piel, en los dibujos del brazo
        // (24/12 vcc50i, Agustin: "no veo que los musculos tengan movimiento inercia, o se agranden"; "hay que acomodar las sombras en
        // la pierna nueva") la PIERNA nunca la recibia (kLimbs la marca arm = false): PesLimbEffort, PesLegActDll, PesLegSpring y los
        // 16 musculos (PesLeg16Row) daban "sin tabla" y w879 no cambiaba nada. Ahora va tambien en la pierna, en SU SOMBRA (c6ef: la
        // misma forma que la pasada principal, si no la pierna queda dentro o fuera de su propia sombra) y en los calentadores (VS
        // 1c9bde0e, datos tipo 6). Sin tabla o con y880 = 0 se enlaza VACIO (nada viejo): es el comportamiento de antes.
        if (hv && !hand && (vs->hash == 0x1c02a92ab4ae3362ULL || vs->hash == 0xc6ef0c7519ec95a5ULL || vs->hash == 0x1c9bde0e3060b6e0ULL)) {
            const bool legOn = kParamCount > 880 && g_cfg.live[880][1] > 0.5f;
            ID3D11ShaderResourceView* ev = (arm || legOn) ? MuscleEffortSRV() : nullptr;
            Remember(c, d, false, true, 123); c->VSSetShaderResources(123, 1, &ev);
        }
        // (26/10, v12.7) venas: textura en t29 del PS de la piel para los brazos y las manos (no en la sombra)
        if ((hand || arm) && vs->hash == 0x1c02a92ab4ae3362ULL) if (ID3D11ShaderResourceView* vt = VeinTexture()) { Remember(c, d, true, true, 29); c->PSSetShaderResources(29, 1, &vt); }
        // (19/12 vcc50i, Agustin: "tension con venas normales") venas de la pierna nueva: su textura en t29 del PS (solo dibujos de pierna)
        if (hv && !hand && !arm && vs->hash == 0x1c02a92ab4ae3362ULL) if (ID3D11ShaderResourceView* vl = VeinTextureLeg()) { Remember(c, d, true, true, 29); c->PSSetShaderResources(29, 1, &vl); }
        // (06/12 azl302) microdetalle de brazos y manos (pes_limb_micro.hlsli): dorso, palma y mascara del atlas de Konami en t51..t53
        // del PS de la piel, solo en esos dibujos (sin las tres texturas no se enlaza nada y el PS no lo usa)
        if ((hand || arm) && vs->hash == 0x1c02a92ab4ae3362ULL) {
            ID3D11ShaderResourceView* lm[3] = { FileTextureAny("file:textures\\pes_limb_micro_d.dds"), FileTextureAny("file:textures\\pes_limb_micro_v.dds"),
                                                FileTextureAny("file:textures\\pes_limb_micro_m.dds") };
            if (lm[0] && lm[1] && lm[2]) { Remember(c, d, true, true, 51); Remember(c, d, true, true, 52); Remember(c, d, true, true, 53); c->PSSetShaderResources(51, 3, lm); }
        }
        // (27/10) brazos, manos y muslos de TorsoBody para las caras reales: ArmsTextureFor al principio de BeforeDraw
        // (26/10) variantes robusto / atletico de TorsoBody (manos.cpp + pes_variants.hlsli): datos por vertice del torso y de los
        // brazos en t127 del VS (piel y sombras); en el torso, los mapas del PS de la piel en t16 / t17 / t18
        bool vTorso = false;
        if (ID3D11ShaderResourceView* vd = VariantDataFor(vs->hash, t_drawVerts, &vTorso)) {
            Remember(c, d, false, true, 127); c->VSSetShaderResources(127, 1, &vd);
            ID3D11ShaderResourceView* vm[3] = {};
            if (vTorso && vs->hash == 0x1c02a92ab4ae3362ULL && VariantTextures(vm)) {
                Remember(c, d, true, true, 16); Remember(c, d, true, true, 17); Remember(c, d, true, true, 18);
                c->PSSetShaderResources(16, 3, vm);
            }
        }
        // (26/10) columna marcada: en todos los torsos (aunque no haya variantes en uso)
        if (ID3D11ShaderResourceView* sp = SpineTextureFor(vs->hash, t_drawVerts)) { Remember(c, d, true, true, 19); c->PSSetShaderResources(19, 1, &sp); }
        // (26/10 b) base esculpida: la correccion del normal map del torso (t20)
        if (ID3D11ShaderResourceView* bt = BaseTextureFor(vs->hash, t_drawVerts)) { Remember(c, d, true, true, 20); c->PSSetShaderResources(20, 1, &bt); }
        {   // (26/10 b) piel real: zonas del torso (t21 brillo / rugosidad, t24 translucidez / rubor)
            ID3D11ShaderResourceView* sk[2] = {};
            if (SkinTexturesFor(vs->hash, t_drawVerts, sk)) { Remember(c, d, true, true, 21); Remember(c, d, true, true, 24); c->PSSetShaderResources(21, 1, &sk[0]); c->PSSetShaderResources(24, 1, &sk[1]); }
        }
        // (26/10 c) pelvis sin short (SinCamiseta, tecla 4): albedo propio en t23 (su presencia le dice al PS que es la pelvis)
        if (ID3D11ShaderResourceView* pa = PelvisAlbedoFor(vs->hash, t_drawVerts)) {
            Remember(c, d, true, true, 23); c->PSSetShaderResources(23, 1, &pa);
            ID3D11ShaderResourceView* pd[2] = {};   // (26/10 d) y su detalle de piel real (t34 normal, t35 albedo)
            if (PelvisDetailFor(vs->hash, t_drawVerts, pd)) { Remember(c, d, true, true, 34); Remember(c, d, true, true, 35); c->PSSetShaderResources(34, 2, pd); }
        }
        {   // (26/10 d) tope del relieve: inclinacion de la malla de cada version (t31 base, t32 atletico, t33 robusto)
            ID3D11ShaderResourceView* tl[3] = {};
            if (TiltTexturesFor(vs->hash, t_drawVerts, tl)) { Remember(c, d, true, true, 31); Remember(c, d, true, true, 32); Remember(c, d, true, true, 33); c->PSSetShaderResources(31, 3, tl); }
        }
    }
    // 19/10: la boca (63fab7) hereda el b11 (tipo de pelo + semilla de la cara) de la ultima cara dibujada en este contexto:
    // variacion de dientes/encias por jugador
    if (ps && ps->hash == 0x63fab7735eee149cULL && ps->repl && s.lastHairCB) { Remember(c, d, true, false, 11); c->PSSetConstantBuffers(11, 1, &s.lastHairCB); }
    // (27/10 c) sombra de la cabeza: el atlas propio (t30) a los 7 shaders del sol reemplazados
    // (19/12 kwjiz1) puente DX12: sombra del sol con trazado de rayos (t64 de las pasadas del sol; neutra si no hubo trazado)
    if (ps && ps->repl && !g_cfg.bypass && (ps->hash == 0xa748f426e9b978ccULL || ps->hash == 0xb8a29991599380d3ULL || ps->hash == 0xd51409f5f8d54cbdULL || ps->hash == 0xde643fcb8d6a6beaULL || ps->hash == 0xe9c13241d7bc9625ULL))
        if (ID3D11ShaderResourceView* rv = RtShadowBeforeSun(c)) { Remember(c, d, true, true, 64); c->PSSetShaderResources(64, 1, &rv); }
    if (ps && ps->repl) { int si = SunPassIndex(ps->hash); if (si >= 0 && si != 7) if (ID3D11ShaderResourceView* hs = HeadShadowSRV()) { Remember(c, d, true, true, 30); c->PSSetShaderResources(30, 1, &hs);
        if (ID3D11ShaderResourceView* dm = HeadDomSRV()) { Remember(c, d, true, true, 60); c->PSSetShaderResources(60, 1, &dm); }   // (13/12) + mapa de opacidad de las cejas (t60)
        if (ID3D11ShaderResourceView* hm = HeadHairDomSRV()) { Remember(c, d, true, true, 63); c->PSSetShaderResources(63, 1, &hm); } } }   // (15/12 q6o44g) + mapa de opacidad de 4 capas del pelo (t63)
    // (12/11 23:45) w447 sombra real en las puntas: el RT2 de las pasadas del sol (el log comprueba que es el t14 de la composicion que se copia)
    // y, en la base de la cancha (5e92 / c956), la copia de esa sombra del cuadro anterior en t48 (la copa del suelo en la sombra, PESSunVisGate)
    if (ps) { const int sp = SunPassIndex(ps->hash); if (sp >= 0) GrassSunVisNoteSunPass(c, sp == 1 || sp == 4 || sp == 8); }   // (02/01) solo b8a2, e9c1 y 7dbb traen la sombra del estadio en t4: en las otras es otra textura
    if (ps && ps->repl && (ps->hash == 0x5e92f2343848915aULL || ps->hash == 0xc9564b9b155f0a49ULL)) if (ID3D11ShaderResourceView* sv = GrassSunVisSRV(c)) { Remember(c, d, true, true, 48); c->PSSetShaderResources(48, 1, &sv); sv->Release(); }
    // (09/12 wn91iz) w447 v2: la misma base lee la sombra del sol EN EL MUNDO (b10 = camara y matrices del sol del ultimo cuadro, t37 cascadas,
    // t38 sombra precalculada del estadio, t39 su mascara); sin eso queda la copia de pantalla de t48 (como antes)
    if (ps && ps->repl && (ps->hash == 0x5e92f2343848915aULL || ps->hash == 0xc9564b9b155f0a49ULL)) { ID3D11Buffer* swCb = nullptr; ID3D11ShaderResourceView* swV[3] = {};
        if (GrassSunWorldForBase(c, &swCb, swV)) { Remember(c, d, true, false, 10); c->PSSetConstantBuffers(10, 1, &swCb);
            for (int i_ = 0; i_ < 3; i_++) { Remember(c, d, true, true, 37 + i_); c->PSSetShaderResources(37 + i_, 1, &swV[i_]); }
            EstadioBindPS(c); swCb->Release(); for (auto* x_ : swV) if (x_) x_->Release(); } }
    // (04/11 boca) d0e9 / 7dbbc: mascara del interior de la boca en t43 (donde hay boca, la contraluz de antes)
    if (ps && ps->repl && (ps->hash == 0xd0e9d81c09b3da66ULL || ps->hash == 0x7dbbc922c9ae74c5ULL || ps->hash == 0x619b86cb5691cdceULL
        /* (10/11) focos: la sombra fina sobre la cara no entra en la boca */ || ps->hash == 0x142c18270479a113ULL || ps->hash == 0x68d58aa84c0256f5ULL || ps->hash == 0x9ce9d8463800b399ULL || ps->hash == 0xc33576f12dd818bfULL || ps->hash == 0xd5037e255559ea13ULL
        /* (12/12 tc7k1c) las 5 pasadas del sol: la luz que cruza la piel medida en el modelo (pes_skintsm) no entra en la boca */ || ps->hash == 0xa748f426e9b978ccULL || ps->hash == 0xb8a29991599380d3ULL || ps->hash == 0xd51409f5f8d54cbdULL || ps->hash == 0xde643fcb8d6a6beaULL || ps->hash == 0xe9c13241d7bc9625ULL)) if (ID3D11ShaderResourceView* mm = MouthMaskSRV())   /* (09/11 hilo boca) + 619b: sombra del volumen de la boca */ { Remember(c, d, true, true, 43); c->PSSetShaderResources(43, 1, &mm); }
    // 20/10: desgaste de la cancha en vivo: la posicion de cada jugador sale del dibujo de su short / medias (b5 del VS)
    if (ps && ps->hash == 0x55297925e0c66085ULL) PitchWearNotePlayer(c);
    // (2/11) botines / pelota (aadffecf): anotar la traslacion para reconocer la pelota; en el dibujo de la pelota, b12 = manchas (fila 177)
    if (ps && ps->hash == 0xaadffecf2090e4f1ULL && ps->repl) if (ID3D11Buffer* bb = PitchBallDrawNote(c, t_drawVerts)) { Remember(c, d, true, false, 12); c->PSSetConstantBuffers(12, 1, &bb); }
    // (11/11 4wp0pj) para el segundo paso de los botines sucios (grumos con malla por teselacion, como la piel del cuerpo): que VS, topologia y
    // tipo de dibujo usan los botines. Se anotan los primeros 6 pares distintos (VS, vertices), una sola vez por sesion
    if (ps && ps->hash == 0xaadffecf2090e4f1ULL) { static std::mutex s_bmx; static std::vector<uint64_t> s_bseen; uint64_t k = (vs ? vs->hash : 0) ^ ((uint64_t)t_drawVerts << 40);
        std::lock_guard<std::mutex> lk(s_bmx); if (s_bseen.size() < 6 && std::find(s_bseen.begin(), s_bseen.end(), k) == s_bseen.end()) { s_bseen.push_back(k);
            D3D11_PRIMITIVE_TOPOLOGY tp; c->IAGetPrimitiveTopology(&tp);
            Log("botines (diag teselacion): VS %016llx (reemplazado %s) vertices %u tipo de dibujo %d topologia %d", (unsigned long long)(vs ? vs->hash : 0), vs && vs->repl ? "si" : "no", t_drawVerts, t_drawKind, (int)tp); } }
    // (15/12 tc7k1c, Agustin: "quiero que el sss se aplique a las partes del cuerpo") SSS EN LA TEXTURA DEL CUERPO (skintex.cpp): en la piel
    // del cuerpo (VS 1c02a92a + PS aa7d1833) b8 = lugar de esta parte en el atlas de los cuerpos (o "sin cuadro"), t48 / t49 = luz difundida /
    // sin difundir; y se anota el dibujo para repetirlo desplegado en su UV (cuerpos con cuadro) y para medir la distancia del cuerpo.
    // Con cualquier otro VS el PS aa7d recibe "sin cuadro" en b8 (nunca un b8 viejo del juego)
    if (ps && ps->hash == 0xaa7d1833f6a11481ULL && ps->repl && !g_cfg.bypass) {
        ID3D11Buffer* bcb = nullptr; ID3D11ShaderResourceView* bb = nullptr; ID3D11ShaderResourceView* be = nullptr; ID3D11ShaderResourceView* bl = nullptr; int bsl = -1;
        if (vs && vs->hash == 0x1c02a92ab4ae3362ULL && vs->repl && t_drawKind == 1) { bsl = BodyTexPick(c, t_drawVerts, &bcb, &bb, &be, &bl); DbgCnt(kDcBodyDraw); if (bsl >= 0) DbgCnt(kDcBodyDrawTex); }
        else bcb = BodyTexNoneCB();
        if (bcb) { Remember(c, d, true, false, 8); c->PSSetConstantBuffers(8, 1, &bcb); }
        if (bsl >= 0) { Remember(c, d, true, true, 48); c->PSSetShaderResources(48, 1, &bb); Remember(c, d, true, true, 49); c->PSSetShaderResources(49, 1, &be);
            Remember(c, d, true, true, 47); c->PSSetShaderResources(47, 1, &bl); Remember(c, d, true, false, 10); BodyTexBones(c, true); d.btPart = bsl; }   // (23/12) lista de cuerpos y huesos de este dibujo
        if (bsl >= 0) { d.btCnt = t_drawVerts; d.btStart = t_drawStart; d.btBase = t_drawBase; }
        if (bsl >= 0 || BodyTexPartOf(t_drawVerts) >= 0) if ((g_dbgTexReq.load(std::memory_order_relaxed) & 2) && vs && vs->hash == 0x1c02a92ab4ae3362ULL && (g_dbgTexReq.fetch_and(~2) & 2)) DbgTexNote(c, 1, t_drawVerts, ps ? ps->hash : 0, vs->hash);
        // (15/12 tc7k1c, Agustin: "estos sss tienen mapa para el grosor de la piel?") brazos y manos: grosor, curvatura y cavidad horneados
        // (textures\\pes_body_thick_arm.dds) al buffer de grosor de la piel (t62), como la cara (skinthk.cpp)
        if (vs && vs->hash == 0x1c02a92ab4ae3362ULL && vs->repl && t_drawKind == 1 && SkinThkOn() && BodyTexPartOf(t_drawVerts) == 0) {
            d.skinThk = true; d.skinThkC = true; d.skinThkB = false; d.kCnt = t_drawVerts; d.kStart = t_drawStart; d.kBase = t_drawBase; }
    }
    // (04/11 g, Agustin: "teselacion a las manos, brazos y piernas") piel del cuerpo (VS 1c02a92a + PS aa7d1833 reemplazado, DrawIndexed):
    // expr.cpp lee la malla una vez (solo pesos de borde) y facetess.cpp pone el HS / DS del cuerpo; b12 = vertices / primer indice
    // de la malla, t119 = pesos de borde (los lee el VS para TEXCOORD12). Fila 364 (361 / 362 expresiones, 363 piel).
    if (vs && vs->hash == 0x1c02a92ab4ae3362ULL && ps && ps->hash == 0xaa7d1833f6a11481ULL && ps->repl && t_drawKind == 1 && g_cfg.live[364][0] > 0.5f) {
        ID3D11ShaderResourceView* seam = nullptr;
        if (ID3D11Buffer* b = ExprBufferForDraw(c, t_drawVerts, t_drawStart, t_drawBase, nullptr, nullptr, nullptr, nullptr, &seam, true)) {
            if (seam) {
                ID3D11ShaderResourceView* prm = nullptr; c->VSGetShaderResources(120, 1, &prm);
                if (prm) {
                    if (FaceTessBegin(c, vs->hash, seam, prm, d.tess)) {
                        Remember(c, d, false, false, 12); c->VSSetConstantBuffers(12, 1, &b);
                        Remember(c, d, false, true, 119); c->VSSetShaderResources(119, 1, &seam);
                    }
                    prm->Release();
                }
            }
        }
    }
    // (27/10 c) hay camisetas en escena (PS de la camiseta 7e64 / a41e / c7ae): el torso se mete bajo la tela (fila 320, z la pone
    // la DLL en Present); sin camiseta (menu Apariencia / Fisico, tecla 4 de Sider) el torso queda entero, sin escalon en la costura
    // (07/11) Agustin: de lejos el torso atraviesa la camiseta. El catalogo tiene otras 3 variantes del G-buffer del kit con las
    // mismas texturas (patron + marking / badge) pero sin SV_IsFrontFace (no se dibujaron en la captura del menu): candidatas a la
    // camiseta de lejos / del arbitro. Sin ellas el personaje no entra en la lista y su torso queda entero (sin x320).
    if (const int sk = ps ? ShirtPSKind(ps->hash) : -1; sk >= 0 && KitDrawIsShirt(c, t_drawVerts, t_drawBase)) {   // (16/11) el short y las medias no cuentan
        g_shirtSeen.store(true, std::memory_order_relaxed);
        if (sk >= 8) ShirtPSNoteNew(ps->hash, t_drawVerts);
        TorsoShirtNote(c, (sk & 3) | ((t_drawVerts == 7284 || t_drawVerts == 6006 || t_drawVerts == 7512 || t_drawVerts == 5550) ? 4 : 0) | (int)((t_drawVerts & 0x7fffffu) << 8));   // (16/11) + indices del dibujo en los bits altos (registro)   // (01/11) +4 = camiseta ajustada (indices de [shirt_tight] detect de cloth.ini)   // (31/10 b) camiseta por jugador
    }
    // (23/12 vcc50i) la manga larga del arquero (y la camiseta interior larga) es la pieza de fabrica inner / inner_cap / inner_glove
    // (9990 / 9714 / 8640 indices), que se dibuja con otro PS y no pasa por ShirtPSKind: Agustin, con el Dibu, "se ven los brazos
    // nada mas". Aca solo se MARCA (+16: no crea entrada en la lista) al personaje que ya esta en la lista por su camiseta: su
    // brazo no se dibuja (fila 879). Con la interior oculta (x323) no cuenta.
    if (!d.skip && (t_drawVerts == 9990 || t_drawVerts == 9714 || t_drawVerts == 8640) && kParamCount > 879 && g_cfg.live[879][0] > 0.5f && g_cfg.live[323][0] < 0.5f) {
        // sin exigir VS ni PS: los datos salen de b2 / b5; una pasada de sombra da otro origen y no coincide con ninguna entrada
        static std::atomic<int> n{0};
        if (n.fetch_add(1) < 20) Log("manga interior (fila 879): %u indices, vs %016llx ps %016llx", t_drawVerts, (unsigned long long)(vs ? vs->hash : 0), (unsigned long long)(ps ? ps->hash : 0));
        TorsoShirtNote(c, 16 | (int)((t_drawVerts & 0x7fffffu) << 8));
    }
    // (17/11 07:08) grilla del piso del Motor en t49 de la composicion: el shader la mezcla donde el z buffer esta vacio (motorgrid.cpp)
    if (ps && (ps->hash == 0x619b86cb5691cdceULL || ps->hash == 0xf807e74d5b900a15ULL) && ps->repl)
        if (ID3D11ShaderResourceView* gv = MotorGridCompSRV()) { Remember(c, d, true, true, 49); c->PSSetShaderResources(49, 1, &gv); gv->Release(); }
    // 19/10: SSS separable en pantalla antes de la composicion: la irradiancia (t9) llega ya difundida sobre la piel
    if (ps && (ps->hash == 0x619b86cb5691cdceULL || ps->hash == 0xf807e74d5b900a15ULL) && ps->repl) {
        int gz_ = GpuZoneBegin(c, kGzSSSS); DbgCnt(kDcComp); ID3D11ShaderResourceView* v0_ = SSSSBeforeComposition(c); GpuZoneEnd(c, gz_); if (v0_) DbgCnt(kDcSsss);
        if (ID3D11ShaderResourceView* v = v0_) { Remember(c, d, true, true, 9); c->PSSetShaderResources(9, 1, &v);
            if (ID3D11ShaderResourceView* sp = SSSSSpecSRV()) { Remember(c, d, true, true, 10); c->PSSetShaderResources(10, 1, &sp); } }   // (27/10 b) brillo con la luz de prueba del editor
    }
    // (23/11 ru34vc h) 540: el cielo dibujado (domo 9adf) recibe el panorama del cielo fisico en t28 (el mismo de la luz)
    if (ps && ps->hash == 0x9adf9d4673d24359ULL && ps->repl) if (ID3D11ShaderResourceView* ev = SkyEnvSRV()) { Remember(c, d, true, true, 28); c->PSSetShaderResources(28, 1, &ev); }
    // 20/10: GTAO (HBAO actual) para la luz global y la composicion: t27 (se calcula una vez por cuadro)
    // (08/11 b) tambien la composicion del editor (f807): ahi no habia GTAO y la oclusion de corto alcance de la boca no se veia
    if (ps && (ps->hash == 0x619b86cb5691cdceULL || ps->hash == 0xfda6da09737592b1ULL || ps->hash == 0xf807e74d5b900a15ULL) && ps->repl) {
        int gz_ = GpuZoneBegin(c, kGzGTAO); ID3D11ShaderResourceView* v = GTAOBeforeComposition(c, s_presentNo.load()); GpuZoneEnd(c, gz_); if (v) DbgCnt(kDcGtao);
        if (!v) v = GTAONeutralSRV();   // (01/01) siempre: al apagar x132 en caliente la placa lo sigue viendo prendido un cuadro y leia 0 (luz de ambiente negra)
          // (24/10 g) escena sin GTAO (editor): sin oclusion, no 0
        if (v) { Remember(c, d, true, true, 27); c->PSSetShaderResources(27, 1, &v); }
        // (23/11 ru34vc) 534: visibilidad del cielo de lejos (gtao.cpp) en t50 de la composicion y la luz global (neutra si no corrio)
        if (ps->hash != 0xf807e74d5b900a15ULL) if (ID3D11ShaderResourceView* fv = SkyVisSRV(s_presentNo.load())) { Remember(c, d, true, true, 50); c->PSSetShaderResources(50, 1, &fv); }
    }
    // 21/10: SSGI temporal para la composicion: t26 (media resolucion, acumulado en el tiempo)
    // (08/11 0qtsss, Agustin: "el ssgi en el modo editar deberia cargar por completo") tambien la composicion del editor (f807) con x411
    if (ps && ps->hash == 0xf807e74d5b900a15ULL) EditorBgNoteComposition();   // (08/11 qk2yxa) el visor del editor esta en pantalla (fondo x424)
    const bool ssgiEd_ = ps && ps->hash == 0xf807e74d5b900a15ULL && g_cfg.live[411][0] > 0.5f;
    // REGLA FIJA de la boca: la composicion del editor recibe la mascara del interior de la boca (t43) y ahi deja todo como antes
    if (ssgiEd_ && ps->repl) if (ID3D11ShaderResourceView* mm = MouthMaskSRV()) { Remember(c, d, true, true, 43); c->PSSetShaderResources(43, 1, &mm); }
    if (ps && (ps->hash == 0x619b86cb5691cdceULL || ssgiEd_) && ps->repl) {
        int gz_ = GpuZoneBegin(c, kGzSSGI); ID3D11ShaderResourceView* v0_ = SSGIBeforeComposition(c, s_presentNo.load(), ssgiEd_); GpuZoneEnd(c, gz_); if (v0_) DbgCnt(kDcSsgi);
        if (ID3D11ShaderResourceView* v = v0_) { Remember(c, d, true, true, 26); c->PSSetShaderResources(26, 1, &v); }
    }
    // (27/10) 323: ocultar la camiseta interior (inner / inner_cap / inner_glove de common_package.fpk: 9990 / 9714 / 8640 indices,
    // y el cuello alto highneck: 960). El modulo SinCamiseta no las puede tapar (vienen dentro del fpk que el juego carga una vez):
    // pegadas a la piel, asoman con el color de la camiseta interior del equipo (blanco en el editor, rosa en un partido) en la linea
    // de la manga, en la curva del hombro y en la base del cuello, con o sin shaders. 9990 / 9714 / 8640 no los usa ninguna malla
    // de la piel; 960 es comun (utileria), asi que solo se oculta con el mismo VS que ya dibujo una de las otras tres.
    if (g_cfg.live[323][0] > 0.5f && vs && !d.skip) {
        static std::atomic<uint64_t> s_innerVS{0};
        const bool big = t_drawVerts == 9990 || t_drawVerts == 9714 || t_drawVerts == 8640;
        if (big) s_innerVS.store(vs->hash, std::memory_order_relaxed);
        if (big || (t_drawVerts == 960 && vs->hash == s_innerVS.load(std::memory_order_relaxed))) {
            d.skip = true;
            if (g_cfg.live[323][3] > 0.5f) { static std::atomic<int> n{0}; if (n.fetch_add(1) < 40) Log("camiseta interior oculta: %u indices, vs %016llx ps %016llx", t_drawVerts, (unsigned long long)vs->hash, (unsigned long long)(ps ? ps->hash : 0)); }
        }
    }
    if (GrassSkipGameDraw()) d.skip = true;   // (2/11) x178: pasto propio del juego apagado con el mod emitiendo
    // 19/10: capas editadas desde el inspector (PES21FX_capas.ini): textura por slot u "ocultar" el dibujo
    g_drawOrder++;
    if (ps && g_layersAny.load()) { LayerOv ov;
        if (InspectShouldSkip(ps->hash, t_drawVerts)) { d.skip = true; g_layerSkips++; }
        if (ID3D11PixelShader* hp = InspectHighlightPS(ps->hash)) { if (!d.restorePS) c->PSGetShader(&d.restorePS, nullptr, nullptr); c->PSSetShader(hp, nullptr, 0); g_layerSkips++; }
        if (InspectLayerFor(ps->hash, ov)) {
            for (auto& kv : ov.slot) {
                ID3D11ShaderResourceView* v = (kv.second == "none") ? nullptr : FileTexture(kv.second);
                if (kv.second == "none" || v) { Remember(c, d, true, true, kv.first); c->PSSetShaderResources(kv.first, 1, &v); }
            }
        } }
    // (27/10) cuello de las caras reales (brazos.cpp + pes_collar.hlsli): torso_N de TorsoBody en t29 de los PS de la cara
    if (ps && (ps->hash == 0x5ce3ed8702271bc1ULL || ps->hash == 0xce188ae110354aeaULL))
        if (ID3D11ShaderResourceView* tt = ArmsTorsoTextureForFace()) { Remember(c, d, true, true, 29); c->PSSetShaderResources(29, 1, &tt); }
    if (ps && ps->hash == 0x5ce3ed8702271bc1ULL) {
        ID3D11ShaderResourceView* chk[4] = {}; c->PSGetShaderResources(23, 4, chk);
        if (chk[0]) g_stFaceT23++; if (chk[3]) g_stFaceT26++;
        // 19/10: una vez cada 10 s, describir lo que hay en t23..t26 (es nuestra textura generada o es otra cosa?)
        static double nextDesc = 0; double tn = Now();
        if (tn > nextDesc) { nextDesc = tn + 10.0;
            char line[512]; int n = snprintf(line, sizeof(line), "cara: t23..t26 en el dibujo:");
            for (int i = 0; i < 4 && n < 480; i++) {
                if (!chk[i]) { n += snprintf(line + n, sizeof(line) - n, " [t%d vacio]", 23 + i); continue; }
                ID3D11Resource* res = nullptr; chk[i]->GetResource(&res);
                D3D11_RESOURCE_DIMENSION dim = D3D11_RESOURCE_DIMENSION_UNKNOWN; if (res) res->GetType(&dim);
                if (res && dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) { D3D11_TEXTURE2D_DESC td; ((ID3D11Texture2D*)res)->GetDesc(&td);
                    D3D11_SHADER_RESOURCE_VIEW_DESC vd; chk[i]->GetDesc(&vd);
                    n += snprintf(line + n, sizeof(line) - n, " [t%d %ux%u fmt %d mips %u bind %u misc %u vista mip %u/%u]", 23 + i, td.Width, td.Height, (int)td.Format, td.MipLevels, td.BindFlags, td.MiscFlags, vd.Texture2D.MostDetailedMip, vd.Texture2D.MipLevels); }
                else n += snprintf(line + n, sizeof(line) - n, " [t%d dim %d]", 23 + i, (int)dim);
                if (res) res->Release();
            }
            Log("%s", line);
        }
        for (auto* v : chk) if (v) v->Release();
    }
    // (03/12 55gg2s) pestanas 3D (lash3d.cpp, fila 562): la tira de pestanas lleva su marca en b13 del VS (curva + capas)
    if (t_drawKind == 1 && vs && ps && !g_cfg.bypass && Lash3DIsLash(vs->hash, ps->hash) && Lash3DOn()) {
        Remember(c, d, false, false, 13);
        if (Lash3DBefore(c)) { d.lash3d = true; d.lCnt = t_drawVerts; d.lStart = t_drawStart; d.lBase = t_drawBase; }
    }
    // (04/11 i) pestanas con hebras: la tira de pestanas (VS 66917213 / PS f0d74b9c) se repite con el GS de pestanas al terminar
    if (t_drawKind == 1 && vs && ps && !g_cfg.bypass && !d.brow.browVS && LashWanted(c, vs->hash, ps->hash)) {
        d.brow = FaceGenExtra(); d.brow.browVS = vs->hash; d.brow.browCount = t_drawVerts; d.brow.browStart = t_drawStart; d.brow.browBase = t_drawBase;
        // (06/12 55gg2s) hebras 3D (w562 = 2): la tira plana del juego se dibuja con un PS que descarta (las hebras salen del mismo dibujo
        // repetido despues, con el PS de la tira ya devuelto por restorePS). (07/12) w562 = 3: prueba, la tira original tambien se ve
        // (08/12 esonaq, Agustin: "por ahora las pestanas no se ven") ocultarla entera dejaba sin pestanas todo ojo de menos de ~12 px (las
        // hebras no salen ahi): ahora el GS de lejos (lash3d.cpp) la deja pasar salvo donde van las hebras; el PS que descarta queda
        // solo si ese GS no compilo
        if (Lash3DHair() && g_cfg.live[562][3] < 2.5f) { if (Lash3DPassBegin(c)) d.lashPass = true;
            else if (!d.restorePS) if (ID3D11PixelShader* hp = Lash3DHidePS()) { c->PSGetShader(&d.restorePS, nullptr, nullptr); c->PSSetShader(hp, nullptr, 0); } }
    }
    RingFaceBind(c, d.ring);   // (24/10 e) medicion del color de la cara: u7 (despues de las cejas en u5 / u6)
    GpuShaderProfBack(c, ps, vs, s.sp);   // (31/12 tc7k1c) perfil por shader: lo que sigue ya es el dibujo real, no los efectos del mod de arriba
    return d.n > 0;
}
#define FX_DRAW(verts, kind, inst, call) if (g_catalogHook) { CtxState& cs_ = Ctx(c); CatalogDraw(c, cs_.vs, cs_.ps, verts, kind, inst); } t_drawVerts = (UINT)(verts); t_drawKind = (kind); DrawScope ds; bool r = BeforeDraw(c, ds); \
    if ((kind) == 1 && g_lodAny) { if (!t_lodNoted && !ds.lod.count) { CtxState& cl_ = Ctx(c); LodNoteAnyDraw(c, cl_.vs ? cl_.vs->hash : 0, cl_.ps ? cl_.ps->hash : 0, verts, t_drawStart, t_drawBase, &ds.lod); } t_lodNoted = false; } \
    if ((kind) == 1 && !ds.lod.count && g_caraMallaAny.load(std::memory_order_relaxed) && CaraMallaAnyDraw(c, verts, t_drawStart, t_drawBase, &ds.lod)) ds.hdMesh = true; \
    if ((kind) == 1 && t_grassSub.count) { if (!ds.lod.count) ds.lod = t_grassSub; else t_grassSub.Release(); t_grassSub = LodIA(); } \
    if ((kind) == 1 && !ds.skip && !ds.lod.count && HairLodOn()) { \
        if (ds.hairTan ? HairLodSkip(c, ds.hCnt, ds.hStart) : HairLodSkipShadow(c, verts, t_drawStart)) ds.skip = true;   /* (22/12 q6o44g) pelo de hebras: de lejos van menos pelos */ \
        else if (ds.hairTan) { const bool own_ = HairOwnArm(c, ds.hCnt, ds.hStart, ds.hBase, ds.hairShell); if (own_ || HairLodTanda(ds.hCnt) >= 0) { Remember(c, ds, false, false, 12); Remember(c, ds, true, false, 12); ID3D11Buffer* hof_ = HairOwnFlagCB(own_); c->VSSetConstantBuffers(12, 1, &hof_); c->PSSetConstantBuffers(12, 1, &hof_); r = true; } } } /* (20/12 q6o44g) pasada propia del pelo: solo el dibujo guardado para repetir lleva la marca b12 (sin parte fina en el G-buffer) */ \
    if (!ds.skip) { ID3D11Query* oq_ = t_invIdx >= 0 ? DbgInvQBegin(c) : nullptr; const uint64_t pc0_ = g_perfOn.load(std::memory_order_relaxed) ? __rdtsc() : 0; void* cq_ = nullptr; if (g_cuadroWant.load(std::memory_order_relaxed) == 1 && !ds.lod.count) { CtxState& cu_ = Ctx(c); if ((kind) == 1) CuadroArgs(t_drawStart, t_drawBase, 0); cq_ = CuadroPre(c, cu_.vs, cu_.ps, kind, verts, inst); } /* (25/12 tc7k1c) grabador de dibujos */ call; if (cq_) CuadroPost(c, cq_); if (oq_) c->End(oq_); if (pc0_) t_perfCall += __rdtsc() - pc0_; } if (ds.wire) MotorWireEnd(c, ds.wireRS); if (ds.restorePS) { c->PSSetShader(ds.restorePS, nullptr, 0); ds.restorePS->Release(); } if (ds.lashPass) Lash3DPassEnd(c); if (ds.glass.on) GlassAfterDraw(c, ds.glass); if (ds.ring.on) RingAfterDraw(c, ds.ring); \
    if (ds.ring.overlay && !ds.skip) { RingOverlayBegin(c, ds.ring); call; RingOverlayEnd(c, ds.ring); } \
    { CtxState& cm_ = Ctx(c); if (cm_.ps && (cm_.ps->hash == 0x619b86cb5691cdceULL || cm_.ps->hash == 0xf807e74d5b900a15ULL)) { if (cm_.ps->hash == 0x619b86cb5691cdceULL && !ds.skip) GrassSunVisAfterComposition(c); /* (12/11 23:45) w447: copia de t14 para las hojas */ if (!ds.skip) HairFwdAfterComposition(c); if (!ds.skip) HairOwnReplay<V>(c, cm_.ps->hash == 0xf807e74d5b900a15ULL); if (g_meterHook) { int gz_ = GpuZoneBegin(c, kGzLightMeter); LightMeterAfterComposition(c); GpuZoneEnd(c, gz_); } } } \
    if (g_inspectOn) { CtxState& ci_ = Ctx(c); if (InspectBegin(c, ci_.ps, ci_.vs, kind, verts, inst)) { call; InspectEnd(c); } } \
    if (ds.mouth && !ds.skip) MouthMaskReplay<V>(c, ds); \
    if (ds.hairTan && !ds.skip) { HairStrandReplay<V>(c, ds); HairDomReplay<V>(c, ds); if (ds.hairGeo) HairGeoReplay<V>(c, ds); } \
    if (ds.skinThk && !ds.skip) SkinThkReplay<V>(c, ds); \
    if (ds.lash3d && !ds.skip) { Lash3DLayers<V>(c, ds); LashAtlas<V>(c, ds); } \
    if (ds.stSlot >= 0 && !ds.skip) SkinTexDraw<V>(c, ds); \
    if (ds.btPart >= 0 && !ds.skip) BodyTexDraw<V>(c, ds); \
    if (ds.brow.browVS && !ds.skip) BrowStrands<V>(c, ds); if (ds.tess.on && !ds.skip && (kind) == 1) TessAtlas<V>(c, ds); if ((kind) == 1 && !ds.skip) KitAtlas<V>(c, ds); if (ds.tess.on) FaceTessEnd(c, ds.tess); if (r) Restore(c, ds); if (ds.caraPiel.on) CaraPielEnd(c, ds.caraPiel); if (ds.lod.count) ds.lod.Release();
// (26/10 g) antes de cada dibujo que no sea de la base de la cancha: la emision pendiente del pasto del mod (ver GrassBaseFlush)
#define GRASS_FLUSH(c) if (g_grassPendN.load(std::memory_order_relaxed) > 0) { CtxState& cf_ = Ctx(c); GrassBaseFlush(c, 0, cf_.ps ? cf_.ps->hash : 0); }
// (27/10 c) sombra de la cabeza: el mismo dibujo de la pasada de sombras del juego (cascada mas cercana) se repite en el atlas
// propio, una vez por cabeza, con un b2 (g_vsScene) cuya m_projectionView es la caja ortografica de esa cabeza (headshadow.cpp)
// (27/10 d) cualquier tipo de dibujo (el juego puede mandar la sombra con DrawIndexedInstanced); kind para el diagnostico
// (02/11) sombras de jugadores despegadas con sombra_parche 1 en algunos estadios: los que proyectan sombra se dibujan con
// g_vsScene.m_projectionView (b2 del VS, mundo -> cascada) y los que la reciben con m_shadowProjection (vista -> luz). Cada 15 s
// (12 veces) se copia el b2 del primer dibujo de la cascada cercana (viewport arriba a la izquierda) y se anota en el log junto
// a las lineas 'sombra_parche 1:' para comparar las dos matrices en un estadio bueno y uno malo.
static ID3D11Buffer* s_casterStage = nullptr; static UINT s_casterStageSize = 0; static std::atomic<int> s_casterWant{0};
static int s_casterLogN = 0; static double s_casterNext = 0; static uint64_t s_casterVS = 0; static float s_casterVp[2] = {};
// (02/11 c) diagnostico: por que no sale la muestra (f61bed9 en Mestalla: 0 lineas con el shadow map reconocido y la cabeza replicada)
static std::atomic<int> s_cpCalls{0}, s_cpIdle{0}, s_cpVp{0}, s_cpNoCb{0}, s_cpCreateFail{0}, s_cpRace{0}, s_cpCopied{0}; static std::atomic<long> s_cpMapHr{0}; static std::atomic<int> s_cpMapFail{0}; static int s_cpDiagN = 0; static double s_cpDiagT = 0;
static void ShadowCasterProbe(ID3D11DeviceContext* c) {
    s_cpCalls.fetch_add(1, std::memory_order_relaxed);
    if (s_casterWant.load(std::memory_order_relaxed) != 1 || !g_dev.dev) { s_cpIdle.fetch_add(1, std::memory_order_relaxed); return; }   // (02/11 b) tambien en contextos diferidos: la pasada de sombras no va por el inmediato
    D3D11_VIEWPORT vp; UINT n = 1; c->RSGetViewports(&n, &vp);
    if (n < 1 || vp.TopLeftX > 0.5f || vp.TopLeftY > 0.5f) { s_cpVp.fetch_add(1, std::memory_order_relaxed); return; }
    ID3D11Buffer* b = nullptr; c->VSGetConstantBuffers(2, 1, &b); if (!b) { s_cpNoCb.fetch_add(1, std::memory_order_relaxed); return; }
    D3D11_BUFFER_DESC bd; b->GetDesc(&bd);
    if (!s_casterStage || s_casterStageSize != bd.ByteWidth) {
        if (s_casterStage) s_casterStage->Release(); s_casterStage = nullptr;
        D3D11_BUFFER_DESC sd{}; sd.ByteWidth = bd.ByteWidth; sd.Usage = D3D11_USAGE_STAGING; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
        if (FAILED(g_dev.dev->CreateBuffer(&sd, nullptr, &s_casterStage))) { b->Release(); s_casterWant = 0; s_cpCreateFail.fetch_add(1, std::memory_order_relaxed); return; }
        s_casterStageSize = bd.ByteWidth;
    }
    // un solo contexto toma la copia. (03/11) compare_exchange: con exchange(3) un segundo contexto que llegaba tarde pisaba el 2
    // (copia lista) con un 3 y el registro quedaba trabado para siempre en "estado 3, sin pedido" (partido 02/11 22:44)
    { int one = 1; if (!s_casterWant.compare_exchange_strong(one, 3)) { b->Release(); s_cpRace.fetch_add(1, std::memory_order_relaxed); return; } }
    s_cpCopied.fetch_add(1, std::memory_order_relaxed);
    c->CopyResource(s_casterStage, b); b->Release();
    CtxState& cs = Ctx(c); s_casterVS = cs.vs ? cs.vs->hash : 0; s_casterVp[0] = vp.Width; s_casterVp[1] = vp.Height;
    s_casterWant = 2;
}
void ShadowCasterLogPresent() {
    ResourcesLogPresent();
    if (s_casterLogN >= 12 || !g_dev.imm) return;
    int w = s_casterWant.load();
    { double t = Now();   // (02/11 c) diagnostico cada 30 s (10 veces): en que paso se queda la muestra
      // (02/11 d) el tope de 10 se gastaba en el menu (0 dibujos): ahora solo cuentan las lineas con dibujos o con Map fallido,
      // y sin dibujos sale una linea cada 5 minutos (para saber que el registro sigue vivo)
      bool any = s_cpCalls.load() > 0 || s_cpMapFail.load() > 0; static double s_cpIdleT = 0;
      if (s_cpDiagN < 10 && t >= s_cpDiagT && (any || t >= s_cpIdleT)) { s_cpDiagT = t + 30.0; s_cpIdleT = t + 300.0; if (any) s_cpDiagN++;
          Log("sombra jugadores (30 s): estado %d, dibujos en la pasada de sombras %d (sin pedido %d, vista corrida %d, sin b2 %d, no se pudo crear la copia %d, otro contexto %d, copiados %d), Map fallido %d (hr %08lX), muestras %d / 12",
              w, s_cpCalls.exchange(0), s_cpIdle.exchange(0), s_cpVp.exchange(0), s_cpNoCb.exchange(0), s_cpCreateFail.exchange(0), s_cpRace.exchange(0), s_cpCopied.exchange(0), s_cpMapFail.exchange(0), (unsigned long)s_cpMapHr.load(), s_casterLogN); } }
    if (w == 0) { double t = Now(); if (t >= s_casterNext) { s_casterNext = t + 15.0; s_casterWant = 1; } return; }
    if (w != 2 || !s_casterStage) return;
    D3D11_MAPPED_SUBRESOURCE m;
    { HRESULT hr = g_dev.imm->Map(s_casterStage, 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m);
      if (FAILED(hr)) { s_cpMapFail.fetch_add(1, std::memory_order_relaxed); s_cpMapHr.store((long)hr); return; } }   // todavia no ejecuto: se reintenta el proximo segundo
    float f[48] = {}; memcpy(f, m.pData, (std::min)((size_t)s_casterStageSize, sizeof f)); g_dev.imm->Unmap(s_casterStage, 0);
    s_casterWant = 0; s_casterLogN++;
    Log("sombra jugadores: VS %016llX cascada %.0fx%.0f, b2 %u bytes | c0..c3 %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f",
        (unsigned long long)s_casterVS, s_casterVp[0], s_casterVp[1], s_casterStageSize, f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7], f[8], f[9], f[10], f[11], f[12], f[13], f[14], f[15]);
    Log("sombra jugadores: b2 c4..c11 %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f",
        f[16], f[17], f[18], f[19], f[20], f[21], f[22], f[23], f[24], f[25], f[26], f[27], f[28], f[29], f[30], f[31],
        f[32], f[33], f[34], f[35], f[36], f[37], f[38], f[39], f[40], f[41], f[42], f[43], f[44], f[45], f[46], f[47]);
}
// (19/12 kwjiz1, rehecho 22/12 tc7k1c) PUENTE DX12 (rtshadow.cpp, fila 800): el mismo dibujo de la pasada de sombras otra vez, con un GS que devuelve
// cada triangulo (ya animado, con viento y ropa) al mundo con el b2 del juego y deja pasar solo los de las personas elegidas (pes_rt_gs.hlsli). Cada
// 5 cuadros sale tambien el primer triangulo de todos los dibujos, para saber donde esta cada uno. Solo listas de triangulos (las de 3 puntos de
// control van como lista; con HS / DS o un GS puesto no se captura). Se saltea el pelo: tarjetas (PS de sombra 213f9f12, daria sombras de placas) y hebras
static std::mutex s_rtGsMx; static std::unordered_map<uint64_t, int> s_rtLay;   // como sale la posicion de cada VS, por hash (+1 si es nuestro reemplazo)
static int RtShadowLayoutOf(const ShaderEntry* vs) {
    if (!vs) return -1;
    const bool repl = vs->repl && !g_cfg.bypass;
    const uint64_t key = vs->hash ^ (repl ? 0x9e3779b97f4a7c15ULL : 0);
    { std::lock_guard<std::mutex> lk(s_rtGsMx); auto it = s_rtLay.find(key); if (it != s_rtLay.end()) return it->second; }
    int lay = -1;
    if (repl) { if (ID3DBlob* b = CompileFile(vs->hash, "vs", "vs_5_0")) { lay = RtShadowLayout(b->GetBufferPointer(), b->GetBufferSize()); b->Release(); } }
    else if (vs->code && !vs->code->empty()) lay = RtShadowLayout(vs->code->data(), vs->code->size());
    { std::lock_guard<std::mutex> lk(s_rtGsMx); auto it = s_rtLay.find(key); if (it != s_rtLay.end()) return it->second; s_rtLay[key] = lay; }
    Log("rayos: VS de sombra %016llx%s: %s", (unsigned long long)vs->hash, repl ? " (reemplazo)" : "", lay == 0 ? "solo la posicion" : lay == 1 ? "TEXCOORD0 y la posicion" : "sale de otra forma, no se captura");
    return lay;
}
// (22/12) malla de hebras: la que ya paso por el G-buffer, y tambien por su tamano (1024 k + 256 + tanda triangulos). Con el jugador fuera de cuadro sus
// hebras hacen sombra igual y nunca se anotaron: 2.8 millones de triangulos por cuadro entraban como si fueran cuerpo (partido 20:48)
static bool RtStrandMesh(ID3D11DeviceContext* c, UINT cnt, UINT start) {
    return HeadStrandKnown(c, cnt, start) || (cnt >= 15000 && HairLodTanda(cnt) >= 0 && g_hairStrandFrame.load(std::memory_order_relaxed) >= 0);
}
template<int V, class F> static void RtShadowTry(ID3D11DeviceContext* c, bool indexed, UINT perInst, UINT inst, UINT start, INT base, F draw) {   // draw(indices, instancias)
    if (!RtShadowCaptureOn()) return;
    CtxState& cs = Ctx(c);
    if (!cs.vs || (cs.ps && cs.ps->hash == 0x213f9f126b6af9c4ULL) || (indexed && RtStrandMesh(c, perInst, start))) { RtShadowNoteSkip(0); return; }
    int cas = -1; { D3D11_VIEWPORT vp[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT n = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetViewports(&n, vp);
      if (n >= 1 && vp[0].TopLeftX < 0.5f && vp[0].Height >= 16.0f) cas = (int)(vp[0].TopLeftY / vp[0].Height + 0.5f); if (cas < 0 || cas > 2) return; }   // las 3 cascadas van apiladas en vertical
    D3D11_PRIMITIVE_TOPOLOGY topo = D3D11_PRIMITIVE_TOPOLOGY_UNDEFINED; c->IAGetPrimitiveTopology(&topo);
    if (topo != D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST && topo != D3D11_PRIMITIVE_TOPOLOGY_3_CONTROL_POINT_PATCHLIST) { RtShadowNoteSkip(1); return; }
    { ID3D11HullShader* hs = nullptr; c->HSGetShader(&hs, nullptr, nullptr); ID3D11GeometryShader* g0 = nullptr; c->GSGetShader(&g0, nullptr, nullptr);
      const bool busy = hs || g0; if (hs) hs->Release(); if (g0) g0->Release(); if (busy) { RtShadowNoteSkip(2); return; } }
    const UINT outV = (perInst / 3) * 3 * (inst ? inst : 1); if (!outV) return;
    const int lay = RtShadowLayoutOf(cs.vs); if (lay < 0) { RtShadowNoteSkip(3); return; }
    // clave del MODELO: sus indices (o vertices). Sin los huesos: el juego los pone cada cuadro en otro buffer (partido 22/12 19:28)
    uint64_t key = 0; { ID3D11Buffer* b = nullptr; UINT o = 0, st = 0; DXGI_FORMAT f; if (indexed) c->IAGetIndexBuffer(&b, &f, &o); else c->IAGetVertexBuffers(0, 1, &b, &st, &o);
      auto mix = [&](uint64_t x) { key = (key ^ x) * 0x9E3779B97F4A7C15ull; key ^= key >> 29; };
      mix((uint64_t)(uintptr_t)b); if (b) b->Release(); mix(((uint64_t)perInst << 32) | (start + o)); mix((uint64_t)(uint32_t)base); }
    RtTake t; const int what = RtShadowWant(c, key, cas, outV, lay, t);
    if (!what) return;
    ID3D11DomainShader* oldDS = nullptr; c->DSGetShader(&oldDS, nullptr, nullptr);
    if (oldDS) c->DSSetShader(nullptr, nullptr, 0);
    if (topo != D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST) c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    if (what & 1) { const UINT add = (UINT)-1; c->GSSetShader(t.gs, nullptr, 0); c->SOSetTargets(1, &t.so, &add); draw((perInst / 3) * 3, inst ? inst : 1); }   // -1 = sigue donde quedo
    if (what & 2) { c->GSSetShader(t.gsP, nullptr, 0); c->SOSetTargets(1, &t.probe, &t.off); draw(3u, 1u); }
    { ID3D11Buffer* nb = nullptr; UINT z = 0; c->SOSetTargets(1, &nb, &z); }
    c->GSSetShader(nullptr, nullptr, 0); if (oldDS) { c->DSSetShader(oldDS, nullptr, 0); oldDS->Release(); }
    if (topo != D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST) c->IASetPrimitiveTopology(topo);
}
// (24/12 tc7k1c) EL ESTADIO EN LOS RAYOS (rtestadio.cpp): el dibujo con que el juego hace, una vez por carga, la sombra del estadio. Cada uno escribe sus
// triangulos en el mundo en un lugar propio. No entran los que tienen huesos (gente) ni los que tienen agujeros (redes, rejas: siguen en la mascara del juego)
static bool EstSkip(const ShaderEntry* e, bool vs) {
    static std::mutex mx; static std::unordered_map<uint64_t, bool> known; if (!e) return false;
    { std::lock_guard<std::mutex> lk(mx); auto it = known.find(e->hash); if (it != known.end()) return it->second; }
    const bool k = e->code && !e->code->empty() && (vs ? EstadioVsSkinned(e->code->data(), e->code->size()) : EstadioPsDiscards(e->code->data(), e->code->size()));
    std::lock_guard<std::mutex> lk(mx); known[e->hash] = k; return k;
}
template<int V, class F> static void EstadioTry(ID3D11DeviceContext* c, int kind, UINT perInst, UINT inst, F draw) {
    CtxState& cs = Ctx(c); if (!cs.vs || perInst < 3) return;
    // (26/12 PC) los dibujos con agujeros entran con la textura t0 de su PS: rtestadio.cpp mide su cobertura y tira solo redes / rejas (w903 = -1: como antes)
    const bool holes = kind != 2 && EstSkip(cs.ps, false);
    if (kind == 2 || (holes && EstadioHolesOld())) { EstadioNoteSkip(2, cs.vs->hash); return; }
    if (EstSkip(cs.vs, true)) { EstadioNoteSkip(1, cs.vs->hash); return; }
    D3D11_PRIMITIVE_TOPOLOGY topo = D3D11_PRIMITIVE_TOPOLOGY_UNDEFINED; c->IAGetPrimitiveTopology(&topo); ID3D11HullShader* hs = nullptr; c->HSGetShader(&hs, nullptr, nullptr); ID3D11GeometryShader* g0 = nullptr; c->GSGetShader(&g0, nullptr, nullptr);
    const bool busy = hs || g0 || topo != D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST; if (hs) hs->Release(); if (g0) g0->Release(); if (busy) { EstadioNoteSkip(3, cs.vs->hash); return; }
    const int lay = RtShadowLayoutOf(cs.vs); if (lay < 0) { EstadioNoteSkip(0, cs.vs->hash); return; }
    const UINT ni = inst ? inst : 1, nv = (perInst / 3) * 3; EstTake t;
    ID3D11ShaderResourceView* alpha = nullptr; if (holes) c->PSGetShaderResources(0, 1, &alpha);
    const bool want = EstadioWant(c, nv * ni, lay, cs.vs->hash, cs.ps ? cs.ps->hash : 0, t, holes, alpha); if (alpha) alpha->Release(); if (!want) return;
    c->GSSetShader(t.gs, nullptr, 0); c->SOSetTargets(1, &t.so, &t.off); draw(nv, ni);
    ID3D11Buffer* nb = nullptr; UINT z = 0; c->SOSetTargets(1, &nb, &z); c->GSSetShader(nullptr, nullptr, 0);
}
template<int V, class F> static void HeadShadowReplay(ID3D11DeviceContext* c, ID3D11DepthStencilView* gameDSV, int kind, F draw, UINT rtA = 0, UINT rtInst = 1, UINT rtStart = 0) {
    if (g_cfg.live[309][0] < 0.5f) return;   // (31/10) x309 = 0: la DLL tampoco repite dibujos (antes solo el shader dejaba de leer el atlas)
    int n = HeadShadowSlots(); ID3D11DepthStencilView* dsv = HeadShadowDSV();
    if (n <= 0 || !dsv) return;
    // (03/12 sombra por personaje) cada caja repite los dibujos de SU cascada (antes siempre la 0); si ninguna caja usa esta, nada
    const int cas = HeadShadowCascadeProbe(c, gameDSV, kind);
    if (cas < 0 || !(HeadShadowCascadeMask() & (1 << cas))) return;
    // (22/12 q6o44g) el pelo de hebras (1,1 millones de triangulos) solo se repite en las cajas donde puede estar su cabeza
    int boxes = 15; const bool strand = kind == 1 && HeadStrandKnown(c, rtA, rtStart);
    if (strand) { boxes = HeadStrandMask(); bool some = false; for (int i = 0; i < 4 && i < n; i++) if ((boxes & (1 << i)) && HeadShadowSlotCascade(i) == cas) some = true; if (!some) return; }
    ID3D11RenderTargetView* rt[8] = {}; ID3D11DepthStencilView* oldDsv = nullptr; c->OMGetRenderTargets(8, rt, &oldDsv);
    ID3D11Buffer* oldB2 = nullptr; c->VSGetConstantBuffers(2, 1, &oldB2);
    // (22/12 tc7k1c) cuerpo, ropa y botines: su VS pasa por la vista de la luz; b2 del atlas armado en la placa, una vez por cascada y lista
    CtxState& cs = Ctx(c); bool world = false;
    if (cs.vs && HeadShadowTwoStepVS(cs.vs->hash)) { if (cs.hsCas != cas || cs.hsB2 != oldB2 || g_cfg.live[806][3] > 1.5f) { cs.hsCas = cas; cs.hsB2 = oldB2; cs.hsWorld = HeadShadowBuildWorld(c, cas); }   /* (30/12) w806 = 2: se arma en CADA dibujo (prueba: manchones que cambian de cuadro a cuadro sobre la cara) */ world = cs.hsWorld; }
    D3D11_VIEWPORT vps[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nvp = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetViewports(&nvp, vps);
    D3D11_RECT scs[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nsc = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetScissorRects(&nsc, scs);
    ID3D11RasterizerState* oldRS = nullptr; c->RSGetState(&oldRS);
    if (ID3D11RasterizerState* nc = HeadShadowNoCullRS(oldRS)) c->RSSetState(nc);   // (27/10 f) sin descarte de caras
    o_OMSetRT[V](c, 0, nullptr, dsv);
    const bool still = kind == 1 && !strand && world && HeadShadowKitStill(c);   // (24/12 vcc50i) la prenda que se ve entra desde el G-buffer: esta (sin fisica) va detras
    int drawn = 0;
    for (int i = 0; i < 4 && i < n; i++) {
        if (HeadShadowSlotCascade(i) != cas || !(boxes & (1 << i))) continue;
        ID3D11Buffer* cb = world ? HeadShadowCBWorld(i) : HeadShadowCB(i); if (!cb) continue;
        drawn++;
        D3D11_VIEWPORT vp; HeadShadowViewport(i, vp);
        D3D11_RECT rc{ (LONG)vp.TopLeftX, (LONG)vp.TopLeftY, (LONG)(vp.TopLeftX + vp.Width), (LONG)(vp.TopLeftY + vp.Height) };
        if (still) HeadShadowKitPush(vp);
        c->RSSetViewports(1, &vp); c->RSSetScissorRects(1, &rc);
        c->VSSetConstantBuffers(2, 1, &cb);
        draw();
    }
    g_headShadowReplays.fetch_add(drawn, std::memory_order_relaxed); DbgCnt(kDcHsReplay, (unsigned)std::max(0, (int)drawn)); if (world) DbgCnt(kDcHsBody, (unsigned)drawn);
    o_OMSetRT[V](c, 8, rt, oldDsv);
    c->VSSetConstantBuffers(2, 1, &oldB2);
    if (nvp) c->RSSetViewports(nvp, vps); if (nsc) c->RSSetScissorRects(nsc, scs);
    c->RSSetState(oldRS); if (oldRS) oldRS->Release();
    for (auto* r : rt) if (r) r->Release(); if (oldDsv) oldDsv->Release(); if (oldB2) oldB2->Release();
}
// (20/10) LOD0 forzado: el dibujo sale con los buffers/cuentas de la malla de mas detalle y se devuelve el estado del juego
template<int V> static void LodDrawSub(ID3D11DeviceContext* c, DrawScope& ds) { LodIA sv; LodBind(c, ds.lod, sv); o_DrawIdx[V](c, ds.lod.count, ds.lod.start, ds.lod.base); LodRestore(c, sv, ds.lod); }
// (13/12 tc7k1c) SSS en la textura: el mismo dibujo de la piel de la cara, desplegado en su UV sobre el atlas (skintex.cpp)
template<int V> static void SkinTexDraw(ID3D11DeviceContext* c, DrawScope& ds) {
    if (!SkinTexBegin(c, ds.stSlot, ds.stVsB)) return;
    if (ds.lod.count) LodDrawSub<V>(c, ds); else o_DrawIdx[V](c, ds.stCnt, ds.stStart, ds.stBase);   // igual que el dibujo del G-buffer
    SkinTexEnd(c);
}
// (15/12 tc7k1c) SSS en la textura del cuerpo: el mismo dibujo de la piel del cuerpo, desplegado en su UV (cuerpos con cuadro) y la medida
// de su distancia a la camara (todos los cuerpos, una vez por cuadro)
template<int V> static void BodyTexDraw(ID3D11DeviceContext* c, DrawScope& ds) {
    if (!BodyTexBegin(c, ds.btPart)) return;
    if (ds.lod.count) LodDrawSub<V>(c, ds); else o_DrawIdx[V](c, ds.btCnt, ds.btStart, ds.btBase);
    SkinTexEnd(c);
}
// (04/11 boca) mascara del interior de la boca (mouthmask.cpp): el mismo DrawIndexed de la boca otra vez, con el PS de la mascara
// sobre la textura R8, la profundidad del juego sin escribir y sin mezcla; despues vuelve todo como estaba. Funciones originales.
template<int V> static void MouthMaskReplay(ID3D11DeviceContext* c, DrawScope& ds) {
    ID3D11RenderTargetView* rt[8] = {}; ID3D11DepthStencilView* dsv = nullptr; c->OMGetRenderTargets(8, rt, &dsv);
    UINT nrt = 0; for (UINT i = 0; i < 8; i++) if (rt[i]) nrt = i + 1;
    ID3D11DepthStencilState* oldDSS = nullptr; UINT oldRef = 0; c->OMGetDepthStencilState(&oldDSS, &oldRef);
    ID3D11PixelShader* mps = nullptr; ID3D11DepthStencilState* mdss = nullptr;
    ID3D11RenderTargetView* mrtv = (dsv && rt[0]) ? MouthMaskBegin(rt[0], oldDSS, &mps, &mdss) : nullptr;
    if (mrtv && mps && mdss) {
        ID3D11PixelShader* oldPS = nullptr; c->PSGetShader(&oldPS, nullptr, nullptr);
        ID3D11BlendState* oldBS = nullptr; float oldBF[4] = {}; UINT oldSM = 0; c->OMGetBlendState(&oldBS, oldBF, &oldSM);
        o_OMSetRT[V](c, 1, &mrtv, dsv);
        o_SetPS[V](c, mps, nullptr, 0);
        c->OMSetDepthStencilState(mdss, 0);
        c->OMSetBlendState(nullptr, nullptr, 0xffffffff);
        if (ds.lod.count) LodDrawSub<V>(c, ds); else o_DrawIdx[V](c, ds.mCnt, ds.mStart, ds.mBase);
        o_OMSetRT[V](c, nrt, rt, dsv);
        o_SetPS[V](c, oldPS, nullptr, 0); if (oldPS) oldPS->Release();
        c->OMSetBlendState(oldBS, oldBF, oldSM); if (oldBS) oldBS->Release();
        c->OMSetDepthStencilState(oldDSS, oldRef);
    }
    if (oldDSS) oldDSS->Release();
    for (auto* r : rt) if (r) r->Release(); if (dsv) dsv->Release();
}
// (14/12 q6o44g) buffer de hebras del pelo (hairtan.cpp): el mismo DrawIndexed del pelo otra vez con pes_hairtan_ps sobre la textura
// propia, profundidad del juego en modo IGUAL sin escribir y sin mezcla; despues vuelve todo como estaba. Funciones originales.
// (20/12 q6o44g) PASADA PROPIA DEL PELO (hairown.cpp, fila 802): los dibujos de hebras guardados en el G-buffer, otra vez despues de la
// composicion (619b partido, f807 editor) con pes_hairown_ps (cobertura real como transparencia, luz de fibra). Funcion original del dibujo, sin hooks.
template<int V> static void HairOwnReplay(ID3D11DeviceContext* c, bool editor) {
    const int n = HairOwnBegin(c, editor);
    if (n <= 0) return;
    const int gz = GpuZoneBegin(c, kGzHairOwn);
    int drawn = 0;
    for (int i = 0; i < n; i++) { UINT cnt = 0, st = 0; INT b = 0; if (!HairOwnBind(c, i, cnt, st, b)) continue; o_DrawIdx[V](c, cnt, st, b); drawn++; }
    GpuZoneEnd(c, gz);
    HairOwnEnd(c, drawn);
}
template<int V> static void HairStrandReplay(ID3D11DeviceContext* c, DrawScope& ds) {
    ID3D11RenderTargetView* rt[8] = {}; ID3D11DepthStencilView* dsv = nullptr; c->OMGetRenderTargets(8, rt, &dsv);
    UINT nrt = 0; for (UINT i = 0; i < 8; i++) if (rt[i]) nrt = i + 1;
    ID3D11PixelShader* hps = nullptr; ID3D11DepthStencilState* hdss = nullptr;
    ID3D11RenderTargetView* hrtv = (dsv && rt[0] && nrt >= 3) ? HairStrandBegin(rt[0], ds.hairShell, &hps, &hdss) : nullptr;   // solo en el G-buffer (3+ salidas)
    if (hrtv && hps && hdss) {
        ID3D11DepthStencilState* oldDSS = nullptr; UINT oldRef = 0; c->OMGetDepthStencilState(&oldDSS, &oldRef);
        ID3D11PixelShader* oldPS = nullptr; c->PSGetShader(&oldPS, nullptr, nullptr);
        ID3D11BlendState* oldBS = nullptr; float oldBF[4] = {}; UINT oldSM = 0; c->OMGetBlendState(&oldBS, oldBF, &oldSM);
        o_OMSetRT[V](c, 1, &hrtv, dsv);
        o_SetPS[V](c, hps, nullptr, 0);
        c->OMSetDepthStencilState(hdss, 0);
        c->OMSetBlendState(nullptr, nullptr, 0xffffffff);
        ID3D11Buffer* oldB13 = nullptr; c->PSGetConstantBuffers(13, 1, &oldB13);   // (15/12 q6o44g) marca de modelo con hebras reales
        { ID3D11Buffer* fb = HairStrandModelCB(c, ds.hCnt); c->PSSetConstantBuffers(13, 1, &fb); }
        if (ds.lod.count) LodDrawSub<V>(c, ds); else o_DrawIdx[V](c, ds.hCnt, ds.hStart, ds.hBase);
        c->PSSetConstantBuffers(13, 1, &oldB13); if (oldB13) oldB13->Release();
        o_OMSetRT[V](c, nrt, rt, dsv);
        o_SetPS[V](c, oldPS, nullptr, 0); if (oldPS) oldPS->Release();
        c->OMSetBlendState(oldBS, oldBF, oldSM); if (oldBS) oldBS->Release();
        c->OMSetDepthStencilState(oldDSS, oldRef); if (oldDSS) oldDSS->Release();
    }
    for (auto* r : rt) if (r) r->Release(); if (dsv) dsv->Release();
}
// (15/12 q6o44g, Agustin 12:20 "me gusta lo q me propusiste": 3er paso del pelo) MAPA DE OPACIDAD DE 4 CAPAS DEL PELO CON HEBRAS: el mismo
// DrawIndexed del pelo marcado como modelo con hebras, otra vez por cada caja del atlas de sombras, con el VS del juego (el del pelo, con
// viento y fisica: la misma posicion que se ilumina) y el b2 de esa caja (headshadow.cpp HeadHairDomCB: mundo -> atlas, m_viewportSize.z
// = -1 para que pes_hairpx.hlsli abra cada hebra a un texel con su cobertura), pes_hairdom_ps sobre el RGBA16F a media resolucion, mezcla
// aditiva, sin profundidad (t0 = profundidad del atlas: el PS reparte en 4 capas segun lo que ve primero el sol). Lo leen las pasadas
// del sol en t63 (pes_hairdom.hlsli). Solo si el atlas ya se limpio en este cuadro. x721 w = 1 lo apaga.
template<int V> static void HairDomReplay(ID3D11DeviceContext* c, DrawScope& ds) {
    if (!HeadHairDomActive()) return;
    const int n = HeadShadowSlots();
    if (n <= 0 || !HeadShadowClearedThisFrame()) return;
    ID3D11PixelShader* dps = HairDomPS(); ID3D11ShaderResourceView* adSRV = HeadShadowDepthSRV();
    ID3D11RenderTargetView* drt = HeadHairDomRTV(); ID3D11BlendState* dbs = HeadHairDomBlend();
    if (!dps || !adSRV || !drt || !dbs) return;
    if (!HairStrandIsModel(c, ds.hCnt)) return;
    HeadStrandNote(c, ds.hCnt, ds.hStart); const int boxes = HeadStrandMask();   // (22/12 q6o44g) solo las cajas que pueden tener esta cabeza
    if (!(boxes & ((1 << n) - 1))) return;
    ID3D11RenderTargetView* rt[8] = {}; ID3D11DepthStencilView* oldDsv = nullptr; c->OMGetRenderTargets(8, rt, &oldDsv);
    UINT nrt = 0; for (UINT i = 0; i < 8; i++) if (rt[i]) nrt = i + 1;
    ID3D11PixelShader* oldPS = nullptr; c->PSGetShader(&oldPS, nullptr, nullptr);
    ID3D11Buffer* oldB2 = nullptr; c->VSGetConstantBuffers(2, 1, &oldB2);
    D3D11_VIEWPORT vps[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nvp = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetViewports(&nvp, vps);
    D3D11_RECT scs[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nsc = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetScissorRects(&nsc, scs);
    ID3D11RasterizerState* oldRS = nullptr; c->RSGetState(&oldRS);
    ID3D11DepthStencilState* oldDSS = nullptr; UINT oldRef = 0; c->OMGetDepthStencilState(&oldDSS, &oldRef);
    ID3D11BlendState* oldBS = nullptr; FLOAT oldBF[4] = {}; UINT oldSM = 0; c->OMGetBlendState(&oldBS, oldBF, &oldSM);
    ID3D11ShaderResourceView* oldT0 = nullptr; c->PSGetShaderResources(0, 1, &oldT0);
    o_OMSetRT[V](c, 1, &drt, nullptr);
    o_SetPS[V](c, dps, nullptr, 0);
    c->PSSetShaderResources(0, 1, &adSRV);
    { const FLOAT bf[4] = { 0, 0, 0, 0 }; c->OMSetBlendState(dbs, bf, 0xffffffff); }
    if (ID3D11RasterizerState* rs = HeadShadowAtlasRS(oldRS)) c->RSSetState(rs);   // sin culling (cintas de los dos lados)
    c->OMSetDepthStencilState(nullptr, 0);
    static std::atomic<int> s_logged{0};
    if (s_logged.fetch_add(1) < 1) Log("pelo con hebras: dibujo en el mapa de opacidad de 4 capas (%d cajas, %u indices)", n, ds.hCnt);
    for (int i = 0; i < n; i++) {
        if (!(boxes & (1 << i))) continue;
        ID3D11Buffer* cb = HeadHairDomCB(i); if (!cb) continue;
        D3D11_VIEWPORT vp; HeadShadowViewport(i, vp);
        vp.TopLeftX *= 0.5f; vp.TopLeftY *= 0.5f; vp.Width *= 0.5f; vp.Height *= 0.5f;   // el mapa es la mitad del atlas
        D3D11_RECT rc{ (LONG)vp.TopLeftX, (LONG)vp.TopLeftY, (LONG)(vp.TopLeftX + vp.Width), (LONG)(vp.TopLeftY + vp.Height) };
        c->RSSetViewports(1, &vp); c->RSSetScissorRects(1, &rc);
        c->VSSetConstantBuffers(2, 1, &cb);
        if (ds.lod.count) LodDrawSub<V>(c, ds); else o_DrawIdx[V](c, ds.hCnt, ds.hStart, ds.hBase);
        HeadHairDomNoteDraw();
    }
    c->VSSetConstantBuffers(2, 1, &oldB2); if (oldB2) oldB2->Release();
    c->PSSetShaderResources(0, 1, &oldT0); if (oldT0) oldT0->Release();
    c->OMSetBlendState(oldBS, oldBF, oldSM); if (oldBS) oldBS->Release();
    o_OMSetRT[V](c, nrt, rt, oldDsv);
    o_SetPS[V](c, oldPS, nullptr, 0); if (oldPS) oldPS->Release();
    if (nvp) c->RSSetViewports(nvp, vps); if (nsc) c->RSSetScissorRects(nsc, scs);
    c->RSSetState(oldRS); if (oldRS) oldRS->Release();
    c->OMSetDepthStencilState(oldDSS, oldRef); if (oldDSS) oldDSS->Release();
    for (auto* r : rt) if (r) r->Release(); if (oldDsv) oldDsv->Release();
}
// (14/12 tc7k1c) grosor y curvatura horneados de la piel de la cara (skinthk.cpp): el mismo DrawIndexed de la piel otra vez con
// pes_skinthk_ps sobre la textura propia, profundidad del juego en modo IGUAL sin escribir, el mapa horneado en t0; despues vuelve todo.
template<int V> static void SkinThkReplay(ID3D11DeviceContext* c, DrawScope& ds) {
    ID3D11RenderTargetView* rt[8] = {}; ID3D11DepthStencilView* dsv = nullptr; c->OMGetRenderTargets(8, rt, &dsv);
    UINT nrt = 0; for (UINT i = 0; i < 8; i++) if (rt[i]) nrt = i + 1;
    ID3D11PixelShader* kps = nullptr; ID3D11DepthStencilState* kdss = nullptr; ID3D11ShaderResourceView* kmap = nullptr;
    ID3D11RenderTargetView* krtv = (dsv && rt[0] && nrt >= 3) ? SkinThkBegin(rt[0], ds.skinThkC ? 2 : (ds.skinThkB ? 1 : 0), &kps, &kdss, &kmap) : nullptr;   // solo en el G-buffer
    ID3D11ShaderResourceView* oldT0 = nullptr; if (krtv) c->PSGetShaderResources(0, 1, &oldT0);
    // (14/12 tc7k1c) el mapa horneado con la malla de ESTA cara (skinbake.cpp) si ya esta; si no, el generico de la plantilla de Konami.
    // La cabeza se reconoce por la textura de la cara (t0) y el buffer de indices que se dibujan juntos en el cuadro
    if (krtv && kps && kdss && !ds.skinThkC) {
        ID3D11Buffer* kib = nullptr; DXGI_FORMAT kif = DXGI_FORMAT_UNKNOWN; UINT kio = 0; c->IAGetIndexBuffer(&kib, &kif, &kio);
        // (14/12 q6o44g) primero el mapa PROPIO de esta cara (mapas_piel\\<id>.dds, skinown.cpp); si no hay, el horneado automatico
        if (ID3D11ShaderResourceView* mine = SkinOwnGet(ds.faceId)) kmap = mine;
        else if (ID3D11ShaderResourceView* own = SkinBakeForDraw(ds.kMesh, oldT0, kib, ds.skinThkB)) kmap = own;
        if (kib) kib->Release();
    }
    if (krtv && kps && kdss && kmap) {
        ID3D11DepthStencilState* oldDSS = nullptr; UINT oldRef = 0; c->OMGetDepthStencilState(&oldDSS, &oldRef);
        ID3D11PixelShader* oldPS = nullptr; c->PSGetShader(&oldPS, nullptr, nullptr);
        ID3D11BlendState* oldBS = nullptr; float oldBF[4] = {}; UINT oldSM = 0; c->OMGetBlendState(&oldBS, oldBF, &oldSM);
        o_OMSetRT[V](c, 1, &krtv, dsv);
        o_SetPS[V](c, kps, nullptr, 0);
        c->PSSetShaderResources(0, 1, &kmap);
        c->OMSetDepthStencilState(kdss, 0);
        c->OMSetBlendState(nullptr, nullptr, 0xffffffff);
        if (ds.lod.count) LodDrawSub<V>(c, ds); else o_DrawIdx[V](c, ds.kCnt, ds.kStart, ds.kBase);
        o_OMSetRT[V](c, nrt, rt, dsv);
        o_SetPS[V](c, oldPS, nullptr, 0); if (oldPS) oldPS->Release();
        c->PSSetShaderResources(0, 1, &oldT0);
        c->OMSetBlendState(oldBS, oldBF, oldSM); if (oldBS) oldBS->Release();
        c->OMSetDepthStencilState(oldDSS, oldRef); if (oldDSS) oldDSS->Release();
    }
    if (oldT0) oldT0->Release();
    for (auto* r : rt) if (r) r->Release(); if (dsv) dsv->Release();
}
// (14/12 q6o44g) hebras reales desde las tarjetas (fila 640): el dibujo de las tarjetas otra vez con pes_hairstrand_gs y el MISMO PS
// del juego (G-buffer, material y tramado iguales), y despues las mismas cintas al buffer de hebras (su direccion para la luz)
template<int V> static void HairGeoReplay(ID3D11DeviceContext* c, DrawScope& ds) {
    { ID3D11RenderTargetView* rt[8] = {}; ID3D11DepthStencilView* dsv = nullptr; c->OMGetRenderTargets(8, rt, &dsv);
      UINT nrt = 0; for (UINT i = 0; i < 8; i++) if (rt[i]) { nrt = i + 1; rt[i]->Release(); }
      const bool ok = dsv && nrt >= 3; if (dsv) dsv->Release();
      if (!ok) return; }   // solo en el G-buffer
    if (HairStrandOwnsMesh(c, ds.hCnt)) return;   // (22/12) el modelo ya trae sus hebras: no se le agregan las de las tarjetas
    if (!HairGeoBegin(c)) return;
    if (ds.lod.count) LodDrawSub<V>(c, ds); else o_DrawIdx[V](c, ds.hCnt, ds.hStart, ds.hBase);
    HairGeoDrawn(c);   // (14/12) cierra el contador de la placa: solo los pelos
    HairGeoEnd(c);   // (v3) los pelos van con el PS de las cejas: no pasan al buffer de hebras (su luz la da el PS de las cejas + el sol)
}
// (04/11) cejas con hebras v2: el mismo DrawIndexed de la cara otra vez, con el GS de hebras (facegen.cpp), ANTES de devolver el
// estado (huesos, gestos, expresiones y render targets de la cara siguen enlazados). Llama la funcion original (sin hooks).
// (07/11 c, Agustin: "la luz no la afecta de manera correcta, no tiene el volumen exacto ni la dimensionalidad 3d") HEBRAS EN EL ATLAS
// de sombra de las cabezas (headshadow.cpp, t30): como TessAtlas, apenas dibujadas las hebras en el G-buffer se repite el mismo
// dibujo sin PS sobre el atlas con el GS de atlas (pes_browat_*_gs: cinta mirando al sol, posicion en la caja de cada cabeza, b12).
// La pasada del sol (pes_headshadow.hlsli, PCSS) lee ese atlas para la piel de la cara y para las hebras mismas: cada pelo da sombra
// a los de abajo y a la piel desde donde viene el sol de verdad. z382 = 0 lo apaga. Solo si el atlas ya se limpio en este cuadro.
template<int V> static void BrowAtlas(ID3D11DeviceContext* c, DrawScope& ds) {
    if (g_cfg.live[309][0] < 0.5f || g_cfg.live[382][2] < 0.5f) return;
    const int n = HeadShadowSlots(); ID3D11DepthStencilView* dsv = HeadShadowDSV();
    if (n <= 0 || !dsv || !HeadShadowClearedThisFrame()) return;
    ID3D11GeometryShader* ags = BrowAtlasGS(ds.brow.browVS); if (!ags) return;
    // (13/12 hilo cejas, Agustin: "no tienen translucidez", "mejora con la dll", "mejora el rendimiento") MAPA DE OPACIDAD: en vez de la
    // profundidad del atlas (4096, 1/3 de los pelos al azar = sombra todo o nada), todas las hebras a media resolucion con su densidad
    // optica sumada (pes_browdom_ps lee la profundidad del atlas, sin hebras, para no sumar lo que esta detras de la piel). x630 = 1 apaga
    ID3D11GeometryShader* dgs = HeadDomActive() ? BrowDomGS(ds.brow.browVS) : nullptr;
    ID3D11PixelShader* dps = dgs ? BrowDomPS() : nullptr;
    ID3D11ShaderResourceView* adSRV = dps ? HeadShadowDepthSRV() : nullptr;
    const bool dom = adSRV && HeadDomRTV() && HeadDomBlend();
    if (dom) ags = dgs;
    ID3D11RenderTargetView* rt[8] = {}; ID3D11DepthStencilView* oldDsv = nullptr; c->OMGetRenderTargets(8, rt, &oldDsv);
    UINT nrt = 0; for (UINT i = 0; i < 8; i++) if (rt[i]) nrt = i + 1;
    ID3D11PixelShader* oldPS = nullptr; c->PSGetShader(&oldPS, nullptr, nullptr);
    ID3D11GeometryShader* oldGS = nullptr; c->GSGetShader(&oldGS, nullptr, nullptr);
    ID3D11Buffer* oldB12 = nullptr; c->GSGetConstantBuffers(12, 1, &oldB12);
    D3D11_VIEWPORT vps[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nvp = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetViewports(&nvp, vps);
    D3D11_RECT scs[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nsc = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetScissorRects(&nsc, scs);
    ID3D11RasterizerState* oldRS = nullptr; c->RSGetState(&oldRS);
    ID3D11DepthStencilState* oldDSS = nullptr; UINT oldRef = 0; c->OMGetDepthStencilState(&oldDSS, &oldRef);
    ID3D11BlendState* oldBS = nullptr; FLOAT oldBF[4] = {}; UINT oldSM = 0; ID3D11ShaderResourceView* oldT0 = nullptr;
    if (dom) {
        c->OMGetBlendState(&oldBS, oldBF, &oldSM); c->PSGetShaderResources(0, 1, &oldT0);
        ID3D11RenderTargetView* drt = HeadDomRTV();
        o_OMSetRT[V](c, 1, &drt, nullptr);                   // sin profundidad: la piel la lee el PS (t0)
        o_SetPS[V](c, dps, nullptr, 0);
        c->PSSetShaderResources(0, 1, &adSRV);
        const FLOAT bf[4] = { 0, 0, 0, 0 }; c->OMSetBlendState(HeadDomBlend(), bf, 0xffffffff);
    } else {
    o_OMSetRT[V](c, 0, nullptr, dsv);
    o_SetPS[V](c, nullptr, nullptr, 0);   // sin PS: solo profundidad
    }
    c->GSSetShader(ags, nullptr, 0);
    // sin culling (cintas de ambos lados): el RS de la pasada de sombras del juego lleva el sesgo del juego; el de las hebras no
    if (ID3D11RasterizerState* rs = HeadShadowAtlasRS(oldRS)) c->RSSetState(rs);
    if (dom) c->OMSetDepthStencilState(nullptr, 0);
    else if (ID3D11DepthStencilState* dss = HeadShadowAtlasDSS()) c->OMSetDepthStencilState(dss, 0);
    static std::atomic<int> s_logged{0};
    if (s_logged.fetch_add(1) < 1) Log("cejas: hebras en el %s (%d cabezas, VS %s)", dom ? "MAPA DE OPACIDAD" : "atlas de sombra", n, ds.brow.browVS == 0x455eb97bc2c3a958ULL ? "455eb97b" : "faab87ee");
    for (int i = 0; i < n; i++) {
        ID3D11Buffer* cb = HeadShadowCB(i); if (!cb) continue;
        D3D11_VIEWPORT vp; HeadShadowViewport(i, vp);
        if (dom) { vp.TopLeftX *= 0.5f; vp.TopLeftY *= 0.5f; vp.Width *= 0.5f; vp.Height *= 0.5f; HeadDomNoteDraw(); }   // el mapa es la mitad del atlas
        D3D11_RECT rc{ (LONG)vp.TopLeftX, (LONG)vp.TopLeftY, (LONG)(vp.TopLeftX + vp.Width), (LONG)(vp.TopLeftY + vp.Height) };
        c->RSSetViewports(1, &vp); c->RSSetScissorRects(1, &rc);
        c->GSSetConstantBuffers(12, 1, &cb);
        if (ds.lod.count && !ds.hdMesh) LodDrawSub<V>(c, ds); else o_DrawIdx[V](c, ds.brow.browCount, ds.brow.browStart, ds.brow.browBase);
    }
    if (dom) { c->PSSetShaderResources(0, 1, &oldT0); c->OMSetBlendState(oldBS, oldBF, oldSM); if (oldT0) oldT0->Release(); if (oldBS) oldBS->Release(); }
    o_OMSetRT[V](c, nrt, rt, oldDsv);
    o_SetPS[V](c, oldPS, nullptr, 0);
    c->GSSetShader(oldGS, nullptr, 0); c->GSSetConstantBuffers(12, 1, &oldB12);
    if (nvp) c->RSSetViewports(nvp, vps); if (nsc) c->RSSetScissorRects(nsc, scs);
    c->RSSetState(oldRS); c->OMSetDepthStencilState(oldDSS, oldRef);
    for (auto* r : rt) if (r) r->Release(); if (oldDsv) oldDsv->Release(); if (oldPS) oldPS->Release(); if (oldGS) oldGS->Release(); if (oldB12) oldB12->Release();
    if (oldRS) oldRS->Release(); if (oldDSS) oldDSS->Release();
}
// (03/12 55gg2s) PESTANAS 3D (lash3d.cpp): 1) capas extra de la tira con DrawIndexedInstanced (b13 = capa 1, el VS suma
// SV_InstanceID); 2) la tira con todas sus capas en el atlas de sombra de cada cabeza (GS / PS propios, como las cejas en BrowAtlas)
template<int V> static void Lash3DDraw(ID3D11DeviceContext* c, DrawScope& ds, UINT inst) {
    if (ds.lod.count) { LodIA sv; LodBind(c, ds.lod, sv); o_DrawIdxInst[V](c, ds.lod.count, inst, ds.lod.start, ds.lod.base, 0); LodRestore(c, sv, ds.lod); }
    else o_DrawIdxInst[V](c, ds.lCnt, inst, ds.lStart, ds.lBase, 0);
}
template<int V> static void Lash3DLayers(ID3D11DeviceContext* c, DrawScope& ds) {
    const int n = Lash3DExtraLayers();
    if (n <= 0 || !Lash3DLayersBegin(c)) return;
    Lash3DDraw<V>(c, ds, (UINT)n);
}
template<int V> static void LashAtlas(ID3D11DeviceContext* c, DrawScope& ds) {
    if (g_cfg.live[309][0] < 0.5f || !Lash3DAtlasReady()) return;
    const int n = HeadShadowSlots(); ID3D11DepthStencilView* dsv = HeadShadowDSV();
    if (n <= 0 || !dsv || !HeadShadowClearedThisFrame()) return;
    ID3D11RenderTargetView* rt[8] = {}; ID3D11DepthStencilView* oldDsv = nullptr; c->OMGetRenderTargets(8, rt, &oldDsv);
    UINT nrt = 0; for (UINT i = 0; i < 8; i++) if (rt[i]) nrt = i + 1;
    ID3D11PixelShader* oldPS = nullptr; c->PSGetShader(&oldPS, nullptr, nullptr);
    ID3D11GeometryShader* oldGS = nullptr; c->GSGetShader(&oldGS, nullptr, nullptr);
    ID3D11Buffer* oldGB2 = nullptr; c->GSGetConstantBuffers(2, 1, &oldGB2);
    ID3D11Buffer* oldGB12 = nullptr; c->GSGetConstantBuffers(12, 1, &oldGB12);
    ID3D11Buffer* vb2 = nullptr; c->VSGetConstantBuffers(2, 1, &vb2);
    ID3D11SamplerState* oldS15 = nullptr; c->PSGetSamplers(15, 1, &oldS15);
    ID3D11ShaderResourceView* oldT120 = nullptr; c->PSGetShaderResources(120, 1, &oldT120);
    D3D11_VIEWPORT vps[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nvp = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetViewports(&nvp, vps);
    D3D11_RECT scs[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nsc = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetScissorRects(&nsc, scs);
    ID3D11RasterizerState* oldRS = nullptr; c->RSGetState(&oldRS);
    ID3D11DepthStencilState* oldDSS = nullptr; UINT oldRef = 0; c->OMGetDepthStencilState(&oldDSS, &oldRef);
    ID3D11BlendState* oldBS = nullptr; float oldBF[4] = {}; UINT oldSM = 0; c->OMGetBlendState(&oldBS, oldBF, &oldSM);
    o_OMSetRT[V](c, 0, nullptr, dsv);
    o_SetPS[V](c, Lash3DAtlasPS(), nullptr, 0);
    c->GSSetShader(Lash3DAtlasGS(), nullptr, 0);
    c->GSSetConstantBuffers(2, 1, &vb2);
    { ID3D11SamplerState* sm = Lash3DAtlasSampler(); c->PSSetSamplers(15, 1, &sm); }
    { ID3D11ShaderResourceView* pv = g_dev.paramSRV; c->PSSetShaderResources(120, 1, &pv); }
    { ID3D11Buffer* b0 = Lash3DCB(0); c->VSSetConstantBuffers(13, 1, &b0); }   // todas las capas: instancias 0..extra
    if (ID3D11RasterizerState* rs = HeadShadowAtlasRS(oldRS)) c->RSSetState(rs);
    if (ID3D11DepthStencilState* dss = HeadShadowAtlasDSS()) c->OMSetDepthStencilState(dss, 0);
    c->OMSetBlendState(nullptr, nullptr, 0xffffffff);
    const UINT inst = 1u + (UINT)Lash3DExtraLayers();
    for (int i = 0; i < n; i++) {
        ID3D11Buffer* cb = HeadShadowCB(i); if (!cb) continue;
        D3D11_VIEWPORT vp; HeadShadowViewport(i, vp);
        D3D11_RECT rc{ (LONG)vp.TopLeftX, (LONG)vp.TopLeftY, (LONG)(vp.TopLeftX + vp.Width), (LONG)(vp.TopLeftY + vp.Height) };
        c->RSSetViewports(1, &vp); c->RSSetScissorRects(1, &rc);
        c->GSSetConstantBuffers(12, 1, &cb);
        Lash3DDraw<V>(c, ds, inst);
    }
    Lash3DAtlasNote(n);
    o_OMSetRT[V](c, nrt, rt, oldDsv);
    o_SetPS[V](c, oldPS, nullptr, 0);
    c->GSSetShader(oldGS, nullptr, 0); c->GSSetConstantBuffers(2, 1, &oldGB2); c->GSSetConstantBuffers(12, 1, &oldGB12);
    c->PSSetSamplers(15, 1, &oldS15); c->PSSetShaderResources(120, 1, &oldT120);
    if (nvp) c->RSSetViewports(nvp, vps); if (nsc) c->RSSetScissorRects(nsc, scs);
    c->RSSetState(oldRS); c->OMSetDepthStencilState(oldDSS, oldRef); c->OMSetBlendState(oldBS, oldBF, oldSM);
    for (auto* r : rt) if (r) r->Release(); if (oldDsv) oldDsv->Release(); if (oldPS) oldPS->Release(); if (oldGS) oldGS->Release();
    if (oldGB2) oldGB2->Release(); if (oldGB12) oldGB12->Release(); if (vb2) vb2->Release(); if (oldS15) oldS15->Release(); if (oldT120) oldT120->Release();
    if (oldRS) oldRS->Release(); if (oldDSS) oldDSS->Release(); if (oldBS) oldBS->Release();
}
template<int V> static void BrowStrands(ID3D11DeviceContext* c, DrawScope& ds) {
    if (!BrowStrandsBegin(c, &ds.brow, ds.brow.browVS)) return;
    if (BrowShadowOn(c)) {   // (04/11 k) sombra de contacto de los pelos sobre la piel (antes de las hebras: ellas no se oscurecen)
        if (ds.lod.count && !ds.hdMesh) LodDrawSub<V>(c, ds); else o_DrawIdx[V](c, ds.brow.browCount, ds.brow.browStart, ds.brow.browBase);
        BrowShadowOff(c);
    }
    if (BrowV3Roots(c, ds.brow.browVS)) {   // (08/11 y) hebras v3: raices y despues cada hebra con hasta 16 segmentos
      if (ds.lod.count) LodDrawSub<V>(c, ds); else o_DrawIdx[V](c, ds.brow.browCount, ds.brow.browStart, ds.brow.browBase);
      BrowV3Strands(c);
      if (g_cfg.live[402][0] > 0.5f) {   // (08/11 y) la barba sigue con las hebras de antes (el GS viejo con x416 salta las cejas)
        bool so = BrowSOOn(c);   // (08/11 z3) en modo mixto la barba tambien sigue en el G-buffer: entra a la pasada con su borde
        if (ds.lod.count) LodDrawSub<V>(c, ds); else o_DrawIdx[V](c, ds.brow.browCount, ds.brow.browStart, ds.brow.browBase);
        if (so) BrowSOOff(c); }
    } else
    { bool so = BrowSOOn(c);   // (08/11 v) las hebras tambien a la salida de flujo (pasada propia del pelo tras la composicion)
      if (ds.lod.count && !ds.hdMesh) LodDrawSub<V>(c, ds); else o_DrawIdx[V](c, ds.brow.browCount, ds.brow.browStart, ds.brow.browBase);
      if (so) BrowSOOff(c); }
    BrowAtlas<V>(c, ds);   // (07/11 c) con el estado de las hebras aun puesto (GS: b2 / b10 / b11, t0 / t23 / t24 / t26 / t27 / t120 / t121)
    BrowStrandsEnd(c);
}
// (04/11 piel) CARA TESELADA EN EL ATLAS de las cabezas (headshadow.cpp, t30: sombra propia de la cabeza y grosor de la piel). La
// repeticion de la pasada de sombras del juego (HeadShadowReplay) dibuja la malla del modelo, sin teselar: la sombra de la nariz y
// del menton y el grosor del contraluz salian de los triangulos. Aca, apenas termina el dibujo de la piel de la cara teselada en el
// G-buffer, se repite el mismo dibujo (mismo VS, mismo HS = mismos triangulos) sin PS y sobre el atlas, con el DS del atlas
// (pes_face_tess_*_atlas_ds.hlsl: la posicion teselada de la vista al mundo y del mundo a la caja de cada cabeza, b12). Solo si el
// atlas ya se limpio en este cuadro (la pasada de sombras del juego va ANTES del G-buffer); si no, se saltea y queda en el registro.
// En el atlas quedan las dos (la del modelo y la teselada) y gana la mas cercana al sol: la cara redondeada en lo convexo.
template<int V> static void TessAtlas(ID3D11DeviceContext* c, DrawScope& ds) {
    if (ds.tess.v < 0 || ds.tess.v > 1 || !ds.tess.cnt) return;
    if (g_cfg.live[309][0] < 0.5f) return;
    const int n = HeadShadowSlots(); ID3D11DepthStencilView* dsv = HeadShadowDSV();
    if (n <= 0 || !dsv) return;
    if (!HeadShadowClearedThisFrame()) { HeadShadowTessNote(1); return; }
    ID3D11DomainShader* ads = FaceTessAtlasDS(ds.tess.v); if (!ads) { HeadShadowTessNote(2); return; }
    ID3D11RenderTargetView* rt[8] = {}; ID3D11DepthStencilView* oldDsv = nullptr; c->OMGetRenderTargets(8, rt, &oldDsv);
    UINT nrt = 0; for (UINT i = 0; i < 8; i++) if (rt[i]) nrt = i + 1;   // al devolver: solo los slots que estaban (no pisar UAVs de mas arriba)
    ID3D11PixelShader* oldPS = nullptr; c->PSGetShader(&oldPS, nullptr, nullptr);
    ID3D11DomainShader* oldDS = nullptr; c->DSGetShader(&oldDS, nullptr, nullptr);
    ID3D11Buffer* oldB12 = nullptr; c->DSGetConstantBuffers(12, 1, &oldB12);
    D3D11_VIEWPORT vps[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nvp = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetViewports(&nvp, vps);
    D3D11_RECT scs[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nsc = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetScissorRects(&nsc, scs);
    ID3D11RasterizerState* oldRS = nullptr; c->RSGetState(&oldRS);
    ID3D11DepthStencilState* oldDSS = nullptr; UINT oldRef = 0; c->OMGetDepthStencilState(&oldDSS, &oldRef);
    o_OMSetRT[V](c, 0, nullptr, dsv);
    o_SetPS[V](c, nullptr, nullptr, 0);   // sin PS (solo profundidad): la funcion original, el registro del contexto (Ctx.ps) no cambia
    c->DSSetShader(ads, nullptr, 0);
    if (ID3D11RasterizerState* rs = HeadShadowAtlasRS(oldRS)) c->RSSetState(rs);
    if (ID3D11DepthStencilState* dss = HeadShadowAtlasDSS()) c->OMSetDepthStencilState(dss, 0);
    for (int i = 0; i < n; i++) {
        ID3D11Buffer* cb = HeadShadowCB(i); if (!cb) continue;
        D3D11_VIEWPORT vp; HeadShadowViewport(i, vp);
        D3D11_RECT rc{ (LONG)vp.TopLeftX, (LONG)vp.TopLeftY, (LONG)(vp.TopLeftX + vp.Width), (LONG)(vp.TopLeftY + vp.Height) };
        c->RSSetViewports(1, &vp); c->RSSetScissorRects(1, &rc);
        c->DSSetConstantBuffers(12, 1, &cb);
        if (ds.lod.count) LodDrawSub<V>(c, ds); else o_DrawIdx[V](c, ds.tess.cnt, ds.tess.start, ds.tess.base);
        HeadShadowTessNote(0);
    }
    o_OMSetRT[V](c, nrt, rt, oldDsv);
    o_SetPS[V](c, oldPS, nullptr, 0);
    c->DSSetShader(oldDS, nullptr, 0); c->DSSetConstantBuffers(12, 1, &oldB12);
    if (nvp) c->RSSetViewports(nvp, vps); if (nsc) c->RSSetScissorRects(nsc, scs);
    c->RSSetState(oldRS); c->OMSetDepthStencilState(oldDSS, oldRef);
    for (auto* r : rt) if (r) r->Release(); if (oldDsv) oldDsv->Release(); if (oldPS) oldPS->Release(); if (oldDS) oldDS->Release(); if (oldB12) oldB12->Release();
    if (oldRS) oldRS->Release(); if (oldDSS) oldDSS->Release();
}
// (24/12 vcc50i) ROPA CON FISICA EN EL ATLAS (headshadow.cpp, fila 882): el dibujo de la prenda del G-buffer otra vez, sin PS, en cada caja. Aca el mod de
// ropa ya puso sus vertices. Remeras y mangas siempre; el resto de la ropa (short, cuello, medias: PS 5529) solo si lleva la tela simulada (buffer que
// escribe un compute: los del juego no tienen esa marca) o si es de un modelo que ya se repitio
template<int V> static void KitAtlas(ID3D11DeviceContext* c, DrawScope& ds) {
    CtxState& cs = Ctx(c); if (!cs.ps) return;
    // registro: la remera se dibuja antes o despues del torso? (hace falta para mostrar el torso solo donde la tela se levanta). Torso = las tres
    // mallas de cuerpo_u por su cantidad de indices (las de kVars, manos.cpp)
    if (cs.vs && cs.vs->hash == 0x1c02a92ab4ae3362ULL && (t_drawVerts == 26634 || t_drawVerts == 27201 || t_drawVerts == 34683)) { HeadShadowKitOrder((cs.kitSeen & 1) ? 1 : 0); cs.kitSeen |= 2; return; }
    const bool shirt = ShirtPSKind(cs.ps->hash) >= 0; if (!shirt && cs.ps->hash != 0x55297925e0c66085ULL) return;
    if (shirt) { HeadShadowKitOrder((cs.kitSeen & 2) ? 3 : 2); cs.kitSeen |= 1; }
    if (cs.gameShadow || t_drawVerts < 3 || !HeadShadowKitWant()) return;
    const int n = HeadShadowSlots(); ID3D11DepthStencilView* dsv = HeadShadowDSV(); if (n <= 0 || !dsv) return;
    bool sim = false; { ID3D11Buffer* vb = nullptr; UINT st = 0, of = 0; c->IAGetVertexBuffers(0, 1, &vb, &st, &of); if (vb) { D3D11_BUFFER_DESC bd; vb->GetDesc(&bd); sim = (bd.BindFlags & D3D11_BIND_UNORDERED_ACCESS) != 0; vb->Release(); } }
    if (!shirt && !sim && !HeadShadowKitKnown(c)) return;
    if (!HeadShadowKitRoom((std::min)(n, 4))) return;
    { D3D11_PRIMITIVE_TOPOLOGY tp = D3D11_PRIMITIVE_TOPOLOGY_UNDEFINED; c->IAGetPrimitiveTopology(&tp); if (tp != D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST) return; }
    ID3D11RenderTargetView* rt[8] = {}; ID3D11DepthStencilView* oldDsv = nullptr; c->OMGetRenderTargets(8, rt, &oldDsv);
    UINT nrt = 0; for (UINT i = 0; i < 8; i++) if (rt[i]) nrt = i + 1;
    // b2 del juego (con su lugar dentro del buffer) y el de cada caja, armado una vez por pasada y lista
    ID3D11DeviceContext1* c1 = nullptr; ID3D11Buffer* oldB2 = nullptr; UINT bF = 0, bN = 0;
    if (SUCCEEDED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1)) && c1) c1->VSGetConstantBuffers1(2, 1, &oldB2, &bF, &bN); else c->VSGetConstantBuffers(2, 1, &oldB2);
    bool ok = nrt > 0 && oldDsv && oldB2;
    if (ok && (cs.kitB2 != oldB2 || cs.kitB2o != bF)) { ok = HeadShadowBuildScene(c); cs.kitB2 = ok ? oldB2 : nullptr; cs.kitB2o = bF; }
    if (ok) {
        ID3D11PixelShader* oldPS = nullptr; c->PSGetShader(&oldPS, nullptr, nullptr);
        D3D11_VIEWPORT vps[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nvp = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetViewports(&nvp, vps);
        D3D11_RECT scs[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nsc = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetScissorRects(&nsc, scs);
        ID3D11RasterizerState* oldRS = nullptr; c->RSGetState(&oldRS);
        ID3D11DepthStencilState* oldDSS = nullptr; UINT oldRef = 0; c->OMGetDepthStencilState(&oldDSS, &oldRef);
        o_OMSetRT[V](c, 0, nullptr, dsv);
        o_SetPS[V](c, nullptr, nullptr, 0);
        if (ID3D11RasterizerState* rs = HeadShadowAtlasRS(oldRS)) c->RSSetState(rs);
        if (ID3D11DepthStencilState* dss = HeadShadowAtlasDSS()) c->OMSetDepthStencilState(dss, 0);
        int boxes = 0;
        for (int i = 0; i < 4 && i < n; i++) {
            ID3D11Buffer* cb = HeadShadowSlotCascade(i) >= 0 ? HeadShadowCBScene(i) : nullptr; if (!cb) continue;
            D3D11_VIEWPORT vp; HeadShadowViewport(i, vp);
            D3D11_RECT rc{ (LONG)vp.TopLeftX, (LONG)vp.TopLeftY, (LONG)(vp.TopLeftX + vp.Width), (LONG)(vp.TopLeftY + vp.Height) };
            c->RSSetViewports(1, &vp); c->RSSetScissorRects(1, &rc);
            c->VSSetConstantBuffers(2, 1, &cb);
            if (ds.lod.count) LodDrawSub<V>(c, ds); else o_DrawIdx[V](c, t_drawVerts, t_drawStart, t_drawBase);
            boxes++;
        }
        if (c1 && bN) c1->VSSetConstantBuffers1(2, 1, &oldB2, &bF, &bN); else c->VSSetConstantBuffers(2, 1, &oldB2);
        o_OMSetRT[V](c, nrt, rt, oldDsv);
        o_SetPS[V](c, oldPS, nullptr, 0); if (oldPS) oldPS->Release();
        if (nvp) c->RSSetViewports(nvp, vps); if (nsc) c->RSSetScissorRects(nsc, scs);
        c->RSSetState(oldRS); c->OMSetDepthStencilState(oldDSS, oldRef); if (oldRS) oldRS->Release(); if (oldDSS) oldDSS->Release();
        if (boxes) { HeadShadowKitAdd(c); HeadShadowKitNote(sim, boxes); if (c == g_dev.imm) HeadShadowOrdRun(2); else cs.hsOrd |= 2; }
    }
    for (auto* r : rt) if (r) r->Release(); if (oldDsv) oldDsv->Release(); if (oldB2) oldB2->Release(); if (c1) c1->Release();
}
template<int V> static void STDMETHODCALLTYPE hk_DrawIdx(ID3D11DeviceContext* c, UINT a, UINT b, INT d) {
    PerfDrawScope pds_(c);   // (13/11) rendimiento: CPU del mod en este gancho (perfrec.cpp)
    // (13/11 tanda 2) D10 pelota vieja: si este dibujo del pasto del juego (G-buffer, PS de las hojas) va a disparar la emision pendiente de la
    // base (GRASS_FLUSH), primero se guarda su estado y su pelota (b4): la emision lee la pelota de este cuadro y no la del anterior
    if (g_grassPendN.load(std::memory_order_relaxed) > 0) { CtxState& ce_ = Ctx(c); if (ce_.vs && ce_.vs->hash == 0x498b30bad256e8edULL) GrassCaptureEarly(c, ce_.vs, ce_.ps); }
    GRASS_FLUSH(c)
    { CtxState& cg = Ctx(c); const ShaderEntry* gvs = cg.vs;
      if (g_grassProbeOn) CatalogGrassDraw(c, gvs, a, b, d);
      if (gvs && gvs->hash == 0x498b30bad256e8edULL) GrassOnDraw(c, gvs, cg.ps, a, b, d); else GrassClearSkip();   // (2/11 b) la omision x178 es solo de ESTE dibujo
      if (gvs && gvs->hash == 0x1c02a92ab4ae3362ULL) BodyOnDraw(c, a, b, d);   // (25/10) piel del cuerpo -> la ropa choca con ella (es fisica: no depende de "Ver original")
      else if (cg.ps && ShirtPSKind(cg.ps->hash) >= 0 && g_cfg.live[327][3] > 0.5f) BodyOnDraw(c, a, b, d, 1);   // (27/10 d) camiseta: medicion contra el torso
      if (g_autoDumpAny) InspectAutoDump(c, cg.ps); }
    { CtxState& cr_ = Ctx(c); if ((cr_.vs && cr_.vs->hash == 0x1c02a92ab4ae3362ULL) || (cr_.ps && (cr_.ps->hash == 0x5e92f2343848915aULL || cr_.ps->hash == 0xc9564b9b155f0a49ULL))) RtShadowNoteScene(c); }   // (22/12 tc7k1c) rayos: camara de este cuadro
    t_drawStart = b; t_drawBase = d;
    GrassStScope gst; GrassGameStates(c, gst);   // (26/10 g) solo el pasto del juego del G-buffer (lo marca GrassOnDraw)
    FX_DRAW(a, 1, 1, (ds.lod.count ? LodDrawSub<V>(c, ds) : o_DrawIdx[V](c, a, b, d)))
    GrassGameStatesRestore(c, gst);
    { CtxState& ch_ = Ctx(c); if (ch_.gameShadow) { ShadowCasterProbe(c); if (!ch_.shadowDSV) HeadShadowCascadeProbe(c, nullptr, -1); if (!ds.skip) RtShadowTry<V>(c, true, a, 1, b, d, [&](UINT n, UINT) { o_DrawIdx[V](c, n, b, d); }); } if (ch_.est) EstadioTry<V>(c, ch_.est, a, 1, [&](UINT n, UINT) { o_DrawIdx[V](c, n, b, d); }); if (ch_.shadowDSV && !ds.skip) HeadShadowReplay<V>(c, ch_.shadowDSV, 1, [&] { o_DrawIdx[V](c, a, b, d); }, a, 1, b); }   // (27/10 c) sombra de la cabeza
    // (25/10) pasto v3: al terminar la base de la cancha (PS 5e92 / c956, existe en todas las camaras) se emite el pasto del mod
    { CtxState& cb_ = Ctx(c); if (cb_.ps && (cb_.ps->hash == 0x5e92f2343848915aULL || cb_.ps->hash == 0xc9564b9b155f0a49ULL)) GrassOnBaseDraw(c); }
    // (08/11 c) x393: pasto del mod en el editor, despues de la cara (estado ya devuelto). (08/11 j, Agustin: "el pasto parpadea")
    // tambien tras la piel del cuerpo (VS 1c02a92a): si un cuadro no dibuja la cara en el G-buffer (cerca de las piernas, cara fuera
    // de cuadro o en otra pasada) el pasto no se emitia ese cuadro y parpadeaba; el primero de los dos por cuadro emite.
    { CtxState& ce_ = Ctx(c); if (!ds.faceId.empty() || (ce_.vs && ce_.vs->hash == 0x1c02a92ab4ae3362ULL)) GrassEditorAfterFace(c); } }
template<int V> static void STDMETHODCALLTYPE hk_Draw(ID3D11DeviceContext* c, UINT a, UINT b) { PerfDrawScope pds_(c); GRASS_FLUSH(c) if (g_cuadroWant.load(std::memory_order_relaxed) == 1) CuadroArgs(b, 0, 0); FX_DRAW(a, 0, 1, o_Draw[V](c, a, b))
    { CtxState& ch_ = Ctx(c); if (ch_.gameShadow) { ShadowCasterProbe(c); if (!ch_.shadowDSV) HeadShadowCascadeProbe(c, nullptr, -1); if (!ds.skip) RtShadowTry<V>(c, false, a, 1, b, 0, [&](UINT n, UINT) { o_Draw[V](c, n, b); }); } if (ch_.est) EstadioTry<V>(c, ch_.est, a, 1, [&](UINT n, UINT) { o_Draw[V](c, n, b); }); if (ch_.shadowDSV && !ds.skip) HeadShadowReplay<V>(c, ch_.shadowDSV, 0, [&] { o_Draw[V](c, a, b); }, a, 1); } }
// (25/10) dibujo indirecto (pasto v3): pasa por BeforeDraw como cualquier dibujo (reglas, t120); vertices e instancias desconocidos
template<int V> static void STDMETHODCALLTYPE hk_DrawIdxInstInd(ID3D11DeviceContext* c, ID3D11Buffer* a, UINT b) { PerfDrawScope pds_(c); GRASS_FLUSH(c) FX_DRAW(0, 3, 0, o_DrawIdxInstInd[V](c, a, b)) }
template<int V> static void STDMETHODCALLTYPE hk_DrawIdxInst(ID3D11DeviceContext* c, UINT a, UINT b, UINT d, INT e, UINT f) { PerfDrawScope pds_(c); GRASS_FLUSH(c) if (g_cuadroWant.load(std::memory_order_relaxed) == 1) CuadroArgs(d, e, f); FX_DRAW(a, 3, b, o_DrawIdxInst[V](c, a, b, d, e, f))
    { CtxState& ch_ = Ctx(c); if (ch_.gameShadow) { ShadowCasterProbe(c); if (!ch_.shadowDSV) HeadShadowCascadeProbe(c, nullptr, -1); if (!ds.skip) RtShadowTry<V>(c, true, a, b, d, e, [&](UINT n, UINT m) { o_DrawIdxInst[V](c, n, m, d, e, f); }); } if (ch_.est) EstadioTry<V>(c, ch_.est, a, b, [&](UINT n, UINT m) { o_DrawIdxInst[V](c, n, m, d, e, f); }); if (ch_.shadowDSV && !ds.skip) HeadShadowReplay<V>(c, ch_.shadowDSV, 3, [&] { o_DrawIdxInst[V](c, a, b, d, e, f); }, a, b); } }
template<int V> static void STDMETHODCALLTYPE hk_DrawInst(ID3D11DeviceContext* c, UINT a, UINT b, UINT d, UINT e) { PerfDrawScope pds_(c); GRASS_FLUSH(c) if (g_cuadroWant.load(std::memory_order_relaxed) == 1) CuadroArgs(d, 0, e); FX_DRAW(a, 2, b, o_DrawInst[V](c, a, b, d, e))
    { CtxState& ch_ = Ctx(c); if (ch_.gameShadow) { ShadowCasterProbe(c); if (!ch_.shadowDSV) HeadShadowCascadeProbe(c, nullptr, -1); if (!ds.skip) RtShadowTry<V>(c, false, a, b, d, 0, [&](UINT n, UINT m) { o_DrawInst[V](c, n, m, d, e); }); } if (ch_.est) EstadioTry<V>(c, ch_.est, a, b, [&](UINT n, UINT m) { o_DrawInst[V](c, n, m, d, e); }); if (ch_.shadowDSV && !ds.skip) HeadShadowReplay<V>(c, ch_.shadowDSV, 2, [&] { o_DrawInst[V](c, a, b, d, e); }, a, b); } }

// ---------------------------------------------------------------- instalacion sobre vtables
static std::set<void*> s_hookedFns;
struct HookRec { const char* name; void* target; void** orig; };
static std::vector<HookRec> s_hookList;
// (14/12 tc7k1c) ARRANQUE TRABADO 07:07 (log cortado en "gancho DrawIndexedInstancedIndirect" del contexto variante 1, el siguiente
// MH_CreateHook / MH_EnableHook nunca volvio; el hilo de memoria siguio escribiendo). Cada MH_EnableHook congela TODOS los hilos del
// juego para escribir el salto: 17 congelamientos seguidos por contexto, justo mientras Steam / NVIDIA tambien enganchan DXGI. Ahora:
// 1) los ganchos de un contexto se encolan (MH_QueueEnableHook) y se aplican juntos (MH_ApplyQueued = un solo congelamiento);
// 2) el paso en curso queda en g_initStep y el vigia (main.cpp) avisa y guarda un volcado si el arranque se traba > 25 s.
std::atomic<const char*> g_initStep{nullptr}; std::atomic<unsigned long long> g_initStepT{0};
static void InitStep(const char* s) { g_initStep.store(s); g_initStepT.store(GetTickCount64()); }
static bool Hook(void* target, void* detour, void** orig, const char* name, bool queued = false) {
    if (!target || s_hookedFns.count(target)) return false;     // ya enganchada (contextos que comparten codigo)
    InitStep(name);
    MH_STATUS s = MH_CreateHook(target, detour, orig);
    if (s != MH_OK) { Log("no se pudo enganchar %s (%d)", name, (int)s); InitStep(nullptr); return false; }
    if (queued) MH_QueueEnableHook(target); else MH_EnableHook(target);
    InitStep(nullptr);
    s_hookedFns.insert(target);
    s_hookList.push_back({name, target, orig});
    Log("gancho %s: %s (trampolin %p)", name, ModOff(target).c_str(), orig ? *orig : nullptr);
    return true;
}
static void** VT(void* obj) { return *(void***)obj; }

static std::recursive_mutex s_hookMutex;
template<int V> static void HookContextV(ID3D11DeviceContext* c) {
    std::lock_guard<std::recursive_mutex> lk(s_hookMutex);
    if (!g_cfg.optCtx) return;
    void** vt = VT(c);
    int n = 0;
    n += Hook(vt[9], (void*)&hk_SetPS<V>, (void**)&o_SetPS[V], "PSSetShader", true);
    n += Hook(vt[11], (void*)&hk_SetVS<V>, (void**)&o_SetVS[V], "VSSetShader", true);
    n += Hook(vt[12], (void*)&hk_DrawIdx<V>, (void**)&o_DrawIdx[V], "DrawIndexed", true);
    n += Hook(vt[13], (void*)&hk_Draw<V>, (void**)&o_Draw[V], "Draw", true);
    n += Hook(vt[20], (void*)&hk_DrawIdxInst<V>, (void**)&o_DrawIdxInst[V], "DrawIndexedInstanced", true);
    n += Hook(vt[21], (void*)&hk_DrawInst<V>, (void**)&o_DrawInst[V], "DrawInstanced", true);
    n += Hook(vt[39], (void*)&hk_DrawIdxInstInd<V>, (void**)&o_DrawIdxInstInd[V], "DrawIndexedInstancedIndirect", true);
    n += Hook(vt[69], (void*)&hk_SetCS<V>, (void**)&o_SetCS[V], "CSSetShader", true);
    n += Hook(vt[53], (void*)&hk_ClearDSV<V>, (void**)&o_ClearDSV[V], "ClearDepthStencilView", true);
    n += Hook(vt[41], (void*)&hk_Dispatch<V>, (void**)&o_Dispatch[V], "Dispatch", true);
    n += Hook(vt[58], (void*)&hk_ExecCL<V>, (void**)&o_ExecCL[V], "ExecuteCommandList", true);
    n += Hook(vt[114], (void*)&hk_FinishCL<V>, (void**)&o_FinishCL[V], "FinishCommandList", true);
    n += Hook(vt[33], (void*)&hk_OMSetRT<V>, (void**)&o_OMSetRT[V], "OMSetRenderTargets", true);   // (26/10 g) pasto: emision pendiente
    n += Hook(vt[34], (void*)&hk_OMSetRTU<V>, (void**)&o_OMSetRTU[V], "OMSetRenderTargetsAndUnorderedAccessViews", true);
    n += Hook(vt[110], (void*)&hk_ClearState<V>, (void**)&o_ClearState[V], "ClearState", true);
    if (g_cfg.lightTrace) {   // (27/10) quien llena el cbuffer de la luz
        n += Hook(vt[14], (void*)&hk_Map<V>, (void**)&o_Map[V], "Map", true);
        n += Hook(vt[15], (void*)&hk_Unmap<V>, (void**)&o_Unmap[V], "Unmap", true);
        n += Hook(vt[48], (void*)&hk_UpdSub<V>, (void**)&o_UpdSub[V], "UpdateSubresource", true);
    }
    if (n) { InitStep("MH_ApplyQueued (contexto)"); const MH_STATUS st = MH_ApplyQueued(); InitStep(nullptr);   // un solo congelamiento de hilos para todo el contexto
        if (st != MH_OK) Log("contexto: MH_ApplyQueued devolvio %d", (int)st); }
    if (n) Log("contexto enganchado (variante %d, %d funciones, activados juntos)", V, n);
}
static void HookContext(ID3D11DeviceContext* c, int v) {
    if (v == 0) HookContextV<0>(c); else HookContextV<1>(c);
}

static bool s_deviceHooked = false;
static bool s_confirmed = false;     // el dispositivo ya se vio en Present (es el del juego)

// el dispositivo "activo" es donde viven la textura de parametros y los recursos con nombre
static void SetActiveDevice(ID3D11Device* d) {
    std::lock_guard<std::recursive_mutex> lk(s_hookMutex);
    if (g_dev.dev == d) return;
    if (g_dev.dev) {
        // lo viejo se deja vivo a proposito (otro hilo podria estar usandolo); solo se olvida
        Log("cambio de dispositivo D3D11");
        { std::lock_guard<std::mutex> lk2(s_namedMutex); s_named.clear(); }
        g_dev.altSRV.clear(); g_dev.altTex.clear();
        g_dev.paramSRV = nullptr; g_dev.paramTex = nullptr; g_dev.imm = nullptr; g_dev.dev = nullptr;
    }
    d->AddRef();
    ID3D11DeviceContext* imm = nullptr; d->GetImmediateContext(&imm);
    ID3D11Texture1D* t = nullptr; ID3D11ShaderResourceView* v = nullptr;
    g_dev.dev = d;                       // CreateParamTex usa g_dev.dev
    CreateParamTex(&t, &v);
    g_dev.paramTex = t; g_dev.paramSRV = v; g_dev.imm = imm;
    if (imm) HookContextV<0>(imm);
    Log("dispositivo del juego: %p (nivel 0x%x)", (void*)d, (unsigned)d->GetFeatureLevel());
}

static void HookFactory(IDXGIFactory* fac);
static void HookFactoryOf(ID3D11Device* d) {
    // la fabrica DXGI que usa el juego para crear su cadena de intercambio: dispositivo -> adaptador -> fabrica
    IDXGIDevice* xd = nullptr; IDXGIAdapter* ad = nullptr; IDXGIFactory* f = nullptr;
    if (SUCCEEDED(d->QueryInterface(__uuidof(IDXGIDevice), (void**)&xd)) && xd) {
        if (SUCCEEDED(xd->GetAdapter(&ad)) && ad) {
            if (SUCCEEDED(ad->GetParent(__uuidof(IDXGIFactory), (void**)&f)) && f) { HookFactory(f); f->Release(); }
            ad->Release();
        }
        xd->Release();
    }
}
static void HookDevice(ID3D11Device* d) {
    std::lock_guard<std::recursive_mutex> lk(s_hookMutex);
    if (!s_deviceHooked) {
        s_deviceHooked = true;
        void** vt = VT(d);
        Hook(vt[11], (void*)&hk_CreateIL, (void**)&o_CreateIL, "CreateInputLayout");
        Hook(vt[23], (void*)&hk_CreateSS, (void**)&o_CreateSS, "CreateSamplerState");
        Hook(vt[12], (void*)&hk_CreateVS, (void**)&o_CreateVS, "CreateVertexShader");
        Hook(vt[15], (void*)&hk_CreatePS, (void**)&o_CreatePS, "CreatePixelShader");
        Hook(vt[18], (void*)&hk_CreateCS, (void**)&o_CreateCS, "CreateComputeShader");
        Hook(vt[27], (void*)&hk_CreateDC, (void**)&o_CreateDC, "CreateDeferredContext");
        GpuMeterHookDevice(d);   // (07/11) medidor de VRAM por dueno (CreateBuffer / CreateTexture*)
        ID3D11DeviceContext* imm = nullptr; d->GetImmediateContext(&imm);
        if (imm) { HookContextV<0>(imm); imm->Release(); }
        ID3D11DeviceContext* dc = nullptr;
        if (o_CreateDC && SUCCEEDED(o_CreateDC(d, 0, &dc)) && dc) { HookContextV<1>(dc); dc->Release(); }
        Log("dispositivo D3D11 enganchado");
    }
    if (g_cfg.optDxgi) HookFactoryOf(d);
    // el dispositivo del juego se decide al crear la cadena de intercambio (el juego crea varios de prueba)
}

// ---------------------------------------------------------------- cadena de intercambio
static void HookSwapChain(IDXGISwapChain* sc);
using PFN_CreateSC = HRESULT(STDMETHODCALLTYPE*)(IDXGIFactory*, IUnknown*, DXGI_SWAP_CHAIN_DESC*, IDXGISwapChain**);
using PFN_CreateSCHwnd = HRESULT(STDMETHODCALLTYPE*)(IDXGIFactory2*, IUnknown*, HWND, const DXGI_SWAP_CHAIN_DESC1*, const DXGI_SWAP_CHAIN_FULLSCREEN_DESC*, IDXGIOutput*, IDXGISwapChain1**);
static PFN_CreateSC o_CreateSC; static PFN_CreateSCHwnd o_CreateSCHwnd;

static IDXGISwapChain* s_gameSC = nullptr;
static void OnSwapChain(IUnknown* devUnk, IDXGISwapChain* sc) {
    if (!sc) return;
    s_gameSC = sc;
    ID3D11Device* d = nullptr;
    if (devUnk && SUCCEEDED(devUnk->QueryInterface(__uuidof(ID3D11Device), (void**)&d)) && d) {
        if (!s_deviceHooked) { Log("AVISO: el dispositivo ya existia al cargar el mod"); HookDevice(d); }
        SetActiveDevice(d);
        s_confirmed = true;
        d->Release();
    }
    if (g_cfg.optPresent) HookSwapChain(sc);
    DXGI_SWAP_CHAIN_DESC sd{}; sc->GetDesc(&sd);
    Log("cadena de intercambio del juego: %ux%u", sd.BufferDesc.Width, sd.BufferDesc.Height);
    // (26/12, Agustin: "no se si le da todo el ancho de banda de mi pc al juego") como presenta la imagen: con DISCARD / SEQUENTIAL (0 / 1,
    // modelo viejo) en ventana cada cuadro pasa por el compositor de Windows; con FLIP (3 / 4) puede ir directo a la pantalla como en Pantalla completa
    Log("cadena de intercambio del juego: efecto %d (%s), %u buffers, formato %d, banderas %X, %s, refresco %u/%u", (int)sd.SwapEffect,
        sd.SwapEffect >= 3 ? "FLIP: puede ir directo a la pantalla" : "modelo viejo: pasa por el compositor de Windows en ventana", sd.BufferCount, (int)sd.BufferDesc.Format,
        sd.Flags, sd.Windowed ? "en ventana" : "pantalla completa exclusiva", sd.BufferDesc.RefreshRate.Numerator, sd.BufferDesc.RefreshRate.Denominator);
    BorderlessEnsure(sd.OutputWindow, sd.Windowed != FALSE, sd.BufferDesc.Width, sd.BufferDesc.Height);   // (15/11) borderless.cpp
}
static HRESULT STDMETHODCALLTYPE hk_CreateSC(IDXGIFactory* f, IUnknown* dev, DXGI_SWAP_CHAIN_DESC* d, IDXGISwapChain** sc) {
    HRESULT hr = o_CreateSC(f, dev, d, sc);
    if (SUCCEEDED(hr) && sc && *sc) OnSwapChain(dev, *sc);
    return hr;
}
static HRESULT STDMETHODCALLTYPE hk_CreateSCHwnd(IDXGIFactory2* f, IUnknown* dev, HWND w, const DXGI_SWAP_CHAIN_DESC1* d,
                                                 const DXGI_SWAP_CHAIN_FULLSCREEN_DESC* fd, IDXGIOutput* o, IDXGISwapChain1** sc) {
    HRESULT hr = o_CreateSCHwnd(f, dev, w, d, fd, o, sc);
    if (SUCCEEDED(hr) && sc && *sc) OnSwapChain(dev, *sc);
    return hr;
}
static bool s_facHooked = false;
static void HookFactory(IDXGIFactory* fac) {
    std::lock_guard<std::recursive_mutex> lk(s_hookMutex);
    if (s_facHooked) return;
    s_facHooked = true;
    bool ok = Hook(VT(fac)[10], (void*)&hk_CreateSC, (void**)&o_CreateSC, "IDXGIFactory::CreateSwapChain");
    IDXGIFactory2* f2 = nullptr;
    if (SUCCEEDED(fac->QueryInterface(__uuidof(IDXGIFactory2), (void**)&f2)) && f2) {
        Hook(VT(f2)[15], (void*)&hk_CreateSCHwnd, (void**)&o_CreateSCHwnd, "IDXGIFactory2::CreateSwapChainForHwnd");
        f2->Release();
    }
    Log("ganchos de DXGI: %s", ok ? "ok" : "FALLARON (sin menu ni parametros)");
}


// ---------------------------------------------------------------- Present
// 19/10: copia de la imagen final de cada cuadro (antes del menu), como recurso con nombre "pes_frame" para las reglas
// (srv = N pes_frame): la usan los reflejos en espacio de pantalla de los ojos. Se renueva en cada Present.
static bool s_focusedNow = false;   // (15/12 wa64mk) ventana del juego al frente (teclas de la foto en 2K)
static ID3D11Texture2D* s_frameTex = nullptr; static UINT s_frameW = 0, s_frameH = 0; static DXGI_FORMAT s_frameFmt = DXGI_FORMAT_UNKNOWN;
static void FrameCopyPresent(IDXGISwapChain* sc) {
    if (!g_dev.dev || !g_dev.imm || !g_cfg.optPresent) return;
    ID3D11Texture2D* bb = nullptr; if (FAILED(sc->GetBuffer(0, __uuidof(ID3D11Texture2D), (void**)&bb)) || !bb) return;
    D3D11_TEXTURE2D_DESC bd; bb->GetDesc(&bd);
    if (bd.SampleDesc.Count != 1) { bb->Release(); return; }
    DXGI_FORMAT fmt = bd.Format;
    switch (fmt) {   // formatos typeless: vista con el equivalente UNORM
        case DXGI_FORMAT_R8G8B8A8_TYPELESS: fmt = DXGI_FORMAT_R8G8B8A8_UNORM; break;
        case DXGI_FORMAT_B8G8R8A8_TYPELESS: fmt = DXGI_FORMAT_B8G8R8A8_UNORM; break;
        case DXGI_FORMAT_R10G10B10A2_TYPELESS: fmt = DXGI_FORMAT_R10G10B10A2_UNORM; break;
        case DXGI_FORMAT_R16G16B16A16_TYPELESS: fmt = DXGI_FORMAT_R16G16B16A16_FLOAT; break;
        default: break;
    }
    if (!s_frameTex || s_frameW != bd.Width || s_frameH != bd.Height || s_frameFmt != bd.Format) {
        ID3D11ShaderResourceView* oldSrv = nullptr;
        { std::lock_guard<std::mutex> lk(s_namedMutex); auto& r = s_named["pes_frame"]; oldSrv = r.srv; r.srv = nullptr; r.failed = false; }
        if (oldSrv) oldSrv->Release();
        if (s_frameTex) { s_frameTex->Release(); s_frameTex = nullptr; }
        D3D11_TEXTURE2D_DESC td = bd; td.BindFlags = D3D11_BIND_SHADER_RESOURCE; td.MiscFlags = 0; td.Usage = D3D11_USAGE_DEFAULT; td.CPUAccessFlags = 0; td.MipLevels = 1; td.ArraySize = 1;
        if (SUCCEEDED(g_dev.dev->CreateTexture2D(&td, nullptr, &s_frameTex)) && s_frameTex) {
            D3D11_SHADER_RESOURCE_VIEW_DESC vd{}; vd.Format = fmt; vd.ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2D; vd.Texture2D.MipLevels = 1;
            ID3D11ShaderResourceView* v = nullptr;
            if (SUCCEEDED(g_dev.dev->CreateShaderResourceView(s_frameTex, &vd, &v)) && v) { std::lock_guard<std::mutex> lk(s_namedMutex); s_named["pes_frame"].srv = v; }
            else { s_frameTex->Release(); s_frameTex = nullptr; }
            Log("pes_frame: copia del cuadro %ux%u fmt %d: %s", bd.Width, bd.Height, (int)bd.Format, s_frameTex ? "ok" : "NO SE PUDO CREAR");
        }
        s_frameW = bd.Width; s_frameH = bd.Height; s_frameFmt = bd.Format;
    }
    if (s_frameTex) g_dev.imm->CopyResource(s_frameTex, bb);
    bb->Release();
}
// 19/10: CAPTURA AUTOMATICA en partido: cada N segundos guarda la imagen final (jpg) en PES21FX\capturas\ y una linea en
// capturas\luz.txt con la luz de la escena (sol, color, exposicion, niebla) y los parametros del mod. Sirve para calibrar
// la luz sin que el usuario tenga que sacar capturas. [PES21FX] auto_captura = 1, auto_captura_seg, auto_captura_max
static float ReadElev(const std::vector<float>& L, const std::vector<float>& S, float* azOut) {
    // m_lightDir0 (b3) esta en espacio de vista; se pasa a mundo con m_view (b2: offset 32 floats; fila j = eje j de la camara
    // en el mundo), como la fila 111. (26/10) antes se hacia el producto con la fila 1 (eje de la camara en mundo) contra la
    // luz en vista: mezclaba espacios y la altura cambiaba con la inclinacion de la camara
    if (L.size() < 4 || S.size() < 48) { if (azOut) *azOut = 0; return 0; }
    float lx = L[0], ly = L[1], lz = L[2]; float n = sqrtf(lx * lx + ly * ly + lz * lz); if (n < 1e-6f) return 0; lx /= n; ly /= n; lz /= n;
    const float* M = &S[32];
    float wx = lx * M[0] + ly * M[4] + lz * M[8], wy = lx * M[1] + ly * M[5] + lz * M[9], wz = lx * M[2] + ly * M[6] + lz * M[10];
    if (wy < 0) { wx = -wx; wy = -wy; wz = -wz; }
    float e = asinf(std::clamp(wy, -1.f, 1.f)) * 57.2958f;
    if (azOut) { *azOut = atan2f(wx, wz) * 57.2958f; if (*azOut < 0) *azOut += 360.f; }
    return e;
}
// (20/10) capturas A/B: con auto_captura_ab = 1, en cada captura se guarda ademas un par: A = todo como esta, B = el mismo
// cuadro (3 despues) con UN grupo del menu apagado (su interruptor), ciclando por todos los grupos activos. Asi se ve el
// efecto real de cada funcion en la misma escena sin que nadie toque el menu. capturas\ab\HHMMSS_<grupo>_A.jpg / _B.jpg
struct ABState { bool on = false; int idx = -1, comp = 0; float prev = 0; int frames = 0; int stage = 0; std::wstring base; std::string title; };   // stage 1 = esperando B, 2 = esperando A2
static ABState s_ab; static int s_abNext = 0;
static std::wstring SlugW(const std::string& t) {
    std::wstring o; for (unsigned char ch : t) { if (o.size() >= 28) break; if (isalnum(ch)) o += (wchar_t)tolower(ch); else if (ch == ' ' || ch == '_' || ch == '-') { if (!o.empty() && o.back() != L'_') o += L'_'; } }
    while (!o.empty() && o.back() == L'_') o.pop_back(); return o.empty() ? L"grupo" : o;
}
// (02/12 g, Agustin: "las vistas debugs y la prueba automatica es pobre y no te ayuda a mejorar") SERIE DE COMPARACION: lo que sirvio de
// verdad fueron dos fotos automaticas de la misma escena con una opcion prendida y apagada (el las habia tocado a mano con la camara
// quieta). Ahora lo hace el mod: con auto_captura_ab = 1 y una lista en capturas\comparar.txt (una variante por linea:
//   nombre | w95=0, x94=2
// ), despues de cada captura automatica aplica cada variante 10 cuadros (linea 'cuadros | N'; el TAA del juego necesita varios), guarda
// capturas\ab\HHMMSS_NN_nombre.jpg, devuelve los valores y sigue con la proxima; al final HHMMSS_99_igual.jpg (igual a la normal
// si la camara no se movio). La foto normal HHMMSS_solNN.jpg es la referencia. No arranca con el menu abierto (no se guardan valores
// de prueba en el ini) y la lista reemplaza al ciclo por grupos de la captura A/B de antes.
struct SerieSet { int idx, comp; float val; };
struct SerieVar { std::string name; std::vector<SerieSet> set; };
static std::vector<SerieVar> s_serie; static bool s_serieLoaded = false; static int s_serieWait = 10;   // cuadros por variante (linea 'cuadros | N' de la lista)
struct SerieRun { bool on = false, applied = false; size_t i = 0; int frames = 0, tries = 0; std::wstring base; std::vector<float> prev; };
static SerieRun s_sr;
static void SerieLoad() {
    if (s_serieLoaded) return; s_serieLoaded = true;
    FILE* f = _wfopen((g_cfg.baseDir + L"capturas\\comparar.txt").c_str(), L"rb"); if (!f) return;
    char ln[512];
    while (fgets(ln, sizeof ln, f) && s_serie.size() < 24) {
        char* bar = strchr(ln, '|'); if (!bar || ln[0] == ';' || ln[0] == '#') continue;
        SerieVar v; v.name.assign(ln, (size_t)(bar - ln)); while (!v.name.empty() && (v.name.back() == ' ' || v.name.back() == '\t')) v.name.pop_back();
        if (v.name == "cuadros") { s_serieWait = (std::min)((std::max)(atoi(bar + 1), 3), 60); continue; }
        for (char* q = bar + 1; *q; ) {
            while (*q == ' ' || *q == ',' || *q == '\t' || *q == '\r' || *q == '\n') q++;
            if (!*q) break;
            const char c0 = (char)tolower((unsigned char)*q); const int comp = c0 == 'x' ? 0 : c0 == 'y' ? 1 : c0 == 'z' ? 2 : c0 == 'w' ? 3 : -1;
            if (comp < 0) break;
            char* e = nullptr; long idx = strtol(q + 1, &e, 10); if (e == q + 1) break;
            while (*e == ' ') e++;
            if (*e != '=') break;
            char* e2 = nullptr; float val = strtof(e + 1, &e2); if (e2 == e + 1) break;
            if (idx >= 0 && idx < kParamCount) v.set.push_back({ (int)idx, comp, val });
            q = e2;
        }
        if (!v.name.empty() && !v.set.empty()) s_serie.push_back(v);
    }
    fclose(f);
    Log("captura en serie: %d variantes en capturas\\comparar.txt%s", (int)s_serie.size(), g_cfg.autoCapAB ? "" : " (auto_captura_ab = 0: no se usan)");
}
static bool SerieStep(ID3D11Texture2D* frame) {   // true = la serie esta en curso (no se hace nada mas en este Present)
    if (!s_sr.on) return false;
    const int kWait = s_serieWait;
    if (!s_sr.applied) {
        const SerieVar& v = s_serie[s_sr.i]; s_sr.prev.clear();
        for (const SerieSet& a : v.set) { s_sr.prev.push_back(g_cfg.live[a.idx][a.comp]); g_cfg.live[a.idx][a.comp] = a.val; }
        s_sr.applied = true; s_sr.frames = 0; return true;
    }
    if (++s_sr.frames < kWait) return true;
    EnsureComInit();
    if (s_sr.i < s_serie.size()) {
        const SerieVar& v = s_serie[s_sr.i];
        wchar_t nn[16]; swprintf(nn, 16, L"_%02d_", (int)s_sr.i + 1);
        if (!AsyncShot(frame, s_sr.base + nn + SlugW(v.name) + L".jpg") && ++s_sr.tries <= 10) { s_sr.frames = kWait - 2; return true; }   // sin lugar: se reintenta en 2 cuadros (10 veces)
        for (size_t k = 0; k < v.set.size() && k < s_sr.prev.size(); k++) g_cfg.live[v.set[k].idx][v.set[k].comp] = s_sr.prev[k];
        s_sr.prev.clear(); s_sr.i++; s_sr.frames = 0; s_sr.tries = 0;
        s_sr.applied = s_sr.i >= s_serie.size();   // la ultima: solo esperar y sacar la de control
        return true;
    }
    AsyncShot(frame, s_sr.base + L"_99_igual.jpg");
    s_sr = SerieRun(); return true;
}
void AutoCapturePresent(ID3D11Texture2D* frame) {
    static double last = 0; static int count = 0; static bool dirOk = false;
    if (!g_cfg.autoCap || !frame || !g_dev.imm) return;
    if (PruebaRunning() && !s_sr.on && !s_ab.on) return;   // (03/12 sg9jj5) durante la prueba completa / por tema no hay fotos automaticas ni series: cambian valores en medio de una medicion
    if (SerieStep(frame)) return;
    if (s_ab.on) {   // (20/10) A -> B (grupo apagado 3 cuadros) -> A2 (prendido de nuevo 3 cuadros): si A y A2 difieren, la camara se movio
        if (++s_ab.frames >= 3) {
            EnsureComInit(); s_ab.frames = 0;
            if (s_ab.stage == 1) {
                HRESULT hr = AsyncShot(frame, s_ab.base + L"_B.jpg") ? S_OK : E_FAIL;
                if (s_ab.idx >= 0) g_cfg.live[s_ab.idx][s_ab.comp] = s_ab.prev;
                if (FAILED(hr)) { Log("captura A/B: no se pudo guardar B (0x%08x)", (unsigned)hr); s_ab = ABState(); }
                else s_ab.stage = 2;
            } else {
                AsyncShot(frame, s_ab.base + L"_A2.jpg");
                s_ab = ABState();
            }
        }
        return;
    }
    if (g_cfg.live[93][3] < 0.5f) return;                 // solo en partido
    double t = Now(); if (t - last < g_cfg.autoCapSec) return; last = t;
    if (count >= g_cfg.autoCapMax) return;
    std::wstring dir = g_cfg.baseDir + L"capturas"; if (!dirOk) { CreateDirectoryW(dir.c_str(), nullptr); CreateDirectoryW((dir + L"\\ab").c_str(), nullptr); dirOk = true; }
    static int cycle = 0; cycle++;
    SerieLoad();
    if (g_cfg.autoCapAB && s_serie.empty() && (cycle & 1) && !g_cfg.groups.empty()) {   // un ciclo si, uno no: la captura normal (con luz.txt) sigue
        // siguiente grupo con interruptor prendido (no diagnostico, no ropa: esa necesita recompilar)
        // orden: primero Iluminacion, despues Cara / Piel / Cancha, despues el resto
        static std::vector<int> order; if (order.size() != g_cfg.groups.size()) { order.clear();
            auto pri = [](const std::string& sec) { if (sec.rfind("Ilumin", 0) == 0) return 0; if (sec.rfind("Cara", 0) == 0 || sec.rfind("Piel", 0) == 0 || sec.rfind("Cancha", 0) == 0 || sec.rfind("Sombras", 0) == 0) return 1; return 2; };
            for (int p = 0; p < 3; p++) for (int i = 0; i < (int)g_cfg.groups.size(); i++) if (pri(g_cfg.groups[i].section) == p) order.push_back(i); }
        int n = (int)order.size(); int pick = -1;
        for (int k = 0; k < n; k++) { int gi = order[(s_abNext + k) % n]; const MenuGroup& g = g_cfg.groups[gi];
            if (g.tIdx < 0 || g.tIdx >= kParamCount) continue; if (g.section.rfind("Diagn", 0) == 0 || g.section.rfind("Ropa", 0) == 0) continue;
            if (g_cfg.live[g.tIdx][g.tComp] < 0.5f) continue; pick = gi; s_abNext = (s_abNext + k + 1) % n; break; }
        if (pick >= 0) {
            const MenuGroup& g = g_cfg.groups[pick];
            SYSTEMTIME st; GetLocalTime(&st); wchar_t nm[64]; swprintf(nm, 64, L"%02d%02d%02d_", st.wHour, st.wMinute, st.wSecond);
            s_ab.base = dir + L"\\ab\\" + nm + SlugW(g.title);
            EnsureComInit();
            HRESULT hr = AsyncShot(frame, s_ab.base + L"_A.jpg") ? S_OK : E_FAIL;
            if (SUCCEEDED(hr)) { s_ab.on = true; s_ab.stage = 1; s_ab.idx = g.tIdx; s_ab.comp = g.tComp; s_ab.prev = g_cfg.live[g.tIdx][g.tComp]; s_ab.frames = 0; s_ab.title = g.title; g_cfg.live[g.tIdx][g.tComp] = 0.0f;
                static bool said = false; if (!said) { said = true; Log("captura A/B: pares en capturas\\ab\\ (A = todo, B = un grupo apagado), primero '%s'", g.title.c_str()); }
                return; }
        }
    }
    std::vector<float> L, S; bool lok = NamedCBRead("LightCB", L), sok = NamedCBRead("SceneCB", S);
    float az = 0, el = lok && sok ? ReadElev(L, S, &az) : 0;
    SYSTEMTIME st; GetLocalTime(&st);
    wchar_t name[128]; const char* camN = CamNombreCorto();   // (15/12 eupfdr) en la repeticion el nombre lleva la camara: 213501_sol34_cam-baja.jpg
    if (camN) swprintf(name, 128, L"%02d%02d%02d_sol%02.0f_cam-%hs.jpg", st.wHour, st.wMinute, st.wSecond, el, camN);
    else swprintf(name, 128, L"%02d%02d%02d_sol%02.0f.jpg", st.wHour, st.wMinute, st.wSecond, el);
    EnsureComInit();
    HRESULT hr = AsyncShot(frame, dir + L"\\" + name) ? S_OK : E_FAIL;   // (20/10) asincronica: sin tiron
    if (FAILED(hr)) { Log("captura automatica: no se pudo guardar (0x%08x)", (unsigned)hr); return; }
    count++;
    FILE* f = _wfopen((dir + L"\\luz.txt").c_str(), L"ab");
    if (f) {
        fprintf(f, "%02d:%02d:%02d | %ls | ", st.wHour, st.wMinute, st.wSecond, name);
        if (lok && L.size() >= 12) fprintf(f, "sol elev=%.1f az=%.0f dir=(%.3f %.3f %.3f) color0=(%.0f %.0f %.0f %.2f) color1=(%.0f %.0f %.0f) | ", el, az, L[0], L[1], L[2], L[4], L[5], L[6], L[7], L[8], L[9], L[10]);
        else fprintf(f, "sin LightCB | ");
        if (sok && S.size() >= 120) fprintf(f, "exposure=(%.4g %.4g %.4g %.4g) fog=(%.3f %.3f %.3f) fogP=(%.3g %.3g %.3g %.3g) | ", S[92], S[93], S[94], S[95], S[108], S[109], S[110], S[96], S[97], S[98], S[99]);
        else fprintf(f, "sin SceneCB | ");
        const auto& p = g_cfg.live;
        fprintf(f, "mod: sol z4=%.2f w4=%.2f curva x65=%.0f (%.2f %.2f %.2f) amb(%.2f %.2f) niebla(%.2f %.2f) calidez %.2f azul %.2f | cielo w47=%.0f x47=%.2f | rebote w42=%.0f x42=%.2f | sssss w95=%.0f | brillo piel w103=%.0f | pupila %.2f",
            p[4][2], p[4][3], p[65][0], p[65][1], p[65][2], p[65][3], p[66][0], p[66][1], p[66][2], p[66][3], p[67][0], p[67][1], p[47][3], p[47][0], p[42][3], p[42][0], p[95][3], p[103][3], p[93][0]);
        // (20/10) el medidor de luz en la misma linea
        fprintf(f, " | %s\n", LightMeterSummary().c_str());
        fclose(f);
    }
    if (count == 1) Log("captura automatica: primera imagen en capturas\\ (cada %.0f s, maximo %d)", g_cfg.autoCapSec, g_cfg.autoCapMax);
    if (g_cfg.autoCapAB && !s_serie.empty() && !g_menuOpen.load()) {   // (02/12 g) la serie de comparacion de esta captura
        wchar_t nm[32]; swprintf(nm, 32, L"\\ab\\%02d%02d%02d", st.wHour, st.wMinute, st.wSecond);
        s_sr = SerieRun(); s_sr.on = true; s_sr.base = dir + nm;
    }
}
static HRESULT STDMETHODCALLTYPE hk_Present(IDXGISwapChain* sc, UINT sync, UINT flags) {
    const uint64_t pfT0 = __rdtsc(); MarcaInicio();   // (13/11) rendimiento: tiempo del mod en Present y espera dentro del Present original (perfrec.cpp)
    ++t_perfDepth;   // lo que el mod dibuja en Present (menu, pasto, copias) cuenta como "mod en Present", no como dibujos
    ID3D11Device* d = nullptr;
    if (SUCCEEDED(sc->GetDevice(__uuidof(ID3D11Device), (void**)&d)) && d) {
        if (!s_deviceHooked) {   // el juego creo el dispositivo antes que nosotros
            Log("AVISO: el dispositivo ya existia al cargar el mod; los shaders creados antes no se reemplazan");
            HookDevice(d);
        }
        if (g_dev.dev != d) SetActiveDevice(d);
        s_confirmed = true;
        d->Release();
    }
    static bool first = true;
    if (first) { first = false; Log("primer Present (%d shaders propios activos)", g_replacedCount.load()); }
    {   // liberar shaders viejos de una recarga anterior
        std::lock_guard<std::mutex> lk(s_releaseMutex);
        const double now = Now();
        for (auto* p : s_deferredRelease) s_aged.push_back({ p, now });
        s_deferredRelease.clear();
        size_t k = 0;
        for (auto& a : s_aged) { if (now - a.t > 30.0) a.p->Release(); else s_aged[k++] = a; }
        s_aged.resize(k);
    }
    DXGI_SWAP_CHAIN_DESC sd; sc->GetDesc(&sd);
    g_bbW = sd.BufferDesc.Width; g_bbH = sd.BufferDesc.Height;
    s_focusedNow = GetForegroundWindow() == sd.OutputWindow;
    PollKeys(s_focusedNow);
    // copias de cbuffers de luz que no se renovaron en el ultimo cuadro (menus 3D, editor, pre-partido: no corre la
    // pasada de luz del sol): se ponen en cero para que los efectos que las leen se apaguen en vez de usar el sol
    // del ultimo partido
    {
        int now = s_presentNo.fetch_add(1); g_drawOrder = 0;
        std::lock_guard<std::mutex> lk(s_namedMutex);
        // (20/10) el juego tiene 21 variantes de la pasada de luz del sol (sombras / tipo de camara); las 7 reemplazadas copian
        // LightCB y las otras 14 copian LightCBAlt. Si en el cuadro no corrio ninguna de las 7 (primeros planos, algunas
        // camaras de repeticion), LightCB se rellena con la copia alternativa en vez de apagarse: el sol sigue llegando a
        // la composicion, el tonemap y la DLL en todas las camaras.
        { auto a = s_named.find("LightCBAlt"), m = s_named.find("LightCB");
          if (a != s_named.end() && m != s_named.end() && a->second.buf && m->second.buf && a->second.copied >= now - 1 && m->second.copied < now - 1 && g_dev.imm) {
              D3D11_BUFFER_DESC da, dm; a->second.buf->GetDesc(&da); m->second.buf->GetDesc(&dm);
              if (da.ByteWidth == dm.ByteWidth) { g_dev.imm->CopyResource(m->second.buf, a->second.buf); m->second.copied = now; m->second.cleared = false; g_lightAltFrames++; }
          } }
        // (24/10 g) w44: la pasada de luz del sol corrio hace poco (partido). Sin ella (menus 3D, editor, previa) el juego ilumina
        // con un mapa esferico de estudio a media resolucion y los kits dejan su detalle fino (ver 55297925)
        { auto m2 = s_named.find("LightCB"), a2 = s_named.find("LightCBAlt");
          const bool sun = (m2 != s_named.end() && m2->second.copied >= now - 30) || (a2 != s_named.end() && a2->second.copied >= now - 30);
          g_cfg.live[44][3] = sun ? 1.0f : 0.0f; }
        for (auto& kv : s_named) {
            NamedRes& r = kv.second;
            if (!r.buf || r.cleared || kv.first.find("Light") == std::string::npos) continue;
            if (r.copied >= now - 1) continue;
            D3D11_BUFFER_DESC bd; r.buf->GetDesc(&bd);
            static std::vector<char> zeros; if (zeros.size() < bd.ByteWidth) zeros.assign(bd.ByteWidth, 0);
            if (g_dev.imm) { g_dev.imm->UpdateSubresource(r.buf, 0, nullptr, zeros.data(), 0, 0); r.cleared = true; }
        }
    }
    MarcaPresent("entrada (teclas, buffers de luz)");
    GpuMeterPresent();  // (07/11) medidor de VRAM y de ms de GPU: lectura de consultas, marca del cuadro, log cada 10 s
    MarcaPresent("medidor de la placa");
    SunPassPresent();   // (25/10) variantes de la luz del sol: log de cambios
    LightTraceSummary();   // (27/10) quien llena el cbuffer de la luz
    UpdateTimeParams();
    SSGIPresent(s_presentNo.load());
    MarcaPresent("tiempo y rebote");
    LightMeterPresent();
    MarcaPresent("medidor de luz");
    RastroPresent();    // (08/11 i) rastro del motor: ganchos en el primer Present (rastro = 1)
    RastroEventosPresent();   // (08/11) eventos del partido para los gestos del publico (fila 394)
    { static ULONGLONG t = 0; ULONGLONG n = GetTickCount64(); if (n - t > 10000) { t = n; RastroFlush(false); } }
    FaceInjectPresent();   // (09/11) matrices del rig: donde se arma la cara (solo mide, expr_inyeccion)
    SolEditorPresent();   // (09/11) sol real del editor: ganchos (primer Present), aplicar pendiente, log cada 10 s
    BancaPresent();     // (16/11 8z607v) banco de suplentes paso 1: ganchos en el primer Present, registro
    RedesPresent();     // (13/11 sk9ema) redes de los arcos con el viento unico (ganchos en el primer Present)
    BanderinPresent();  // (14/11 sk9ema) banderin del corner: simula la tela y sube pes_flag (despues de UpdateTimeParams: filas 494 / 157 de este cuadro)
    PersonaCercaPresent();   // (27/12 tc7k1c) personas pegadas a la camara (fila 910)
    PasadasPresent();   // (31/12 tc7k1c) lista y costo de las pasadas del motor (/api/pasadas)
    SombraMotorPresent();   // (31/12 tc7k1c) sombra del estadio del motor (fila 913)
    MarcaPresent("ganchos del motor y partido");
    ReboteMotorPresent();   // (27/12 tc7k1c) rebote del estadio del motor (fila 908)
    DofPresent();        // (13/12 hpl6ke) lente del desenfoque de profundidad del motor (fila 630) para el bokeh
    FilmTonePresent();   // (10/12 wn91iz) tabla de color con la curva filmica del motor (fila 620)
    CamHookPresent();   // (23/10) camara del motor: ganchos (primer Present), cortes de camara -> 160, log
    MotorPagePresent();   // (11/11) Motor en tiempo real: filas nativas en el estudio 3D (motorpage.cpp)
    MenuMousePresent();   // (11/11 3icxbh) mouse en los menus nativos del juego: ganchos (primer Present), log
    TiempoPresent();    // (31/10) camara lenta: ganchos (visor del editor / reloj del partido, primer Present), 343.w, log
    SolLuzPresent();    // (09/11) sol real del motor en el editor (w378 / w392 -> zfx_SolEditor), z393
    CmdListGuardPresent();
    MarcaPresent("camara, tiempo y listas");
    MouthDrawDiagPresent();   // (09/11) diagnostico del recuadro de la boca (un cuadro cada 10 s)
    StateCachePresent();   // (08/11) estados del mod por descripcion (statecache.cpp)
    RelWatchPresent();   // (08/11 g) quien suelta la ultima referencia de cada estado (cierre 11:19 en LUCDeferDeletion)   // (08/11) locks de las listas de comandos del juego con tope de espera (cuelgues del editor)
    FreeCamPresent();   // (1/11) camara libre: gancho a la camara del visor del editor (primer Present), log
    CharTrackPresent();    // (24/10) personajes: que jugador es cada esqueleto (ganchos en el primer Present, log)
    SkinDiagPresent();     // (24/10) tono de piel: diagnostico de los dibujos de personajes (w184)
    SkinTonePresent();     // (24/10) tono de piel por jugador: guardado y vista previa en el menu Fisico
    EditorBgPresent();   // (08/11 qk2yxa) x424: cuadro nuevo, el fondo vuelve a ir antes de la escena
    { GpuZoneScope gz_(g_dev.imm, kGzGlass); GlassPresent(); }        // (24/10) vidrio de los menus: lectura de lo anotado por el PS y plan de copias del fondo
    MarcaPresent("camara libre, tono, vidrio");
    MuscleHookPresent();   // (23/10) musculatura: ganchos a los huesos de musculo del motor (primer Present)
    { TironTramo tr_("expresiones"); ExprPresent(); }         // (31/10) expresiones faciales: mallas de cara nuevas (cabeza en la paleta)
    MarcaPresent("expresiones");
    WrPlayerPresent();     // (10/11) arrugas por jugador
    CaraPielPresent();     // (24/12) caras convertidas con el shader de piel: resumen
    FaceTessPresent();     // (04/11 b) teselacion de la cara: resumen
    MarcaPresent("arrugas y cara");
    { TironTramo tr_("cuerpo"); GpuZoneScope gz_(g_dev.imm, kGzBody); BodyPresent(); }         // (25/10) la ropa contra el cuerpo real: mallas de piel nuevas, cuadro nuevo
    MarcaPresent("cuerpo");
    MouthMaskPresent();    // (04/11 boca) mascara del interior de la boca: limpiar para el cuadro siguiente
    { TironTramo tr_("grosor de piel"); SkinThkPresent(); SkinBakePresent(); }      // (14/12 tc7k1c) grosor horneado de la piel: limpiar para el cuadro siguiente
    { TironTramo tr_("pelo"); HairStrandPresent(); }   // (14/12 q6o44g) buffer de hebras del pelo: limpiar para el cuadro siguiente, fila 639
    MarcaPresent("boca, grosor, pelo");
    ArmsPresent();         // (27/10) brazos de TorsoBody para las caras reales: huellas de los torsos del juego, claves del cuadro
    { static unsigned s_noShirt = 1000; s_noShirt = g_shirtSeen.exchange(false) ? 0 : (std::min)(s_noShirt + 1, 1000u);   // (27/10 c) fila 320.z: camisetas en los ultimos 30 Present
      // (27/10 d) en el menu Fisico el jugador se ve sin camiseta: aunque haya camisetas de otros modelos, el torso va entero
      // (si no, el pecho se hunde x320 mm debajo del cuello y de los hombros, que no se mueven, y queda un escalon)
      const bool fis = MusclePhysiqueActive();
      const float on = (s_noShirt < 30 && !fis) ? 1.0f : 0.0f;
      if (on != g_cfg.live[320][2]) Log("torso bajo la camiseta: %s", on > 0.5f ? "hay camisetas en escena (el torso se mete x320 mm)" : fis ? "menu Fisico (torso entero)" : "sin camisetas en escena (torso entero)");
      g_cfg.live[320][2] = on; }
    GrassFrameBoundary(flags);   // (26/10 d) pasto: limite del cuadro (reclamo en la GPU, x63) ANTES de subir t120
    MarcaPresent("brazos, torso, borde del pasto");
    { TironTramo tr_("SSS en textura"); SkinTexPresent(); }      // (13/12 tc7k1c) SSS en la textura: difusion del cuadro, cuadros del siguiente y fila 626.z ANTES de subir t120
    MarcaPresent("SSS en textura");
    { TironTramo tr_("estadio"); EstadioPresent(); }      // (24/12 tc7k1c) el estadio en los rayos: lectura, cuenta de a poco y filas 892 / 893 ANTES de subir t120
    MarcaPresent("estadio");
    { TironTramo tr_("rayos"); RtShadowPresent(); }     // (19/12 kwjiz1) puente DX12: eleccion de los jugadores del cuadro siguiente, fila 801 ANTES de subir t120
    MarcaPresent("rayos (eleccion)");
    HeadShadowKitPresent();   // (24/12 vcc50i) ropa con fisica en la sombra: orden comprobado y fila 883
    { TironTramo tr_("sombra de cabeza"); HeadShadowPresent(); }   // (27/10 c) sombra de la cabeza: cabezas elegidas, cajas y filas 310 / 316..319 ANTES de subir t120
    MarcaPresent("sombra de cabeza");
    MotorLinkPresent();    // (11/11 3icxbh) Motor en tiempo real: pedido del modulo de Sider -> fila 429, ANTES de subir t120
    UploadParams();
    MarcaPresent("subir valores");
    { TironTramo tr_("shaders"); WatchShaderFolder(); ReloadPump(); }
    MarcaPresent("carpeta de shaders");
    PollMatch();
    CatalogPresent();
    LodPresent();
    ExeDumpPresent();
    ExePatchPresent();
    GrassDistPresent();
    MarcaPresent("partido, catalogo, lod");
    { GpuZoneScope gz_(g_dev.imm, kGzPitchWear); PitchWearPresent(flags); }
    MarcaPresent("desgaste de la cancha");
    PublicoPresent();   // (08/11) gestos del publico: sube el buffer que calcula el hilo de la CPU (fila 394)
    { TironTramo tr_("pasto"); GpuZoneScope gz_(g_dev.imm, kGzGrass); GrassPresent(); }
    MarcaPresent("pasto");
    { TironTramo tr_("mapas de caras"); GpuZoneScope gz_(g_dev.imm, kGzFaceGen); FaceGenPresent(); }
    MarcaPresent("mapas de caras");
    { TironTramo tr_("caras en alta"); GpuZoneScope gz_(g_dev.imm, kGzCarasHd); CarasHdPresent(); CaraMallaPresent(); }
    MarcaPresent("caras en alta");
    KitsHdPresent();   // (13/12 359zia) kits en alta: huella, volcado, catalogo y carga   // (08/11 p) cara con mas poligonos
    InspectPresent();
    { GpuZoneScope gz_(g_dev.imm, kGzFrameCopy); FrameCopyPresent(sc); }   // antes del menu, para que el menu no se refleje en los ojos
    AsyncShotPresent();
    { GpuZoneScope gz_(g_dev.imm, kGzRing); RingPresent(sc); }       // (24/10 e) aro del musculo sobre la imagen final (antes de las capturas y del menu)
    SuperShotPresent(s_frameTex, s_focusedNow);   // (15/12 wa64mk) foto en 2K (Ctrl + Alt + K)
    if (!SuperShotBusy()) AutoCapturePresent(s_frameTex);   // durante la foto en 2K no: la serie A/B cambia opciones
    CuadroPresent();   // (25/12 tc7k1c) grabador de dibujos: escribe el dibujo tomado dos cuadros antes
    PanelPresent(s_frameTex);   // (08/11) panel en vivo: recargas pedidas por HTTP y capturas (panel.cpp)
    MarcaPresent("capturas y panel");
    FisicoCapturePresent(s_frameTex);   // (26/10 c) paginas del menu Fisico
    RevisionPresent(s_frameTex);   // (22/12 tc7k1c) revision de sistemas (2 s) y prueba de una tarjeta (revision.cpp)
    DebugVistaPresent(s_frameTex);   // (14/12 tc7k1c) vistas de depuracion con texto: lee el cuadro para el % de pantalla de cada color (debugvista.cpp)
    PruebaPresent(sc, s_frameTex); PruebaFotoPresent(s_frameTex);   // (30/11 sg9jj5) prueba completa y foto con datos (pruebacompleta.cpp)
    MenuTestPresent(sc, s_frameTex);   // (08/11) prueba automatica v2: mide, fotografia y escribe PES21FX/diagnostico/<fecha>/ (OJO: nunca terminar un comentario // con barra invertida: continua la linea y se come la siguiente)
    MotorExtraPresent(sc);   // (15/11 q) vista extra del Motor: guarda la imagen de la camara extra y deja en pantalla la principal
    DbgInvPresent();
    MarcaPresent("vistas de prueba");
    { TironTramo tr_("menu"); GpuZoneScope gz_(g_dev.imm, kGzOverlay); OverlayPresent(sc); }
    MarcaPresent("menu");
    PruebaAfterOverlay(sc);   // (20/12) la captura CON los datos en pantalla (vista Debug real)
    --t_perfDepth;
    const uint64_t pfT1 = __rdtsc();
    HRESULT hrP = o_Present(sc, sync, flags);
    { const uint64_t pfT2 = __rdtsc(); PerfPresent(sc, sync, pfT0, pfT1, pfT2); TironPresent(pfT0, pfT1, pfT2); }
    if (hrP == DXGI_ERROR_DEVICE_REMOVED || hrP == DXGI_ERROR_DEVICE_RESET) {   // (08/11 e) placa reiniciada (TDR)
        ID3D11Device* d = g_dev.dev; HRESULT rr = d ? d->GetDeviceRemovedReason() : hrP;
        OnDeviceLost((unsigned)(FAILED(rr) ? rr : hrP));
    }
    return hrP;
}
void OverlayResize();
static HRESULT STDMETHODCALLTYPE hk_Resize(IDXGISwapChain* sc, UINT n, UINT w, UINT h, DXGI_FORMAT f, UINT fl) {
    OverlayResize();
    return o_Resize(sc, n, w, h, f, fl);
}
// Present se engancha cambiando el puntero de la vtable (lo mismo que hacen Sider y cloth-mod):
// asi la cadena queda juego -> ... -> nosotros -> lo que habia antes, sin pisar a nadie
static bool s_scHooked = false;
static void PatchSlot(void** slot, void* fn, void** orig) {
    DWORD old;
    if (!VirtualProtect(slot, sizeof(void*), PAGE_EXECUTE_READWRITE, &old)) return;
    *orig = *slot; *slot = fn;
    VirtualProtect(slot, sizeof(void*), old, &old);
}
static std::string ModOf(void* p) {
    HMODULE m = nullptr; char n[MAX_PATH] = "?";
    if (GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, (LPCSTR)p, &m))
        GetModuleFileNameA(m, n, MAX_PATH);
    const char* b = strrchr(n, '\\'); return b ? b + 1 : n;
}
static void HookSwapChain(IDXGISwapChain* sc) {
    std::lock_guard<std::recursive_mutex> lk(s_hookMutex);
    if (s_scHooked) return;
    s_scHooked = true;
    void** vt = VT(sc);
    Log("Present antes de nosotros: %s", ModOf(vt[8]).c_str());
    PatchSlot(&vt[8], (void*)&hk_Present, (void**)&o_Present);
    PatchSlot(&vt[13], (void*)&hk_Resize, (void**)&o_Resize);
    Log("Present enganchado");
}

// cada ~1 s se mira si algun shader cambio en disco (fecha y cantidad); si cambio, se recompila solo ese cambio
void WatchShaderFolder() {
    static double next = 0; static ULONGLONG lastSig = 0;
    double t = Now(); if (t < next) return; next = t + 1.0;
    WIN32_FIND_DATAW fd; ULONGLONG sig = 0; int n = 0;
    const wchar_t* masks[2] = { L"shaders\\*_replace.txt", L"shaders\\*.hlsli" };
    for (int mi = 0; mi < 2; mi++) {
        HANDLE h = FindFirstFileW((g_cfg.baseDir + masks[mi]).c_str(), &fd);
        if (h == INVALID_HANDLE_VALUE) continue;
        do { ULONGLONG w = ((ULONGLONG)fd.ftLastWriteTime.dwHighDateTime << 32) | fd.ftLastWriteTime.dwLowDateTime; sig ^= w * 0x9E3779B97F4A7C15ULL + (++n); } while (FindNextFileW(h, &fd));
        FindClose(h);
    }
    if (sig == 0) return;
    if (lastSig == 0) { lastSig = sig; return; }
    if (sig != lastSig) { lastSig = sig; Log("cambio en la carpeta de shaders: se prepara en segundo plano y despues se recarga"); ReloadShaders(); }
}

// (22/12 tc7k1c) pedir la recarga: las reglas y la lista de archivos cambian ya; los shaders, cuando la cache esta lista (ReloadPump, en el
// Present). Antes se compilaba todo aca adentro con la tabla bloqueada: 87 shaders = juego congelado (22/12 17:53 y 18:30)
static int s_reload = 0;   // 0 nada, 1 falta preparar, 2 preparando, 3 preparando y volvio a cambiar
void ReloadShaders() {
    ScanShaderFolder();
    { std::unique_lock<std::shared_mutex> lk(s_shMutex);
      for (auto& kv : s_shaders) { ShaderEntry& e = kv.second; e.rule = RuleFor(e.hash); e.pairRules = (e.type == 'p') ? PairRulesFor(e.hash) : nullptr; } }
    s_reload = s_reload == 2 || s_reload == 3 ? 3 : 1;
}
static void ReloadApply() {
    const double t0 = Now();
    FaceGenReloadShaders();
    SSSSReloadShaders();
    MouthMaskReloadShaders();
    HairStrandReloadShaders();
    SkinThkReload(); SkinOwnReload();   // (14/12 tc7k1c)
    PitchWearReloadShaders();
    LightMeterReloadShaders();
    GTAOReloadShaders();
    SkinTexReload();   // (13/12 tc7k1c)
    FaceTessReloadShaders();
    GlassReloadShaders();
    RingReloadShaders();
    HairSimReload();
    SSGIReloadShaders();
    BodyReloadShaders();
    { std::lock_guard<std::mutex> lk2(g_errMutex); g_compileErrors.clear(); }
    g_failedCount = 0;
    // los que cambiaron de verdad se crean sin bloquear la tabla (los hilos de dibujo la leen en cada shader que pone el juego)
    struct W { void* obj; uint64_t hash; char type; ID3D11Device* dev; uint64_t key; ID3D11DeviceChild* nr; };
    std::vector<W> w; int keep = 0;
    { std::shared_lock<std::shared_mutex> lk(s_shMutex); for (auto& kv : s_shaders) { const ShaderEntry& e = kv.second; w.push_back({ kv.first, e.hash, e.type, e.dev, e.repl ? e.srcKey : 0, nullptr }); } }
    for (auto it = w.begin(); it != w.end();) {
        bool there = g_cfg.optReplace; if (there) { std::lock_guard<std::mutex> lk(s_availMx); there = s_available.count({ it->hash, it->type }) > 0; }
        const uint64_t was = it->key;
        if (!there) { if (!was) { it = w.erase(it); continue; } it->key = 0; ++it; continue; }
        std::string src; const uint64_t k = ReplSource(it->hash, it->type == 'p' ? "ps" : it->type == 'v' ? "vs" : "cs", src);
        if (was && k == was) { keep++; it = w.erase(it); continue; }   // el mismo archivo: queda el que esta
        it->nr = BuildReplacement(it->dev, it->hash, it->type, &it->key); ++it;
    }
    int n = 0;
    { std::unique_lock<std::shared_mutex> lk(s_shMutex);
      for (auto& x : w) {
          auto it = s_shaders.find(x.obj);
          if (it == s_shaders.end() || it->second.hash != x.hash) { if (x.nr) { std::lock_guard<std::mutex> lk3(s_releaseMutex); s_deferredRelease.push_back(x.nr); } continue; }
          ShaderEntry& e = it->second;
          if (e.repl) { std::lock_guard<std::mutex> lk3(s_releaseMutex); s_deferredRelease.push_back(e.repl); s_replToObj.erase(e.repl); }
          e.repl = x.nr; e.srcKey = x.nr ? x.key : 0; if (x.nr) { n++; s_replToObj[x.nr] = x.obj; }
      }
      int act = 0; for (auto& kv : s_shaders) if (kv.second.repl) act++; g_replacedCount = act; }
    Log("recarga: %d shaders cambiados, %d iguales, %.2f s", n, keep, Now() - t0);
}
static void ReloadPump() {   // un paso por cuadro
    if (!s_reload || s_warmBusy.load()) return;
    if (s_reload == 1 || s_reload == 3) { if (WarmStart()) s_reload = 2; else if (!s_warmBusy.load()) { s_reload = 0; ReloadApply(); } return; }
    s_reload = 0; ReloadApply();
}

// ---------------------------------------------------------------- arranque

bool InstallHooks() {
    HMODULE comp = LoadLibraryW(L"d3dcompiler_47.dll");
    if (!comp) comp = LoadLibraryW(L"d3dcompiler_46.dll");
    s_compile = comp ? (PFN_D3DCompile)GetProcAddress(comp, "D3DCompile") : nullptr;
    s_createBlob = comp ? (PFN_D3DCreateBlob)GetProcAddress(comp, "D3DCreateBlob") : nullptr;
    wchar_t cpath[MAX_PATH] = L"?";
    if (comp) GetModuleFileNameW(comp, cpath, MAX_PATH);
    Log("compilador de shaders: %ls", s_compile ? cpath : L"NO ENCONTRADO");
    ScanShaderFolder();
    if (s_compile) CacheUnpack();
    WarmStart();   // (22/12 tc7k1c) lo que falte en la cache (despues de instalar) se adelanta en hilos aparte mientras el juego arranca
    if (MH_Initialize() != MH_OK) { Log("MinHook no inicio"); return false; }
    KeyBlockInstall();   // (31/10) teclas del juego bloqueadas mientras se escribe en el menu
    ExePatchInstall();   // (20/10) parches en memoria del motor (antes de que el juego lea su configuracion grafica)
    return true;
}

// llamado por nuestro D3D11CreateDevice (somos el d3d11.dll de la carpeta del juego)
void OnDeviceCreated(ID3D11Device* d) { if (d) HookDevice(d); }
static std::atomic<UINT> s_devFlags{0xffffffffu};
void NoteDeviceFlags(UINT flags, bool ok) {
    s_devFlags.store(flags);
    Log("dispositivo D3D11: el juego lo pidio con banderas 0x%x%s%s", flags,
        (flags & D3D11_CREATE_DEVICE_SINGLETHREADED) ? " (SINGLETHREADED: se quita, el mod crea texturas desde otros hilos)" : " (multihilo)", ok ? "" : " - FALLO");
}

// ---------------------------------------------------------------- diagnostico: referencias a una DLL que se descarga
static bool Readable(uintptr_t p, size_t n) {
    MEMORY_BASIC_INFORMATION m{};
    if (!VirtualQuery((void*)p, &m, sizeof(m)) || m.State != MEM_COMMIT) return false;
    if (m.Protect & (PAGE_NOACCESS | PAGE_GUARD)) return false;
    return p + n <= (uintptr_t)m.BaseAddress + m.RegionSize;
}
// sigue saltos (jmp rel32 / jmp [rip] / mov rax,imm;jmp rax) y devuelve la primera direccion dentro de [b,e)
static uintptr_t Follow(uintptr_t p, uintptr_t b, uintptr_t e) {
    for (int i = 0; i < 6 && p; i++) {
        if (p >= b && p < e) return p;
        if (!Readable(p, 16)) return 0;
        const uint8_t* c = (const uint8_t*)p;
        if (c[0] == 0xE9) p = p + 5 + *(int32_t*)(c + 1);
        else if (c[0] == 0xEB) p = p + 2 + (int8_t)c[1];
        else if (c[0] == 0xFF && c[1] == 0x25) { uintptr_t q = p + 6 + *(int32_t*)(c + 2); if (!Readable(q, 8)) return 0; p = *(uintptr_t*)q; }
        else if (c[0] == 0x48 && c[1] == 0xB8 && c[10] == 0xFF && c[11] == 0xE0) p = *(uintptr_t*)(c + 2);
        else return 0;
    }
    return (p >= b && p < e) ? p : 0;
}
static int s_refs = 0;
static void Check(const char* what, int idx, void* v, uintptr_t b, uintptr_t e) {
    uintptr_t hit = Follow((uintptr_t)v, b, e);
    if (!hit) return;
    s_refs++;
    if (idx >= 0) Log("    -> %s[%d] = %s llega a +0x%llx", what, idx, ModOff(v).c_str(), (unsigned long long)(hit - b));
    else Log("    -> %s = %s llega a +0x%llx", what, ModOff(v).c_str(), (unsigned long long)(hit - b));
}
static void CheckVT(const char* what, void* obj, int n, uintptr_t b, uintptr_t e) {
    if (!obj || !Readable((uintptr_t)obj, 8)) return;
    void** vt = *(void***)obj;
    if (!Readable((uintptr_t)vt, n * sizeof(void*))) return;
    for (int i = 0; i < n; i++) Check(what, i, vt[i], b, e);
}
void ScanRefsInto(uintptr_t b, uintptr_t e, const char* dll) {
    s_refs = 0;
    Log("  revisando quien apunta todavia a %s ...", dll);
    for (auto& h : s_hookList) {
        Check(h.name, -1, h.target, b, e);                     // el codigo enganchado
        if (h.orig && *h.orig) Check("trampolin", -1, *h.orig, b, e);   // lo que llamamos como "original"
    }
    Check("o_Present", -1, (void*)o_Present, b, e);
    Check("o_Resize", -1, (void*)o_Resize, b, e);
    if (s_gameSC) {
        CheckVT("vtable cadena", s_gameSC, 40, b, e);
        DXGI_SWAP_CHAIN_DESC sd{};
        if (SUCCEEDED(s_gameSC->GetDesc(&sd)) && sd.OutputWindow) {
            Check("WndProc del juego", -1, (void*)GetWindowLongPtrW(sd.OutputWindow, GWLP_WNDPROC), b, e);
        }
    }
    Check("WndProc guardado por el menu", -1, g_overlayOldProc, b, e);
    if (g_dev.dev) CheckVT("vtable dispositivo", g_dev.dev, 50, b, e);
    if (g_dev.imm) CheckVT("vtable contexto", g_dev.imm, 145, b, e);
    struct { const wchar_t* mod; const char* fn; } ex[] = {
        {L"d3d11.dll", "D3D11CreateDevice"}, {L"d3d11.dll", "D3D11CreateDeviceAndSwapChain"},
        {L"dxgi.dll", "CreateDXGIFactory"}, {L"dxgi.dll", "CreateDXGIFactory1"}, {L"dxgi.dll", "CreateDXGIFactory2"},
        {L"kernel32.dll", "LoadLibraryA"}, {L"kernel32.dll", "LoadLibraryW"}, {L"kernel32.dll", "LoadLibraryExW"},
        {L"kernel32.dll", "GetProcAddress"}, {L"kernel32.dll", "CreateFileW"}, {L"kernel32.dll", "CreateFileA"},
        {L"kernel32.dll", "ReadFile"}, {L"kernel32.dll", "CreateThread"}, {L"kernel32.dll", "ExitThread"},
        {L"kernelbase.dll", "LoadLibraryExW"}, {L"kernelbase.dll", "CreateFileW"}, {L"kernelbase.dll", "GetProcAddress"},
        {L"ntdll.dll", "LdrLoadDll"}, {L"ntdll.dll", "NtCreateFile"}, {L"ntdll.dll", "RtlExitUserThread"},
        {L"user32.dll", "SetWindowLongPtrW"}, {L"user32.dll", "PeekMessageW"}, {L"user32.dll", "GetMessageW"},
        {L"user32.dll", "DispatchMessageW"}, {L"user32.dll", "CallWindowProcW"}, {L"user32.dll", "GetAsyncKeyState"},
        {L"xinput1_4.dll", "XInputGetState"}, {L"xinput1_3.dll", "XInputGetState"}, {L"dinput8.dll", "DirectInput8Create"},
    };
    for (auto& x : ex) {
        HMODULE m = GetModuleHandleW(x.mod); if (!m) continue;
        void* f = (void*)GetProcAddress(m, x.fn); if (!f) continue;
        Check(x.fn, -1, f, b, e);
    }
    Log("  %d referencias encontradas", s_refs);
}

} // namespace fx
