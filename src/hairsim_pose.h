// PES21 FX (22/12, hilo "Mejorar el pelo real de las caras") - MOVIMIENTO DEL PELO EN VIVO: de la cabeza de cada cuadro a los pasos del calculo.
// El juego da una pose de la cabeza por cuadro (30 a 144 por segundo, nunca parejo); el pelo necesita pasos de 1/120 s o menos. Cada cuadro se
// parte en pasos iguales y la cabeza va de la pose anterior a la nueva a velocidad pareja: el ultimo paso termina justo en la pose que se dibuja
// (el pelo no queda atrasado). La aceleracion sale del cambio de velocidad entre pasos, asi un cuadro mas largo que otro no da un tiron falso.
// Sin nada del juego adentro: tools/pelo/medir/fisica_vivo lo compila igual para compararlo con la vista previa a distintos FPS.
#pragma once
#include <cmath>
#include <cstring>
#include <algorithm>
#include <vector>
namespace hsp {
struct Pose { float q[4] = { 0, 0, 0, 1 }; float c[3] = {}; };        // giro reposo -> mundo (x, y, z, w) y donde queda el punto de giro (0, 1.62, 0)
constexpr float kPiv[3] = { 0.0f, 1.62f, 0.0f };
constexpr int kSettle = 8, kMaxSteps = 8;                                          // cuadros muy largos: se calcula solo el final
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
    bool init = false, fresh = false; Pose last; float v[3] = {}, w[3] = {}; float act = 0; double t = 0; bool rev = false;
    // arranque: varios pasos con la cabeza a velocidad pareja (v, w) para que el peso y el aire se acomoden antes de dibujarse
    template <class Env, class F> void Settle(Env E, int steps, bool reset, F&& paso) { const float h = 1.0f / 120.0f; ToHead(Move(last, v, w, -h), E.h0); ToHead(last, E.h1); ToHead(Move(last, v, w, h), E.h2);
        E.dt = h; E.zk = 3.0f; E.mem = 0; E.calm = 1; E.rev = E.flip = 0; for (int i = 0; i < steps; i++) { E.t = (float)t; paso(E, reset && i == 0); } }
    // sin saber de donde viene la cabeza (v = 0): el cuadro siguiente trae la velocidad y el pelo la toma sin latigazo ni acomodo de golpe
    template <class Env, class F> void Start(const Pose& n, Env E, int steps, F&& paso) { init = fresh = true; rev = false; last = n; for (int k = 0; k < 3; k++) v[k] = w[k] = 0; act = 0; Settle(E, steps, true, paso); }
    void Vel(const Pose& n, float T, float* v1, float* w1) const { float qi[4] = { -last.q[0], -last.q[1], -last.q[2], last.q[3] }, dq[4], r[3]; QMul(n.q, qi, dq); QLog(dq, r); for (int k = 0; k < 3; k++) { v1[k] = (n.c[k] - last.c[k]) / T; w1[k] = r[k] / T; } }
    // T = tiempo de la animacion desde la pose anterior; negativo = la repeticion va para atras. Las aceleraciones son las mismas al reves (el
    // tiempo entra al cuadrado), asi que el pelo rehace la misma forma: solo se dan vuelta las velocidades al cambiar de sentido y el aire de la carrera
    template <class Env, class F> int Frame(const Pose& n, float T, Env E, F&& paso) {      // E trae el viento
        const float dt = (std::max)(fabsf(T), 1e-4f); const bool back = T < 0; const int ns = std::clamp((int)ceilf(dt * hz - 0.1f), 1, kMaxSteps); const float h = (std::min)(dt / ns, 1.2f / hz), skip = dt - h * ns;
        float v1[3], w1[3]; Vel(n, dt, v1, w1); bool flip = back != rev; rev = back; if (flip) for (int k = 0; k < 3; k++) { v[k] = -v[k]; w[k] = -w[k]; }
        if (fresh || skip > 0.05f) { fresh = false; memcpy(v, v1, sizeof v); memcpy(w, w1, sizeof w); }   // cuadro muy largo: se calcula solo el final, a la velocidad de verdad
        t += back ? -skip : skip; E.rev = back ? 1.0f : 0.0f;
        for (int s = 0; s < ns; s++) {
            const Pose a = Move(last, v1, w1, skip + h * s), b = s + 1 == ns ? n : Move(last, v1, w1, skip + h * (s + 1)), z = Move(a, v, w, -h);
            ToHead(z, E.h0); ToHead(a, E.h1); ToHead(b, E.h2); E.dt = h; E.t = (float)t; E.zk = 1; E.mem = 1; E.flip = flip && s == 0 ? 1.0f : 0.0f; act += (Activity(z, a, b, h) - act) * (std::min)(h / 0.5f, 1.0f); E.calm = std::clamp((0.3f - act - wind) / 0.15f, 0.0f, 1.0f);
            paso(E, false); memcpy(v, v1, sizeof v); memcpy(w, w1, sizeof w); t += back ? -h : h; }
        last = n; return ns; }
    float hz = 120.0f;                                                  // pasos por segundo: de lejos alcanza con 60
    float wind = 0;                                                     // viento en la cabeza / 10 m/s: con viento el peinado no se da por quieto
    static float Activity(const Pose& z, const Pose& a, const Pose& b, float h) {            // aceleracion de la coronilla en g
        const float q[3] = { 0, 0.18f, 0.03f }; float s[3] = {}; const Pose* P[3] = { &z, &a, &b }; const float m[3] = { 1, -2, 1 };
        for (int i = 0; i < 3; i++) { struct V { float x, y, z; }; struct { V r0, r1, r2, p; } H; ToHead(*P[i], H); const V* R[3] = { &H.r0, &H.r1, &H.r2 }; for (int k = 0; k < 3; k++) s[k] += m[i] * (R[k]->x * q[0] + R[k]->y * q[1] + R[k]->z * q[2] + P[i]->c[k]); }
        return sqrtf(s[0] * s[0] + s[1] * s[1] + s[2] * s[2]) / (h * h) / 9.81f; }
};
// RECORRIDO DE LA CABEZA Y RELOJ DE LA ANIMACION. Regla de Agustin (22/12): "evita el error de pegar un salto, y permite que el pelo siga la
// repeticion y la camara lenta eso siempre como una regla que funcione en gameplay en repticiones al retroceder cambiar camara".
//  - Se recuerda por donde paso la cabeza (unos 2 minutos, 400 KB). Si aparece de golpe en otro lugar (repeticion, salto en la barra, vuelta al
//    partido) o vuelve a cuadro, se busca ese momento y se rehace el pelo con el medio segundo anterior de verdad: sale ya en su lugar.
//  - El tiempo sale del cursor de la repeticion si se mueve (lento, rapido o para atras), si no del reloj del juego; pausa = quieto.
//  - Camara lenta: se calcula de a 1/240 s o mas y lo que se dibuja se mezcla entre los dos ultimos calculos, sin escalones.
//  - Para atras: el pelo no se puede calcular al reves (el freno del aire y del roce van en un solo sentido), asi que se rehacen tramos de 0.2 s
//    hacia adelante con el recorrido guardado y se muestran de atras para adelante. Sin recorrido: cuenta al reves aproximada (Drv, T < 0).
//  - Cambio de una fuente a otra con la imagen seguida: la diferencia se va en 0.15 s (soft), nunca de golpe.
struct Mixer { int a = 0, b = 0; float al = 1; bool hard = false, soft = false; };        // que se dibuja: guardado a y b mezclados; hard = corte (sin memoria), soft = absorber la diferencia
struct Track {
    static constexpr int kSamp = 8, kSlots = 2 + 2 * (kSamp + 1); static constexpr double kDs = 0.025, kChunk = kSamp * kDs, kWarm = 0.5;      // guardados: 2 en vivo + 2 tramos de 9
    struct Pt { double tau, tw; Pose p; bool seg; };                    // tau = reloj propio que solo crece; tw = reloj del viento; seg = no sigue al anterior
    std::vector<Pt> v; double tau = 0; bool started = false;
    static float Ang(const Pose& a, const Pose& b) { const float d = fabsf(a.q[0] * b.q[0] + a.q[1] * b.q[1] + a.q[2] * b.q[2] + a.q[3] * b.q[3]); return 2.0f * acosf((std::min)(d, 1.0f)); }
    static float Dist(const Pose& a, const Pose& b) { float s = 0; for (int k = 0; k < 3; k++) s += (a.c[k] - b.c[k]) * (a.c[k] - b.c[k]); return sqrtf(s); }
    static float Cost(const Pose& a, const Pose& b) { const float d = Dist(a, b) / 0.15f, r = Ang(a, b) / 0.30f; return d * d + r * r; }
    static Pose Mix(const Pose& a, const Pose& b, float k) { Pose o; float s = 0; for (int i = 0; i < 4; i++) s += a.q[i] * b.q[i]; for (int i = 0; i < 4; i++) o.q[i] = a.q[i] * (1 - k) + b.q[i] * (s < 0 ? -k : k); QNorm(o.q); for (int i = 0; i < 3; i++) o.c[i] = a.c[i] * (1 - k) + b.c[i] * k; return o; }
    double End() const { return v.empty() ? -1e9 : v.back().tau; }
    void Add(const Pose& p, double tw, bool seg) { if (v.size() >= 9000) { v.erase(v.begin(), v.begin() + 1000); v[0].seg = true; } v.push_back({ tau, tw, p, seg || v.empty() }); }
    int Idx(double t) const { int lo = 0, hi = (int)v.size(); while (lo < hi) { const int m = (lo + hi) / 2; if (v[m].tau <= t) lo = m + 1; else hi = m; } return lo - 1; }          // ultimo punto <= t
    Pt At(double t) const { const int i = (std::max)(Idx(t), 0); if (i + 1 >= (int)v.size() || v[i + 1].seg) return { t, v[i].tw + (t - v[i].tau), v[i].p, false }; const float k = (float)std::clamp((t - v[i].tau) / (v[i + 1].tau - v[i].tau), 0.0, 1.0); return { t, v[i].tw + (v[i + 1].tw - v[i].tw) * k, k > 0 ? Mix(v[i].p, v[i + 1].p, k) : v[i].p, false }; }
    // cuando paso la cabeza por la pose n, entre lo y hi (false = nunca)
    bool Find(const Pose& n, double lo, double hi, double* ta) const {
        int best = -1; float bc = 1.0f, bk = 0;
        for (int i = 0; i < (int)v.size(); i++) { if (v[i].tau < lo || v[i].tau > hi) continue; float k = 0;
            if (i + 1 < (int)v.size() && !v[i + 1].seg) { float a = 0, b = 0; for (int j = 0; j < 3; j++) { const float d = v[i + 1].p.c[j] - v[i].p.c[j]; a += d * (n.c[j] - v[i].p.c[j]); b += d * d; } k = b > 1e-8f ? std::clamp(a / b, 0.0f, 1.0f) : 0.0f; }
            const float c = Cost(k > 0 ? Mix(v[i].p, v[i + 1].p, k) : v[i].p, n); if (c < bc || (c == bc && best >= 0)) { bc = c; best = i; bk = k; } }
        if (best < 0) return false; *ta = v[best].tau + (bk > 0 ? (v[best + 1].tau - v[best].tau) * bk : 0); return true; }
    // CALCULO SOBRE LO RECORRIDO: arranca en t0 con la cabeza a su velocidad y avanza de punto en punto
    struct Walk { double t = 0; float hz = 120; }; Walk wk;
    template <class Env, class F> bool WalkStart(Drv& D, double t1, double secs, Env E, F&& paso) {                    // para llegar a t1 con secs de memoria (lo que haya desde el ultimo corte)
        const int i = Idx(t1); int a = i; if (i < 0) return false; while (a > 0 && !v[a].seg && t1 - v[a].tau < secs) a--; if (t1 - v[a].tau < 0.05 || a + 1 >= (int)v.size() || v[a + 1].seg) return false;
        D.init = true; D.fresh = D.rev = false; D.act = 0; D.t = v[a].tw; D.last = v[a].p; D.Vel(v[a + 1].p, (float)(std::max)(v[a + 1].tau - v[a].tau, 1e-3), D.v, D.w); D.Settle(E, kSettle, true, paso); wk.t = v[a].tau; return true; }
    template <class Env, class F> int WalkOne(Drv& D, double t1, float hz, Env E, F&& paso) {                          // hasta el punto siguiente, sin pasarse de t1
        const int i = Idx(wk.t + 1e-6); double t = t1; if (i + 1 < (int)v.size() && v[i + 1].tau < t1 - 1e-6) t = v[i + 1].tau; const Pt p = At(t); const float h0 = D.hz; D.hz = hz; const int n = D.Frame(p.p, (float)(std::max)(t - wk.t, 1e-4), E, paso); D.hz = h0; D.t = p.tw; wk.t = t; return n; }
    template <class Env, class F> bool Warm(Drv& D, double ta, const Pose& n, Env E, double secs, F&& paso) {
        if (!WalkStart(D, ta, secs, E, paso)) return false; while (wk.t < ta - 1e-5) WalkOne(D, ta, ta - wk.t < 0.10 ? D.hz : 60.0f, E, paso); D.last = n; return true; }
    // TRAMOS PARA ATRAS: [lo, lo + 0.2 s]
    struct Chunk { double lo = 0; int k = -1; bool on = false; } ch[2]; int cp = 0; bool back = false;            // k = muestras guardadas (-1 = falta arrancar); cp = el que se muestra
    int Slot(int c, int j) const { return 2 + c * (kSamp + 1) + j; }
    template <class Env, class F, class G> bool Fill(Drv& D, int c, int budget, Env E, F&& paso, G&& guardar) {         // avanza hasta budget pasos; true = terminado
        Chunk& C = ch[c]; int used = 0; const double seg0 = v.empty() ? 0 : v[0].tau;
        if (C.k < 0) { if (!WalkStart(D, C.lo > seg0 ? C.lo : seg0 + 0.06, kWarm - 0.1, E, paso)) { C.on = false; return true; } C.k = 0; used += kSettle; }
        while (C.k <= kSamp) { const double t1 = C.lo + C.k * kDs; while (wk.t < t1 - 1e-5) { if (used >= budget) return false; used += WalkOne(D, t1, C.lo - wk.t > 0.08 ? 60.0f : D.hz, E, paso); } guardar(Slot(c, C.k)); C.k++; }
        return true; }
    bool SameSeg(double a, double b) const { const int i = Idx(a), j = Idx(b); if (i < 0) return false; for (int k = i + 1; k <= j; k++) if (v[k].seg) return false; return true; }
    struct In { double game = 0, real = 0, cur = 0; bool curOk = false; float rate = 1; };                    // reloj del juego (en la repeticion queda quieto: medido 20/12), real, cursor de la repeticion y su ritmo con signo por si no hay cursor
    In l; double aC = 0, aG = 0, aR = 0, kC = 1.0 / 60.0; int dead = 0, still = 0, lost = 0, frames = 0; bool rep = false, hid = true, onPath = false, wasLong = false; Pose seen, pos; double syC = 0, syT = 0; float den = 0; bool lag = false; int lv = 0, nWarm = 0, nCold = 0, nBack = 0; double lastJumpR = -1e9; Mixer mx;
    void Zero() { aC = aG = aR = 0; still = frames = 0; }
    enum { kNada = 0, kMezcla = 1, kPasos = 2, kArranque = 3 };
    template <class G> void Live(float al, G&& guardar) { lv ^= 1; guardar(lv); mx.a = lv ^ 1; mx.b = lv; mx.al = al; }
    // una vez por cuadro. E = viento; paso = un paso del calculo; guardar(i) = copiar como esta el pelo en el lugar i. vis = se dibuja. Lo que hay que dibujar queda en mx
    template <class Env, class F, class G> int Update(Drv& D, const Pose& n, const In& in, bool vis, Env E, F&& paso, G&& guardar) {
        mx.hard = mx.soft = false; if (!started) { started = true; l = in; seen = n; Zero(); tau = 0; hid = true; pos = n; Add(n, D.t, true); if (!vis) return kNada; }
        double dC = in.curOk && l.curOk ? in.cur - l.cur : 0, dG = in.game - l.game; const double dR = std::clamp(in.real - l.real, 0.0, 1.0); l = in;
        if (fabs(dC * kC) > 0.25) dC = 0; if (fabs(dG) > dR * 1.5 + 0.05) dG = (std::min)(dR, 0.05);              // salto del cursor o del reloj: no es tiempo que paso
        aC += dC; aG += dG; aR = (std::min)(aR + dR, 0.1); frames++; const bool moved = Dist(n, seen) > 2e-6f || Ang(n, seen) > 1e-3f; seen = n;
        dead = fabs(dC) > 1e-4 || fabs(dG) > 1e-5 ? 0 : moved ? dead + 1 : dead;
        if (fabs(dC) > 1e-4) { rep = true; still = 0; } else if (rep && moved && (!in.curOk || ++still > (fabs(dG) > 1e-5 ? 2 : 6))) rep = false;                 // en la repeticion manda el cursor; si la cabeza sigue sin el, ya no es la repeticion
        const bool useC = fabs(aC * kC) > 1e-5; double T = useC ? aC * kC : rep ? 0.0 : aG;
        const bool away = Dist(n, pos) > 2e-6f || Ang(n, pos) > 1e-3f; if (fabs(T) < 1e-5 && away && dead > 3) T = aR * in.rate;           // la cabeza se mueve y ningun reloj lo dice
        const bool jump = away && Jump(pos, n, (float)fabs(T)), show = vis && hid; hid = !vis;
        if (jump || show) { Zero(); lag = back = onPath = false; pos = n; dead = fabs(dC) > 1e-4 || fabs(dG) > 1e-5 ? 0 : 3;                                                        // corte o vuelta a cuadro
            double ta = 0; const bool cont = !jump && !v.empty() && !Jump(v.back().p, n, 0.1f); bool ok = cont || Find(n, -1e18, 1e18, &ta); if (cont) ta = End();
            const bool again = in.real - lastJumpR < 0.12; lastJumpR = in.real; lost = 0; syC = in.cur; syT = ta;
            D.t = ok ? At(ta).tw : D.t + (std::max)(T, 0.0); if (ok && !vis) { tau = ta; return kNada; }
            if (ok && Warm(D, ta, n, E, again ? 0.25 : kWarm, paso)) { tau = ta; nWarm++; Live(1, guardar); mx.a = mx.b; mx.hard = true; return kArranque; }
            tau = ok ? ta : v.empty() ? 0 : End() + 1.0; if (vis) { D.Start(n, E, kSettle, paso); nCold++; Live(1, guardar); mx.a = mx.b; mx.hard = true; } 
            if (!ok) Add(n, D.t, true); return vis ? kArranque : kNada; }
        if (!vis) { if (fabs(T) < 1e-5) return kNada; tau += T; D.t += T; pos = n; Zero(); if (tau > End() + 1.0 / 75.0) Add(n, D.t, false); return kNada; }   // no se dibuja: solo se anota por donde va
        // ---- para atras con recorrido
        if (T < -1e-5 && T > -0.05 && tau + T < End() + 0.05 && !v.empty()) { const double t = tau + T;
            if (Idx(t) >= 0 && SameSeg(t, (std::min)(tau, End())) && Cost(At(t).p, n) < 1.0f) {
                if (!back) { back = true; nBack++; cp = 0; ch[0] = { (std::min)(tau, End()) - kChunk, -1, true }; Fill(D, 0, 1 << 20, E, paso, guardar); ch[1] = { ch[0].lo - kChunk, -1, true }; mx.soft = true; }
                while (ch[cp].on && t < ch[cp].lo) { Fill(D, cp ^ 1, 1 << 20, E, paso, guardar); cp ^= 1; ch[cp ^ 1] = { ch[cp].lo - kChunk, -1, true }; mx.soft = true; }
                if (ch[cp].on) { const double left = (t - ch[cp].lo) / -T; if (ch[cp ^ 1].on && ch[cp ^ 1].k <= kSamp) Fill(D, cp ^ 1, (int)ceil(80.0 / (std::max)(left * 0.8, 1.0)) + 1, E, paso, guardar);                 // el tramo que sigue, repartido en los cuadros que faltan
                    const double u = std::clamp((t - ch[cp].lo) / kDs, 0.0, (double)kSamp); const int j = (std::min)((int)u, kSamp - 1); mx.a = Slot(cp, j); mx.b = Slot(cp, j + 1); mx.al = (float)(u - j);
                    tau = t; pos = n; Zero(); if (fabs(tau - syT) > 0.25) Sync(n, in, D.t); return kMezcla; }
                back = false; } }
        if (back) { if (fabs(T) < 1e-5) return kNada; back = false; lag = false; onPath = false;                       // vuelve a ir para adelante: se rehace en este momento y sigue en vivo
            const double t = (std::min)(tau + (T > 0 ? T : 0), End()); if (!Warm(D, t, n, E, kWarm, paso)) D.Start(n, E, kSettle, paso); tau += T; pos = n; Zero(); Live(1, guardar); mx.a = mx.b; mx.soft = true; return kPasos; }
        if (fabs(T) < 1e-5 || (rep && !away)) { if (lag && den > 0) { const float a = (std::min)((float)fabs(T) / den, 1.0f); if (a > mx.al) { mx.al = a; return kMezcla; } } return kNada; }     // pausa, o la pose todavia no cambio
        if (fabs(T) < 1.0 / 240.0 - 1e-5) { if (lag && den > 0) { mx.al = (std::min)((float)fabs(T) / den, 1.0f); return kMezcla; } return kNada; }                                  // camara lenta: se junta tiempo
        lag = frames >= 2 && (rep || fabs(T) < 1.0 / 200.0); den = (float)fabs(T);
        // sobre lo ya recorrido la cuenta usa la cabeza guardada (la repeticion la guarda redondeada y en camara lenta ese redondeo seria un temblor)
        const bool path = tau + T < End() - 0.02 && Idx(tau) >= 0 && SameSeg((std::min)(tau, tau + T), (std::max)(tau, tau + T)) && Cost(At(tau + T).p, n) < 1.0f; if (path != onPath || path) { D.last = path ? At(tau).p : pos; onPath = path; }
        D.Frame(path ? At(tau + T).p : n, (float)T, E, paso); const bool lng = !path && fabs(T) > 0.05; if (lng && !wasLong) mx.soft = D.fresh = true; wasLong = lng;                      // cuadro muy largo: no se sabe que paso en el medio, el que sigue trae la velocidad
        tau += T; pos = n; Zero(); Live(lag ? 0.0f : 1.0f, guardar);
        if (tau > End() + 1.0 / 75.0) Add(n, D.t, false);
        else if (fabs(tau - syT) > 0.25 && tau < End() - 0.3) Sync(n, in, D.t);                                       // andando sobre lo ya recorrido: se controla que coincida y se ajusta el reloj
        return kPasos; }
    void Sync(const Pose& n, const In& in, double tw) {
        double ta; const double was = syT;
        if (!Find(n, tau - 0.6, tau + 0.6, &ta)) { syT = tau; syC = in.cur; if (++lost >= 3) { lost = 0; tau = End() + 1.0; Add(n, tw, true); syT = tau; } return; }
        lost = 0; const double dc = in.cur - syC, m = dc != 0 ? (ta - was) / dc : 0; if (in.curOk && fabs(ta - was) > 0.2 && m > 1.0 / 180 && m < 1.0 / 20) kC += (m - kC) * 0.5;
        if (fabs(ta - tau) > 0.004) mx.soft = true; tau = ta; syT = ta; syC = in.cur; }
    // salto = mas de lo que una persona puede mover la cabeza en ese tiempo (14 m/s, 1700 grados/s) y algo de margen: un cuadro largo no es un salto
    static bool Jump(const Pose& a, const Pose& n, float T) { return Dist(a, n) > 0.12f + 14.0f * T || Ang(a, n) > 0.30f + 30.0f * T; }
};
// la diferencia que absorbe soft: cuanto queda despues de x segundos
inline float SoftK(float x) { const float a = std::clamp(1.0f - x / 0.15f, 0.0f, 1.0f); return a * a * (3.0f - 2.0f * a); }
}
