// PES21 FX - SOL REAL POR ESTADIO (26/12 tc7k1c), fila 903. Agustin 26/12: "el color el lot , la exposicion y demas deberia ser capaz de adaptarse a
// distintas situaciones , ... tipos de estadio , geografia localizacion dle estadio, de donde viene la luz" y "se tiene que automatizar".
//
// El motor YA calcula el sol con astronomia: Sky_UpdB 0x14195af70 toma de la atmosfera la longitud (+0xc0), la latitud (+0xc4), el norte del
// estadio (+0xcc, grados), la fecha y la hora (+0x170) y el GMT (+0x1d4), y de ahi salen la direccion, el color, el cielo, la luz de ambiente y las
// sombras. Lo que falla son los datos: los estadios agregados suelen traer los de otra ciudad. Aca, MIENTRAS corre esa funcion, se ponen los del
// estadio (PES21FX\estadios_sol.txt) y despues se devuelven los que habia: no queda nada cambiado en la memoria del juego y no se toca sol_parche.
//
// Cuentas (comprobadas con el registro del 04/11: Buenos Aires, 2019-04-08 15:01, GMT -3, norte 96: 0.2 grados de diferencia):
//   angulo en el piso, de +X hacia +Z = rumbo del sol (desde el norte, hacia el este) - 90 - norte del estadio
//   la camara de TV esta del lado -Z y mira hacia +Z: norte del estadio = rumbo hacia donde mira la camara de TV - 180
// Fecha: el partido trae una fija para cualquier hemisferio. "Verano" en el sur es enero, no julio: sin esto el sol de Santiago saldria bajo.
//
// Fila 903: x 1 = prendido (0 = como antes), y 1 = dejar la fecha del partido, z grados que se suman al rumbo (para acomodarlo mirando), w libre.
#include "core.h"
#include <MinHook.h>
#include <atomic>
#include <cmath>
#include <map>
#include <mutex>
#include <string>
#include <algorithm>

namespace fx {
bool BancaLabInMatch();   // banca.cpp: corre el modo partido (carga, partido, cinematicas y repeticiones)

static const uintptr_t kSkyUpd = 0x14195af70ull, kAtmoUpd = 0x14195a680ull, kAtmoMan = 0x1437d59e8ull;
typedef void (__fastcall* FnSky)(char*);
static FnSky o_sky = nullptr; static bool s_tried = false;

struct EstSol { float lat = 0, lon = 0, rumbo = -1, gmt = 0; std::string nombre; };
static std::map<std::string, EstSol> s_tab;   // clave: carpeta del stadium-server en minusculas, o "#62" = numero del juego
static FILETIME s_ft{}; static double s_nextLook = 0.0;

struct Pedido { bool on = false, fecha = false, norteAbs = false; float lon = 0, lat = 0, norte = 0; int gmt = 0; unsigned short mes = 0, dia = 0; };
static bool Igual(const Pedido& a, const Pedido& b) {
    return a.on == b.on && a.fecha == b.fecha && a.norteAbs == b.norteAbs && a.lon == b.lon && a.lat == b.lat && a.norte == b.norte && a.gmt == b.gmt && a.mes == b.mes && a.dia == b.dia;
}
static std::mutex s_mx; static Pedido s_ped;
struct Hecho { int n = 0; unsigned short dt[6] = {}; float dir[3] = {}, lat = 0, lon = 0, norte = 0, latJ = 0, lonJ = 0, norteJ = 0; int gmt = 0, gmtJ = 0; };
static Hecho s_hecho;

struct Geo { float lon, lat, norte; int gmt; unsigned short dt[6]; };
static bool Leer(char* a, Geo& g) {   // sin objetos C++
    __try { g.lon = *(float*)(a + 0xc0); g.lat = *(float*)(a + 0xc4); g.norte = *(float*)(a + 0xcc); g.gmt = *(int*)(a + 0x1d4); memcpy(g.dt, a + 0x170, 12); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
static bool Poner(char* a, const Geo& g) {
    __try { *(float*)(a + 0xc0) = g.lon; *(float*)(a + 0xc4) = g.lat; *(float*)(a + 0xcc) = g.norte; *(int*)(a + 0x1d4) = g.gmt; memcpy(a + 0x170, g.dt, 12); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
static Geo Cambiar(const Geo& g, const Pedido& p) {
    Geo n = g; n.lon = p.lon; n.lat = p.lat; n.gmt = p.gmt; n.norte = p.norteAbs ? p.norte : g.norte + p.norte;
    if (p.fecha) { n.dt[1] = p.mes; n.dt[2] = p.dia; }
    return n;
}
static void __fastcall hk_sky(char* a) {
    Pedido p; { std::lock_guard<std::mutex> lk(s_mx); p = s_ped; }
    Geo g; if (!p.on || !Leer(a, g) || g.dt[1] < 1 || g.dt[1] > 12 || g.dt[3] > 23) { o_sky(a); return; }
    const Geo n = Cambiar(g, p);
    if (!Poner(a, n)) { o_sky(a); return; }
    o_sky(a);
    Poner(a, g);
    std::lock_guard<std::mutex> lk(s_mx); Hecho& h = s_hecho; h.n++; memcpy(h.dt, n.dt, 12); memcpy(h.dir, a + 0x130, 12);
    h.lat = n.lat; h.lon = n.lon; h.norte = n.norte; h.gmt = n.gmt; h.latJ = g.lat; h.lonJ = g.lon; h.norteJ = g.norte; h.gmtJ = g.gmt;
}
// el sol libre con "Sol real" (solibre.cpp) busca a que hora ese estadio tiene la altura pedida: tiene que usar el mismo lugar y la misma fecha
void SolEstadioGeo(float lonLat[2], int& gmt, unsigned short fecha[3]) {
    std::lock_guard<std::mutex> lk(s_mx); if (!s_ped.on) return;
    lonLat[0] = s_ped.lon; lonLat[1] = s_ped.lat; gmt = s_ped.gmt; if (s_ped.fecha) { fecha[1] = s_ped.mes; fecha[2] = s_ped.dia; }
}

static bool Legible(const void* p, size_t n) {
    MEMORY_BASIC_INFORMATION mi{};
    if (!p || !VirtualQuery(p, &mi, sizeof mi) || mi.State != MEM_COMMIT || (mi.Protect & (PAGE_NOACCESS | PAGE_GUARD))) return false;
    return (const char*)p + n <= (const char*)mi.BaseAddress + mi.RegionSize;
}
static bool LlamaUnaVez() {   // la firma: Atmo_Update tiene que llamar a esta funcion una sola vez, entre el gancho de RTMM y Atmo_Sub1
    int n = 0;
    __try { for (uintptr_t p = kAtmoUpd + 0x1d; p < 0x14195a810ull; p++) if (*(const unsigned char*)p == 0xE8) { int r; memcpy(&r, (const void*)(p + 1), 4); if (p + 5 + (intptr_t)r == kSkyUpd) n++; } } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
    return n == 1;
}
static void Instalar() {
    if (s_tried) return; s_tried = true;
    if ((uintptr_t)GetModuleHandleW(nullptr) != 0x140000000ull || !Legible((void*)kAtmoUpd, 0x1a0) || !Legible((void*)kSkyUpd, 16) || !LlamaUnaVez()) { Log("sol por estadio: NO disponible (el exe no tiene la llamada esperada a 0x14195af70): queda el sol del juego"); return; }
    if (MH_CreateHook((void*)kSkyUpd, (void*)&hk_sky, (void**)&o_sky) != MH_OK || MH_EnableHook((void*)kSkyUpd) != MH_OK) { o_sky = nullptr; Log("sol por estadio: NO disponible (no se pudo enganchar 0x14195af70)"); return; }
    Log("sol por estadio: listo (el motor calcula el sol con el lugar, la fecha y la orientacion de estadios_sol.txt)");
}
static int Atmosferas(bool rehacer) {   // cuantas hay vivas; rehacer = que el motor vuelva a calcular el sol y el cielo en el proximo cuadro
    if ((uintptr_t)GetModuleHandleW(nullptr) != 0x140000000ull || !Legible((void*)kAtmoMan, 8)) return 0;
    const char* m = *(const char* const volatile*)kAtmoMan; if (!Legible(m, 0xe8)) return 0;
    const int n = *(const volatile int*)(m + 0xd8); char* const* v = *(char* const* const volatile*)(m + 0xe0);
    if (n < 1 || n > 4 || !Legible(v, (size_t)n * 8)) return 0;
    if (rehacer) for (int i = 0; i < n; i++) if (Legible(v[i], 0x3d8)) InterlockedOr((volatile LONG*)(v[i] + 0x3d0), 1);
    return n;
}

static std::string Clave(std::string s) {   // igual que MatchInfo::stadiumPath: minusculas (solo ASCII), barra invertida, sin espacios en las puntas
    for (char& c : s) { if (c >= 'A' && c <= 'Z') c += 32; else if (c == '/') c = '\\'; }
    const size_t a = s.find_first_not_of(" \t"), b = s.find_last_not_of(" \t");
    return a == std::string::npos ? std::string() : s.substr(a, b - a + 1);
}
static void Cargar() {   // se vuelve a leer sola cuando el archivo cambia: se puede acomodar con el juego abierto
    const std::wstring f = g_cfg.baseDir + L"estadios_sol.txt"; WIN32_FILE_ATTRIBUTE_DATA d{};
    if (!GetFileAttributesExW(f.c_str(), GetFileExInfoStandard, &d)) { if (s_ft.dwLowDateTime || s_ft.dwHighDateTime) { s_tab.clear(); s_ft = {}; Log("sol por estadio: ya no esta estadios_sol.txt"); } return; }
    if (CompareFileTime(&d.ftLastWriteTime, &s_ft) == 0) return;
    FILE* h = _wfopen(f.c_str(), L"r"); if (!h) return;
    s_ft = d.ftLastWriteTime; s_tab.clear(); char lb[600]; int mal = 0, nId = 0;
    while (fgets(lb, sizeof lb, h)) {
        const char* l = strncmp(lb, "\xEF\xBB\xBF", 3) == 0 ? lb + 3 : lb;   // marca de UTF-8 del Bloc de notas
        if (l[0] == ';' || l[0] == '#') continue;
        int c = 0; EstSol e; const char* ig = strchr(l, '=');
        while (ig && sscanf(ig + 1, " %f ; %f ; %f ; %f%n", &e.lat, &e.lon, &e.rumbo, &e.gmt, &c) < 4) ig = strchr(ig + 1, '=');   // el nombre de la carpeta puede traer un =
        std::string k = ig ? Clave(std::string(l, ig)) : std::string();
        if (k.empty()) { for (const char* q = l; *q; q++) if (*q > ' ') { mal++; break; } continue; }
        if (fabsf(e.lat) > 75.0f || fabsf(e.lon) > 180.0f || fabsf(e.gmt) > 14.0f || e.rumbo > 360.0f) { mal++; continue; }
        const char* q = ig + 1 + c; while (*q == ' ' || *q == ';' || *q == '\t') q++; e.nombre = q; while (!e.nombre.empty() && (unsigned char)e.nombre.back() <= ' ') e.nombre.pop_back();
        if (k.find_first_not_of("0123456789") == std::string::npos) { k = "#" + std::to_string(atoi(k.c_str())); nId++; }
        s_tab[k] = e;
    }
    fclose(h);
    Log("sol por estadio: %d estadios en estadios_sol.txt (%d por carpeta del stadium-server, %d por numero)%s", (int)s_tab.size(), (int)s_tab.size() - nId, nId, mal ? " (hay renglones que no se entienden y se saltean)" : "");
}

// altura del sol (grados) para comprobar antes de pedirlo y para el registro: formula corta de NOAA
static float Altura(int mes, int dia, float hora, float gmt, float lat, float lon) {
    static const int kD[12] = { 0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334 };
    const float N = (float)(kD[std::clamp(mes, 1, 12) - 1] + dia), B = 6.2831853f * (N - 81.0f) / 364.0f, dec = asinf(0.39779f * sinf(6.2831853f * (N - 81.0f) / 365.25f));
    const float eot = 9.87f * sinf(2 * B) - 7.53f * cosf(B) - 1.5f * sinf(B), H = ((hora - gmt) * 15.0f + lon + eot * 0.25f - 180.0f) * 0.01745329f, p = lat * 0.01745329f;
    return asinf(std::clamp(sinf(p) * sinf(dec) + cosf(p) * cosf(dec) * cosf(H), -1.0f, 1.0f)) * 57.29578f;
}

// UpdateTimeParams (con g_cfgMutex tomado), cada cuadro y antes de SolLibreFrame
void SolEstadioFrame(float (*p)[4], double t) {
    static bool enPartido = false; static Pedido antes; static int logN = -1; static std::string sinSol; static double nextAtm = 0.0; static int atm = 0;
    const bool quiere = p[903][0] > 0.5f;
    if (!quiere && !antes.on) return;
    if (quiere) Instalar();
    if (!o_sky) return;
    if (t >= s_nextLook) { s_nextLook = t + 2.0; Cargar(); }
    if (t >= nextAtm) { nextAtm = t + 0.25; atm = Atmosferas(false); }
    if (atm == 0) { enPartido = false; sinSol.clear(); } else if (BancaLabInMatch()) enPartido = true;   // en pausa sigue; al salir del estadio se corta (el Editar tiene su sol)
    const MatchInfo& m = g_cfg.match; Pedido q;
    // con carpeta del stadium-server NO se cae al numero: ese numero es la ranura y pondria el sol de otra ciudad
    const std::string cual = !m.stadiumPath.empty() ? m.stadiumPath : "#" + std::to_string(m.stadium);
    const auto it = m.known ? s_tab.find(cual) : s_tab.end();
    // de noche no: con los datos reales un partido de "noche" a las 20 en enero quedaria con el sol afuera
    if (quiere && enPartido && it != s_tab.end() && m.timeofday != 1) {
        const EstSol& e = it->second; q.on = true; q.lat = e.lat;
        q.gmt = (int)lroundf(e.gmt); q.lon = e.lon + 15.0f * ((float)q.gmt - e.gmt);   // el motor solo acepta GMT entero: la media hora de India o Iran va en la longitud
        q.norteAbs = e.rumbo >= 0.0f; q.norte = (q.norteAbs ? e.rumbo - 180.0f : 0.0f) + p[903][2]; q.norte = fmodf(q.norte + 720.0f, 360.0f);
        if (p[903][1] < 0.5f && (m.season == 0 || m.season == 1)) { const bool enero = (m.season == 0) == (e.lat < 0.0f); q.fecha = true; q.mes = enero ? 1 : 7; q.dia = 15; }
        // un partido de dia nunca queda sin sol: si a esa hora el lugar real lo tiene a menos de 6 grados, se deja el del juego. Se decide una vez, al
        // empezar: con el reloj corriendo, cambiar de sol en medio del partido seria un salto
        const bool sigue = antes.on && antes.lat == q.lat && antes.lon == q.lon;
        if (!sigue && sinSol != cual && g_solClock.valid && q.fecha) { const float alt = Altura(q.mes, q.dia, g_solClock.hour, (float)q.gmt, q.lat, q.lon);
            if (alt < 6.0f) { sinSol = cual; Log("sol por estadio: %s (%s) a las %.1f tendria el sol a %.0f grados: se deja el del juego", e.nombre.c_str(), cual.c_str(), g_solClock.hour, alt); } }
        if (sinSol == cual) q = Pedido();
    }
    if (!Igual(q, antes)) {
        antes = q; { std::lock_guard<std::mutex> lk(s_mx); s_ped = q; logN = s_hecho.n; }
        Atmosferas(true);
        if (!q.on) Log("sol por estadio: apagado, vuelve el sol del juego%s%s", m.known && it == s_tab.end() ? ": no esta en la tabla " : "", m.known && it == s_tab.end() ? cual.c_str() : "");
    }
    if (q.on && logN >= 0) {
        Hecho h; { std::lock_guard<std::mutex> lk(s_mx); h = s_hecho; }
        if (h.n > logN) { logN = -1; const float hr = h.dt[3] + h.dt[4] / 60.0f, l = sqrtf(h.dir[0] * h.dir[0] + h.dir[1] * h.dir[1] + h.dir[2] * h.dir[2]);
            const float alt = l > 0.1f ? asinf(std::clamp(-h.dir[1] / l, -1.0f, 1.0f)) * 57.29578f : 0.0f, az = fmodf(atan2f(-h.dir[2], -h.dir[0]) * 57.29578f + 90.0f + h.norte + 720.0f, 360.0f);
            Log("sol por estadio: %s (%s), %02d/%02d %02d:%02d GMT %+d, lat %.2f lon %.2f, norte %.0f%s | sol a %.1f grados de altura, rumbo %.0f (cuenta propia: altura %.1f) | el juego traia lat %.2f lon %.2f norte %.0f GMT %+d",
                it != s_tab.end() ? it->second.nombre.c_str() : "?", cual.c_str(), h.dt[2], h.dt[1], h.dt[3], h.dt[4], h.gmt, h.lat, h.lon, h.norte, q.norteAbs ? "" : " (el del juego)", alt, az,
                Altura(h.dt[1], h.dt[2], hr, (float)h.gmt, h.lat, h.lon), h.latJ, h.lonJ, h.norteJ, h.gmtJ); }
    }
}
}  // namespace fx
