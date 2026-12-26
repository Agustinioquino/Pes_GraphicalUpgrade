// (25/12 tc7k1c) GRABADOR DE DIBUJOS para el entorno de pruebas (Agustin: "tienen que servir para el resto de hilos"). Guarda UN dibujo del juego
// con todo lo que necesita para repetirse fuera (shaders originales, constantes, texturas, malla, estados y el destino antes y despues) en
// PES21FX\capturas\cuadros\<nombre>.pesdraw. tools\pruebas\cuadro\redibujar.exe lo vuelve a dibujar con el shader que se quiera y compara.
//   POST /api/cuadro?ps=<hash>[&vs=<hash>][&min=<indices>][&saltar=<n>][&nombre=<archivo>]     GET /api/cuadro = como va
// Apagado no hace nada: un entero atomico por dibujo. Un pedido = un dibujo (las copias van a memoria comun, no a la de video; un dibujo
// de pantalla completa pesa unos cientos de MB en disco). Los archivos traen texturas del juego: NO van al repositorio.
#include "core.h"
#include "../tools/pruebas/cuadro/cuadro_grab.h"

namespace fx {
std::atomic<int> g_cuadroWant{0};   // 0 nada, 1 armado (lo toma el primer dibujo que calce), 2 tomado (espera el Present)
namespace {
struct Pedido { uint64_t ps = 0, vs = 0; UINT minCount = 0; int saltar = 0; std::wstring path; std::string nota; };
struct Listo { cuadro::Pend* p = nullptr; std::wstring path; int present = 0; };
std::mutex s_mx; Pedido s_ped; std::vector<Listo> s_listos; std::string s_estado = "sin pedidos";
std::atomic<int> s_vistos{0}, s_calzan{0}; int s_armPresent = 0;
thread_local UINT t_start = 0, t_startInst = 0; thread_local INT t_base = 0;
std::string Angosto(const std::wstring& w) { std::string o; for (wchar_t ch : w) o += ch < 256 ? (char)ch : '?'; return o; }
std::wstring Ancho(const std::string& s) { return std::wstring(s.begin(), s.end()); }
void Estado(const std::string& t) { std::lock_guard<std::mutex> lk(s_mx); s_estado = t; }
}

void CuadroArgs(UINT start, INT base, UINT startInst) { t_start = start; t_base = base; t_startInst = startInst; }

void* CuadroPre(ID3D11DeviceContext* c, const ShaderEntry* vs, const ShaderEntry* ps, int kind, UINT verts, UINT inst) {
    if (!ps || !verts || !g_dev.dev) return nullptr;   // sin vertices = dibujo indirecto: no se puede repetir
    Pedido pd; { std::lock_guard<std::mutex> lk(s_mx); pd = s_ped; }
    if (ps->hash != pd.ps || (pd.vs && (!vs || vs->hash != pd.vs)) || verts < pd.minCount) return nullptr;
    s_calzan.fetch_add(1, std::memory_order_relaxed);
    if (s_vistos.fetch_add(1, std::memory_order_relaxed) < pd.saltar) return nullptr;
    int e = 1; if (!g_cuadroWant.compare_exchange_strong(e, 2)) return nullptr;   // dos hilos a la vez: gana uno
    cuadro::Lookup lk; char nb[256];
    snprintf(nb, sizeof nb, "juego=PES2021\npresent=%d\ncamara=%s\n%s", PresentNo(), CamNombreCorto() ? CamNombreCorto() : "", pd.nota.c_str()); lk.nota = nb;
    lk.shader = [vs, ps](ID3D11DeviceChild* puesto, int etapa, cuadro::ShaderCode& o) {
        const ShaderEntry* e_ = etapa == 0 ? vs : etapa == 4 ? ps : nullptr;   // HS / DS / GS: los pone el mod (teselacion, hebras); sin bytecode guardado
        if (!e_ || !e_->code) return false;
        o.data = e_->code->data(); o.size = e_->code->size(); o.hash = e_->hash; o.replaced = e_->repl && puesto == e_->repl; return true; };
    lk.layout = [](ID3D11InputLayout* il, std::vector<cuadro::LayoutElem>& o) {
        std::vector<InputElemInfoFull> el; if (!InputLayoutInfoFull(il, el)) return false;
        for (auto& x : el) { cuadro::LayoutElem k{}; strncpy(k.sem, x.sem.c_str(), sizeof k.sem - 1); k.idx = x.idx; k.fmt = x.fmt; k.slot = x.slot; k.off = x.off; k.cls = x.cls; k.step = x.step; o.push_back(k); }
        return true; };
    cuadro::DrawArgs da; da.kind = kind; da.count = verts; da.inst = inst; da.start = t_start; da.base = t_base; da.startInst = t_startInst;
    cuadro::Pend* p = cuadro::Pre(g_dev.dev, c, da, lk);
    if (!p) { Estado("no se pudo copiar el dibujo"); g_cuadroWant = 0; }
    return p;
}

void CuadroPost(ID3D11DeviceContext* c, void* pv) {
    cuadro::Pend* p = (cuadro::Pend*)pv; if (!p) return;
    cuadro::Post(c, p);
    std::lock_guard<std::mutex> lk(s_mx); Listo l; l.p = p; l.path = s_ped.path; l.present = PresentNo(); s_listos.push_back(l);
}

// hk_Present (contexto inmediato). Las copias se pidieron en un contexto diferido: se leen dos cuadros despues, cuando su lista ya corrio
void CuadroPresent() {
    const int w = g_cuadroWant.load(std::memory_order_relaxed); if (!w) return;
    const int now = PresentNo();
    if (w == 1) {
        s_vistos.store(0, std::memory_order_relaxed);   // "saltar" cuenta dentro de cada cuadro
        if (now - s_armPresent > 180) { char b[160]; snprintf(b, sizeof b, "ningun dibujo calzo en 180 cuadros (con ese shader pasaron %d)", s_calzan.load()); Estado(b); g_cuadroWant = 0; Log("cuadro: %s", b); }
        return;
    }
    Listo l; { std::lock_guard<std::mutex> lk(s_mx); if (s_listos.empty() || now - s_listos[0].present < 2) return; l = s_listos[0]; s_listos.erase(s_listos.begin()); }
    const uint64_t n = cuadro::Flush(g_dev.imm, l.p, l.path.c_str());
    char b[400]; if (n) snprintf(b, sizeof b, "listo: %s (%.1f MB)", Angosto(l.path).c_str(), n / 1048576.0); else snprintf(b, sizeof b, "no se pudo escribir %s", Angosto(l.path).c_str());
    Estado(b); Log("cuadro: %s", b); g_cuadroWant = 0;
}

bool CuadroPedir(uint64_t ps, uint64_t vs, UINT minCount, int saltar, const std::string& nombre, const std::string& nota) {
    if (!ps || g_cuadroWant.load()) return false;
    std::string n; for (char ch : nombre) if (isalnum((unsigned char)ch) || ch == '_' || ch == '-') n += ch; if (n.empty()) { char b[40]; snprintf(b, sizeof b, "%016llx", (unsigned long long)ps); n = b; }
    const std::wstring dir = g_cfg.baseDir + L"capturas\\cuadros\\"; CreateDirectoryW((g_cfg.baseDir + L"capturas").c_str(), nullptr); CreateDirectoryW(dir.c_str(), nullptr);
    { std::lock_guard<std::mutex> lk(s_mx); s_ped = Pedido(); s_ped.ps = ps; s_ped.vs = vs; s_ped.minCount = minCount; s_ped.saltar = saltar < 0 ? 0 : saltar; s_ped.path = dir + Ancho(n) + L".pesdraw"; s_ped.nota = nota; s_estado = "esperando el dibujo"; }
    s_vistos = 0; s_calzan = 0; s_armPresent = PresentNo(); g_cuadroWant = 1; return true;
}
std::string CuadroEstado() { std::lock_guard<std::mutex> lk(s_mx); return s_estado; }
}   // namespace fx
