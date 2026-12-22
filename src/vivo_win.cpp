// vivo_win.cpp - codigo en vivo: como se une al mod (22/12 xzklxl).
//   VivoStart()       una vez, al iniciar (despues de MH_Initialize): si existe PES21FX\vivo\ se prende el sistema.
//   VivoPresent()     cada cuadro en hk_Present (hilo de dibujo): mira archivos, recarga, corre los modulos.
//   VivoOverlayDraw() dentro del cuadro de imgui: dibuja los textos / rectangulos que pidieron los modulos.
//   VivoHttp()        panel (127.0.0.1:21021): GET /api/vivo, POST /api/vivo/recargar?m=, /api/vivo/var?n=&v=, /api/vivo/deshacer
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
void VivoOverlayDraw() {
    if (!vivo::Activo()) return;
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
