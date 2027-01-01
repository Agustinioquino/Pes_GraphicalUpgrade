// PES21 FX (01/01/2027, capa madre) - ESTUDIO, ESCENA DIRECTA: un PARTIDO amistoso a eleccion sin que nadie pase por los menus, y el TELON
// (la pantalla de carga del Estudio). Agustin: "no no por dlll y apoyandote de sider no quiero tener que hacer nada yo" /
// "deberia haber una pantalla de carga cuando se hacen cambios". Lo maneja tools/estudio (escena con "partido = LOCAL VISITA").
//
//   POST /api/escena?local=ID&visita=ID[&mando=N][&lado=0|1|2][&importancia=0..4][&seg=S]
//                                   ARMA el pedido: vale S segundos (180; de 120 a 600: siempre mas que los 90 s que dura el pedido a Sider). No toca nada todavia
//   POST /api/escena?soltar=1       lo desarma
//   GET  /api/escena                como va: "nada", "armado", "puesto", "fallo" o "vencido", con el motivo
//   GET  /api/escena?equipos=1      los equipos de la base cargada: [[id, estadio del equipo], ...]
//   POST /api/telon?on=1&texto=..&seg=S   tapa la imagen del juego con la pantalla de carga (S segundos, 45; tope 120). on=0 la saca
//   GET  /api/telon                 si esta puesta y cuanto le queda
//
// COMO LLEGA EL JUEGO AL PARTIDO (leido en el exe 1.07.02; decompilado/hallazgos/20270101_estudio_partido_directo.cpp.md). El programa
// le sirve al juego, por Sider, dos archivos de flujo cambiados y SOLO mientras dura el pedido:
//   TopMenu/TopMenu (sus 3 salidas) -> Exhibition/ExhibiFlowInit        en vez del menu principal
//   Exhibition/ExhibiFlowInit.proceed -> Exhibition/ExhibiChangeCompeDesignKind   saltea: reparto de mandos, aviso de datos en vivo y elegir equipos
// ExhibiFlowInit (codigo del juego) deja los ajustes del partido en cero y SIN equipos. El nodo siguiente, ExhibiChangeCompeDesignKind
// (process::ProcessSetOriginalCompeId::vf24, 0x1412f3060), es el primero que LEE los equipos. El gancho de aca corre justo antes de esa
// lectura, en el hilo del juego, y escribe lo que habrian escrito las pantallas salteadas:
//   1. modo de juego 8 = EXHIBITION              FUN_14149fe80(modo, 8)        (lo pone la fila "Amistoso" del menu principal, TopModeSelect::vf49)
//   2. el descargador de publicidad del estadio  FUN_141036870()               (lo crea TopMenuModeInit con el modo 8; lo usa el saque)
//   3. mandos (save50+0x3f308)                   lado[p] (+0x2d), perfil (FUN_1414c3a80), mando fisico (FUN_1414c3a90), cantidad (+0x2c),
//                                                save50+0x3f063 = 1            (lo que escribe SideSelect al confirmar, FUN_140ac0870)
//   4. los dos equipos                           FUN_141528120(id << 14, lado, 0)   (TeamSelectExhibition::vf78; copia sincronica)
//   5. "equipo cargado de archivo" = no          *(u8*)(DAT_1437081e0 + 0x1d5d0 + lado) = 0
// Despues el juego sigue SOLO con su propio codigo: la pantalla previa al partido (MatchMenu: camisetas, gestor, valores por defecto) y, al
// apretar "Saque inicial" (lo hace el programa con el mando fingido, tapado por el telon), MatchMenuEnd arma el entorno y carga el partido.
// Estadio, hora, clima y estacion los pone Sider (Estudio.lua, como en v1): aca no se tocan.
//
// GUARDIAS:
// - El gancho solo esta PUESTO mientras hay un pedido armado (se saca al aplicar, al vencer o al soltar): jugando sin el Estudio no hay nada.
// - Si los ajustes YA traen equipos (Agustin entro al amistoso a mano) no se pisa nada: el pedido queda en "fallo".
// - Un equipo que no existe cerraria el juego en la pantalla previa (vector vacio de camisetas): se comprueba antes con la misma busqueda
//   del juego (FUN_1414c2570) y, si falta, se usa el primero de la base y se avisa ("cambiado"). Sin base cargada no se escribe nada.
// - En los modos online, con un partido ya cargado o con otro exe: nada (el telon tampoco se pone online).
// - El mismo equipo de los dos lados se rechaza (la pantalla previa usa las camisetas 0 y 1 y puede no haber dos).
// - NO se puede comprobar desde aca: que el equipo tenga camisetas cargadas (un equipo sin ninguna cerraria la pantalla previa).
// - "importancia" (0..4; 3 = final) es un EXPERIMENTO: se escribe en el Entorno (aj+0x70+0x48) cuando el flujo llega a
//   Exhibition/ExhibiMatchInit. Quien lo lee (ceremonias) no se sabe todavia.
// - El telon no frena el teclado ni el mando, se va solo al vencer y tambien si el panel pasa 15 s sin pedidos (el programa se murio).
#include "core.h"
#include "imgui.h"
#include <MinHook.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstring>
#include <mutex>
#include <string>

namespace fx {

bool EstudioExeOk(); int EstudioModo();   // estudio.cpp

static const uintptr_t kCompe = 0x1412f3060ull;       // process::ProcessSetOriginalCompeId::vf24
static const uintptr_t kGuardado = 0x143714240ull;    // DAT_143714240 (lo devuelve FUN_1414bc550): +0x48 base de datos, +0x50 guardado del sistema
static const uintptr_t kModo = 0x143713268ull;        // DAT_143713268 (FUN_14149fd80): +0xf0 indice del modo
static const uintptr_t kNinguno = 0x143528f44ull;     // id del equipo "ninguno"
static const uintptr_t kCargado = 0x1437081e0ull;     // DAT_1437081e0 (FUN_140e9aae0): +0x1d5d0[lado]
// mov rax,rsp; push rsi; push rdi; push r14; sub rsp,60h; mov qword [rax-50h],-2; mov [rax+10h],rbx
static const unsigned char kCompeSig[23] = { 0x48,0x8b,0xc4,0x56,0x57,0x41,0x56,0x48,0x83,0xec,0x60,0x48,0xc7,0x40,0xb0,0xfe,0xff,0xff,0xff,0x48,0x89,0x58,0x10 };
typedef bool (*PFN_Compe)(void* proc);   // vf24 devuelve en AL si el paso ya termino (0 = seguir llamando): hay que pasarlo tal cual
static PFN_Compe o_compe = nullptr;

enum { kNada = 0, kArmado, kPuesto, kFallo, kVencido };
static const char* const kEstado[5] = { "nada", "armado", "puesto", "fallo", "vencido" };
struct Pedido { unsigned local = 0, visita = 0; int mando = 0, lado = 0, imp = -1; double hasta = 0.0; };
struct Hecho { unsigned local = 0, visita = 0; int modoAntes = -1, cambiado = 0, err = 0; };
static std::mutex s_mx;                       // pedido, estado
static Pedido s_p; static Hecho s_h; static int s_est = kNada; static std::string s_motivo;
static std::atomic<bool> s_armed{false};      // lo mira el gancho sin candado
static std::atomic<int> s_impPend{-1};        // importancia a escribir cuando el flujo llegue a ExhibiMatchInit
static std::atomic<bool> s_hkMade{false}, s_hkOn{false}, s_hkBad{false};
static double s_puestoT = -1e9;               // cuando se puso el ultimo partido (s_mx)

static bool Leer(const void* p, void* out, size_t n) { __try { memcpy(out, p, n); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; } }

// El equipo existe Y tiene su registro de tactica: las dos cosas que exige FUN_141528120 para copiarlo (si falta una, vuelve sin escribir nada).
// Solo lee. Se llama desde dentro del __try de Bloque1.
static bool Sirve(char* base, unsigned id) {
    char* r = ((char* (*)(char*, unsigned))0x1414c2570ull)(base, id); if (!r) return false;
    const unsigned long long k = *(unsigned long long*)(r + 0x28c);   // FUN_1408e1b10: la clave de la tactica (16 bits bajos + 32 altos)
    return ((char* (*)(char*, unsigned long long))0x1414c2320ull)(base, (k & 0xffffull) | (k & 0xffffffff00000000ull)) != nullptr;
}
// Todo lo que toca memoria del juego, sin objetos de C++ (va dentro de __try). Devuelve 0 = bien; otro numero = en que paso no pudo.
// Hilo del juego. No escribe NADA hasta haber comprobado todo lo que se puede comprobar.
static int Bloque1(const Pedido* p, Hecho* h) {
    __try {
        char* G = *(char**)kGuardado; if (!G) return 1;
        char* base = *(char**)(G + 0x48); char* save50 = *(char**)(G + 0x50); if (!base || !save50) return 2;
        char* modo = *(char**)kModo; if (!modo) return 3;
        char* carg = *(char**)kCargado; if (!carg) return 4;
        char* aj = save50 + 0x35960; char* M = save50 + 0x3f308;
        const unsigned ninguno = *(unsigned*)kNinguno & 0xffffc000u;
        // los ajustes tienen que estar como los deja ExhibiFlowInit: sin equipos. Si ya hay, alguien los eligio a mano: no pisar
        if ((*(unsigned*)(aj + 0x138) & 0xffffc000u) != ninguno || (*(unsigned*)(aj + 0x138 + 0x690) & 0xffffc000u) != ninguno) return 5;
        unsigned id[2] = { p->local << 14, p->visita << 14 };
        const unsigned n = *(unsigned*)(base + 0xd0bcec); char* tabla = base + 0xadf4bc;   // registros de equipo de 0x690; el id va primero
        if (n == 0 || n > 4000) return 6;
        for (int l = 0; l < 2; l++) {
            if (id[l] != ninguno && (id[l] >> 14) != 0 && id[l] != id[1 - l] && Sirve(base, id[l])) continue;
            unsigned otro = 0;   // el primero de la base que no sea "ninguno" ni el del otro lado
            for (unsigned i = 0; i < n && !otro; i++) { const unsigned v = *(unsigned*)(tabla + (size_t)i * 0x690) & 0xffffc000u; if (v != ninguno && (v >> 14) != 0 && v != id[1 - l] && Sirve(base, v)) otro = v; }
            if (!otro) return 7;
            id[l] = otro; h->cambiado |= 1 << l;
        }
        h->modoAntes = *(int*)(modo + 0xf0);
        // --- desde aca se escribe ---
        ((void (*)(char*, unsigned))0x14149fe80ull)(modo, 8);                       // 1. modo EXHIBITION
        ((void (*)())0x141036870ull)();                                             // 2. descargador de publicidad (no hace nada si ya existe)
        const unsigned char mp = (unsigned char)(p->mando < 0 || p->mando > 7 ? 0 : p->mando);
        if (p->lado == 1 || p->lado == 2) { M[0x2d + mp] = (char)p->lado; M[0x2c] = 1; }   // 3. un mando con lado; si no, CPU contra CPU (como lo deja el reinicio)
        ((void (*)(char*, unsigned char, unsigned char))0x1414c3a80ull)(M, mp, 0);        //    perfil 0 = el mando principal
        ((void (*)(char*, unsigned char, char))0x1414c3a90ull)(M, mp, p->lado ? (char)mp : (char)0xff);
        save50[0x3f063] = 1;
        ((void (*)(unsigned, unsigned char, char))0x141528120ull)(id[0], 0, 0);      // 4. los equipos
        ((void (*)(unsigned, unsigned char, char))0x141528120ull)(id[1], 1, 0);
        carg[0x1d5d0] = 0; carg[0x1d5d1] = 0;                                        // 5.
        h->local = *(unsigned*)(aj + 0x138) >> 14; h->visita = *(unsigned*)(aj + 0x138 + 0x690) >> 14;
        if ((*(unsigned*)(aj + 0x138) & 0xffffc000u) == ninguno || (*(unsigned*)(aj + 0x138 + 0x690) & 0xffffc000u) == ninguno) return 8;   // no los tomo
        return 0;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return 99; }
}
static const char* Motivo(int e) {
    switch (e) {
    case 1: case 2: return "el guardado del juego todavia no existe";
    case 3: return "el juego todavia no tiene el objeto de los modos";
    case 4: return "falta un objeto del menu (DAT_1437081e0)";
    case 5: return "los ajustes del partido ya tenian equipos elegidos: no se piso nada";
    case 6: return "la base de equipos no esta cargada";
    case 7: return "no hay ningun equipo valido en la base";
    case 8: return "el juego no tomo los equipos (siguen en \"ninguno\"): la pantalla previa puede cerrarse";
    default: return "error de memoria al escribir";
    }
}
static void Aplicar() {   // hilo del juego, desde el gancho
    Pedido p; { std::lock_guard<std::mutex> lk(s_mx); if (s_est != kArmado) { s_armed = false; return; } p = s_p; }
    Hecho h; int e = 0; const int m = EstudioModo();
    // (el vencimiento lo mira el hilo de render, que saca el gancho: si el gancho llego a correr con el pedido armado se aplica igual, porque seguir
    //  de largo sin equipos es lo unico que seguro termina mal)
    if (EstudioOnline() || m < 0) e = -2; else if (g_simTick.load() >= 0) e = -3; else e = Bloque1(&p, &h);
    h.err = e;
    { std::lock_guard<std::mutex> lk(s_mx);
      s_h = h; s_armed = false;
      if (e == 0) { s_est = kPuesto; s_puestoT = Now(); s_motivo = h.cambiado ? "un equipo pedido no existe en la base: se uso otro" : ""; s_impPend = p.imp; }
      else { s_est = kFallo; s_motivo = e == -2 ? "modo online o desconocido: no se toca nada" : e == -3 ? "ya hay un partido cargado" : Motivo(e); } }
    Log("estudio: escena directa %s (paso %d): local %u visita %u, modo antes %d%s", e == 0 ? "puesta" : "NO puesta", e, h.local, h.visita, h.modoAntes, h.cambiado ? ", equipo cambiado" : "");
}
static bool hk_Compe(void* proc) {
    if (s_armed.load(std::memory_order_relaxed)) Aplicar();
    return o_compe(proc);
}

// estudio.cpp avisa (hilo del juego) cada vez que cambia el nombre de la pantalla
void EstudioEscenaNodo(const char* nodo) {
    const int imp = s_impPend.load(std::memory_order_relaxed);
    if (imp < 0 || !nodo) return;
    if (strcmp(nodo, "Exhibition/ExhibiMatchInit") == 0 || strcmp(nodo, "Match/MatchSetup") == 0) {
        s_impPend = -1; bool ok = false;
        __try { char* G = *(char**)kGuardado; char* s50 = G ? *(char**)(G + 0x50) : nullptr; if (s50) { *(int*)(s50 + 0x35960 + 0x70 + 0x48) = imp; ok = true; } } __except (EXCEPTION_EXECUTE_HANDLER) {}
        Log("estudio: importancia del partido %d %s en %s (experimento)", imp, ok ? "escrita" : "NO escrita", nodo);
    } else if (strcmp(nodo, "TopMenu/TopMenuNew") == 0 || strcmp(nodo, "Intro/MenuTitle") == 0) s_impPend = -1;   // volvio al menu: el pedido ya no corre
}

// hilo de render (EstudioPresent): el gancho se crea una vez y se PONE / SACA segun haya pedido armado
void EstudioEscenaPresent() {
    const bool want = s_armed.load(std::memory_order_relaxed);
    if (want && !s_hkMade.load() && !s_hkBad.load()) {
        unsigned char b[sizeof kCompeSig];
        if (!g_cfg.motorPatch || !EstudioExeOk() || !Leer((const void*)kCompe, b, sizeof b) || memcmp(b, kCompeSig, sizeof b) != 0) { s_hkBad = true; Log("estudio: escena directa sin gancho (parches apagados, exe distinto u otra cosa ya cambio esa funcion)"); }
        else if (MH_CreateHook((void*)kCompe, (void*)&hk_Compe, (void**)&o_compe) == MH_OK) s_hkMade = true;
        else { s_hkBad = true; Log("estudio: escena directa: no se pudo crear el gancho"); }
    }
    if (s_hkMade.load() && want != s_hkOn.load()) {
        const MH_STATUS r = want ? MH_EnableHook((void*)kCompe) : MH_DisableHook((void*)kCompe);
        if (r == MH_OK) { s_hkOn = want; Log("estudio: gancho de la escena directa %s", want ? "puesto" : "sacado"); } else if (want) { s_hkBad = true; }
    }
    if (want) { std::lock_guard<std::mutex> lk(s_mx); if (s_est == kArmado && Now() > s_p.hasta) { s_est = kVencido; s_motivo = "el pedido vencio antes de que el juego llegara"; s_armed = false; } }
}

static std::string Esc(const std::string& s) { std::string o; for (char c : s) { if (c == '"' || c == '\\') o += '\\'; o += (unsigned char)c < 0x20 ? ' ' : c; } return o; }
std::string EstudioEscenaEstado() {
    std::lock_guard<std::mutex> lk(s_mx); char b[420];
    snprintf(b, sizeof b, "{\"ok\":1,\"estado\":\"%s\",\"pedido\":{\"local\":%u,\"visita\":%u,\"mando\":%d,\"lado\":%d,\"importancia\":%d},\"puesto\":{\"local\":%u,\"visita\":%u,\"cambiado\":%d,\"modo_antes\":%d,\"paso\":%d},\"quedan\":%.1f,\"gancho\":%d,\"motivo\":\"",
        kEstado[s_est], s_p.local, s_p.visita, s_p.mando, s_p.lado, s_p.imp, s_h.local, s_h.visita, s_h.cambiado, s_h.modoAntes, s_h.err,
        s_est == kArmado ? std::max(0.0, s_p.hasta - Now()) : 0.0, s_hkOn.load() ? 1 : 0);
    return std::string(b) + Esc(s_motivo) + "\"}";
}
// "" = armado. Hilo del panel: espera (hasta 0.5 s) a que el hilo de render ponga el gancho, para no decir "armado" sin gancho
std::string EstudioEscenaArmar(unsigned local, unsigned visita, int mando, int lado, int imp, double seg) {
    const int m = EstudioModo();
    if (!g_cfg.motorPatch) return "los parches en memoria estan apagados (motor = 0)";
    if (!EstudioExeOk()) return "este exe no es el 1.07.02 que se leyo";
    if (m < 0) return "no se sabe en que modo esta el juego";
    if (EstudioOnline()) return "en los modos online no se toca nada";
    if (g_simTick.load() >= 0) return "ya hay un partido cargado: salir al menu principal primero";
    if (local == 0 || visita == 0 || local > 0x3ffff || visita > 0x3ffff) return "faltan los equipos (local y visita, por numero)";
    if (local == visita) return "los dos equipos tienen que ser distintos (el mismo de los dos lados puede cerrar la pantalla previa)";
    if (lado < 0 || lado > 2 || mando < 0 || mando > 7) return "mando 0..7 y lado 0 (nadie), 1 (local) o 2 (visita)";
    if (s_hkBad.load()) return "no se pudo poner el gancho de la escena (ver PES21FX.log)";
    { std::lock_guard<std::mutex> lk(s_mx);
      // un rearme que llega justo despues de que el gancho puso ESTE mismo partido no lo vuelve a armar (el gancho correria de nuevo y daria "ya tenian equipos")
      if (s_est == kPuesto && s_p.local == local && s_p.visita == visita && Now() - s_puestoT < 30.0) return "";
      s_p = Pedido{ local, visita, mando, lado, imp < 0 || imp > 4 ? -1 : imp, Now() + std::clamp(seg, 120.0, 600.0) }; s_h = Hecho(); s_est = kArmado; s_motivo.clear(); s_impPend = -1; s_armed = true; }
    for (int i = 0; i < 50 && !s_hkOn.load() && !s_hkBad.load(); i++) Sleep(10);
    if (!s_hkOn.load()) { std::lock_guard<std::mutex> lk(s_mx); s_armed = false; s_est = kFallo; s_motivo = "el juego no esta dibujando o no se pudo poner el gancho"; return s_motivo; }
    return "";
}
void EstudioEscenaSoltar() { std::lock_guard<std::mutex> lk(s_mx); s_armed = false; s_impPend = -1; if (s_est == kArmado) { s_est = kNada; s_motivo.clear(); } }

// los equipos de la base cargada (solo lectura, hilo del panel): [[id, estadio], ...]
std::string EstudioEscenaEquipos() {
    char* G = nullptr; char* base = nullptr; unsigned n = 0, nin = 0;
    if (!EstudioExeOk() || !Leer((const void*)kGuardado, &G, 8) || !G || !Leer(G + 0x48, &base, 8) || !base || !Leer(base + 0xd0bcec, &n, 4) || n == 0 || n > 4000) return "{\"ok\":0,\"error\":\"la base de equipos no esta cargada\"}";
    Leer((const void*)kNinguno, &nin, 4);
    std::string o = "{\"ok\":1,\"equipos\":["; bool first = true; char b[40];
    for (unsigned i = 0; i < n; i++) {
        unsigned v = 0; unsigned short est = 0; const char* r = base + 0xadf4bc + (size_t)i * 0x690;
        if (!Leer(r, &v, 4) || !Leer(r + 0x294, &est, 2)) break;
        if ((v >> 14) == 0 || (v & 0xffffc000u) == (nin & 0xffffc000u)) continue;
        snprintf(b, sizeof b, "%s[%u,%u]", first ? "" : ",", v >> 14, (unsigned)est); o += b; first = false;
    }
    return o + "]}";
}

// ---------------------------------------------------------------- TELON
static std::mutex s_tmx; static std::string s_tTxt; static double s_tDesde = 0.0, s_tHasta = 0.0, s_tFuera = -1.0;   // s_tFuera: cuando se pidio sacarlo (se desvanece)
static std::atomic<bool> s_tOn{false};
static const double kTelonDesv = 0.35, kTelonMudo = 15.0;
void EstudioTelon(bool on, const std::string& texto, double seg) {
    if (on && EstudioOnline()) return;   // en los modos online no se tapa nada
    std::lock_guard<std::mutex> lk(s_tmx); const double t = Now();
    if (on) { if (!s_tOn.load() || s_tFuera >= 0.0) s_tDesde = t; s_tTxt = texto.substr(0, 160); s_tHasta = t + std::clamp(seg, 2.0, 120.0); s_tFuera = -1.0; s_tOn = true; }
    else if (s_tOn.load() && s_tFuera < 0.0) s_tFuera = t;
}
std::string EstudioTelonEstado() {
    std::lock_guard<std::mutex> lk(s_tmx); char b[96]; const bool on = s_tOn.load() && s_tFuera < 0.0;
    snprintf(b, sizeof b, "{\"ok\":1,\"on\":%d,\"quedan\":%.1f,\"texto\":\"", on ? 1 : 0, on ? std::max(0.0, s_tHasta - Now()) : 0.0);
    return std::string(b) + Esc(s_tTxt) + "\"}";
}
// overlay.cpp: hay que dibujar este cuadro? (tambien decide cuando se va solo)
bool EstudioTelonWanted() {
    if (!s_tOn.load(std::memory_order_relaxed)) return false;
    std::lock_guard<std::mutex> lk(s_tmx); const double t = Now();
    if (s_tFuera < 0.0 && (t > s_tHasta || t - PanelUltimoPedido() > kTelonMudo)) { s_tFuera = t; Log("estudio: el telon se va solo (%s)", t > s_tHasta ? "vencio" : "15 s sin pedidos del programa"); }
    if (s_tFuera >= 0.0 && t - s_tFuera > kTelonDesv) { s_tOn = false; return false; }
    return true;
}
// overlay.cpp, justo antes de ImGui::Render: tapa toda la imagen. No lee ni frena teclado, mouse ni mando
void EstudioTelonDraw() {
    if (!s_tOn.load(std::memory_order_relaxed)) return;
    std::string txt; double desde, fuera; { std::lock_guard<std::mutex> lk(s_tmx); txt = s_tTxt; desde = s_tDesde; fuera = s_tFuera; }
    const double t = Now(); const float a = fuera >= 0.0 ? (float)std::clamp(1.0 - (t - fuera) / kTelonDesv, 0.0, 1.0) : 1.0f;
    ImDrawList* dl = ImGui::GetForegroundDrawList(); const ImVec2 ds = ImGui::GetIO().DisplaySize; ImFont* f = ImGui::GetFont(); if (!f || ds.x < 8.0f || ds.y < 8.0f) return;
    const float k = std::max(1.0f, ds.y / 1080.0f); const auto A = [a](int v) { return (int)(v * a); };
    dl->AddRectFilled(ImVec2(0, 0), ds, IM_COL32(10, 12, 16, A(255)));
    dl->AddRectFilledMultiColor(ImVec2(0, ds.y * 0.55f), ds, IM_COL32(10, 12, 16, 0), IM_COL32(10, 12, 16, 0), IM_COL32(22, 40, 34, A(255)), IM_COL32(22, 40, 34, A(255)));
    const float fT = 54.0f * k, fS = 24.0f * k, fN = 17.0f * k; const char* tit = "ESTUDIO";
    const ImVec2 ts = f->CalcTextSizeA(fT, FLT_MAX, 0.0f, tit); const float cx = ds.x * 0.5f, y0 = ds.y * 0.40f;
    dl->AddText(f, fT, ImVec2(cx - ts.x * 0.5f, y0), IM_COL32(120, 236, 160, A(255)), tit);
    const ImVec2 ss = f->CalcTextSizeA(fS, ds.x * 0.8f, ds.x * 0.8f, txt.c_str());
    dl->AddText(f, fS, ImVec2(cx - std::min(ss.x, ds.x * 0.8f) * 0.5f, y0 + ts.y + 14.0f * k), IM_COL32(230, 234, 240, A(235)), txt.c_str(), nullptr, ds.x * 0.8f);
    // barra que va y viene: se mueve sola para que se note que el juego sigue vivo (si se congela, la barra tambien)
    const float bw = ds.x * 0.30f, bh = 5.0f * k, bx = cx - bw * 0.5f, by = y0 + ts.y + ss.y + 40.0f * k, ph = (float)std::fmod(t - desde, 1.6) / 1.6f;
    const float u = 0.5f - 0.5f * std::cos(ph * 6.2831853f), sw = bw * 0.22f;
    dl->AddRectFilled(ImVec2(bx, by), ImVec2(bx + bw, by + bh), IM_COL32(60, 66, 76, A(255)), bh * 0.5f);
    dl->AddRectFilled(ImVec2(bx + (bw - sw) * u, by), ImVec2(bx + (bw - sw) * u + sw, by + bh), IM_COL32(120, 236, 160, A(255)), bh * 0.5f);
    char n[96]; snprintf(n, sizeof n, "%d s   -   el juego sigue andando detras de esta pantalla; se va sola", (int)(t - desde));
    const ImVec2 ns = f->CalcTextSizeA(fN, FLT_MAX, 0.0f, n);
    dl->AddText(f, fN, ImVec2(cx - ns.x * 0.5f, by + 22.0f * k), IM_COL32(150, 158, 170, A(220)), n);
}

} // namespace fx
