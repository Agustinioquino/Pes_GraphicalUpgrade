// archivos.cpp - monitor de archivos (modulo en vivo, 22/12 xzklxl). SOLO MIRA: no cambia nada de lo que el juego lee.
//
// Que hace: cada vez que el juego abre un archivo anota cual es, cuando, en que modo (menu, partido, Liga Master...), de que
// paquete .cpk sale y si alguna carpeta de livecpk de Sider tiene ese mismo archivo (o sea, si lo que se ve es de un mod).
//   en pantalla   los ultimos archivos. Ctrl+Alt+A cambia: todo / solo mods / solo problemas / oculto
//   PES21FX\vivo\archivos_abiertos.txt   la lista completa de esta sesion (la anterior queda en archivos_abiertos_anterior.txt).
//                                        Se guarda al momento: si el juego se cierra, el ultimo renglon es lo ultimo que abrio.
//   PES21FX\vivo\archivos_por_mod.txt    cuantos archivos uso de cada mod, mods que no se usaron y archivos repetidos entre mods
//
// Donde mira: 0x1415ACFC0, la funcion del cargador de CRI (criFsLoader) que recibe el nombre y lo busca en los paquetes. Es la
// unica del codigo legible que le pone un archivo a un cargador (la llaman criFsLoader_Load y sus 3 variantes, nadie mas).
//   int FUN_1415acfc0(cargador, paquetes, nombre, numero, archivo)      nombre NULL = pedido por numero
//   cargador +0x198 copia del nombre   +0x1b0 archivo de Windows de donde sale   +0x190 paquete donde lo encontro (0 = no esta)
//            +0x1b8 posicion adentro   +0x1c0 bytes que lee   +0x1a8 bytes ya descomprimido
// Lo que NO puede saber: los archivos que viajan dentro de un .fpk (se abre el .fpk entero, una vez) y si un modulo Lua de
// Sider (kits, caras, estadios) entrego otro archivo desde una carpeta que no es de livecpk.
#include "vivo_api.h"
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <atomic>
#include <chrono>
#include <deque>
#include <filesystem>
#include <fstream>
#include <map>
#include <mutex>
#include <string>
#include <thread>
#include <vector>
#ifdef _WIN32
#include <windows.h>
#else
#include <dlfcn.h>
#endif
#ifndef VIVO_ARCHIVOS_DIR
#define VIVO_ARCHIVOS_DIR 0x15ACFC0
#endif
namespace fs = std::filesystem;

// ---------------------------------------------------------------- cola: los hilos de carga del juego escriben, el hilo del modulo lee
enum { N = 4096 };
struct Fila {
    std::atomic<uint64_t> seq;      // numero + 1 cuando esta completa; 0 = se esta escribiendo
    double t; int modo, r, id; uint32_t enCpk, conPaquetes;
    uint64_t lee, real, pos;
    char ruta[240], cont[200];
};
struct Estado {                     // sobrevive a la recarga (empieza en ceros)
    std::atomic<uint64_t> cabeza;   // proximo numero a escribir
    std::atomic<uint64_t> version;  // sube en cada carga: el hilo de una version vieja se va solo
    uint64_t leido, perdidos; int sesion;
    Fila f[N];
};
static const VivoHost* H; static Estado* E; static uint64_t g_mia;
static float g_ver = 1, g_renglones = 16;
static std::atomic<bool> g_parar{false}, g_listo{true};
static std::atomic<int> g_modo{-1};

static void Copia(char* d, size_t n, const char* s) { size_t i = 0; if (s) for (; i + 1 < n && s[i]; i++) d[i] = s[i]; d[i] = 0; }

static uint64_t (*AbreOriginal)(uint8_t*, void*, const char*, int, void*);
static void Anotar(const uint8_t* ld, void* paquetes, const char* ruta, int id, int r) {
    const uint64_t n = E->cabeza.fetch_add(1);
    Fila& f = E->f[n % N];
    f.seq.store(0); std::atomic_thread_fence(std::memory_order_seq_cst);
    f.t = H->ahora(); f.modo = g_modo; f.r = r; f.id = ruta ? -1 : id; f.conPaquetes = paquetes != nullptr;
    Copia(f.ruta, sizeof f.ruta, ruta);
    const char* pedido = *(const char* const*)(ld + 0x198); const char* de = *(const char* const*)(ld + 0x1b0);
    // +0x190 = donde lo encontro (0 = en ningun lado; la funcion lo pone en 0 al empezar). 1 = adentro de un paquete, 2 = archivo suelto
    f.enCpk = r != 0 || !de || !*(const int*)(ld + 0x190) ? 0 : de != pedido ? 1 : 2;
    const bool c = f.enCpk == 1;
    Copia(f.cont, sizeof f.cont, f.enCpk ? de : nullptr);
    f.pos = c ? *(const uint64_t*)(ld + 0x1b8) : 0; f.lee = c ? *(const uint64_t*)(ld + 0x1c0) : 0; f.real = c ? *(const uint64_t*)(ld + 0x1a8) : 0;
    f.seq.store(n + 1);
}
static uint64_t Abre(uint8_t* ld, void* paquetes, const char* ruta, int id, void* archivo) {
    // la original va AFUERA de la proteccion: tiene que correr una vez y solo una, pase lo que pase al anotar
    const uint64_t r = AbreOriginal(ld, paquetes, ruta, id, archivo);
    vivo_protegido([&] { Anotar(ld, paquetes, ruta, id, (int)r); return 0; }, [] { return 0; });
    return r;
}

// ---------------------------------------------------------------- hilo del modulo: busca en livecpk, arma los textos y guarda
struct Raiz { std::string nombre; fs::path dir; int usados = 0; };
struct Visto { int veces = 0; double ultima = -100; int raiz = -1; uint64_t tam = 0; std::string tambien; };
struct Renglon { std::string s; uint32_t color; int tipo; };   // tipo: 0 juego, 1 mod, 2 problema
static std::mutex g_mx; static std::deque<Renglon> g_ultimos; static int g_total, g_mods, g_problemas; static bool g_haySider;

// texto <-> ruta sin excepciones: fs::u8path corta el programa si el nombre no es UTF-8 valido (un nombre raro cerraria el juego)
#ifdef _WIN32
static fs::path Ruta(const std::string& s) {
    UINT cp = CP_UTF8; int n = MultiByteToWideChar(cp, MB_ERR_INVALID_CHARS, s.data(), (int)s.size(), nullptr, 0);
    if (n <= 0) { cp = CP_ACP; n = MultiByteToWideChar(cp, 0, s.data(), (int)s.size(), nullptr, 0); }
    std::wstring w(n > 0 ? n : 0, L'\0'); if (n > 0) MultiByteToWideChar(cp, 0, s.data(), (int)s.size(), &w[0], n);
    return fs::path(w);
}
static std::string Texto(const fs::path& p) {
    const std::wstring& w = p.native(); const int n = WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), nullptr, 0, nullptr, nullptr);
    std::string s(n > 0 ? n : 0, '\0'); if (n > 0) WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), &s[0], n, nullptr, nullptr); return s;
}
#else
static fs::path Ruta(const std::string& s) { return fs::path(s); }
static std::string Texto(const fs::path& p) { return p.string(); }
#endif

static fs::path Carpeta() {         // PES21FX\vivo (este modulo corre desde vivo\_cargados)
#ifdef _WIN32
    HMODULE m = nullptr; wchar_t w[1024] = {};
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, (LPCWSTR)(void*)&Carpeta, &m);
    GetModuleFileNameW(m, w, 1023); return fs::path(w).parent_path().parent_path();
#else
    Dl_info i{}; dladdr((void*)&Carpeta, &i); return fs::path(i.dli_fname).parent_path().parent_path();
#endif
}
static fs::path SiderIni(const fs::path& vivo) {
    std::ifstream f(vivo / "archivos_sider.txt"); std::string s;   // opcional: ruta escrita a mano
    if (f && std::getline(f, s)) { while (!s.empty() && (unsigned char)s.back() <= 32) s.pop_back(); if (!s.empty()) return Ruta(s); }
#ifdef _WIN32
    if (HMODULE m = GetModuleHandleW(L"sider.dll")) { wchar_t w[1024] = {}; if (GetModuleFileNameW(m, w, 1023)) return fs::path(w).parent_path() / "sider.ini"; }
#endif
    return {};
}
static std::string Recorta(std::string s) {
    size_t a = 0, b = s.size(); while (a < b && (unsigned char)s[a] <= 32) a++; while (b > a && (unsigned char)s[b - 1] <= 32) b--; return s.substr(a, b - a);
}
static std::vector<Raiz> Raices(const fs::path& ini) {              // cpk.root = ".\livecpk\Carpeta"  (la de mas arriba gana)
    std::vector<Raiz> v; std::ifstream f(ini); std::string l;
    while (f && std::getline(f, l)) {
        l = Recorta(l); size_t i = l.find('='); if (i == std::string::npos) continue;
        if (l.compare(0, 15, "livecpk.enabled") == 0 && Recorta(l.substr(i + 1)) == "0") return {};   // livecpk apagado: ninguna carpeta cuenta
        if (l.compare(0, 8, "cpk.root") != 0) continue;
        l = Recorta(l.substr(i + 1)); if (l.size() >= 2 && l[0] == '"') { size_t j = l.find('"', 1); l = l.substr(1, j == std::string::npos ? j : j - 1); }
#ifndef _WIN32
        for (char& c : l) if (c == '\\') c = '/';
#endif
        while (l.size() > 1 && (l.back() == '\\' || l.back() == '/')) l.pop_back();
        if (l.empty()) continue;
        Raiz r; r.dir = Ruta(l); if (r.dir.is_relative()) r.dir = ini.parent_path() / r.dir;
        r.nombre = Texto(r.dir.filename()); v.push_back(r);
    }
    return v;
}
static std::string Tam(uint64_t b) { char t[32]; if (b >= 1048576) snprintf(t, sizeof t, "%.1f MB", b / 1048576.0); else snprintf(t, sizeof t, "%llu KB", (unsigned long long)((b + 1023) / 1024)); return t; }
static const char* Que(const std::string& r) {
    static const char* const T[][2] = {{".ftexs", "textura (datos)"}, {".ftex", "textura"}, {".dds", "textura"}, {".fmdl", "modelo"}, {".model", "modelo"}, {".fpkd", "paquete de datos"}, {".fpk", "paquete"},
        {".gani", "animacion"}, {".mtar", "animaciones"}, {".fox2", "escenario"}, {".awb", "sonido"}, {".acb", "sonido"}, {".usm", "video"}, {".fsop", "shaders"}, {".lua", "script"}, {".swf", "menu"}, {".afp", "menu"},
        {".cpk", "archivo grande"}, {".bin", "datos"}, {".dat", "datos"}, {".xml", "datos"}, {".str", "textos"}, {".skl", "esqueleto"}};
    const size_t p = r.find_last_of('.'); if (p == std::string::npos) return "archivo";
    std::string e = r.substr(p); for (char& c : e) if (c >= 'A' && c <= 'Z') c += 32;
    for (auto& t : T) if (e == t[0]) return t[1];
    return "archivo";
}
static std::string Modo(int m) {
    switch (m) { case -1: return "arranque"; case 7: return "Menu"; case 8: return "Amistoso"; case 9: return "Copa"; case 13: return "Editar"; case 18: return "Liga"; case 19: return "Liga Master"; case 20: return "Ser Leyenda"; case 52: return "Entrenamiento"; }
    return "modo " + std::to_string(m);
}
static std::string Hora() { time_t t = time(nullptr); char b[16]; strftime(b, sizeof b, "%H:%M:%S", localtime(&t)); return b; }

static void Resumen(const fs::path& p, const std::vector<Raiz>& raices, const std::map<std::string, Visto>& vistos) {
    std::ofstream o(p, std::ios::trunc); if (!o) return;
    o << "ARCHIVOS POR MOD (sesion de hoy, " << Hora() << ")\n" << vistos.size() << " archivos distintos pedidos por el juego.\n\nUSADOS\n";
    for (auto& r : raices) if (r.usados) o << "  " << r.usados << "\t" << r.nombre << "\n";
    o << "\nSIN USAR HASTA AHORA (puede ser normal: depende de que equipos, estadios y modos abriste)\n";
    for (auto& r : raices) if (!r.usados) { std::error_code ec; o << "  " << r.nombre << (fs::is_directory(r.dir, ec) ? "" : "   <- LA CARPETA NO EXISTE") << "\n"; }
    o << "\nMISMO ARCHIVO EN VARIOS MODS (gana el primero, el que esta mas arriba en sider.ini)\n";
    int n = 0; for (auto& v : vistos) if (!v.second.tambien.empty()) { n++; o << "  " << v.first << "\n      gana: " << raices[v.second.raiz].nombre << "   tapados: " << v.second.tambien << "\n"; }
    if (!n) o << "  ninguno\n";
}

static void Mirar() {
#ifdef _WIN32
    SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_BELOW_NORMAL);
#endif
    const fs::path dir = Carpeta(), lista = dir / "archivos_abiertos.txt"; std::error_code ec;
    const fs::path ini = SiderIni(dir); std::vector<Raiz> raices; if (!ini.empty()) raices = Raices(ini);
    if (!E->sesion) { fs::rename(lista, dir / "archivos_abiertos_anterior.txt", ec); E->sesion = 1; }
    std::ofstream o(lista, std::ios::app);
    o << "\n--- monitor de archivos prendido " << Hora() << ". Carpetas de mods leidas de sider.ini: " << raices.size() << (ini.empty() ? " (no encontre Sider: no puedo decir que es de un mod)" : "") << "\n"; o.flush();
    { std::lock_guard<std::mutex> lk(g_mx); g_haySider = !raices.empty(); }
    std::map<std::string, Visto> vistos; int modo = -99; double tResumen = H->ahora(); bool cambio = false; uint64_t escritos = 0; const uint64_t TOPE = 40u << 20; bool aviso = false; double trabado = 0; uint64_t faltan = 0;
    auto deWin = [](const std::string& r) { return r.size() > 1 && r[1] == ':'; };
    auto primera = [&](const std::string& ruta, Visto& v) {        // primera vez que aparece: que carpetas de mods lo tienen
        size_t k = 0; while (ruta[k] == '/' || ruta[k] == '\\') k++;
        const fs::path rel = Ruta(ruta.substr(k));
        for (size_t i = 0; i < raices.size(); i++) {
            const uint64_t t = fs::file_size(raices[i].dir / rel, ec); if (ec) continue;
            if (v.raiz < 0) { v.raiz = (int)i; v.tam = t; raices[i].usados++; } else v.tambien += (v.tambien.empty() ? "" : ", ") + raices[i].nombre;
        }
        std::lock_guard<std::mutex> lk(g_mx); g_total++; if (v.raiz >= 0) g_mods++;
    };
    {   // despues de una recarga: las cuentas siguen desde lo que ya esta en la lista de esta sesion
        std::ifstream i(lista); std::string l; const uint64_t largo = fs::file_size(lista, ec); if (!ec) escritos = largo;
        while (!g_parar && i && std::getline(i, l)) {
            size_t p = 0; int c = 0; while (c < 4 && (p = l.find('\t', p)) != std::string::npos) { p++; c++; } if (c < 4) continue;
            const std::string r = l.substr(p, l.find('\t', p) - p); if (r.empty()) continue;
            Visto& v = vistos[r]; if (!v.veces++) { if (!deWin(r)) primera(r, v); else { std::lock_guard<std::mutex> lk(g_mx); g_total++; } }
            const size_t q = l.find('\t') + 1; if (l.compare(q, 3, "NO ") == 0 || l.compare(q, 3, "OJO") == 0) { std::lock_guard<std::mutex> lk(g_mx); g_problemas++; }
        }
    }
    static Fila f;
    while (!g_parar && E->version == g_mia) {
        const uint64_t cab = E->cabeza; bool algo = false;
        if (cab - E->leido > N) { const uint64_t p = cab - N - E->leido; faltan += p; E->leido += p; }
        while (E->leido < cab && !g_parar) {
            const Fila& q = E->f[E->leido % N];
            if (q.seq != E->leido + 1) { if (q.seq > E->leido + 1) { faltan++; E->leido++; continue; }   // la pisaron
                // todavia escribiendose: esperar; si en medio segundo no termino (una version anterior fallo ahi), saltearla
                if (!trabado) trabado = H->ahora(); else if (H->ahora() - trabado > 0.5) { trabado = 0; faltan++; E->leido++; continue; }
                break;
            }
            trabado = 0;
            memcpy((char*)&f + sizeof f.seq, (const char*)&q + sizeof q.seq, sizeof(Fila) - sizeof q.seq);
            std::atomic_thread_fence(std::memory_order_seq_cst);
            if (q.seq != E->leido + 1) { faltan++; E->leido++; continue; }                                          // la pisaron mientras la leia
            E->leido++; algo = true;
            f.ruta[sizeof f.ruta - 1] = f.cont[sizeof f.cont - 1] = 0;
            std::string cont = f.cont; { size_t p = cont.find_last_of("\\/"); if (p != std::string::npos) cont = cont.substr(p + 1); }
            const std::string ruta = f.ruta[0] ? std::string(f.ruta) : "numero " + std::to_string(f.id) + " de " + cont;
            Visto& v = vistos[ruta]; v.veces++;
            const bool deWindows = !f.conPaquetes || deWin(ruta);
            if (v.veces == 1) {
                cambio = true;
                if (f.ruta[0] && !deWindows) primera(ruta, v); else { std::lock_guard<std::mutex> lk(g_mx); g_total++; }
            }
            if (v.veces > 1 && f.t - v.ultima < 10) { v.ultima = f.t; continue; }   // repetido enseguida: no llenar la lista
            v.ultima = f.t;
            std::string de; int tipo = 0;
            if (f.r != 0) { de = "NO SE PUDO ABRIR"; tipo = 2; }
            else if (v.raiz >= 0 && !f.enCpk) { de = "OJO: esta en el mod " + raices[v.raiz].nombre + " y el juego no lo encontro"; tipo = 2; }
            else if (v.raiz >= 0) { de = "MOD " + raices[v.raiz].nombre; tipo = 1; if (f.enCpk == 1 && f.real != v.tam && f.lee != v.tam) de += " (OJO: otro tamano, el mod tiene " + Tam(v.tam) + ")"; }
            else if (f.enCpk == 1) de = "juego " + cont;
            else if (f.enCpk == 2) de = "carpeta suelta " + std::string(f.cont);
            else if (deWindows) de = "archivo de Windows";
            else { de = "NO ESTA EN LOS PAQUETES"; tipo = 2; }
            { std::lock_guard<std::mutex> lk(g_mx); if (tipo == 2) g_problemas++;
              g_ultimos.push_back({de + "   " + Que(ruta) + "   " + ruta, tipo == 2 ? 0xFFFF7060u : tipo == 1 ? 0xFF80E890u : 0xFFD8D8D8u, tipo}); if (g_ultimos.size() > 600) g_ultimos.pop_front(); }
            if (escritos > TOPE) { if (!aviso) { aviso = true; o << "    (lista llena: 40 MB. Se sigue viendo en pantalla)\n"; } continue; }
            std::string l; if (f.modo != modo) { modo = f.modo; l = "\n=== " + Modo(modo) + " ===\n"; }
            l += Hora() + "\t" + de + "\t" + Que(ruta) + "\t" + (f.enCpk == 1 ? Tam(f.real) : "-") + "\t" + ruta + (v.tambien.empty() ? "" : "\t(tambien en: " + v.tambien + ")") + (f.enCpk == 1 && v.raiz >= 0 ? "\t[" + cont + " pos " + std::to_string(f.pos) + "]" : "") + "\n";
            o << l; escritos += l.size();
        }
        if (faltan) { E->perdidos += faltan; o << "    (faltan " << faltan << " renglones: el juego abrio mas rapido de lo que se pudo anotar)\n"; faltan = 0; algo = true; }
        if (algo) o.flush();
        if (cambio && H->ahora() - tResumen > 5) { Resumen(dir / "archivos_por_mod.txt", raices, vistos); tResumen = H->ahora(); cambio = false; }
        std::this_thread::sleep_for(std::chrono::milliseconds(15));
    }
    if (cambio) Resumen(dir / "archivos_por_mod.txt", raices, vistos);
    o.flush();
}

static void Hilo() {
    // una excepcion que se escapa de un hilo cierra el juego entero: aca se corta el monitor y nada mas
    try { Mirar(); } catch (...) { std::lock_guard<std::mutex> lk(g_mx); g_ultimos.push_back({"EL MONITOR SE DETUVO por un error propio (el juego sigue)", 0xFFFF7060u, 2}); }
    g_listo = true;
}

// ---------------------------------------------------------------- pantalla
static void Cuadro(void*) {
    g_modo = H->modo();
#ifdef _WIN32
    static bool s_antes = false; DWORD pid = 0; GetWindowThreadProcessId(GetForegroundWindow(), &pid);
    const bool ahora = pid == GetCurrentProcessId() && (GetAsyncKeyState(VK_CONTROL) & 0x8000) && (GetAsyncKeyState(VK_MENU) & 0x8000) && (GetAsyncKeyState('A') & 0x8000);
    if (ahora && !s_antes) g_ver = (float)(((int)g_ver + 1) % 4);
    s_antes = ahora;
#endif
    const int ver = (int)g_ver, n = (int)g_renglones; if (ver <= 0) return;
    std::vector<Renglon> v; char t[200];
    { std::lock_guard<std::mutex> lk(g_mx);
      for (auto it = g_ultimos.rbegin(); it != g_ultimos.rend() && (int)v.size() < n; ++it) if (ver == 1 || (ver == 2 && it->tipo == 1) || (ver == 3 && it->tipo == 2)) v.push_back(*it);
      snprintf(t, sizeof t, "ARCHIVOS (%s)   %d distintos, %d de mods, %d con problema%s   Ctrl+Alt+A cambia", ver == 1 ? "todos" : ver == 2 ? "solo mods" : "solo problemas", g_total, g_mods, g_problemas, g_haySider ? "" : "   SIN SIDER"); }
    const float x = 24, y = 24, alto = 18; H->rect(x - 8, y - 6, x + 980, y + alto * (v.size() + 1) + 6, 0xB0101418);
    H->texto(x, y, 0xFFFFD060, t);
    for (size_t i = 0; i < v.size(); i++) H->texto(x, y + alto * (i + 1), v[i].color, v[i].s.c_str());   // el mas nuevo arriba
}
static int Entrar(const VivoHost* h) {
    H = h; E = (Estado*)h->estado("cola1", sizeof(Estado)); if (!E) return 2;
    g_mia = ++E->version; g_modo = h->modo();
    h->var_float("ver", &g_ver, 0, 3, "0 oculto, 1 todos, 2 solo mods, 3 solo problemas (o Ctrl+Alt+A)");
    h->var_float("renglones", &g_renglones, 4, 40, "cuantos archivos se ven en pantalla");
    const int r = h->gancho(VIVO_ARCHIVOS_DIR, (void*)Abre, (void**)&AbreOriginal);
    if (r) { h->log("no se pudo mirar la carga de archivos (gancho %d)", r); return 1; }
    h->al_cuadro(Cuadro, 0);
    g_listo = false; try { std::thread(Hilo).detach(); } catch (...) { g_listo = true; return 3; }   // sin join: si el juego se cierra de golpe no hay nada que esperar
    return 0;
}
static void Salir() { g_parar = true; for (int i = 0; i < 200 && !g_listo; i++) std::this_thread::sleep_for(std::chrono::milliseconds(5)); }
static const VivoModulo M = { VIVO_API_VERSION, "archivos", "monitor de archivos: solo mira", Entrar, Salir };
VIVO_EXPORTA const VivoModulo* vivo_modulo(void) { return &M; }
