// PES21Menu --mirartodo <segundos>: TODOS LOS MENUS DE EDICION EN EL JUEGO ANDANDO, SOLO LECTURA (24/12).
// Agustin 24/12 (textual): "podrias hacer una prueba tambien para otras cosas, por ejemplo, el editar equipo, el convocatorias, el
// editar estrategia, los tipos de estrategia, las acciones de ataque, de defensa, el crear jugador, el editar torneos, etcetera".
// Leido en el decompilado y TODAVIA NO VISTO en el juego: el Editar guarda todo en un solo bloque (savedata::EditDataManager, 0xA7C860 B,
// en edit::Manager [exe+0x38040a8] +0x70) con diez listas de registros. Este modo no escribe ni llama nada: copia desde afuera
// (ReadProcessMemory), compara con la copia anterior y anota en mirar_todo.txt cada dato que cambio, con su registro y su nombre.
// Tambien mira tres lugares donde el cambio puede aparecer ANTES de guardarse: la base viva del juego ([exe+0x3714240] +0x48:
// jugadores, equipos y estrategias), el plan de juego abierto (matchPlan::Data [exe+0x3701ce0]) y el propio edit::Manager.
#include <winsock2.h>
#include <windows.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <iterator>
#include <string>
#include <unordered_map>
#include <vector>
namespace fs = std::filesystem;

namespace {
struct Campo { uint16_t bit; uint8_t ancho; const char* nombre; };
#include "editar_todo.inc"

struct Lista {
    const char* nombre; size_t desde, tam; uint32_t tope;
    int cuenta;                 // lugar (u16) de la cantidad en la cabecera; -1 = siempre 1
    size_t clave; int claveB;   // donde esta el numero que identifica al registro
    const Campo* campos; size_t n;
    size_t texto, finTexto;     // de aca a aca el registro es texto (0 = no tiene)
};
template <size_t N> constexpr size_t Cant(const Campo (&)[N]) { return N; }
constexpr size_t kBloque = 0xa7c858;
// mismo orden y mismos tamanos que FUN_141efb390 (deja el bloque en blanco): las listas van pegadas, sin huecos
const Lista kListas[] = {
    { "CABECERA",                0x0,      0x7c,   1,     -1,   0,    0, kCabecera, Cant(kCabecera), 0, 0 },
    { "JUGADOR",                 0x7c,     0x138,  30000, 0x10, 0,    4, kJugador,  Cant(kJugador),  0x36, 0xf0 },
    { "EQUIPO",                  0x8ed2fc, 0x24c,  750,   0x14, 0,    4, kEquipo,   Cant(kEquipo),   0x68, 0x24c },
    { "DT",                      0x958da4, 0x58,   1300,  0x16, 0,    4, kDt,       Cant(kDt),       0x9, 0x58 },
    { "CAMPEONATO",              0x974c84, 0x2f8,  65,    0x18, 0x18, 2, kCompe,    Cant(kCompe),    0x22, 0x2f8 },
    { "ESTADIO",                 0x980d7c, 0xbc,   65,    0x1a, 0,    2, kEstadio,  Cant(kEstadio),  0x4, 0xbc },
    { "UNIFORME",                0x983d38, 0x84,   2500,  0x1c, 0,    4, kUniforme, Cant(kUniforme), 0, 0 },
    { "PLANTEL",                 0x9d4648, 0x11c,  750,   0x20, 0,    4, nullptr,   0,               0, 0 },
    { "ORGANIZACION DE LIGAS",   0xa08650, 0x1230, 1,     -1,   0,    0, nullptr,   0,               0, 0 },
    { "ESTRATEGIA",              0xa09880, 0x274,  750,   0x24, 0,    4, nullptr,   0,               0, 0 },
};
uint32_t Leer(const uint8_t* r, size_t tam, unsigned bit, unsigned ancho) {
    uint64_t v = 0; const size_t o = bit >> 3; for (size_t i = 0; i < 8 && o + i < tam; i++) v |= (uint64_t)r[o + i] << (8 * i);
    v >>= bit & 7; return ancho >= 32 ? (uint32_t)v : (uint32_t)(v & ((1ull << ancho) - 1));
}
uint32_t U32(const uint8_t* p) { uint32_t v; memcpy(&v, p, 4); return v; }
uint16_t U16(const uint8_t* p) { uint16_t v; memcpy(&v, p, 2); return v; }

struct Nota {
    FILE* f; double t = 0; int renglones = 0, enVuelta = 0; bool corto = false;
    // tope por vuelta y total: al entrar a una pantalla el juego puede rellenar listas enteras
    bool Cabe() { if (renglones >= 60000 || enVuelta >= 600) { if (!corto) { fprintf(f, "%8.2f s: (hay mas cambios en este momento, no los anoto todos)\n", t); corto = true; } return false; } renglones++; enVuelta++; return true; }
};
#define NOTA(...) do { if (n.Cabe()) { fprintf(n.f, "%8.2f s: ", n.t); fprintf(n.f, __VA_ARGS__); fputc('\n', n.f); } } while (0)

std::string Texto(const uint8_t* r, size_t tam, size_t o) { std::string s; while (o < tam && r[o]) s += (char)r[o++]; return s; }
// Compara dos copias de un registro. `quien` = lista y numero. Marca lo que explican los campos con nombre y muestra el resto por byte.
void Compara(Nota& n, const char* quien, const uint8_t* a, const uint8_t* b, size_t tam, const Campo* c, size_t nc, size_t texto, size_t corre = 0, size_t finTexto = ~(size_t)0) {
    std::vector<uint8_t> visto(tam, 0);
    for (size_t i = 0; i < nc; i++) {
        const uint32_t x = Leer(a, tam, c[i].bit, c[i].ancho), y = Leer(b, tam, c[i].bit, c[i].ancho);
        if (x != y) NOTA("%s  %s: %u -> %u", quien, c[i].nombre, x, y);
        for (unsigned k = 0; k < c[i].ancho; k++) if ((c[i].bit + k) / 8 < tam) visto[(c[i].bit + k) / 8] |= (uint8_t)(1 << ((c[i].bit + k) & 7));
    }
    for (size_t o = 0; o < tam; o++) {
        const uint8_t d = (uint8_t)((a[o] ^ b[o]) & ~visto[o]); if (!d) continue;
        if (texto && o >= texto && o < finTexto) {   // texto: volver al principio de la palabra y mostrarla entera, antes y despues
            size_t i = o; while (i > texto && a[i - 1] && b[i - 1]) i--;
            const std::string x = Texto(a, tam, i), y = Texto(b, tam, i);
            NOTA("%s  texto en +0x%zx: \"%.120s\" -> \"%.120s\"", quien, i + corre, x.c_str(), y.c_str());
            const size_t fin = i + (x.size() > y.size() ? x.size() : y.size()); if (fin > o) o = fin; continue;
        }
        NOTA("%s  byte +0x%zx: %u -> %u (bits 0x%02x)", quien, o + corre, a[o], b[o], d);
    }
}
void ComparaPlantel(Nota& n, const char* q, const uint8_t* a, const uint8_t* b) {   // +4 id[40], +0xa4 numero[40] (u16), +0xf4 marca[40]
    for (int i = 0; i < 40; i++) {
        const uint32_t x = U32(a + 4 + i * 4), y = U32(b + 4 + i * 4); if (x != y) NOTA("%s  lugar %d: jugador %u -> %u", q, i + 1, x, y);
        const unsigned nx = U16(a + 0xa4 + i * 2), ny = U16(b + 0xa4 + i * 2); if (nx != ny) NOTA("%s  lugar %d (jugador %u): numero %u -> %u", q, i + 1, y, nx, ny);
        if (a[0xf4 + i] != b[0xf4 + i]) NOTA("%s  lugar %d (jugador %u): marca %u -> %u", q, i + 1, y, a[0xf4 + i], b[0xf4 + i]);
    }
}
void ComparaTacticas(Nota& n, const char* q, const uint8_t* a, const uint8_t* b, size_t resto) {   // 3 tacticas de 0xA0 y lo comun del equipo
    char s[160];
    for (int t = 0; t < 3; t++) if (memcmp(a + t * 0xa0, b + t * 0xa0, 0xa0)) { snprintf(s, sizeof s, "%s, tactica %d", q, t + 1); Compara(n, s, a + t * 0xa0, b + t * 0xa0, 0xa0, kTactica, Cant(kTactica), 0); }
    if (memcmp(a + 0x1e0, b + 0x1e0, resto)) Compara(n, q, a + 0x1e0, b + 0x1e0, resto, kComun, Cant(kComun), 0, 0x1e0);
}
void ComparaOrg(Nota& n, const char* q, const uint8_t* a, const uint8_t* b) {   // 27 divisiones de 32 equipos y 3 listas de 100
    for (size_t o = 0; o + 4 <= 0x1230; o += 4) if (U32(a + o) != U32(b + o)) {
        const size_t i = o / 4; const bool div = i < 27 * 32; const size_t lista = div ? i / 32 : 27 + (i - 27 * 32) / 100, lugar = div ? i % 32 : (i - 27 * 32) % 100;
        NOTA("%s  lista %zu, lugar %zu: equipo %u -> %u", q, lista, lugar + 1, U32(a + o), U32(b + o));
    }
}
void ComparaRegistro(Nota& n, const Lista& l, const char* q, const uint8_t* a, const uint8_t* b) {
    if (l.tam == 0x11c) ComparaPlantel(n, q, a, b); else if (l.tam == 0x1230) ComparaOrg(n, q, a, b);
    else if (l.tam == 0x274) { ComparaTacticas(n, q, a + 4, b + 4, 0x38); if (memcmp(a + 0x21c, b + 0x21c, 0x58)) Compara(n, q, a + 0x21c, b + 0x21c, 0x58, nullptr, 0, 0, 0x21c); }
    else Compara(n, q, a, b, l.tam, l.campos, l.n, l.texto, 0, l.finTexto);
}
uint32_t Clave(const Lista& l, const uint8_t* r) { return l.claveB == 0 ? 0 : l.claveB == 2 ? U16(r + l.clave) : U32(r + l.clave); }

void ComparaBloque(Nota& n, const uint8_t* a, const uint8_t* b, int* cuantos) {
    for (int li = 0; li < (int)std::size(kListas); li++) {
        const Lista& l = kListas[li]; uint32_t na = 1, nb = 1;
        if (l.cuenta >= 0) { na = U16(a + l.cuenta); nb = U16(b + l.cuenta); if (na > l.tope) na = l.tope; if (nb > l.tope) nb = l.tope; }
        const uint8_t *ra = a + l.desde, *rb = b + l.desde; const uint32_t m = na > nb ? na : nb;
        if (na == nb && !memcmp(ra, rb, (size_t)m * l.tam)) continue;
        // el juego guarda las listas ordenadas: un registro nuevo corre a los demas, por eso se busca por numero y no por lugar
        std::unordered_map<uint32_t, uint32_t> antes; bool hecho = false;
        for (uint32_t i = 0; i < nb; i++) {
            const uint8_t* y = rb + (size_t)i * l.tam; const uint32_t k = Clave(l, y); const uint8_t* x = nullptr;
            if (i < na && Clave(l, ra + (size_t)i * l.tam) == k) x = ra + (size_t)i * l.tam;
            else { if (!hecho) { for (uint32_t j = 0; j < na; j++) antes.emplace(Clave(l, ra + (size_t)j * l.tam), j); hecho = true; } auto it = antes.find(k); if (it != antes.end()) x = ra + (size_t)it->second * l.tam; }
            char q[96]; snprintf(q, sizeof q, l.claveB ? "%s %u" : "%s", l.nombre, k);
            if (!x) { NOTA("%s: REGISTRO NUEVO (lugar %u)", q, i); cuantos[li]++; continue; }
            if (memcmp(x, y, l.tam)) { ComparaRegistro(n, l, q, x, y); cuantos[li]++; }
        }
        if (na > nb || hecho) {
            std::unordered_map<uint32_t, uint32_t> ahora; for (uint32_t j = 0; j < nb; j++) ahora.emplace(Clave(l, rb + (size_t)j * l.tam), j);
            for (uint32_t j = 0; j < na; j++) { const uint32_t k = Clave(l, ra + (size_t)j * l.tam); if (!ahora.count(k)) { NOTA("%s %u: REGISTRO BORRADO", l.nombre, k); cuantos[li]++; } }
        }
    }
}
}

int MirarTodo(HWND juego, int segundos, const fs::path& salida) {
    FILE* f = _wfopen(salida.c_str(), L"w"); if (!f) return 2;
    fputs("\xEF\xBB\xBF", f);
    fprintf(f, "Todos los menus de edicion en el juego andando (solo lectura), %d segundos\n", segundos);
    DWORD pid = 0; if (juego) GetWindowThreadProcessId(juego, &pid);
    HANDLE pr = pid ? OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, FALSE, pid) : nullptr;
    if (!pr) { fputs("NO pude abrir el juego para leer (¿esta abierto?)\n", f); fclose(f); return 3; }
    auto lee = [&](uintptr_t a, void* o, size_t k) { SIZE_T r = 0; return a > 0x10000 && ReadProcessMemory(pr, (LPCVOID)a, o, k, &r) && r == k; };
    const uintptr_t exe = 0x140000000ull;
    { uint32_t lfa = 0, sello = 0; const bool ok = lee(exe + 0x3c, &lfa, 4) && lfa < 0x1000 && lee(exe + lfa + 8, &sello, 4);
      fprintf(f, "sello del exe: %08X (%s)\n", sello, ok && sello == 0x62787C6A ? "es el 1.07.02 que estudie" : "NO es el exe estudiado");
      if ((!ok || sello != 0x62787C6A) && !GetEnvironmentVariableW(L"PES21MENU_PRUEBA_MIRAR", nullptr, 0)) { fputs("no sigo\n", f); fclose(f); CloseHandle(pr); return 4; } }

    // base viva (jugadores 0x17c, equipos 0x690, estrategias 600): sin nombres, se anota el lugar del registro y el byte
    struct Viva { const char* nombre; size_t desde, tam, cuenta; uint32_t tope; };
    static const Viva kViva[] = { { "base viva, jugador", 0, 0x17c, 0xd0bce8, 30000 }, { "base viva, equipo", 0xadf4bc, 0x690, 0xd0bcec, 750 }, { "base viva, estrategia", 0xc4ca0c, 600, 0xd0bcf0, 0 } };
    constexpr size_t kVivaTam = 0xd0bcf4, kPlan = 0x14 + 2 * 0x248, kGestor = 0x320;
    std::vector<uint8_t> ant(kBloque), act(kBloque), va(kVivaTam), vb(kVivaTam); uint8_t pa[kPlan], pb[kPlan], ga[kGestor], gb[kGestor];
    bool hay = false, hayV = false, hayP = false, hayG = false; int estado = -1, vueltas = 0; int cuantos[std::size(kListas)] = {}, enViva = 0, enPlan = 0; double peor = 0;
    Nota n{ f }; LARGE_INTEGER fr; QueryPerformanceFrequency(&fr); const DWORD t0 = GetTickCount();
    while ((int)(GetTickCount() - t0) < segundos * 1000) {
        LARGE_INTEGER c0, c1; QueryPerformanceCounter(&c0);
        n.t = (GetTickCount() - t0) / 1000.0; n.enVuelta = 0; n.corto = false; vueltas++;
        if (WaitForSingleObject(pr, 0) == WAIT_OBJECT_0) { fprintf(f, "%8.2f s: el juego se cerro\n", n.t); break; }
        uintptr_t mgr = 0, vt = 0, alm = 0, vta = 0;
        const int e = !lee(exe + 0x38040a8, &mgr, 8) || !mgr ? 0 : !lee(mgr, &vt, 8) || vt != exe + 0x2ba6ac0 ? 1 : !lee(mgr + 0x70, &alm, 8) || !alm ? 2 : !lee(alm, &vta, 8) || vta != exe + 0x2ba6a10 ? 3 : 4;
        if (e != estado) {
            static const char* k[] = { "el gestor de edicion no existe todavia (no estas en Editar)", "el gestor existe pero NO es el que estudie", "el gestor todavia no tiene el bloque de datos", "el bloque existe pero NO es el que estudie", "encontre el bloque de datos de edicion" };
            fprintf(f, "%8.2f s: %s\n", n.t, k[e]); estado = e;
        }
        if (e == 4 && lee(alm + 8, act.data(), kBloque)) {
            if (!hay) {
                fprintf(f, "%8.2f s: primera copia. Registros:", n.t);
                for (const Lista& l : kListas) if (l.cuenta >= 0) { const uint32_t c = U16(act.data() + l.cuenta); fprintf(f, " %s %u%s", l.nombre, c, c > l.tope ? " (MAL: mas que el tope)" : ""); if (c && c <= l.tope) fprintf(f, " [%u..%u]", Clave(l, act.data() + l.desde), Clave(l, act.data() + l.desde + (size_t)(c - 1) * l.tam)); }
                fputc('\n', f); hay = true;
            } else if (memcmp(ant.data(), act.data(), kBloque)) ComparaBloque(n, ant.data(), act.data(), cuantos);
            ant.swap(act);
        } else hay = false;
        if (e == 4 && lee(mgr, gb, kGestor)) { if (hayG && memcmp(ga, gb, kGestor)) Compara(n, "gestor de edicion", ga, gb, kGestor, nullptr, 0, 0); memcpy(ga, gb, kGestor); hayG = true; } else hayG = false;
        uintptr_t plan = 0;
        if (lee(exe + 0x3701ce0, &plan, 8) && plan && lee(plan, pb, kPlan)) {
            if (!hayP) fprintf(f, "%8.2f s: se abrio el plan de juego\n", n.t);
            else for (int k = 0; k < 2; k++) { const uint8_t *a = pa + 0x14 + k * 0x248, *b = pb + 0x14 + k * 0x248; if (memcmp(a, b, 0x248)) { enPlan++; char q[64]; snprintf(q, sizeof q, "plan de juego abierto, lado %d", k + 1); ComparaTacticas(n, q, a + 4, b + 4, 0x64); if (memcmp(a, b, 4)) NOTA("%s  equipo: %u -> %u", q, U32(a), U32(b)); } }
            memcpy(pa, pb, kPlan); hayP = true;
        } else { if (hayP) fprintf(f, "%8.2f s: se cerro el plan de juego\n", n.t); hayP = false; }
        uintptr_t gl = 0, base = 0; int listo = 0;
        if (lee(exe + 0x3714240, &gl, 8) && gl && lee(gl + 0x30, &listo, 4) && listo == 4 && lee(gl + 0x48, &base, 8) && base && lee(base, vb.data(), kVivaTam)) {
            if (!hayV) fprintf(f, "%8.2f s: base viva: %u jugadores, %u equipos, %u estrategias\n", n.t, U32(&vb[0xd0bce8]), U32(&vb[0xd0bcec]), U32(&vb[0xd0bcf0]));
            else if (memcmp(va.data(), vb.data(), kVivaTam)) for (const Viva& v : kViva) {
                uint32_t c = U32(&vb[v.cuenta]); const uint32_t tope = v.tope ? v.tope : (uint32_t)((kVivaTam - 0xc - v.desde) / v.tam); if (c > tope) c = tope;
                for (uint32_t i = 0; i < c; i++) { const uint8_t *a = &va[v.desde + i * v.tam], *b = &vb[v.desde + i * v.tam]; if (memcmp(a, b, v.tam)) { enViva++; char q[64]; snprintf(q, sizeof q, "%s lugar %u", v.nombre, i); Compara(n, q, a, b, v.tam, nullptr, 0, 0); } }
            }
            va.swap(vb); hayV = true;
        } else hayV = false;
        fflush(f); QueryPerformanceCounter(&c1); const double ms = (c1.QuadPart - c0.QuadPart) * 1000.0 / fr.QuadPart; if (ms > peor) peor = ms;
        Sleep(200);
    }
    fprintf(f, "\nRESUMEN: %d vueltas, la mas lenta %.0f ms. Registros con cambios:", vueltas, peor);
    for (size_t i = 0; i < std::size(kListas); i++) fprintf(f, " %s %d,", kListas[i].nombre, cuantos[i]);
    fprintf(f, " base viva %d, plan de juego %d\n", enViva, enPlan);
    fclose(f); CloseHandle(pr); return 0;
}
