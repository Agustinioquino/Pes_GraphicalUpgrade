// PES21 FX (01/01/2027, capa madre) - ESTUDIO, ESCENA DIRECTA: un PARTIDO amistoso a eleccion sin que nadie pase por los menus, y el TELON
// (la pantalla de carga del Estudio). Agustin: "no no por dlll y apoyandote de sider no quiero tener que hacer nada yo" /
// "deberia haber una pantalla de carga cuando se hacen cambios". Lo maneja tools/estudio (escena con "partido = LOCAL VISITA").
//
//   POST /api/escena?local=ID&visita=ID[&mando=N][&lado=0|1|2][&importancia=0..4][&seg=S]
//                                   ARMA el pedido: vale S segundos (180; de 120 a 600: siempre mas que los 90 s que dura el pedido a Sider). No toca nada todavia
//        [&directo=1&estadio=ID|0&hora=0|1&clima=0|1|2&estacion=0|1&minutos=M]   directo = sin crear la pantalla previa: ver EL PARTIDO DIRECTO DE VERDAD
//   POST /api/escena?soltar=1       lo desarma
//   POST /api/escena?salto=titulo   (con "pulsa una tecla" puesto) hace lo que hace el juego al apretar
//   POST /api/escena?salto=menu     (con un pedido armado y el menu principal puesto) sale del menu principal hacia TopMenu/TopMenu: ver EL SALTO
//   POST /api/escena?salto=saque    (con los equipos ya puestos por el mod y la pantalla previa quieta) da el saque, como elegir "Saque inicial"
//   POST /api/escena?salto=salir    (con el menu de pausa de un partido puesto) sale del partido al menu principal, como "Salir" + "Si"
//   POST /api/escena?salto=pausa    (jugando un amistoso, pantalla Match/MatchIdle) pide la pausa como si un jugador apretara START: ver LA PAUSA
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
//      (01/01 v2) el mando con lado es el PRINCIPAL del juego (FUN_141b57b20; si no esta conectado, el primero que si) y TODOS los conectados
//      llevan perfil, como en SideSelect. CPU CONTRA CPU: el partido apaga la lectura de los 8 mandos (FUN_141fc1e70 -> FUN_140a64e10(.., i, 0)) y
//      prende solo los que tienen "mando fisico" < 8; la v1 dejaba 0xff y Agustin no pudo ni pausar ("no puedo poner pausa ni nada pq es un partido
//      cpu vs cpu", "hay que permitir que los partidos cpu vs cpu te permitan usar el control"). La pausa (match::CommandListener::vf6) solo pide
//      perfil < 0x20 y lectura prendida, no un lado; y FUN_141fc1e70 ya trae el caso "sin lado con mando" (cursor 0xff). Va mando fisico = i.
//   4. los dos equipos                           FUN_141528120(id << 14, lado, 0)   (TeamSelectExhibition::vf78; copia sincronica)
//   5. "equipo cargado de archivo" = no          *(u8*)(DAT_1437081e0 + 0x1d5d0 + lado) = 0
// Despues el juego sigue SOLO con su propio codigo: la pantalla previa al partido (MatchMenu: camisetas, gestor, valores por defecto) y, al
// apretar "Saque inicial" (lo hace el programa con el mando fingido, tapado por el telon), MatchMenuEnd arma el entorno y carga el partido.
// Estadio, hora, clima y estacion los pone Sider (Estudio.lua, como en v1): aca no se tocan.
//
// EL SALTO (01/01 v2): el desvio de Sider solo actua cuando el juego PASA por TopMenu/TopMenu. Con el menu principal ya puesto no pasa nunca solo:
// hay que salir de el. menu::TopModeSelect sale con FUN_140ab1f10(ventana, 0, evento) (animacion de salida + FUN_140e45290, que anota el evento en
// la ventana): es lo que hace el juego al elegir una fila y lo que ya usa menumouse.cpp para "Salir del juego" (24_Exit). El json de TopMenuNew
// trae el evento "return" -> TopMenu/TopMenu. La pausa (menu::MatchPause::vf37, dialogo "volver al menu principal" con Si) hace FUN_1404e60a0() y
// FUN_1404e8030(ventana, 0, *(char**)0x143457190 = su evento de salir) -> Match/MatchDiscontinue -> Exhibition/ExhibiFlowEnd -> menu principal.
// El titulo (Agustin: "tambien el estudio deberia ser capaz de saltarse la vista pulse una tecla"): FUN_140a9ac10 al apretar hace FUN_141b58200(1)
// (mando principal = el 0) y FUN_140a99250(ventana); lo mismo que ya hace menumouse.cpp con un clic. El titulo corre entero, no se saltea ningun archivo.
// El saque (Agustin: "si quiero que el estudio no me mande al menu antes del partido si no al partido directo?", "y si no obligar al juego"):
// menu::MatchMenu::vf49 en la fila 2 hace FUN_140e43cb0(ventana, 0x14) (sonido) y 0x140aa7cc0(ventana) (salta a codigo protegido: se LLAMA como lo
// hace el juego, no se lee). Con la ventana lista y la fila 2 habilitada (FUN_140ea7990) se hace lo mismo: ni mando fingido ni ventana adelante.
// Se hace desde el gancho de menumouse.cpp que corre en cada cuadro en que una ventana del juego esta activa y quieta (hilo del juego), UNA vez por pedido.
//
// EL PARTIDO DIRECTO DE VERDAD (01/01 v3). Agustin: "el estudio deberia cargar directo en siertos parametros o opciones del juego, vos arreglate, no se si
// la mejor opcion es simplemente ocultarlo con un menu de carga". Con directo=1 el programa pide tambien ExhibiChangeCompeDesignKind.proceed ->
// MatchMenuSub/MatchMenuEnd: la pantalla previa (menu::MatchMenu) NO se crea. Lo que su constructor (FUN_140aa4980) deja hecho y MatchMenuEnd necesita lo
// hace Preparar(), en el mismo orden y con las mismas funciones del juego, desde un gancho en MatchMenuEnd::vf27 (0x140aeb1f0), que se consulta en
// cada cuadro y devuelve 0 = "todavia no" (vf11 0x140e45880). OJO: sin gestor esa funcion devuelve 1 sin emitir nada (quedaria quieto): por eso, sin
// preparar, no se la deja terminar sola. Despues corre el original: la parte protegida y los ganchos de Sider (estadio, condiciones) son los de siempre.
//   camisetas FUN_14152ebc0 / valores por defecto FUN_140aa8320 / lo pedido (hora, clima, estacion, minutos) / FUN_141556660, FUN_1414c7be0, aj+0x26 /
//   gestor FUN_140c4f910(0,0) con su evento / FUN_140aa8960, FUN_140aa8d50, FUN_140aa8e90 / plan de juego FUN_1408e1890.. / lista de estadios FUN_140aa9100
// Al "menu" que reciben 8320, 8960, 8d50, 8e90 y 9100 solo le leen +0x10c, +0x10d y +0x189: se les pasa un bloque en cero.
// Estadio: 0 = 0xfffd, "el del local", igual que en el menu: asi Stadium Server elige por el equipo local. Un numero = ese, si esta en la base.
// Si algo no se puede preparar hay dos salidas, que el programa deja puestas en el json de MatchMenuEnd (eventos que en un amistoso no se usan):
//   kickoff_MatchTrainingMatchMenu -> Exhibition/ExhibiMatchMenu (sigue por la pantalla previa y el salto "saque")
//   kickoff_LobbyMatchMenu -> Exhibition/ExhibiFlowEnd (vuelve al menu principal: no hay equipos, o uno no tiene camisetas y el juego se cerraria)
// La "ultima configuracion" del amistoso de Agustin (save50+0x130a4..0x1316b) se respalda y se devuelve: un partido del Estudio no se la cambia.
//
// LA PAUSA (01/01 v4, tanda final). Con el mando fingido no siempre salia ("El juego no lee el mando ni con su ventana adelante"): hay que pedirla por
// codigo. match::CommandListener::vf6 (0x140429d80) corre una vez por paso del partido, recorre los 24 puestos (registro de 0xb4 por puesto, comando de
// pausa en +0x50) y, si un puesto en uso trae ese comando, manda 0x1050004 y 0x1050012 (FUN_141e5be80); game_mode::MatchListener::vf2 y
// process::ProcessMatchMain::vf2 hacen el resto ("match_pause"). El gancho pone ese comando en un puesto en uso, corre el original UNA vez y lo devuelve:
// Los permisos los mira quien ESCRIBE la orden (match::pad::ThinkUnitPause::vf17, 0x1408bbe80), no vf6: por eso se comprueban aca los mismos tres
// (se puede pausar ahora MatchInfo+0x2370, Match/MatchIdle activo +0x177c, pausa ya pedida CursorInfo+0x1080). Sin eso, un pedido justo en un gol o en
// el final frenaria el partido sin abrir el menu. El gancho esta puesto solo mientras hay un pedido.
//
// EL DESVIO POR CODIGO (02/01 v5). Agustin: "es como si solo hiciera los pasos que yo hago para ir a un partido normal y no que cargue directamente el partido
// de manera rapida inyectando codigo". Hasta aca las pantallas se cambiaban por archivos que servia Sider, y desde el menu principal fallaba: el juego ya
// tenia leido el TopMenu/TopMenu.json de fabrica y volvia al menu. Ahora lo hace el mod, sin archivos. Cada salida de una pantalla (mensaje 0x1030006 "evento",
// y el 0x1030007) arma una ficha de 0xb0 con el destino que dice el json (FUN_141fb69d0: +0 tipo 1 = evento, +8 "to", +0x28 "go", +0x48 "clear", +0x68 "fadeStart",
// +0x70 "fadeEnd", +0x90 otra copia de "to") y la suma a la pila del flujo con flow::FlowTransition::AddFlow (0x141fb1760). El gancho de AddFlow cambia las
// dos copias del destino, y nada mas: el orden, los fundidos y la limpieza de la pila son los del juego, igual que con el json cambiado (que es lo que ya anduvo).
// NO se usa el salto directo del juego (mensaje 0x1030008, ficha tipo 0): mientras queda en la pila, AddFlow rechaza los eventos ("HasDirectSetData") y la pila
// solo se vacia cuando termina de abrirse una ventana (0x1030004); estas pantallas son procesos sin ventana y el partido quedaria sin su salida.
// El gancho queda puesto desde el primer pedido; sin pedido es una lectura por cambio de pantalla. Con un programa viejo que todavia sirve los json da lo mismo.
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

bool EstudioExeOk(); int EstudioModo(); bool EstudioEnPantalla(const char* nodo); bool EstudioMenuPuesto();   // estudio.cpp
bool MenuMouseListo();                     // menumouse.cpp: sus ganchos estan puestos (de ahi sale el salto)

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
struct Pedido { unsigned local = 0, visita = 0; int mando = -1, lado = 0, imp = -1; double hasta = 0.0; int directo = 0, estadio = 0, hora = -1, clima = -1, estacion = -1, minutos = 0; };
struct Hecho { unsigned local = 0, visita = 0; int modoAntes = -1, cambiado = 0, err = 0, mando = -1, lado = 0; unsigned conectados = 0; };
static std::mutex s_mx;                       // pedido, estado
static Pedido s_p; static Hecho s_h; static int s_est = kNada; static std::string s_motivo;
static std::atomic<bool> s_armed{false};      // lo mira el gancho sin candado
static std::atomic<int> s_impPend{-1};        // importancia a escribir cuando el flujo llegue a ExhibiMatchInit
static std::atomic<bool> s_hkMade{false}, s_hkOn{false}, s_hkBad{false};
static double s_puestoT = -1e9;               // cuando se puso el ultimo partido (s_mx)

enum { kDirNo = 0, kDirEspera, kDirListo, kDirHecho, kDirPrevia, kDirFallo };   // como va el partido sin pantalla previa
static const char* const kDirecto[6] = { "no", "espera", "preparado", "hecho", "previa", "fallo" };
static std::atomic<int> s_dir{kDirNo}, s_dirPaso{0}; static std::atomic<bool> s_dirPide{false};
static std::atomic<double> s_dirT{0.0};
static std::atomic<bool> s_finOn{false}, s_finBad{false};
static std::atomic<int> s_estadioFin{-1};     // el estadio que quedo en los ajustes despues de MatchMenuEnd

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
        // que mandos hay (solo lectura): los conectados y cual es el principal (el primer bit de la mascara, como SideSelect)
        for (unsigned i = 0; i < 8; i++) { unsigned k = i; void** o = ((void** (*)(unsigned*))0x141b57c60ull)(&k); if (o && ((char (*)(void*))(*(void***)o)[3])(o)) h->conectados |= 1u << i; }
        int mp = p->mando;
        if (mp < 0 || mp > 7) { const unsigned pr = ((unsigned (*)())0x141b57b20ull)(); mp = 0; for (int i = 0; i < 8; i++) if (pr >> i & 1) { mp = i; break; } }
        // un lado para un mando que no esta deja el partido en "conecta el mando": se usa el primero conectado y, si no hay ninguno, CPU contra CPU
        if (!(h->conectados >> mp & 1)) for (int i = 0; i < 8; i++) if (h->conectados >> i & 1) { mp = i; break; }
        const int quien = (p->lado == 1 || p->lado == 2) && (h->conectados >> mp & 1) ? p->lado : 0;
        h->mando = mp;
        // --- desde aca se escribe ---
        ((void (*)(char*, unsigned))0x14149fe80ull)(modo, 8);                       // 1. modo EXHIBITION
        ((void (*)())0x141036870ull)();                                             // 2. descargador de publicidad (no hace nada si ya existe)
        // 3. un mando con lado (o ninguno: CPU contra CPU) y perfil para todos los conectados: 0 el principal, 1, 2.. los demas; 0x20 = no conectado
        unsigned char perf = 1;
        for (int i = 0; i < 8; i++) {
            const bool es = i == mp, hay = es || (h->conectados >> i & 1) != 0; const int lado = es ? quien : 0;
            M[0x2d + i] = (char)lado;
            ((void (*)(char*, unsigned char, unsigned char))0x1414c3a80ull)(M, (unsigned char)i, es ? 0 : hay ? perf++ : 0x20);
            ((void (*)(char*, unsigned char, char))0x1414c3a90ull)(M, (unsigned char)i, lado || (quien == 0 && hay) ? (char)i : (char)0xff);
        }
        M[0x2c] = quien ? 1 : 0; h->lado = quien;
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
      if (p.directo) { s_dirPaso = 0; s_estadioFin = -1; s_dirT = 0.0;   /* si falla, los 5 s se cuentan desde que el juego llega a MatchMenuEnd */ s_dir = e == 0 ? kDirEspera : kDirFallo; }   // ANTES de s_armed: el hilo de render no puede sacar el otro gancho en el medio
      s_h = h; s_armed = false;
      if (e == 0) { s_est = kPuesto; s_puestoT = Now(); s_motivo = h.cambiado ? "un equipo pedido no existe en la base: se uso otro" : ""; s_impPend = p.imp; }
      if (e != 0) { s_est = kFallo; s_motivo = e == -2 ? "modo online o desconocido: no se toca nada" : e == -3 ? "ya hay un partido cargado" : Motivo(e); } }
    Log("estudio: escena directa %s (paso %d): local %u visita %u, modo antes %d, mando %d lado %d (conectados %02X)%s", e == 0 ? "puesta" : "NO puesta", e, h.local, h.visita, h.modoAntes, h.mando, h.lado, h.conectados, h.cambiado ? ", equipo cambiado" : "");
}
static bool hk_Compe(void* proc) {
    if (s_armed.load(std::memory_order_relaxed)) Aplicar();
    return o_compe(proc);
}

// ---------------------------------------------------------------- EL PARTIDO DIRECTO DE VERDAD (sin la pantalla previa)
static const uintptr_t kFin = 0x140aeb1f0ull;          // menu::MatchMenuEnd::vf27
static const uintptr_t kGestor = 0x143703b98ull;       // menu::MatchMenuResidentTask
typedef bool (*PFN_Fin)(void* win); static PFN_Fin o_fin = nullptr;
struct Firma { uintptr_t a; unsigned char b[8]; };
static const Firma kFirmas[] = {
    { 0x140aeb1f0ull, { 0x40,0x57,0x48,0x83,0xec,0x60,0x48,0xc7 } }, { 0x140c4f910ull, { 0x40,0x57,0x48,0x83,0xec,0x30,0x48,0xc7 } },
    { 0x140aa8320ull, { 0x48,0x89,0x4c,0x24,0x08,0x55,0x56,0x57 } }, { 0x140aa9100ull, { 0x48,0x8b,0xc4,0x55,0x41,0x54,0x41,0x55 } },
    { 0x14152ebc0ull, { 0x89,0x54,0x24,0x10,0x89,0x4c,0x24,0x08 } }, { 0x140aa8960ull, { 0x40,0x57,0x48,0x83,0xec,0x50,0x48,0x89 } },
    { 0x140aa8d50ull, { 0x41,0x55,0x48,0x83,0xec,0x40,0x0f,0xb6 } }, { 0x140aa8e90ull, { 0x48,0x8b,0xc4,0x57,0x41,0x56,0x41,0x57 } },
    { 0x1408e1890ull, { 0x48,0x83,0xec,0x38,0x48,0xc7,0x44,0x24 } }, { 0x1408e4530ull, { 0x48,0x8b,0xc4,0x55,0x41,0x54,0x41,0x55 } },
    { 0x1408e5040ull, { 0x40,0x55,0x48,0x81,0xec,0xf0,0x00,0x00 } }, { 0x1408e2b60ull, { 0x48,0x83,0xec,0x28,0x48,0x83,0x3d,0x74 } },
    { 0x141556660ull, { 0x48,0x89,0x4c,0x24,0x08,0x55,0x53,0x56 } }, { 0x140e40430ull, { 0x48,0x89,0x5c,0x24,0x08,0x48,0x89,0x74 } },
    { 0x1404023c0ull, { 0x48,0x89,0x5c,0x24,0x08,0x48,0x89,0x74 } }, { 0x141520660ull, { 0x48,0x89,0x5c,0x24,0x10,0x57,0x48,0x83 } },
    { 0x1414c0f60ull, { 0x8b,0x81,0x68,0xab,0x83,0x01,0x44,0x0f } }, { 0x1414c7be0ull, { 0x48,0x63,0xc2,0x44,0x89,0x44,0x81,0x50 } },
    { 0x1414a4f10ull, { 0x8b,0x81,0xf0,0x00,0x00,0x00,0x33,0xc9 } } };
static unsigned char s_ultima[0xc8]; static char* s_ultimaDe = nullptr;   // save50+0x130a4..0x1316b: solo hilo del juego

// algun uniforme de jugador Y uno de arquero del tipo que va a buscar el juego (FUN_141530e00): sin eso el vector sale vacio y el juego se cierra
static bool ConCamiseta(char* base, unsigned id) {
    unsigned k = id; const unsigned tipo = ((unsigned (*)(unsigned*))0x141520660ull)(&k) & 0xff;
    char* r = ((char* (*)(char*, unsigned))0x1414c2570ull)(base, id); if (!r) return false;
    bool jug = false, arq = false;
    for (int i = 0; i < 10; i++) { const unsigned char* u = (const unsigned char*)r + 0x5d8 + i * 8; if ((unsigned)(u[0] & 0xf) != tipo || (u[0] >> 4) > 8) continue; if (u[1] & 1) arq = true; else jug = true; }
    return jug && arq;
}
// vf4 solo lo ENCOLA: el juego lo destruye al final del cuadro y recien ahi pone la global en 0. Se la pone en 0 ya: si no, en este mismo cuadro
// MatchMenuEnd correria entero con un gestor a medio armar (lista de estadios vacia = cierre). El destructor la vuelve a poner en 0 sin problema
static void BorrarGestor() { __try { void* g = *(void**)kGestor; if (g) { ((void (*)(void*))(*(void***)g)[4])(g); *(void**)kGestor = nullptr; } } __except (EXCEPTION_EXECUTE_HANDLER) {} }
// Hilo del juego, una vez por partido. 0 = listo; 1..19 = no se pudo (seguir por la pantalla previa); 20 en adelante = tampoco se puede por ahi
static int Preparar(const Pedido* p) {
    int paso = 1;
    __try {
        char* G = *(char**)kGuardado; char* base = G ? *(char**)(G + 0x48) : nullptr; char* s50 = G ? *(char**)(G + 0x50) : nullptr; char* modo = *(char**)kModo;
        if (!base || !s50 || !modo) return 2;
        char* aj = s50 + 0x35960;
        if (*(int*)(modo + 0xf0) != 8 || ((int (*)(void*))0x1414a4f10ull)(modo) != 6) return 3;
        if (*(void**)kGestor) return 4;
        const unsigned eq[2] = { *(unsigned*)(aj + 0x138), *(unsigned*)(aj + 0x138 + 0x690) }, ninguno = *(unsigned*)kNinguno & 0xffffc000u;
        for (int l = 0; l < 2; l++) { if ((eq[l] & 0xffffc000u) == ninguno) return 20; if (!ConCamiseta(base, eq[l])) return 21 + l; }
        unsigned est = p->estadio > 0 ? (unsigned)p->estadio : 0xfffdu;
        if (est != 0xfffdu && !((void* (*)(char*, unsigned short))0x1414c0f60ull)(base, (unsigned short)est)) return 5;
        // --- desde aca se escribe, en el orden del constructor de MatchMenu ---
        paso = 6; memcpy(s_ultima, s50 + 0x130a4, sizeof s_ultima); s_ultimaDe = s50;
        alignas(16) char menu[0x1a8]; memset(menu, 0, sizeof menu); menu[0x189] = *(int*)(G + 0x38) == 1;
        unsigned* lista[3] = { &est, &est + 1, &est + 1 };                                   // vector<u32> de un solo estadio: nadie lo agranda
        paso = 7; if (*(void**)0x143701ce0ull) ((void (*)())0x1408e2b60ull)();               // el plan de juego del partido anterior
        s50[0x3fccd] = 0;                                                                    // como queda al salir de la pantalla previa
        paso = 8; ((void (*)(unsigned char, unsigned char))0x140c4f910ull)(0, 0); char* g = *(char**)kGestor; if (!g) return 8;
        ((void* (*)(void*, const char*, size_t))0x1404023c0ull)(g + 0x80, "return_ExhibiMatchMenu", 22);
        ((void* (*)(void*, const char*, size_t))0x1404023c0ull)(g + 0xa0, "kickoff_ExhibiMatchMenu", 23);
        paso = 9; memset(aj + 0x9488, 0, 12 * 4); ((void (*)(unsigned, unsigned, int))0x14152ebc0ull)(eq[0], eq[1], 0);
        paso = 10; ((void (*)(void*, void*))0x140aa8320ull)(menu, lista);
        if (p->hora >= 0) *(int*)(aj + 0x38) = p->hora; if (p->clima >= 0) { *(int*)(aj + 0x3c) = p->clima; *(int*)(aj + 0x40) = p->clima ? 2 : 0; }
        if (p->estacion >= 0) *(int*)(aj + 0x44) = p->estacion; if (p->minutos > 0) *(unsigned char*)(aj + 0x1c) = (unsigned char)p->minutos;
        paso = 11; int n = 0xffff; ((void (*)(int*))0x141556660ull)(&n);
        ((void (*)(char*, int, int))0x1414c7be0ull)(aj, 0, -1); ((void (*)(char*, int, int))0x1414c7be0ull)(aj, 1, -1); aj[0x26] = 1;
        paso = 12; ((void (*)(void*))0x140aa8960ull)(menu); ((void (*)(void*))0x140aa8d50ull)(menu); ((void (*)(void*))0x140aa8e90ull)(menu);
        paso = 13; ((void (*)())0x1408e1890ull)(); char* plan = *(char**)0x143701ce0ull;
        if (plan) { *(int*)(plan + 8) = 2; plan[0xc] = 0; ((void (*)(void*))0x1408e4530ull)(plan); ((void (*)(void*))0x1408e5040ull)(plan); }
        paso = 14; ((void (*)(void*, void*))0x140aa9100ull)(menu, lista);
        char *ini = *(char**)(g + 0xe0), *fin = *(char**)(g + 0xe8);                         // lo unico que cierra el juego mas adelante: una lista vacia
        if (!ini || fin <= ini || *(unsigned*)(g + 0xfc) >= (size_t)(fin - ini) / 0x30) { BorrarGestor(); return 15; }
        return 0;
    } __except (EXCEPTION_EXECUTE_HANDLER) { BorrarGestor(); return paso == 9 ? 23 : paso; }
}
static void DevolverUltima() {
    char* de = s_ultimaDe; s_ultimaDe = nullptr; if (!de) return;
    __try { char* G = *(char**)kGuardado; if (G && *(char**)(G + 0x50) == de) memcpy(de + 0x130a4, s_ultima, sizeof s_ultima); } __except (EXCEPTION_EXECUTE_HANDLER) {}
}
// ---- el desvio por codigo (ver arriba). Hilo del juego
static const uintptr_t kSuma = 0x141fb1760ull, kFlujoDe = 0x143806e10ull;   // flow::FlowTransition::AddFlow; flow::FlowListener (el flujo esta en +0x28)
static const unsigned char kSumaSig[24] = { 0x40,0x55,0x56,0x57,0x41,0x56,0x41,0x57,0x48,0x83,0xec,0x70,0x48,0xc7,0x44,0x24,0x38,0xfe,0xff,0xff,0xff,0x48,0x89,0x9c };
typedef void (*PFN_Suma)(char* flujo, char* ficha); static PFN_Suma o_suma = nullptr;
static std::atomic<bool> s_sumaOn{false}, s_sumaBad{false};
enum { kIrNada = 0, kIrPrevia, kIrMenu }; static std::atomic<int> s_ir{kIrNada};   // por donde sale MatchMenuEnd cuando no hay partido para cargar
static bool Nombre(const char* s, char (&b)[64]) {   // un std::string del juego
    unsigned long long n = 0, c = 0; const char* p = s; b[0] = 0;
    if (!Leer(s + 0x10, &n, 8) || !Leer(s + 0x18, &c, 8) || n >= sizeof b || c < n || (c > 15 && !Leer(s, &p, 8)) || !p || !Leer(p, b, (size_t)n)) { b[0] = 0; return false; }
    b[n] = 0; return true;
}
static const char* Destino(const char* de) {   // null = el de fabrica
    const int d = s_dir.load();
    if (s_armed.load() && s_hkOn.load()) {   // solo con el pedido armado Y el gancho que pone los equipos: nunca se llega sin equipos
        if (strcmp(de, "TopMenu/TopMenu") == 0) return "Exhibition/ExhibiFlowInit";
        if (strcmp(de, "Exhibition/ExhibiFlowInit") == 0) return "Exhibition/ExhibiChangeCompeDesignKind";
    }
    if (strcmp(de, "Exhibition/ExhibiChangeCompeDesignKind") == 0 && (d == kDirEspera || d == kDirFallo)) return "MatchMenuSub/MatchMenuEnd";   // s_dir lo acaba de poner Aplicar
    if (strcmp(de, "MatchMenuSub/MatchMenuEnd") == 0) { const int q = s_ir.exchange(kIrNada); return q == kIrPrevia ? "Exhibition/ExhibiMatchMenu" : q == kIrMenu ? "Exhibition/ExhibiFlowEnd" : nullptr; }
    return nullptr;
}
static bool Cambiar(char* ficha, const char* a) {
    __try { const size_t n = strlen(a); ((void* (*)(void*, const char*, size_t))0x1404023c0ull)(ficha + 8, a, n); ((void* (*)(void*, const char*, size_t))0x1404023c0ull)(ficha + 0x90, a, n); return true; }
    __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
static void hk_Suma(char* flujo, char* ficha) {
    if (s_armed.load(std::memory_order_relaxed) || s_dir.load(std::memory_order_relaxed) != kDirNo || s_ir.load(std::memory_order_relaxed) != kIrNada) {
        char* l = nullptr; int tipo = -1; char de[64], era[64];
        if (Leer((const void*)kFlujoDe, &l, 8) && l && l + 0x28 == flujo && Leer(ficha, &tipo, 4) && tipo == 1 && Nombre(flujo + 0x38, de) && Nombre(ficha + 8, era) && !EstudioOnline()) {
            const char* a = Destino(de);
            if (a && strcmp(a, era) != 0) Log("estudio: desvio por codigo %s: de %s a %s (de fabrica %s)", Cambiar(ficha, a) ? "hecho" : "NO hecho", de, a, era[0] ? era : "nada");
        }
    }
    o_suma(flujo, ficha);
}
static bool IrPor(void* win, const char* evento, int ir) {   // sin gestor el original no emite: hace su parte de la ventana y devuelve 1; el evento lo pone esto
    s_ir = ir; const bool r = o_fin(win); ((void (*)(void*, unsigned char, const char*))0x140e40430ull)(win, 0, evento); return r;
}
static bool hk_Fin(void* win) {
    int d = s_dir.load(); void* g = nullptr;
    if (!Leer((const void*)kGestor, &g, 8) || EstudioOnline()) return o_fin(win);
    if (g && d != kDirListo) { if (d == kDirEspera || d == kDirFallo) { s_dir = kDirNo; Log("estudio: MatchMenuEnd con la pantalla previa ya pasada (gestor puesto): como de fabrica"); } return o_fin(win); }   // se llego por el camino de siempre (la pantalla previa crea el gestor): como de fabrica
    // sin gestor y sin un partido para preparar (pedido soltado o vencido, un flujo cambiado que quedo servido): el original devolveria "listo" sin
    // mandar al juego a ningun lado y quedaria quieto para siempre. Se trata como un partido cancelado: esperar y volver al menu
    if (!g && d != kDirEspera && d != kDirFallo) { s_dirT = Now(); s_dir = d = kDirFallo; }
    if (d == kDirEspera) {
        Pedido p; { std::lock_guard<std::mutex> lk(s_mx); p = s_p; }
        const int e = EstudioModo() < 0 ? 24 : Preparar(&p);
        s_dirPaso = e; s_dirT = Now();
        Log("estudio: partido sin pantalla previa %s (paso %d): estadio pedido %d, hora %d, clima %d, estacion %d, minutos %d", e == 0 ? "preparado" : "NO preparado", e, p.estadio, p.hora, p.clima, p.estacion, p.minutos);
        if (e == 0) s_dir = d = kDirListo;
        else {
            DevolverUltima();
            if (e < 20) { s_dir = kDirPrevia; return IrPor(win, "kickoff_MatchTrainingMatchMenu", kIrPrevia); }
            s_dir = d = kDirFallo; std::lock_guard<std::mutex> lk(s_mx); s_est = kFallo;
            s_motivo = e == 20 ? "los ajustes quedaron sin equipos" : e == 21 || e == 22 ? "ese equipo no tiene uniformes cargados (el juego se cerraria)" : e == 23 ? "el juego no pudo elegir las camisetas" : "modo online o desconocido: no se toca nada";
        }
    }
    // no se puede jugar este partido: se espera a que el programa saque el cambio de flujo (si no, el menu volveria a entrar solo) y se vuelve al menu
    if (d == kDirFallo && s_dirT.load() <= 0.0) s_dirT = Now();
    if (d == kDirFallo) { if (Now() - s_dirT.load() < 5.0) return false; s_dir = kDirNo; Log("estudio: partido directo cancelado, vuelta al menu principal"); return IrPor(win, "kickoff_LobbyMatchMenu", kIrMenu); }
    const bool r = o_fin(win);   // false = el descargador de publicidad esta ocupado: se repite en el cuadro que viene
    if (r) {
        DevolverUltima(); int a = -1, b = -1; unsigned short u = 0xffff; char* G = nullptr; char* s50 = nullptr;
        if (Leer((const void*)kGuardado, &G, 8) && G && Leer(G + 0x50, &s50, 8) && s50) { if (Leer(s50 + 0x35960 + 0x34, &u, 2)) a = u; Leer(s50 + 0x35960 + 0x70, &b, 4); }
        s_estadioFin = a; s_dir = kDirHecho;
        Log("estudio: partido directo en marcha: estadio %d (entorno %d)", a, b);
    }
    return r;
}
static bool FirmasBien() { unsigned char b[8]; for (const Firma& f : kFirmas) if (!Leer((const void*)f.a, b, 8) || memcmp(b, f.b, 8) != 0) { Log("estudio: 0x%llx no es la funcion que se leyo", (unsigned long long)f.a); return false; } return true; }

// ---------------------------------------------------------------- EL SALTO
static const uintptr_t kMenuVt = 0x142676ea8ull, kMenuSale = 0x140ab1f10ull;                       // menu::TopModeSelect
static const uintptr_t kPausaVt = 0x1425bcdb8ull, kPausaSale = 0x1404e8030ull, kPausaAntes = 0x1404e60a0ull, kPausaEvento = 0x143457190ull;   // menu::MatchPause
static const unsigned char kMenuSaleSig[28] = { 0x48,0x89,0x5c,0x24,0x08,0x48,0x89,0x74,0x24,0x10,0x57,0x48,0x83,0xec,0x20,0x48,0x8b,0xd9,0x49,0x8b,0xf8,0x48,0x8b,0x89,0xe0,0x00,0x00,0x00 };
static const unsigned char kPausaSaleSig[28] = { 0x48,0x89,0x5c,0x24,0x08,0x48,0x89,0x74,0x24,0x10,0x57,0x48,0x83,0xec,0x20,0x48,0x8b,0xd9,0x49,0x8b,0xf8,0x48,0x8b,0x89,0x20,0x01,0x00,0x00 };
static const unsigned char kPausaAntesSig[17] = { 0x48,0x83,0xec,0x28,0xe8,0xd7,0x9c,0xfb,0x00,0x48,0x8b,0xc8,0xe8,0x5f,0xee,0xfb,0x00 };
static const uintptr_t kPreviaVt = 0x142674ac8ull, kPreviaFila = 0x140ea7990ull, kPreviaSonido = 0x140e43cb0ull, kPreviaSaque = 0x140aa7cc0ull;   // menu::MatchMenu
static const unsigned char kPreviaFilaSig[14] = { 0x48,0x83,0xec,0x28,0x48,0x8b,0x81,0xb0,0x00,0x00,0x00,0x45,0x33,0xc9 }, kPreviaSaqueSig[5] = { 0xe9,0xeb,0xf7,0x78,0x03 };
static const uintptr_t kTituloVt = 0x142671970ull, kTituloMando = 0x141b58200ull, kTituloSale = 0x140a99250ull;   // menu del titulo (los mismos de menumouse.cpp)
static const unsigned char kTituloMandoSig[14] = { 0x8b,0xd1,0x48,0x8b,0x0d,0x8f,0x6c,0xca,0x01,0x48,0x85,0xc9,0x74,0x07 }, kTituloSaleSig[14] = { 0x40,0x53,0x48,0x83,0xec,0x20,0xba,0x13,0x00,0x00,0x00,0x48,0x8b,0xd9 };
enum { kSinSalto = 0, kAlPartido, kAlMenu, kAlSaque, kTitulo };
static uintptr_t Clase(int k) { return k == kAlPartido ? kMenuVt : k == kAlSaque ? kPreviaVt : k == kTitulo ? kTituloVt : kPausaVt; }
static const char* const kSalto[4] = { "nada", "pedido", "hecho", "no" };
static std::atomic<int> s_salto{kSinSalto}, s_saltoEst{0};   // lo consume el hilo del juego; s_saltoEst: indice de kSalto
static bool Igual(uintptr_t a, const unsigned char* sig, size_t n) { unsigned char b[32]; return n <= sizeof b && Leer((const void*)a, b, n) && memcmp(b, sig, n) == 0; }

// ---------------------------------------------------------------- LA PAUSA
static const uintptr_t kOrden = 0x140429d80ull;   // match::CommandListener::vf6
static const unsigned char kOrdenSig[25] = { 0x4c,0x8b,0xdc,0x49,0x89,0x5b,0x18,0x55,0x56,0x57,0x41,0x54,0x41,0x55,0x41,0x56,0x41,0x57,0x48,0x81,0xec,0x70,0x01,0x00,0x00 };
static const Firma kOrdenUsa[] = {
    { 0x14042b010ull, { 0x40,0x57,0x48,0x83,0xec,0x20,0x80,0x79 } }, { 0x14042af30ull, { 0x40,0x57,0x48,0x83,0xec,0x20,0x80,0x79 } },
    { 0x140a56630ull, { 0x8b,0x41,0x18,0x85,0xc0,0x79,0x03,0x32 } }, { 0x140a561d0ull, { 0x83,0x79,0x20,0x15,0x76,0x2d,0x80,0x79 } } };
typedef void (*PFN_Orden)(char* L, void* ctx); static PFN_Orden o_orden = nullptr;
static std::atomic<int> s_pausa{0};   // 0 nada, 1 pedida, 2 hecha
static std::atomic<bool> s_ordMade{false}, s_ordOn{false}, s_ordBad{false};
static char* PuestoPausa(char* L) {   // el registro de ordenes del puesto que va a pedir la pausa. null = en este paso no se puede
    __try {
        void* rep = *(void**)0x1434b0d50ull; void* red = *(void**)0x1434b0d40ull; if (!rep || !red) return nullptr;
        if (((char (*)(void*))(*(void***)rep)[1])(rep) || ((char (*)(void*))(*(void***)red)[0x88 / 8])(red)) return nullptr;   // las dos condiciones del original
        char* ord = ((char* (*)(void*))0x14042b010ull)(L + 0x330); char* pue = ((char* (*)(void*))0x14042af30ull)(L + 0x240);   // las mismas dos lecturas con las que empieza el original
        if (!ord || !pue) return nullptr;
        char* reg = *(char**)0x143702208ull; char* mi = reg ? *(char**)(reg + 0x270) : nullptr; char* ci = reg ? *(char**)(reg + 0x180) : nullptr;
        if (!mi || !ci || !mi[0x2370] || !mi[0x177c] || ci[0x1080]) return nullptr;   // lo que mira el juego al apretar START
        for (int v = 0; v < 2; v++) for (int i = 0; i < 24; i++) {   // primero los puestos con un mando de verdad
            char* x = pue + i * 0x74; const bool mando = ((char (*)(void*))0x140a56630ull)(x) != 0;
            if (v == 0 ? mando : ((char (*)(void*))0x140a561d0ull)(x) != 0 || x[6] != 0) return ord + i * 0xb4;
        }
        return nullptr;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return nullptr; }
}
static void hk_Orden(char* L, void* ctx) {
    if (s_pausa.load(std::memory_order_relaxed) != 1 || !L || EstudioOnline() || EstudioModo() != 8) { o_orden(L, ctx); return; }
    char* r = PuestoPausa(L); int q = 1;
    if (!r || !s_pausa.compare_exchange_strong(q, 2)) { o_orden(L, ctx); return; }
    const char antes = r[0x50]; r[0x50] = 1; o_orden(L, ctx); r[0x50] = antes;
    Log("estudio: pausa pedida por codigo");
}
static std::string Pausar() {   // hilo del panel
    if (EstudioModo() != 8) return "este partido no es un amistoso: no se pausa";
    if (g_simTick.load() < 0) return "no hay un partido corriendo";
    if (!EstudioEnPantalla("Match/MatchIdle")) return "el juego no esta en medio de un partido";
    if (s_ordBad.load()) return "no se pudo poner el gancho de la pausa (ver PES21FX.log)";
    s_pausa = 1;
    for (int i = 0; i < 300 && s_pausa.load() == 1 && !s_ordBad.load(); i++) Sleep(10);   // a 143 ms por cuadro son unos 20 pasos del partido
    int q = 1; if (s_pausa.compare_exchange_strong(q, 0)) return "el partido no tomo la pausa (una repeticion, una cinematica o el juego quieto)";
    s_pausa = 0;
    for (int i = 0; i < 250; i++) { if (EstudioEnPantalla("Match/MatchPause")) return ""; Sleep(10); }   // pedida no es puesta: se contesta bien solo con el menu a la vista
    return "la pausa se pidio pero el menu no aparecio";
}

// menumouse.cpp, hilo del juego, en cada cuadro de cada ventana activa. Sin pedido es una sola lectura. true = la ventana ya se va: no tocarla mas
bool EstudioEscenaVentana(void* win) {
    const int que = s_salto.load(std::memory_order_relaxed);
    if (que == kSinSalto || !win) return false;
    uintptr_t vt = 0; unsigned char* in = nullptr; unsigned char fl = 0;
    if (!Leer(win, &vt, 8) || vt != Clase(que) || !Leer((char*)win + 0x88, &in, 8) || !in || !Leer(in + 9, &fl, 1) || (fl & 3) != 3) return false;
    if (que == kAlPartido) { int nivel = -1; if (!Leer((char*)win + 0x98, &nivel, 4) || nivel != 0) return false; }                 // un submenu abierto: esperar
    else if (que == kTitulo) { unsigned yendo = 1; unsigned char listo = 0; if (!Leer((char*)win + 0x9c, &yendo, 4) || yendo == 1 || !Leer((char*)win + 0xd8, &listo, 1) || !listo) return false; }   // como el clic de menumouse.cpp
    else if (que == kAlSaque) {   // +0x109 / +0x10a: lista o yendose / accion pendiente; +0x10d: en linea; +0x160: cartel de volver
        unsigned char e[5] = { 1, 1, 1, 1, 1 }; void* cartel = nullptr;
        if (!Leer((char*)win + 0x109, e, sizeof e) || e[0] || e[1] || e[4] || !Leer((char*)win + 0x160, &cartel, 8) || cartel) return false;
        if (((char (*)(void*, int))kPreviaFila)(win, 2) == 0) return false;   // "Saque inicial" todavia no se puede elegir
    } else { void* cartel = nullptr; if (!Leer((char*)win + 0x1e8, &cartel, 8) || cartel) return false; }                            // un cartel encima de la pausa: esperar
    const char* ev = "return"; if (que == kAlMenu && (!Leer((const void*)kPausaEvento, &ev, 8) || !ev)) return false;
    int q = que; if (!s_salto.compare_exchange_strong(q, kSinSalto)) return false;   // lo sacaron recien
    bool va = !EstudioOnline() && (que != kAlMenu || EstudioModo() == 8);   // salir: solo de un amistoso (en una liga o copa seria abandonar el partido)
    if (va && que == kAlPartido) { std::lock_guard<std::mutex> lk(s_mx); va = s_est == kArmado && s_hkOn.load() && Now() < s_p.hasta; }   // nunca sin el pedido armado
    if (va && que == kAlSaque) { std::lock_guard<std::mutex> lk(s_mx); va = s_est == kPuesto; }   // solo el partido que puso el mod
    if (!va) { s_saltoEst = 3; return false; }
    if (que == kAlPartido) ((void (*)(void*, unsigned char, const char*))kMenuSale)(win, 0, ev);
    else if (que == kTitulo) { ev = "proceed"; ((void (*)(int))kTituloMando)(1); ((void (*)(void*))kTituloSale)(win); }
    else if (que == kAlSaque) { ev = "saque"; ((void (*)(void*, int))kPreviaSonido)(win, 0x14); ((void (*)(void*))kPreviaSaque)(win); }
    else { ((void (*)())kPausaAntes)(); ((void (*)(void*, unsigned char, const char*))kPausaSale)(win, 0, ev); }
    s_saltoEst = 2;
    Log("estudio: salto %s (evento %s)", que == kAlPartido ? "del menu principal hacia el partido armado" : que == kTitulo ? "del titulo" : que == kAlSaque ? "de la pantalla previa al partido" : "de la pausa al menu principal", ev);
    return true;
}
// hilo del panel: pide el salto y espera (hasta 1.5 s) a que la ventana lo tome. "" = hecho
std::string EstudioEscenaSaltar(const std::string& que) {
    const bool pausa = que == "pausa";
    const int k = que == "menu" ? kAlPartido : que == "saque" ? kAlSaque : que == "titulo" ? kTitulo : que == "salir" ? kAlMenu : kSinSalto;
    if (k == kSinSalto && !pausa) return "salto = titulo, menu, saque, pausa o salir";
    if (!EstudioExeOk()) return "este exe no es el 1.07.02 que se leyo";
    if (EstudioModo() < 0) return "no se sabe en que modo esta el juego";
    if (EstudioOnline()) return "en los modos online no se toca nada";
    if (pausa) return Pausar();
    if (k == kAlMenu && EstudioModo() != 8) return "este partido no es un amistoso: no se abandona";
    if (!MenuMouseListo()) return "los ganchos de los menus no estan puestos (ver PES21FX.log, \"mouse en menus\")";
    if (k == kAlPartido ? !Igual(kMenuSale, kMenuSaleSig, sizeof kMenuSaleSig) : k == kAlSaque ? !Igual(kPreviaFila, kPreviaFilaSig, sizeof kPreviaFilaSig) || !Igual(kPreviaSaque, kPreviaSaqueSig, sizeof kPreviaSaqueSig)
        : k == kTitulo ? !Igual(kTituloMando, kTituloMandoSig, sizeof kTituloMandoSig) || !Igual(kTituloSale, kTituloSaleSig, sizeof kTituloSaleSig)
        : !Igual(kPausaSale, kPausaSaleSig, sizeof kPausaSaleSig) || !Igual(kPausaAntes, kPausaAntesSig, sizeof kPausaAntesSig)) return "la funcion del menu no es la que se leyo";
    if (!EstudioEnPantalla(k == kAlPartido ? "TopMenu/TopMenuNew" : k == kAlSaque ? "Exhibition/ExhibiMatchMenu" : k == kTitulo ? "Intro/MenuTitle" : "Match/MatchPause"))
        return k == kAlPartido ? "no esta puesto el menu principal" : k == kAlSaque ? "no esta puesta la pantalla previa al partido" : k == kTitulo ? "no esta puesto el titulo" : "no esta puesto el menu de pausa de un partido";
    if (k == kAlPartido || k == kAlSaque) {
        if (g_simTick.load() >= 0) return "ya hay un partido cargado";
        std::lock_guard<std::mutex> lk(s_mx);
        if (k == kAlPartido ? s_est != kArmado || !s_hkOn.load() || s_p.hasta - Now() < 30.0 : s_est != kPuesto) return k == kAlPartido ? "primero hay que armar el partido" : "este partido no lo puso el Estudio";
    }
    s_saltoEst = 1; s_salto = k;
    for (int i = 0; i < 150 && s_saltoEst.load() == 1; i++) Sleep(10);
    int q = k;
    if (s_salto.compare_exchange_strong(q, kSinSalto)) { s_saltoEst = 3; return "el menu no tomo el pedido (un cartel o un submenu encima?)"; }
    for (int i = 0; i < 20 && s_saltoEst.load() == 1; i++) Sleep(10);   // lo tomo justo al final: esperar el resultado
    return s_saltoEst.load() == 2 ? "" : "el pedido del partido se solto antes del salto";
}

// estudio.cpp avisa (hilo del juego) cada vez que cambia el nombre de la pantalla
void EstudioEscenaNodo(const char* nodo) {
    if (!nodo) return;
    if (s_dir.load(std::memory_order_relaxed) != kDirNo && (strcmp(nodo, "TopMenu/TopMenuNew") == 0 || strcmp(nodo, "Intro/MenuTitle") == 0)) s_dir = kDirNo;   // (solo corre si el panel pregunto hace poco: EstudioEscenaArmar lo vuelve a mirar)
    const int imp = s_impPend.load(std::memory_order_relaxed);
    if (imp < 0) return;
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
    const bool ord = s_pausa.load(std::memory_order_relaxed) == 1;   // el de la pausa: solo mientras hay un pedido
    if (ord && !s_ordMade.load() && !s_ordBad.load()) {
        bool bien = g_cfg.motorPatch && EstudioExeOk() && Igual(kOrden, kOrdenSig, sizeof kOrdenSig); for (const Firma& f : kOrdenUsa) bien = bien && Igual(f.a, f.b, sizeof f.b);
        if (bien && MH_CreateHook((void*)kOrden, (void*)&hk_Orden, (void**)&o_orden) == MH_OK) s_ordMade = true; else { s_ordBad = true; Log("estudio: pausa por codigo: no disponible (sin gancho)"); }
    }
    if (s_ordMade.load() && ord != s_ordOn.load()) {
        const MH_STATUS r = ord ? MH_EnableHook((void*)kOrden) : MH_DisableHook((void*)kOrden);
        if (r == MH_OK) s_ordOn = ord; else if (ord) s_ordBad = true;
    }
    // el gancho de MatchMenuEnd se pone con el primer partido directo y QUEDA: con un gestor puesto no hace nada, y sin gestor evita que el juego quede quieto
    if (want && s_dirPide.load() && !s_finOn.load() && !s_finBad.load()) {
        if (!g_cfg.motorPatch || !EstudioExeOk() || !FirmasBien() || MH_CreateHook((void*)kFin, (void*)&hk_Fin, (void**)&o_fin) != MH_OK || MH_EnableHook((void*)kFin) != MH_OK) { s_finBad = true; Log("estudio: partido sin pantalla previa: no disponible (sin gancho)"); }
        else { s_finOn = true; Log("estudio: partido sin pantalla previa: gancho puesto"); }
    }
    if (want && !s_sumaOn.load() && !s_sumaBad.load()) {   // el desvio por codigo: queda puesto
        const unsigned char asigna[8] = { 0x48,0x89,0x5c,0x24,0x08,0x48,0x89,0x74 };   // std::string = (texto, largo)
        if (!g_cfg.motorPatch || !EstudioExeOk() || !Igual(kSuma, kSumaSig, sizeof kSumaSig) || !Igual(0x1404023c0ull, asigna, sizeof asigna) || MH_CreateHook((void*)kSuma, (void*)&hk_Suma, (void**)&o_suma) != MH_OK || MH_EnableHook((void*)kSuma) != MH_OK) { s_sumaBad = true; Log("estudio: desvio por codigo: no disponible (sin gancho); hace falta el cambio de flujo por Sider"); }
        else { s_sumaOn = true; Log("estudio: desvio por codigo: gancho puesto"); }
    }
    if (want) { std::lock_guard<std::mutex> lk(s_mx); if (s_est == kArmado && Now() > s_p.hasta) { s_est = kVencido; s_motivo = "el pedido vencio antes de que el juego llegara"; s_armed = false; } }
}

static std::string Esc(const std::string& s) { std::string o; for (char c : s) { if (c == '"' || c == '\\') o += '\\'; o += (unsigned char)c < 0x20 ? ' ' : c; } return o; }
std::string EstudioEscenaEstado() {
    std::lock_guard<std::mutex> lk(s_mx); char b[720];
    snprintf(b, sizeof b, "{\"ok\":1,\"pausa\":1,\"desvio\":%d,\"estado\":\"%s\",\"pedido\":{\"local\":%u,\"visita\":%u,\"mando\":%d,\"lado\":%d,\"importancia\":%d},\"puesto\":{\"local\":%u,\"visita\":%u,\"cambiado\":%d,\"modo_antes\":%d,\"paso\":%d,\"mando\":%d,\"lado\":%d,\"conectados\":%u},\"salto\":\"%s\",\"quedan\":%.1f,\"gancho\":%d,\"directo\":\"%s\",\"directo_paso\":%d,\"estadio\":%d,\"motivo\":\"",
        s_sumaOn.load() ? 1 : s_sumaBad.load() ? -1 : 0, kEstado[s_est], s_p.local, s_p.visita, s_p.mando, s_p.lado, s_p.imp, s_h.local, s_h.visita, s_h.cambiado, s_h.modoAntes, s_h.err, s_h.mando, s_h.lado, s_h.conectados, kSalto[s_saltoEst.load()],
        s_est == kArmado ? std::max(0.0, s_p.hasta - Now()) : 0.0, s_hkOn.load() ? 1 : 0, kDirecto[s_dir.load()], s_dirPaso.load(), s_estadioFin.load());
    return std::string(b) + Esc(s_motivo) + "\"}";
}
// "" = armado. Hilo del panel: espera (hasta 0.5 s) a que el hilo de render ponga el gancho, para no decir "armado" sin gancho
std::string EstudioEscenaArmar(unsigned local, unsigned visita, int mando, int lado, int imp, double seg, const int* dir) {   // dir: directo, estadio, hora, clima, estacion, minutos
    const int m = EstudioModo();
    if (!g_cfg.motorPatch) return "los parches en memoria estan apagados (motor = 0)";
    if (!EstudioExeOk()) return "este exe no es el 1.07.02 que se leyo";
    if (m < 0) return "no se sabe en que modo esta el juego";
    if (EstudioOnline()) return "en los modos online no se toca nada";
    if (g_simTick.load() >= 0) return "ya hay un partido cargado: salir al menu principal primero";
    if (local == 0 || visita == 0 || local > 0x3ffff || visita > 0x3ffff) return "faltan los equipos (local y visita, por numero)";
    if (local == visita) return "los dos equipos tienen que ser distintos (el mismo de los dos lados puede cerrar la pantalla previa)";
    if (lado < 0 || lado > 2 || mando < -1 || mando > 7) return "mando 0..7 (-1 = el principal) y lado 0 (nadie), 1 (local) o 2 (visita)";
    if (dir[0] && (dir[1] < 0 || dir[1] > 0xfff0 || dir[2] > 1 || dir[3] > 2 || dir[4] > 1 || dir[5] < 0 || dir[5] > 60)) return "estadio (0 = el del local), hora 0..1, clima 0..2, estacion 0..1 o minutos 0..60 fuera de rango";
    if (dir[0] && s_finBad.load()) return "directo: no disponible (ver PES21FX.log)";
    if (s_hkBad.load()) return "no se pudo poner el gancho de la escena (ver PES21FX.log)";
    const bool enMenu = EstudioMenuPuesto();   // antes del candado: puede esperar hasta 0.4 s
    { std::lock_guard<std::mutex> lk(s_mx);
      // un rearme que llega justo despues de que el gancho puso ESTE mismo partido no lo vuelve a armar (el gancho correria de nuevo y daria "ya tenian equipos")
      if (enMenu) { s_dir = kDirNo; s_puestoT = -1e9; }   // ya volvio al menu: lo de antes termino
      const int d = s_dir.load(); const bool igual = s_p.local == local && s_p.visita == visita && s_p.lado == lado && (s_p.directo != 0) == (dir[0] != 0) && (!dir[0] || (s_p.estadio == dir[1] && s_p.hora == dir[2] && s_p.clima == dir[3] && s_p.estacion == dir[4] && s_p.minutos == dir[5]));
      if (s_est == kPuesto && igual && Now() - s_puestoT < 30.0 && (dir[0] ? d == kDirEspera || d == kDirListo || d == kDirHecho : true)) return "";
      if (d == kDirEspera || d == kDirListo || d == kDirFallo) return "el juego todavia esta entrando o saliendo del partido anterior: proba en unos segundos";
      s_p = Pedido{ local, visita, mando, lado, imp < 0 || imp > 4 ? -1 : imp, Now() + std::clamp(seg, 120.0, 600.0), dir[0] ? 1 : 0, dir[1], dir[2], dir[3], dir[4], dir[5] }; s_dir = kDirNo; s_dirPaso = 0; s_estadioFin = -1; s_dirPide = dir[0] != 0; s_h = Hecho(); s_est = kArmado; s_motivo.clear(); s_impPend = -1; s_ir = kIrNada; s_armed = true; }
    for (int i = 0; i < 50 && ((!s_hkOn.load() && !s_hkBad.load()) || (dir[0] && !s_finOn.load() && !s_finBad.load()) || (!s_sumaOn.load() && !s_sumaBad.load())); i++) Sleep(10);
    if (dir[0] && s_hkOn.load() && !s_finOn.load()) { std::lock_guard<std::mutex> lk(s_mx); s_armed = false; s_dirPide = false; s_est = kFallo; s_motivo = "directo: no disponible (ver PES21FX.log)"; return s_motivo; }
    if (!s_hkOn.load()) { std::lock_guard<std::mutex> lk(s_mx); s_armed = false; s_est = kFallo; s_motivo = "el juego no esta dibujando o no se pudo poner el gancho"; return s_motivo; }
    return "";
}
void EstudioEscenaSoltar() { int q = kAlPartido; s_salto.compare_exchange_strong(q, kSinSalto); std::lock_guard<std::mutex> lk(s_mx); s_armed = false; s_impPend = -1; if (s_est == kArmado) { s_est = kNada; s_motivo.clear(); } }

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
