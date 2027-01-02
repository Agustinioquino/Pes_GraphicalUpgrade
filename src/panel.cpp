// PES21 FX (08/11) - PANEL EN VIVO: servidor HTTP minimo SOLO en 127.0.0.1 (pedido de Agustin: "un entorno visual para revisar
// archivos del juego y probar valores, camaras, etc."). La pagina (PES21FX\panel\index.html, la misma que sirve el visor de
// archivos tools\visor\visor.py) mueve las filas del ini en vivo, maneja la camara libre, lee el log y saca capturas A/B sin
// pasar por el menu Insert.
//
//   [PES21FX] panel_puerto = 21021   (0 = apagado). Solo escucha en 127.0.0.1: nada de afuera de la PC puede entrar.
//   Las peticiones que cambian algo (POST) solo se aceptan sin Origin o con Origin http://127.0.0.1 / http://localhost (otra
//   pagina abierta en el navegador no puede tocar el juego).
//
//   GET  /api/ping                     estado: version, cuadro, menu abierto, bypass, partido
//   GET  /api/params                   live y base de las kParamCount filas (x y z w)
//   GET  /api/menu                     tarjetas del menu (titulo, seccion, interruptor, sliders con rango / opciones)
//   POST /api/set     cuerpo "i c v" por linea (fila, componente 0..3, valor): cambia live (no guarda)
//   POST /api/save                     guarda live en PES21FX.ini (lo mismo que Guardar del menu)
//   POST /api/reload                   recargar config + shaders (en el hilo de render, como F10)
//   POST /api/shaders                  recargar solo los shaders
//   POST /api/bypass?on=0|1            juego original / mod
//   GET  /api/log?from=N               PES21FX.log desde el byte N (cabecera X-Log-Size = tamano total)
//   GET  /api/cam                      camara del juego (ultima aplicada) + camara libre
//   POST /api/cam?x=&y=&z=&yaw=&pitch= pone la camara libre en esa pose (en grados); fov con /api/set 344 2
//   POST /api/shot?name=               captura del cuadro final -> PES21FX\capturas\panel\<name>.jpg
//   (22/12 q6o44g) CONTROL REMOTO, para probar en el juego real sin que Agustin toque nada (tools/control/control.py lo maneja):
//   POST /api/prueba?on=1|0            empieza / termina una prueba: lo que cambie /api/set vuelve solo a su valor al terminar, o a los 30 s
//                                      sin pedidos de prueba; mientras tanto el ini NO se guarda
//   POST /api/cara?yaw=&pitch=&half=&lift=   camara que sigue la cara: angulo en grados (0 = de frente), media altura visible y subir en metros; jugador=<nombre o numero> lo fija a ese
//   POST /api/movimiento?partes=&jugador=&solo=1   (23/12) corre la prueba en movimiento: partes 1 recorrido + 2 por tema + 4 comparar; jugador = parte del nombre o
//                                      id de la cara (va primero; con solo=1, solo ese); on=0 la corta.  GET /api/movimiento = como va
//   POST /api/cuadro?ps=<hash>&vs=&min=&saltar=&nombre=   (25/12) graba UN dibujo de ese pixel shader (min = indices minimos, saltar = cuantos pasar antes) en
//                                      PES21FX\capturas\cuadros\<nombre>.pesdraw para tools\pruebas\cuadro\redibujar.exe;  GET /api/cuadro = como va
//   GET  /api/datos                    contadores acumulados (pelo, SSS, GTAO...), ms de la placa por efecto, VRAM, errores de compilacion
//   GET  /api/archivo?ruta=cpk_dat/common/render/symbol/...   (23/12) una imagen de los simbolos del menu (escudo, miniface) leida por el
//                                      lector del propio juego (archivojuego.cpp); /api/archivo_existe?ruta= solo pregunta si esta
//   GET  /api/pantalla, POST/GET /api/mando, POST /api/pausa, GET/POST /api/tiempo   (24/12, 31/12) llevar el juego solo a una escena y mover la repeticion en pausa: ver estudio.cpp (lo maneja tools/estudio)
//   GET  /api/juego                    (01/01) que esta haciendo el juego: etapa de carga, listas de carga, estadio, ms de placa por etapa (estudio_juego.cpp, solo lectura)
//   GET/POST /api/escena, GET/POST /api/telon   (01/01) partido directo sin menus y pantalla de carga del Estudio: ver estudio_escena.cpp
//   GET  /api/shots                    lista de capturas del panel;  GET /capturas/<archivo> la imagen
//   GET  /<archivo>                    archivos estaticos de PES21FX\panel\ (index.html por defecto)
#include <winsock2.h>   // antes de core.h (windows.h): si no, winsock.h choca con winsock2.h
#include <ws2tcpip.h>
#include "core.h"
#include <cmath>
#include <string>
#include <vector>
#include <thread>
#include <atomic>
#include <cstring>
#include <algorithm>
#include <map>
#include <mutex>

#pragma comment(lib, "ws2_32.lib")

namespace fx {

static std::atomic<bool> s_wantReload{false}, s_wantShaders{false};
static std::mutex s_shotMx; static std::wstring s_shotPath; static std::atomic<int> s_shotState{0};   // 0 nada, 1 pedida, 2 lista, -1 fallo
static std::atomic<bool> s_started{false};
static int s_port = 0;
// prueba del control remoto: valor de antes de cada fila tocada (con g_cfgMutex)
static std::atomic<bool> s_test{false}; static std::atomic<double> s_testT{0.0}; static std::map<int, float> s_testOld; static std::atomic<bool> s_pausa{false};   // s_pausa: la puso /api/pausa
static std::atomic<bool> s_bypTest{false}; static std::atomic<double> s_anyT{-1e9};   // (31/12) bypass prendido DENTRO de una prueba (vuelve al terminar) / ultimo pedido al panel
bool PanelPausaPedida() { return s_pausa.load(std::memory_order_relaxed); }   // rastro.cpp: la prueba pidio la repeticion en pausa
double PanelUltimoPedido() { return s_anyT.load(std::memory_order_relaxed); }   // estudio.cpp
bool PanelTesting() { return s_test.load(); }
// (27/12, Agustin: "si estas usando la camara libre estas enfocando a messi") LA CAMARA REAL DE LA REPETICION desde el control remoto: 0 Baja (cuerpo),
// 1 Alta (rostro o pelota, con zoom), 2 Jugada, 3 Caminando; objetivo 0 = pelota, 1..22 jugadores. La de antes vuelve al terminar la prueba
static std::atomic<int> s_repOld{-1};   // modo * 100 + objetivo que tenia el
static void TestEnd(const char* why) {
    if (const int o = s_repOld.exchange(-1); o >= 0) { int m = -1, t = -1; if (ReplayCamGet(&m, &t) && m * 100 + t != o) ReplayCamSet(o / 100, o % 100); }
    std::lock_guard<std::mutex> lk(g_cfgMutex); if (!s_test.load()) return;
    g_shaderOff = 0;   // (27/12) el shader apagado con /api/shader
    PasadasOff("");    // (31/12) las pasadas del motor apagadas con /api/pasadas
    for (auto& kv : s_testOld) g_cfg.live[kv.first / 4][kv.first % 4] = kv.second;
    Log("control remoto: fin de la prueba (%s), %d valores devueltos", why, (int)s_testOld.size()); s_testOld.clear(); s_test = false;
    CalidadFinPrueba();   // (01/01) la calidad elegida para medir vuelve a la del usuario
    EstudioTiempoFin();   // (31/12) corta el movimiento de la repeticion y, si quedo corrida, arma la vuelta (estudio.cpp)
    if (s_bypTest.exchange(false) && g_cfg.bypass) { g_cfg.bypass = false; Log("control remoto: la prueba dejo la imagen original prendida, vuelve el mod"); }   // (31/12) si el programa se corto en medio
    if (s_pausa.exchange(false)) { FreeCamPhotoPause(false); FreeCamTestHold(false); }
}
static std::mutex s_datMx; static std::string s_datTxt; static std::atomic<int> s_datReq{0};   // el texto se arma en el hilo de render

static std::string JStr(const std::string& s) {
    std::string o = "\"";
    for (unsigned char ch : s) {
        switch (ch) {
        case '"': o += "\\\""; break; case '\\': o += "\\\\"; break;
        case '\n': o += "\\n"; break; case '\r': break; case '\t': o += "\\t"; break;
        default: if (ch < 0x20) { char b[8]; snprintf(b, 8, "\\u%04x", ch); o += b; } else o += (char)ch;
        }
    }
    return o + "\"";
}
static std::string JNum(float v) {
    if (!(v == v) || v > 3e38f || v < -3e38f) return "0";
    char b[32]; snprintf(b, 32, "%.6g", v); return b;
}
static std::string Narrow(const std::wstring& w) {
    int n = WideCharToMultiByte(CP_UTF8, 0, w.c_str(), -1, nullptr, 0, nullptr, nullptr);
    std::string s(n > 0 ? n - 1 : 0, '\0'); if (n > 1) WideCharToMultiByte(CP_UTF8, 0, w.c_str(), -1, &s[0], n, nullptr, nullptr); return s;
}
static std::wstring Widen(const std::string& s) {
    int n = MultiByteToWideChar(CP_UTF8, 0, s.c_str(), -1, nullptr, 0);
    std::wstring w(n > 0 ? n - 1 : 0, L'\0'); if (n > 1) MultiByteToWideChar(CP_UTF8, 0, s.c_str(), -1, &w[0], n); return w;
}
static std::string UrlDecode(const std::string& s) {
    std::string o;
    for (size_t i = 0; i < s.size(); i++) {
        if (s[i] == '+') o += ' ';
        else if (s[i] == '%' && i + 2 < s.size()) { o += (char)strtol(s.substr(i + 1, 2).c_str(), nullptr, 16); i += 2; }
        else o += s[i];
    }
    return o;
}
static std::string QueryArg(const std::string& q, const char* key) {
    std::string k = std::string(key) + "=";
    size_t p = 0;
    while (p < q.size()) {
        size_t e = q.find('&', p); if (e == std::string::npos) e = q.size();
        if (q.compare(p, k.size(), k) == 0) return UrlDecode(q.substr(p + k.size(), e - p - k.size()));
        p = e + 1;
    }
    return "";
}
static bool SafeName(const std::string& n) {
    if (n.empty() || n.size() > 120 || n.find("..") != std::string::npos) return false;
    for (unsigned char ch : n) if (!(isalnum(ch) || ch == '_' || ch == '-' || ch == '.' || ch == '/')) return false;
    return n[0] != '/';
}
static bool ReadFileAll(const std::wstring& path, std::string& out, long long from = 0, long long* total = nullptr) {
    HANDLE h = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, 0, nullptr);
    if (h == INVALID_HANDLE_VALUE) return false;
    LARGE_INTEGER sz{}; GetFileSizeEx(h, &sz);
    if (total) *total = sz.QuadPart;
    if (from < 0 || from > sz.QuadPart) from = 0;
    long long n = sz.QuadPart - from;
    if (n > 4 * 1024 * 1024) { from = sz.QuadPart - 4 * 1024 * 1024; n = 4 * 1024 * 1024; }   // maximo 4 MB por pedido
    LARGE_INTEGER p; p.QuadPart = from; SetFilePointerEx(h, p, nullptr, FILE_BEGIN);
    out.resize((size_t)n); DWORD rd = 0;
    BOOL ok = n == 0 || ReadFile(h, &out[0], (DWORD)n, &rd, nullptr);
    out.resize(rd);
    CloseHandle(h);
    return ok != FALSE;
}
static const char* Mime(const std::string& n) {
    auto ends = [&](const char* e) { size_t l = strlen(e); return n.size() >= l && _stricmp(n.c_str() + n.size() - l, e) == 0; };
    if (ends(".html")) return "text/html; charset=utf-8"; if (ends(".js")) return "text/javascript; charset=utf-8";
    if (ends(".css")) return "text/css; charset=utf-8"; if (ends(".json")) return "application/json";
    if (ends(".jpg") || ends(".jpeg")) return "image/jpeg"; if (ends(".png")) return "image/png"; if (ends(".svg")) return "image/svg+xml";
    if (ends(".ttf")) return "font/ttf";
    return "application/octet-stream";
}

static bool OriginOk(const std::string& origin) {
    if (origin.empty()) return true;
    return origin.rfind("http://127.0.0.1", 0) == 0 || origin.rfind("http://localhost", 0) == 0;
}

static void Send(SOCKET s, int code, const char* type, const std::string& body, const std::string& origin, const std::string& extra = "") {
    const char* msg = code == 200 ? "OK" : code == 204 ? "No Content" : code == 400 ? "Bad Request" : code == 403 ? "Forbidden" : code == 404 ? "Not Found" : "Error";
    std::string h = "HTTP/1.1 " + std::to_string(code) + " " + msg + "\r\nContent-Type: " + type + "\r\nContent-Length: " + std::to_string(body.size()) +
        "\r\nCache-Control: no-store\r\nConnection: close\r\n";
    if (!origin.empty() && OriginOk(origin)) h += "Access-Control-Allow-Origin: " + origin + "\r\nAccess-Control-Allow-Methods: GET, POST, OPTIONS\r\nAccess-Control-Allow-Headers: Content-Type\r\nAccess-Control-Expose-Headers: X-Log-Size\r\n";
    h += extra + "\r\n";
    std::string all = h + body;
    const char* p = all.data(); int left = (int)all.size();
    while (left > 0) { int k = send(s, p, left, 0); if (k <= 0) break; p += k; left -= k; }
}

// ---------------------------------------------------------------- respuestas
static std::string ApiPing() {
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    const MatchInfo& m = g_cfg.match;
    std::string o = "{\"mod\":\"PES21FX\",\"params\":" + std::to_string(kParamCount) + ",\"frame\":" + std::to_string(PresentNo()) +
        ",\"menu\":" + (g_menuOpen.load() ? "1" : "0") + ",\"bypass\":" + (g_cfg.bypass ? "1" : "0") + ",\"freecam\":" + (FreeCamActive() ? "1" : "0") +
        ",\"bb\":[" + std::to_string(g_bbW) + "," + std::to_string(g_bbH) + "]" +
        ",\"match\":{\"known\":" + (m.known ? "1" : "0") + ",\"stadium\":" + std::to_string(m.stadium) + ",\"timeofday\":" + std::to_string(m.timeofday) +
        ",\"weather\":" + std::to_string(m.weather) + ",\"season\":" + std::to_string(m.season) + "}" +
        ",\"preset\":" + JStr(g_cfg.presetActive.file) + ",\"dir\":" + JStr(Narrow(g_cfg.baseDir)) + "}";
    return o;
}
static std::string ApiParams() {
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    std::string o; o.reserve(kParamCount * 80);
    o += "{\"n\":" + std::to_string(kParamCount) + ",\"live\":[";
    for (int i = 0; i < kParamCount; i++) { if (i) o += ','; o += '['; for (int c = 0; c < 4; c++) { if (c) o += ','; o += JNum(g_cfg.live[i][c]); } o += ']'; }
    o += "],\"base\":[";
    for (int i = 0; i < kParamCount; i++) { if (i) o += ','; o += '['; for (int c = 0; c < 4; c++) { if (c) o += ','; o += JNum(g_cfg.base[i][c]); } o += ']'; }
    o += "],\"defined\":[";
    for (int i = 0; i < kParamCount; i++) { if (i) o += ','; int m = 0; for (int c = 0; c < 4; c++) if (g_cfg.info[i][c].defined) m |= 1 << c; o += std::to_string(m); }
    o += "],\"comment\":{";
    bool first = true;
    for (int i = 0; i < kParamCount; i++) for (int c = 0; c < 4; c++) {
        const std::string& cm = g_cfg.info[i][c].comment; if (cm.empty()) continue;
        if (!first) o += ','; first = false;
        o += "\"" + std::string(1, "xyzw"[c]) + std::to_string(i) + "\":" + JStr(cm);
    }
    o += "}}";
    return o;
}
static std::string ApiMenu() {
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    std::string o = "{\"lang\":" + std::to_string(g_cfg.lang) + ",\"groups\":[";
    bool fg = true;
    for (const MenuGroup& g : g_cfg.groups) {
        if (!fg) o += ','; fg = false;
        o += "{\"id\":" + JStr(g.id) + ",\"title\":" + JStr(LS(g.title, g.titleEn)) + ",\"section\":" + JStr(LS(g.section, g.sectionEn)) +
             ",\"desc\":" + JStr(LS(g.desc, g.descEn)) + ",\"t\":[" + std::to_string(g.tIdx) + "," + std::to_string(g.tComp) + "],\"special\":" + JStr(g.special) + ",\"sliders\":[";
        bool fs = true;
        for (const MenuSlider& s : g.sliders) {
            if (!fs) o += ','; fs = false;
            o += "{\"i\":" + std::to_string(s.idx) + ",\"c\":" + std::to_string(s.comp) + ",\"label\":" + JStr(LS(s.label, s.labelEn)) +
                 ",\"lo\":" + JNum(s.lo) + ",\"hi\":" + JNum(s.hi) + ",\"fmt\":" + JStr(s.fmt) + ",\"help\":" + JStr(LS(s.help, s.helpEn));
            if (!s.ext.empty()) {
                auto it = g_cfg.clothVals.find(s.ext);
                o += ",\"ext\":" + JStr(s.ext) + ",\"value\":" + JNum(it != g_cfg.clothVals.end() ? it->second : s.def);
            }
            if (!s.options.empty()) {
                o += ",\"options\":[";
                const auto& opts = (g_cfg.lang != 0 && s.optionsEn.size() == s.options.size()) ? s.optionsEn : s.options;
                for (size_t k = 0; k < opts.size(); k++) { if (k) o += ','; o += JStr(opts[k]); }
                o += "],\"optVals\":[";
                for (size_t k = 0; k < s.optVals.size(); k++) { if (k) o += ','; o += JNum(s.optVals[k]); }
                o += "]";
            }
            o += "}";
        }
        o += "]}";
    }
    o += "]}";
    return o;
}
static std::string ApiSet(const std::string& body, const std::string& query) {
    std::string src = body;
    if (src.empty() && !query.empty()) src = QueryArg(query, "i") + " " + QueryArg(query, "c") + " " + QueryArg(query, "v");
    int n = 0, bad = 0;
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    size_t p = 0;
    while (p < src.size()) {
        size_t e = src.find('\n', p); if (e == std::string::npos) e = src.size();
        std::string line = src.substr(p, e - p); p = e + 1;
        int i = -1, c = -1; float v = 0;
        if (sscanf(line.c_str(), "%d %d %f", &i, &c, &v) == 3) {
            if (i >= 0 && i < kParamCount && c >= 0 && c < 4 && v == v) { if (s_test.load()) s_testOld.emplace(i * 4 + c, g_cfg.live[i][c]); g_cfg.live[i][c] = v; n++; } else bad++;
        } else {
            // "ext seccion.clave valor": cloth-mod\cloth.ini (el mod de ropa lo relee solo)
            char key[128] = {}; float fv = 0;
            if (sscanf(line.c_str(), "ext %127s %f", key, &fv) == 2) { g_cfg.clothVals[key] = fv; g_cfg.clothDirty = true; g_cfg.clothChangeT = Now(); n++; }
            else if (!line.empty() && line != "\r") bad++;
        }
    }
    return "{\"ok\":" + std::to_string(n) + ",\"bad\":" + std::to_string(bad) + "}";
}
static std::string ApiShots() {
    std::wstring dir = g_cfg.baseDir + L"capturas\\panel\\";
    WIN32_FIND_DATAW fd; HANDLE h = FindFirstFileW((dir + L"*.jpg").c_str(), &fd);
    std::vector<std::string> names;
    if (h != INVALID_HANDLE_VALUE) { do names.push_back(Narrow(fd.cFileName)); while (FindNextFileW(h, &fd)); FindClose(h); }
    std::sort(names.begin(), names.end());
    std::string o = "{\"state\":" + std::to_string(s_shotState.load()) + ",\"files\":[";
    for (size_t i = 0; i < names.size(); i++) { if (i) o += ','; o += JStr(names[i]); }
    return o + "]}";
}

static std::string DatosText() {   // hilo de render
    std::string o; char b[400]; double g = 0, z[kGpuZoneN] = {}; int gn = 0; GpuMeterTotals(g, gn, z); double use = 0, bud = 0, peak = 0; GpuMeterMem(use, bud, peak);
    snprintf(b, sizeof b, "cuadro=%d\nhora=%.3f\nescena=%s\nmenu=%d\nprueba=%d\n", PresentNo(), Now(), MotorPageActive() ? "motor" : (ReplayNow() || ReplayViewerCalled()) ? "repeticion" : g_simTick.load() >= 0 ? "partido" : "menu_o_editar", g_menuOpen.load() ? 1 : 0, s_test.load() ? 1 : 0); o += b;
    snprintf(b, sizeof b, "vram_mb=%.0f\nvram_tope_mb=%.0f\nvram_pico_mb=%.0f\nshaders_activos=%d\nshaders_fallidos=%d\n", use, bud, peak, g_replacedCount.load(), g_failedCount.load()); o += b;
    snprintf(b, sizeof b, "camara_libre=%d\nsigue_cara=%d\nojo=%.3f %.3f %.3f\nproy_y=%.4f\n", FreeCamActive() ? 1 : 0, g_cfg.live[346][2] > 0.5f ? 1 : 0, g_eyePos[0], g_eyePos[1], g_eyePos[2], g_projY); o += b;
    // acumulados desde el arranque: control.py resta dos lecturas y divide por los cuadros
    static const char* const kN[kDcN] = { "sss_pantalla", "gtao", "ssgi", "sol_medido", "shadowmap_arma", "shadowmap_dibujos", "sombra_personaje", "sss_cara_atlas", "sss_cuerpo_atlas", "sss_cuerpo_medidas", "caras", "caras_sss_textura", "cuerpo", "cuerpo_sss_textura", "sombra_personaje_cuerpo", "composiciones" };
    snprintf(b, sizeof b, "n_pelo_pasada_propia=%u\nn_pelo_en_vivo=%u\n", g_hairOwnTotal.load(), g_hairSimTotal.load()); o += b;
    for (int k = 0; k < kDcN; k++) { snprintf(b, sizeof b, "n_%s=%u\n", kN[k], g_dbgCnt[k].load()); o += b; }
    { std::vector<RevItem> rv; RevisionItems(rv); for (auto& x : rv) o += std::string("revision=") + (x.level == 2 ? "MAL " : x.level == 1 ? "aviso " : x.level == 0 ? "bien " : "- ") + x.text + "\n"; }   // (22/12 tc7k1c) revision.cpp
    // (22/12 noche) PELO: para verificar que funciona, no solo que corre. 640 = hebras desde tarjetas (acumulados: restar dos lecturas)
    snprintf(b, sizeof b, "n_pelo640_pelos=%llu\nn_pelo640_dibujos=%llu\nn_pelo640_dibujos_sin_pelos=%llu\n", g_hairGeoPelos.load(), g_hairGeoDibujos.load(), g_hairGeoCeros.load()); o += b;
    { HairSimDbg d; { std::lock_guard<std::mutex> lk(g_hairSimDbgMx); d = g_hairSimDbg; }
      snprintf(b, sizeof b, "pelo_vivo_estado=%s\npelo_vivo_cabeza=%.3f %.3f %.3f\npelo_vivo_cabeza_alto_m=%.3f\npelo_vivo_arranques_sin_recorrido=%u\npelo_vivo_arranques_con_recorrido=%u\npelo_vivo_cabeza_fuera=%u\n",
               d.estado == 1 ? "andando" : d.estado == 2 ? "cabeza_fuera_de_lugar" : "apagado", d.head[0], d.head[1], d.head[2], d.alto, d.frio, d.tibio, d.fuera); o += b; }
    snprintf(b, sizeof b, "gpu_total_ms=%.3f\ngpu_cuadros=%d\n", g, gn); o += b;
    for (int k = 0; k < kGpuZoneN; k++) { snprintf(b, sizeof b, "gpu_zona[%s]=%.3f\n", GpuZoneName(k), z[k]); o += b; }
    { std::lock_guard<std::mutex> lk(g_errMutex); for (auto& e : g_compileErrors) { std::string l = e; for (auto& ch : l) if (ch == '\n' || ch == '\r') ch = ' '; o += "error_shader=" + l + "\n"; } }
    return o;
}
static float QueryF(const std::string& q, const char* k, float def) { const std::string v = QueryArg(q, k); if (v.empty()) return def; const float f = (float)atof(v.c_str()); return f == f ? f : def; }

static void Handle(SOCKET s) {
    DWORD to = 4000; setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, (const char*)&to, sizeof to);
    std::string req; char buf[8192];
    size_t hdrEnd = std::string::npos;
    while (hdrEnd == std::string::npos && req.size() < 65536) {
        int k = recv(s, buf, sizeof buf, 0); if (k <= 0) return;
        req.append(buf, k); hdrEnd = req.find("\r\n\r\n");
    }
    if (hdrEnd == std::string::npos) return;
    std::string head = req.substr(0, hdrEnd), body = req.substr(hdrEnd + 4);
    std::string method, target;
    { size_t a = head.find(' '), b = head.find(' ', a + 1); if (a == std::string::npos || b == std::string::npos) return; method = head.substr(0, a); target = head.substr(a + 1, b - a - 1); }
    auto header = [&](const char* name) -> std::string {
        std::string lh = head; for (auto& ch : lh) ch = (char)tolower((unsigned char)ch);
        std::string key = std::string("\r\n") + name + ":";
        size_t p = lh.find(key); if (p == std::string::npos) return "";
        size_t e = head.find("\r\n", p + 2); std::string v = head.substr(p + key.size(), e - p - key.size());
        while (!v.empty() && v[0] == ' ') v.erase(0, 1); return v;
    };
    const std::string origin = header("origin");
    const size_t clen = (size_t)std::max(0, atoi(header("content-length").c_str()));
    while (body.size() < clen && body.size() < 1024 * 1024) { int k = recv(s, buf, sizeof buf, 0); if (k <= 0) break; body.append(buf, k); }
    std::string path = target, query;
    { size_t q = target.find('?'); if (q != std::string::npos) { path = target.substr(0, q); query = target.substr(q + 1); } }
    path = UrlDecode(path);
    if (method == "OPTIONS") { Send(s, 204, "text/plain", "", origin); return; }
    if (!OriginOk(origin)) { Send(s, 403, "text/plain", "origen no permitido", origin); return; }
    const bool post = method == "POST";
    const char* J = "application/json";
    s_anyT = Now();
    if (post || path == "/api/datos" || path == "/api/pasadas") s_testT = Now();   // la prueba sigue viva mientras lleguen pedidos suyos
    if (path == "/api/datos") {
        s_datReq = 1; for (int i = 0; i < 300 && s_datReq.load(); i++) Sleep(10);
        if (s_datReq.exchange(0)) { Send(s, 500, "text/plain", "el juego no dibuja", origin); return; }
        std::string t; { std::lock_guard<std::mutex> lk(s_datMx); t = s_datTxt; } Send(s, 200, "text/plain; charset=windows-1252", t, origin); return;
    }
    if (path == "/api/cuadro") {   // (25/12 tc7k1c) graba un dibujo del juego para el entorno de pruebas (cuadro.cpp)
        if (post) { const uint64_t ps = strtoull(QueryArg(query, "ps").c_str(), nullptr, 16), vs = strtoull(QueryArg(query, "vs").c_str(), nullptr, 16);
            if (!ps) { Send(s, 400, "text/plain", "falta ps=<hash>", origin); return; }
            if (!CuadroPedir(ps, vs, (UINT)QueryF(query, "min", 0), (int)QueryF(query, "saltar", 0), QueryArg(query, "nombre"), "nota=" + QueryArg(query, "nota"))) { Send(s, 409, "text/plain", "ya hay un pedido en curso", origin); return; }
            for (int i = 0; i < 600 && g_cuadroWant.load(); i++) Sleep(10); }
        Send(s, 200, "text/plain; charset=windows-1252", CuadroEstado(), origin); return;
    }
    if (path == "/api/inventario") {   // (24/12 tc7k1c) que modelos y que shaders dibujan ESTE cuadro (solo lectura): para saber quien dibuja una cara sin correr la prueba completa
        g_dbgInvReq.store(1); Sleep(900);
        const std::string t = DbgInvText(); if (g_dbgInvReq.load() || t.empty()) { Send(s, 500, "text/plain", "el juego no dibuja", origin); return; }
        Send(s, 200, "text/plain; charset=windows-1252", t, origin); return;
    }
    if (!post && path == "/api/pasadas") {   // (31/12 tc7k1c) pasadas del motor: lista, o medida con ?medir=<cuadros>
        const std::string t = PasadasPedir((int)QueryF(query, "medir", 0)); s_testT = Now();
        if (t.empty()) { Send(s, 503, "text/plain", "el juego no dibuja o el exe es otro", origin); return; }
        Send(s, 200, "text/plain; charset=windows-1252", t, origin); return;
    }
    if (!post && path == "/api/perfil") {   // (31/12 tc7k1c) ms de la placa por shader (los 40 mas caros), con x375 prendida; tarda 120 cuadros
        if (g_cfg.live[375][0] < 0.5f) { Send(s, 409, "text/plain", "prende x375 (el medidor) dentro de una prueba", origin); return; }
        const int r0 = GpuShaderProfRuns(); GpuShaderProfKick(); for (int i = 0; i < 400 && GpuShaderProfRuns() == r0; i++) { Sleep(100); s_testT = Now(); }
        if (GpuShaderProfRuns() == r0) { Send(s, 503, "text/plain", "el juego no dibuja o el medidor esta apagado en el ini", origin); return; }
        Send(s, 200, "text/plain; charset=windows-1252", GpuShaderProfReport(), origin); return;
    }
    if (path == "/api/pantalla") { Send(s, 200, J, EstudioPantalla(), origin); return; }   // (24/12) estudio.cpp
    if (path == "/api/escena") {   // (01/01) estudio_escena.cpp: partido directo sin menus (lo arma el Estudio; los archivos de flujo los sirve Sider)
        if (!post) { Send(s, 200, J, QueryArg(query, "equipos") == "1" ? EstudioEscenaEquipos() : EstudioEscenaEstado(), origin); return; }
        if (QueryArg(query, "soltar") == "1") { EstudioEscenaSoltar(); Send(s, 200, J, EstudioEscenaEstado(), origin); return; }
        const std::string salto = QueryArg(query, "salto");   // (01/01 v2) titulo, menu (del menu principal hacia el partido armado), saque, salir (de la pausa al menu)
        if (!salto.empty()) { const std::string e = EstudioEscenaSaltar(salto); Send(s, 200, J, e.empty() ? EstudioEscenaEstado() : "{\"ok\":0,\"error\":" + JStr(e) + "}", origin); return; }
        const auto eq = [&](const char* k) { const float v = QueryF(query, k, 0); return v >= 1.0f && v <= 262143.0f ? (unsigned)v : 0u; };   // 0 = falta o fuera de rango: Armar lo rechaza
        const auto en = [&](const char* k, float d) { const float v = QueryF(query, k, d); return v >= -1.0f && v <= 1000.0f ? (int)v : -1; };
        const int dir[6] = { en("directo", 0) == 1 ? 1 : 0, en("estadio", 0), en("hora", -1), en("clima", -1), en("estacion", -1), en("minutos", 0) };   // (01/01 v3) sin crear la pantalla previa
        const std::string e = EstudioEscenaArmar(eq("local"), eq("visita"), en("mando", -1), en("lado", 0), en("importancia", -1), QueryF(query, "seg", 180), dir);
        Send(s, 200, J, e.empty() ? EstudioEscenaEstado() : "{\"ok\":0,\"error\":" + JStr(e) + "}", origin); return;
    }
    if (path == "/api/etapas") {   // (01/01) estudio_etapas.cpp: frenar la carga en una etapa, de a una, y partes del estadio
        std::string e;
        if (post) {
            const float seg = QueryF(query, "seg", 120), et = QueryF(query, "frenar", 0), sb = QueryF(query, "sub", -1); const std::string parte = QueryArg(query, "parte");
            if (QueryArg(query, "soltar") == "1") EstudioEtapasSoltar();
            else if (QueryArg(query, "seguir") == "1") e = EstudioEtapasSeguir();
            else if (!parte.empty()) e = EstudioEtapasParte(parte, QueryArg(query, "ver") != "0", QueryF(query, "seg", 300));
            else if (QueryArg(query, "paso") == "1") e = EstudioEtapasFrenar(0, -1, true, seg);
            else e = EstudioEtapasFrenar(et >= 1.0f && et <= 100.0f ? (int)et : 0, sb >= 0.0f && sb <= 255.0f ? (int)sb : -1, false, seg);
        }
        Send(s, 200, J, e.empty() ? EstudioEtapasEstado() : "{\"ok\":0,\"error\":" + JStr(e) + "}", origin); return;
    }
    if (path == "/api/juego" && !post) { Send(s, 200, J, EstudioJuegoEstado(), origin); return; }   // (01/01) estudio_juego.cpp: etapas de carga, listas y ms de placa por etapa (solo lectura)
    if (path == "/api/telon") {   // (01/01) estudio_escena.cpp: la pantalla de carga del Estudio encima del juego (se va sola)
        if (post) EstudioTelon(QueryArg(query, "on") == "1", QueryArg(query, "texto"), QueryF(query, "seg", 45));
        Send(s, 200, J, EstudioTelonEstado(), origin); return;
    }
    if (path == "/api/tiempo") {   // (31/12) estudio.cpp: la repeticion en pausa a un punto exacto, ida y vuelta (probar avanzar / retroceder)
        if (post) {
            if (!s_test.load() || !s_pausa.load()) { Send(s, 409, J, "{\"ok\":0,\"error\":\"primero /api/prueba?on=1 y /api/pausa?on=1\"}", origin); return; }
            if (EstudioOnline()) { Send(s, 200, J, "{\"ok\":0,\"error\":\"en los modos online no se toca nada\"}", origin); return; }
            if (!FreeCamPadState().paused) { Send(s, 200, J, "{\"ok\":0,\"error\":\"la repeticion no esta en pausa (la soltaron con un boton?)\"}", origin); return; }
            const std::string e = EstudioTiempoIr(QueryArg(query, "mover"), QueryArg(query, "ir"));
            if (!e.empty()) { Send(s, 200, J, "{\"ok\":0,\"error\":" + JStr(e) + "}", origin); return; }
        }
        s_testT = Now();   // mientras el Estudio mira como va el movimiento, la prueba sigue viva
        Send(s, 200, J, EstudioTiempo(), origin); return;
    }
    if (path == "/api/mando" && !post) { Send(s, 200, "text/plain; charset=utf-8", EstudioAnotado(), origin); return; }
    if (path == "/api/ping") { Send(s, 200, J, ApiPing(), origin); return; }
    if (path == "/api/archivo" || path == "/api/archivo_existe") {   // (23/12 vcc50i) imagen de los simbolos del menu leida por el propio juego (menu nuevo)
        const std::string ruta = UrlDecode(QueryArg(query, "ruta"));
        if (path == "/api/archivo_existe") { char t[64]; snprintf(t, sizeof t, "{\"r\":%d}", GameFileExists(ruta)); Send(s, 200, J, t, origin); return; }
        std::vector<unsigned char> b; const int r = GameFileRead(ruta, b);
        if (r == 0) Send(s, 200, ruta.size() > 4 && ruta.compare(ruta.size() - 4, 4, ".png") == 0 ? "image/png" : "application/octet-stream", std::string((const char*)b.data(), b.size()), origin);
        else Send(s, r == 1 ? 404 : r == 2 ? 400 : 503, "text/plain", r == 1 ? "no existe" : r == 2 ? "ruta no permitida" : r == 3 ? "el juego no esta listo" : "no se pudo leer", origin);
        return;
    }
    if (path == "/api/params") { Send(s, 200, J, ApiParams(), origin); return; }
    if (!post && path == "/api/calidad") { Send(s, 200, J, CalidadJson(), origin); return; }   // (01/01) calidad.cpp
    if (path == "/api/menu") { Send(s, 200, J, ApiMenu(), origin); return; }
    if (path == "/api/log") {
        std::string txt; long long total = 0; long long from = _atoi64(QueryArg(query, "from").c_str());
        if (!ReadFileAll(g_cfg.baseDir + L"PES21FX.log", txt, from, &total)) { Send(s, 404, "text/plain", "sin log", origin); return; }
        Send(s, 200, "text/plain; charset=windows-1252", txt, origin, "X-Log-Size: " + std::to_string(total) + "\r\n"); return;
    }
    if (path == "/api/repcam") {
        ReplayCamWantPos(); int m = -1, t = -1; bool ok = ReplayCamGet(&m, &t); if (!ok) { Send(s, 200, J, "{\"ok\":0,\"error\":\"no hay repeticion abierta\"}", origin); return; }
        for (int k = 0; k < 100; k++) { float p[3]; if (ReplayCamPos(t, p)) break; Sleep(10); }   // las posiciones llegan en el cuadro que sigue
        FaceItem L[64]; const int n = ExprFaceList(L, 64, true);
        if (post) {
            const std::string mo = QueryArg(query, "modo"), ob = QueryArg(query, "objetivo"), who = QueryArg(query, "jugador"); int mode = mo.empty() ? -1 : atoi(mo.c_str()), tgt = ob.empty() ? -1 : atoi(ob.c_str());
            if (mode > 3 || tgt > 22) { Send(s, 200, J, "{\"ok\":0,\"error\":\"modo 0 a 3, objetivo 0 a 22\"}", origin); return; }
            if (!who.empty()) { float bd = 0.8f; for (int i = 0; i < n; i++) if (FaceItemIs(L[i], who)) for (int k = 1; k < 23; k++) { float p[3]; if (!ReplayCamPos(k, p)) continue; const float e = hypotf(p[0] - L[i].c[0], p[2] - L[i].c[2]); if (e < bd) { bd = e; tgt = k; } }
                if (tgt < 1) { Send(s, 200, J, "{\"ok\":0,\"error\":\"no encuentro a ese jugador en la repeticion\"}", origin); return; } }
            if (mode >= 0 || tgt >= 0) { if (s_test.load() && s_repOld.load() < 0) s_repOld = m * 100 + t; g_cfg.live[344][0] = 0.0f; g_cfg.live[346][0] = 0.0f; ReplayCamSet(mode, tgt); }
            float a = 0, z = 0; const std::string gi = QueryArg(query, "giro"), su = QueryArg(query, "sumar"), zo = QueryArg(query, "zoom");
            if ((!gi.empty() || !su.empty() || !zo.empty()) && CamReplayAngle(&a, &z, false)) {
                if (!gi.empty()) a = QueryF(query, "giro", 0) * 0.0174533f; if (!su.empty()) a += QueryF(query, "sumar", 0) * 0.0174533f;
                if (!zo.empty()) z = m == 0 ? std::clamp(QueryF(query, "zoom", 4), 3.0f, 7.5f) : std::clamp(QueryF(query, "zoom", 130), 40.0f, 600.0f); CamReplayAngle(&a, &z, true); }
            Send(s, 200, J, "{\"ok\":1,\"objetivo\":" + std::to_string(tgt >= 0 ? tgt : t) + "}", origin); return;
        }
        // a quien mira y cuanto falta girar para verlo de frente (el angulo de la camara crece igual que el rumbo en el mundo, medido el 23/12)
        float a = 0, z = 0, p[3]; const bool ang = CamReplayAngle(&a, &z, false); std::string who; float fr = 0; bool frOk = false;
        if (t > 0 && ReplayCamPos(t, p)) { const FaceItem* b = nullptr; float bd = 0.8f; for (int i = 0; i < n; i++) { const float e = hypotf(p[0] - L[i].c[0], p[2] - L[i].c[2]); if (e < bd) { bd = e; b = &L[i]; } }
            float c[3], fw[3], up[3]; double age = 1e9; if (b) { who = b->name; if (ExprHeadNow(b->node, c, fw, up, &age)) { fr = atan2f(fw[0], fw[2]) - atan2f(g_eyePos[0] - p[0], g_eyePos[2] - p[2]); fr = atan2f(sinf(fr), cosf(fr)); frOk = true; } } }
        Send(s, 200, J, "{\"ok\":1,\"modo\":" + std::to_string(m) + ",\"objetivo\":" + std::to_string(t) + ",\"jugador\":" + JStr(who) + ",\"angulo_ok\":" + (ang ? "1" : "0") + ",\"giro\":" + JNum(a * 57.29578f) + ",\"zoom\":" + JNum(z) +
            ",\"frente_ok\":" + (frOk ? "1" : "0") + ",\"frente\":" + JNum(fr * 57.29578f) + "}", origin); return;
    }
    if (path == "/api/cam") {
        if (post) {
            float pos[3] = { (float)atof(QueryArg(query, "x").c_str()), (float)atof(QueryArg(query, "y").c_str()), (float)atof(QueryArg(query, "z").c_str()) };
            FreeCamSetPose(pos, (float)atof(QueryArg(query, "yaw").c_str()) * 0.0174533f, (float)atof(QueryArg(query, "pitch").c_str()) * 0.0174533f);
            Send(s, 200, J, "{\"ok\":1}", origin); return;
        }
        float gp[3] = {}, gt[3] = {}; int gid = -1, gf = -1; bool have = CamHookLast(gp, gt, &gid, &gf);
        float fp[3] = {}, yaw = 0, pitch = 0; bool on = FreeCamGetPose(fp, &yaw, &pitch);
        char b[640];
        snprintf(b, sizeof b, "{\"game\":{\"ok\":%d,\"pos\":[%s,%s,%s],\"tgt\":[%s,%s,%s],\"id\":%d,\"frame\":%d},\"free\":{\"on\":%d,\"pos\":[%s,%s,%s],\"yaw\":%s,\"pitch\":%s,\"zoom\":%s,\"fov\":%s,\"speed\":%s}}",
            have ? 1 : 0, JNum(gp[0]).c_str(), JNum(gp[1]).c_str(), JNum(gp[2]).c_str(), JNum(gt[0]).c_str(), JNum(gt[1]).c_str(), JNum(gt[2]).c_str(), gid, gf,
            on ? 1 : 0, JNum(fp[0]).c_str(), JNum(fp[1]).c_str(), JNum(fp[2]).c_str(), JNum(yaw * 57.2958f).c_str(), JNum(pitch * 57.2958f).c_str(),
            JNum(g_cfg.live[344][2]).c_str(), JNum(g_cfg.live[345][3]).c_str(), JNum(g_cfg.live[344][1]).c_str());
        Send(s, 200, J, b, origin); return;
    }
    if (path == "/api/movimiento" && !post) { Send(s, 200, J, "{\"estado\":" + JStr(PruebaMovState()) + "}", origin); return; }
    if (path == "/api/shots") { Send(s, 200, J, ApiShots(), origin); return; }
    if (path.rfind("/capturas/", 0) == 0) {
        std::string n = path.substr(10);
        if (!SafeName(n) || n.find('/') != std::string::npos) { Send(s, 400, "text/plain", "nombre", origin); return; }
        std::string data; if (!ReadFileAll(g_cfg.baseDir + L"capturas\\panel\\" + Widen(n), data)) { Send(s, 404, "text/plain", "no existe", origin); return; }
        Send(s, 200, Mime(n), data, origin); return;
    }
    if (post) {
        if (path == "/api/prueba") {
            if (QueryArg(query, "on") == "1") { std::lock_guard<std::mutex> lk(g_cfgMutex); if (!s_test.load()) { s_testOld.clear(); CalidadInicioPrueba(); s_test = true; Log("control remoto: empieza una prueba (el ini no se guarda hasta que termine)"); } }
            else TestEnd("pedido");
            Send(s, 200, J, s_test.load() ? "{\"prueba\":1}" : "{\"prueba\":0}", origin); return;
        }
        if (path == "/api/cara") {
            const std::string who = QueryArg(query, "jugador"); std::string nm; unsigned id = 0;
            if (!who.empty() && !FreeCamFaceWho(who, nm, id)) { Send(s, 200, J, "{\"ok\":0,\"error\":\"ese jugador no esta en la cancha\"}", origin); return; }
            FreeCamFaceView(QueryF(query, "yaw", 0) * 0.0174533f, QueryF(query, "pitch", 0) * 0.0174533f, QueryF(query, "half", 0.2f), QueryF(query, "lift", 0)); Send(s, 200, J, "{\"ok\":1,\"id\":" + std::to_string(id) + "}", origin); return; }
        if (path == "/api/movimiento") {   // (23/12) prueba en movimiento sin tocar el menu
            if (QueryArg(query, "on") == "0") PruebaStopRequest();
            else { const std::string p = QueryArg(query, "partes"); PruebaMovRequest(p.empty() ? 7 : atoi(p.c_str()), QueryArg(query, "jugador"), QueryArg(query, "solo") == "1"); }
            Send(s, 200, J, "{\"ok\":1}", origin); return;
        }
        if (path == "/api/mando") {
            const std::string g = QueryArg(query, "grabar"), b = QueryArg(query, "b"), c = QueryArg(query, "campo"), q = QueryArg(query, "seq");
            if (!c.empty()) { EstudioCampo(atoi(c.c_str())); Send(s, 200, J, "{\"ok\":1}", origin); return; }
            if (!g.empty()) { EstudioGrabar(g == "1"); Send(s, 200, J, "{\"ok\":1}", origin); return; }
            if (b.empty() || b == "0") { EstudioSoltarMando(); Send(s, 200, J, "{\"ok\":1}", origin); return; }
            const std::string e = EstudioApretar(atoi(b.c_str()), (int)QueryF(query, "ms", 90), q.empty() ? -1 : atoll(q.c_str()));
            Send(s, 200, J, e.empty() ? "{\"ok\":1}" : "{\"ok\":0,\"error\":" + JStr(e) + "}", origin); return;
        }
        if (path == "/api/pausa") {   // solo dentro de una prueba: al terminar (o a los 30 s sin pedidos) el juego sigue solo
            const bool on = QueryArg(query, "on") == "1" && s_test.load();
            if (on && EstudioOnline()) { Send(s, 200, J, "{\"pausa\":0,\"error\":\"en los modos online no se toca nada\"}", origin); return; }
            if (!on) EstudioTiempoParar();
            // solo si cambia: no toca una pausa que haya puesto Agustin en el modo foto. Al prender, primero la prueba toma el visor (si no, la camara
            // libre apagada borra la pausa: freecam.cpp PhotoReset) y rastro.cpp la mantiene al tomar la linea (PanelPausaPedida)
            if (s_pausa.exchange(on) != on) { if (on) { FreeCamTestHold(true); FreeCamPhotoPause(true); } else { FreeCamPhotoPause(false); FreeCamTestHold(false); } }
            Send(s, 200, J, on ? "{\"pausa\":1}" : "{\"pausa\":0}", origin); return;
        }
        if (path == "/api/set") { Send(s, 200, J, ApiSet(body, query), origin); return; }
        if (path == "/api/save") { bool ok = SaveConfigValues(); Log("panel: valores guardados (%s)", ok ? "ok" : "fallo"); Send(s, 200, J, ok ? "{\"ok\":1}" : "{\"ok\":0}", origin); return; }
        if (path == "/api/reload") { s_wantReload = true; Send(s, 200, J, "{\"ok\":1}", origin); return; }
        if (path == "/api/shaders") { s_wantShaders = true; Send(s, 200, J, "{\"ok\":1}", origin); return; }
        // (27/12 tc7k1c, Agustin: "hace una pasada por cada shadder") apaga UN shader del mod (el juego dibuja con el suyo) sin tocar archivos: POST /api/shader?off=<hash>, off=0 lo devuelve. Solo dentro de una prueba: al terminar, o a los 30 s sin pedidos, vuelve solo
        if (path == "/api/shader") {
            const uint64_t h = strtoull(QueryArg(query, "off").c_str(), nullptr, 16); std::lock_guard<std::mutex> lk(g_cfgMutex);
            if (h && !s_test.load()) { Send(s, 409, J, "{\"ok\":0,\"error\":\"primero /api/prueba?on=1\"}", origin); return; }
            g_shaderOff = h; Send(s, 200, J, "{\"ok\":1}", origin); return; }
        if (path == "/api/pasadas") {
            const std::string off = QueryArg(query, "off"); std::lock_guard<std::mutex> lk(g_cfgMutex);
            if (!off.empty() && !s_test.load()) { Send(s, 409, J, "{\"ok\":0,\"error\":\"primero /api/prueba?on=1\"}", origin); return; }
            Send(s, 200, J, PasadasOff(off) ? "{\"ok\":1}" : "{\"ok\":0,\"error\":\"esa pasada no se puede apagar\"}", origin); return; }
        if (path == "/api/calidad") {   // (01/01 tc7k1c) ?modo=auto | personal | calidad_3_alta.ini ; dentro de una prueba no se guarda
            const bool ok = CalidadElegir(QueryArg(query, "modo"), !s_test.load());
            Send(s, ok ? 200 : 404, J, ok ? CalidadJson() : "{\"ok\":0,\"error\":\"no existe ese preset\"}", origin); return; }
        if (path == "/api/bypass") { { std::lock_guard<std::mutex> lk(g_cfgMutex); const bool on = atoi(QueryArg(query, "on").c_str()) != 0;
                if (on && !g_cfg.bypass && s_test.load()) s_bypTest = true; else if (!on) s_bypTest = false;   // (31/12) prendido dentro de una prueba: TestEnd lo apaga si quedo puesto
                g_cfg.bypass = on; } Send(s, 200, J, g_cfg.bypass ? "{\"bypass\":1}" : "{\"bypass\":0}", origin); return; }
        if (path == "/api/shot") {
            std::string n = QueryArg(query, "name");
            if (n.empty()) { SYSTEMTIME st; GetLocalTime(&st); char b[32]; snprintf(b, 32, "%02d%02d%02d_%03d", st.wHour, st.wMinute, st.wSecond, st.wMilliseconds); n = b; }
            if (!SafeName(n) || n.find('/') != std::string::npos) { Send(s, 400, "text/plain", "nombre", origin); return; }
            std::wstring dir = g_cfg.baseDir + L"capturas"; CreateDirectoryW(dir.c_str(), nullptr); dir += L"\\panel"; CreateDirectoryW(dir.c_str(), nullptr);
            { std::lock_guard<std::mutex> lk(s_shotMx); s_shotPath = dir + L"\\" + Widen(n) + L".jpg"; }
            s_shotState = 1;
            Send(s, 200, J, "{\"ok\":1,\"file\":" + JStr(n + ".jpg") + "}", origin); return;
        }
        Send(s, 404, J, "{\"error\":\"no existe\"}", origin); return;
    }
    // estaticos: PES21FX\panel\...
    std::string n = path == "/" ? "index.html" : path.substr(1);
    if (!SafeName(n)) { Send(s, 400, "text/plain", "nombre", origin); return; }
    std::wstring wn = Widen(n); for (auto& ch : wn) if (ch == L'/') ch = L'\\';
    std::string data;
    if (!ReadFileAll(g_cfg.baseDir + L"panel\\" + wn, data)) { Send(s, 404, "text/plain; charset=utf-8", "No esta PES21FX\\panel\\" + n, origin); return; }
    Send(s, 200, Mime(n), data, origin);
}

static void ServerThread(int port) {
    WSADATA wd; if (WSAStartup(MAKEWORD(2, 2), &wd) != 0) { Log("panel: WSAStartup fallo"); return; }
    SOCKET ls = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (ls == INVALID_SOCKET) { Log("panel: socket fallo"); return; }
    BOOL excl = TRUE; setsockopt(ls, SOL_SOCKET, SO_EXCLUSIVEADDRUSE, (const char*)&excl, sizeof excl);
    sockaddr_in a{}; a.sin_family = AF_INET; a.sin_port = htons((u_short)port); a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(ls, (sockaddr*)&a, sizeof a) != 0 || listen(ls, 8) != 0) { Log("panel: no se pudo abrir 127.0.0.1:%d (error %d): panel apagado", port, WSAGetLastError()); closesocket(ls); return; }
    Log("panel: escuchando en http://127.0.0.1:%d/ (solo esta PC)", port);
    for (;;) {
        SOCKET c = accept(ls, nullptr, nullptr);
        if (c == INVALID_SOCKET) { Sleep(50); continue; }
        __try { Handle(c); } __except (EXCEPTION_EXECUTE_HANDLER) { Log("panel: excepcion atendiendo un pedido (ignorada)"); }
        shutdown(c, SD_BOTH); closesocket(c);
    }
}
static void ServerThreadSafe(int port) { ServerThread(port); }

void PanelStart(int port) {
    if (port <= 0) { Log("panel: apagado (panel_puerto = 0)"); return; }
    if (s_started.exchange(true)) return;
    s_port = port;
    std::thread(ServerThreadSafe, port).detach();
}

// hilo de render (hk_Present): lo que no se puede hacer desde el hilo del servidor
void PanelPresent(ID3D11Texture2D* frame) {
    EstudioPresent();
    if (s_wantReload.exchange(false)) { LoadConfig(); ReloadShaders(); Log("panel: config + shaders recargados"); }
    if (s_wantShaders.exchange(false)) { ReloadShaders(); Log("panel: shaders recargados"); }
    if (s_test.load() && Now() - s_testT.load() > 30.0) TestEnd("30 s sin pedidos");
    if (s_datReq.load()) { std::string t = DatosText(); { std::lock_guard<std::mutex> lk(s_datMx); s_datTxt.swap(t); } s_datReq = 0; }
    if (s_shotState.load() == 1) {
        std::wstring p; { std::lock_guard<std::mutex> lk(s_shotMx); p = s_shotPath; }
        if (!frame) { s_shotState = -1; Log("panel: captura pedida pero no hay copia del cuadro"); return; }
        EnsureComInit();
        const float q0 = AsyncShotQuality(0.98f); s_shotState = AsyncShot(frame, p) ? 2 : -1; AsyncShotQuality(q0);
    }
}

} // namespace fx
