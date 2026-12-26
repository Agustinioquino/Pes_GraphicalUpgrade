// PES21 MENU (22/12 vcc50i) - el menu nuevo de Editar jugador, aparte de la DLL de graficos.
//
// Agustin 22/12: "no quiero formatos de konami quiero que sea este menu"; "quiero que funcione en pantalla completa en ventana";
// "si necesitas el navegador esta bien pero la idea es que tome bien los datos propio del juego"; "tiene que ser variabel no todas
// las bases de datos son iguales"; "podemos separar este trabajo de la dll de graficos?".
//
// PRIMER PASO (este archivo): un programa chico que NO toca el juego. Con el juego abierto en ventana a pantalla completa:
//   - busca la ventana de PES2021.exe y pone encima una ventana propia sin bordes, del mismo tamano, transparente;
//   - muestra ahi la pagina del menu (carpeta "pagina" al lado del programa) con el navegador de Windows (WebView2);
//   - la pagina le pide los datos a este programa (mensajes, sin servidor ni internet) y el los lee de la base que cargo el juego
//     (menudatos.cpp: copia que deja el modulo de Sider edit21_db en <Sider>\content\edit21-db).
// No inyecta nada, no engancha nada y no escribe en la carpeta del juego. Sirve para comprobar en la PC lo que no se puede probar
// afuera: que la pagina se vea transparente encima del juego y que tome el teclado y el mouse. El paso siguiente es llevar esto
// mismo adentro del juego (DLL cargada por un modulo de Sider) para ocultar la pantalla vieja y manejar al jugador real.
//
// Uso:  PES21Menu.exe [--modo 1|2|3] [--base <carpeta de los .bin>] [--pagina <carpeta>] [--sin-juego] [--foto <archivo.bmp>] [--prueba <carpeta>] [--mirar <segundos>]
//   --mirar   no abre el menu: lee desde afuera, sin tocar nada, los datos de Editar jugador del juego y los anota en mirar_editar.txt (mirar.cpp)
//   --mirartodo <segundos>  lo mismo para TODOS los menus de edicion: anota cada dato que cambia en mirar_todo.txt (mirartodo.cpp)
//   --modo 1  ventana sin superficie propia + navegador como ventana hija (lo mas simple)            [de fabrica]
//   --modo 2  ventana comun con el fondo vaciado por el compositor de Windows + navegador como ventana hija
//   --modo 3  ventana sin superficie propia + navegador dibujado en una capa de composicion (el mouse se le pasa a mano)
//   --sin-juego  no busca el juego: cubre el monitor principal (para probar con el escritorio detras)
//   --foto    4 s despues de cargar la pagina guarda en ese archivo una captura de la zona del juego y cierra (para comprobar la
//             transparencia sin que nadie mire; no muestra carteles)
//   --prueba  prueba de manejo sin que nadie toque nada: pone el juego al frente, despues toma el foco, manda cinco flechas del teclado y un clic del mouse a la
//             pagina, espera 10 s por si alguien mueve el mando, guarda tres capturas en esa carpeta y cierra. La pagina anota en
//             el registro cada tecla, clic y boton que le llega. Solo manda teclas si el foco es de esta ventana. Al final le devuelve el
//             frente a la ventana que lo tenia.
// Registro: PES21Menu.log al lado del programa.
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0A00   // Windows 10
#endif
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <winsock2.h>   // antes de windows.h
#include <ws2tcpip.h>
#include <windows.h>
#include <windowsx.h>
#include <shellapi.h>
#include <shlobj.h>
#include <dwmapi.h>
#include <dcomp.h>
#include <cstdarg>
#include <cstdio>
#include <filesystem>
#include <functional>
#include <map>
#include <string>
#include <vector>
#include "WebView2.h"
#include "menudatos.h"

namespace fs = std::filesystem;

// ---------- registro ----------
static fs::path g_dir; static FILE* g_log = nullptr;
static void Log(const char* f, ...) {
    if (!g_log) return;
    SYSTEMTIME t; GetLocalTime(&t); fprintf(g_log, "%02d:%02d:%02d.%03d ", t.wHour, t.wMinute, t.wSecond, t.wMilliseconds);
    va_list a; va_start(a, f); vfprintf(g_log, f, a); va_end(a); fputc('\n', g_log); fflush(g_log);
}
static std::wstring W(const std::string& s) { if (s.empty()) return L""; int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0); std::wstring w(n, 0); MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), w.data(), n); return w; }
static std::string U(const std::wstring& w) { if (w.empty()) return ""; int n = WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), nullptr, 0, nullptr, nullptr); std::string s(n, 0); WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), s.data(), n, nullptr, nullptr); return s; }

// ---------- COM minimo (sin WRL) ----------
template <class T> struct P {
    T* p = nullptr; P() {} ~P() { if (p) p->Release(); } P(const P&) = delete; P& operator=(const P&) = delete;
    T* operator->() const { return p; } T** operator&() { return &p; } explicit operator bool() const { return p != nullptr; }
    void reset() { if (p) { p->Release(); p = nullptr; } }
};
template <class I, class... A> struct Cb final : I {
    std::function<HRESULT(A...)> f; LONG rc = 1;
    explicit Cb(std::function<HRESULT(A...)> fn) : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID iid, void** o) override { if (iid == __uuidof(IUnknown) || iid == __uuidof(I)) { *o = static_cast<I*>(this); AddRef(); return S_OK; } *o = nullptr; return E_NOINTERFACE; }
    ULONG STDMETHODCALLTYPE AddRef() override { return (ULONG)InterlockedIncrement(&rc); }
    ULONG STDMETHODCALLTYPE Release() override { const LONG n = InterlockedDecrement(&rc); if (!n) delete this; return (ULONG)n; }
    HRESULT STDMETHODCALLTYPE Invoke(A... a) override { return f(a...); }
};

// ---------- estado ----------
static HWND g_win = nullptr, g_juego = nullptr; static int g_tecla = VK_F9;   // F7 la usa el cursor de otro modulo de Agustin
#ifdef MENU_DLL
static bool g_residente = true;
#else
static bool g_residente = false;   // --residente: queda esperando la tecla y abre / cierra el menu encima del juego, sin cargar nada adentro del juego
#endif
static int g_modo = 1; static bool g_sinJuego = false; static fs::path g_base, g_pagina, g_foto, g_prueba; static std::string g_baseErr; static int g_paso = 0; static uint32_t g_jugador = 0;   // jugador que se estaba editando en el juego al abrir (0 = ninguno)
static P<ICoreWebView2Environment> g_env; static P<ICoreWebView2Controller> g_ctl; static P<ICoreWebView2> g_wv; static P<ICoreWebView2CompositionController> g_comp;
static P<IDCompositionDesktopDevice> g_dc; static P<IDCompositionTarget> g_dcT; static P<IDCompositionVisual2> g_dcRaiz, g_dcWeb;

// ---------- la ventana del juego y la carpeta de la base ----------
struct Busca { HWND h = nullptr; LONG area = 0; std::wstring exe; };
static BOOL CALLBACK EnumW(HWND h, LPARAM l) {
    Busca& b = *(Busca*)l; if (!IsWindowVisible(h) || GetWindow(h, GW_OWNER)) return TRUE;
    DWORD pid = 0; GetWindowThreadProcessId(h, &pid); HANDLE pr = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid); if (!pr) return TRUE;
    wchar_t n[1024]; DWORD k = 1024; const BOOL ok = QueryFullProcessImageNameW(pr, 0, n, &k); CloseHandle(pr); if (!ok) return TRUE;
    std::wstring f = fs::path(n).filename().wstring(); for (auto& c : f) c = (wchar_t)towlower(c);
#ifdef MENU_DLL
    (void)f; if (pid != GetCurrentProcessId() || h == g_win) return TRUE;   // adentro del juego: la ventana es la de este mismo proceso
#else
    if (f != L"pes2021.exe") return TRUE;
#endif
    RECT r; GetClientRect(h, &r); const LONG a = r.right * r.bottom; if (a > b.area) { b.area = a; b.h = h; b.exe = n; }
    return TRUE;
}
// <juego>\<cualquier carpeta>\content\edit21-db\Player.bin (la carpeta de Sider cambia de nombre segun el parche)
static fs::path BuscaBase(const fs::path& juego) {
    std::error_code ec;
    for (auto& d : fs::directory_iterator(juego, ec)) { if (!d.is_directory(ec)) continue; const fs::path c = d.path() / "content" / "edit21-db"; if (fs::exists(c / "Player.bin", ec)) return c; }
    return {};
}
static RECT Zona() {   // donde va la ventana: la zona de dibujo del juego, en la pantalla
    RECT r{ 0, 0, GetSystemMetrics(SM_CXSCREEN), GetSystemMetrics(SM_CYSCREEN) };
    if (g_juego && IsWindow(g_juego)) { RECT c; GetClientRect(g_juego, &c); POINT p{ 0, 0 }; ClientToScreen(g_juego, &p); r = { p.x, p.y, p.x + c.right, p.y + c.bottom }; }
    return r;
}

// ---------- imagenes sueltas de las carpetas de Sider (23/12) ----------
// Agustin: "no se cargan los escudos reales ni las minifaces reales que si existen en mods lua o cpk". Lo que el juego muestra
// sale primero de las carpetas cpk.root de sider.ini (gana la primera de la lista que tenga el archivo). Aca se arma, en cada
// apertura, la lista de lo que hay suelto en common\render\symbol: player\<id>.dds (miniface), flag\e_<equipo>_*.png (escudo) y
// emblemLc\emb_<competicion>_*.png (liga). Los cpk cifrados de Dream Patch NO se abren.
struct Suelto { fs::path ruta; int orden = 1 << 30; };
static std::map<std::string, Suelto> g_sueltos; static bool g_sueltosListos = false;
static void SueltoPon(const std::string& k, const fs::path& r, int orden) { Suelto& x = g_sueltos[k]; if (orden < x.orden) { x.orden = orden; x.ruta = r; } }
static bool Cifras(const std::wstring& t, size_t a, size_t n) { if (t.size() < a + n) return false; for (size_t i = 0; i < n; i++) if (t[a + i] < L'0' || t[a + i] > L'9') return false; return true; }
static void SueltosArma() {
    g_sueltos.clear(); g_sueltosListos = true; if (g_base.empty()) return;
    const fs::path sider = g_base.parent_path().parent_path(); FILE* f = _wfopen((sider / L"sider.ini").c_str(), L"rb"); if (!f) { Log("sueltos: no pude abrir sider.ini"); return; }
    std::vector<fs::path> raices; char l[2048];
    while (fgets(l, sizeof l, f)) {
        std::string t = l; const size_t c = t.find_first_not_of(" \t"); if (c == std::string::npos || t.compare(c, 8, "cpk.root")) continue;
        const size_t a = t.find('"'), b = a == std::string::npos ? a : t.find('"', a + 1); if (b == std::string::npos) continue;
        fs::path r = W(t.substr(a + 1, b - a - 1)); if (r.is_relative()) r = sider / r; raices.push_back(r.lexically_normal());
    }
    fclose(f);
    std::error_code ec; int n = 0;
    for (size_t i = 0; i < raices.size(); i++) {
        const fs::path sym = raices[i] / L"common" / L"render" / L"symbol"; const int base = (int)i * 16;
        for (auto& d : fs::directory_iterator(sym / L"player", ec)) { if (!d.is_regular_file(ec)) continue; const std::wstring t = d.path().stem().wstring(); std::wstring e = d.path().extension().wstring(); for (auto& ch : e) ch = (wchar_t)towlower(ch);
            if (e == L".dds" && !t.empty() && t.size() <= 9 && Cifras(t, 0, t.size())) { SueltoPon("player/" + U(t), d.path(), base); n++; } }
        // escudo: e_<6 cifras>_r_l.png es el que usan los menus; despues los otros tamanos
        static const wchar_t* const kEsc[] = { L"_r_l", L"_r_ll", L"_r", L"_f_l", L"_f_ll", L"_f", L"_r_w_l", L"_r_b_l" };
        for (auto& d : fs::directory_iterator(sym / L"flag", ec)) { if (!d.is_regular_file(ec)) continue; std::wstring t = d.path().filename().wstring(); for (auto& ch : t) ch = (wchar_t)towlower(ch);
            if (t.size() < 12 || t.compare(0, 2, L"e_") || !Cifras(t, 2, 6) || t.size() < 4 || t.compare(t.size() - 4, 4, L".png")) continue; const std::wstring v = t.substr(8, t.size() - 12);
            for (int k = 0; k < 8; k++) if (v == kEsc[k]) { SueltoPon("flag/" + std::to_string(wcstoul(t.substr(2, 6).c_str(), nullptr, 10)), d.path(), base + k); n++; break; } }
        // el menu es oscuro: primero la variante _w (letras claras), despues la comun
        static const wchar_t* const kEmb[] = { L"_w_l", L"_w_ll", L"_l", L"_ll", L"_e_l", L"_s1_l", L"_b_l", L"_b_ll" };
        for (auto& d : fs::directory_iterator(sym / L"emblemLc", ec)) { if (!d.is_regular_file(ec)) continue; std::wstring t = d.path().filename().wstring(); for (auto& ch : t) ch = (wchar_t)towlower(ch);
            if (t.size() < 12 || t.compare(0, 4, L"emb_") || !Cifras(t, 4, 4) || t.compare(t.size() - 4, 4, L".png")) continue; const std::wstring v = t.substr(8, t.size() - 12);
            for (int k = 0; k < 8; k++) if (v == kEmb[k]) { SueltoPon("emb/" + std::to_string(wcstoul(t.substr(4, 4).c_str(), nullptr, 10)), d.path(), base + k); n++; break; } }
    }
    Log("sueltos: %d carpetas cpk.root, %d archivos vistos, %d imagenes distintas", (int)raices.size(), n, (int)g_sueltos.size());
}
static bool JuegoLee();
static std::string SueltosJson() {
    if (!g_sueltosListos) SueltosArma();
    std::string o[3]; static const char* const kT[3] = { "player/", "flag/", "emb/" };
    for (auto& [k, x] : g_sueltos) for (int i = 0; i < 3; i++) { const size_t n = strlen(kT[i]); if (!k.compare(0, n, kT[i])) { if (!o[i].empty()) o[i] += ","; o[i] += k.substr(n); } }
    return "{\"player\":[" + o[0] + "],\"flag\":[" + o[1] + "],\"emb\":[" + o[2] + "],\"juego\":" + (JuegoLee() ? "1" : "0") + "}";
}
static std::string B64(const std::vector<unsigned char>& d) {
    static const char T[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"; std::string o; o.reserve((d.size() + 2) / 3 * 4);
    for (size_t i = 0; i < d.size(); i += 3) { const unsigned a = d[i], b = i + 1 < d.size() ? d[i + 1] : 0, c = i + 2 < d.size() ? d[i + 2] : 0, v = a << 16 | b << 8 | c;
        o += T[v >> 18]; o += T[v >> 12 & 63]; o += i + 1 < d.size() ? T[v >> 6 & 63] : '='; o += i + 2 < d.size() ? T[v & 63] : '='; }
    return o;
}
// ---------- imagenes leidas por el PROPIO JUEGO (23/12) ----------
// Agustin 23/12: "ves por eso deberia estar en el juego" / "para leer los archivos cpk directamente dle jueg". La DLL de graficos (que el
// parche tolera) tiene un lector que le pide el archivo al juego (src/archivojuego.cpp, GET /api/archivo?ruta= en 127.0.0.1:<panel>): asi
// se ven los escudos y minifaces de cualquier cpk o carpeta de Sider, igual que en el menu Editar. Si esa DLL no lo trae, quedan las sueltas.
static int g_panel = 21021, g_juegoLee = -1;   // -1 sin probar, 0 no, 1 si
static bool PanelGet(const std::string& ruta, std::string& cuerpo, int& codigo) {
    cuerpo.clear(); codigo = 0;
    static bool ini = false; if (!ini) { WSADATA w; if (WSAStartup(MAKEWORD(2, 2), &w)) return false; ini = true; }
    SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP); if (s == INVALID_SOCKET) return false;
    DWORD ms = 4000; setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, (const char*)&ms, sizeof ms); setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, (const char*)&ms, sizeof ms);
    sockaddr_in a{}; a.sin_family = AF_INET; a.sin_port = htons((u_short)g_panel); a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    std::string todo; bool ok = false;
    if (connect(s, (const sockaddr*)&a, sizeof a) == 0) {
        const std::string p = "GET " + ruta + " HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n";
        if (send(s, p.data(), (int)p.size(), 0) == (int)p.size()) { char b[65536]; int n; while ((n = recv(s, b, sizeof b, 0)) > 0 && todo.size() <= (17u << 20)) todo.append(b, n); ok = true; }
    }
    closesocket(s); if (!ok) return false;
    const size_t f = todo.find("\r\n\r\n"); if (f == std::string::npos || todo.size() < 12 || todo.compare(0, 5, "HTTP/")) return false;
    codigo = atoi(todo.c_str() + 9); cuerpo = todo.substr(f + 4); return true;
}
static bool JuegoLee() {
    static ULONGLONG proxima = 0;
    if (g_juegoLee < 0 && GetTickCount64() >= proxima) {
        std::string c; int cod = 0;
        const bool llego = PanelGet("/api/archivo_existe?ruta=cpk_dat/common/render/symbol/blank/player-dummy.png", c, cod);
        // si el juego todavia esta arrancando (r = 3) o el panel no contesta, se vuelve a preguntar a los 3 s en vez de darlo por perdido
        if (!llego || (cod == 200 && (c.find("\"r\":3") != std::string::npos || c.find("\"r\":4") != std::string::npos))) { proxima = GetTickCount64() + 3000; return false; }
        g_juegoLee = cod == 200 && c.find("\"r\":0") != std::string::npos ? 1 : 0;
        Log("imagenes por el juego: %s (panel %d, respuesta %d %s)", g_juegoLee ? "si" : "no", g_panel, cod, c.substr(0, 40).c_str());
    }
    return g_juegoLee == 1;
}
// clave "player/ID", "flag/EQUIPO" o "emb/COMPETICION" -> nombres que prueba, en el orden de preferencia de las sueltas
static bool DelJuego(const std::string& k, std::vector<unsigned char>& d) {
    const size_t b = k.find('/'); if (b == std::string::npos || k.size() - b - 1 > 9) return false;
    for (size_t i = b + 1; i < k.size(); i++) if (k[i] < '0' || k[i] > '9') return false;
    const int id = atoi(k.c_str() + b + 1); const std::string t = k.substr(0, b); char n[96]; std::vector<std::string> v;
    if (t == "player") { snprintf(n, sizeof n, "player/%d.dds", id); v.push_back(n); snprintf(n, sizeof n, "player/%d_l.dds", id); v.push_back(n); }
    else if (t == "flag") for (const char* x : { "_r_l", "_r_ll", "_r", "_f_l" }) { snprintf(n, sizeof n, "flag/e_%06d%s.png", id, x); v.push_back(n); }
    else if (t == "emb") for (const char* x : { "_w_l", "_l", "_e_l" }) { snprintf(n, sizeof n, "emblemLc/emb_%04d%s.png", id, x); v.push_back(n); }
    for (auto& x : v) { std::string c; int cod = 0; if (!PanelGet("/api/archivo?ruta=cpk_dat/common/render/symbol/" + x, c, cod)) return false; if (cod == 200 && c.size() >= 16) { d.assign(c.begin(), c.end()); return true; } if (cod != 404) return false; }
    return false;
}
// la pagina solo puede pedir claves de la lista de sueltas o de las tres clases de arriba (nunca un archivo cualquiera); tope 8 MB
static std::string ImagenJson(const std::string& k) {
    if (!g_sueltosListos) SueltosArma();
    std::vector<unsigned char> d;
    const auto it = g_sueltos.find(k);
    if (it != g_sueltos.end()) {
        FILE* f = _wfopen(it->second.ruta.c_str(), L"rb");
        if (f) { unsigned char b[65536]; size_t n; while ((n = fread(b, 1, sizeof b, f)) > 0 && d.size() <= (8u << 20)) d.insert(d.end(), b, b + n); fclose(f); }
    }
    if (d.size() < 16 && JuegoLee()) { d.clear(); DelJuego(k, d); }
    if (d.size() < 16 || d.size() > (8u << 20)) return "null";
    const bool dds = !memcmp(d.data(), "DDS ", 4), png = !memcmp(d.data(), "\x89PNG", 4); if (!dds && !png) return "null";
    return std::string("{\"t\":\"") + (dds ? "dds" : "png") + "\",\"b\":\"" + B64(d) + "\"}";
}

// ---------- puente con la pagina ----------
// La pagina manda "N orden argumento" (texto) y recibe {"id":N,"r":<json>}. Ordenes: resumen, arbol, jugador <id>, listas, sueltos, imagen <clave>, cerrar, registro <texto>.
static void Responde(const std::string& id, const std::string& json) { if (g_wv) g_wv->PostWebMessageAsJson(W("{\"id\":" + id + ",\"r\":" + json + "}").c_str()); }
static void Mensaje(const std::string& m) {
    const size_t a = m.find(' '); if (a == std::string::npos) return;
    const std::string id = m.substr(0, a); for (char c : id) if (c < '0' || c > '9') return;
    std::string resto = m.substr(a + 1), arg; const size_t b = resto.find(' '); if (b != std::string::npos) { arg = resto.substr(b + 1); resto.resize(b); }
    if (id.empty() || id.size() > 9) return;
    if (resto == "cerrar") { Log("la pagina pidio cerrar"); PostMessageW(g_win, WM_CLOSE, 0, 0); return; }
    if (resto == "registro") { Log("pagina: %s", arg.substr(0, 400).c_str()); Responde(id, "1"); return; }
    std::string err; if (g_base.empty() || !fx::MdLoad(g_base, &err)) { Responde(id, "{\"error\":\"no pude leer la base del juego\"}"); if (err != g_baseErr) { g_baseErr = err; Log("base: %s", err.c_str()); } return; }
    if (resto == "sueltos") Responde(id, SueltosJson());
    else if (resto == "imagen") Responde(id, ImagenJson(arg));
    else if (resto == "resumen") Responde(id, fx::MdResumenJson());
    else if (resto == "arbol") Responde(id, fx::MdArbolJson());
    else if (resto == "listas") Responde(id, fx::MdListasJson());
    else if (resto == "jugador") Responde(id, fx::MdJugadorJson((uint32_t)strtoul(arg.c_str(), nullptr, 10)));
    else Responde(id, "{\"error\":\"orden desconocida\"}");
}

// ---------- navegador ----------
static void Acomoda() {
    if (!g_win) return; RECT c; GetClientRect(g_win, &c);
    if (g_ctl) g_ctl->put_Bounds(c);
}
static HRESULT Listo(HRESULT hr, ICoreWebView2Controller* ctl) {
    if (FAILED(hr) || !ctl) { Log("navegador: no se pudo crear (0x%08lx)", (unsigned long)hr); PostMessageW(g_win, WM_CLOSE, 0, 0); return S_OK; }
    g_ctl.p = ctl; ctl->AddRef(); ctl->get_CoreWebView2(&g_wv);
    { P<ICoreWebView2Controller2> c2; if (SUCCEEDED(ctl->QueryInterface(__uuidof(ICoreWebView2Controller2), (void**)&c2)) && c2) { COREWEBVIEW2_COLOR tr{ 0, 0, 0, 0 }; const HRESULT h = c2->put_DefaultBackgroundColor(tr); Log("fondo transparente: 0x%08lx", (unsigned long)h); } else Log("este navegador no deja poner el fondo transparente (version vieja)"); }
    { P<ICoreWebView2Settings> s; if (SUCCEEDED(g_wv->get_Settings(&s)) && s) { s->put_IsStatusBarEnabled(FALSE); s->put_AreDefaultContextMenusEnabled(FALSE); s->put_IsZoomControlEnabled(FALSE); } }
    { P<ICoreWebView2_3> w3; if (SUCCEEDED(g_wv->QueryInterface(__uuidof(ICoreWebView2_3), (void**)&w3)) && w3) { const HRESULT h = w3->SetVirtualHostNameToFolderMapping(L"pes21menu.example", g_pagina.c_str(), COREWEBVIEW2_HOST_RESOURCE_ACCESS_KIND_ALLOW); Log("carpeta de la pagina: 0x%08lx", (unsigned long)h); } else { Log("este navegador no deja servir una carpeta local (version vieja)"); } }
    EventRegistrationToken tk{};
    g_wv->add_WebMessageReceived(new Cb<ICoreWebView2WebMessageReceivedEventHandler, ICoreWebView2*, ICoreWebView2WebMessageReceivedEventArgs*>([](ICoreWebView2*, ICoreWebView2WebMessageReceivedEventArgs* a) -> HRESULT {
        LPWSTR s = nullptr; if (SUCCEEDED(a->TryGetWebMessageAsString(&s)) && s) { Mensaje(U(s)); CoTaskMemFree(s); } return S_OK; }), &tk);
    g_wv->add_NavigationCompleted(new Cb<ICoreWebView2NavigationCompletedEventHandler, ICoreWebView2*, ICoreWebView2NavigationCompletedEventArgs*>([](ICoreWebView2*, ICoreWebView2NavigationCompletedEventArgs* a) -> HRESULT {
        BOOL ok = FALSE; a->get_IsSuccess(&ok); Log("pagina cargada: %s", ok ? "si" : "NO"); if (!g_foto.empty()) SetTimer(g_win, 2, 4000, nullptr); if (!g_prueba.empty() && g_paso == 0) { g_paso = 1; SetTimer(g_win, 3, 3000, nullptr); } return S_OK; }), &tk);
    Acomoda(); ctl->put_IsVisible(TRUE);
    { std::wstring u = L"https://pes21menu.example/index.html?juego=1"; if (!g_prueba.empty()) u += L"&registro=1&tapa=0"; if (g_jugador) u += L"&jugador=" + std::to_wstring(g_jugador); g_wv->Navigate(u.c_str()); }
    ctl->MoveFocus(COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC);
    return S_OK;
}
static void CreaNavegador() {
    wchar_t ap[MAX_PATH] = L""; SHGetFolderPathW(nullptr, CSIDL_LOCAL_APPDATA, nullptr, 0, ap);
    const fs::path datos = fs::path(ap) / L"PES21Menu" / L"navegador"; std::error_code ec; fs::create_directories(datos, ec);
    // que el menu pueda sonar desde que carga, sin esperar la primera tecla (el primer sonido llegaba tarde)
    SetEnvironmentVariableW(L"WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", L"--autoplay-policy=no-user-gesture-required");
    const HRESULT hr = CreateCoreWebView2EnvironmentWithOptions(nullptr, datos.c_str(), nullptr,
        new Cb<ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler, HRESULT, ICoreWebView2Environment*>([](HRESULT h, ICoreWebView2Environment* env) -> HRESULT {
            if (FAILED(h) || !env) { Log("navegador: no hay entorno (0x%08lx). Falta el WebView2 de Windows?", (unsigned long)h); PostMessageW(g_win, WM_CLOSE, 0, 0); return S_OK; }
            g_env.p = env; env->AddRef();
            if (g_modo == 3) {
                P<ICoreWebView2Environment3> e3; if (FAILED(env->QueryInterface(__uuidof(ICoreWebView2Environment3), (void**)&e3)) || !e3) { Log("modo 3: este navegador no tiene capa de composicion"); PostMessageW(g_win, WM_CLOSE, 0, 0); return S_OK; }
                return e3->CreateCoreWebView2CompositionController(g_win, new Cb<ICoreWebView2CreateCoreWebView2CompositionControllerCompletedHandler, HRESULT, ICoreWebView2CompositionController*>([](HRESULT h2, ICoreWebView2CompositionController* cc) -> HRESULT {
                    if (FAILED(h2) || !cc) return Listo(h2, nullptr);
                    g_comp.p = cc; cc->AddRef();
                    HRESULT d = DCompositionCreateDevice2(nullptr, __uuidof(IDCompositionDesktopDevice), (void**)&g_dc);
                    if (SUCCEEDED(d)) d = g_dc->CreateTargetForHwnd(g_win, TRUE, &g_dcT);
                    if (SUCCEEDED(d)) d = g_dc->CreateVisual(&g_dcRaiz);
                    if (SUCCEEDED(d)) d = g_dc->CreateVisual(&g_dcWeb);
                    if (SUCCEEDED(d)) d = g_dcT->SetRoot(g_dcRaiz.p);
                    if (SUCCEEDED(d)) d = g_dcRaiz->AddVisual(g_dcWeb.p, TRUE, nullptr);
                    if (SUCCEEDED(d)) d = cc->put_RootVisualTarget(g_dcWeb.p);
                    if (SUCCEEDED(d)) d = g_dc->Commit();
                    Log("capa de composicion: 0x%08lx", (unsigned long)d);
                    P<ICoreWebView2Controller> c; cc->QueryInterface(__uuidof(ICoreWebView2Controller), (void**)&c);
                    return Listo(c ? S_OK : E_NOINTERFACE, c.p); }));
            }
            return env->CreateCoreWebView2Controller(g_win, new Cb<ICoreWebView2CreateCoreWebView2ControllerCompletedHandler, HRESULT, ICoreWebView2Controller*>([](HRESULT h2, ICoreWebView2Controller* c) -> HRESULT { return Listo(h2, c); })); }));
    if (FAILED(hr)) { Log("navegador: CreateCoreWebView2EnvironmentWithOptions 0x%08lx", (unsigned long)hr); PostMessageW(g_win, WM_CLOSE, 0, 0); }
}

// ---------- captura de la pantalla (para comprobar la transparencia sin que nadie mire) ----------
static void Foto(const fs::path& p) {
    const RECT z = Zona(); const int w = z.right - z.left, h = z.bottom - z.top; if (w <= 0 || h <= 0) return;
    HDC sc = GetDC(nullptr), mem = CreateCompatibleDC(sc); BITMAPINFO bi{}; bi.bmiHeader.biSize = sizeof bi.bmiHeader; bi.bmiHeader.biWidth = w; bi.bmiHeader.biHeight = h; bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 24;
    void* bits = nullptr; HBITMAP bm = CreateDIBSection(sc, &bi, DIB_RGB_COLORS, &bits, nullptr, 0);
    if (bm && bits) {
        HGDIOBJ old = SelectObject(mem, bm); BitBlt(mem, 0, 0, w, h, sc, z.left, z.top, SRCCOPY | CAPTUREBLT); GdiFlush(); SelectObject(mem, old);
        const DWORD fila = ((DWORD)w * 3 + 3) & ~3u, n = fila * (DWORD)h; BITMAPFILEHEADER fh{}; fh.bfType = 0x4D42; fh.bfOffBits = sizeof fh + sizeof bi.bmiHeader; fh.bfSize = fh.bfOffBits + n;
        if (FILE* f = _wfopen(p.c_str(), L"wb")) { fwrite(&fh, sizeof fh, 1, f); fwrite(&bi.bmiHeader, sizeof bi.bmiHeader, 1, f); fwrite(bits, 1, n, f); fclose(f); Log("captura guardada (%d x %d)", w, h); }
    }
    if (bm) DeleteObject(bm); DeleteDC(mem); ReleaseDC(nullptr, sc);
}

// ---------- prueba de manejo (--prueba) ----------
static std::string Quien(HWND h) {   // de quien es una ventana: titulo y clase
    if (!h) return "ninguna"; if (h == g_win) return "la del menu nuevo"; if (h == g_juego) return "la del juego";
    wchar_t t[128] = L"", c[128] = L""; GetWindowTextW(h, t, 128); GetClassNameW(h, c, 128); return "\"" + U(t) + "\" (" + U(c) + ")";
}
static HWND g_frenteAntes = nullptr;
static void AlFrente(HWND h) {   // pone una ventana al frente con el teclado
    const HWND antes = GetForegroundWindow(); if (antes == h) return;
    SetForegroundWindow(h);
    if (GetForegroundWindow() != h && antes) {   // Windows no deja robar el foco desde un programa de fondo: pedirlo prestado a la ventana que lo tiene
        const DWORD suyo = GetWindowThreadProcessId(antes, nullptr), mio = GetCurrentThreadId();
        if (suyo && suyo != mio && AttachThreadInput(mio, suyo, TRUE)) { SetForegroundWindow(h); AttachThreadInput(mio, suyo, FALSE); Log("foco pedido prestado a %s", Quien(antes).c_str()); }
    }
    if (h == g_win) { BringWindowToTop(g_win); SetFocus(g_win); }
}
static void Tecla(WORD vk, const char* nombre) {
    if (GetForegroundWindow() != g_win) { Log("NO mando la tecla %s: el foco es de %s", nombre, Quien(GetForegroundWindow()).c_str()); return; }
    INPUT in[2]{}; in[0].type = in[1].type = INPUT_KEYBOARD; in[0].ki.wScan = in[1].ki.wScan = (WORD)MapVirtualKeyW(vk, MAPVK_VK_TO_VSC);
    in[0].ki.dwFlags = KEYEVENTF_SCANCODE | KEYEVENTF_EXTENDEDKEY; in[1].ki.dwFlags = KEYEVENTF_SCANCODE | KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP;
    SendInput(1, &in[0], sizeof(INPUT)); Sleep(40); SendInput(1, &in[1], sizeof(INPUT)); Log("tecla mandada: %s", nombre);
}
static void Clic(double fx_, double fy_) {   // un clic en esa parte de la ventana (0..1); el mouse vuelve despues a donde estaba
    RECT a; GetWindowRect(g_win, &a); POINT antes; GetCursorPos(&antes); const int x = a.left + (int)((a.right - a.left) * fx_), y = a.top + (int)((a.bottom - a.top) * fy_);
    POINT p{ x, y }; const HWND abajo = WindowFromPoint(p); if (abajo != g_win && !IsChild(g_win, abajo)) { Log("NO hago el clic: en %d,%d la ventana de arriba es %s", x, y, Quien(GetAncestor(abajo, GA_ROOT)).c_str()); return; }
    SetCursorPos(x, y); Sleep(120); INPUT in[2]{}; in[0].type = in[1].type = INPUT_MOUSE; in[0].mi.dwFlags = MOUSEEVENTF_LEFTDOWN; in[1].mi.dwFlags = MOUSEEVENTF_LEFTUP;
    SendInput(1, &in[0], sizeof(INPUT)); Sleep(40); SendInput(1, &in[1], sizeof(INPUT)); Sleep(60); SetCursorPos(antes.x, antes.y); Log("clic mandado en %d,%d", x, y);
}
static void PasoPrueba() {   // un paso cada 700 ms
    std::error_code ec; fs::create_directories(g_prueba, ec);
    const int p = g_paso++;
    // primero el juego al frente, como cuando se abre el menu jugando; despues el menu nuevo le saca el teclado
    if (p == 1) { SetTimer(g_win, 3, 700, nullptr); g_frenteAntes = GetForegroundWindow(); Log("foco al empezar: %s", Quien(g_frenteAntes).c_str()); if (g_juego) AlFrente(g_juego); }
    else if (p == 3) { Log("juego: %s, %s; foco: %s", g_juego && IsIconic(g_juego) ? "MINIMIZADO" : "sin minimizar", g_juego && IsWindowVisible(g_juego) ? "visible" : "no visible", Quien(GetForegroundWindow()).c_str()); AlFrente(g_win); }
    else if (p == 4) { Log("foco ahora: %s", Quien(GetForegroundWindow()).c_str()); Foto(g_prueba / L"1_antes.bmp"); }
    else if (p == 5 || p == 6) Tecla(VK_DOWN, "abajo");
    else if (p == 7) Tecla(VK_UP, "arriba");
    else if (p == 8) Tecla(VK_RIGHT, "derecha");
    else if (p == 9) Tecla(VK_LEFT, "izquierda");
    else if (p == 11) { Log("juego despues de las teclas: %s", g_juego && IsIconic(g_juego) ? "MINIMIZADO" : "sin minimizar"); Foto(g_prueba / L"2_teclas.bmp"); }
    else if (p == 12) Clic(0.11, 0.63);
    else if (p == 15) { Foto(g_prueba / L"3_clic.bmp"); Log("espero 10 s por el mando"); }
    else if (p >= 30) { KillTimer(g_win, 3); Log("foco al final: %s", Quien(GetForegroundWindow()).c_str()); if (g_frenteAntes && IsWindow(g_frenteAntes) && g_frenteAntes != g_win) AlFrente(g_frenteAntes); DestroyWindow(g_win); }
}

// ---------- ventana ----------
static LRESULT CALLBACK Proc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_SIZE: Acomoda(); return 0;
    case WM_SETFOCUS: if (g_ctl) g_ctl->MoveFocus(COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC); return 0;
    case WM_TIMER:
        if (w == 1) {   // seguir a la ventana del juego; si el juego se cierra, cerrar
            if (!g_sinJuego && (!g_juego || !IsWindow(g_juego))) { Log("el juego se cerro"); DestroyWindow(h); return 0; }
            const RECT z = Zona(); RECT a; GetWindowRect(h, &a);
            if (memcmp(&z, &a, sizeof z)) SetWindowPos(h, nullptr, z.left, z.top, z.right - z.left, z.bottom - z.top, SWP_NOZORDER | SWP_NOACTIVATE);
            if (g_residente) // la ventana es "siempre visible": si se pasa a otro programa (Alt+Tab) se esconde, y al volver al juego vuelve con el teclado
            { const HWND f = GetForegroundWindow(); const bool nuestro = !f || f == h || f == g_juego, visible = IsWindowVisible(h) != 0;
              if (!nuestro && visible) ShowWindow(h, SW_HIDE); else if (nuestro && !visible) ShowWindow(h, SW_SHOWNA);
              if (f == g_juego) { AlFrente(h); SetFocus(h); } }
        } else if (w == 2) { KillTimer(h, 2); RECT a; GetWindowRect(h, &a); Log("ventana en %ld,%ld %ldx%ld, foco %s", a.left, a.top, a.right - a.left, a.bottom - a.top, GetForegroundWindow() == h ? "nuestro" : "de otra ventana"); Foto(g_foto); DestroyWindow(h); }
        else if (w == 3) PasoPrueba();
        else if (w == 4) { Log("tope de 45 s de la prueba"); DestroyWindow(h); }
        else if (w == 5) { static bool antes = true; const bool ab = (GetAsyncKeyState(g_tecla) & 0x8000) != 0; if (ab && !antes && g_wv) { Log("tecla: cerrar"); DestroyWindow(h); antes = true; return 0; } antes = ab; }
        return 0;
    case WM_MOUSEMOVE: case WM_LBUTTONDOWN: case WM_LBUTTONUP: case WM_LBUTTONDBLCLK: case WM_RBUTTONDOWN: case WM_RBUTTONUP: case WM_MBUTTONDOWN: case WM_MBUTTONUP: case WM_MOUSEWHEEL:
        if (g_comp) {   // modo 3: el mouse llega a esta ventana y se le pasa al navegador
            POINT p{ GET_X_LPARAM(l), GET_Y_LPARAM(l) }; UINT datos = 0;
            if (m == WM_MOUSEWHEEL) { ScreenToClient(h, &p); datos = (UINT)GET_WHEEL_DELTA_WPARAM(w); }
            g_comp->SendMouseInput((COREWEBVIEW2_MOUSE_EVENT_KIND)m, (COREWEBVIEW2_MOUSE_EVENT_VIRTUAL_KEYS)GET_KEYSTATE_WPARAM(w), datos, p);
            if (m == WM_LBUTTONDOWN) { SetFocus(h); SetCapture(h); } else if (m == WM_LBUTTONUP) ReleaseCapture();
            return 0;
        }
        break;
    case WM_CLOSE: DestroyWindow(h); return 0;
    case WM_DESTROY:
        if (g_ctl) g_ctl->Close();
        g_dcWeb.reset(); g_dcRaiz.reset(); g_dcT.reset(); g_dc.reset(); g_comp.reset(); g_wv.reset(); g_ctl.reset(); g_env.reset();
        g_win = nullptr; g_paso = 0;
        PostQuitMessage(0); return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

static int Ventana(HINSTANCE inst);
// cada apertura corre en un hilo propio que termina al cerrar (no quedan ventanas escondidas en el hilo que espera la tecla)
static DWORD WINAPI HiloMenu(LPVOID mod) {
    if (FAILED(CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED))) { Log("COM no arranco: no abro"); return 0; }
    Ventana((HINSTANCE)mod);   // vuelve al cerrarse
    CoUninitialize();
    return 0;
}
#ifndef MENU_DLL
// Jugador que se esta editando, leido DESDE AFUERA del juego (solo lectura): edit::Manager [exe + 0x38040a8] (tabla exe + 0x2ba6ac0),
// +0xe0 clave {u16 clase, u16 0, u32 id}. El exe 1.07.02 carga en 0x140000000; si la tabla no coincide no se usa.
static uint32_t JugadorDesdeAfuera(HWND juego) {
    DWORD pid = 0; GetWindowThreadProcessId(juego, &pid); HANDLE pr = OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid); if (!pr) return 0;
    auto lee = [&](uintptr_t a, void* o, size_t n) { SIZE_T k = 0; return a > 0x10000 && ReadProcessMemory(pr, (LPCVOID)a, o, n, &k) && k == n; };
    const uintptr_t exe = 0x140000000ull; uintptr_t mgr = 0, vt = 0; struct { uint16_t clase, cero; uint32_t id; } k{}; uint32_t r = 0;
    if (lee(exe + 0x38040a8, &mgr, 8) && lee(mgr, &vt, 8) && vt == exe + 0x2ba6ac0 && lee(mgr + 0xe0, &k, 8) && k.clase != 0xFFFF && k.id != 0xFFFFFFFF && k.id != 0 && k.id < 0x80000000u) r = k.id;
    CloseHandle(pr); return r;
}
// --residente: PROGRAMA APARTE (23/12: una DLL del menu adentro del juego hacia que el Switcher de Dream Patch se descargara y el
// juego no llegara al titulo). Espera la tecla con la ventana del juego al frente, abre el menu encima y lo cierra con la misma
// tecla. Termina solo cuando el juego, despues de haberlo visto, se cierra.
static int Residente(HINSTANCE inst) {
    { wchar_t v[32] = L""; GetPrivateProfileStringW(L"PES21Menu", L"tecla", L"", v, 32, (g_dir / L"PES21Menu.ini").c_str()); const int t = (int)wcstol(v, nullptr, 0); if (t >= 8 && t <= 254) g_tecla = t; }
    g_panel = (int)GetPrivateProfileIntW(L"PES21Menu", L"panel", 21021, (g_dir / L"PES21Menu.ini").c_str());
    Log("espero la tecla 0x%02X con el juego al frente", g_tecla);
    bool antes = true, visto = false; int veces = 0, cuenta = 0;
    for (;;) {
        Sleep(50);
        if (++cuenta >= 40) { cuenta = 0; Busca b; EnumWindows(EnumW, (LPARAM)&b); if (b.h) visto = true; else if (visto) { Log("el juego se cerro: termino"); return 0; } }
        const bool ab = (GetAsyncKeyState(g_tecla) & 0x8000) != 0, toque = ab && !antes; antes = ab;
        if (!toque) continue;
        Busca b; EnumWindows(EnumW, (LPARAM)&b); if (!b.h || GetForegroundWindow() != b.h) continue;   // solo con el juego al frente
        g_juego = b.h; visto = true;
        if (g_base.empty()) g_base = BuscaBase(fs::path(b.exe).parent_path());
        { std::string e; if (g_base.empty()) Log("base: no encontre <Sider>\\content\\edit21-db"); else if (fx::MdLoad(g_base, &e)) { if (!veces) Log("base: %s", fx::MdResumenJson().c_str()); } else Log("base: %s", e.c_str()); }
        g_jugador = JugadorDesdeAfuera(g_juego); Log("abrir (%d). Jugador en edicion: %u", ++veces, g_jugador);
        if (HANDLE h = CreateThread(nullptr, 0, HiloMenu, inst, 0, nullptr)) { WaitForSingleObject(h, INFINITE); CloseHandle(h); } else { Log("no pude crear el hilo del menu"); antes = true; continue; }
        if (g_juego && IsWindow(g_juego)) AlFrente(g_juego);
        Log("cerrado, el teclado vuelve al juego"); antes = true;
    }
}
int MirarEditar(HWND juego, int segundos, const fs::path& salida);   // mirar.cpp
int MirarTodo(HWND juego, int segundos, const fs::path& salida);     // mirartodo.cpp
int WINAPI wWinMain(HINSTANCE inst, HINSTANCE, PWSTR, int) {
    wchar_t yo[MAX_PATH]; GetModuleFileNameW(nullptr, yo, MAX_PATH); g_dir = fs::path(yo).parent_path(); g_pagina = g_dir / L"pagina";
    if (!wcsstr(GetCommandLineW(), L"--mirar")) g_log = _wfopen((g_dir / L"PES21Menu.log").c_str(), L"w");   // --mirar no pisa el registro del menu abierto
    int n = 0, mirar = 0, todo = 0; LPWSTR* a = CommandLineToArgvW(GetCommandLineW(), &n);
    for (int i = 1; a && i < n; i++) {
        const std::wstring k = a[i]; const bool mas = i + 1 < n;
        if (k == L"--modo" && mas) g_modo = _wtoi(a[++i]); else if (k == L"--base" && mas) g_base = a[++i]; else if (k == L"--pagina" && mas) g_pagina = a[++i];
        else if (k == L"--foto" && mas) g_foto = a[++i]; else if (k == L"--prueba" && mas) g_prueba = a[++i]; else if (k == L"--sin-juego") g_sinJuego = true; else if (k == L"--residente") g_residente = true; else if (k == L"--mirar" && mas) mirar = _wtoi(a[++i]); else if (k == L"--mirartodo" && mas) todo = _wtoi(a[++i]);
    }
    if (a) LocalFree(a);
    // --mirar <segundos>: comprobacion de solo lectura de Editar jugador (mirar.cpp). No abre el menu ni toma el foco; va antes del
    // "una sola vez" para que ande aunque el menu residente este abierto.
    if (mirar > 0) { Busca b; EnumWindows(EnumW, (LPARAM)&b); return MirarEditar(b.h, mirar > 3600 ? 3600 : mirar, g_dir / L"mirar_editar.txt"); }
    if (todo > 0) { Busca b; EnumWindows(EnumW, (LPARAM)&b); return MirarTodo(b.h, todo > 3600 ? 3600 : todo, g_dir / L"mirar_todo.txt"); }   // todos los menus de edicion, solo lectura
    if (g_modo < 1 || g_modo > 3) g_modo = 1;
    Log("PES21Menu, modo %d", g_modo);
    HANDLE uno = CreateMutexW(nullptr, TRUE, L"PES21Menu_una_sola_vez"); if (uno && GetLastError() == ERROR_ALREADY_EXISTS) { Log("ya esta abierto"); return 0; }
    // medidas en pixeles reales (Windows 10 1703 en adelante; en uno mas viejo sigue sin esto). (HANDLE)-4 = por monitor, version 2
    if (HMODULE u = GetModuleHandleW(L"user32.dll")) if (auto f = (BOOL(WINAPI*)(HANDLE))(void*)GetProcAddress(u, "SetProcessDpiAwarenessContext")) f((HANDLE)(INT_PTR)-4);
    if (!g_sinJuego && !g_residente) {
        Busca b; EnumWindows(EnumW, (LPARAM)&b); g_juego = b.h;
        if (!g_juego) { Log("no encontre la ventana de PES2021.exe"); if (g_foto.empty() && g_prueba.empty()) MessageBoxW(nullptr, L"Abr\u00ed primero el juego (PES2021.exe) y volv\u00e9 a abrir este programa.", L"PES21 Menu", MB_OK | MB_ICONINFORMATION); return 1; }
        if (g_base.empty()) g_base = BuscaBase(fs::path(b.exe).parent_path());
    }
    std::error_code ec;
    if (!fs::exists(g_pagina / L"index.html", ec)) { Log("falta la carpeta de la pagina"); if (g_foto.empty() && g_prueba.empty()) MessageBoxW(nullptr, L"Falta la carpeta \"pagina\" al lado del programa.", L"PES21 Menu", MB_OK | MB_ICONWARNING); return 1; }
    if (g_residente) return Residente(inst);
    { std::string e; if (g_base.empty()) Log("base: no encontre <Sider>\\content\\edit21-db (el modulo edit21_db de Sider la crea)"); else if (fx::MdLoad(g_base, &e)) Log("base: %s", fx::MdResumenJson().c_str()); else Log("base: %s", e.c_str()); }

    if (FAILED(CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED))) { Log("COM no arranco"); return 1; }
    const int r = Ventana(inst);
    Log("cerrado"); CoUninitialize(); if (g_log) fclose(g_log);
    return r;
}
#endif   // !MENU_DLL

// la ventana del menu y su bucle de mensajes; vuelve cuando la ventana se cierra
static int Ventana(HINSTANCE inst) {
    WNDCLASSEXW wc{}; wc.cbSize = sizeof wc; wc.lpfnWndProc = Proc; wc.hInstance = inst; wc.lpszClassName = L"PES21MenuVentana"; wc.hCursor = LoadCursorW(nullptr, IDC_ARROW); wc.style = CS_DBLCLKS;
    RegisterClassExW(&wc);
    const RECT z = Zona();
    // sin superficie propia (modos 1 y 3): lo unico que se ve de la ventana es lo que dibuja el navegador, con su transparencia
    // Siempre visible y SIN duena: si la duena fuera la ventana del juego (otro programa), Windows les ataria el teclado y un cuelgue
    // de este programa podria trabar el del juego. Asi son dos ventanas sueltas.
    const DWORD ex = WS_EX_TOOLWINDOW | WS_EX_TOPMOST | (g_modo != 2 ? WS_EX_NOREDIRECTIONBITMAP : 0);
    g_sueltosListos = false;   // las imagenes sueltas se vuelven a listar en cada apertura
    g_juegoLee = -1;           // y se vuelve a preguntar si el juego puede leer imagenes
    g_win = CreateWindowExW(ex, wc.lpszClassName, L"PES21 Menu", WS_POPUP | WS_CLIPCHILDREN, z.left, z.top, z.right - z.left, z.bottom - z.top, nullptr, nullptr, inst, nullptr);
    if (!g_win) { Log("no pude crear la ventana (%lu)", GetLastError()); return 1; }
    if (g_modo == 2) { HRGN r = CreateRectRgn(0, 0, -1, -1); DWM_BLURBEHIND bb{}; bb.dwFlags = DWM_BB_ENABLE | DWM_BB_BLURREGION; bb.fEnable = TRUE; bb.hRgnBlur = r; const HRESULT h = DwmEnableBlurBehindWindow(g_win, &bb); DeleteObject(r); Log("fondo vaciado por el compositor: 0x%08lx", (unsigned long)h); }
    ShowWindow(g_win, SW_SHOW); if (g_residente) AlFrente(g_win); else SetForegroundWindow(g_win); SetFocus(g_win);
    SetTimer(g_win, 1, 250, nullptr); if (!g_prueba.empty()) SetTimer(g_win, 4, 45000, nullptr);   // tope de la prueba de manejo: pase lo que pase, a los 45 s cierra
    if (!g_foto.empty()) SetTimer(g_win, 2, 15000, nullptr);   // tope: si la pagina no llego a cargar, captura igual y cierra
    CreaNavegador();
    if (g_residente) SetTimer(g_win, 5, 50, nullptr);   // la misma tecla que lo abre lo cierra
    MSG msg; while (GetMessageW(&msg, nullptr, 0, 0) > 0) { TranslateMessage(&msg); DispatchMessageW(&msg); }
    return 0;
}

#ifdef MENU_DLL
// ====================== ADENTRO DEL JUEGO ======================
// PES21Menu.dll la carga un modulo de Sider (PES21Menu.lua, una linea en sider.ini). No engancha ninguna funcion del juego ni de
// Sider y no llama a ninguna: solo LEE memoria, con ReadProcessMemory sobre el propio proceso (una direccion mala devuelve error,
// no cierra el juego). Un hilo propio espera la tecla (F9 de fabrica, PES21Menu.ini) con la ventana del juego al frente; al
// apretarla abre el menu encima del juego y al cerrarlo le devuelve el teclado al juego.
static bool Lee(uintptr_t a, void* o, size_t n) { SIZE_T k = 0; return a > 0x10000 && ReadProcessMemory(GetCurrentProcess(), (LPCVOID)a, o, n, &k) && k == n; }
// Jugador que se esta editando: edit::Manager [exe + 0x38040a8] (tabla exe + 0x2ba6ac0), +0xe0 clave {u16 clase, u16 0, u32 id}.
// El menu Editar la deja invalida (FF FF ... / 0xFFFFFFFF) mientras no se eligio jugador. Leido en el exe 1.07.02; si la tabla
// no coincide (otra version del juego) no se usa.
static uint32_t JugadorEnEdicion() {
    const uintptr_t exe = (uintptr_t)GetModuleHandleW(nullptr); uintptr_t mgr = 0, vt = 0;
    if (!Lee(exe + 0x38040a8, &mgr, 8) || !Lee(mgr, &vt, 8) || vt != exe + 0x2ba6ac0) return 0;
    struct { uint16_t clase, cero; uint32_t id; } k{}; if (!Lee(mgr + 0xe0, &k, 8)) return 0;
    if (k.clase == 0xFFFF || k.id == 0xFFFFFFFF || k.id == 0 || k.id >= 0x80000000u) return 0;   // sin jugador, o jugador creado (no esta en la base leida)
    return k.id;
}
static bool JuegoAlFrente() { const HWND f = GetForegroundWindow(); DWORD pid = 0; if (f) GetWindowThreadProcessId(f, &pid); return f && f != g_win && pid == GetCurrentProcessId(); }
static DWORD WINAPI Hilo(LPVOID mod) {
    wchar_t yo[MAX_PATH]; GetModuleFileNameW((HMODULE)mod, yo, MAX_PATH); g_dir = fs::path(yo).parent_path(); g_pagina = g_dir / L"pagina";
    g_log = _wfopen((g_dir / L"PES21Menu.log").c_str(), L"w");
    { wchar_t v[32] = L""; GetPrivateProfileStringW(L"PES21Menu", L"tecla", L"", v, 32, (g_dir / L"PES21Menu.ini").c_str()); const int t = (int)wcstol(v, nullptr, 0); if (t >= 8 && t <= 254) g_tecla = t; }
    g_panel = (int)GetPrivateProfileIntW(L"PES21Menu", L"panel", 21021, (g_dir / L"PES21Menu.ini").c_str());
    Log("PES21Menu adentro del juego, tecla 0x%02X", g_tecla);
    std::error_code ec; if (!fs::exists(g_pagina / L"index.html", ec)) { Log("falta la carpeta de la pagina: no hago nada"); return 0; }
    // OJO (23/12, el juego no pasaba del arranque con el modulo cargado): este hilo NO inicia COM mientras espera la tecla. Un hilo con
    // COM de un solo hilo tiene una ventana escondida y, si no atiende mensajes (aca solo duerme), cuelga a quien le mande uno.
    // COM se prende al abrir el menu (ahi si se atienden mensajes) y se apaga al cerrarlo.
    bool antes = true; int veces = 0;
    for (;;) {
        Sleep(50);
        const bool ab = (GetAsyncKeyState(g_tecla) & 0x8000) != 0, toque = ab && !antes; antes = ab;
        if (!toque || !JuegoAlFrente()) continue;
        Busca b; EnumWindows(EnumW, (LPARAM)&b); g_juego = b.h; if (!g_juego) { Log("tecla, pero no encuentro la ventana del juego"); continue; }
        if (g_base.empty()) { wchar_t ex[MAX_PATH]; GetModuleFileNameW(nullptr, ex, MAX_PATH); g_base = BuscaBase(fs::path(ex).parent_path()); }
        { std::string e; if (g_base.empty()) Log("base: no encontre <Sider>\\content\\edit21-db"); else if (fx::MdLoad(g_base, &e)) { if (!veces) Log("base: %s", fx::MdResumenJson().c_str()); } else Log("base: %s", e.c_str()); }
        g_jugador = JugadorEnEdicion(); Log("abrir (%d). Jugador en edicion: %u", ++veces, g_jugador);
        // Cada apertura corre en un hilo nuevo que termina al cerrar: asi este hilo nunca tiene ventanas (ni las escondidas que
        // Windows y COM crean solas, que quedaban vivas despues de cerrar) y no puede dejar a nadie esperando una respuesta.
        if (HANDLE h = CreateThread(nullptr, 0, HiloMenu, mod, 0, nullptr)) { WaitForSingleObject(h, INFINITE); CloseHandle(h); } else { Log("no pude crear el hilo del menu"); antes = true; continue; }
        if (g_juego && IsWindow(g_juego)) SetForegroundWindow(g_juego);
        Log("cerrado, el teclado vuelve al juego"); antes = true;
    }
}
BOOL WINAPI DllMain(HINSTANCE mod, DWORD motivo, LPVOID) {
    if (motivo == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(mod);
        HMODULE fijo = nullptr; GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN | GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, (LPCWSTR)&DllMain, &fijo);   // que nadie la descargue con el hilo andando
        if (HANDLE h = CreateThread(nullptr, 0, Hilo, mod, 0, nullptr)) CloseHandle(h);
    }
    return TRUE;
}
#endif
