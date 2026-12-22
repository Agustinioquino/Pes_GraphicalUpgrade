// PES21 FX (06/12, hilo rsuxni) - SOL LIBRE DESDE LA CAMARA LIBRE, con su icono como una luz de Blender.
//
// Pedido de Agustin: "modificar el sol libre para permitirme colocarlo en una parte de la camara libre al moverme y en la camara libre
// verlo como si fuera una luz de blender con su rayo a donde apunta".
//
//  * (06/12 b, Agustin: "quiero que el icono sea el sol real de la escena moviendolo cerca al punto exacto") EL ICONO ES EL SOL: el sol
//    de la escena (direccional) siempre viene desde el icono hacia un PUNTO fijado; mover el icono mueve la luz y las sombras.
//    Con la camara libre prendida (partido, repeticion o Editar; no en la pagina del Motor) y la ventana del juego al frente:
//      J           = fijar el punto: donde la mira del centro de la pantalla toca el piso (o a 10 m si se mira al cielo).
//      L mantenido = el sol se pone donde esta la camara: la luz sale de la camara hacia el punto (moverse alrededor con L apretado
//                    = arrastrar el sol). Sin punto fijado, el punto es donde se mira al apretar L.
//      soltar L    = el sol queda ahi; el icono queda en ese lugar (a la misma distancia del punto).
//      K           = esconder / mostrar el icono (no cambia la luz).
//    El icono se dibuja siempre en punto + (direccion hacia el sol) x distancia: si el sol cambia por el menu (Azimut, Elevacion, giro,
//    recorrido del dia) o es el sol del partido (sol libre apagado: fila 111), el icono se mueve con el.
//    solibre.cpp SolLibreFrame pasa la direccion a los sliders del sol libre (x101 prendido, x450 sombras que siguen, y450 = 0 absoluto,
//    Azimut y101 / Elevacion z101) y apaga el recorrido del dia (y455). Elevacion entre 2 y 89.5 grados.
//  * Icono como la luz "Sol" de Blender: circulo con 8 rayos, linea punteada hasta el punto y circulo en el piso donde pega.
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

float s_tgt[3] = {}; bool s_tgtOk = false;   // punto al que apunta el sol (J, o donde se miraba al apretar L)
float s_dist = 25.0f;                          // distancia del icono al punto
bool s_hide = false, s_kWas = false, s_lWas = false, s_jWas = false;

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

    // --- J fija el punto, L pone el sol donde esta la camara ---
    const bool jDown = front && (GetAsyncKeyState('J') & 0x8000) != 0;
    auto groundHit = [&](float out[3]) {   // donde la mira toca el piso (o 10 m adelante si se mira al cielo)
        if (fw[1] < -0.01f) { const float t = -eye[1] / fw[1]; if (t > 0.0f && t < 300.0f) { for (int c = 0; c < 3; c++) out[c] = eye[c] + fw[c] * t; out[1] = 0.0f; return; } }
        for (int c = 0; c < 3; c++) out[c] = eye[c] + fw[c] * 10.0f;
    };
    if (jDown && !s_jWas && eyeOk) { groundHit(s_tgt); s_tgtOk = true; Log("sol libre: punto del sol fijado en (%.1f, %.1f, %.1f) (J)", s_tgt[0], s_tgt[1], s_tgt[2]); }
    s_jWas = jDown;
    if (lDown && !s_lWas && eyeOk && !s_tgtOk) { groundHit(s_tgt); s_tgtOk = true; }
    if ((lDown || s_lWas) && eyeOk && s_tgtOk) {   // mantenido, y el cuadro en que se suelta
        float d[3] = { eye[0] - s_tgt[0], eye[1] - s_tgt[1], eye[2] - s_tgt[2] };
        const float n = sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]);
        if (n > 0.05f) {
            for (float& c : d) c /= n;
            SolLibrePlace(atan2f(d[0], d[2]) * 57.29578f, asinf(std::clamp(d[1], -1.0f, 1.0f)) * 57.29578f, !lDown);
            s_dist = n;
        }
    }
    s_lWas = lDown;

    float toSun[3]; const bool on = SolLibreWant(toSun);
    if (!on) for (int c = 0; c < 3; c++) toSun[c] = g_cfg.live[111][c];   // sol libre apagado: el sol del partido
    if (s_hide) return;
    { const float n = sqrtf(toSun[0] * toSun[0] + toSun[1] * toSun[1] + toSun[2] * toSun[2]); if (!(n > 0.5f)) return; for (float& c : toSun) c /= n; }
    const float T[3] = { s_tgtOk ? s_tgt[0] : 0.0f, s_tgtOk ? s_tgt[1] : 0.0f, s_tgtOk ? s_tgt[2] : 0.0f };   // sin punto: centro de la cancha
    float A[3], d[3];
    if (lDown && eyeOk) {   // arrastrando: el sol esta en la camara (el motor recibe la direccion un cuadro despues)
        for (int c = 0; c < 3; c++) A[c] = eye[c];
        const float n = sqrtf((T[0] - A[0]) * (T[0] - A[0]) + (T[1] - A[1]) * (T[1] - A[1]) + (T[2] - A[2]) * (T[2] - A[2]));
        for (int c = 0; c < 3; c++) d[c] = n > 1e-3f ? (T[c] - A[c]) / n : fw[c];
    } else { for (int c = 0; c < 3; c++) { A[c] = T[c] + toSun[c] * s_dist; d[c] = -toSun[c]; } }
    // el rayo llega al punto; si el punto esta en el aire, sigue hasta el piso (hasta 80 m en total)
    float len = sqrtf((T[0] - A[0]) * (T[0] - A[0]) + (T[1] - A[1]) * (T[1] - A[1]) + (T[2] - A[2]) * (T[2] - A[2]));
    bool hits = T[1] < 0.05f;
    if (!hits && d[1] < -1e-3f && A[1] > 0.0f) { const float t = -A[1] / d[1]; if (t < 80.0f) { len = t; hits = true; } }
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
        char buf[96]; if (on) snprintf(buf, sizeof buf, TRS("Sol  %.0f / %.0f  |  %.1f m del punto"), g_cfg.live[101][1], g_cfg.live[101][2], s_dist);
        else snprintf(buf, sizeof buf, "%s", TRS("Sol del partido  |  L: moverlo, J: fijar el punto"));
        const ImVec2 ts = ImGui::CalcTextSize(buf), tp(pc.x + 24.0f * k, pc.y - ts.y * 0.5f);
        dl->AddRectFilled(ImVec2(tp.x - 4 * k, tp.y - 2 * k), ImVec2(tp.x + ts.x + 4 * k, tp.y + ts.y + 2 * k), Col(0, 0, 0, 0.45f), 3.0f * k);
        dl->AddText(tp, yel, buf);
    }
    if (lDown) {   // arrastrando: aviso abajo con la distancia y la altura
        char msg[160]; const float el = asinf(std::clamp(-d[1], -1.0f, 1.0f)) * 57.29578f;
        if (el < 2.0f) snprintf(msg, sizeof msg, "%s", TRS("Sol: subi la camara por encima del punto (la luz sale de la camara hacia el punto)"));
        else snprintf(msg, sizeof msg, TRS("Sol en la camara: %.1f m del punto, altura %.0f grados  |  suelta L para dejarlo"), len, el);
        const ImVec2 c(v.o.x + v.s.x * 0.5f, v.o.y + v.s.y * 0.5f); (void)c;
        const ImVec2 ts = ImGui::CalcTextSize(msg), tp(v.o.x + (v.s.x - ts.x) * 0.5f, v.o.y + v.s.y * 0.80f);
        dl->AddRectFilled(ImVec2(tp.x - 8 * k, tp.y - 4 * k), ImVec2(tp.x + ts.x + 8 * k, tp.y + ts.y + 4 * k), Col(0, 0, 0, 0.55f), 4.0f * k);
        dl->AddText(tp, yel, msg);
    }
}

}  // namespace fx
