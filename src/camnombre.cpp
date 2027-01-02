// PES21 FX (15/12, hilo eupfdr) - NOMBRE DE LA CAMARA EN LA REPETICION.
//
// Pedido de Agustin: "pruebo sacar capturas con cada camara, podes marcar con texto arriba a la izquierda con cierta transparencia
// en texto el nombre de la camara que se esta usando? en modo repeticion".
//
// Como sabe el juego que camara usa (leido en el exe, 15/12):
//  * FUN_141eb81c0 (lo llaman match::ReplayCameraListener::vf8 en la repeticion y FixDemoMode::vf7 en las cinematicas) solo aplica
//    el controlador de camara ACTIVO: ctrl = *(*(DAT_143802e88 + 8) + 0x10) (si DAT_143802e90 != 0). ctrl[0] = plugin de camara
//    que corre (CameraPluginInterface: vf2 llena el bloque 0x143802ec0, vf4 lo actualiza cada cuadro), ctrl[1] = el ultimo aplicado.
//  * La repeticion pone el plugin con FUN_141eb9100(ctrl, plugin) (FUN_1420bdfa0 crea CameraLow, FUN_1420be120 CameraOffside,
//    constructores 0x1420bbe30.. CameraLow / Offside / Shoot / Up / Walk, todos con DmCamEnvReplay).
//  * La clase sale de la vtable del plugin (RTTI, .idata + X = 0x142538000 + X; mismo calculo que kScrReplayVt de repeticion.cpp).
// Solo LEE memoria (con __try) y dibuja en la capa de ImGui: no toca la camara, el render ni ningun archivo del juego.
// ini [PES21FX]: camara_nombre = 1 (0 = no dibujar el nombre).
#include "core.h"
#include <imgui.h>
#include <algorithm>
#include <cstdio>
#include <cstdint>

namespace fx {

namespace {
struct CamName { uintptr_t vt; const char* name; const char* slug; bool replay; };
// (27/12, Agustin) Baja = cuerpo; Alta = rostro o PELOTA, con zoom
// nombres en castellano + el nombre interno de Konami entre parentesis (para buscarlo despues en el exe)
const CamName kCams[] = {
    { 0x142BDFB40ull, "Baja: cuerpo (CameraLow)",      "baja-cuerpo", true  },
    { 0x142BDFB88ull, "Alta: rostro o pelota, con zoom (CameraUp)", "alta-rostro", true  },
    { 0x142BDFBD0ull, "Caminando (CameraWalk)",        "caminando",  true  },
    { 0x142BDFC18ull, "Jugada (CameraPlay)",           "jugada",     true  },
    { 0x142BDFC60ull, "Remate (CameraShoot)",          "remate",     true  },
    { 0x142BDFCB8ull, "Offside (CameraOffside)",       "offside",    true  },
    { 0x142C032F8ull, "Captura ML (CameraCaptureML)",  "capturaml",  true  },
    { 0x142BDFDD0ull, "Visor (ViewerCameraPlugin)",    "visor",      true  },
    { 0x142BDFD88ull, "Publico (AudienceCameraPlugin)","publico",    true  },
    { 0x142612D08ull, "Partido (InplayCamera)",        "partido",    false },
    { 0x142612FF0ull, "Vertical (VerticalCamera)",     "vertical",   false },
    { 0x142613508ull, "Saque inicial (KickoffCamera)", "saque",      false },
    { 0x142612230ull, "Tiro libre (FreeKickCamera)",   "tirolibre",  false },
    { 0x142612278ull, "Corner (CornerKickCamera)",     "corner",     false },
    { 0x1426122C0ull, "Saque de arco (GoalKickCamera)","saquearco",  false },
    { 0x142612308ull, "Penal (PenaltyKickCamera)",     "penal",      false },
    { 0x142612AE8ull, "Pelota afuera (OutOfPlayDemoCamera)", "afuera", false },
    { 0x1426132E8ull, "Entrenamiento (FreeTrainingBallSetCamera)", "entrenamiento", false },
};

// vtable del plugin de camara activo (0 si no hay o la lectura falla)
uintptr_t ActivePluginVt() {
    __try {
        if (*(const uint64_t*)0x143802e90ull == 0) return 0;
        const uintptr_t mgr = *(const uintptr_t*)0x143802e88ull; if (!mgr) return 0;
        const uintptr_t lst = *(const uintptr_t*)(mgr + 8); if (!lst) return 0;
        const uintptr_t ctrl = *(const uintptr_t*)(lst + 0x10); if (!ctrl) return 0;
        const uintptr_t plug = *(const uintptr_t*)ctrl; if (!plug) return 0;
        const uintptr_t vt = *(const uintptr_t*)plug;
        return vt >= 0x140000000ull && vt < 0x150000000ull ? vt : 0;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; }
}
// (23/12 tc7k1c) giro de la camara de repeticion que esta puesta (plugin + 0xc: Baja y Alta en radianes, Caminando en grados) y su +0x10
// (Baja: distancia 3..7.5 m; Alta: lente 40..600 mm). zoom puede ser nulo
bool PluginAngle(float* rad, float* zoom, bool write) {
    __try {
        const uintptr_t vt = ActivePluginVt(); const bool walk = vt == 0x142BDFBD0ull; if (vt != 0x142BDFB40ull && vt != 0x142BDFB88ull && !walk) return false;
        const uintptr_t mgr = *(const uintptr_t*)0x143802e88ull, lst = *(const uintptr_t*)(mgr + 8), ctrl = *(const uintptr_t*)(lst + 0x10), plug = *(const uintptr_t*)ctrl;
        float* a = (float*)(plug + 0xc); const float k = walk ? 57.29578f : 1.0f; const float v = *a; if (!(v == v) || v > 1.0e4f || v < -1.0e4f) return false;
        if (write) *a = *rad * k; else *rad = v / k;
        if (zoom && !walk) { float* z = (float*)(plug + 0x10); if (write) *z = *zoom; else *zoom = *z; }
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
const CamName* Find(uintptr_t vt) { for (const CamName& c : kCams) if (c.vt == vt) return &c; return nullptr; }

// estado estable (el plugin puede cambiar a mitad de un cuadro): se acepta un cambio despues de 2 lecturas iguales
uintptr_t s_vt = 0, s_cand = 0; int s_candN = 0; double s_seenT = -1e9; char s_label[96] = {}; char s_slug[24] = {};
bool s_show = false;
double s_alpha = 0.0;

void Update() {
    const uintptr_t vt = ActivePluginVt();
    if (vt == s_cand) s_candN++; else { s_cand = vt; s_candN = 1; }
    if (s_candN >= 2 && vt != s_vt) {
        s_vt = vt;
        const CamName* c = Find(vt);
        if (c) { snprintf(s_label, sizeof s_label, "%s", c->name); snprintf(s_slug, sizeof s_slug, "%s", c->slug); }
        else if (vt) { snprintf(s_label, sizeof s_label, "Desconocida (vtable %llX)", (unsigned long long)vt); snprintf(s_slug, sizeof s_slug, "%llX", (unsigned long long)vt); }
        else { s_label[0] = 0; s_slug[0] = 0; }
        static int n = 0; if (vt && n++ < 200) Log("camara: %s", s_label);
    }
    const CamName* c = Find(s_vt);
    // modo repeticion: plugin de repeticion, o el detector de la repeticion de la DLL (pitchwear.cpp) dice que hay una
    const bool replay = (c && c->replay) || (s_vt && (ReplayNow() || ReplayViewerCalled()));
    if (replay) s_seenT = Now();
    s_show = s_vt != 0 && Now() - s_seenT < 0.3;   // un poco de margen: no parpadea en los cortes
}
}  // namespace

bool CamReplayAngle(float* rad, float* zoom, bool write) { return PluginAngle(rad, zoom, write); }   // prueba en movimiento con la camara real
// (01/01 u0pb22) grass.cpp (fila 917): que clase de camara tiene puesta el juego AHORA (sin esperar las 2 lecturas del cartel): 1 = la del partido
// (InplayCamera / VerticalCamera), 2 = saque, tiro libre, corner, saque de arco o penal, 3 = repeticion, 0 = otra (pelota afuera, cinematica) o ninguna
int CamPluginTipo() {
    const uintptr_t vt = ActivePluginVt(); const CamName* c = Find(vt); if (!c) return 0;
    if (c->replay) return 3;
    if (vt == 0x142612D08ull || vt == 0x142612FF0ull) return 1;
    return vt == 0x142612AE8ull || vt == 0x1426132E8ull ? 0 : 2;
}
// hooks.cpp (fotos automaticas): nombre corto de la camara de la repeticion para el nombre del archivo, o nullptr
const char* CamNombreCorto() { return s_show && s_slug[0] ? s_slug : nullptr; }

// overlay.cpp, cada cuadro: texto arriba a la izquierda, semitransparente, solo en la repeticion
void CamNombreDraw() {
    Update();
    const double dt = std::clamp((double)ImGui::GetIO().DeltaTime, 0.0, 0.1);
    s_alpha += ((s_show && g_cfg.camName ? 1.0 : 0.0) - s_alpha) * std::min(1.0, dt * 10.0);
    if (s_alpha < 0.01 || !s_label[0]) return;
    const ImGuiViewport* vp = ImGui::GetMainViewport();
    const float k = std::max(0.6f, vp->Size.y / 1080.0f);
    ImFont* f = ImGui::GetFont(); const float fs = 26.0f * k;
    const char* pre = TRS("Camara: ");
    char txt[128]; snprintf(txt, sizeof txt, "%s%s", pre, s_label);
    const ImVec2 p(vp->Pos.x + 28.0f * k, vp->Pos.y + 22.0f * k);
    ImDrawList* dl = ImGui::GetForegroundDrawList();
    const int a = (int)(s_alpha * 255.0);
    dl->AddText(f, fs, ImVec2(p.x + 1.5f * k, p.y + 1.5f * k), IM_COL32(0, 0, 0, a * 90 / 255), txt);   // sombra suave para leerse sobre el pasto claro
    dl->AddText(f, fs, p, IM_COL32(255, 255, 255, a * 150 / 255), txt);                                   // blanco al ~60 %
}

}  // namespace fx
