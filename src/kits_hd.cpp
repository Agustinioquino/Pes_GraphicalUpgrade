// PES21 FX - (13/12 hilo 359zia) KITS EN ALTA Y NORMALES PROPIOS POR SEPARADO, cargados por la DLL.
// Pedido de Agustin (13/12): "no por shader, modificando el juego: permitirle cargar normales a los dorsales, al escudo, a detalles del
// kit por separado, cargar las texturas en una mayor resolucion cercana, mejorar su reactividad a la luz, reflejos y sombras".
//
// Como dibuja el juego una camiseta / short (PS 7e64 y c7ae con dorsal, a41e sin dorsal; slots en los *_replace.txt):
//   t0 g_tex_diffuse (kit, con el alfa de escudo / sponsor / marca), t1 trama (array), t2 g_tex_srm (brillo), t6 atlas de numeros y nombre
//   (g_tex_marking; en a41e el atlas de parches g_tex_badge). El juego solo trae UNA normal (la trama, igual para todo el kit).
//
// Lo que hace este modulo (mismo esquema que caras_hd.cpp, que ya funciona con caras y pelo):
//  1) Volcado: la primera vez que se ve un kit (recurso t0) o un atlas (recurso t6) se toma su huella (FNV de un mip de 64 px, la misma de
//     las caras) y se guardan los originales en PES21FX\kits_hd\originales\: k<huella>_bsm.dds (t0), k<huella>_srm.dds (t2),
//     n<huella>_atlas.dds (t6 numeros) o b<huella>_atlas.dds (t6 parches) + _info.txt. Una vez por textura.
//  2) Archivos que se cargan (los arma tools/kits_hd.py desde los originales, o los pone Agustin a mano):
//       kit   k<huella>_bsm_4k.dds   kit en alta            -> t45 (el PS lo mezcla con t0 solo cerca, fila 634)
//             k<huella>_srm_4k.dds   brillo en alta         -> t46 (idem con t2)
//             k<huella>_escudo.dds   normal del ESCUDO      -> t40 (UV del kit, RG = normal de tangente, A = cuanto manda sobre la trama)
//             k<huella>_detalle.dds  normal de los DETALLES -> t41 (sponsor, marca, costuras, ribetes; mismo formato)
//             k<huella>_mat.dds      material por texel     -> t42 (R rugosidad, G especular, B tipo, A cuanto reemplaza al del juego)
//       atlas n|b<huella>_nrm.dds    normal del DORSAL      -> t43 (en el espacio del atlas: numero y nombre)
//             n|b<huella>_mat.dds    material del dorsal    -> t44 (mismo formato que el del kit)
//     Lo que falta queda vacio (el PS lo sabe por GetDimensions y hace lo de antes). Rugosidad y especular van al G-buffer del juego
//     (RT2): la luz del sol, los focos, los reflejos y la sombra del motor reaccionan al material nuevo sin pasadas propias.
//  3) La GPU elige sola el mip segun la distancia (de lejos se lee la 4K a 256 px: no cuesta). Los kits que no se dibujan hace ~2 min
//     se sueltan.
// Catalogo exacto: originales\catalogo.txt (kit / atlas / pareja + equipo, nombre, kit y archivos segun Sider, ver CatalogLine).
// Configuracion: PES21FX\kits_hd\kits_hd.ini (se relee cada 2 s): activo, volcar, alta. Fila del ini del mod: no usa ninguna.
// Nunca toca la boca (sus PS no pasan por aca) ni la cara.
#include "core.h"
#include <d3d11_1.h>
#include <DDSTextureLoader.h>
#include <ScreenGrab.h>
#include <unordered_map>
#include <vector>
#include <deque>
#include <mutex>
#include <thread>
#include <condition_variable>
#include <string>
#include <set>
#include <cstdio>
#include <algorithm>

namespace fx {

// texturas que se buscan por kit (k...) y por atlas (n... / b...)
enum { kKBsm = 0, kKSrm, kKEscudo, kKDetalle, kKMat, kKitN };
static const char* kKitFile[kKitN] = { "bsm_4k", "srm_4k", "escudo", "detalle", "mat" };
enum { kANrm = 0, kAMat, kAtlN };
static const char* kAtlFile[kAtlN] = { "nrm", "mat" };
static const int kKitSlot[kKitN] = { 45, 46, 40, 41, 42 };   // (13/12) la 4K ya no pisa t0 / t2: el PS la mezcla solo cerca (fila 634)
static const int kAtlSlot[kAtlN] = { 43, 44 };

struct KTex { ID3D11ShaderResourceView* srv = nullptr; UINT size = 0; };
struct KEntry {
    int n = 0;                       // texturas por entrada (kKitN o kAtlN)
    KTex t[kKitN];
    bool has[kKitN] = {};
    bool loading = false, tried = false;
    DXGI_FORMAT orig0 = DXGI_FORMAT_UNKNOWN;   // formato de la vista del juego en t0 (sRGB o no), para avisar
    int lastFrame = -100000;
};

static std::mutex s_mx;
static std::unordered_map<std::string, KEntry> s_ent;            // id -> texturas
struct KKey { std::string id; };                                 // id vacio = huella pendiente
static std::unordered_map<ID3D11Resource*, KKey> s_keys;          // recurso del juego (t0 del kit o t6 del atlas) -> id
struct KReq { ID3D11Resource* key; char kind; ID3D11ShaderResourceView* in[5]; uint64_t ps; };   // kind 'k' kit (in = t0, t2), 'n' / 'b' atlas (in = t6)
static std::vector<KReq> s_reqs;
static std::vector<std::pair<int, ID3D11ShaderResourceView*>> s_grave;
static std::set<std::string> s_dumped;
static int s_frame = 0;
static std::atomic<int> s_stDraws{0}, s_stBound{0}, s_stHd{0}, s_stNrm{0};

static std::atomic<bool> s_on{true}, s_dump{true}, s_alta{true};
static std::atomic<int> s_pl4k{4};        // (13/12, Agustin: "a un maximo de jugadores y distancia") jugadores mas cercanos con el kit en alta
static std::atomic<float> s_dist4k{8.0f};  // distancia maxima (m "a zoom normal", la de las cejas) del kit en alta
static std::atomic<int> s_max4k{6};   // (13/12, Agustin: "evita que esto llene la memoria") kits con kit y brillo en 4K a la vez (~45 MB de video cada uno)
static double s_iniNext = 0;

static std::wstring Dir() { return g_cfg.baseDir + L"kits_hd\\"; }
static std::wstring W(const std::string& a) { return std::wstring(a.begin(), a.end()); }
static bool Exists(const std::wstring& p) { return GetFileAttributesW(p.c_str()) != INVALID_FILE_ATTRIBUTES; }

static void LoadCatalog();   // mas abajo (catalogo)
static void ReadIni() {
    std::wstring ini = Dir() + L"kits_hd.ini";
    if (!Exists(ini)) {
        CreateDirectoryW(Dir().c_str(), nullptr);
        if (FILE* f = _wfopen(ini.c_str(), L"wb")) {
            fputs("; PES21FX kits en alta y normales propios (kits_hd.cpp). Se relee cada 2 s con el juego abierto.\r\n"
                  "[kits_hd]\r\n"
                  "; 1 = usar los archivos de esta carpeta (normales del dorsal, escudo y detalles, material y kit en 4K), 0 = como el juego\r\n"
                  "activo = 1\r\n"
                  "; 1 = guardar los originales de cada kit y atlas de dorsales nuevo en originales\\ (una vez por textura)\r\n"
                  "volcar = 1\r\n"
                  "; 1 = cargar tambien el kit y el brillo en 4K (_bsm_4k / _srm_4k); 0 = solo normales y material\r\n"
                  "alta = 1\r\n"
                  "; cuantos kits en 4K a la vez como maximo (cada uno ~45 MB de video: kit + brillo con mips); el resto queda como el juego.\r\n"
                  "; Un partido usa 4 o 5 (local, visitante, 2 arqueros, arbitro). Los que no se dibujan hace 1 minuto se sueltan.\r\n"
                  "kits_4k = 6\r\n"
                  "; el kit en alta y sus partes (normales y material propios) solo en los N jugadores mas cercanos a la camara...\r\n"
                  "jugadores_4k = 4\r\n"
                  "; ...y nunca mas lejos que esta distancia en metros, medida \"a zoom normal\" (una toma de TV con zoom cuenta como cerca).\r\n"
                  "; Los demas usan la textura del juego. Para sacar el limite: jugadores_4k = 22 y distancia_4k = 500\r\n"
                  "distancia_4k = 8\r\n", f);
            fclose(f);
        }
    }
    { std::lock_guard<std::mutex> lk(s_mx); LoadCatalog(); }
    s_on = GetPrivateProfileIntW(L"kits_hd", L"activo", 1, ini.c_str()) != 0;
    s_dump = GetPrivateProfileIntW(L"kits_hd", L"volcar", 1, ini.c_str()) != 0;
    s_alta = GetPrivateProfileIntW(L"kits_hd", L"alta", 1, ini.c_str()) != 0;
    s_max4k = (std::max)(0, (std::min)(16, (int)GetPrivateProfileIntW(L"kits_hd", L"kits_4k", 6, ini.c_str())));
    s_pl4k = (std::max)(0, (std::min)(22, (int)GetPrivateProfileIntW(L"kits_hd", L"jugadores_4k", 4, ini.c_str())));
    { wchar_t b[32] = {}; GetPrivateProfileStringW(L"kits_hd", L"distancia_4k", L"8", b, 32, ini.c_str());
      float v = (float)_wtof(b); s_dist4k = (v > 0.5f && v < 1000.f) ? v : 8.0f; }
}

static const char* FileName(const std::string& id, int i) { return id[0] == 'k' ? kKitFile[i] : kAtlFile[i]; }
static void Scan(const std::string& id, KEntry& e) {
    e.n = id[0] == 'k' ? kKitN : kAtlN;
    for (int i = 0; i < e.n; i++) e.has[i] = Exists(Dir() + W(id) + L"_" + W(FileName(id, i)) + L".dds");
}
static bool AnyFile(const KEntry& e) { for (int i = 0; i < e.n; i++) if (e.has[i]) return true; return false; }

// ---------------------------------------------------------------- carga: el hilo lee los archivos, el Present crea las texturas
// (14/12) nombre propio: caras_hd.cpp tiene otro fx::ReadyJob (id, big, data[kTexN]). Con el mismo nombre el enlazador usaba UNA sola
// version de sus funciones (mover, destruir, std::deque) para las dos: la de caras corria campos 8 bytes -> el vector del kit 4K quedaba
// roto (cierre 14/12 15:40 al cargar k0daaa6a85279: E_FAIL y 0xc0000005 al soltarlo, 0xc0000374 en el hilo de lectura)
struct KitReadyJob { std::string id; std::vector<uint8_t> data[kKitN]; };
static std::deque<std::string> s_jobs;
static std::deque<KitReadyJob> s_ready;
static std::condition_variable s_cv;
static bool s_threadOn = false;

static bool ReadFileAll(const std::wstring& path, std::vector<uint8_t>& out) {
    out.clear();
    HANDLE h = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, FILE_FLAG_SEQUENTIAL_SCAN, nullptr);
    if (h == INVALID_HANDLE_VALUE) return false;
    LARGE_INTEGER sz{}; bool ok = GetFileSizeEx(h, &sz) && sz.QuadPart > 128 && sz.QuadPart < (1ll << 30);
    if (ok) { out.resize((size_t)sz.QuadPart); DWORD rd = 0; size_t at = 0;
        while (ok && at < out.size()) { DWORD want = (DWORD)(std::min)(out.size() - at, (size_t)(64u << 20)); ok = ReadFile(h, out.data() + at, want, &rd, nullptr) && rd > 0; at += rd; } }
    CloseHandle(h);
    if (!ok) out.clear();
    return ok;
}
static void Worker() {
    for (;;) {
        std::string id;
        { std::unique_lock<std::mutex> lk(s_mx); s_cv.wait(lk, [] { return !s_jobs.empty(); }); id = s_jobs.front(); s_jobs.pop_front(); }
        bool want[kKitN] = {}; int n = 0;
        { std::lock_guard<std::mutex> lk(s_mx); auto it = s_ent.find(id); if (it == s_ent.end()) continue;
          n = it->second.n; for (int i = 0; i < n; i++) want[i] = it->second.has[i]; }
        if (id[0] == 'k') {   // tope de 4K: contar los que ya tienen el kit grande cargado
            int n4 = 0; { std::lock_guard<std::mutex> lk(s_mx); for (auto& kv : s_ent) if (kv.first != id && kv.second.t[kKBsm].srv) n4++; }
            if (!s_alta || n4 >= s_max4k.load()) { want[kKBsm] = false; want[kKSrm] = false; } }
        KitReadyJob r; r.id = id;
        for (int i = 0; i < n; i++) if (want[i]) {
            std::wstring p = Dir() + W(id) + L"_" + W(FileName(id, i)) + L".dds";
            if (!ReadFileAll(p, r.data[i])) Log("kits hd: no se pudo leer %ls", p.c_str());
        }
        std::lock_guard<std::mutex> lk(s_mx);
        s_ready.push_back(std::move(r));
    }
}
static void Queue(const std::string& id) {   // con s_mx tomado
    if (!s_threadOn) { s_threadOn = true; std::thread(Worker).detach(); }
    s_jobs.push_back(id); s_cv.notify_one();
}
static bool IsSrgb(DXGI_FORMAT x) { return x == DXGI_FORMAT_BC1_UNORM_SRGB || x == DXGI_FORMAT_BC2_UNORM_SRGB || x == DXGI_FORMAT_BC3_UNORM_SRGB || x == DXGI_FORMAT_BC7_UNORM_SRGB || x == DXGI_FORMAT_R8G8B8A8_UNORM_SRGB || x == DXGI_FORMAT_B8G8R8A8_UNORM_SRGB; }
static void CreateReady() {   // Present, con s_mx: crea las texturas de UNA entrada leida
    if (s_ready.empty() || !g_dev.dev) return;
    KitReadyJob r = std::move(s_ready.front()); s_ready.pop_front();
    auto it = s_ent.find(r.id); if (it == s_ent.end()) return;
    KEntry& e = it->second; int n = 0;
    for (int i = 0; i < e.n; i++) {
        if (e.t[i].srv) { s_grave.push_back({ s_frame, e.t[i].srv }); e.t[i] = KTex(); }
        if (r.data[i].empty()) continue;
        ID3D11Resource* res = nullptr; ID3D11ShaderResourceView* srv = nullptr;
        // el kit se lee como el original (sRGB si el juego lo lee sRGB); normales y material siempre lineales
        bool forceSrgb = r.id[0] == 'k' && i == kKBsm && IsSrgb(e.orig0);
        HRESULT hr = DirectX::CreateDDSTextureFromMemoryEx(g_dev.dev, r.data[i].data(), r.data[i].size(), 0, D3D11_USAGE_IMMUTABLE, D3D11_BIND_SHADER_RESOURCE, 0, 0,
                                                           forceSrgb ? DirectX::DDS_LOADER_FORCE_SRGB : DirectX::DDS_LOADER_DEFAULT, &res, &srv);
        if (FAILED(hr)) { Log("kits hd: no se pudo crear %s_%s (0x%08x)", r.id.c_str(), FileName(r.id, i), (unsigned)hr); continue; }
        UINT w = 0; bool ok2d = false; D3D11_RESOURCE_DIMENSION dim; res->GetType(&dim);
        if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) { D3D11_TEXTURE2D_DESC d; ((ID3D11Texture2D*)res)->GetDesc(&d); w = d.Width;
            ok2d = d.ArraySize == 1 && !(d.MiscFlags & D3D11_RESOURCE_MISC_TEXTURECUBE) && d.Width >= 4 && d.Width <= 8192 && d.Height >= 4 && d.Height <= 8192; }
        res->Release();
        // (anti-cierre) solo texturas 2D simples: un cubo, un array o algo gigante en un slot Texture2D del PS no se enlaza nunca
        if (!ok2d) { Log("kits hd: %s_%s descartada (no es una textura 2D simple de 4 a 8192 px)", r.id.c_str(), FileName(r.id, i)); DeferRelease(srv); continue; }
        e.t[i].srv = srv; e.t[i].size = w; n++;
    }
    e.loading = false;
    if (r.id[0] == 'k') Log("kits hd: kit %s: %d texturas (kit %u, brillo %u, escudo %u, detalle %u, material %u px)", r.id.c_str(), n,
                            e.t[0].size, e.t[1].size, e.t[2].size, e.t[3].size, e.t[4].size);
    else Log("kits hd: atlas %s: %d texturas (normal del dorsal %u, material %u px)", r.id.c_str(), n, e.t[0].size, e.t[1].size);
}

// ---------------------------------------------------------------- volcado (Present, contexto inmediato)
static void Dump(ID3D11DeviceContext* c, const std::string& id, ID3D11ShaderResourceView* const* in, int nIn, const char* const* names) {
    std::wstring od = Dir(); CreateDirectoryW(od.c_str(), nullptr); od += L"originales\\"; CreateDirectoryW(od.c_str(), nullptr);
    std::string info = "; kits_hd.cpp: texturas originales de " + id + " (nombre ; ancho x alto ; mips ; formato del recurso ; formato de la vista)\r\n";
    int wrote = 0;
    for (int i = 0; i < nIn; i++) {
        if (!in[i]) continue;
        ID3D11Resource* r = nullptr; in[i]->GetResource(&r); if (!r) continue;
        D3D11_RESOURCE_DIMENSION dim; r->GetType(&dim);
        if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) {
            D3D11_TEXTURE2D_DESC d; ((ID3D11Texture2D*)r)->GetDesc(&d);
            D3D11_SHADER_RESOURCE_VIEW_DESC vd; in[i]->GetDesc(&vd);
            char line[200]; snprintf(line, sizeof line, "%s ; %ux%u ; %u ; %d ; %d\r\n", names[i], d.Width, d.Height, d.MipLevels, (int)d.Format, (int)vd.Format); info += line;
            std::wstring p = od + W(id) + L"_" + W(names[i]) + L".dds";
            if (!Exists(p)) { HRESULT hr = DirectX::SaveDDSTextureToFile(c, r, p.c_str());
                if (SUCCEEDED(hr)) wrote++; else Log("kits hd: no se pudo volcar %s_%s (formato %d, 0x%08x)", id.c_str(), names[i], (int)d.Format, (unsigned)hr); }
        }
        r->Release();
    }
    std::wstring ip = od + W(id) + L"_info.txt";
    if (!Exists(ip)) if (FILE* f = _wfopen(ip.c_str(), L"wb")) { fwrite(info.data(), 1, info.size(), f); fclose(f); }
    if (wrote) Log("kits hd: %s: %d texturas guardadas en kits_hd\\originales", id.c_str(), wrote);
}
// ---------------------------------------------------------------- catalogo exacto (13/12, Agustin: "que el volcado sea mas exacto en id, nombres")
// kits_hd\originales\catalogo.txt: una linea por kit / atlas nuevo y por pareja kit + atlas vista en el mismo dibujo. Cada linea lleva el
// partido segun Sider (PES21FX_match.lua: equipo, nombre del kitserver, kit elegido, KitFile, archivos de numeros, colores, arquero).
// Con eso tools/kits_hd.py sabe exacto de que equipo y kit es cada huella (por color contra ShirtColor1/2 y el del arquero).
static std::string MatchSummary() {
    std::string out;
    FILE* f = _wfopen(MatchIniPath().c_str(), L"rb"); if (!f) return "sin match.ini";
    char line[512];
    while (fgets(line, sizeof line, f)) {
        std::string l = line; while (!l.empty() && (l.back() == '\r' || l.back() == '\n')) l.pop_back();
        if (l.empty() || l[0] == '[' || l[0] == ';') continue;
        size_t eq = l.find('='); if (eq == std::string::npos) continue;
        std::string k = l.substr(0, eq); while (!k.empty() && k.back() == ' ') k.pop_back();
        std::string v = l.substr(eq + 1); while (!v.empty() && v[0] == ' ') v.erase(0, 1);
        if (v.empty()) continue;
        if (k == "home" || k == "away" || k.rfind("home_", 0) == 0 || k.rfind("away_", 0) == 0) { if (!out.empty()) out += " | "; out += k + "=" + v; }
    }
    fclose(f);
    return out;
}
static void CatalogLine(const std::string& text) {
    std::wstring od = Dir(); CreateDirectoryW(od.c_str(), nullptr); od += L"originales\\"; CreateDirectoryW(od.c_str(), nullptr);
    std::wstring p = od + L"catalogo.txt";
    bool fresh = !Exists(p);
    if (FILE* f = _wfopen(p.c_str(), L"ab")) {
        if (fresh) fputs("; kits_hd.cpp: kits y atlas de dorsales vistos (fecha hora ; que ; id ; dibujo ; textura ; partido segun Sider)\r\n", f);
        SYSTEMTIME st; GetLocalTime(&st);
        fprintf(f, "%04d-%02d-%02d %02d:%02d:%02d ; %s\r\n", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond, text.c_str());
        fclose(f);
    }
}
static const char* PsName(uint64_t h) {
    return h == 0x7e647d9c43b453f9ULL ? "7e64 camiseta con dorsal" : h == 0xc7ae89b63e889007ULL ? "c7ae camiseta con dorsal (b)" :
           h == 0xa41e7343f874154fULL ? "a41e sin dorsal (parches)" : h == 0x55297925e0c66085ULL ? "5529 short (numero de pierna)" : "otro";
}
struct KPair { std::string kit, atl; uint64_t ps; };
static std::set<std::string> s_pairSeen;     // "kit+atlas" ya anotados
static std::vector<KPair> s_pairNew;         // con s_mx

// (13/12, Agustin: "que el volcado no se haga dos veces por el mismo kit y equipo") al arrancar se lee el catalogo: los kits, atlas y
// parejas ya anotados no se vuelven a volcar ni a anotar (la huella de la textura es la misma para el mismo kit de un equipo)
static std::set<std::string> s_catKnown;
static void LoadCatalog() {
    static bool done = false; if (done) return; done = true;
    FILE* f = _wfopen((Dir() + L"originales\\catalogo.txt").c_str(), L"rb"); if (!f) return;
    char line[2048]; int n = 0;
    while (fgets(line, sizeof line, f)) {
        std::string l = line; std::vector<std::string> p; size_t a = 0;
        for (;;) { size_t b = l.find(';', a); std::string x = l.substr(a, b == std::string::npos ? std::string::npos : b - a);
            while (!x.empty() && (x[0] == ' ')) x.erase(0, 1); while (!x.empty() && (x.back() == ' ' || x.back() == '\r' || x.back() == '\n')) x.pop_back();
            p.push_back(x); if (b == std::string::npos) break; a = b + 1; }
        if (p.size() < 3) continue;
        if (p[1] == "pareja") { size_t u = p[2].find(" usa el atlas "); if (u != std::string::npos) { s_pairSeen.insert(p[2].substr(0, u) + "+" + p[2].substr(u + 14)); n++; } }
        else if (p[1] == "kit" || p[1] == "atlas de dorsales" || p[1] == "atlas de parches") { s_catKnown.insert(p[2]); s_dumped.insert(p[2]); n++; }
    }
    fclose(f);
    Log("kits hd: catalogo con %d lineas ya anotadas (no se vuelven a volcar)", n);
}

static void Register(ID3D11DeviceContext* c, KReq& r) {   // fuera de s_mx: huella, volcado y alta de la entrada
    ID3D11ShaderResourceView* v0 = r.in[0];
    if (!v0) return;
    std::string h = HashFaceTexture(c, r.key);
    if (h.empty()) return;
    std::string id = std::string(1, r.kind) + h;
    D3D11_SHADER_RESOURCE_VIEW_DESC vd; v0->GetDesc(&vd);
    bool doDump, isNewCat;
    {
        std::lock_guard<std::mutex> lk(s_mx);
        auto kt = s_keys.find(r.key); if (kt != s_keys.end()) kt->second.id = id;
        KEntry& e = s_ent[id];
        if (r.kind == 'k') e.orig0 = vd.Format;
        Scan(id, e);
        e.lastFrame = s_frame;
        doDump = s_dump && s_dumped.insert(id).second;
        isNewCat = s_catKnown.insert(id).second;
    }
    Log("kits hd: %s %s registrado (%s)", r.kind == 'k' ? "kit" : "atlas", id.c_str(), doDump ? "volcando originales" : "ya volcado");
    if (isNewCat) { ID3D11Resource* rr = nullptr; v0->GetResource(&rr); UINT w = 0, h2 = 0, mips = 0;
      if (rr) { D3D11_RESOURCE_DIMENSION dim; rr->GetType(&dim); if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) { D3D11_TEXTURE2D_DESC d; ((ID3D11Texture2D*)rr)->GetDesc(&d); w = d.Width; h2 = d.Height; mips = d.MipLevels; } rr->Release(); }
      char b[256]; snprintf(b, sizeof b, "%s ; %s ; %s ; %ux%u %u mips formato %d", r.kind == 'k' ? "kit" : r.kind == 'n' ? "atlas de dorsales" : "atlas de parches",
                            id.c_str(), PsName(r.ps), w, h2, mips, (int)vd.Format);
      CatalogLine(std::string(b) + " ; " + MatchSummary()); }
    if (doDump) {
        if (r.kind == 'k') { static const char* nm[5] = { "bsm", "srm", "trama_nrm", "stain", "stainmask" }; Dump(c, id, r.in, 5, nm); }   // t0 kit, t2 brillo, t1 trama (array del juego), t4 / t5 barro y su mascara
        else { static const char* nm[1] = { "atlas" }; Dump(c, id, r.in, 1, nm); }
    }
}

// ---------------------------------------------------------------- en el dibujo de la camiseta / short (hooks.cpp; cualquier contexto)
// Lee t0 / t2 / t6 del juego y devuelve que poner en cada slot. out[i] = vista o null; set[i] = hay que tocar ese slot (los extra se
// enlazan siempre, vacios si no hay archivo, para que el PS no lea lo que dejo otro dibujo).
int KitsHdDraw(ID3D11DeviceContext* c, uint64_t psHash, int slots[8], ID3D11ShaderResourceView* out[8]) {
    int n = 0;
    s_stDraws.fetch_add(1, std::memory_order_relaxed);
    auto put = [&](int slot, ID3D11ShaderResourceView* v) { slots[n] = slot; out[n] = v; n++; };
    if (!s_on && !s_dump) return 0;
    const bool badge = psHash == 0xa41e7343f874154fULL;
    ID3D11ShaderResourceView* in[7] = {}; c->PSGetShaderResources(0, 7, in);
    ID3D11Resource* r0 = nullptr; ID3D11Resource* r6 = nullptr;
    if (in[0]) in[0]->GetResource(&r0);
    if (in[6]) in[6]->GetResource(&r6);
    ID3D11ShaderResourceView* kit[kKitN] = {}; ID3D11ShaderResourceView* atl[kAtlN] = {};
    {
        std::lock_guard<std::mutex> lk(s_mx);
        auto look = [&](ID3D11Resource* key, char kind, ID3D11ShaderResourceView* a, ID3D11ShaderResourceView* b, ID3D11ShaderResourceView* c3 = nullptr,
                        ID3D11ShaderResourceView* c4 = nullptr, ID3D11ShaderResourceView* c5 = nullptr) -> KEntry* {
            if (!key) return nullptr;
            auto it = s_keys.find(key);
            if (it == s_keys.end()) {
                if (s_keys.size() < 512 && s_reqs.size() < 16 && s_ent.size() < 400) {
                    s_keys[key] = KKey();
                    KReq q{ key, kind, { a, b, c3, c4, c5 }, psHash }; for (auto* v : q.in) if (v) v->AddRef();
                    s_reqs.push_back(q);
                }
                return nullptr;
            }
            if (it->second.id.empty()) return nullptr;
            auto et = s_ent.find(it->second.id); if (et == s_ent.end()) return nullptr;
            et->second.lastFrame = s_frame;
            return &et->second;
        };
        KEntry* ek = look(r0, 'k', in[0], in[2], in[1], in[4], in[5]);
        KEntry* ea = look(r6, badge ? 'b' : 'n', in[6], nullptr);
        if (r0 && r6) { auto k0 = s_keys.find(r0), k6 = s_keys.find(r6);
            if (k0 != s_keys.end() && k6 != s_keys.end() && !k0->second.id.empty() && !k6->second.id.empty()) {
                std::string pk = k0->second.id + "+" + k6->second.id;
                if (s_pairSeen.size() < 4096 && s_pairSeen.insert(pk).second) s_pairNew.push_back({ k0->second.id, k6->second.id, psHash }); } }
        if (s_on && ek) for (int i = 0; i < kKitN; i++) kit[i] = ek->t[i].srv;
        if (s_on && ea) for (int i = 0; i < kAtlN; i++) atl[i] = ea->t[i].srv;
    }
    if (r0) r0->Release(); if (r6) r6->Release();
    for (auto* v : in) if (v) v->Release();
    if (!s_on) return 0;
    for (int i = 0; i < kKitN; i++) put(kKitSlot[i], kit[i]);   // 4K en t45 / t46 (vacias si no hay): el PS decide por distancia
    for (int i = 0; i < kAtlN; i++) put(kAtlSlot[i], atl[i]);
    bool any = false; for (int i = 0; i < n; i++) any |= out[i] != nullptr;
    if (any) s_stBound.fetch_add(1, std::memory_order_relaxed);
    if (kit[kKBsm]) s_stHd.fetch_add(1, std::memory_order_relaxed);
    if (kit[kKEscudo] || kit[kKDetalle] || atl[kANrm]) s_stNrm.fetch_add(1, std::memory_order_relaxed);
    return n;
}

// partido nuevo: las direcciones de las texturas se reutilizan
void KitsHdClearKeys() {
    std::lock_guard<std::mutex> lk(s_mx);
    s_keys.clear();
    for (auto& r : s_reqs) for (auto* v : r.in) if (v) v->Release();
    s_reqs.clear();
}

// ---------------------------------------------------------------- Present
void KitsHdPresent() {
    double t = Now();
    if (t > s_iniNext) { s_iniNext = t + 2.0; ReadIni(); }
    // 1 kit / atlas nuevo por cuadro: huella (copia chica a staging) y volcado
    if (g_dev.imm) {
        std::vector<KReq> todo;
        { std::lock_guard<std::mutex> lk(s_mx); if (!s_reqs.empty()) { todo.push_back(s_reqs.front()); s_reqs.erase(s_reqs.begin()); } }
        for (auto& r : todo) { Register(g_dev.imm, r); for (auto* v : r.in) if (v) v->Release(); }
    }
    { std::vector<KPair> pn; { std::lock_guard<std::mutex> lk(s_mx); pn.swap(s_pairNew); }
      for (auto& p : pn) CatalogLine("pareja ; " + p.kit + " usa el atlas " + p.atl + " ; " + PsName(p.ps) + " ; " + MatchSummary()); }
    // (13/12) fila 634: hasta que distancia real se usa la 4K y las partes propias = la cabeza numero jugadores_4k mas cercana (las que
    // miden las cejas, facegen.cpp), con 10 % + 30 cm de margen, nunca mas lejos que distancia_4k. Sin medidas: solo distancia_4k.
    static float s_limCur = -1.f; static int s_inN = -1;
    { float dz[32]; int nh = FaceHeadDists(dz, 32); const int k = s_pl4k.load(); float lim = s_dist4k.load(); int inN = -1;
      if (k <= 0) lim = 0.f;
      else if (nh >= 0) { if (nh >= k) lim = (std::min)(lim, dz[k - 1] * 1.1f + 0.3f);
          inN = 0; for (int i = 0; i < nh; i++) if (dz[i] <= lim) inN++; }
      const float py = (g_projY > 0.05f && g_projY < 50.f) ? g_projY : 1.73f;
      const float real = lim * py / 1.73f;                      // "a zoom normal" -> metros reales a la camara (lo que mide el PS)
      if (s_limCur < 0.f) s_limCur = real; else s_limCur += (real - s_limCur) * 0.15f;   // sin saltos cuando se cruzan dos jugadores
      s_inN = inN;
      float* R = g_cfg.live[634]; R[0] = s_limCur; R[1] = (std::max)(0.3f, s_limCur * 0.12f); R[2] = (float)inN; R[3] = 1.0f; }
    static double scanNext = 0, logNext = 0;
    static bool lastOn = true, lastAlta = true;
    std::lock_guard<std::mutex> lk(s_mx);
    s_frame++;
    CreateReady();
    bool cfgChanged = lastOn != s_on.load() || lastAlta != s_alta.load(); lastOn = s_on; lastAlta = s_alta;
    if (t > scanNext || cfgChanged) { scanNext = t + 10.0;   // archivos nuevos (tools/kits_hd.py con el juego abierto)
        for (auto& kv : s_ent) { KEntry& e = kv.second; bool had[kKitN]; for (int i = 0; i < e.n; i++) had[i] = e.has[i];
            Scan(kv.first, e); bool diff = cfgChanged; for (int i = 0; i < e.n; i++) diff |= had[i] != e.has[i];
            if (diff) e.tried = false; } }
    for (auto& kv : s_ent) {
        KEntry& e = kv.second;
        if (s_on && !e.tried && !e.loading && AnyFile(e) && s_frame - e.lastFrame <= 2) { e.tried = true; e.loading = true; Queue(kv.first); }
        if (s_frame - e.lastFrame > 1800 && e.tried && !e.loading) {   // ~1 min sin dibujarse (a 30 cuadros/s): soltar
            for (int i = 0; i < e.n; i++) if (e.t[i].srv) { s_grave.push_back({ s_frame, e.t[i].srv }); e.t[i] = KTex(); }
            e.tried = false;
        }
    }
    // por encima del tope de 4K (se bajo kits_4k con el juego abierto): soltar la 4K de los menos recientes
    { std::vector<std::pair<int, KEntry*>> big; for (auto& kv : s_ent) if (kv.second.t[kKBsm].srv && !kv.second.loading) big.push_back({ kv.second.lastFrame, &kv.second });
      if ((int)big.size() > s_max4k.load()) { std::sort(big.begin(), big.end(), [](auto& a, auto& b) { return a.first > b.first; });
        for (size_t i = (size_t)s_max4k.load(); i < big.size(); i++) for (int j : { (int)kKBsm, (int)kKSrm }) if (big[i].second->t[j].srv) {
            s_grave.push_back({ s_frame, big[i].second->t[j].srv }); big[i].second->t[j] = KTex(); } } }
    size_t k = 0;
    for (auto& g : s_grave) { if (s_frame - g.first > 240) DeferRelease(g.second); else s_grave[k++] = g; }
    s_grave.resize(k);
    if (t > logNext) { logNext = t + 15.0;
        int nk = 0, na = 0, nl = 0; for (auto& kv : s_ent) { (kv.first[0] == 'k' ? nk : na)++; for (int i = 0; i < kv.second.n; i++) if (kv.second.t[i].srv) { nl++; break; } }
        if (s_stDraws.load()) Log("kits hd: 15 s: %d dibujos de kit, %d con texturas propias (%d con el kit en 4K, %d con normales propias) | kits %d, atlas %d, con archivos cargados %d | alta hasta %.1f m reales (%d jugadores, tope %d / %.0f m) | %s",
            s_stDraws.load(), s_stBound.load(), s_stHd.load(), s_stNrm.load(), nk, na, nl, s_limCur, s_inN, s_pl4k.load(), s_dist4k.load(), s_on ? "activo" : "APAGADO (kits_hd.ini activo = 0)");
        s_stDraws = 0; s_stBound = 0; s_stHd = 0; s_stNrm = 0; }
}

}  // namespace fx
