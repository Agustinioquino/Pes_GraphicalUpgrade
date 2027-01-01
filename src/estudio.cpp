// PES21 FX (24/12, capa madre) - ESTUDIO: la parte del mod que necesita tools/estudio/Estudio.exe para llevar el juego SOLO hasta una escena.
// Agustin: "un .exe que sirva como vista de renderizado [...] que funcione enteramente con Fox Engine". Dibuja siempre el juego de verdad; aca solo hay:
//
//   GET  /api/pantalla              en que pantalla del menu esta el juego (nombre del nodo del flujo, ej. "TopMenu/TopMenuNew"), modo, si la ventana esta adelante
//   POST /api/mando?b=&ms=&seq=     aprieta botones del mando 'b' (bits de XInput) durante ms: lo ve SOLO el juego, no el resto de Windows.
//                                   Con seq (el "seq" de /api/pantalla) no aprieta si la pantalla ya cambio: nunca a ciegas
//   POST /api/mando?b=0             suelta el mando fingido (ningun boton queda apretado nunca: esto solo lo "desenchufa")
//   POST /api/mando?campo=0..5      cual de los 6 textos del flujo es el nombre de la pantalla (5 por defecto; "campos" en /api/pantalla los muestra)
//   POST /api/mando?grabar=1|0      empieza / termina de anotar los botones (los del mando de Agustin y los de /api/mando), con su pantalla
//   GET  /api/mando                 lo anotado: una linea por boton "espera_ms <tab> dura_ms <tab> bits <tab> pantalla"
//   POST /api/pausa?on=1|0          pausa la repeticion / el partido desde la camara libre (la misma pausa del modo foto)
//   GET  /api/tiempo                (31/12) donde esta la repeticion: "pos" en cuadros grabados (cuenta corrida), "yendo", "llego" (1 si, 2 no pudo)
//                                   (01/01) + "crudo" y "largo": el cursor del visor tal cual y el largo del anillo = lugar fijo de la grabacion
//   POST /api/tiempo?mover=N | ir=P  lleva la repeticion EN PAUSA a pos + N cuadros, o al punto P, y la deja quieta ahi. Solo dentro de /api/prueba
//                                   con /api/pausa puesta. Sirve para probar avanzar / retroceder y volver EXACTO al mismo punto
//   (01/01) /api/pantalla trae "rastro": las ultimas 24 pantallas por las que paso el flujo, [seq, nombre], para no perder las que duran un cuadro.
//   El partido directo y el telon (/api/escena, /api/telon) estan en estudio_escena.cpp
//
// EL NOMBRE DE LA PANTALLA (leido en el exe 1.07.02; CORREGIDO 01/01 con la primera corrida en el juego): el motor del flujo da un paso por cuadro
// en FUN_141fb4050(flujo, salida) -> FUN_141fb2740, maquina en flujo+0x08:
//   0  si la pila (+0x80 principio, +0x88 fin, fichas de 0xb0) tiene algo: toma la ficha, la copia en +0xa0 y abre su json   1 fundido   2 lee el json   3 espera
//   4  guarda el NOMBRE en +0x38 (std::string) y los eventos del json en +0x18, y crea la pantalla   5 espera   6 la pantalla ya corre
//   7  la pantalla aviso que termino de aparecer (mensaje 0x1030004, bit 2 de +0x78): vacia la pila y la copia de +0xa0, y vuelve a 0
// O sea: pantalla PUESTA Y QUIETA = paso 0 con la pila vacia, y su nombre es +0x38. La v1 leia +0x130 (la copia que se vacia) y esperaba el paso 6:
// en el menu principal quieto daba nombre vacio y paso 0. Las pantallas sin ventana (cargas, Match/MatchIdle) se quedan en 6: no avisan nunca.
// "paso" se informa ya traducido: 6 = puesta y quieta; "paso_crudo" y "pila" son lo leido. El paso 6 crudo cuenta como quieto recien a los 3 s.
// Los 5 textos de la ficha (+0xa0) se siguen informando. El gancho llama al juego y DESPUES solo lee, en el mismo hilo del juego: nunca ve un
// nombre a medio cambiar. El flujo es uno solo: flow::FlowListener se guarda en DAT_143806e10 al crearse (FUN_141fa92c0) y su flujo esta en
// +0x28 (FUN_141fa9450 es la unica que llama, con listener+0x28); cualquier otro objeto se ignora.
// OJO: FUN_141fb4050 devuelve en rax el puntero 'salida' (termina en mov rax,rbx): el gancho tiene que devolverlo tal cual.
//
// EL TIEMPO (31/12, leido en el exe): el control del visor FUN_14217c0b0 devuelve la velocidad del cuadro y FUN_14217bf20 la SUMA a la posicion
// (linea+0x14, en cuadros grabados; si linea+0xC = reproduciendo la multiplica por linea+0x1C, en pausa no) y frena sola en los dos extremos de la
// grabacion. rastro.cpp (PhotoReplayCtl) ya pone esa velocidad cuando la prueba tiene el visor (FreeCamTestHolding): aca solo se le da una velocidad
// igual a lo que falta (hasta 2 cuadros por paso), asi cae en el punto pedido sin pasarse y queda a menos de 0.01 cuadro.
// Si la prueba se corta con la repeticion corrida, TestEnd arma la vuelta al punto de partida (solo si el visor queda en pausa).
//
// EN LOS MODOS ONLINE NO HACE NADA: ni aprieta ni anota (tabla de modos 0x14350aa70; memoria modo-de-juego-global).
#include "core.h"
#include <MinHook.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <string>
#include <vector>

namespace fx {

void KeyInjectReads(unsigned out[4]); void KeyInjectRescan(); void KeyInjectConnect(bool on);   // keyblock.cpp
void EstudioEscenaNodo(const char* nodo); void EstudioEscenaPresent(); void EstudioJuegoPresent(); void EstudioEtapasPresent();   // estudio_escena.cpp, estudio_juego.cpp

static const unsigned kStamp = 0x62787C6A;
static const uintptr_t kFlow = 0x141fb4050ull, kGameRoot = 0x143713268ull, kListener = 0x143806e10ull;
// mov r11,rsp; push rdi; sub rsp,80h; mov qword [r11-60h],-2; mov [r11+18h],rbx
static const unsigned char kFlowSig[23] = { 0x4c,0x8b,0xdc,0x57,0x48,0x81,0xec,0x80,0x00,0x00,0x00,0x49,0xc7,0x43,0xa0,0xfe,0xff,0xff,0xff,0x49,0x89,0x5b,0x18 };
typedef void* (*PFN_Flow)(void* flow, void* out);
static PFN_Flow o_flow = nullptr;
static std::atomic<bool> s_tried{false}, s_ok{false}, s_want{false};   // el gancho se pone recien con el primer pedido del Estudio (s_want): jugando sin el Estudio no hay nada puesto
static std::atomic<double> s_askT{-1e9};      // ultimo pedido del Estudio: pasado medio minuto sin pedidos el gancho deja de leer (solo llama al juego)
static std::atomic<unsigned> s_notas{0};      // veces que el gancho leyo el flujo
static std::atomic<bool> s_conn{false};       // el mando fingido esta "enchufado"
double PanelUltimoPedido();                   // panel.cpp

static const int kCampos = 6; static const int kCampo[kCampos] = { 0xa8, 0xc8, 0xe8, 0x110, 0x130, 0x38 };   // los 5 textos de la ficha (flujo+0xa0 + 8, 0x28, 0x48, 0x70, 0x90) y el nombre guardado
static std::atomic<int> s_campo{5};                        // cual es el nombre de la pantalla
static std::mutex s_mx;                                    // nodo, grabacion
static std::string s_node, s_txt[kCampos]; static int s_step = -1, s_ready = 0, s_crudo = -1, s_pila = 0; static double s_crudoT = 0.0; static unsigned s_seq = 0; static double s_nodeT = 0.0, s_stepT = 0.0;
static const size_t kRastro = 24; static std::vector<std::pair<unsigned, std::string>> s_rastro;   // (01/01) ultimas pantallas: [seq, nombre]

struct Paso { double t0, t1; unsigned b; std::string nodo; };
static std::atomic<bool> s_rec{false}; static double s_recT = 0.0; static std::vector<Paso> s_pasos; static unsigned s_recB = 0; static bool s_recOpen = false;
static std::atomic<int> s_esc{3}; static const char* const kEscena[4] = { "motor", "repeticion", "partido", "menu_o_editar" };   // la calcula el hilo de render
static std::atomic<bool> s_scanAsked{false}, s_scan{false};   // al primer boton: enganchar las DLL de XInput cargadas despues (lo hace el hilo de render)

static bool Leer(const void* p, void* out, size_t n) { __try { memcpy(out, p, n); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }

static bool Firma();
// el exe es el 1.07.02 que se leyo (misma base, misma fecha, mismos bytes en el gancho). No engancha nada: solo mira
static bool ExeOk() {
    static const bool ok = [] {
        HMODULE mod = GetModuleHandleW(nullptr); IMAGE_DOS_HEADER dos; IMAGE_NT_HEADERS64 nt;
        if ((uintptr_t)mod != 0x140000000ull || !Leer(mod, &dos, sizeof dos) || !Leer((const char*)mod + dos.e_lfanew, &nt, sizeof nt)) return false;
        return nt.FileHeader.TimeDateStamp == kStamp && Firma();
    }();
    return ok;
}
static int Modo() {   // indice de la tabla de modos (0 = UNKNOWN: el juego todavia no entro a ninguno); -1 = no se sabe. No depende del gancho
    uintptr_t o = 0; int m = -1;
    if (!ExeOk() || !Leer((const void*)kGameRoot, &o, 8)) return -1;
    if (!o) return 0;   // el objeto de los modos todavia no existe (arranque)
    return Leer((const void*)(o + 0xf0), &m, 4) && m >= 0 && m <= 0x3c ? m : -1;
}
static bool Online(int m) { return m == 2 || (m >= 24 && m <= 50) || (m >= 54 && m <= 60); }   // TEST_ONLINE, ONLINE_*, MYCLUB*, STATS_AND_INFO*, PES_LEAGUE*, MATCHDAY*

// un std::string de MSVC que sea un nombre (letras visibles, sin espacios ni comillas): lo copia en b
static bool Texto(const char* s, char* b, size_t nb, size_t* n) {
    unsigned long long len = 0, cap = 0; const char* p = s;
    if (!Leer(s + 0x10, &len, 8) || !Leer(s + 0x18, &cap, 8) || len >= nb || cap < len) return false;
    if (cap > 15 && (!Leer(s, &p, 8) || !p)) return false;
    if (!Leer(p, b, (size_t)len)) return false;
    for (size_t i = 0; i < len; i++) if ((unsigned char)b[i] < 0x21 || (unsigned char)b[i] > 0x7e || b[i] == '"' || b[i] == '\\') return false;
    *n = (size_t)len; return true;
}
static void NotaFlujo(const char* f) {
    const char* l = nullptr; const char* pi[2] = {}; int st = 0, bits = 0; char b[kCampos][96]; size_t n[kCampos]; bool ok[kCampos];
    if (!Leer((const void*)kListener, &l, 8) || !l || l + 0x28 != f) return;   // solo el flujo de los menus
    if (!Leer(f + 8, &st, 4) || !Leer(f + 0x78, &bits, 4) || !Leer(f + 0x80, pi, sizeof pi)) return;
    for (int i = 0; i < kCampos; i++) { ok[i] = Texto(f + kCampo[i], b[i], sizeof b[i], &n[i]); if (!ok[i]) { b[i][0] = '?'; n[i] = 1; } }   // "?" = no es un nombre
    const int c = s_campo.load(); const double t = Now(); bool cambio = false;
    { std::lock_guard<std::mutex> lk(s_mx);
      for (int i = 0; i < kCampos; i++) if (s_txt[i].size() != n[i] || memcmp(s_txt[i].data(), b[i], n[i]) != 0) s_txt[i].assign(b[i], n[i]);
      s_ready = bits & 1;
      const int pila = pi[1] > pi[0] ? (int)((pi[1] - pi[0]) / 0xb0) : 0;
      if (st != s_crudo) { s_crudo = st; s_crudoT = t; } s_pila = pila;
      // traduccion (ver arriba): 6 = puesta y quieta. Con paso 0 y algo en la pila ya se esta yendo; sin nombre todavia no hay pantalla
      const int ve = st == 0 ? (pila != 0 ? 1 : n[c] != 0 && ok[c] ? 6 : 0) : st == 6 ? (t - s_crudoT >= 3.0 ? 6 : 5) : st;
      if (ve != s_step) { s_step = ve; s_stepT = t; }
      if (s_node != s_txt[c]) { s_node = s_txt[c]; s_seq++; s_nodeT = t; cambio = true;
          if (s_rastro.size() >= kRastro) s_rastro.erase(s_rastro.begin());
          s_rastro.emplace_back(s_seq, s_node); }
      s_notas.fetch_add(1, std::memory_order_relaxed); }
    if (cambio && ok[c]) { b[c][n[c]] = 0; EstudioEscenaNodo(b[c]); }   // (01/01) fuera del candado: estudio_escena.cpp (hilo del juego)
}
static void* hk_Flow(void* flow, void* out) {
    void* r = o_flow(flow, out);
    if (s_rec.load(std::memory_order_relaxed) || Now() - s_askT.load(std::memory_order_relaxed) < 30.0) NotaFlujo((const char*)flow);   // sin el Estudio pidiendo: nada mas que la llamada al juego
    return r;
}

static bool Firma() { unsigned char b[sizeof kFlowSig]; return Leer((const void*)kFlow, b, sizeof b) && memcmp(b, kFlowSig, sizeof b) == 0; }
static void Install() {   // hilo de render, una sola vez y recien cuando el Estudio lo pide
    if (!g_cfg.motorPatch) Log("estudio: parches en memoria apagados (motor = 0): sin nombre de pantalla");
    else if (!ExeOk()) Log("estudio: exe distinto o firma cambiada, sin nombre de pantalla");
    else {
        if (MH_CreateHook((void*)kFlow, (void*)&hk_Flow, (void**)&o_flow) == MH_OK && MH_EnableHook((void*)kFlow) == MH_OK) s_ok = true;
        Log("estudio: nombre de la pantalla %s", s_ok.load() ? "listo" : "NO enganchado");
    }
    s_tried = true;
}
// cualquier pedido del Estudio (hilo del panel): pide el gancho si todavia no esta y, si el gancho venia descansando, espera a que lea una vez
// (hasta 0.4 s; el gancho corre una vez por cuadro) para no contestar con una pantalla vieja
static void Pedido() {
    const double antes = s_askT.exchange(Now()); const unsigned n0 = s_notas.load();
    if (!s_tried.load()) { s_want = true; for (int i = 0; i < 40 && !s_tried.load(); i++) Sleep(10); }
    if (s_ok.load() && Now() - antes >= 30.0) for (int i = 0; i < 40 && s_notas.load() == n0; i++) Sleep(10);
}
bool EstudioExeOk() { return ExeOk(); } int EstudioModo() { return Modo(); }   // (01/01) estudio_escena.cpp
bool EstudioOnline() { return Online(Modo()); }   // panel.cpp: en los modos online tampoco se pausa ni se mueve el tiempo

// los botones que ve el juego, desde el gancho de XInput (keyblock.cpp). El analogico izquierdo cuenta como cruceta: en los menus es lo mismo
void EstudioMando(unsigned botones, int lx, int ly) {
    if (!s_rec.load(std::memory_order_relaxed)) return;   // sin grabar no cuesta nada (esto corre en cada lectura del mando)
    unsigned b = botones & 0xF3FF;
    if (ly > 20000) b |= 1; if (ly < -20000) b |= 2; if (lx < -20000) b |= 4; if (lx > 20000) b |= 8;
    std::lock_guard<std::mutex> lk(s_mx);
    if (!s_rec.load() || b == s_recB) return;
    const double t = Now();
    if (s_recOpen) { s_pasos.back().t1 = t; s_recOpen = false; }
    const int m = b ? Modo() : -1;
    if (m >= 0 && !Online(m) && s_pasos.size() < 4000) { s_pasos.push_back({ t, t, b, s_node }); s_recOpen = true; }   // en los modos online (o sin saber el modo) no se anota nada
    s_recB = b;
}

std::string EstudioPantalla() {
    Pedido(); const int m = Modo(); DWORD pid = 0; GetWindowThreadProcessId(GetForegroundWindow(), &pid); unsigned rd[4]; KeyInjectReads(rd);
    std::string n, cs, ra; int st, rdy, cru, pil; unsigned sq; double t, ts; bool rec; size_t np; const double ya = Now();
    { std::lock_guard<std::mutex> lk(s_mx); n = s_node; st = s_step; cru = s_crudo; pil = s_pila; rdy = s_ready; sq = s_seq; t = s_nodeT; ts = s_stepT; rec = s_rec.load(); np = s_pasos.size();
      for (int i = 0; i < kCampos; i++) { cs += i ? ",\"" : "\""; cs += s_txt[i]; cs += "\""; }
      for (const auto& r : s_rastro) { ra += ra.empty() ? "[" : ",["; ra += std::to_string(r.first); ra += ",\""; ra += r.second; ra += "\"]"; } }
    // hace = segundos desde que cambio el nombre; quieta_hace = segundos desde que cambio el paso (con paso 6: cuanto lleva puesta la pantalla)
    char b[520]; snprintf(b, sizeof b, "\",\"paso\":%d,\"paso_crudo\":%d,\"pila\":%d,\"listo\":%d,\"seq\":%u,\"hace\":%.2f,\"quieta_hace\":%.2f,\"modo\":%d,\"online\":%d,\"escena\":\"%s\",\"adelante\":%d,\"mando_leido\":%u,\"gancho\":%d,\"grabando\":%d,\"anotados\":%d,\"campo\":%d,\"campos\":[",
        st, cru, pil, rdy, sq, sq ? ya - t : 0.0, sq ? ya - ts : 0.0, m, Online(m) ? 1 : 0, kEscena[s_esc.load() & 3],
        pid == GetCurrentProcessId() ? 1 : 0, rd[3], s_ok.load() ? 1 : 0, rec ? 1 : 0, (int)np, s_campo.load());
    return "{\"nodo\":\"" + n + b + cs + "],\"rastro\":[" + ra + "]}";
}
// (01/01) estudio_escena.cpp, hilo del panel: esa pantalla esta puesta y quieta AHORA
bool EstudioEnPantalla(const char* nodo) { Pedido(); std::lock_guard<std::mutex> lk(s_mx); return s_step == 6 && s_node == nodo; }
bool EstudioMenuPuesto() { return EstudioEnPantalla("TopMenu/TopMenuNew") || EstudioEnPantalla("Intro/MenuTitle"); }
void EstudioCampo(int c) { Pedido(); if (c >= 0 && c < kCampos) s_campo = c; }

void EstudioGrabar(bool on) {
    if (on) Pedido();   // anotar botones necesita el nombre de la pantalla: pide el gancho si es lo primero que se le pide al mod
    std::lock_guard<std::mutex> lk(s_mx);
    if (on) { s_pasos.clear(); s_recT = Now(); } else if (s_recOpen) s_pasos.back().t1 = Now();
    s_recOpen = false; s_recB = 0; s_rec = on;
}
std::string EstudioAnotado() {
    std::lock_guard<std::mutex> lk(s_mx);
    std::string o; double prev = s_recT; char b[96];
    for (const Paso& p : s_pasos) { snprintf(b, sizeof b, "%d\t%d\t%u\t", (int)((p.t0 - prev) * 1000.0), (int)((p.t1 - p.t0) * 1000.0), p.b); o += b; o += p.nodo + "\n"; prev = p.t1; }
    return o;
}

// aprieta y suelta (siempre suelta antes de volver: no puede quedar un boton apretado). El juego puede estar cargando y no mirar el mando:
// se mantiene hasta que lo haya leido 3 veces (tope 2 s). seq >= 0: solo si la pantalla sigue siendo esa. "" = bien
std::string EstudioApretar(int botones, int ms, long long seq) {
    Pedido(); const int m = Modo();
    if ((botones & 0xF3FF) == 0) return "boton desconocido";
    if (m < 0) return "no se sabe en que modo esta el juego";
    if (Online(m)) return "en los modos online no se aprieta nada";
    if (g_menuOpen.load()) return "el menu del mod esta abierto";
    if (PruebaMovState().rfind("corriendo", 0) == 0) return "hay una prueba en movimiento corriendo";
    if (seq >= 0) { std::lock_guard<std::mutex> lk(s_mx); if ((long long)s_seq != seq) return "la pantalla cambio"; }
    if (!s_scanAsked.exchange(true)) s_scan = true;
    s_conn = true; KeyInjectConnect(true);
    unsigned a[4], b[4]; KeyInjectReads(a);
    const double t0 = Now(), dura = std::clamp(ms, 40, 1500) / 1000.0;
    KeyInjectSet(0, 0, 0, 0, botones & 15, botones & 0xF3F0);
    for (;;) { Sleep(5); KeyInjectReads(b); const double d = Now() - t0; if ((d >= dura && b[3] - a[3] >= 3) || d > 2.0) break; }
    KeyInjectOff();
    return b[3] - a[3] >= 3 ? "" : "el juego no miro el mando en 2 segundos";
}
// El mando fingido queda "enchufado" y quieto hasta que lo suelten: si no hay un mando de verdad, desenchufarlo entre boton y boton haria
// que el juego avise "mando desconectado" en medio de una prueba. Con un mando de verdad enchufado esto no cambia nada (keyblock.cpp)
// Si el programa se muere sin soltarlo, se suelta solo a los 2 minutos sin ningun pedido al panel (EstudioPresent)
void EstudioSoltarMando() { s_conn = false; KeyInjectConnect(false); }

// ---- el tiempo de la repeticion (en pausa, dentro de una prueba) ----
static std::mutex s_tMx; static bool s_tOn = false, s_tVuelta = false, s_tHayOrigen = false; static double s_tGoal = 0.0, s_tT0 = 0.0, s_tOrigen = 0.0, s_tUlt = 0.0;
static int s_tFin = 0, s_tQuieto = 0, s_tPasos = 0;   // s_tFin: 0 nada, 1 llego, 2 no pudo
static std::atomic<bool> s_tAny{false}, s_tVueltaAny{false};   // hay un pedido / una vuelta pendiente: sin eso el hilo del juego no toma el candado
static const double kTiempoTope = 20.0; static const int kTiempoPasos = 400;   // un pedido de 120 cuadros son unos 62 pasos (2 cuadros por paso)
static void TiempoFin(int fin) { s_tFin = fin; s_tOn = false; s_tVuelta = false; s_tAny = false; s_tVueltaAny = false; }   // con el candado tomado
// con el candado tomado, hilo del juego: la velocidad de este cuadro para llegar a la meta. false = termino (llego o no pudo).
// FUN_14217bf20 suma la velocidad y despues 0.001: pidiendo (lo que falta - 0.001) cae justo en la meta en un paso (hasta 2 cuadros por paso).
// La posicion que se lee aca ya tiene el paso anterior (hk_rpl la anota antes de llamar al control), asi que no se pasa de largo
static bool TiempoPaso(float* rate) {
    double pos = 0.0;
    if (!ReplayCursor(&pos) || ++s_tPasos > kTiempoPasos || Now() - s_tT0 > kTiempoTope) { TiempoFin(2); return false; }
    const double d = s_tGoal - pos;
    if (std::fabs(d) < 0.01) { TiempoFin(1); return false; }
    s_tQuieto = std::fabs(pos - s_tUlt) < 1e-4 ? s_tQuieto + 1 : 0; s_tUlt = pos;
    if (s_tQuieto > 30) { TiempoFin(2); return false; }   // se le pide moverse y no se mueve: para ese lado se termino la grabacion (FUN_14217bf20 frena ahi) o el juego no la esta aplicando
    *rate = (float)std::clamp(d - 0.001, -2.0, 2.0); return true;
}
// hilo del juego, desde rastro.cpp (solo con la prueba teniendo el visor y en pausa). true = usar *rate como velocidad de este cuadro
bool EstudioRplRate(float* rate) {
    if (!s_tAny.load(std::memory_order_relaxed)) return false;
    std::lock_guard<std::mutex> lk(s_tMx);
    if (!s_tOn || s_tVuelta) return false;
    return TiempoPaso(rate);
}
// hilo del juego, desde rastro.cpp, FUERA de la prueba y sin camara libre: si la prueba se corto con la repeticion corrida, la devuelve a donde estaba.
// Solo si el visor quedo en pausa y el juego no pide moverla (playing = +0xC del visor, nat = lo que devolvio el control del juego); si no, ya no hay a donde volver
bool EstudioVueltaPend() { return s_tVueltaAny.load(std::memory_order_relaxed); }
bool EstudioRplVuelta(bool playing, float nat, float* rate) {
    if (!s_tVueltaAny.load(std::memory_order_relaxed)) return false;
    std::lock_guard<std::mutex> lk(s_tMx);
    if (!s_tOn || !s_tVuelta) { s_tVueltaAny = false; return false; }
    if (playing || nat != 0.0f) { TiempoFin(2); return false; }
    return TiempoPaso(rate);
}
void EstudioTiempoParar() { std::lock_guard<std::mutex> lk(s_tMx); if (s_tOn) TiempoFin(2); }
// fin de la prueba (panel.cpp TestEnd): corta lo que este moviendo. Si el ULTIMO pedido no fue volver al punto de partida (el programa se corto con la
// repeticion corrida, o en medio de un movimiento) arma la vuelta. Si el ultimo pedido ya la devolvio, lo que se haya movido despues es del juego o de Agustin: no se toca
void EstudioTiempoFin() {
    double pos = 0.0, corrida = 0.0; const bool ok = ReplayCursor(&pos);
    {
        std::lock_guard<std::mutex> lk(s_tMx);
        const bool sinVolver = s_tHayOrigen && ((s_tOn && !s_tVuelta) || s_tFin != 1 || std::fabs(s_tGoal - s_tOrigen) > 0.02);
        if (s_tOn) TiempoFin(2);
        if (sinVolver && ok && std::fabs(pos - s_tOrigen) > 0.02 && std::fabs(pos - s_tOrigen) < 250.0) {
            corrida = pos - s_tOrigen; s_tGoal = s_tOrigen; s_tT0 = Now(); s_tUlt = pos; s_tQuieto = 0; s_tPasos = 0; s_tOn = true; s_tVuelta = true; s_tVueltaAny = true;
        }
        s_tHayOrigen = false;
    }
    if (corrida != 0.0) Log("estudio: la prueba termino con la repeticion corrida %.2f cuadros: vuelve sola si el visor queda en pausa", corrida);
}
// hilo del panel. mover / ir vacios = no pide nada. Devuelve "" o por que no
std::string EstudioTiempoIr(const std::string& mover, const std::string& ir) {
    if (mover.empty() && ir.empty()) return "";
    double pos = 0.0; if (!ReplayCursor(&pos)) return "no hay una repeticion abierta (o todavia no se movio)";
    const double pedido = atof((mover.empty() ? ir : mover).c_str()), meta = mover.empty() ? pedido : pos + pedido;
    if (!(pedido == pedido) || !(std::fabs(meta - pos) <= 120.0)) return "muy lejos: hasta 120 cuadros por pedido";
    std::lock_guard<std::mutex> lk(s_tMx);
    if (!s_tHayOrigen) { s_tHayOrigen = true; s_tOrigen = pos; }
    s_tGoal = meta; s_tT0 = Now(); s_tUlt = pos; s_tQuieto = 0; s_tPasos = 0; s_tFin = 0; s_tVuelta = false; s_tVueltaAny = false; s_tOn = true; s_tAny = true; return "";
}
std::string EstudioTiempo() {
    double pos = 0.0, crudo = 0.0; int largo = 0; const bool ok = ReplayCursor(&pos); const bool okc = ReplayCursorRaw(&crudo, &largo); char b[240];
    std::lock_guard<std::mutex> lk(s_tMx);
    if (s_tOn && !s_tVuelta && Now() - s_tT0 > kTiempoTope) TiempoFin(2);   // si la pausa se solto, el hilo del juego ya no pasa por aca: el tope se mira tambien desde el panel
    // crudo / largo (01/01): el lugar fijo dentro de la grabacion (cursor del visor y largo del anillo); largo 0 = no se pudo leer
    snprintf(b, sizeof b, "{\"ok\":%d,\"pos\":%.4f,\"yendo\":%d,\"llego\":%d,\"meta\":%.4f,\"crudo\":%.4f,\"largo\":%d}", ok ? 1 : 0, pos, s_tOn && !s_tVuelta ? 1 : 0, s_tFin, s_tGoal, okc ? crudo : 0.0, okc ? largo : 0);
    return b;
}

void EstudioPresent() {   // hilo de render, una vez por cuadro
    if (!s_tried.load(std::memory_order_relaxed) && s_want.load(std::memory_order_relaxed)) Install();
    if (s_scan.exchange(false)) KeyInjectRescan();
    EstudioEscenaPresent();   // (01/01) pone / saca el gancho del partido directo
    EstudioEtapasPresent();   // (01/01) pone / saca el gancho que frena la carga por etapas
    EstudioJuegoPresent();    // (01/01) "que esta haciendo el juego": lee etapas de carga y tiempos de placa mientras el Estudio pregunta
    if (s_conn.load(std::memory_order_relaxed) && Now() - PanelUltimoPedido() > 120.0) { s_conn = false; KeyInjectConnect(false); Log("estudio: 2 minutos sin pedidos al panel, suelto el mando fingido"); }
    // (01/01) g_simTick lo escribe el ultimo tick del partido y nadie lo borraba: despues del primer partido "hay un partido cargado" quedaba para siempre
    // (no dejaba cargar otro). El registro del partido (0x143702208) lo pone en 0 su destructor (FUN_140a48e30): sin registro no hay partido
    { void* reg = nullptr; if (g_simTick.load(std::memory_order_relaxed) >= 0 && Leer((const void*)0x143702208ull, &reg, 8) && !reg) g_simTick = -1; }
    s_esc = MotorPageActive() ? 0 : (ReplayNow() || ReplayViewerCalled()) ? 1 : g_simTick.load() >= 0 ? 2 : 3;
}

} // namespace fx
