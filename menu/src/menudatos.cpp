// PES21 FX (22/12 vcc50i) - MENU NUEVO: datos de la base que carga el juego (ver menudatos.h).
//
// De donde sale cada cosa (leido en el exe 1.07.02 y comprobado contra la base real de Agustin, 27.192 jugadores):
//   Player.bin            312 B por jugador. id en +8. Las 108 propiedades: tabla kMdProp = bit, ancho y suma que usa el lector del
//                         propio juego (FUN_1414cd260 -> FUN_1414cc810). Pais: 9 bits desde el bit 233. Nombre: ultimo texto desde +68.
//   PlayerAppearance.bin  60 B: id + 56 B de apariencia (fisico en 11 medios bytes desde el bit 32, mangas, medias, guantes, piel, iris).
//   Country.bin           1420 B: id en el bit 10 (9 bits), nombre en español en +148.
//   Team.bin              1532 B: el id esta en una de las 16 primeras palabras (se detecta cual contra CompetitionEntry), nombres en +158 / +368.
//   Competition.bin       36 B: numero en +5, nombre interno en +8.   CompetitionEntry.bin  12 B: equipo, -, competicion (+8), orden (+9).
//   PlayerAssignment.bin  16 B: -, jugador, equipo, dato (dorsal = dato & 1023).
//   Boots.bin 304 B (id u16, color +4, nombre +204) y Glove.bin 204 B (id, color +4, nombre +104).
//   Media: la formula del juego (FUN_141e640a0) con sus tablas (kMdPos, kMdLi, kMdW, kMdB0, kMdCur).
// Todos los .bin pueden venir comprimidos (cabecera WESYS, zlib desde el byte 16) o sueltos.
// Nada de esto escribe: solo lee archivos.
#include "menudatos.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <map>
#include <mutex>
#include <set>
#include <unordered_map>
#include <vector>

namespace fx {

bool InflateZlib(const uint8_t* in, size_t n, std::vector<uint8_t>& out, size_t expect);   // inflate.cpp

namespace {
#include "menudatos_tablas.inc"

// apariencia: bit dentro del registro de 60 B y ancho. Orden = el de la vista previa (apn): cuello_l, cuello_a, hombro_h, hombro_a,
// pecho, cintura, brazo_g, brazo_l, muslo, pantorrilla, pierna_l, mun_i, mun_d, venda_mun, manga, interior, medias, calzas, fuera,
// venda_tob, guantes, piel, iris
const int kAp[23][2] = { {32,4},{36,4},{40,4},{44,4},{48,4},{52,4},{56,4},{60,4},{64,4},{68,4},{72,4},{88,3},{91,3},{94,2},{102,2},{104,2},{106,2},
                         {108,2},{110,1},{111,1},{112,1},{0x25 * 8,3},{0x38 * 8,4} };
// numero de valor en la formula de la media -> propiedad (33 y 34 = promedio de arquero, 36 = 3 fijo)
int FormProp(int f) {
    static const int k[36] = { 0,0,0,0,0,0,0,0,0,0,0,0,0,0, 14,18,17,19,21,22,20,26,27,23,15,24,25,36,33,37,34,35,38, -1,-1, 39 };
    return f < 36 ? k[f] : -1;
}
const int kVP[13] = { 12, 9, 10, 11, 5, 6, 7, 8, 4, 2, 3, 1, 0 };   // puesto del jugador -> codigo de la tabla de la media

struct NomPais { const char* k; const char* n; };
const NomPais kPais[] = { {"ARGENTINA","Argentina"},{"BELGIUM","Bélgica"},{"BRAZIL","Brasil"},{"CHILE","Chile"},{"CHINA","China"},{"COLOMBIA","Colombia"},
    {"DENMARK","Dinamarca"},{"ENGLAND","Inglaterra"},{"FRANCE","Francia"},{"GERMANY","Alemania"},{"ITALY","Italia"},{"MEXICO","México"},
    {"NETHERLANDS","Países Bajos"},{"PERU","Perú"},{"PORTUGAL","Portugal"},{"RUSSIA","Rusia"},{"SCOTLAND","Escocia"},{"SPAIN","España"},
    {"SWITZERLAND","Suiza"},{"THAILAND","Tailandia"},{"TURKEY","Turquía"},{"URUGUAY","Uruguay"},{"USA","Estados Unidos"},
    {"FAKE_PES_LEAGUE_ASIA","Liga PES Asia"},{"FAKE_PES_LEAGUE_EUROPE","Liga PES Europa"},{"FAKE_PES_LEAGUE_SAMERICA","Liga PES Sudamérica"} };
const char* const kSelec[] = { "EURO", "COPA_AMERICA", "AFC_ASIA_CUP", "AFRICA_NATIONS_CUP", "FIFA_WORLD_CUP_ASIA_FINAL", "FIFA_WORLD_CUP_EUROPE_FIN" };

struct Liga { std::string k, n; int c = 0; std::vector<uint32_t> eq; };
struct Pais { std::string k, n; std::vector<Liga> ligas; };
struct Equipo { std::string n; std::vector<std::pair<uint32_t, int>> j; };
struct Marca { std::filesystem::file_time_type t{}; uintmax_t n = 0; };

struct Base {
    std::filesystem::path dir;
    std::vector<uint8_t> player, appear;
    size_t nJug = 0;
    std::unordered_map<uint32_t, uint32_t> ix, aix;          // id -> indice
    std::vector<int16_t> pr;                                  // nJug x 108
    std::vector<int16_t> nac, media;
    std::map<int, std::string> pais;                          // id de pais -> nombre
    std::map<int, std::pair<double, double>> mu; double m27 = 0, s27 = 0;   // media y desvio por edad (para "promesa")
    std::vector<Pais> paises; std::vector<uint32_t> eqOrden; std::unordered_map<uint32_t, Equipo> eq;
    std::vector<uint32_t> jugOrden;                           // jugadores que estan en algun equipo listado
    std::vector<uint8_t> boots, glove;
    std::map<std::string, Marca> marcas;
    std::string leido;
    bool ok = false;
};
Base g_b; std::mutex g_mx;

bool Lee(const std::filesystem::path& p, std::vector<uint8_t>& out) {
    std::ifstream f(p, std::ios::binary); if (!f) return false;
    std::vector<uint8_t> x((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
    if (x.size() > 16 && !memcmp(x.data() + 3, "WESYS", 5)) {
        uint32_t expect; memcpy(&expect, x.data() + 12, 4);
        return InflateZlib(x.data() + 16, x.size() - 16, out, expect <= (64u << 20) ? expect : 0) && !out.empty();
    }
    out.swap(x); return !out.empty();
}
uint32_t U32(const uint8_t* p) { uint32_t v; memcpy(&v, p, 4); return v; }
int Campo(const uint8_t* r, int bit, int w) {   // w <= 16 bits, LSB primero
    uint32_t v = 0; for (int i = 0; i < 4; i++) v |= (uint32_t)r[(bit >> 3) + i] << (8 * i);
    return (int)((v >> (bit & 7)) & ((1u << w) - 1));
}
std::string Texto(const uint8_t* p, size_t n) { size_t k = 0; while (k < n && p[k]) k++; return std::string((const char*)p, k); }
// UTF-8 valido (lo que no lo es se cambia por U+FFFD, como hace la vista previa)
std::string Utf8(const std::string& s) {
    std::string o; size_t i = 0, n = s.size();
    while (i < n) {
        unsigned char c = (unsigned char)s[i]; int k = c < 0x80 ? 1 : (c >> 5) == 6 ? 2 : (c >> 4) == 14 ? 3 : (c >> 3) == 30 ? 4 : 0;
        bool bien = k > 0 && i + k <= n; for (int j = 1; bien && j < k; j++) bien = ((unsigned char)s[i + j] & 0xC0) == 0x80;
        if (bien && k == 2 && c < 0xC2) bien = false;
        if (bien) { o.append(s, i, k); i += k; } else { o += "\xEF\xBF\xBD"; i++; }
    }
    return o;
}
// Como str.title() de Python para ASCII y Latin-1 (Á É Í Ó Ú Ñ ...): primera letra de cada palabra en mayuscula, el resto en minuscula
std::string Titulo(const std::string& s) {
    std::string o = s; bool dentro = false;
    for (size_t i = 0; i < o.size(); i++) {
        unsigned char c = (unsigned char)o[i];
        if (c < 0x80) {
            const bool letra = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
            if (letra) o[i] = (char)(dentro ? tolower(c) : toupper(c));
            dentro = letra;
        } else if (c == 0xC3 && i + 1 < o.size()) {
            unsigned char d = (unsigned char)o[i + 1];
            const bool may = d >= 0x80 && d <= 0x9E && d != 0x97, min = d >= 0xA0 && d <= 0xBE && d != 0xB7;
            if (may && dentro) o[i + 1] = (char)(d + 0x20); else if (min && !dentro) o[i + 1] = (char)(d - 0x20);
            dentro = may || min || d == 0x9F || d == 0xBF; i++;
        } else { dentro = true; while (i + 1 < o.size() && ((unsigned char)o[i + 1] & 0xC0) == 0x80) i++; }
    }
    return o;
}
std::string JStr(const std::string& s) {
    std::string o = "\"";
    for (unsigned char c : s) {
        if (c == '"' || c == '\\') { o += '\\'; o += (char)c; }
        else if (c < 0x20) { char b[8]; snprintf(b, sizeof b, "\\u%04x", c); o += b; }
        else o += (char)c;
    }
    return o + "\"";
}
const char* NomPaisEs(const std::string& k) { for (auto& p : kPais) if (k == p.k) return p.n; return nullptr; }
bool Empieza(const std::string& s, const char* p) { return s.rfind(p, 0) == 0; }
bool Termina(const std::string& s, const char* p) { const size_t n = strlen(p); return s.size() >= n && !s.compare(s.size() - n, n, p); }

std::string NombreJug(const Base& b, size_t i) {   // el ultimo texto del registro desde +68
    const uint8_t* r = b.player.data() + i * 312; std::string ult; size_t k = 68;
    while (k < 312) { while (k < 312 && !r[k]) k++; size_t a = k; while (k < 312 && r[k]) k++; if (k > a) ult.assign((const char*)r + a, k - a); }
    return Utf8(ult);
}
int Media(const int16_t* pr) {   // formula del juego (FUN_141e640a0)
    const int gk = (pr[16] + pr[28] + pr[29] + pr[30] + pr[31]) / 5;
    int col = 0; { const int vp = kVP[std::clamp<int>(pr[0], 0, 12)]; for (int k = 0; k < 13; k++) if (kMdPos[k] == vp) col = k; }
    long long t = 0, s22 = 0;
    for (int k = 0; k < 23; k++) {
        const int f = kMdLi[k]; const int v = (f == 33 || f == 34) ? gk : f == 36 ? 3 : pr[FormProp(f)];
        if (f >= 14 && f < 36) s22 += v;
        t += (long long)kMdW[k * 13 + col] * (f == 36 ? v : v < 25 ? 1 : v - 25);
    }
    const long long u = (t + 50) / 100 + kMdB0[col];
    const long long m = std::min<long long>((s22 * 100) / 22 + 50, 9999) / 100;
    const long long c = kMdCur[std::min<long long>(m, 99)];
    return (int)std::clamp<long long>(pr[0] != 0 ? (c * 40 + 50 + u * 60) / 100 : u, 40, 109);
}
double Promesa(const Base& b, size_t i) {   // cuenta nuestra (no del juego): que tan alto esta contra los de su edad, llevado a los 27
    const int e = b.pr[i * 108 + 45]; const double M = b.media[i];
    auto it = b.mu.find(e); if (e >= 27 || it == b.mu.end() || it->second.second == 0) return M;
    const double z = (M - it->second.first) / it->second.second, w = std::min(1.0, (27 - e) / 8.0);
    return std::max(M, M * (1 - w) + w * std::min(99.0, b.m27 + z * b.s27));
}

bool Arma(Base& b, std::string* err) {
    auto falla = [&](const std::string& t) { if (err) *err = t; return false; };
    const auto& d = b.dir; std::vector<uint8_t> country, team, comp, centry, assign;
    if (!Lee(d / "Player.bin", b.player) || b.player.size() % 312) return falla("Player.bin no esta o no tiene registros de 312 bytes");
    if (!Lee(d / "PlayerAppearance.bin", b.appear) || b.appear.size() % 60) b.appear.clear();
    if (!Lee(d / "Country.bin", country) || country.size() % 1420) country.clear();
    if (!Lee(d / "Team.bin", team) || team.size() % 1532) return falla("Team.bin no esta o no tiene registros de 1532 bytes");
    if (!Lee(d / "Competition.bin", comp) || comp.size() % 36) return falla("Competition.bin no esta o no tiene registros de 36 bytes");
    if (!Lee(d / "CompetitionEntry.bin", centry) || centry.size() % 12) return falla("CompetitionEntry.bin no esta o no tiene registros de 12 bytes");
    if (!Lee(d / "PlayerAssignment.bin", assign) || assign.size() % 16) return falla("PlayerAssignment.bin no esta o no tiene registros de 16 bytes");
    if (!Lee(d / "Boots.bin", b.boots) || b.boots.size() % 304) b.boots.clear();
    if (!Lee(d / "Glove.bin", b.glove) || b.glove.size() % 204) b.glove.clear();

    // jugadores
    b.nJug = b.player.size() / 312; b.pr.assign(b.nJug * 108, 0); b.nac.assign(b.nJug, 0); b.media.assign(b.nJug, 0); b.ix.clear(); b.ix.reserve(b.nJug * 2);
    for (size_t i = 0; i < b.nJug; i++) {
        const uint8_t* r = b.player.data() + i * 312; b.ix[U32(r + 8)] = (uint32_t)i;
        int16_t* p = &b.pr[i * 108];
        for (int k = 0; k < 108; k++) p[k] = (int16_t)(Campo(r, kMdProp[k][0], kMdProp[k][1]) + kMdProp[k][2]);
        b.nac[i] = (int16_t)Campo(r, 233, 9); b.media[i] = (int16_t)Media(p);
    }
    b.aix.clear(); for (size_t i = 0; i < b.appear.size() / 60; i++) b.aix[U32(b.appear.data() + i * 60)] = (uint32_t)i;
    b.pais.clear(); for (size_t k = 0; k < country.size() / 1420; k++) { const uint8_t* r = country.data() + k * 1420; b.pais[(U32(r) >> 10) & 511] = Titulo(Utf8(Texto(r + 148, 70))); }
    // media y desvio por edad
    b.mu.clear();
    auto estad = [&](int e0, int e1, double& m, double& s) -> size_t { double sm = 0, sq = 0; size_t n = 0; for (size_t i = 0; i < b.nJug; i++) { const int e = b.pr[i * 108 + 45]; if (e >= e0 && e <= e1) { sm += b.media[i]; sq += (double)b.media[i] * b.media[i]; n++; } } if (n) { m = sm / n; s = std::sqrt(std::max(0.0, sq / n - m * m)); } return n; };
    for (int e = 16; e < 40; e++) { double m = 0, s = 0; if (estad(e, e, m, s) > 20) b.mu[e] = { m, s }; }
    b.m27 = b.s27 = 0; estad(26, 28, b.m27, b.s27);

    // competiciones, equipos y planteles
    std::map<int, std::string> compN; for (size_t i = 0; i < comp.size(); i += 36) compN[comp[i + 5]] = Texto(comp.data() + i + 8, 28);
    struct CE { uint32_t te; int cn, orden; }; std::vector<CE> ce; std::set<uint32_t> eqs;
    for (size_t i = 0; i < centry.size(); i += 12) { ce.push_back({ U32(centry.data() + i), centry[i + 8], centry[i + 9] }); eqs.insert(ce.back().te); }
    const size_t nT = team.size() / 1532; int col = 0; size_t mejor = 0;
    for (int j = 0; j < 16; j++) { std::set<uint32_t> v; for (size_t i = 0; i < nT; i++) { const uint32_t x = U32(team.data() + i * 1532 + j * 4); if (eqs.count(x)) v.insert(x); } if (v.size() > mejor) { mejor = v.size(); col = j; } }
    std::unordered_map<uint32_t, size_t> tix; for (size_t i = 0; i < nT; i++) { const uint32_t x = U32(team.data() + i * 1532 + col * 4); if (!tix.count(x)) tix[x] = i; }
    auto nomeq = [&](uint32_t te) { const uint8_t* r = team.data() + tix[te] * 1532; std::string n = Texto(r + 158, 70); if (n.empty()) n = Texto(r + 368, 70); return n.empty() ? std::string("?") : Utf8(n); };
    std::unordered_map<uint32_t, std::vector<std::pair<uint32_t, int>>> plantel; std::vector<uint32_t> plOrden;
    for (size_t i = 0; i < assign.size(); i += 16) {
        const uint32_t pj = U32(assign.data() + i + 4), te = U32(assign.data() + i + 8), dato = U32(assign.data() + i + 12);
        if (!b.ix.count(pj)) continue;
        auto& v = plantel[te]; if (v.empty()) plOrden.push_back(te); v.push_back({ pj, (int)(dato & 1023) });
    }
    std::stable_sort(ce.begin(), ce.end(), [](const CE& a, const CE& c) { return a.cn != c.cn ? a.cn < c.cn : a.orden < c.orden; });
    std::vector<std::string> ligaOrden; std::map<std::string, std::vector<uint32_t>> ligas; std::map<std::string, int> num; std::vector<uint32_t> selec;
    for (auto& e : ce) {
        auto it = compN.find(e.cn); const std::string n = it == compN.end() ? "" : it->second;
        if (!plantel.count(e.te) || !tix.count(e.te)) continue;
        if (Termina(n, "_LEAGUE") && (n.find("_D1") != std::string::npos || n.find("_D2") != std::string::npos || Empieza(n, "FAKE_PES_LEAGUE"))) {
            if (!ligas.count(n)) ligaOrden.push_back(n);
            ligas[n].push_back(e.te); num[n] = e.cn;
        } else {
            bool es = false; for (auto s : kSelec) if (n == s) es = true;
            if (es && std::find(selec.begin(), selec.end(), e.te) == selec.end()) selec.push_back(e.te);
        }
    }
    b.paises.clear(); std::vector<std::string> paisOrden; std::map<std::string, Pais> pm;
    for (auto& n : ligaOrden) {
        const bool fake = Empieza(n, "FAKE"); const std::string pk = fake ? n : n.substr(0, n.find("_D"));
        const char* es = NomPaisEs(pk); const std::string pn = es ? es : Titulo(pk);
        if (!pm.count(pk)) { paisOrden.push_back(pk); pm[pk].k = pk; pm[pk].n = pn; }
        Liga l; l.k = n; l.c = num[n]; l.n = fake ? (es ? std::string(es) : pk) : (n.find("_D1") != std::string::npos ? "1.ª división" : "2.ª división"); l.eq = ligas[n];
        pm[pk].ligas.push_back(l);
    }
    for (auto& k : paisOrden) b.paises.push_back(pm[k]);
    std::stable_sort(b.paises.begin(), b.paises.end(), [](const Pais& a, const Pais& c) { const bool fa = Empieza(a.k, "FAKE"), fc = Empieza(c.k, "FAKE"); return fa != fc ? fc : a.n < c.n; });
    for (auto& p : b.paises) std::stable_sort(p.ligas.begin(), p.ligas.end(), [](const Liga& a, const Liga& c) { return a.k < c.k; });
    std::set<uint32_t> en; for (auto& p : b.paises) for (auto& l : p.ligas) for (auto te : l.eq) en.insert(te);
    std::vector<uint32_t> otros; for (auto te : plOrden) if (tix.count(te) && !en.count(te) && std::find(selec.begin(), selec.end(), te) == selec.end() && plantel[te].size() >= 11) otros.push_back(te);
    b.eq.clear(); b.eqOrden.clear();
    auto pone = [&](uint32_t te) { if (b.eq.count(te)) return; Equipo e; e.n = nomeq(te); e.j = plantel[te]; b.eq[te] = e; b.eqOrden.push_back(te); };
    for (auto& p : b.paises) for (auto& l : p.ligas) for (auto te : l.eq) pone(te);
    for (auto te : selec) pone(te);
    for (auto te : otros) pone(te);
    auto porNombre = [&](uint32_t a, uint32_t c) { return b.eq[a].n < b.eq[c].n; };
    if (!selec.empty()) { std::stable_sort(selec.begin(), selec.end(), porNombre); Pais p; p.k = "SELEC"; p.n = "Selecciones"; Liga l; l.k = "SELEC"; l.n = "Selecciones nacionales"; l.eq = selec; p.ligas.push_back(l); b.paises.push_back(p); }
    if (!otros.empty()) { std::stable_sort(otros.begin(), otros.end(), porNombre); Pais p; p.k = "OTROS"; p.n = "Otros equipos"; Liga l; l.k = "OTROS"; l.n = "Fuera de las ligas"; l.eq = otros; p.ligas.push_back(l); b.paises.push_back(p); }
    b.jugOrden.clear(); { std::set<uint32_t> visto; for (auto te : b.eqOrden) for (auto& pj : b.eq[te].j) if (visto.insert(pj.first).second) b.jugOrden.push_back(pj.first); }
    return true;
}
const char* const kArch[] = { "Player.bin", "PlayerAppearance.bin", "Country.bin", "Team.bin", "Competition.bin", "CompetitionEntry.bin", "PlayerAssignment.bin", "Boots.bin", "Glove.bin" };
std::map<std::string, Marca> Marcas(const std::filesystem::path& dir) {
    std::map<std::string, Marca> m; std::error_code ec;
    for (auto n : kArch) { Marca k; k.n = std::filesystem::file_size(dir / n, ec); if (ec) { k.n = 0; ec.clear(); } else k.t = std::filesystem::last_write_time(dir / n, ec); m[n] = k; }
    return m;
}
bool Igual(const std::map<std::string, Marca>& a, const std::map<std::string, Marca>& c) { if (a.size() != c.size()) return false; for (auto& x : a) { auto it = c.find(x.first); if (it == c.end() || it->second.n != x.second.n || it->second.t != x.second.t) return false; } return true; }
std::string Tabla(const std::vector<uint8_t>& t, size_t rec, size_t nom) {   // [[id, nombre, color]]
    std::string o = "["; bool pri = true;
    for (size_t i = 0; i + rec <= t.size(); i += rec) {
        const uint8_t* r = t.data() + i; const int id = r[0] | (r[1] << 8); const std::string n = Utf8(Texto(r + nom, 100)); if (n.empty()) continue;
        if (!pri) o += ",";
        pri = false; o += "[" + std::to_string(id) + "," + JStr(n) + "," + JStr(Utf8(Texto(r + 4, 100))) + "]";
    }
    return o + "]";
}
}   // namespace

bool MdLoad(const std::filesystem::path& dir, std::string* err) {
    std::lock_guard<std::mutex> lk(g_mx);
    auto m = Marcas(dir);
    if (g_b.ok && g_b.dir == dir && Igual(m, g_b.marcas)) return true;
    Base n; n.dir = dir; n.marcas = m; std::string e;
    if (!Arma(n, &e)) { if (err) *err = e; return false; }
    n.ok = true; g_b = std::move(n); return true;
}
bool MdReady() { std::lock_guard<std::mutex> lk(g_mx); return g_b.ok; }

std::string MdResumenJson() {
    std::lock_guard<std::mutex> lk(g_mx); if (!g_b.ok) return "{\"ok\":0}";
    size_t nl = 0; for (auto& p : g_b.paises) nl += p.ligas.size();
    char b[256]; snprintf(b, sizeof b, "{\"ok\":1,\"jugadores\":%zu,\"en_equipos\":%zu,\"equipos\":%zu,\"ligas\":%zu,\"paises\":%zu,\"con_apariencia\":%zu,\"carpeta\":", g_b.nJug, g_b.jugOrden.size(), g_b.eq.size(), nl, g_b.paises.size(), g_b.aix.size());
    return std::string(b) + JStr(std::string((const char*)g_b.dir.u8string().c_str())) + "}";
}
std::string MdArbolJson() {
    std::lock_guard<std::mutex> lk(g_mx); if (!g_b.ok) return "{\"error\":\"sin base\"}";
    const Base& b = g_b; std::string o; o.reserve(2 << 20); o += "{\"paises\":[";
    for (size_t i = 0; i < b.paises.size(); i++) {
        const Pais& p = b.paises[i]; if (i) o += ","; o += "{\"k\":" + JStr(p.k) + ",\"n\":" + JStr(p.n) + ",\"ligas\":[";
        for (size_t j = 0; j < p.ligas.size(); j++) {
            const Liga& l = p.ligas[j]; if (j) o += ","; o += "{\"k\":" + JStr(l.k);
            if (l.k != "SELEC" && l.k != "OTROS") o += ",\"c\":" + std::to_string(l.c);
            o += ",\"n\":" + JStr(l.n) + ",\"eq\":[";
            for (size_t k = 0; k < l.eq.size(); k++) { if (k) o += ","; o += std::to_string(l.eq[k]); }
            o += "]}";
        }
        o += "]}";
    }
    o += "],\"eq\":{";
    for (size_t i = 0; i < b.eqOrden.size(); i++) {
        const Equipo& e = b.eq.at(b.eqOrden[i]); if (i) o += ","; o += "\"" + std::to_string(b.eqOrden[i]) + "\":{\"n\":" + JStr(e.n) + ",\"j\":[";
        for (size_t k = 0; k < e.j.size(); k++) { if (k) o += ","; o += "[" + std::to_string(e.j[k].first) + "," + std::to_string(e.j[k].second) + "]"; }
        o += "]}";
    }
    o += "},\"jug\":{";
    for (size_t k = 0; k < b.jugOrden.size(); k++) {
        const uint32_t id = b.jugOrden[k]; const size_t i = b.ix.at(id); const int16_t* p = &b.pr[i * 108]; auto it = b.pais.find(b.nac[i]);
        if (k) o += ",";
        o += "\"" + std::to_string(id) + "\":[" + JStr(NombreJug(b, i)) + "," + std::to_string(p[0]) + "," + std::to_string(b.media[i]) + "," + std::to_string(p[45]) + "," + JStr(it == b.pais.end() ? "" : it->second) + "," + std::to_string((long long)std::nearbyint(Promesa(b, i))) + "]";
    }
    return o + "}}";
}
std::string MdJugadorJson(uint32_t id) {
    std::lock_guard<std::mutex> lk(g_mx); if (!g_b.ok) return "{\"error\":\"sin base\"}";
    const Base& b = g_b; auto f = b.ix.find(id); if (f == b.ix.end()) return "{\"error\":\"ese jugador no esta en la base\"}";
    const size_t i = f->second; const int16_t* p = &b.pr[i * 108]; auto pa = b.pais.find(b.nac[i]);
    std::string o = "{\"id\":" + std::to_string(id) + ",\"n\":" + JStr(NombreJug(b, i)) + ",\"m\":" + std::to_string(b.media[i]) + ",\"p\":" + std::to_string((long long)std::nearbyint(Promesa(b, i))) + ",\"pr\":[";
    for (int k = 0; k < 108; k++) { if (k) o += ","; o += std::to_string(p[k]); }
    o += "],\"nac\":" + JStr(pa == b.pais.end() ? "" : pa->second);
    auto a = b.aix.find(id);
    if (a != b.aix.end()) { const uint8_t* r = b.appear.data() + (size_t)a->second * 60; o += ",\"ap\":["; for (int k = 0; k < 23; k++) { if (k) o += ","; o += std::to_string(Campo(r, kAp[k][0], kAp[k][1])); } o += "]"; }
    return o + "}";
}
std::string MdListasJson() {
    std::lock_guard<std::mutex> lk(g_mx); if (!g_b.ok) return "{\"error\":\"sin base\"}";
    std::string o = "{\"botines\":" + Tabla(g_b.boots, 304, 204) + ",\"guantes\":" + Tabla(g_b.glove, 204, 104) + ",\"paises\":{"; bool pri = true;
    for (auto& p : g_b.pais) { if (!pri) o += ","; pri = false; o += "\"" + std::to_string(p.first) + "\":" + JStr(p.second); }
    return o + "}}";
}

}   // namespace fx
