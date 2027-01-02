// PES21 FX (01/01/2027, hilo tc7k1c) - CALIDAD: presets que pueden cambiar CUALQUIER opcion del mod, y deteccion de la PC.
//
// Agustin (01/01): "debemos hacer presets graficos y hacer que el juego detecte los componenetes al empezar y colocar un preset automatico para el
// mejor renidmiento equilibrado con calidad"; "arma los presets para que sean capaz de cambiar todo"; "lo que tenmos hoy en dia en el mod";
// "desactivar y modificar opciones".
//
// CAPAS (de abajo hacia arriba; gana la de mas arriba):
//   1) PES21FX.ini           los valores del usuario. NADIE de aca los escribe.
//   2) preset del estadio    (presets.cpp), como siempre. Guarda todo el menu, por eso va debajo de la calidad.
//   3) presets\calidad_*.ini la calidad: Automatica, una fija, o ninguna ("Mis valores").
//   4) los cambios que el usuario hace con el menu ENCIMA de una calidad. Guardar los deja en PES21FX\calidad.ini, no en el ini.
// "live" se arma siempre desde cero con las capas: sacar o cambiar un preset no deja restos.
// Un preset tiene [Constants], [Jugando], [Repeticion], [Tarjetas] prender / apagar y [Opciones] (ver ReadPreset en presets.cpp).
//
// AUTOMATICA: al abrir lee la placa (memoria, rayos), el procesador y la resolucion y elige un nivel. En el primer partido mide unos segundos REALES de
// juego y baja o sube de a un nivel; despues queda fija hasta que cambie la placa, la resolucion o la version de los presets (kVersion).
#include "core.h"
#include <imgui.h>
#include <dxgi1_4.h>
#include <d3d12.h>
#include <algorithm>
#include <cmath>
#include <cstring>
#include <fstream>
#include <map>

namespace fx {
namespace {
constexpr int kVersion = 1;                    // subir al cambiar lo que trae un nivel: se vuelve a medir
constexpr double kObjetivoMs = 1000.0 / 60.0;  // 60 cuadros jugando
const char* const kNivel[5] = { "", "calidad_1_jugar.ini", "calidad_2_media.ini", "calidad_3_alta.ini", "calidad_4_maxima.ini" };
const char* const kOpc[4] = { "aniso", "mip_bias", "sombra_resolucion", "sombra_cascadas" };

// estado (con g_cfgMutex)
std::string s_modo = "auto", s_modoArch = "auto";   // "auto", "personal" o el archivo de un preset; s_modoArch = el guardado (una prueba no lo cambia)
std::map<std::string, float> s_ropaMia, s_ropaPuesta;   // cloth.ini: lo que tenia el usuario en las claves que toca el preset, y lo que pusimos
int s_nivel = 0; std::string s_firma; bool s_hecho = false; float s_ms[5] = {};
std::map<int, float> s_mios;                   // capa 4: clave = fila * 4 + componente
std::map<int, float> s_puesto;                 // lo que las capas pusieron en live
std::map<int, float> s_capas;                  // lo mismo sin la capa 4: "volver a lo guardado" de una fila vuelve a esto
std::map<int, float> s_previo;                 // cambios sin guardar del usuario que quedaron tapados por un preset: vuelven al sacarlo
bool s_conCal = false, s_leyendo = false;      // la ultima vez habia una calidad puesta / LoadConfig a medio hacer
struct Copia { bool hay = false, conCal = false; std::vector<float> live; std::map<int, float> puesto, capas, mios, previo; std::map<std::string, float> ropa, ropaMia, ropaPuesta; } s_copia;   // como estaba todo al empezar una prueba
struct Medida { double esperar = 8.0, seg = 0; std::vector<float> ms; bool subiendo = false, bajo = false; } s_med;
PresetFile s_cal; std::string s_calFile;       // preset de calidad leido
float s_opcIni[4] = {};                        // [Opciones]: lo que trae el ini
int s_esc = 0, s_poner = 0; bool s_pausa = false, s_pend = false, s_corte = false, s_leido = false;
std::string s_pc, s_pcCorta; float s_vramMB = 0; bool s_dxr = false; std::string s_estado;

std::string Recorte(const std::string& s) { const size_t a = s.find_first_not_of(" \t\r\n"), b = s.find_last_not_of(" \t\r\n"); return a == std::string::npos ? "" : s.substr(a, b - a + 1); }
std::wstring Archivo() { return g_cfg.baseDir + L"calidad.ini"; }
std::string Clave(int k) { char b[16]; if (k / 4) snprintf(b, sizeof b, "%c%d", "xyzw"[k % 4], k / 4); else snprintf(b, sizeof b, "%c", "xyzw"[k % 4]); return b; }
int ClaveDe(const std::string& n) {
    if (n.empty()) return -1;
    const char* p = strchr("xyzw", tolower((unsigned char)n[0])); if (!p || !*p) return -1;
    for (size_t i = 1; i < n.size(); i++) if (!isdigit((unsigned char)n[i])) return -1;
    const int f = n.size() > 1 ? atoi(n.c_str() + 1) : 0; return f >= 0 && f < kParamCount ? f * 4 + (int)(p - "xyzw") % 4 : -1;
}
// filas que un preset no toca: camara libre, medidor, atajo de la ropa y las que Agustin fijo, mas las vistas de diagnostico
bool Prohibida(int k) { const int f = k / 4; return f == 344 || f == 345 || f == 346 || f == 375 || f == 181 || f == 305 || f == 595 || f == 879 || FindDebugParam(f, k % 4) != nullptr; }
bool Probando() { return PanelTesting() || MenuTestActive() || MenuHangActive() || CardTestActive(); }

void LeerEstado() {
    s_modo = "auto"; s_nivel = 0; s_firma.clear(); s_hecho = false; s_mios.clear(); s_ropaMia.clear(); for (float& m : s_ms) m = 0;
    std::ifstream f(Archivo(), std::ios::binary); std::string l, sec;
    while (f && std::getline(f, l)) {
        l = Recorte(l); if (l.empty() || l[0] == ';') continue;
        if (l[0] == '[') { sec = l; continue; }
        const size_t e = l.find('='); if (e == std::string::npos) continue;
        const std::string k = Recorte(l.substr(0, e)), v = Recorte(l.substr(e + 1));
        if (sec == "[Calidad]") {
            if (k == "modo") s_modo = v; else if (k == "nivel") s_nivel = std::clamp(atoi(v.c_str()), 0, 4); else if (k == "pc") s_firma = v;
            else if (k == "medido") s_hecho = atoi(v.c_str()) != 0; else if (k.size() == 3 && k.rfind("ms", 0) == 0 && k[2] >= '1' && k[2] <= '4') s_ms[k[2] - '0'] = (float)atof(v.c_str());
        } else if (sec == "[Constants]") { const int c = ClaveDe(k); if (c >= 0 && !Prohibida(c)) s_mios[c] = (float)atof(v.c_str()); }
        else if (sec == "[Ropa]") s_ropaMia[k] = (float)atof(v.c_str());
    }
    s_modoArch = s_modo;
}
bool EscribirEstado() {
    const std::wstring tmp = Archivo() + L".tmp";
    { std::ofstream f(tmp, std::ios::binary | std::ios::trunc); if (!f) return false;
      f << "; PES21 FX - calidad elegida y lo que se midio en esta PC (lo escribe el menu Insert, pestana Calidad y presets). Borrar este archivo = volver a detectar\r\n[Calidad]\r\n";
      f << "; auto, personal (los valores de PES21FX.ini) o el nombre de un archivo de PES21FX\\presets\r\nmodo = " << s_modoArch << "\r\nnivel = " << s_nivel << "\r\nmedido = " << (s_hecho ? 1 : 0) << "\r\npc = " << s_firma << "\r\n";
      for (int i = 1; i <= 4; i++) if (s_ms[i] > 0) { char b[32]; snprintf(b, sizeof b, "ms%d = %.1f\r\n", i, s_ms[i]); f << b; }
      f << "\r\n; tus cambios encima de cualquier calidad\r\n[Constants]\r\n";
      for (auto& m : s_copia.hay ? s_copia.mios : s_mios) { char b[48]; snprintf(b, sizeof b, "%s = %g\r\n", Clave(m.first).c_str(), m.second); f << b; }   // en una prueba, los de antes
      if (!s_ropaMia.empty()) { f << "\r\n; lo que tenia cloth.ini antes del preset (vuelve solo al sacarlo)\r\n[Ropa]\r\n"; for (auto& m : s_ropaMia) { char b[96]; snprintf(b, sizeof b, "%s = %g\r\n", m.first.c_str(), m.second); f << b; } }
      if (!f) return false; }
    return MoveFileExW(tmp.c_str(), Archivo().c_str(), MOVEFILE_REPLACE_EXISTING) != 0;
}

// el archivo que toca ahora ("" = ninguno)
std::string ArchivoActivo() {
    if (s_modo == "personal") return "";
    const std::string au = s_nivel > 0 ? kNivel[s_nivel] : "";
    if (s_modo == "auto") return au;
    return s_modo;
}
void Cargar(const std::string& f) {
    if (f == s_calFile) return;
    s_calFile = f; s_cal = PresetFile();
    if (!f.empty() && !ReadPreset(PresetRuta(f), s_cal)) { s_cal = PresetFile(); Log("calidad: no se pudo leer presets\\%s (quedan tus valores)", f.c_str()); }
}
void Sumar(std::map<int, float>& w, const PresetFile& p) {
    auto pon = [&](int f, int c, float v) { const int k = f * 4 + c; if (!Prohibida(k) && std::isfinite(v)) w[k] = v; };
    for (auto& t : p.tarjetas) for (auto& g : g_cfg.groups) {
        if (g.tIdx < 0 || _stricmp(g.id.c_str(), t.first.c_str()) != 0) continue;
        const float b = g_cfg.base[g.tIdx][g.tComp]; pon(g.tIdx, g.tComp, t.second ? (b > 0.5f ? b : g.tLast > 0.5f ? g.tLast : 1.0f) : 0.0f);
    }
    for (auto& v : p.values) pon(v.idx, v.comp, v.value);
    for (auto& v : s_esc == 2 ? p.repeticion : p.jugar) if (s_esc) pon(v.idx, v.comp, v.value);
}
// valor de una fila: si una tecla la tiene tomada (interruptor con tecla), el que la tecla va a devolver
float Vivo(int k) { const float* h = TeclaGuarda(k / 4, k % 4); return h ? *h : g_cfg.live[k / 4][k % 4]; }
void Pon(int k, float v) { float* h = TeclaGuarda(k / 4, k % 4); (h ? *h : g_cfg.live[k / 4][k % 4]) = v; }
bool Igual(float a, float b) { return fabsf(a - b) <= 1e-6f; }
// cloth.ini: lo que el usuario movio en la pagina Ropa encima del preset queda como suyo
bool RecogerRopa() {
    if (!g_cfg.clothFound || s_leyendo || Probando()) return false;
    bool mia = false;
    for (auto& p : s_ropaPuesta) { auto it = g_cfg.clothVals.find(p.first); if (it != g_cfg.clothVals.end() && fabsf(it->second - p.second) > 1e-5f && s_ropaMia.count(p.first)) { s_ropaMia[p.first] = it->second; p.second = it->second; mia = true; } }
    return mia;
}
// lo que el usuario movio encima de lo que pusimos pasa a ser suyo (capa 4), solo con una calidad puesta y nunca lo de una prueba
void Recoger() {
    if (!s_conCal || s_leyendo || Probando()) return;
    for (auto& a : s_puesto) {
        const float v = Vivo(a.first); if (Igual(v, a.second) || !std::isfinite(v)) continue;
        auto c = s_capas.find(a.first); if (c != s_capas.end() && Igual(v, c->second)) s_mios.erase(a.first); else s_mios[a.first] = v;
        a.second = v;
    }
}
// cloth.ini: el preset pone sus claves y al sacarlo vuelve lo que habia
void Ropa(const std::map<std::string, float>& w) {
    if (!g_cfg.clothFound) return;
    bool toca = false, mia = RecogerRopa(); auto pon = [&](const std::string& k, float v) { float& x = g_cfg.clothVals[k]; if (fabsf(x - v) > 1e-5f) { x = v; toca = true; } };
    std::vector<std::string> vuelven; for (auto& m : s_ropaMia) if (!w.count(m.first)) { pon(m.first, m.second); s_ropaPuesta[m.first] = m.second; vuelven.push_back(m.first); }
    for (auto& a : w) { auto it = g_cfg.clothVals.find(a.first); if (it == g_cfg.clothVals.end()) continue;   // solo claves que ya estan en el archivo
        if (!s_ropaMia.count(a.first)) { s_ropaMia[a.first] = it->second; mia = true; }
        pon(a.first, a.second); s_ropaPuesta[a.first] = a.second; }
    // lo del usuario se olvida recien cuando ya esta escrito en cloth.ini (si el juego se cierra en el medio, vuelve la proxima vez)
    if (!vuelven.empty() && (!toca || SaveCloth())) { for (auto& k : vuelven) { s_ropaMia.erase(k); s_ropaPuesta.erase(k); } mia = true; }
    else if (toca) { g_cfg.clothDirty = true; g_cfg.clothChangeT = Now(); }
    if (mia) EscribirEstado();
}
void Poner(bool recoger) {
    if (recoger) Recoger();
    Cargar(ArchivoActivo());
    PresetFile sus; const PresetFile* cal = &s_cal;
    if (s_cal.soloPausa && (!s_pausa || s_corte)) {   // "Maximo sin LOD": fuera de la repeticion en pausa manda el nivel de siempre
        cal = &sus; if (s_nivel > 0) ReadPreset(PresetRuta(kNivel[s_nivel]), sus); }
    std::map<int, float> w;
    Sumar(w, g_cfg.presetActive); Sumar(w, *cal);   // el del estadio guarda TODO el menu: la calidad va encima o no haria nada
    s_capas = w; const bool sumaMios = !s_calFile.empty() && !(cal == &s_cal && s_cal.soloPausa);   // sin LOD se compara el preset puro
    // filas que un preset tapa recien ahora y el usuario tenia movidas sin guardar: con una calidad ya puesta son cambios suyos encima; si no, vuelven al sacarlo
    for (auto& a : w) { if (s_puesto.count(a.first)) continue;
        const float v = Vivo(a.first); auto pr = s_previo.find(a.first);
        if (!std::isfinite(v) || Igual(v, g_cfg.base[a.first / 4][a.first % 4]) || (pr != s_previo.end() && Igual(v, pr->second))) continue;
        if (s_conCal && !Probando()) s_mios[a.first] = v; else s_previo[a.first] = v; }
    if (sumaMios) for (auto& m : s_mios) w[m.first] = m.second;
    for (auto& a : s_puesto) if (!w.count(a.first)) { auto pr = s_previo.find(a.first); Pon(a.first, pr != s_previo.end() ? pr->second : g_cfg.base[a.first / 4][a.first % 4]); }
    for (auto& a : w) Pon(a.first, a.second);
    s_conCal = !s_calFile.empty();
    if (!s_conCal) for (auto it = s_previo.begin(); it != s_previo.end();) if (!w.count(it->first)) it = s_previo.erase(it); else ++it;
    s_puesto.swap(w); s_poner++;
    { std::map<std::string, float> r = g_cfg.presetActive.ropa; for (auto& a : cal->ropa) r[a.first] = a.second; Ropa(r); }
    float o[4]; for (int i = 0; i < 4; i++) { o[i] = s_opcIni[i]; if (g_cfg.presetActive.opc[i] > -900.0f) o[i] = g_cfg.presetActive.opc[i]; if (cal->opc[i] > -900.0f) o[i] = cal->opc[i]; }
    g_cfg.aniso = std::clamp((int)o[0], 1, 16); g_cfg.mipBias = std::clamp(o[1], -2.0f, 2.0f); g_cfg.motorShadowRes = std::clamp((int)o[2], 0, 8192); g_cfg.motorCascadeScale = std::clamp(o[3], 0.0f, 4.0f);
}

// ---------------------------------------------------------------- la PC
bool Rayos12(IDXGIAdapter* ad) {
    HMODULE m = LoadLibraryW(L"d3d12.dll"); if (!m) return false;
    typedef HRESULT (WINAPI *Pfn)(IUnknown*, D3D_FEATURE_LEVEL, REFIID, void**); const Pfn p = (Pfn)GetProcAddress(m, "D3D12CreateDevice");
    ID3D12Device* d = nullptr; if (!p || FAILED(p(ad, D3D_FEATURE_LEVEL_12_0, __uuidof(ID3D12Device), (void**)&d)) || !d) return false;
    D3D12_FEATURE_DATA_D3D12_OPTIONS5 o{}; const bool ok = SUCCEEDED(d->CheckFeatureSupport(D3D12_FEATURE_D3D12_OPTIONS5, &o, sizeof o)) && o.RaytracingTier >= D3D12_RAYTRACING_TIER_1_1;
    d->Release(); return ok;
}
int NivelDeLaPC(float mb, bool dxr, UINT w, UINT h) {
    int n = mb < 3500.0f ? 1 : mb < 11000.0f || !dxr ? 2 : 3;
    const double mp = w * (double)h / 1e6; if (mp > 3.0) n--; if (mp > 6.0) n--;
    return std::clamp(n, 1, 3);
}
void Detectar(UINT w, UINT h) {   // sin g_cfgMutex: abrir el D3D12 tarda ~100 ms la primera vez
    IDXGIDevice* xd = nullptr; IDXGIAdapter* ad = nullptr; DXGI_ADAPTER_DESC d{};
    if (SUCCEEDED(g_dev.dev->QueryInterface(__uuidof(IDXGIDevice), (void**)&xd)) && xd) { xd->GetAdapter(&ad); xd->Release(); }
    if (!ad) { Log("calidad: no se pudo leer la placa"); return; }
    ad->GetDesc(&d); static int s_rt = -1; if (s_rt < 0) s_rt = Rayos12(ad) ? 1 : 0; ad->Release();
    char nm[256] = ""; WideCharToMultiByte(CP_UTF8, 0, d.Description, -1, nm, sizeof nm, nullptr, nullptr);
    const float mb = (float)(d.DedicatedVideoMemory / 1048576.0); const int hilos = (int)GetActiveProcessorCount(ALL_PROCESSOR_GROUPS);
    char fi[400]; snprintf(fi, sizeof fi, "%s, %.0f MB, rayos %s, %d hilos, %ux%u, v%d", nm, mb, s_rt ? "si" : "no", hilos, w, h, kVersion);
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    s_vramMB = mb; s_dxr = s_rt != 0; s_pc = fi; snprintf(fi, sizeof fi, "%s, %.0f GB, %ux%u", nm, mb / 1024.0f, w, h); s_pcCorta = fi;
    if (s_firma == s_pc && s_nivel > 0) { Log("calidad: %s. Misma PC: nivel %d%s, modo %s", s_pc.c_str(), s_nivel, s_hecho ? " ya medido" : ", falta medirlo", s_modo.c_str()); return; }
    s_firma = s_pc; s_nivel = NivelDeLaPC(mb, s_dxr, w, h); s_hecho = false; s_med = Medida(); for (float& m : s_ms) m = 0;
    Log("calidad: PC detectada: %s. Arranca en el nivel %d (modo %s) y se ajusta en el primer partido", s_pc.c_str(), s_nivel, s_modo.c_str());
    EscribirEstado(); if (Probando()) s_pend = true; else Poner(true);
}

// ---------------------------------------------------------------- medida del primer partido
void Nivel(int n, double espera) { s_nivel = std::clamp(n, 1, 4); s_med.seg = 0; s_med.esperar = espera; s_med.ms.clear(); Poner(true); EscribirEstado(); }
void Terminar(const char* por) { s_hecho = true; s_med = Medida(); EscribirEstado(); Log("calidad: queda el nivel %d (%.1f ms): %s", s_nivel, s_ms[s_nivel], por); }
void Medir(double dt, bool corre) {   // corre = el reloj del partido avanzo hace nada (en el menu de pausa no)
    std::lock_guard<std::mutex> lk(g_cfgMutex);
    if (s_modo != "auto" || s_hecho || s_nivel < 1) return;
    DWORD pid = 0; GetWindowThreadProcessId(GetForegroundWindow(), &pid);
    if (s_esc != 1 || !corre || g_cfg.bypass || g_menuOpen || Probando() || FreeCamActive() || pid != GetCurrentProcessId() || dt > 1.0) { s_med.seg = 0; s_med.ms.clear(); return; }
    s_med.seg += dt; if (s_med.seg < s_med.esperar) return;
    s_med.ms.push_back((float)(dt * 1000.0)); if (s_med.seg < s_med.esperar + 5.0 || s_med.ms.size() < 20) return;
    std::nth_element(s_med.ms.begin(), s_med.ms.begin() + s_med.ms.size() / 2, s_med.ms.end());
    const float med = s_med.ms[s_med.ms.size() / 2]; const int n = s_nivel; s_ms[n] = med; const bool bien = med <= kObjetivoMs * 1.1;
    Log("calidad: nivel %d medido jugando: %.1f ms (%.0f FPS) en %d cuadros", n, med, 1000.0 / med, (int)s_med.ms.size());
    if (s_med.subiendo) { if (bien) Terminar("el nivel de arriba tambien llega a 60"); else { Nivel(n - 1, 3.0); Terminar("el de arriba no llega a 60"); } return; }
    if (s_med.bajo && s_ms[n + 1] > 0 && med > s_ms[n + 1] * 0.92f) { Nivel(n + 1, 3.0); Terminar("bajar no ayudaba: frena otra cosa (procesador o limite de cuadros)"); return; }
    if (!bien) { if (n > 1) { s_med.bajo = true; Nivel(n - 1, 3.0); } else Terminar("es el mas liviano y no llega a 60"); return; }
    const int tope = s_vramMB >= 11000.0f ? 4 : 3;
    if (!s_med.bajo && n < tope) { s_med.subiendo = true; Nivel(n + 1, 3.0); } else Terminar("llega a 60");
}

// preset nuevo o editado: escribe cada valor en su lugar sin perder comentarios. En [Jugando] / [Repeticion] si la fila ya estaba en esa seccion
bool EscribirPreset(const std::string& file, const std::map<int, float>& v) {
    std::vector<std::string> ls; { std::ifstream f(PresetRuta(file), std::ios::binary); std::string l; while (f && std::getline(f, l)) { if (!l.empty() && l.back() == '\r') l.pop_back(); ls.push_back(l); } }
    if (ls.empty()) return false;
    std::map<int, float> falta = v; std::string sec; size_t fin = 0; const char* esc = s_esc == 2 ? "[Repeticion]" : s_esc == 1 ? "[Jugando]" : "";
    for (int vuelta = 0; vuelta < 2; vuelta++) { sec.clear();
        for (size_t i = 0; i < ls.size(); i++) { const std::string l = Recorte(ls[i]);
            if (!l.empty() && l[0] == '[') sec = l;
            if (sec == "[Constants]" && !l.empty()) fin = i + 1;
            if (l.empty() || l[0] == ';' || l[0] == '[' || sec != (vuelta ? "[Constants]" : esc)) continue;
            const size_t e = l.find('='); if (e == std::string::npos) continue;
            const int k = ClaveDe(Recorte(l.substr(0, e))); auto it = falta.find(k); if (it == falta.end()) continue;
            char b[48]; snprintf(b, sizeof b, "%s = %g", Clave(k).c_str(), it->second); const size_t c = l.find(';'); ls[i] = b + (c == std::string::npos ? std::string() : "   " + l.substr(c)); falta.erase(it);
        } }
    if (!falta.empty()) { if (!fin) { ls.push_back(""); ls.push_back("[Constants]"); fin = ls.size(); }
        std::vector<std::string> mas; for (auto& k : falta) { char b[48]; snprintf(b, sizeof b, "%s = %g", Clave(k.first).c_str(), k.second);
            std::string t = b; for (auto& g : g_cfg.groups) { if (g.tIdx == k.first / 4 && g.tComp == k.first % 4) { t += "   ; " + g.title; break; } bool ya = false;
                for (auto& s : g.sliders) if (s.ext.empty() && s.idx == k.first / 4 && s.comp == k.first % 4) { t += "   ; " + g.title + ": " + s.label; ya = true; break; } if (ya) break; }
            mas.push_back(t); }
        ls.insert(ls.begin() + fin, mas.begin(), mas.end()); }
    std::ofstream o(PresetRuta(file), std::ios::binary | std::ios::trunc); if (!o) return false;
    for (auto& l : ls) o << l << "\r\n"; return (bool)o;
}
// todo lo del menu que hoy es distinto del ini, mas lo tocado encima de la calidad
std::map<int, float> Cambiado(bool todo) {
    Recoger(); std::map<int, float> v;
    auto mira = [&](int f, int c) { if (f < 0) return; const int k = f * 4 + c; if (Prohibida(k)) return; const float x = g_cfg.live[f][c];
        if (todo || (!s_puesto.count(k) && fabsf(x - g_cfg.base[f][c]) > 1e-6f)) v[k] = x; };
    for (auto& g : g_cfg.groups) { mira(g.tIdx, g.tComp); for (auto& s : g.sliders) if (s.ext.empty()) for (int i = 0; i < ((s.fmt == "color" && s.comp <= 1) ? 3 : 1); i++) mira(s.idx, s.comp + i); }
    for (auto& m : s_mios) v[m.first] = m.second;
    return v;
}
} // namespace

void CapasPonerUnlocked() { if (!s_leido || s_leyendo) return; if (Probando()) { s_pend = true; return; } Poner(true); }
// despues de leer el ini (live = ini): las capas se ponen de nuevo, sin tomar como cambio del usuario lo que puso la recarga
void CapasLeyendo(bool si) { std::lock_guard<std::mutex> lk(g_cfgMutex); s_leyendo = si; }   // mientras se relee el ini nadie arma ni junta capas
float CalidadValorGuardado(int idx, int comp) {   // a donde vuelve una fila con "descartar": con una calidad puesta, al valor de la calidad
    if (s_conCal) { auto it = s_capas.find(idx * 4 + comp); if (it != s_capas.end()) return it->second; }
    return g_cfg.base[idx][comp];
}
void CapasTrasLeer() {
    std::lock_guard<std::mutex> lk(g_cfgMutex); s_leyendo = false;
    s_opcIni[0] = (float)g_cfg.aniso; s_opcIni[1] = g_cfg.mipBias; s_opcIni[2] = (float)g_cfg.motorShadowRes; s_opcIni[3] = g_cfg.motorCascadeScale;
    LeerEstado(); s_leido = true; s_puesto.clear(); s_capas.clear(); s_previo.clear(); s_conCal = false; s_copia = Copia(); s_calFile = "?"; Poner(false);
}
bool PresetCubre(int idx, int comp) {
    auto it = s_puesto.find(idx * 4 + comp); if (it == s_puesto.end()) return false;
    return s_conCal || fabsf(g_cfg.live[idx][comp] - it->second) < 1e-6f;   // sobre un preset de estadio, lo tocado a mano si va al ini (como antes)
}
void CalidadAlGuardarUnlocked() { Recoger(); RecogerRopa(); if (!EscribirEstado()) Log("calidad: no se pudo escribir calidad.ini"); }

static bool ElegirUnlocked(const std::string& modo, bool guardar) {
    if (!s_leido || s_leyendo) return false;
    if (modo != "auto" && modo != "personal") {
        if (modo.rfind("calidad_", 0) != 0 || modo.find_first_of("\\/:") != std::string::npos || GetFileAttributesW(PresetRuta(modo).c_str()) == INVALID_FILE_ATTRIBUTES) return false; }
    Recoger(); s_modo = modo; if (guardar) s_modoArch = modo; s_corte = false; s_calFile = "?"; Poner(false);
    Log("calidad: modo %s%s (%d valores puestos)", modo.c_str(), guardar ? "" : " (prueba, no se guarda)", (int)s_puesto.size());
    if (guardar) EscribirEstado();
    return true;
}
bool CalidadElegir(const std::string& modo, bool guardar) { std::lock_guard<std::mutex> lk(g_cfgMutex); return ElegirUnlocked(modo, guardar); }
void CalidadFinPrueba() {   // con g_cfgMutex tomado (TestEnd, ya apagada la prueba): todo como estaba al empezar
    if (!s_leido) return;
    const std::string antes = s_modo; s_modo = s_modoArch; s_pend = false; s_corte = false;
    if (s_copia.hay) {
        std::map<int, float> t = s_puesto; for (auto& a : s_copia.puesto) t[a.first] = 0;
        for (auto& a : t) Pon(a.first, s_copia.live[a.first]);
        s_puesto = s_copia.puesto; s_capas = s_copia.capas; s_mios = s_copia.mios; s_previo = s_copia.previo; s_conCal = s_copia.conCal;
        if (g_cfg.clothVals != s_copia.ropa) { g_cfg.clothVals = s_copia.ropa; g_cfg.clothDirty = true; g_cfg.clothChangeT = Now(); }   // lo que la prueba haya movido de la ropa no es del usuario
        s_ropaMia = s_copia.ropaMia; s_ropaPuesta = s_copia.ropaPuesta; s_copia = Copia(); EscribirEstado();
    }
    s_calFile = "?"; Poner(false); if (antes != s_modo) Log("calidad: fin de la prueba, vuelve el modo %s", s_modo.c_str());
}
void CalidadInicioPrueba() {   // con g_cfgMutex tomado, ANTES de marcar la prueba
    if (!s_leido) return;
    Recoger(); if (RecogerRopa()) EscribirEstado();
    s_copia.live.resize(kParamCount * 4); for (int k = 0; k < kParamCount * 4; k++) s_copia.live[k] = Vivo(k);
    s_copia.puesto = s_puesto; s_copia.capas = s_capas; s_copia.mios = s_mios; s_copia.previo = s_previo; s_copia.conCal = s_conCal; s_copia.ropa = g_cfg.clothVals; s_copia.ropaMia = s_ropaMia; s_copia.ropaPuesta = s_ropaPuesta; s_copia.hay = true;
}

// hilo de render, cada cuadro (PollMatch), sin g_cfgMutex
void CalidadTick() {
    const double t = Now(); static double ant = 0; const double dt = ant > 0 ? t - ant : 0; ant = t;
    if (!s_leido) return;
    {   static UINT w = 0, h = 0, vw = 0, vh = 0; static int q = 0;   // la resolucion tiene que quedarse quieta 2 segundos
        if (g_bbW != vw || g_bbH != vh) { vw = g_bbW; vh = g_bbH; q = 0; } else q++;
        if (g_dev.dev && vw > 640 && q == 120 && (vw != w || vh != h)) { w = vw; h = vh; Detectar(w, h); } }
    // escena: 0 menus, 1 partido en vivo, 2 repeticion o cinematica. Con el reloj detenido y la camara del partido (pausa, pelota parada) sigue la que habia
    static int tick = -1; const int tk = g_simTick.load(std::memory_order_relaxed), cam = CamPluginTipo(); const bool mueve = tk >= 0 && tk != tick; tick = tk; static double tm = -10; if (mueve) tm = t;
    const bool rep = ReplayNow() || ReplayViewerCalled() || cam == 3; int esc = s_esc;
    static int otra = 0; otra = tk >= 0 && !mueve && cam == 0 ? otra + 1 : 0;
    if (rep) esc = 2; else if (tk < 0) esc = 0; else if (mueve && (cam == 1 || cam == 2)) esc = 1; else if (otra >= 3) esc = 2;   // cinematica: planos de cerca con el reloj parado
    static double pos = 0; static int quieto = 0; double p = 0; if (rep && ReplayCursor(&p)) { quieto = fabs(p - pos) < 0.001 ? quieto + 1 : 0; pos = p; } else quieto = 0;
    const bool pausa = quieto > 8;
    {   std::lock_guard<std::mutex> lk(g_cfgMutex);
        static int lentos = 0; const bool sinLod = s_cal.soloPausa && s_pausa && !s_corte;
        lentos = sinLod && dt > 0.4 && dt < 20.0 ? lentos + (dt > 1.0 ? 3 : 1) : 0;   // dos cuadros de mas de 1 s alcanzan (Windows corta la placa a los 2 s)
        static int nr = 0; if (++nr >= 120) { nr = 0; if (RecogerRopa()) EscribirEstado(); }
        if (lentos >= 6) { s_corte = true; lentos = 0; s_estado = TRS("Maximo sin LOD se apago solo: cada cuadro tardaba mas de 400 ms."); Log("calidad: %s", s_estado.c_str()); s_pend = true; }
        if (esc != s_esc || pausa != s_pausa) { const bool e = esc != s_esc; s_esc = esc; s_pausa = pausa;
            if ((e && (!s_cal.jugar.empty() || !s_cal.repeticion.empty() || !g_cfg.presetActive.jugar.empty() || !g_cfg.presetActive.repeticion.empty())) || s_cal.soloPausa) s_pend = true; }
        if (s_leyendo) return;
        if (s_pend && !Probando()) { s_pend = false; Poner(true); }
        else if (s_pend && s_cal.soloPausa) { s_pend = false; Poner(false); }   // medirlo desde el control remoto
    }
    Medir(dt, t - tm < 0.4);
}

std::string CalidadJson() {
    std::lock_guard<std::mutex> lk(g_cfgMutex); auto esc = [](const std::string& s) { std::string o; for (char c : s) { if (c == '"' || c == '\\') o += '\\'; if ((unsigned char)c >= 32) o += c; } return o; };
    char b[900]; snprintf(b, sizeof b, "{\"ok\":1,\"modo\":\"%s\",\"activo\":\"%s\",\"nivel\":%d,\"medido\":%d,\"ms\":[%.1f,%.1f,%.1f,%.1f],\"escena\":%d,\"pausa\":%d,\"puestos\":%d,\"mios\":%d,\"corte\":%d,\"pc\":\"%s\"}",
        esc(s_modo).c_str(), esc(s_calFile).c_str(), s_nivel, s_hecho ? 1 : 0, s_ms[1], s_ms[2], s_ms[3], s_ms[4], s_esc, s_pausa ? 1 : 0, (int)s_puesto.size(), (int)s_mios.size(), s_corte ? 1 : 0, esc(s_pc).c_str());
    return b;
}

// pestana Calidad y presets (con g_cfgMutex tomado)
bool CalidadDraw() {
    const int antes = s_poner;
    static std::vector<PresetFile> ps; static double tp = -10; static char nombre[64] = "";
    if (Now() - tp > 2.0) { tp = Now(); std::vector<PresetFile> a; ScanPresets(a); ps.clear(); for (auto& p : a) if (p.file.rfind("calidad_", 0) == 0) ps.push_back(p); }
    ImGui::TextWrapped("%s", TRS("Calidad: un preset puede prender, apagar y cambiar cualquier opcion del mod. Tus valores no se pierden: con \"Mis valores\" vuelven tal cual."));
    if (!s_pcCorta.empty()) ImGui::TextDisabled(TRS("Tu PC: %s"), s_pcCorta.c_str());
    if (s_modo == "auto" && s_nivel > 0) {
        std::string nm = kNivel[s_nivel]; for (auto& p : ps) if (p.file == nm && !p.name.empty()) nm = p.name;
        if (s_hecho) ImGui::TextColored(ImVec4(0.45f, 0.85f, 0.55f, 1), TRS("Automatica: %s (%.0f FPS medidos jugando)"), nm.c_str(), s_ms[s_nivel] > 0 ? 1000.0f / s_ms[s_nivel] : 0.0f);
        else ImGui::TextColored(ImVec4(0.95f, 0.75f, 0.35f, 1), TRS("Automatica: %s. Se ajusta sola en el proximo partido (unos 15 segundos jugando)."), nm.c_str());
    }
    std::string pide; int n = 0;
    auto boton = [&](const char* txt, const std::string& modo) {
        const bool on = s_modo == modo; const float w = ImGui::CalcTextSize(txt).x + 24.0f;
        if (n++ && ImGui::GetItemRectMax().x + w + 8.0f < ImGui::GetWindowPos().x + ImGui::GetWindowContentRegionMax().x) ImGui::SameLine();
        if (on) ImGui::PushStyleColor(ImGuiCol_Button, ImVec4(0.20f, 0.50f, 0.32f, 1)); if (ImGui::Button(txt)) pide = modo; if (on) ImGui::PopStyleColor(); };
    boton(TRS("Automatica"), "auto"); for (auto& p : ps) { ImGui::PushID(p.file.c_str()); boton(p.name.empty() ? p.file.c_str() : p.name.c_str(), p.file); ImGui::PopID(); } boton(TRS("Mis valores"), "personal");
    if (!pide.empty() && !Probando()) { s_estado.clear(); ElegirUnlocked(pide, true); }
    if (s_cal.soloPausa) ImGui::TextDisabled("%s", TRS("Este preset solo actua con la repeticion en pausa; el resto del tiempo sigue la calidad automatica."));
    if (!s_calFile.empty()) {
        int m = (int)s_mios.size(); for (auto& a : s_puesto) if (!s_mios.count(a.first) && fabsf(g_cfg.live[a.first / 4][a.first % 4] - a.second) > 1e-6f) m++;
        if (ImGui::Button(TRS("Guardar mis cambios en este preset"))) { const auto v = Cambiado(false); const bool ok = EscribirPreset(s_calFile, v);
            if (ok) { s_mios.clear(); s_calFile = "?"; Poner(false); EscribirEstado(); } s_estado = ok ? std::to_string(v.size()) + TRS(" valores guardados en el preset.") : TRS("No se pudo guardar el preset."); }
        if (ImGui::IsItemHovered()) ImGui::SetTooltip("%s", TRS("Apaga, prende o cambia lo que quieras en cualquier pagina del menu y despues toca este boton: queda dentro del preset puesto."));
        if (m) { ImGui::SameLine(); char b[96]; snprintf(b, sizeof b, TRS("Olvidar mis cambios (%d)"), m); if (ImGui::Button(b)) { s_mios.clear(); Poner(false); EscribirEstado(); s_estado = TRS("Queda el preset tal cual."); } }
    }
    ImGui::SetNextItemWidth(220.0f); ImGui::InputText(TRS("Nombre##cal"), nombre, sizeof nombre); ImGui::SameLine(); ImGui::BeginDisabled(!nombre[0]);
    if (ImGui::Button(TRS("Crear preset con todo lo de ahora"))) {
        std::string id; for (const char* c = nombre; *c; c++) { const unsigned char u = (unsigned char)*c; if (u < 128 && isalnum(u)) id += (char)tolower(u); else if (!id.empty() && id.back() != '_') id += '_'; }
        const std::string f = "calidad_9_" + (id.empty() ? std::string("propio") : id) + ".ini"; CreateDirectoryW(PresetRuta("").c_str(), nullptr);
        if (GetFileAttributesW(PresetRuta(f).c_str()) != INVALID_FILE_ATTRIBUTES) s_estado = TRS("Ya hay un preset con ese nombre.");
        else { { std::ofstream o(PresetRuta(f), std::ios::binary | std::ios::trunc); o << "; PES21 FX - preset de calidad propio\r\n[Preset]\r\nname = " << nombre << "\r\nauthor = \r\nstadium = -1\r\n\r\n[Constants]\r\n"; }
            const auto v = Cambiado(true); if (EscribirPreset(f, v)) { s_mios.clear(); ElegirUnlocked(f, true); nombre[0] = 0; tp = -10; s_estado = std::to_string(v.size()) + TRS(" valores guardados en el preset."); } else s_estado = TRS("No se pudo guardar el preset."); } }
    ImGui::EndDisabled();
    if (ImGui::Button(TRS("Detectar la PC de nuevo"))) { s_nivel = s_vramMB > 0 ? NivelDeLaPC(s_vramMB, s_dxr, g_bbW, g_bbH) : 2; s_hecho = false; for (float& x : s_ms) x = 0; s_med = Medida(); ElegirUnlocked("auto", true); s_estado = TRS("Se mide de nuevo en el proximo partido."); }
    if (!s_estado.empty()) ImGui::TextDisabled("%s", s_estado.c_str());
    ImGui::Separator();
    return s_poner != antes;   // cambio todo de golpe: no es un paso para deshacer con Ctrl+Z
}

} // namespace fx
