// PES21 FX - (10/12 wn91iz) LUZ Y COLOR DESDE EL MOTOR: la curva filmica y el balance de blancos del propio exe, fila 620 / 621.
//
// Lo que encontramos en el exe (CONFIRMADO, decompilado 1.07.02):
//  - fox::gr::PluginTonemap::vf8 (0x1416cd690) copia de la vista (+0x518..+0x554) el bloque del tonemap que el .fox2 de cada
//    estadio y hora pone por TimeOfDaySettings: +0x518 modo, +0x51c pendiente (0.88), +0x520 pie (0.55), +0x524 hombro (0.26),
//    +0x528 recorte de negros (0), +0x52c recorte de blancos (0.04), +0x530 temperatura del blanco K (6500), +0x534 tinte.
//    Son los numeros y la cuenta de la curva filmica de Unreal 4 (FUN_141764b40 = FilmToneMap: ToeMatch con 0.18) y de su balance
//    de blancos (FUN_141764ca0: locus de Planck por debajo de 4000 K, luz de dia por arriba) = la misma curva que usa eFootball.
//  - TonemapFilterDx11::vf6 (0x141809...) manda esa curva al shader SOLO si no hay tabla 3D. En el partido SIEMPRE hay tabla
//    (textura con nombre 0xcb716e233439 en la vista, FUN_1416a9740): el shader 5f32caac lee la tabla horneada 33^3 (PQ de BT.2020)
//    y la curva filmica del estadio no llega nunca a la pantalla. Encima el mod mezclaba 70 % de su curva de TV (fila 154).
//
// Que hace esto:
//  1) Gancho en PluginTonemap::vf8: lee de la vista los valores del tonemap del estadio y la hora (los mismos que pone Konami).
//  2) Arma una tabla 33^3 con esa curva filmica completa (con el brillo y el corrector de rojos del RRT de ACES, como Unreal)
//     y el balance de blancos (temperatura: la del motor o la de la fila 620), con la MISMA entrada que la tabla del motor
//     (PQ de 0.01 x BT.2020 lineal) y salida lista para la pantalla (gamma 2.2, como termina el 5f32).
//  3) La publica como "pes_filmlut"; la regla del 5f32 la pone en t40 y el shader la usa en lugar de la tabla horneada + TV.
//
// 620: x cuanto queda del look viejo (0 = solo el motor, 1 = como antes) | y temperatura del blanco K (0 = 7000: sol calido)
//      | z exposicion EV (0) | w on. Fila vacia = prendido.
// 621: x pie | y hombro | z pendiente | w recorte de blancos (0 = el valor del motor para ese estadio y hora).
// (13/12 hpl6ke) con w1 = 1, z1 (contraste) escala la pendiente x(1 + 0.4 z1) y w2 (levantar sombras) el pie x(1 - 2 w2), salvo que 621 los fije.
// Reconstruccion nuestra de la cuenta de Unreal 4 / ACES; no es el fuente de Konami.
#include "core.h"
#include "colornuevo.h"
#include <MinHook.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstring>
#include <mutex>
#include <vector>

namespace fx {

static const unsigned kStamp = 0x62787C6A;
static const uintptr_t kTonemapVf8 = 0x1416cd690ull;   // fox::gr::PluginTonemap::vf8 (plugin, ?, vista)
static const unsigned char kSig[] = { 0x40, 0x55, 0x56, 0x41, 0x55, 0x48, 0x83, 0xec, 0x30, 0x41, 0x83, 0xb8, 0x84, 0x05, 0x00, 0x00, 0x00 };

struct EngTone { float mode, slope, toe, shoulder, black, white, temp, tint, adapt; };
static std::mutex s_mx; static EngTone s_eng{}; static bool s_engOk = false; static std::atomic<int> s_engCalls{0};
static bool s_tried = false, s_hookOk = false;
typedef void(__fastcall* Vf8Fn)(void*, void*, void*);
static Vf8Fn o_vf8 = nullptr;

static bool Readable(const void* p, size_t n) {
    MEMORY_BASIC_INFORMATION mi{};
    if (!p || !VirtualQuery(p, &mi, sizeof mi) || mi.State != MEM_COMMIT || (mi.Protect & (PAGE_NOACCESS | PAGE_GUARD))) return false;
    return (uintptr_t)p + n <= (uintptr_t)mi.BaseAddress + mi.RegionSize;
}
static bool ReadTone(void* plugin, void* view, EngTone& t) {
    __try {
        if (!view) return false;
        const char* v = (const char*)view;
        t.mode = (float)*(volatile int*)(v + 0x518);
        t.slope = *(volatile float*)(v + 0x51c); t.toe = *(volatile float*)(v + 0x520); t.shoulder = *(volatile float*)(v + 0x524);
        t.black = *(volatile float*)(v + 0x528); t.white = *(volatile float*)(v + 0x52c);
        t.temp = *(volatile float*)(v + 0x530); t.tint = *(volatile float*)(v + 0x534);
        t.adapt = plugin ? *(volatile float*)((const char*)plugin + 0x10c) : 0.0f;   // velocidad de la exposicion (FUN_1416cd420), solo para el log
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
// ------------------------------------------------------------------ (13/12 tc7k1c) exposicion estable al acercar / alejar la camara
// Agustin (13/12): "el tono de color que se cambia al acercar o alejar la camara, esa sobre exposicion".
// La exposicion automatica del motor (FUN_1416cd420, llamada desde este mismo vf8) mide el promedio log de TODA la pantalla
// (tabla de luminancia 32x32) y sigue esa medida con tonemapSpeed 30 (rapido). Al acercar la camara a un jugador la pantalla
// pasa de cancha al sol a camiseta, piel y sombra: el promedio baja, el EV sube y la escena entera se quema; al alejar vuelve.
// Una camara de TV expone para la cancha y casi no se mueve al hacer zoom. La fila 129 (lightmeter) solo corregia mientras
// se veia pasto al sol: en el primer plano mantenia la ultima correccion mientras el motor seguia subiendo.
// Arreglo: se guarda el EV del motor en las tomas abiertas (30 % o mas de la pantalla es pasto, segun el medidor de luz),
// promediado en ~20 s, y en cada cuadro se le pasa al motor un minimo / maximo de EV (vista +0x4c8 / +0x4cc, que la
// adaptacion copia y usa para limitar) de ese EV +- 0.3. Los valores del estadio se devuelven apenas termina vf8.
// Si no se ve pasto por mas de 25 s (cinematicas, tunel, menus) o es otro partido, el motor queda libre como antes.
// 627: x = 1 apaga | y margen EV (0 = 0.3) | z segundos de memoria (0 = 20) | w (DLL) 1 = limite puesto.
// (15/12 tc7k1c, Agustin: "no me gusta que la exposicion estable se rompa al acercar la camara") el limite se soltaba a los 25 s sin
// toma abierta (repeticiones y primeros planos largos) y el margen era +-0.3 EV: ahora se mantiene 120 s y el margen es +-0.15.
static const double kEvHold = 120.0;
static float s_evRef = 0.0f; static bool s_evOk = false; static double s_evT = 0.0, s_evWide = -100.0, s_evStart = -100.0; static int s_evMatch = -1; static void* s_evView = nullptr;
static bool ReadEv(void* view, float& ev, float& mn, float& mx) {
    __try { const char* v = (const char*)view; ev = *(volatile float*)(v + 0x4c4); mn = *(volatile float*)(v + 0x4c8); mx = *(volatile float*)(v + 0x4cc); return true; }
    __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
static bool WriteMinMax(void* view, float mn, float mx) {
    __try { char* v = (char*)view; *(volatile float*)(v + 0x4c8) = mn; *(volatile float*)(v + 0x4cc) = mx; return true; }
    __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
static void EvTrack(void* view, float ev) {   // despues de la adaptacion del motor: EV de las tomas abiertas
    const float* P = g_cfg.live[627];
    double t = Now(); double dt = std::clamp(t - s_evT, 0.0, 0.5); s_evT = t;
    int mg = g_matchGen.load();
    if (mg != s_evMatch) { s_evMatch = mg; s_evOk = false; s_evStart = t; s_evWide = -100.0; s_evView = nullptr; }
    if (s_evView && view != s_evView) return;   // solo la vista principal (la que mide el medidor de luz)
    float gf = LightMeterGrassFrac();
    if (!std::isfinite(ev) || gf < 0.3f) return;   // toma abierta: 30 % o mas de pasto (primer plano = 0, luz.txt 12/12)
    bool stale = t - s_evWide > kEvHold; s_evWide = t;
    if (!s_evOk || stale) { s_evRef = ev; s_evOk = true; s_evView = view; return; }   // vuelve la cancha despues de un rato: parte del EV de ahora (sin salto)
    float tau = P[2] > 1.0f ? std::clamp(P[2], 2.0f, 300.0f) : 20.0f;
    if (t - s_evStart < 6.0) tau = 1.0f;   // primeros segundos del partido: se acomoda rapido
    s_evRef += (ev - s_evRef) * (float)(1.0 - std::exp(-dt / tau));
}
// (15/12 tc7k1c, Agustin: "el color se debe ver asi con ayuda de la exposicion automatica", "la exposicion automatica debe ser de cerca
// cuando las sombras son muy marcadas", "como funciona un lente normal") EXPOSICION DE LA CARA EN PRIMER PLANO, como una camara de TV:
// en una toma abierta manda la exposicion estable de la cancha (arriba). En un primer plano (menos de 30 % de pasto y mucha piel en la
// muestra) con la cara muy partida entre sol y sombra (piel al sol / piel en sombra > z651, 3 = el contraste de su captura del 15/12
// es ~5), el camarografo abre el iris para la cara: la exposicion sube hasta y651 EV (0.4) segun cuanto pasa ese contraste, en ~2 s,
// y el codo de las luces altas (hombro de la curva filmica) se ablanda a la vez para que el lado al sol no se queme. Al volver a la
// cancha o con contraste suave vuelve solo, igual de lento. 651: x = 1 apaga, y EV maximo (0 = 0.4), z contraste (0 = 3), w codo
// (0 = 1, fuerza). La DLL escribe en 648.z el EV aplicado y en 648.w el codo aplicado (0..1).
static float s_faceEv = 0.0f, s_faceTgt = 0.0f; static double s_faceT = 0.0;
static void FaceExposureUpdate() {
    const float* F = g_cfg.live[651];
    double t = Now(); double dt = std::clamp(t - s_faceT, 0.0, 0.5); s_faceT = t;
    float tgt = 0.0f;
    if (F[0] < 0.5f) {
        float pts = 0.0f; const float c = LightMeterSkinContrast(&pts); const float gf = LightMeterGrassFrac();
        const float cMin = F[2] > 1.0f ? std::clamp(F[2], 1.2f, 20.0f) : 3.0f;
        const float evMax = F[1] > 0.0f ? std::clamp(F[1], 0.05f, 1.5f) : 0.4f;
        // primer plano: poco pasto y al menos 600 puntos de piel en la muestra (una cara que llena un tercio de la pantalla da miles)
        const float close = (gf >= 0.0f && gf < 0.3f) ? std::clamp((pts - 600.0f) / 1400.0f, 0.0f, 1.0f) * std::clamp((0.3f - gf) / 0.15f, 0.0f, 1.0f) : 0.0f;
        if (c > 0.0f && close > 0.0f) tgt = evMax * close * std::clamp(std::log2(c / cMin) / 1.5f, 0.0f, 1.0f);   // 3x = 0, 8.5x = todo
        else tgt = s_faceTgt * (c > 0.0f || close > 0.0f ? 1.0f : 0.0f);   // sin dato un instante: se queda; sin cara: vuelve
    }
    s_faceTgt = tgt;
    s_faceEv += (tgt - s_faceEv) * (float)(1.0 - std::exp(-dt / 0.9));   // ~2 s hasta el 90 %
    if (std::fabs(s_faceEv) < 1e-3f) s_faceEv = 0.0f;
    float* O = g_cfg.live[648];
    const float evMax = F[1] > 0.0f ? std::clamp(F[1], 0.05f, 1.5f) : 0.4f;
    O[2] = s_faceEv; O[3] = std::clamp(s_faceEv / evMax, 0.0f, 1.0f);
}
static void __fastcall hk_vf8(void* plugin, void* a2, void* view) {
    float ev0 = 0, mn0 = 0, mx0 = 0; bool lim = false;
    float* P627 = g_cfg.live[627];
    if (view && P627[0] < 0.5f && ReadEv(view, ev0, mn0, mx0) && std::isfinite(mn0) && std::isfinite(mx0) && mn0 <= mx0 &&
        s_evOk && view == s_evView && Now() - s_evWide < kEvHold) {
        float r = P627[1] > 0.0f ? std::clamp(P627[1], 0.05f, 3.0f) : 0.15f;   // (15/12) 0.3 -> 0.15: al acercar la camara se notaba el salto
        FaceExposureUpdate();
        const float ref = s_evRef + s_faceEv;   // (15/12) primer plano con la cara muy partida: el iris se abre para la cara
        float lo = (std::max)(mn0, ref - r), hi = (std::min)(mx0, ref + r);
        if (lo <= hi) lim = WriteMinMax(view, lo, hi);
    }
    if (!lim) FaceExposureUpdate();   // sin limite de la cancha: igual se sigue la cara (el codo de las luces lo usa)
    P627[3] = lim ? 1.0f : 0.0f;

    EngTone t;
    if (ReadTone(plugin, view, t)) {
        // solo valores con sentido (si otra cosa usa la vista, no se toma)
        bool ok = std::isfinite(t.slope) && t.slope > 0.2f && t.slope < 3.0f && std::isfinite(t.toe) && t.toe >= 0.0f && t.toe < 1.0f &&
                  std::isfinite(t.shoulder) && t.shoulder >= 0.0f && t.shoulder < 1.0f && std::isfinite(t.temp) && t.temp > 1500.0f && t.temp < 40000.0f;
        if (ok) { std::lock_guard<std::mutex> lk(s_mx); s_eng = t; s_engOk = true; }
        s_engCalls.fetch_add(1, std::memory_order_relaxed);
    }
    o_vf8(plugin, a2, view);
    if (lim) WriteMinMax(view, mn0, mx0);   // los del estadio, como estaban
    { float ev, mn, mx; if (view && ReadEv(view, ev, mn, mx)) EvTrack(view, ev); }
}
static void Install() {
    s_tried = true;
    if (!g_cfg.motorPatch) { Log("tonemap del motor: parches en memoria apagados (motor = 0); la tabla usa la curva de Unreal por defecto"); return; }
    HMODULE mod = GetModuleHandleW(nullptr);
    auto dos = (const IMAGE_DOS_HEADER*)mod; auto nt = (const IMAGE_NT_HEADERS64*)((const char*)mod + dos->e_lfanew);
    if ((uintptr_t)mod != 0x140000000ull || nt->FileHeader.TimeDateStamp != kStamp) { Log("tonemap del motor: exe distinto: sin gancho (curva por defecto)"); return; }
    if (!Readable((const void*)kTonemapVf8, sizeof kSig) || memcmp((const void*)kTonemapVf8, kSig, sizeof kSig) != 0) { Log("tonemap del motor: firma de PluginTonemap::vf8 distinta: sin gancho"); return; }
    if (MH_CreateHook((void*)kTonemapVf8, (void*)&hk_vf8, (void**)&o_vf8) == MH_OK && MH_EnableHook((void*)kTonemapVf8) == MH_OK) { s_hookOk = true; Log("tonemap del motor: gancho en PluginTonemap::vf8 ok"); }
    else Log("tonemap del motor: no se pudo enganchar 0x1416cd690");
}

// ------------------------------------------------------------------ la cuenta (Unreal 4 TonemapCommon / ACES, reconstruida)
struct M3 { double m[3][3]; };
static M3 Mul(const M3& a, const M3& b) { M3 r{}; for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) { double s = 0; for (int k = 0; k < 3; k++) s += a.m[i][k] * b.m[k][j]; r.m[i][j] = s; } return r; }
static M3 Inv(const M3& a) {
    const double (*m)[3] = a.m; M3 r{};
    double d = m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]);
    r.m[0][0] = (m[1][1] * m[2][2] - m[1][2] * m[2][1]) / d; r.m[0][1] = (m[0][2] * m[2][1] - m[0][1] * m[2][2]) / d; r.m[0][2] = (m[0][1] * m[1][2] - m[0][2] * m[1][1]) / d;
    r.m[1][0] = (m[1][2] * m[2][0] - m[1][0] * m[2][2]) / d; r.m[1][1] = (m[0][0] * m[2][2] - m[0][2] * m[2][0]) / d; r.m[1][2] = (m[0][2] * m[1][0] - m[0][0] * m[1][2]) / d;
    r.m[2][0] = (m[1][0] * m[2][1] - m[1][1] * m[2][0]) / d; r.m[2][1] = (m[0][1] * m[2][0] - m[0][0] * m[2][1]) / d; r.m[2][2] = (m[0][0] * m[1][1] - m[0][1] * m[1][0]) / d;
    return r;
}
static void Ap(const M3& a, const double* x, double* y) { double t[3]; for (int i = 0; i < 3; i++) t[i] = a.m[i][0] * x[0] + a.m[i][1] * x[1] + a.m[i][2] * x[2]; y[0] = t[0]; y[1] = t[1]; y[2] = t[2]; }
static const M3 kSRGB2XYZ = {{{0.4124564, 0.3575761, 0.1804375}, {0.2126729, 0.7151522, 0.0721750}, {0.0193339, 0.1191920, 0.9503041}}};
static const M3 kXYZ2AP1 = {{{1.6410233797, -0.3248032942, -0.2364246952}, {-0.6636628587, 1.6153315917, 0.0167563477}, {0.0117218943, -0.0082844420, 0.9883948585}}};
static const M3 kXYZ2AP0 = {{{1.0498110175, 0.0, -0.0000974845}, {-0.4959030231, 1.3733130458, 0.0982400361}, {0.0, 0.0, 0.9912520182}}};
static const M3 kD65toD60 = {{{1.01303, 0.00610531, -0.014971}, {0.00769823, 0.998165, -0.00503203}, {-0.00284131, 0.00468516, 0.924507}}};
static const M3 kBrad = {{{0.8951, 0.2664, -0.1614}, {-0.7502, 1.7135, 0.0367}, {0.0389, -0.0685, 1.0296}}};
// BT.2020 -> BT.709: la inversa exacta de la que usa el 5f32caac (0.6274 0.3293 0.0433 ...)
static const M3 k709to2020 = {{{0.627403975, 0.329281986, 0.0433136001}, {0.0690969974, 0.919539988, 0.0113612004}, {0.0163915996, 0.088013202, 0.895595014}}};

static void PlanckUV(double T, double& u, double& v) {
    u = (0.860117757 + 1.54118254e-4 * T + 1.28641212e-7 * T * T) / (1 + 8.42420235e-4 * T + 7.08145163e-7 * T * T);
    v = (0.317398726 + 4.22806245e-5 * T + 4.20481691e-8 * T * T) / (1 - 2.89741816e-5 * T + 1.61456053e-7 * T * T);
}
static void WhiteXY(double T, double tint, double& x, double& y) {
    double u, v; PlanckUV(T, u, v);
    if (T >= 4000.0) {   // luz de dia (CIE), como el exe por encima de 4000 K
        x = T <= 7000.0 ? 0.244063 + 0.09911e3 / T + 2.9678e6 / (T * T) - 4.6070e9 / (T * T * T) : 0.237040 + 0.24748e3 / T + 1.9018e6 / (T * T) - 2.0064e9 / (T * T * T);
        y = -3 * x * x + 2.87 * x - 0.275;
    } else { x = 3 * u / (2 * u - 8 * v + 4); y = 2 * v / (2 * u - 8 * v + 4); }
    if (tint != 0.0) {   // tinte: corrimiento perpendicular al locus en uv (Unreal: 0.05 por unidad)
        double u2, v2; PlanckUV(T + 1.0, u2, v2); double du = u2 - u, dv = v2 - v, l = std::sqrt(du * du + dv * dv); if (l < 1e-12) return;
        double uo = u - dv / l * tint * 0.05, vo = v + du / l * tint * 0.05;
        double xp = 3 * u / (2 * u - 8 * v + 4), yp = 2 * v / (2 * u - 8 * v + 4);
        x += 3 * uo / (2 * uo - 8 * vo + 4) - xp; y += 2 * vo / (2 * uo - 8 * vo + 4) - yp;
    }
}
static M3 WhiteBalance(double T, double tint) {   // la luz de temperatura T queda blanca (adaptacion de Bradford a D65)
    double x, y; WhiteXY(T, tint, x, y);
    double src[3] = { x / y, 1.0, (1 - x - y) / y }, dst[3] = { 0.31270 / 0.32900, 1.0, (1 - 0.31270 - 0.32900) / 0.32900 };
    double s[3], d[3]; Ap(kBrad, src, s); Ap(kBrad, dst, d);
    M3 D{}; for (int i = 0; i < 3; i++) D.m[i][i] = d[i] / s[i];
    return Mul(Inv(kSRGB2XYZ), Mul(Inv(kBrad), Mul(D, Mul(kBrad, kSRGB2XYZ))));
}
struct FilmP { double slope, toe, shoulder, black, white; };
static double SigShaper(double x) { double t = (std::max)(1 - std::fabs(x / 2), 0.0); double y = 1 + (x > 0 ? 1 : x < 0 ? -1 : 0) * (1 - t * t); return y / 2; }
static double GlowFwd(double yc, double gain, double mid) { return yc <= 2.0 / 3.0 * mid ? gain : yc >= 2 * mid ? 0.0 : gain * (mid / yc - 0.5); }
static void Film(const double* lin709, const FilmP& f, const M3& s2ap1, const M3& ap12ap0, const M3& ap02ap1, const M3& ap12s, const double* ap1Y, double* out) {
    double ap1[3], ap0[3]; Ap(s2ap1, lin709, ap1); Ap(ap12ap0, ap1, ap0);
    double mx = (std::max)(ap0[0], (std::max)(ap0[1], ap0[2])), mn = (std::min)(ap0[0], (std::min)(ap0[1], ap0[2]));
    double sat = ((std::max)(mx, 1e-10) - (std::max)(mn, 1e-10)) / (std::max)(mx, 1e-2);
    double r = ap0[0], g = ap0[1], b = ap0[2];
    double chroma = std::sqrt((std::max)(b * (b - g) + g * (g - r) + r * (r - b), 0.0)), yc = (b + g + r + 1.75 * chroma) / 3.0;
    double glow = 1 + GlowFwd(yc, 0.05 * SigShaper((sat - 0.4) / 0.2), 0.08);   // RRT: brillo de lo saturado oscuro
    for (double& c : ap0) c *= glow;
    r = ap0[0]; g = ap0[1]; b = ap0[2];
    double hue = (r == g && g == b) ? 0.0 : std::atan2(std::sqrt(3.0) * (g - b), 2 * r - g - b) * 57.29577951308232; if (hue < 0) hue += 360;
    double ch = hue; if (ch < -180) ch += 360; if (ch > 180) ch -= 360;
    double hw = std::fmin(std::fmax(1 - std::fabs(2 * ch / 135.0), 0.0), 1.0); hw = hw * hw * (3 - 2 * hw); hw *= hw;
    ap0[0] += hw * sat * (0.03 - ap0[0]) * (1 - 0.82);                         // RRT: rojos saturados menos chillones
    double w[3]; Ap(ap02ap1, ap0, w); for (double& c : w) c = (std::max)(c, 0.0);
    double Y = w[0] * ap1Y[0] + w[1] * ap1Y[1] + w[2] * ap1Y[2]; for (double& c : w) c = Y + (c - Y) * 0.96;
    const double toeScale = 1 + f.black - f.toe, shScale = 1 + f.white - f.shoulder;
    double toeMatch;
    if (f.toe > 0.8) toeMatch = (1 - f.toe - 0.18) / f.slope + std::log10(0.18);
    else { double bt = (0.18 + f.black) / toeScale - 1; toeMatch = std::log10(0.18) - 0.5 * std::log((1 + bt) / (1 - bt)) * (toeScale / f.slope); }
    double straightMatch = (1 - f.toe) / f.slope - toeMatch, shMatch = f.shoulder / f.slope - straightMatch;
    double tone[3];
    for (int i = 0; i < 3; i++) {
        double L = std::log10((std::max)(w[i], 1e-10));
        double st = f.slope * (L + straightMatch);
        double toeC = -f.black + (2 * toeScale) / (1 + std::exp((-2 * f.slope / toeScale) * (L - toeMatch)));
        double shC = (1 + f.white) - (2 * shScale) / (1 + std::exp((2 * f.slope / shScale) * (L - shMatch)));
        toeC = L < toeMatch ? toeC : st; shC = L > shMatch ? shC : st;
        double t = std::fmin(std::fmax((L - toeMatch) / (shMatch - toeMatch), 0.0), 1.0); if (shMatch < toeMatch) t = 1 - t; t = (3 - 2 * t) * t * t;
        tone[i] = toeC + (shC - toeC) * t;
    }
    Y = tone[0] * ap1Y[0] + tone[1] * ap1Y[1] + tone[2] * ap1Y[2]; for (double& c : tone) c = (std::max)(Y + (c - Y) * 0.93, 0.0);
    Ap(ap12s, tone, out);
}
static double PQDecode(double e) {   // ST 2084: valor codificado -> fraccion de 10000 nits (la inversa del 5f32)
    const double m1 = 0.1593017578125, m2 = 78.84375, c1 = 0.8359375, c2 = 18.8515625, c3 = 18.6875;
    double p = std::pow((std::max)(e, 0.0), 1.0 / m2); return std::pow((std::max)(p - c1, 0.0) / (c2 - c3 * p), 1.0 / m1);
}
static uint16_t ToHalf(float f) {
    uint32_t x; memcpy(&x, &f, 4); uint32_t s = (x >> 16) & 0x8000; int e = (int)((x >> 23) & 0xff) - 127 + 15; uint32_t m = x & 0x7fffff;
    if (e <= 0) return (uint16_t)s; if (e >= 31) return (uint16_t)(s | 0x7c00);
    return (uint16_t)(s | (((uint32_t)e << 10) + ((m + 0x1000) >> 13)));   // el redondeo puede subir el exponente (suma, no OR)
}

static const int kN = 33;
static ID3D11Texture3D* s_tex = nullptr; static ID3D11ShaderResourceView* s_srv = nullptr;
static float s_last[11] = { -1 }; static double s_lastT = -100; static bool s_logged = false; static int s_builds = 0;

static void Build(const FilmP& fp, double tempK, double tint, double ev, double sat, double soft, double oscuro, std::vector<uint16_t>& px) {   // soft > 0 = COLOR NUEVO (fila 896, colornuevo.h)
    const M3 s2ap1 = Mul(kXYZ2AP1, Mul(kD65toD60, kSRGB2XYZ));
    const M3 ap12s = Inv(s2ap1);
    const M3 ap12ap0 = Mul(kXYZ2AP0, Inv(kXYZ2AP1)), ap02ap1 = Inv(ap12ap0);
    const M3 ap12xyz = Inv(kXYZ2AP1); const double ap1Y[3] = { ap12xyz.m[1][0], ap12xyz.m[1][1], ap12xyz.m[1][2] };
    const M3 to709 = Inv(k709to2020), wb = WhiteBalance(tempK, tint);
    const double gain = std::pow(2.0, ev);
    px.resize((size_t)kN * kN * kN * 4);
    // la curva sobre un gris (para el color nuevo), en una tabla de 512 pasos: hacerla entera por cada punto duplicaba el costo de rehacer la tabla
    std::vector<double> gris; const double g0 = -18.0, gd = 32.0 / 511.0;
    if (soft > 0.0) { gris.resize(512); for (int i = 0; i < 512; i++) { const double y = std::exp2(g0 + gd * i), gr[3] = { y, y, y }; double t[3]; Film(gr, fp, s2ap1, ap12ap0, ap02ap1, ap12s, ap1Y, t); gris[i] = colornuevo::Lum(t); } }
    for (int b = 0; b < kN; b++) for (int g = 0; g < kN; g++) for (int r = 0; r < kN; r++) {
        // entrada = lo que el 5f32 usa de coordenada: PQ(0.01 x BT.2020 lineal) -> lineal de escena (1 = 100 nits)
        double l2020[3] = { PQDecode(r / (kN - 1.0)) * 100.0, PQDecode(g / (kN - 1.0)) * 100.0, PQDecode(b / (kN - 1.0)) * 100.0 };
        double lin[3]; Ap(to709, l2020, lin); for (double& c : lin) c = (std::max)(c, 0.0) * gain;
        Ap(wb, lin, lin);
        if (sat != 1.0) { const double Y = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]; for (double& c : lin) c = (std::max)(Y + (c - Y) * sat, 0.0); }   // (13/12 hpl6ke) clima
        double o[3]; Film(lin, fp, s2ap1, ap12ap0, ap02ap1, ap12s, ap1Y, o);
        if (soft > 0.0) {   // (24/12 tc7k1c) la misma curva sobre la luminancia: el tono de la piel no se corre a amarillo y el rojo no se aplana
            const double q = std::fmin(std::fmax((std::log2((std::max)(colornuevo::Lum(lin), 1e-9)) - g0) / gd, 0.0), 510.999); const int qi = (int)q; double n[3];
            for (double& c : o) c = std::fmin(std::fmax(c, 0.0), 1.0);
            const double ty = gris[qi] + (gris[qi + 1] - gris[qi]) * (q - qi); colornuevo::Merge(lin, o, ty, colornuevo::SoftSombra(soft, ty, oscuro), n); for (int c = 0; c < 3; c++) o[c] = n[c];
        }
        size_t i = (((size_t)b * kN + g) * kN + r) * 4;
        for (int c = 0; c < 3; c++) px[i + c] = ToHalf((float)std::pow(std::fmin(std::fmax(o[c], 0.0), 1.0), 1.0 / 2.2));
        px[i + 3] = ToHalf(1.0f);
    }
}

void FilmTonePresent() {
    if (!s_tried) Install();
    if (!g_dev.dev || !g_dev.imm) return;
    const float* Q = g_cfg.live[620]; const float* R = g_cfg.live[621];
    bool empty = Q[0] == 0 && Q[1] == 0 && Q[2] == 0 && Q[3] == 0;
    bool on = empty || Q[3] > 0.5f;
    if (!on) { NamedSetSRV("pes_filmlut", nullptr); return; }
    EngTone e{}; bool eok;
    { std::lock_guard<std::mutex> lk(s_mx); e = s_eng; eok = s_engOk; }
    FilmP fp{ 0.88, 0.55, 0.26, 0.0, 0.04 };   // los defaults del exe (constructor de la vista) = los de Unreal 4
    if (eok) { fp.slope = e.slope; fp.toe = e.toe; fp.shoulder = e.shoulder; fp.black = std::fmin(std::fmax(e.black, 0.0f), 0.5f); fp.white = std::fmin(std::fmax(e.white, 0.0f), 0.5f); }
    if (R[0] > 0) fp.toe = std::fmin(R[0], 0.95f); if (R[1] > 0) fp.shoulder = std::fmin(R[1], 0.95f); if (R[2] > 0) fp.slope = std::fmin(R[2], 3.0f); if (R[3] > 0) fp.white = std::fmin(R[3], 0.5f);
    // (13/12 hpl6ke) "Gradacion de color" (w1): con la tabla del motor el Contraste (z1) y Levantar sombras (w2) quedaban MUERTOS (el 5f32 los
    // multiplica por x620 = 0; prueba tema_post 13/12: "nada" en los dos). Ahora mueven la propia curva filmica del motor: el contraste
    // es la pendiente (FilmSlope de Unreal) y levantar sombras abre el pie (FilmToe mas chico = negros menos aplastados). Fila 621 a mano
    // gana (si esta puesta, ya piso el valor del motor y se respeta tal cual).
    { const float* G1 = g_cfg.live[1]; const float* G2 = g_cfg.live[2];
      if (G1[3] > 0.5f) {
          if (!(R[2] > 0)) fp.slope = std::fmin(std::fmax(fp.slope * (1.0 + 0.4 * std::fmin(std::fmax((double)G1[2], -0.5), 0.5)), 0.3), 3.0);
          if (!(R[0] > 0)) fp.toe = std::fmin(std::fmax(fp.toe * (1.0 - 2.0 * std::fmin(std::fmax((double)G2[3], -0.2), 0.2)), 0.05), 0.95);
      } }
    double tempK = Q[1] > 1000.0f ? Q[1] : 7000.0;   // 0 = 7000 K: mas calido que el 6500 neutro (las fotos de referencia de Agustin)
    double tint = eok ? e.tint : 0.0; tint = std::fmin(std::fmax(tint, -1.0), 1.0);
    double ev = std::fmin(std::fmax((double)Q[2], -4.0), 4.0);
    // (13/12 hpl6ke, Agustin: "una mejora en colores dependiendo el clima y el lut de estadio") fila 633 (era 631): el clima del partido (Sider) mueve
    // la misma curva del motor como cambia la luz real: con lluvia el cielo cubierto da luz difusa y fria (menos contraste, sombras mas
    // abiertas, menos color, blanco mas frio); con nieve igual y mas luminoso y frio. x633 fuerza (0 = 1), w on (fila vacia = prendido).
    // El color de la LUT del estadio (y633) lo mezcla el 5f32 encima (solo el tono, la luz la pone esta curva).
    // Referencias (13/12): la luz de dia va de ~5500 K (sol de mediodia) a ~7000 K (cubierto); el camara de TV hace balance de blancos a
    // la escena, asi que lo cubierto NO sale azul: queda un resto frio, menos contraste (luz difusa, sin sombra dura) y menos color.
    // De noche los focos LED de estadio van de 4200 a 6200 K (guia UEFA 2023) y la camara se balancea a ellos: imagen neutra, contraste
    // alto (cielo negro, cancha muy iluminada). Con sol el look calido de 7000 K que eligio Agustin queda igual.
    double sat = 1.0; int wth = -1;
    { const float* W = g_cfg.live[633]; const bool wEmpty = W[0] == 0 && W[1] == 0 && W[2] == 0 && W[3] == 0;
      const double k = W[0] > 0 ? std::fmin((double)W[0], 2.0) : 1.0;
      const bool wOn = (wEmpty || W[3] > 0.5f) && g_cfg.match.known;
      if (wOn && (g_cfg.match.weather == 1 || g_cfg.match.weather == 2)) {   // lluvia / nieve = cielo cubierto
          wth = g_cfg.match.weather;
          const bool snow = wth == 2;
          fp.slope = std::fmax(fp.slope * (1.0 - k * (snow ? 0.05 : 0.08)), 0.3);
          fp.toe = std::fmin(std::fmax(fp.toe * (1.0 - k * (snow ? 0.08 : 0.05)), 0.05), 0.95);
          fp.shoulder = std::fmin(fp.shoulder * (1.0 + k * 0.15), 0.95);   // luces mas suaves (sin sol directo)
          sat = std::fmax(1.0 - k * (snow ? 0.16 : 0.10), 0.3);
          if (!(Q[1] > 1000.0f)) tempK = std::fmax(tempK - k * (snow ? 600.0 : 450.0), 3000.0);   // resto frio despues del balance
          ev += k * (snow ? 0.15 : 0.0);
      }
      // (13/12 hpl6ke, Agustin: "el brillo excesivo y la falta de color") z633 = color de transmision: las camaras de TV de futbol salen
      // con la matriz de color un poco por encima de lo neutro (pasto y camisetas vivos); fila vacia / 0 = 1.10. Va en la misma tabla
      // (antes de la curva: lo saturado no se va a neon, la curva lo comprime) y el clima lo baja encima.
      if (wEmpty || W[3] > 0.5f) sat *= (W[2] > 0.0f ? std::fmin(std::fmax((double)W[2], 0.5), 1.6) : 1.10);
      if (wOn && g_cfg.match.timeofday == 1) {   // noche con focos: neutro y con mas contraste
          if (wth < 0) wth = 10;
          if (!(Q[1] > 1000.0f)) tempK = tempK + (6500.0 - tempK) * std::fmin(k, 1.0);
          fp.slope = std::fmin(fp.slope * (1.0 + k * 0.04), 3.0);
      } }
    // (15/12 tc7k1c) codo de las luces altas en el primer plano de la cara (651.w, ver FaceExposureUpdate): hombro mas blando, en pasos
    // de 0.1 para no rehacer la tabla en cada cuadro
    { const float* F = g_cfg.live[651]; const float kw = F[3] > 0.0f ? std::fmin(F[3], 2.0f) : 1.0f;
      const double kn = std::round(g_cfg.live[648][3] * 10.0) / 10.0;
      if (F[0] < 0.5f && kn > 0.0) fp.shoulder = std::fmin(fp.shoulder + (0.95 - fp.shoulder) * 0.45 * kn * kw, 0.95); }
    // (24/12 tc7k1c) fila 896 COLOR NUEVO: x 1 = la curva por canal de antes, y cuanto se conserva el tono (0 = 0.6)
    const float* CN = g_cfg.live[896]; const double soft = CN[0] > 0.5f ? 0.0 : (CN[1] > 0.0f ? std::fmin((double)CN[1], 1.0) : 0.6);
    const double oscuro = std::fmin(std::fmax((double)g_cfg.live[906][1], 0.0), 1.0);   // (26/12) 906 y: tono conservado tambien en la sombra (0 = como antes)
    float key[11] = { (float)fp.slope, (float)fp.toe, (float)fp.shoulder, (float)fp.black, (float)fp.white, (float)tempK, (float)tint, (float)ev, (float)sat, (float)soft, (float)oscuro };
    double now = GetTickCount64() / 1000.0;
    bool changed = memcmp(key, s_last, sizeof key) != 0;
    // (24/12 tc7k1c) volver a ponerla ANTES de salir: al apagar la curva (w620 = 0) la tabla se saca, y al prenderla de nuevo con los mismos
    // valores se salia aca sin ponerla: la curva quedaba apagada hasta mover otro valor (piel "quemada" en las fotos del 24/12)
    if (s_srv) NamedSetSRV("pes_filmlut", s_srv);
    if (s_srv && (!changed || now - s_lastT < 0.5)) return;   // como mucho 2 veces por segundo, solo si algo cambio
    std::vector<uint16_t> px; Build(fp, tempK, tint, ev, sat, soft, oscuro, px);
    if (!s_tex) {
        D3D11_TEXTURE3D_DESC td{}; td.Width = td.Height = td.Depth = kN; td.MipLevels = 1; td.Format = DXGI_FORMAT_R16G16B16A16_FLOAT;
        td.Usage = D3D11_USAGE_DEFAULT; td.BindFlags = D3D11_BIND_SHADER_RESOURCE;
        D3D11_SUBRESOURCE_DATA sd{ px.data(), kN * 8, kN * kN * 8 };
        if (FAILED(g_dev.dev->CreateTexture3D(&td, &sd, &s_tex)) || !s_tex) { Log("tonemap del motor: no se pudo crear la tabla 33^3"); s_tex = nullptr; return; }
        if (FAILED(g_dev.dev->CreateShaderResourceView(s_tex, nullptr, &s_srv))) { s_tex->Release(); s_tex = nullptr; s_srv = nullptr; return; }
    } else g_dev.imm->UpdateSubresource(s_tex, 0, nullptr, px.data(), kN * 8, kN * kN * 8);
    NamedSetSRV("pes_filmlut", s_srv);
    memcpy(s_last, key, sizeof key); s_lastT = now; s_builds++;
    if (!s_logged || s_builds % 50 == 0 || s_builds <= 6) {
        s_logged = true;
        Log("tonemap del motor (fila 620): tabla 33^3 #%d  pendiente %.3f pie %.3f hombro %.3f negros %.3f blancos %.3f  blanco %.0f K tinte %.3f  EV %+.2f  color %.2f  tono conservado %.2f (sombra %.2f)  clima %d | %s (modo %.0f, velocidad de la exposicion %.3f, llamadas %d)",
            s_builds, fp.slope, fp.toe, fp.shoulder, fp.black, fp.white, tempK, tint, ev, sat, soft, oscuro, wth,
            eok ? "valores del estadio leidos del motor" : (s_hookOk ? "todavia sin valores del motor: defaults del exe" : "sin gancho: defaults del exe"), e.mode, e.adapt, s_engCalls.load());
    }
}

}  // namespace fx
