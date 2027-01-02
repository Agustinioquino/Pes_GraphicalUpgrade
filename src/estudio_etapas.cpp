// PES21 FX (01/01/2027, capa madre) - ESTUDIO, ETAPAS: frenar la carga de un partido en la etapa que se elija (o de a una) y prender / apagar
// las partes del estadio ya cargado. Agustin: "separar las etapas de cargas de estadios etc" / "no te quedes ligado a lo que el juego puede
// cargar o a mostrar un partido solamente". Lo maneja tools/estudio (ordenes "frenar", "seguir" y "estadio").
//
//   GET  /api/etapas                       como va: estado (nada, esperando, frenado, vencido, paso), etapa y sub-paso donde esta, partes del estadio
//   POST /api/etapas?frenar=E[&sub=S][&seg=N]   la carga se frena al llegar a la etapa E (4..15) / sub-paso S. E = 100: antes de crear los jugadores
//   POST /api/etapas?paso=1[&seg=N]        de a una: se frena al entrar a cada etapa nueva
//   POST /api/etapas?seguir=1              "paso": deja correr la etapa donde esta y frena en la que sigue. "frenar": suelta
//   POST /api/etapas?soltar=1              suelta: la carga sigue sola
//   POST /api/etapas?parte=NOMBRE&ver=0|1[&seg=N]   apaga / prende una parte del estadio (parte=todas&ver=1 devuelve todo)
//
// COMO (leido en el exe 1.07.02, decompilado/hallazgos/20270101_estudio_etapas_carga_estadio.cpp.md):
// - FUN_141fde040(L, ctx) es UN paso de la maquina de carga del partido: se llama una vez por cuadro (solo desde FUN_141fc70d0), lee la etapa en
//   u8 L+0x28 y el sub-paso en u8 L+0x29 y corre esa etapa. Frenar = no llamarla mientras la etapa sea la pedida: para el juego es una etapa
//   que todavia no termino, que es como el mismo espera cada carga. Lo demas del cuadro (pantalla de carga, listas, dibujo) sigue corriendo;
//   la cinematica de ENTRADA no, porque avanza desde la etapa 14: por eso no se frena en 14.5 o mas (quedaria congelada) y el estadio solo se
//   consigue con E = 100: la entrada corre, con el estadio a la vista, y los jugadores no se crean.
//   Fuera de linea no hay corte por tiempo (FUN_141fdda30 solo cuenta en los tipos de modo 0xd..0x1d).
// - Los jugadores los crea match::Match::vf1 (paso int +8: 6..0x1b): el gancho que ya tiene la banca (banca.cpp, que en ese mismo lugar ya frena
//   la carga para sentar a los suplentes) pregunta aca antes de seguir.
// - Partes: las funciones del juego que mandan "objeto, visible" a la cola de dibujo (las mismas de Stadium_Mostrar, FUN_141eb5e40). Se llaman en el
//   hilo del juego, desde el reloj que ya usa la banca (hk_ModeUpd), solo con el estadio a la vista, y se repiten diez veces por segundo porque
//   el juego las vuelve a mostrar en los cortes de camara. Al devolverlas se mandan a la vista: si el corte de ese momento tenia escondida alguna
//   (personal, banderines, carteles), se ve hasta el corte siguiente.
// GUARDIAS: el gancho de FUN_141fde040 solo esta puesto mientras hay un pedido; nunca en modos online; con tope de tiempo (120 s frenado si no se
// pide otra cosa, 600 como mucho) despues del cual la carga sigue sola; las partes apagadas vuelven solas al vencer, y se olvidan si cambia el estadio.
#include "core.h"
#include <MinHook.h>
#include <algorithm>
#include <atomic>
#include <cstring>
#include <mutex>
#include <string>

namespace fx {

bool EstudioExeOk(); int EstudioModo();   // estudio.cpp
bool BancaCargaOk();                      // banca.cpp: los ganchos de la carga (reloj del partido y match::Match::vf1) estan puestos

static const uintptr_t kPasoCarga = 0x141fde040ull, kListener = 0x1436fe6a0ull, kEstadio = 0x143802d78ull;
// mov [rsp+8],rbx; mov [rsp+10h],rbp; mov [rsp+18h],rsi; push rdi; push r12; push r13; push r14; push r15; sub rsp,20h; mov rdi,rdx; mov rbx,rcx
static const unsigned char kPasoSig[34] = { 0x48,0x89,0x5c,0x24,0x08, 0x48,0x89,0x6c,0x24,0x10, 0x48,0x89,0x74,0x24,0x18, 0x57, 0x41,0x54, 0x41,0x55, 0x41,0x56, 0x41,0x57,
    0x48,0x83,0xec,0x20, 0x48,0x8b,0xfa, 0x48,0x8b,0xd9 };
typedef void (*PFN_Paso)(char* L, void* ctx);
static PFN_Paso o_paso = nullptr;

// ---- partes del estadio (draw::Stadium). "fn" = la que manda ver / no ver; todas empiezan igual: mov rcx,[rcx+8]; test rcx,rcx; jnz
struct Parte { const char* id; const char* que; unsigned off; uintptr_t fn; };
static const uintptr_t kFnParte = 0x141edaf20ull;
static const Parte kParte[] = {
    { "tribunas", "estructura del estadio", 0x150, kFnParte }, { "hinchas_cartel", "telones de la hinchada", 0x158, kFnParte }, { "fondo", "figuras de relleno (scarecrow)", 0x160, kFnParte },
    { "cancha", "el pasto y las lineas", 0x168, kFnParte }, { "parte4", "parte sin nombre en el exe", 0x170, kFnParte }, { "arcos", "palos y travesano", 0x178, kFnParte },
    { "pantalla", "pantalla gigante", 0x180, kFnParte }, { "publicidad", "carteles fijos", 0x188, kFnParte }, { "hora", "lo que cambia entre dia y noche, seco y lluvia", 0x190, kFnParte },
    { "publico", "la hinchada", 0x1a0, 0x141eba090ull }, { "personal", "fotografos, alcanzapelotas y seguridad", 0x1a8, 0x141ecaf20ull }, { "carteles", "carteles electronicos", 0x1b0, 0x141edb580ull },
    { "banderines", "banderines del corner", 0x1b8, 0x141eb73f0ull }, { "banderas", "banderas de la tribuna", 0x1d0, 0x141ecb190ull }, { "red1", "red de un arco", 0x1d8, 0x141eb6c10ull }, { "red2", "red del otro arco", 0x1e0, 0x141eb6c10ull } };
static const int kNPartes = (int)(sizeof kParte / sizeof kParte[0]);
static const unsigned char kParteSig[9] = { 0x48,0x8b,0x49,0x08, 0x48,0x85,0xc9, 0x0f,0x85 };
typedef void (*PFN_Ver)(void* parte, unsigned char ver);

enum { kNada = 0, kEsperando, kFrenado, kVencido, kPasoAPaso };
static const char* const kEstado[] = { "nada", "esperando", "frenado", "vencido", "paso" };
static const int kJugadores = 100;
static std::mutex s_mx;   // todo lo de abajo; los atomicos son el camino rapido
static int s_est = kNada, s_etapa = 0, s_sub = -1, s_libre = -1, s_dondeE = -1, s_dondeS = -1; static bool s_pasoAPaso = false, s_enPausa = false, s_visto = false;   // s_visto: desde el pedido ya se vio una carga en marcha
static double s_hasta = 0.0, s_seg = 120.0; static std::string s_motivo;
static std::atomic<bool> s_pide{false}, s_hkMade{false}, s_hkOn{false}, s_hkBad{false};
static bool s_oculta[16] = {}; static char* s_estadio = nullptr; static double s_partesHasta = 0.0, s_repite = 0.0; static unsigned s_mostrar = 0;   // s_mostrar: bits por volver a mostrar
static std::atomic<bool> s_hayPartes{false}; static std::atomic<double> s_reloj{-1e9};
static_assert(sizeof kParte / sizeof kParte[0] <= 16, "s_oculta");

static bool Leer(const void* p, void* out, size_t n) { __try { memcpy(out, p, n); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }

static void Soltar(int est, const char* motivo) { s_est = est; s_enPausa = false; s_pasoAPaso = false; s_etapa = 0; s_sub = -1; s_libre = -1; s_motivo = motivo; s_pide = false; }   // con s_mx

// ¿se frena aca? Hilo del juego. e = etapa (o kJugadores), sb = sub-paso
static bool Frenar(int e, int sb) {
    if (!s_pide.load(std::memory_order_relaxed)) return false;
    if (EstudioOnline() || EstudioModo() < 0) { std::lock_guard<std::mutex> lk(s_mx); Soltar(kNada, "modo online o desconocido: no se frena nada"); return false; }
    std::lock_guard<std::mutex> lk(s_mx); const double t = Now();
    if (!s_pide.load(std::memory_order_relaxed)) return false;
    if (e >= 1 && e <= 15) s_visto = true;
    bool freno;
    if (e == kJugadores) freno = !s_pasoAPaso && s_etapa == kJugadores;
    else if (e < 1 || e > 15) {   // jugando, saliendo (0x11 o mas) o sin carga. Un pedido hecho durante un partido espera a la carga que venga
        if (s_enPausa && e != 16) Soltar(kNada, "el juego salio de la carga frenada");
        else if (e == 16 && s_visto) Soltar(kNada, s_pasoAPaso ? "la carga termino" : "la carga termino sin pasar por esa etapa");
        return false;
    }
    else if (s_pasoAPaso) { freno = e != s_libre; if (!freno) s_enPausa = false; }
    else freno = e == s_etapa && (s_sub < 0 || sb >= s_sub);
    if (e == 14 && sb >= 5) freno = false;   // (02/01) la cinematica de entrada ya arranco: frenarla ahi la deja congelada
    if (!freno) return false;
    if (!s_enPausa || s_dondeE != e) {
        s_enPausa = true; s_dondeE = e; s_dondeS = sb; s_est = kFrenado; s_hasta = t + s_seg; s_motivo.clear();
        Log("estudio: carga frenada en la etapa %d.%d (hasta %.0f s)", e, sb, s_seg);
    }
    if (t > s_hasta) { Log("estudio: la carga sigue sola: paso el tope de %.0f s", s_seg); Soltar(kVencido, "paso el tope de tiempo y la carga siguio sola"); return false; }
    return true;
}
static void hk_Paso(char* L, void* ctx) {
    if (L && Frenar((unsigned char)L[0x28], (unsigned char)L[0x29])) return;
    o_paso(L, ctx);
}
// banca.cpp (hk_MatchVf1, hilo del juego): true = match::Match no avanza en este cuadro
bool EstudioEtapasJugadores(void* partido) {
    if (!s_pide.load(std::memory_order_relaxed) || !partido) return false;
    int p = -1; if (!Leer((char*)partido + 8, &p, 4) || p < 6 || p > 0x1b) return false;
    return Frenar(kJugadores, p);
}

static bool Ver(const Parte& x, char* S, bool ver) {   // hilo del juego
    char* o = nullptr; unsigned char b[sizeof kParteSig];
    if (!Leer(S + x.off, &o, 8) || !o || !Leer((const void*)x.fn, b, sizeof b) || memcmp(b, kParteSig, sizeof b) != 0) return false;
    __try { ((PFN_Ver)x.fn)(o, ver ? 1 : 0); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
// que hay que mandar en este cuadro (bits de kParte). null = nada
static char* Partes(double t, unsigned* si, unsigned* no) {
    std::lock_guard<std::mutex> lk(s_mx);
    char* S = nullptr; unsigned char vis = 0;
    if (!Leer((const void*)kEstadio, &S, 8) || S != s_estadio || !S) { for (bool& o : s_oculta) o = false; s_mostrar = 0; s_estadio = nullptr; s_hayPartes = false; return nullptr; }   // otro estadio: nace con todo a la vista
    if (EstudioOnline() || t > s_partesHasta) for (int i = 0; i < kNPartes; i++) if (s_oculta[i]) { s_oculta[i] = false; s_mostrar |= 1u << i; }
    if (!Leer(S + 0x2a8, &vis, 1) || !vis) return nullptr;   // el juego lo tiene escondido: se espera
    const bool toca = t >= s_repite; if (toca) s_repite = t + 0.1;   // el juego las vuelve a mostrar en los cortes de camara
    bool queda = false; *si = s_mostrar; s_mostrar = 0;
    for (int i = 0; i < kNPartes; i++) if (s_oculta[i]) { queda = true; if (toca) *no |= 1u << i; }
    if (!queda) s_hayPartes = false;
    return S;
}
// banca.cpp (hk_ModeUpd, hilo del juego, una vez por cuadro en la carga, el partido, las cinematicas y las repeticiones)
void EstudioEtapasTick() {
    const double t = Now(); s_reloj.store(t, std::memory_order_relaxed);
    if (!s_hayPartes.load(std::memory_order_relaxed)) return;
    // se decide con el candado y se llama al juego SIN el: esas funciones piden lugar en la cola de dibujo, y si esperaran al hilo de render
    // mientras el espera el candado, se colgarian los dos
    unsigned si = 0, no = 0; char* S = Partes(t, &si, &no);
    for (int i = 0; S && i < kNPartes; i++) { if (si & (1u << i)) Ver(kParte[i], S, true); if (no & (1u << i)) Ver(kParte[i], S, false); }
}
// hilo de render: el gancho se crea una vez y se PONE / SACA segun haya pedido (como el de la escena directa)
void EstudioEtapasPresent() {
    const bool want = s_pide.load(std::memory_order_relaxed);
    if (want && !s_hkMade.load() && !s_hkBad.load()) {
        unsigned char b[sizeof kPasoSig];
        if (!g_cfg.motorPatch || !EstudioExeOk() || !Leer((const void*)kPasoCarga, b, sizeof b) || memcmp(b, kPasoSig, sizeof b) != 0) { s_hkBad = true; Log("estudio: etapas sin gancho (parches apagados, exe distinto u otra cosa ya cambio esa funcion)"); }
        else if (MH_CreateHook((void*)kPasoCarga, (void*)&hk_Paso, (void**)&o_paso) == MH_OK) s_hkMade = true;
        else { s_hkBad = true; Log("estudio: etapas: no se pudo crear el gancho"); }
    }
    if (s_hkMade.load() && want != s_hkOn.load()) {
        const MH_STATUS r = want ? MH_EnableHook((void*)kPasoCarga) : MH_DisableHook((void*)kPasoCarga);
        if (r == MH_OK) { s_hkOn = want; Log("estudio: gancho de las etapas de carga %s", want ? "puesto" : "sacado"); } else if (want) s_hkBad = true;
    }
    if (want) { std::lock_guard<std::mutex> lk(s_mx); const double t = Now();
        if (s_pide.load() && !s_enPausa && t > s_hasta) Soltar(kVencido, "el pedido vencio sin que empezara una carga que pasara por ahi");
        else if (s_pide.load() && t - PanelUltimoPedido() > 130.0) Soltar(kNada, "2 minutos sin pedidos del Estudio: la carga sigue sola");   // (02/01) se cerro el Estudio: el pedido no queda armado para el proximo partido
        else if (s_pide.load() && s_enPausa && t > s_hasta + 5.0) Soltar(kVencido, "el juego salio de la carga frenada"); }   // nadie lo solto desde el hilo del juego: esa carga ya no existe
}

// ---- hilo del panel
static std::string Puede() {
    if (!g_cfg.motorPatch) return "los parches en memoria estan apagados (motor = 0)";
    if (!EstudioExeOk()) return "este exe no es el 1.07.02 que se leyo";
    if (EstudioModo() < 0) return "no se sabe en que modo esta el juego";
    if (EstudioOnline()) return "en los modos online no se toca nada";
    return "";
}
std::string EstudioEtapasFrenar(int etapa, int sub, bool pasoAPaso, double seg) {
    std::string e = Puede(); if (!e.empty()) return e;
    if (!pasoAPaso && !(etapa >= 4 && etapa <= 15) && etapa != kJugadores) return "la etapa va de 4 a 15 (100 = antes de los jugadores)";
    if (!pasoAPaso && etapa == 14 && sub >= 5) return "ahi la cinematica de entrada queda congelada: para el estadio solo, frenar antes de los jugadores (100)";
    if (etapa == kJugadores && !BancaCargaOk()) return "el gancho de la banca no esta puesto: no se puede frenar antes de los jugadores";
    if (s_hkBad.load()) return "no se pudo poner el gancho de las etapas (ver PES21FX.log)";
    { std::lock_guard<std::mutex> lk(s_mx);
      s_seg = std::clamp(seg, 5.0, 600.0); s_pasoAPaso = pasoAPaso; s_etapa = pasoAPaso ? 0 : etapa; s_sub = sub; s_libre = -1; s_enPausa = false; s_visto = false;
      s_hasta = Now() + 600.0; s_est = pasoAPaso ? kPasoAPaso : kEsperando; s_motivo.clear(); s_pide = true; }
    for (int i = 0; i < 300 && !s_hkOn.load() && !s_hkBad.load(); i++) Sleep(10);
    if (!s_hkOn.load()) { std::lock_guard<std::mutex> lk(s_mx); Soltar(kNada, "el juego no esta dibujando o no se pudo poner el gancho"); return s_motivo; }
    return "";
}
std::string EstudioEtapasSeguir() {
    std::lock_guard<std::mutex> lk(s_mx);
    if (!s_enPausa) return "la carga no esta frenada";
    if (s_pasoAPaso) { s_libre = s_dondeE; s_enPausa = false; s_est = kPasoAPaso; s_hasta = Now() + 600.0; } else Soltar(kNada, "");
    return "";
}
void EstudioEtapasSoltar() { std::lock_guard<std::mutex> lk(s_mx); Soltar(kNada, ""); }
std::string EstudioEtapasParte(const std::string& id, bool ver, double seg) {
    std::string e = Puede(); if (!e.empty()) return e;
    if (Now() - s_reloj.load() > 2.0) return "no hay un partido, una cinematica ni una repeticion en marcha";
    std::lock_guard<std::mutex> lk(s_mx); const bool todas = id == "todas"; int k = -1; for (int i = 0; i < kNPartes; i++) if (id == kParte[i].id) k = i;
    if (k < 0 && !todas) return "no conozco esa parte del estadio";
    if (todas && !ver) return "todas solo sirve para devolverlas (ver=1)";
    char* S = nullptr; unsigned char vis = 0; void* o = nullptr;
    if (!Leer((const void*)kEstadio, &S, 8) || !S || !Leer(S + 0x2a8, &vis, 1) || !vis) return "el estadio todavia no esta a la vista";
    if (!todas && (!Leer(S + kParte[k].off, &o, 8) || !o)) return "este estadio no tiene esa parte";
    if (S != s_estadio) { for (bool& x : s_oculta) x = false; s_mostrar = 0; s_estadio = S; }
    for (int i = 0; i < kNPartes; i++) if (todas || i == k) { if (ver) { if (s_oculta[i]) s_mostrar |= 1u << i; s_oculta[i] = false; } else { s_oculta[i] = true; s_mostrar &= ~(1u << i); } }
    s_partesHasta = Now() + std::clamp(seg, 5.0, 3600.0); s_repite = 0.0; s_hayPartes = true; return "";
}
static std::string Esc(const std::string& s) { std::string o; for (char c : s) { if (c == '"' || c == '\\') o += '\\'; o += (unsigned char)c < 0x20 ? ' ' : c; } return o; }
std::string EstudioEtapasEstado() {
    int e = -1, sb = -1; char* L = nullptr; unsigned char b2[2] = {}; const bool ok = EstudioExeOk();
    if (ok && Leer((const void*)kListener, &L, 8) && L && Leer(L + 0x28, b2, 2)) { e = b2[0]; sb = b2[1]; }
    char* S = nullptr; if (!ok || !Leer((const void*)kEstadio, &S, 8)) S = nullptr;
    std::lock_guard<std::mutex> lk(s_mx); char b[420]; const double t = Now(); bool frenada = s_enPausa && s_pide.load();
    snprintf(b, sizeof b, "{\"ok\":1,\"estado\":\"%s\",\"frenada\":%d,\"donde\":%d,\"donde_sub\":%d,\"pedida\":%d,\"pedida_sub\":%d,\"de_a_una\":%d,\"etapa\":%d,\"sub\":%d,\"quedan\":%.1f,\"gancho\":%d,\"motivo\":\"",
        kEstado[s_est], frenada ? 1 : 0, frenada ? s_dondeE : -1, frenada ? s_dondeS : -1, s_etapa, s_sub, s_pasoAPaso ? 1 : 0, e, sb, s_pide.load() ? std::max(0.0, s_hasta - t) : 0.0, s_hkOn.load() ? 1 : 0);
    std::string o = std::string(b) + Esc(s_motivo) + "\",\"partes\":[";
    for (int i = 0; i < kNPartes; i++) { void* p = nullptr; const bool hay = S && Leer(S + kParte[i].off, &p, 8) && p;
        snprintf(b, sizeof b, "%s[\"%s\",\"%s\",%d,%d]", i ? "," : "", kParte[i].id, kParte[i].que, hay ? 1 : 0, s_oculta[i] && S == s_estadio ? 0 : 1); o += b; }
    return o + "]}";
}

} // namespace fx
