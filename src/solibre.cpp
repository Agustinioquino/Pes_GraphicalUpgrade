// PES21 FX - "Sol libre (experimentar)" v2 (12/11, hilo hefeaf). Ingenieria inversa de PES2021.exe 1.07.02 (sello 62787C6A).
//
// Hasta ahora el sol libre (x101..w101, x102) solo giraba la luz dentro de los shaders de la pasada de luz: las sombras seguian
// al sol real del partido. Con x450 = 1 la DLL mueve el sol DEL MOTOR, asi que el shadow map, la luz y todo lo que lee la
// direccion del LightCB (pasto, fila 111) lo siguen:
//   - PluginShadow::vf7 0x1416c66e0 elige la luz direccional de la sombra (plugin+0x60, o +0x68 si no hay; FUN_141721d70) y
//     PluginShadow::vf8 0x1416c2ad0 arma la camara de sombras con FUN_14169f040(luz) = *(*(luz+0x38)+0x70) (direccion, vec4).
//   - PluginSunlight::vf8 0x1416ee820 (bucle de luces) baja esa misma direccion al cbuffer (DirLight_ToView 0x14171e220).
//   - La atmosfera la escribe con FUN_14169f3c0(luz, dir) (cuenta +0x68 y avisa con vfunc +0x78). Aca se usa la misma funcion.
// Los ganchos son los de soleditor.cpp (hk_shadow despues del original, hk_sun antes), asi que con motor = 0 no hace nada.
// Lo que habia en la luz antes de escribir se guarda como "sol real": si la atmosfera o el Daylight Engine lo cambian, se toma
// de nuevo; al apagar se devuelve. El signo se copia del sol real (la fuente guarda la direccion de viaje: y < 0 de dia).
//
// Filas: 450 = x sombras que siguen al sol libre, y azimut desde el sol del partido, z temperatura (K, 0 = no), w giro (grados/s)
//        451 = x "copiar el sol del partido" (se vuelve a 0 sola)
//        452 = (la escribe la DLL, no va al ini) xyz direccion final en el mundo (hacia el sol), w 1 = la usa el shader, 2 = ya esta
//              en el motor (el shader no gira nada y deja las sombras reales encendidas)
//        453 = (la escribe la DLL) xyz tinte: temperatura (luminancia 1) x color segun la altura x nubes, w 1 = usarlo
//        455 = x color segun la altura del sol, y recorrido del dia (grados de arco/s), z nubes que pasan (0..1)
// (06/12 rsuxni) COLOCAR EL SOL DESDE LA CAMARA LIBRE (solgizmo.cpp): con L mantenido el sol apunta hacia donde mira la camara libre
// (la luz viaja como la mirada); SolLibrePlace deja el pedido y SolLibreFrame lo pasa a los sliders: prende el sol libre (x101) con
// sombras que lo siguen (x450), azimut absoluto (y450 = 0), Azimut / Elevacion = los de la mirada, y corta el recorrido del dia (y455),
// que lo moveria enseguida. El giro (w450) sigue desde la posicion colocada.
// (23/12 tc7k1c, Agustin: "tenes que mejorar el sol libre para que actue ahora si como un sol real al 100%") SOL REAL (x858 = 1). Mover solo la
// direccion de la luz dejaba lo demas en la hora del partido: con el sol a 5 grados el color, la fuerza, el cielo y la luz de ambiente seguian
// siendo de mediodia. Ahora el sol libre entra donde entra el del juego: FUN_14195aac0 (Atmo_Sub1), que Atmo_Update 0x14195a680 llama en cada
// cuadro despues de calcular el sol por la hora (Sky_UpdB) y antes de SunColor 0x14195b380, SunDir 0x14195b820 y el cielo precalculado
// 0x14195ae40 (decompilacion del 09/12, hallazgos/20261209_sol_motor_orden_color_sombras). Ahi se escribe en la atmosfera:
//   +0x130 direccion en la que viaja la luz (el sol esta en -d) y +0x13c / +0x1cc si sube o baja
//   +0x176 / +0x178 / +0x17a hora, minuto y segundo en que el sol de ese estadio y esa fecha tiene la altura pedida
//   +0x3d0 bit 0x20000: rehacer el cielo y la luz de ambiente para esa hora
// y el motor saca solo el color (naranja y debil abajo, blanco y fuerte arriba), el cielo, el ambiente y las sombras. Al apagarlo vuelve la hora real.
#include "core.h"
#include <MinHook.h>
#include <atomic>
#include <mutex>
#include <cmath>
#include <algorithm>

namespace fx {

typedef void (__fastcall* FnSetDir)(void*, const float*);
static const uintptr_t kSetDir = 0x14169f3c0ull;

static std::mutex s_mx;
static bool s_wantOn = false; static float s_want[3] = { 0, 1, 0 };   // mundo, hacia el sol
static bool s_on = false;   // (06/12) x101 prendido (para el icono del sol en la camara libre)
static void* s_light = nullptr; static double s_lightT = -1.0;          // ultima luz de la sombra (hk_shadow)
// (04/12 sg9jj5) FUN_14169f3c0 empieza con movaps xmm0, [rdx]: la direccion TIENE que estar alineada a 16 bytes. El log de Agustin del
// 04/12 03:43 tenia 2510 fallos (excepcion en PES2021.exe+0x169f3c0, RDX = ...9F8) y "SIN luz del motor: solo shader": el sol libre
// nunca movio el sol del motor, solo giraba la luz en los shaders y las sombras quedaban del sol real (luz y sombra no coincidian)
static void* s_realLight = nullptr; alignas(16) static float s_real[4] = {}; static bool s_haveReal = false;
static float s_wrote[4] = {}; static bool s_active = false;
static double s_appliedT = -1.0;
static int s_writes = 0, s_reals = 0, s_fails = 0;
static bool s_placeReq = false; static float s_placeAz = 0, s_placeEl = 45; static bool s_placeLog = false;   // (06/12 rsuxni)
void SolLibrePlace(float azDeg, float elDeg, bool final) {
    std::lock_guard<std::mutex> lk(s_mx); s_placeReq = true; s_placeAz = azDeg; s_placeEl = elDeg; s_placeLog |= final;
}
bool SolLibreWant(float w[3]) {   // direccion final que se pide (mundo, hacia el sol) y si el sol libre esta prendido
    std::lock_guard<std::mutex> lk(s_mx); for (int k = 0; k < 3; k++) w[k] = s_want[k]; return s_on;
}

// ---- sol real: la atmosfera del motor
typedef void (__fastcall* FnAtmo)(char*);
static const uintptr_t kAtmoSub1 = 0x14195aac0ull, kAtmoCall = 0x14195a810ull;
static FnAtmo o_atmo = nullptr; static bool s_atTried = false;
struct SolAtmo { char* a = nullptr; unsigned short real[6] = {}, wrote[6] = {}; float dir[4] = {}, luxC[4] = {}; bool active = false; int skySec = -100000; double skyT = -1.0, seenT = -1.0; };
static SolAtmo s_at[4];
static bool s_atWant = false, s_atRise = true, s_atRiseForce = false; static float s_atW[3] = { 0, 1, 0 };   // con s_mx
static double s_atT = -1.0; static bool s_atHave = false; static float s_atReal[4] = {}; static int s_atSec = -1, s_atSky = 0, s_atModel = -1; static float s_atErr = 0; static unsigned s_atFlags = 0;
static bool AtRead(char* a, unsigned short dt[6], float d[4], float geo[2], int* gmt, unsigned* fl) {   // sin objetos C++
    __try { memcpy(dt, a + 0x170, 12); memcpy(d, a + 0x130, 16); memcpy(geo, a + 0xc0, 8); *gmt = *(int*)(a + 0x1d4); *fl = *(unsigned*)(a + 0x1dc); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
static bool AtWrite(char* a, const unsigned short dt[6], const float d[4], unsigned dirty) {
    __try { memcpy(a + 0x170, dt, 12); memcpy(a + 0x130, d, 16); *(float*)(a + 0x1cc) = d[3]; if (dirty) *(volatile unsigned*)(a + 0x3d0) |= dirty; return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
// declinacion del sol y hora del reloj en que pasa por lo mas alto, para la fecha y el lugar del estadio. El signo y la unidad de GMT y longitud no
// estan confirmados: model prueba las combinaciones y se queda con la que da la altura que calculo el juego para la hora real
void SolAstro(int y, int m, int d, float lon, int gmt, int model, float& decl, float& noon) {
    static const int kDay[12] = { 0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334 };
    const int n = kDay[std::clamp(m, 1, 12) - 1] + std::clamp(d, 1, 31) + ((m > 2 && y % 4 == 0) ? 1 : 0);
    const float B = 6.2831853f * (float)(n - 81) / 364.0f;
    decl = asinf(0.39779f * sinf(6.2831853f * (float)(n - 81) / 365.25f));
    const float eot = 9.87f * sinf(2 * B) - 7.53f * cosf(B) - 1.5f * sinf(B);   // minutos
    float g = (float)gmt; if (fabsf(g) > 14.0f) g /= 60.0f;
    const float sg = (model & 1) ? -1.0f : 1.0f, sl = (model & 2) ? -1.0f : 1.0f;
    noon = 12.0f + sg * g - sl * lon / 15.0f - eot / 60.0f;
}
float SolAlt(float lat, float decl, float noon, float hour) {   // seno de la altura
    const float p = lat * 0.01745329f, H = (hour - noon) * 15.0f * 0.01745329f; return sinf(p) * sinf(decl) + cosf(p) * cosf(decl) * cosf(H);
}
float SolHourFor(float lat, float decl, float noon, float sinAlt, bool rising) {   // hora con esa altura (si no llega nunca, la mas parecida)
    const float p = lat * 0.01745329f, k = cosf(p) * cosf(decl); const float H = acosf(std::clamp(k > 1e-4f ? (sinAlt - sinf(p) * sinf(decl)) / k : 0.0f, -1.0f, 1.0f)) * 57.29578f / 15.0f;
    float h = noon + (rising ? -H : H); h = fmodf(h, 24.0f); return h < 0 ? h + 24.0f : h;
}
static void AtmoStep(char* a) {
    unsigned short dt[6]; float d[4], geo[2]; int gmt = 0; unsigned fl = 0; if (!a || !AtRead(a, dt, d, geo, &gmt, &fl)) return;
    const double now = Now(); std::lock_guard<std::mutex> lk(s_mx);
    SolAtmo* s = nullptr; for (auto& x : s_at) if (x.a == a) s = &x;
    if (!s) { if (!s_atWant) return; s = &s_at[0]; for (auto& x : s_at) if (x.seenT < s->seenT) s = &x; *s = SolAtmo(); s->a = a; }
    s->seenT = now;
    if (!s->active || memcmp(dt, s->wrote, 12) != 0) { memcpy(s->real, dt, 12); if (!s->active || fabsf(d[0] + s_atW[0]) + fabsf(d[1] + s_atW[1]) + fabsf(d[2] + s_atW[2]) > 1e-4f) memcpy(s->dir, d, 16); }   // el juego (o Daylight) puso su hora
    if (!s_atWant) { if (s->active) { AtWrite(a, s->real, s->dir, 0x20001u); s->active = false; s->skySec = -100000; } return; }
    if (s->real[1] < 1 || s->real[1] > 12 || s->real[3] > 23 || !std::isfinite(geo[0]) || !std::isfinite(geo[1]) || fabsf(geo[1]) > 90.0f || fabsf(geo[0]) > 360.0f) return;
    unsigned short fe[3] = { s->real[0], s->real[1], s->real[2] }; SolEstadioGeo(geo, gmt, fe);   // (26/12) con el sol por estadio (903): su lugar y su fecha
    float decl = 0, noon = 12, best = 1e9f; int bm = 0; const float hr = s->real[3] + s->real[4] / 60.0f + s->real[5] / 3600.0f, l = sqrtf(s->dir[0] * s->dir[0] + s->dir[1] * s->dir[1] + s->dir[2] * s->dir[2]);
    if (l < 0.5f) return;
    for (int m = 0; m < 4; m++) { SolAstro(fe[0], fe[1], fe[2], geo[0], gmt, m, decl, noon); const float e = fabsf(asinf(std::clamp(SolAlt(geo[1], decl, noon, hr), -1.0f, 1.0f)) - asinf(std::clamp(-s->dir[1] / l, -1.0f, 1.0f))) * 57.29578f; if (e < best - 0.01f) { best = e; bm = m; } }
    SolAstro(fe[0], fe[1], fe[2], geo[0], gmt, bm, decl, noon); s_atModel = bm; s_atErr = best;
    float rel = fmodf(hr - noon + 36.0f, 24.0f) - 12.0f; const bool rise = s_atRiseForce ? s_atRise : rel < 0.0f;   // manana o tarde: la del partido; en el recorrido del dia, la del recorrido
    const int sec = std::clamp((int)(SolHourFor(geo[1], decl, noon, s_atW[1], rise) * 3600.0f), 0, 86399);
    unsigned short w[6]; memcpy(w, s->real, 12); w[3] = (unsigned short)(sec / 3600); w[4] = (unsigned short)(sec / 60 % 60); w[5] = (unsigned short)(sec % 60);
    const float nd[4] = { -s_atW[0], -s_atW[1], -s_atW[2], rise ? 1.0f : -1.0f };
    unsigned dirty = 0; if (abs(sec - s->skySec) >= 60 && now - s->skyT > 0.2) { dirty = 0x20000u; s->skySec = sec; s->skyT = now; s_atSky++; }   // el cielo, cada minuto de sol y como mucho 5 veces por segundo
    if (!AtWrite(a, w, nd, dirty)) return;
    memcpy(s->wrote, w, 12); s->active = true; s_atT = now; s_atSec = sec; s_atFlags = fl; memcpy(s_atReal, s->dir, 16); s_atHave = true;
}
static void __fastcall hk_atmo(char* a) { AtmoStep(a); o_atmo(a); }
static void AtmoInstall() {   // la primera vez que se pide: si no esta exactamente lo que se espera, no se toca nada
    if (s_atTried) return; s_atTried = true;
    unsigned char c[5] = {}; bool ok = (uintptr_t)GetModuleHandleW(nullptr) == 0x140000000ull;
    __try { if (ok) memcpy(c, (const void*)kAtmoCall, 5); } __except (EXCEPTION_EXECUTE_HANDLER) { ok = false; }
    int rel = 0; memcpy(&rel, c + 1, 4);
    if (!ok || c[0] != 0xE8 || kAtmoCall + 5 + (intptr_t)rel != kAtmoSub1) { Log("sol libre: sol real NO disponible (en 0x14195a810 no esta la llamada esperada: %02X %02X %02X %02X %02X); solo se mueve la direccion", c[0], c[1], c[2], c[3], c[4]); return; }
    if (MH_CreateHook((void*)kAtmoSub1, (void*)&hk_atmo, (void**)&o_atmo) != MH_OK || MH_EnableHook((void*)kAtmoSub1) != MH_OK) { Log("sol libre: sol real NO disponible (no se pudo enganchar 0x14195aac0)"); return; }
    Log("sol libre: sol real listo (color, cielo, ambiente y sombras los calcula el motor)");
}

static bool Readable(const void* p, size_t n) {
    MEMORY_BASIC_INFORMATION mi{};
    if (!p || !VirtualQuery(p, &mi, sizeof mi) || mi.State != MEM_COMMIT || (mi.Protect & (PAGE_NOACCESS | PAGE_GUARD))) return false;
    return (uintptr_t)p + n <= (uintptr_t)mi.BaseAddress + mi.RegionSize;
}

static float* DirOf(void* light) {   // sin objetos C++
    __try {
        if (!Readable((char*)light + 0x38, 8)) return nullptr;
        char* data = *(char* volatile*)((char*)light + 0x38);
        if (!Readable(data + 0x70, 16)) return nullptr;
        return (float*)(data + 0x70);
    } __except (EXCEPTION_EXECUTE_HANDLER) { return nullptr; }
}
static bool CallSet(void* light, const float* d) {   // sin objetos C++
    __try { ((FnSetDir)kSetDir)(light, d); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}

static void Apply(void* light) {
    if (!light) return;
    float* d = DirOf(light); if (!d) return;
    float cur[4] = { d[0], d[1], d[2], d[3] };
    float n = sqrtf(cur[0] * cur[0] + cur[1] * cur[1] + cur[2] * cur[2]);
    if (!(n > 0.5f && n < 1.5f)) return;   // no parece una direccion: no se toca
    std::lock_guard<std::mutex> lk(s_mx);
    bool ours = s_active && light == s_realLight && fabsf(cur[0] - s_wrote[0]) + fabsf(cur[1] - s_wrote[1]) + fabsf(cur[2] - s_wrote[2]) < 1e-4f;
    if (!ours) { for (int k = 0; k < 4; k++) s_real[k] = cur[k]; s_haveReal = true; s_realLight = light; if (s_active) s_reals++; }
    if (s_wantOn) {
        float sg = s_real[1] < -0.05f ? -1.0f : s_real[1] > 0.05f ? 1.0f : (g_cfg.solEditorDirSigno < 0 ? -1.0f : 1.0f);
        alignas(16) float t[4] = { s_want[0] * sg, s_want[1] * sg, s_want[2] * sg, s_real[3] };
        if (fabsf(cur[0] - t[0]) + fabsf(cur[1] - t[1]) + fabsf(cur[2] - t[2]) > 1e-5f) {
            if (CallSet(light, t)) s_writes++; else { s_fails++; return; }
        }
        for (int k = 0; k < 4; k++) s_wrote[k] = t[k];
        s_active = true; s_appliedT = Now();
    } else if (s_active) {
        if (ours && !s_atWant) CallSet(light, s_atHave ? s_atReal : s_real);   // se devuelve el sol real (con el sol real prendido y de noche, lo pone el motor)
        s_active = false;
    }
}

static void* LightOf(void* plugin) {   // sin objetos C++
    __try { void* l = *(void* volatile*)((char*)plugin + 0x60); if (!l) l = *(void* volatile*)((char*)plugin + 0x68); return l; } __except (EXCEPTION_EXECUTE_HANDLER) { return nullptr; }
}
void SolLibreShadow(void* plugin) {   // PluginShadow::vf7, despues del original (ya eligio la luz)
    void* l = LightOf(plugin);
    { std::lock_guard<std::mutex> lk(s_mx); s_light = l; s_lightT = Now(); }
    Apply(l);
}
void SolLibreSun() {   // PluginSunlight::vf8, antes del original (antes de bajar la luz al cbuffer)
    void* l = nullptr;
    { std::lock_guard<std::mutex> lk(s_mx); if (Now() - s_lightT < 0.1) l = s_light; }
    Apply(l);
}

// temperatura -> RGB (aproximacion de Tanner Helland), relativo a 6500 K y con luminancia 1
static void KelvinRgb(float K, float out[3]) {
    auto f = [](float K, float c[3]) {
        float t = K / 100.0f;
        c[0] = t <= 66 ? 255.f : 329.698727f * powf(t - 60, -0.1332047592f);
        c[1] = t <= 66 ? 99.4708025861f * logf(t) - 161.1195681661f : 288.1221695283f * powf(t - 60, -0.0755148492f);
        c[2] = t >= 66 ? 255.f : (t <= 19 ? 0.f : 138.5177312231f * logf(t - 10) - 305.0447927307f);
        for (int i = 0; i < 3; i++) c[i] = std::clamp(c[i], 1.0f, 255.0f) / 255.0f;
    };
    float a[3], b[3]; f(std::clamp(K, 1000.0f, 15000.0f), a); f(6500.0f, b);
    for (int i = 0; i < 3; i++) out[i] = a[i] / b[i];
    float L = 0.2126f * out[0] + 0.7152f * out[1] + 0.0722f * out[2];
    for (int i = 0; i < 3; i++) out[i] /= (std::max)(L, 1e-3f);
}

// (14/11) el sol del partido para el menu visual (tarjeta del sol): la misma cuenta que SolLibreFrame (con el motor movido, lo que
// la DLL guardo antes de escribir; si no, la fila 111). Con g_cfgMutex tomado.
bool SolLibreRealSun(float& azDeg, float& elDeg) {
    float r[3] = {}; bool ok = false, active;
    { std::lock_guard<std::mutex> lk(s_mx); active = s_active;
      if (s_atWant && s_atHave) { for (int k = 0; k < 3; k++) r[k] = -s_atReal[k]; ok = true; }
      else if (active && s_haveReal) { float sg = s_real[1] < 0 ? -1.0f : 1.0f; for (int k = 0; k < 3; k++) r[k] = s_real[k] * sg; ok = true; } }
    if (!ok && !active) { for (int k = 0; k < 3; k++) r[k] = g_cfg.live[111][k]; ok = r[0] * r[0] + r[1] * r[1] + r[2] * r[2] > 0.25f; }
    if (!ok) return false;
    const float n = sqrtf(r[0] * r[0] + r[1] * r[1] + r[2] * r[2]);
    azDeg = atan2f(r[0], r[2]) * 57.29578f; if (azDeg < 0) azDeg += 360.0f;
    elDeg = asinf(std::clamp(r[1] / n, -1.0f, 1.0f)) * 57.29578f;
    return true;
}
// UpdateTimeParams (con g_cfgMutex tomado), cada cuadro
void SolLibreFrame(float (*p)[4], double t) {
    static double lastT = -1.0, logT = 0.0; static float spin = 0.0f;
    double dt = lastT < 0 ? 0.0 : std::clamp(t - lastT, 0.0, 0.25); lastT = t;
    bool on = p[101][0] > 0.5f, eng = on && p[450][0] > 0.5f, rel = p[450][1] > 0.5f;
    // sol real en el mundo (hacia el sol): con el motor movido, lo que la DLL guardo antes de escribir; si no, la fila 111
    float r[3] = {}; bool rOk = false; double appliedT; bool active;
    { std::lock_guard<std::mutex> lk(s_mx); appliedT = s_appliedT; active = s_active;
      if (s_atWant && s_atHave) { for (int k = 0; k < 3; k++) r[k] = -s_atReal[k]; rOk = true; }
      else if (active && s_haveReal) { float sg = s_real[1] < 0 ? -1.0f : 1.0f; for (int k = 0; k < 3; k++) r[k] = s_real[k] * sg; rOk = true; } }
    if (!rOk && !active) { r[0] = p[111][0]; r[1] = p[111][1]; r[2] = p[111][2]; rOk = r[0] * r[0] + r[1] * r[1] + r[2] * r[2] > 0.25f; }
    float azR = 0, elR = 0;
    if (rOk) { float n = sqrtf(r[0] * r[0] + r[1] * r[1] + r[2] * r[2]); azR = atan2f(r[0], r[2]) * 57.29578f; elR = asinf(std::clamp(r[1] / n, -1.0f, 1.0f)) * 57.29578f; if (azR < 0) azR += 360.0f; }
    if (p[451][0] > 0.5f) {   // copiar el sol del partido a los sliders
        p[451][0] = 0.0f;
        if (rOk) { p[101][1] = rel ? 0.0f : azR; p[101][2] = std::clamp(elR, -5.0f, 90.0f); spin = 0.0f; }
        Log("sol libre: copiar el sol del partido %s (azimut %.0f, elevacion %.0f)", rOk ? "ok" : "sin dato", azR, elR);
    }
    {   // (06/12 rsuxni) sol colocado desde la camara libre (L)
        bool req, lg; float az, el; { std::lock_guard<std::mutex> lk(s_mx); req = s_placeReq; lg = s_placeLog; az = s_placeAz; el = s_placeEl; s_placeReq = false; s_placeLog = false; }
        if (req) {
            const bool dayWas = p[455][1] > 1e-4f;
            p[101][0] = 1.0f; p[450][0] = 1.0f; p[450][1] = 0.0f; p[455][1] = 0.0f; spin = 0.0f;
            az = fmodf(az, 360.0f); if (az < 0) az += 360.0f;
            p[101][1] = az; p[101][2] = std::clamp(el, 2.0f, 89.5f);
            on = true; eng = true; rel = false;
            if (lg) Log("sol libre: colocado desde la camara libre (azimut %.0f, elevacion %.0f%s)%s", az, p[101][2], el < 2.0f ? ", la mirada iba hacia arriba: elevacion minima 2" : "",
                        dayWas ? " | recorrido del dia (y455) apagado" : "");
        }
    }
    if (on && fabsf(p[450][3]) > 1e-4f) { spin = fmodf(spin + p[450][3] * (float)dt, 360.0f); }
    float azD = p[101][1] + spin + (rel && rOk ? azR : 0.0f), elD = std::clamp(p[101][2], -10.0f, 90.0f);
    // (12/11 b) y455 recorrido del dia: el sol sale a 90 grados del Azimut, sube hasta la Elevacion (z101) y se pone del otro lado;
    // y455 = grados de arco por segundo (180 = un dia por segundo). Al llegar al horizonte vuelve a salir
    static float dayPh = 0.0f;
    if (on && p[455][1] > 1e-4f) {
        dayPh = fmodf(dayPh + p[455][1] * (float)dt, 180.0f);
        azD += dayPh - 90.0f; elD = (std::max)(elD, 1.0f) * sinf(dayPh * 0.01745329f);
    } else dayPh = 0.0f;
    float az = azD * 0.01745329f, el = elD * 0.01745329f;
    float w[3] = { cosf(el) * sinf(az), sinf(el), cosf(el) * cosf(az) };
    const bool real = eng && p[858][0] > 0.5f; if (real) AtmoInstall();
    double atT; { std::lock_guard<std::mutex> lk(s_mx); s_on = on; for (int k = 0; k < 3; k++) s_want[k] = s_atW[k] = w[k];
        s_atWant = real && o_atmo; s_wantOn = eng && !(s_atWant && w[1] < 0.0f);   // bajo el horizonte la luz es la luna: la direccion la pone el motor
        s_atRiseForce = p[455][1] > 1e-4f; s_atRise = dayPh < 90.0f; atT = s_atT; }
    const bool atmo = real && o_atmo && t - atT < 0.25;
    bool inEng = eng && (t - appliedT < 0.25 || atmo);
    // el sol del mundo para los shaders: el pedido, sin esperar a leerlo de la placa (312 tardaba hasta 15 s; 629 y la altura de la 111 van 1 a 3 cuadros tarde)
    if (atmo && w[1] > 0.0f) { const float alt = elD > 90.0f ? 180.0f - elD : elD; for (int k = 0; k < 3; k++) p[312][k] = p[629][k] = w[k]; p[312][3] = 2.0f; p[629][3] = alt; p[111][3] = alt; }
    p[452][0] = w[0]; p[452][1] = w[1]; p[452][2] = w[2]; p[452][3] = !on ? 0.0f : inEng ? 2.0f : 1.0f;
    float K = p[450][2], c[3] = { 1, 1, 1 }; bool useT = false;
    if (on && K >= 1000.0f) { KelvinRgb(K, c); useT = true; }
    // (12/11 b) x455 color segun la altura: con el sol bajo la luz se pone naranja y mas debil (mas aire en el camino), como al
    // atardecer; desde 25 grados para arriba queda como esta
    if (on && !atmo && p[455][0] > 1e-4f) {   // con el sol real el color por altura ya lo da el motor
        float k = std::clamp(p[455][0], 0.0f, 1.0f) * (1.0f - std::clamp((elD - 2.0f) / 23.0f, 0.0f, 1.0f));
        const float warm[3] = { 1.0f, 0.58f, 0.28f };
        for (int i = 0; i < 3; i++) c[i] *= (1.0f + (warm[i] - 1.0f) * k) * (1.0f - 0.35f * k);
        useT = true;
    }
    // (12/11 b) z455 nubes que pasan: la luz del sol baja de a ratos, suave (suma de ondas lentas, 5 a 40 s), hasta z455
    static double cloudT = 0.0;
    if (on && p[455][2] > 1e-4f) {
        cloudT += dt;
        double u = 0.5 * sin(cloudT * 0.157) + 0.3 * sin(cloudT * 0.41 + 1.7) + 0.2 * sin(cloudT * 1.13 + 4.1);   // -1..1
        float cov = (float)std::clamp((u - 0.1) / 0.5, 0.0, 1.0); cov = cov * cov * (3.0f - 2.0f * cov);
        float dim = 1.0f - std::clamp(p[455][2], 0.0f, 1.0f) * 0.8f * cov;
        for (int i = 0; i < 3; i++) c[i] *= dim;
        useT = true;
    }
    p[453][0] = c[0]; p[453][1] = c[1]; p[453][2] = c[2]; p[453][3] = useT ? 1.0f : 0.0f;
    // (04/12 sg9jj5) el log salia en el primer cuadro con el sol libre prendido, antes de que la DLL alcanzara a escribir en el motor, y
    // decia "SIN luz del motor" aunque despues si se movia (fotos de la prueba por tema del 04/12: las sombras siguen al sol libre).
    // Ahora espera 1 s con la tarjeta prendida
    static double onT = -1.0; if (!eng) onT = -1.0; else if (onT < 0.0) onT = t;
    if (on && t - logT >= 30.0 && (!eng || t - onT >= 1.0)) { logT = t; int wr, re, fa; { std::lock_guard<std::mutex> lk(s_mx); wr = s_writes; re = s_reals; fa = s_fails; }
        Log("sol libre: azimut %.0f elevacion %.0f | sombras %s (%s) | sol real %s az %.0f el %.0f | escrituras %d, la atmosfera lo piso %d, fallos %d",
            az * 57.29578f, el * 57.29578f, eng ? "siguen" : "del sol real", eng ? (inEng ? "motor movido" : "SIN luz del motor: solo shader") : "-",
            rOk ? "ok" : "?", azR, elR, wr, re, fa);
        std::lock_guard<std::mutex> lk(s_mx);
        if (real) Log("sol libre: sol real %s | hora equivalente %02d:%02d:%02d, cielo rehecho %d veces, cuenta %d (error contra el sol del juego %.1f grados), color %s, banderas %08X",
            atmo ? "ANDANDO" : "SIN atmosfera (el motor no llamo)", (std::max)(s_atSec, 0) / 3600, (std::max)(s_atSec, 0) / 60 % 60, (std::max)(s_atSec, 0) % 60, s_atSky, s_atModel, s_atErr,
            (s_atFlags & 0x80u) && !(s_atFlags & 0x40u) ? "de la tabla por hora del estadio" : "por la altura del sol", s_atFlags); }
}

}  // namespace fx
