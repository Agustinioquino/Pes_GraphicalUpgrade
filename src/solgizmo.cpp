// PES21 FX (06/12, hilo rsuxni) - SOL LIBRE DESDE LA CAMARA LIBRE, con su icono como una luz de Blender.
//
// Pedido de Agustin: "modificar el sol libre para permitirme colocarlo en una parte de la camara libre al moverme y en la camara libre
// verlo como si fuera una luz de blender con su rayo a donde apunta".
//
//  * Con la camara libre prendida (partido, repeticion o Editar; no en la pagina del Motor) y la ventana del juego al frente:
//      L mantenido = el sol apunta hacia donde mira la camara (la luz viaja como la mirada: mirando de arriba hacia el piso el sol queda
//                    alto detras de la camara). Se ve en vivo: luz y sombras siguen la mirada mientras L esta apretado.
//      soltar L    = el sol queda ahi, y su icono queda en el lugar donde estaba la camara.
//      K           = esconder / mostrar el icono (no cambia la luz).
//    solibre.cpp SolLibreFrame pasa la mirada a los sliders del sol libre (x101 prendido, x450 sombras que siguen, y450 = 0 absoluto,
//    Azimut y101 / Elevacion z101) y apaga el recorrido del dia (y455). Elevacion entre 2 y 89.5 grados.
//  * ICONO (como la luz "Sol" de Blender): circulo con 8 rayos cortos en el lugar donde se coloco, y una linea punteada en la direccion
//    de la luz hasta el piso (y = 0, hasta 80 m) con un circulo donde pega. Si el sol nunca se coloco en esta sesion, el icono va 25 m
//    hacia el sol desde el centro de la cancha (la linea cae en el centro). Mientras L esta apretado: mira en el centro de la pantalla y
//    el punto del piso al que apunta la luz.
//  * Proyeccion: la camara con la que el juego dibujo la escena (m_projectionView de SceneCB, config.cpp CamaraFrame -> banca.cpp CamPV,
//    la misma que esconde a los suplentes fuera de cuadro); si no hay una reciente, la pose de la camara libre y su campo de vision.
//  Solo dibuja en la capa de ImGui: no toca shaders, modelos ni texturas (la boca no se toca).
#include "core.h"
#include <imgui.h>
#include <cmath>
#include <algorithm>
#include <cstdio>
#include <atomic>

extern std::atomic<unsigned> g_camSeq; extern std::atomic<float> g_camPV[16]; extern std::atomic<double> g_camT;   // config.cpp CamaraFrame

namespace fx {

// m_projectionView de la escena (cuadro anterior; la misma lectura que banca.cpp CamPV), false si es vieja
static bool SceneCam(float M[16]) {
    for (int tries = 0; tries < 3; tries++) {
        const unsigned a = g_camSeq.load(std::memory_order_acquire); if (a & 1u) continue;
        for (int i = 0; i < 16; i++) M[i] = g_camPV[i].load(std::memory_order_relaxed);
        if (g_camSeq.load(std::memory_order_acquire) == a) return a != 0 && Now() - g_camT.load(std::memory_order_relaxed) < 0.5;
    }
    return false;
}
float FreeCamFovNow();     // freecam.cpp: campo de vision vertical de la camara libre (rad)
void SolLibrePlace(float azDeg, float elDeg, bool final);   // solibre.cpp
bool SolLibreWant(float w[3]);

namespace {
struct View {
    bool pv = false; float M[16] = {};                                     // proyeccion del juego
    float pos[3] = {}, f[3] = { 0, 0, 1 }, r[3] = { 1, 0, 0 }, u[3] = { 0, 1, 0 }, th = 0.2f, asp = 16.0f / 9.0f;   // o la de la camara libre
    ImVec2 o, s;
    // mundo -> pantalla; false si queda detras de la camara
    bool Proj(const float* w, ImVec2& out) const {
        float x = 0.0f, y = 0.0f, z = 0.0f;
        if (pv) {
            const float cx = M[0] * w[0] + M[1] * w[1] + M[2] * w[2] + M[3], cy = M[4] * w[0] + M[5] * w[1] + M[6] * w[2] + M[7];
            const float cw = M[12] * w[0] + M[13] * w[1] + M[14] * w[2] + M[15];
            if (!(cw > 0.05f)) return false; x = cx / cw; y = cy / cw;
        } else {
            const float d[3] = { w[0] - pos[0], w[1] - pos[1], w[2] - pos[2] };
            z = d[0] * f[0] + d[1] * f[1] + d[2] * f[2]; if (!(z > 0.05f)) return false;
            x = (d[0] * r[0] + d[1] * r[1] + d[2] * r[2]) / (z * th * asp); y = (d[0] * u[0] + d[1] * u[1] + d[2] * u[2]) / (z * th);
        }
        if (!(fabsf(x) < 8.0f && fabsf(y) < 8.0f)) return false;
        out = ImVec2(o.x + (0.5f + 0.5f * x) * s.x, o.y + (0.5f - 0.5f * y) * s.y); return true;
    }
};

// camara del cuadro: centro y mirada (de la matriz del juego si se puede; si no, la pose de la camara libre)
bool EyeFromPV(const float* M, float eye[3], float fw[3]) {
    // ojo: donde x, y y w del clip dan 0 (filas 0, 1, 3) -> Cramer
    const float a[3][3] = { { M[0], M[1], M[2] }, { M[4], M[5], M[6] }, { M[12], M[13], M[14] } }, b[3] = { -M[3], -M[7], -M[15] };
    auto det3 = [](const float m[3][3]) { return m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]); };
    const float D = det3(a); if (!(fabsf(D) > 1e-9f)) return false;
    for (int c = 0; c < 3; c++) { float t[3][3]; for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) t[i][j] = j == c ? b[i] : a[i][j]; eye[c] = det3(t) / D; }
    const float n = sqrtf(M[12] * M[12] + M[13] * M[13] + M[14] * M[14]); if (!(n > 1e-6f)) return false;
    for (int k = 0; k < 3; k++) fw[k] = M[12 + k] / n;   // w del clip = profundidad: su fila es la mirada
    return std::isfinite(eye[0]) && std::isfinite(eye[1]) && std::isfinite(eye[2]);
}

bool s_anchorOk = false; float s_anchor[3] = {};   // donde se coloco el sol (posicion de la camara al soltar L)
bool s_hide = false, s_kWas = false, s_lWas = false;

ImU32 Col(float r, float g, float b, float a) { return IM_COL32((int)(r * 255), (int)(g * 255), (int)(b * 255), (int)(std::clamp(a, 0.0f, 1.0f) * 255)); }

// icono del sol de Blender: circulo + 8 rayos
void SunIcon(ImDrawList* dl, ImVec2 c, float R, ImU32 col, ImU32 shadow, float th) {
    for (int pass = 0; pass < 2; pass++) {
        const ImU32 cc = pass ? col : shadow; const float w = pass ? th : th + 2.0f;
        dl->AddCircle(c, R, cc, 24, w);
        for (int i = 0; i < 8; i++) { const float a = i * 0.785398f, ca = cosf(a), sa = sinf(a);
            dl->AddLine(ImVec2(c.x + ca * R * 1.45f, c.y + sa * R * 1.45f), ImVec2(c.x + ca * R * 2.1f, c.y + sa * R * 2.1f), cc, w); }
    }
    dl->AddCircleFilled(c, R * 0.35f, col, 12);
}
}  // namespace

// overlay.cpp, cada cuadro con la camara libre prendida (fuera del Motor). front = ventana del juego al frente y sin escribir en el menu
void SolGizmoDraw(bool front) {
    const bool lDown = front && (GetAsyncKeyState('L') & 0x8000) != 0;
    const bool kDown = front && (GetAsyncKeyState('K') & 0x8000) != 0;
    if (kDown && !s_kWas) { s_hide = !s_hide; Log("sol libre: icono en la camara libre %s (K)", s_hide ? "escondido" : "a la vista"); }
    s_kWas = kDown;

    const ImGuiViewport* vp = ImGui::GetMainViewport();
    View v; v.o = vp->Pos; v.s = vp->Size;
    float eye[3] = {}, fw[3] = { 0, 0, 1 }; bool eyeOk = false;
    if (SceneCam(v.M) && EyeFromPV(v.M, eye, fw)) { v.pv = true; eyeOk = true; }
    else {
        float yaw = 0, pitch = 0;
        if (FreeCamGetPose(v.pos, &yaw, &pitch)) {
            const float cp = cosf(pitch), sp = sinf(pitch);
            v.f[0] = cp * sinf(yaw); v.f[1] = sp; v.f[2] = cp * cosf(yaw);
            v.r[0] = -v.f[2]; v.r[1] = 0; v.r[2] = v.f[0]; { const float l = sqrtf(v.r[0] * v.r[0] + v.r[2] * v.r[2]); if (l > 1e-5f) { v.r[0] /= l; v.r[2] /= l; } else { v.r[0] = 1; v.r[2] = 0; } }
            v.u[0] = v.r[1] * v.f[2] - v.r[2] * v.f[1]; v.u[1] = v.r[2] * v.f[0] - v.r[0] * v.f[2]; v.u[2] = v.r[0] * v.f[1] - v.r[1] * v.f[0];
            v.th = tanf(0.5f * std::clamp(FreeCamFovNow(), 0.02f, 2.4f)); v.asp = v.s.y > 1.0f ? v.s.x / v.s.y : 16.0f / 9.0f;
            for (int k = 0; k < 3; k++) { eye[k] = v.pos[k]; fw[k] = v.f[k]; } eyeOk = true;
        }
    }

    // --- colocar con L ---
    if (lDown && eyeOk) {
        const float az = atan2f(-fw[0], -fw[2]) * 57.29578f, el = asinf(std::clamp(-fw[1], -1.0f, 1.0f)) * 57.29578f;
        SolLibrePlace(az, el, false);
        for (int k = 0; k < 3; k++) s_anchor[k] = eye[k]; s_anchorOk = true;
    }
    if (!lDown && s_lWas && eyeOk) {
        const float az = atan2f(-fw[0], -fw[2]) * 57.29578f, el = asinf(std::clamp(-fw[1], -1.0f, 1.0f)) * 57.29578f;
        SolLibrePlace(az, el, true);
        for (int k = 0; k < 3; k++) s_anchor[k] = eye[k]; s_anchorOk = true;
    }
    s_lWas = lDown;

    float toSun[3]; const bool on = SolLibreWant(toSun);
    if (s_hide || (!on && !lDown)) return;
    { const float n = sqrtf(toSun[0] * toSun[0] + toSun[1] * toSun[1] + toSun[2] * toSun[2]); if (!(n > 0.5f)) return; for (float& c : toSun) c /= n; }
    float d[3] = { -toSun[0], -toSun[1], -toSun[2] };   // hacia donde viaja la luz
    if (lDown && eyeOk) for (int k = 0; k < 3; k++) d[k] = fw[k];   // mientras se apunta, la mirada (el sol del motor llega un cuadro despues)

    float A[3];
    if (s_anchorOk) for (int k = 0; k < 3; k++) A[k] = s_anchor[k];
    else for (int k = 0; k < 3; k++) A[k] = toSun[k] * 25.0f;   // nunca colocado: 25 m hacia el sol desde el centro de la cancha

    // punto del piso al que apunta la luz
    float len = 80.0f; bool hits = false;
    if (d[1] < -1e-3f && A[1] > 0.0f) { const float t = -A[1] / d[1]; if (t < len) { len = t; hits = true; } }
    float B[3]; for (int k = 0; k < 3; k++) B[k] = A[k] + d[k] * len;

    ImDrawList* dl = ImGui::GetForegroundDrawList();
    const float k = std::max(1.0f, v.s.y / 1080.0f);
    const ImU32 yel = Col(1.0f, 0.86f, 0.35f, 0.95f), yelS = Col(1.0f, 0.86f, 0.35f, 0.55f), sh = Col(0, 0, 0, 0.45f);

    // rayo punteado: 48 tramos, uno si y uno no; los que quedan detras de la camara no se dibujan
    { ImVec2 pa; bool va = v.Proj(A, pa);
      const int N = 48;
      for (int i = 1; i <= N; i++) {
          float P[3]; const float t = len * i / N; for (int c = 0; c < 3; c++) P[c] = A[c] + d[c] * t;
          ImVec2 pb; const bool vb = v.Proj(P, pb);
          if (va && vb && (i & 1)) { dl->AddLine(pa, pb, sh, 3.5f * k); dl->AddLine(pa, pb, yelS, 1.6f * k); }
          pa = pb; va = vb;
      } }
    // donde pega en el piso: circulo achatado en el plano del piso (radio 0.6 m)
    if (hits) {
        ImVec2 pts[25]; int n = 0;
        for (int i = 0; i <= 24; i++) { const float a = i * 6.283185f / 24.0f; const float P[3] = { B[0] + cosf(a) * 0.6f, 0.0f, B[2] + sinf(a) * 0.6f };
            ImVec2 q; if (v.Proj(P, q)) pts[n++] = q; else { n = 0; break; } }
        if (n > 2) { dl->AddPolyline(pts, n, sh, 0, 3.5f * k); dl->AddPolyline(pts, n, yel, 0, 1.6f * k); }
        ImVec2 q; if (v.Proj(B, q)) dl->AddCircleFilled(q, 3.0f * k, yel, 10);
    }
    // icono en el lugar donde se coloco
    ImVec2 pc;
    if (!lDown && v.Proj(A, pc)) {
        SunIcon(dl, pc, 9.0f * k, yel, sh, 1.8f * k);
        char buf[96]; snprintf(buf, sizeof buf, TRS("Sol  %.0f / %.0f"), g_cfg.live[101][1], g_cfg.live[101][2]);
        const ImVec2 ts = ImGui::CalcTextSize(buf), tp(pc.x + 24.0f * k, pc.y - ts.y * 0.5f);
        dl->AddRectFilled(ImVec2(tp.x - 4 * k, tp.y - 2 * k), ImVec2(tp.x + ts.x + 4 * k, tp.y + ts.y + 2 * k), Col(0, 0, 0, 0.45f), 3.0f * k);
        dl->AddText(tp, yel, buf);
    }
    if (lDown) {   // apuntando: mira en el centro y aviso abajo
        const ImVec2 c(v.o.x + v.s.x * 0.5f, v.o.y + v.s.y * 0.5f);
        SunIcon(dl, c, 7.0f * k, yel, sh, 1.6f * k);
        const float el = asinf(std::clamp(-fw[1], -1.0f, 1.0f)) * 57.29578f;
        const char* msg = el < 2.0f ? TRS("Sol: mira mas hacia abajo (la luz va hacia donde miras)  |  suelta L para dejarlo") : TRS("Sol: la luz va hacia donde miras  |  suelta L para dejarlo aqui");
        const ImVec2 ts = ImGui::CalcTextSize(msg), tp(c.x - ts.x * 0.5f, v.o.y + v.s.y * 0.80f);
        dl->AddRectFilled(ImVec2(tp.x - 8 * k, tp.y - 4 * k), ImVec2(tp.x + ts.x + 8 * k, tp.y + ts.y + 4 * k), Col(0, 0, 0, 0.55f), 4.0f * k);
        dl->AddText(tp, yel, msg);
    }
}

}  // namespace fx
