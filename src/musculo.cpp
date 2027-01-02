// PES21 FX - musculatura v6 (24/10: por jugador). Ingenieria inversa de PES2021.exe 1.07.02 (sello 62787C6A).
// El esqueleto del motor tiene huesos de deformacion por musculo (dsk_deltoid, dsk_pectoralis, dsk_thighmain, ...) y a
// cada uno lo mueve una "restriccion" de su clase (cobra::rd::DeltoidConstraint, PectConstraint, ...; la lista completa
// hueso -> clase sale de la funcion que arma el rig, 0x141a6cd80). Cada cuadro, CharacterConstraint::Update (vtable[3],
// 0x141a6f2b0) copia la transformacion base del hueso respecto de su hueso destino (escala, rotacion, traslacion) y llama a
// vtable[4], el Eval de la clase, que la ajusta a la pose; despues compone destino * salida y la escribe en el hueso. La DLL
// cambia la entrada [4] de esas vtables (sin tocar codigo; solo si coinciden el sello del exe, el COL de cada vtable y la
// funcion original) y, despues del Eval del juego, cambia la salida.
//
// El reposo de cada hueso sale del propio esqueleto (hueso + 0x40 = transformacion de reposo en el espacio del modelo; hueso
// = restriccion + 0x58, destino = + 0x60). v5 (con los reposos reales del log de la v4): los huesos de reposo SI rotan, y en
// brazos y piernas el eje X del hueso va a lo largo del miembro (Y adelante). Entonces:
//  - brazos, antebrazos, muslos, pantorrillas, short y mangas engordan en los ejes Y y Z del hueso (grosor) alrededor del
//    eje del miembro (ancla = un punto del eje, medido en los modelos): el largo no cambia;
//  - el hombro crece igual en los tres ejes alrededor del centro de la articulacion (eso no depende de los ejes del hueso);
//  - los musculos "de superficie" (pecho, dorsales, trapecio, omoplatos, espalda, abdominales, oblicuos, panza, gluteos)
//    ya no se escalan (en ejes girados la escala corria el borde del pectoral contra el brazo y dejaba un pliegue): se
//    corren hacia afuera, a lo largo de su normal; como los pesos del hueso bajan suave hacia los bordes, queda un bulto
//    redondeado, mas grueso en el centro del musculo;
//  - biceps / triceps y cuadriceps / isquiotibiales: ademas de engordar, el miembro se corre hacia el lado que mas crece.
// El lado (izq / der) sale del entero que guarda el constructor en + 0x80, o del destino.
//   164: x on | y hombros | z biceps | w triceps        165: x antebrazos | y pecho | z espalda | w muslos
//   166: x pantorrillas | y la ropa acompana             167: x general | y trapecio | z omoplatos | w dorsales
//   168: x espalda baja | y abdominales | z oblicuos | w panza
//   169: x gluteos | y cuadriceps | z isquiotibiales | w aductores
//   170: x cuello | y pecho alto | z codos y rodillas acompanan
//   171: x rodillas | y cintura | z caderas | w ancho de hombros
// v7 (26/10): mas grupos (filas 260..262; 1 = como el juego). Los de forma corren el musculo sin "General":
//   260: x deltoides frontal | y deltoides posterior | z antebrazo alto (cerca del codo) | w antebrazo bajo (cerca de la muneca)
//   261: x pecho bajo | y dorsales: ancho (V) | z trapecio alto | w gluteo levantado
//   262: x muslo exterior | y gemelos | z (26/10) torso y brazos: 0.5 robusto .. 1 TorsoBody .. 1.5 atletico (variantes de TorsoBody:
//        modelo y texturas en los shaders, pes_variants.hlsli; aca solo el grosor de los brazos, ArmVariant)
//   287 (26/10, selectores de hombros del menu Fisico): x inclinacion (0.7 muy caidos .. 1 .. 1.3 muy rectos) | y tipo (1 normales,
//        2 estrechos, 3 anchos, 4 redondos) | z tamano (0.7 .. 1.3: deltoides, ancho, trapecio y clavicula juntos)
// v6: por jugador. personajes.cpp sabe que jugador es cada esqueleto (restriccion + 0x10); un jugador con valores propios
// (PES21FX\musculatura_jugadores.ini, tarjeta "Musculatura por jugador") usa su juego de factores, el resto los del menu.
#include "core.h"
#include <atomic>
#include <cstring>
#include <cstdio>
#include <algorithm>
#include <string>
#include <mutex>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <map>
#include <vector>
#include <imgui.h>
#include "musculo_ui.h"
#include "piernadin.h"   // (23/12 vcc50i) esfuerzo por pierna como el visor (solo cuentas)

extern std::atomic<unsigned> g_camSeq; extern std::atomic<float> g_camPV[16]; extern std::atomic<double> g_camT;   // config.cpp CamaraFrame (espacio global)
extern std::atomic<float> g_clkCompZ;   // config.cpp (espacio global): z de m_timeParam de SysCB = reloj de la repeticion (pasos de 1.618 por segundo)
namespace fx {

static const unsigned kStamp = 0x62787C6A;

// que sliders mueven a cada hueso (s_fac[mus] se calcula una vez por cuadro)
enum Mus : int {
    M_DELT, M_ARM, M_FORE, M_FORE2, M_ELBOW, M_WRIST, M_SLEEVE,
    M_PECT, M_CLAV, M_UNDERARM, M_RIB, M_LAT, M_SCAP, M_TRAP, M_COLLAR, M_BACK, M_LUMB,
    M_ABS, M_OBL, M_BELLY, M_GLUTE, M_THIGH, M_ADD, M_CALF, M_KNEE, M_HEM, M_PANTS, M_NECK, M_NAPE,
    M_COUNT
};
// lado: 0 central (sin espejo), 1 entero del constructor en + 0x80 (0 = izquierdo = +X), 2 signo de X del destino en
// reposo, 3 puntero a hueso en + 0x80 (el omoplato guarda ahi sk_shoulder) -> signo de su X en reposo
// ancla (ax, ay, az): punto del modelo en reposo (lado izquierdo; X se espeja) que queda quieto al escalar.
// k: cuanto de la variacion del slider va a cada eje DEL HUESO (factor = 1 + k * e). Brazos y piernas: X = largo (0),
// Y y Z = grosor. Iguales en los tres ejes = crece en redondo (no depende de como este girado el hueso).
struct MusCls { const char* name; uintptr_t vt, col, eval; int mus; int side; float ax, ay, az, kx, ky, kz; };
static const MusCls s_cls[] = {
    // hombros y brazos (anclas sobre el eje del brazo, medido en arm.fmdl de TorsoBody v11)
    { "deltoides",       0x142ab2f18ull, 0x142da5818ull, 0x141a58a80ull, M_DELT,     1, 0.180f, 1.440f,  0.026f, 0.8f, 0.8f, 0.35f }, // centro de la tapa del hombro; Z del hueso = hacia arriba (crece poco: si no, escalon con el trapecio)
    { "brazo",           0x142ab2f50ull, 0x142da58b0ull, 0x141a67300ull, M_ARM,      1, 0.300f, 1.335f,  0.025f, 0.0f, 0.5f, 0.25f }, // pesa sobre todo en la union con el torso (v11): poco
    { "brazo piel",      0x142ab2f88ull, 0x142da5948ull, 0x141a68820ull, M_ARM,      1, 0.310f, 1.330f,  0.025f, 0.0f, 1.0f, 0.6f },
    { "brazo piel 2",    0x142ab2fc0ull, 0x142da59e0ull, 0x141a67e60ull, M_ARM,      1, 0.265f, 1.368f,  0.025f, 0.0f, 0.8f, 0.5f },
    { "manga",           0x142ab2ff8ull, 0x142da5a78ull, 0x141a62e20ull, M_SLEEVE,   1, 0.250f, 1.380f,  0.025f, 0.0f, 1.0f, 0.6f },
    { "antebrazo",       0x142ab3158ull, 0x142da5e08ull, 0x141a5a5a0ull, M_FORE,     2, 0.451f, 1.213f,  0.037f, 0.0f, 1.0f, 1.0f },
    { "antebrazo 2",     0x142ab3120ull, 0x142da5d70ull, 0x141a5a260ull, M_FORE2,    1, 0.545f, 1.123f,  0.051f, 0.0f, 1.0f, 1.0f },
    { "codo",            0x142ab30e8ull, 0x142da5cd8ull, 0x141a59560ull, M_ELBOW,    2, 0.400f, 1.258f,  0.030f, 1.0f, 1.0f, 1.0f },
    { "muneca",          0x142ab30b0ull, 0x142da5c40ull, 0x141a694d0ull, M_WRIST,    1, 0.590f, 1.090f,  0.058f, 1.0f, 1.0f, 1.0f },
    // pecho, espalda, abdomen y gluteos: se corren hacia afuera (la direccion y cuanto: UpdateFactors)
    { "pectoral",        0x142ab32a8ull, 0x142da6198ull, 0x141a605c0ull, M_PECT,     1, 0.100f, 1.384f,  0.069f, 0.0f, 0.0f, 0.0f },
    { "pecho alto",      0x142ab3238ull, 0x142da6068ull, 0x141a57e30ull, M_CLAV,     1, 0.100f, 1.485f,  0.050f, 0.0f, 0.0f, 0.0f },
    { "axila",           0x142ab3328ull, 0x142da62c8ull, 0x141a66b80ull, M_UNDERARM, 1, 0.150f, 1.418f,  0.070f, 0.0f, 0.0f, 0.0f },
    { "costado",         0x142ab3270ull, 0x142da6100ull, 0x141a612d0ull, M_RIB,      1, 0.120f, 1.275f,  0.039f, 0.0f, 0.0f, 0.0f },
    { "dorsal",          0x142ab3360ull, 0x142da6360ull, 0x141a66960ull, M_LAT,      1, 0.150f, 1.427f, -0.020f, 0.0f, 0.0f, 0.0f },
    { "omoplato",        0x142ab3398ull, 0x142da63f8ull, 0x141a619d0ull, M_SCAP,     3, 0.110f, 1.443f, -0.020f, 0.0f, 0.0f, 0.0f },
    { "trapecio",        0x142ab3068ull, 0x142da5ba8ull, 0x141a647f0ull, M_TRAP,     1, 0.100f, 1.490f, -0.017f, 0.0f, 0.0f, 0.0f },
    { "base del cuello", 0x142ab3200ull, 0x142da5fd0ull, 0x141a582f0ull, M_COLLAR,   1, 0.060f, 1.510f,  0.020f, 0.0f, 0.0f, 0.0f },
    { "espalda baja",    0x142ab32e0ull, 0x142da6230ull, 0x141a54d70ull, M_BACK,     0, 0.000f, 1.168f, -0.020f, 0.0f, 0.0f, 0.0f },
    { "lumbar",          0x142ab34e0ull, 0x142da6778ull, 0x141a550c0ull, M_LUMB,     1, 0.070f, 1.187f, -0.020f, 0.0f, 0.0f, 0.0f },
    { "abdominal",       0x142ab3470ull, 0x142da6648ull, 0x141a55890ull, M_ABS,      1, 0.070f, 1.151f,  0.130f, 0.0f, 0.0f, 0.0f },
    { "oblicuo",         0x142ab34a8ull, 0x142da66e0ull, 0x141a563c0ull, M_OBL,      1, 0.130f, 1.151f,  0.047f, 0.0f, 0.0f, 0.0f },
    { "panza",           0x142ab3430ull, 0x142da65b0ull, 0x141a57980ull, M_BELLY,    0, 0.000f, 1.178f,  0.140f, 0.0f, 0.0f, 0.0f },
    { "gluteo",          0x142ab3518ull, 0x142da6810ull, 0x141a5c4a0ull, M_GLUTE,    2, 0.080f, 1.010f, -0.020f, 0.0f, 0.0f, 0.0f },
    // piernas (anclas sobre el eje de la pierna, medido en thigh_middle / thigh_short)
    { "muslo",           0x142ab3550ull, 0x142da68a8ull, 0x141a64180ull, M_THIGH,    2, 0.130f, 0.680f,  0.066f, 0.0f, 1.0f, 1.0f },
    { "aductor",         0x142ab3588ull, 0x142da6940ull, 0x141a63d30ull, M_ADD,      1, 0.120f, 0.742f,  0.067f, 0.0f, 0.3f, 0.3f },
    { "pantorrilla",     0x142ab3748ull, 0x142da6e08ull, 0x141a5cf10ull, M_CALF,     2, 0.177f, 0.430f,  0.041f, 0.0f, 0.8f, 0.8f },
    { "rodilla",         0x142ab3780ull, 0x142da6ea0ull, 0x141a5c750ull, M_KNEE,     2, 0.150f, 0.544f,  0.062f, 0.2f, 0.0f, 1.0f },  // X adelante (rotula), Z costado
    { "corva",           0x142ab37b8ull, 0x142da6f38ull, 0x141a5cc80ull, M_KNEE,     2, 0.150f, 0.544f,  0.062f, 0.6f, 0.0f, 1.0f },  // X atras, Z costado
    { "borde del short", 0x142ab35f8ull, 0x142da6a70ull, 0x141a5ad80ull, M_HEM,      1, 0.100f, 0.850f,  0.063f, 0.0f, 1.0f, 1.0f },
    { "short",           0x142ab35c0ull, 0x142da69d8ull, 0x141a5dd30ull, M_PANTS,    1, 0.110f, 1.000f,  0.065f, 0.0f, 1.0f, 1.0f },
    // cuello (scm: ejes del modelo; nuca: X atras, Z costado): engorda alrededor del eje vertical
    { "cuello",          0x142ab31c8ull, 0x142da5f38ull, 0x141a61e40ull, M_NECK,     0, 0.000f, 1.580f,  0.025f, 1.0f, 0.0f, 1.0f },
    { "nuca",            0x142ab3190ull, 0x142da5ea0ull, 0x141a5d3a0ull, M_NAPE,     0, 0.000f, 1.560f,  0.025f, 1.0f, 0.0f, 1.0f },   // (24/10 g) slider propio
};
static const int kN = (int)(sizeof(s_cls) / sizeof(s_cls[0]));
static const float kArmR = 0.044f;     // medio grosor del brazo de adelante hacia atras (m, arm.fmdl)
static const float kThighR = 0.090f;   // idem muslo (thigh_middle.fmdl, a media altura)

typedef void (__fastcall* EvalFn)(void* self, void* a2, float* out);
static EvalFn s_orig[kN] = {};
static std::atomic<unsigned> s_calls[kN];
static std::atomic<unsigned> s_noRest[kN], s_far[kN];
static bool s_tried = false; static int s_ok = 0;

// e = variacion del slider (factor - 1) para los ejes del hueso; t = corrimiento en el espacio del modelo en reposo
// (metros; lado izquierdo, X se espeja en el derecho)
struct Fac { float e, t[3]; };
static Fac s_fac[M_COUNT] = {};
static bool s_on = false;
static std::atomic<bool> s_compare{false};   // (26/10 c) "Ver: como el juego" en el menu Fisico
void MuscleCompare(bool on) { if (s_compare.exchange(on) != on) Log("musculatura: ver %s", on ? "como el juego (sin musculatura)" : "con la musculatura"); }
bool MuscleCompareOn() { return s_compare.load(); }

// ---------------------------------------------------------------- musculos vivos (26/10 b): contraccion y respiracion
// 263: x contraccion con el movimiento (0 = apagado, 1 = normal, hasta 2), y respiracion (idem), z cuanto se agita al correr.
// Contraccion: el biceps se abulta con el codo doblado (y el antebrazo un poco), el deltoides y el trapecio con el brazo
// levantado, los isquiotibiales y la pantorrilla con la rodilla doblada. Se mide con los huesos del esqueleto del juego (los
// destinos de las restricciones: brazo, antebrazo, muslo, pierna y pecho), ahora contra el reposo.
// Respiracion: pecho, costillas, espalda y panza suben y bajan; mas rapido y mas hondo despues de correr (la velocidad del
// personaje sale de su nodo, la misma posicion que usa el tono de piel por jugador).
struct DynState {
    float upX[2][3], upR[2][3], foX[2][3], foR[2][3];   // eje X del brazo y del antebrazo: ahora y en reposo (0 = izq, 1 = der)
    float thX[2][3], thR[2][3], shX[2][3], shR[2][3];   // muslo y pierna
    float chQ[4], chR[4];                                // pecho: cuaternion ahora y en reposo
    volatile unsigned char upOk[2], foOk[2], thOk[2], shOk[2], chOk;
    float breath, ex, phase, pos[3]; bool posOk;         // respiracion (m, con signo), agitacion 0..1, fase, ultima posicion
    // (08/11) momentos de la pierna (LegMoments): velocidad y aceleracion del personaje en el piso, velocidad vertical, rodilla
    // (flexion, velocidad suavizada, maximo reciente para la patada), tension de cada grupo (x cuadriceps, y isquios, z gemelo)
    float spd, acc, vy, kf[2], kv[2], kWind[2], kWindT[2], land, act[2][3]; int mom[2];
    // (08/11 b) momentos del brazo (ArmMoments): codo (flexion, velocidad), brazo afuera (cuanto, velocidad, maximo reciente) y la
    // tension de cada grupo (x biceps, y triceps, z deltoides, w antebrazo)
    float ef[2], ev[2], ar[2], rv[2], rWind[2], rWindT[2], aact[2][4]; int amom[2];
    // (20/12 vcc50i) rebote de la pierna (LegSprings): lugar y giro de muslo / pierna ahora y en reposo (los escribe DynAdd con un numero
    // que avanza en cada medida), y (20/12 b, como el visor) por pierna 12 masas, una por musculo (kMasas): corrimiento de la carne (m,
    // espacio del modelo), su velocidad, el lugar de la masa del cuadro anterior y su velocidad, y la salida (jJ: lo que va al shader)
    float thP[2][3], shP[2][3], thQ[2][4], thRq[2][4], shQ[2][4], shRq[2][4], thRt[2][3], shRt[2][3]; volatile unsigned thSeq[2], shSeq[2];
    unsigned jSeq[2]; float jAcc[2], jX[2][12][3], jV[2][12][3], jP[2][12][3], jPv[2][12][3], jJ[2][12][3], jEm[2], jVy; unsigned char jOk[2];
    // (20/12 c) tension por la POSE, como el visor (animar.py clip()): tobillo y cadera de cada pierna en el modelo, piso (el tobillo mas
    // bajo reciente), velocidad del tobillo suavizada; sirve donde el personaje no se traslada (Editar, festejos en el lugar)
    float pAnk[2][3], pAnkSpd[2], pFloor; unsigned char pAnkOk[2], pFloorOk;
};
static const int kDynFb = 64;   // esqueletos que no se sabe de que personaje son (por puntero)
static DynState s_dyn[kCharSlots + kDynFb];
static float s_dynK[3] = { 0, 0, 0 }; static bool s_dynOn = false, s_ropaOn = false; static float s_sleeveK = 0.6f, s_dynT = 0.0f; static bool s_dynRev = false; static double s_dynAcc = 0.0;
static int DynIndex(int slot, const void* skel) {
    if (slot >= 0 && slot < kCharSlots) return slot;
    const uint32_t h = (uint32_t)((uintptr_t)skel >> 6) * 2654435761u;
    return kCharSlots + (int)(h >> 26);
}

static float Gv(float v) { return v < 0.05f ? 1.0f : std::clamp(v, 0.5f, 2.0f); }   // 0 = sin valor en el ini
// (26/10) variante del torso / brazos: valor del slider z262 (0.5 .. 1.5; 0 = sin valor en el ini) -> t (-1 robusto .. 1 atletico)
static float TvOf(float v) { return v < 0.05f ? 0.0f : std::clamp((v - 1.0f) * 2.0f, -1.0f, 1.0f); }
// suma al corrimiento: direccion (x, y, z) normalizada * metros por unidad de slider * variacion
static void Push(Fac& f, float x, float y, float z, float metros, float e) {
    float n = sqrtf(x * x + y * y + z * z); if (n < 1e-6f || e == 0.0f) return;
    float k = metros * e / n; f.t[0] += x * k; f.t[1] += y * k; f.t[2] += z * k;
}
// P = kPRows float4: 164..171, 162 y 260..262 (los del menu, o los de un jugador); on / ropa / trans / vec = interruptores de todos.
// (24/10 g) 162: x axilas | y costados (serratos) | z lumbares | w base del cuello; 166.z nuca, 166.w codos, 170.w munecas.
// vec ("Unir musculos vecinos", x255): los vecinos acompanan a un musculo (el trapecio, el pecho alto y el omoplato al
// hombro; la axila al pecho; el costado a los dorsales; la base del cuello al cuello y al trapecio; los lumbares a la espalda
// baja). Apagado (por defecto) cada slider mueve solo su musculo.
static void ComputeFactors(const float (*P)[4], bool on, bool ropa, bool trans, bool vec, Fac* f) {
    for (int i = 0; i < M_COUNT; i++) f[i] = Fac{};
    if (!on) return;
    const float* A = P[0]; const float* B = P[1]; const float* C = P[2]; const float* D = P[3];
    const float* E = P[4]; const float* H = P[5]; const float* N = P[6]; const float* Z = P[7]; const float* X = P[8];
    const float* Q = P[9]; const float* R = P[10]; const float* S = P[11];   // (26/10) v7
    const float* T = P[13];   // (26/10) hombros: inclinacion, tipo, tamano (fila 287)
    const float G = Gv(D[0]);
    auto m = [G](float g) { return std::clamp(g * G, 0.4f, 2.5f) - 1.0f; };
    const float esp = Gv(B[2]), mus = Gv(B[3]);
    // (26/10) variante robusto / atletico (z262): el grosor de los brazos va por los huesos (la manga, pesada a dsk_sleeve, acompana);
    // el modelo y las texturas del torso y los brazos los cambian los shaders (pes_variants.hlsli). = ARM_BONES de torso_variants.py
    const float vt = TvOf(S[2]), vr = (std::max)(-vt, 0.0f), va = (std::max)(vt, 0.0f);
    auto AV = [vr, va](float r, float a) { return r * vr + a * va; };
    const float bic = m(Gv(A[2])) + AV(0.05f, 0.04f), tri = m(Gv(A[3])) + AV(0.09f, 0.04f), arm = 0.5f * (bic + tri), armB = kArmR * 0.5f * (bic - tri);
    const float fore = m(Gv(B[0]) * Gv(Q[2])) + AV(0.04f, 0.02f), fore2 = m(Gv(B[0]) * Gv(Q[3])) + AV(0.04f, 0.02f);   // (26/10) antebrazo alto / bajo
    const float quad = m(mus * Gv(H[1])), ham = m(mus * Gv(H[2])), thigh = 0.5f * (quad + ham), thighB = kThighR * 0.5f * (quad - ham);
    const float calf = m(Gv(C[0])), trap = m(esp * Gv(D[1])), neck = m(Gv(N[0]));
    const float pec = m(Gv(B[1])), clav = m(Gv(B[1]) * Gv(N[1])), dor = m(esp * Gv(D[3])), omo = m(esp * Gv(D[2])), baja = m(esp * Gv(E[0]));
    // (26/10) hombros (fila 287): tipo y tamano se suman al ancho y al deltoides; la inclinacion sube / baja la tapa del hombro
    // y baja / sube el trapecio junto al cuello (caidos: la linea cuello - hombro mas empinada; rectos: mas horizontal)
    const float shSl = std::clamp(Gv(T[0]), 0.7f, 1.3f) - 1.0f, shSz = std::clamp(Gv(T[2]), 0.7f, 1.3f) - 1.0f;
    const int shTy = std::clamp((int)lroundf(T[1] < 0.5f ? 1.0f : T[1]), 1, 4);
    const float tyAnch = shTy == 2 ? -0.30f : shTy == 3 ? 0.30f : 0.0f;
    const float tyE = shTy == 2 ? -0.08f : shTy == 3 ? 0.04f : shTy == 4 ? 0.05f : 0.0f, tyRound = shTy == 4 ? 0.20f : 0.0f;
    const float rod = Gv(Z[0]) - 1.0f, cint = Gv(Z[1]) - 1.0f, cad = Gv(Z[2]) - 1.0f, anch = Gv(Z[3]) - 1.0f + tyAnch + 0.5f * shSz;
    f[M_DELT].e = m(Gv(A[1])) + AV(0.03f, 0.04f) + tyE + 0.8f * shSz;      Push(f[M_DELT], 1.0f, 0.12f, 0.0f, 0.060f, anch);   // (26/10 b) 3 -> 6 cm por unidad: casi no se notaba
    if (shSl != 0.0f) {
        Push(f[M_DELT], 0.15f, 1.0f, 0.0f, 0.040f, shSl); Push(f[M_DELT], 1.0f, 0.0f, 0.0f, 0.010f, shSl);   // la tapa sube (rectos) y se abre
        Push(f[M_TRAP], -0.20f, 1.0f, 0.0f, 0.020f, -shSl);   // el trapecio junto al cuello baja (rectos) o sube (caidos)
        Push(f[M_COLLAR], 0.0f, 1.0f, 0.0f, 0.010f, -shSl);
        Push(f[M_CLAV], 0.5f, 1.0f, 0.0f, 0.015f, shSl); Push(f[M_SCAP], 0.0f, 1.0f, 0.0f, 0.012f, shSl);
    }
    if (shSz != 0.0f) {   // tamano: el trapecio y la clavicula acompanan al hombro
        Push(f[M_TRAP], 0.25f, 1.0f, -0.35f, 0.030f, 0.5f * shSz); Push(f[M_CLAV], 0.10f, 0.30f, 1.0f, 0.025f, 0.4f * shSz);
        Push(f[M_SCAP], 0.20f, 0.10f, -1.0f, 0.030f, 0.3f * shSz);
    }
    {   // (26/10) deltoides frontal / posterior: la tapa del hombro crece un poco y se corre hacia adelante / atras
        const float df = Gv(Q[0]) - 1.0f + tyRound, dr = Gv(Q[1]) - 1.0f + tyRound;   // (redondos: las dos partes)
        f[M_DELT].e += 0.70f * (df + dr);   // (26/10 b) el doble (casi no se notaban)
        Push(f[M_DELT], 0.15f, 0.0f, 1.0f, 0.035f, df); Push(f[M_DELT], 0.15f, 0.0f, -1.0f, 0.035f, dr);
    }
    const float delt = f[M_DELT].e;   // con "unir vecinos": el trapecio, el pecho alto y el omoplato acompanan un poco al hombro
    if (vec) { Push(f[M_TRAP], 0.6f, 0.8f, 0.0f, 0.012f, delt); Push(f[M_CLAV], 0.7f, 0.5f, 0.3f, 0.010f, delt); Push(f[M_SCAP], 0.5f, 0.3f, -0.6f, 0.008f, delt); }
    f[M_ARM].e = arm;                                  f[M_ARM].t[2] = armB;
    f[M_FORE].e = fore; f[M_FORE2].e = fore2;
    // (02/11 g) Agustin: "el slider de codo modifica mucha area y no la punta del codo": el hueso dsk_elbow pesa en toda la
    // vuelta del codo. Con los musculos con textura (x305) el slider lo hace el VS de la piel (pes_limbs.hlsli, PesArmBulge: solo
    // la punta, el olecranon); el hueso queda solo con "Codos y rodillas acompanan". Sin x305, como antes.
    const float elbowK = g_cfg.live[305][0] > 0.5f ? 0.0f : (Gv(C[3]) - 1.0f);
    f[M_ELBOW].e = (trans ? 0.4f * 0.5f * (arm + fore) : 0.0f) + elbowK;   // (24/10 g) + codos (166.w; no es musculo: sin "General")
    f[M_WRIST].e = (trans ? 0.3f * fore2 : 0.0f) + (Gv(N[3]) - 1.0f);                 // + munecas (170.w)
    // la ropa solo crece (si se achicara con el musculo, lo que hay debajo y no se achica la atravesaria).
    // (25/10) y255: cuanto del crecimiento del brazo recibe el hueso de la manga. La manga esta mas lejos del eje que la piel
    // (~6 cm contra ~4,4): con 1.1 ganaba 1,5 veces los centimetros del brazo y quedaba inflada; con 0.6 gana lo mismo.
    const float sleeveK = std::clamp(g_cfg.live[255][1], 0.0f, 1.5f);
    if (ropa && arm > 0.0f) { f[M_SLEEVE].e = sleeveK * arm; f[M_SLEEVE].t[2] = sleeveK * armB; }
    Push(f[M_PECT], 0.25f, 0.10f, 1.0f, 0.035f, pec);
    Push(f[M_PECT], 0.10f, -0.50f, 1.0f, 0.022f, Gv(R[0]) - 1.0f);   // (26/10) pecho bajo: la masa abajo y adelante
    Push(f[M_CLAV], 0.10f, 0.30f, 1.0f, 0.025f, clav);  Push(f[M_CLAV], 1.0f, 0.0f, 0.0f, 0.025f, anch);
    Push(f[M_UNDERARM], 0.20f, 0.0f, 1.0f, 0.020f, (vec ? 0.6f * pec : 0.0f) + m(Gv(X[0])));          // axilas
    Push(f[M_RIB], 1.0f, 0.0f, 0.10f, 0.025f, (vec ? 0.6f * dor : 0.0f) + 0.3f * cint + m(Gv(X[1])));  // costados (serratos)
    Push(f[M_LAT], 1.0f, -0.10f, -0.40f, 0.035f, dor);
    Push(f[M_LAT], 1.0f, 0.0f, 0.0f, 0.030f, Gv(R[1]) - 1.0f);        // (26/10) dorsales: ancho (la V, hacia los costados)
    Push(f[M_SCAP], 0.20f, 0.10f, -1.0f, 0.030f, omo);
    Push(f[M_TRAP], 0.25f, 1.0f, -0.35f, 0.030f, trap); Push(f[M_TRAP], 1.0f, 0.0f, 0.0f, 0.025f, anch);
    Push(f[M_TRAP], 0.10f, 1.0f, 0.0f, 0.020f, Gv(R[2]) - 1.0f);      // (26/10) trapecio alto (hacia arriba)
    Push(f[M_COLLAR], 0.30f, 1.0f, 0.0f, 0.015f, (vec ? 0.5f * neck + 0.3f * trap : 0.0f) + m(Gv(X[3])));   // base del cuello
    Push(f[M_BACK], 0.0f, 0.0f, -1.0f, 0.025f, baja);
    Push(f[M_LUMB], 0.40f, 0.0f, -1.0f, 0.025f, (vec ? baja : 0.0f) + m(Gv(X[2]))); Push(f[M_LUMB], 1.0f, 0.0f, 0.0f, 0.020f, cint);   // lumbares
    Push(f[M_ABS], 0.10f, 0.0f, 1.0f, 0.020f, m(Gv(E[1])));
    Push(f[M_OBL], 1.0f, 0.0f, 0.15f, 0.030f, m(Gv(E[2]))); Push(f[M_OBL], 1.0f, 0.0f, 0.10f, 0.030f, cint);
    Push(f[M_BELLY], 0.0f, -0.10f, 1.0f, 0.050f, Gv(E[3]) - 1.0f);   // la panza no es musculo: no la mueve "General"
    Push(f[M_GLUTE], 0.25f, -0.25f, -1.0f, 0.030f, m(Gv(H[0]))); Push(f[M_GLUTE], 1.0f, 0.0f, 0.0f, 0.025f, cad);
    Push(f[M_GLUTE], 0.0f, 1.0f, -0.5f, 0.020f, Gv(R[3]) - 1.0f);     // (26/10) gluteo levantado
    f[M_THIGH].e = thigh;                              f[M_THIGH].t[2] = thighB;
    const float mout = Gv(S[0]) - 1.0f;   // (26/10) muslo exterior (vasto externo): engorda un poco y se corre hacia afuera
    f[M_THIGH].e += 0.25f * mout;                      Push(f[M_THIGH], 1.0f, 0.0f, 0.0f, 0.015f, mout);
    f[M_ADD].e = m(mus * Gv(H[3]));                    Push(f[M_ADD], -1.0f, 0.0f, 0.10f, 0.020f, f[M_ADD].e);
    f[M_CALF].e = calf;                                Push(f[M_CALF], 0.0f, 0.0f, -1.0f, 0.015f, calf);
    const float gem = Gv(S[1]) - 1.0f;    // (26/10) gemelos: la panza de la pantorrilla hacia atras
    f[M_CALF].e += 0.25f * gem;                        Push(f[M_CALF], 0.0f, 0.05f, -1.0f, 0.015f, gem);
    f[M_KNEE].e = rod + (trans ? 0.3f * 0.5f * (thigh + calf) : 0.0f);
    // el short es mas ancho que el muslo: con 0.7 de lo que engorda el muslo ya no lo atraviesa (con 1.1 quedaba acampanado)
    if (ropa && thigh > 0.0f) { f[M_HEM].e = 0.7f * thigh; f[M_HEM].t[2] = 0.8f * thighB; f[M_PANTS].e = 0.5f * thigh; }
    if (ropa && mout > 0.0f) Push(f[M_HEM], 1.0f, 0.0f, 0.0f, 0.012f, mout);
    if (ropa && cad > 0.0f) Push(f[M_PANTS], 1.0f, 0.0f, 0.0f, 0.020f, cad);
    f[M_NECK].e = neck;
    f[M_NAPE].e = m(Gv(N[0]) * Gv(C[2]));   // (24/10 g) nuca: se multiplica con "Cuello" (1 = acompana al cuello)
}

// ---------------------------------------------------------------- por jugador (24/10)
// Un perfil = los sliders de musculatura (164..171) de un jugador; el resto de los jugadores usa los del menu. Los
// interruptores (x164 prendido, y166 la ropa acompana, z170 codos y rodillas) y la definicion (x172, shader) son de todos.
// Cada esqueleto se busca por la restriccion (+ 0x10) en la tabla de personajes.cpp (handle -> id del jugador).
// Archivo: PES21FX\musculatura_jugadores.ini ([id] + claves del menu; lo que falta = 1, como el juego).
static const int kPRows = 14;
struct Profile { std::string name; float v[kPRows][4]; };   // 164..171, (24/10 g) 162 en v[8], (26/10) 260..262 en v[9..11], 172 (definicion) en v[12] y 287 (hombros) en v[13]
static int PRow(int idx) { return idx >= 164 && idx <= 171 ? idx - 164 : idx == 162 ? 8 : idx >= 260 && idx <= 262 ? 9 + (idx - 260) : idx == 172 ? 12 : idx == 287 ? 13 : -1; }
static int PIdx(int row) { return row < 8 ? 164 + row : row == 8 ? 162 : row < 12 ? 260 + (row - 9) : row == 12 ? 172 : 287; }
static std::map<uint32_t, Profile> s_prof;
static std::mutex s_profMx;   // s_prof lo tocan Present (factores, tarjeta, archivo) y el menu Fisico del juego (fisico.cpp)
static bool s_profLoaded = false, s_profDirty = false; static double s_profDirtyT = 0;
static std::string s_profStatus;
static Fac s_slotFac[kCharSlots][M_COUNT];
static std::atomic<unsigned char> s_slotUse[kCharSlots];
static std::atomic<bool> s_anyOwn{false};
static CharInfo s_slotInfo[kCharSlots]; static bool s_slotAlive[kCharSlots] = {}; static unsigned s_slotGen = 0;
static int s_ownOnScreen = 0;
static std::atomic<unsigned> s_skHit{0}, s_skMiss{0};
// los sliders que van por jugador (los de las tarjetas de musculatura menos los interruptores)
static const struct { int idx, comp; } kPlayerParams[] = {
    {164, 1}, {164, 2}, {164, 3}, {165, 0}, {165, 1}, {165, 2}, {165, 3}, {166, 0}, {167, 0}, {167, 1}, {167, 2}, {167, 3},
    {168, 0}, {168, 1}, {168, 2}, {168, 3}, {169, 0}, {169, 1}, {169, 2}, {169, 3}, {170, 0}, {170, 1}, {171, 0}, {171, 1}, {171, 2}, {171, 3},
    {162, 0}, {162, 1}, {162, 2}, {162, 3}, {166, 2}, {166, 3}, {170, 3},   // (24/10 g) detalles
    {260, 0}, {260, 1}, {260, 2}, {260, 3}, {261, 0}, {261, 1}, {261, 2}, {261, 3}, {262, 0}, {262, 1},   // (26/10) v7
    {172, 0},   // (26/10 b) definicion muscular por jugador (el shader la toma de la tabla de jugadores de skintone.cpp)
    {262, 2},   // (26/10) variante del torso y los brazos (robusto / atletico)
    {287, 0}, {287, 1}, {287, 2},   // (26/10) hombros: inclinacion, tipo, tamano
};
static bool IsPlayerParam(int idx, int comp) { for (auto& k : kPlayerParams) if (k.idx == idx && k.comp == comp) return true; return false; }
// rango de cada valor por jugador: la definicion puede ir a 0 (piel lisa); la variante del torso de 0.5 (robusto) a 1.5 (atletico)
static float ClampParam(int idx, int comp, float v) {
    if (idx == 262 && comp == 2) return std::clamp(v, 0.5f, 1.5f);
    if (idx == 287) return comp == 1 ? std::clamp(roundf(v), 1.0f, 4.0f) : std::clamp(v, 0.7f, 1.3f);   // (26/10) hombros
    return std::clamp(v, idx == 172 ? 0.0f : 0.3f, 3.0f);
}
static std::wstring ProfPath() { return g_cfg.baseDir + L"musculatura_jugadores.ini"; }
static void ProfFromGeneral(Profile& p) { for (int r = 0; r < kPRows; r++) for (int c = 0; c < 4; c++) p.v[r][c] = g_cfg.live[PIdx(r)][c]; }
// los parametros generales en el orden de los perfiles (P de ComputeFactors)
static void GeneralRows(float (*L)[4]) { for (int r = 0; r < kPRows; r++) memcpy(L[r], g_cfg.live[PIdx(r)], sizeof(float) * 4); }
static void ProfDirty() { s_profDirty = true; s_profDirtyT = Now(); }
static std::string TrimS(const std::string& x) {
    size_t a = x.find_first_not_of(" \t\r\n"), b = x.find_last_not_of(" \t\r\n");
    return a == std::string::npos ? std::string() : x.substr(a, b - a + 1);
}
static void LoadUserPresets();   // (26/10 b) tipos de cuerpo propios (mas abajo)
static void LoadProfiles() {
    s_prof.clear(); s_profLoaded = true;
    LoadUserPresets();
    std::ifstream f(ProfPath(), std::ios::binary);
    if (!f) return;
    std::string l; Profile* cur = nullptr;
    while (std::getline(f, l)) {
        l = TrimS(l);
        if (l.empty() || l[0] == ';') continue;
        if (l[0] == '[') {
            size_t e = l.find(']'); std::string id = TrimS(l.substr(1, e == std::string::npos ? std::string::npos : e - 1));
            char* end = nullptr; unsigned long v = strtoul(id.c_str(), &end, 10);
            cur = nullptr;
            if (!id.empty() && end && *end == 0 && v) {
                Profile p; for (auto& row : p.v) for (auto& x : row) x = 1.0f;
                cur = &(s_prof[(uint32_t)v] = p);
            }
            continue;
        }
        if (!cur) continue;
        size_t eq = l.find('='); if (eq == std::string::npos) continue;
        std::string k = TrimS(l.substr(0, eq)), val = TrimS(l.substr(eq + 1));
        if (k == "nombre") { cur->name = val; continue; }
        const char* comps = "xyzw"; const char* pc = k.empty() ? nullptr : strchr(comps, tolower((unsigned char)k[0]));
        if (!pc || k.size() < 2) continue;
        int idx = atoi(k.c_str() + 1), comp = (int)(pc - comps);
        if (PRow(idx) >= 0 && IsPlayerParam(idx, comp)) cur->v[PRow(idx)][comp] = ClampParam(idx, comp, (float)atof(val.c_str()));
    }
    Log("musculatura por jugador: %d jugadores con valores propios en musculatura_jugadores.ini", (int)s_prof.size());
}
static bool SaveProfiles() {
    std::ofstream f(ProfPath(), std::ios::binary | std::ios::trunc);
    if (!f) { s_profStatus = "No se pudo escribir musculatura_jugadores.ini"; return false; }
    f << "; PES21 FX - musculatura por jugador. Lo escribe el menu (Cuerpo > Musculatura por jugador).\r\n"
         "; [id] = id del jugador en el juego (en los que tienen cara real es el de la carpeta face\\real\\<id>).\r\n"
         "; Las claves son las de las tarjetas de musculatura (y164 = hombros, z164 = biceps, ...): 1 = como el juego; lo que\r\n"
         "; falta tambien vale 1 (x172 = definicion muscular propia). Los interruptores (x164, y166, z170) son los de PES21FX.ini.\r\n";
    for (auto& kv : s_prof) {
        f << "\r\n[" << kv.first << "]\r\n";
        if (!kv.second.name.empty()) f << "nombre = " << kv.second.name << "\r\n";
        for (auto& k : kPlayerParams) {
            char b[48]; snprintf(b, sizeof b, "%c%d = %g\r\n", "xyzw"[k.comp], k.idx, kv.second.v[PRow(k.idx)][k.comp]);
            f << b;
        }
    }
    s_profStatus = "Guardado en musculatura_jugadores.ini (" + std::to_string(s_prof.size()) + " jugadores)";
    return true;
}

// valor de un slider para un jugador: el suyo, o el general si no tiene valores propios (lo usa el menu Fisico del juego)
float MuscleProfileGet(uint32_t id, int idx, int comp) {
    if (PRow(idx) < 0 || comp < 0 || comp > 3) return 1.0f;
    std::lock_guard<std::mutex> lk(s_profMx);
    if (!s_profLoaded) LoadProfiles();
    auto it = id ? s_prof.find(id) : s_prof.end();
    return it != s_prof.end() ? it->second.v[PRow(idx)][comp] : g_cfg.live[idx][comp];
}
// cambia un valor del jugador (si no tenia valores propios, arrancan iguales a los generales); se guarda solo
void MuscleProfileSet(uint32_t id, const char* name, int idx, int comp, float v) {
    if (!id || PRow(idx) < 0 || comp < 0 || comp > 3) return;
    std::lock_guard<std::mutex> lk(s_profMx);
    if (!s_profLoaded) LoadProfiles();
    auto it = s_prof.find(id);
    if (it == s_prof.end()) { Profile p; ProfFromGeneral(p); if (name) p.name = name; it = s_prof.emplace(id, p).first; }
    else if (name && *name && it->second.name != name) it->second.name = name;
    it->second.v[PRow(idx)][comp] = ClampParam(idx, comp, v);   // la definicion puede ir a 0 (piel lisa); la variante 0.5 .. 1.5
    ProfDirty();
}

// ---------------------------------------------------------------- tipos de cuerpo (26/10)
// Un tipo de cuerpo pone todos los sliders de musculatura de un jugador (o los generales) en 1 = como el juego y despues
// los que nombra. "General" multiplica a los musculos, asi que los tipos casi solo usan "General" y algunos de forma.
// (26/10 b) tambien la definicion (x172) y los tipos propios: "Guardar como tipo de cuerpo" (tarjeta por jugador) los
// escribe en PES21FX\musculatura_tipos.ini y aparecen despues de los del mod en todas las listas (tambien en el juego).
struct PresetVal { int idx, comp; float v; };
struct MusPreset { const char* name; const char* desc; PresetVal v[16]; };
static const MusPreset kPresets[] = {
    { "Como el juego", "Todo en 1: el cuerpo que hizo Konami.", {} },
    { "Delgado", "Menos musculo y menos cintura.",
      { {167, 0, 0.90f}, {168, 3, 0.95f}, {171, 1, 0.96f}, {170, 0, 0.95f}, {171, 3, 0.97f}, {262, 2, 1.10f} } },
    { "Atl\xC3\xA9tico", "Un poco mas de musculo, abdomen marcado, cintura fina y musculos definidos.",
      { {167, 0, 1.06f}, {164, 1, 1.04f}, {165, 1, 1.04f}, {168, 1, 1.06f}, {171, 1, 0.97f}, {168, 3, 0.92f}, {261, 1, 1.04f}, {262, 1, 1.03f}, {172, 0, 1.25f}, {262, 2, 1.35f} } },
    { "Fuerte", "Mas musculo en todo el cuerpo, cuello y trapecio de luchador.",
      { {167, 0, 1.12f}, {167, 1, 1.06f}, {170, 0, 1.06f}, {171, 1, 1.03f}, {165, 3, 1.04f}, {171, 3, 1.03f}, {172, 0, 1.10f}, {262, 2, 0.90f} } },
    { "Corpulento", "Pesado: tronco y cintura anchos, poca definicion.",
      { {167, 0, 1.10f}, {168, 3, 1.15f}, {171, 1, 1.08f}, {171, 2, 1.06f}, {170, 0, 1.08f}, {168, 1, 0.97f}, {172, 0, 0.75f}, {262, 2, 0.55f} } },
    { "Culturista", "Mucho musculo: hombros redondos, espalda en V, trapecio alto, cintura fina y muy definido.",
      { {167, 0, 1.22f}, {164, 1, 1.06f}, {260, 0, 1.06f}, {260, 1, 1.06f}, {167, 1, 1.12f}, {261, 2, 1.08f}, {261, 1, 1.12f}, {261, 0, 1.06f},
        {171, 1, 0.97f}, {168, 3, 0.90f}, {262, 1, 1.06f}, {262, 0, 1.06f}, {171, 3, 1.05f}, {172, 0, 1.50f}, {262, 2, 1.50f} } },
};
static const int kNB = (int)(sizeof kPresets / sizeof kPresets[0]);   // tipos del mod
static const int kUserMax = 16;
struct UserPreset { char name[48]; float v[kPRows][4]; };
static UserPreset s_user[kUserMax]; static std::atomic<int> s_nUser{0}; static bool s_userLoaded = false;
static std::wstring UserPath() { return g_cfg.baseDir + L"musculatura_tipos.ini"; }
static void LoadUserPresets() {   // con s_profMx tomado
    s_userLoaded = true; int n = 0;
    std::ifstream f(UserPath(), std::ios::binary);
    if (f) {
        std::string l; UserPreset* cur = nullptr;
        while (std::getline(f, l)) {
            l = TrimS(l);
            if (l.empty() || l[0] == ';') continue;
            if (l[0] == '[') {
                size_t e = l.find(']'); std::string nm = TrimS(l.substr(1, e == std::string::npos ? std::string::npos : e - 1));
                cur = nullptr;
                if (!nm.empty() && n < kUserMax) {
                    cur = &s_user[n++]; snprintf(cur->name, sizeof cur->name, "%s", nm.c_str());
                    for (auto& row : cur->v) for (auto& x : row) x = 1.0f;
                }
                continue;
            }
            if (!cur) continue;
            size_t eq = l.find('='); if (eq == std::string::npos) continue;
            std::string k = TrimS(l.substr(0, eq)), val = TrimS(l.substr(eq + 1));
            const char* comps = "xyzw"; const char* pc = k.empty() ? nullptr : strchr(comps, tolower((unsigned char)k[0]));
            if (!pc || k.size() < 2) continue;
            int idx = atoi(k.c_str() + 1), comp = (int)(pc - comps);
            if (PRow(idx) >= 0 && IsPlayerParam(idx, comp)) cur->v[PRow(idx)][comp] = ClampParam(idx, comp, (float)atof(val.c_str()));
        }
    }
    s_nUser = n;
}
static bool SaveUserPresets() {   // con s_profMx tomado
    std::ofstream f(UserPath(), std::ios::binary | std::ios::trunc);
    if (!f) return false;
    f << "; PES21 FX - tipos de cuerpo propios (los escribe el menu: Musculatura por jugador > Guardar como tipo de cuerpo).\r\n"
         "; [nombre] + las claves de la musculatura (como en musculatura_jugadores.ini): 1 = como el juego.\r\n";
    for (int i = 0; i < s_nUser.load(); i++) {
        f << "\r\n[" << s_user[i].name << "]\r\n";
        for (auto& k : kPlayerParams) { char b[48]; snprintf(b, sizeof b, "%c%d = %g\r\n", "xyzw"[k.comp], k.idx, s_user[i].v[PRow(k.idx)][k.comp]); f << b; }
    }
    return true;
}
int MusclePresetCount() { return kNB + s_nUser.load(); }
const char* MusclePresetName(int k) { return k >= 0 && k < kNB ? kPresets[k].name : k >= kNB && k < kNB + s_nUser.load() ? s_user[k - kNB].name : ""; }
const char* MusclePresetDesc(int k) { return k >= 0 && k < kNB ? kPresets[k].desc : "Tipo de cuerpo propio (PES21FX\\musculatura_tipos.ini)."; }
static float PresetValue(int k, int idx, int comp) {
    if (k >= kNB) { const int u = k - kNB; return u < s_nUser.load() && PRow(idx) >= 0 ? s_user[u].v[PRow(idx)][comp] : 1.0f; }
    for (const PresetVal& pv : kPresets[k].v) if (pv.idx == idx && pv.comp == comp && pv.v > 0.0f) return pv.v;
    return 1.0f;
}
static void PresetToProfile(Profile& p, int k) {   // con s_profMx tomado
    for (auto& pp : kPlayerParams) p.v[PRow(pp.idx)][pp.comp] = PresetValue(k, pp.idx, pp.comp);
    ProfDirty();
}
static int PresetOfProfile(const Profile& p) {   // con s_profMx tomado
    for (int k = 0; k < MusclePresetCount(); k++) {
        bool ok = true;
        for (auto& pp : kPlayerParams) if (fabsf(p.v[PRow(pp.idx)][pp.comp] - PresetValue(k, pp.idx, pp.comp)) > 0.004f) { ok = false; break; }
        if (ok) return k;
    }
    return -1;
}
// combo "Tipo de cuerpo" del menu (ImGui): devuelve el elegido o -1
static int PresetCombo(const char* label, int cur) {
    int pick = -1;
    if (ImGui::BeginCombo(label, cur >= 0 ? MusclePresetName(cur) : cur == -1 ? "A mano" : "Elegir...")) {
        for (int k = 0; k < MusclePresetCount(); k++) {
            if (k == kNB) ImGui::Separator();
            if (ImGui::Selectable(MusclePresetName(k), k == cur)) pick = k;
            if (ImGui::IsItemHovered()) ImGui::SetTooltip("%s", MusclePresetDesc(k));
        }
        ImGui::EndCombo();
    }
    return pick;
}
// id 0 = los generales (el que llama tiene g_cfgMutex); si no, el perfil del jugador (se crea si hace falta)
void MusclePresetApply(uint32_t id, const char* name, int k) {
    if (k < 0 || k >= MusclePresetCount()) return;
    if (!id) { for (auto& pp : kPlayerParams) g_cfg.live[pp.idx][pp.comp] = PresetValue(k, pp.idx, pp.comp); return; }
    std::lock_guard<std::mutex> lk(s_profMx);
    if (!s_profLoaded) LoadProfiles();
    Profile& p = s_prof[id];
    if (name && *name) p.name = name;
    PresetToProfile(p, k);
    Log("musculatura: tipo de cuerpo \"%s\" para %s", MusclePresetName(k), name && *name ? name : "jugador");
}
// que tipo de cuerpo coincide con los valores actuales (-1 = ninguno: valores a mano)
int MusclePresetMatch(uint32_t id) {
    for (int k = 0; k < MusclePresetCount(); k++) {
        bool ok = true;
        for (auto& pp : kPlayerParams) if (fabsf(MuscleProfileGet(id, pp.idx, pp.comp) - PresetValue(k, pp.idx, pp.comp)) > 0.004f) { ok = false; break; }
        if (ok) return k;
    }
    return -1;
}
// (26/10 b) guarda los valores de un perfil como tipo de cuerpo propio (mismo nombre = se reemplaza); con s_profMx tomado
static std::string SaveAsPreset(const float (*v)[4], const char* nameIn) {
    std::string nm = TrimS(nameIn ? nameIn : "");
    for (auto& ch : nm) if (ch == '[' || ch == ']' || ch == '\r' || ch == '\n') ch = ' ';
    if (nm.empty()) return "Ponele un nombre al tipo de cuerpo";
    for (int k = 0; k < kNB; k++) if (nm == kPresets[k].name) return "Ese nombre es de un tipo del mod: elegi otro";
    int u = -1;
    for (int i = 0; i < s_nUser.load(); i++) if (nm == s_user[i].name) u = i;
    if (u < 0) { if (s_nUser.load() >= kUserMax) return "Ya hay 16 tipos propios: borra alguno"; u = s_nUser.load(); }
    snprintf(s_user[u].name, sizeof s_user[u].name, "%s", nm.c_str());
    memcpy(s_user[u].v, v, sizeof s_user[u].v);
    if (u == s_nUser.load()) s_nUser = u + 1;
    return SaveUserPresets() ? "Tipo de cuerpo \"" + nm + "\" guardado en musculatura_tipos.ini" : "No se pudo escribir musculatura_tipos.ini";
}
static void DeleteUserPreset(int u) {   // con s_profMx tomado
    const int n = s_nUser.load();
    if (u < 0 || u >= n) return;
    for (int i = u; i + 1 < n; i++) s_user[i] = s_user[i + 1];
    s_nUser = n - 1;
    SaveUserPresets();
}
// (26/10 b) definicion muscular propia de un jugador (0 = usa la general); la usa skintone.cpp para la tabla del shader
float MuscleDefinitionFor(uint32_t id) {
    if (!id) return 0.0f;
    std::lock_guard<std::mutex> lk(s_profMx);
    if (!s_profLoaded) LoadProfiles();
    auto it = s_prof.find(id);
    if (it == s_prof.end()) return 0.0f;
    const float v = it->second.v[12][0], gen = g_cfg.live[172][0] > 0.01f ? g_cfg.live[172][0] : 1.0f;
    return fabsf(v - gen) > 0.005f ? std::clamp(v, 0.05f, 3.0f) : 0.0f;
}

// (26/10 e) el valor que va a los shaders sigue al elegido en ~0.15 s: un cambio de complexion, "Ver como el juego" o un salto de la
// barra "Tipo de cuerpo" se ve como un cambio suave del cuerpo y no como un salto. Por jugador (id; 0 = el general); una entrada
// que no se uso en 0.5 s arranca en el valor (un jugador que entra a la cancha no "crece")
struct TvEase { uint32_t id; float v; double t; };
static TvEase s_tvEase[64]; static std::mutex s_tvMx;
static float EaseTv(uint32_t id, float target) {
    const double now = Now();
    std::lock_guard<std::mutex> lk(s_tvMx);
    TvEase* e = nullptr; TvEase* old = &s_tvEase[0];
    for (TvEase& x : s_tvEase) {
        if (x.t > 0.0 && x.id == id) { e = &x; break; }
        if (x.t < old->t) old = &x;
    }
    if (!e || now - e->t > 0.5) { if (!e) e = old; e->id = id; e->v = target; e->t = now; return target; }
    const float dt = (float)(now - e->t); e->t = now;
    e->v += (target - e->v) * (1.0f - expf(-dt / 0.12f));
    if (fabsf(target - e->v) < 0.002f) e->v = target;
    return e->v;
}
// (26/10) variante robusto / atletico de un jugador para los shaders (skintone.cpp la pone en la tabla de jugadores: filas 264..284):
// t = -1 robusto .. 1 atletico, el propio o el general; own = distinto del general. 0 con la musculatura apagada o "Ver como el juego".
float MuscleVariantT(uint32_t id, bool* own) {
    if (own) *own = false;
    const bool on = g_cfg.live[164][0] >= 0.5f && !s_compare.load();
    const float gen = on ? TvOf(g_cfg.live[262][2]) : 0.0f;
    if (!id) return EaseTv(0, gen);
    float t = gen;
    if (on) {
        std::lock_guard<std::mutex> lk(s_profMx);
        if (!s_profLoaded) LoadProfiles();
        auto it = s_prof.find(id);
        if (it != s_prof.end()) t = TvOf(it->second.v[11][2]);
    }
    if (own) *own = fabsf(t - gen) > 0.004f;
    const float te = EaseTv(id, t);
    if (own && fabsf(te - gen) > 0.004f) *own = true;   // mientras vuelve al general sigue en la tabla
    return te;
}

struct MzOwn { float pos[3]; const Fac* fac; float tv; };   // (26/10) personaje con valores propios (fac, tv = variante) o tapon (nullptr = general)
static const int kMzEnt = 32, kMzSets = 9;   // tienen que coincidir con pesMusPick (cloth_sim.hlsl)
static void MuscleClothPresent(const Fac* fac, bool on, const MzOwn* own, int nOwn, float useTv);
static void EffortPresent();   // (02/11) venas por esfuerzo (mas abajo)   // (25/10) tabla para la fisica de la ropa (mas abajo)
static float s_slotTv[kCharSlots] = {};   // (26/10) variante de los personajes con valores propios (para la ropa)
// (26/10 b) respiracion por personaje (en Present): agitacion por la velocidad del nodo, fase y amplitud
// (20/12 tc7k1c, Agustin: "hay muchos problemas de las piernas crea una vista de debug especifica para el modo editar") reloj que usaron los
// musculos en el ultimo cuadro (para la prueba Debug de piernas): 0 reloj real (sin reloj del juego), 1 partido, 2 repeticion (esqueleto movido),
// 3 cuadro a mano, 4 quieto (x del reloj quieta y esqueleto sin moverse: todo congelado), 5 repeticion para atras
static int s_clkMode = -1; static float s_clkDt = 0.0f, s_clkZRate = 1.0f, s_pdDt = 0.0f, s_pdFr = 1.0f;   // s_pdDt = el mismo tiempo con tope 0.25 s (LegDin); s_pdFr = freno medio del rebote
float MuscleClkRate() { return s_clkMode == 5 ? -s_clkZRate : s_clkMode == 2 ? s_clkZRate : 1.0f; }   // (22/12 q6o44g) ritmo de la repeticion con signo, para el pelo (hairsim.cpp)
static void LegMoments(float dt);   // (08/11) apoyo / empuje / frenada / patada / salto / caida por pierna (mas abajo)
static void LegSprings(float dt);   // (20/12) rebote de la pierna (mas abajo)
static void LegDin(float dt);       // (23/12 vcc50i) esfuerzo por pierna como el visor, solo jugadores en pantalla (mas abajo)
static void UpdateDynamics() {
    const double t = Now();
    static double tPrev = 0; float dt = tPrev > 0 ? (float)std::clamp(t - tPrev, 0.0, 0.1) : 0.0f; const float dtL = tPrev > 0 ? (float)std::clamp(t - tPrev, 0.0, 0.25) : 0.0f; tPrev = t; s_pdDt = dtL;
    // (14/11 0kygek, Agustin: "las deformaciones de musculo al estar muy cerca a veces se rompen o vibran") en partido manda el reloj del
    // juego, como los gestos (exprbones.cpp AnimT) y las arrugas (expr.cpp WrClock): con el reloj real, en la repeticion lenta o en pausa
    // la velocidad salia de posiciones que avanzan a saltos (cuadro igual / cuadro que salta) y la contraccion y la respiracion latian
    { static double gPrev = -1.0; const double g = (double)g_cfg.live[157][0];
      double dG = gPrev < 0.0 ? 0.0 : g - gPrev; if (dG < -50000.0) dG += 100000.0; gPrev = g;
      // (20/12, Agustin: "problema con la deformacion de la pierna y la tension ... la pausa el volver atras avanzar lentamente, el gameclock")
      // MEDIDO en el log 20/12 05:11-05:14: en la repeticion la x del reloj del juego (157) queda QUIETA todo el tiempo (13.926) y la z de
      // m_timeParam es la que sigue a la linea de tiempo (24.3 -> 6.5 al volver atras, en pasos de 1.618 por segundo). Con la x quieta el
      // rebote, la tension y las venas quedaban congeladas en la repeticion, y en las tomas sin cancha a la vista (93.w = 0) pasaban al reloj
      // real (se movian con la imagen en pausa): por eso "desde ciertas vistas se cargan y descargan". Ahora, con el reloj reconocido:
      // x avanza = partido (dt del juego); x quieta = repeticion o pausa: el tiempo corre SOLO si el esqueleto se movio en este cuadro, al
      // ritmo de la repeticion medido con la z (camara lenta = lento); z para atras = volviendo: sin golpes del resorte (s_dynRev)
      s_dynRev = false;
      if (g_cfg.live[157][3] >= 0.5f) {
        static double zLast = -1e9, zT = 0.0; static float zRate = 1.0f; static int zDir = 1;
        const double z = (double)g_clkCompZ.load(std::memory_order_relaxed);
        if (zLast < -1e8) { zLast = z; zT = t; }
        if (fabs(z - zLast) > 0.5) { const double el = t - zT, secs = fabs(z - zLast) / 1.618034;
            if (el > 0.05 && el < 10.0 && secs < 4.0) zRate += ((float)std::clamp(secs / el, 0.05, 2.0) - zRate) * 0.5f;
            zDir = z > zLast ? 1 : -1; zLast = z; zT = t; }
        if (dG > 1e-5) { dt = (float)std::clamp(dG, 0.0, 0.1); s_pdDt = (float)std::clamp(dG, 0.0, 0.25); s_clkMode = 1; }   // partido corriendo
        else {
            bool moved = false;
            static float lastTh[kCharSlots][3];
            for (int i = 0; i < kCharSlots; i++) { const DynState& d = s_dyn[i]; if (!s_slotAlive[i]) continue;
                for (int c = 0; c < 3; c++) { if (fabsf(d.thP[0][c] - lastTh[i][c]) > 1e-5f) moved = true; lastTh[i][c] = d.thP[0][c]; } }
            // la z cambia una vez por segundo de repeticion: si hace mas de 1.5 "segundos de repeticion" que no cambia y el esqueleto se movio,
            // es pausa con avance cuadro a cuadro (o la linea de tiempo movida a mano): un cuadro de repeticion (1/30 s) por cuadro movido y, como
            // el visor (index.html rebote: "pausa, cuadro a mano o vuelta del clip"), la posicion nueva se toma sin aceleracion
            const bool manual = moved && (t - zT) > (std::max)(1.5, 1.5 / (double)zRate);
            dt = !moved ? 0.0f : manual ? (1.0f / 30.0f) : (float)std::clamp(dt * zRate, 0.0f, 0.1f);
            s_pdDt = !moved ? 0.0f : manual ? dt : (float)std::clamp(dtL * zRate, 0.0f, 0.25f);
            s_dynRev = moved && (zDir < 0 || manual);
            s_clkMode = !moved ? 4 : manual ? 3 : zDir < 0 ? 5 : 2; s_clkZRate = zRate;
        }
      } else s_clkMode = 0; }
    s_clkDt = dt;
    s_dynAcc += dt; if (s_dynAcc > 3600.0) s_dynAcc -= 3600.0;
    s_dynT = (float)s_dynAcc;   // (20/12) la respiracion con el mismo tiempo (antes reloj real: respiraba sobre la imagen en pausa)
    const float kb = s_dynK[1], kag = std::clamp(g_cfg.live[263][2], 0.0f, 2.0f);
    for (int i = 0; i < kCharSlots; i++) {
        DynState& d = s_dyn[i];
        float pos[3];
        const bool ok = s_slotAlive[i] && s_slotInfo[i].node && CharNodeWorldPos(s_slotInfo[i].node, pos);
        float target = 0.0f;
        if (ok && d.posOk && dt > 0.0f) {
            const float dx = pos[0] - d.pos[0], dz = pos[2] - d.pos[2], v = sqrtf(dx * dx + dz * dz) / dt;
            if (v < 15.0f) {   // mas de 15 m/s: corte o teletransporte
                target = std::clamp(kag * (v - 1.5f) / 6.0f, 0.0f, 1.0f);
                // (08/11) para los momentos de la pierna: velocidad (suavizada 0.1 s), aceleracion (0.15 s) y velocidad vertical
                const float sp0 = d.spd; d.spd += (v - d.spd) * (1.0f - expf(-dt / 0.10f));
                d.acc += (std::clamp((d.spd - sp0) / dt, -20.0f, 20.0f) - d.acc) * (1.0f - expf(-dt / 0.15f));
                d.vy += (std::clamp((pos[1] - d.pos[1]) / dt, -10.0f, 10.0f) - d.vy) * (1.0f - expf(-dt / 0.08f));
            }
        } else if (!ok) { d.spd = d.acc = d.vy = 0.0f; }
        d.posOk = ok; if (ok) memcpy(d.pos, pos, sizeof pos);
        if (!ok) target = 0.0f;
        const float tau = target > d.ex ? 3.0f : 14.0f;   // se agita rapido y se calma despacio
        if (dt > 0.0f) d.ex += (target - d.ex) * (1.0f - expf(-dt / tau));
        if (d.phase == 0.0f) d.phase = 1.3f * (float)i;
        d.phase = fmodf(d.phase + 6.2831853f * (0.22f + 0.50f * d.ex) * dt, 6.2831853f);   // 13 a 43 respiraciones por minuto
        d.breath = kb * (0.0025f + 0.0045f * d.ex) * sinf(d.phase);
    }
    LegMoments(dt);
    LegSprings(dt);
    LegDin(dt);
    for (int i = 0; i < kDynFb; i++) {   // sin personaje conocido: respiracion tranquila
        DynState& d = s_dyn[kCharSlots + i];
        d.ex = 0.0f; d.breath = kb * 0.0025f * sinf(6.2831853f * 0.22f * s_dynT + 1.7f * (float)i);
    }
}
static void UpdateFactors() {
    float L[kPRows][4]; GeneralRows(L);   // 164..171, 162 y (26/10) 260..262
    const bool on = L[0][0] > 0.5f && !s_compare.load(), ropa = g_cfg.live[166][1] > 0.5f, trans = g_cfg.live[170][2] > 0.5f, vec = g_cfg.live[255][0] > 0.5f;
    Fac f[M_COUNT];
    ComputeFactors(L, on, ropa, trans, vec, f);
    s_on = on;
    for (int i = 0; i < M_COUNT; i++) s_fac[i] = f[i];
    s_dynK[0] = std::clamp(g_cfg.live[263][0], 0.0f, 2.0f); s_dynK[1] = std::clamp(g_cfg.live[263][1], 0.0f, 2.0f);
    s_ropaOn = ropa; s_sleeveK = std::clamp(g_cfg.live[255][1], 0.0f, 1.5f);
    s_dynOn = on && (s_dynK[0] > 0.0f || s_dynK[1] > 0.0f);
    // por jugador: un juego de factores por cada personaje en pantalla que tenga valores propios
    std::lock_guard<std::mutex> lk(s_profMx);
    if (!s_profLoaded) LoadProfiles();
    unsigned g = CharTableGen();
    if (g != s_slotGen) { s_slotGen = g; CharSnapshot(s_slotInfo, s_slotAlive); }
    if (s_dynOn) UpdateDynamics();
    EffortPresent();   // (02/11) venas por esfuerzo (t123)
    // en el menu Fisico del juego, un personaje que no paso por HumanList (si el modelo de Editar se arma por otro lado)
    // usa los valores del jugador que se esta editando
    uint32_t editId = 0;
    if (!FisicoEditing(&editId) || !MusclePhysiqueActive()) editId = 0;
    bool any = false; int own = 0, newest = -1;   // newest = el personaje armado mas reciente (el que se ve en el editor)
    for (int i = 0; i < kCharSlots; i++) {
        const Profile* p = nullptr;
        if (s_slotAlive[i] && s_slotInfo[i].known && (newest < 0 || s_slotInfo[i].seq > s_slotInfo[newest].seq)) newest = i;
        uint32_t id = !s_slotAlive[i] ? 0 : s_slotInfo[i].known ? s_slotInfo[i].id : editId;
        if (on && id) { auto it = s_prof.find(id); if (it != s_prof.end()) p = &it->second; }
        if (!p) { s_slotUse[i].store(0, std::memory_order_relaxed); continue; }
        Fac fp[M_COUNT];
        ComputeFactors(p->v, on, ropa, trans, vec, fp);
        for (int k = 0; k < M_COUNT; k++) s_slotFac[i][k] = fp[k];
        s_slotTv[i] = TvOf(p->v[11][2]);
        s_slotUse[i].store(1, std::memory_order_release);
        any = true; own++;
    }
    s_anyOwn = any; s_ownOnScreen = own;
    if (s_profDirty && Now() - s_profDirtyT > 0.6) { s_profDirty = false; SaveProfiles(); }
    // (25/10) tabla para la fisica de la ropa (una sola para todos los que simula el mod): en el menu Fisico, los valores del
    // jugador que se edita; en los demas menus (editor, sin cancha) los del ultimo jugador armado (el que se ve), si tiene
    // valores propios; en el partido, los generales (los jugadores con valores propios usan los generales para la ropa)
    {
        Fac fe[M_COUNT]; const Fac* use = s_fac;
        float useTv = on ? TvOf(g_cfg.live[262][2]) : 0.0f;   // (26/10) variante del juego general (la del editado / el ultimo armado)
        if (editId) { auto it = s_prof.find(editId); if (it != s_prof.end()) { ComputeFactors(it->second.v, on, ropa, trans, vec, fe); use = fe; if (on) useTv = TvOf(it->second.v[11][2]); } }
        else if (newest >= 0 && g_cfg.live[255][3] > 0.5f && s_slotUse[newest].load(std::memory_order_relaxed)) { use = s_slotFac[newest]; useTv = s_slotTv[newest]; }
        // (26/10) en el partido, cada jugador con valores propios lleva su juego de zonas con su posicion (el simulador elige el del
        // personaje mas cercano a la prenda); los demas personajes cerca de alguno de ellos van como "tapones" con el general
        static MzOwn own[kMzEnt]; int nOwn = 0;
        if (use == s_fac && on) {
            static float pos[kCharSlots][3]; static bool hasPos[kCharSlots];
            for (int i = 0; i < kCharSlots; i++) hasPos[i] = s_slotAlive[i] && s_slotInfo[i].node && CharNodeWorldPos(s_slotInfo[i].node, pos[i]);
            int nSet = 0;
            for (int i = 0; i < kCharSlots && nOwn < kMzEnt && nSet < kMzSets - 1; i++)
                if (hasPos[i] && s_slotUse[i].load(std::memory_order_acquire)) {
                    MzOwn& o = own[nOwn++]; memcpy(o.pos, pos[i], sizeof o.pos); o.fac = s_slotFac[i]; o.tv = s_slotTv[i]; nSet++;
                }
            const int nReal = nOwn;
            for (int i = 0; i < kCharSlots && nOwn < kMzEnt && nReal > 0; i++) {
                if (!hasPos[i] || s_slotUse[i].load(std::memory_order_relaxed)) continue;
                bool nearOwn = false;
                for (int j = 0; j < nReal && !nearOwn; j++) {
                    const float dx = pos[i][0] - own[j].pos[0], dy = pos[i][1] - own[j].pos[1], dz = pos[i][2] - own[j].pos[2];
                    nearOwn = dx * dx + dy * dy + dz * dz < 4.0f;
                }
                if (nearOwn) { MzOwn& o = own[nOwn++]; memcpy(o.pos, pos[i], sizeof o.pos); o.fac = nullptr; o.tv = useTv; }
            }
        }
        MuscleClothPresent(use, on, own, nOwn, useTv);
    }
}

// ---------------------------------------------------------------- la ropa sigue al cuerpo en la fisica (25/10)
// Pecho, espalda, abdomen, trapecio, hombros y gluteos se hacen corriendo huesos del cuerpo que la ropa no usa: la piel sale y
// la remera / el short se quedan donde estaban, y el cuerpo los atraviesa. El simulador del mod de ropa (cloth_sim.hlsl, con
// las mejoras de PES21 FX) lee esta tabla en t121 (la enlaza hooks.cpp cuando el mod pone ese shader) y corre el reposo de
// cada particula de tela lo mismo que la piel en esa zona. Zonas = capsulas en el modelo en reposo (lado izquierdo; el shader
// espeja X), las del resaltado del menu Fisico; el shader las ensancha un poco (la tela esta 1-2 cm afuera de la piel).
// Tabla: [0] = (zonas, fuerza z255, -, -); por zona (A, radio), (B, tipo 0 corre V / 1 crece V.x alrededor), (V, en la manga).
struct MusZone { int mus; float ax, ay, az, bx, by, bz, r; int kind; float sleeve; };
static const MusZone kZones[] = {
    { M_PECT,     0.035f, 1.375f, 0.165f,  0.145f, 1.385f, 0.130f,  0.080f, 0, 0.0f },   // pecho
    { M_CLAV,     0.030f, 1.470f, 0.115f,  0.130f, 1.470f, 0.100f,  0.050f, 0, 0.0f },   // pecho alto
    { M_UNDERARM, 0.150f, 1.400f, 0.070f,  0.170f, 1.330f, 0.050f,  0.045f, 0, 0.3f },   // axila
    { M_RIB,      0.140f, 1.320f, 0.080f,  0.150f, 1.200f, 0.070f,  0.050f, 0, 0.0f },   // costado
    { M_LAT,      0.150f, 1.400f, -0.050f, 0.130f, 1.200f, -0.040f, 0.065f, 0, 0.0f },   // dorsal
    { M_SCAP,     0.080f, 1.420f, -0.100f, 0.100f, 1.370f, -0.100f, 0.075f, 0, 0.0f },   // omoplato
    { M_TRAP,     0.040f, 1.570f, -0.025f, 0.150f, 1.500f, -0.020f, 0.055f, 0, 0.0f },   // trapecio
    { M_COLLAR,   0.030f, 1.520f, 0.040f,  0.080f, 1.500f, 0.020f,  0.045f, 0, 0.0f },   // base del cuello
    { M_BACK,     0.035f, 1.180f, -0.100f, 0.035f, 1.040f, -0.090f, 0.075f, 0, 0.0f },   // espalda baja
    { M_LUMB,     0.070f, 1.220f, -0.090f, 0.070f, 1.100f, -0.090f, 0.050f, 0, 0.0f },   // lumbar
    { M_ABS,      0.045f, 1.260f, 0.150f,  0.045f, 1.040f, 0.160f,  0.060f, 0, 0.0f },   // abdominales
    { M_OBL,      0.150f, 1.220f, 0.070f,  0.150f, 1.040f, 0.075f,  0.055f, 0, 0.0f },   // oblicuos
    { M_BELLY,    0.000f, 1.130f, 0.150f,  0.000f, 1.090f, 0.155f,  0.090f, 0, 0.0f },   // panza
    { M_GLUTE,    0.085f, 0.970f, -0.060f, 0.085f, 0.930f, -0.060f, 0.085f, 0, 0.0f },   // gluteo
    { M_ADD,      0.050f, 0.860f, 0.060f,  0.100f, 0.660f, 0.080f,  0.050f, 0, 0.0f },   // aductor (adentro del muslo)
    { M_DELT,     0.205f, 1.455f, 0.030f,  0.215f, 1.445f, 0.030f,  0.075f, 0, 0.3f },   // hombro: corrimiento por "ancho de hombros"
    { M_DELT,     0.180f, 1.440f, 0.026f,  0.180f, 1.440f, 0.026f,  0.090f, 1, 0.3f },   // hombro: crece alrededor de la articulacion
};
static const int kMzMax = 24;
static_assert(sizeof(kZones) / sizeof(kZones[0]) <= kMzMax, "zonas de mas para la tabla de la ropa");
// (26/10) filas: 0..72 general (como antes: [0] = (zonas, fuerza), zonas en 1 + 3k); [73] = (personajes, juegos, distancia
// maxima); [74 + i] = (posicion del personaje en el mundo, juego: 0 general / 1..8 propio); juego s desde 106 + (s - 1) * 73
static const int kMzSetRows = 1 + 3 * kMzMax, kMzRows = kMzSetRows + 1 + kMzEnt + (kMzSets - 1) * kMzSetRows;
static_assert(kMzSetRows == 73 && kMzSetRows + 1 + kMzEnt == 106, "la tabla de la ropa no coincide con cloth_sim.hlsl");
static std::atomic<ID3D11ShaderResourceView*> s_mzSRV{nullptr};
static ID3D11Buffer* s_mzBuf = nullptr; static ID3D11Device* s_mzDev = nullptr;
static float s_mzData[kMzRows][4] = {}; static bool s_mzSent = false;
static int s_mzZones = 0, s_mzOwnLog = -1; static float s_mzMax = 0.0f;
ID3D11ShaderResourceView* MuscleClothSRV() { return s_mzSRV.load(std::memory_order_acquire); }
// (02/11) esfuerzo por jugador para las venas (t123 del VS de la piel 1c02a92a, pes_limbs.hlsli): [0] = (personajes, on, 0, 0);
// [1 + i] = (posicion del personaje, la misma que la tabla de tonos (NodePos) / agitacion 0..1). El VS elige el mas cercano en el piso.
// (08/11) [1 + kCharSlots + 2 n + lado] = tension de la pierna (x cuadriceps, y isquios, z gemelo, w momento 0..8) del personaje n
// (el mismo orden que las filas de posicion; lado 0 = izquierda = +X); cabecera z = 1 si las trae.
// (08/11 b) [1 + 3 kCharSlots + 2 n + lado] = tension del brazo (x biceps, y triceps, z deltoides, w antebrazo); cabecera w = 1 si las trae.
// (20/12 vcc50i b, como el visor) [1 + 5 kCharSlots + 24 n + 12 lado + k] = rebote de la pierna (LegSprings): corrimiento de la masa k
// (los 12 musculos del visor, kMasas) en el espacio de REPOSO de su hueso (muslo o pierna), metros; w = 1 si vale. El shader
// (pes_limbs.hlsli PesLegSpring) lo reparte por los vientres de los musculos y lo gira con la matriz del hueso. Tabla de este largo = la trae.
// (23/12 vcc50i) ESFUERZO POR PIERNA COMO EL VISOR (fila 878, LegDin): detras de todo lo anterior (kEffOld filas, sin cambios: el shader
// de hoy sigue leyendo lo suyo) va [kEffOld] = (16 musculos, kPdLeg filas por pierna, 1 = hay datos, 0) y por personaje n (mismo orden)
// y lado, desde kEffOld + 1 + 2 kPdLeg n + kPdLeg lado: filas 0..3 empuje de los 16 musculos (ya con acompanamiento, curva, largo y la
// fila 759, como el visor), 4..7 corrimiento del vientre de cada uno, 8..10 capa profunda (11) y en la w de la fila 10 el peso 0..1 con
// que entra / sale el personaje, 11 tension de los tendones (cuadriceps, isquios, gemelos, canilla), 12 = (esfuerzo de la pierna,
// reposo, parte del peso que carga, 1 = vale), 13..28 carne de cada musculo: vaiven + golpe de la pisada en el espacio de REPOSO de
// su hueso (m) y en w lo que va a lo largo del hueso. Lo lee el shader de los 16 musculos (paquete aparte); el de hoy no lo mira.
static const int kEffOld = 1 + 29 * kCharSlots, kPdLeg = 29;
// (01/01 tc7k1c, rendimiento) y detras de eso [kLod0] = (1 = hay datos, 0, 0, 0) y una fila por personaje n: x = cuanto musculo le toca por su
// alto en pantalla (fila 916, EffLod): el shader no calcula empuje, rebote ni luz del musculo donde no llega a un pixel
static const int kLod0 = kEffOld + 1 + 2 * kPdLeg * kCharSlots;
static const int kEffRows = kLod0 + 1 + kCharSlots;
static_assert(kCharSlots == 64 && kLod0 == 1 + 29 * 64 + 1 + 58 * 64, "pes_limbs.hlsli PL_LOD0");
struct PdSlot {
    pdin::St st; pdin::Out out; pdin::Post post[2]; float carne[2][pdin::NM][4];
    float w, px;                 // peso con que entra / sale (0..1) y alto en pantalla (px a 1080)
    bool sel, run, calc;         // elegido en este cuadro, estado andando, ya tiene un resultado
    unsigned seq; float acc;     // ultima medida del esqueleto usada y tiempo juntado desde entonces
    float pPrev[3], vW[3], aW[3]; unsigned char pOk;   // personaje en el mundo: lugar anterior, velocidad y aceleracion
};
static PdSlot s_pd[kCharSlots];
static int s_pdN = 0, s_pdSkip = 0; static bool s_pdCam = false, s_pdWas = false; static float s_pdMs = 0.0f;
static bool PdOn() { return kParamCount > 878 && g_cfg.live[878][0] > 0.5f; }
// (20/12 b) las 12 masas del visor (tools/fox/piernas/visor_web/index.html MASAS / VECINOS), en el orden de los 12 musculos de
// pesos_musculo.py MUSCULOS: hueso (0 muslo, 1 pierna), lugar a lo largo (0 cadera / rodilla .. 1 rodilla / tobillo), corrimiento afuera y
// adelante (m), frecuencia propia (Hz), amortiguacion, grupo de tension (0 cuadriceps, 1 isquios, 2 pantorrilla, 3 canilla, 4 aductores)
struct LegMasa { int hu; float t, dx, dz, hz, z; int gr; int vec[3]; int nv; };
static const LegMasa kMasas[12] = {
    { 0, 0.78f, -0.035f,  0.030f, 4.2f, 0.18f, 0, { 2, 3, 11 }, 3 },   // vasto interno
    { 0, 0.58f,  0.050f,  0.020f, 3.8f, 0.17f, 0, { 2, 4, 0 }, 2 },    // vasto externo
    { 0, 0.45f,  0.000f,  0.060f, 3.6f, 0.17f, 0, { 0, 1, 3 }, 3 },    // recto anterior
    { 0, 0.50f, -0.045f,  0.035f, 4.6f, 0.20f, 4, { 0, 2, 11 }, 3 },   // sartorio
    { 0, 0.55f,  0.030f, -0.060f, 3.4f, 0.16f, 1, { 1, 5, 0 }, 2 },    // biceps femoral
    { 0, 0.50f, -0.030f, -0.062f, 3.3f, 0.16f, 1, { 4, 11, 0 }, 2 },   // semitendinoso
    { 1, 0.25f, -0.030f, -0.050f, 5.0f, 0.19f, 2, { 7, 8, 0 }, 2 },    // gemelo interno
    { 1, 0.22f,  0.025f, -0.050f, 5.4f, 0.20f, 2, { 6, 8, 10 }, 3 },   // gemelo externo
    { 1, 0.46f,  0.000f, -0.045f, 6.2f, 0.22f, 2, { 6, 7, 0 }, 2 },    // soleo
    { 1, 0.30f,  0.015f,  0.035f, 8.5f, 0.28f, 3, { 10, 0, 0 }, 1 },   // tibial anterior
    { 1, 0.36f,  0.042f,  0.000f, 8.0f, 0.28f, 3, { 7, 9, 0 }, 2 },    // peroneos
    { 0, 0.26f, -0.062f,  0.000f, 3.0f, 0.15f, 4, { 0, 3, 5 }, 3 } };  // aductores
// articulaciones en reposo del lado izquierdo (body.skl, las mismas del visor BIND); el derecho con x negativa
static const float kLegCad[3] = { 0.09f, 0.96f, 0.053f }, kLegRod[3] = { 0.141f, 0.543f, 0.088f }, kLegTob[3] = { 0.194f, 0.107f, 0.041f };
static void QRot(const float* q, const float* v, float* o); static void QRotInv(const float* q, const float* v, float* o);   // (mas abajo)
static std::atomic<ID3D11ShaderResourceView*> s_effSRV{nullptr};
static ID3D11Buffer* s_effBuf = nullptr; static ID3D11Device* s_effDev = nullptr;
static float s_effData[kEffRows][4] = {}; static bool s_effSent = false; static double s_effLog = 0; static float s_jigMax = 0.0f;
ID3D11ShaderResourceView* MuscleEffortSRV() { return s_effSRV.load(std::memory_order_acquire); }
static bool PdCamRead(float M[16]); static bool PdScreen(const float* M, const float* pos, float& px);   // (mas abajo)
// (01/01 tc7k1c) fila 916: x 1 = prendido, y px de alto (a 1080) donde el musculo ya no se calcula (0 = 120), z px donde va entero (0 = 240),
// w (pes_face_tess.hlsli) pixeles minimos de cada arista del relieve del cuerpo (0 = 1.5, como siempre). Empuje (hasta 5 mm) y forma
// con tension (hasta 6.7 mm, 99 % de la pierna menos de 4): en un jugador de 120 px (15 mm por pixel) siempre menos de 1 px. Entre y z se va de a poco; sin camara leida todos enteros.
static bool EffLodOn(float* M) { return kParamCount > 916 && g_cfg.live[916][0] > 0.5f && PdCamRead(M); }
static float EffLod(const float* M, const float* pos) {
    const float a = g_cfg.live[916][1] > 0.5f ? g_cfg.live[916][1] : 120.0f, b = (std::max)(g_cfg.live[916][2] > 0.5f ? g_cfg.live[916][2] : 240.0f, a + 1.0f);
    // alto que tendria de pie y de frente a esa distancia (no la altura proyectada: desde arriba es corta aunque este cerca)
    const float p11 = sqrtf(M[4] * M[4] + M[5] * M[5] + M[6] * M[6]), w0 = M[12] * pos[0] + M[13] * pos[1] + M[14] * pos[2] + M[15], w1 = w0 + 1.85f * M[13];
    const float w = (std::min)(w0, w1), px = w > 0.05f ? 1.85f * p11 * 540.0f / w : ((std::max)(w0, w1) > -1.0f ? 4000.0f : 0.0f);
    const float t = std::clamp((px - a) / (b - a), 0.0f, 1.0f); return t * t * (3.0f - 2.0f * t);
}
// el cuerpo mas cercano de los que se ven, en metros corregidos por el zoom igual que el HS (pes_face_tess: 6 / P11 con P11 > 6), ya con 1.3 m
// de margen por lo que sobresale del eje pies - cabeza. Menos de 0 = no se sabe (sin camara o sin personajes)
float CharNearestZoomed() {
    float M[16]; if (!s_dynOn || !PdCamRead(M)) return -1.0f;
    // el ojo: las filas x, y, w de la matriz valen 0 ahi
    const float* r[3] = { M, M + 4, M + 12 }; double a[3][4];
    for (int i = 0; i < 3; i++) { for (int j = 0; j < 3; j++) a[i][j] = r[i][j]; a[i][3] = -r[i][3]; }
    auto det = [&](int k) { double m[3][3]; for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) m[i][j] = a[i][j == k ? 3 : j];
        return m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]); };
    const double D = det(3 + 1); if (!(fabs(D) > 1e-9)) return -1.0f;
    const float eye[3] = { (float)(det(0) / D), (float)(det(1) / D), (float)(det(2) / D) };
    const float p11 = sqrtf(M[4] * M[4] + M[5] * M[5] + M[6] * M[6]), zs = p11 > 6.0f ? 6.0f / p11 : 1.0f;
    float best = 1e6f; int n = 0;
    for (int i = 0; i < kCharSlots; i++) {
        if (!s_slotAlive[i] || !s_dyn[i].posOk) continue;
        n++; const float* p = s_dyn[i].pos; float px; if (!PdScreen(M, p, px)) continue;
        const float y = std::clamp(eye[1], p[1], p[1] + 1.85f), dx = eye[0] - p[0], dy = eye[1] - y, dz = eye[2] - p[2];
        best = (std::min)(best, (std::max)(sqrtf(dx * dx + dy * dy + dz * dz) - 1.3f, 0.0f) * zs);
    }
    return n ? best : -1.0f;
}
static void EffortPresent() {
    ID3D11Device* dev = g_dev.dev; ID3D11DeviceContext* imm = g_dev.imm;
    if (!dev || !imm) return;
    if (s_effDev != dev) {
        s_effDev = dev; s_effBuf = nullptr; s_effSent = false;
        D3D11_BUFFER_DESC bd{}; bd.ByteWidth = sizeof(s_effData); bd.Usage = D3D11_USAGE_DYNAMIC; bd.BindFlags = D3D11_BIND_SHADER_RESOURCE;
        bd.CPUAccessFlags = D3D11_CPU_ACCESS_WRITE; bd.MiscFlags = D3D11_RESOURCE_MISC_BUFFER_STRUCTURED; bd.StructureByteStride = 16;
        ID3D11Buffer* b = nullptr;
        if (FAILED(dev->CreateBuffer(&bd, nullptr, &b)) || !b) { Log("venas: no se pudo crear la tabla de esfuerzo"); return; }
        D3D11_SHADER_RESOURCE_VIEW_DESC sd{}; sd.Format = DXGI_FORMAT_UNKNOWN; sd.ViewDimension = D3D11_SRV_DIMENSION_BUFFER;
        sd.Buffer.FirstElement = 0; sd.Buffer.NumElements = kEffRows;
        ID3D11ShaderResourceView* v = nullptr;
        if (FAILED(dev->CreateShaderResourceView(b, &sd, &v)) || !v) { b->Release(); Log("venas: no se pudo crear la vista de la tabla de esfuerzo"); return; }
        s_effBuf = b; s_effSRV.store(v, std::memory_order_release);
    }
    if (!s_effBuf) return;
    static float d[kEffRows][4]; memset(d, 0, sizeof d);
    int n = 0; float mx = 0.0f, sum = 0.0f; bool pdAny = false;
    float camM[16]; const bool lodOn = EffLodOn(camM); d[kLod0][0] = lodOn ? 1.0f : 0.0f;
    if (s_dynOn) {
        for (int i = 0; i < kCharSlots && n < kCharSlots; i++) {
            const DynState& ds = s_dyn[i];
            if (!s_slotAlive[i] || !ds.posOk) continue;
            for (int sd = 0; sd < 2; sd++) { float* g = d[1 + 3 * kCharSlots + 2 * n + sd]; for (int c = 0; c < 4; c++) g[c] = std::clamp(ds.aact[sd][c], 0.0f, 1.0f); }
            for (int sd = 0; sd < 2; sd++) { float* g = d[1 + kCharSlots + 2 * n + sd]; for (int c = 0; c < 3; c++) g[c] = std::clamp(ds.act[sd][c], 0.0f, 1.0f); g[3] = (float)ds.mom[sd]; }
            for (int sd = 0; sd < 2; sd++) for (int g = 0; g < 12; g++) {
                if (!ds.jOk[sd]) continue;
                // al espacio de reposo del hueso: v_reposo = q_reposo * q_ahora^-1 * v (la piel hace q_ahora * q_reposo^-1)
                const bool sh = kMasas[g].hu != 0; float t0[3], t1[3];
                QRotInv(sh ? ds.shQ[sd] : ds.thQ[sd], ds.jJ[sd][g], t0); QRot(sh ? ds.shRq[sd] : ds.thRq[sd], t0, t1);
                float* o = d[1 + 5 * kCharSlots + 24 * n + 12 * sd + g]; o[0] = t1[0]; o[1] = t1[1]; o[2] = t1[2]; o[3] = 1.0f;
                s_jigMax = (std::max)(s_jigMax, sqrtf(t1[0] * t1[0] + t1[1] * t1[1] + t1[2] * t1[2]));
            }
            if (const PdSlot& pd = s_pd[i]; pd.run && pd.calc && pd.w > 0.0f) {   // (23/12) los 16 musculos de cada pierna (ver kEffOld)
                for (int sd = 0; sd < 2; sd++) {
                    if (!pd.st.leg[sd].ok) continue;
                    float (*o)[4] = d + kEffOld + 1 + 2 * kPdLeg * n + kPdLeg * sd; const pdin::Post& P = pd.post[sd];
                    for (int k = 0; k < pdin::NM; k++) { o[k / 4][k % 4] = P.mus[k]; o[4 + k / 4][k % 4] = P.gra[k]; }
                    for (int k = 0; k < pdin::NPRO; k++) o[8 + k / 4][k % 4] = P.pro[k];
                    o[10][3] = pd.w; memcpy(o[11], P.ten, 16);
                    o[12][0] = pd.out.ef[sd]; o[12][1] = pd.out.reposo[sd]; o[12][2] = pd.out.ap[sd]; o[12][3] = 1.0f;
                    for (int k = 0; k < pdin::NM; k++) { const bool sh = pdin::kMasa[k].hu != 0; float t0[3], t1[3];
                        QRotInv(sh ? ds.shQ[sd] : ds.thQ[sd], pd.carne[sd][k], t0); QRot(sh ? ds.shRq[sd] : ds.thRq[sd], t0, t1);
                        float* c = o[13 + k]; c[0] = t1[0] * pd.w; c[1] = t1[1] * pd.w; c[2] = t1[2] * pd.w; c[3] = pd.carne[sd][k][3] * pd.w; }
                    pdAny = true;
                }
            }
            d[kLod0 + 1 + n][0] = lodOn ? floorf(EffLod(camM, ds.pos) * 64.0f + 0.5f) / 64.0f : 1.0f;
            float* e = d[1 + n++]; e[0] = ds.pos[0]; e[1] = ds.pos[1]; e[2] = ds.pos[2]; e[3] = std::clamp(ds.ex, 0.0f, 1.0f);
            mx = (std::max)(mx, e[3]); sum += e[3];
        }
    }
    d[0][0] = (float)n; d[0][1] = n > 0 ? 1.0f : 0.0f; d[0][2] = n > 0 ? 1.0f : 0.0f; d[0][3] = n > 0 ? 1.0f : 0.0f;
    d[kEffOld][0] = (float)pdin::NM; d[kEffOld][1] = (float)kPdLeg; d[kEffOld][2] = pdAny ? 1.0f : 0.0f;
    if (s_effSent && !memcmp(d, s_effData, sizeof d)) return;
    D3D11_MAPPED_SUBRESOURCE m{};
    if (FAILED(imm->Map(s_effBuf, 0, D3D11_MAP_WRITE_DISCARD, 0, &m))) return;
    memcpy(m.pData, d, sizeof d); imm->Unmap(s_effBuf, 0);
    memcpy(s_effData, d, sizeof d); s_effSent = true;
    const double t = Now();
    if (n > 0 && t > s_effLog) { s_effLog = t + 30.0; Log("venas por esfuerzo (30 s): %d personajes, agitacion media %.0f %%, maxima %.0f %%; rebote de pierna maximo %.1f mm, freno por juego lento %.2f (1 = entero)%s", n, 100.0f * sum / n, 100.0f * mx, 1000.0f * s_jigMax, s_pdFr, kParamCount > 884 && g_cfg.live[884][1] > 0.5f ? " APAGADO (y884)" : ""); s_jigMax = 0.0f; }
}
// las zonas de un juego de factores desde la fila "base" (cabecera) de la tabla; devuelve cuantas. (26/10) z de la cabecera = variante
// del torso de ese juego (cloth_sim: pesTorsoField, la tela con la misma forma grande que la piel)
static int FillZones(const Fac* fac, float (*d)[4], float& mx, float tv) {
    int n = 0;
    for (const MusZone& z : kZones) {
        const Fac& f = fac[z.mus];
        float v[3] = { 0, 0, 0 };
        if (z.kind == 0) { v[0] = f.t[0]; v[1] = f.t[1]; v[2] = f.t[2]; }
        else v[0] = 0.65f * f.e;   // el deltoides crece 0.8 / 0.8 / 0.35 en los ejes del hueso: en promedio 0.65
        const float mag = z.kind == 0 ? sqrtf(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) : fabsf(v[0]) * z.r;
        if (mag < 1e-5f || n >= kMzMax) continue;
        mx = (std::max)(mx, mag);
        float* A = d[1 + 3 * n]; float* B = d[2 + 3 * n]; float* V = d[3 + 3 * n];
        A[0] = z.ax; A[1] = z.ay; A[2] = z.az; A[3] = z.r;
        B[0] = z.bx; B[1] = z.by; B[2] = z.bz; B[3] = (float)z.kind;
        V[0] = v[0]; V[1] = v[1]; V[2] = v[2]; V[3] = z.sleeve;
        n++;
    }
    d[0][0] = (float)n; d[0][2] = tv;
    return n;
}
static void MuscleClothPresent(const Fac* fac, bool on, const MzOwn* own, int nOwn, float useTv) {
    ID3D11Device* dev = g_dev.dev; ID3D11DeviceContext* imm = g_dev.imm;
    if (!dev || !imm) return;
    if (s_mzDev != dev) {   // (re)crear en el dispositivo del juego; lo viejo se deja vivo (otro hilo podria tenerlo enlazado)
        s_mzDev = dev; s_mzBuf = nullptr; s_mzSent = false;
        D3D11_BUFFER_DESC bd{}; bd.ByteWidth = sizeof(s_mzData); bd.Usage = D3D11_USAGE_DYNAMIC; bd.BindFlags = D3D11_BIND_SHADER_RESOURCE;
        bd.CPUAccessFlags = D3D11_CPU_ACCESS_WRITE; bd.MiscFlags = D3D11_RESOURCE_MISC_BUFFER_STRUCTURED; bd.StructureByteStride = 16;
        ID3D11Buffer* b = nullptr;
        if (FAILED(dev->CreateBuffer(&bd, nullptr, &b)) || !b) { Log("ropa: no se pudo crear la tabla de la musculatura"); return; }
        D3D11_SHADER_RESOURCE_VIEW_DESC sd{}; sd.Format = DXGI_FORMAT_UNKNOWN; sd.ViewDimension = D3D11_SRV_DIMENSION_BUFFER;
        sd.Buffer.FirstElement = 0; sd.Buffer.NumElements = kMzRows;
        ID3D11ShaderResourceView* v = nullptr;
        if (FAILED(dev->CreateShaderResourceView(b, &sd, &v)) || !v) { b->Release(); Log("ropa: no se pudo crear la vista de la tabla de la musculatura"); return; }
        s_mzBuf = b; s_mzSRV.store(v, std::memory_order_release);
    }
    if (!s_mzBuf) return;
    static float d[kMzRows][4]; memset(d, 0, sizeof d);
    int n = 0, sets = 0; float mx = 0.0f;
    const float str = std::clamp(g_cfg.live[255][2], 0.0f, 2.0f);
    if (on && str > 0.0f) {
        n = FillZones(fac, d, mx, useTv);
        float (*ent)[4] = d + kMzSetRows + 1;
        for (int i = 0; i < nOwn && i < kMzEnt; i++) {
            int st = 0;
            if (own[i].fac && sets < kMzSets - 1) { st = ++sets; FillZones(own[i].fac, d + kMzSetRows + 1 + kMzEnt + (st - 1) * kMzSetRows, mx, own[i].tv); }
            ent[i][0] = own[i].pos[0]; ent[i][1] = own[i].pos[1]; ent[i][2] = own[i].pos[2]; ent[i][3] = (float)st;
        }
        d[kMzSetRows][0] = (float)(std::min)(nOwn, kMzEnt); d[kMzSetRows][1] = (float)sets; d[kMzSetRows][2] = 1.0f;
    }
    d[0][1] = str;
    if (s_mzSent && !memcmp(d, s_mzData, sizeof d)) return;
    D3D11_MAPPED_SUBRESOURCE m{};
    if (FAILED(imm->Map(s_mzBuf, 0, D3D11_MAP_WRITE_DISCARD, 0, &m))) return;
    memcpy(m.pData, d, sizeof d); imm->Unmap(s_mzBuf, 0);
    memcpy(s_mzData, d, sizeof d); s_mzSent = true;
    if (n != s_mzZones || fabsf(mx - s_mzMax) > 0.002f || sets != s_mzOwnLog)
        Log("ropa: la tela sigue a la musculatura en %d zonas (empuje mayor %.1f mm, fuerza %.2f; %d jugadores con valores propios en la cancha, %d personajes en la lista)",
            n, mx * 1000.0f, str, sets, (std::min)(nOwn, kMzEnt));
    s_mzZones = n; s_mzMax = mx; s_mzOwnLog = sets;
}

static bool SafeCopy(void* dst, const void* src, size_t n) {
    __try { memcpy(dst, src, n); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
// transformacion del motor (48 bytes): escala [0..2], cuaternion (x, y, z, w) [4..7], traslacion [8..10]
struct Xf { float s[4], q[4], t[4]; };
static bool ReadXf(const void* p, Xf& x) {
    if (!p || !SafeCopy(&x, p, sizeof x)) return false;
    float n = x.q[0] * x.q[0] + x.q[1] * x.q[1] + x.q[2] * x.q[2] + x.q[3] * x.q[3];
    if (!(n > 0.81f && n < 1.21f)) return false;
    for (int k = 0; k < 3; k++) {
        if (!(x.s[k] > 0.3f && x.s[k] < 3.0f) || !(fabsf(x.t[k]) < 3.0f)) return false;
    }
    float r = 1.0f / sqrtf(n); for (int k = 0; k < 4; k++) x.q[k] *= r;
    return true;
}
static bool ReadPtr(const void* p, void*& out) { out = nullptr; return SafeCopy(&out, p, sizeof out) && out; }

// rota v por el cuaternion q = (x, y, z, w) (normalizado); QRotInv rota por el conjugado
static void QRot(const float* q, const float* v, float* o) {
    float x = q[0], y = q[1], z = q[2], w = q[3];
    float tx = 2.0f * (y * v[2] - z * v[1]), ty = 2.0f * (z * v[0] - x * v[2]), tz = 2.0f * (x * v[1] - y * v[0]);
    o[0] = v[0] + w * tx + (y * tz - z * ty); o[1] = v[1] + w * ty + (z * tx - x * tz); o[2] = v[2] + w * tz + (x * ty - y * tx);
}
static void QRotInv(const float* q, const float* v, float* o) { float c[4] = { -q[0], -q[1], -q[2], q[3] }; QRot(c, v, o); }

// lado del hueso (+1 izquierdo / +X, -1 derecho)
static float SideOfCur(void* self, const float* a2) {   // v3: X del destino actual + X de la base
    float v[2] = {};
    if (!a2 || !SafeCopy(&v[0], a2 + 8, 4) || !SafeCopy(&v[1], (const char*)self + 0x40, 4)) return 1.0f;
    return v[0] + v[1] < 0.0f ? -1.0f : 1.0f;
}
static float SideFor(const MusCls& C, void* self, const Xf* rb, const Xf* rt, const float* a2, int* src) {
    *src = C.side;
    switch (C.side) {
    case 0: return 1.0f;
    case 1: { int v = -1; if (SafeCopy(&v, (const char*)self + 0x80, 4) && (v == 0 || v == 1)) return v == 0 ? 1.0f : -1.0f; break; }
    case 2: if (rt && fabsf(rt->t[0]) > 0.01f) return rt->t[0] > 0.0f ? 1.0f : -1.0f; break;
    case 3: { void* p = nullptr; Xf x; if (ReadPtr((const char*)self + 0x80, p) && ReadXf((const char*)p + 0x40, x) && fabsf(x.t[0]) > 0.01f) return x.t[0] > 0.0f ? 1.0f : -1.0f; break; }
    }
    if (rb && fabsf(rb->t[0]) > 0.01f) { *src = 4; return rb->t[0] > 0.0f ? 1.0f : -1.0f; }
    if (rt && fabsf(rt->t[0]) > 0.01f) { *src = 5; return rt->t[0] > 0.0f ? 1.0f : -1.0f; }
    *src = 6; return SideOfCur(self, a2);
}

// (08/11) reposo del hueso / destino y lado: se leen UNA vez por Eval y los usan DynAdd y Apply (antes cada uno los leia por su cuenta)
struct EvalCtx { Xf rb{}, rt{}; void* bone = nullptr; void* targ = nullptr; bool okB = false, okT = false, have = false; float side = 1.0f; int src = 0; };
static void EvalRead(int i, void* self, const float* a2, EvalCtx& e) {
    if (e.have) return; e.have = true;
    e.okB = ReadPtr((const char*)self + 0x58, e.bone) && ReadXf((const char*)e.bone + 0x40, e.rb);
    e.okT = ReadPtr((const char*)self + 0x60, e.targ) && ReadXf((const char*)e.targ + 0x40, e.rt);
    e.side = SideFor(s_cls[i], self, e.okB ? &e.rb : nullptr, e.okT ? &e.rt : nullptr, a2, &e.src);
}
// diagnostico: una vez por clase y lado (reposo del hueso y del destino, base, ancla en ejes del hueso)
struct DiagRec { int cls, side, src; bool okB, okT; Xf rb, rt; float baseQ[4], baseT[3], u[3], predErr; };
static const int kDiagMax = 2 * 40;
static std::mutex s_diagMx; static DiagRec s_diag[kDiagMax]; static std::atomic<int> s_diagN{0}; static int s_diagLogged = 0;
static std::atomic<int> s_diagCnt[kN];
static volatile unsigned char s_diagSide[kN] = {};   // bit 0 izquierdo, bit 1 derecho
static void Diag(int i, void* self, float side, int src, bool okB, const Xf& rb, bool okT, const Xf& rt, const float* u) {
    unsigned bit = side > 0 ? 1u : 2u;
    if (s_diagSide[i] & bit) return;   // ya anotado (lectura sin candado: a lo sumo entra uno de mas y vuelve abajo)
    std::lock_guard<std::mutex> lk(s_diagMx);
    if (s_diagSide[i] & bit) return;
    int n = s_diagN.load(); if (n >= kDiagMax) return;
    DiagRec& r = s_diag[n]; r = {}; r.cls = i; r.side = side > 0 ? 1 : -1; r.src = src; r.okB = okB; r.okT = okT; r.rb = rb; r.rt = rt;
    float b[8] = {};
    SafeCopy(b, (const char*)self + 0x30, 32);
    memcpy(r.baseQ, b, 16); memcpy(r.baseT, b + 4, 12);
    if (u) memcpy(r.u, u, 12);
    r.predErr = -1.0f;
    if (okB && okT) {   // la base deberia ser destino_reposo^-1 * hueso_reposo (como la arma el motor en 0x141a6b4f0)
        float d[3] = { rb.t[0] - rt.t[0], rb.t[1] - rt.t[1], rb.t[2] - rt.t[2] }, p[3];
        QRotInv(rt.q, d, p);
        float e = 0; for (int k = 0; k < 3; k++) { float x = p[k] / rt.s[k] - r.baseT[k]; e += x * x; }
        r.predErr = sqrtf(e);
    }
    s_diagSide[i] |= (unsigned char)bit;
    s_diagCnt[i].fetch_add(1);
    s_diagN = n + 1;
}

static bool Idle(const Fac& f) { return f.e == 0.0f && f.t[0] == 0.0f && f.t[1] == 0.0f && f.t[2] == 0.0f; }
static void Apply(int i, void* self, const float* a2, float* out, const Fac fc, bool diag, EvalCtx& e) {
    const MusCls& C = s_cls[i];
    EvalRead(i, self, a2, e);
    const Xf& rb = e.rb; const Xf& rt = e.rt; const bool okB = e.okB, okT = e.okT; const int src = e.src; const float side = e.side;
    float u[3] = {};
    if (okB) {   // ancla en los ejes del hueso: u = R_reposo^-1 (ancla - pivote_reposo) / escala_reposo
        float a[3] = { C.ax * side - rb.t[0], C.ay - rb.t[1], C.az - rb.t[2] };
        QRotInv(rb.q, a, u);
        for (int k = 0; k < 3; k++) u[k] /= rb.s[k];
    }
    if (diag) Diag(i, self, side, src, okB, rb, okT, rt, okB ? u : nullptr);
    if (!s_on || Idle(fc)) return;
    if (!okB) { s_noRest[i].fetch_add(1, std::memory_order_relaxed); return; }
    if (u[0] * u[0] + u[1] * u[1] + u[2] * u[2] > 4.0f) { s_far[i].fetch_add(1, std::memory_order_relaxed); return; }   // > 2 m: algo no cuadra (un pivote lejano, p. ej. en el piso, igual anda: la cuenta lo compensa)
    // factores por eje del hueso
    float f[3] = { std::clamp(1.0f + C.kx * fc.e, 0.4f, 2.5f), std::clamp(1.0f + C.ky * fc.e, 0.4f, 2.5f), std::clamp(1.0f + C.kz * fc.e, 0.4f, 2.5f) };
    // corrimiento: vector del modelo en reposo (X espejado en el lado derecho) -> ejes del hueso
    float bu[3] = {};
    if (fc.t[0] != 0.0f || fc.t[1] != 0.0f || fc.t[2] != 0.0f) {
        float bm[3] = { fc.t[0] * side, fc.t[1], fc.t[2] };
        QRotInv(rb.q, bm, bu); for (int k = 0; k < 3; k++) bu[k] /= rb.s[k];
    }
    // salida relativa al destino: modelo = destino * salida. Escalar la salida por f deja quieto el pivote; para que quede
    // quieta el ancla, la traslacion de la salida se corre R(q_salida) * (s_salida * ((1 - f) * u + b))
    float v[3], r[3];
    for (int k = 0; k < 3; k++) v[k] = out[k] * ((1.0f - f[k]) * u[k] + bu[k]);
    float q[4] = { out[4], out[5], out[6], out[7] };
    float n = q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3];
    if (n < 0.5f || n > 2.0f) { r[0] = v[0]; r[1] = v[1]; r[2] = v[2]; }
    else { float kq = 1.0f / sqrtf(n); for (auto& c : q) c *= kq; QRot(q, v, r); }
    out[0] *= f[0]; out[1] *= f[1]; out[2] *= f[2];
    out[8] += r[0]; out[9] += r[1]; out[10] += r[2];
}

// ---------------------------------------------------------------- musculos vivos en el Eval (26/10 b)
static bool CurXf(void* bone, Xf& x) { void* p = nullptr; return ReadPtr((const char*)bone + 0x18, p) && ReadXf(p, x); }   // + 0x18 = transformacion actual
static void XAxis(const float* q, float* o) { static const float v[3] = { 1.0f, 0.0f, 0.0f }; QRot(q, v, o); }
static float AngleOf(const float* a, const float* b) { return acosf(std::clamp(a[0] * b[0] + a[1] * b[1] + a[2] * b[2], -1.0f, 1.0f)); }
// 0 = como en reposo (o mas estirado), 1 = doblado del todo
static float ElbowFlex(const DynState& d, int sd) {
    if (!d.upOk[sd] || !d.foOk[sd]) return 0.0f;
    const float now = AngleOf(d.upX[sd], d.foX[sd]), rest = AngleOf(d.upR[sd], d.foR[sd]);
    return std::clamp((now - rest) / (std::max)(1.75f - rest, 0.4f), 0.0f, 1.0f);   // ~100 grados mas que el reposo = del todo
}
static float KneeFlex(const DynState& d, int sd) {
    if (!d.thOk[sd] || !d.shOk[sd]) return 0.0f;
    const float now = AngleOf(d.thX[sd], d.shX[sd]), rest = AngleOf(d.thR[sd], d.shR[sd]);
    return std::clamp((now - rest) / 1.7f, 0.0f, 1.0f);
}
static float ArmRaise(const DynState& d, int sd) {   // el brazo se aleja del costado (hacia adelante, atras o arriba), en el espacio del pecho
    if (!d.upOk[sd] || !d.chOk) return 0.0f;
    static const float down[3] = { 0.0f, -1.0f, 0.0f };
    float ln[3], lr[3], dn[3];
    QRotInv(d.chQ, d.upX[sd], ln); QRotInv(d.chR, d.upR[sd], lr); QRotInv(d.chR, down, dn);
    return std::clamp((AngleOf(ln, dn) - AngleOf(lr, dn)) / 1.4f, 0.0f, 1.0f);
}
// (08/11, Agustin: "deberias ... hacer que el dll busque esos momentos especificos") MOMENTOS DE LA PIERNA, una vez por cuadro y por
// personaje conocido. Con la rodilla (flexion medida en los huesos, su velocidad) y el movimiento del personaje (velocidad,
// aceleracion en el piso, velocidad vertical) se reconoce que esta haciendo cada pierna y que grupo trabaja:
//   1 apoyo    corriendo, rodilla 15..40 grados y casi quieta          -> cuadriceps (aguanta el peso) y gemelo
//   2 empuje   corriendo, la rodilla se estira con la pierna abajo      -> cuadriceps, gemelo al maximo (despegue)
//   3 vuelo    rodilla doblada estirandose rapido (final del vuelo)     -> isquios frenan la canilla
//   4 frenada  el personaje desacelera fuerte                           -> cuadriceps (excentrico) e isquios
//   5 arranque el personaje acelera fuerte                              -> cuadriceps y gemelo
//   6 patada   rodilla cargada (> 55 %) que se estira muy rapido        -> cuadriceps al maximo, despues isquios frenan
//   7 salto    sube rapido                                              -> gemelo y cuadriceps
//   8 caida    venia bajando y frena de golpe (aterrizaje)              -> cuadriceps
// La tension sube rapido (50 ms) y baja despacio (0.3 s). Va a los huesos del muslo y la pantorrilla (DynAdd) y a la tabla t123
// de los shaders (pes_limbs.hlsli PesLegActDll): el bulto, el relieve, la aspereza (SRM) y la translucidez (TRM) de cada grupo.
static const char* const kMomName[] = { "quieta", "apoyo", "empuje", "vuelo", "frenada", "arranque", "patada", "salto", "caida" };
static std::atomic<unsigned> s_momCnt[9];
static float KneeFlex(const DynState& d, int sd);
// (08/11 b, Agustin: "que lo haga con los brazos") MOMENTOS DEL BRAZO, igual que la pierna:
//   1 balanceo   corriendo, el codo ~90 grados va y viene                 -> biceps sostiene, triceps al estirar
//   2 empuje     brazo adelante/afuera que se estira con fuerza (forcejeo, -> triceps, deltoides, antebrazo
//                aguantar al rival, cubrir la pelota)
//   3 arriba     brazo levantado (cabezazo, salto, festejo, reclamo)       -> deltoides, triceps si esta estirado
//   4 lanzamiento brazo arriba que baja rapido con el codo estirandose     -> triceps y deltoides al maximo (saque de banda, arquero)
//   5 puno       el codo se dobla muy rapido (festejo, furia)              -> biceps y antebrazo al maximo
//   6 caida      aterrizaje o caida con el brazo estirado                  -> triceps y deltoides
//   7 arranque   aceleracion fuerte (los brazos tiran)                     -> biceps y deltoides
static const char* const kArmMomName[] = { "quieto", "balanceo", "empuje", "arriba", "lanzamiento", "puno", "caida", "arranque" };
static std::atomic<unsigned> s_armMomCnt[8];
static float ElbowFlex(const DynState& d, int sd);
static float ArmRaise(const DynState& d, int sd);
static void ArmMoments(DynState& d, float dt, float run, float accel, float landK) {
    for (int sd = 0; sd < 2; sd++) {
        const bool ok = d.upOk[sd] && d.foOk[sd];
        const float e = ok ? ElbowFlex(d, sd) : 0.0f, r = ok ? ArmRaise(d, sd) : 0.0f;
        const float evRaw = ok ? std::clamp((e - d.ef[sd]) / dt, -30.0f, 30.0f) : 0.0f, rvRaw = ok ? std::clamp((r - d.ar[sd]) / dt, -30.0f, 30.0f) : 0.0f;
        d.ef[sd] = e; d.ar[sd] = r;
        d.ev[sd] += (evRaw - d.ev[sd]) * (1.0f - expf(-dt / 0.04f));
        d.rv[sd] += (rvRaw - d.rv[sd]) * (1.0f - expf(-dt / 0.04f));
        const float ev = d.ev[sd], rv = d.rv[sd];
        if (r > d.rWind[sd] || d.rWindT[sd] <= 0.0f) { d.rWind[sd] = r; d.rWindT[sd] = 0.5f; } else d.rWindT[sd] -= dt;   // brazo arriba reciente
        float m[8] = {};
        m[1] = run * std::clamp((e - 0.25f) / 0.35f, 0.0f, 1.0f) * (1.0f - std::clamp((r - 0.5f) / 0.3f, 0.0f, 1.0f));
        m[2] = std::clamp((r - 0.2f) / 0.3f, 0.0f, 1.0f) * std::clamp((-ev - 1.5f) / 3.0f, 0.0f, 1.0f) * std::clamp(0.4f + d.ex + (1.0f - run), 0.0f, 1.0f);
        m[3] = std::clamp((r - 0.55f) / 0.3f, 0.0f, 1.0f);
        m[4] = std::clamp((d.rWind[sd] - 0.65f) / 0.2f, 0.0f, 1.0f) * std::clamp((-rv - 2.5f) / 3.0f, 0.0f, 1.0f) * std::clamp(0.3f + std::clamp(-ev / 3.0f, 0.0f, 1.0f), 0.0f, 1.0f);
        m[5] = std::clamp((ev - 4.0f) / 4.0f, 0.0f, 1.0f) * std::clamp(0.3f + d.ex + r, 0.0f, 1.0f);
        m[6] = landK * std::clamp(1.0f - e * 1.5f, 0.0f, 1.0f);
        m[7] = accel;
        const float bal = m[1];
        float bi = 0.08f + 0.08f * d.ex, tr = 0.06f + 0.06f * d.ex, de = 0.06f + 0.06f * d.ex, fo = 0.08f + 0.10f * d.ex;   // tono base
        bi = (std::max)({ bi, 0.45f * bal + 0.25f * bal * std::clamp(ev / 3.0f, 0.0f, 1.0f), 0.30f * m[2], 1.00f * m[5], 0.60f * m[7] });
        tr = (std::max)({ tr, 0.40f * bal * std::clamp(-ev / 3.0f, 0.0f, 1.0f), 0.90f * m[2], 0.55f * m[3] * (1.0f - e), 1.00f * m[4], 0.85f * m[6] });
        de = (std::max)({ de, 0.30f * bal, 0.70f * m[2], 0.80f * m[3], 0.95f * m[4], 0.70f * m[6], 0.55f * m[7] });
        fo = (std::max)({ fo, 0.25f * bal, 0.75f * m[2], 0.50f * m[4], 0.90f * m[5], 0.55f * m[6] });
        const float tgt[4] = { std::clamp(bi, 0.0f, 1.0f), std::clamp(tr, 0.0f, 1.0f), std::clamp(de, 0.0f, 1.0f), std::clamp(fo, 0.0f, 1.0f) };
        for (int g = 0; g < 4; g++) { const float tau = tgt[g] > d.aact[sd][g] ? 0.05f : 0.30f; d.aact[sd][g] += (tgt[g] - d.aact[sd][g]) * (1.0f - expf(-dt / tau)); }
        int best = 0; float bv = 0.35f;
        for (int q = 1; q < 8; q++) if (m[q] > bv) { bv = m[q]; best = q; }
        if (best != d.amom[sd] && best) s_armMomCnt[best].fetch_add(1, std::memory_order_relaxed);
        d.amom[sd] = best;
    }
}
// (20/12 c tc7k1c, Agustin: "la inercia ni el sss ni un monton de cosas parece que funcionan") TENSION POR LA POSE, la del visor
// (tools/fox/piernas/visor_web/animar.py clip() + posar()). Antes la tension salia solo de la velocidad / aceleracion del personaje en el
// piso: en el Editar (la animacion en el lugar) y en todo lo que no traslada al personaje quedaba en el tono base (0.10 / 0.08 / 0.12
// en toda la prueba del 20/12) y los grupos, la contraccion, la aspereza / translucidez y el rebote mas duro no hacian nada.
//   apoyo = tobillo cerca del piso; atras / adelante = tobillo detras / delante de la cadera; fl = rodilla en grados.
//   cuadriceps 0.12 + 0.88 apoyo (1 - 0.35 atras) + 0.30 adelante en el aire con la rodilla poco doblada
//   isquios    0.12 + 0.55 adelante en el aire + 0.50 apoyo sin ir atras + 0.35 rodilla muy doblada
//   gemelo     0.10 + 0.25 apoyo + 0.75 apoyo con el tobillo atras (despegue)
// por el esfuerzo como el visor: x (0.25 + 1.05 esfuerzo) (1 - 0.8 reposo), esfuerzo y reposo por la velocidad del tobillo en el modelo.
static float PoseSm(float a, float b, float x) { const float t = std::clamp((x - a) / (b - a), 0.0f, 1.0f); return t * t * (3.0f - 2.0f * t); }
static bool LegPoint(const DynState& d, int sd, int hu, const float* p, float* o) {
    if (!d.thOk[sd] || !d.shOk[sd]) return false;
    const float xs = sd == 0 ? 1.0f : -1.0f;
    const float pr[3] = { xs * p[0], p[1], p[2] };
    float r[3] = { pr[0] - (hu ? d.shRt[sd][0] : d.thRt[sd][0]), pr[1] - (hu ? d.shRt[sd][1] : d.thRt[sd][1]), pr[2] - (hu ? d.shRt[sd][2] : d.thRt[sd][2]) }, t0[3], t1[3];
    QRotInv(hu ? d.shRq[sd] : d.thRq[sd], r, t0); QRot(hu ? d.shQ[sd] : d.thQ[sd], t0, t1);
    for (int c = 0; c < 3; c++) o[c] = (hu ? d.shP[sd][c] : d.thP[sd][c]) + t1[c];
    return true;
}
static void LegPoseAct(DynState& d, float dt, float out[2][3]) {
    for (int sd = 0; sd < 2; sd++) out[sd][0] = out[sd][1] = out[sd][2] = 0.0f;
    float ank[2][3], hip[2][3]; bool ok[2];
    for (int sd = 0; sd < 2; sd++) ok[sd] = LegPoint(d, sd, 1, kLegTob, ank[sd]) && LegPoint(d, sd, 0, kLegCad, hip[sd]);
    if (!ok[0] && !ok[1]) { d.pAnkOk[0] = d.pAnkOk[1] = 0; d.pFloorOk = 0; return; }
    float lo = 1e9f; for (int sd = 0; sd < 2; sd++) if (ok[sd]) lo = (std::min)(lo, ank[sd][1]);
    d.pFloor = d.pFloorOk ? (std::min)(lo, d.pFloor + 0.05f * dt) : lo; d.pFloorOk = 1;   // el piso sube despacio (saltos), baja enseguida
    for (int sd = 0; sd < 2; sd++) {
        if (!ok[sd]) { d.pAnkOk[sd] = 0; continue; }
        // (20/12 d, Agustin: "soluciona esos posibles errores") velocidad del tobillo RESPECTO DE SU CADERA (el balanceo del cuerpo entero
        // y el temblor de la animacion parada no cuentan) con zona muerta de 0.25 m/s: parado quieto el esfuerzo queda en 0 y el reposo en 1
        float rel[3]; for (int c = 0; c < 3; c++) rel[c] = ank[sd][c] - hip[sd][c];
        float v = 0.0f;
        if (d.pAnkOk[sd]) { float dd = 0.0f; for (int c = 0; c < 3; c++) dd += (rel[c] - d.pAnk[sd][c]) * (rel[c] - d.pAnk[sd][c]); v = (std::min)(sqrtf(dd) / dt, 12.0f); v = (std::max)(0.0f, v - 0.25f); }
        d.pAnkSpd[sd] = d.pAnkOk[sd] ? d.pAnkSpd[sd] + (v - d.pAnkSpd[sd]) * (1.0f - expf(-dt / 0.6f)) : 0.0f;
        memcpy(d.pAnk[sd], rel, sizeof rel); d.pAnkOk[sd] = 1;
        const float hz = 0.5f * ((ok[0] ? hip[0][2] : hip[1][2]) + (ok[1] ? hip[1][2] : hip[0][2]));   // cadera = medio de las dos
        const float dz = ank[sd][2] - hz, fl = KneeFlex(d, sd) * 1.7f * 57.2958f;
        const float apoyo = 1.0f - PoseSm(0.015f, 0.075f, ank[sd][1] - d.pFloor), atras = PoseSm(0.0f, 0.22f, -dz), adel = PoseSm(0.05f, 0.30f, dz);
        const float q = 0.12f + 0.88f * apoyo * (1.0f - 0.35f * atras) + 0.30f * adel * (1.0f - apoyo) * (1.0f - PoseSm(40.0f, 90.0f, fl));
        const float h = 0.12f + 0.55f * adel * (1.0f - apoyo) + 0.50f * apoyo * (1.0f - atras) + 0.35f * PoseSm(70.0f, 125.0f, fl);
        const float c = 0.10f + 0.25f * apoyo + 0.75f * apoyo * PoseSm(-0.06f, 0.16f, -dz);
        const float sp = 0.5f * ((d.pAnkOk[0] ? d.pAnkSpd[0] : 0.0f) + (d.pAnkOk[1] ? d.pAnkSpd[1] : 0.0f));
        const float ef = std::clamp((sp - 0.4f) / 2.6f, 0.0f, 1.0f), reposo = 1.0f - std::clamp((sp - 0.15f) / 0.6f, 0.0f, 1.0f);
        const float k = (0.25f + 1.05f * ef) * (1.0f - 0.8f * reposo);
        out[sd][0] = std::clamp(q * k, 0.0f, 1.0f); out[sd][1] = std::clamp(h * k, 0.0f, 1.0f); out[sd][2] = std::clamp(c * k, 0.0f, 1.0f);
    }
}
static void LegMoments(float dt) {
    if (dt <= 0.0f) return;
    for (int i = 0; i < kCharSlots; i++) {
        DynState& d = s_dyn[i];
        if (!s_slotAlive[i] || !d.posOk) { memset(d.act, 0, sizeof d.act); memset(d.aact, 0, sizeof d.aact); d.mom[0] = d.mom[1] = d.amom[0] = d.amom[1] = 0; continue; }
        const float run = std::clamp((d.spd - 1.5f) / 4.5f, 0.0f, 1.0f);
        const float brake = std::clamp((-d.acc - 2.5f) / 5.0f, 0.0f, 1.0f), accel = std::clamp((d.acc - 2.5f) / 5.0f, 0.0f, 1.0f);
        const float jump = std::clamp((d.vy - 1.0f) / 2.0f, 0.0f, 1.0f);
        // aterrizaje: venia cayendo (< -1.5 m/s) y la velocidad vertical se corta
        if (d.vy < -1.5f) d.land = 1.0f; else if (d.land > 0.5f && d.vy > -0.4f) d.land = 0.45f; else d.land = (std::max)(0.0f, d.land - dt / 0.35f);
        const float landK = d.land < 0.5f ? std::clamp(d.land / 0.45f, 0.0f, 1.0f) : 0.0f;
        ArmMoments(d, dt, run, accel, landK);
        float pa[2][3]; LegPoseAct(d, dt, pa);   // (20/12 c) tension por la pose (visor)
        for (int sd = 0; sd < 2; sd++) {
            const bool ok = d.thOk[sd] && d.shOk[sd];
            const float k = ok ? KneeFlex(d, sd) : 0.0f;
            const float kvRaw = ok ? std::clamp((k - d.kf[sd]) / dt, -30.0f, 30.0f) : 0.0f;   // 1/s: + dobla, - estira
            d.kf[sd] = k; d.kv[sd] += (kvRaw - d.kv[sd]) * (1.0f - expf(-dt / 0.04f));
            const float kv = d.kv[sd];
            if (k > d.kWind[sd] || d.kWindT[sd] <= 0.0f) { d.kWind[sd] = k; d.kWindT[sd] = 0.45f; } else d.kWindT[sd] -= dt;   // rodilla cargada reciente
            const float ext = std::clamp(-kv / 4.0f, 0.0f, 1.0f), stz = (k - 0.22f) / 0.16f, band = expf(-stz * stz);
            float m[9] = {};
            m[1] = run * band * (1.0f - std::clamp(fabsf(kv) / 3.0f, 0.0f, 1.0f));
            m[2] = run * ext * (k < 0.5f ? 1.0f : 0.3f);
            m[3] = std::clamp(-kv / 3.0f, 0.0f, 1.0f) * std::clamp((k - 0.35f) / 0.25f, 0.0f, 1.0f);
            m[4] = brake * std::clamp(0.4f + k, 0.0f, 1.0f);
            m[5] = accel;
            m[6] = std::clamp((-kv - 5.0f) / 4.0f, 0.0f, 1.0f) * std::clamp((d.kWind[sd] - 0.55f) / 0.2f, 0.0f, 1.0f);
            m[7] = jump; m[8] = landK;
            float qa = 0.10f + 0.10f * d.ex, ha = 0.08f + 0.08f * d.ex, ca = 0.12f + 0.10f * d.ex;   // tono base (mas con agitacion)
            qa = (std::max)({ qa, 0.65f * m[1], 0.85f * m[2], 0.80f * m[4], 0.70f * m[5], 1.00f * m[6], 0.60f * m[7], 0.95f * m[8] });
            ha = (std::max)({ ha, 0.85f * m[3], 0.55f * m[4], 0.45f * m[6] + 0.5f * m[3], 0.35f * m[5] });
            ca = (std::max)({ ca, 0.45f * m[1], 1.00f * m[2], 0.80f * m[5], 0.95f * m[7], 0.50f * m[8] });
            qa = (std::max)(qa, pa[sd][0]); ha = (std::max)(ha, pa[sd][1]); ca = (std::max)(ca, pa[sd][2]);   // (20/12 c) la pose (visor)
            const float tgt[3] = { std::clamp(qa, 0.0f, 1.0f), std::clamp(ha, 0.0f, 1.0f), std::clamp(ca, 0.0f, 1.0f) };
            for (int g = 0; g < 3; g++) { const float tau = tgt[g] > d.act[sd][g] ? 0.05f : 0.30f; d.act[sd][g] += (tgt[g] - d.act[sd][g]) * (1.0f - expf(-dt / tau)); }
            int best = 0; float bv = 0.35f;
            for (int q = 1; q < 9; q++) if (m[q] > bv) { bv = m[q]; best = q; }
            if (best != d.mom[sd] && best) s_momCnt[best].fetch_add(1, std::memory_order_relaxed);
            d.mom[sd] = best;
        }
    }
}
// (20/12 vcc50i, Agustin: "el rebote muscular ... mas grupos musculares, mas acompanamiento", "el rebote no entiende de movimiento: la
// pierna movida a la derecha no rebota para abajo sino para el costado"; 20/12 05:27 "leen las animaciones, el movimiento como en el
// visor, el funcionamiento tiene que ser muy similar al visor") REBOTE DE LA PIERNA, el mismo del visor (index.html rebote()):
// 12 masas por pierna, una por musculo, cada una en SU lugar del hueso (adelante, atras, adentro, afuera; kMasas), asi un giro de la
// pierna mueve distinto al de adelante y al de atras. Cada una es un resorte (su frecuencia, mas dura con su grupo tenso: x (1 + 0.9 act))
// que recibe la aceleracion de su lugar (posicion del hueso en el modelo + la vertical del personaje: aterrizajes) y se arrastra con sus
// vecinos (0.35). Pasos de 1/480 s como el visor. Salida: sin el 70 % de lo que va a lo largo del hueso (la carne esta agarrada por los
// tendones), x (1 - 0.55 act) (tenso se mueve menos), ganancia 0.22 x (1 + 0.6 reposo) (la carne floja se sacude mas), tope 11 mm.
// Reloj: el de UpdateDynamics (partido / repeticion al ritmo de la z). Repeticion para atras o cuadro a mano (s_dynRev): la pose nueva sin
// aceleracion y el resorte se apaga suave, como el visor con dtA <= 0. Sin medida nueva del esqueleto no avanza (junta el tiempo).
static void LegSprings(float dt) {
    if (PdOn()) return;   // (23/12) con la fila 878 el rebote lo hace LegDin (16 masas, solo jugadores en pantalla)
    for (int i = 0; i < kCharSlots; i++) {
        DynState& d = s_dyn[i];
        const bool alive = s_slotAlive[i] && d.posOk;
        float ay = 0.0f;   // vertical del personaje (m/s2)
        if (!alive) d.jVy = 0.0f;
        else if (dt > 0.0f) { ay = s_dynRev ? 0.0f : std::clamp((d.vy - d.jVy) / dt, -40.0f, 40.0f); d.jVy = d.vy; }
        for (int sd = 0; sd < 2; sd++) {
            const unsigned seq = d.thSeq[sd] + 7u * d.shSeq[sd];
            auto reset = [&]() { d.jOk[sd] = 0; memset(d.jX[sd], 0, sizeof d.jX[sd]); memset(d.jV[sd], 0, sizeof d.jV[sd]); memset(d.jJ[sd], 0, sizeof d.jJ[sd]); d.jAcc[sd] = 0.0f; };
            if (!alive || !d.thOk[sd] || !d.shOk[sd]) { reset(); d.jSeq[sd] = seq; continue; }
            if (dt <= 0.0f) continue;
            d.jAcc[sd] += dt;
            if (seq == d.jSeq[sd]) { if (d.jAcc[sd] > 0.3f) reset(); continue; }   // mismo esqueleto que antes: se junta el tiempo
            d.jSeq[sd] = seq;
            const float h = (std::min)(d.jAcc[sd], 0.1f); d.jAcc[sd] = 0.0f;
            const float L = sqrtf((d.shP[sd][0] - d.thP[sd][0]) * (d.shP[sd][0] - d.thP[sd][0]) + (d.shP[sd][1] - d.thP[sd][1]) * (d.shP[sd][1] - d.thP[sd][1]) + (d.shP[sd][2] - d.thP[sd][2]) * (d.shP[sd][2] - d.thP[sd][2]));
            if (L < 0.25f || L > 0.75f) { reset(); continue; }   // medida rara (muslo de 25 a 75 cm)
            // tension de los 5 grupos (como el visor posar(): canilla y aductores salen de los otros; acompanamiento = PesLegSyn)
            float A[5]; { const float q = d.act[sd][0], hh = d.act[sd][1], g = d.act[sd][2];
                A[0] = (std::min)(1.0f, (std::max)(q, 0.30f * hh + 0.15f * g)); A[1] = (std::min)(1.0f, (std::max)(hh, 0.30f * q + 0.30f * g));
                A[2] = (std::min)(1.0f, (std::max)(g, 0.25f * hh + 0.15f * q));
                A[3] = (std::max)((std::min)(1.0f, 0.2f + 0.55f * hh + 0.2f * (1.0f - g)), 0.25f * A[2]);
                A[4] = (std::max)((std::min)(1.0f, 0.12f + 0.55f * (std::max)(q, hh)), 0.3f * (std::max)(A[0], A[1])); }
            // reposo: tension promedio de ~1.2 s baja (parado, manos en las rodillas) -> la carne floja se sacude mas
            { const float em = (std::max)({ d.act[sd][0], d.act[sd][1], d.act[sd][2] });
              d.jEm[sd] = d.jOk[sd] ? d.jEm[sd] + (em - d.jEm[sd]) * (1.0f - expf(-h / 1.2f)) : em; }
            const float reposo = 1.0f - std::clamp((d.jEm[sd] - 0.10f) / 0.22f, 0.0f, 1.0f);
            // lugar de cada masa ahora: punto de reposo (visor) llevado por su hueso, p = t_ahora + q_ahora * q_reposo^-1 * (p_reposo - t_reposo)
            const float xs = sd == 0 ? 1.0f : -1.0f;
            float y[12][3], ejeM[3], ejeP[3];
            auto mover = [&](int hu, const float* pr, float* o) {
                float r[3] = { pr[0] - (hu ? d.shRt[sd][0] : d.thRt[sd][0]), pr[1] - (hu ? d.shRt[sd][1] : d.thRt[sd][1]), pr[2] - (hu ? d.shRt[sd][2] : d.thRt[sd][2]) }, t0[3], t1[3];
                QRotInv(hu ? d.shRq[sd] : d.thRq[sd], r, t0); QRot(hu ? d.shQ[sd] : d.thQ[sd], t0, t1);
                for (int c = 0; c < 3; c++) o[c] = (hu ? d.shP[sd][c] : d.thP[sd][c]) + t1[c]; };
            for (int k = 0; k < 12; k++) {
                const LegMasa& M = kMasas[k]; const float* a = M.hu ? kLegRod : kLegCad; const float* b = M.hu ? kLegTob : kLegRod;
                const float pr[3] = { xs * (a[0] + M.t * (b[0] - a[0]) + M.dx), a[1] + M.t * (b[1] - a[1]), a[2] + M.t * (b[2] - a[2]) + M.dz };
                mover(M.hu, pr, y[k]);
            }
            { float c0[3], c1[3], c2[3]; const float pc[3] = { xs * kLegCad[0], kLegCad[1], kLegCad[2] }, pk[3] = { xs * kLegRod[0], kLegRod[1], kLegRod[2] }, pt[3] = { xs * kLegTob[0], kLegTob[1], kLegTob[2] };
              mover(0, pc, c0); mover(0, pk, c1); for (int c = 0; c < 3; c++) ejeM[c] = c1[c] - c0[c];
              mover(1, pk, c1); mover(1, pt, c2); for (int c = 0; c < 3; c++) ejeP[c] = c2[c] - c1[c];
              for (float* e : { ejeM, ejeP }) { const float n = sqrtf(e[0] * e[0] + e[1] * e[1] + e[2] * e[2]); if (n > 1e-6f) for (int c = 0; c < 3; c++) e[c] /= n; } }
            float (*X)[3] = d.jX[sd]; float (*V)[3] = d.jV[sd]; float (*P)[3] = d.jP[sd]; float (*Pv)[3] = d.jPv[sd];
            if (!d.jOk[sd]) { memcpy(P, y, sizeof y); memset(Pv, 0, sizeof d.jPv[sd]); memset(X, 0, sizeof d.jX[sd]); memset(V, 0, sizeof d.jV[sd]); memset(d.jJ[sd], 0, sizeof d.jJ[sd]); d.jOk[sd] = 1; continue; }
            if (s_dynRev) {   // repeticion para atras o cuadro a mano: el resorte no recibe golpes (la animacion al reves no es fisica); se apaga suave y sigue la pose
                memcpy(P, y, sizeof y); memset(Pv, 0, sizeof d.jPv[sd]);
                const float kd = expf(-h / 0.12f); for (int k = 0; k < 12; k++) for (int c = 0; c < 3; c++) { X[k][c] *= kd; V[k][c] *= kd; d.jJ[sd][k][c] *= kd; }
                continue; }
            float Ac[12][3]; bool cut = false;
            for (int k = 0; k < 12 && !cut; k++) { float v2 = 0.0f; for (int c = 0; c < 3; c++) { const float v = (y[k][c] - P[k][c]) / h; v2 += v * v; } if (v2 > 15.0f * 15.0f) cut = true; }
            if (cut) { memcpy(P, y, sizeof y); memset(Pv, 0, sizeof d.jPv[sd]); continue; }   // corte de animacion
            for (int k = 0; k < 12; k++) for (int c = 0; c < 3; c++) {
                const float v = (y[k][c] - P[k][c]) / h; Ac[k][c] = std::clamp((v - Pv[k][c]) / h, -150.0f, 150.0f); P[k][c] = y[k][c]; Pv[k][c] = v; }
            for (int k = 0; k < 12; k++) Ac[k][1] += ay;
            float act[12], W[12];
            for (int k = 0; k < 12; k++) { act[k] = (std::min)(1.0f, A[kMasas[k].gr]); W[k] = 6.2831853f * kMasas[k].hz * (1.0f + 0.9f * act[k]); }
            const int n = (std::min)(48, (std::max)(1, (int)ceilf(h * 480.0f))); const float hs = h / (float)n;
            for (int it = 0; it < n; it++) {
                float xa[12][3]; memcpy(xa, X, sizeof xa);
                for (int k = 0; k < 12; k++) { const LegMasa& M = kMasas[k];
                    for (int c = 0; c < 3; c++) { float cp = 0.0f; for (int j = 0; j < M.nv; j++) cp += xa[M.vec[j]][c] - xa[k][c];
                        const float acc = -W[k] * W[k] * X[k][c] - 2.0f * M.z * W[k] * V[k][c] - Ac[k][c] + 0.35f * W[k] * W[k] * cp / (float)M.nv;   // el vecino lo arrastra
                        V[k][c] += acc * hs; X[k][c] += V[k][c] * hs; } }
            }
            const float g = 0.22f * (1.0f + 0.6f * reposo);
            for (int k = 0; k < 12; k++) {
                const float* ej = kMasas[k].hu ? ejeP : ejeM; const float al = 0.70f * (X[k][0] * ej[0] + X[k][1] * ej[1] + X[k][2] * ej[2]), m = 1.0f - 0.55f * act[k];
                for (int c = 0; c < 3; c++) d.jJ[sd][k][c] = std::clamp((X[k][c] - al * ej[c]) * m * g, -0.011f, 0.011f);
            }
        }
    }
}
// (23/12 vcc50i, Agustin: "el calculo de esfuerzo deberia tener rendimiento es decir que solo se calculen los jugadores en pantalla ... y
// deberia considerar por pierna como hace el visor", "en reposo deberia tenerlo en cuenta", "tenemos que usar el mod con los musculos de
// ahora", "este apagado y encendido tiene que ser rapido casi sin que se note") ESFUERZO POR PIERNA COMO EL VISOR, fila 878:
//   x 1 = prendido (0 = lo de antes: LegPoseAct + LegSprings, para comparar en vivo)
//   y 1 = solo los jugadores que se ven en pantalla (0 = todos)
//   z alto minimo del jugador en pantalla, en px a 1080 (0 = 50); sale recien con el 80 % (sin parpadeo en el borde)
//   w tope de jugadores a la vez (0 = sin tope); quedan los mas grandes en pantalla
// Cuentas: piernadin.h (la dinamica() del visor en tiempo real: peso repartido por pie, momentos de cadera / rodilla / tobillo de cada
// pierna, 16 musculos, largo, reposo, 16 masas de carne y golpe de la pisada), probadas contra el visor en tools/pruebas/esfuerzo.
// Quien: los pies y la cabeza del personaje (su nodo y 1.85 m arriba) con la matriz de la camara del cuadro (g_camPV); entra si se ve
// (con margen) y mide z px o mas. Camara sin leer (mas de 0.5 s) = todos. El que entra arranca en el acto: el primer paso no usa
// aceleraciones (peso parado), y su peso sube 0 -> 1 en 0.15 s (y baja igual al salir), asi no hay salto. El que no esta elegido no se
// calcula: queda con la tension barata de LegMoments y sin rebote.
// Para el shader de hoy: los 3 grupos salen de los 16 musculos (el mayor de cada grupo) y las 12 masas viejas de las 12 primeras nuevas
// (mismo orden), con el tope viejo de 11 mm. Los 16 enteros van en las filas nuevas de la tabla (EffortPresent).
static bool PdCamRead(float M[16]) {
    for (int tries = 0; tries < 3; tries++) { const unsigned a = g_camSeq.load(std::memory_order_acquire); if (a & 1u) continue;
        for (int i = 0; i < 16; i++) M[i] = g_camPV[i].load(std::memory_order_relaxed);
        if (g_camSeq.load(std::memory_order_acquire) == a) return a != 0 && Now() - g_camT.load(std::memory_order_relaxed) < 0.5; }
    return false;
}
static bool PdScreen(const float* M, const float* pos, float& px) {
    const float hd[3] = { pos[0], pos[1] + 1.85f, pos[2] }; float c[2][3];
    for (int k = 0; k < 2; k++) { const float* w = k ? hd : pos;
        c[k][0] = M[0] * w[0] + M[1] * w[1] + M[2] * w[2] + M[3]; c[k][1] = M[4] * w[0] + M[5] * w[1] + M[6] * w[2] + M[7]; c[k][2] = M[12] * w[0] + M[13] * w[1] + M[14] * w[2] + M[15]; }
    const bool f0 = c[0][2] > 0.05f, f1 = c[1][2] > 0.05f;
    if (!f0 && !f1) { px = 0.0f; return false; }              // detras de la camara
    if (!f0 || !f1) { px = 4000.0f; return true; }            // cruza el plano de la camara: esta encima
    const float x0 = c[0][0] / c[0][2], y0 = c[0][1] / c[0][2], x1 = c[1][0] / c[1][2], y1 = c[1][1] / c[1][2];
    px = fabsf(y1 - y0) * 540.0f;
    const float my = 1.15f, mx = 1.15f + 0.30f * fabsf(y1 - y0);   // margen: el cuerpo es ancho y las piernas se abren
    return (std::min)(x0, x1) <= mx && (std::max)(x0, x1) >= -mx && (std::min)(y0, y1) <= my && (std::max)(y0, y1) >= -my;
}
// piel de un hueso desde lo que mide DynAdd: p_ahora = R p_reposo + T, R = giro(q_ahora) giro(q_reposo)^-1, T = t_ahora - R t_reposo
static void PdXf(const float* q, const float* rq, const float* t, const float* rt, pdin::M34& M) {
    for (int j = 0; j < 3; j++) { float e[3] = { 0, 0, 0 }, a[3], b[3]; e[j] = 1.0f; QRotInv(rq, e, a); QRot(q, a, b); M.m[j] = b[0]; M.m[4 + j] = b[1]; M.m[8 + j] = b[2]; }
    for (int r = 0; r < 3; r++) M.m[4 * r + 3] = t[r] - (M.m[4 * r] * rt[0] + M.m[4 * r + 1] * rt[1] + M.m[4 * r + 2] * rt[2]);
}
static void LegDin(float) {
    const float dt = s_pdDt;   // (24/12) tope 0.25 s: con el juego a menos de 10 imagenes por segundo el de 0.1 perdia tiempo
    if (!PdOn()) {
        if (s_pdWas) { for (PdSlot& p : s_pd) { p.w = 0.0f; p.run = p.sel = p.calc = false; } s_pdWas = false; s_pdN = s_pdSkip = 0;
            for (DynState& d : s_dyn) { d.jOk[0] = d.jOk[1] = 0; memset(d.jJ, 0, sizeof d.jJ); } }   // LegSprings arranca de cero
        return; }
    s_pdWas = true;
    const double t0 = Now();
    static double tPrev = 0; const float dtR = tPrev > 0 ? (float)std::clamp(t0 - tPrev, 0.0, 0.1) : 0.0f; tPrev = t0;
    const float* R = g_cfg.live[878];
    const float pxOn = R[2] > 0.5f ? std::clamp(R[2], 10.0f, 1000.0f) : 50.0f; const int cap = R[3] > 0.5f ? (int)(R[3] + 0.5f) : kCharSlots;
    float M[16]; const bool cam = R[1] > 0.5f && PdCamRead(M); s_pdCam = cam;
    static float px[kCharSlots]; static bool want[kCharSlots], alive[kCharSlots]; int nw = 0;
    for (int i = 0; i < kCharSlots; i++) {
        const DynState& d = s_dyn[i]; PdSlot& p = s_pd[i];
        alive[i] = s_slotAlive[i] && d.posOk && ((d.thOk[0] && d.shOk[0]) || (d.thOk[1] && d.shOk[1]));
        px[i] = 0.0f; want[i] = false;
        if (!alive[i]) continue;
        if (!cam) { want[i] = true; px[i] = 1000.0f; }   // sin camara o con "todos": todos
        else { float h = 0.0f; const bool vis = PdScreen(M, d.pos, h); px[i] = h; want[i] = vis && h >= (p.sel ? 0.8f * pxOn : pxOn); }
        if (want[i]) nw++;
    }
    while (nw > cap) { int lo = -1; for (int i = 0; i < kCharSlots; i++) if (want[i] && (lo < 0 || px[i] < px[lo])) lo = i; if (lo < 0) break; want[lo] = false; nw--; }
    const float* G = g_cfg.live[759]; float gan[4]; for (int c = 0; c < 4; c++) gan[c] = G[c] > 0.0f ? (std::min)(G[c], 2.0f) : 1.0f;
    int nc = 0, ns = 0, nfr = 0; float sfr = 0.0f;
    for (int i = 0; i < kCharSlots; i++) {
        DynState& d = s_dyn[i]; PdSlot& p = s_pd[i];
        if (!alive[i]) { p.w = 0.0f; p.run = p.sel = p.calc = false; p.pOk = 0; continue; }
        p.sel = want[i]; p.px = px[i];
        p.w = std::clamp(p.w + (p.sel ? dtR : -dtR) / 0.15f, 0.0f, 1.0f);
        if (!p.sel && p.w <= 0.0f) { p.run = p.calc = false; ns++; }
        else {
            if (!p.run) { pdin::Reset(p.st); memset(&p.out, 0, sizeof p.out); memset(p.post, 0, sizeof p.post); memset(p.carne, 0, sizeof p.carne);
                p.run = true; p.calc = false; p.seq = 0xffffffffu; p.acc = 0.0f; p.pOk = 0; }
            nc++;
            if (dt > 0.0f) {
                // el personaje en el mundo (su nodo): velocidad y aceleracion, sin cortes ni la repeticion para atras
                if (p.pOk && !s_dynRev) { float v[3], v2 = 0.0f; for (int c = 0; c < 3; c++) { v[c] = (d.pos[c] - p.pPrev[c]) / dt; v2 += v[c] * v[c]; }
                    if (v2 < 15.0f * 15.0f) { const float k = 1.0f - expf(-dt / 0.06f);
                        for (int c = 0; c < 3; c++) { const float a = p.pOk >= 2 ? std::clamp((v[c] - p.vW[c]) / dt, -30.0f, 30.0f) : 0.0f; p.aW[c] += (a - p.aW[c]) * k; p.vW[c] = v[c]; }
                        p.pOk = 2; }
                    else { memset(p.vW, 0, sizeof p.vW); memset(p.aW, 0, sizeof p.aW); p.pOk = 1; } }
                else { memset(p.vW, 0, sizeof p.vW); memset(p.aW, 0, sizeof p.aW); p.pOk = 1; }
                memcpy(p.pPrev, d.pos, sizeof p.pPrev);
                p.acc += dt;
                const unsigned seq = d.thSeq[0] + 7u * d.shSeq[0] + 31u * d.thSeq[1] + 217u * d.shSeq[1];
                if (seq == p.seq) { if (p.acc > 0.6f) p.run = p.calc = false; }   // el esqueleto dejo de medirse: de cero cuando vuelva
                else {
                    p.seq = seq; const float h = (std::min)(p.acc, 0.25f); p.acc = 0.0f;
                    pdin::In in{};
                    for (int sd = 0; sd < 2; sd++) {
                        bool ok = d.thOk[sd] && d.shOk[sd];
                        if (ok) { float l2 = 0.0f; for (int c = 0; c < 3; c++) l2 += (d.shP[sd][c] - d.thP[sd][c]) * (d.shP[sd][c] - d.thP[sd][c]); ok = l2 > 0.25f * 0.25f && l2 < 0.75f * 0.75f; }   // muslo de 25 a 75 cm
                        in.ok[sd] = ok;
                        if (ok) { PdXf(d.thQ[sd], d.thRq[sd], d.thP[sd], d.thRt[sd], in.th[sd]); PdXf(d.shQ[sd], d.shRq[sd], d.shP[sd], d.shRt[sd], in.sh[sd]); }
                    }
                    in.nodeY = d.pos[1]; in.sinFreno = kParamCount > 884 && g_cfg.live[884][1] > 0.5f;
                    if (void* node = s_slotInfo[i].node) {   // al espacio del modelo (los ejes del nodo en el mundo)
                        for (int c = 0; c < 3; c++) { float u[3] = { 0, 0, 0 }, e[3]; u[c] = 1.0f;
                            if (!CharNodeToWorld(node, u, e, false)) continue;
                            const float n2 = e[0] * e[0] + e[1] * e[1] + e[2] * e[2]; if (!(n2 > 0.25f && n2 < 4.0f)) continue;
                            in.aChar[c] = (p.aW[0] * e[0] + p.aW[1] * e[1] + p.aW[2] * e[2]) / n2; in.vChar[c] = (p.vW[0] * e[0] + p.vW[1] * e[1] + p.vW[2] * e[2]) / n2; } }
                    pdin::Step(p.st, in, h, s_dynRev, p.out); p.calc = in.ok[0] || in.ok[1];
                    for (int sd = 0; sd < 2; sd++) if (in.ok[sd]) { sfr += p.out.fr[sd]; nfr++; }
                    for (int sd = 0; sd < 2; sd++) { if (!in.ok[sd]) continue;
                        pdin::PostProc(p.out.act[sd], p.out.lar[sd], gan, 1.0f, p.post[sd]);
                        for (int k = 0; k < pdin::NM; k++) pdin::Carne(p.out.jig[sd][k], p.out.jgo[sd][k], p.out.eje[sd][k], 1.0f, 1.0f, p.carne[sd][k]); }
                }
            }
        }
        // a lo que lee el shader de hoy
        for (int sd = 0; sd < 2; sd++) {
            if (!p.run || !p.calc || !p.st.leg[sd].ok) { d.jOk[sd] = 0; memset(d.jJ[sd], 0, sizeof d.jJ[sd]); continue; }   // queda la tension de LegMoments
            const float* a = p.out.act[sd];
            const float g3[3] = { (std::min)(1.0f, (std::max)({ a[0], a[1], a[2] })), (std::min)(1.0f, (std::max)(a[4], a[5])), (std::min)(1.0f, (std::max)({ a[6], a[7], a[8] })) };
            for (int g = 0; g < 3; g++) d.act[sd][g] += (g3[g] - d.act[sd][g]) * p.w;
            for (int k = 0; k < 12; k++) { const float* c = p.carne[sd][k]; const float n = sqrtf(c[0] * c[0] + c[1] * c[1] + c[2] * c[2]), s = (n > 0.011f ? 0.011f / n : 1.0f) * p.w;
                for (int q = 0; q < 3; q++) d.jJ[sd][k][q] = c[q] * s; }
            d.jOk[sd] = 1;
        }
    }
    s_pdN = nc; s_pdSkip = ns; if (nfr) s_pdFr = sfr / (float)nfr;
    s_pdMs += ((float)((Now() - t0) * 1000.0) - s_pdMs) * 0.05f;
}
static int s_iArm = -2, s_iFore = -1, s_iThigh = -1, s_iKnee = -1, s_iPect = -1;
static void DynFindClasses() {
    if (s_iArm != -2) return;
    auto find = [](const char* n) { for (int i = 0; i < kN; i++) if (!strcmp(s_cls[i].name, n)) return i; return -1; };
    s_iFore = find("antebrazo"); s_iThigh = find("muslo"); s_iKnee = find("rodilla"); s_iPect = find("pectoral"); s_iArm = find("brazo");
}
static std::atomic<unsigned> s_dynMeas{0}, s_dynMeasFail{0};
static void DynAdd(int i, void* self, const float* a2, const void* skel, int slot, Fac& fc, EvalCtx& e) {
    DynFindClasses();
    const MusCls& C = s_cls[i];
    DynState& d = s_dyn[DynIndex(slot, skel)];
    EvalRead(i, self, a2, e);
    const Xf& rt = e.rt; void* targ = e.targ; const bool okT = e.okT; const float side = e.side;
    const int sd = side > 0.0f ? 0 : 1;
    // medicion: el destino de estas restricciones es el hueso principal del miembro (o el pecho)
    if (okT && (i == s_iArm || i == s_iFore || i == s_iThigh || i == s_iKnee || i == s_iPect)) {
        Xf cur{};
        if (CurXf(targ, cur)) {
            s_dynMeas.fetch_add(1, std::memory_order_relaxed);
            if (i == s_iPect) { memcpy(d.chQ, cur.q, sizeof d.chQ); memcpy(d.chR, rt.q, sizeof d.chR); d.chOk = 1; }
            else {
                float (*X)[3] = i == s_iArm ? d.upX : i == s_iFore ? d.foX : i == s_iThigh ? d.thX : d.shX;
                float (*R)[3] = i == s_iArm ? d.upR : i == s_iFore ? d.foR : i == s_iThigh ? d.thR : d.shR;
                volatile unsigned char* ok = i == s_iArm ? d.upOk : i == s_iFore ? d.foOk : i == s_iThigh ? d.thOk : d.shOk;
                XAxis(cur.q, X[sd]); XAxis(rt.q, R[sd]); ok[sd] = 1;
                if (i == s_iThigh) { memcpy(d.thP[sd], cur.t, 12); memcpy(d.thQ[sd], cur.q, 16); memcpy(d.thRq[sd], rt.q, 16); memcpy(d.thRt[sd], rt.t, 12); d.thSeq[sd] = d.thSeq[sd] + 1; }
                else if (i == s_iKnee) { memcpy(d.shP[sd], cur.t, 12); memcpy(d.shQ[sd], cur.q, 16); memcpy(d.shRq[sd], rt.q, 16); memcpy(d.shRt[sd], rt.t, 12); d.shSeq[sd] = d.shSeq[sd] + 1; }
            }
        } else s_dynMeasFail.fetch_add(1, std::memory_order_relaxed);
    }
    const float kc = s_dynK[0], b = d.breath, ex = d.ex;
    switch (C.mus) {
    // (08/11 b) brazo por la TENSION de cada grupo (ArmMoments): biceps adelante, triceps atras; antes solo el angulo del codo
    case M_ARM: if (kc > 0.0f) { const float bi = d.aact[sd][0], tr = d.aact[sd][1], fl = ElbowFlex(d, sd);
        fc.e += kc * (0.020f * fl + 0.065f * (std::max)(bi, 0.8f * tr)); fc.t[2] += kArmR * 0.5f * kc * (0.07f * bi + 0.015f * fl - 0.045f * tr); } break;
    case M_SLEEVE: if (kc > 0.0f && s_ropaOn) { const float bi = d.aact[sd][0], tr = d.aact[sd][1], fl = ElbowFlex(d, sd);
        fc.e += s_sleeveK * kc * (0.020f * fl + 0.065f * (std::max)(bi, 0.8f * tr)); fc.t[2] += s_sleeveK * kArmR * 0.5f * kc * (0.07f * bi + 0.015f * fl - 0.045f * tr); } break;
    // (08/11 j, costuras en la muneca / el tobillo) antebrazo y pantorrilla con el mismo tope que antes de los momentos (4 % y 3 %): el
    // hueso del antebrazo tambien pesa cerca de la muneca y la mano (otra malla) no lo sigue
    case M_FORE: if (kc > 0.0f) fc.e += kc * (0.010f * ElbowFlex(d, sd) + 0.030f * d.aact[sd][3]); break;
    case M_DELT: if (kc > 0.0f) fc.e += kc * (0.020f * ArmRaise(d, sd) + 0.060f * d.aact[sd][2]); break;
    case M_TRAP: if (kc > 0.0f) Push(fc, 0.0f, 1.0f, 0.0f, 0.006f * kc, (std::max)(ArmRaise(d, sd), d.aact[sd][2])); Push(fc, 0.0f, 1.0f, 0.0f, 0.5f * b * ex, 1.0f); break;
    // (08/11) muslo y pantorrilla por la TENSION de su grupo (LegMoments: apoyo, empuje, frenada, patada...), no solo por la rodilla
    // doblada (asi el muslo se hinchaba justo cuando el cuadriceps esta flojo). El cuadriceps corre el muslo hacia adelante, los isquios atras.
    case M_THIGH: if (kc > 0.0f) { const float k = KneeFlex(d, sd), qa = d.act[sd][0], ha = d.act[sd][1];
        fc.e += kc * (0.010f * k + 0.040f * (std::max)(qa, ha)); fc.t[2] += kThighR * 0.5f * kc * (0.05f * qa - 0.06f * ha - 0.02f * k); } break;
    case M_HEM: if (kc > 0.0f && s_ropaOn) { const float k = KneeFlex(d, sd), qa = d.act[sd][0], ha = d.act[sd][1];
        fc.e += 0.7f * kc * (0.010f * k + 0.040f * (std::max)(qa, ha)); fc.t[2] += 0.8f * kThighR * 0.5f * kc * (0.05f * qa - 0.06f * ha - 0.02f * k); } break;
    case M_CALF: if (kc > 0.0f) fc.e += kc * (0.008f * KneeFlex(d, sd) + 0.022f * d.act[sd][2]); break;
    case M_PECT: Push(fc, 0.10f, 0.35f, 1.0f, b, 1.0f); break;            // respiracion: el pecho sube y sale
    case M_CLAV: Push(fc, 0.0f, 1.0f, 0.6f, 0.8f * b, 1.0f); break;
    case M_RIB: Push(fc, 1.0f, 0.0f, 0.2f, 0.5f * b, 1.0f); break;       // las costillas se abren
    case M_LAT: Push(fc, 1.0f, 0.0f, -0.3f, 0.35f * b, 1.0f); break;
    case M_SCAP: Push(fc, 0.0f, 0.3f, -1.0f, 0.3f * b, 1.0f); break;
    case M_ABS: Push(fc, 0.0f, 0.0f, 1.0f, 0.45f * b, 1.0f); break;      // la panza acompana (diafragma)
    case M_BELLY: Push(fc, 0.0f, -0.10f, 1.0f, 0.55f * b, 1.0f); break;
    default: break;
    }
}
template<int I> static void __fastcall hk_Eval(void* self, void* a2, float* out) {
    s_orig[I](self, a2, out);
    const unsigned nc = s_calls[I].fetch_add(1, std::memory_order_relaxed);
    if (!self || !out) return;
    const int mus = s_cls[I].mus;
    Fac fc = s_fac[mus];
    if (mus == M_NECK) ExprBonesFrame(*(void* const volatile*)((const char*)self + 0x10));   // (01/11) expresiones por huesos: una vez por personaje y cuadro
    // por jugador: el esqueleto de la restriccion (+ 0x10) -> personaje -> sus factores (si tiene valores propios)
    const bool own = s_anyOwn.load(std::memory_order_relaxed), dyn = s_dynOn;
    void* skel = nullptr; int slot = -1;
    if (own || dyn || (nc & 255) == 0) {
        skel = *(void* const volatile*)((const char*)self + 0x10);
        slot = CharSlotForSkel(skel);
        if ((nc & 255) == 0) (slot >= 0 ? s_skHit : s_skMiss).fetch_add(1, std::memory_order_relaxed);
        if (own && slot >= 0 && s_slotUse[slot].load(std::memory_order_acquire)) fc = s_slotFac[slot][mus];
    }
    EvalCtx ec;   // (08/11) reposo y lado leidos una sola vez
    if (dyn) DynAdd(I, self, (const float*)a2, skel, slot, fc, ec);   // (26/10 b) contraccion y respiracion
    bool diag = s_diagCnt[I].load(std::memory_order_relaxed) < (s_cls[I].side == 0 ? 1 : 2);
    if (!diag && (!s_on || Idle(fc))) return;
    Apply(I, self, (const float*)a2, out, fc, diag, ec);
}
template<int... Is> struct HookList { static void* const v[sizeof...(Is)]; };
template<int... Is> void* const HookList<Is...>::v[sizeof...(Is)] = { (void*)&hk_Eval<Is>... };
static void* const* Hooks() {
    return HookList<0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31>::v;
}
static_assert(kN == 32, "la lista de ganchos tiene que tener una entrada por musculo");

static bool Readable(const void* p, size_t n) {
    MEMORY_BASIC_INFORMATION mi{};
    if (!p || !VirtualQuery(p, &mi, sizeof mi) || mi.State != MEM_COMMIT || (mi.Protect & (PAGE_NOACCESS | PAGE_GUARD))) return false;
    return (uintptr_t)p + n <= (uintptr_t)mi.BaseAddress + mi.RegionSize;
}

// ---------------------------------------------------------------- menu Fisico del juego (24/10)
// menu::MenuEditPlBodyPhysiqueSetting (Editar > Jugadores > Fisico): vtable 0x142708848 (COL 0x142cd5c40); [0] = 0x141fa9d60 es
// el paso por cuadro (comun a los menus de Editar; solo se cambia en la vtable de Fisico) y *(this + 0x78) + 0x50 = activo.
// Mientras esta en pantalla, Insert abre una ventana chica con la musculatura de ese jugador y abajo aparece un aviso.
static const uintptr_t kPhysVt = 0x142708848ull, kPhysCol = 0x142cd5c40ull, kPhysStep = 0x141fa9d60ull;
static const uintptr_t kBodyVt = 0x142704dd8ull, kBodyCol = 0x142cd50d8ull;   // menu::MenuEditPlBodySetting (el Fisico de Editar)
typedef void* (__fastcall* PhysStepFn)(void* self, void* a2, void* a3, void* a4);
static PhysStepFn o_physStep = nullptr;
static std::atomic<long long> s_physLast{0}, s_physEnter{0};   // QPC del ultimo paso activo / de la entrada
static long long Qpc() { LARGE_INTEGER q; QueryPerformanceCounter(&q); return q.QuadPart; }
static double QpcSec(long long d) { static LARGE_INTEGER f = [] { LARGE_INTEGER x; QueryPerformanceFrequency(&x); return x; }(); return (double)d / (double)f.QuadPart; }
static void* __fastcall hk_PhysStep(void* self, void* a2, void* a3, void* a4) {
    bool active = false;
    void* st = nullptr; unsigned char fl = 0;
    if (self && ReadPtr((const char*)self + 0x78, st) && SafeCopy(&fl, (const char*)st + 0x50, 1)) active = fl != 0;
    if (active) {
        long long now = Qpc(), last = s_physLast.load(std::memory_order_relaxed);
        if (!last || QpcSec(now - last) > 0.5) s_physEnter.store(now, std::memory_order_relaxed);
        s_physLast.store(now, std::memory_order_relaxed);
    }
    return o_physStep(self, a2, a3, a4);
}
bool MusclePhysiqueActive() { long long l = s_physLast.load(); return l && QpcSec(Qpc() - l) < 0.4; }
double MusclePhysiqueAge() { long long l = s_physLast.load(); return l ? QpcSec(Qpc() - l) : 1e9; }   // (24/10) segundos desde el ultimo paso activo del menu Fisico
double MusclePhysiqueSince() { long long e = s_physEnter.load(); return e ? QpcSec(Qpc() - e) : 1e9; }

static void Install() {
    s_tried = true;
    if (!g_cfg.motorPatch) { Log("musculatura: parches en memoria apagados (motor = 0)"); return; }
    HMODULE mod = GetModuleHandleW(nullptr);
    auto dos = (const IMAGE_DOS_HEADER*)mod; auto nt = (const IMAGE_NT_HEADERS64*)((const char*)mod + dos->e_lfanew);
    if ((uintptr_t)mod != 0x140000000ull || nt->FileHeader.TimeDateStamp != kStamp) { Log("musculatura: exe distinto, sin ganchos"); return; }
    std::string bad;
    if (!DiagOn(3)) Log("musculatura: huesos de musculo sin enganchar (w173 = 0, Diagnostico > Ganchos nuevos)");
    for (int i = 0; i < kN && DiagOn(3); i++) {
        void** vt = (void**)s_cls[i].vt;
        if (!Readable(vt - 1, 6 * sizeof(void*)) || (uintptr_t)vt[-1] != s_cls[i].col || (uintptr_t)vt[4] != s_cls[i].eval) { bad += std::string(" ") + s_cls[i].name; continue; }
        DWORD old = 0;
        if (!VirtualProtect(&vt[4], sizeof(void*), PAGE_READWRITE, &old)) { bad += std::string(" ") + s_cls[i].name + "(protect)"; continue; }
        s_orig[i] = (EvalFn)vt[4];
        InterlockedExchangePointer(&vt[4], Hooks()[i]);
        VirtualProtect(&vt[4], sizeof(void*), old, &old);
        s_ok++;
    }
    Log("musculatura v6: %d de %d huesos de musculo enganchados%s%s", s_ok, kN, bad.empty() ? "" : "; no coinciden:", bad.c_str());
    if (DiagOn(1)) {   // menus Fisico del juego (Editar > Jugadores > Fisico = MenuEditPlBodySetting; tambien MenuEditPlBodyPhysiqueSetting)
        int ok = 0;
        const uintptr_t vts[2][2] = { { kBodyVt, kBodyCol }, { kPhysVt, kPhysCol } };
        for (auto& v : vts) {
            void** vt = (void**)v[0]; DWORD old = 0;
            if (Readable(vt - 1, 2 * sizeof(void*)) && (uintptr_t)vt[-1] == v[1] && (uintptr_t)vt[0] == kPhysStep &&
                VirtualProtect(&vt[0], sizeof(void*), PAGE_READWRITE, &old)) {
                o_physStep = (PhysStepFn)kPhysStep;
                InterlockedExchangePointer(&vt[0], (void*)&hk_PhysStep);
                VirtualProtect(&vt[0], sizeof(void*), old, &old);
                ok++;
            }
        }
        Log("musculatura: menu Fisico del juego %s", ok ? "enganchado (Insert ahi = musculatura de ese jugador)" : "NO (vtable distinta)");
    }
    FisicoInstall();   // filas de musculatura dentro del menu Fisico del juego (fisico.cpp)
}

void MuscleHookPresent() {
    if (!s_tried) Install();
    if (!s_ok) return;
    UpdateFactors();
    FisicoHighlightPresent();   // (24/10) brillo que late sobre el musculo de la fila elegida (fisico.cpp)
    {   // entrada / salida del menu Fisico
        static bool s_was = false;
        bool a = MusclePhysiqueActive();
        if (a != s_was) { s_was = a; Log("musculatura: menu Fisico del juego %s", a ? "abierto" : "cerrado"); }
    }
    {   // diagnostico (una vez por clase y lado)
        static const char* kSrc[] = { "central", "constructor", "destino", "hombro", "hueso", "destino*", "pose" };
        int n = s_diagN.load();
        for (; s_diagLogged < n; s_diagLogged++) {
            const DiagRec& r = s_diag[s_diagLogged];
            char pe[32]; if (r.predErr < 0) snprintf(pe, sizeof pe, "-"); else snprintf(pe, sizeof pe, "%.1f mm", r.predErr * 1000.0f);
            Log("musculatura: reposo %s %s (lado por %s) | hueso %s t(%.4f %.4f %.4f) q(%.3f %.3f %.3f %.3f) s(%.3f %.3f %.3f) | destino %s t(%.4f %.4f %.4f) q(%.3f %.3f %.3f %.3f) | base t(%.4f %.4f %.4f) q(%.3f %.3f %.3f %.3f), base predicha err %s | ancla en el hueso (%.4f %.4f %.4f)",
                s_cls[r.cls].name, r.side > 0 ? "izq" : "der", kSrc[std::clamp(r.src, 0, 6)],
                r.okB ? "ok" : "ILEGIBLE", r.rb.t[0], r.rb.t[1], r.rb.t[2], r.rb.q[0], r.rb.q[1], r.rb.q[2], r.rb.q[3], r.rb.s[0], r.rb.s[1], r.rb.s[2],
                r.okT ? "ok" : "ILEGIBLE", r.rt.t[0], r.rt.t[1], r.rt.t[2], r.rt.q[0], r.rt.q[1], r.rt.q[2], r.rt.q[3],
                r.baseT[0], r.baseT[1], r.baseT[2], r.baseQ[0], r.baseQ[1], r.baseQ[2], r.baseQ[3], pe, r.u[0], r.u[1], r.u[2]);
        }
    }
    static double s_t = 0; static unsigned s_prev[kN] = {};
    double t = Now();
    if (s_t == 0) { s_t = t; for (int i = 0; i < kN; i++) s_prev[i] = s_calls[i].load(); return; }
    if (t - s_t < 30.0) return;
    unsigned total = 0; int active = 0; std::string quiet, prob; char b[96];
    for (int i = 0; i < kN; i++) {
        unsigned c = s_calls[i].load(), d = c - s_prev[i]; s_prev[i] = c; total += d;
        if (d) active++; else quiet += std::string(" ") + s_cls[i].name;
        unsigned nr = s_noRest[i].exchange(0), fr = s_far[i].exchange(0);
        if (nr || fr) { snprintf(b, sizeof b, " %s(sin reposo %u, lejos %u)", s_cls[i].name, nr, fr); prob += b; }
    }
    const float* A = g_cfg.live[164]; const float* B = g_cfg.live[165]; const float* C = g_cfg.live[166];
    const float* D = g_cfg.live[167]; const float* E = g_cfg.live[168]; const float* H = g_cfg.live[169];
    const float* N = g_cfg.live[170]; const float* Z = g_cfg.live[171];
    if (total)
        Log("musculatura (30 s, %s): %d de %d huesos evaluados, %.0f eval/s | general %.2f hombros %.2f (ancho %.2f) biceps %.2f triceps %.2f antebrazos %.2f pecho %.2f (alto %.2f) espalda %.2f (trapecio %.2f omoplatos %.2f dorsales %.2f baja %.2f) cuello %.2f abdominales %.2f oblicuos %.2f cintura %.2f panza %.2f gluteos %.2f caderas %.2f muslos %.2f (cuadriceps %.2f isquio %.2f aductores %.2f) rodillas %.2f pantorrillas %.2f, ropa %s, codos/rodillas %s%s%s%s%s",
            s_on ? "prendida" : "apagada", active, kN, total / (t - s_t), D[0], A[1], Z[3], A[2], A[3], B[0], B[1], N[1], B[2], D[1], D[2], D[3], E[0], N[0], E[1], E[2], Z[1], E[3],
            H[0], Z[2], B[3], H[1], H[2], H[3], Z[0], C[0], C[1] > 0.5f ? "si" : "no", N[2] > 0.5f ? "si" : "no",
            quiet.empty() ? "" : " | sin llamadas:", quiet.c_str(), prob.empty() ? "" : " | problemas:", prob.c_str());
    if (s_dynOn) {   // (26/10 b) musculos vivos: un personaje de muestra
        unsigned ms = s_dynMeas.exchange(0), mf = s_dynMeasFail.exchange(0);
        int k = -1; float best = -1.0f;
        for (int i = 0; i < kCharSlots; i++) if (s_slotAlive[i] && s_dyn[i].upOk[0] && s_dyn[i].ex > best) { best = s_dyn[i].ex; k = i; }
        if (k >= 0) {
            const DynState& d = s_dyn[k];
            Log("musculatura viva (contraccion %.2f, respiracion %.2f): %u huesos medidos, %u sin transformacion actual | %s: codo %.0f/%.0f %%, rodilla %.0f/%.0f %%, brazo afuera %.0f/%.0f %% (izq/der), agitacion %.0f %%, respiracion %.1f mm",
                s_dynK[0], s_dynK[1], ms, mf, s_slotInfo[k].name[0] ? s_slotInfo[k].name : "personaje", 100.0f * ElbowFlex(d, 0), 100.0f * ElbowFlex(d, 1),
                100.0f * KneeFlex(d, 0), 100.0f * KneeFlex(d, 1), 100.0f * ArmRaise(d, 0), 100.0f * ArmRaise(d, 1), 100.0f * d.ex, 1000.0f * d.breath);
            unsigned c[9]; for (int q = 1; q < 9; q++) c[q] = s_momCnt[q].exchange(0);
            Log("piernas (30 s): momentos apoyo %u empuje %u vuelo %u frenada %u arranque %u patada %u salto %u caida %u | %s %.1f m/s acel %.1f: izq %s (cuadriceps %.0f isquios %.0f gemelo %.0f %%), der %s (%.0f %.0f %.0f %%)",
                c[1], c[2], c[3], c[4], c[5], c[6], c[7], c[8], s_slotInfo[k].name[0] ? s_slotInfo[k].name : "personaje", d.spd, d.acc,
                kMomName[std::clamp(d.mom[0], 0, 8)], 100.0f * d.act[0][0], 100.0f * d.act[0][1], 100.0f * d.act[0][2],
                kMomName[std::clamp(d.mom[1], 0, 8)], 100.0f * d.act[1][0], 100.0f * d.act[1][1], 100.0f * d.act[1][2]);
            unsigned a[8]; for (int q = 1; q < 8; q++) a[q] = s_armMomCnt[q].exchange(0);
            Log("brazos (30 s): momentos balanceo %u empuje %u arriba %u lanzamiento %u puno %u caida %u arranque %u | izq %s (biceps %.0f triceps %.0f deltoides %.0f antebrazo %.0f %%), der %s (%.0f %.0f %.0f %.0f %%)",
                a[1], a[2], a[3], a[4], a[5], a[6], a[7],
                kArmMomName[std::clamp(d.amom[0], 0, 7)], 100.0f * d.aact[0][0], 100.0f * d.aact[0][1], 100.0f * d.aact[0][2], 100.0f * d.aact[0][3],
                kArmMomName[std::clamp(d.amom[1], 0, 7)], 100.0f * d.aact[1][0], 100.0f * d.aact[1][1], 100.0f * d.aact[1][2], 100.0f * d.aact[1][3]);
        } else Log("musculatura viva (contraccion %.2f, respiracion %.2f): %u huesos medidos, %u sin transformacion actual, ningun personaje conocido medido", s_dynK[0], s_dynK[1], ms, mf);
    }
    {
        unsigned hit = s_skHit.exchange(0), miss = s_skMiss.exchange(0);
        if (hit || miss || !s_prof.empty())
            Log("musculatura por jugador: %d guardados, %d personajes en pantalla con valores propios; esqueletos de personaje conocido: %u de %u muestras",
                (int)s_prof.size(), s_ownOnScreen, hit, hit + miss);
    }
    s_t = t;
}

// ---------------------------------------------------------------- tarjeta "Musculatura por jugador" (menu, 24/10)
// Se dibuja dentro de DrawGroup (g_cfgMutex tomado; el hilo es el de Present, el mismo que UpdateFactors).
static std::string U8(const std::string& x) {   // el ini puede venir en Latin-1; los nombres del juego ya son UTF-8
    bool ok = true;
    for (size_t i = 0; i < x.size() && ok;) {
        unsigned char c = (unsigned char)x[i];
        int n = c < 0x80 ? 1 : (c >> 5) == 6 ? 2 : (c >> 4) == 14 ? 3 : (c >> 3) == 30 ? 4 : 0;
        if (!n || i + n > x.size()) { ok = false; break; }
        for (int k = 1; k < n; k++) if (((unsigned char)x[i + k] >> 6) != 2) ok = false;
        i += n;
    }
    if (ok) return x;
    std::string o;
    for (unsigned char c : x) { if (c < 0x80) o += (char)c; else { o += (char)(0xC0 | (c >> 6)); o += (char)(0x80 | (c & 0x3F)); } }
    return o;
}
static uint32_t s_selId = 0; static bool s_selManual = false; static unsigned s_selSeq = 0;
// el ultimo jugador armado (con nombre si hay): para el aviso del menu Fisico
std::string MuscleLatestPlayerName() {
    const CharInfo* best = nullptr;
    for (int i = 0; i < kCharSlots; i++) {
        if (!s_slotAlive[i] || !s_slotInfo[i].known || !s_slotInfo[i].id) continue;
        if (!best || s_slotInfo[i].seq > best->seq) best = &s_slotInfo[i];
    }
    if (!best) return "";
    if (best->name[0]) return best->name;
    return "id " + std::to_string(best->id);
}
// ---------------------------------------------------------------- ventana del menu Fisico con el diseno nuevo (26/10 c, musculo_ui.cpp)
// Los metodos se llaman con s_profMx y g_cfgMutex tomados (no usar MuscleProfileGet / MusclePresetMatch: toman s_profMx).
class FisicoModel : public MusUiModel {
public:
    std::vector<MusUiPlayer> rows; int sel = 0;
    Profile* Own() { if (rows.empty()) return nullptr; auto it = s_prof.find(rows[sel].id); return it == s_prof.end() ? nullptr : &it->second; }
    Profile& Make() {
        Profile* p = Own(); if (p) return *p;
        Profile np; ProfFromGeneral(np); np.name = rows[sel].name; Profile& r = s_prof[rows[sel].id] = np; ProfDirty();
        rows[sel].own = true; return r;
    }
    int PlayerCount() override { return (int)rows.size(); }
    const MusUiPlayer& Player(int i) override { return rows[i]; }
    int Selected() override { return sel; }
    void Select(int i) override { if (i >= 0 && i < (int)rows.size()) { sel = i; s_selId = rows[i].id; s_selManual = true; } }
    bool HasOwn() override { return Own() != nullptr; }
    void MakeOwn() override { Make(); s_profStatus = "Valores propios para " + rows[sel].name + ": arrancan iguales a los generales"; }
    void ClearOwn() override { if (!rows.empty()) { s_prof.erase(rows[sel].id); rows[sel].own = false; ProfDirty(); s_profStatus = "Quitados los valores propios de " + rows[sel].name; } }
    void CopyGeneral() override { Profile& p = Make(); const std::string nm = p.name; ProfFromGeneral(p); p.name = nm; ProfDirty(); }
    float Get(int idx, int comp) override { Profile* p = Own(); return p && PRow(idx) >= 0 ? p->v[PRow(idx)][comp] : g_cfg.live[idx][comp]; }
    float General(int idx, int comp) override { return g_cfg.live[idx][comp]; }
    void Set(int idx, int comp, float v) override { if (PRow(idx) < 0 || rows.empty()) return; Make().v[PRow(idx)][comp] = ClampParam(idx, comp, v); ProfDirty(); }
    bool MuscleOn() override { return g_cfg.live[164][0] > 0.5f; }
    void SetMuscleOn(bool on) override { const float b = g_cfg.base[164][0]; g_cfg.live[164][0] = on ? (b > 0.5f ? b : 1.0f) : 0.0f; FisicoCfgDirty(); }
    float Global(int idx, int comp) override { return g_cfg.live[idx][comp]; }
    void SetGlobal(int idx, int comp, float v) override { g_cfg.live[idx][comp] = v; FisicoCfgDirty(); }
    int TypeCount() override { return MusclePresetCount(); }
    int BuiltinTypes() override { return kNB; }
    const char* TypeName(int k) override { return MusclePresetName(k); }
    const char* TypeDesc(int k) override { return MusclePresetDesc(k); }
    int TypeMatch() override {
        if (Profile* p = Own()) return PresetOfProfile(*p);
        for (int k = 0; k < MusclePresetCount(); k++) {
            bool ok = true;
            for (auto& pp : kPlayerParams) if (fabsf(g_cfg.live[pp.idx][pp.comp] - PresetValue(k, pp.idx, pp.comp)) > 0.004f) { ok = false; break; }
            if (ok) return k;
        }
        return -1;
    }
    void ApplyType(int k) override { if (rows.empty()) return; PresetToProfile(Make(), k); s_profStatus = std::string("Tipo de cuerpo ") + MusclePresetName(k) + " para " + rows[sel].name; }
    std::string SaveAsType(const char* name) override {
        if (Profile* p = Own()) return SaveAsPreset(p->v, name);
        float L[kPRows][4]; GeneralRows(L); return SaveAsPreset(L, name);
    }
    void DeleteUserType(int k) override { if (k >= kNB) { s_profStatus = std::string("Borrado el tipo de cuerpo \"") + MusclePresetName(k) + "\""; DeleteUserPreset(k - kNB); } }
    std::vector<uint32_t> others; std::vector<std::string> otherNames;
    void BuildOthers() {
        others.clear(); otherNames.clear();
        for (auto& kv : s_prof) {
            if (!rows.empty() && kv.first == rows[sel].id) continue;
            others.push_back(kv.first);
            char lb[96]; snprintf(lb, sizeof lb, "%s  (id %u)", kv.second.name.empty() ? "(sin nombre)" : kv.second.name.c_str(), kv.first);
            otherNames.push_back(U8(lb));
        }
    }
    int OtherCount() override { return (int)others.size(); }
    const char* OtherName(int i) override { return otherNames[i].c_str(); }
    void CopyFromOther(int i) override {
        auto it = s_prof.find(others[i]); if (it == s_prof.end()) return;
        Profile& p = Make(); const std::string nm = p.name; memcpy(p.v, it->second.v, sizeof p.v); p.name = nm; ProfDirty();
        s_profStatus = "Copiados los valores de " + (it->second.name.empty() ? std::to_string(it->first) : it->second.name);
    }
    void Highlight(int idx, int comp) override { FisicoHighlightRequest(idx, comp); }
    void Compare(bool hold) override { static bool prev = false; if (hold != prev) { prev = hold; MuscleCompare(hold); } }
    std::string& Status() override { return s_profStatus; }
};
void MuscleDrawFisicoWindow(ImFont* bold, ImFont* big) {
    std::lock_guard<std::mutex> lk(s_profMx);
    if (!s_profLoaded) LoadProfiles();
    if (!CharTrackOk()) { ImGui::TextColored(ImVec4(0.95f, 0.55f, 0.35f, 1), "No se pudo seguir a los jugadores del motor (ver 'personajes' en PES21FX.log)."); return; }
    static FisicoModel m;
    m.rows.clear();
    // jugadores en pantalla: uno por id (el armado mas reciente); con nombre primero
    struct R { uint32_t id; std::string name; unsigned seq; };
    std::vector<R> rs; bool anyNamed = false;
    for (int i = 0; i < kCharSlots; i++) {
        if (!s_slotAlive[i] || !s_slotInfo[i].known || !s_slotInfo[i].id) continue;
        const CharInfo& c = s_slotInfo[i]; bool found = false;
        for (auto& r : rs) if (r.id == c.id) { found = true; if (c.seq > r.seq) r.seq = c.seq; if (r.name.empty() && c.name[0]) r.name = c.name; }
        if (!found) rs.push_back({ c.id, c.name, c.seq });
        anyNamed |= c.name[0] != 0;
    }
    uint32_t editId = 0;
    if (FisicoEditing(&editId) && editId) {   // en el menu Fisico: el jugador que se edita, aunque su modelo no haya pasado por HumanList
        bool found = false; for (auto& r : rs) if (r.id == editId) found = true;
        if (!found) rs.push_back({ editId, std::string(FisicoEditName()), 0xffffffffu });
    }
    if (anyNamed) rs.erase(std::remove_if(rs.begin(), rs.end(), [](const R& r) { return r.name.empty(); }), rs.end());
    std::sort(rs.begin(), rs.end(), [](const R& a, const R& b) { return a.name != b.name ? a.name < b.name : a.id < b.id; });
    const R* latest = nullptr; for (auto& r : rs) if (!latest || r.seq > latest->seq) latest = &r;
    if (latest && latest->seq != s_selSeq) { s_selSeq = latest->seq; if (!s_selManual) s_selId = latest->id; }
    if (editId) { s_selId = editId; s_selManual = false; }
    m.sel = 0;
    for (auto& r : rs) {
        MusUiPlayer p; p.id = r.id; p.name = U8(r.name.empty() ? std::to_string(r.id) : r.name); p.own = s_prof.count(r.id) != 0;
        if (r.id == s_selId) m.sel = (int)m.rows.size();
        m.rows.push_back(p);
    }
    m.BuildOthers();
    MuscleUiDraw(m, bold, big);
}

void MuscleDrawPlayerPanel() {
    std::lock_guard<std::mutex> lk(s_profMx);
    if (!s_profLoaded) LoadProfiles();
    const ImVec4 warn(0.95f, 0.55f, 0.35f, 1), good(0.45f, 0.85f, 0.55f, 1);
    if (!CharTrackOk()) {
        ImGui::TextColored(warn, "No se pudo seguir a los jugadores del motor (exe distinto o parches apagados: ver 'personajes' en PES21FX.log).");
        return;
    }
    if (g_cfg.live[164][0] < 0.5f) ImGui::TextColored(warn, "La musculatura esta apagada: prende \"Musculatura (prueba)\" para ver los cambios.");
    // jugadores en pantalla: uno por id (el armado mas reciente); con nombre primero
    struct Row { uint32_t id; std::string name; unsigned seq; int slot; };
    std::vector<Row> rows;
    bool anyNamed = false;
    for (int i = 0; i < kCharSlots; i++) {
        if (!s_slotAlive[i] || !s_slotInfo[i].known || !s_slotInfo[i].id) continue;
        const CharInfo& c = s_slotInfo[i];
        bool found = false;
        for (auto& r : rows) if (r.id == c.id) { found = true; if (c.seq > r.seq) { r.seq = c.seq; r.slot = i; } if (r.name.empty() && c.name[0]) r.name = c.name; }
        if (!found) rows.push_back({ c.id, c.name, c.seq, i });
        anyNamed |= c.name[0] != 0;
    }
    if (anyNamed) rows.erase(std::remove_if(rows.begin(), rows.end(), [](const Row& r) { return r.name.empty(); }), rows.end());
    std::sort(rows.begin(), rows.end(), [](const Row& a, const Row& b) { return a.name != b.name ? a.name < b.name : a.id < b.id; });
    // el seleccionado sigue al ultimo jugador armado (p. ej. el que se elige en Editar), salvo que se haya elegido a mano
    const Row* latest = nullptr;
    for (auto& r : rows) if (!latest || r.seq > latest->seq) latest = &r;
    if (latest && latest->seq != s_selSeq) { s_selSeq = latest->seq; if (!s_selManual) s_selId = latest->id; }
    const Row* sel = nullptr;
    for (auto& r : rows) if (r.id == s_selId) sel = &r;
    if (!sel) { s_selManual = false; sel = latest; s_selId = sel ? sel->id : 0; }
    auto label = [](const Row& r) {
        char b[160]; snprintf(b, sizeof b, "%s  (id %u)%s", r.name.empty() ? "(sin nombre)" : r.name.c_str(), r.id, s_prof.count(r.id) ? "  - valores propios" : "");
        return std::string(b);
    };
    if (!sel) {
        ImGui::TextWrapped("No hay jugadores en pantalla. Entra a Editar > Jugadores y elegi uno (el que se ve aparece aca solo), o abri este menu durante un partido o una repeticion para elegir cualquiera de la cancha.");
    } else {
        ImGui::SetNextItemWidth(ImGui::GetContentRegionAvail().x - 90);
        if (ImGui::BeginCombo("Jugador", U8(label(*sel)).c_str())) {
            for (auto& r : rows) {
                bool is = r.id == sel->id;
                if (ImGui::Selectable(U8(label(r)).c_str(), is)) { s_selId = r.id; s_selManual = true; }
                if (is) ImGui::SetItemDefaultFocus();
            }
            ImGui::EndCombo();
        }
        if (ImGui::IsItemHovered()) ImGui::SetTooltip("Los jugadores que el juego tiene armados ahora. Se elige solo el ultimo que aparecio (en Editar, el que estas editando).");
        auto it = s_prof.find(sel->id);
        if (it == s_prof.end()) {
            ImGui::TextWrapped("Usa los valores generales (los de las tarjetas de musculatura).");
            if (ImGui::Button("Darle valores propios")) {
                Profile p; ProfFromGeneral(p); p.name = sel->name; s_prof[sel->id] = p; ProfDirty();
                s_profStatus = "Valores propios para " + (sel->name.empty() ? std::to_string(sel->id) : sel->name) + ": arrancan iguales a los generales";
            }
            if (ImGui::IsItemHovered()) ImGui::SetTooltip("Copia los valores generales a este jugador; despues se cambian aca abajo sin tocar al resto.");
            ImGui::SameLine(); ImGui::SetNextItemWidth(170);
            const int pk = PresetCombo("Darle un tipo de cuerpo", -2);
            if (pk >= 0) {
                Profile& np = s_prof[sel->id]; np.name = sel->name; PresetToProfile(np, pk);
                s_profStatus = std::string("Tipo de cuerpo ") + kPresets[pk].name + " para " + (sel->name.empty() ? std::to_string(sel->id) : sel->name);
            }
        } else {
            Profile& p = it->second;
            if (!sel->name.empty() && p.name != sel->name) { p.name = sel->name; ProfDirty(); }
            ImGui::TextColored(good, "Tiene valores propios: se ven al instante y se guardan solos.");
            if (ImGui::Button("Copiar los generales")) { ProfFromGeneral(p); ProfDirty(); }
            if (ImGui::IsItemHovered()) ImGui::SetTooltip("Le pone los valores de las tarjetas generales (sigue teniendo valores propios).");
            ImGui::SameLine();
            bool erase = ImGui::Button("Quitar sus valores");
            if (ImGui::IsItemHovered()) ImGui::SetTooltip("Vuelve a usar los valores generales (borra los suyos del archivo).");
            if (erase) { s_prof.erase(it); ProfDirty(); s_profStatus = "Quitados los valores propios de " + (sel->name.empty() ? std::to_string(sel->id) : sel->name); }
            else {
                ImGui::SetNextItemWidth(170);
                const int pk = PresetCombo("Tipo de cuerpo", PresetOfProfile(p));
                if (pk >= 0) PresetToProfile(p, pk);
                if (ImGui::IsItemHovered()) ImGui::SetTooltip("Pone todos sus sliders de un tipo de cuerpo (despues se afinan a mano). 'Como el juego' = todo en 1.");
                // (26/10 b) copiar de otro jugador con valores propios / guardar este cuerpo como tipo propio
                if (s_prof.size() > 1) {
                    ImGui::SameLine(); ImGui::SetNextItemWidth(190);
                    if (ImGui::BeginCombo("##copiar", "Copiar de otro jugador...")) {
                        for (auto& kv : s_prof) {
                            if (kv.first == sel->id) continue;
                            char lb[96]; snprintf(lb, sizeof lb, "%s  (id %u)", kv.second.name.empty() ? "(sin nombre)" : kv.second.name.c_str(), kv.first);
                            if (ImGui::Selectable(U8(lb).c_str())) { const std::string nm = p.name; memcpy(p.v, kv.second.v, sizeof p.v); p.name = nm; ProfDirty();
                                s_profStatus = "Copiados los valores de " + (kv.second.name.empty() ? std::to_string(kv.first) : kv.second.name); }
                        }
                        ImGui::EndCombo();
                    }
                }
                static char s_tipoNom[48] = "";
                ImGui::SetNextItemWidth(170);
                ImGui::InputTextWithHint("##tipo", "nombre del tipo", s_tipoNom, sizeof s_tipoNom);
                ImGui::SameLine();
                if (ImGui::Button("Guardar como tipo de cuerpo")) s_profStatus = SaveAsPreset(p.v, s_tipoNom);
                if (ImGui::IsItemHovered()) ImGui::SetTooltip("Guarda todos los valores de este jugador como un tipo de cuerpo propio (musculatura_tipos.ini): aparece en las listas de tipos, tambien en el menu Fisico del juego.");
                if (s_nUser.load() > 0) {
                    ImGui::SameLine(); ImGui::SetNextItemWidth(150);
                    if (ImGui::BeginCombo("##borrartipo", "Borrar un tipo propio...")) {
                        int del = -1;
                        for (int u = 0; u < s_nUser.load(); u++) if (ImGui::Selectable(s_user[u].name)) del = u;
                        ImGui::EndCombo();
                        if (del >= 0) { s_profStatus = std::string("Borrado el tipo de cuerpo \"") + s_user[del].name + "\""; DeleteUserPreset(del); }
                    }
                }
                const float w = ImGui::GetContentRegionAvail().x;
                for (auto& g : g_cfg.groups) {
                    if (!g.special.empty() || g.title.rfind("Musculatura", 0) != 0) continue;
                    bool head = false;
                    for (auto& sl : g.sliders) {
                        if (!sl.ext.empty() || !sl.options.empty() || !IsPlayerParam(sl.idx, sl.comp)) continue;
                        if (!head) {
                            std::string t = g.title.rfind("Musculatura: ", 0) == 0 ? g.title.substr(13) : std::string("General");
                            if (!t.empty()) t[0] = (char)toupper((unsigned char)t[0]);
                            ImGui::SeparatorText(U8(t).c_str()); head = true;
                        }
                        float& val = p.v[PRow(sl.idx)][sl.comp];
                        const float gen = g_cfg.live[sl.idx][sl.comp];
                        ImGui::PushID(sl.idx * 4 + sl.comp);
                        bool diff = fabsf(val - gen) > 1e-4f;
                        if (diff) ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(0.95f, 0.85f, 0.45f, 1));
                        ImGui::TextUnformatted(U8(sl.label).c_str());
                        if (diff) ImGui::PopStyleColor();
                        if (!sl.help.empty()) {
                            ImGui::SameLine(); ImGui::TextDisabled("(?)");
                            if (ImGui::IsItemHovered()) { ImGui::BeginTooltip(); ImGui::PushTextWrapPos(380); ImGui::TextUnformatted(U8(sl.help).c_str()); ImGui::PopTextWrapPos(); ImGui::EndTooltip(); }
                        }
                        ImGui::SetNextItemWidth(w - 70);
                        if (ImGui::SliderFloat("##p", &val, sl.lo, sl.hi, sl.fmt.c_str(), ImGuiSliderFlags_AlwaysClamp)) ProfDirty();
                        ImGui::SameLine();
                        if (ImGui::SmallButton("<")) { val = gen; ProfDirty(); }
                        if (ImGui::IsItemHovered()) ImGui::SetTooltip("Volver al valor general (%.2f)", gen);
                        ImGui::PopID();
                    }
                }
            }
        }
    }
    if (!s_prof.empty()) {
        ImGui::Spacing();
        char hb[96]; snprintf(hb, sizeof hb, "Jugadores con valores propios (%d)###musjug", (int)s_prof.size());
        if (ImGui::TreeNode(hb)) {
            uint32_t del = 0;
            for (auto& kv : s_prof) {
                ImGui::PushID((int)kv.first);
                ImGui::Text("%s  (id %u)", kv.second.name.empty() ? "(sin nombre)" : U8(kv.second.name).c_str(), kv.first);
                ImGui::SameLine();
                if (ImGui::SmallButton("Quitar")) del = kv.first;
                ImGui::PopID();
            }
            if (del) { s_prof.erase(del); ProfDirty(); }
            ImGui::TreePop();
        }
    }
    if (ImGui::SmallButton("Releer el archivo")) { LoadProfiles(); s_profStatus = "musculatura_jugadores.ini releido (" + std::to_string(s_prof.size()) + " jugadores)"; }
    if (ImGui::IsItemHovered()) ImGui::SetTooltip("Vuelve a leer PES21FX\\musculatura_jugadores.ini (si lo editaste a mano).");
    if (!s_profStatus.empty()) { ImGui::SameLine(); ImGui::TextDisabled("%s", U8(s_profStatus).c_str()); }
}


// ---------------------------------------------------------------- (15/12 vsm0dc) pose para los pliegues de la remera
// Agustin: "pliegues segun la accion ... solo para argentina primero" / "apoyate de dll". Por jugador, con los mismos huesos que la
// contraccion: brazo izquierdo / derecho alejado del costado (ArmRaise, 0..1), torso doblado hacia adelante (el "arriba" del pecho
// respecto de su reposo que se va hacia +Z, 0..1 a ~40 grados) y giro del torso (el "adelante" del pecho que gira alrededor de Y,
// -1..1 a ~35 grados). Suavizado (sube en 0.08 s, baja en 0.25 s: la tela tarda un poco en soltarse). Filas (los shaders de la
// camiseta 7e64 / c7ae / a41e, pes_shirtpose.hlsli, eligen al jugador mas cercano como el sudor):
//   723 ini / menu: x = 1 apaga, y fuerza, z = 1 todas las camisetas (0 = solo la tela 2), w prueba (1..5)
//   724 DLL: x jugadores, y 1            725..756 DLL: x, z en el mundo; z = brazo izq + 256 brazo der; w = doblado + 256 giro
void ShirtPoseFrame(float (*p)[4], double t) {   // desde UpdateTimeParams, con g_cfgMutex tomado
    // (15/12 23:47, Agustin: "las lineas quedan aunque el movimiento sea otro") v2: el pecho se medía contra la vertical del modelo,
    // y corriendo el jugador va siempre inclinado (y el torso gira ida y vuelta con cada paso): el doblado y el giro quedaban
    // prendidos todo el partido. Ahora cuenta solo lo que se SALE de la postura habitual de cada jugador (base lenta por jugador,
    // sube despacio 2.5 s y baja rapido 0.5 s) y con un margen muerto: correr inclinado, el vaiven del torso y el balanceo de los
    // brazos ya no marcan pliegues; agacharse, girar fuerte o levantar el brazo si. Los pliegues se van en 0.15 s.
    constexpr int kHead = 724, kFirst = 725, kMax = 32;
    static double tPrev = -1.0; static float sm[kCharSlots][4] = {}, base[kCharSlots][2] = {}; static bool baseOk[kCharSlots] = {};
    const float dt = tPrev < 0.0 ? 0.0f : (float)std::clamp(t - tPrev, 0.0, 0.1); tPrev = t;
    auto clear = [&]() { for (int i = kHead; i < kFirst + kMax; i++) p[i][0] = p[i][1] = p[i][2] = p[i][3] = 0.0f; };
    if (p[723][0] > 0.5f || !s_dynOn) { clear(); memset(sm, 0, sizeof sm); memset(baseOk, 0, sizeof baseOk); return; }
    float cam[3] = { 0, 0, 0 }; bool camOk = false;
    { std::vector<float> S; if (NamedCBRead("SceneCB", S, nullptr) && S.size() >= 48) { const float* M = &S[32]; const float T[3] = { M[3], M[7], M[11] };
        cam[0] = -(T[0] * M[0] + T[1] * M[4] + T[2] * M[8]); cam[1] = -(T[0] * M[1] + T[1] * M[5] + T[2] * M[9]); cam[2] = -(T[0] * M[2] + T[1] * M[6] + T[2] * M[10]);
        camOk = (M[0] * M[0] + M[1] * M[1] + M[2] * M[2]) > 0.5f; } }
    struct Out { float x, z, a, b, d2; }; Out out[kCharSlots]; int n = 0;
    float dbgFlex = 0.0f, dbgTw = 0.0f;   // diagnostico (fila 724 z, w): lo que mas se sale de la postura habitual, crudo
    auto follow = [&](float& v, float x, float tauUp, float tauDn) { const float tau = x > v ? tauUp : tauDn; if (dt > 0.0f) v += (x - v) * (1.0f - expf(-dt / tau)); };
    for (int i = 0; i < kCharSlots; i++) {
        const DynState& d = s_dyn[i];
        if (!s_slotAlive[i] || !d.posOk || !d.chOk) { memset(sm[i], 0, sizeof sm[i]); baseOk[i] = false; continue; }
        // brazos: el balanceo al correr llega a ~0.35; pliegue solo con el brazo claramente arriba o afuera
        float tgt[4] = { std::clamp((ArmRaise(d, 0) - 0.35f) / 0.5f, 0.0f, 1.0f), std::clamp((ArmRaise(d, 1) - 0.35f) / 0.5f, 0.0f, 1.0f), 0.0f, 0.0f };
        // giro relativo del pecho: r = ahora * reposo^-1
        const float* a = d.chQ; const float b[4] = { -d.chR[0], -d.chR[1], -d.chR[2], d.chR[3] };
        float r[4] = { a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
                       a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2] };
        const float rn = sqrtf(r[0] * r[0] + r[1] * r[1] + r[2] * r[2] + r[3] * r[3]);
        if (rn > 1e-6f) { for (float& c : r) c /= rn;
            static const float up[3] = { 0.0f, 1.0f, 0.0f }, fw[3] = { 0.0f, 0.0f, 1.0f }; float u[3], f[3];
            QRot(r, up, u); QRot(r, fw, f);
            const float lean = u[2], tw = atan2f(f[0], f[2]);
            if (!baseOk[i]) { base[i][0] = lean; base[i][1] = tw; baseOk[i] = true; }
            follow(base[i][0], lean, 2.5f, 0.5f);   // postura habitual: corriendo inclinado la base sube y el doblado no cuenta
            follow(base[i][1], tw, 1.5f, 1.5f);     // giro habitual (reposo distinto, carrera en curva)
            const float bend = lean - base[i][0], twx = tw - base[i][1];
            dbgFlex = (std::max)(dbgFlex, bend); dbgTw = (std::max)(dbgTw, fabsf(twx));
            tgt[2] = std::clamp((bend - 0.10f) / 0.40f, 0.0f, 1.0f);                                         // ~6 grados de margen
            tgt[3] = std::clamp((fabsf(twx) - 0.25f) / 0.45f, 0.0f, 1.0f) * (twx < 0.0f ? -1.0f : 1.0f); }   // ~14 grados: el vaiven al correr no
        for (int c = 0; c < 4; c++) {
            const float tau = fabsf(tgt[c]) > fabsf(sm[i][c]) ? 0.08f : 0.15f;
            sm[i][c] = dt > 0.0f ? sm[i][c] + (tgt[c] - sm[i][c]) * (1.0f - expf(-dt / tau)) : tgt[c];
        }
        auto q = [](float v) { return floorf(std::clamp(v, 0.0f, 1.0f) * 255.0f + 0.5f); };
        const float cx = d.pos[0] - cam[0], cy = d.pos[1] + 1.0f - cam[1], cz = d.pos[2] - cam[2];
        out[n++] = Out{ d.pos[0], d.pos[2], q(sm[i][0]) + 256.0f * q(sm[i][1]), q(sm[i][2]) + 256.0f * q(sm[i][3] * 0.5f + 0.5f), camOk ? cx * cx + cy * cy + cz * cz : (float)n };
    }
    std::sort(out, out + n, [](const Out& x, const Out& y) { return x.d2 < y.d2; });
    const int m = (std::min)(n, kMax);
    for (int i = 0; i < kMax; i++) { float* w = p[kFirst + i];
        if (i < m) { w[0] = out[i].x; w[1] = out[i].z; w[2] = out[i].a; w[3] = out[i].b; } else w[0] = w[1] = w[2] = w[3] = 0.0f; }
    p[kHead][0] = (float)m; p[kHead][1] = m > 0 ? 1.0f : 0.0f; p[kHead][2] = dbgFlex; p[kHead][3] = dbgTw;
}

// (20/12 tc7k1c, Agustin: "hay muchos problemas de las piernas crea una vista de debug especifica para el modo editar") estado de los
// musculos de la pierna para la prueba Debug de piernas (pruebacompleta.cpp DeepText): reloj usado, y por personaje con piernas medidas
// la flexion de la rodilla, la tension de cada grupo y el rebote de las 12 masas (mm). Lectura sin candado (solo para el informe).
std::string MuscleLegDebugText() {
    static const char* kClk[] = { "reloj real (no hay reloj del juego)", "partido (reloj del juego corriendo)", "repeticion (corre solo si el esqueleto se mueve)",
        "cuadro a mano (1/30 s por cuadro movido)", "QUIETO: x del reloj quieta y el esqueleto no se movio -> musculos y rebote congelados", "repeticion para atras (sin golpes del resorte)" };
    static const char* kMn[12] = { "vasto interno", "vasto externo", "recto anterior", "sartorio", "biceps femoral", "semitendinoso", "gemelo interno", "gemelo externo",
        "soleo", "tibial anterior", "peroneos", "aductores" };
    std::string o; char b[700];
    snprintf(b, sizeof b, "  reloj de los musculos: %s | dt del ultimo cuadro %.4f s | ritmo de la repeticion %.2f | fila 157 (reloj) x %.3f w %.0f | respiracion t %.2f s\r\n",
        s_clkMode >= 0 && s_clkMode <= 5 ? kClk[s_clkMode] : "(todavia no corrio)", s_clkDt, s_clkZRate, g_cfg.live[157][0], g_cfg.live[157][3], s_dynT); o += b;
    int alive = 0; for (int i = 0; i < kCharSlots; i++) if (s_slotAlive[i]) alive++;
    snprintf(b, sizeof b, "  personajes reconocidos %d (los que no: esqueletos sin personaje, sin rebote ni tension por jugador)\r\n", alive); o += b;
    if (PdOn()) { const float* R = g_cfg.live[878];
        snprintf(b, sizeof b, "  ESFUERZO POR PIERNA (fila 878 prendida): calculados %d, sin calcular (fuera de pantalla o chicos) %d | %s | alto minimo %.0f px, tope %s | costo %.3f ms por cuadro\r\n",
            s_pdN, s_pdSkip, R[1] <= 0.5f ? "se calculan todos (y878 = 0)" : s_pdCam ? "solo los de pantalla" : "CAMARA SIN LEER: se calculan todos", R[2] > 0.5f ? R[2] : 50.0f,
            R[3] > 0.5f ? "puesto" : "sin tope", s_pdMs); o += b; }
    else o += "  esfuerzo por pierna como el visor APAGADO (x878 = 0): tension por pose y rebote de 12 masas de antes, todos los personajes\r\n";
    int shown = 0;
    for (int i = 0; i < kCharSlots + kDynFb && shown < 4; i++) {
        const DynState& d = s_dyn[i];
        if (!d.thOk[0] && !d.thOk[1]) continue;
        shown++;
        if (i < kCharSlots) snprintf(b, sizeof b, "  personaje %d%s%s%s: %s, velocidad %.2f m/s, agitado %.2f\r\n", i, s_slotInfo[i].name[0] ? " (" : "", s_slotInfo[i].name, s_slotInfo[i].name[0] ? ")" : "",
            s_slotAlive[i] ? "vivo" : "NO VIVO", d.spd, d.ex);
        else snprintf(b, sizeof b, "  esqueleto sin personaje (lugar %d): sin rebote (el rebote solo corre en personajes reconocidos)\r\n", i - kCharSlots);
        o += b;
        for (int sd = 0; sd < 2; sd++) {
            float mx = 0.0f; int km = -1;
            for (int k = 0; k < 12; k++) { const float* j = d.jJ[sd][k]; const float l = sqrtf(j[0] * j[0] + j[1] * j[1] + j[2] * j[2]); if (l > mx) { mx = l; km = k; } }
            snprintf(b, sizeof b, "    pierna %s: medida %s / %s, rodilla %.2f (velocidad %.2f), tension cuadriceps %.2f isquios %.2f gemelo %.2f, rebote %s, mayor corrimiento %.2f mm (%s)\r\n",
                sd == 0 ? "izquierda" : "derecha", d.thOk[sd] ? "muslo si" : "muslo NO", d.shOk[sd] ? "pierna si" : "pierna NO", d.kf[sd], d.kv[sd], d.act[sd][0], d.act[sd][1], d.act[sd][2],
                d.jOk[sd] ? "corriendo" : "sin arrancar", mx * 1000.0f, km >= 0 ? kMn[km] : "-"); o += b;
            if (i < kCharSlots && PdOn()) { const PdSlot& p = s_pd[i];
                if (!p.run || !p.calc || !p.st.leg[sd].ok) snprintf(b, sizeof b, "      por pierna: SIN CALCULAR (%s, alto en pantalla %.0f px, peso %.2f)\r\n", p.sel ? "elegido, esperando la primera medida" : "no elegido", p.px, p.w);
                else { const float* a = p.out.act[sd]; float am = 0.0f; int ak = 0; for (int k = 0; k < pdin::NM; k++) if (a[k] > am) { am = a[k]; ak = k; }
                    static const char* kM16[pdin::NM] = { "vasto interno", "vasto externo", "recto anterior", "sartorio", "biceps femoral", "semitendinoso", "gemelo interno", "gemelo externo",
                        "soleo", "tibial anterior", "peroneos", "aductores", "gracil", "extensor de los dedos", "flexores de los dedos", "cintilla iliotibial" };
                    snprintf(b, sizeof b, "      por pierna: esfuerzo %.2f, reposo %.2f, carga %.2f del peso, momentos cadera %.0f rodilla %.0f tobillo %.0f Nm, musculo mas tenso %s %.2f, alto en pantalla %.0f px, peso %.2f\r\n",
                        p.out.ef[sd], p.out.reposo[sd], p.out.ap[sd], p.out.cad[sd], p.out.rod[sd], p.out.tob[sd], kM16[ak], am, p.px, p.w); }
                o += b; }
        }
    }
    if (!shown) o += "  NINGUNA PIERNA MEDIDA: el rebote y la tension por grupo no tienen datos (las piernas quedan como en reposo)\r\n";
    return o;
}
// una fila para sonda.csv (la primera pierna medida): reloj, dt, y por pierna rodilla, tension de cuadriceps / isquios / gemelo y mayor rebote (mm)
std::string MuscleLegCsv() {
    char b[400]; int at = -1;
    for (int i = 0; i < kCharSlots + kDynFb; i++) if (s_dyn[i].thOk[0] || s_dyn[i].thOk[1]) { at = i; break; }
    if (at < 0) { snprintf(b, sizeof b, "%d,%.4f,,,,,,,,,,", s_clkMode, s_clkDt); return b; }
    const DynState& d = s_dyn[at]; float mx[2] = { 0.0f, 0.0f };
    for (int sd = 0; sd < 2; sd++) for (int k = 0; k < 12; k++) { const float* j = d.jJ[sd][k]; mx[sd] = (std::max)(mx[sd], sqrtf(j[0] * j[0] + j[1] * j[1] + j[2] * j[2])); }
    snprintf(b, sizeof b, "%d,%.4f,%.3f,%.2f,%.2f,%.2f,%.2f,%.3f,%.2f,%.2f,%.2f,%.2f", s_clkMode, s_clkDt,
        d.kf[0], d.act[0][0], d.act[0][1], d.act[0][2], mx[0] * 1000.0f, d.kf[1], d.act[1][0], d.act[1][1], d.act[1][2], mx[1] * 1000.0f);
    return b;
}
} // namespace fx
