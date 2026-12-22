// PES21 FX (22/12, hilo "Mejorar el pelo real de las caras") - MOVIMIENTO DEL PELO EN VIVO: de la cabeza de cada cuadro a los pasos del calculo.
// El juego da una pose de la cabeza por cuadro (30 a 144 por segundo, nunca parejo); el pelo necesita pasos de 1/120 s o menos. Cada cuadro se
// parte en pasos iguales y la cabeza va de la pose anterior a la nueva a velocidad pareja: el ultimo paso termina justo en la pose que se dibuja
// (el pelo no queda atrasado). La aceleracion sale del cambio de velocidad entre pasos, asi un cuadro mas largo que otro no da un tiron falso.
// Sin nada del juego adentro: tools/pelo/medir/fisica_vivo lo compila igual para compararlo con la vista previa a distintos FPS.
#pragma once
#include <cmath>
#include <cstring>
#include <algorithm>
namespace hsp {
struct Pose { float q[4] = { 0, 0, 0, 1 }; float c[3] = {}; };        // giro reposo -> mundo (x, y, z, w) y donde queda el punto de giro (0, 1.62, 0)
constexpr float kPiv[3] = { 0.0f, 1.62f, 0.0f };
constexpr int kSettle = 8, kSettle2 = 24, kMaxSteps = 8;                                          // menos de 15 cuadros por segundo: el pelo va mas lento, no explota
inline void QMul(const float* a, const float* b, float* o) { const float r[4] = { a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
    a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2] }; memcpy(o, r, sizeof r); }
inline void QNorm(float* q) { const float l = sqrtf(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]); if (l > 1e-8f) for (int k = 0; k < 4; k++) q[k] /= l; else { q[0] = q[1] = q[2] = 0; q[3] = 1; } }
inline void QLog(const float* d, float* r) { float s = d[3] < 0 ? -1.0f : 1.0f; const float sn = sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]), k = s * (sn > 1e-7f ? 2.0f * atan2f(sn, d[3] * s) / sn : 2.0f); for (int i = 0; i < 3; i++) r[i] = d[i] * k; }
inline void QExp(const float* r, float* q) { const float a = sqrtf(r[0] * r[0] + r[1] * r[1] + r[2] * r[2]), k = a > 1e-7f ? sinf(0.5f * a) / a : 0.5f; for (int i = 0; i < 3; i++) q[i] = r[i] * k; q[3] = cosf(0.5f * a); }
inline void QFromM(const float* m, float* q) {                       // m por filas (salida = m p)
    const float tr = m[0] + m[4] + m[8];
    if (tr > 0) { const float s = sqrtf(tr + 1) * 2; q[3] = 0.25f * s; q[0] = (m[7] - m[5]) / s; q[1] = (m[2] - m[6]) / s; q[2] = (m[3] - m[1]) / s; }
    else if (m[0] > m[4] && m[0] > m[8]) { const float s = sqrtf(1 + m[0] - m[4] - m[8]) * 2; q[3] = (m[7] - m[5]) / s; q[0] = 0.25f * s; q[1] = (m[1] + m[3]) / s; q[2] = (m[2] + m[6]) / s; }
    else if (m[4] > m[8]) { const float s = sqrtf(1 + m[4] - m[0] - m[8]) * 2; q[3] = (m[2] - m[6]) / s; q[0] = (m[1] + m[3]) / s; q[1] = 0.25f * s; q[2] = (m[5] + m[7]) / s; }
    else { const float s = sqrtf(1 + m[8] - m[0] - m[4]) * 2; q[3] = (m[3] - m[1]) / s; q[0] = (m[2] + m[6]) / s; q[1] = (m[5] + m[7]) / s; q[2] = 0.25f * s; }
    QNorm(q); }
// pose -> cuenta del shader: mundo = R (a - piv) + piv + p
template <class H> inline void ToHead(const Pose& P, H& h) {
    const float x = P.q[0], y = P.q[1], z = P.q[2], w = P.q[3];
    h.r0 = { 1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w) }; h.r1 = { 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w) }; h.r2 = { 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y) };
    h.p = { P.c[0] - kPiv[0], P.c[1] - kPiv[1], P.c[2] - kPiv[2] }; }
inline Pose Move(const Pose& P, const float* v, const float* w, float t) {
    Pose o; float r[3], d[4]; for (int k = 0; k < 3; k++) { o.c[k] = P.c[k] + v[k] * t; r[k] = w[k] * t; } QExp(r, d); QMul(d, P.q, o.q); QNorm(o.q); return o; }
struct Drv {
    bool init = false, fresh = false; Pose last; float v[3] = {}, w[3] = {}; float act = 0; double t = 0;
    // corte de camara, repeticion o cambio de jugador: mas de 30 cm o 40 grados en un cuadro -> arranca del peinado
    bool Jump(const Pose& n) const { float d2 = 0, qi[4] = { -last.q[0], -last.q[1], -last.q[2], last.q[3] }, dq[4], r[3]; for (int k = 0; k < 3; k++) d2 += (n.c[k] - last.c[k]) * (n.c[k] - last.c[k]); QMul(n.q, qi, dq); QLog(dq, r); return d2 > 0.09f || r[0] * r[0] + r[1] * r[1] + r[2] * r[2] > 0.4874f; }
    // arranque: varios pasos con la cabeza a velocidad pareja (v, w) para que el peso y el aire se acomoden antes de dibujarse. En el primer cuadro
    // no se sabe a que velocidad viene la cabeza (v = 0); en el segundo si, y se acomoda otra vez: sin eso el pelo recibia un latigazo falso
    template <class Env, class F> void Settle(Env E, int steps, bool reset, F&& paso) { const float h = 1.0f / 120.0f; ToHead(Move(last, v, w, -h), E.h0); ToHead(last, E.h1); ToHead(Move(last, v, w, h), E.h2);
        E.dt = h; E.zk = 3.0f; E.mem = 0; E.calm = 1; for (int i = 0; i < steps; i++) { E.t = (float)t; paso(E, reset && i == 0); } }
    template <class Env, class F> void Start(const Pose& n, Env E, int steps, F&& paso) { init = fresh = true; last = n; for (int k = 0; k < 3; k++) v[k] = w[k] = 0; act = 0; Settle(E, steps, true, paso); }
    template <class Env, class F> int Frame(const Pose& n, float dt, Env E, F&& paso) {      // dt en segundos del juego; E trae el viento
        const int ns = std::clamp((int)ceilf(dt * hz - 0.1f), 1, kMaxSteps); const float h = (std::min)(dt / ns, 1.2f / hz);
        float qi[4] = { -last.q[0], -last.q[1], -last.q[2], last.q[3] }, dq[4], r[3], v1[3], w1[3]; QMul(n.q, qi, dq); QLog(dq, r); const float T = h * ns; for (int k = 0; k < 3; k++) { v1[k] = (n.c[k] - last.c[k]) / T; w1[k] = r[k] / T; }
        if (fresh) { fresh = false; memcpy(v, v1, sizeof v); memcpy(w, w1, sizeof w); Settle(E, kSettle2, true, paso); }
        for (int s = 0; s < ns; s++) {
            const Pose a = Move(last, v1, w1, h * s), b = s + 1 == ns ? n : Move(last, v1, w1, h * (s + 1)), z = Move(a, v, w, -h);
            ToHead(z, E.h0); ToHead(a, E.h1); ToHead(b, E.h2); E.dt = h; E.t = (float)t; E.zk = 1; E.mem = 1; act += (Activity(z, a, b, h) - act) * (std::min)(h / 0.5f, 1.0f); E.calm = std::clamp((0.3f - act - wind) / 0.15f, 0.0f, 1.0f);
            paso(E, false); memcpy(v, v1, sizeof v); memcpy(w, w1, sizeof w); t += h; }
        last = n; return ns; }
    float hz = 120.0f;                                                  // pasos por segundo: de lejos alcanza con 60
    float wind = 0;                                                     // viento en la cabeza / 10 m/s: con viento el peinado no se da por quieto
    static float Activity(const Pose& z, const Pose& a, const Pose& b, float h) {            // aceleracion de la coronilla en g
        const float q[3] = { 0, 0.18f, 0.03f }; float s[3] = {}; const Pose* P[3] = { &z, &a, &b }; const float m[3] = { 1, -2, 1 };
        for (int i = 0; i < 3; i++) { struct V { float x, y, z; }; struct { V r0, r1, r2, p; } H; ToHead(*P[i], H); const V* R[3] = { &H.r0, &H.r1, &H.r2 }; for (int k = 0; k < 3; k++) s[k] += m[i] * (R[k]->x * q[0] + R[k]->y * q[1] + R[k]->z * q[2] + P[i]->c[k]); }
        return sqrtf(s[0] * s[0] + s[1] * s[1] + s[2] * s[2]) / (h * h) / 9.81f; }
};
}
