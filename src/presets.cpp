// PES21 FX - presets por estadio.
// Sider (modules\PES21FX_match.lua) escribe PES21FX\match.ini con el estadio y las condiciones del partido.
// Aca se lee ese archivo cada ~1 s y, si existe presets\stadium_<id>_<dia|noche>.ini o presets\stadium_<id>.ini,
// se aplican sus [Constants] encima de los valores del usuario (sin tocar PES21FX.ini). Al cambiar de estadio
// sin preset se vuelve a los valores del usuario. Compartir un preset = pasar ese archivo a otra persona.
#include "core.h"
#include <algorithm>
#include <cctype>
#include <fstream>
#include <set>

namespace fx {
std::atomic<int> g_matchIniGen{0};   // (12/11) match.ini reescrito por Sider = partido nuevo (desgaste real: no se borra en el entretiempo)

static std::string PTrim(const std::string& s) {
    size_t a = s.find_first_not_of(" \t\r\n"), b = s.find_last_not_of(" \t\r\n");
    return a == std::string::npos ? std::string() : s.substr(a, b - a + 1);
}
static std::string PLower(std::string s) { for (auto& c : s) c = (char)tolower((unsigned char)c); return s; }
static bool PReadLines(const std::wstring& path, std::vector<std::string>& out) {
    std::ifstream f(path, std::ios::binary);
    if (!f) return false;
    std::string l;
    while (std::getline(f, l)) { if (!l.empty() && l.back() == '\r') l.pop_back(); out.push_back(l); }
    return true;
}
static bool PParamName(const std::string& n, int& idx, int& comp) {
    if (n.empty()) return false;
    const char* cn = "xyzw"; const char* p = strchr(cn, (char)tolower((unsigned char)n[0]));
    if (!p) return false;
    comp = (int)(p - cn);
    if (n.size() == 1) { idx = 0; return true; }
    for (size_t i = 1; i < n.size(); i++) if (!isdigit((unsigned char)n[i])) return false;
    idx = atoi(n.c_str() + 1);
    return idx >= 0 && idx < kParamCount;
}
static std::wstring PresetDir() { return g_cfg.baseDir + L"presets\\"; }
// match.ini: en PES21FX\ si el modulo pudo escribir ahi; si no, PES21FX_match.ini en la carpeta de Sider
// (Sider solo deja escribir a los modulos dentro de su carpeta). La carpeta de Sider se busca una vez: la que tenga sider.ini.
static std::wstring MatchPath() {
    std::wstring a = g_cfg.baseDir + L"match.ini";
    if (GetFileAttributesW(a.c_str()) != INVALID_FILE_ATTRIBUTES) return a;
    static std::wstring siderMatch; static bool searched = false;
    if (!searched) {
        searched = true;
        std::wstring game = g_cfg.baseDir + L"..\\";
        WIN32_FIND_DATAW fd; HANDLE h = FindFirstFileW((game + L"*").c_str(), &fd);
        if (h != INVALID_HANDLE_VALUE) {
            do {
                if (!(fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || fd.cFileName[0] == L'.') continue;
                std::wstring d = game + fd.cFileName + L"\\";
                if (GetFileAttributesW((d + L"sider.ini").c_str()) != INVALID_FILE_ATTRIBUTES) { siderMatch = d + L"PES21FX_match.ini"; Log("carpeta de Sider: %ls", d.c_str()); break; }
            } while (FindNextFileW(h, &fd));
            FindClose(h);
        }
    }
    return siderMatch.empty() ? a : siderMatch;
}
std::wstring MatchIniPath() { return MatchPath(); }   // (13/12 359zia) kits_hd.cpp: datos exactos del kit elegido para el catalogo
static std::wstring W(const std::string& s) { std::wstring w; for (unsigned char c : s) w.push_back((wchar_t)c); return w; }
static std::string A(const std::wstring& s) { std::string a; for (wchar_t c : s) a.push_back(c < 256 ? (char)c : '?'); return a; }

// lee la cabecera [Preset] y las [Constants] de un archivo de preset
bool ReadPreset(const std::wstring& path, PresetFile& out) {
    std::vector<std::string> lines;
    if (!PReadLines(path, lines)) return false;
    out = PresetFile();
    size_t sl = path.find_last_of(L'\\');
    out.file = A(sl == std::wstring::npos ? path : path.substr(sl + 1));
    std::string sec;
    for (auto& raw : lines) {
        std::string l = PTrim(raw);
        if (l.empty() || l[0] == ';') continue;
        if (l[0] == '[') { sec = PLower(l.substr(1, l.find(']') - 1)); continue; }
        size_t eq = l.find('='); if (eq == std::string::npos) continue;
        std::string k = PLower(PTrim(l.substr(0, eq))), v = PTrim(l.substr(eq + 1));
        if (sec == "preset") {
            if (k == "name") out.name = v; else if (k == "author") out.author = v;
            else if (k == "stadium") out.stadium = atoi(v.c_str());
            else if (k == "solo_en_pausa") out.soloPausa = atoi(v.c_str()) != 0;
            else if (k == "timeofday") out.timeofday = (v == "night" || v == "noche" || v == "1") ? 1 : (v == "day" || v == "dia" || v == "0") ? 0 : -1;
        } else if (sec == "constants" || sec == "jugando" || sec == "repeticion") {
            int idx, comp; if (!PParamName(k, idx, comp)) continue;
            (sec == "constants" ? out.values : sec == "jugando" ? out.jugar : out.repeticion).push_back({idx, comp, (float)atof(v.c_str())});
        } else if (sec == "tarjetas" && (k == "prender" || k == "apagar")) {   // MenuRayos, MenuGTAO
            size_t p = v.find(';'); if (p != std::string::npos) v.resize(p);
            for (size_t i = 0; i <= v.size();) { size_t e = v.find(',', i); if (e == std::string::npos) e = v.size();
                std::string id = PLower(PTrim(v.substr(i, e - i))); if (id.rfind("menu", 0) == 0) id = id.substr(4);
                if (!id.empty()) out.tarjetas.push_back({ id, k == "prender" }); i = e + 1; }
        } else if (sec == "ropa") {
            if (k == "lod.max_simulated" || k == "lod.sim_distance" || k == "sim.substep_hz") out.ropa[k] = (float)atof(v.c_str());
        } else if (sec == "opciones") {
            static const char* kO[4] = { "aniso", "mip_bias", "sombra_resolucion", "sombra_cascadas" };
            for (int i = 0; i < 4; i++) if (k == kO[i]) out.opc[i] = (float)atof(v.c_str());
        }
    }
    return true;
}

std::wstring PresetRuta(const std::string& file) { return PresetDir() + W(file); }

// saca el preset del estadio (quedan la calidad elegida y los valores del usuario: calidad.cpp arma las capas)
static void RestoreUser() {
    g_cfg.presetActive = PresetFile();
    CapasPonerUnlocked();
}

static void ApplyPresetUnlocked(const PresetFile& p) {
    g_cfg.presetActive = p;
    CapasPonerUnlocked();
    Log("preset aplicado: %s (%s, %d valores)", p.file.c_str(), p.name.c_str(), (int)p.values.size());
}

bool ApplyPresetFile(const std::string& file) {
    if (file.rfind("calidad_", 0) == 0) return CalidadElegir(file, true);   // (01/01) la calidad es otra capa: convive con el preset del estadio
    PresetFile p;
    if (!ReadPreset(PresetDir() + W(file), p)) return false;
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    ApplyPresetUnlocked(p);
    g_cfg.presetManual = true;
    return true;
}

void ClearPreset() {
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    RestoreUser();
    g_cfg.presetManual = true;   // hasta el proximo cambio de estadio no se vuelve a aplicar solo
}

// (26/12 tc7k1c) con el stadium-server de Sider el numero (62) es solo la ranura y lo comparten decenas de estadios: el preset de uno se aplicaba en
// todos. Si se sabe la carpeta, el archivo lleva la carpeta (stadium_<carpeta>.ini); los guardados antes por numero siguen valiendo si no hay otro
static std::string PresetKey(const MatchInfo& m) {
    if (m.stadiumPath.empty()) return std::to_string(m.stadium);
    std::string k; for (unsigned char c : m.stadiumPath) { const bool ok = (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '-'; if (ok) k += (char)c; else if (!k.empty() && k.back() != '_') k += '_'; }
    while (!k.empty() && k.back() == '_') k.pop_back();
    if (k.empty() || k.find_first_not_of("0123456789") == std::string::npos) k = "c_" + k;   // una carpeta que es solo un numero no es el numero del juego
    return k.substr(0, 90);
}
static std::string PresetFileName(const std::string& key, int tod) { return "stadium_" + key + (tod >= 0 ? (tod == 1 ? "_night" : "_day") : "") + ".ini"; }
// nombre del archivo que corresponde al partido actual (el mas especifico que exista)
static std::string PresetNameFor(const MatchInfo& m) {
    const std::string keys[2] = { PresetKey(m), std::to_string(m.stadium) };
    for (int i = 0; i < (keys[0] == keys[1] ? 1 : 2); i++) for (int t : { m.timeofday, -1 }) {
        const std::string f = PresetFileName(keys[i], t);
        if (GetFileAttributesW((PresetDir() + W(f)).c_str()) == INVALID_FILE_ATTRIBUTES) continue;
        if (i == 1) Log("preset %s: es del numero %d, que con el stadium-server lo comparten varios estadios; al guardarlo de nuevo queda solo para este (%s)", f.c_str(), m.stadium, m.stadiumPath.c_str());
        return f;
    }
    return "";
}

static void ReadMatch(MatchInfo& m) {
    std::vector<std::string> lines; m = MatchInfo();
    if (!PReadLines(MatchPath(), lines)) return;
    m.known = true;
    for (auto& raw : lines) {
        std::string l = PTrim(raw);
        size_t eq = l.find('='); if (l.empty() || l[0] == '[' || l[0] == ';' || eq == std::string::npos) continue;
        std::string k = PLower(PTrim(l.substr(0, eq))); int v = atoi(PTrim(l.substr(eq + 1)).c_str());
        if (k == "stadium") m.stadium = v; else if (k == "stadium_path") { m.stadiumPath = PLower(PTrim(l.substr(eq + 1))); std::replace(m.stadiumPath.begin(), m.stadiumPath.end(), '/', '\\'); }
        else if (k == "timeofday") m.timeofday = v;
        else if (k == "weather") m.weather = v; else if (k == "season") m.season = v; else if (k == "tournament") m.tournament = v;
        else if (k == "home") m.homeTeam = v; else if (k == "away") m.awayTeam = v;
        else if (k == "home_crest") m.homeCrest = v; else if (k == "away_crest") m.awayCrest = v;
        else if (k == "home_color1" || k == "home_color2" || k == "away_color1" || k == "away_color2") {
            // "#rrggbb" del kitserver
            std::string s = PTrim(l.substr(eq + 1)); if (!s.empty() && s[0] == '#') s = s.substr(1);
            float* c = k == "home_color1" ? m.homeC1 : k == "home_color2" ? m.homeC2 : k == "away_color1" ? m.awayC1 : m.awayC2;
            if (s.size() >= 6 && s.find_first_not_of("0123456789abcdefABCDEF") >= 6) {
                unsigned rgb = (unsigned)strtoul(s.substr(0, 6).c_str(), nullptr, 16);
                c[0] = ((rgb >> 16) & 255) / 255.0f; c[1] = ((rgb >> 8) & 255) / 255.0f; c[2] = (rgb & 255) / 255.0f;
            }
        }
    }
}

// lista de presets instalados (para la pestana)
void ScanPresets(std::vector<PresetFile>& out) {
    out.clear();
    WIN32_FIND_DATAW fd;
    HANDLE h = FindFirstFileW((PresetDir() + L"*.ini").c_str(), &fd);
    if (h == INVALID_HANDLE_VALUE) return;
    do { PresetFile p; if (ReadPreset(PresetDir() + fd.cFileName, p)) out.push_back(p); } while (FindNextFileW(h, &fd));
    FindClose(h);
    std::sort(out.begin(), out.end(), [](const PresetFile& a, const PresetFile& b) { return a.file < b.file; });
}

// cada ~1 s: si cambio match.ini (nuevo partido) se busca el preset del estadio
void PollMatch() {
    CalidadTick();   // (01/01) escena (jugando / repeticion), deteccion de la PC y medida del primer partido
    static double next = 0; static ULONGLONG lastWrite = 0; static bool first = true;
    double t = Now(); if (t < next) return; next = t + 1.0;
    WIN32_FILE_ATTRIBUTE_DATA fa;
    ULONGLONG w = 0;
    if (GetFileAttributesExW(MatchPath().c_str(), GetFileExInfoStandard, &fa))
        w = ((ULONGLONG)fa.ftLastWriteTime.dwHighDateTime << 32) | fa.ftLastWriteTime.dwLowDateTime;
    if (w == lastWrite && !first) return;
    if (!first && w != 0) g_matchIniGen++;
    first = false; lastWrite = w;
    MatchInfo m; ReadMatch(m);
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    bool changed = m.stadium != g_cfg.match.stadium || m.stadiumPath != g_cfg.match.stadiumPath || m.timeofday != g_cfg.match.timeofday;
    if (m.homeTeam != g_cfg.match.homeTeam || m.awayTeam != g_cfg.match.awayTeam || m.homeCrest != g_cfg.match.homeCrest || m.awayCrest != g_cfg.match.awayCrest)
        Log("escudos: local %d (%s, camiseta %.2f %.2f %.2f), visitante %d (%s, camiseta %.2f %.2f %.2f)",
            m.homeTeam, m.homeCrest == 1 ? "bordado" : m.homeCrest == 0 ? "impreso" : "sin dato", m.homeC1[0], m.homeC1[1], m.homeC1[2],
            m.awayTeam, m.awayCrest == 1 ? "bordado" : m.awayCrest == 0 ? "impreso" : "sin dato", m.awayC1[0], m.awayC1[1], m.awayC1[2]);
    g_cfg.match = m;
    if (!m.known) return;
    MatchWind(m, w);   // (02/11) viento de este partido (hora, clima, estacion y azar) -> cloth.ini
    if (changed) g_cfg.presetManual = false;   // los de calidad son otra capa (calidad.cpp): cambiar de estadio no los saca
    if (g_cfg.presetManual) return;
    std::string f = m.stadium >= 0 ? PresetNameFor(m) : "";
    if (f.empty()) { if (!g_cfg.presetActive.file.empty()) { RestoreUser(); Log("estadio %d sin preset: valores del usuario", m.stadium); } return; }
    if (f == g_cfg.presetActive.file) return;
    PresetFile p;
    if (ReadPreset(PresetDir() + W(f), p)) ApplyPresetUnlocked(p);
}

// guarda los valores actuales del menu (interruptores y sliders de todos los grupos) como preset del estadio actual
bool SavePresetForMatch(const std::string& name, const std::string& author, bool onlyThisTime, std::string& outFile) {
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    if (g_cfg.match.stadium < 0) return false;
    CreateDirectoryW(PresetDir().c_str(), nullptr);
    int tod = onlyThisTime ? g_cfg.match.timeofday : -1;
    const std::string buf = PresetFileName(PresetKey(g_cfg.match), tod);
    outFile = buf;
    std::ofstream f(PresetDir() + W(buf), std::ios::binary | std::ios::trunc);
    if (!f) return false;
    f << "; PES21 FX - preset por estadio. Para compartirlo: copiar este archivo a PES21FX\\presets\\ de otra persona.\r\n";
    f << "[Preset]\r\n";
    f << "name = " << name << "\r\n";
    f << "author = " << author << "\r\n";
    f << "stadium = " << g_cfg.match.stadium << "\r\n";
    if (tod >= 0) f << "timeofday = " << (tod == 1 ? "night" : "day") << "\r\n";
    f << "\r\n[Constants]\r\n";
    std::set<std::pair<int, int>> done;
    const char* cn = "xyzw";
    PresetFile p; p.file = buf; p.name = name; p.author = author; p.stadium = g_cfg.match.stadium; p.timeofday = tod;
    auto emit = [&](int idx, int comp, const std::string& label) {
        if (idx < 0 || !done.insert({idx, comp}).second) return;
        char v[64]; snprintf(v, sizeof(v), "%g", g_cfg.live[idx][comp]);
        char k[16]; if (idx) snprintf(k, sizeof(k), "%c%d", cn[comp], idx); else snprintf(k, sizeof(k), "%c", cn[comp]);
        f << k << " = " << v;
        if (!label.empty()) f << "   ; " << label;
        f << "\r\n";
        p.values.push_back({idx, comp, g_cfg.live[idx][comp]});
    };
    for (auto& g : g_cfg.groups) {
        f << "; -- " << g.title << "\r\n";
        emit(g.tIdx, g.tComp, "on/off");
        for (auto& s : g.sliders) if (s.ext.empty()) emit(s.idx, s.comp, s.label);
    }
    // el preset queda activo tal cual (sus claves son las que se restauran al cambiar de estadio)
    g_cfg.presetActive = p; g_cfg.presetManual = false; CapasPonerUnlocked();
    Log("preset guardado: %s (%d valores)", buf.c_str(), (int)p.values.size());
    return true;
}

bool DeletePresetFile(const std::string& file) {
    bool ok = DeleteFileW((PresetDir() + W(file)).c_str()) != 0;
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    if (ok && g_cfg.presetActive.file == file) RestoreUser();
    return ok;
}

} // namespace fx
