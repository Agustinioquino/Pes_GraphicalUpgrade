// PES21 FX (24/12, capa madre) - ESTUDIO: la parte del mod que necesita tools/estudio/Estudio.exe para llevar el juego SOLO hasta una escena.
// Agustin: "un .exe que sirva como vista de renderizado [...] que funcione enteramente con Fox Engine". Dibuja siempre el juego de verdad; aca solo hay:
//
//   GET  /api/pantalla              en que pantalla del menu esta el juego (nombre del nodo del flujo, ej. "TopMenu/TopMenuNew"), modo, si la ventana esta adelante
//   POST /api/mando?b=&ms=&seq=     aprieta botones del mando 'b' (bits de XInput) durante ms: lo ve SOLO el juego, no el resto de Windows.
//                                   Con seq (el "seq" de /api/pantalla) no aprieta si la pantalla ya cambio: nunca a ciegas
//   POST /api/mando?b=0             suelta el mando fingido (ningun boton queda apretado nunca: esto solo lo "desenchufa")
//   POST /api/mando?campo=0..4      cual de los 5 textos del nodo es el nombre de la pantalla (4 por defecto; "campos" en /api/pantalla los muestra)
//   POST /api/mando?grabar=1|0      empieza / termina de anotar los botones (los del mando de Agustin y los de /api/mando), con su pantalla
//   GET  /api/mando                 lo anotado: una linea por boton "espera_ms <tab> dura_ms <tab> bits <tab> pantalla"
//   POST /api/pausa?on=1|0          pausa la repeticion / el partido desde la camara libre (la misma pausa del modo foto)
//
// EL NOMBRE DE LA PANTALLA (leido en el exe 1.07.02): el motor del flujo da un paso por cuadro en FUN_141fb4050(flujo, salida). flujo+0x08 = paso
// (0 a 7; 6 = la pantalla ya esta puesta), flujo+0x78 bit 0 = acepta eventos (INFERIDO, solo se informa), flujo+0xa0 = copia del nodo actual
// (FUN_141fb1530: un numero, 3 textos, un numero y 2 textos) y el nombre se toma de nodo+0x90 = flujo+0x130 (std::string de MSVC: 16 letras
// adentro o un puntero, largo en +0x10, lugar en +0x18). Cual de los 5 textos es el nombre esta SIN CONFIRMAR en el juego: por eso se informan
// los 5 y se puede elegir otro sin compilar de nuevo. El gancho llama al juego y DESPUES solo lee, en el mismo hilo del juego: nunca ve un
// nombre a medio cambiar. El flujo es uno solo: flow::FlowListener se guarda en DAT_143806e10 al crearse (FUN_141fa92c0) y su flujo esta en
// +0x28 (FUN_141fa9450 es la unica que llama, con listener+0x28); cualquier otro objeto se ignora.
// OJO: FUN_141fb4050 devuelve en rax el puntero 'salida' (termina en mov rax,rbx): el gancho tiene que devolverlo tal cual.
//
// EN LOS MODOS ONLINE NO HACE NADA: ni aprieta ni anota (tabla de modos 0x14350aa70; memoria modo-de-juego-global).
#include "core.h"
#include <MinHook.h>
#include <algorithm>
#include <atomic>
#include <cstring>
#include <mutex>
#include <string>
#include <vector>

namespace fx {

void KeyInjectReads(unsigned out[4]); void KeyInjectRescan(); void KeyInjectConnect(bool on);   // keyblock.cpp

static const unsigned kStamp = 0x62787C6A;
static const uintptr_t kFlow = 0x141fb4050ull, kGameRoot = 0x143713268ull, kListener = 0x143806e10ull;
// mov r11,rsp; push rdi; sub rsp,80h; mov qword [r11-60h],-2; mov [r11+18h],rbx
static const unsigned char kFlowSig[23] = { 0x4c,0x8b,0xdc,0x57,0x48,0x81,0xec,0x80,0x00,0x00,0x00,0x49,0xc7,0x43,0xa0,0xfe,0xff,0xff,0xff,0x49,0x89,0x5b,0x18 };
typedef void* (*PFN_Flow)(void* flow, void* out);
static PFN_Flow o_flow = nullptr;
static bool s_tried = false; static std::atomic<bool> s_ok{false};

static const int kCampos = 5; static const int kCampo[kCampos] = { 0xa8, 0xc8, 0xe8, 0x110, 0x130 };   // los 5 textos del nodo actual (flujo+0xa0 + 8, 0x28, 0x48, 0x70, 0x90)
static std::atomic<int> s_campo{4};                        // cual es el nombre de la pantalla
static std::mutex s_mx;                                    // nodo, grabacion
static std::string s_node, s_txt[kCampos]; static int s_step = -1, s_ready = 0; static unsigned s_seq = 0; static double s_nodeT = 0.0, s_stepT = 0.0;

struct Paso { double t0, t1; unsigned b; std::string nodo; };
static std::atomic<bool> s_rec{false}; static double s_recT = 0.0; static std::vector<Paso> s_pasos; static unsigned s_recB = 0; static bool s_recOpen = false;
static std::atomic<int> s_esc{3}; static const char* const kEscena[4] = { "motor", "repeticion", "partido", "menu_o_editar" };   // la calcula el hilo de render
static std::atomic<bool> s_scanAsked{false}, s_scan{false};   // al primer boton: enganchar las DLL de XInput cargadas despues (lo hace el hilo de render)

static bool Leer(const void* p, void* out, size_t n) { __try { memcpy(out, p, n); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }

static int Modo() {   // indice de la tabla de modos (0 = UNKNOWN: el juego todavia no entro a ninguno); -1 = no se sabe
    uintptr_t o = 0; int m = -1;
    if (!s_ok.load() || !Leer((const void*)kGameRoot, &o, 8)) return -1;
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
    const char* l = nullptr; int st = 0, bits = 0; char b[kCampos][96]; size_t n[kCampos]; bool ok[kCampos];
    if (!Leer((const void*)kListener, &l, 8) || !l || l + 0x28 != f) return;   // solo el flujo de los menus
    if (!Leer(f + 8, &st, 4) || !Leer(f + 0x78, &bits, 4)) return;
    for (int i = 0; i < kCampos; i++) { ok[i] = Texto(f + kCampo[i], b[i], sizeof b[i], &n[i]); if (!ok[i]) { b[i][0] = '?'; n[i] = 1; } }   // "?" = no es un nombre
    const int c = s_campo.load(); const double t = Now();
    std::lock_guard<std::mutex> lk(s_mx);
    for (int i = 0; i < kCampos; i++) if (s_txt[i].size() != n[i] || memcmp(s_txt[i].data(), b[i], n[i]) != 0) s_txt[i].assign(b[i], n[i]);
    s_ready = bits & 1;
    if (st != s_step) { s_step = st; s_stepT = t; }
    if (s_node != s_txt[c]) { s_node = s_txt[c]; s_seq++; s_nodeT = t; }
}
static void* hk_Flow(void* flow, void* out) { void* r = o_flow(flow, out); NotaFlujo((const char*)flow); return r; }

static bool Firma() { unsigned char b[sizeof kFlowSig]; return Leer((const void*)kFlow, b, sizeof b) && memcmp(b, kFlowSig, sizeof b) == 0; }
static void Install() {
    s_tried = true;
    if (!g_cfg.motorPatch) { Log("estudio: parches en memoria apagados (motor = 0): sin nombre de pantalla"); return; }
    HMODULE mod = GetModuleHandleW(nullptr);
    auto dos = (const IMAGE_DOS_HEADER*)mod; auto nt = (const IMAGE_NT_HEADERS64*)((const char*)mod + dos->e_lfanew);
    if ((uintptr_t)mod != 0x140000000ull || nt->FileHeader.TimeDateStamp != kStamp || !Firma()) { Log("estudio: exe distinto o firma cambiada, sin nombre de pantalla"); return; }
    if (MH_CreateHook((void*)kFlow, (void*)&hk_Flow, (void**)&o_flow) == MH_OK && MH_EnableHook((void*)kFlow) == MH_OK) s_ok = true;
    Log("estudio: nombre de la pantalla %s", s_ok.load() ? "listo" : "NO enganchado");
}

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
    const int m = Modo(); DWORD pid = 0; GetWindowThreadProcessId(GetForegroundWindow(), &pid); unsigned rd[4]; KeyInjectReads(rd);
    std::string n, cs; int st, rdy; unsigned sq; double t, ts; bool rec; size_t np; const double ya = Now();
    { std::lock_guard<std::mutex> lk(s_mx); n = s_node; st = s_step; rdy = s_ready; sq = s_seq; t = s_nodeT; ts = s_stepT; rec = s_rec.load(); np = s_pasos.size();
      for (int i = 0; i < kCampos; i++) { cs += i ? ",\"" : "\""; cs += s_txt[i]; cs += "\""; } }
    // hace = segundos desde que cambio el nombre; quieta_hace = segundos desde que cambio el paso (con paso 6: cuanto lleva puesta la pantalla)
    char b[460]; snprintf(b, sizeof b, "\",\"paso\":%d,\"listo\":%d,\"seq\":%u,\"hace\":%.2f,\"quieta_hace\":%.2f,\"modo\":%d,\"online\":%d,\"escena\":\"%s\",\"adelante\":%d,\"mando_leido\":%u,\"gancho\":%d,\"grabando\":%d,\"anotados\":%d,\"campo\":%d,\"campos\":[",
        st, rdy, sq, sq ? ya - t : 0.0, sq ? ya - ts : 0.0, m, Online(m) ? 1 : 0, kEscena[s_esc.load() & 3],
        pid == GetCurrentProcessId() ? 1 : 0, rd[3], s_ok.load() ? 1 : 0, rec ? 1 : 0, (int)np, s_campo.load());
    return "{\"nodo\":\"" + n + b + cs + "]}";
}
void EstudioCampo(int c) { if (c >= 0 && c < kCampos) s_campo = c; }

void EstudioGrabar(bool on) {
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
    const int m = Modo();
    if ((botones & 0xF3FF) == 0) return "boton desconocido";
    if (m < 0) return "no se sabe en que modo esta el juego";
    if (Online(m)) return "en los modos online no se aprieta nada";
    if (g_menuOpen.load()) return "el menu del mod esta abierto";
    if (PruebaMovState().rfind("corriendo", 0) == 0) return "hay una prueba en movimiento corriendo";
    if (seq >= 0) { std::lock_guard<std::mutex> lk(s_mx); if ((long long)s_seq != seq) return "la pantalla cambio"; }
    if (!s_scanAsked.exchange(true)) s_scan = true;
    KeyInjectConnect(true);
    unsigned a[4], b[4]; KeyInjectReads(a);
    const double t0 = Now(), dura = std::clamp(ms, 40, 1500) / 1000.0;
    KeyInjectSet(0, 0, 0, 0, botones & 15, botones & 0xF3F0);
    for (;;) { Sleep(5); KeyInjectReads(b); const double d = Now() - t0; if ((d >= dura && b[3] - a[3] >= 3) || d > 2.0) break; }
    KeyInjectOff();
    return b[3] - a[3] >= 3 ? "" : "el juego no miro el mando en 2 segundos";
}
// El mando fingido queda "enchufado" y quieto hasta que lo suelten: si no hay un mando de verdad, desenchufarlo entre boton y boton haria
// que el juego avise "mando desconectado" en medio de una prueba. Con un mando de verdad enchufado esto no cambia nada (keyblock.cpp)
void EstudioSoltarMando() { KeyInjectConnect(false); }

void EstudioPresent() {   // hilo de render, una vez por cuadro
    if (!s_tried) Install();
    if (s_scan.exchange(false)) KeyInjectRescan();
    s_esc = MotorPageActive() ? 0 : (ReplayNow() || ReplayViewerCalled()) ? 1 : g_simTick.load() >= 0 ? 2 : 3;
}

} // namespace fx
