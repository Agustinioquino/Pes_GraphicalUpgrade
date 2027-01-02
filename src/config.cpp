// PES21 FX - configuracion: PES21FX.ini (mismo formato que el pes_mod.ini de 3DMigoto: [Constants] y [Key...])
// y PES21FX_rules.ini (reglas por shader: copiar/pasar recursos entre pasadas, parametros por dibujo, eventos).
#include "core.h"
#include <algorithm>
#include <cmath>
#include <cctype>
#include <fstream>
#include <sstream>
#include <iterator>
// (23/11 8z607v v7d) camara (vista x proyeccion de SceneCB) para esconder a los suplentes que no entran en cuadro; secuencia par = lista
std::atomic<unsigned> g_camSeq{0}; std::atomic<float> g_camPV[16]; std::atomic<double> g_camT{-1.0};
// (23/11 8z607v v7d) relojes del juego para los suplentes (los escribe Present, los lee el hilo del juego)
std::atomic<float> g_clkComp{0.0f}, g_clkPlayer{0.0f}, g_clkCompZ{0.0f}; std::atomic<unsigned> g_clkCompN{0}, g_clkPlayerN{0}; static int g_clkCompF = -1, g_clkPlayerF = -1;

namespace fx {

Config g_cfg;
std::mutex g_cfgMutex;

static std::string Trim(const std::string& s) {
    size_t a = s.find_first_not_of(" \t\r\n"), b = s.find_last_not_of(" \t\r\n");
    return a == std::string::npos ? std::string() : s.substr(a, b - a + 1);
}
static std::string Lower(std::string s) { for (auto& c : s) c = (char)tolower((unsigned char)c); return s; }

static bool ReadLines(const std::wstring& path, std::vector<std::string>& out) {
    std::ifstream f(path, std::ios::binary);
    if (!f) return false;
    std::string l;
    while (std::getline(f, l)) { if (!l.empty() && l.back() == '\r') l.pop_back(); out.push_back(l); }
    return true;
}

// "x37" -> idx 37 comp 0 ; "w" -> idx 0 comp 3
static bool ParseParamName(const std::string& n, int& idx, int& comp) {
    if (n.empty()) return false;
    const char* comps = "xyzw";
    const char* p = strchr(comps, tolower((unsigned char)n[0]));
    if (!p) return false;
    comp = int(p - comps);
    std::string rest = n.substr(1);
    if (rest.empty()) { idx = 0; return true; }
    for (char c : rest) if (!isdigit((unsigned char)c)) return false;
    idx = atoi(rest.c_str());
    return idx >= 0 && idx < kParamCount;
}

static int VkFromName(std::string t) {
    std::string u = t; for (auto& c : u) c = (char)toupper((unsigned char)c);
    if (u.rfind("VK_", 0) == 0) u = u.substr(3);
    if (u.size() == 1 && (isalnum((unsigned char)u[0]))) return u[0];
    if (u[0] == 'F' && u.size() <= 3 && isdigit((unsigned char)u[1])) { int n = atoi(u.c_str() + 1); if (n >= 1 && n <= 24) return VK_F1 + n - 1; }
    if (u.rfind("NUMPAD", 0) == 0 && u.size() == 7) return VK_NUMPAD0 + (u[6] - '0');
    static const std::map<std::string, int> m = {
        {"INSERT", VK_INSERT}, {"DELETE", VK_DELETE}, {"HOME", VK_HOME}, {"END", VK_END}, {"PRIOR", VK_PRIOR},
        {"NEXT", VK_NEXT}, {"SPACE", VK_SPACE}, {"TAB", VK_TAB}, {"RETURN", VK_RETURN}, {"ESCAPE", VK_ESCAPE},
        {"UP", VK_UP}, {"DOWN", VK_DOWN}, {"LEFT", VK_LEFT}, {"RIGHT", VK_RIGHT}, {"OEM_PLUS", VK_OEM_PLUS},
        {"OEM_MINUS", VK_OEM_MINUS}, {"PAUSE", VK_PAUSE}, {"SCROLL", VK_SCROLL}};
    auto it = m.find(u);
    return it == m.end() ? 0 : it->second;
}

static void ParseKey(KeyBind& k, const std::string& v) {
    std::istringstream ss(v); std::string t;
    while (ss >> t) {
        std::string l = Lower(t);
        if (l == "ctrl") k.ctrl = 1; else if (l == "no_ctrl") k.ctrl = 0;
        else if (l == "alt") k.alt = 1; else if (l == "no_alt") k.alt = 0;
        else if (l == "shift") k.shift = 1; else if (l == "no_shift") k.shift = 0;
        else if (l == "no_modifiers") { k.ctrl = k.alt = k.shift = 0; }
        else k.vk = VkFromName(t);
    }
}

static std::vector<float> ParseFloats(const std::string& v) {
    std::vector<float> r; std::string s = v; std::replace(s.begin(), s.end(), ',', ' ');
    std::istringstream ss(s); float f; while (ss >> f) r.push_back(f);
    return r;
}

static std::wstring IniPath() { return g_cfg.baseDir + L"PES21FX.ini"; }

static bool LoadConfigLocked() {
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    Config& c = g_cfg;
    memset(c.base, 0, sizeof(c.base));
    for (auto& a : c.info) for (auto& b : a) b = ParamInfo();
    // (25/10 d) las reglas viejas NO se destruyen: los shaders del juego las apuntan (ShaderEntry::rule / pairRules) y los
    // hilos de dibujo las recorren mientras se relee el ini; hasta que ReloadShaders apunta a las nuevas, un dibujo podia leer
    // una regla liberada (cierre en RunRuleActions al recargar la configuracion con el juego abierto). Mover el mapa conserva
    // los nodos; quedan en un cementerio (pocos KB por recarga).
    { static std::vector<std::map<uint64_t, Rule>> oldRules; static std::vector<std::map<std::pair<uint64_t, uint64_t>, Rule>> oldPair;
      oldRules.push_back(std::move(c.rules)); oldPair.push_back(std::move(c.pairRules)); }
    c.keys.clear(); c.rules.clear(); c.pairRules.clear(); c.vars.clear(); c.groups.clear();
    c.vars["pes_push"] = 0.003f;

    std::vector<std::string> lines;
    if (!ReadLines(IniPath(), lines)) { Log("no existe PES21FX.ini"); return false; }
    std::string section, comment;
    KeyBind* cur = nullptr;
    MenuGroup* grp = nullptr;
    for (auto& raw : lines) {
        std::string l = Trim(raw);
        if (l.empty()) { comment.clear(); continue; }
        if (l[0] == ';') { std::string t = Trim(l.substr(1)); if (cur && cur->label.empty()) cur->label = t; else comment = t; continue; }
        if (l[0] == '[') {
            section = l.substr(1, l.find(']') - 1);
            cur = nullptr; grp = nullptr;
            if (Lower(section).rfind("key", 0) == 0) { c.keys.emplace_back(); cur = &c.keys.back(); cur->name = section; }
            else if (Lower(section).rfind("menu", 0) == 0) { c.groups.emplace_back(); grp = &c.groups.back(); grp->title = section.substr(4); grp->id = section.substr(4); }
            continue;
        }
        size_t eq = l.find('=');
        if (eq == std::string::npos) continue;
        std::string k = Trim(l.substr(0, eq)), v = Trim(l.substr(eq + 1));
        std::string kl = Lower(k);
        if (Lower(section) == "constants") {
            if (kl.rfind("global ", 0) == 0) {   // global $nombre = valor
                std::string n = Trim(k.substr(7)); if (!n.empty() && n[0] == '$') n = n.substr(1);
                c.vars[n] = (float)atof(v.c_str()); continue;
            }
            int idx, comp;
            if (ParseParamName(k, idx, comp)) {
                c.base[idx][comp] = (idx == 344 && comp == 0) ? 0.0f : (float)atof(v.c_str());   // (08/11) la camara libre arranca siempre apagada
                if (const DebugParam* dp = FindDebugParam(idx, comp)) if (DebugIsOn(*dp, c.base[idx][comp])) c.base[idx][comp] = dp->safe;   // (08/11) y el debug tambien
                c.info[idx][comp].defined = true;
                c.info[idx][comp].comment = comment;
            }
            continue;
        }
        if (Lower(section) == "motor") {   // (20/10) parches en memoria del motor (exepatch.cpp)
            if (kl == "motor") c.motorPatch = atoi(v.c_str()) != 0;
            else if (kl == "sol_parche") c.motorSunFix = atoi(v.c_str()) != 0;   // (27/10) el sol en vista con la matriz al reves (exepatch.cpp)
            else if (kl == "sombra_parche") c.motorShadowFix = std::clamp(atoi(v.c_str()), 0, 4);   // (27/10) la matriz del shadow map con la vista al reves
            else if (kl == "sombra_resolucion") c.motorShadowRes = std::clamp(atoi(v.c_str()), 0, 8192);
            else if (kl == "sombra_estadio_sigue_sol") c.motorStadiumShadow = atoi(v.c_str()) != 0;
            else if (kl == "sombra_cascadas") c.motorCascadeScale = std::clamp((float)atof(v.c_str()), 0.0f, 4.0f);
            else if (kl == "pasto_buscar") c.grassScan = atoi(v.c_str()) != 0;
            else if (kl == "pasto_sin_recorte") c.grassNoCull = atoi(v.c_str()) != 0;
            else if (kl == "volcar_debugp") c.grassDumpDebugP = atoi(v.c_str()) != 0;
            continue;
        }
        if (Lower(section) == "pes21fx") {
            if (kl == "menu_key") c.menuKey = VkFromName(v);
            else if (kl == "tutorials") c.tutorials = atoi(v.c_str()) != 0;
            else if (kl == "bloquear_teclado") c.blockKeys = std::clamp(atoi(v.c_str()), 0, 2);
            else if (kl == "bloquear_mando") c.blockPad = std::clamp(atoi(v.c_str()), 0, 1);       // (14/11) el juego no ve el mando con el menu abierto
            else if (kl == "camara_hud") c.camHud = std::clamp(atoi(v.c_str()), 0, 2);              // (14/11) HUD de la camara libre / modo foto
            else if (kl == "camara_mando") c.camPad = std::clamp(atoi(v.c_str()), 0, 1);           // (14/11) el mando mueve la camara libre (modo foto)
            else if (kl == "cursor_tamano") c.cursorScale = std::clamp((float)atof(v.c_str()), 0.75f, 2.0f);   // (15/11 p) tamano del cursor (menu Insert)
            else if (kl == "menu_cursor") { const int cv = std::clamp(atoi(v.c_str()), 0, 3); c.menuCursor = cv == 3 ? 1 : cv; }   // 0 no, 1 dardo + mano, 2 Windows           // (14/11) cursor del menu
            else if (kl == "menu_mando_abrir") c.menuPadOpen = atoi(v.c_str()) != 0;             // (14/11) L3 + R3 abre / cierra el menu
            else if (kl == "repeticion_barra") c.replayBar = atoi(v.c_str()) != 0 ? 1 : 0;      // (14/11 9vcq5h) barra propia de la repeticion
            else if (kl == "repeticion_corte") c.replayCut = atoi(v.c_str()) != 0 ? 1 : 0;      // (14/11 9vcq5h) desenfoque en los cortes
            else if (kl == "camara_nombre") c.camName = atoi(v.c_str()) != 0 ? 1 : 0;           // (15/12 eupfdr) nombre de la camara en la repeticion
            else if (kl == "repeticion_corte_ms") c.replayCutMs = std::clamp(atoi(v.c_str()), 100, 1000);
            else if (kl == "mouse_menus") c.menuMouse = atoi(v.c_str()) != 0 ? 1 : 0;   // (11/11) mouse en los menus nativos del juego
            else if (kl == "mouse_menus_retraso") c.menuMouseDelay = std::clamp(atoi(v.c_str()), 0, 4);
            else if (kl == "mouse_menus_cerca") c.menuMouseNear = std::clamp(atoi(v.c_str()), 0, 2);   // (14/11 ythnmm) 2 = lejos como antes
            else if (kl == "mouse_rueda_opciones") c.menuMouseWheelOpt = atoi(v.c_str()) != 0 ? 1 : 0;   // (14/11 ythnmm)
            else if (kl == "mouse_menus_dibujo") c.menuMouseDrawn = atoi(v.c_str()) != 0 ? 1 : 0;        // (14/11 e)
            else if (kl == "mouse_elegir_equipo") c.menuMouseTeamSel = atoi(v.c_str()) != 0 ? 1 : 0;
            else if (kl == "mouse_oculta_botones") c.menuMouseHideGuide = atoi(v.c_str()) != 0 ? 1 : 0;
            else if (kl == "mouse_mando_reinicia") c.menuMousePadReset = atoi(v.c_str()) != 0 ? 1 : 0;   // (14/11 g)
            else if (kl == "mouse_puntero_propio") c.menuMouseOwnPtr = atoi(v.c_str()) != 0 ? 1 : 0;   // (15/11)
            else if (kl == "mouse_camara_editar") c.menuViewCam = atoi(v.c_str()) != 0 ? 1 : 0;   // (15/11)
            else if (kl == "mouse_boton_salir") c.menuExitBtn = atoi(v.c_str()) != 0 ? 1 : 0;   // (15/11)
            else if (kl == "ayuda_mouse") c.mouseHint = atoi(v.c_str()) != 0 ? 1 : 0;   // (14/11 d) botones del mouse abajo a la derecha
            else if (kl == "camara_share") c.camShareHold = atoi(v.c_str()) != 0 ? 1 : 0;   // (14/11 j)
            else if (kl == "camara_sin_dof") c.camNoDof = atoi(v.c_str()) != 0 ? 1 : 0;   // (14/11 h)
            else if (kl == "camara_sin_desenfoque_mov") c.camNoMblur = atoi(v.c_str()) != 0 ? 1 : 0;   // (15/11)
            else if (kl == "camara_vertical") c.camVert = std::clamp((float)atof(v.c_str()), 0.1f, 5.0f);   // (15/11)
            else if (kl == "repeticion_lenta") c.replaySlow = atoi(v.c_str()) != 0 ? 1 : 0;   // (14/11 g)
            else if (kl == "tecla_cursor") c.cursorKey = (v == "0" || v.empty()) ? 0 : VkFromName(v);   // (14/11 c) F1 de fabrica
            else if (kl == "tecla_original") c.origKey = (v == "0" || v.empty()) ? 0 : VkFromName(v);   // (26/12 tc7k1c)
            else if (kl == "tecla_mouse_menus") c.menuMouseKey = (v == "0" || v.empty()) ? 0 : VkFromName(v);
            else if (kl == "ultima_tecla") c.keyHud = std::clamp(atoi(v.c_str()), 0, 4);   // (11/11) cuadrito con la ultima tecla apretada
            else if (kl == "motor_pagina") c.motorPage = atoi(v.c_str()) != 0 ? 1 : 0;   // (11/11) filas nativas del Motor en el estudio
            else if (kl == "motor_panel_x") c.motorPanelX = (float)atof(v.c_str());   // (11/11) panel del Motor corrido con el mouse (escenario 1920 x 1080)
            else if (kl == "motor_panel_y") c.motorPanelY = (float)atof(v.c_str());
            else if (kl == "motor_interfaz_juego") c.motorGameUi = atoi(v.c_str()) != 0;      // (15/11 b) 1 = con el menu propio del Motor igual se ve la interfaz del juego
            else if (kl == "motor_menu_propio") c.motorOwnMenu = atoi(v.c_str()) != 0;        // (15/11) 1 = el Motor abre con su barra de iconos, sin la lista del Editar
            else if (kl == "motor_escala") c.motorScale = std::clamp((float)atof(v.c_str()), 0.8f, 2.0f);   // (15/11 h) tamano de la interfaz del editor del Motor
            else if (kl == "motor_panel_izq") c.motorPanelLW = std::clamp((float)atof(v.c_str()), 160.0f, 900.0f);   // (15/11 o) ancho del panel Escena (en puntos de 1080p)
            else if (kl == "motor_panel_der") c.motorPanelRW = std::clamp((float)atof(v.c_str()), 200.0f, 900.0f);   // (15/11 o) ancho del panel Inspector
            else if (kl == "motor_panel_izq_abierto") c.motorPanelLOn = atoi(v.c_str()) != 0 ? 1 : 0;
            else if (kl == "motor_panel_der_abierto") c.motorPanelROn = atoi(v.c_str()) != 0 ? 1 : 0;
            else if (kl == "motor_grilla_intensidad") c.motorGridAlpha = std::clamp(atoi(v.c_str()), 0, 200);   // (15/11 o) opciones de la grilla
            else if (kl == "motor_grilla_celda") c.motorGridCell = std::clamp((float)atof(v.c_str()), 0.1f, 10.0f);
            else if (kl == "motor_grilla_linea_fuerte") c.motorGridMajor = std::clamp(atoi(v.c_str()), 0, 50);
            else if (kl == "motor_cerca") c.motorNear = std::clamp((float)atof(v.c_str()), 0.0f, 10.0f);      // (15/11 o) plano cercano de la camara del visor en el Motor (0 = como el juego)
            else if (kl == "motor_lejos") c.motorFar = std::clamp((float)atof(v.c_str()), 0.0f, 100000.0f);   // (15/11 o) plano lejano (0 = como el juego)
            // (15/11 p) segunda cadena: MSVC no acepta mas de ~128 "else if" seguidos (C1061)
            if (kl == "motor_deshacer_pasos") c.motorUndoSteps = std::clamp(atoi(v.c_str()), 10, 200);   // (15/11 p) Editar > Preferencias: pasos de Ctrl+Z
            else if (kl == "motor_panel_lugar") { int d0 = 0, d1 = 1; if (sscanf(v.c_str(), "%d,%d", &d0, &d1) == 2) { c.motorDock[0] = std::clamp(d0, 0, 2); c.motorDock[1] = std::clamp(d1, 0, 2); } }   // (15/11 q) 0 izquierda, 1 derecha, 2 flotante
            else if (kl == "motor_resolucion") c.motorRes = std::clamp(atoi(v.c_str()), 0, 200);   // (15/11 q) visor del Motor: % de la pantalla (0 = como el Editar)
            else if (kl == "motor_panel_division") c.motorSplit = std::clamp((float)atof(v.c_str()), 0.15f, 0.85f);
            else if (kl == "motor_panel_arriba") c.motorStackTop = atoi(v.c_str()) != 0 ? 1 : 0;
            else if (kl == "motor_panel_flotante") { float f[8]; if (sscanf(v.c_str(), "%f,%f,%f,%f,%f,%f,%f,%f", &f[0], &f[1], &f[2], &f[3], &f[4], &f[5], &f[6], &f[7]) == 8) for (int q = 0; q < 8; q++) c.motorFloat[q / 4][q % 4] = f[q]; }
            else if (kl == "motor_autoguardado") c.motorAutoSave = atoi(v.c_str()) != 0 ? 1 : 0;                 // (15/11 p) guarda la escena sola (escena_autoguardado.txt)
            else if (kl == "motor_autoguardado_minutos") c.motorAutoSaveMin = std::clamp(atoi(v.c_str()), 1, 60);
            else if (kl == "motor_texto") c.motorText = std::clamp((float)atof(v.c_str()), 0.8f, 1.5f);            // (15/11 p) tamano del texto del editor (x el tamano de la interfaz)
            else if (kl == "motor_camara_velocidad") c.motorCamSpeed = std::clamp((float)atof(v.c_str()), 0.0f, 50.0f);   // (15/11 p) 0 = la de la camara libre
            else if (kl == "motor_camara_sensibilidad") c.motorCamSens = std::clamp((float)atof(v.c_str()), 0.0f, 10.0f);
            else if (kl == "motor_grilla_ejes") c.motorGridAxes = atoi(v.c_str()) != 0 ? 1 : 0;
            else if (kl == "motor_grilla_tamano") { const int gs = atoi(v.c_str()); c.motorGridSize = (gs <= 0 || gs >= 200) ? 0 : std::clamp(gs, 10, 400); }   // (15/11 r) 200 (lo que guardaban las DLL viejas) o mas = Maxima   // (15/11 q) 0 = maxima (hasta el horizonte)   // (15/11) lado de la grilla en metros
            else if (kl == "motor_sonido") c.motorSound = atoi(v.c_str()) != 0 ? 1 : 0;                     // (15/11 m) motorsound.cpp: sonido de la transicion
            else if (kl == "motor_sonido_volumen") c.motorSoundVol = std::clamp(atoi(v.c_str()), 0, 100);
            else if (kl == "motor_carga_tiempos") c.motorLoadTimes = v;                                       // (15/11 n) tiempos aprendidos de la barra de carga
            else if (kl == "motor_letra") c.motorFont = atoi(v.c_str()) != 0 ? 1 : 0;                       // (15/11 m) letra Lack UA del editor (textures\pes_motor*.ttf)
            else if (kl == "motor_grilla") c.motorGrid = atoi(v.c_str()) != 0;               // (15/11) 1 = fondo con grilla de piso
            else if (kl == "motor_jugador_al_abrir") c.motorStartPlayer = atoi(v.c_str()) != 0;   // (15/11) 1 = carga al jugador al abrir (0 = solo el menu)
            else if (kl == "motor_teclado") c.motorKeys = atoi(v.c_str()) != 0;      // (12/11) 1 = en el Motor el juego no ve el teclado (Esc = salir)
            else if (kl == "motor_fondo") c.motorBg = atoi(v.c_str()) != 0;
            else if (kl == "motor_escena") c.motorScene = atoi(v.c_str());
            else if (kl == "motor_jugador_mover") c.motorJug = atoi(v.c_str());   // (17/11) 1 = mover / girar / animar al jugador del Motor (motorjug.cpp)   // (16/11) 1 = el jugador del Motor en la escena principal (como en el partido)          // (11/11) 1 = fondo negro en el estudio del Motor
            else if (kl == "motor_camara") c.motorCam = atoi(v.c_str()) != 0;        // (11/11) 1 = el Motor abre con la camara libre
            else if (kl == "motor_gizmo") c.motorGizmo = atoi(v.c_str()) != 0;       // (11/11) 1 = gizmo de ejes arriba a la derecha
            else if (kl == "motor_botones") c.motorHelpBar = atoi(v.c_str()) != 0;   // (11/11) 1 = deja la barra de botones del mando en la pagina del Motor
            else if (kl == "motor_vestir") c.motorDress = atoi(v.c_str()) != 0 ? 1 : 0;
            else if (kl == "favoritos") c.favorites = v;
            else if (kl == "menu_seccion") c.menuSection = v;
            else if (kl == "ui_scale") c.uiScale = std::clamp((float)atof(v.c_str()), 0.7f, 2.0f);
            else if (kl == "compacto") c.compact = atoi(v.c_str()) != 0;
            else if (kl == "menu_ayuda") c.menuHelp = std::clamp(atoi(v.c_str()), 0, 2);          // (08/11) explicacion de cada opcion: 0 con el mouse, 1 breve, 2 completa
            else if (kl == "menu_avanzado") c.menuAdvanced = atoi(v.c_str()) != 0;                // (08/11) todas las opciones de las tarjetas largas a la vista
            else if (kl == "menu_columnas") c.menuCols = atoi(v.c_str()) != 0;                    // (08/11) dos columnas de tarjetas en ventanas anchas
            else if (kl == "menu_tamano") c.menuSize = std::clamp(atoi(v.c_str()), 0, 2);          // (08/11) 0 ventana, 1 grande, 2 panel a la derecha
            else if (kl == "menu_opacidad") c.menuAlpha = std::clamp((float)atof(v.c_str()), 0.15f, 1.0f);   // (14/11) desde 0.15 (Agustin: "bajar la opacidad del menu")
            else if (kl == "menu_vistas") c.menuVisual = atoi(v.c_str()) != 0;                   // (14/11) tarjetas con dibujos que se tocan y animaciones
            else if (kl == "menu_mando") c.menuPad = atoi(v.c_str()) != 0;                       // (14/11) leer el mando en el menu
            else if (kl == "menu_mando_dibujo") c.menuPadDraw = atoi(v.c_str()) != 0;            // (14/11) dibujo del mando al abrir el menu
            else if (kl == "menu_mando_estilo") c.menuPadStyle = std::clamp(atoi(v.c_str()), 0, 3);   // (14/11 d) 0 como los iconos del juego, 1 PS5, 2 PS4, 3 Xbox
            else if (kl == "menu_mando_color") { std::string h = v; if (!h.empty() && h[0] == '#') h = h.substr(1); c.menuPadColor = h.size() == 6 ? (unsigned)strtoul(h.c_str(), nullptr, 16) : 0u; }   // (14/11 d) color del cuerpo RRGGBB
            else if (kl == "menu_vidrio") c.menuGlass = atoi(v.c_str()) != 0;                     // (08/11) fondo de vidrio (juego desenfocado)
            else if (kl == "menu_autoguardar") c.menuAutoSave = std::clamp(atoi(v.c_str()), 0, 2);    // (08/11) guardado automatico de los cambios del menu
            else if (kl == "menu_letra") c.menuFont = atoi(v.c_str()) != 0;                       // (08/11) letra Saira (textures\pes_ui.ttf)
            else if (kl == "language" || kl == "idioma") { const std::string lv = Lower(v); c.lang = (lv == "en" || lv == "english" || v == "1") ? 1 : (lv == "pt" || lv == "portugues" || lv == "portuguese" || v == "2") ? 2 : 0; }
            else if (kl == "idioma_auto") c.langAuto = atoi(v.c_str()) != 0;                     // (15/11) el menu sigue el idioma de textos del juego
            else if (kl == "idioma_juego_ids") { int a = -1, b = -1, d = -1; if (sscanf(v.c_str(), "%d , %d , %d", &a, &b, &d) >= 1) { c.langGame[0] = a; c.langGame[1] = b; c.langGame[2] = d; } }   // (15/11) numeros del juego para es, en, pt
            else if (kl == "auto_captura") c.autoCap = atoi(v.c_str()) != 0;
            else if (kl == "auto_captura_seg") c.autoCapSec = std::clamp((float)atof(v.c_str()), 3.0f, 600.0f);
            else if (kl == "auto_captura_max") c.autoCapMax = std::clamp(atoi(v.c_str()), 1, 2000);
            else if (kl == "auto_captura_ab") c.autoCapAB = atoi(v.c_str()) != 0;
            else if (kl == "exe_dump") c.exeDump = atoi(v.c_str()) != 0;
            else if (kl == "aniso") c.aniso = std::clamp(atoi(v.c_str()), 1, 16);
            else if (kl == "mip_bias") c.mipBias = std::clamp((float)atof(v.c_str()), -2.0f, 2.0f);
            else if (kl == "replace_shaders") c.optReplace = atoi(v.c_str()) != 0;
            else if (kl == "rules") c.optRules = atoi(v.c_str()) != 0;
            else if (kl == "overlay") c.optOverlay = atoi(v.c_str()) != 0;
            else if (kl == "pin_dlls") c.optPin = atoi(v.c_str()) != 0;
            else if (kl == "hooks") c.optHooks = atoi(v.c_str()) != 0;
            else if (kl == "dxgi_hooks") c.optDxgi = atoi(v.c_str()) != 0;
            else if (kl == "present_hook") c.optPresent = atoi(v.c_str()) != 0;
            else if (kl == "context_hooks") c.optCtx = atoi(v.c_str()) != 0;
            else if (kl == "export_hooks") c.optExports = atoi(v.c_str()) != 0;
            else if (kl == "orphan_fix") c.optOrphan = atoi(v.c_str()) != 0;
            else if (kl == "crash_dump") c.optCrashDump = atoi(v.c_str());
            else if (kl == "expr_paleta") c.optExprPalette = atoi(v.c_str()) != 0;
            else if (kl == "expr_inyeccion") c.optExprInject = atoi(v.c_str());
            else if (kl == "expr_paleta_blindaje") c.optExprBlindaje = atoi(v.c_str()) != 0;
            else if (kl == "expr_paleta_error") c.optExprPaletteErr = (float)atof(v.c_str());
            else if (kl == "congelado_seg") c.optHangSec = atoi(v.c_str());
            else if (kl == "ventana_sin_bordes") c.borderless = atoi(v.c_str()) != 0 ? 1 : 0;   // (15/11) borderless.cpp
            else if (kl == "vigia_estados") c.relWatch = atoi(v.c_str()) != 0;
            else if (kl == "cobertura") c.coverOn = atoi(v.c_str()) != 0;
            else if (kl == "rastro") c.rastroOn = atoi(v.c_str()) != 0;
            else if (kl == "rastro_max_mb") c.rastroMaxMb = std::clamp(atoi(v.c_str()), 10, 100000);
            else if (kl == "rastro_fotos") c.rastroFps = std::clamp(atoi(v.c_str()), 1, 54);
            else if (kl == "rastro_faltas") c.rastroFalta = atoi(v.c_str()) != 0;
            else if (kl == "cobertura_demora") c.coverDelay = std::clamp(atoi(v.c_str()), 5, 600);
            else if (kl == "dump_switcher") c.optDump = atoi(v.c_str()) != 0;
            else if (kl == "memoria_arreglo") c.memFix = atoi(v.c_str());
            else if (kl == "memoria_vigilar") c.memWatch = atoi(v.c_str()) != 0;
            else if (kl == "sol_editor_log") c.solEditorLog = atoi(v.c_str()) != 0;
            else if (kl == "sol_editor_dll") c.solEditorDll = atoi(v.c_str()) != 0;
            else if (kl == "sol_editor_expo_auto") c.solEditorExpoAuto = atoi(v.c_str()) != 0;
            else if (kl == "sol_editor_expo_min") c.solEditorExpoMin = (float)atof(v.c_str());
            else if (kl == "sol_editor_expo_max") c.solEditorExpoMax = (float)atof(v.c_str());
            else if (kl == "sol_editor_sombra") c.solEditorSombra = atoi(v.c_str()) != 0;
            else if (kl == "sol_editor_dir_signo") c.solEditorDirSigno = atoi(v.c_str()) < 0 ? -1 : 1;
            else if (kl == "sol_vigilar") c.sunWatch = atoi(v.c_str()) != 0;
            else if (kl == "medidor") c.meterOn = atoi(v.c_str()) != 0;
            else if (kl == "panel_puerto") c.panelPort = std::clamp(atoi(v.c_str()), 0, 65535);
            else if (kl == "luz_rastrear") c.lightTrace = atoi(v.c_str()) != 0;
            continue;
        }
        if (grp) {
            if (kl == "title") grp->title = v;
            else if (kl == "desc") grp->desc = v;
            else if (kl == "section") grp->section = v;
            else if (kl == "special") grp->special = Lower(v);
            else if (kl == "icon" || kl == "icono") grp->icon = Lower(v);
            else if (kl == "toggle") { int i2, c2; if (ParseParamName(v, i2, c2)) { grp->tIdx = i2; grp->tComp = c2; } }
            else if (kl == "button") {
                std::vector<std::string> parts; std::string cur2;
                for (char ch : v) { if (ch == '|') { parts.push_back(Trim(cur2)); cur2.clear(); } else cur2 += ch; }
                parts.push_back(Trim(cur2));
                if (parts.size() >= 2) { MenuButton b; b.action = Lower(parts[0]); b.label = parts[1]; if (parts.size() >= 3) b.help = parts[2]; grp->buttons.push_back(b); }
            }
            else if (kl == "cslider" || kl == "cchoice") {
                // cslider = seccion.clave | etiqueta | min | max | fabrica | ayuda | formato
                // cchoice = seccion.clave | etiqueta | A;B | fabrica | ayuda
                std::vector<std::string> parts; std::string cur2;
                for (char ch : v) { if (ch == '|') { parts.push_back(Trim(cur2)); cur2.clear(); } else cur2 += ch; }
                parts.push_back(Trim(cur2));
                if (parts.size() >= 2) {
                    MenuSlider sl{0, 0, parts[1], 0.f, 1.f};
                    sl.ext = Lower(parts[0]);
                    if (kl == "cchoice") {
                        if (parts.size() >= 3) { std::string o; for (char ch : parts[2]) { if (ch == ';') { sl.options.push_back(Trim(o)); o.clear(); } else o += ch; } if (!Trim(o).empty()) sl.options.push_back(Trim(o)); }
                        if (parts.size() >= 4) sl.def = (float)atof(parts[3].c_str());
                        if (parts.size() >= 5) sl.help = parts[4];
                        sl.hi = (float)sl.options.size() - 1;
                    } else {
                        if (parts.size() >= 4) { sl.lo = (float)atof(parts[2].c_str()); sl.hi = (float)atof(parts[3].c_str()); }
                        if (parts.size() >= 5) sl.def = (float)atof(parts[4].c_str());
                        if (parts.size() >= 6) sl.help = parts[5];
                        if (parts.size() >= 7 && !parts[6].empty()) sl.fmt = parts[6];
                    }
                    grp->sliders.push_back(sl);
                }
            }
            else if (kl == "slider" || kl == "choice") {
                // slider = x46 | Fuerza | min | max | ayuda | formato      choice = y20 | Modo | A;B;C | ayuda
                std::vector<std::string> parts; std::string cur2;
                for (char ch : v) { if (ch == '|') { parts.push_back(Trim(cur2)); cur2.clear(); } else cur2 += ch; }
                parts.push_back(Trim(cur2));
                int i2, c2;
                if (parts.size() >= 2 && ParseParamName(parts[0], i2, c2)) {
                    MenuSlider sl{i2, c2, parts[1], 0.f, 1.f};
                    if (kl == "choice") {
                        if (parts.size() >= 3) { std::string o; for (char ch : parts[2]) { if (ch == ';') { sl.options.push_back(Trim(o)); o.clear(); } else o += ch; } if (!Trim(o).empty()) sl.options.push_back(Trim(o)); }
                        if (parts.size() >= 4) sl.help = parts[3];
                        sl.lo = 0; sl.hi = (float)sl.options.size() - 1;
                        // "Etiqueta=valor": el selector asigna ese valor en vez del indice
                        { bool anyEq = false; for (auto& o : sl.options) anyEq |= o.find('=') != std::string::npos;
                          if (anyEq) for (auto& o : sl.options) { size_t e = o.rfind('='); if (e != std::string::npos) { sl.optVals.push_back((float)atof(o.substr(e + 1).c_str())); o = Trim(o.substr(0, e)); } else sl.optVals.push_back((float)sl.optVals.size()); } }
                    } else {
                        if (parts.size() >= 4) { sl.lo = (float)atof(parts[2].c_str()); sl.hi = (float)atof(parts[3].c_str()); }
                        if (parts.size() >= 5) sl.help = parts[4];
                        if (parts.size() >= 6 && !parts[5].empty()) sl.fmt = parts[5];
                    }
                    grp->sliders.push_back(sl);
                }
            }
            continue;
        }
        if (cur) {
            if (kl == "key") ParseKey(*cur, v);
            else if (kl == "type") {
                std::string t = Lower(v);
                cur->type = t == "toggle" ? KeyBind::Toggle : t == "cycle" ? KeyBind::Cycle : t == "hold" ? KeyBind::Hold : KeyBind::Activate;
            } else if (kl == "run") cur->run = v;
            else {
                int idx, comp;
                if (ParseParamName(k, idx, comp)) { Assign a{idx, comp, ParseFloats(v), ""}; if (!a.values.empty()) cur->assigns.push_back(a); }
            }
        }
    }
    // (26/10 f) pasto tanda 6: filas nuevas con su valor por defecto si el ini no las trae (el ini de la PC solo se toca agregando lineas)
    // 290 x stencil de la base en las hojas (sombra del sol) | y sin escribir RT4 (luz horneada) | z oclusion del atlas fija | w lo mismo en el pasto del juego (26/10 g)
    // 291 x color con el suelo lejos | y / z px/m lejos / cerca | w normal lisa lejos   292 x hundimiento del juego | y lineas | z ralear con el desgaste | w desgaste en vivo mas visible
    // 294 x px/m desde donde se dibuja el pasto del juego (T0) | y / z rampa de las hojas finas de cerca (px/m) | w hojas despues de toda la base (26/10 g)
    // 295 (27/10 h, tanda 7) x lineas pintadas en las hojas | y contraste / definicion por hoja | z puntas al sol | w claridad de la pintura
    // 296 (27/10 h) sombra del cesped en 619b: x prendido | y frialdad (azulada) | z profundidad (1 = solo el tinte; desde el 27/10 la luz de la sombra la pone 314)
    { static const struct { int i, k; float v; } kDef[] = { {290, 0, 1.f}, {290, 1, 1.f}, {290, 2, 0.45f}, {290, 3, 1.f}, {291, 0, 1.f}, {291, 1, 30.f}, {291, 2, 100.f}, {291, 3, 1.f},
                                                         {292, 0, 1.f}, {292, 1, 1.f}, {292, 2, 1.f}, {292, 3, 1.f}, {294, 0, 1000.f}, {294, 1, 200.f}, {294, 2, 450.f}, {294, 3, 1.f},
                                                         {295, 0, 1.f}, {295, 1, 1.f}, {295, 2, 1.f}, {295, 3, 0.72f}, {296, 0, 1.f}, {296, 1, 1.f}, {296, 2, 1.f},   // (27/10) z296 1: la sombra del pasto ya no se hunde (la luz de cielo 314 la arma)
                                                         {299, 0, 1.f}, {299, 1, 1.f}, {299, 2, 1.f}, {299, 3, 1.f}, {325, 0, 0.f}, {328, 0, 1.f}, {328, 1, 1.f}, {328, 2, 1.f}, {328, 3, 0.f}, {329, 0, 1.f}, {329, 1, 1.f}, {329, 2, 30.f}, {329, 3, 1.f}, {112, 3, 0.5f}, {330, 0, 0.4f}, {332, 0, 0.1f}, {332, 1, 0.75f}, {332, 2, 0.15f}, {332, 3, 1.f}, {333, 0, 50.f}, {333, 1, 0.4f}, {334, 0, 1.f}, {334, 1, 1.f}, {334, 2, 1.f},
                                                         {320, 0, 6.f}, {320, 3, 1.f} };   // (27/10) 320: x mm que el torso se mete bajo la camiseta ajustada | w on   // (27/10 l, tanda 9a) 299: x hojas del pasto del juego solo con la base debajo | y oclusion promediada a media distancia | z lineas nitidas a media distancia | w las hojas no hacen sombra de contacto sobre la cancha
      for (auto& d : kDef) if (!c.info[d.i][d.k].defined) c.base[d.i][d.k] = d.v; }
    // 313 (27/10) el sol sobre el pasto (pes_sunturf.hlsli): x sombras entre hojas | y luz a traves de las hojas | z sol bajo dorado | w on
    { static const struct { int i, k; float v; } kDef313[] = { {313, 0, 0.6f}, {313, 1, 0.7f}, {313, 2, 0.6f}, {313, 3, 1.f},
                                                            {314, 0, 1.f}, {314, 1, 0.3f}, {314, 3, 1.f} };   // 314 luz de cielo sobre el cesped (619b)
      for (auto& d : kDef313) if (!c.info[d.i][d.k].defined) c.base[d.i][d.k] = d.v; }
    memcpy(c.live, c.base, sizeof(c.base));
    LoadCloth();
    for (auto& kb : c.keys) if (kb.label.empty()) kb.label = kb.name;

    // ---- reglas ----
    lines.clear();
    if (ReadLines(c.baseDir + L"PES21FX_rules.ini", lines)) {
        Rule* r = nullptr;
        for (auto& raw : lines) {
            std::string l = Trim(raw);
            if (l.empty() || l[0] == ';') continue;
            if (l[0] == '[') {
                r = nullptr;
                std::string s = Trim(l.substr(1, l.find(']') - 1));
                if (Lower(s).rfind("rule ", 0) == 0) {
                    std::string rest = Trim(s.substr(5));
                    size_t vp = Lower(rest).find(" vs ");
                    uint64_t h = _strtoui64(Trim(rest.substr(0, vp)).c_str(), nullptr, 16);
                    if (vp != std::string::npos) {   // (20/10) [rule <ps> vs <vs>]
                        uint64_t vh = _strtoui64(Trim(rest.substr(vp + 4)).c_str(), nullptr, 16);
                        r = &c.pairRules[{h, vh}]; r->hash = h; r->vsCond = vh;
                    } else { r = &c.rules[h]; r->hash = h; }
                }
                continue;
            }
            if (!r) continue;
            size_t eq = l.find('=');
            if (eq == std::string::npos) continue;
            std::string k = Lower(Trim(l.substr(0, eq))), v = Trim(l.substr(eq + 1));
            std::istringstream ss(v); RuleAction a{}; std::string arg2;
            if (k == "copy_cb") { a.kind = RuleAction::CopyCB; ss >> a.slot >> a.name; }
            else if (k == "ref_srv") { a.kind = RuleAction::RefSRV; ss >> a.slot >> a.name; }
            else if (k == "cb") { a.kind = RuleAction::BindCB; ss >> a.slot >> a.name; }
            else if (k == "srv") { a.kind = RuleAction::BindSRV; ss >> a.slot >> a.name;
                // (04/11) "indices=N": solo en el dibujo de N indices; "no_indices=N": en todos menos ese (boca de Messi, 64995)
                std::string t; while (ss >> t) { t = Lower(t);
                    if (t.rfind("indices=", 0) == 0) a.onlyIdx = (UINT)strtoul(t.c_str() + 8, nullptr, 10);
                    else if (t.rfind("no_indices=", 0) == 0) a.skipIdx = (UINT)strtoul(t.c_str() + 11, nullptr, 10); } }
            else if (k == "param") {
                if (r->vsCond) continue;   // las reglas con VS no tienen juego de parametros propio
                std::string pn; ss >> pn >> arg2;
                a.kind = RuleAction::SetParam;
                if (!ParseParamName(pn, a.idx, a.comp)) continue;
                if (!arg2.empty() && arg2[0] == '$') a.var = arg2.substr(1); else a.value = (float)atof(arg2.c_str());
                r->hasParamOverride = true;
            }
            else if (k == "event" && Lower(v) == "turf") a.kind = RuleAction::EventTurf;
            else if (k == "expr") { a.kind = RuleAction::Expr; ss >> a.slot; }
            else if (k == "beard") { a.kind = RuleAction::Beard; ss >> a.slot; }   // (04/11 c) barba por los huesos de la cara (expr.cpp)   // (31/10) expresiones: cbuffer de la malla de cara en el VS (expr.cpp)
            else if (k == "facegen") { a.kind = RuleAction::FaceGen; ss >> a.slot >> a.idx; if (a.idx <= 0) a.idx = a.slot + 1; }
            else continue;
            r->actions.push_back(a);
        }
        int set = 0;
        for (auto& kv : c.rules) if (kv.second.hasParamOverride) kv.second.paramSet = set++;
    }
    int nr = 0; for (auto& kv : c.rules) nr += (int)kv.second.actions.size();
    for (auto& kv : c.pairRules) nr += (int)kv.second.actions.size();
    Log("config: %d teclas, %d reglas (%d acciones); shaders=%d reglas=%d menu=%d", (int)c.keys.size(), (int)c.rules.size(), nr,
        (int)c.optReplace, (int)c.optRules, (int)c.optOverlay);
    LoadMenuLang();
    return true;
}

// ---------------------------------------------------------------- (27/10) menu en ingles / portugues: PES21FX_menu_en.ini / _pt.ini
// Mismas secciones [MenuX] / [KeyX] que PES21FX.ini, solo con los textos: section, title, desc, label (teclas) y las lineas
// slider / choice / toggle / cslider / cchoice / button con la etiqueta, la ayuda y las opciones traducidas. Los numeros (rango,
// formato, valores de fabrica) siempre salen de PES21FX.ini. Los campos *En guardan el idioma elegido (en o pt): el selector
// vuelve a llamar a LoadMenuLang al cambiar.
static std::vector<std::string> SplitBar(const std::string& v, char sep) {
    std::vector<std::string> parts; std::string cur;
    for (char ch : v) { if (ch == sep) { parts.push_back(Trim(cur)); cur.clear(); } else cur += ch; }
    parts.push_back(Trim(cur));
    return parts;
}
void LoadMenuLang() {
    Config& c = g_cfg;
    for (auto& g : c.groups) {
        g.titleEn.clear(); g.descEn.clear(); g.sectionEn.clear();
        for (auto& sl : g.sliders) { sl.labelEn.clear(); sl.helpEn.clear(); sl.optionsEn.clear(); }
        for (auto& b : g.buttons) { b.labelEn.clear(); b.helpEn.clear(); }
    }
    for (auto& k : c.keys) k.labelEn.clear();
    if (c.lang == 0) return;
    const wchar_t* file = c.lang == 2 ? L"PES21FX_menu_pt.ini" : L"PES21FX_menu_en.ini";
    std::vector<std::string> lines;
    if (!ReadLines(c.baseDir + file, lines)) { Log("menu: sin %ls (queda en espanol)", file); return; }
    std::map<std::string, MenuGroup*> byId; for (auto& g : c.groups) byId[Lower(g.id)] = &g;
    std::map<std::string, KeyBind*> keyById; for (auto& k : c.keys) keyById[Lower(k.name)] = &k;
    MenuGroup* grp = nullptr; KeyBind* key = nullptr; int nTxt = 0;
    for (auto& raw : lines) {
        std::string l = Trim(raw);
        if (l.empty() || l[0] == ';') continue;
        if (l[0] == '[') {
            std::string sec = Lower(l.substr(1, l.find(']') - 1));
            grp = nullptr; key = nullptr;
            if (sec.rfind("menu", 0) == 0) { auto it = byId.find(sec.substr(4)); if (it != byId.end()) grp = it->second; }
            else if (sec.rfind("key", 0) == 0) { auto it = keyById.find(sec); if (it != keyById.end()) key = it->second; }
            continue;
        }
        size_t eq = l.find('=');
        if (eq == std::string::npos) continue;
        std::string kl = Lower(Trim(l.substr(0, eq))), v = Trim(l.substr(eq + 1));
        if (key) { if (kl == "label") { key->labelEn = v; nTxt++; } continue; }
        if (!grp) continue;
        if (kl == "title") grp->titleEn = v;
        else if (kl == "desc") grp->descEn = v;
        else if (kl == "section") grp->sectionEn = v;
        else if (kl == "button") {
            auto parts = SplitBar(v, '|');
            for (auto& b : grp->buttons) if (parts.size() >= 2 && b.action == Lower(parts[0])) { b.labelEn = parts[1]; if (parts.size() >= 3) b.helpEn = parts[2]; }
        } else if (kl == "slider" || kl == "choice" || kl == "cslider" || kl == "cchoice") {
            auto parts = SplitBar(v, '|');
            if (parts.size() < 2) continue;
            const bool ext = kl[0] == 'c';
            int i2 = -1, c2 = 0; if (!ext && !ParseParamName(parts[0], i2, c2)) continue;
            for (auto& sl : grp->sliders) {
                if (ext ? (sl.ext != Lower(parts[0])) : (!sl.ext.empty() || sl.idx != i2 || sl.comp != c2)) continue;
                sl.labelEn = parts[1];
                // ayuda: slider 5.a, choice 4.a, cslider 6.a, cchoice 5.a
                const size_t hi = kl == "slider" ? 4 : kl == "choice" ? 3 : kl == "cslider" ? 5 : 4;
                if (parts.size() > hi) sl.helpEn = parts[hi];
                if ((kl == "choice" || kl == "cchoice") && parts.size() >= 3) {
                    auto opts = SplitBar(parts[2], ';');
                    for (auto& o : opts) { size_t e = o.rfind('='); if (e != std::string::npos && kl == "choice") o = Trim(o.substr(0, e)); }
                    if (!opts.empty() && opts.back().empty()) opts.pop_back();
                    if (opts.size() == sl.options.size()) sl.optionsEn = opts;
                }
                break;
            }
        } else continue;
        nTxt++;
    }
    Log("menu: %ls, %d textos traducidos", file, nTxt);
}

// ---------------------------------------------------------------- cloth-mod\cloth.ini
static std::wstring ClothPath() { return g_cfg.baseDir + L"..\\cloth-mod\\cloth.ini"; }

// lee "clave = valor ; comentario" por seccion -> clothVals["seccion.clave"]
bool LoadCloth() {
    // se llama con g_cfgMutex tomado
    Config& c = g_cfg;
    c.clothPath = ClothPath();
    c.clothVals.clear(); c.clothLoaded.clear(); c.clothDirty = false;
    std::vector<std::string> lines;
    c.clothFound = ReadLines(c.clothPath, lines);
    if (!c.clothFound) { c.clothStatus = "No se encontro cloth-mod\\cloth.ini (mod de ropa no instalado)"; return false; }
    std::string sec;
    for (auto& raw : lines) {
        std::string l = raw; size_t sc = l.find(';'); if (sc != std::string::npos) l = l.substr(0, sc);
        l = Trim(l);
        if (l.empty()) continue;
        if (l[0] == '[') { sec = Lower(Trim(l.substr(1, l.find(']') - 1))); continue; }
        size_t eq = l.find('=');
        if (eq == std::string::npos) continue;
        std::string k = Lower(Trim(l.substr(0, eq))), v = Trim(l.substr(eq + 1));
        if (v.empty()) continue;
        char* end = nullptr; double d = strtod(v.c_str(), &end);
        if (end == v.c_str()) continue;            // valores no numericos (teclas) no se tocan
        c.clothVals[sec + "." + k] = (float)d;
    }
    c.clothLoaded = c.clothVals;
    c.clothStatus = "cloth.ini cargado: los cambios se aplican solos en ~1 segundo";
    return true;
}

// escribe solo las claves que cambiaron, conservando comentarios y el resto del archivo
bool SaveCloth() {
    Config& c = g_cfg;
    if (!c.clothFound) return false;
    std::ifstream f(c.clothPath, std::ios::binary);
    if (!f) return false;
    std::string all((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
    f.close();
    bool crlf = all.find("\r\n") != std::string::npos;
    std::vector<std::string> lines; { std::string cur; for (char ch : all) { if (ch == '\n') { if (!cur.empty() && cur.back() == '\r') cur.pop_back(); lines.push_back(cur); cur.clear(); } else cur += ch; } if (!cur.empty()) lines.push_back(cur); }
    int changed = 0;
    for (auto& kv : c.clothVals) {
        auto it = c.clothLoaded.find(kv.first);
        if (it != c.clothLoaded.end() && it->second == kv.second) continue;
        std::string sec = kv.first.substr(0, kv.first.find('.')), key = kv.first.substr(kv.first.find('.') + 1);
        char val[64]; snprintf(val, sizeof(val), "%g", kv.second);
        std::string s; int secLine = -1, lastKey = -1, hit = -1;
        for (int i = 0; i < (int)lines.size(); i++) {
            std::string l = Trim(lines[i]);
            if (!l.empty() && l[0] == '[') { s = Lower(Trim(l.substr(1, l.find(']') - 1))); if (s == sec) secLine = i; continue; }
            if (s != sec) continue;
            std::string body = l; size_t sc = body.find(';'); if (sc != std::string::npos) body = body.substr(0, sc);
            size_t eq = body.find('=');
            if (eq == std::string::npos) continue;
            lastKey = i;
            if (Lower(Trim(body.substr(0, eq))) == key) { hit = i; break; }
        }
        if (hit >= 0) {
            std::string& L = lines[hit];
            size_t sc = L.find(';');
            std::string comment = sc != std::string::npos ? L.substr(sc) : "";
            std::string nl = key + " = " + val;
            if (!comment.empty()) { while (nl.size() < 24) nl += ' '; nl += comment; }
            L = nl;
        } else if (secLine >= 0) {
            lines.insert(lines.begin() + (lastKey >= 0 ? lastKey : secLine) + 1, key + " = " + val + "    ; (PES21 FX)");
        } else {
            lines.push_back(""); lines.push_back("[" + sec + "]"); lines.push_back(key + " = " + val + "    ; (PES21 FX)");
        }
        changed++;
    }
    if (!changed) { c.clothDirty = false; return true; }
    std::ofstream o(c.clothPath, std::ios::binary | std::ios::trunc);
    if (!o) { c.clothStatus = "No se pudo escribir cloth.ini"; return false; }
    for (auto& l : lines) o << l << (crlf ? "\r\n" : "\n");
    o.close();
    c.clothLoaded = c.clothVals;
    c.clothDirty = false;
    // el pelo usa la misma direccion de viento que la ropa
    auto wx = c.clothVals.find("sim.wind_x"), wz = c.clothVals.find("sim.wind_z");
    if (wx != c.clothVals.end() || wz != c.clothVals.end()) {
        float x = wx != c.clothVals.end() ? wx->second : 2.0f, z = wz != c.clothVals.end() ? wz->second : 0.0f;
        float m = (std::max)(fabsf(x), fabsf(z)); if (m > 1e-4f) { c.live[23][0] = x / m; c.live[23][1] = z / m; }
    }
    c.clothStatus = "cloth.ini guardado (" + std::to_string(changed) + " valores): el mod de ropa lo aplica en ~1 s";
    Log("cloth.ini: %d valores cambiados desde el menu", changed);
    return true;
}

// (02/11) fila 353: el viento cambia de partido a partido (pedido de Agustin: segun la hora, el clima, la estacion). Al leer un
// match.ini nuevo (modulo de Sider PES21FX_match.lua: dia/noche, despejado/lluvia, verano/invierno) sale la fuerza y el rumbo del
// partido: rumbo al azar, fuerza x de noche 0.7, lluvia 1.6, invierno 1.25, verano 0.9, y un azar de partido (y353 = cuanto, 0..1).
// x353 escala total, w353 on. wind_response (cuanto reacciona la tela) no se toca.
// (15/11 sk9ema, Agustin: "el viento en la ropa ... se rompio un poco") ARREGLO DE UNA REALIMENTACION: antes el viento base se leia
// de cloth.ini al abrir el juego y el resultado (base x fuerza del partido) se guardaba en las MISMAS claves, asi que la sesion
// siguiente partia del valor ya multiplicado. Con la fuerza general alta (fuerza >= 2) wind_y se duplicaba en cada arranque: en su
// PC llego a 296.96 m/s (2.32 x 2^7) y las rafagas se fueron a 0.02. Ahora:
//  - la base es fija (2 m/s de costado, rafagas 3: lo que trae el cloth.ini del paquete) y nunca se lee de lo que se escribio;
//  - wind_y (viento vertical) no se escribe nunca mas; si quedo en un valor imposible (> 3 m/s) se repara a 0.02 (el de fabrica);
//  - con el viento unico prendido (z353) no se escribe nada en cloth.ini: la tela, el pasto, el pelo, las redes y los banderines
//    leen la fila 494, que sale de g_matchWind (fuerza y rumbo) en wind.cpp. Solo sin viento unico se escribe wind_x / wind_z /
//    wind_gust, como el 02/11.
MatchWindOut g_matchWind;
void MatchWind(const MatchInfo& m, unsigned long long seed) {
    Config& c = g_cfg;
    if (c.live[353][3] < 0.5f) return;
    constexpr float kBaseSpeed = 2.0f, kBaseGust = 3.0f;
    unsigned long long h = seed ^ (0x9E3779B97F4A7C15ull * (unsigned long long)(m.stadium + 7)) ^ ((unsigned long long)(m.timeofday + 3) << 40) ^ ((unsigned long long)(m.weather + 5) << 48);
    auto rnd = [&]() { h ^= h >> 33; h *= 0xff51afd7ed558ccdull; h ^= h >> 33; h *= 0xc4ceb9fe1a85ec53ull; h ^= h >> 33; return (double)(h >> 11) * (1.0 / 9007199254740992.0); };
    const float var = std::clamp(c.live[353][1], 0.0f, 1.0f), sc = std::clamp(c.live[353][0], 0.0f, 3.0f);
    float k = (m.timeofday == 1 ? 0.7f : 1.0f) * (m.weather == 1 ? 1.6f : m.weather == 2 ? 1.3f : 1.0f) * (m.season == 1 ? 1.25f : m.season == 0 ? 0.9f : 1.0f);
    const double r1 = rnd(), r2 = rnd(), r3 = rnd();
    k *= (float)(1.0 + var * (r1 * 1.3 - 0.55));   // 0.45 .. 1.75 con var = 1
    k *= sc;
    const float sp = kBaseSpeed * k, ang = (float)(r2 * 6.283185307);
    // (13/11 sk9ema) el viento unico usa esto (wind.cpp)
    g_matchWind.valid = true; g_matchWind.k = k; g_matchWind.ang = ang;
    if (!c.clothFound) { Log("viento del partido (sin mod de ropa): fuerza x%.2f, rumbo %.0f grados", k, ang * 57.2958f); return; }
    // reparacion del viento vertical que dejo la realimentacion (una vez: despues queda en 0.02 y no se vuelve a escribir)
    bool repaired = false;
    { auto it = c.clothVals.find("sim.wind_y");
      if (it != c.clothVals.end() && !(fabsf(it->second) <= 3.0f)) {
          Log("viento del partido: cloth.ini traia wind_y = %g m/s (valor imposible, lo dejo la DLL anterior al duplicarlo en cada arranque): reparado a 0.02", it->second);
          it->second = 0.02f; repaired = true; } }
    const bool unico = c.live[353][2] > 0.5f;
    if (unico) {
        if (repaired) SaveCloth();
        Log("viento del partido: estadio %d, %s, %s, %s -> fuerza x%.2f, rumbo %.0f grados, %.2f m/s (viento unico: cloth.ini no se toca)",
            m.stadium, m.timeofday == 1 ? "noche" : m.timeofday == 0 ? "dia" : "hora ?", m.weather == 1 ? "lluvia" : m.weather == 2 ? "nieve" : m.weather == 0 ? "despejado" : "clima ?",
            m.season == 1 ? "invierno" : m.season == 0 ? "verano" : "estacion ?", k, ang * 57.2958f, sp);
        return;
    }
    const float gust = kBaseGust * ((m.weather == 1 || m.weather == 2) ? 1.4f : 1.0f) * (float)(1.0 + var * (r3 * 0.6 - 0.3));
    c.clothVals["sim.wind_x"] = roundf(sp * cosf(ang) * 100.0f) / 100.0f;
    c.clothVals["sim.wind_z"] = roundf(sp * sinf(ang) * 100.0f) / 100.0f;
    c.clothVals["sim.wind_gust"] = roundf(gust * 100.0f) / 100.0f;
    SaveCloth();
    Log("viento del partido: estadio %d, %s, %s, %s -> fuerza x%.2f, rumbo %.0f grados (wind_x %.2f, wind_z %.2f, rafagas %.2f; wind_y no se toca)",
        m.stadium, m.timeofday == 1 ? "noche" : m.timeofday == 0 ? "dia" : "hora ?", m.weather == 1 ? "lluvia" : m.weather == 2 ? "nieve" : m.weather == 0 ? "despejado" : "clima ?",
        m.season == 1 ? "invierno" : m.season == 0 ? "verano" : "estacion ?", k, ang * 57.2958f, c.clothVals["sim.wind_x"], c.clothVals["sim.wind_z"], c.clothVals["sim.wind_gust"]);
}

// (08/11) vistas de depuracion: Agustin: "opciones de diagnostico y debug de opciones avanzadas, sombras, efectos". Se juntan aca
// para que (1) nunca se guarden ni arranquen prendidas, (2) "Apagar todo el debug" las apague de una y (3) la prueba automatica
// fotografie cada vista. minOn = desde que valor (absoluto) es depuracion; safe = valor al apagarla (z314: 2 = depuracion, 1 = normal prendido)
static const float kVTex[] = { 1, 2, 3, 4, 5, 6, 7 }; static const float kV12[] = { 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, -3 }, kV380[] = { 1, 2, 3, 4, 5 }, kV107[] = { 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 }, kV75[] = { 1, 2 }, kV27[] = { 1, 2 }, kV1[] = { 1 }, kV2[] = { 2 }, kV429[] = { 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 };
static const float kV615[] = { 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27 };   // (15/12 tc7k1c) 26 / 27 luz de ambiente por jugador (655)   // (15/12 tc7k1c) 16..21 SSS, 22..25 materiales   // (14/12 tc7k1c) 13 = sombra del juego contra la del mapa
static const float kV3[] = { 1, 2, 3 }; static const float kV519[] = { 1, 2, 3, 4, 5, 6, 7 };   // (14/12 tc7k1c) fila 641: vistas de ojos y de pelo con hebras   // (03/12 sg9jj5) vista real de la luz (619b)
static const float kV510[] = { 1, 2, 3, 4, 5, 6 };   // (14/11 sk9ema) "Probar el viento"
static const float kV526[] = { 3, 4, 5, 6, 7 };   // (15/12 tc7k1c) vistas de la sombra de contacto (Agustin: "y las sombras de contacto?")
static const DebugParam kDebugParams[] = {
    { 510, 0, 0.5f, 0.0f, "Viento: prueba (leve de costado, desde abajo, tormenta maxima, racha cada 3 s, calma, a mano)", "Viento", kV510, 6 },   // (14/11 sk9ema) wind.cpp
    { 12, 3, 0.5f, 0.0f, "Vista de diagnostico (rebote, sol y piel, contacto, nubes, cascadas, sombra, angulo del sol, luz que cruza la piel, luz del sol, volumetrica, coberturas, rayos, resolucion)", "Diagnostico", kV12, 15 },
    { 380, 3, 0.5f, 0.0f, "Vista de prueba de la luz del editor", "Editor", kV380, 5 },
    { 393, 0, 0.5f, 0.0f, "Pasto del mod bajo el jugador (editor, experimento)", "Editor", kV1, 1 },
    { 392, 0, 0.5f, 0.0f, "Menus del juego ocultos (vista completa del editor)", "Editor", kV1, 1 },
    { 426, 0, 0.5f, 0.0f, "Esqueleto: huesos en escena", "Diagnostico", kV1, 1 },   // (09/11 f) overlay.cpp DrawSkeletonView
    { 429, 0, 0.5f, 0.0f, "Vista del motor (luz, normales, albedo, profundidad, oclusion, sombra, material)", "Diagnostico", kV429, 10 },   // (11/11 3icxbh) pes_vista_motor.hlsli
    { 429, 1, 0.5f, 0.0f, "Vista del motor: alambre", "Diagnostico", kV1, 1 },
    // (03/12 sg9jj5, Agustin: "incluye vistas debug reales para la luz y todo lo visto en el shader") los valores que la composicion 619b USA de verdad
    { 615, 0, 0.5f, 0.0f, "Vista real de la luz (oclusion final, parte de ambiente, oclusion de entrada, del juego, GTAO, capsulas, micro sombras, oclusion del brillo, materiales, sombra del sol, luz difusa, brillo)", "Luz", kV615, 27 },
    // (14/12 tc7k1c, Agustin: "faltan vistas de diagnosticos para otras cosas como los ojos, ... pelos con hebras") fila 641, nunca se guarda
    { 641, 0, 0.5f, 0.0f, "Ojos: iris y pupila / luz que recibe cada ojo / sombra del parpado", "Ojos", kV3, 3 },   // fccd955f (hilo de ojos)
    { 641, 1, 0.5f, 0.0f, "Pelo con hebras: direccion de cada hebra / pigmento / luz por hebra", "Pelo", kV3, 3 },   // pasadas del sol (hilo de pelo)
    { 641, 3, 0.5f, 0.0f, "Antialiasing: bordes que suaviza / movimiento de cada pixel / mezcla con el cuadro anterior", "Antialiasing", kV3, 3 },   // (15/12 tc7k1c) 1a7534929602c747 (resolve del TAA)
    { 641, 2, 0.5f, 0.0f, "Expresiones: tabla de los huesos de la cara (juego, mod, topes, parpados)", "Expresiones", kV1, 1 },   // (14/12 tc7k1c) debugvista.cpp: solo texto en pantalla
    { 526, 0, 2.5f, 2.0f, "Sombras de contacto: cuanto oscurece / que la proyecta / distancia / regla de cada punto / largo del rayo", "Contacto", kV526, 5 },   // (15/12 tc7k1c) pes_contact3.hlsli; al apagar vuelve a 2 (v4)
    { 800, 2, 0.5f, 0.0f, "Rayos RTX: solo la sombra de rayos (sin el mapa del juego)", "Luz", kV1, 1 },   // (22/12 tc7k1c)
    { 802, 3, 0.5f, 0.0f, "Pelo: pasada propia en magenta / luz del juego / brillo del juego / color de la hebra / color por luz / luz propia", "Pelo", kVTex, 6 },
    { 807, 1, 0.5f, 0.0f, "Texturas de trabajo del mod (sombra por personaje, rayos, pelo, grosor de la piel, SSS)", "Diagnostico", kVTex, 7 },
    { 614, 0, 0.5f, 0.0f, "Sombra por personaje: que camino toma cada pixel (damero = usa el atlas, rayas = no llega, franjas = fuera de las cajas)", "Luz", kV1, 1 },   // (11/11 3icxbh) motorlink.cpp
    { 18, 2, 0.5f, 0.0f, "Zonas de la boca (dientes / encia / cavidad)", "Boca", kV1, 1 },
    { 27, 2, 0.5f, 0.0f, "Transpiracion: zonas / UV", "Piel", kV27, 2 },
    { 459, 0, 0.01f, 0.0f, "Sudor 2: sudor de prueba", "Piel", kV1, 1 },   // (13/11) sudor.cpp / pes_sweat2.hlsli
    { 459, 1, 0.01f, 0.0f, "Sudor 2: lluvia de prueba", "Piel", kV1, 1 },
    { 459, 2, 0.5f, 0.0f, "Sudor 2: sudor y calor de cada jugador / zonas", "Piel", kV27, 2 },
    { 80, 0, 0.5f, 0.0f, "Arrugas de la ropa: compresion", "Ropa", kV1, 1 },
    { 75, 2, 0.5f, 0.0f, "Cejas: hebras / semillas", "Cejas", kV75, 2 },
    { 107, 3, 0.5f, 0.0f, "Cancha: UV / desgaste / normal / lejos-cerca / sombra real / reaccion / suelo copiado / cal / quien dibuja / alto en pantalla / rojo / luz en la mata", "Pasto", kV107, 12 },
    { 59, 2, 0.5f, 0.0f, "Pasto del mod en magenta", "Pasto", kV1, 1 },
    { 314, 2, 1.5f, 1.0f, "Sombra pegada al suelo: hojas / suelo", "Pasto", kV2, 1 },
    { 120, 3, 0.5f, 0.0f, "Reflejos de la cancha mojada: plano", "Pasto", kV1, 1 },
    { 140, 3, 0.5f, 0.0f, "Tono de piel: mapa", "Piel", kV1, 1 },
    { 147, 1, 0.5f, 0.0f, "Borde de la mascara de la cara", "Piel", kV1, 1 },
    { 322, 3, 0.5f, 0.0f, "Franja de la union cuello / cuerpo", "Piel", kV1, 1 },
    { 360, 0, 0.5f, 0.0f, "Teselacion: inflar cara y cuerpo / ver teselacion del cuerpo", "Piel", kV27, 2 },
    { 519, 0, 0.5f, 0.0f, "Cuerpo: ver a traves del torso", "Piel", kV1, 1 },   // (16/11 d9ybe2) pes_debug_cuerpo.hlsli
    { 519, 2, 0.5f, 0.0f, "Cuerpo: cuadricula de costuras / solo la textura / normal final / tension por grupo / fuerza del relieve / UV: densidad y estiramiento (kit: UV1) / UV2 del kit", "Piel", kV519, 7 },   // (20/12 b) 6 / 7: UV de pierna y media   // (20/12 tc7k1c) 3-5: aa7d
};
static const int kDebugN = (int)(sizeof(kDebugParams) / sizeof(kDebugParams[0]));
int DebugParamCount() { return kDebugN; }
const DebugParam& DebugParamAt(int i) { return kDebugParams[std::clamp(i, 0, kDebugN - 1)]; }
const DebugParam* FindDebugParam(int idx, int comp) { for (auto& d : kDebugParams) if (d.idx == idx && d.comp == comp) return &d; return nullptr; }
bool DebugIsOn(const DebugParam& d, float v) { return fabsf(v) >= d.minOn; }
int DebugActiveCount() { int n = 0; for (auto& d : kDebugParams) if (DebugIsOn(d, g_cfg.live[d.idx][d.comp])) n++; return n; }
void DebugAllOff() {
    int n = 0; for (auto& d : kDebugParams) if (DebugIsOn(d, g_cfg.live[d.idx][d.comp])) { g_cfg.live[d.idx][d.comp] = d.safe; n++; }
    for (auto& kb : g_cfg.keys) kb.active = false, kb.cycleIdx = -1;   // los atajos de diagnostico (Ctrl+Shift+F3...) tambien
    Log("menu: apagar todo el debug (%d vistas apagadas)", n);
}

// (22/12 tc7k1c) valores tocados a mano (lista de Avanzado) que no tienen fila en el ini. Los de las tarjetas se miran solos al guardar
static std::vector<std::pair<int, int>> s_touched;
void ConfigTouch(int idx, int comp) { if (idx < 0 || idx >= kParamCount || comp < 0 || comp > 3) return; for (auto& t : s_touched) if (t.first == idx && t.second == comp) return; s_touched.push_back({ idx, comp }); }
bool SaveConfigValues() {
    if (CardTestActive()) return false;   // (22/12) la prueba de una tarjeta la tiene apagada un momento
    if (PanelTesting()) { Log("guardar: no se guarda durante una prueba del control remoto (panel.cpp)"); return false; }
    if (MenuTestActive()) { Log("guardar: no se guarda durante la prueba automatica (los valores de prueba no deben quedar en el ini)"); return false; }
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    std::vector<std::string> lines;
    if (!ReadLines(IniPath(), lines)) return false;
    std::string section; size_t lastConst = 0, li = 0; std::vector<std::pair<int, int>> inFile;
    for (auto& raw : lines) {
        li++;
        std::string l = Trim(raw);
        if (l.empty() || l[0] == ';') continue;
        if (l[0] == '[') { section = Lower(l.substr(1, l.find(']') - 1)); if (section == "constants") lastConst = li; continue; }
        if (section != "constants") continue;
        lastConst = li;
        size_t eq = l.find('=');
        if (eq == std::string::npos) continue;
        std::string k = Trim(l.substr(0, eq));
        int idx, comp;
        if (!ParseParamName(k, idx, comp)) continue;
        inFile.push_back({ idx, comp });
        // (20/10) una clave que no estaba cuando se leyo el ini (se agrego con el juego abierto, sin "Recargar config")
        // conserva el valor del archivo: antes se guardaba el valor vivo (0) y se perdian opciones nuevas
        if (!g_cfg.info[idx][comp].defined) continue;
        if (PresetCubre(idx, comp)) continue;   // (01/01) lo puso un preset: el ini conserva el valor del usuario (calidad.cpp)
        // (31/10) nunca guardar fuera del rango del slider de la tarjeta (x318 se guardaba en -1.17 / 2.61 con rango 0..1)
        for (auto& g : g_cfg.groups) for (auto& sl : g.sliders) {
            if (!sl.ext.empty() || sl.idx != idx || sl.comp != comp || !sl.optVals.empty()) continue;
            float& v = g_cfg.live[idx][comp];
            if (v < (std::min)(sl.lo, sl.hi) || v > (std::max)(sl.lo, sl.hi)) { float cl = std::clamp(v, (std::min)(sl.lo, sl.hi), (std::max)(sl.lo, sl.hi));   /* (11/11 n) slider al reves (lo > hi) */ Log("guardar: %s = %g fuera del rango %g..%g del slider '%s': guardado %g", k.c_str(), v, sl.lo, sl.hi, sl.label.c_str(), cl); v = cl; }
        }
        char buf[64]; snprintf(buf, sizeof(buf), "%g", g_cfg.live[idx][comp]);
        // (08/11) Agustin: "la camara libre nunca la dejes prendida al cerrar el juego": x344 se guarda siempre en 0 (apagada);
        // lo que se este usando en este momento sigue prendido hasta cerrar
        if (idx == 344 && comp == 0) { raw = k + " = 0"; g_cfg.base[idx][comp] = 0.0f; continue; }
        if (const DebugParam* dp = FindDebugParam(idx, comp)) if (DebugIsOn(*dp, g_cfg.live[idx][comp])) {   // (08/11) las vistas de depuracion tampoco
            snprintf(buf, sizeof(buf), "%g", dp->safe); raw = k + " = " + buf; g_cfg.base[idx][comp] = dp->safe; continue; }
        raw = k + " = " + buf;
        g_cfg.base[idx][comp] = g_cfg.live[idx][comp];
    }
    // (22/12 tc7k1c, Agustin: "quiero que todo se pueda tocar en vivo desde el menu insert") una opcion del menu SIN fila en el ini se tocaba, se
    // veia, y al guardar se perdia (47 de su ini: SSS en la textura de la cara y del cuerpo, ojos v2, rojez, pelusa, luz por jugador...). Ahora la
    // fila se agrega al final de [Constants] con el nombre de la opcion. Las vistas de depuracion y la camara libre nunca se guardan.
    std::sort(inFile.begin(), inFile.end());
    std::vector<std::string> add; int nAdd = 0;
    auto addCell = [&](int idx, int comp, const std::string& what) {
        if (idx < 0 || idx >= kParamCount || comp < 0 || comp > 3 || idx == 344 || FindDebugParam(idx, comp) || PresetCubre(idx, comp)) return;
        if (std::binary_search(inFile.begin(), inFile.end(), std::make_pair(idx, comp))) return;
        const float v = g_cfg.live[idx][comp]; if (!std::isfinite(v) || fabsf(v - g_cfg.base[idx][comp]) < 1e-6f) return;
        char b[96]; if (idx) snprintf(b, sizeof b, "%c%d = %g", "xyzw"[comp], idx, v); else snprintf(b, sizeof b, "%c = %g", "xyzw"[comp], v);
        add.push_back("; (guardado desde el menu) " + what); add.push_back(b); nAdd++;
        inFile.insert(std::lower_bound(inFile.begin(), inFile.end(), std::make_pair(idx, comp)), std::make_pair(idx, comp));
        g_cfg.info[idx][comp].defined = true; g_cfg.info[idx][comp].comment = what; g_cfg.base[idx][comp] = v; };
    for (auto& g : g_cfg.groups) {
        if (g.tIdx >= 0) addCell(g.tIdx, g.tComp, g.title);
        for (auto& sl : g.sliders) if (sl.ext.empty()) for (int k = 0; k < ((sl.fmt == "color" && sl.comp <= 1) ? 3 : 1); k++) addCell(sl.idx, sl.comp + k, g.title + ": " + sl.label); }
    for (auto& t : s_touched) addCell(t.first, t.second, "valor de la lista de Avanzado");
    if (nAdd && lastConst > 0 && lastConst <= lines.size()) { add.insert(add.begin(), ""); lines.insert(lines.begin() + lastConst, add.begin(), add.end()); Log("guardar: %d opciones del menu no tenian fila en el ini: agregadas", nAdd); }
    std::ofstream f(IniPath(), std::ios::binary | std::ios::trunc);
    if (!f) return false;
    for (auto& l : lines) f << l << "\r\n";
    for (auto& kb : g_cfg.keys) kb.active = false, kb.cycleIdx = -1;
    CalidadAlGuardarUnlocked();   // (01/01) lo que toco encima de un preset de calidad queda en calidad.ini
    Log("valores guardados en PES21FX.ini");
    return true;
}

bool SaveOption(const std::string& key, const std::string& value) {
    std::vector<std::string> lines;
    if (!ReadLines(IniPath(), lines)) return false;
    std::string section; bool done = false; size_t secEnd = std::string::npos;
    for (size_t i = 0; i < lines.size(); i++) {
        std::string l = Trim(lines[i]);
        if (!l.empty() && l[0] == '[') {
            if (section == "pes21fx" && secEnd == std::string::npos) secEnd = i;
            section = Lower(l.substr(1, l.find(']') - 1)); continue;
        }
        if (section != "pes21fx" || l.empty() || l[0] == ';') continue;
        size_t eq = l.find('='); if (eq == std::string::npos) continue;
        if (Lower(Trim(l.substr(0, eq))) == Lower(key)) { lines[i] = key + " = " + value; done = true; }
    }
    if (!done) {
        if (secEnd == std::string::npos) { lines.insert(lines.begin(), {"[PES21FX]", key + " = " + value, ""}); }
        else lines.insert(lines.begin() + secEnd, key + " = " + value);
    }
    std::ofstream f(IniPath(), std::ios::binary | std::ios::trunc);
    if (!f) return false;
    for (auto& l : lines) f << l << "\r\n";
    return true;
}

// ---------------------------------------------------------------- teclas
static void ApplyAssign(KeyBind& k, bool on, int cycle) {
    if (on && k.saved.empty()) for (auto& a : k.assigns) k.saved.push_back(g_cfg.live[a.idx][a.comp]);
    for (size_t i = 0; i < k.assigns.size(); i++) {
        auto& a = k.assigns[i];
        if (!on) { if (i < k.saved.size()) g_cfg.live[a.idx][a.comp] = k.saved[i]; continue; }
        size_t vi = cycle >= 0 ? (size_t)cycle % a.values.size() : 0;
        g_cfg.live[a.idx][a.comp] = a.values[vi];
    }
    if (!on) k.saved.clear();
}

float* TeclaGuarda(int idx, int comp) {   // (01/01) con g_cfgMutex: los presets cambian ese valor y no lo que la tecla puso
    for (auto& k : g_cfg.keys) if (!k.saved.empty() && k.type != KeyBind::Cycle && (k.active || k.type == KeyBind::Hold))
        for (size_t i = 0; i < k.assigns.size() && i < k.saved.size(); i++) if (k.assigns[i].idx == idx && k.assigns[i].comp == comp) return &k.saved[i];
    return nullptr;
}

static double s_matchStart = -1e9, s_lastTurf = -1e9;

// desde el menu (con g_cfgMutex ya tomado): 0 = alternar, 1 = siguiente valor del ciclo
void KeyActionUnlocked(KeyBind& k, int action) {
    if (action == 1 || k.type == KeyBind::Cycle) { k.cycleIdx++; ApplyAssign(k, true, k.cycleIdx); return; }
    k.active = !k.active; ApplyAssign(k, k.active, -1);
}

// (01/01 tc7k1c) Agustin: "yo no aprete nada tampoco": un Ctrl+Alt+F11 suelto (de otro programa o al cambiar de ventana) prendio sola la vista de
// sombras en el titulo del juego. Un atajo que PRENDE una vista de diagnostico (la lista de kDebugParams) pide mantenerlo medio segundo; apagarla no
static bool PrendeVista(const KeyBind& k) {
    if (k.active || k.type == KeyBind::Hold || !k.run.empty()) return false;
    for (auto& a : k.assigns) { const DebugParam* d = FindDebugParam(a.idx, a.comp); if (d) for (float v : a.values) if (DebugIsOn(*d, v)) return true; }
    return false;
}
void PollKeys(bool focused) {
    bool reload = false;   // (2/11) F10: recargar PES21FX.ini + shaders fuera del mutex (LoadConfig lo toma)
  {
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    bool ctrl = (GetAsyncKeyState(VK_CONTROL) & 0x8000) != 0;
    bool alt = (GetAsyncKeyState(VK_MENU) & 0x8000) != 0;
    bool shift = (GetAsyncKeyState(VK_SHIFT) & 0x8000) != 0;
    for (auto& k : g_cfg.keys) {
        bool down = focused && k.vk && (GetAsyncKeyState(k.vk) & 0x8000) &&
                    (k.ctrl < 0 || k.ctrl == (int)ctrl) && (k.alt < 0 || k.alt == (int)alt) && (k.shift < 0 || k.shift == (int)shift);
        bool press = down && !k.wasDown, release = !down && k.wasDown;
        k.wasDown = down;
        if (press && PrendeVista(k)) { press = false; k.downT = Now(); }
        else if (k.downT >= 0.0) {
            if (!down) { k.downT = -1.0; Log("tecla: %s muy corta, no prende la vista de diagnostico (mantener medio segundo)", k.name.c_str()); }
            else if (Now() - k.downT >= 0.5) { k.downT = -1.0; press = true; }
        }
        if (press) {
            Log("tecla: %s", k.name.c_str());   // (1/11) para ver en el log que la combinacion disparo
            if (!k.run.empty()) {
                if (Lower(k.run).find("resetsweat") != std::string::npos) s_matchStart = Now();
                if (Lower(k.run).find("reloadconfig") != std::string::npos) reload = true;
                if (Lower(k.run).find("coberturafase") != std::string::npos) CoverNextPhase();   // (08/11 h) corte de fase del medidor
            }
            switch (k.type) {
            case KeyBind::Toggle: k.active = !k.active; ApplyAssign(k, k.active, -1); break;
            case KeyBind::Cycle:  k.cycleIdx++; ApplyAssign(k, true, k.cycleIdx); break;
            case KeyBind::Hold:
            case KeyBind::Activate: ApplyAssign(k, true, -1); break;
            }
        } else if (release && k.type == KeyBind::Hold) ApplyAssign(k, false, -1);
    }
  }
    // (2/11) hasta hoy F10 no hacia nada en la DLL (el "config_reload" era de 3DMigoto): los cambios del ini en vivo solo
    // entraban con el boton "Recargar config" del menu. Ahora [KeyPESReloadConfig] (F10 solo) hace lo mismo que el boton.
    if (reload) { LoadConfig(); ReloadShaders(); Log("config: recargada con la tecla (F10)"); }
}

std::atomic<int> g_matchGen{0};
float g_eyePos[4] = {}; bool g_eyeValid = false;
float g_projY = 1.73f;   // (08/12 esonaq) m_projection[1].y de la vista (zoom de la camara) para elegir las caras con hebras
void OnTurfDrawn() {
    double t = Now();
    if (t - s_lastTurf > 20.0) { s_matchStart = t; FaceGenClear(); g_matchGen++; }   // cancha sin dibujarse 20 s y vuelve = partido nuevo
    s_lastTurf = t;
}

// (21/10) cielo fisico: el mismo modelo de atmosfera que pes_common.hlsli (PESSkyPhys). La DLL integra la luz del cielo
// sobre el hemisferio (superficie horizontal) y publica en 150 su color RELATIVO al del sol (xyz, luminancia 1) y el
// cociente cielo / sol (w = iluminancia horizontal del cielo / iluminancia normal del sol). Se recalcula solo si el sol o
// la turbiedad cambian (el sol se mueve lento con el Daylight Engine).
namespace {
struct V3 { float x, y, z; };
static inline V3 V(float x, float y, float z) { return { x, y, z }; }
static inline float Dot(const V3& a, const V3& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static const float kBR[3] = { 5.802e-6f, 13.558e-6f, 33.1e-6f }, kBO[3] = { 0.650e-6f, 1.881e-6f, 0.085e-6f }, kSunTOA[3] = { 1.1099f, 0.9762f, 0.9125f };
static float AirMass(float sinE) { float e = asinf(std::clamp(sinE, 0.0f, 1.0f)) * 57.29578f; return 1.0f / ((std::max)(sinE, 0.0f) + 0.50572f * powf(e + 6.07995f, -1.6364f)); }
static void SunGround(float sinE, float turb, float out[3]) {
    float m = AirMass(sinE), aod = 0.09f * (std::max)(turb - 1.0f, 0.1f);
    for (int k = 0; k < 3; k++) out[k] = kSunTOA[k] * expf(-(kBR[k] * 8000.0f + aod + kBO[k] * 15000.0f) * m);
}
static void SkyPhys(V3 d, const V3& s, float turb, int N, float out[3]) {
    const float Re = 6360e3f, Ra = 6460e3f, HR = 8000.0f, HM = 1200.0f;
    float aod = 0.09f * (std::max)(turb - 1.0f, 0.1f), bMe = aod / HM, bMs = bMe * 0.9f;
    d.y = (std::max)(d.y, 1e-4f); float dn = sqrtf(Dot(d, d)); d = V(d.x / dn, d.y / dn, d.z / dn);
    V3 p0 = V(0, Re + 20.0f, 0);
    float b = Dot(p0, d), c = Dot(p0, p0) - Ra * Ra, tmax = -b + sqrtf((std::max)(b * b - c, 0.0f));
    float mu = Dot(d, s), PR = 0.0596831f * (1 + mu * mu); const float g = 0.8f;
    float PM = 0.1193662f * (1 - g * g) * (1 + mu * mu) / ((2 + g * g) * powf((std::max)(1 + g * g - 2 * g * mu, 1e-4f), 1.5f));
    const float msT[3] = { 0.80f, 1.0f, 1.42f };
    float L[3] = {}, tau[3] = {}, prev = 0;
    for (int i = 0; i < N; i++) {
        float f1 = (i + 1.0f) / N, t1 = tmax * f1 * f1, t = 0.5f * (prev + t1), ds = t1 - prev; prev = t1;
        V3 p = V(p0.x + d.x * t, p0.y + d.y * t, p0.z + d.z * t); float r = sqrtf(Dot(p, p)), h = (std::max)(r - Re, 0.0f);
        float rR = expf(-h / HR), rM = expf(-h / HM);
        float sinE = (p.x * s.x + p.y * s.y + p.z * s.z) / r, m = AirMass(sinE);
        float Ts[3], dtau[3];
        for (int k = 0; k < 3; k++) { dtau[k] = (kBR[k] * rR + bMe * rM) * ds; Ts[k] = sinE > -0.05f ? expf(-(kBR[k] * HR * rR + bMe * HM * rM + kBO[k] * 15000.0f) * m) : 0.0f; }
        float tsL = 0.2126f * Ts[0] + 0.7152f * Ts[1] + 0.0722f * Ts[2];
        float psi = (0.15f + 0.25f * ((std::max)(sinE, 0.0f) + 0.15f)) * 0.1114085f;
        for (int k = 0; k < 3; k++) {
            float Tv = expf(-(tau[k] + 0.5f * dtau[k]));
            L[k] += ((kBR[k] * rR * PR + bMs * rM * PM) * Ts[k] + (kBR[k] * rR + bMs * rM) * tsL * msT[k] * psi) * Tv * ds;
            tau[k] += dtau[k];
        }
    }
    float sg[3]; SunGround(s.y, turb, sg); float sgL = 0.2126f * sg[0] + 0.7152f * sg[1] + 0.0722f * sg[2];
    for (int k = 0; k < 3; k++) out[k] = 3.14159265f * L[k] * kSunTOA[k] / (std::max)(sgL, 1e-6f);
}
// (21/10) reflejos del cielo: panorama del hemisferio superior (32 x 16, elevacion con mapeo v^2 para tener detalle cerca del
// horizonte) en dos capas: 0 = nitida (superficies lisas), 1 = desenfocada con un lobulo coseno^6 que incluye el pasto de abajo
// (superficies asperas). Valores relativos al sol (como PESSkyPhys); el shader multiplica por la luminancia del sol del juego.
// Se publica como recurso con nombre "pes_skyenv" (regla de la composicion: srv = 28 pes_skyenv).
static ID3D11Texture2D* s_envTex = nullptr; static ID3D11ShaderResourceView* s_envSRV = nullptr;
static void BuildSkyEnv(const V3& s, float turb, float skyRatio) {
    if (!g_dev.dev || !g_dev.imm) return;
    const int W = 32, H = 16;
    if (!s_envTex) {
        D3D11_TEXTURE2D_DESC td = {}; td.Width = W; td.Height = H; td.MipLevels = 1; td.ArraySize = 2; td.Format = DXGI_FORMAT_R32G32B32A32_FLOAT;
        td.SampleDesc.Count = 1; td.Usage = D3D11_USAGE_DEFAULT; td.BindFlags = D3D11_BIND_SHADER_RESOURCE;
        if (FAILED(g_dev.dev->CreateTexture2D(&td, nullptr, &s_envTex))) { s_envTex = nullptr; return; }
        if (FAILED(g_dev.dev->CreateShaderResourceView(s_envTex, nullptr, &s_envSRV))) { s_envSRV = nullptr; return; }
        NamedSetSRV("pes_skyenv", s_envSRV);
        Log("cielo fisico: panorama de reflejos %dx%d x2 (pes_skyenv)", W, H);
    }
    static float sharp[H][W][4], blur[H][W][4];
    static V3 dir[H][W]; static float dOm[H];
    for (int j = 0; j < H; j++) {
        float v = (j + 0.5f) / H, el = v * v * 1.5707963f, ce = cosf(el), se = sinf(el);
        dOm[j] = ce * (3.14159265f * v / H) * (6.2831853f / W);
        for (int i = 0; i < W; i++) {
            float az = (i + 0.5f) / W * 6.2831853f - 3.14159265f;
            dir[j][i] = V(ce * cosf(az), se, ce * sinf(az));
            float L[3]; SkyPhys(dir[j][i], s, turb, 12, L);
            for (int k = 0; k < 3; k++) sharp[j][i][k] = L[k]; sharp[j][i][3] = 1.0f;
        }
    }
    const float turf[3] = { 0.10f, 0.17f, 0.05f };
    float gK = (std::max)(s.y, 0.0f) + skyRatio, G[3];
    for (int k = 0; k < 3; k++) G[k] = turf[k] * gK;
    for (int j = 0; j < H; j++) for (int i = 0; i < W; i++) {
        const V3& d = dir[j][i]; float acc[3] = {}, wsum = 0, wg = 0;
        for (int jj = 0; jj < H; jj++) for (int ii = 0; ii < W; ii++) {
            const V3& q = dir[jj][ii];
            float c = Dot(d, q); if (c > 0) { float c2 = c * c, w = c2 * c2 * c2 * dOm[jj]; for (int k = 0; k < 3; k++) acc[k] += sharp[jj][ii][k] * w; wsum += w; }
            float cg = d.x * q.x - d.y * q.y + d.z * q.z;   // el mismo punto espejado bajo el horizonte = pasto
            if (cg > 0) { float c2 = cg * cg; wg += c2 * c2 * c2 * dOm[jj]; }
        }
        float tot = (std::max)(wsum + wg, 1e-6f);
        for (int k = 0; k < 3; k++) blur[j][i][k] = (acc[k] + G[k] * wg) / tot; blur[j][i][3] = 1.0f;
    }
    g_dev.imm->UpdateSubresource(s_envTex, 0, nullptr, sharp, W * 16, W * H * 16);
    g_dev.imm->UpdateSubresource(s_envTex, 1, nullptr, blur, W * 16, W * H * 16);
}
// (23/11 ru34vc) CIELO COMO LUZ (filas 525..533): la luz que el cielo le da a una superficie segun hacia donde mira, como 9
// armonicos esfericos (L2, Ramamoorthi y Hanrahan 2001) ya convolucionados con el coseno: E(n) = sum c_i Y_i(n). Sale del mismo
// modelo de atmosfera (SkyPhys) + el pasto de abajo (el sol y el cielo rebotando en la cancha) + las tribunas que tapan el
// horizonte (y525 grados). Se arma en un marco atado al sol: y arriba, x hacia el sol por el piso, z al costado (el cielo es
// simetrico respecto del plano vertical del sol, asi el shader no necesita el rumbo del mundo). Colores RELATIVOS al sol
// (como 150): el shader multiplica por el color del sol del juego. Se recalcula solo cuando el sol se mueve (junto con 150).
// 527..533 = 27 coeficientes (rgb de c0..c8 seguidos), w de 533 = 1 valido. 0 = sin dato (noche, nublado: el shader usa lo de antes).
static float s_shRow[7][4] = {};
static struct { bool ok; V3 s; float turb, skyRatio, sref[3]; int ver; } s_psk = {};   // (15/12) lo que usa la luz de ambiente por jugador (655)
static void BuildSkySH(const V3& s, float turb, float skyRatio, const float sgE[3], const float sgZ[3], float atmo, float standDeg, float groundK) {
    float c[9][3] = {};
    const int NT = 12, NP = 24;               // hemisferio de arriba: 288 direcciones con el modelo de atmosfera
    float cosEl = sqrtf((std::max)(1.0f - s.y * s.y, 0.0f));
    V3 sf = V(cosEl, s.y, 0.0f);              // el sol en el marco del sol
    float hb = std::clamp(standDeg, 0.0f, 40.0f) * 0.01745329f;   // tribunas: tapan desde el horizonte hasta hb
    float gk = std::clamp(groundK, 0.0f, 2.0f);
    // luz que llega al piso (sol + cielo), relativa al sol normal: el pasto la devuelve con su albedo (verde) y las tribunas con un gris oscuro
    float Eg = (std::max)(s.y, 0.0f) + skyRatio;   // skyRatio = iluminancia horizontal del cielo / sol normal (res[3])
    const float turfA[3] = { 0.10f, 0.17f, 0.05f }, standA[3] = { 0.12f, 0.12f, 0.13f };
    auto add = [&](const V3& d, const float L[3], float dw) {
        float x = d.x, y = d.y, z = d.z;
        float Y[9] = { 0.282095f, 0.488603f * y, 0.488603f * z, 0.488603f * x, 1.092548f * x * y, 1.092548f * y * z,
                       0.315392f * (3.0f * y * y - 1.0f), 1.092548f * x * z, 0.546274f * (x * x - z * z) };
        for (int i = 0; i < 9; i++) for (int k = 0; k < 3; k++) c[i][k] += L[k] * Y[i] * dw;
    };
    for (int hemi = 0; hemi < 2; hemi++)
        for (int i = 0; i < NT; i++) {
            float th = (i + 0.5f) / NT * 1.5707963f, st = sinf(th), ct = cosf(th);   // th desde el cenit (o el nadir)
            float dw = st * (1.5707963f / NT) * (6.2831853f / NP);
            for (int j = 0; j < NP; j++) {
                float ph = (j + 0.5f) / NP * 6.2831853f;
                V3 d = V(st * cosf(ph), hemi == 0 ? ct : -ct, st * sinf(ph));
                float L[3];
                if (hemi == 0) {
                    float el = 1.5707963f - th;
                    if (el < hb) { for (int k = 0; k < 3; k++) L[k] = standA[k] * Eg / 3.14159265f * 0.6f; }   // tribuna (parte en su propia sombra)
                    else { SkyPhys(d, sf, turb, 12, L); for (int k = 0; k < 3; k++) L[k] *= 0.31830989f; }   // SkyPhys trae pi x radiancia (ver acc / pi en 150)
                } else {
                    for (int k = 0; k < 3; k++) L[k] = turfA[k] * Eg / 3.14159265f * gk;   // la cancha
                }
                add(d, L, dw);
            }
        }
    const float A[9] = { 3.14159265f, 2.0943951f, 2.0943951f, 2.0943951f, 0.785398f, 0.785398f, 0.785398f, 0.785398f, 0.785398f };
    float out[28] = {};
    for (int i = 0; i < 9; i++) for (int k = 0; k < 3; k++) {
        float sref = sgE[k] + (sgZ[k] - sgE[k]) * atmo;               // relativo al color del sol (como 150)
        out[i * 3 + k] = c[i][k] * A[i] / (std::max)(sref, 1e-6f);
    }
    out[27] = 1.0f;
    for (int r = 0; r < 7; r++) for (int k = 0; k < 4; k++) s_shRow[r][k] = out[r * 4 + k];
    static double lastLog = -1e9; double now = (double)GetTickCount64() * 0.001;
    if (now - lastLog > 60.0) { lastLog = now;
        auto E = [&](float x, float y, float z) {   // luminancia de E(n)
            float Y[9] = { 0.282095f, 0.488603f * y, 0.488603f * z, 0.488603f * x, 1.092548f * x * y, 1.092548f * y * z,
                           0.315392f * (3.0f * y * y - 1.0f), 1.092548f * x * z, 0.546274f * (x * x - z * z) };
            float e[3] = {}; for (int i = 0; i < 9; i++) for (int k = 0; k < 3; k++) e[k] += out[i * 3 + k] * Y[i];
            return 0.2126f * e[0] + 0.7152f * e[1] + 0.0722f * e[2]; };
        Log("cielo como luz: sol a %.1f grados, tribunas %.0f grados, E arriba %.3f, de costado hacia el sol %.3f, de espaldas al sol %.3f, al costado %.3f, abajo %.3f (relativo al sol)",
            asinf(std::clamp(s.y, -1.0f, 1.0f)) * 57.29578f, hb * 57.29578f, E(0, 1, 0), E(1, 0, 0), E(-1, 0, 0), E(0, 0, 1), E(0, -1, 0)); }
}
// p150: x y z = color del cielo relativo al sol (luminancia 1), w = cielo horizontal / sol normal. 0 = sin dato
static void UpdatePhysSky(float (*p)[4]) {
    static float last[7] = { -9, -9, -9, -9, -9, -9, -9 }; static float res[4] = {};
    bool sunny = p[114][3] > 0.5f; const float* SW = p[312][3] > 0.5f ? p[312] : p[111];   // (26/10) sol estable (no gira en las repeticiones)
    float sx = SW[0], sy = SW[1], sz = SW[2];
    if (!sunny || sy < 0.017f) { for (int k = 0; k < 4; k++) p[150][k] = 0.0f; for (int r = 0; r < 7; r++) for (int k = 0; k < 4; k++) p[527 + r][k] = 0.0f; s_psk.ok = false; return; }
    float turb = p[121][1] > 0.5f ? p[121][1] : 2.5f;
    float atmo = p[121][0] > 0.5f ? std::clamp(p[121][2] > 0.0f ? p[121][2] : 1.0f, 0.0f, 1.0f) : 0.0f;   // con el color fisico del sol (x121) prendido
    if (fabsf(sx - last[0]) + fabsf(sy - last[1]) + fabsf(sz - last[2]) > 0.002f || fabsf(turb - last[3]) > 0.01f || fabsf(atmo - last[4]) > 0.01f
        || fabsf(p[525][1] - last[5]) > 0.01f || fabsf(p[525][2] - last[6]) > 0.01f) {
        last[0] = sx; last[1] = sy; last[2] = sz; last[3] = turb; last[4] = atmo; last[5] = p[525][1]; last[6] = p[525][2];
        V3 s = V(sx, sy, sz);
        float acc[3] = {}; const int NT = 8, NP = 16;
        for (int i = 0; i < NT; i++) {
            float th = (i + 0.5f) / NT * 1.5707963f, st = sinf(th), ct = cosf(th);
            for (int j = 0; j < NP; j++) {
                float ph = (j + 0.5f) / NP * 6.2831853f; float L[3];
                SkyPhys(V(st * cosf(ph), ct, st * sinf(ph)), s, turb, 12, L);
                float w = ct * st * (1.5707963f / NT) * (6.2831853f / NP);
                for (int k = 0; k < 3; k++) acc[k] += L[k] * w;
            }
        }
        // acc = iluminancia horizontal del cielo relativa a la del sol normal en el suelo (luminancia de "sol" = 1)
        float skyL = 0.2126f * acc[0] + 0.7152f * acc[1] + 0.0722f * acc[2];
        // el sol de referencia: el del suelo a esta altura; con x121 el juego ya tine el sol por altura sobre un color "de
        // mediodia", asi que el cielo se mide contra el sol alto
        float sgE[3], sgZ[3]; SunGround(sy, turb, sgE); SunGround(0.94f, turb, sgZ);
        float rel[3];
        for (int k = 0; k < 3; k++) { float sref = sgE[k] + (sgZ[k] - sgE[k]) * atmo; rel[k] = (acc[k] / (std::max)(skyL, 1e-6f)) / (std::max)(sref, 1e-6f); }
        float rl = 0.2126f * rel[0] + 0.7152f * rel[1] + 0.0722f * rel[2];
        for (int k = 0; k < 3; k++) res[k] = rel[k] / (std::max)(rl, 1e-6f);
        res[3] = skyL / 3.14159265f;   // iluminancia del cielo / del sol
        BuildSkyEnv(s, turb, res[3]);
        BuildSkySH(s, turb, res[3], sgE, sgZ, atmo, p[525][1], p[525][2]);
        s_psk.s = s; s_psk.turb = turb; s_psk.skyRatio = res[3]; s_psk.ver++;
        for (int k = 0; k < 3; k++) s_psk.sref[k] = sgE[k] + (sgZ[k] - sgE[k]) * atmo;
    }
    s_psk.ok = true;
    for (int k = 0; k < 4; k++) p[150][k] = res[k];
    for (int r = 0; r < 7; r++) for (int k = 0; k < 4; k++) p[527 + r][k] = s_shRow[r][k];
}
// (15/12 tc7k1c, Agustin: "enfocarnos en la iluminacion global ... aprovechar lo que ya tenemos para mejorar su integracion") 655 LUZ DE
// AMBIENTE POR JUGADOR. Lo medido en sus pruebas de hoy: el rebote en pantalla (SSGI) no le llega a la cara en un primer plano (el pasto
// esta fuera de cuadro) y la luz de ambiente del jugador a la sombra es la del juego, gris y pareja, con el cielo del mod sumado al 3 %.
// Aca cada jugador cercano tiene su propia sonda de luz, como las sondas de Unreal / Unity / EA FC: 9 armonicos esfericos (L2, ya
// convolucionados con el coseno, como 527..533) del cielo fisico (SkyPhys, el mismo de 150 / 525) y de las TRIBUNAS vistas desde donde
// esta parado (en un corner la tribuna de al lado tapa mucho mas cielo de ese lado que en el medio de la cancha). El pasto de abajo lo
// pone la composicion con la sombra real del suelo alrededor del jugador (mapa de sombras del sol). La composicion (619b) usa la sonda
// para REPARTIR la luz de ambiente del juego (misma energia, el medidor de exposicion no cambia): mas luz y mas celeste en lo que mira
// al cielo, verde del pasto al sol en lo que mira abajo, menos del lado de la tribuna. En el MUNDO (y arriba), colores relativos al sol.
//   655 (ini): x fuerza del reparto (0 = 1), y lado de la tribuna (0 = 1), z 1 = deja tambien el cielo / pasto / ambiente de piel de
//              antes (47, 42, 259; 0 = la sonda los reemplaza en el jugador), w 1 = apagado. Fila vacia = prendido
//   656 (DLL): x cantidad de sondas, y luz del piso al sol (sol.y + cielo), z cielo / sol, w 1 valido
//   657 + 8 i (DLL): 7 filas con los 27 coeficientes (rgb de c0..c8 seguidos; w de la septima = 1) y la octava = centro en el mundo + radio
static const int kPrbMax = 8, kPrbRow = 657;
static void UpdatePlayerSkySH(float (*p)[4]) {
    float* I = p[656]; I[0] = I[1] = I[2] = I[3] = 0.0f;
    const float* U = p[655];
    if (U[3] > 0.5f || !s_psk.ok || p[533][3] < 0.5f) return;
    static const int NT = 12, NP = 24;
    static float Ls[NT][NP][3]; static int gridVer = -1;
    if (gridVer != s_psk.ver) {   // el cielo (sin el sol) en una grilla del hemisferio, en el mundo: solo cuando el sol se mueve
        gridVer = s_psk.ver;
        for (int i = 0; i < NT; i++) { float th = (i + 0.5f) / NT * 1.5707963f, st = sinf(th), ct = cosf(th);
            for (int j = 0; j < NP; j++) { float ph = (j + 0.5f) / NP * 6.2831853f; float L[3];
                SkyPhys(V(st * cosf(ph), ct, st * sinf(ph)), s_psk.s, s_psk.turb, 12, L);
                for (int k = 0; k < 3; k++) Ls[i][j][k] = L[k] * 0.31830989f; } }   // SkyPhys trae pi x radiancia
    }
    std::vector<float> S; int sf = -1;
    if (!NamedCBRead("SceneCB", S, &sf) || S.size() < 88 || NamedAge("SceneCB") > 3) return;
    const float* eye = &S[80];
    static CharInfo ci[kCharSlots]; static bool alive[kCharSlots];
    CharSnapshot(ci, alive);
    struct Cand { float c[3], d; };
    std::vector<Cand> cand;
    for (int sl = 0; sl < kCharSlots; sl++) {
        if (!alive[sl] || !ci[sl].node) continue;
        float pos[3]; if (!CharNodeWorldPos(ci[sl].node, pos)) continue;
        if (!(fabsf(pos[0]) < 400.0f && fabsf(pos[1]) < 60.0f && fabsf(pos[2]) < 400.0f)) continue;
        Cand c; c.c[0] = pos[0]; c.c[1] = pos[1] + 1.1f; c.c[2] = pos[2];
        const float ex = c.c[0] - eye[0], ey = c.c[1] - eye[1], ez = c.c[2] - eye[2];
        c.d = sqrtf(ex * ex + ey * ey + ez * ez);
        if (c.d < 80.0f) cand.push_back(c);
    }
    std::sort(cand.begin(), cand.end(), [](const Cand& a, const Cand& b) { return a.d < b.d; });
    const int n = (std::min)((int)cand.size(), kPrbMax);
    // tribunas: la misma altura que el cielo como luz (y525 grados vistos desde el medio de la cancha a la tribuna de costado, 42 m)
    const float standDeg = std::clamp(p[525][1], 0.0f, 40.0f);
    const float Hst = 42.0f * tanf(standDeg * 0.01745329f);
    const float Bx = 60.0f, Bz = 42.0f;   // donde empiezan las tribunas (media cancha + el borde, x a lo largo)
    const float Eg = (std::max)(s_psk.s.y, 0.0f) + s_psk.skyRatio;
    const float sideK = U[1] > 0.0f ? std::clamp(U[1], 0.0f, 2.0f) : 1.0f;
    const float standA[3] = { 0.12f, 0.12f, 0.13f };
    const float A[9] = { 3.14159265f, 2.0943951f, 2.0943951f, 2.0943951f, 0.785398f, 0.785398f, 0.785398f, 0.785398f, 0.785398f };
    for (int pi = 0; pi < n; pi++) {
        const Cand& cd = cand[pi];
        float c[9][3] = {};
        for (int i = 0; i < NT; i++) {
            const float th = (i + 0.5f) / NT * 1.5707963f, st = sinf(th), ct = cosf(th), el = 1.5707963f - th;
            const float dw = st * (1.5707963f / NT) * (6.2831853f / NP);
            for (int j = 0; j < NP; j++) {
                const float ph = (j + 0.5f) / NP * 6.2831853f, cp = cosf(ph), sp = sinf(ph);
                // distancia horizontal hasta la tribuna en esta direccion (rectangulo alrededor de la cancha)
                float tx = 1e9f, tz = 1e9f;
                if (cp > 1e-4f) tx = (Bx - cd.c[0]) / cp; else if (cp < -1e-4f) tx = (-Bx - cd.c[0]) / cp;
                if (sp > 1e-4f) tz = (Bz - cd.c[2]) / sp; else if (sp < -1e-4f) tz = (-Bz - cd.c[2]) / sp;
                const float dist = (std::max)((std::min)(tx, tz), 2.0f);
                const float stEl = atanf((std::max)(Hst - cd.c[1], 0.0f) / dist) * (sideK > 1.0f ? 1.0f + 0.5f * (sideK - 1.0f) : sideK);
                float L[3];
                if (el < stEl) {   // tribuna. (23/12 tc7k1c) la de enfrente del sol le da de lleno y devuelve luz; la del lado del sol esta en su propia sombra (techo)
                    const float nx = tx < tz ? (cp > 0 ? -1.0f : 1.0f) : 0.0f, nz = tx < tz ? 0.0f : (sp > 0 ? -1.0f : 1.0f);   // hacia la cancha
                    const float back = -(nx * s_psk.s.x + nz * s_psk.s.z);                       // > 0 = el sol viene de atras de esa tribuna
                    const float lit = std::clamp(1.0f - 1.2f * back / ((std::max)(s_psk.s.y, 0.0f) + 0.05f), 0.0f, 1.0f);
                    const float nls = (std::max)(0.5f * (nx * s_psk.s.x + nz * s_psk.s.z) + 0.866f * s_psk.s.y, 0.0f);   // gradas a 30 grados
                    for (int k = 0; k < 3; k++) L[k] = standA[k] * (lit * nls * 0.8f + s_psk.skyRatio * 0.6f) / 3.14159265f; }
                else { for (int k = 0; k < 3; k++) L[k] = Ls[i][j][k]; }
                const float x = st * cp, y = ct, z = st * sp;
                const float Y[9] = { 0.282095f, 0.488603f * y, 0.488603f * z, 0.488603f * x, 1.092548f * x * y, 1.092548f * y * z,
                                     0.315392f * (3.0f * y * y - 1.0f), 1.092548f * x * z, 0.546274f * (x * x - z * z) };
                for (int q = 0; q < 9; q++) for (int k = 0; k < 3; k++) c[q][k] += L[k] * Y[q] * dw;
            }
        }
        float out[32] = {};
        for (int q = 0; q < 9; q++) for (int k = 0; k < 3; k++) out[q * 3 + k] = c[q][k] * A[q] / (std::max)(s_psk.sref[k], 1e-6f);
        out[27] = 1.0f;
        for (int r = 0; r < 7; r++) for (int k = 0; k < 4; k++) p[kPrbRow + 8 * pi + r][k] = out[r * 4 + k];
        float* C = p[kPrbRow + 8 * pi + 7]; C[0] = cd.c[0]; C[1] = cd.c[1]; C[2] = cd.c[2]; C[3] = 0.75f;
    }
    for (int pi = n; pi < kPrbMax; pi++) p[kPrbRow + 8 * pi + 7][3] = 0.0f;
    I[0] = (float)n; I[1] = Eg; I[2] = s_psk.skyRatio; I[3] = n > 0 ? 1.0f : 0.0f;
    static double lastLog = -1e9; const double now = (double)GetTickCount64() * 0.001;
    if (n > 0 && now - lastLog > 30.0) { lastLog = now;
        const float* r0 = p[kPrbRow]; const float* r1 = p[kPrbRow + 1];
        const float up = 0.2126f * (r0[0] * 0.282095f + r0[3] * 0.488603f) + 0.7152f * (r0[1] * 0.282095f + r1[0] * 0.488603f) + 0.0722f * (r0[2] * 0.282095f + r1[1] * 0.488603f);
        const float av = 0.282095f * (0.2126f * r0[0] + 0.7152f * r0[1] + 0.0722f * r0[2]);
        Log("luz de ambiente por jugador (655): %d sondas; la mas cercana en (%.1f, %.1f, %.1f): cielo arriba %.3f, promedio %.3f (relativo al sol); piso al sol %.3f, tribunas %.1f m",
            n, cand[0].c[0], cand[0].c[1], cand[0].c[2], up, av, Eg, Hst); }
}
} // namespace
ID3D11ShaderResourceView* SkyEnvSRV() { return s_envSRV; }   // (23/11 ru34vc h) tambien para el cielo dibujado (domo 9adf, t28)

// ---------------------------------------------------------------- (13/11 tanda 2) fila 498: movimiento de la CAMARA (no va al ini)
// Cuanto se corre la imagen por la camara entre dos cuadros, en px por cuadro a 1080 lineas: x / y = el centro de la pantalla (ndc: x a la
// derecha, y arriba), z = el mayor de una grilla de 3 x 3 (ndc +-0.7), w = 1 valida (0 = sin cuadro anterior, copias a mas de 3 cuadros, corte
// de camara, menos de 5 puntos o un salto imposible). Sin el viento, los jugadores ni la pelota: la leen 18afff (x436) y la pasada final
// 0f5c2b99 (w454) en vez de la velocidad por pixel, que en las hojas tambien es el viento. La vista sale de m_projectionView y m_projection
// (V = P^-1 PV, el mismo armado que headshadow.cpp: w = z, z positiva hacia adelante), no de m_view ni de m_eyepos (no coincidian con la
// proyeccion). Cada punto de la grilla se lleva al suelo (y = 0, hasta 150 m; sin suelo, a 40 m), se proyecta con la camara del cuadro
// anterior y la diferencia en ndc pasa a pixeles. Se ignoran P2 / P6 / P3 / P7 (jitter del TAA y corrimientos del centro).
// Prueba en el log cada 10 s (puntos validos, ida y vuelta con la camara de este cuadro < 1e-3, y la velocidad del TAA en el centro: en un
// paneo de mas de 3 px tiene que tener el mismo signo por eje y |v| = |centro| x alto / 1080 +- 20 %; si el signo no da, se corrige ACA)
static void CamaraFrame(float (*p)[4], double t) {
    static bool havePrev = false; static int lastSf = -1;
    static float VVp[3][4] = {}, P0p = 1.0f, P5p = 1.0f;
    static float logC[2] = {}, logMax = 0.0f, logRt = 0.0f; static int logN = 0;   // ultimo calculo (log)
    static double logT = 0.0, pendT = -1.0; static bool tvArmed = false;   // tvArmed: se pidio el texel en esta prueba
    float* o = p[498];
    std::vector<float> S; int sf = -1;
    const bool ok = NamedCBRead("SceneCB", S, &sf) && S.size() >= 88 && sf >= 0;
    const int age = NamedAge("SceneCB");
    if (!ok || age < 0 || age > 3) { o[0] = o[1] = o[2] = o[3] = 0.0f; havePrev = false; lastSf = -1; if (pendT >= 0.0) TaaVelProbeCancel(); pendT = -1.0; return; }
    if (sf != lastSf) {   // copia nueva de SceneCB (si es la misma, queda lo de antes)
        const float* PV = &S[0]; const float* P = &S[16];
        { g_camSeq.fetch_add(1, std::memory_order_acq_rel); for (int i = 0; i < 16; i++) g_camPV[i].store(PV[i], std::memory_order_relaxed);   // (23/11 8z607v) para la banca
          g_camT.store(t, std::memory_order_relaxed); g_camSeq.fetch_add(1, std::memory_order_acq_rel); }
        float VV[3][4];
        for (int i = 0; i < 4; i++) {
            VV[2][i] = PV[12 + i];
            VV[0][i] = (PV[i] - P[2] * PV[12 + i] - (i == 3 ? P[3] : 0.0f)) / (fabsf(P[0]) > 1e-6f ? P[0] : 1e-6f);
            VV[1][i] = (PV[4 + i] - P[6] * PV[12 + i] - (i == 3 ? P[7] : 0.0f)) / (fabsf(P[5]) > 1e-6f ? P[5] : 1e-6f);
        }
        const float P0 = P[0], P5 = P[5];
        // R = 3 x 3 de la vista, tv = su columna 3: R^-1 por la adjunta (puede ser un reflejo, det -1) y el ojo en el mundo = -R^-1 tv
        const float a = VV[0][0], b = VV[0][1], c = VV[0][2], d = VV[1][0], e = VV[1][1], f = VV[1][2], g = VV[2][0], h = VV[2][1], k = VV[2][2];
        const float cA = e * k - f * h, cB = f * g - d * k, cC = d * h - e * g, det = a * cA + b * cB + c * cC;
        const bool can = std::isfinite(det) && fabsf(det) > 1e-8f && fabsf(P0) > 1e-6f && fabsf(P5) > 1e-6f;
        const int gap = sf - lastSf;
        int n = 0; float cx = 0.0f, cy = 0.0f, mx = 0.0f, rt = 0.0f; bool cOk = false;
        if (can) {
            const float id = 1.0f / det;
            const float Ri[3][3] = { { cA * id, (c * h - b * k) * id, (b * f - c * e) * id },
                                     { cB * id, (a * k - c * g) * id, (c * d - a * f) * id },
                                     { cC * id, (b * g - a * h) * id, (a * e - b * d) * id } };
            const float tv[3] = { VV[0][3], VV[1][3], VV[2][3] };
            float eye[3]; for (int r = 0; r < 3; r++) eye[r] = -(Ri[r][0] * tv[0] + Ri[r][1] * tv[1] + Ri[r][2] * tv[2]);
            const float ax = 0.5f * 1080.0f * fabsf(P5 / P0), ay = 0.5f * 1080.0f;   // ndc -> px a 1080 lineas (ancho = 1080 x aspecto)
            for (int j = 0; j < 3; j++) for (int i = 0; i < 3; i++) {
                const float gx = -0.7f + 0.7f * (float)i, gy = -0.7f + 0.7f * (float)j;
                const float dv[3] = { gx / P0, gy / P5, 1.0f };   // rayo en la vista (adelante = +z)
                float dw[3]; for (int r = 0; r < 3; r++) dw[r] = Ri[r][0] * dv[0] + Ri[r][1] * dv[1] + Ri[r][2] * dv[2];   // en el mundo
                const float tt = (dw[1] < -1e-3f && eye[1] > 0.0f) ? (std::min)(-eye[1] / dw[1], 150.0f) : 40.0f;
                const float W[3] = { eye[0] + tt * dw[0], eye[1] + tt * dw[1], eye[2] + tt * dw[2] };
                { const float qx = VV[0][0] * W[0] + VV[0][1] * W[1] + VV[0][2] * W[2] + VV[0][3];   // ida y vuelta: con esta camara da g
                  const float qy = VV[1][0] * W[0] + VV[1][1] * W[1] + VV[1][2] * W[2] + VV[1][3];
                  const float qz = VV[2][0] * W[0] + VV[2][1] * W[1] + VV[2][2] * W[2] + VV[2][3];
                  const float er = qz > 1e-4f ? (std::max)(fabsf(P0 * qx / qz - gx), fabsf(P5 * qy / qz - gy)) : 1.0f;
                  rt = (std::max)(rt, std::isfinite(er) ? er : 1.0f); }
                if (!havePrev) continue;
                const float vx = VVp[0][0] * W[0] + VVp[0][1] * W[1] + VVp[0][2] * W[2] + VVp[0][3];
                const float vy = VVp[1][0] * W[0] + VVp[1][1] * W[1] + VVp[1][2] * W[2] + VVp[1][3];
                const float vz = VVp[2][0] * W[0] + VVp[2][1] * W[1] + VVp[2][2] * W[2] + VVp[2][3];
                if (!(vz > 0.05f)) continue;   // detras de la camara anterior
                const float dx = (gx - P0p * vx / vz) * ax, dy = (gy - P5p * vy / vz) * ay;
                if (!std::isfinite(dx) || !std::isfinite(dy)) continue;
                n++; mx = (std::max)(mx, sqrtf(dx * dx + dy * dy));
                if (i == 1 && j == 1) { cx = dx; cy = dy; cOk = true; }
            }
        }
        const float gk = (gap >= 1 && gap <= 3) ? 1.0f / (float)gap : 0.0f;   // copias a 2-3 cuadros: por cuadro
        cx *= gk; cy *= gk; mx *= gk;
        // corte de camara (camhook.cpp) entre las dos copias: la copia sf es de hace lagP Presents (anillo de 1-3) y x160 (cuadros desde el
        // corte) se escribe despues de esta funcion, vale lo del Present anterior. Un corte en el cuadro C cae en este par si sf - C esta en
        // 1..gap, o sea x160 = lagP + (sf - C) - 1 < lagP + gap; + 1 por si el gancho de la camara va un cuadro antes que SceneCB. Antes
        // (x160 < 2) con copias de 2-3 cuadros de atraso el par del corte no se marcaba. Marca de mas uno o dos cuadros despues (sin dano)
        const int lagP = PresentNo() - sf;
        const bool cut = p[160][3] > 0.5f && p[160][0] < (float)(lagP + gap + 1);
        const bool valid = can && havePrev && gk > 0.0f && !cut && n >= 5 && cOk && mx < 500.0f;
        o[0] = valid ? cx : 0.0f; o[1] = valid ? cy : 0.0f; o[2] = valid ? mx : 0.0f; o[3] = valid ? 1.0f : 0.0f;
        logC[0] = cx; logC[1] = cy; logMax = mx; logRt = rt; logN = n;
        if (can) { memcpy(VVp, VV, sizeof(VVp)); P0p = P0; P5p = P5; havePrev = true; } else havePrev = false;
        lastSf = sf;
    }
    // prueba cada 10 s: se pide la velocidad del TAA en el centro y se anota cuando llega (2-3 Presents despues; sin TAA, a 3 s sin dato)
    if (pendT < 0.0 && t - logT >= 10.0) {
        logT = t; pendT = t;
        // sin copia de TaaCB todavia (la primera prueba: la copia recien se pide) no se pide el texel: con escala 1 y resolucion dinamica no
        // seria el centro. Queda para la prueba siguiente (esa copia ya esta)
        float sc = 1.0f; std::vector<float> Y; tvArmed = NamedCBRead("TaaCB", Y);
        if (tvArmed && Y.size() >= 48 && Y[44] > 0.0f) sc = Y[44];   // cb5[11].x del TAA: escala de la uv
        if (tvArmed) TaaVelProbeArm(sc);
    }
    if (pendT >= 0.0) {
        float tv[2] = {}, hAct = 0.0f; int fmt = 0; const bool got = tvArmed && TaaVelProbeRead(tv, &hAct, &fmt);
        if (got || !tvArmed || t - pendT > 3.0) {
            pendT = -1.0;
            if (!got) TaaVelProbeCancel();   // sin esto, una copia tardia salia en la prueba siguiente como si fuera de ese momento
            char ex[160];
            if (!got) snprintf(ex, sizeof(ex), "sin dato (%s)", tvArmed ? "sin dibujo del TAA" : "sin copia de TaaCB");
            else if (hAct > 0.5f) snprintf(ex, sizeof(ex), "de %.0f lineas = (%.2f, %.2f) a 1080, formato %d", hAct, tv[0] * 1080.0f / hAct, tv[1] * 1080.0f / hAct, fmt);
            else snprintf(ex, sizeof(ex), "formato %d", fmt);
            Log("camara: centro (%.2f, %.2f) px, max %.2f px, valida %d, puntos %d/9, ida y vuelta %.1e | TAA centro (%.2f, %.2f) px %s",
                logC[0], logC[1], logMax, o[3] > 0.5f ? 1 : 0, logN, logRt, tv[0], tv[1], ex);
        }
    }
}

void UpdateTimeParams() {
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    double t = Now();
    if (s_matchStart < -1e8) s_matchStart = t;
    auto& p = g_cfg.live;
    p[406][3] = HairFwdActive() ? 1.f : 0.f;   // (08/11 y) w406 = la pasada propia del pelo dibujo hace < 0.5 s (la lee pes_brow_ps)
    // minutos reales de partido (sudor). (24/10 g) fuera del partido (menus, editor: sin cancha hace 15 s) vale 0: antes seguia
    // contando desde que se abrio el juego y en el editor la camiseta y la piel salian transpiradas
    p[10][0] = (t - s_lastTurf) < 15.0 ? float((t - s_matchStart) / 60.0) : 0.0f;
    p[23][3] = p[23][2];                            // viento del pelo: tiempo anterior
    p[23][2] = float(fmod(t, 10000.0));             // tiempo actual
    p[24][1] = (t - s_lastTurf) < 2.0 ? 1.0f : 0.0f; // en partido
    p[93][3] = (t - s_lastTurf) < 15.0 ? 1.0f : 0.0f; // 19/10: en partido (tolerante): primeros planos sin cancha a la vista siguen contando
    p[255][3] = (t - s_lastTurf) < 15.0 ? 0.0f : 1.0f; // (25/10) escena de menu (editor, presentacion): la fisica de la ropa no recibe empujes por movimiento
    p[257][0] = (float)PresentNo();                     // (25/10) numero de cuadro: el cuerpo real (cuerpo.cpp) y la fisica de la ropa lo comparan
    // (08/11) escudos por equipo -> PS de la camiseta (pes_prints.hlsli). 398 / 399 = local / visitante: xyz color 1 de la
    // camiseta en lineal, w = escudo + 1 (0 sin dato, 1 impreso, 2 bordado; 0 tambien = DLL vieja que no llena la fila);
    // 400 / 401 = color 2. No estan en el ini: no se guardan.
    { const MatchInfo& m = g_cfg.match;
      auto lin = [](float c) { return c < 0.0f ? -1.0f : powf(c, 2.2f); };
      const float* cs[4] = { m.homeC1, m.awayC1, m.homeC2, m.awayC2 };
      for (int i = 0; i < 4; i++) for (int j = 0; j < 3; j++) p[398 + i][j] = m.known ? lin(cs[i][j]) : -1.0f;
      p[398][3] = (m.known && m.homeCrest >= 0) ? float(m.homeCrest + 1) : 0.0f;
      p[399][3] = (m.known && m.awayCrest >= 0) ? float(m.awayCrest + 1) : 0.0f;
      p[400][3] = p[401][3] = 0.0f; }
    // (21/10) reloj de las nubes (157): las nubes y sus sombras avanzan con el reloj del JUEGO, no con el reloj real: la
    // pausa las congela y la camara lenta de las repeticiones las frena (como la ropa y el pelo). El reloj sale de
    // cPSSystem.m_timeParam.x de la composicion (regla copy_cb = 0 SysCB en PES21FX_rules.ini). Se acumulan solo los
    // avances normales (un salto hacia atras al empezar una repeticion o un salto grande no mueven las nubes). Hasta que ese
    // reloj no se vea avanzar a ritmo normal un par de segundos se usa el reloj real. 157: x tiempo (s), y 1 = lo escribe
    // esta DLL, z ritmo medido (s de juego por s real), w 1 = siguiendo el reloj del juego.
    { static double lastR = -1.0, cloudT = 0.0, logT = 0.0, logR = 0.0; static float lastG[4] = {}, logG[4] = {}; static int good = 0; static bool have = false;
      // (13/11) z157 suavizado: el ritmo solo se mide cuando llega una copia NUEVA de SysCB (una copia repetida daba ritmo 0
      // un cuadro y el desenfoque de 24943e55 se cortaba); se mide sobre el tiempo real juntado desde la copia anterior.
      static int lastFr = -1; static double dRacc = 0.0; static float rateS = 1.0f;
      double dR = lastR < 0 ? 0.0 : std::clamp(t - lastR, 0.0, 0.25); lastR = t;
      dRacc = (std::min)(dRacc + dR, 0.5);
      int fr = -1; std::vector<float> Y; bool ok = NamedCBRead("SysCB", Y, &fr) && Y.size() >= 20;
      double adv = dR; float rate = 1.0f;
      if (ok) {
          float g[4] = { Y[16], Y[17], Y[18], Y[19] };
          if (have) {
              double dG = (double)g[0] - (double)lastG[0];
              if (dR > 1e-4) rate = (float)(dG / dR);
              if (fr != lastFr) { if (dRacc > 1e-4) rateS += ((float)std::clamp(dG / dRacc, 0.0, 1.5) - rateS) * 0.3f; dRacc = 0.0; }
              if (dR > 1e-4 && dG > 0.5 * dR && dG < 2.0 * dR) good = (std::min)(good + 1, 1 << 20);
              if (good > 120) adv = std::clamp(dG, 0.0, 3.0 * dR + 0.02);
          } else { for (int k = 0; k < 4; k++) logG[k] = g[k]; logR = t; }
          for (int k = 0; k < 4; k++) lastG[k] = g[k]; have = true; lastFr = fr;
          if (t - logT >= 30.0) {   // diagnostico: que componente se comporta como reloj del juego
              double w = (std::max)(t - logR, 1e-3);
              Log("reloj: m_timeParam = (%.3f, %.3f, %.3f, %.3f), ritmo en %.0f s = (%.2f, %.2f, %.2f, %.2f), nubes %s, t nubes %.1f s",
                  g[0], g[1], g[2], g[3], w, (g[0] - logG[0]) / w, (g[1] - logG[1]) / w, (g[2] - logG[2]) / w, (g[3] - logG[3]) / w,
                  good > 120 ? "con el reloj del juego" : "con el reloj real (el del juego todavia no se vio avanzar)", cloudT);
              logT = t; logR = t; for (int k = 0; k < 4; k++) logG[k] = g[k];
          }
      }
      // (21/10) cielo del juego (domo 9adf9d46, regla copy_cb = 4 SkyMatCB): si se dibujo hace poco, el sol y las nubes
      // volumetricas van dentro de el (w159) y el tonemap no los repite
      { int age = NamedAge("SkyMatCB"); p[159][3] = (age >= 0 && age <= 30) ? 1.0f : 0.0f;
        static double skyLogT = 0.0;
        if (age >= 0 && age <= 30 && t - skyLogT >= 30.0) { skyLogT = t; std::vector<float> K;
          if (NamedCBRead("SkyMatCB", K) && K.size() >= 16) {
              float ax = K[12], ay = K[13], az = K[14], bx = p[111][0], by = p[111][1], bz = p[111][2];
              float na = sqrtf(ax * ax + ay * ay + az * az), nb = sqrtf(bx * bx + by * by + bz * bz);
              float ang = (na > 1e-4f && nb > 1e-4f) ? acosf(std::clamp((ax * bx + ay * by + az * bz) / (na * nb), -1.0f, 1.0f)) * 57.2958f : -1.0f;
              // (13/12 tc7k1c) prueba decisiva de la cuenta del sol en mundo (09/12: la decompilacion dice que en la composicion m_view es
              // camara -> mundo, o sea mundo = M l con M por filas; la fila 111 usa M^T l). Con la misma luz y la misma camara se anotan
              // las dos: la que coincida con el sol del archivo del cielo en el juego normal (sin cinematicas) es la correcta.
              float alt = -1.0f, cx = 0, cy = 0, cz = 0; float m1 = 0, m4 = 0;   // (13/12 e) sin rolido el eje derecho de la camara no tiene altura: M[4] ~ 0 si las columnas son los ejes (camara real), M[1] ~ 0 si son las filas
              { std::vector<float> L2, S2; int lf2 = -1, sf2 = -2;
                if (NamedCBRead("LightCB", L2, &lf2) && L2.size() >= 4 && NamedCBRead("SceneCB", S2, &sf2) && S2.size() >= 44 && lf2 == sf2) {
                    float lx = L2[0], ly = L2[1], lz = L2[2]; const float* M = &S2[32]; m1 = M[1]; m4 = M[4];
                    cx = M[0] * lx + M[1] * ly + M[2] * lz; cy = M[4] * lx + M[5] * ly + M[6] * lz; cz = M[8] * lx + M[9] * ly + M[10] * lz;
                    float cn = sqrtf(cx * cx + cy * cy + cz * cz);
                    if (cn > 1e-6f) { cx /= cn; cy /= cn; cz /= cn; if (cy < 0) { cx = -cx; cy = -cy; cz = -cz; }
                        if (na > 1e-4f) alt = acosf(std::clamp((ax * cx + ay * cy + az * cz) / na, -1.0f, 1.0f)) * 57.2958f; } } }
              Log("cielo: sol del archivo del cielo (%.3f, %.3f, %.3f) | sol de la luz (%.3f, %.3f, %.3f) | diferencia %.1f grados | con M por filas (%.3f, %.3f, %.3f) diferencia %.1f grados | camara M[1] %.3f M[4] %.3f%s",
                  ax, ay, az, bx, by, bz, ang, cx, cy, cz, alt, m1, m4, alt < 0.0f ? " (sin la misma luz y camara)" : "");
          } } }
      // (23/11 8z607v v7d) relojes crudos para los suplentes (banca.cpp, hilo del juego): x de la composicion y x de la piel de la cara
      // (SysCBP), con el numero de cuadro de la copia; en la repeticion el de la composicion quedo quieto (log 23/11 06:50)
      if (ok) { g_clkComp.store(Y[16], std::memory_order_relaxed); g_clkCompZ.store(Y[18], std::memory_order_relaxed); g_clkCompN.fetch_add(fr != g_clkCompF ? 1u : 0u, std::memory_order_relaxed); g_clkCompF = fr; }
      { std::vector<float> P; int pf = -1;
        if (NamedCBRead("SysCBP", P, &pf) && P.size() >= 20) {
            g_clkPlayer.store(P[16], std::memory_order_relaxed); if (pf != g_clkPlayerF) g_clkPlayerN.fetch_add(1u, std::memory_order_relaxed); g_clkPlayerF = pf;
            static double plog = 0.0; if (t - plog >= 30.0) { plog = t; Log("reloj de los jugadores (piel de la cara): m_timeParam = (%.3f, %.3f, %.3f, %.3f)", P[16], P[17], P[18], P[19]); }
        } }
      cloudT += adv; if (cloudT > 100000.0) cloudT -= 100000.0;
      p[157][0] = (float)cloudT; p[157][1] = 1.0f; p[157][2] = (good > 120) ? rateS : 1.0f; p[157][3] = (good > 120) ? 1.0f : 0.0f; }
    CamaraFrame(p, t);   // (13/11 tanda 2) fila 498: movimiento de la camara (x436 de 18afff, w454 de la pasada final)
    { extern float g_tongueTap; p[396][2] = std::clamp(g_tongueTap, 0.0f, 1.0f); }
    { extern float g_ownSmileEng; p[391][3] = std::clamp(g_ownSmileEng, 0.0f, 1.0f); }   // (09/11 e) sonrisa medida de la cara esculpida (exprbones.cpp); w391 la escribe la DLL   // (09/11 d) lengua contra el paladar (exprbones.cpp); z396 reservada, nunca se guarda
    // 19/10: pupila reactiva: brillo de la escena por la luz del sol/focos (m_lightColor0 de cPSLight), adaptado en el tiempo
    // como una pupila real (se contrae rapido, ~0.4 s; se dilata lento, ~3 s). x93 brillo adaptado 0 (noche) .. 1 (sol pleno)
    { static double lastT = t; static float adapt = 0.7f; std::vector<float> L; static float s_pupLum = 0.0f, s_pupSun = -1.0f, s_pupB = 0.0f;
      float dt = (float)std::clamp(t - lastT, 0.0, 0.5); lastT = t;
      if (NamedCBRead("LightCB", L) && L.size() >= 8) {
          float lum = 0.2126f * L[4] + 0.7152f * L[5] + 0.0722f * L[6];
          if (lum > 1.0f) {
              float b = std::clamp((log10f(lum) - 2.3f) / 1.6f, 0.0f, 1.0f);   // ~200 (focos) -> 0, ~8000 (sol) -> 1
              // (14/12 68b8mw, Agustin: "la pupila reactiva creo que no detecta bien las luces") la luz del sol / foco principal es
              // la de toda la escena: un jugador a la sombra de la tribuna tenia la pupila de sol pleno. Ahora cuenta cuanta piel
              // visible esta de verdad a esa luz (medidor, mascara de sombra real): toda a la sombra = ~45 % de la luz (cielo y
              // rebote), toda al sol = la luz entera. Sin dato del medidor (menos de 300 puntos de piel) queda como antes.
              float sf = LightMeterSkinSunFrac(); s_pupSun = sf;
              if (sf >= 0.0f) b *= 0.45f + 0.55f * sf;
              s_pupLum = lum; s_pupB = b;
              float tau = b > adapt ? 0.4f : 3.0f;
              adapt += (b - adapt) * std::min(1.0f, dt / tau);
          }
      }
      p[93][0] = adapt;
      static double plog = -100.0;
      if (t - plog >= 30.0) { plog = t; Log("pupila: luz principal %.0f, piel a esa luz %s%.0f %%, objetivo %.2f, x93 %.2f (en partido %d)", s_pupLum, s_pupSun < 0.0f ? "sin dato " : "", s_pupSun < 0.0f ? 0.0f : s_pupSun * 100.0f, s_pupB, adapt, p[93][3] > 0.5f ? 1 : 0); } }
    // (20/10) inyeccion de luz: la DLL publica cada cuadro, para todos los shaders, el sol en espacio MUNDO (111: xyz + altura
    // en grados) y el estado de la escena (114: x suelo automatico 0 normal / 1 humedo (lluvia) / 2 seco, y altura
    // de la camara, z estacion, w 1 = de dia con sol real). Antes cada shader lo derivaba a mano de m_view.
    { std::vector<float> L, S; int lf = -1, sf = -2;
      bool lok = NamedCBRead("LightCB", L, &lf) && L.size() >= 8, sok = NamedCBRead("SceneCB", S, &sf) && S.size() >= 120;
      // (20/12 tc7k1c, log de Agustin 20/12 03:44-03:55 en el Editar: "caras, medida de distancia: 0 leidas, tiradas 400-880") la camara
      // solo se tomaba con LightCB y SceneCB juntos; en el Editar no hay LightCB, g_eyeValid quedaba en false (o con la camara del
      // ultimo partido) y facegen nunca leia las medidas: sin distancia, la cara nunca tenia cuadro del SSS en textura. La camara sale
      // solo de SceneCB
      if (sok && std::isfinite(S[80]) && std::isfinite(S[81]) && std::isfinite(S[82])) {
          g_eyePos[0] = S[80]; g_eyePos[1] = S[81]; g_eyePos[2] = S[82]; g_eyePos[3] = 1; g_eyeValid = true;
          float py = fabsf(S[21]); if (py > 0.05f && py < 100.f) g_projY = py; }
      if (lok && sok) {
          float lx = L[0], ly = L[1], lz = L[2]; float n = sqrtf(lx * lx + ly * ly + lz * lz);
          // (26/10) el sol (espacio de vista) y la camara tienen que ser del mismo cuadro: si no, el sol en mundo sale girado
          // tanto como se movio la camara entre los dos (se queda el del ultimo cuadro en que coincidieron)
          static int mism = 0; mism = (lf == sf) ? 0 : mism + 1;   // por las dudas: si nunca coinciden (30 cuadros), como antes
          if (n > 1e-6f && (lf == sf || mism > 30)) { lx /= n; ly /= n; lz /= n;
              const float* M = &S[32];   // m_view de la composicion: camara -> mundo por filas (mundo = M l)
              float wx = lx * M[0] + ly * M[4] + lz * M[8], wy = lx * M[1] + ly * M[5] + lz * M[9], wz = lx * M[2] + ly * M[6] + lz * M[10];
              float wn = sqrtf(wx * wx + wy * wy + wz * wz); if (wn > 1e-6f) { wx /= wn; wy /= wn; wz /= wn; }
              if (wy < 0) { wx = -wx; wy = -wy; wz = -wz; }   // siempre "hacia el sol"
              // (24/12 q6o44g, Agustin: "errores de la luz que quedaron") la 111 salia de M^T l y giraba con la camara: en su prueba del 23/12, con el
              // sol fijo a 50 grados, daba 34, 48 y 24 segun la toma, y 65 o 1 con el sol a 5. De ahi leen el pasto (sol bajo, tinte calido), la
              // calibracion de sombra y piel (lightmeter) y el halo del cesped, que cambiaban al girar. Ahora la 111 es el sol REAL del mundo (la
              // cuenta de la 629, 0.0 a 3 grados contra el cielo). La de antes queda en la 888 solo para las cejas. 628.y = 1 = como antes
              p[888][0] = wx; p[888][1] = wy; p[888][2] = wz; p[888][3] = 1.f;
              const bool sunOld = p[628][1] > 0.5f;
              // (13/12 tc7k1c e) fila 629: el sol en el mundo REAL. El log "cielo:" del 13/12 lo midio en todo un partido: con M por filas la luz
              // del cuadro da el sol del archivo del cielo con 0.0 grados; la cuenta vieja de la 111 (M^T) se va 3 a 22 grados segun la camara.
              { float rx = M[0] * lx + M[1] * ly + M[2] * lz, ry = M[4] * lx + M[5] * ly + M[6] * lz, rz = M[8] * lx + M[9] * ly + M[10] * lz;
                float rn = sqrtf(rx * rx + ry * ry + rz * rz); if (rn > 1e-6f) { rx /= rn; ry /= rn; rz /= rn; if (ry < 0) { rx = -rx; ry = -ry; rz = -rz; }
                    p[629][0] = rx; p[629][1] = ry; p[629][2] = rz; p[629][3] = asinf(std::clamp(ry, -1.f, 1.f)) * 57.2958f;
                    if (!sunOld) { wx = rx; wy = ry; wz = rz; } } }
              p[111][0] = wx; p[111][1] = wy; p[111][2] = wz; p[111][3] = asinf(std::clamp(wy, -1.f, 1.f)) * 57.2958f;
              // (24/12) "arriba" en la vista = fila 1 de M; la vista de los materiales tiene la z al reves que la de la luz (con la columna giraba con la camara)
              p[435][0] = sunOld ? M[1] : M[4]; p[435][1] = M[5]; p[435][2] = sunOld ? M[9] : -M[6]; p[435][3] = 1.f;   // (12/11 4wp0pj) "arriba" del mundo en espacio de vista (botines sucios: la suela primero); no va al ini
              // (26/10) sol estable (312) para el cielo, el disco del sol, los rayos y las sombras de nubes: en la previa y en las
              // repeticiones el motor gira la luz de toma en toma (log de 7894072) y con la luz de cada toma el sol del cielo
              // saltaba de lugar y el dibujo de las nubes sobre la cancha cambiaba entero en cada corte. Se toma la ultima
              // direccion que se mantuvo quieta 15 s (el juego normal; las tomas de repeticion duran menos); hasta tenerla, la
              // del archivo del cielo; si cambia el cielo (otro estadio u hora) se vuelve a medir. w: 1 = juego normal, 2 = cielo
              { static float cand[3] = {}, st[3] = {}, skyLast[3] = {}; static double candT = -1.0; static bool haveSt = false;
                if (wx * cand[0] + wy * cand[1] + wz * cand[2] < 0.99985f) { cand[0] = wx; cand[1] = wy; cand[2] = wz; candT = t; }   // > 1 grado
                else if (candT >= 0.0 && t - candT > 15.0) { st[0] = cand[0]; st[1] = cand[1]; st[2] = cand[2]; haveSt = true; }
                float k[3] = {}; bool sky = false; std::vector<float> K; int age = NamedAge("SkyMatCB");
                if (age >= 0 && age <= 30 && NamedCBRead("SkyMatCB", K) && K.size() >= 16) {
                    float kn = sqrtf(K[12] * K[12] + K[13] * K[13] + K[14] * K[14]);
                    if (kn > 0.5f && kn < 2.0f && K[13] / kn > 0.03f) { sky = true; for (int i = 0; i < 3; i++) k[i] = K[12 + i] / kn; }
                }
                if (sky && k[0] * skyLast[0] + k[1] * skyLast[1] + k[2] * skyLast[2] < 0.99985f) {
                    if (skyLast[0] != 0.0f || skyLast[1] != 0.0f || skyLast[2] != 0.0f) haveSt = false;
                    skyLast[0] = k[0]; skyLast[1] = k[1]; skyLast[2] = k[2];
                }
                // (27/10) primero el cielo: en el log del 26/10 22:04 una toma de repeticion quieta mas de 15 s (59 grados girada)
                // se volvia el sol "estable". El sol del cielo no se mueve nunca; lo quieto de la luz queda para cuando no hay cielo
                if (sky) { p[312][0] = k[0]; p[312][1] = k[1]; p[312][2] = k[2]; p[312][3] = 2.0f; }
                else if (haveSt) { p[312][0] = st[0]; p[312][1] = st[1]; p[312][2] = st[2]; p[312][3] = 1.0f; }
                else { p[312][0] = wx; p[312][1] = wy; p[312][2] = wz; p[312][3] = 0.0f; } } }
          // (27/10 n) el color del sol ya NO se publica en la fila 112: ningun shader lo leia y desde el 25/10 esa fila es el
          // color del pasto del menu (x matiz, y verde, z contraste, w verde natural); escribirla cada cuadro pisaba los sliders
          // y el menu guardaba basura (w112 = 3826). La luminancia queda local para decidir "sunny".
          float cr = L[4], cg = L[5], cb = L[6];
          float lum112 = 0.2126f * cr + 0.7152f * cg + 0.0722f * cb;
          // (27/10 o) la niebla / exposicion ya NO se publican en la fila 113: ningun shader las leia y la 113 es el slider de reflectores
          // de noche en el cesped (619b, x113 / y113): escribirla cada cuadro los pisaba y el menu guardaba w113 = 0.0001
          p[114][1] = S[81];                                                             // altura de la camara (m_eyepos.y)
          g_eyePos[0] = S[80]; g_eyePos[1] = S[81]; g_eyePos[2] = S[82]; g_eyePos[3] = 1; g_eyeValid = true; { float py = fabsf(S[21]); if (py > 0.05f && py < 100.f) g_projY = py; }   // (20/10) para el LOD de caras
          bool sunny = (cr / std::max(cb, 1e-4f)) > 1.06f && lum112 > 600.0f;         // luz calida y fuerte = sol (de noche: torres frias)
          p[114][3] = sunny ? 1.0f : 0.0f;
          // (08/11 ab, Agustin: "esto solo deberia pasar en las canchas despejadas ... de dia, hora pico de la luz del sol, verano") w414 =
          // fuerza del sol para el pasto (0..1), la escribe la DLL cada cuadro (no va en el ini): despejado (sin lluvia), de dia, sol real
          // (luz calida y fuerte), segun la altura del sol (0 hasta 22 grados, 1 desde 45: solo hora pico, nada al atardecer) y la estacion (verano 1, invierno 0.7, otra 0.85). La usan 619b (x414 pintado), 18afff (w413 transmision, puntas x409)
          { float elev = p[111][3];
            // (08/11 ac) si el reloj del sol del motor esta (solreloj.cpp): altura real del sol (no la de la luz medida, que gira en las
            // repeticiones), hora del dia, si sube (amanecer) o baja (atardecer) y sunLux (con nubes el motor baja el lux). Fila 415 (DLL)
            const bool clk = g_solClock.valid; float luxK = 1.f, lowSun = 0.f;
            if (clk) { elev = g_solClock.alt; luxK = std::clamp((g_solClock.lux - 15000.f) / 35000.f, 0.f, 1.f);
                p[415][0] = g_solClock.hour; p[415][1] = g_solClock.alt; p[415][2] = g_solClock.rising; }
            else { p[415][0] = -1.f; p[415][1] = elev; p[415][2] = 0.f; }
            // (08/11 ac, Agustin: "cerca del atardecer o una hora sin hora pico no deberia tener ese efecto") solo hora pico: 0 hasta 22 grados
            // de altura del sol (atardecer / manana temprano), rampa hasta 1 a los 45 grados (mediodia de verano ~70)
            float hK = std::clamp((elev - 22.f) / 23.f, 0.f, 1.f);
            bool known = g_cfg.match.known;
            float clear = g_cfg.match.Precip() ? 0.08f : 1.f;   // (28/11) nieve igual que lluvia: sin sol que pinte el pasto
            float dayK = (known && g_cfg.match.timeofday == 1) ? 0.f : 1.f;
            float seas = !known ? 0.9f : (g_cfg.match.season == 0 ? 1.f : g_cfg.match.season == 1 ? 0.7f : 0.85f);
            float pw = (sunny ? 1.f : 0.f) * clear * dayK * seas * std::clamp(hK, 0.f, 1.f) * luxK;
            static float sm = 0.f; sm += (pw - sm) * 0.02f;   // ~1 s de suavizado: sin saltos al cambiar de toma
            p[414][3] = sm;
            // (28/11 oct0yg) CALIMA (5f32caac, fila 551): calor del aire sobre la cancha 0..1 en la fila 552 (la escribe la DLL, no va al ini).
            // Sale de la fuerza del sol de arriba (despejado, de dia, sol alto) pero SOLO en verano (primavera / otono 0.35, invierno 0), con la
            // hora (pico 13-16 h) y menos con viento fuerte (mezcla el aire: desde 3 m/s baja, a 9 m/s queda en 0.3)
            { const int se = known ? g_cfg.match.season : -1; float hz = sm * (se == 0 ? 1.f : se == 1 ? 0.f : 0.35f);
              if (clk) { const float dh = (g_solClock.hour - 14.5f) / 3.5f; hz *= std::clamp(expf(-dh * dh) * 1.3f, 0.f, 1.f); }
              if (g_windNow.on) hz *= std::clamp(1.f - (g_windNow.speed - 3.f) / 8.57f, 0.3f, 1.f);
              static float hzS = 0.f; hzS += (hz - hzS) * 0.01f; p[552][0] = hzS; p[552][1] = p[552][2] = p[552][3] = 0.f; }
            // (08/11 ac, Agustin: "al atardecer el cielo se pinta de otro color ... al igual si es amanecer no es lo mismo") sol bajo: entre 2 y
            // 20 grados (maximo a 8), despejado y de dia: el pasto toma el tono de esa luz (naranja al atardecer, rosado / frio al amanecer) y
            // la transmision es menor. w415 (0..1); z415 dice si sube o baja
            lowSun = (sunny ? 1.f : 0.f) * clear * dayK * luxK * std::clamp((elev - 2.f) / 6.f, 0.f, 1.f) * std::clamp((20.f - elev) / 8.f, 0.f, 1.f);
            static float smL = 0.f; smL += (lowSun - smL) * 0.02f; p[415][3] = smL;
            static double nl = 0.0; if (t >= nl) { nl = t + 60.0; Log("pasto: fuerza del sol %.2f, sol bajo %.2f (sol a %.1f grados%s, luz %.0f, hora %.2f, %s, %s, %s, %s, %s)", sm, smL, elev, clk ? " (reloj del motor)" : "", lum112, p[415][0], clk ? (g_solClock.rising > 0 ? "sube" : "baja") : "sube/baja ?", sunny ? "sol real" : "sin sol",
                known ? (g_cfg.match.weather == 1 ? "lluvia" : g_cfg.match.weather == 2 ? "nieve" : "despejado") : "clima ?", known ? (g_cfg.match.timeofday == 1 ? "noche" : "dia") : "hora ?",
                known ? (g_cfg.match.season == 0 ? "verano" : g_cfg.match.season == 1 ? "invierno" : "otra estacion") : "estacion ?"); } }
      }
      int ground = 0; if (g_cfg.match.Precip()) ground = 1;   // (28/11) con nieve la cancha tambien esta humeda
      p[114][0] = (float)ground; p[114][2] = g_cfg.match.known ? (float)g_cfg.match.season : -1.0f; }
    WindFrame(p, t);       // (13/11 sk9ema) viento unico: filas 494 / 495 (usa el reloj del juego de la fila 157)
    SolEstadioFrame(p, t);   // (26/12 tc7k1c) sol real por estadio (fila 903)
    SolLibreFrame(p, t);   // (12/11 hefeaf) sol libre: filas 452 / 453 y la direccion para el motor
    UpdatePhysSky(p);   // (21/10) cielo fisico: color de la luz del cielo para la sombra y la luz de cielo (150)
    UpdatePlayerSkySH(p);   // (15/12 tc7k1c) 655: luz de ambiente por jugador (filas 656..720)
    SudorFrame(p, t);   // (13/11) sudor 2: tabla por jugador (filas 460..492)
    ShirtPoseFrame(p, t);   // (15/12 vsm0dc) pliegues de la remera segun la pose (filas 724..756)
    UpdateClothWet(t);
    UpdateClothFit(t);
}

// ---------------------------------------------------------------- tela mojada -> shader del mod de ropa
// El mod de ropa recompila cloth_sim.hlsl en caliente; PES21 FX le escribe el valor de "mojado" (sudor por reloj de
// partido y lluvia) en la linea marcada PES21FX_LIVE_WET, como mucho cada 20 s y solo si cambio bastante.
// w70 on/off, x70 cuanto moja el sudor al maximo, y70 cuanto moja la lluvia
void UpdateClothWet(double t) {
    static double next = 0; static float last = -1.0f;
    if (t < next) return; next = t + 20.0;
    const auto& p = g_cfg.live;
    if (p[70][3] < 0.5 || !g_cfg.clothFound) return;
    float tmin = p[10][0], t0 = p[9][0], t1 = p[9][1];
    float sweat = (p[8][3] > 0.5 && t1 > t0 && p[24][1] > 0.5) ? std::clamp((tmin - t0) / (t1 - t0), 0.0f, 1.0f) : 0.0f;
    if (p[457][0] > 0.5f) sweat = p[24][1] > 0.5 ? std::clamp(SudorMedio() * (p[458][3] > 0.0f ? 1.0f : 0.0f), 0.0f, 1.0f) : 0.0f;   // (13/11) sudor 2: el sudor medio de los jugadores, no el reloj
    float wet = sweat * std::clamp(p[70][0], 0.0f, 1.0f);
    if (g_cfg.match.Precip()) wet = std::max(wet, std::clamp(p[70][1], 0.0f, 1.0f) * (g_cfg.match.Snow() ? 0.6f : 1.0f));   // (28/11) la nieve moja menos que la lluvia
    if (last >= 0 && fabsf(wet - last) < 0.08) return;
    std::wstring path = g_cfg.baseDir + L"..\\cloth-mod\\shaders\\cloth_sim.hlsl";
    std::ifstream f(path, std::ios::binary); if (!f) return;
    std::string src((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>()); f.close();
    size_t m = src.find("// PES21FX_LIVE_WET"); if (m == std::string::npos) return;
    size_t ls = src.rfind('\n', m); ls = (ls == std::string::npos) ? 0 : ls + 1;
    char line[96]; snprintf(line, sizeof(line), "#define PES_WET            %.2f   ", wet);
    std::string before = src;
    src.replace(ls, m - ls, line);
    last = wet;
    if (src == before) return;   // 18/10: el archivo ya dice lo mismo: no se reescribe (cada escritura hace recompilar al mod de ropa)
    if (t < 45.0) { next = 45.0; last = -1.0f; return; }   // nunca en el arranque del juego (el mod esta creando sus recursos)
    std::ofstream o(path, std::ios::binary | std::ios::trunc); if (!o) return;
    o << src; o.close();
    Log("ropa: tela mojada = %.2f (sudor %.2f, lluvia %s)", wet, sweat, g_cfg.match.Precip() ? (g_cfg.match.Snow() ? "nieve" : "si") : "no");
}

// ---------------------------------------------------------------- ajuste al fisico -> shader del mod de ropa
// x78 on/off, y78 holgura en delgados (mm), z78 pegado en anchos (mm), w78 rango de escala de hueso
void UpdateClothFit(double t) {
    static double next = 0; static float last[10] = { -1, -1, -1, -1, -1, -1, -1, -1, -1, -1 };
    if (t < next) return; next = t + 5.0;
    if (!g_cfg.clothFound) return;
    const auto& p = g_cfg.live;
    float v[10] = { p[78][0] > 0.5f ? 1.0f : 0.0f, std::clamp(p[78][1], 0.0f, 40.0f), std::clamp(p[78][2], 0.0f, 40.0f), std::clamp(p[78][3] > 0 ? p[78][3] : 0.15f, 0.02f, 1.0f), p[79][0] > 0.5f ? 0.0f : 1.0f, std::clamp(p[79][1] > 0 ? p[79][1] : 8.5f, 4.0f, 15.0f), std::clamp(p[79][2], 0.0f, 3.0f), p[69][3] > 0.5f ? 1.0f : 0.0f, std::clamp(p[80][1], 0.0f, 1.0f), std::clamp(p[80][2] > 0 ? p[80][2] : 3.5f, 0.5f, 10.0f) };   // ...; y80 costuras fuerza; z80 ancho (cm)
    bool same = true; for (int i = 0; i < 10; i++) if (fabsf(v[i] - last[i]) > 0.01f) same = false;
    if (same) return;
    std::wstring path = g_cfg.baseDir + L"..\\cloth-mod\\shaders\\cloth_sim.hlsl";
    std::ifstream f(path, std::ios::binary); if (!f) return;
    std::string src((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>()); f.close();
    std::string before = src;
    const char* marks[10] = { "// PES21FX_LIVE_FIT_ON", "// PES21FX_LIVE_FIT_THIN", "// PES21FX_LIVE_FIT_FAT", "// PES21FX_LIVE_FIT_RANGE", "// PES21FX_LIVE_CLOTH_FX", "// PES21FX_LIVE_THIGH_REF", "// PES21FX_LIVE_LIMB_GAIN", "// PES21FX_LIVE_STRAIN", "// PES21FX_LIVE_SEAM_LOCK", "// PES21FX_LIVE_SEAM_WIDTH" };
    const char* names[10] = { "PES_FIT_ON  ", "PES_FIT_THIN", "PES_FIT_FAT ", "PES_FIT_RANGE", "PES_CLOTH_FX", "PES_THIGH_REF", "PES_LIMB_GAIN", "PES_STRAIN_ENC", "PES_SEAM_LOCK", "PES_SEAM_WIDTH" };
    int done = 0;
    for (int i = 0; i < 10; i++) {
        size_t m = src.find(marks[i]); if (m == std::string::npos) continue;
        size_t ls = src.rfind('\n', m); ls = (ls == std::string::npos) ? 0 : ls + 1;
        char line[96];
        if (i == 0 || i == 4 || i == 7) snprintf(line, sizeof(line), "#define %s       %d      ", names[i], (int)v[i]);
        else snprintf(line, sizeof(line), "#define %s       %.2f   ", names[i], v[i]);
        src.replace(ls, m - ls, line); done++;
    }
    if (!done) return;
    for (int i = 0; i < 10; i++) last[i] = v[i];
    if (src == before) return;   // 18/10: sin cambios reales no se reescribe (cada escritura hace recompilar al mod de ropa)
    if (t < 45.0) { next = 45.0; for (int i = 0; i < 10; i++) last[i] = -1; return; }   // nunca en el arranque
    std::ofstream o(path, std::ios::binary | std::ios::trunc); if (!o) return;
    o << src; o.close();
    Log("ropa: ajuste al fisico %s (delgado +%.0f mm, ancho -%.0f mm, rango %.2f); mejoras de tela %s", v[0] > 0.5f ? "on" : "off", v[1], v[2], v[3], v[4] > 0.5f ? "activas" : "APAGADAS (version base)");
}

bool LoadConfig() { CapasLeyendo(true); bool r = LoadConfigLocked(); if (r) CapasTrasLeer(); else CapasLeyendo(false); LoadHairConfig(); InspectReload(); return r; }

// ---------------------------------------------------------------- PES21FX_hair.ini (pelo en hebras)
// [tipos]  nombre = largo_cm, rizo, rigidez, peso, grosor_mm, densidad, brillo, flequillo [, raizR,G,B, puntaR,G,B]
// [cejas]  nombre = grosor, densidad, elevacion, largo      (multiplicadores del grupo "Cejas con hebras")
// [caras]  id = tipo                                          (id = el que muestra el log "pelo: cara <id>" o hair\auto\lista.txt)
// [auto]   default = corto
bool LoadHairConfig() {
    HairCfg h;
    std::vector<std::string> lines;
    bool ok = ReadLines(g_cfg.baseDir + L"PES21FX_hair.ini", lines);
    std::string sec;
    std::map<std::string, HairType> types;
    std::map<std::string, std::vector<float>> tessFace;   // (04/11 m)
    std::map<std::string, std::vector<float>> wrFace;   // (10/11) arrugas por jugador
    if (ok) for (auto& raw : lines) {
        std::string l = Trim(raw);
        if (l.empty() || l[0] == ';' || l[0] == '#') continue;
        if (l[0] == '[') { sec = Lower(Trim(l.substr(1, l.find(']') - 1))); continue; }
        size_t eq = l.find('='); if (eq == std::string::npos) continue;
        std::string k = Lower(Trim(l.substr(0, eq))), v = Trim(l.substr(eq + 1));
        size_t sc = v.find(';'); if (sc != std::string::npos) v = Trim(v.substr(0, sc));
        if (sec == "tipos") {
            std::vector<float> f = ParseFloats(v);
            HairType t = types.count(k) ? types[k] : HairType(); t.name = k;
            if (f.size() > 0) t.largo = f[0]; if (f.size() > 1) t.rizo = f[1]; if (f.size() > 2) t.rigidez = f[2]; if (f.size() > 3) t.peso = f[3];
            if (f.size() > 4) t.grosor = f[4]; if (f.size() > 5) t.densidad = f[5]; if (f.size() > 6) t.brillo = f[6]; if (f.size() > 7) t.flequillo = f[7];
            if (f.size() > 10) { t.raiz[0] = f[8]; t.raiz[1] = f[9]; t.raiz[2] = f[10]; }
            if (f.size() > 13) { t.punta[0] = f[11]; t.punta[1] = f[12]; t.punta[2] = f[13]; }
            types[k] = t;
        } else if (sec == "cejas") {
            std::vector<float> f = ParseFloats(v);
            HairType& t = types[k]; t.name = k;
            if (f.size() > 0) t.cejaGrosor = f[0]; if (f.size() > 1) t.cejaDens = f[1]; if (f.size() > 2) t.cejaElev = f[2]; if (f.size() > 3) t.cejaLargo = f[3];
        } else if (sec == "caras") {
            h.faces[k] = Lower(v);
        } else if (sec == "cejas_cara") {   // (04/11) id = cantidad, largo
            std::vector<float> f = ParseFloats(v);
            if (!f.empty()) { std::vector<float> b = { 1.f, 1.f, 0.f, 0.35f, 0.2f, 0.12f, 0.f, 0.55f, 0.3f, 0.15f, 0.f, 1.f, 1.f, 0.f }; for (size_t i = 0; i < f.size() && i < b.size(); i++) b[i] = f[i]; h.browFace[k] = b; }   // (04/11 i) + mezcla, r, g, b; (04/11 l) + contraluz, hebras extra
        } else if (sec == "arrugas_cara") {   // (10/11) id = intensidad, frente, ojos, surco, menton, cuello, anios de piel, reposo
            std::vector<float> f = ParseFloats(v);
            if (!f.empty()) wrFace[k] = f;
        } else if (sec == "teselacion_cara") {   // (04/11 m) id = teselar, densidad, suavidad, tope, relieve, surcos, formas, relieve en la luz
            std::vector<float> f = ParseFloats(v);
            if (!f.empty()) tessFace[k] = f;
        } else if (sec == "auto") {
            if (k == "default") h.defType = Lower(v);
        }
    }
    for (auto& kv : types) h.types.push_back(kv.second);
    if (h.types.empty()) { HairType t; t.name = "corto"; h.types.push_back(t); }
    h.loaded = ok;
    { std::lock_guard<std::mutex> lk(g_cfgMutex); g_cfg.hair = h; }
    FaceGenHairChanged();
    WrPlayerSetSaved(wrFace);   // (10/11) arrugas por jugador
    FaceTessSetSaved(tessFace);   // (04/11 m) teselacion por jugador
    if (!tessFace.empty()) Log("teselacion por jugador: %d caras en [teselacion_cara]", (int)tessFace.size());
    Log("pelo: %s (%d tipos, %d caras asignadas, default '%s')", ok ? "PES21FX_hair.ini leido" : "sin PES21FX_hair.ini (tipos por defecto)", (int)h.types.size(), (int)h.faces.size(), h.defType.c_str());
    return ok;
}
const HairType* HairTypeFor(const std::string& id, std::string* outName) {
    // sin candado: se llama desde Present con g_cfg estable; el vector solo cambia en LoadHairConfig
    const HairCfg& h = g_cfg.hair;
    std::string want = h.defType;
    auto it = h.faces.find(Lower(id)); if (it != h.faces.end()) want = it->second;
    const HairType* best = nullptr;
    for (auto& t : h.types) { if (t.name == want) { best = &t; break; } }
    if (!best) for (auto& t : h.types) { if (t.name == h.defType) { best = &t; break; } }
    if (!best && !h.types.empty()) best = &h.types[0];
    if (outName) *outName = best ? best->name : "";
    return best;
}

} // namespace fx
