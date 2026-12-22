// vivo_base.cpp - codigo en vivo de PES21FX (22/12 xzklxl): carga, recarga y apaga modulos con el juego abierto.
//
// COMO FUNCIONA (en simple):
//  1. cada medio segundo se mira la fecha de PES21FX\vivo\*.dll (barato: una consulta por archivo).
//  2. si un modulo cambio: se apaga la version vieja (sale, se quitan sus funciones por cuadro, sus ganchos vuelven al
//     original, sus variables guardan el valor), se copia la DLL nueva a vivo\_cargados\<nombre>.<n>.dll (asi el
//     compilador puede volver a escribir la original cuando quiera) y se prende la copia.
//  3. cada llamada de la base al modulo va protegida: si el modulo falla (lee memoria nula, divide por cero), se apaga
//     solo, se anota que paso y donde, y el juego sigue. Vuelve a probarse cuando el archivo cambie otra vez.
//  4. ganchos: el gancho de MinHook al juego se pone UNA vez y salta a un trampolin propio de 14 bytes con un destino
//     que se cambia de un solo golpe (8 bytes alineados). Modulo prendido = salta al modulo; apagado = al original.
//     Una DLL que puso ganchos no se libera nunca (otro hilo del juego podria estar adentro): queda cargada e inactiva.
#include "vivo_base.h"
#include <map>
#include <memory>
#include <mutex>
#include <atomic>
#include <cstdarg>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <algorithm>

namespace {

struct Modulo;
struct Var { std::string nombre; float* donde = nullptr; float minimo = 0, maximo = 1, ultimo = 0, defecto = 0; std::string ayuda; Modulo* dueno = nullptr; };
struct PorCuadro { void (*fn)(void*); void* user; };
struct Gancho { uint64_t dir = 0; uint8_t* trampolin = nullptr; void* original = nullptr; Modulo* dueno = nullptr; };

struct Modulo {
    std::string nombre;            // = archivo sin .dll
    std::string archivo;
    uint64_t mtime = 0, tam = 0;   // del archivo que se cargo (o del que fallo)
    void* lib = nullptr; const VivoModulo* desc = nullptr;
    uint64_t ini = 0, fin = 0;     // memoria de la copia cargada
    int recargas = 0, copia = 0;
    std::string estado = "sin cargar", error, descripcion;
    std::vector<PorCuadro> cuadro;
    bool tuvoGanchos = false;
    std::atomic<bool> prendido{false};
    double cargaMs = 0;
};

std::string g_dir;
bool g_activo = false;
std::recursive_mutex g_mx;
std::vector<std::unique_ptr<Modulo>> g_mods;
struct Bloque { uint8_t* p = nullptr; size_t n = 0; };
std::map<std::string, Bloque> g_estado;                      // estado() por nombre
std::map<std::string, Var> g_vars;                           // variables vivas (y el ultimo valor de las de modulos apagados)
struct Deshacer { std::string nombre; float antes; };
std::vector<Deshacer> g_deshacer;
struct FilaCambio { std::string quien; float antes, puesto; };
std::map<int, FilaCambio> g_filas;                           // fila * 4 + componente -> como estaba. Candado propio y corto: nunca se llama a
std::mutex g_filasMx;                                        // vivo_plat::Fila* con el tomado (adentro usan el candado de la configuracion)
std::atomic<bool> g_todoAtras{false}; std::vector<std::string> g_aApagar;
std::map<uint64_t, Gancho> g_ganchos;
std::vector<void*> g_zombis;                                 // DLL viejas que no se liberan (tenian ganchos)
std::vector<vivo::TextoCuadro> g_dib;
std::mutex g_dibMx;
uint64_t g_cuadro = 0;
double g_ultimaMirada = -10;
static std::atomic<bool> g_pedido{false}; std::string g_pedidoNombre;   // recarga pedida por el panel: se hace en Cuadro() (hilo de dibujo), nunca en el hilo HTTP
thread_local Modulo* t_actual = nullptr;                     // modulo que esta corriendo ahora (registros y log)

// cambia de un solo golpe a donde salta un gancho (8 bytes alineados)
static_assert(sizeof(std::atomic<uint64_t>) == 8, "atomico de 8 bytes");
void Destino(uint8_t* trampolin, void* a) { reinterpret_cast<std::atomic<uint64_t>*>(trampolin)->store((uint64_t)(uintptr_t)a); }

// ---------------------------------------------------------------- lo que ve el modulo
void H_log(const char* fmt, ...) {
    char buf[2048]; va_list ap; va_start(ap, fmt); vsnprintf(buf, sizeof buf, fmt, ap); va_end(ap);
    std::string s = std::string("[vivo:") + (t_actual ? t_actual->nombre : "?") + "] " + buf;
    vivo_plat::LogLinea(s.c_str());
}
void* H_estado(const char* nombre, size_t bytes) {
    std::lock_guard<std::recursive_mutex> lk(g_mx);
    std::string k = std::string(t_actual ? t_actual->nombre : "?") + "/" + (nombre ? nombre : "");
    Bloque& v = g_estado[k];
    if (!v.p || v.n < bytes) {   // el bloque viejo NO se libera: un gancho de la version anterior puede seguir usandolo en otro hilo
        uint8_t* p = (uint8_t*)calloc(1, bytes ? bytes : 1); if (!p) return nullptr;
        if (v.p) memcpy(p, v.p, v.n);
        v.p = p; v.n = bytes;
    }
    return v.p;
}
int H_var(const char* nombre, float* donde, float mn, float mx, const char* ayuda) {
    if (!t_actual || !donde || !nombre) return -1;
    std::lock_guard<std::recursive_mutex> lk(g_mx);
    std::string k = t_actual->nombre + "." + nombre;
    auto it = g_vars.find(k);
    const float def = *donde;
    // venia de la version anterior: sigue el valor que tenia, salvo que en el codigo hayan cambiado el numero de fabrica (ahi manda el codigo)
    if (it != g_vars.end() && !it->second.donde && it->second.defecto == def) *donde = it->second.ultimo;
    Var& v = g_vars[k]; v.nombre = k; v.donde = donde; v.minimo = mn; v.maximo = mx; v.ayuda = ayuda ? ayuda : ""; v.dueno = t_actual; v.ultimo = *donde; v.defecto = def;
    return 0;
}
int H_cuadro(void (*fn)(void*), void* user) {
    if (!t_actual || !fn) return -1;
    t_actual->cuadro.push_back({fn, user}); return 0;
}
int H_gancho(uint64_t dir, void* detour, void** original) {
    if (!t_actual || !detour || !original) return -1;
    if (!vivo_plat::ExePermiteGanchos()) return -5;
    if (dir < 0x10000000ull) dir += vivo_plat::ExeBase();
    std::lock_guard<std::recursive_mutex> lk(g_mx);
    auto it = g_ganchos.find(dir);
    if (it == g_ganchos.end()) {
        // trampolin: [0..7] destino (alineado a 8)  [8..13] jmp qword ptr [rip-14]
        uint8_t* t = (uint8_t*)vivo_plat::MemEjecutable(16);
        if (!t) return -2;
        static const uint8_t jmp[6] = {0xFF, 0x25, 0xF2, 0xFF, 0xFF, 0xFF};
        memcpy(t + 8, jmp, 6);
        void* orig = nullptr;
        int r = vivo_plat::Gancho(dir, t + 8, &orig);
        if (r != 0) return -3;
        // PRIMERO el destino, DESPUES prender: apenas se prende, otro hilo del juego puede entrar (con el destino en 0 se cerraba)
        Destino(t, orig);
        if (vivo_plat::GanchoPrender(dir) != 0) return -3;
        Gancho g; g.dir = dir; g.trampolin = t; g.original = orig;
        it = g_ganchos.emplace(dir, g).first;
    } else if (it->second.dueno && it->second.dueno != t_actual && it->second.dueno->prendido) {
        return -4;   // otro modulo prendido ya tiene esa funcion: no se encadena (evita pisarse)
    }
    Gancho& g = it->second;
    *original = g.original;
    g.dueno = t_actual; t_actual->tuvoGanchos = true;
    Destino(g.trampolin, detour);
    return 0;
}
uint64_t H_exe() { return vivo_plat::ExeBase(); }
void* H_dev() { return vivo_plat::Device(); }
void* H_ctx() { return vivo_plat::Contexto(); }
float H_fila(int f, int c) { return vivo_plat::Fila(f, c); }
void AnotarCambio(const std::string& quien, int f, int c, float antes, float puesto) {
    std::lock_guard<std::mutex> lk(g_filasMx);
    auto it = g_filas.find(f * 4 + c);
    if (it == g_filas.end()) { if (antes != puesto) g_filas[f * 4 + c] = {quien, antes, puesto}; return; }
    if (it->second.puesto != antes) it->second.antes = antes;   // en el medio la movieron a mano: "como estaba" pasa a ser eso
    it->second.quien = quien; it->second.puesto = puesto;
}
void H_filaSet(int f, int c, float v) {
    if (f < 0 || c < 0 || c > 3 || v != v) return;
    // se anota ANTES de poner: si justo ahora se guarda el ini, ya sabe que ese valor no es de Agustin
    AnotarCambio(t_actual ? t_actual->nombre : "modulo", f, c, vivo_plat::Fila(f, c), v);
    vivo_plat::FilaSet(f, c, v);
}
// devuelve las filas que movio uno (vacio = todas). Las que despues se movieron a mano quedan como estan
void DevolverFilas(const std::string& quien) {
    std::vector<std::pair<int, FilaCambio>> v;
    { std::lock_guard<std::mutex> lk(g_filasMx); for (auto& kv : g_filas) if (quien.empty() || kv.second.quien == quien) v.push_back(kv); }
    for (auto& x : v) if (vivo_plat::Fila(x.first / 4, x.first % 4) == x.second.puesto) vivo_plat::FilaSet(x.first / 4, x.first % 4, x.second.antes);
    std::lock_guard<std::mutex> lk(g_filasMx); for (auto& x : v) g_filas.erase(x.first);
}
void H_texto(float x, float y, uint32_t col, const char* s) { std::lock_guard<std::mutex> lk(g_dibMx); if (g_dib.size() < 4096) g_dib.push_back({x, y, 0, 0, col, s ? s : "", false}); }
void H_rect(float x0, float y0, float x1, float y1, uint32_t col) { std::lock_guard<std::mutex> lk(g_dibMx); if (g_dib.size() < 4096) g_dib.push_back({x0, y0, x1, y1, col, "", true}); }
uint64_t H_nCuadro() { return g_cuadro; }
int H_modo() { return vivo_plat::Modo(); }
double H_ahora() { return vivo_plat::Ahora(); }

const VivoHost g_host = {
    VIVO_API_VERSION, (uint32_t)sizeof(VivoHost),
    H_log, H_estado, H_var, H_cuadro, H_gancho, H_exe, H_dev, H_ctx, H_fila, H_filaSet, H_texto, H_rect, H_nCuadro, H_ahora, H_modo,
};

// ---------------------------------------------------------------- llamadas protegidas
struct LlamadaEntrar { const VivoModulo* d; int r; };
void CallEntrar(void* a) { auto* l = (LlamadaEntrar*)a; l->r = l->d->entrar(&g_host); }
void CallSalir(void* a) { auto* d = (const VivoModulo*)a; if (d->salir) d->salir(); }
void CallCuadro(void* a) { auto* p = (PorCuadro*)a; p->fn(p->user); }

std::string Hex(uint64_t v) { char b[32]; snprintf(b, sizeof b, "0x%llx", (unsigned long long)v); return b; }
std::string Donde(Modulo* m, uint64_t rip) {
    if (m && rip >= m->ini && rip < m->fin) return m->nombre + ".dll+" + Hex(rip - m->ini);
    return Hex(rip);
}

// apaga el modulo: sus ganchos saltan al original, sin funciones por cuadro, variables guardan el valor
void Apagar(Modulo* m, bool llamarSalir) {
    if (!m->lib) return;
    m->prendido = false;
    for (auto& kv : g_ganchos) if (kv.second.dueno == m) Destino(kv.second.trampolin, kv.second.original);
    if (llamarSalir && m->desc && m->desc->salir) {
        unsigned cod = 0; uint64_t rip = 0;
        Modulo* prev = t_actual; t_actual = m;
        if (!vivo_plat::Protegido(CallSalir, (void*)m->desc, cod, rip)) H_log("fallo al salir (codigo %s en %s)", Hex(cod).c_str(), Donde(m, rip).c_str());
        t_actual = prev;
    }
    m->cuadro.clear();
    DevolverFilas(m->nombre);
    for (auto& kv : g_vars) if (kv.second.dueno == m) { if (kv.second.donde) kv.second.ultimo = *kv.second.donde; kv.second.donde = nullptr; kv.second.dueno = nullptr; }
    if (m->tuvoGanchos) g_zombis.push_back(m->lib); else vivo_plat::Liberar(m->lib);
    m->lib = nullptr; m->desc = nullptr; m->ini = m->fin = 0; m->tuvoGanchos = false;
}

void Fallo(Modulo* m, const char* donde, unsigned cod, uint64_t rip) {
    char b[256]; snprintf(b, sizeof b, "fallo en %s: codigo %s en %s", donde, Hex(cod).c_str(), Donde(m, rip).c_str());
    m->error = b; m->estado = "apagado por fallo";
    Modulo* prev = t_actual; t_actual = m; H_log("%s -> modulo apagado; el juego sigue. Se vuelve a probar cuando cambie el archivo.", b); t_actual = prev;
    Apagar(m, false);
}

void Prender(Modulo* m) {
    const double t0 = vivo_plat::Ahora();
    m->copia++;
    const std::string dst = g_dir + "/_cargados/" + m->nombre + "." + std::to_string(m->copia) + ".dll";
    if (!vivo_plat::Copiar(m->archivo, dst)) { m->estado = "error"; m->error = "no se pudo copiar a _cargados (archivo en uso?)"; return; }
    std::string err;
    void* lib = vivo_plat::Cargar(dst, err);
    if (!lib) { m->estado = "error"; m->error = "no carga: " + err; Modulo* p = t_actual; t_actual = m; H_log("%s", m->error.c_str()); t_actual = p; return; }
    typedef const VivoModulo* (*FnDesc)(void);
    FnDesc f = (FnDesc)vivo_plat::Simbolo(lib, "vivo_modulo");
    const VivoModulo* d = f ? f() : nullptr;
    if (!d || d->version != VIVO_API_VERSION || !d->entrar) {
        vivo_plat::Liberar(lib); m->estado = "error";
        m->error = !f ? "no exporta vivo_modulo()" : (!d ? "vivo_modulo() devolvio NULL" : "version del contrato distinta (recompilar con el vivo_api.h nuevo)");
        Modulo* p = t_actual; t_actual = m; H_log("%s", m->error.c_str()); t_actual = p; return;
    }
    m->lib = lib; m->desc = d; m->descripcion = d->descripcion ? d->descripcion : "";
    vivo_plat::RangoDeModulo(lib, m->ini, m->fin);
    LlamadaEntrar le{d, -1};
    unsigned cod = 0; uint64_t rip = 0;
    Modulo* prev = t_actual; t_actual = m;
    bool ok = vivo_plat::Protegido(CallEntrar, &le, cod, rip);
    t_actual = prev;
    if (!ok) { Fallo(m, "entrar()", cod, rip); return; }
    if (le.r != 0) {
        m->error = "entrar() devolvio " + std::to_string(le.r); m->estado = "no quiso prender";
        Modulo* p = t_actual; t_actual = m; H_log("%s", m->error.c_str()); t_actual = p;
        Apagar(m, true); return;
    }
    m->prendido = true; m->estado = "prendido"; m->error.clear(); m->recargas++;
    m->cargaMs = (vivo_plat::Ahora() - t0) * 1000.0;
    Modulo* p = t_actual; t_actual = m;
    H_log("prendido (%s, version %d de esta sesion, %.1f ms)", m->descripcion.c_str(), m->recargas, m->cargaMs);
    t_actual = p;
}

// online: 2 TEST_ONLINE, 10 y 12 por las dudas (PD_VERSUS, COOP_MATCH: no se sabe si usan red), 24..44 ONLINE_* y MYCLUB*, 49 ONLINE_SETTINGS, 50 ONLINE_EVENT, 54..60 PES_LEAGUE* y MATCHDAY*
bool EnLinea(int m) { return m == 2 || m == 10 || m == 12 || (m >= 24 && m <= 44) || m == 49 || m == 50 || (m >= 54 && m <= 60); }
bool g_online = false;

void Mirar(bool forzar, const std::string& solo) {
    for (const std::string& f : vivo_plat::Listar(g_dir, ".dll")) {
        const std::string nombre = f.substr(0, f.size() - 4);
        Modulo* m = nullptr;
        for (auto& x : g_mods) if (x->nombre == nombre) m = x.get();
        if (!m && g_mods.size() >= 256) continue;
        if (!m) { g_mods.emplace_back(new Modulo()); m = g_mods.back().get(); m->nombre = nombre; m->archivo = g_dir + "/" + f; }
    }
    for (auto& up : g_mods) {
        Modulo* m = up.get();
        uint64_t mt = 0, tam = 0;
        const bool existe = vivo_plat::Fecha(m->archivo, mt, tam);
        if (!existe) {   // lo borraron: se apaga
            if (m->lib) { Apagar(m, true); m->estado = "borrado"; Modulo* p = t_actual; t_actual = m; H_log("archivo borrado: apagado"); t_actual = p; }
            continue;
        }
        const bool cambio = mt != m->mtime || tam != m->tam;
        const bool pedido = forzar && (solo.empty() || solo == m->nombre);
        if (!cambio && !pedido) continue;
        // el compilador puede estar escribiendo: esperar a que el tamano no cambie entre dos miradas
        if (cambio && !pedido) {
            static std::map<std::string, uint64_t> s_vistoTam;
            auto& vt = s_vistoTam[m->nombre];
            if (vt != tam) { vt = tam; continue; }
        }
        m->mtime = mt; m->tam = tam;
        if (m->lib) Apagar(m, true);
        Prender(m);
    }
}

}  // namespace

namespace vivo {

void Iniciar(const std::string& carpeta) {
    std::lock_guard<std::recursive_mutex> lk(g_mx);
    g_dir = carpeta;
    g_mods.reserve(256);   // FalloEnDireccion la recorre sin candado desde otros hilos: que nunca se mude de lugar
    uint64_t a, b;
    g_activo = vivo_plat::Fecha(carpeta, a, b);   // sin carpeta: no hace nada
    if (!g_activo) return;
    vivo_plat::CrearCarpeta(carpeta + "/_cargados");
    vivo_plat::LogLinea("[vivo] codigo en vivo activo: se miran los modulos de PES21FX\\vivo cada 0.5 s");
}
bool Activo() { return g_activo; }

void Cuadro() {
    if (!g_activo) return;
    std::lock_guard<std::recursive_mutex> lk(g_mx);
    g_cuadro++;
    { std::lock_guard<std::mutex> l2(g_dibMx); g_dib.clear(); }   // lo del cuadro anterior que nadie dibujo
    const double t = vivo_plat::Ahora();
    const bool online = EnLinea(vivo_plat::Modo());
    if (online != g_online) {
        g_online = online;
        vivo_plat::LogLinea(online ? "[vivo] modo online: todos los modulos apagados" : "[vivo] fuera del online: vuelven los modulos");
        for (auto& up : g_mods) {
            if (online && up->lib) { Apagar(up.get(), true); up->estado = "en espera (modo online)"; }
            if (!online && up->estado == "en espera (modo online)") up->mtime = 0;   // se carga de nuevo
        }
    }
    if (g_todoAtras.exchange(false)) {
        for (auto& up : g_mods) if (up->lib) { Apagar(up.get(), true); up->estado = "apagado a mano"; }
        DevolverFilas("");
        for (auto& kv : g_vars) kv.second.ultimo = kv.second.defecto;
        g_deshacer.clear(); g_aApagar.clear(); g_pedido = false;
        vivo_plat::LogLinea("[vivo] todo como estaba: modulos apagados, opciones y variables devueltas");
    }
    for (auto& n : g_aApagar) for (auto& up : g_mods) if (up->nombre == n && up->lib) { Apagar(up.get(), true); up->estado = "apagado a mano"; }
    g_aApagar.clear();
    for (auto& up : g_mods) if (up->lib && !up->prendido) DevolverFilas(up->nombre);   // fallo en un gancho (otro hilo): sus opciones vuelven aca
    if (g_online) return;
    if (g_pedido.exchange(false)) { const std::string n = g_pedidoNombre; Mirar(true, n); g_ultimaMirada = t; }
    if (t - g_ultimaMirada >= 0.5) { g_ultimaMirada = t; Mirar(false, ""); }
    for (auto& up : g_mods) {
        Modulo* m = up.get();
        if (!m->prendido) continue;
        for (size_t i = 0; i < m->cuadro.size() && m->prendido; i++) {
            PorCuadro pc = m->cuadro[i];
            unsigned cod = 0; uint64_t rip = 0;
            t_actual = m;
            const bool ok = vivo_plat::Protegido(CallCuadro, &pc, cod, rip);
            t_actual = nullptr;
            if (!ok) { Fallo(m, "al_cuadro", cod, rip); break; }
        }
    }
    for (auto& kv : g_vars) if (kv.second.donde) kv.second.ultimo = *kv.second.donde;
}

void TomarDibujos(std::vector<TextoCuadro>& out) { std::lock_guard<std::mutex> lk(g_dibMx); out.swap(g_dib); g_dib.clear(); }

bool HayDibujos() { if (!g_activo) return false; std::lock_guard<std::mutex> lk(g_dibMx); return !g_dib.empty(); }

void Recargar(const std::string& nombre) { if (!g_activo) return; std::lock_guard<std::recursive_mutex> lk(g_mx); g_pedidoNombre = nombre; g_pedido = true; }

void FalloEnDireccion(uint64_t rip, unsigned codigo) {
    // llamado desde el manejador de excepciones (cualquier hilo): solo apagar los ganchos, sin tomar el candado
    for (auto& up : g_mods) {
        Modulo* m = up.get();
        if (m->prendido && rip >= m->ini && rip < m->fin) {
            m->prendido = false;
            for (auto& kv : g_ganchos) if (kv.second.dueno == m) Destino(kv.second.trampolin, kv.second.original);
            char b[160]; snprintf(b, sizeof b, "[vivo:%s] FALLO en un gancho (otro hilo): codigo %s en %s.dll+%s; ganchos al original", m->nombre.c_str(), Hex(codigo).c_str(), m->nombre.c_str(), Hex(rip - m->ini).c_str());
            vivo_plat::LogLinea(b);
            m->error = b; m->estado = "apagado por fallo (gancho)";
        }
    }
}

void ApagarModulo(const std::string& nombre) { if (!g_activo) return; std::lock_guard<std::recursive_mutex> lk(g_mx); g_aApagar.push_back(nombre); }
void ComoEstaba() { g_todoAtras = true; }
void AnotarFila(const std::string& quien, int f, int c, float antes, float puesto) { if (g_activo) AnotarCambio(quien, f, c, antes, puesto); }
float FilaParaGuardar(int f, int c, float viva) {
    std::lock_guard<std::mutex> lk(g_filasMx);
    auto it = g_filas.find(f * 4 + c); return it != g_filas.end() && it->second.puesto == viva && it->second.quien != "panel" ? it->second.antes : viva;
}
bool PonerVar(const std::string& nombre, float nv, bool conDeshacer) {
    std::lock_guard<std::recursive_mutex> lk(g_mx);
    auto it = g_vars.find(nombre); if (it == g_vars.end() || !it->second.donde || !std::isfinite(nv)) return false;
    Var& v = it->second; nv = std::min(v.maximo, std::max(v.minimo, nv));
    if (conDeshacer) { g_deshacer.push_back({v.nombre, *v.donde}); if (g_deshacer.size() > 256) g_deshacer.erase(g_deshacer.begin()); }
    *v.donde = nv; v.ultimo = nv; return true;
}
void Estado(std::vector<InfoModulo>& mods, std::vector<InfoVar>& vars, std::vector<InfoCambio>& cambios) {
    mods.clear(); vars.clear(); cambios.clear();
    {
        std::lock_guard<std::recursive_mutex> lk(g_mx);
        for (auto& up : g_mods) { mods.push_back({up->nombre, up->estado, up->descripcion, up->error, up->prendido.load()}); if (up->prendido) cambios.push_back({up->nombre, "modulo prendido", 0, 1}); }
        for (auto& kv : g_vars) { const Var& v = kv.second; const float a = v.donde ? *v.donde : v.ultimo;
            if (v.donde) vars.push_back({v.nombre, v.ayuda, a, v.minimo, v.maximo, v.defecto});
            if (v.donde && a != v.defecto) cambios.push_back({v.dueno ? v.dueno->nombre : "", "variable " + v.nombre, v.defecto, a}); }
    }
    std::vector<std::pair<int, FilaCambio>> f;
    { std::lock_guard<std::mutex> lk(g_filasMx); f.assign(g_filas.begin(), g_filas.end()); }
    for (auto& x : f) cambios.push_back({x.second.quien, std::string("opcion ") + "xyzw"[x.first % 4] + std::to_string(x.first / 4), x.second.antes, vivo_plat::Fila(x.first / 4, x.first % 4)});
}

static std::string Esc(const std::string& s) {
    std::string o; for (char c : s) { if (c == '"' || c == '\\') { o += '\\'; o += c; } else if ((unsigned char)c < 32) o += ' '; else o += c; } return o;
}
std::string Json() {
    std::lock_guard<std::recursive_mutex> lk(g_mx);
    std::string o = "{\"activo\":" + std::string(g_activo ? "1" : "0") + ",\"modo\":" + std::to_string(vivo_plat::Modo()) + ",\"online\":" + (g_online ? "1" : "0") + ",\"cuadro\":" + std::to_string(g_cuadro) + ",\"modulos\":[";
    bool first = true;
    for (auto& up : g_mods) {
        Modulo* m = up.get(); int ng = 0; for (auto& kv : g_ganchos) if (kv.second.dueno == m && m->prendido) ng++;
        char b[64]; snprintf(b, sizeof b, "%.1f", m->cargaMs);
        o += std::string(first ? "" : ",") + "{\"nombre\":\"" + Esc(m->nombre) + "\",\"estado\":\"" + Esc(m->estado) + "\",\"descripcion\":\"" + Esc(m->descripcion) +
             "\",\"error\":\"" + Esc(m->error) + "\",\"versiones\":" + std::to_string(m->recargas) + ",\"ms_carga\":" + b + ",\"ganchos\":" + std::to_string(ng) +
             ",\"por_cuadro\":" + std::to_string(m->cuadro.size()) + "}";
        first = false;
    }
    o += "],\"variables\":[";
    first = true;
    for (auto& kv : g_vars) {
        const Var& v = kv.second; char b[160];
        snprintf(b, sizeof b, "\"valor\":%g,\"min\":%g,\"max\":%g,\"viva\":%d", v.donde ? *v.donde : v.ultimo, v.minimo, v.maximo, v.donde ? 1 : 0);
        o += std::string(first ? "" : ",") + "{\"nombre\":\"" + Esc(v.nombre) + "\"," + b + ",\"ayuda\":\"" + Esc(v.ayuda) + "\"}";
        first = false;
    }
    o += "],\"cambios\":[";
    first = true; std::vector<InfoModulo> im; std::vector<InfoVar> iv; std::vector<InfoCambio> ic; Estado(im, iv, ic);
    for (auto& c : ic) { char b[96]; snprintf(b, sizeof b, "\"antes\":%g,\"ahora\":%g", c.antes, c.ahora);
        o += std::string(first ? "" : ",") + "{\"quien\":\"" + Esc(c.quien) + "\",\"que\":\"" + Esc(c.que) + "\"," + b + "}"; first = false; }
    o += "],\"dll_inactivas_en_memoria\":" + std::to_string(g_zombis.size()) + ",\"deshacer\":" + std::to_string(g_deshacer.size()) + "}";
    return o;
}

static std::string Arg(const std::string& q, const char* k) {
    std::string key = std::string(k) + "=";
    size_t p = 0;
    while ((p = q.find(key, p)) != std::string::npos) { if (p == 0 || q[p - 1] == '&') { size_t e = q.find('&', p); return q.substr(p + key.size(), e == std::string::npos ? std::string::npos : e - p - key.size()); } p++; }
    return "";
}
std::string Http(const std::string& metodo, const std::string& ruta, const std::string& query, const std::string&, int& codigo) {
    codigo = 200;
    if (ruta == "/api/vivo") return Json();
    if (metodo != "POST") { codigo = 405; return "{\"error\":\"usar POST\"}"; }
    std::lock_guard<std::recursive_mutex> lk(g_mx);
    if (ruta == "/api/vivo/recargar") { g_pedidoNombre = Arg(query, "m"); g_pedido = true; return "{\"ok\":1}"; }
    if (ruta == "/api/vivo/apagar") { ApagarModulo(Arg(query, "m")); return "{\"ok\":1}"; }
    if (ruta == "/api/vivo/como_estaba") { ComoEstaba(); return "{\"ok\":1}"; }
    if (ruta == "/api/vivo/var") {
        const std::string vs = Arg(query, "v"); char* fin = nullptr; float nv = strtof(vs.c_str(), &fin);
        if (vs.empty() || *fin || !std::isfinite(nv)) { codigo = 400; return "{\"error\":\"no es un numero\"}"; }
        if (!PonerVar(Arg(query, "n"), nv, true)) { codigo = 404; return "{\"error\":\"variable no esta viva\"}"; }
        return "{\"ok\":1}";
    }
    if (ruta == "/api/vivo/deshacer") {
        while (!g_deshacer.empty()) {
            Deshacer d = g_deshacer.back(); g_deshacer.pop_back();
            auto it = g_vars.find(d.nombre);
            if (it == g_vars.end()) continue;
            if (it->second.donde) *it->second.donde = d.antes;
            it->second.ultimo = d.antes; return "{\"ok\":1,\"variable\":\"" + Esc(d.nombre) + "\"}";
        }
        return "{\"ok\":0}";
    }
    codigo = 404; return "{\"error\":\"ruta desconocida\"}";
}

}  // namespace vivo
