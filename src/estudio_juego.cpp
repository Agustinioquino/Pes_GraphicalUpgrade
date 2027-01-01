// PES21 FX (01/01/2027, capa madre) - ESTUDIO, "QUE ESTA HACIENDO EL JUEGO": lo que Konami sigue midiendo por dentro y ya no muestra.
// Agustin: "permitir cargar vistas que solo los desarolladores de konami podrian ver para saber que estan haciendo, separar las etapas
// de cargas de estadios etc". SOLO LECTURA: no engancha nada, no llama a ninguna funcion del juego y no escribe en su memoria.
// Leido en el exe 1.07.02 (decompilado/hallazgos/20270101_estudio_etapas_carga_estadio.cpp.md y 20270101_estudio_vistas_desarrollo.cpp.md).
//
//   GET /api/juego     {"ok":1,"carga":{...},"estadio":{...},"listas":[[nombre,total,cargados,ms_pedida,ms_lista],...],"escena_menu":N,
//                       "gpu":{"total":ms,"etapas":[[nombre,nivel,ms],...]},"serie":N,"historia":[[ms,"texto"],...]}
//
// - carga: la etapa de la carga del partido (game_mode::MatchListener *(0x1436fe6a0): u8 +0x28 etapa, u8 +0x29 sub-paso; las otras tres
//   maquinas: entrenamiento int +0x11c, tutorial +0x120, galeria +0x128) y el paso de la escena (match::Match *(L+0x130): int +8).
// - estadio: draw::Stadium *(0x143802d78): +0x10 id, +0x14 hora, +0x18 clima, +0x2a8 visible.
// - listas: las 22 listas de carga (*(0x143802c90)): cuantos datos tiene cada una (kCab) y cuantos ya estan cargados (bit 1 de las
//   banderas de cada dato; el desplazamiento de las banderas cambia segun la clase). Se recorren SIN tomar el candado del juego: puede
//   salir un numero de hace un cuadro, nunca una espera ni un cuelgue (tope de nodos y todo dentro de lecturas protegidas).
// - gpu: el perfilador del motor (fox::gr::dg::PerformanceDx11 *(0x143776ea0)) sigue midiendo los ms de placa de cada etapa del
//   render (TOTAL, GEOMETRY, LIGHTING, FILTER...) aunque el dibujo de las barras fue vaciado. Total: float 0x1437561f0.
// - historia: la linea de tiempo de la ULTIMA carga, con los ms desde que empezo: cada cambio de etapa y de paso. Cada lista lleva aparte sus dos tiempos.
// Solo se mira mientras alguien pregunta (5 s despues del ultimo GET deja de leer): jugando sin el Estudio no cuesta nada.
#include "core.h"
#include <algorithm>
#include <atomic>
#include <cstring>
#include <mutex>
#include <string>
#include <vector>

namespace fx {

bool EstudioExeOk();   // estudio.cpp

static const uintptr_t kListener = 0x1436fe6a0ull, kEstadio = 0x143802d78ull, kListas = 0x143802c90ull, kDemo = 0x1437081f0ull, kPerf = 0x143776ea0ull, kGpuTotal = 0x1437561f0ull;
static const int kNListas = 22;
static const char* const kLista[kNListas] = { "jugadores", "camisetas", "partes", "pelota", "objetos", "objetos de cinematica", "personajes de cinematica", "estadio", "carteles", "redes",
    "hinchada", "efectos", "personal", "banderines", "animaciones", "datos de animacion", "publico 2D", "luces", "texturas", "banderas grandes", "objetos de tribuna", "animaciones del visor" };
static const unsigned short kBanderas[kNListas] = { 0xb8, 0xe4, 0x18, 0x20, 0x48, 0x60, 0x68, 0x168, 0x110, 0x78, 0xd0, 0x60, 0x68, 0x40, 0x18, 0x18, 0x48, 0x40, 0x40, 0x48, 0x48, 0x18 };

// donde esta la cabeza de la std::list de cada clase (la cantidad va 8 bytes despues). Leido en los 22 List::vf7: 18 la tienen en +0x28,
// jugadores en +0x30, objetos en +0x40 y las dos de cinematica en +0x38.
static const unsigned char kCab[kNListas] = { 0x30, 0x28, 0x28, 0x28, 0x40, 0x38, 0x38, 0x28, 0x28, 0x28, 0x28, 0x28, 0x28, 0x28, 0x28, 0x28, 0x28, 0x28, 0x28, 0x28, 0x28, 0x28 };

// Una lectura que falla la ve tambien el registro de cierres del mod (main.cpp anota las 6 primeras excepciones de la sesion). Para no gastarle
// ese cupo, a la tercera que falle se deja de leer por el resto de la sesion (s_fallos).
static std::atomic<int> s_fallos{0}; static const int kFallosMax = 3;
static bool Leer(const void* p, void* out, size_t n) { __try { memcpy(out, p, n); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { s_fallos.fetch_add(1, std::memory_order_relaxed); return false; } }
static bool Seguir() { return s_fallos.load(std::memory_order_relaxed) < kFallosMax; }
template <class T> static bool L(const char* p, T* v) { return p && Seguir() && Leer(p, v, sizeof(T)); }

static const char* Etapa(int e) {
    switch (e) {
    case 0: return "sin carga"; case 1: return "espera de datos en linea"; case 2: return "espera de red"; case 3: return "pantalla de carga"; case 4: return "datos del partido";
    case 5: return "decide la entrada"; case 6: return "entorno (estadio, hora, clima)"; case 7: return "prelectura libre"; case 8: return "camisetas y escena del partido";
    case 9: return "prelectura del paquete del estadio"; case 10: return "espera la prelectura"; case 11: return "ESTADIO"; case 12: return "animaciones de la hinchada";
    case 13: return "sonido"; case 14: return "entrada a la cancha"; case 15: return "espera la escena"; case 16: return "jugando"; case 21: return "salida"; default: return "";
    }
}
static std::string PasoPartido(int p) {
    if (p < 0) return ""; char b[48];
    if (p == 0 || p == 1) return "inicio"; if (p == 2 || p == 3) return "datos de animacion"; if (p == 4) return "inicio 3"; if (p == 5) return "pelota y preparacion";
    if (p >= 6 && p <= 0x10) { snprintf(b, sizeof b, "jugador local %d de 11", p - 5); return b; }
    if (p >= 0x11 && p <= 0x1b) { snprintf(b, sizeof b, "jugador visitante %d de 11", p - 0x10); return b; }
    if (p == 0x1c) return "espera las listas"; if (p == 0x1d) return "partido listo"; if (p >= 0x1e && p <= 0x36) return "recarga de jugadores";
    if (p >= 0x37 && p <= 0x3a) return "carga de una situacion"; snprintf(b, sizeof b, "paso %d", p); return b;
}

struct Gpu { char nombre[40]; unsigned nivel; float ms; };
struct TLista { int pedida = -1, lista = -1; };   // ms desde el comienzo de la carga: primer pedido, y cuando quedo completa (-1 = todavia no)
struct Foto {   // lo leido en un cuadro
    bool hay = false; int etapa = -1, sub = -1, entren = 0, tut = 0, gal = 0, paso = -1, escena = -1;
    bool est = false; int estId = 0, estHora = 0, estClima = 0, estVis = 0;
    int total[kNListas] = {}, listos[kNListas] = {}; bool lst = false;
    float gpuTotal = -1.0f; std::vector<Gpu> gpu;
};
static std::mutex s_mx; static Foto s_f; static std::vector<std::pair<int, std::string>> s_hist; static double s_t0 = 0.0;
static TLista s_tl[kNListas]; static bool s_cargando = false; static double s_mov = -1e9; static std::atomic<bool> s_hueco{true}; static unsigned s_cuadro = 0;
static std::atomic<double> s_ask{-1e9}; static int s_serie = 0;   // s_serie: numero de la carga a la que pertenece la historia (s_mx)

// hilo de render: una lectura por cuadro, solo mientras alguien pregunta
static void LeerTodo(Foto* f, bool conListas) {
    char* Lis = nullptr; unsigned char b = 0;
    if (L((const char*)kListener, &Lis) && Lis) {
        f->hay = true; if (L(Lis + 0x28, &b)) f->etapa = b; if (L(Lis + 0x29, &b)) f->sub = b;
        L(Lis + 0x11c, &f->entren); L(Lis + 0x120, &f->tut); L(Lis + 0x128, &f->gal);
        char* M = nullptr; if (L(Lis + 0x130, &M) && M) L(M + 8, &f->paso);
    }
    char* S = nullptr;
    if (L((const char*)kEstadio, &S) && S) { f->est = true; L(S + 0x10, &f->estId); L(S + 0x14, &f->estHora); L(S + 0x18, &f->estClima); if (L(S + 0x2a8, &b)) f->estVis = b; }
    char** ls = nullptr;
    if (conListas && L((const char*)kListas, &ls) && ls) {
        f->lst = true;
        for (int i = 0; i < kNListas; i++) {
            char* li = nullptr; char* cab = nullptr; unsigned long long n = 0;
            if (!L((const char*)(ls + i), &li) || !li || !L(li + kCab[i] + 8, &n) || !L(li + kCab[i], &cab) || !cab || n > 4000) { f->total[i] = -1; continue; }
            f->total[i] = (int)n; int ok = 0; char* nd = nullptr;
            if (!L(cab, &nd)) { f->total[i] = -1; continue; }
            for (unsigned long long k = 0; k < n && nd && nd != cab; k++) {   // std::list: [0] siguiente, [2] el dato
                char* d = nullptr; int bd = 0; char* sig = nullptr;
                if (L(nd + 0x10, &d) && d && L(d + kBanderas[i], &bd) && (bd & 2)) ok++;
                if (!L(nd, &sig)) break; nd = sig;
            }
            f->listos[i] = ok;
        }
    }
    char* D = nullptr; char* E = nullptr;
    if (L((const char*)kDemo, &D) && D && L(D + 0x70, &E) && E) L(E + 0x220, &f->escena);
    char* P = nullptr; L((const char*)kGpuTotal, &f->gpuTotal);
    if (L((const char*)kPerf, &P) && P) {
        char* cuadros = nullptr; unsigned act = 0, n = 0; char* rec = nullptr;
        if (L(P + 0x38, &cuadros) && cuadros && L(P + 0x44, &act) && act < 16 && L(cuadros + (size_t)act * 0x30 + 0x20, &n) && L(cuadros + (size_t)act * 0x30 + 0x28, &rec) && rec) {
            n = std::min(n, 48u); f->gpu.reserve(n);
            for (unsigned i = 0; i < n; i++) {
                const char* r = rec + (size_t)i * 0x108; Gpu g{}; char* sid = nullptr; char* txt = nullptr;
                if (!L(r + 8, &g.nivel) || !L(r + 0xc, &g.ms) || !L(r, &sid) || !sid || !L(sid, &txt) || !txt) break;
                char cr[sizeof g.nombre] = {}; const size_t hasta = 0x1000 - ((uintptr_t)txt & 0xfff);   // de una vez, sin pasarse de la pagina donde empieza
                const size_t uno = std::min(sizeof cr - 1, hasta);
                if (!Seguir() || !Leer(txt, cr, uno)) break;
                if (uno < sizeof cr - 1 && !memchr(cr, 0, uno) && !Leer(txt + uno, cr + uno, sizeof cr - 1 - uno)) break;
                for (size_t k = 0; k + 1 < sizeof g.nombre && cr[k]; k++) { const char c = cr[k]; g.nombre[k] = (c < 0x20 || c > 0x7e || c == '"' || c == '\\') ? '_' : c; }
                if (!(g.ms == g.ms) || g.ms < 0.0f || g.ms > 10000.0f) g.ms = -1.0f;
                f->gpu.push_back(g);
            }
        }
    }
}
static void Anotar(double t, const std::string& s) { if (s_hist.size() >= 240) s_hist.erase(s_hist.begin()); s_hist.emplace_back((int)((t - s_t0) * 1000.0), s); }

void EstudioJuegoPresent() {
    const double t = Now(); if (t - s_ask.load(std::memory_order_relaxed) > 5.0) return;
    if (!EstudioExeOk()) return;
    const bool hueco = s_hueco.exchange(false);   // nadie miraba: la foto guardada es vieja, no se compara contra ella (un tiron largo del dibujo NO cuenta)
    const bool conListas = hueco || (s_cuadro++ & 3) == 0;   // las listas, un cuadro de cada cuatro: son miles de nodos
    Foto f; LeerTodo(&f, conListas);
    std::lock_guard<std::mutex> lk(s_mx); char b[160];
    if (hueco) { s_f = f; s_cargando = false; s_mov = -1e9; }
    if (!conListas) { f.lst = s_f.lst; memcpy(f.total, s_f.total, sizeof f.total); memcpy(f.listos, s_f.listos, sizeof f.listos); }
    const Foto& a = s_f;
    // El partido lleva su etapa en +0x28. Entrenamiento, tutorial y galeria la dejan en 0 y usan su propio paso, que puede quedarse puesto al
    // terminar: cuenta como carga solo mientras ese paso se siga moviendo (60 s).
    if (f.entren != a.entren || f.tut != a.tut || f.gal != a.gal) s_mov = t;
    const int otra = f.entren > 0 ? f.entren : f.tut > 0 ? f.tut : f.gal, otraA = a.entren > 0 ? a.entren : a.tut > 0 ? a.tut : a.gal;
    const bool cargando = (f.etapa >= 1 && f.etapa <= 15) || (f.etapa == 0 && otra > 0 && t - s_mov < 60.0), antes = s_cargando, nueva = cargando && !antes;
    if (nueva) { s_hist.clear(); s_t0 = t; s_serie++; for (auto& x : s_tl) x = TLista(); }   // empieza una carga: linea de tiempo nueva
    s_cargando = cargando;
    if (cargando || antes) {
        if (nueva || f.etapa != a.etapa || f.sub != a.sub) { snprintf(b, sizeof b, "etapa %d.%d  %s", f.etapa, f.sub, Etapa(f.etapa)); Anotar(t, b); }
        if (otra > 0 && (nueva || otra != otraA)) { snprintf(b, sizeof b, "%s: paso %d", f.entren > 0 ? "entrenamiento" : f.tut > 0 ? "tutorial" : "galeria", otra); Anotar(t, b); }
        if (f.paso != a.paso && f.paso >= 0) Anotar(t, "escena del partido: " + PasoPartido(f.paso));
        if (f.est != a.est || (f.est && (f.estId != a.estId || f.estVis != a.estVis))) { if (f.est) snprintf(b, sizeof b, "estadio %d %s", f.estId, f.estVis ? "a la vista" : "creado (oculto)"); else snprintf(b, sizeof b, "estadio descargado"); Anotar(t, b); }
        // las listas van aparte (un par de tiempos por lista): crecen decenas de veces por carga y taparian las etapas
        if (f.lst) for (int i = 0; i < kNListas; i++) {
            if (f.total[i] <= 0) continue; const int ms = (int)((t - s_t0) * 1000.0); TLista& x = s_tl[i];
            if (x.pedida < 0) x.pedida = ms;
            if (f.listos[i] < f.total[i]) x.lista = -1; else if (x.lista < 0) x.lista = ms;
        }
    }
    s_f = std::move(f);
}

// hilo del panel
std::string EstudioJuegoEstado() {
    const double antes = s_ask.exchange(Now());
    if (!EstudioExeOk()) return "{\"ok\":0,\"error\":\"este exe no es el 1.07.02 que se leyo\"}";
    if (!Seguir()) return "{\"ok\":0,\"error\":\"fallaron varias lecturas de la memoria del juego: se dejo de leer hasta reabrirlo\"}";
    if (Now() - antes > 5.0) { s_hueco = true; Sleep(60); }   // venia sin mirar: deja pasar un cuadro para no contestar con una foto vieja
    Foto f; std::vector<std::pair<int, std::string>> h; TLista tl[kNListas]; int serie = 0;   // se copia con el candado y se escribe sin el: el cuadro no espera
    { std::lock_guard<std::mutex> lk(s_mx); f = s_f; h = s_hist; for (int i = 0; i < kNListas; i++) tl[i] = s_tl[i]; serie = s_serie; }
    char b[400]; std::string o;
    snprintf(b, sizeof b, "{\"ok\":1,\"carga\":{\"hay\":%d,\"etapa\":%d,\"sub\":%d,\"nombre\":\"%s\",\"entrenamiento\":%d,\"tutorial\":%d,\"galeria\":%d,\"paso\":%d,\"paso_nombre\":\"%s\"},",
        f.hay ? 1 : 0, f.etapa, f.sub, Etapa(f.etapa), f.entren, f.tut, f.gal, f.paso, PasoPartido(f.paso).c_str()); o = b;
    snprintf(b, sizeof b, "\"estadio\":{\"hay\":%d,\"id\":%d,\"hora\":%d,\"clima\":%d,\"visible\":%d},\"escena_menu\":%d,\"listas\":[", f.est ? 1 : 0, f.estId, f.estHora, f.estClima, f.estVis, f.escena); o += b;
    for (int i = 0; i < kNListas; i++) { snprintf(b, sizeof b, "%s[\"%s\",%d,%d,%d,%d]", i ? "," : "", kLista[i], f.lst ? f.total[i] : -1, f.lst ? f.listos[i] : 0, tl[i].pedida, tl[i].lista); o += b; }
    snprintf(b, sizeof b, "],\"gpu\":{\"total\":%.3f,\"etapas\":[", f.gpuTotal == f.gpuTotal && f.gpuTotal >= 0.0f && f.gpuTotal < 10000.0f ? f.gpuTotal : -1.0f); o += b;
    for (size_t i = 0; i < f.gpu.size(); i++) { snprintf(b, sizeof b, "%s[\"%s\",%u,%.3f]", i ? "," : "", f.gpu[i].nombre, f.gpu[i].nivel, f.gpu[i].ms); o += b; }
    o += "]},\"serie\":" + std::to_string(serie) + ",\"historia\":[";
    for (size_t i = 0; i < h.size(); i++) { o += i ? ",[" : "["; o += std::to_string(h[i].first); o += ",\""; o += h[i].second; o += "\"]"; }
    return o + "]}";
}

} // namespace fx
