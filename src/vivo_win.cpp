// vivo_win.cpp - codigo en vivo: como se une al mod (22/12 xzklxl).
//   VivoStart()       una vez, al iniciar (despues de MH_Initialize): si existe PES21FX\vivo\ se prende el sistema.
//   VivoPresent()     cada cuadro en hk_Present (hilo de dibujo): mira archivos, recarga, corre los modulos.
//   VivoOverlayDraw() dentro del cuadro de imgui: dibuja los textos / rectangulos que pidieron los modulos y, con el menu abierto,
//                     la ventana "Capa madre": modulos, variables, lista de cambios y "Dejar todo como estaba".
//   VivoHttp()        panel (127.0.0.1:21021): GET /api/vivo, POST /api/vivo/recargar?m=, /api/vivo/var?n=&v=, /api/vivo/deshacer,
//                     /api/vivo/apagar?m=, /api/vivo/como_estaba
#include "core.h"
#include "vivo_base.h"
#include "imgui.h"
using namespace fx;
static const DWORD kExeStampVivo = 0x62787C6A;   // PES2021.exe 1.07.02, el mismo sello que camhook.cpp

static std::string U8(const std::wstring& w) {
    if (w.empty()) return "";
    int n = WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), nullptr, 0, nullptr, nullptr);
    std::string s(n, '\0'); WideCharToMultiByte(CP_UTF8, 0, w.data(), (int)w.size(), &s[0], n, nullptr, nullptr); return s;
}

namespace vivo_plat {   // lo que sale del mod; lo de Windows puro esta en vivo_plat_win.cpp
void* Device() { return g_dev.dev; }
void* Contexto() { return g_dev.imm; }
float Fila(int f, int c) { if (f < 0 || f >= kParamCount || c < 0 || c > 3) return 0; std::lock_guard<std::mutex> lk(g_cfgMutex); return g_cfg.live[f][c]; }
void FilaSet(int f, int c, float v) { if (f < 0 || f >= kParamCount || c < 0 || c > 3 || v != v) return; std::lock_guard<std::mutex> lk(g_cfgMutex); g_cfg.live[f][c] = v; }
void LogLinea(const char* s) { Log("%s", s); }
double Ahora() { return Now(); }
static bool ExeConocido() {   // direcciones del exe 1.07.02; con otro exe no hay modo ni ganchos
    static const bool ok = [] { HMODULE m = GetModuleHandleW(nullptr); auto* nt = (IMAGE_NT_HEADERS64*)((uint8_t*)m + ((IMAGE_DOS_HEADER*)m)->e_lfanew);
        return (uintptr_t)m == 0x140000000ull && nt->FileHeader.TimeDateStamp == kExeStampVivo; }();
    return ok;
}
bool ExePermiteGanchos() { return ExeConocido(); }
int Modo() {   // singleton [0x143713268] + 0xf0 (memoria modo-de-juego-global)
    if (!ExeConocido()) return -1;
    __try { const uint8_t* o = *(const uint8_t* const*)0x143713268ull; if (!o) return -1; const uint32_t i = *(const uint32_t*)(o + 0xf0); return i <= 60 ? (int)i : -1; }
    __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
}
}

namespace fx {
// fallo en otro hilo (un gancho del modulo corriendo dentro de una funcion del juego): no se puede salvar ese cuadro,
// pero se apagan los ganchos del modulo para que el resto del juego no vuelva a entrar ahi. Va al final de la cadena:
// el registro de cierres de siempre (main.cpp) no cambia.
static LONG CALLBACK VivoVeh(EXCEPTION_POINTERS* e) {
    const DWORD c = e->ExceptionRecord->ExceptionCode;
    if (c == EXCEPTION_ACCESS_VIOLATION || c == EXCEPTION_INT_DIVIDE_BY_ZERO || c == EXCEPTION_ILLEGAL_INSTRUCTION || c == EXCEPTION_STACK_OVERFLOW || c == EXCEPTION_PRIV_INSTRUCTION)
        vivo::FalloEnDireccion((uint64_t)e->ExceptionRecord->ExceptionAddress, c);
    return EXCEPTION_CONTINUE_SEARCH;
}

void VivoStart() {
    vivo::Iniciar(U8(g_cfg.baseDir) + "vivo");
    if (vivo::Activo()) AddVectoredExceptionHandler(0, VivoVeh);   // 0 = al final: no cambia el orden de los demas
}
void VivoPresent() { vivo::Cuadro(); }
bool VivoWantsDraw() { return vivo::HayDibujos(); }
float VivoFilaParaGuardar(int f, int c, float viva) { return vivo::FilaParaGuardar(f, c, viva); }
void VivoAnotarFila(int f, int c, float antes, float puesto) { vivo::AnotarFila("panel", f, c, antes, puesto); }

static void VentanaCapaMadre() {
    static std::vector<vivo::InfoModulo> s_m; static std::vector<vivo::InfoVar> s_v; static std::vector<vivo::InfoCambio> s_c;
    vivo::Estado(s_m, s_v, s_c);
    const float k = ImGui::GetFontSize() / 19.0f;
    ImGui::SetNextWindowPos(ImVec2(24 * k, 24 * k), ImGuiCond_FirstUseEver); ImGui::SetNextWindowSize(ImVec2(470 * k, 420 * k), ImGuiCond_FirstUseEver);
    ImGui::SetNextWindowCollapsed(true, ImGuiCond_FirstUseEver);
    const std::string titulo = "Capa madre (" + std::to_string(s_c.size()) + " cambios)###capamadre";
    if (ImGui::Begin(titulo.c_str(), nullptr, ImGuiWindowFlags_NoFocusOnAppearing | ImGuiWindowFlags_NoSavedSettings)) {
        if (ImGui::Button("Dejar todo como estaba")) vivo::ComoEstaba();
        ImGui::SameLine(); if (ImGui::Button("Prender todo")) vivo::Recargar("");
        ImGui::TextWrapped("Devuelve lo que movieron los modulos y Claude. Lo que cambiaste a mano en el menu no se toca.");
        ImGui::Separator();
        if (s_m.empty()) ImGui::TextUnformatted("No hay modulos en PES21FX\\vivo");
        for (auto& m : s_m) {
            ImGui::PushID(m.nombre.c_str());
            bool on = m.prendido; if (ImGui::Checkbox(m.nombre.c_str(), &on)) { if (on) vivo::Recargar(m.nombre); else vivo::ApagarModulo(m.nombre); }
            ImGui::SameLine(); ImGui::TextDisabled("%s", m.prendido ? m.descripcion.c_str() : m.estado.c_str());
            if (!m.error.empty()) ImGui::TextWrapped("%s", m.error.c_str());
            if (m.prendido) for (auto& v : s_v) if (v.nombre.compare(0, m.nombre.size() + 1, m.nombre + ".") == 0) {
                float x = v.valor; ImGui::SetNextItemWidth(190 * k);
                const bool movio = ImGui::SliderFloat(v.nombre.c_str() + m.nombre.size() + 1, &x, v.minimo, v.maximo, "%.3g");
                const bool primera = ImGui::IsItemActivated();   // un solo paso de deshacer por arrastre, no uno por cuadro
                if (primera || movio) vivo::PonerVar(v.nombre, x, primera);
                if (ImGui::IsItemHovered() && !v.ayuda.empty()) ImGui::SetTooltip("%s", v.ayuda.c_str());
            }
            ImGui::PopID();
        }
        ImGui::Separator(); ImGui::TextUnformatted("Lista de cambios");
        for (auto& c : s_c) if (c.que == "modulo prendido") ImGui::BulletText("%s: prendido", c.quien.c_str()); else ImGui::BulletText("%s: %s  %g -> %g", c.quien.c_str(), c.que.c_str(), c.antes, c.ahora);
        if (s_c.empty()) ImGui::TextDisabled("Nada: todo esta como siempre.");
    }
    ImGui::End();
}

void VivoOverlayDraw() {
    if (!vivo::Activo()) return;
    if (g_menuOpen) VentanaCapaMadre();
    static std::vector<vivo::TextoCuadro> s_d; s_d.clear(); vivo::TomarDibujos(s_d);
    if (s_d.empty()) return;
    ImDrawList* dl = ImGui::GetForegroundDrawList();
    auto col = [](uint32_t c) { return IM_COL32((c >> 16) & 255, (c >> 8) & 255, c & 255, (c >> 24) & 255); };
    for (auto& d : s_d) {
        if (d.rect) dl->AddRectFilled(ImVec2(d.x, d.y), ImVec2(d.x1, d.y1), col(d.color));
        else dl->AddText(ImVec2(d.x, d.y), col(d.color), d.s.c_str());
    }
}
bool VivoHttp(const std::string& metodo, const std::string& ruta, const std::string& query, const std::string& cuerpo, int& codigo, std::string& out) {
    if (ruta != "/api/vivo" && ruta.compare(0, 10, "/api/vivo/") != 0) return false;
    if (!vivo::Activo()) { codigo = 404; out = "{\"error\":\"codigo en vivo apagado: falta la carpeta PES21FX\\\\vivo\"}"; return true; }
    out = vivo::Http(metodo, ruta, query, cuerpo, codigo); return true;
}
}  // namespace fx
