// PES21 FX - PRUEBA COMPLETA (30/11, hilo sg9jj5). Agustin: "en la vista de diagnostico necesito opciones para probar grupos especificos,
// que se guarden capturas con estadisticas de rendimiento, y asi probar la piel de cerca, medio y lejano, en repeticion, vista en gameplay,
// primer plano de balon, de cesped"; "vistas debug que se guarden para vos, de como funcionan las expresiones, el viento, la luz, etc, todo
// muy extenso"; "yo quiero que apriete un boton y se guarden las capturas y vaya probando una a una las pruebas correspondientes"; "que las
// pruebas recorran por categorias del menu y hagan pruebas de debug para ver si funcionan o no"; "mide lo que ocupa en memoria ram, uso de
// cpu, uso de gpu"; "una vista para probar los kits, el torso y las partes del cuerpo, con sus opciones de musculos".
//
// UN BOTON (Diagnostico > Prueba completa). Con el reloj del juego en pausa (modo foto de la camara libre) recorre:
//   CAMARAS: juego (la que habia al apretar), cara de cerca, cuerpo de frente / de costado / de espalda, lejos, pelota de cerca, pasto a ras.
//     La camara libre (freecam.cpp FreeCamSetPose) se pone sola: la cara y el cuerpo salen del esqueleto del jugador que estaba mas al centro
//     (exprbones.cpp ExprFaceFrame, el mismo para todas las camaras), la pelota del pasto (pitchwear.cpp PitchBallPos). La distancia sale del
//     campo de vision (lo que se ve de alto: cara 0.24 m, cuerpo 1.15 m, pelota 0.35 m), asi anda igual en el partido y en el editor.
//   EN CADA CAMARA: base (3 s medidos + 2 fotos para el ruido), perfil de la placa por shader (en las camaras principales), el estado de los
//     sistemas (sistemas.txt), y por cada CATEGORIA del menu que importa en esa camara: se apagan sus interruptores, se mide y se fotografia
//     (opcional: tambien la categoria sola, con las demas apagadas). Despues cada VISTA DE DEPURACION que corresponde (config.cpp kDebugParams).
//   RECORRIDO DE TODAS LAS OPCIONES (30/11 05:34, Agustin: "falta que el boton haga un recorrido por todas las opciones, activando y desactivando
//     opciones para ver si todo funciona"): al terminar las camaras, cada tarjeta de cada categoria se da vuelta (prendida -> apagada, apagada ->
//     prendida) con su medicion, y cada opcion de la tarjeta se pone en cada valor (selector: cada opcion, hasta 6; slider: minimo y maximo; con
//     la tarjeta prendida si estaba apagada). Cada categoria en su camara (cara -> cara de cerca, cuerpo -> de frente, pasto -> a ras; si esa
//     camara no anduvo, la del juego). Foto de cada tarjeta y de cada opcion que cambia la imagen (capturas\opciones\NN_categoria\).
//     diagnostico\prueba_en_curso.txt anota la opcion antes de aplicarla: si el juego se cierra ahi, la proxima prueba la pasa a
//     diagnostico\opciones_que_cuelgan.txt y no la vuelve a probar (borrar ese archivo para probarlas de nuevo).
// Medicion: perfrec.cpp (FPS, ms del cuadro, espera a la placa, CPU del proceso, placa 3D %, RAM, VRAM, disco) + gpumeter.cpp (ms por efecto).
// Veredicto por categoria: "FUNCIONA" si apagarla cambia la imagen en alguna de sus camaras; "NO SE VE" si no cambia en ninguna (posible fallo,
// o no hay nada de eso a la vista). Vistas: "funciona" si cambia la imagen. Opciones: "cambia" / "no hace nada aca".
// Salida PES21FX\diagnostico\completa_<fecha>\: capturas\NN_camara\ = SOLO las fotos (lo que mira Agustin); datos_para_claude\ = LEEME.txt
// (resumen y veredictos), rendimiento.txt, datos.csv (una linea por foto), config.txt (todas las categorias con sus valores), filas.txt (la tabla
// entera), camaras\NN_camara\ (fotos.txt con los datos de cada foto + sistemas.txt), log_durante_la_prueba.txt, PES21FX.ini, progreso.txt (con fflush ANTES de cada paso: si la placa se reinicia, el ultimo paso
// es el culpable). No guarda nada en el ini (MenuTestActive() es true mientras dura). Esc o Cancelar la cortan y dejan todo como estaba.
//
// SUELTOS (mismo archivo): PruebaCamGo (botones de camara), PruebaFotoNow (foto con datos -> diagnostico\fotos\), PruebaIsolate (una
// categoria sola / todo menos ella, hasta volver a Normal; tampoco se guarda en el ini mientras tanto).
#include "core.h"
#include <d3d11_1.h>
#include <psapi.h>
#include <vector>
#include <string>
#include <cmath>
#include <algorithm>
#include <cstdarg>
#include <set>
#include <map>
#include <atomic>
#include <thread>
#include <initializer_list>

// (espacio global, fuera de fx: config.cpp)
extern std::atomic<unsigned> g_camSeq; extern std::atomic<float> g_camPV[16]; extern std::atomic<double> g_camT;   // config.cpp CamaraFrame
namespace fx {

void GpuMeterTotals(double& frameMs, int& frames, double* zoneMs);   // gpumeter.cpp
bool MenuTestGrab(IDXGISwapChain* sc, std::vector<float>& out);       // menutest.cpp (grilla de 128x72 luminancias; 30/11 16:0x)
float MenuTestDiff(const std::vector<float>& a, const std::vector<float>& b);
bool PitchBallPos(float out[3]);                                      // pitchwear.cpp
bool PitchBallPosFresh(float out[3], double maxGameAge);              // pitchwear.cpp (03/12): solo si la lectura es de ahora

static const char* const kZoneNm2[kGpuZoneN] = { "SSSS piel", "GTAO", "SSGI", "medidor de luz", "ropa contra el cuerpo", "desgaste de la cancha",
    "pasto", "caras", "caras HD", "aro del Fisico", "copia del cuadro", "menu Insert", "vidrio de menus", "pelo, pasada propia", "pelo, movimiento", "rayos, preparar", "rayos, trazar y esperar" };

// (30/11) OJO: los tipos llevan el prefijo Pc: menutest.cpp ya tiene un fx::Step y banca.cpp un fx::State con otra forma; con el mismo
// nombre el enlazador usa UNA sola copia de vector<Step>::... y la prueba completa se colgaba al empezar (cierre 23:24, d3d11+0x18696).
// ---------------------------------------------------------------- camaras
// (30/11 06:35, Agustin: "hacer planos mas cercanos") + ojos, pelo de costado, torso y botines
enum { kCJuego, kCCara, kCFrente, kCCostado, kCEspalda, kCLejos, kCPelota, kCPasto, kCOjos, kCPelo, kCTorso, kCPies, kCRed, kCamN };   // (30/11 07:5x) + red del arco
static const char* const kCamName[kCamN] = { "juego (la camara al empezar)", "cara de cerca", "cuerpo de frente", "cuerpo de costado", "cuerpo de espalda",
    "lejos (vista de la cancha)", "pelota de cerca", "pasto a ras del piso",
    "ojos (muy de cerca)", "pelo y oreja de costado", "torso y camiseta", "piernas y botines", "red del arco" };
static const char* const kCamSlug[kCamN] = { "juego", "cara", "cuerpo_frente", "cuerpo_costado", "cuerpo_espalda", "lejos", "pelota", "pasto", "ojos", "pelo", "torso", "pies", "red" };
int PruebaCamCount() { return kCamN; }
const char* PruebaCamName(int i) { return kCamName[std::clamp(i, 0, kCamN - 1)]; }

static float Len3(const float* v) { return sqrtf(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]); }
static bool FinitePt(const float* v) { return std::isfinite(v[0]) && std::isfinite(v[1]) && std::isfinite(v[2]) && fabsf(v[0]) < 5000.f && fabsf(v[1]) < 5000.f && fabsf(v[2]) < 5000.f; }

struct PcSubject {
    bool face = false, ball = false, home = false;
    float c[3] = {}, fw[3] = { 0, 0, 1 }, up[3] = { 0, 1, 0 };   // cara
    float b[3] = {};                                               // pelota
    float hp[3] = {}, hyaw = 0, hpitch = 0;                       // camara del juego (pose de la camara libre al prenderse)
    const void* lock = nullptr;
};
static PcSubject s_sub;
static int s_camBtn = 0x1000;   // (20/12) boton de XInput que cambia la camara en la repeticion del juego (Agustin: "es la a o la x en playstation" = A / equis); 0 = no cambiar
static bool s_subCenter = false; static int s_subChanges = 0;   // (20/12, Agustin: "que se centre en un solo jugador ... no cambie de jugador pero si de camara")
const void* PruebaSubjectNode() { return s_sub.lock; }
// el jugador que la camara del juego tiene mas al centro de la pantalla (el que sigue la repeticion): su lugar en el piso
static bool CenterPlayerRef(float ref[3]) {
    float M[16]; bool ok = false;
    for (int tries = 0; tries < 3 && !ok; tries++) { const unsigned a = g_camSeq.load(std::memory_order_acquire); if (a & 1u) continue;
        for (int i = 0; i < 16; i++) M[i] = g_camPV[i].load(std::memory_order_relaxed);
        ok = g_camSeq.load(std::memory_order_acquire) == a && a != 0 && Now() - g_camT.load(std::memory_order_relaxed) < 1.0; }
    if (!ok) return false;
    static CharInfo ci[kCharSlots]; static bool alive[kCharSlots]; CharSnapshot(ci, alive); float best = 1e30f; bool any = false;
    for (int sl = 0; sl < kCharSlots; sl++) { if (!alive[sl] || !ci[sl].node || ci[sl].type < 0 || ci[sl].type > 3) continue; float p[3]; if (!CharNodeWorldPos(ci[sl].node, p)) continue;
        const float w[3] = { p[0], p[1] + 1.0f, p[2] };
        const float cx = M[0] * w[0] + M[1] * w[1] + M[2] * w[2] + M[3], cy = M[4] * w[0] + M[5] * w[1] + M[6] * w[2] + M[7], cw = M[12] * w[0] + M[13] * w[1] + M[14] * w[2] + M[15];
        if (!(cw > 0.3f)) continue; const float x = cx / cw, y = cy / cw; if (fabsf(x) > 0.9f || fabsf(y) > 0.9f) continue;
        const float sc = x * x + y * y + cw * 0.004f;   // al centro, y de dos iguales el mas cerca
        if (sc < best) { best = sc; memcpy(ref, p, 12); any = true; } }
    return any;
}
static float s_gGuess = 0.0f;   // > 0: lejos / pasto apuntan al piso a esa distancia adelante de la camara del juego (no hay pelota ni cara)

static void HomeFwd(float f[3]) { f[0] = sinf(s_sub.hyaw) * cosf(s_sub.hpitch); f[1] = sinf(s_sub.hpitch); f[2] = cosf(s_sub.hyaw) * cosf(s_sub.hpitch); }
static void Flat(const float* v, float o[3]) { o[0] = v[0]; o[1] = 0; o[2] = v[2]; float l = Len3(o); if (l < 1e-4f) { o[0] = 0; o[2] = 1; l = 1; } o[0] /= l; o[2] /= l; }
static float FovNow() { float f = FreeCamFovNow(); if (f > 3.2f && f < 180.0f) f *= 0.0174533f;   // la camara del partido lo da en grados
    return (f > 0.005f && f < 3.0f) ? f : 0.6f; }
// (03/12, prueba de Agustin en la repeticion: "la camara que apunta al pasto es pobre, y transpasa el piso ademas, la camara de la red, y todas")
// la repeticion tenia un teleobjetivo (campo de vision 0.033 rad, plano cercano a 3.6 m) y las camaras lo heredaban: la cara a 14 m, el cuerpo
// a 69 m (con la banca y el alambrado en el medio), la red a 5.5 m mostrando 18 cm de malla, el pasto cortado por el plano cercano. Ahora todas
// las camaras de la prueba (menos "juego") usan un LENTE PROPIO: campo de vision 0.6 rad (34 grados, como una toma cercana de TV) y plano
// cercano 0.1 m (freecam.cpp FreeCamTestLens); "juego" vuelve al lente del juego
static const float kTestFov = 0.60f, kTestNear = 0.10f;
static float DistFor(float halfH) { return std::clamp(halfH / tanf(0.5f * kTestFov), 0.25f, 120.0f); }
// (03/12 08:2x, prueba de Agustin en la Bombonera: "cara" a 0.76 m y "ojos" a 0.25 m de frente salieron SIN el jugador, tambien sin el mod y en
// alambre: el juego no dibuja al jugador con la camara tan cerca de frente; "torso" a 1.03 m si salio) las camaras del jugador quedan a 1.3 m
// como minimo y el encuadre se logra cerrando el lente (cara 0.37 rad, ojos 0.09 rad). Si el juego pide un plano cercano mas lejos (1.5 m en
// esta repeticion, 3.6 m en la del 03/12 01:30) el minimo es ese + 0.3 m: puede que el juego descarte al jugador con su propio recorte
static float s_lens = kTestFov;
static float CloseDist(float halfH) {
    float minD = 1.3f; { const float gn = FreeCamGameNear(); if (gn > 0.0f && gn < 20.0f) minD = (std::max)(minD, gn + 0.3f); }
    const float d = halfH / tanf(0.5f * kTestFov);
    if (d >= minD) { s_lens = kTestFov; return d; }
    s_lens = 2.0f * atanf(halfH / minD); return minD;
}
static float s_camTgt[3] = {};   // (22/12 tc7k1c) lo que mira la ultima camara pedida (el centro de los giros)
static float s_camSet[5] = {};   // (03/12) la ultima pose pedida (posicion, giro, altura) para el progreso
static void SetPoseLog(const float* pos, float yaw, float pitch) { memcpy(s_camSet, pos, 12); s_camSet[3] = yaw; s_camSet[4] = pitch; FreeCamSetPose(pos, yaw, pitch); }
static void LookAt(const float* pos, const float* tgt) {
    memcpy(s_camTgt, tgt, 12);
    float d[3] = { tgt[0] - pos[0], tgt[1] - pos[1], tgt[2] - pos[2] }; float l = Len3(d); if (l < 1e-4f) { d[2] = 1; l = 1; }
    SetPoseLog(pos, atan2f(d[0], d[2]), asinf(std::clamp(d[1] / l, -1.0f, 1.0f)));
}
// (30/11 07:59, Agustin: "asegurate que las camaras se coloquen correctamente y que no atraviesen el pasto; mas de una vista para cada parte")
// s_alt: vista alternativa (0 = la de siempre, 1 = girada 40 grados a un lado, 2 = al otro) alrededor de lo que se mira; la camara nunca baja de
// 0.35 m (con el plano cercano del juego a ~0.9 m, mas abajo el piso cercano se corta y se ve por debajo del pasto).
static int s_alt = 0;
// (03/12) la camara queda dentro del estadio: si cae afuera de la cancha y su franja (largo 56 m, ancho 38 m: la banca esta a ~49 m y el
// alambrado / los carteles antes), se pone del otro lado de lo que mira, a la misma distancia; nunca por debajo de minY
static void Place(float* p, const float* t, float minY = 0.25f) {
    if (s_alt) { const float a = (s_alt == 1 ? 40.0f : -40.0f) * 0.0174533f, c = cosf(a), sn = sinf(a);
        const float dx = p[0] - t[0], dz = p[2] - t[2]; p[0] = t[0] + dx * c - dz * sn; p[2] = t[2] + dx * sn + dz * c; }
    if ((fabsf(p[0]) > 56.0f || fabsf(p[2]) > 38.0f) && fabsf(t[0]) < 56.0f && fabsf(t[2]) < 38.0f) {
        const float m[3] = { 2.0f * t[0] - p[0], p[1], 2.0f * t[2] - p[2] };
        if (fabsf(m[0]) <= 56.0f && fabsf(m[2]) <= 38.0f) memcpy(p, m, 12);
    }
    if (p[1] < minY) p[1] = minY;
    FreeCamTestLens(s_lens, kTestNear);   // (03/12) el lente de esta camara (CloseDist lo cierra en las cercanas)
    LookAt(p, t);
}
// actualiza la pelota y la cara (mismo jugador: lock). (03/12, Agustin: "no en jugadores reales del partido si no la banca") la cara es SOLO
// la de un jugador o arquero dentro de la cancha (exprbones.cpp ExprFacePlayer), el mas cerca de la pelota (o del punto que mira la camara
// del juego); un suplente de la banca, el publico o el arbitro nunca. Se llama antes de cada camara: si la repeticion avanzo (grabaciones)
// la camara sigue al mismo jugador; si no hay dato nuevo queda el ultimo
static void SubjectRefresh() {
    // (03/12) solo una pelota de AHORA (1 s de juego): la ultima que dio el pasto 3D del juego podia ser de antes de la pausa (otra jugada)
    float b[3]; if ((ReplayCamPos(0, b) || PitchBallPosFresh(b, 1.0)) && FinitePt(b) && fabsf(b[0]) < 60.0f && fabsf(b[2]) < 45.0f && b[1] > -0.5f && b[1] < 30.0f) { memcpy(s_sub.b, b, 12); s_sub.ball = true; } else s_sub.ball = false;
    float ref[3] = { 0, 0, 0 };
    if (s_sub.ball) memcpy(ref, s_sub.b, 12);
    else if (s_sub.home) {   // sin pelota: el punto del piso que mira la camara del juego
        float hf[3]; HomeFwd(hf); float d = 15.0f; if (hf[1] < -0.03f && s_sub.hp[1] > 0.1f) d = std::clamp(s_sub.hp[1] / -hf[1], 2.0f, 60.0f);
        for (int k = 0; k < 3; k++) ref[k] = s_sub.hp[k] + hf[k] * d;
    }
    if (!s_sub.lock && s_subCenter) CenterPlayerRef(ref);   // la primera vez: el jugador que enfoca la camara de la repeticion
    const void* was = s_sub.lock;
    float c[3], fw[3], up[3];
    if (ExprFacePlayer(ref, &s_sub.lock, c, fw, up, 60.0) && FinitePt(c) && Len3(fw) > 0.5f) { memcpy(s_sub.c, c, 12); memcpy(s_sub.fw, fw, 12); memcpy(s_sub.up, up, 12); s_sub.face = true; }
    if (was && s_sub.lock != was) { s_subChanges++; Log("prueba Debug: el jugador seguido dejo de dibujarse y se eligio otro (cambio %d)", s_subChanges); }
}
// pone la camara i; false si no hay con que (sin cara a la vista, sin pelota). why = motivo
static bool CamApply(int i, const char** why) {
    *why = "";
    float p[3], t[3];
    float hf[3]; HomeFwd(hf); float hfl[3]; Flat(hf, hfl);
    // punto del piso de referencia: la pelota o, sin pelota, los pies del jugador
    float g[3] = { 0, 0, 0 }; bool gOk = false;
    if (s_sub.ball) { memcpy(g, s_sub.b, 12); gOk = true; }
    else if (s_sub.face) { g[0] = s_sub.c[0]; g[1] = 0.0f; g[2] = s_sub.c[2]; gOk = true; }
    s_gGuess = 0.0f;
    if (!gOk && s_sub.home) {   // (30/11, prueba de Agustin en la repeticion: sin pelota ni cara se saltaban lejos y pasto) el piso adelante de la camara del juego
        float d = 15.0f; if (hf[1] < -0.03f && s_sub.hp[1] > 0.1f) d = std::clamp(s_sub.hp[1] / -hf[1], 2.0f, 60.0f);
        g[0] = s_sub.hp[0] + hf[0] * d; g[1] = 0.0f; g[2] = s_sub.hp[2] + hf[2] * d; gOk = true; s_gGuess = d;
    }
    s_lens = kTestFov;
    if (i == kCJuego) FreeCamTestLens(-1.0f, -1.0f); else FreeCamTestLens(kTestFov, kTestNear);   // (03/12) lente propio (ver DistFor)
    switch (i) {
    case kCJuego: if (!s_sub.home) { *why = "no se tomo la camara del juego"; return false; } SetPoseLog(s_sub.hp, s_sub.hyaw, s_sub.hpitch); memcpy(s_camTgt, s_sub.face ? s_sub.c : g, 12); return true;
    case kCCara: {
        if (!s_sub.face) { *why = "no hay ninguna cara a la vista"; return false; }
        const float d = CloseDist(0.24f);
        for (int k = 0; k < 3; k++) { p[k] = s_sub.c[k] + s_sub.fw[k] * d + s_sub.up[k] * 0.02f; t[k] = s_sub.c[k]; }
        p[1] = std::clamp(p[1], t[1] - 0.18f * d, t[1] + 0.35f * d);   // (24/12) con la cabeza gacha la camara quedaba muy abajo y el brazo tapaba la cara
        Place(p, t); return true; }
    case kCFrente: case kCCostado: case kCEspalda: {
        if (!s_sub.face) { *why = "no hay ningun jugador a la vista"; return false; }
        float f[3]; Flat(s_sub.fw, f); const float r[3] = { f[2], 0.0f, -f[0] };
        const float d = DistFor(1.15f), cy = std::clamp(s_sub.c[1] * 0.55f, 0.5f, 1.3f);   // centro del cuerpo: un poco mas de la mitad de la altura de la cara
        const float* dir = i == kCFrente ? f : r; const float sg = i == kCEspalda ? -1.0f : 1.0f;
        t[0] = s_sub.c[0]; t[1] = cy; t[2] = s_sub.c[2];
        for (int k = 0; k < 3; k++) p[k] = t[k] + dir[k] * d * sg;
        p[1] = cy + 0.15f; Place(p, t); return true; }
    case kCLejos: {
        if (!gOk) { *why = "sin pelota ni jugador para apuntar"; return false; }
        const float d = std::max(28.0f, DistFor(14.0f));   // (30/11 07:59) con el zoom de la repeticion 28 m quedaban en las piernas: la distancia sale del FOV
        for (int k = 0; k < 3; k++) { t[k] = g[k]; p[k] = g[k] - hfl[k] * d; } t[1] = 0.0f; p[1] = std::clamp(d * 0.42f, 12.0f, 45.0f);
        Place(p, t); return true; }
    case kCPelota: {
        if (!s_sub.ball) { *why = "sin la pelota de este momento (el juego la da solo cuando dibuja su pasto 3D, en las tomas cercanas: pausar la repeticion en una toma cercana)"; return false; }
        const float d = DistFor(0.35f);
        for (int k = 0; k < 3; k++) { t[k] = s_sub.b[k]; p[k] = s_sub.b[k] - hfl[k] * d; } p[1] = (std::max)(0.0f, s_sub.b[1]) + 0.45f;   // (03/12) mirando un poco desde arriba (a ras del piso las hojas tapaban la pelota)
        Place(p, t); return true; }
    case kCOjos: case kCPelo: case kCTorso: case kCPies: {   // (30/11) planos cercanos: salen de la cara del jugador seguido
        if (!s_sub.face) { *why = "no hay ninguna cara a la vista"; return false; }
        float f[3]; Flat(s_sub.fw, f); const float r[3] = { f[2], 0.0f, -f[0] };
        if (i == kCOjos) { const float d = CloseDist(0.06f);
            for (int k = 0; k < 3; k++) { t[k] = s_sub.c[k] + s_sub.up[k] * 0.035f; p[k] = t[k] + s_sub.fw[k] * d; } }
        else if (i == kCPelo) { const float d = CloseDist(0.17f);
            for (int k = 0; k < 3; k++) { t[k] = s_sub.c[k] + s_sub.up[k] * 0.07f; p[k] = t[k] + r[k] * d; } p[1] += 0.05f; }
        else if (i == kCTorso) { const float d = CloseDist(0.32f);
            t[0] = s_sub.c[0]; t[1] = std::max(0.6f, s_sub.c[1] - 0.38f); t[2] = s_sub.c[2]; for (int k = 0; k < 3; k++) p[k] = t[k] + f[k] * d; }
        else { const float d = CloseDist(0.32f);
            t[0] = s_sub.c[0]; t[1] = 0.2f; t[2] = s_sub.c[2]; for (int k = 0; k < 3; k++) p[k] = t[k] + f[k] * d; p[1] = 0.45f; }
        Place(p, t); return true; }
    case kCRed: {   // (30/11 07:5x, Agustin: "revisa las redes") la red simulada mas cerca de la jugada, desde la cancha, a 5.5 m
        const float* ref = s_sub.ball ? s_sub.b : s_sub.face ? s_sub.c : s_sub.hp; float n[3];
        if (!RedesNetPos(ref, n) || !FinitePt(n)) { *why = "ninguna red de arco se simulo en este partido (red dormida desde que cargo, o redes.cpp sin engancharse: ver el log)"; return false; }
        const float inw[3] = { -n[0], 0.0f, -n[2] }; float d[3]; Flat(inw, d);
        t[0] = n[0]; t[1] = std::clamp(n[1], 0.6f, 1.6f); t[2] = n[2];
        for (int k = 0; k < 3; k++) p[k] = t[k] + d[k] * 5.0f; p[1] = 1.5f;   // (03/12) con el lente propio entra el arco entero (antes 18 cm de malla)
        Place(p, t); return true; }
    case kCPasto: {
        if (!gOk) { *why = "sin pelota ni jugador para apuntar"; return false; }
        // (30/11 06:3x, foto 07_pasto de Agustin: la mitad de abajo mostraba lo que hay debajo de la cancha) el plano cercano del juego esta a
        // ~0.9 m: a 0.16 m de alto el piso cercano quedaba cortado. Ahora 0.35 m de alto y 4 m atras: el piso visible empieza a ~1.6 m
        // (03/12) con el lente propio (plano cercano 0.1 m): a 0.3 m de alto y 2.2 m atras el borde de abajo de la foto toca el piso a ~0.65 m
        // (antes, con el plano cercano de la repeticion a 3.6 m, el piso cercano se cortaba y se veia lo de abajo de la cancha en blanco)
        for (int k = 0; k < 3; k++) { t[k] = g[k]; p[k] = g[k] - hfl[k] * 2.2f; } t[1] = 0.0f; p[1] = 0.30f;
        Place(p, t, 0.30f); return true; }
    }
    *why = "camara desconocida"; return false;
}

// ---------------------------------------------------------------- categorias
static bool CatSkip(const std::string& s) {
    return s.rfind("Diagn", 0) == 0 || s.rfind("C\xe1mara", 0) == 0 || s.rfind("Camara", 0) == 0 || s.rfind("Ajustes", 0) == 0 || s.rfind("Debug", 0) == 0 || s.rfind("Men", 0) == 0;
}
static bool Has(const std::string& s, const char* k) { return s.find(k) != std::string::npos; }
// camaras en las que importa cada categoria (bits de kC*)
static unsigned CatCams(const std::string& s) {
    const unsigned all = (1u << kCJuego) | (1u << kCCara) | (1u << kCFrente) | (1u << kCLejos) | (1u << kCPelota);
    const unsigned body = (1u << kCJuego) | (1u << kCFrente) | (1u << kCCostado) | (1u << kCEspalda);
    if (s.rfind("Cara", 0) == 0 || s.rfind("Piel", 0) == 0 || s.rfind("Sudor", 0) == 0) return (1u << kCJuego) | (1u << kCCara) | (1u << kCFrente) | (1u << kCOjos);
    if (s.rfind("Pelo", 0) == 0) return (1u << kCJuego) | (1u << kCCara) | (1u << kCFrente) | (1u << kCPelo);
    if (s.rfind("Cuerpo", 0) == 0 || s.rfind("Kits", 0) == 0 || s.rfind("Ropa", 0) == 0) return body | (1u << kCTorso);
    if (s.rfind("Pasto", 0) == 0) return (1u << kCJuego) | (1u << kCLejos) | (1u << kCPelota) | (1u << kCPasto) | (1u << kCPies);
    if (s.rfind("Cancha", 0) == 0) return (1u << kCJuego) | (1u << kCLejos) | (1u << kCPelota) | (1u << kCPasto);
    if (s.rfind("Viento", 0) == 0) return (1u << kCJuego) | (1u << kCFrente) | (1u << kCLejos) | (1u << kCPelo) | (1u << kCTorso) | (1u << kCRed);
    if (s.rfind("Estadio", 0) == 0) return all | (1u << kCPies) | (1u << kCRed);
    if (Has(s, "Ilumin") || s.rfind("Sombras", 0) == 0 || s.rfind("Post", 0) == 0 || s.rfind("Color", 0) == 0) return all;
    return (1u << kCJuego) | (1u << kCFrente) | (1u << kCLejos);
}
static unsigned ViewCams(const DebugParam& d) {
    const std::string s = d.section;
    if (s == "Piel" || s == "Boca" || s == "Cejas") return (1u << kCCara) | (1u << kCFrente) | (1u << kCOjos);
    if (s == "Ropa") return (1u << kCFrente) | (1u << kCCostado) | (1u << kCEspalda) | (1u << kCTorso);
    if (s == "Pasto") return (1u << kCJuego) | (1u << kCLejos) | (1u << kCPelota) | (1u << kCPasto) | (1u << kCPies);
    if (s == "Viento") return (1u << kCFrente) | (1u << kCPelo) | (1u << kCTorso) | (1u << kCRed);
    if (s == "Editor") return 0;   // solo tienen sentido en el visor del editor (se prueban en la prueba automatica)
    if (d.idx == 426) return (1u << kCFrente) | (1u << kCCara);   // esqueleto
    return (1u << kCJuego) | (1u << kCCara) | (1u << kCFrente) | (1u << kCLejos) | (1u << kCPasto);   // vista de diagnostico y vista del motor
}

struct PcCat { std::string name; std::vector<int> groups; std::vector<int> toggles; unsigned cams = 0; };
static std::vector<PcCat> BuildCats() {
    std::vector<PcCat> v;
    for (int i = 0; i < (int)g_cfg.groups.size(); i++) {
        const MenuGroup& g = g_cfg.groups[i]; if (CatSkip(g.section)) continue;
        PcCat* c = nullptr; for (auto& x : v) if (x.name == g.section) { c = &x; break; }
        if (!c) { v.push_back(PcCat()); c = &v.back(); c->name = g.section; c->cams = CatCams(g.section); }
        c->groups.push_back(i);
        if (g.tIdx >= 0 && g.tIdx < kParamCount && g_cfg.live[g.tIdx][g.tComp] >= 0.5f) c->toggles.push_back(i);
    }
    return v;
}

// ---------------------------------------------------------------- PRUEBA POR TEMA, SIN MOVER LA CAMARA (03/12 sg9jj5)
// Agustin 03/12 18:39: "haceme una vista debug para probar todas las sombras en la prueba automatica... una que solo ejecute capturas activando y
// desactivando y modificando parametros, sin mover la camara y yo te pongo distintas camaras ... las capturas guardalas en una carpeta para mi y
// en alta calidad"; 18:40: "incluye vistas debug reales para la luz y todo lo visto en el shader", "no solo de las sombras, de todo (el dx11
// entero)"; 18:41: "centra la vista en diagnostico con un selector: vista de piel, sombras, sss, detalles faciales, expresiones, redes, viento,
// kits, torso".
// Es la misma maquina de la prueba completa con UNA sola camara: la que hay en pantalla al apretar el boton (la del partido, la de la repeticion
// o la camara libre donde la dejo Agustin; solo se pone el reloj en pausa). Del tema elegido: la base medida, el perfil de la placa por shader,
// el tema entero apagado (cuanto cuesta y cuanto cambia), el juego sin el mod, cada vista de depuracion (las reales de la luz, fila 615, y la
// de la sombra por personaje, 614, van en todos los temas), y despues cada tarjeta del tema dada vuelta (medida 2 s) y cada opcion en cada valor
// (foto de las que cambian la imagen). Carpeta PES21FX\diagnostico\tema_<tema>_<fecha>\capturas (fotos JPG calidad 0.98 sin reducir el color).
// Una tarjeta entra en el tema si su categoria empieza con una clave de secs o su titulo contiene una de titles (y ninguna de nots); todo en
// minusculas y sin acentos. views = secciones de kDebugParams que se fotografian.
struct PcTema { const char* name; const char* slug; const char* secs; const char* titles; const char* nots; const char* views; bool sun, clips, shaders;
    const char* notSecs; int probe; int maxShots; };   // (08/12 xkjcco) notSecs: categorias que no entran; probe: datos propios cuadro a cuadro (kPr*); maxShots: tope de fotos (0 = sin tope)
// (08/12 xkjcco) seccion Debug: sondas de datos de cada tema (datos_para_claude\sonda.csv)
enum { kPrNone = 0, kPrCejas, kPrSol, kPrVol, kPrKit, kPrExpr, kPrSss, kPrLuz, kPrTodo, kPrPier, kPrMov };   // (20/12 b) kPrPier: piernas en el Editar con la camara del mouse   // (20/12) kPrTodo: vista completa (piel, luz, sombras, materiales y texturas en la misma prueba)   // (20/12 tc7k1c) kPrSss / kPrLuz: recorrido con la camara del juego (flechas y analogicos inyectados)   // (14/12 tc7k1c) kPrExpr: cada gesto, huesos, topes y parpados
static const PcTema kTemas[] = {
    { "Sombras y oclusion", "sombras", "sombras", "sombra|oclusi|gtao|cavidades|tipo lumen|ssgi", "", "pasto|contacto", true, false, false },
    { "Luz e iluminacion global", "luz", "iluminaci|cancha y cielo", "rebote|reflejo|luz de|brillo", "editor", "pasto", true, false, false },
    { "Piel", "piel", "piel|sudor", "piel|tono", "", "piel", false, false, false },
    { "SSS (luz dentro de la piel)", "sss", "", "sss|dispersi|ambiente sobre la piel|brillo de piel|contraluz|rubor|piel fina", "", "piel", true, false, false },
    { "Detalles faciales", "cara", "cara", "cavidades|detalle de textura de la cara|caras genericas", "gesto|expresi|animaci|clips|editor|fisica de la", "piel|cejas|boca", false, false, false },
    { "Expresiones y gestos", "expresiones", "", "gesto|expresi|animaci|clips|rubor", "", "esqueleto", false, false, false },
    { "Redes de los arcos", "redes", "", "redes|banderas y red", "", "viento", false, true, false },
    { "Viento", "viento", "viento", "viento|inercia|banderin", "", "viento", false, true, false },
    { "Kits y ropa", "kits", "kits|ropa", "kits|tela|camiseta|dorsal", "", "ropa", false, false, false },
    { "Torso y cuerpo", "torso", "cuerpo", "torso|cuerpo|musculatura|cuello", "", "piel|esqueleto", false, false, false },
    { "Pelo, cejas y vello", "pelo", "pelo", "pelo|ceja|vello|pesta|barba", "", "cejas|pelo", true, false, false },
    { "Pasto y cancha", "pasto", "pasto|cancha", "pasto|cesped", "", "pasto", true, false, false },   // (15/12 tc7k1c) con el sol en varias posiciones (contraluz, sol bajo)
    { "Estadio y publico", "estadio", "estadio", "publico|estadio|carteles", "", "", false, false, false },
    { "Color y post-procesado", "post", "color|post", "", "", "", false, false, false },
    { "Todo el mod (largo)", "todo", "*", "", "", "*", true, true, true },
    // (14/12 68b8mw, Agustin: "realice una prueba de diagnostico de los ojos ... pero no hay una prueba para eso") ojos y pestanas: cada
    // tarjeta de ojos / iris / pupila / pestanas dada vuelta y cada opcion, con el sol en varias posiciones (la luz del iris, la pupila).
    // Va despues de "Todo el mod" para no correr los numeros de los temas que ya estan elegidos en el menu
    { "Ojos y pestanas", "ojos", "", "ojos|iris|pupila|pesta", "gesto|expresi|cerrar / abrir", "cejas|ojos", true, false, false },
    // (14/12 tc7k1c, Agustin: "una prueba de diagnostico como hacemos ahora con la camara normal, quitando las opciones de cuerpo musculatura y
    // enfocandolo en lo visual y la luz sombras, reactividad detalles piel, kits, detalles ropa, pelo") todo lo visual de una vez, sin el cuerpo
    // (musculatura, fisica, animaciones, gestos), con el sol en varias posiciones; y la boca por separado
    { "Visual: luz, sombras, piel, kits y pelo", "visual", "iluminaci|sombras|cancha y cielo|piel|sudor|cara|kits|ropa|pelo|color|post",
        "", "musculatura|fisica|simulacion|animaci|clips|gesto|expresi|editor|esqueleto|teselacion|inflar|ver a traves|cuadricula|rendimiento|comparar|sin short|ocultar",
        "piel|cejas|ojos|pelo|ropa|boca", true, false, false, "cuerpo|viento|estadio" },
    { "Boca y dientes", "boca", "", "boca|diente|encia|lengua|labio", "gesto|expresi", "boca", false, false, false },
    // (15/12 q6o44g, Agustin: "una vista de prueba que recorra los pelos en si ademas de las hebras para ver su reaccion a la luz y los efectos
    // de las tarjetas de pelo") solo el pelo de la cabeza y la barba (tarjetas del modelo y hebras), sin cejas, pestanas, vello ni viento: cada
    // tarjeta del menu de pelo dada vuelta y cada opcion, con el sol en varias posiciones (contraluz, de costado, de frente) y las vistas de
    // hebras (direccion, pigmento, solo la luz de fibras). Va antes de la seccion Debug para no correr sus numeros
    { "Pelo a la luz: tarjetas y hebras", "pelo_luz", "pelo", "pelo|hebra|barba", "ceja|pesta|vello|viento|fisica", "pelo", true, false, false },
    // (15/12 q6o44g, Agustin: "y una para probar las sombras de boca con respecto a la direccion del sol") las mismas tarjetas de "Boca y
    // dientes", pero con el sol en varias posiciones: la sombra de los labios sobre los dientes y la oclusion de adentro segun de donde viene la luz
    { "Boca: sombras segun el sol (con gestos)", "boca_sol", "", "boca|diente|encia|lengua|labio", "gesto|expresi", "boca", true, false, false },
    // (15/12 tc7k1c, Agustin: "una prueba de antialiasing con vistas debugs reales") cada tarjeta y opcion del antialiasing temporal y de la
    // nitidez, mas las tres vistas reales del resolve del TAA (w641: bordes, movimiento, mezcla con el cuadro anterior) con sus porcentajes.
    // OJO: la prueba pone el reloj en pausa, asi que la vista de movimiento sale casi toda "quieto"; para ver el movimiento se prende a mano jugando
    { "Antialiasing y nitidez", "antialiasing", "", "antialiasing|nitidez|taa", "", "antialiasing", false, false, false },
    // (08/12 xkjcco, Agustin: "crea en la seccion de pruebas automaticas una seccion debug de prueba de las cejas, el sol, la luz volumetrica y los
    // detalles del kit") van aparte en el menu (PruebaDebug*): ademas de las tarjetas y las vistas, cada uno guarda datos propios cuadro a cuadro
    // (sonda.csv) para que los hilos verifiquen un cambio con fotos y numeros sin pedirle pruebas a mano. Tope de fotos: la carpeta capturas ya
    // pasa 1,2 GB
    { "Debug: cejas con hebras", "debug_cejas", "", "ceja|pesta", "gesto", "cejas", false, false, false, "", kPrCejas, 60 },
    { "Debug: sol", "debug_sol", "", "sol realista|sol de calidad|sol libre|curva del dia|sol dinamico|daylight|sol fisico|atmosfera|sombra del sol|sombras fisicas|filtro de sombras|definicion de sombras|sol visible",
        "volumetric|rayos|god rays|pasto|nubes", "pasto", true, false, false, "", kPrSol, 60 },
    { "Debug: luz volumetrica", "debug_volumetrica", "", "volumetric|rayos de sol|god rays|niebla|bruma", "nubes", "pasto", true, false, false, "", kPrVol, 60 },
    { "Debug: detalles del kit", "debug_kit", "kits", "camiseta|short|dorsal|estampad|sponsor|pliegue|arrugas din|tela|medias|sombra limpia sobre los kits",
        "editor y los menus|redes|viento|simulacion|distancia y rendimiento|comparar|sin short|ocultar la camiseta|torso original", "ropa", false, false, false, "ropa (fisica)|cuerpo|sudor", kPrKit, 60 },
    // (14/12 tc7k1c, Agustin: "las expresiones en debug deberian probar cada expresion, los huesos, los movimientos, los limites, parpados, etc",
    // "con textos") cada gesto del mod de a uno (a fondo y, los que tienen dos sentidos, para los dos lados), una foto de cada uno y en
    // sonda.csv cuanto mueve cada hueso de la cara el juego y cuanto le suma el mod (mm y grados), el tope y los huesos al tope
    // (debugvista.cpp). Mientras corre, la tabla de huesos se ve en pantalla.
    { "Debug: expresiones", "debug_expresiones", "", "gesto|expresiones mas marcadas|parpad", "arrugas|fisica de la|publico", "esqueleto|expresiones", false, false, false, "", kPrExpr, 90 },
    // (20/12 tc7k1c, Agustin: "podes crear un debug de sss y de piel asi como de luz sombras como el que tenemos ahora de prueba automatica que
    // recorra moviendo las camaras in game con el teclado y moviendo lentamente con las flechitas y el analogico te lo configuro en camara lenta")
    // con la camara del juego la prueba aprieta sola las flechas y los analogicos despacio (keyblock.cpp KeyInjectSet) y anota cuadro a cuadro
    // si la cara tiene SSS en textura, cuantas cabezas / cuerpos, la camara y el sol; fotos en el punto mas lejos de cada movimiento
    { "Debug: SSS y piel (recorrido de camara)", "debug_sss_piel", "piel", "sss|dispersi|piel|tono|contraluz|rubor|brillo de piel|grosor", "editor", "piel", true, false, false, "", kPrSss, 140 },
    { "Debug: luz y sombras (recorrido de camara)", "debug_luz_sombras", "sombras|iluminaci", "sombra|oclusi|gtao|luz de|rebote|reflejo|brillo", "editor|pasto", "contacto", true, false, false, "", kPrLuz, 140 },
    // (20/12 tc7k1c, Agustin: "vistas debugs de materiales texturas cargadas, que valores se le dan, como les afecta la luz como les afecta el sol,
    // la bruma el ambient oclussion el sss, etc ... en la misma vista ... es una vista completa", "piensa como un developer") TODO en una sola
    // prueba: el recorrido de camara, cada vista de depuracion de piel / luz / sombras / materiales con la camara girando y, por captura, un
    // .txt con rendimiento, lo que se recalcula por segundo, sol, sombras, SSS, las texturas puestas en la cara y el cuerpo y el log
    { "Debug: vista completa (todo, con datos en pantalla)", "debug_vista_completa", "piel|sombras|iluminaci|pelo|pasto|sudor|cara|cuerpo|color|kits|post|cancha", "",
        "editor|redes|viento", "", true, false, false, "viento|ropa|menus|camara|diagnostico|estadio", kPrTodo, 0 },   // las vistas las pone AddProbeSteps (todas, con la camara girando)
    // (20/12 b tc7k1c, Agustin: "hay muchos problemas de las piernas crea una vista de debug especifica para el modo editar, animaciones vos move
    // la camara con el mouse, haciendo doble click para el zoom yo te coloco una animacion y vos no tenes que cambiar la animacion con las flechas
    // probar activar desactivar al igual con la inercia y demas grupos musculares", "asi tambien revisando el uv de la pierna y de la media") en el
    // visor del Editar con la animacion que puso Agustin: la prueba NO aprieta teclas; mueve la camara del mouse del visor (menumouse.cpp
    // MenuViewCamTest: giro, altura, distancia y zona del cuerpo como el doble clic), prende y apaga de a uno lo de las piernas (todo, contraccion,
    // inercia y rebote, cada grupo, venas, relieve) y pone las vistas de piernas (UV y su estiramiento, UV de la media, normal, tension, relieve,
    // esqueleto). Sin tarjetas ni sol (el Editar no tiene sol). Por captura, ademas, el reloj de los musculos y la rodilla / tension / rebote de cada pierna
    { "Debug: piernas en el Editar (camara del mouse)", "debug_piernas", "", "", "", "", false, false, false, "", kPrPier, 0 },
    // (23/12 tc7k1c) al mover la camara y el sol: pruebamov.inl (no usa los pasos de aca)
    { "Debug: en movimiento (sombras, rayos, SSS, bordes)", "debug_movimiento", "", "", "", "", false, false, false, "", kPrMov, 0 },
};
constexpr int kTemaN = (int)(sizeof kTemas / sizeof kTemas[0]);
constexpr int kDbgN = 10, kDbgFirst = kTemaN - kDbgN;   // los ultimos kDbgN son la seccion Debug
// minusculas y sin acentos (el menu esta en latin-1; por las dudas tambien UTF-8)
static std::string Norm(const std::string& s) {
    std::string o; o.reserve(s.size());
    for (size_t i = 0; i < s.size(); i++) { unsigned char c = (unsigned char)s[i];
        if (c == 0xc3 && i + 1 < s.size() && (unsigned char)s[i + 1] >= 0x80 && (unsigned char)s[i + 1] < 0xc0) { c = (unsigned char)((unsigned char)s[++i] + 0x40); }
        switch (c) { case 0xe1: case 0xc1: c = 'a'; break; case 0xe9: case 0xc9: c = 'e'; break; case 0xed: case 0xcd: c = 'i'; break; case 0xf3: case 0xd3: c = 'o'; break;
            case 0xfa: case 0xda: case 0xfc: case 0xdc: c = 'u'; break; case 0xf1: case 0xd1: c = 'n'; break; default: c = (unsigned char)tolower(c); }
        o += (char)c; }
    return o;
}
static bool KeyHit(const std::string& t, const char* keys, bool prefix) {
    if (!keys || !*keys) return false; if (keys[0] == '*') return true;
    for (const char* p = keys; *p; ) { const char* e = strchr(p, '|'); const size_t n = e ? (size_t)(e - p) : strlen(p);
        if (n) { const size_t at = t.find(std::string(p, n)); if (prefix ? at == 0 : at != std::string::npos) return true; }
        if (!e) break; p = e + 1; }
    return false;
}
static bool TemaHasGroup(int tema, const MenuGroup& g) {
    if (tema < 0 || tema >= kTemaN || CatSkip(g.section)) return false;
    const PcTema& t = kTemas[tema]; const std::string ti = Norm(g.title);
    if (KeyHit(ti, t.nots, false)) return false;
    if (t.notSecs && KeyHit(Norm(g.section), t.notSecs, true)) return false;
    return KeyHit(Norm(g.section), t.secs, true) || KeyHit(ti, t.titles, false);
}
static bool TemaHasView(int tema, const DebugParam& d) {
    if (tema < 0 || tema >= kTemaN) return false;
    if (kTemas[tema].probe == kPrTodo || kTemas[tema].probe == kPrPier) return false;   // (20/12) la vista completa fotografia cada vista con la camara girando (AddProbeSteps)
    const std::string sec = Norm(d.section); if (sec == "editor") return false;
    if (sec == "luz") return true;                                   // 614 (sombra por personaje) y 615 (vista real de la luz): en todos los temas
    if (d.idx == 426) return KeyHit("esqueleto", kTemas[tema].views, false);
    if (sec == "diagnostico") return !(d.idx == 429 && d.comp == 1);   // vista de diagnostico y vista del motor: en todos (el alambre no)
    return KeyHit(sec, kTemas[tema].views, false);
}
// nombre de cada vista para la foto (615 y 429 tienen una vista por valor)
static std::string ViewLabel(const DebugParam& d, float v) {
    static const char* const k615[] = { "", "oclusion final", "luz de ambiente (blanco) o de sol (negro)", "oclusion de entrada", "oclusion del juego", "GTAO sola", "capsulas", "micro sombras",
        "oclusion del brillo", "materiales", "sombra del sol que llega", "luz difusa sin texturas", "brillo solo", "sombra del juego contra la del mapa", "pasto: sombra entre hojas (rojo = tapada)", "pasto: luz en las puntas (rojo gana, azul pierde)",
        "SSS alcance por zona", "SSS contra luz directa (rojo gana, azul pierde)", "SSS capas del perfil que se resuelven", "mapa de la cara grosor", "mapa de la cara curvatura", "mapa de la cara oclusion propia",
        "material aspereza", "material fuerza del brillo", "material translucidez", "material canal W",
        "ambiente por jugador reparto (magenta = sin sonda)", "ambiente por jugador que sonda" };
    static const char* const k429[] = { "", "luz difusa", "luz especular", "normales", "normales de mundo", "albedo", "profundidad", "oclusion", "sombra del sol", "solo luz", "material" };
    const int i = (int)lroundf(v);
    if (d.idx == 615 && d.comp == 0 && i >= 1 && i <= 27) return std::string("luz real ") + k615[i];
    if (d.idx == 429 && d.comp == 0 && i >= 1 && i <= 10) return std::string("motor ") + k429[i];
    if (d.idx == 614) return "sombra por personaje (damero = usa el atlas)";
    if (d.idx == 526 && i >= 3 && i <= 7) { static const char* const k526[] = { "cuanto oscurece (rojo)", "que la proyecta", "distancia al que la proyecta", "regla de cada punto", "largo del rayo" }; return std::string("contacto ") + k526[i - 3]; }   // (15/12 tc7k1c)
    if (d.idx == 641 && d.comp == 3 && i >= 1 && i <= 3) { static const char* const kAA[] = { "", "bordes que suaviza", "movimiento de cada pixel", "mezcla con el cuadro anterior" }; return std::string("antialiasing ") + kAA[i]; }
    if (d.idx == 107 && d.comp == 3 && i >= 1 && i <= 8) {   // (15/12 tc7k1c) cada vista del pasto con su nombre
        static const char* const k107[] = { "", "UV del atlas", "desgaste y oclusion de la mata", "normal de la hoja", "lejos (rojo) / cerca (verde)", "sombra real que leen las hojas",
            "reaccion a la pelota y los botines", "suelo que copia cada hoja", "hojas pintadas de cal (lineas)" };
        return std::string("pasto ") + k107[i]; }
    if (d.idx == 12 && d.comp == 3) {   // (14/12 tc7k1c) cada vista de diagnostico con su nombre (antes todas salian con el mismo)
        static const struct { int v; const char* n; } k12[] = { { 2, "solo rebote de luz" }, { 3, "sol y grosor de piel" }, { 4, "sombras de contacto" }, { 5, "nubes" }, { 6, "cascadas del sol" },
            { 7, "sombra del sol con penumbra" }, { 8, "angulo del sol" }, { 9, "luz que cruza la piel" }, { 10, "luz del sol sin texturas" }, { 11, "luz volumetrica sola" }, { 12, "cobertura de sombras" },
            { 13, "cobertura de piel" }, { -3, "pixeles por texel del mapa de sombras" } };
        for (auto& e : k12) if (e.v == i) return std::string("diagnostico ") + e.n; }
    return d.name;
}
int PruebaTemaCount() { return kDbgFirst; }   // (08/12) el selector de temas no muestra los de Debug (tienen sus botones)
int PruebaDebugCount() { return kDbgN; }
const char* PruebaDebugName(int i) { return kTemas[kDbgFirst + std::clamp(i, 0, kDbgN - 1)].name + 7; }   // sin "Debug: "
const char* PruebaDebugHelp(int i) {
    static const char* const k[kDbgN] = {
        "Que cara elige, a que distancia, si se dibujan; quieta 5 s, acercando, alejando y girando la camara (cuenta cuadros sin cejas y parpadeos)",
        "Direccion y altura del sol (juego y cielo), color, exposicion, pasadas del sol; sol libre en 12 posiciones y cada tarjeta del sol",
        "Rayos de sol: cada tarjeta y opcion, el sol en 12 posiciones (los rayos dependen del sol) y la luminancia de cada foto",
        "Camiseta, short, estampados, pliegues y tela: cada tarjeta y opcion, mas fotos con zoom x2 y x4 al centro de la pantalla",
        "Cada gesto del mod de a uno (enojo, sonrisa, asombro, hablar, grito, puchero, cejas, mordida, parpados, lengua...): foto y, por hueso de la cara, cuanto lo mueve el juego y el mod, el tope y cuales llegan al tope",
        "Mueve sola la camara del juego con las flechas y los analogicos, despacio (pone el juego en camara lenta antes): cuadro a cuadro si cada cara tiene SSS en textura, cabezas y cuerpos con cuadro, distancia; tarjetas de piel y SSS",
        "Mueve sola la camara del juego con las flechas y los analogicos, despacio: cuadro a cuadro el sol, la luz, la exposicion y la oclusion mientras gira; tarjetas de sombras y luz",
        "TODO junto y a fondo (larga; suena Windows al terminar): cambia sola de camara (juego, lejos, cuerpo, cara, pelo, torso, botines, pelota, pasto, red), gira y panea; cada vista de depuracion desde la camara donde se ve y, por captura, rendimiento, que se recalcula por segundo, sol, sombras, texturas cargadas y errores del log",
        "En el visor del Editar con la animacion que pongas (no aprieta flechas): gira y acerca la camara del mouse a piernas, rodilla, media y muslo; prende y apaga de a uno inercia, rebote, contraccion, cada grupo, venas y relieve; vistas de UV (pierna y media), normal, tension, relieve y esqueleto, con datos de cada pierna",
        "Mejor en una repeticion con jugadores cerca; tarda de 4 a 10 minutos y dice cuanto falta. Recorre 5 jugadores con las camaras reales, la cara de cerca y el cuerpo desde arriba, con el sol moviendose, y la pelota. Despues, por tema (piel, SSS, pelo, ojos, boca, kits, piernas, sombras, luz y rayos, sol, pasto, redes, bordes, color, estadio): apaga lo del tema, dice si se nota y saca cada vista. Al final gira por el mismo camino cambiando una cosa por vez. Deja textos, fotos y un RESUMEN" };
    return k[std::clamp(i, 0, kDbgN - 1)]; }
const char* PruebaTemaName(int i) { return kTemas[std::clamp(i, 0, kTemaN - 1)].name; }
int PruebaTemaCards(int i) { int n = 0; for (auto& g : g_cfg.groups) if (TemaHasGroup(i, g)) n++; return n; }   // con g_cfgMutex tomado (lo llama el menu)

// ---------------------------------------------------------------- estado
enum { kSCam, kSBase, kSProf, kSState, kSCatOff, kSCatSolo, kSView, kSSlider, kSCard, kSOpt, kSShList, kSShOff, kSShHi, kSClip, kSSun, kSMove };   // (08/12 xkjcco) kSMove: la camara se mueve (o se queda quieta) unos segundos mientras la sonda anota cada cuadro   // (30/11 07:58) kSSun: sol libre   // (30/11 06:35) shaders uno por uno y grabaciones del viento   // kSSlider ya no se usa (lo reemplaza el recorrido kSCard / kSOpt)
struct PcStep { int kind = 0, cam = 0, cat = -1, gi = -1, si = -1, idx = -1, comp = 0; float val = 0; std::string label;
    bool sweep = false; int tIdx = -1, tComp = 0; float tv = -1.0f;
    bool clip = false; uint64_t sh = 0; char shType = 0; int alt = 0;
    float fov = -1.0f, secs = 0.0f; int gIdx = -1, gComp = 0; float gVal = 0.0f; int lv = 0;
    float in[4] = {}; int dirs = 0; bool inj = false; int btn = 0;
    int hIdx = -1, hComp = 0; float hVal = 0.0f;
    int bCam = -1; float orb = 0.0f, pan = 0.0f, rise = 0.0f;   // (22/12 tc7k1c) kSMove con la camara libre: desde que camara (kC..., -1 = la del juego), giro alrededor del jugador (grados), paneo de costado (m, a un lado y al otro) y subida (m)
    bool vc = false; float vcYaw0 = 0.0f, vcSpan = 0.0f, vcPitch = 0.0f, vcZoom = 1.0f; int vcZone = 0; };   // (20/12 b) vc: camara del mouse del visor del Editar (grados; zona 0 todo, 1 piernas, 2 rodilla, 3 media, 4 muslo)   // (20/12) hIdx: gesto u opcion que se sostiene durante el movimiento (kSMove)   // (20/12) inj: kSMove con la camara del juego, flechas (dirs) y analogicos (in = lx, ly, rx, ry) inyectados   // (15/12 q6o44g) kSSun de "Boca: sombras segun el sol": gesto que se sostiene (gIdx / gComp / gVal) y vista real de la luz (lv = x615)
//   // (08/12 xkjcco) kSMove: fov = factor de zoom del lente (< 0 = sin cambio), secs = duracion; val = metros hacia adelante, tv = grados de giro   // clip: grabacion del viento; sh: shader del mod que se apaga / pinta   // sweep: recorrido de opciones; tv >= 0: prende la tarjeta (tIdx / tComp) para probar la opcion
struct PcShot { int cam = 0, kind = 0, cat = -1; std::string label, file; float diff = 0; bool measured = false; PerfRun pr; double gpuMs = 0, zone[kGpuZoneN] = {};
    bool sweep = false; int gi = -1, si = -1; float val = 0, tv = -1.0f; float lum = 0; int nonFinite = 0;
    uint64_t sh = 0; char shType = 0; float cover = 0, motion = 0, motionMax = 0; double gpuBase = 0; int alt = 0; };   // cover: parte de la pantalla donde dibuja el shader; motion: movimiento medio entre cuadros de la grabacion   // lum: luminancia media de la foto (0..1); nonFinite: celdas NaN / infinitas
struct PcCamRes { bool ok = false; std::string why; float noise = 0; std::vector<float> base; PerfRun pr; double gpuMs = 0, zone[kGpuZoneN] = {}; std::string prof;
    bool sok = false; float snoise = 0; std::vector<float> sbase; PerfRun spr; double sgpuMs = 0; };   // s*: la base del recorrido de opciones
struct PcTouch { int idx, comp; float orig; };
struct PcState {
    bool active = false; std::vector<PcStep> steps; size_t si = 0; int phase = 0, wait = 0;
    std::vector<PcCat> cats; PcCamRes cam[kCamN]; std::vector<PcShot> shots; std::vector<std::string> camShots[kCamN];
    std::vector<PcTouch> touched;          // lo que cambio el paso en curso (se vuelve atras al terminarlo)
    float fcSaved[4] = {}, followSaved = 0, meterSaved = 0; bool fcWasOn = false; float fcPos[3] = {}, fcYaw = 0, fcPitch = 0;
    bool solo = false; unsigned camMask = 0xFFFF; int tema = -1;   // tema >= 0: prueba por tema, sin mover la camara (kTemas)
    std::wstring dir; char date[32] = {}; std::string status, scene; FILE* prog = nullptr; long long logOff = 0; size_t nGroups = 0;
    PerfWin pw; double t0 = 0, g0 = 0, z0[kGpuZoneN] = {}; int g0N = 0; double measEnd = 0; int profRuns0 = 0; double profT0 = 0;
    std::vector<float> grabA; double startT = 0; int faceTries = 0;
    bool sunBuilt = false, all = true, sweepBuilt = false; size_t sweepFirst = 0; int extSkipped = 0, hangSkipped = 0;
    std::vector<std::string> sweepSecs; int sweepCam[64] = {};
    std::vector<float> cardRef; int cardRefGi = -1;     // foto de la tarjeta recien prendida: referencia de sus opciones
    std::set<std::string> hang; std::vector<std::string> hangList;
    bool clipsBuilt = false; size_t clipFirst = 0; int shMouthSkip = 0;
    // grabacion en curso
    int recN = 0, recFrame = 0; double recEnd = 0, recSum = 0, recMax = 0; std::vector<float> recPrev; std::wstring recDir;
    std::vector<float> recFirst;   // (30/11 07:58) primer cuadro de la grabacion (desgaste)
    std::vector<float> pre;   // (30/11 07:5x) foto de referencia justo antes del cambio (recorrido y shaders)
    // (08/12 xkjcco) seccion Debug
    int probe = 0, maxShots = 0, nPhotos = 0, capped = 0;
    bool gameCam = false;   // (08/12 xkjcco) por tema / Debug con la camara normal del juego: no se prende la camara libre ni se mueve la camara
    int mvCam = -1; float mvBase[5] = {}, mvTgt[3] = {}, mvLens = -1.0f; bool mvFar = false, bypassSet = false, bypassSaved = false; double partT = 0; size_t partSi = 0;   // (22/12 tc7k1c)
    double mvStart = 0; int mvFrames = 0, mvNoBrow = 0, mvNoMeas = 0, mvBlink = 0, mvLastOn = -1; bool mvShot = false; float mvFov0 = -1.0f;
    // (20/12) datos a fondo del paso en movimiento: tiempo de cada cuadro, ms de la placa y contadores de lo que se recalcula
    double mvLastT = 0, mvDt = 0, mvDtSum = 0, mvDtMax = 0, mvG0 = 0, mvZ0[kGpuZoneN] = {}; int mvDtN = 0, mvJerk = 0, mvG0N = 0; unsigned mvC0[kDcN] = {}; bool mvShotA = false;
    double mvSeqT = 0, mvMoSum = 0, mvMoMax = 0; int mvSeqN = 0, mvMoN = 0; std::wstring mvSeqDir;   // (20/12) secuencia corta del paso (1 cuadro cada 0.5 s) y cuanto cambia la imagen entre lecturas (vibracion)
    std::vector<std::string> probeSum;
};
static PcState s_p;
static float s_vcNow[3] = {};   // (20/12 b) giro de la camara del mouse que pidio la prueba en este cuadro (grados)
static const char* const kVcZone[5] = { "cuerpo entero", "piernas", "rodillas", "tobillo y media", "muslo y short" };

// aislamiento manual (PruebaIsolate)
static std::vector<PcTouch> s_iso; static int s_isoCat = -1, s_isoMode = 0; static std::string s_isoName;
static bool MovOn(); static float MovProgress(); static const char* MovLabel(); static void MovStart();   // pruebamov.inl
bool PruebaActive() { return s_p.active || !s_iso.empty() || MovOn(); }
bool PruebaRunning() { return s_p.active || MovOn(); }
bool PruebaProbeDeep() { return MovOn() || s_p.active && (s_p.probe == kPrSss || s_p.probe == kPrLuz || s_p.probe == kPrTodo || s_p.probe == kPrPier); }   // (20/12) debugvista.cpp: vista Debug real en pantalla
const char* PruebaStepLabel() { if (MovOn()) return MovLabel(); return (s_p.active && s_p.si < s_p.steps.size()) ? s_p.steps[s_p.si].label.c_str() : ""; }
bool PruebaProbeIsExpr() { return s_p.active && s_p.probe == kPrExpr; }   // (14/12 tc7k1c) debugvista.cpp: muestra la tabla de huesos de la cara
const std::string& PruebaStatus() { return s_p.status; }
float PruebaProgress() { if (MovOn()) return MovProgress(); return s_p.steps.empty() ? 0.f : (float)s_p.si / (float)s_p.steps.size(); }

static void Prog(const char* fmt, ...) {
    char b[900]; va_list ap; va_start(ap, fmt); vsnprintf(b, sizeof b, fmt, ap); va_end(ap);
    if (s_p.prog) { SYSTEMTIME st; GetLocalTime(&st); fprintf(s_p.prog, "[%02d:%02d:%02d.%03d] %s\r\n", st.wHour, st.wMinute, st.wSecond, st.wMilliseconds, b); fflush(s_p.prog); }
}
static void SetVal(std::vector<PcTouch>& t, int idx, int comp, float v) {
    if (idx < 0 || idx >= kParamCount || comp < 0 || comp > 3) return;
    bool seen = false; for (auto& x : t) if (x.idx == idx && x.comp == comp) { seen = true; break; }
    if (!seen) t.push_back({ idx, comp, g_cfg.live[idx][comp] });
    g_cfg.live[idx][comp] = v;
}
static void Undo(std::vector<PcTouch>& t) { for (auto it = t.rbegin(); it != t.rend(); ++it) g_cfg.live[it->idx][it->comp] = it->orig; t.clear(); }
static void CatOff(std::vector<PcTouch>& t, const PcCat& c) { for (int gi : c.toggles) { const MenuGroup& g = g_cfg.groups[gi]; SetVal(t, g.tIdx, g.tComp, 0.0f); } }

static std::wstring Slug(const std::string& s, size_t max = 30) {
    std::wstring o; for (unsigned char ch : s) { if (o.size() >= max) break; if (isalnum(ch)) o += (wchar_t)tolower(ch); else if (!o.empty() && o.back() != L'_') o += L'_'; }
    while (!o.empty() && o.back() == L'_') o.pop_back(); return o.empty() ? L"x" : o;
}
static std::string W2A(const std::wstring& w) { std::string o; for (wchar_t c : w) o += (c < 128 ? (char)c : '_'); return o; }
static void WriteFile(const std::wstring& p, const std::string& s) { if (FILE* f = _wfopen(p.c_str(), L"wb")) { fwrite(s.data(), 1, s.size(), f); fclose(f); } }
static void AppendFile(const std::wstring& p, const std::string& s) { if (FILE* f = _wfopen(p.c_str(), L"ab")) { fwrite(s.data(), 1, s.size(), f); fclose(f); } }
static std::wstring CamSub(int c) { wchar_t n[64]; swprintf(n, 64, L"%02d_%hs\\", c, kCamSlug[c]); return n; }
static std::wstring DataDir() { return s_p.dir + L"datos_para_claude\\"; }                      // (30/11 01:20, Agustin: "a mi solo me importan las capturas en una carpeta, fuera de eso todo lo que te sirva a vos")
static std::wstring ShotDir(int c) { return s_p.dir + L"capturas\\" + CamSub(c); }            // solo las fotos
static std::wstring CamDir(int c) { return DataDir() + L"camaras\\" + CamSub(c); }            // los datos de cada camara
// (30/11) la opcion que colgo el juego: se anota antes de aplicarla y se borra al terminar
static std::wstring HangFile() { return g_cfg.baseDir + L"diagnostico\\prueba_en_curso.txt"; }
static std::wstring HangListFile() { return g_cfg.baseDir + L"diagnostico\\opciones_que_cuelgan.txt"; }
static std::string HangKey(int idx, int comp, float v) { char b[64]; snprintf(b, sizeof b, "%c%d=%g", "xyzw"[comp & 3], idx, v); return b; }
static long long FileSize(const std::wstring& p) { WIN32_FILE_ATTRIBUTE_DATA a; if (!GetFileAttributesExW(p.c_str(), GetFileExInfoStandard, &a)) return 0; return ((long long)a.nFileSizeHigh << 32) | a.nFileSizeLow; }

static void HangMark(const PcStep& sp) {
    if (FILE* f = _wfopen(HangFile().c_str(), L"wb")) { fprintf(f, "%s | %s\r\n", HangKey(sp.idx, sp.comp, sp.val).c_str(), sp.label.c_str()); fclose(f); }
}
static void HangLoad() {
    if (FILE* f = _wfopen(HangFile().c_str(), L"rb")) {   // la prueba anterior quedo cortada en esa opcion (cierre del juego o de la placa)
        char ln[700] = ""; const bool got = fgets(ln, sizeof ln, f) != nullptr; fclose(f); DeleteFileW(HangFile().c_str());
        std::string t = got ? ln : ""; while (!t.empty() && (t.back() == '\r' || t.back() == '\n')) t.pop_back();
        if (!t.empty()) { AppendFile(HangListFile(), t + "\r\n"); Log("prueba completa: la prueba anterior se corto en '%s': no se vuelve a probar (diagnostico\\opciones_que_cuelgan.txt)", t.c_str()); }
    }
    if (FILE* f = _wfopen(HangListFile().c_str(), L"rb")) { char ln[700];
        while (fgets(ln, sizeof ln, f)) { std::string t = ln; while (!t.empty() && (t.back() == '\r' || t.back() == '\n')) t.pop_back(); if (t.empty()) continue;
            s_p.hangList.push_back(t); s_p.hang.insert(t.substr(0, t.find(" |"))); }
        fclose(f); }
}

// linea corta de rendimiento de una medicion
static std::string PerfLine(const PerfRun& r, double gpuMs, const double* zone) {
    char b[700];
    snprintf(b, sizeof b, "%.1f FPS (%.2f ms; p95 %.1f; peor %.1f) | espera a la placa %.2f ms | mod en dibujos %.2f ms | juego %.2f ms | CPU del juego %.0f %% (de %.0f nucleos) | placa 3D %s | RAM %.0f MB (privada %.0f) | VRAM %.0f MB | disco %.1f MB/s | cuadro en la placa %.2f ms",
        r.fps, r.frameMs, r.p95, r.maxMs, r.waitMs, r.modImmMs + r.modDefMs + r.hookImmMs + r.hookDefMs, r.gameRtMs, r.procCpu, r.cores,
        r.gpu3d >= 0 ? (std::to_string((int)lroundf(r.gpu3d)) + " %").c_str() : "sin dato", r.wsMB, r.privMB, r.vramMB, r.rdMBs + r.wrMBs, gpuMs);
    std::string o = b;
    if (zone) { std::string z; for (int k = 0; k < kGpuZoneN; k++) if (zone[k] > 0.02) { snprintf(b, sizeof b, "%s %s %.2f", z.empty() ? "" : ";", kZoneNm2[k], zone[k]); z += b; } if (!z.empty()) o += " | efectos:" + z; }
    return o;
}
static std::string CsvEsc(const std::string& s) { std::string o = "\""; for (char c : s) { if (c == '"') o += "\"\""; else if (c == '\r' || c == '\n') o += ' '; else o += c; } return o + "\""; }
static void CsvRow(const PcShot& s) {
    char b[700]; const PerfRun& r = s.pr;
    if (s.measured) snprintf(b, sizeof b, ",%.5f,%.2f,%.3f,%.3f,%.3f,%.1f,%.1f,%.0f,%.0f,%.0f,%.2f\r\n", s.diff, r.fps, r.frameMs, s.gpuMs, r.waitMs, r.procCpu, r.gpu3d, r.wsMB, r.privMB, r.vramMB, r.rdMBs + r.wrMBs);
    else if (s.gpuMs > 0) snprintf(b, sizeof b, ",%.5f,,,%.3f,,,,,,,\r\n", s.diff, s.gpuMs);
    else snprintf(b, sizeof b, ",%.5f,,,,,,,,,,\r\n", s.diff);
    static const char* const kK[] = { "camara", "base", "perfil", "estado", "categoria_apagada", "categoria_sola", "vista", "opcion", "tarjeta", "opcion", "lista_shaders", "shader_apagado", "shader_donde_dibuja", "grabacion", "sol_libre" };
    AppendFile(DataDir() + L"datos.csv", CsvEsc(kCamSlug[s.cam]) + "," + kK[std::clamp(s.kind, 0, 14)] + "," + CsvEsc(s.label) + "," + CsvEsc(s.file) + b);
}

// ---------------------------------------------------------------- informe de los sistemas (por camara)
static std::string SystemsText(int cam) {
    std::string o; char b[1200];
    snprintf(b, sizeof b, "SISTEMAS - camara: %s - escena: %s\r\n\r\n", kCamName[cam], s_p.scene.c_str()); o += b;
    { float pos[3], yaw, pitch; FreeCamGetPose(pos, &yaw, &pitch);
      snprintf(b, sizeof b, "CAMARA: posicion (%.2f, %.2f, %.2f), giro %.1f, altura %.1f grados, campo de vision %.4f rad (%.1f grados), zoom z344 %.2f\r\n", pos[0], pos[1], pos[2], yaw * 57.2958f, pitch * 57.2958f, FovNow(), FovNow() * 57.2958f, g_cfg.live[344][2]); o += b; }
    snprintf(b, sizeof b, "JUGADOR SEGUIDO: %s cara (%.2f, %.2f, %.2f) frente (%.2f, %.2f, %.2f) arriba (%.2f, %.2f, %.2f)\r\n", s_sub.face ? "si," : "NO", s_sub.c[0], s_sub.c[1], s_sub.c[2], s_sub.fw[0], s_sub.fw[1], s_sub.fw[2], s_sub.up[0], s_sub.up[1], s_sub.up[2]); o += b;
    snprintf(b, sizeof b, "PELOTA: %s (%.2f, %.2f, %.2f)%s\r\n\r\n", s_sub.ball ? "si" : "NO", s_sub.b[0], s_sub.b[1], s_sub.b[2],
        s_sub.ball ? "" : " (la posicion sale del pasto del mod: si el pasto del mod no se dibuja, o la repeticion volvio atras el reloj, no hay pelota)"); o += b;
    {   const MatchInfo& m = g_cfg.match;
        snprintf(b, sizeof b, "PARTIDO: %s estadio %d, %s, clima %d (0 despejado, 1 lluvia, 2 nieve), estacion %d, torneo %d | repeticion: %s | partido n %d | tick %d\r\n",
            m.known ? "" : "(sin match.ini)", m.stadium, m.timeofday == 1 ? "noche" : m.timeofday == 0 ? "dia" : "hora ?", m.weather, m.season, m.tournament, ReplayNow() ? "SI" : "no", g_matchGen.load(), g_simTick.load()); o += b; }
    {   const WindNow& w = g_windNow;
        snprintf(b, sizeof b, "VIENTO: %s fuerza %.2f m/s, rumbo %.0f grados, racha %.2f, turbulencia %.2f, afuera %.2f, base %.2f, reparo %.2f%s, dentro de poco %.2f m/s a %.0f grados, hora %.1f, preset %d, estadio %d, estacion %d, origen %d, prueba %d, vertical %.2f, pasto x%.2f, ropa x%.2f%s%s%s\r\n",
            w.on ? "prendido," : "APAGADO,", w.speed, w.dirDeg, w.gust, w.turb, w.outside, w.base, w.shelter, w.shelterManual ? " (a mano)" : "", w.soonSpeed, w.soonDirDeg, w.hour, w.preset, w.stadium, w.season, w.src, w.test, w.up, w.grassK, w.clothK,
            w.fixedDir ? ", rumbo fijo" : "", w.rain ? ", lluvia" : "", w.fromCloth ? ", desde cloth.ini" : ""); o += b;
        snprintf(b, sizeof b, "  perfil por altura: %.2f, piso %.2f, tope %.2f m, referencia %.2f m (a 0.2 m x%.2f, a 1 m x%.2f, a 2 m x%.2f)\r\n", g_windHeight.prof, g_windHeight.ground, g_windHeight.top, g_windHeight.ref,
            WindHeightK(g_windHeight, 0.2f), WindHeightK(g_windHeight, 1.0f), WindHeightK(g_windHeight, 2.0f)); o += b; }
    {   const GrassDbg& g = g_grassDbg;
        snprintf(b, sizeof b, "PASTO DEL MOD: %d llamadas, %d emisiones, %d parcelas, ralas %d (ultimo %d), perdidas %d, anillos %d / %d / %d, lod %u, rt %u, camara %s, extension %.1f x %.1f%s%s\r\n",
            g.calls, g.emits, g.patches, g.sparse, g.sparseLast, g.lost, g.ring[0], g.ring[1], g.ring[2], g.lod, g.rtW, g.cam ? "si" : "no", g.ex, g.ez, g.why ? ", motivo: " : "", g.why ? g.why : ""); o += b; }
    snprintf(b, sizeof b, "SHADERS: %d propios activos, %d fallidos\r\n", g_replacedCount.load(), g_failedCount.load()); o += b;
    {   static ExprCharPose ps[24]; const int n = ExprBonesPoses(ps, 24);
        snprintf(b, sizeof b, "\r\nEXPRESIONES (huesos de la cara que el mod cambia, por personaje: diferencia mod - juego): %d personajes | gestos por huesos x340 = %.2f, x350 = %.0f%s, alcance z391 = %.0f m\r\n",
            n, g_cfg.live[340][0], g_cfg.live[350][0], (g_cfg.live[340][0] > 0.5f && g_cfg.live[350][0] > 0.5f) ? "" : " (APAGADOS: el mod no mueve ningun hueso de la cara)", g_cfg.live[391][2]); o += b;
        for (int i = 0; i < n; i++) { const ExprCharPose& p = ps[i]; if (!p.ok) continue;
            int has = 0, moved = 0; float maxDeg = 0, maxMm = 0, sumDeg = 0; int maxBone = -1; std::string top;
            for (int k = 0; k < kExprBones; k++) { const auto& bn = p.b[k]; if (!bn.has) continue; has++; if (bn.moved) moved++;
                const float dq = fabsf(bn.bq[0] * bn.nq[0] + bn.bq[1] * bn.nq[1] + bn.bq[2] * bn.nq[2] + bn.bq[3] * bn.nq[3]);
                const float deg = 2.0f * acosf(std::clamp(dq, 0.0f, 1.0f)) * 57.2958f;
                const float dt[3] = { bn.nt[0] - bn.bt[0], bn.nt[1] - bn.bt[1], bn.nt[2] - bn.bt[2] }; const float mm = Len3(dt) * 1000.0f;
                sumDeg += deg; if (deg > maxDeg) { maxDeg = deg; maxBone = k; } maxMm = std::max(maxMm, mm);
                if (deg > 0.5f || mm > 0.5f) { snprintf(b, sizeof b, " h%d %.1fg/%.1fmm", k, deg, mm); top += b; } }
            snprintf(b, sizeof b, "  personaje %d (id %u, cuadro %u): %d huesos, %d movidos, giro maximo %.2f grados (hueso %d), suma %.1f, corrimiento maximo %.2f mm |%s\r\n",
                i, p.pid, p.frame, has, moved, maxDeg, maxBone, sumDeg, maxMm, top.empty() ? " (sin cambios)" : top.c_str()); o += b; } }
    // las filas que escribe la DLL (sol, viento, calor, camara, sudor...) con su comentario del ini
    o += "\r\nFILAS QUE ESCRIBE LA DLL (estado en vivo):\r\n";
    for (int i = 0; i < kParamCount; i++) {
        const std::string& c0 = g_cfg.info[i][0].comment; std::string lc = c0; for (auto& ch : lc) ch = (char)tolower((unsigned char)ch);
        if (lc.find("escribe la dll") == std::string::npos && lc.find("la escribe") == std::string::npos) continue;
        const float* v = g_cfg.live[i];
        snprintf(b, sizeof b, "  %3d: %10.4f %10.4f %10.4f %10.4f   %.150s\r\n", i, v[0], v[1], v[2], v[3], c0.c_str()); o += b;
    }
    o += "\r\n" + LightMeterSummary() + "\r\n" + GpuMeterSummary() + "\r\n";
    return o;
}
static std::string ConfigText() {
    std::string o; char b[900];
    o += "CONFIGURACION AL EMPEZAR (categorias del menu, cada tarjeta con su interruptor y sus opciones; valor en vivo [ini si difiere])\r\n";
    std::vector<std::string> secs; for (auto& g : g_cfg.groups) if (std::find(secs.begin(), secs.end(), g.section) == secs.end()) secs.push_back(g.section);
    for (auto& s : secs) {
        o += "\r\n== " + s + " ==\r\n";
        for (auto& g : g_cfg.groups) { if (g.section != s) continue;
            if (g.tIdx >= 0 && g.tIdx < kParamCount) snprintf(b, sizeof b, "  [%s] %s (%c%d = %g)\r\n", g_cfg.live[g.tIdx][g.tComp] >= 0.5f ? "PRENDIDA" : "apagada", g.title.c_str(), "xyzw"[g.tComp & 3], g.tIdx, g_cfg.live[g.tIdx][g.tComp]);
            else snprintf(b, sizeof b, "  [sin interruptor] %s%s\r\n", g.title.c_str(), g.special.empty() ? "" : (" (tarjeta " + g.special + ")").c_str());
            o += b;
            for (auto& sl : g.sliders) {
                if (!sl.ext.empty()) { snprintf(b, sizeof b, "      %-50.50s cloth.ini %s\r\n", sl.label.c_str(), sl.ext.c_str()); o += b; continue; }
                if (sl.idx < 0 || sl.idx >= kParamCount) continue;
                const float v = g_cfg.live[sl.idx][sl.comp], bs = g_cfg.base[sl.idx][sl.comp];
                char ib[48] = ""; if (fabsf(v - bs) > 1e-5f) snprintf(ib, sizeof ib, " [ini %g]", bs);
                snprintf(b, sizeof b, "      %-50.50s %c%-3d = %-9g%s (de %g a %g)\r\n", sl.label.c_str(), "xyzw"[sl.comp & 3], sl.idx, v, ib, sl.lo, sl.hi); o += b; } }
    }
    return o;
}
static std::string RowsText() {
    std::string o = "TABLA ENTERA (fila: x y z w en vivo | ini | comentario del ini)\r\n"; char b[600];
    for (int i = 0; i < kParamCount; i++) { const float* v = g_cfg.live[i]; const float* bs = g_cfg.base[i];
        if (!g_cfg.info[i][0].defined && !g_cfg.info[i][1].defined && !g_cfg.info[i][2].defined && !g_cfg.info[i][3].defined && v[0] == 0 && v[1] == 0 && v[2] == 0 && v[3] == 0) continue;
        snprintf(b, sizeof b, "%3d: %9.4g %9.4g %9.4g %9.4g | %9.4g %9.4g %9.4g %9.4g | %.200s\r\n", i, v[0], v[1], v[2], v[3], bs[0], bs[1], bs[2], bs[3], g_cfg.info[i][0].comment.c_str()); o += b; }
    return o;
}

// ---------------------------------------------------------------- inicio / fin
static std::string SceneNow() {
    if (MotorPageActive()) return "Motor (editor)";
    if (ReplayNow() || ReplayViewerCalled()) return "repeticion";
    if (g_simTick.load() >= 0) return "partido";
    return "menu / editor";
}
// ---------------------------------------------------------------- seccion Debug: sonda de datos (08/12 xkjcco)
// datos_para_claude\sonda.csv: una fila por foto y, mientras la camara se mueve (kSMove), una por cuadro (cejas) o cada 5 cuadros (el resto)
static std::wstring ProbeFile() { return DataDir() + L"sonda.csv"; }
// (20/12, Agustin: "datos que sirvan para ver errores en funcionamiento visual, codigo, problemas de rendimiento", "que se recalcula por segundo")
static const char* const kDcNm[kDcN] = { "SSS de pantalla: pasadas", "GTAO: composiciones que la reciben", "SSGI: composiciones que la reciben", "sol: veces que se mide direccion y color",
    "shadow map del juego: veces que se arma", "shadow map del juego: dibujos que proyectan sombra", "sombra por personaje del mod: dibujos replicados en el atlas",
    "SSS en textura de la cara: dibujos en el atlas", "SSS en textura del cuerpo: dibujos en el atlas", "SSS del cuerpo: medidas de distancia",
    "caras dibujadas (reciben SSS de pantalla)", "caras dibujadas con SSS en textura", "partes del cuerpo dibujadas (brazos, piernas, torso)", "partes del cuerpo con SSS en textura", "sombra por personaje: cuerpo, ropa y botines en el atlas", "composiciones del cuadro" };
struct MvPerf { double secs = 0, avg = 0, gpu = 0, zone[kGpuZoneN] = {}; int top = -1, frames = 0; unsigned c[kDcN] = {}; };
static MvPerf MvPerfNow() {
    MvPerf m; m.secs = std::max(0.001, Now() - s_p.mvStart); m.frames = s_p.mvDtN; m.avg = s_p.mvDtN ? s_p.mvDtSum / s_p.mvDtN : 0.0;
    double g = 0, z[kGpuZoneN] = {}; int gn = 0; GpuMeterTotals(g, gn, z); const int n = gn - s_p.mvG0N; if (n > 0) m.gpu = (g - s_p.mvG0) / n;
    const int fr = std::max(1, s_p.mvDtN); for (int k = 0; k < kGpuZoneN; k++) { m.zone[k] = (z[k] - s_p.mvZ0[k]) / fr; if (m.zone[k] > 0.005 && (m.top < 0 || m.zone[k] > m.zone[m.top])) m.top = k; }
    for (int k = 0; k < kDcN; k++) m.c[k] = g_dbgCnt[k].load() - s_p.mvC0[k];
    return m;
}
static std::string MvPerfCsv() {
    const MvPerf m = MvPerfNow(); char b[200];
    double use = 0, bud = 0, peak = 0; GpuMeterMem(use, bud, peak);
    snprintf(b, sizeof b, ",%.2f,%.2f,%.2f,%d,%.2f,%s,%.2f,%.0f,%.0f", s_p.mvDt, m.avg, s_p.mvDtMax, s_p.mvJerk, m.gpu, m.top >= 0 ? kZoneNm2[m.top] : "", m.top >= 0 ? m.zone[m.top] : 0.0, use, bud);
    return b;
}
static std::string RowText(int i) {
    char b[400]; const float* v = g_cfg.live[i]; snprintf(b, sizeof b, "  fila %3d: %9.4f %9.4f %9.4f %9.4f   %.200s\r\n", i, v[0], v[1], v[2], v[3], g_cfg.info[i][0].comment.c_str()); return b;
}
static std::string LogTail(int maxLines) {   // las ultimas lineas del log desde que empezo la prueba; las que hablan de un error van marcadas
    const std::wstring lp = g_cfg.baseDir + L"PES21FX.log"; const long long sz = FileSize(lp), from = std::max(s_p.logOff, sz - 24000); std::string t;
    if (FILE* f = _wfopen(lp.c_str(), L"rb")) { _fseeki64(f, from, SEEK_SET); std::vector<char> buf(1 << 15); size_t n; while ((n = fread(buf.data(), 1, buf.size(), f)) > 0) t.append(buf.data(), n); fclose(f); }
    std::vector<std::string> ln; size_t a = 0; while (a < t.size()) { size_t e = t.find('\n', a); if (e == std::string::npos) e = t.size(); std::string l = t.substr(a, e - a); while (!l.empty() && l.back() == '\r') l.pop_back(); if (!l.empty()) ln.push_back(l); a = e + 1; }
    std::string o; const size_t i0 = ln.size() > (size_t)maxLines ? ln.size() - maxLines : 0;
    for (size_t i = i0; i < ln.size(); i++) { std::string lc = ln[i]; for (auto& ch : lc) ch = (char)tolower((unsigned char)ch);
        const bool bad = lc.find("error") != std::string::npos || lc.find("no se pudo") != std::string::npos || lc.find("fallo") != std::string::npos || lc.find("sin compilar") != std::string::npos || lc.find("0x8") != std::string::npos || lc.find(" 0 validos") != std::string::npos;
        o += (bad ? "  >>> " : "      ") + ln[i] + "\r\n"; }
    return o.empty() ? "      (sin lineas nuevas en el log)\r\n" : o;
}
// (20/12, Agustin: "limites de memoria", "nombre, valores de velocidad, valores del pasto, de la pelota, valores cargados por el estadio")
static std::string SceneDeepText() {
    std::string o; char b[700];
    double use = 0, bud = 0, peak = 0; GpuMeterMem(use, bud, peak); PROCESS_MEMORY_COUNTERS pmc = {}; pmc.cb = sizeof pmc; K32GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof pmc);
    snprintf(b, sizeof b, "MEMORIA: placa %.0f MB usados de %.0f MB que da Windows al juego (pico %.0f MB)%s | RAM del juego %.0f MB (pico %.0f MB)\r\n", use, bud, peak,
        (bud > 1 && use > 0.9 * bud) ? "  <<< AL LIMITE: puede tironear o caerse" : "", pmc.WorkingSetSize / 1048576.0, pmc.PeakWorkingSetSize / 1048576.0); o += b;
    const MatchInfo& mi = g_cfg.match; const WindNow& w = g_windNow;
    snprintf(b, sizeof b, "ESCENA: %s | estadio %d, %s, %s, %s (match.ini %s) | viento %.1f m/s rumbo %.0f, racha %.2f\r\n", s_p.scene.c_str(), mi.stadium, mi.timeofday == 1 ? "noche" : mi.timeofday == 0 ? "dia" : "hora ?",
        mi.weather == 1 ? "lluvia" : mi.weather == 2 ? "nieve" : mi.weather == 0 ? "despejado" : "clima ?", mi.season == 1 ? "invierno" : mi.season == 0 ? "verano" : "estacion ?", mi.known ? "leido" : "SIN LEER", w.speed, w.dirDeg, w.gust); o += b;
    float bp[3]; if (PitchBallPosFresh(bp, 1.0)) { snprintf(b, sizeof b, "PELOTA: (%.2f, %.2f, %.2f) m\r\n", bp[0], bp[1], bp[2]); o += b; } else o += "PELOTA: sin posicion fresca (no se dibuja el pasto 3D del juego cerca de ella)\r\n";
    static CharInfo ci[kCharSlots]; static bool alive[kCharSlots]; CharSnapshot(ci, alive); int n = 0;
    { const void* sj = s_sub.lock; const char* nm = nullptr; for (int sl = 0; sl < kCharSlots && !nm; sl++) if (alive[sl] && ci[sl].node && ci[sl].node == sj) nm = ci[sl].name[0] ? ci[sl].name : "(sin nombre)";
      snprintf(b, sizeof b, "JUGADOR SEGUIDO EN TODA LA PRUEBA: %s%s (cambios de jugador: %d%s)\r\n", sj ? (nm ? nm : "(su nodo ya no esta en la lista)") : "NINGUNO", s_subCenter ? ", elegido por estar al centro de la camara del juego" : "", s_subChanges,
        s_subChanges ? "  <<< el jugador se perdio y se eligio otro" : ""); o += b; }
    o += DbgInvText();
    o += "JUGADORES (los 12 mas cerca de la camara): nombre, distancia, sombra por personaje\r\n";
    struct R { float d; int sl; float pos[3]; }; std::vector<R> rs;
    for (int sl = 0; sl < kCharSlots; sl++) { if (!alive[sl] || !ci[sl].node) continue; R r; r.sl = sl; if (!CharNodeWorldPos(ci[sl].node, r.pos)) continue;
        const float d[3] = { r.pos[0] - g_eyePos[0], r.pos[1] + 0.9f - g_eyePos[1], r.pos[2] - g_eyePos[2] }; r.d = sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]); rs.push_back(r); }
    std::sort(rs.begin(), rs.end(), [](const R& a, const R& c) { return a.d < c.d; });
    for (auto& r : rs) { if (n++ >= 12) break; int cas = -1; const int hs = HeadShadowSlotOfNode(ci[r.sl].node, &cas);
        snprintf(b, sizeof b, "  %-24s id %-7u tipo %d  a %5.1f m  (%.1f, %.1f)  sombra: %s\r\n", ci[r.sl].name[0] ? ci[r.sl].name : "(sin nombre)", ci[r.sl].id, ci[r.sl].type, r.d, r.pos[0], r.pos[2],
            hs >= 0 ? (cas == 0 ? "caja propia, cascada cerca" : cas == 1 ? "caja propia, cascada media" : "caja propia, cascada lejos") : "solo el mapa del estadio"); o += b; }
    if (rs.empty()) o += "  (ninguno con posicion)\r\n";
    return o;
}
// los datos de UNA captura del recorrido: se guardan al lado, con el mismo nombre + .txt (datos_para_claude\camaras\NN_camara\)
static std::string DeepText(const PcStep& sp, const std::string& photo, float u) {
    std::string o; char b[1500]; const MvPerf m = MvPerfNow(); const SunProbe su = g_sunProbe;
    snprintf(b, sizeof b, "CAPTURA %s\r\nPASO %d: %s (momento del paso: %.0f %%, a los %.1f s)\r\n", photo.c_str(), (int)s_p.si, sp.label.c_str(), u * 100.0f, m.secs); o += b;
    if (sp.inj) { snprintf(b, sizeof b, "ENTRADA QUE APRIETA LA PRUEBA: flechas %s%s%s%s%s, analogico izquierdo (%.2f, %.2f), analogico derecho (%.2f, %.2f)\r\n", (sp.dirs & 1) ? "arriba " : "", (sp.dirs & 2) ? "abajo " : "", (sp.dirs & 4) ? "izquierda " : "",
        (sp.dirs & 8) ? "derecha " : "", sp.dirs ? "" : "ninguna", sp.in[0], sp.in[1], sp.in[2], sp.in[3]); o += b; }
    if (sp.gIdx >= 0) { snprintf(b, sizeof b, "VISTA DE DEPURACION PRENDIDA: %c%d = %g\r\n", "xyzw"[sp.gComp & 3], sp.gIdx, sp.gVal); o += b; }
    if (sp.hIdx >= 0) { snprintf(b, sizeof b, "SOSTENIDO DURANTE EL PASO: %c%d = %g\r\n", "xyzw"[sp.hComp & 3], sp.hIdx, sp.hVal); o += b; }
    o += "\r\n" + SceneDeepText();
    snprintf(b, sizeof b, "\r\nCAMARA: %s, posicion (%.2f, %.2f, %.2f) m, projY %.3f (campo de vision vertical %.1f grados)\r\n", g_eyeValid ? "valida" : "SIN DATOS (el SSS en textura y las medidas de distancia no pueden correr)",
        g_eyePos[0], g_eyePos[1], g_eyePos[2], g_projY, 2.0f * atanf(1.0f / std::max(0.05f, g_projY)) * 57.2958f); o += b;
    snprintf(b, sizeof b, "\r\nRENDIMIENTO DE ESTE PASO (%d cuadros en %.1f s = %.1f cuadros por segundo)\r\n  tiempo de cuadro: este %.2f ms, promedio %.2f ms, peor %.2f ms, tirones (cuadro de mas del doble del promedio) %d\r\n  placa de video: %.2f ms por cuadro en total\r\n",
        m.frames, m.secs, m.frames / m.secs, s_p.mvDt, m.avg, s_p.mvDtMax, s_p.mvJerk, m.gpu); o += b;
    for (int k = 0; k < kGpuZoneN; k++) if (m.zone[k] > 0.005) { snprintf(b, sizeof b, "    %-28s %.2f ms por cuadro\r\n", kZoneNm2[k], m.zone[k]); o += b; }
    o += "\r\nQUE SE RECALCULA (en este paso: veces por segundo y por cuadro)\r\n";
    for (int k = 0; k < kDcN; k++) { snprintf(b, sizeof b, "  %-62s %8.1f por segundo, %7.2f por cuadro%s\r\n", kDcNm[k], m.c[k] / m.secs, (double)m.c[k] / std::max(1, m.frames), m.c[k] == 0 ? "   <<< NO CORRE" : ""); o += b; }
    if (s_p.probe == kPrPier) {   // (20/12 b) prueba de piernas en el Editar
        if (sp.vc) { snprintf(b, sizeof b, "\r\nCAMARA DEL MOUSE DEL VISOR (la mueve la prueba, sin mouse ni teclas): zona %s, giro %.0f grados (el paso va de %.0f a %.0f), altura %.0f grados, distancia x%.2f de la del juego\r\n",
            kVcZone[std::clamp(sp.vcZone, 0, 4)], s_vcNow[0], sp.vcYaw0, sp.vcYaw0 + sp.vcSpan, sp.vcPitch, sp.vcZoom); o += b; }
        o += "\r\nPIERNAS: RELOJ DE LOS MUSCULOS, RODILLA, TENSION Y REBOTE DE CADA PIERNA\r\n" + MuscleLegDebugText();
        { static const int r[] = { 305, 263, 758, 759, 760, 761, 166, 165, 262, 172, 519 }; for (int i : r) if (i < kParamCount) o += RowText(i); }
        o += "  (x305 prende todo lo de piernas; y305 relieve de musculos, tendones y ligamentos; x263 contraccion; x758 venas; 759 cuanto se tensa cada grupo: x cuadriceps, y isquios, z gemelos, w canilla y aductores; x761 inercia y rebote: -1 apaga)\r\n";
    }
    o += "\r\nSOL\r\n";
    if (!su.ok) o += "  SIN MEDIR (no hubo pasada del sol: menu o editor sin luz del partido)\r\n";
    else { snprintf(b, sizeof b, "  medido hace %.2f s | direccion de la luz (%.3f, %.3f, %.3f): altura %.1f grados, rumbo %.0f grados | sol dibujado en el cielo: altura %.1f, rumbo %.0f (diferencia con la luz %.1f grados)\r\n"
        "  rumbo de la camara %.0f grados -> la luz llega a %.0f grados de donde mira la camara (cerca de 180 = contraluz, cerca de 0 = sol de espaldas a la camara)\r\n"
        "  largo de la sombra de un jugador de 1.80 m: %.2f m | color (%.3f, %.3f, %.3f) x %.3f | exposicion (%.3f, %.3f, %.3f, %.3f) | pasadas del sol vistas: mascara 0x%03x\r\n",
        Now() - su.t, su.w[0], su.w[1], su.w[2], su.alt, su.az, su.skyAlt, su.skyAz, su.dev, su.cam, fabsf(remainderf(su.az - su.cam, 360.0f)),
        su.alt > 1.0f ? 1.8f / tanf(su.alt * 0.0174533f) : 99.0f, su.col[0], su.col[1], su.col[2], su.col[3], su.ex[0], su.ex[1], su.ex[2], su.ex[3], su.mask); o += b; }
    o += RowText(101);
    o += "\r\nSOMBRAS: QUE PROYECTA Y CON QUE RESOLUCION\r\n" + HeadShadowProbeText() + "\r\n" + RtShadowProbeText() + "\r\n" + EstadioText() + "\r\n\r\nREVISION DE SISTEMAS (ultimos 2 s)\r\n" + RevisionText() + "\r\n";
    { static const int r[] = { 559, 309, 132, 526, 568, 387, 800, 88 }; for (int i : r) if (i < kParamCount) o += RowText(i); }
    o += "\r\nSSS: QUIEN LO RECIBE Y COMO\r\n  cara, SSS en textura: " + SkinTexProbeText() + "\r\n  caras, distancia: " + FaceDistProbeText() + "\r\n  cuerpo, SSS en textura: " + BodyTexProbeText() + "\r\n";
    { static const int r[] = { 95, 626, 722, 625, 642, 46, 554, 652, 638, 639, 721, 641, 426 }; for (int i : r) if (i < kParamCount) o += RowText(i); }
    o += "  contraluz y borde: fila 625 (borde rojizo de la sombra del sol y contraluz), fila 46 (luz de borde), fila 642 (grosor de la cara: donde es fina cruza mas luz)\r\n";
    if (sp.gIdx >= 0) { const std::string lg = DebugVistaText(); o += "\r\nLEYENDA DE LA VISTA Y PARTE DE LA PANTALLA DE CADA COLOR\r\n  " + (lg.empty() ? std::string("(esta vista no tiene leyenda de colores)") : lg) + "\r\n"; }
    o += "\r\nTEXTURAS PUESTAS EN EL ULTIMO DIBUJO (lo que el shader de la piel tiene cargado de verdad)\r\n" + DbgTexText();
    { static const int r[] = { 335, 555, 293, 124, 305, 263, 164, 760, 761, 459, 27, 340 }; o += "\r\nBRUMA, PIEL REAL, MUSCULOS, SUDOR Y GESTOS (filas en vivo)\r\n"; for (int i : r) if (i < kParamCount) o += RowText(i); }
    o += "\r\nLOG DEL MOD (ultimas lineas; >>> = habla de un error)\r\n" + LogTail(40);
    o += "\r\n" + SystemsText(sp.cam);
    return o;
}
// (20/12, Agustin: "no solo colores en pantalla vista debug real", "que las capturas tengan datos") la misma captura CON los carteles: se saca
// despues de dibujar la capa del mod (hooks.cpp llama a PruebaAfterOverlay)
static std::wstring s_hudShot;
void PruebaAfterOverlay(IDXGISwapChain* sc) {
    if (s_hudShot.empty() || !sc) return; std::wstring pth; pth.swap(s_hudShot);
    ID3D11Texture2D* bb = nullptr; if (FAILED(sc->GetBuffer(0, __uuidof(ID3D11Texture2D), (void**)&bb)) || !bb) return;
    D3D11_TEXTURE2D_DESC d; bb->GetDesc(&d); if (d.SampleDesc.Count == 1) { EnsureComInit(); AsyncShot(bb, pth); }
    bb->Release();
}
static const char* ProbeHeader(int pr) {
    switch (pr) {
    case kPrCejas: return "seg,paso,que,foto,diferencia,luminancia,medidas,cuadros_sin_medir,caras_vistas,candidatas_y75,mas_cercanas,elegidas,tope_x77,distancia_y75,dibujos_cejas_hebras,tiras_pestanas_hebras,projY,"
                          "cara1,dist1,elegida1,hebras1,cara2,dist2,elegida2,hebras2,cara3,dist3,elegida3,hebras3,cara4,dist4,elegida4,hebras4";
    case kPrSss: return "seg,paso,que,foto,diferencia,luminancia,camara_valida,camara_x,camara_y,camara_z,projY,cabezas_con_sss_textura_z626,cuerpos_con_sss_textura_z722,sss_textura_x722,ancho_sss_x95,flechas,analogico_lx,analogico_ly,analogico_rx,analogico_ry,"
                        "cuadro_ms,cuadro_ms_promedio_paso,cuadro_ms_peor_paso,tirones_paso,placa_ms_paso,efecto_mas_caro,efecto_mas_caro_ms,memoria_placa_mb,memoria_placa_tope_mb,caras_con_sss_textura_por_cuadro,cuerpo_con_sss_textura_por_cuadro,sss_pantalla_por_cuadro";
    case kPrTodo:
    case kPrLuz: return "seg,paso,que,foto,diferencia,luminancia,sol_medido_hace_s,luz_x,luz_y,luz_z,altura,rumbo,cielo_altura,cielo_rumbo,diferencia_luz_cielo,camara_rumbo,color_r,color_g,color_b,color_i,"
                        "expo_x,expo_y,expo_z,expo_w,pasadas_sol_mascara,sol_libre_x101,sol_libre_lado_y101,sol_libre_altura_z101,"
                        "cuadro_ms,cuadro_ms_promedio_paso,cuadro_ms_peor_paso,tirones_paso,placa_ms_paso,efecto_mas_caro,efecto_mas_caro_ms,memoria_placa_mb,memoria_placa_tope_mb,shadow_map_dibujos_por_cuadro,sombra_personaje_dibujos_por_cuadro,gtao_por_cuadro";
    case kPrSol: return "seg,paso,que,foto,diferencia,luminancia,sol_medido_hace_s,luz_x,luz_y,luz_z,altura,rumbo,cielo_altura,cielo_rumbo,diferencia_luz_cielo,camara_rumbo,color_r,color_g,color_b,color_i,"
                        "expo_x,expo_y,expo_z,expo_w,pasadas_sol_mascara,sol_libre_x101,sol_libre_lado_y101,sol_libre_altura_z101";
    case kPrVol: return "seg,paso,que,foto,diferencia,luminancia,sol_medido_hace_s,altura,rumbo,diferencia_luz_cielo,color_i,x335,y335,z335,w335,x555,y555,z555,w555,sol_libre_lado_y101,sol_libre_altura_z101";
    case kPrKit: return "seg,paso,que,foto,diferencia,luminancia,campo_vision_rad,distancia_al_jugador_m,altura_sol,x524,y524,z524,w524";
    case kPrExpr: { static std::string h; h = "seg,paso,que,foto,diferencia,luminancia," + DebugVistaExprHeader(); return h.c_str(); }
    case kPrPier: return "seg,paso,que,foto,diferencia,luminancia,x305_todo,y305_relieve,x263_contraccion,x758_venas,x759_cuadriceps,y759_isquios,z759_gemelos,w759_canilla_aductores,x761_inercia_rebote,z519_vista,"
                         "camara_giro,camara_altura,camara_distancia,camara_zona,reloj_musculos,dt_musculos,rodilla_izq,cuadriceps_izq,isquios_izq,gemelo_izq,rebote_izq_mm,rodilla_der,cuadriceps_der,isquios_der,gemelo_der,rebote_der_mm,"
                         "cuadro_ms,cuadro_ms_promedio_paso,cuadro_ms_peor_paso,tirones_paso,placa_ms_paso,efecto_mas_caro,efecto_mas_caro_ms,memoria_placa_mb,memoria_placa_tope_mb";
    }
    return "";
}
static std::string Csv(const std::string& t) { std::string o; for (char ch : t) o += (ch == ',' || ch == '\r' || ch == '\n') ? ';' : ch; return o; }
static void ProbeRow(const std::string& what, const std::string& photo, float diff, float lum, int* browOn = nullptr, int* browCand = nullptr, int* browDraws = nullptr, bool* browMeas = nullptr) {
    if (s_p.probe == kPrNone) return;
    std::string o; char b[700];
    snprintf(b, sizeof b, "%.2f,%d,%s,%s,", Now() - s_p.startT, (int)s_p.si, Csv(what).c_str(), Csv(photo).c_str()); o = b;
    if (diff >= 0.0f) { snprintf(b, sizeof b, "%.5f,%.4f,", diff, lum); o += b; } else o += ",,";
    const SunProbe sp = g_sunProbe; const float age = sp.ok ? (float)(Now() - sp.t) : -1.0f;
    switch (s_p.probe) {
    case kPrCejas: o += BrowProbeText(browOn, browCand, browDraws, browMeas); break;
    case kPrSss: snprintf(b, sizeof b, "%d,%.2f,%.2f,%.2f,%.3f,%.0f,%.0f,%.2f,%.2f,%d,%.2f,%.2f,%.2f,%.2f", g_eyeValid ? 1 : 0, g_eyePos[0], g_eyePos[1], g_eyePos[2], g_projY,
        g_cfg.live[626][2], g_cfg.live[722][2], g_cfg.live[722][0], g_cfg.live[95][0], s_p.si < s_p.steps.size() ? s_p.steps[s_p.si].dirs : 0,
        s_p.si < s_p.steps.size() ? s_p.steps[s_p.si].in[0] : 0.0f, s_p.si < s_p.steps.size() ? s_p.steps[s_p.si].in[1] : 0.0f, s_p.si < s_p.steps.size() ? s_p.steps[s_p.si].in[2] : 0.0f, s_p.si < s_p.steps.size() ? s_p.steps[s_p.si].in[3] : 0.0f); o += b;
        { const MvPerf m = MvPerfNow(); const int fr = std::max(1, m.frames); snprintf(b, sizeof b, ",%.2f,%.2f,%.2f", (double)m.c[kDcFaceDrawTex] / fr, (double)m.c[kDcBodyDrawTex] / fr, (double)m.c[kDcSsss] / fr); o += MvPerfCsv() + b; } break;
    case kPrTodo:
    case kPrLuz:
    case kPrSol: snprintf(b, sizeof b, "%.2f,%.3f,%.3f,%.3f,%.1f,%.0f,%.1f,%.0f,%.1f,%.0f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,0x%03x,%.2f,%.1f,%.1f", age, sp.w[0], sp.w[1], sp.w[2], sp.alt, sp.az, sp.skyAlt, sp.skyAz,
            sp.dev, sp.cam, sp.col[0], sp.col[1], sp.col[2], sp.col[3], sp.ex[0], sp.ex[1], sp.ex[2], sp.ex[3], sp.mask, g_cfg.live[101][0], g_cfg.live[101][1], g_cfg.live[101][2]); o += b;
        if (s_p.probe == kPrLuz || s_p.probe == kPrTodo) { const MvPerf m = MvPerfNow(); const int fr = std::max(1, m.frames); snprintf(b, sizeof b, ",%.1f,%.1f,%.2f", (double)m.c[kDcSmDraw] / fr, (double)m.c[kDcHsReplay] / fr, (double)m.c[kDcGtao] / fr); o += MvPerfCsv() + b; } break;
    case kPrVol: snprintf(b, sizeof b, "%.2f,%.1f,%.0f,%.1f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.1f,%.1f", age, sp.alt, sp.az, sp.dev, sp.col[3], g_cfg.live[335][0], g_cfg.live[335][1], g_cfg.live[335][2], g_cfg.live[335][3],
            g_cfg.live[555][0], g_cfg.live[555][1], g_cfg.live[555][2], g_cfg.live[555][3], g_cfg.live[101][1], g_cfg.live[101][2]); o += b; break;
    case kPrKit: { float cp[3] = {}, y = 0, pt = 0; float dj = -1.0f;
        if (FreeCamGetPose(cp, &y, &pt) && s_sub.face) { const float d[3] = { s_sub.c[0] - cp[0], s_sub.c[1] - cp[1], s_sub.c[2] - cp[2] }; dj = Len3(d); }
        snprintf(b, sizeof b, "%.4f,%.2f,%.1f,%.3f,%.3f,%.3f,%.3f", FovNow(), dj, sp.alt, g_cfg.live[524][0], g_cfg.live[524][1], g_cfg.live[524][2], g_cfg.live[524][3]); o += b; break; }
    case kPrExpr: o += DebugVistaExprRow(); break;
    case kPrPier: { const PcStep* st = s_p.si < s_p.steps.size() ? &s_p.steps[s_p.si] : nullptr; const float* L = g_cfg.live[305]; const float* G = g_cfg.live[759];
        snprintf(b, sizeof b, "%.2f,%.2f,%.2f,%.3f,%.3f,%.3f,%.3f,%.3f,%.2f,%.0f,%.1f,%.1f,%.2f,%d,", L[0], L[1], g_cfg.live[263][0], g_cfg.live[758][0], G[0], G[1], G[2], G[3], g_cfg.live[761][0], g_cfg.live[519][2],
            st && st->vc ? s_vcNow[0] : 0.0f, st && st->vc ? st->vcPitch : 0.0f, st && st->vc ? st->vcZoom : 1.0f, st && st->vc ? st->vcZone : -1); o += b;
        o += MuscleLegCsv() + "," + MvPerfCsv(); break; }
    }
    AppendFile(ProbeFile(), o + "\r\n");
}
// pasos propios de cada tema de Debug, con la camara de pantalla (despues de las vistas de depuracion)
static void AddProbeSteps(int c) {
    auto mv = [&](const char* l, float fwd, float yaw, float fov, float secs) { PcStep m; m.kind = kSMove; m.cam = c; m.label = l; m.val = fwd; m.tv = yaw; m.fov = fov; m.secs = secs; s_p.steps.push_back(m); };
    if (s_p.probe == kPrPier) {   // (20/12 b) piernas en el Editar: camara del mouse del visor (sin teclas: la animacion la elige Agustin)
        auto cam = [&](const std::string& l, int zone, float yaw0, float span, float pitch, float zoom, float secs) { PcStep m; m.kind = kSMove; m.cam = c; m.label = l; m.fov = -1.0f; m.secs = secs;
            m.vc = true; m.vcZone = zone; m.vcYaw0 = yaw0; m.vcSpan = span; m.vcPitch = pitch; m.vcZoom = zoom; s_p.steps.push_back(m); return &s_p.steps.back(); };
        // 1) recorrido: como arrastrar con el mouse (girar) y el doble clic (acercarse a una zona)
        cam("cuerpo entero, camara del juego, quieta 4 s", 0, 0, 0, 0, 1.0f, 4.0f);
        cam("piernas: vuelta entera despacio", 1, 0, 360, 5, 0.50f, 16.0f);
        cam("rodillas de frente, quieta 6 s (pliegues y rebote: secuencia)", 2, 0, 0, 0, 0.28f, 6.0f);
        cam("rodillas: vuelta entera (frente, costado, corva)", 2, 0, 360, 0, 0.28f, 16.0f);
        cam("corva desde atras y un poco abajo", 2, 150, 60, -15, 0.26f, 8.0f);
        cam("rodilla desde arriba", 2, -40, 80, 30, 0.30f, 8.0f);
        cam("tobillo y media: vuelta entera", 3, 0, 360, 5, 0.30f, 14.0f);
        cam("muslo y short: vuelta entera (traspaso del short)", 4, 0, 360, 0, 0.32f, 14.0f);
        cam("piernas de costado, quieta 6 s (inercia: secuencia)", 1, 90, 0, 0, 0.50f, 6.0f);
        // 2) prender / apagar de a uno (lo demas como esta en el ini), con la camara girando un poco
        struct Tg { int idx, comp; float v; int zone; bool ten; const char* n; };
        static const Tg kT[] = {
            { 305, 0, 0.0f, 1, false, "TODO lo de piernas APAGADO (x305 = 0)" }, { 305, 0, 1.0f, 1, false, "todo lo de piernas prendido (x305 = 1)" },
            { 263, 0, 0.0f, 2, true, "sin contraccion (x263 = 0)" }, { 263, 0, 2.0f, 2, true, "contraccion a fondo (x263 = 2)" },
            { 761, 0, -1.0f, 1, false, "sin inercia ni rebote (x761 = -1)" }, { 761, 0, 0.5f, 1, false, "inercia y rebote a la mitad (x761 = 0.5)" }, { 761, 0, 2.0f, 1, false, "inercia y rebote a fondo (x761 = 2)" },
            { 759, 0, 0.001f, 2, true, "cuadriceps apagado (x759)" }, { 759, 0, 2.0f, 2, true, "cuadriceps a fondo (x759 = 2)" },
            { 759, 1, 0.001f, 2, true, "isquios apagados (y759)" }, { 759, 1, 2.0f, 2, true, "isquios a fondo (y759 = 2)" },
            { 759, 2, 0.001f, 3, true, "gemelos apagados (z759)" }, { 759, 2, 2.0f, 3, true, "gemelos a fondo (z759 = 2)" },
            { 759, 3, 0.001f, 1, true, "canilla y aductores apagados (w759)" }, { 759, 3, 2.0f, 1, true, "canilla y aductores a fondo (w759 = 2)" },
            { 758, 0, 0.001f, 2, false, "venas de la pierna apagadas (x758)" }, { 758, 0, 2.0f, 2, false, "venas de la pierna a fondo (x758 = 2)" },
            { 305, 1, 0.0f, 2, false, "sin relieve de musculos, tendones y ligamentos (y305 = 0)" }, { 305, 1, 2.0f, 2, false, "relieve de musculos, tendones y ligamentos a fondo (y305 = 2)" } };
        int k = 0;
        for (const Tg& g : kT) {
            const float span = (k++ & 1) ? 90.0f : -90.0f, y0 = g.idx == 761 ? 90.0f : 20.0f;   // la inercia se ve mejor de costado
            PcStep* m = cam(g.n, g.zone, y0, g.idx == 761 ? 0.0f : span, 0, g.zone == 1 ? 0.50f : 0.30f, 7.0f); m->hIdx = g.idx; m->hComp = g.comp; m->hVal = g.v;
            if (g.ten) { PcStep* n = cam(std::string(g.n) + ": vista de tension por grupo (z519 = 4)", g.zone, y0, -span, 0, g.zone == 1 ? 0.50f : 0.30f, 6.0f);
                n->hIdx = g.idx; n->hComp = g.comp; n->hVal = g.v; n->gIdx = 519; n->gComp = 2; n->gVal = 4.0f; } }
        // 3) vistas de piernas con la camara girando (las de UV tambien en la media)
        static const Tg kV[] = {
            { 519, 2, 1.0f, 1, false, "UV de la pierna: cuadricula de costuras (pierna amarilla, celdas de 1/32)" },
            { 519, 2, 6.0f, 1, false, "UV de la pierna: densidad (azul poca, verde pareja, rojo mucha) y estiramiento (blanco = celda estirada)" },
            { 519, 2, 1.0f, 3, false, "UV de la media (violeta) y la pierna (amarilla): cuadricula" },
            { 519, 2, 6.0f, 3, false, "UV de la media: cuadricula con colores por u / v; pierna: densidad y estiramiento" },
            { 519, 2, 7.0f, 3, false, "UV2 de la media (la del relieve y el dibujo de la tela): cuadricula celeste, piel en gris" },
            { 519, 2, 2.0f, 2, false, "solo la textura (sin retoques del mod)" },
            { 519, 2, 3.0f, 2, false, "normal final" },
            { 519, 2, 4.0f, 1, false, "tension por grupo (rojo cuadriceps, verde isquios, azul gemelo)" },
            { 519, 2, 5.0f, 2, false, "relieve: definicion (rojo), venas (verde), mascara de venas (azul)" },
            { 615, 0, 1.0f, 2, false, "oclusion final" }, { 615, 0, 11.0f, 2, false, "luz difusa sin texturas" }, { 615, 0, 16.0f, 2, false, "SSS alcance por zona" },
            { 615, 0, 24.0f, 2, false, "translucidez del material" }, { 615, 0, 22.0f, 2, false, "material: aspereza" }, { 429, 0, 3.0f, 1, false, "motor: normales" }, { 429, 0, 5.0f, 1, false, "motor: albedo" } };
        for (const Tg& g : kV) { const float span = (k++ & 1) ? 120.0f : -120.0f;
            PcStep* m = cam(std::string("vista ") + g.n, g.zone, 0.0f, span, 0, g.zone == 1 ? 0.50f : 0.30f, 8.0f); m->gIdx = g.idx; m->gComp = g.comp; m->gVal = g.v; }
        { PcStep* m = cam("huesos del cuerpo con nombre", 1, 30.0f, 120.0f, 0, 0.55f, 8.0f); m->gIdx = 426; m->gComp = 0; m->gVal = 2.0f; m->hIdx = 426; m->hComp = 1; m->hVal = 2.0f; }
        cam("cuerpo entero al final, quieta 4 s", 0, 0, 0, 0, 1.0f, 4.0f);
        return;
    }
    if (s_p.probe == kPrExpr) {   // (14/12 tc7k1c) los gestos del juego 5 s cuadro a cuadro y despues cada gesto del mod de a uno
        mv("gestos del juego 5 s (sin gestos del mod)", 0.0f, 0.0f, -1.0f, 5.0f);
        static const struct { int idx, comp; float v; const char* n; } kG[] = {
            { 355, 0, 1.5f, "gesto enojo a fondo" }, { 355, 1, 1.5f, "gesto sonrisa a fondo" }, { 355, 2, 1.5f, "gesto asombro a fondo" }, { 355, 3, 1.5f, "gesto hablar a fondo" },
            { 356, 0, 1.5f, "gesto grito a fondo" }, { 356, 1, 1.5f, "gesto puchero a fondo" }, { 355, 0, 0.75f, "gesto enojo a la mitad" }, { 355, 1, 0.75f, "gesto sonrisa a la mitad" },
            { 361, 0, 1.5f, "cejas arriba" }, { 361, 0, -1.5f, "cejas abajo" }, { 362, 3, 1.5f, "una ceja izquierda" }, { 362, 3, -1.5f, "una ceja derecha" },
            { 391, 0, 1.0f, "parpados ojos cerrados" }, { 391, 0, 0.5f, "parpados ojos entrecerrados" }, { 391, 0, -1.0f, "parpados ojos abiertos de mas" },
            { 347, 0, 1.0f, "boca abierta a fondo" }, { 347, 0, 0.5f, "boca abierta a la mitad" }, { 361, 1, 1.5f, "mordida apretada" }, { 361, 1, -1.5f, "mordida suelta" },
            { 361, 2, 1.5f, "mandibula a la izquierda" }, { 361, 2, -1.5f, "mandibula a la derecha" }, { 361, 3, 1.5f, "media sonrisa izquierda" }, { 361, 3, -1.5f, "media sonrisa derecha" },
            { 362, 0, 1.5f, "cachetes inflados" }, { 362, 0, -1.5f, "cachetes chupados" }, { 362, 1, 1.5f, "beso" }, { 362, 1, -1.5f, "labios estirados" },
            { 362, 2, 1.5f, "desprecio izquierda" }, { 362, 2, -1.5f, "desprecio derecha" }, { 350, 2, 1.0f, "lengua afuera" } };
        for (auto& g : kG) { PcStep sv; sv.kind = kSView; sv.cam = c; sv.idx = g.idx; sv.comp = g.comp; sv.val = g.v; sv.label = g.n; sv.secs = 1.2f; s_p.steps.push_back(sv); }   // 1.2 s: la transicion de los gestos (w395)
        return;
    }
    if (s_p.probe == kPrSss || s_p.probe == kPrLuz || s_p.probe == kPrTodo) {   // (20/12) recorrido apretando las flechas y los analogicos (despacio: 0.25-0.35 del recorrido)
        auto in = [&](const char* l, int dirs, float lx, float ly, float rx, float ry, float secs) { PcStep m; m.kind = kSMove; m.cam = c; m.label = l; m.fov = -1.0f; m.secs = secs;
            m.inj = true; m.dirs = dirs; m.in[0] = lx; m.in[1] = ly; m.in[2] = rx; m.in[3] = ry; s_p.steps.push_back(m); };
        // (22/12 tc7k1c, Agustin: "no mueve la camara ni hace un paneo o cambiar la camara la vista debug completa") la vista completa usa la camara
        // del mod: cambia de camara de verdad, gira alrededor del jugador y panea de costado. Los analogicos inyectados no movian la de la repeticion
        const bool tour = s_p.probe == kPrTodo && !s_p.gameCam;
        auto go = [&](const std::string& l, int cam, float orb, float pan, float yaw, float zoom, float rise, float secs) { PcStep m; m.kind = kSMove; m.cam = c; m.label = l; m.val = 0.0f; m.tv = yaw; m.fov = zoom; m.secs = secs;
            m.bCam = cam; m.orb = orb; m.pan = pan; m.rise = rise; s_p.steps.push_back(m); return &s_p.steps.back(); };
        auto cn = [&](int cam) { return std::string(kCamName[cam]); };
        // un movimiento corto que sirve para cada camara: las que siguen al jugador giran a su alrededor, las abiertas panean de costado
        auto shortMove = [&](const std::string& l, int cam, int k, float secs) { const float sg = (k & 1) ? 1.0f : -1.0f;
            const bool wide = cam == kCJuego || cam == kCLejos;
            return go(l + (wide ? ", paneo" : ", girando"), cam, wide ? 0.0f : 28.0f * sg, wide ? 3.0f * sg : 0.0f, wide ? 6.0f * sg : 0.0f, -1.0f, 0.0f, secs); };
        if (tour) {
            go("camara " + cn(kCJuego) + ": quieta 4 s", kCJuego, 0, 0, 0, -1, 0, 4.0f);
            go("camara " + cn(kCJuego) + ": paneo de costado, 4 m a cada lado", kCJuego, 0, 4.0f, 0, -1, 0, 8.0f);
            go("camara " + cn(kCJuego) + ": giro de 15 grados y vuelta", kCJuego, 0, 0, 15.0f, -1, 0, 6.0f);
            go("camara " + cn(kCJuego) + ": zoom x3 y vuelta", kCJuego, 0, 0, 0, 3.0f, 0, 6.0f);
            static const struct { int cam; float orb, pan, zoom, rise, secs; } kT[] = {
                { kCLejos, 0, 8.0f, -1, 0, 8 }, { kCLejos, 0, 0, 2.5f, 0, 6 }, { kCFrente, 100.0f, 0, -1, 0, 9 }, { kCFrente, -100.0f, 0, -1, 0, 9 }, { kCFrente, 0, 1.5f, -1, 0, 6 },
                { kCEspalda, 0, 1.5f, -1, 1.0f, 6 }, { kCCara, 70.0f, 0, -1, 0, 8 }, { kCCara, -70.0f, 0, -1, 0, 8 }, { kCCara, 0, 0.25f, -1, 0, 5 }, { kCPelo, -70.0f, 0, -1, 0, 7 },
                { kCTorso, 60.0f, 0, -1, 0, 7 }, { kCPies, 70.0f, 0, -1, 0, 7 }, { kCPies, -70.0f, 0, -1, 0.4f, 7 }, { kCPelota, 60.0f, 0, -1, 0, 7 }, { kCPasto, 0, 1.5f, -1, 0, 7 }, { kCPasto, 0, 0, -1, 1.5f, 6 }, { kCRed, 0, 1.5f, -1, 0, 6 } };
            for (auto& t : kT) { char d[120] = ""; if (t.orb != 0.0f) snprintf(d, sizeof d, "giro de %.0f grados", t.orb); else if (t.pan != 0.0f) snprintf(d, sizeof d, "paneo de costado de %.2g m%s", t.pan, t.rise > 0 ? " subiendo" : ""); else if (t.zoom > 1.0f) snprintf(d, sizeof d, "zoom x%.2g", t.zoom); else snprintf(d, sizeof d, "subir %.2g m", t.rise);
                go("camara " + cn(t.cam) + ": " + d, t.cam, t.orb, t.pan, 0, t.zoom, t.rise, t.secs); }
        } else if (!s_p.gameCam) {   // camara libre: el mismo recorrido moviendola el mod
            mv("camara quieta 4 s", 0.0f, 0.0f, -1.0f, 4.0f); mv("girar 30 grados y volver", 0.0f, 30.0f, -1.0f, 6.0f); mv("girar 30 grados al otro lado y volver", 0.0f, -30.0f, -1.0f, 6.0f);
            mv("acercar 1 m y volver", 1.0f, 0.0f, -1.0f, 5.0f); mv("alejar 3 m y volver", -3.0f, 0.0f, -1.0f, 5.0f); mv("zoom x2 y volver", 0.0f, 0.0f, 2.0f, 5.0f);
            // (Agustin 20/12: "probar con camaras y angulos, zooms, movimientos")
            mv("zoom x4 y volver", 0.0f, 0.0f, 4.0f, 6.0f); mv("girar 60 grados y volver", 0.0f, 60.0f, -1.0f, 8.0f); mv("girar 60 grados al otro lado y volver", 0.0f, -60.0f, -1.0f, 8.0f);
            mv("acercar 2 m girando 20 grados", 2.0f, 20.0f, -1.0f, 6.0f); mv("alejar 6 m con zoom x2", -6.0f, 0.0f, 2.0f, 6.0f); mv("giro lento de 15 grados (10 s)", 0.0f, 15.0f, -1.0f, 10.0f); }
        else {
        mv("camara quieta 4 s", 0.0f, 0.0f, -1.0f, 4.0f);
        in("flecha izquierda 4 s", 4, 0, 0, 0, 0, 4.0f);   in("flecha derecha 4 s", 8, 0, 0, 0, 0, 4.0f);
        in("flecha arriba 3 s", 1, 0, 0, 0, 0, 3.0f);      in("flecha abajo 3 s", 2, 0, 0, 0, 0, 3.0f);
        // (20/12, Agustin: "con el analogio l se mueve la camara y con el r la linea de timepo") en la repeticion SOLO el analogico izquierdo:
        // el derecho corre la repeticion (cambiaria la jugada y el jugador)
        in("analogico izquierdo adelante, despacio", 0, 0, 0.3f, 0, 0, 4.0f);      in("analogico izquierdo atras, despacio", 0, 0, -0.3f, 0, 0, 4.0f);
        in("analogico izquierdo a la izquierda, despacio", 0, -0.3f, 0, 0, 0, 4.0f); in("analogico izquierdo a la derecha, despacio", 0, 0.3f, 0, 0, 0, 4.0f);
        in("vuelta lenta: analogico izquierdo a la izquierda 10 s", 0, -0.2f, 0, 0, 0, 10.0f);
        in("vuelta lenta al otro lado: analogico izquierdo a la derecha 10 s", 0, 0.2f, 0, 0, 0, 10.0f);
        in("analogico izquierdo en diagonal, despacio", 0, 0.22f, 0.22f, 0, 0, 5.0f); in("analogico izquierdo en la otra diagonal, despacio", 0, -0.22f, -0.22f, 0, 0, 5.0f);
        // (20/12, Agustin: "todo con las camaras del juego del modo repeticion", "no cambie de jugador pero si de camara") 3 camaras de repeticion mas, con un recorrido corto en cada una
        if (s_p.probe == kPrTodo && s_camBtn) for (int n = 2; n <= 4; n++) { char l[96];
            snprintf(l, sizeof l, "CAMBIO DE CAMARA de repeticion (camara %d): toque de boton", n); in(l, 0, 0, 0, 0, 0, 3.0f); s_p.steps.back().btn = s_camBtn;
            snprintf(l, sizeof l, "camara %d de repeticion: quieta 3 s", n); mv(l, 0.0f, 0.0f, -1.0f, 3.0f);
            snprintf(l, sizeof l, "camara %d de repeticion: analogico izquierdo a la izquierda", n); in(l, 0, -0.3f, 0, 0, 0, 4.0f);
            snprintf(l, sizeof l, "camara %d de repeticion: analogico izquierdo a la derecha", n); in(l, 0, 0.3f, 0, 0, 0, 4.0f);
            snprintf(l, sizeof l, "camara %d de repeticion: analogico izquierdo adelante", n); in(l, 0, 0, 0.3f, 0, 0, 3.0f);
            snprintf(l, sizeof l, "camara %d de repeticion: analogico izquierdo atras", n); in(l, 0, 0, -0.3f, 0, 0, 3.0f); }
        }
        // (20/12, Agustin: "que recibe sss, como lo recibe, donde se ve, en que partes se marca la contraluz ... apoyando la vista con movimiento de camara")
        // cada vista de depuracion prendida mientras la camara gira despacio: 2 fotos (al 35 % y al 75 % del giro) con sus datos
        struct Vw { int idx, comp; float v; const char* n; };
        static const Vw kVS[] = { { 615, 0, 16, "SSS alcance por zona" }, { 615, 0, 17, "SSS contra luz directa (rojo gana, azul pierde)" }, { 615, 0, 18, "SSS capas del perfil" }, { 615, 0, 19, "grosor de la cara" },
            { 615, 0, 24, "translucidez del material" }, { 12, 3, 9, "luz que cruza la piel (contraluz)" }, { 12, 3, 3, "sol y piel" }, { 615, 0, 12, "brillo solo" }, { 615, 0, 7, "micro sombras" } };
        static const Vw kVL[] = { { 615, 0, 10, "sombra del sol que llega" }, { 615, 0, 13, "sombra del juego contra la del mapa" }, { 614, 0, 1, "sombra por personaje: que camino toma cada pixel" }, { 12, 3, 6, "cascadas del shadow map" },
            { 12, 3, 13, "resolucion de la sombra" }, { 12, 3, 8, "angulo del sol" }, { 526, 0, 4, "sombra de contacto: que la proyecta" }, { 615, 0, 1, "oclusion final" }, { 615, 0, 5, "GTAO sola" },
            { 615, 0, 6, "capsulas" }, { 615, 0, 2, "luz de ambiente (blanco) o de sol (negro)" }, { 615, 0, 11, "luz difusa sin texturas" } };
        static const Vw kVM[] = { { 429, 0, 5, "material: color de la textura (albedo)" }, { 429, 0, 3, "material: normales" }, { 429, 0, 10, "material: mapa de material" }, { 615, 0, 22, "material: aspereza" },
            { 615, 0, 23, "material: fuerza del brillo" }, { 615, 0, 25, "material: canal W" }, { 615, 0, 9, "materiales (tipo de cada pixel)" }, { 429, 0, 1, "luz difusa que recibe cada material" },
            { 429, 0, 2, "luz especular que recibe cada material" }, { 12, 3, 10, "luz del sol" }, { 12, 3, 11, "bruma / luz volumetrica" }, { 12, 3, 2, "rebote de luz" }, { 615, 0, 3, "oclusion de entrada" }, { 615, 0, 4, "oclusion del juego" },
            { 615, 0, 8, "oclusion del brillo" }, { 615, 0, 20, "curvatura de la cara" }, { 615, 0, 21, "oclusion propia de la cara" }, { 615, 0, 26, "ambiente por jugador (magenta = sin sonda)" },
            // (Agustin 20/12: "y si hebras, mechones pelo, luz, sol, sombras oclusion, sss, metodos de renderizado, problemas de transpaso, cesped")
            { 641, 1, 1, "pelo con hebras: direccion de cada hebra" }, { 641, 1, 2, "pelo con hebras: pigmento" }, { 641, 1, 3, "pelo con hebras: luz por hebra" }, { 75, 2, 1, "cejas: hebras" },
            { 641, 0, 2, "ojos: luz que recibe cada ojo" }, { 641, 3, 1, "antialiasing: bordes que suaviza" }, { 641, 3, 3, "antialiasing: mezcla con el cuadro anterior" },
            { 615, 0, 14, "pasto: sombra entre hojas" }, { 615, 0, 15, "pasto: luz en las puntas" }, { 107, 3, 5, "cancha: sombra real" }, { 107, 3, 4, "cancha: lejos / cerca" },
            { 519, 0, 1, "traspaso: ver a traves del torso (ropa contra el cuerpo)" }, { 12, 3, 12, "coberturas (que metodo dibuja cada pixel)" } };
        std::vector<Vw> all;
        if (s_p.probe != kPrLuz) all.insert(all.end(), std::begin(kVS), std::end(kVS));
        if (s_p.probe != kPrSss) all.insert(all.end(), std::begin(kVL), std::end(kVL));
        std::vector<int> vCam; static std::vector<std::string> s_vwNames;   // (20/12, Agustin: "incluye sudor y mas temas de tarjetas que me estoy olvidando con vistas debug reales") la vista completa: TODAS las vistas de depuracion
        if (s_p.probe == kPrTodo) { all.clear(); s_vwNames.clear(); s_vwNames.reserve(256);
            for (int i = 0; i < DebugParamCount(); i++) { const DebugParam& d = DebugParamAt(i); const std::string sec = Norm(d.section);
                if (sec == "editor" || sec == "viento" || (d.idx == 429 && d.comp == 1) || (d.idx == 641 && d.comp == 2)) continue;
                for (int k = 0; k < d.nViews && s_vwNames.size() < 250; k++) { s_vwNames.push_back(ViewLabel(d, d.views[k])); all.push_back({ d.idx, d.comp, d.views[k], nullptr });
                    // desde donde se ve mejor cada una: por el tema de la vista
                    const std::string n = Norm(s_vwNames.back()); auto has = [&](std::initializer_list<const char*> w) { for (const char* x : w) if (n.find(x) != std::string::npos) return true; return false; };
                    vCam.push_back(has({ "ojo", "pestana" }) ? kCOjos : has({ "pelo", "hebra" }) ? kCPelo : (sec == "pasto" || has({ "pasto", "cancha", "cesped", "hojas" })) ? kCPasto : has({ "pierna", "media ", "botin" }) ? kCPies
                        : (sec == "piel" || sec == "boca" || sec == "cejas" || has({ "sss", "piel", "cara", "ceja", "labio", "boca", "grosor" })) ? kCCara : sec == "ropa" ? kCTorso
                        : has({ "cascada", "nubes", "volum", "texel" }) ? kCLejos : has({ "rayos", "sombra", "contacto", "capsula" }) ? kCPies : (k & 1) ? kCJuego : kCFrente); } }
            for (size_t k = 0; k < all.size(); k++) all[k].n = s_vwNames[k].c_str(); (void)kVM; }
        const Vw* vw = all.data(); const int vn = (int)all.size();
        if (tour) { std::vector<int> ord(vn); for (int k = 0; k < vn; k++) ord[k] = k;   // juntas las de la misma camara: se pierde menos tiempo cambiando
            std::stable_sort(ord.begin(), ord.end(), [&](int x, int y) { return vCam[x] < vCam[y]; });
            for (int q = 0; q < vn; q++) { const int k = ord[q]; PcStep* m = shortMove(std::string("vista ") + vw[k].n, vCam[k], q, 5.0f); m->gIdx = vw[k].idx; m->gComp = vw[k].comp; m->gVal = vw[k].v; } }
        else for (int k = 0; k < vn; k++) { const std::string l = std::string("vista ") + vw[k].n + ", girando despacio";
            if (s_p.probe == kPrTodo && s_p.gameCam && s_camBtn && k > 0 && k % 30 == 0) { in("CAMBIO DE CAMARA de repeticion: toque de boton", 0, 0, 0, 0, 0, 3.0f); s_p.steps.back().btn = s_camBtn; }   // las vistas se reparten entre varias camaras
            if (s_p.gameCam) in(l.c_str(), 0, (k & 1) ? 0.25f : -0.25f, 0, 0, 0, 6.0f); else mv(l.c_str(), 0.0f, (k & 1) ? 25.0f : -25.0f, -1.0f, 6.0f);
            PcStep& m = s_p.steps.back(); m.gIdx = vw[k].idx; m.gComp = vw[k].comp; m.gVal = vw[k].v; }
        if (s_p.probe == kPrTodo) {   // (20/12, Agustin: "incluye pruebas de expresiones, movimiento muscular, boca oclusion sombra experimental")
            auto turn = [&](const std::string& l, int k, int cam) { if (tour) return shortMove(l, cam, k, 5.0f); if (s_p.gameCam) in(l.c_str(), 0, (k & 1) ? 0.25f : -0.25f, 0, 0, 0, 6.0f); else mv(l.c_str(), 0.0f, (k & 1) ? 25.0f : -25.0f, -1.0f, 6.0f); return &s_p.steps.back(); };
            static const struct { int idx, comp; float v; const char* n; } kGs[] = { { 347, 0, 1.0f, "boca abierta a fondo" }, { 356, 0, 1.5f, "grito" }, { 355, 1, 1.5f, "sonrisa" } };
            static const struct { int idx, comp; float v; const char* n; } kMv[] = { { -1, 0, 0, "imagen normal" }, { 615, 0, 1, "oclusion final" }, { 615, 0, 5, "GTAO sola" }, { 615, 0, 10, "sombra del sol que llega" }, { 18, 2, 1, "zonas de la boca" } };
            int k = 0;
            for (auto& g : kGs) for (auto& v : kMv) { if (&g == &kGs[2] && v.idx >= 0 && v.idx != 615) continue;
                PcStep* m = turn(std::string("gesto ") + g.n + ": " + v.n, k++, kCCara); m->hIdx = g.idx; m->hComp = g.comp; m->hVal = g.v; if (v.idx >= 0) { m->gIdx = v.idx; m->gComp = v.comp; m->gVal = v.v; } }
            // musculos y piernas: con los efectos como estan y apagados (x305), y el esqueleto
            { PcStep* m = turn("musculos y piernas: efectos apagados (x305 = 0)", k++, kCPies); m->hIdx = 305; m->hComp = 0; m->hVal = 0.0f; }
            { PcStep* m = turn("musculos y piernas: efectos prendidos (x305 = 1)", k++, kCPies); m->hIdx = 305; m->hComp = 0; m->hVal = 1.0f; }
            // (20/12, Agustin: "vistas de hueso ... modelos separado por nombre") el esqueleto con el nombre de cada hueso, por grupo (y426: 1 cara, 2 cuerpo, 3 ropa)
            { static const char* kGr[] = { "todos", "cara", "cuerpo", "ropa" };
              for (int g = 0; g < 4; g++) { PcStep* m = turn(std::string("huesos con nombre: ") + kGr[g], k++, g == 1 ? kCCara : kCFrente); m->gIdx = 426; m->gComp = 0; m->gVal = 2.0f; m->hIdx = 426; m->hComp = 1; m->hVal = (float)g; } }
            // (22/12 tc7k1c) sombra y luz con rayos: prendidas y apagadas, una atras de la otra desde la misma camara (se comparan solas)
            static const int kRc[] = { kCPies, kCFrente, kCCara, kCJuego };
            for (int cam : kRc) for (int row = 800; row <= 808; row += 8) for (int on = 1; on >= 0; on--) {
                const std::string l = std::string(row == 800 ? "sombra del sol con rayos " : "luz de ambiente con rayos (Lumen) ") + (on ? "PRENDIDA" : "APAGADA") + ", " + cn(cam);
                PcStep* m = tour ? go(l, cam, 0, 0, 0, -1, 0, 4.0f) : turn(l, 0, cam); m->hIdx = row; m->hComp = 0; m->hVal = (float)on; }
        }
        mv("camara quieta al final 4 s", 0.0f, 0.0f, -1.0f, 4.0f);
        return;
    }
    if (s_p.gameCam) {   // camara del juego: no se mueve; se graba lo que haga el juego (con el partido corriendo la camara se mueve sola)
        if (s_p.probe == kPrCejas) { mv("camara del juego 10 s (como la mueva el juego)", 0.0f, 0.0f, -1.0f, 10.0f); mv("camara del juego otros 10 s", 0.0f, 0.0f, -1.0f, 10.0f); }
        else mv("camara del juego 5 s", 0.0f, 0.0f, -1.0f, 5.0f);
        return;
    }
    if (s_p.probe == kPrCejas) {   // (08/12 Agustin: "desaparecen al mover la camara y todo el tiempo")
        mv("camara quieta 5 s", 0.0f, 0.0f, -1.0f, 5.0f);
        mv("acercar 1.5 m y volver", 1.5f, 0.0f, -1.0f, 4.0f);
        mv("alejar 4 m y volver", -4.0f, 0.0f, -1.0f, 4.0f);
        mv("alejar 10 m y volver", -10.0f, 0.0f, -1.0f, 5.0f);
        mv("girar 25 grados y volver", 0.0f, 25.0f, -1.0f, 4.0f);
        mv("girar 25 grados al otro lado y volver", 0.0f, -25.0f, -1.0f, 4.0f);
        mv("zoom x3 y volver (sin mover la camara)", 0.0f, 0.0f, 3.0f, 4.0f);
    } else if (s_p.probe == kPrKit) {
        mv("zoom x2 al centro de la pantalla", 0.0f, 0.0f, 2.0f, 3.0f);
        mv("zoom x4 al centro de la pantalla", 0.0f, 0.0f, 4.0f, 3.0f);
    } else if (s_p.probe == kPrSol || s_p.probe == kPrVol) {
        mv("camara quieta 3 s (el sol cuadro a cuadro)", 0.0f, 0.0f, -1.0f, 3.0f);
        mv("girar 40 grados y volver (sol respecto de la camara)", 0.0f, 40.0f, -1.0f, 5.0f);
    }
}
// (08/12 19:16 Agustin: "permite que en la vista de diagnostico usar la camara normal del juego y no la camara libre") casilla del menu; vale
// para la prueba por tema y la seccion Debug (la prueba completa necesita mover la camara)
static bool s_useGameCam = true;
void PruebaSetGameCam(bool on) { s_useGameCam = on; }
bool PruebaGameCam() { return s_useGameCam; }
void PruebaSetCamBtn(int b) { s_camBtn = b; }
int PruebaCamBtn() { return s_camBtn; }
void PruebaDebugStart(int i) { PruebaStart(false, 0, true, kDbgFirst + std::clamp(i, 0, kDbgN - 1)); }

void PruebaStart(bool solo, unsigned camMask, bool all, int tema) {
    if (s_p.active) return;
    if (!s_iso.empty()) { Undo(s_iso); s_isoCat = -1; s_isoMode = 0; s_isoName.clear(); }
    if (MenuTestActive()) return;   // la prueba automatica o la busqueda del cuelgue en curso
    if (tema >= 0 && tema < kTemaN && kTemas[tema].probe == kPrMov) { MovStart(); return; }
    s_p = PcState();
    if (tema >= kTemaN) tema = -1;
    if (tema >= 0) { solo = false; all = true; camMask = 1u << kCJuego; }   // (03/12) por tema: solo la camara que hay en pantalla
    s_p.tema = tema;
    s_p.solo = solo; s_p.all = all; s_p.camMask = camMask ? camMask : 0xFFFF; s_p.scene = SceneNow(); s_p.startT = Now();
    SYSTEMTIME st; GetLocalTime(&st); wchar_t n[48];
    if (tema >= 0) swprintf(n, 48, L"tema_%hs_%04d%02d%02d_%02d%02d%02d", kTemas[tema].slug, st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    else swprintf(n, 48, L"completa_%04d%02d%02d_%02d%02d%02d", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    snprintf(s_p.date, sizeof s_p.date, "%04d-%02d-%02d %02d:%02d:%02d", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    const std::wstring root = g_cfg.baseDir + L"diagnostico\\"; CreateDirectoryW(root.c_str(), nullptr);
    s_p.dir = root + n + L"\\"; CreateDirectoryW(s_p.dir.c_str(), nullptr); CreateDirectoryW(DataDir().c_str(), nullptr); CreateDirectoryW((DataDir() + L"camaras").c_str(), nullptr); CreateDirectoryW((s_p.dir + L"capturas").c_str(), nullptr);
    s_p.prog = _wfopen((DataDir() + L"progreso.txt").c_str(), L"wb");
    HangLoad();
    s_p.logOff = FileSize(g_cfg.baseDir + L"PES21FX.log");
    WriteFile(DataDir() + L"config.txt", ConfigText());
    WriteFile(DataDir() + L"filas.txt", RowsText());
    WriteFile(DataDir() + L"datos.csv", "camara,tipo,que,foto,diferencia_imagen,fps,ms_cuadro,ms_placa,ms_espera_placa,cpu_juego_pct,placa_3d_pct,ram_mb,ram_privada_mb,vram_mb,disco_mb_s\r\n");
    if (tema >= 0) { s_p.probe = kTemas[tema].probe; s_p.maxShots = kTemas[tema].maxShots; s_p.gameCam = s_useGameCam && !FreeCamActive() && s_p.probe != kPrTodo; }   // (22/12) la vista completa mueve la camara: siempre con la del mod
    s_subCenter = s_p.probe == kPrTodo; s_subChanges = 0;
    if (s_p.probe != kPrNone) WriteFile(ProbeFile(), std::string(ProbeHeader(s_p.probe)) + "\r\n");
    s_p.cats = BuildCats();
    const bool temaAll = tema >= 0 && kTemas[tema].secs[0] == '*';
    if (tema >= 0 && !temaAll) {   // una sola "categoria": las tarjetas del tema (las del menu no se apagan de a una)
        for (auto& c : s_p.cats) c.cams = 0;
        PcCat tc; tc.name = std::string("TEMA ") + kTemas[tema].name; tc.cams = 1u << kCJuego;
        for (int i = 0; i < (int)g_cfg.groups.size(); i++) { const MenuGroup& g = g_cfg.groups[i]; if (!TemaHasGroup(tema, g)) continue;
            tc.groups.push_back(i); if (g.tIdx >= 0 && g.tIdx < kParamCount && g_cfg.live[g.tIdx][g.tComp] >= 0.5f) tc.toggles.push_back(i); }
        s_p.cats.push_back(tc);
    }
    AsyncShotQuality(0.98f);   // (03/12, Agustin: "en alta calidad") todas las fotos de la prueba
    // pasos
    for (int c = 0; c < kCamN; c++) {
        if (!(s_p.camMask & (1u << c))) continue;
        PcStep sc; sc.kind = kSCam; sc.cam = c; sc.label = kCamName[c]; s_p.steps.push_back(sc);
        PcStep sb; sb.kind = kSBase; sb.cam = c; sb.label = "base"; s_p.steps.push_back(sb);
        if (c == kCJuego || c == kCCara || c == kCFrente || c == kCLejos || c == kCPasto) { PcStep sp; sp.kind = kSProf; sp.cam = c; sp.label = "perfil de la placa por shader"; s_p.steps.push_back(sp); }
        PcStep ss; ss.kind = kSState; ss.cam = c; ss.label = "estado de los sistemas"; s_p.steps.push_back(ss);
        for (int k = 0; k < (int)s_p.cats.size(); k++) { const PcCat& ct = s_p.cats[k]; if (!(ct.cams & (1u << c)) || ct.toggles.empty()) continue;
            PcStep sf; sf.kind = kSCatOff; sf.cam = c; sf.cat = k; sf.label = "sin " + ct.name + ((tema >= 0 && !temaAll) ? " (todas sus tarjetas apagadas)" : ""); s_p.steps.push_back(sf);
            if (solo) { PcStep so; so.kind = kSCatSolo; so.cam = c; so.cat = k; so.label = "solo " + ct.name; s_p.steps.push_back(so); } }
        // (30/11 17:0x, Agustin: "comparaste con la vista original?") una foto con TODAS las categorias apagadas: lo mas cerca del juego sin el mod
        if (c == kCJuego || c == kCCara || c == kCFrente || c == kCOjos || c == kCPelo) { PcStep so; so.kind = kSCatSolo; so.cam = c; so.cat = -1; so.label = "sin el mod (todas las categorias apagadas)"; s_p.steps.push_back(so); }
        for (int i = 0; i < DebugParamCount(); i++) { const DebugParam& d = DebugParamAt(i); if (tema >= 0 ? !TemaHasView(tema, d) : !(ViewCams(d) & (1u << c))) continue;
            for (int k = 0; k < d.nViews; k++) { PcStep sv; sv.kind = kSView; sv.cam = c; sv.idx = d.idx; sv.comp = d.comp; sv.val = d.views[k]; sv.label = ViewLabel(d, d.views[k]); s_p.steps.push_back(sv); } }
        if (s_p.probe != kPrNone && c == kCJuego) AddProbeSteps(c);   // (08/12 xkjcco) seccion Debug
        // (30/11) las opciones de cada tarjeta van en el recorrido de todas las opciones (BuildSweep, al terminar las camaras)
        if (tema >= 0 ? kTemas[tema].shaders : (c == kCJuego || c == kCCara || c == kCFrente || c == kCPasto || c == kCTorso || c == kCRed)) { PcStep sl; sl.kind = kSShList; sl.cam = c; sl.label = "shaders del mod uno por uno"; s_p.steps.push_back(sl); }
    }
    // la camara libre y el reloj: se guardan y se pone la camara libre (bloquea el teclado del juego) sin seguir la cara, zoom 1
    memcpy(s_p.fcSaved, g_cfg.live[344], 16); s_p.followSaved = g_cfg.live[346][0]; s_p.fcWasOn = FreeCamActive();
    if (s_p.fcWasOn) FreeCamGetPose(s_p.fcPos, &s_p.fcYaw, &s_p.fcPitch);
    if (!s_p.gameCam) {   // (08/12) con la camara del juego no se toca nada de la camara libre
    if (tema < 0 || !s_p.fcWasOn) { g_cfg.live[346][0] = 0.0f; g_cfg.live[344][2] = 1.0f; }   // (03/12) por tema, con la camara libre ya puesta por Agustin: ni el zoom ni el seguimiento se tocan
    if (!s_p.fcWasOn) g_cfg.live[344][0] = 1.0f; }
    s_p.meterSaved = g_cfg.live[375][0]; g_cfg.live[375][0] = 1.0f;
    PerfUse(true); GpuShaderProfHold(true);
    s_sub = PcSubject();
    s_p.nGroups = g_cfg.groups.size();
    s_p.active = true; s_p.si = 0; s_p.phase = 0; s_p.wait = 30;   // la camara libre se prende y toma la pose del juego
    s_p.status = "Prueba completa: preparando (no toques nada; Esc corta)";
    if (tema >= 0) { s_p.sunBuilt = !kTemas[tema].sun; s_p.clipsBuilt = !kTemas[tema].clips;
        if (s_p.gameCam) Prog("CAMARA NORMAL DEL JUEGO: sin camara libre; el reloj del juego no se pone en pausa (cada cambio se compara con una foto tomada justo antes)");
        Prog("PRUEBA POR TEMA: %s (%d tarjetas, %d prendidas); %s", kTemas[tema].name, PruebaTemaCards(tema), (tema >= 0 && !temaAll) ? (int)s_p.cats.back().toggles.size() : -1,
            s_p.probe == kPrTodo ? "cambia de camara, gira y panea sola" : "una sola camara: la que hay en pantalla"); }
    Prog("inicio: %d pasos de camaras, %d categorias, escena %s, %s, %s; %d opciones salteadas por colgar el juego antes", (int)s_p.steps.size(), (int)s_p.cats.size(), s_p.scene.c_str(),
        solo ? "con cada categoria sola" : "sin categorias solas", all ? "despues el recorrido de todas las opciones" : "sin el recorrido de opciones", (int)s_p.hang.size());
    Log("prueba completa: inicio (%d pasos, %d categorias, escena %s, carpeta diagnostico\\%ls)", (int)s_p.steps.size(), (int)s_p.cats.size(), s_p.scene.c_str(), n);
}

static void WriteReport(bool cancelled);
// (15/12 q6o44g, Agustin: "con opciones activadas y cambiadas") tema boca_sol: la boca queda abierta a fondo (x347) mientras se recorre cada
// tarjeta y cada opcion de la boca, para que el cambio se vea en los dientes; se devuelve antes del sol libre y al terminar
static float s_bocaHold = -999.0f;
static void BocaHold(bool on) {
    if (on) { if (s_p.tema >= 0 && !strcmp(kTemas[s_p.tema].slug, "boca_sol") && s_bocaHold < -900.0f) { s_bocaHold = g_cfg.live[347][0]; g_cfg.live[347][0] = 1.0f; Prog("boca: abierta a fondo durante el recorrido de opciones"); } }
    else if (s_bocaHold > -900.0f) { g_cfg.live[347][0] = s_bocaHold; s_bocaHold = -999.0f; }
}
// (22/12 tc7k1c, Agustin: "le falta un sonido de windows al terminar") dos avisos de Windows al terminar; uno de error si se corto
static void EndSound(bool cancelled) {
    std::thread([cancelled] { MessageBeep(cancelled ? MB_ICONHAND : MB_ICONASTERISK); if (!cancelled) { Sleep(900); MessageBeep(MB_ICONASTERISK); } }).detach();
}
static void BypassBack() { if (s_p.bypassSet) { g_cfg.bypass = s_p.bypassSaved; s_p.bypassSet = false; } }
static void Finish(bool cancelled) {
    BypassBack(); EndSound(cancelled);
    KeyInjectOff();   // (20/12) por si la prueba se corta en medio de un recorrido con teclas
    MenuViewCamTest(false, 0.0f, 0.0f, 1.0f, 0);   // (20/12 b) la camara del mouse del visor vuelve a la del juego
    Undo(s_p.touched); BocaHold(false);
    FreeCamPhotoPause(false); FreeCamClockOverride(-1.0f); FreeCamTestLens(-1.0f, -1.0f); g_shaderOff = 0; g_shaderHi = 0;
    g_cfg.live[344][2] = s_p.fcSaved[2]; g_cfg.live[346][0] = s_p.followSaved;
    if (s_p.fcWasOn && !s_p.gameCam) FreeCamSetPose(s_p.fcPos, s_p.fcYaw, s_p.fcPitch);
    g_cfg.live[344][0] = s_p.fcSaved[0];
    g_cfg.live[375][0] = s_p.meterSaved;
    PerfUse(false); GpuShaderProfHold(false); AsyncShotQuality(0.9f);
    s_p.active = false;
    DeleteFileW(HangFile().c_str());   // termino (o la corto Agustin): ninguna opcion colgo el juego
    if (s_p.probe != kPrNone) {   // (08/12 xkjcco) resumen de la sonda
        std::string o = std::string("Seccion Debug: ") + (s_p.tema >= 0 ? kTemas[s_p.tema].name : "") + (cancelled ? " (cortada)" : "") + "\r\n";
        char b[200]; snprintf(b, sizeof b, "fotos guardadas %d (tope %d; %d sin guardar por el tope; los datos de esas igual estan en sonda.csv y datos.csv)\r\n\r\n", s_p.nPhotos, s_p.maxShots, s_p.capped); o += b;
        for (auto& l : s_p.probeSum) o += l + "\r\n";
        WriteFile(DataDir() + L"sonda_resumen.txt", o);
    }
    WriteReport(cancelled);
    if (s_p.prog) { Prog("fin%s", cancelled ? " (cortada)" : ""); fclose(s_p.prog); s_p.prog = nullptr; }
}
void PruebaStop() { if (s_p.active) { Finish(true); Log("prueba completa: cortada"); } }
// (08/12 xkjcco) cierre 16:15 PC (0xe06d7363, std::_Throw_Cpp_error en DiagReportText <- WriteReport): el boton "Cortar la prueba" del menu
// llamaba a PruebaStop con g_cfgMutex tomado y el informe vuelve a tomar ese mutex (bloqueo del mismo hilo = excepcion). Ahora el menu
// solo lo pide y se corta en el proximo Present, fuera del mutex
static std::atomic<bool> s_stopReq{false};
void PruebaStopRequest() { s_stopReq = true; }

static void MeasBegin() { s_p.pw = PerfBegin(); s_p.t0 = Now(); GpuMeterTotals(s_p.g0, s_p.g0N, s_p.z0); }
static void MeasEnd(PerfRun& r, double& gpuMs, double* zone) {
    PerfEnd(s_p.pw); r = PerfCompute(s_p.pw);
    double g = 0, z[kGpuZoneN] = {}; int gn = 0; GpuMeterTotals(g, gn, z);
    const int n = gn - s_p.g0N; gpuMs = n > 0 ? (g - s_p.g0) / n : 0;
    const int fr = r.frames > 0 ? r.frames : 1; for (int k = 0; k < kGpuZoneN; k++) zone[k] = (z[k] - s_p.z0[k]) / fr;
}
static float Thr(const PcCamRes& c) { return std::max(0.0025f, c.noise * 3.0f); }
static bool StepMeasured(const PcStep& sp) { return sp.kind == kSBase || sp.kind == kSCatOff || sp.kind == kSCatSolo || sp.kind == kSCard; }

// ---------------------------------------------------------------- recorrido de todas las opciones (30/11 05:34)
// camara de cada categoria, en orden de preferencia (la primera que anduvo)
static std::vector<int> SweepPref(const std::string& s) {
    if (s.rfind("Pelo", 0) == 0) return { kCPelo, kCCara, kCFrente, kCJuego };
    if (s.rfind("Cara", 0) == 0 || s.rfind("Piel", 0) == 0 || s.rfind("Sudor", 0) == 0) return { kCCara, kCFrente, kCJuego };
    if (s.rfind("Cuerpo", 0) == 0 || s.rfind("Kits", 0) == 0 || s.rfind("Ropa", 0) == 0 || s.rfind("Viento", 0) == 0) return { kCFrente, kCJuego };
    if (s.rfind("Cancha", 0) == 0) return { kCJuego, kCLejos };   // (30/11) cielo y reflejos: desde el piso no se ve el cielo (0 de 4 tarjetas cambiaban)
    if (s.rfind("Pasto", 0) == 0) return { kCPasto, kCLejos, kCJuego };
    if (s.rfind("Estadio", 0) == 0) return { kCRed, kCJuego, kCLejos };   // (30/11 07:5x) banderas y red: la red de cerca
    return { kCJuego, kCLejos, kCFrente };
}
static bool IsViewParam(int idx, int comp) { for (int i = 0; i < DebugParamCount(); i++) { const DebugParam& d = DebugParamAt(i); if (d.idx == idx && d.comp == comp) return true; } return false; }
// valores a probar de una opcion (sin el que ya tiene). Selector: cada opcion (hasta 6 repartidas); slider: minimo y maximo.
// isToggle: la opcion es el mismo interruptor de la tarjeta: solo si es un selector de modos (los modos distintos de apagado)
static std::vector<float> SweepVals(const MenuSlider& sl, float cur, bool isToggle) {
    std::vector<float> v;
    if (!sl.optVals.empty()) v = sl.optVals;
    else if (!sl.options.empty()) for (int i = 0; i < (int)sl.options.size(); i++) v.push_back((float)i);
    else if (!isToggle) { v.push_back(sl.lo); v.push_back(sl.hi); }
    if (isToggle && v.size() <= 2) v.clear();
    if (v.size() > 6) { std::vector<float> w; for (int k = 0; k < 6; k++) w.push_back(v[(size_t)lroundf(k * (float)(v.size() - 1) / 5.0f)]); v = w; }
    std::vector<float> o;
    for (float x : v) { if (!std::isfinite(x) || fabsf(x - cur) < 1e-5f || (isToggle && x < 0.5f)) continue;
        bool dup = false; for (float y : o) if (fabsf(x - y) < 1e-6f) dup = true; if (!dup) o.push_back(x); }
    return o;
}
static std::string ValLabel(const MenuSlider& sl, float v) {
    if (!sl.optVals.empty()) { for (size_t i = 0; i < sl.optVals.size() && i < sl.options.size(); i++) if (fabsf(sl.optVals[i] - v) < 1e-5f) return sl.options[i]; }
    else if (!sl.options.empty()) { const int i = (int)lroundf(v); if (i >= 0 && i < (int)sl.options.size()) return sl.options[i]; }
    char b[32]; snprintf(b, sizeof b, "%g", v); return b;
}
static void BuildSweep() {
    BocaHold(true);
    s_p.sweepBuilt = true; s_p.sweepFirst = s_p.steps.size();
    std::vector<std::string>& secs = s_p.sweepSecs; secs.clear();
    for (auto& g : g_cfg.groups) if (!CatSkip(g.section) && (s_p.tema < 0 || TemaHasGroup(s_p.tema, g)) && std::find(secs.begin(), secs.end(), g.section) == secs.end() && secs.size() < 64) secs.push_back(g.section);
    for (size_t k = 0; k < secs.size(); k++) { s_p.sweepCam[k] = -1;
        for (int c : SweepPref(secs[k])) if ((s_p.camMask & (1u << c)) && s_p.cam[c].ok) { s_p.sweepCam[k] = c; break; }
        if (s_p.sweepCam[k] < 0) for (int c = 0; c < kCamN; c++) if (s_p.cam[c].ok) { s_p.sweepCam[k] = c; break; } }
    for (int c = 0; c < kCamN; c++) {
        bool any = false; for (size_t k = 0; k < secs.size(); k++) if (s_p.sweepCam[k] == c) any = true;
        if (!any) continue;
        PcStep sc; sc.kind = kSCam; sc.cam = c; sc.sweep = true; sc.label = std::string(kCamName[c]) + " (recorrido de opciones)"; s_p.steps.push_back(sc);
        PcStep sb; sb.kind = kSBase; sb.cam = c; sb.sweep = true; sb.label = "base del recorrido de opciones"; s_p.steps.push_back(sb);
        for (size_t k = 0; k < secs.size(); k++) { if (s_p.sweepCam[k] != c) continue;
            for (int gi = 0; gi < (int)g_cfg.groups.size(); gi++) { const MenuGroup& g = g_cfg.groups[gi]; if (g.section != secs[k] || (s_p.tema >= 0 && !TemaHasGroup(s_p.tema, g))) continue;
                const bool hasT = g.tIdx >= 0 && g.tIdx < kParamCount && g.tComp >= 0 && g.tComp <= 3;
                const bool on = hasT && g_cfg.live[g.tIdx][g.tComp] >= 0.5f;
                const float onVal = g.tLast >= 0.5f ? g.tLast : 1.0f;
                if (hasT) { PcStep st; st.kind = kSCard; st.cam = c; st.cat = (int)k; st.gi = gi; st.sweep = true; st.idx = g.tIdx; st.comp = g.tComp; st.val = on ? 0.0f : onVal;
                    st.label = g.title + (on ? ": apagada" : ": prendida");
                    if (s_p.hang.count(HangKey(st.idx, st.comp, st.val))) s_p.hangSkipped++; else s_p.steps.push_back(st); }
                for (int si = 0; si < (int)g.sliders.size(); si++) { const MenuSlider& sl = g.sliders[si];
                    if (!sl.ext.empty()) { s_p.extSkipped++; continue; }
                    if (sl.idx < 0 || sl.idx >= kParamCount || sl.comp < 0 || sl.comp > 3 || IsViewParam(sl.idx, sl.comp) || (sl.idx >= 344 && sl.idx <= 346) || sl.idx == 375) continue;
                    const bool isT = hasT && sl.idx == g.tIdx && sl.comp == g.tComp;
                    for (float v : SweepVals(sl, g_cfg.live[sl.idx][sl.comp], isT)) {
                        PcStep so; so.kind = kSOpt; so.cam = c; so.cat = (int)k; so.gi = gi; so.si = si; so.sweep = true; so.idx = sl.idx; so.comp = sl.comp; so.val = v;
                        if (hasT && !on && !isT) { so.tIdx = g.tIdx; so.tComp = g.tComp; so.tv = onVal; }
                        so.label = g.title + " > " + sl.label + " = " + ValLabel(sl, v) + (so.tv >= 0.0f ? " (con la tarjeta prendida)" : "");
                        if (s_p.hang.count(HangKey(so.idx, so.comp, so.val))) s_p.hangSkipped++; else s_p.steps.push_back(so); } } } }
    }
    Prog("recorrido de todas las opciones: %d pasos (%d salteados porque colgaron el juego en una prueba anterior, %d opciones de cloth.ini sin probar)",
        (int)(s_p.steps.size() - s_p.sweepFirst), s_p.hangSkipped, s_p.extSkipped);
}
// ---------------------------------------------------------------- shaders del mod uno por uno (30/11 06:35, Agustin: "probar mas a fondo lo
// presente en el shader", "agregar vistas debug a los shaders"). En cada camara principal: cada shader del mod que se dibujo en los ultimos
// cuadros se APAGA (el juego usa el suyo: diferencia, costo de la placa y foto si cambia) y se PINTA DE MAGENTA (pes_insp_ps.hlsl, el del
// inspector: foto de donde dibuja y que parte de la pantalla ocupa). Los de la boca no se tocan (regla fija). Fotos en datos_para_claude\shaders.
std::atomic<uint64_t> g_shaderOff{0}, g_shaderHi{0};
static ID3D11PixelShader* s_hiPS = nullptr; static bool s_hiTried = false;
ID3D11PixelShader* PruebaHighlightPS() { return s_hiPS; }
static void HiEnsure() {
    if (s_hiTried || !g_dev.dev) return; s_hiTried = true;
    if (ID3DBlob* b = CompileNamedShader(L"pes_insp_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_hiPS); b->Release(); }
    Prog("shader para pintar de magenta: %s", s_hiPS ? "listo" : "NO compilo pes_insp_ps.hlsl (sin fotos de donde dibuja cada shader)");
}
// titulo del shader: la 2a linea del archivo vivo (shaders\<hash>-ps_replace.txt), sin el "// "
static std::string ShaderTitle(uint64_t h, char type) {
    static std::map<uint64_t, std::string> cache; auto it = cache.find(h); if (it != cache.end()) return it->second;
    wchar_t n[96]; swprintf(n, 96, L"shaders\\%016llx-%cs_replace.txt", (unsigned long long)h, type == 'v' ? L'v' : L'p');
    std::string t;
    if (FILE* f = _wfopen((g_cfg.baseDir + n).c_str(), L"rb")) { char ln[400];
        for (int k = 0; k < 4 && fgets(ln, sizeof ln, f); k++) { std::string l = ln; while (!l.empty() && (l.back() == '\r' || l.back() == '\n')) l.pop_back();
            if (l.rfind("// ----", 0) == 0 || l.size() < 4) continue; if (l.rfind("//", 0) == 0) { l = l.substr(2); while (!l.empty() && l[0] == ' ') l.erase(0, 1); } t = l; break; }
        fclose(f); }
    if (t.empty()) t = "(sin descripcion)";
    if (t.size() > 110) t = t.substr(0, 110);
    cache[h] = t; return t;
}
static bool MouthShader(const std::string& t) { std::string l = t; for (auto& ch : l) ch = (char)tolower((unsigned char)ch);
    for (const char* k : { "boca", "mouth", "diente", "lengua", "encia", "oral" }) if (l.find(k) != std::string::npos) return true; return false; }
static std::string ShKey(uint64_t h) { char b[40]; snprintf(b, sizeof b, "sh%016llx", (unsigned long long)h); return b; }
static void ShHangMark(const PcStep& sp) { if (FILE* f = _wfopen(HangFile().c_str(), L"wb")) { fprintf(f, "%s | %s\r\n", ShKey(sp.sh).c_str(), sp.label.c_str()); fclose(f); } }
// pasos de los shaders que se vieron en esta camara (se insertan despues del paso actual)
static std::vector<PcStep> ShaderSteps(int cam) {
    std::vector<PcStep> v; std::set<uint64_t> done; const int now = PresentNo();
    for (const ShaderEntry* e : AllShaders()) {
        if (!e || !e->repl || e->clothSim || (e->type != 'p' && e->type != 'v') || e->seen == 0 || now - e->seen > 90 || done.count(e->hash)) continue;
        done.insert(e->hash);
        const std::string t = ShaderTitle(e->hash, e->type);
        if (MouthShader(t)) { s_p.shMouthSkip++; continue; }
        if (s_p.hang.count(ShKey(e->hash))) { s_p.hangSkipped++; continue; }
        char hb[24]; snprintf(hb, sizeof hb, "%s %06llx", e->type == 'v' ? "VS" : "PS", (unsigned long long)(e->hash >> 40));
        PcStep a; a.kind = kSShOff; a.cam = cam; a.sh = e->hash; a.shType = e->type; a.label = std::string(hb) + " " + t; v.push_back(a);
        if (e->type == 'p') { PcStep h = a; h.kind = kSShHi; v.push_back(h); }
    }
    return v;
}
// ---------------------------------------------------------------- grabaciones del viento (30/11 06:35, Agustin: "grabar momentos especificos",
// "efectos del viento"). Al final, en cada camara cercana: 3 s con el viento normal, en calma (x510 = 5) y en tormenta (x510 = 3), con el reloj
// del juego en pausa (el pelo, la ropa, el pasto y la red siguen con el viento): fotos cada 15 cuadros (capturas\grabaciones\) y una linea
// por cuadro medido en grabaciones.csv (viento, rachas, lo que llega al pasto y a la ropa, y cuanto se mueve la imagen).
static const int kClipCams[] = { kCRed, kCCara, kCPelo, kCTorso, kCFrente, kCPies, kCPasto, kCJuego, kCLejos };
// (30/11 07:58, Agustin: "que pruebe el cesped realmente en camara lenta y camara normal, para probar el desgaste y todo el cesped") en
// las camaras del pasto, ademas: camara lenta (reloj 0.25, 5 s) y desgaste acelerado (w437 = 20 y x441 = 1 para que marque en la repeticion, 5 s)
struct ClipVar { const char* name; float wind, clock, secs; bool wear; };
static const ClipVar kCV[] = { { "viento normal", 0.0f, 1.0f, 3.0f, false }, { "calma total", 5.0f, 1.0f, 3.0f, false }, { "tormenta maxima", 3.0f, 1.0f, 3.0f, false },
                               { "camara lenta", 0.0f, 0.25f, 5.0f, false }, { "desgaste acelerado", 0.0f, 1.0f, 5.0f, true },
                               { "reproductor en pausa", 0.0f, 0.02f, 3.0f, false } };   // (30/11 07:59) "con el reproductor en pausa y normal por unos segundos"
constexpr int kCVN = (int)(sizeof kCV / sizeof kCV[0]);
// (30/11 07:58, Agustin: "experimentar con el sol libre para probar como afecta la luz a la piel y a todo") el sol libre con las sombras
// siguiendolo, en 4 lados x 3 alturas, en las camaras de cara, pelo, cuerpo, juego y pasto: una foto por posicion (capturas\sol_libre\)
static const float kSunAz[] = { 0.0f, 90.0f, 180.0f, 270.0f }, kSunEl[] = { 8.0f, 35.0f, 75.0f };
static const int kSunCams[] = { kCCara, kCPelo, kCFrente, kCJuego, kCPasto };
static void BuildSun() {
    s_p.sunBuilt = true; const size_t first = s_p.steps.size();
    // (15/12 q6o44g, Agustin: "una para probar las sombras de boca con respecto a la direccion del sol", "que aproveche de expresiones para
    // mostrar y al igual que las vistas nuevas con colores y textos legibles") tema boca_sol: con cada gesto del mod que abre la boca sostenido,
    // el sol en 4 lados x 3 alturas y, en cada posicion, la foto normal + la sombra del sol que llega (x615 = 10) + la luz difusa sin texturas
    // (x615 = 11); la leyenda y el % de pantalla de cada vista van a progreso.txt (debugvista.cpp)
    if (s_p.tema >= 0 && !strcmp(kTemas[s_p.tema].slug, "boca_sol")) {
        static const struct { int idx, comp; float v; const char* n; } kB[] = { { 347, 0, 1.0f, "boca abierta a fondo" }, { 356, 0, 1.5f, "grito" }, { 355, 1, 1.5f, "sonrisa" } };
        static const struct { int v; const char* n; } kL[] = { { 0, "foto normal" }, { -1, "sin el mod (todas las categorias apagadas)" }, { -2, "tarjetas de la boca apagadas" }, { 10, "sombra del sol que llega" }, { 11, "luz difusa sin texturas" } };   // (Agustin 08:18: "comparando con las vistas originales")
        static const float kEl[] = { 12.0f, 40.0f, 70.0f };
        BocaHold(false);
        for (int c : kSunCams) { if (!(s_p.camMask & (1u << c)) || !s_p.cam[c].ok) continue;
            PcStep sc; sc.kind = kSCam; sc.cam = c; sc.clip = true; sc.label = std::string(kCamName[c]) + " (boca: gestos y sol libre)"; s_p.steps.push_back(sc);
            int n = 0; for (auto& g : kB) for (float el : kEl) for (float az : kSunAz) for (auto& lv : kL) { PcStep r; r.kind = kSSun; r.cam = c; r.val = az; r.tv = el; r.si = n++;
                r.gIdx = g.idx; r.gComp = g.comp; r.gVal = g.v; r.lv = lv.v;
                char l[160]; snprintf(l, sizeof l, "boca %s | sol lado %.0f, altura %.0f | %s", g.n, az, el, lv.n); r.label = l; s_p.steps.push_back(r); } }
        Prog("boca: gestos con sol libre: %d pasos", (int)(s_p.steps.size() - first)); return;
    }
    for (int c : kSunCams) { if (!(s_p.camMask & (1u << c)) || !s_p.cam[c].ok) continue;
        PcStep sc; sc.kind = kSCam; sc.cam = c; sc.clip = true; sc.label = std::string(kCamName[c]) + " (sol libre)"; s_p.steps.push_back(sc);
        int n = 0; for (float el : kSunEl) for (float az : kSunAz) { PcStep r; r.kind = kSSun; r.cam = c; r.val = az; r.tv = el; r.si = n++;
            char l[64]; snprintf(l, sizeof l, "sol libre: lado %.0f, altura %.0f", az, el); r.label = l; s_p.steps.push_back(r); } }
    Prog("sol libre: %d pasos", (int)(s_p.steps.size() - first));
}
static bool GrassCam(int c) { return c == kCPasto || c == kCPies || c == kCJuego || c == kCLejos; }
static void BuildClips() {
    s_p.clipsBuilt = true; s_p.clipFirst = s_p.steps.size();
    for (int c : kClipCams) { if (!(s_p.camMask & (1u << c)) || !s_p.cam[c].ok) continue;
        for (int alt = 0; alt < (c == kCJuego ? 1 : 3); alt++) {   // (30/11 07:59) tres vistas por parte: la de siempre y giradas 40 grados a cada lado
            PcStep sc; sc.kind = kSCam; sc.cam = c; sc.clip = true; sc.alt = alt; sc.label = std::string(kCamName[c]) + (alt ? (alt == 1 ? " (vista girada a un lado)" : " (vista girada al otro lado)") : " (grabaciones)"); s_p.steps.push_back(sc);
            for (int v = 0; v < kCVN; v++) {
                const bool want = v == 0 || v == 5 || (alt == 0 && (v <= 2 || (GrassCam(c) && (v == 3 || v == 4))));
                if (!want) continue;
                PcStep r; r.kind = kSClip; r.cam = c; r.clip = true; r.alt = alt; r.idx = 510; r.comp = 0; r.val = kCV[v].wind; r.si = v; r.label = std::string("grabacion: ") + kCV[v].name; s_p.steps.push_back(r); } } }
    WriteFile(DataDir() + L"grabaciones.csv", "camara,variante,cuadro,segundos,viento_m_s,rumbo,racha,turbulencia,afuera,pasto_509x,ropa_509y,movimiento_imagen\r\n");
    Prog("grabaciones del viento: %d pasos", (int)(s_p.steps.size() - s_p.clipFirst));
}
static std::wstring SweepShotDir(int k) {
    wchar_t n[16]; swprintf(n, 16, L"%02d_", k);
    return s_p.dir + L"capturas\\opciones\\" + n + Slug(k >= 0 && k < (int)s_p.sweepSecs.size() ? s_p.sweepSecs[k] : std::string("x"), 24) + L"\\";
}
static void SkipCam(int cam) { while (s_p.si + 1 < s_p.steps.size() && s_p.steps[s_p.si + 1].cam == cam && s_p.steps[s_p.si + 1].kind != kSCam) s_p.si++; }

static bool s_reqQuick = false;   // pedida desde el panel para un solo jugador y sin recorrido
#include "pruebamov.inl"
static bool MovOn() { return s_mv.on; }
static float MovProgress() { const int n = (int)s_mv.seg.size(); return s_mv.part == 1 ? 0.05f * s_mv.i / kMovKeyN : s_mv.part == 3 && n ? 0.05f + 0.95f * (float)s_mv.i / (float)n : 0.05f; }
static const char* MovLabel() { return s_mv.part == 3 && s_mv.i < (int)s_mv.seg.size() ? s_mv.seg[s_mv.i].name.c_str() : s_mv.part == 1 && s_mv.i < kMovKeyN ? kMovKey[s_mv.i].n : "preparando"; }

// (23/12, Agustin: "no quiero hacer yo los cambios de modo y jugador deberias hacerlo vos") pedido del panel: se anota aca y arranca en el Present
static std::mutex s_reqMx; static bool s_reqOn = false; static int s_reqParts = 7; static std::string s_reqWho, s_reqState = "sin prueba"; static bool s_reqOnly = false;
void PruebaMovRequest(int parts, const std::string& who, bool only) { std::lock_guard<std::mutex> lk(s_reqMx); s_reqOn = true; s_reqParts = parts & 7 ? parts & 7 : 7; s_reqWho = who; s_reqOnly = only; s_reqState = "pedida"; }
std::string PruebaMovState() { std::lock_guard<std::mutex> lk(s_reqMx); return s_reqState; }
static void MovReqPresent() {
    static int n = 0; std::string who; int parts = 0; bool only = false, go = false;
    if (n++ % 10 != 0) return;
    { std::lock_guard<std::mutex> lk(s_reqMx); if (s_reqOn) { s_reqOn = false; go = true; who = s_reqWho; parts = s_reqParts; only = s_reqOnly; } }
    if (go && !PruebaRunning() && !MenuTestActive()) {
        g_movTour = (parts & 1) != 0; g_movTopic = (parts & 2) != 0; g_movCmp = (parts & 4) != 0; g_menuOpen = false; s_stopReq = false;
        s_reqQuick = only && !(parts & 1); MovStart(); s_reqQuick = false; s_mv.askWho = who; s_mv.askOnly = only && !who.empty(); Log("prueba en movimiento: pedida desde el panel (partes %d, jugador '%s'%s)", parts, who.c_str(), s_mv.askOnly ? ", solo ese" : ""); }
    std::string st = s_mv.on ? MovFmt("corriendo %d %% | ", (int)(MovProgress() * 100.0f)) + MovLabel() : "parada | " + s_p.status;
    std::lock_guard<std::mutex> lk(s_reqMx); if (!s_reqOn) s_reqState.swap(st);
}

void PruebaPresent(IDXGISwapChain* sc, ID3D11Texture2D* frame) {
    MovReqPresent();
    if (s_mv.on) { if (s_stopReq.exchange(false)) MovFinish(true); else MovPresent(sc, frame); return; }
    if (s_stopReq.exchange(false) && s_p.active) { PruebaStop(); s_p.status = "Prueba cortada desde el menu. Todo quedo como estaba; el informe parcial esta en diagnostico."; return; }
    if (!s_p.active) return;
    if (GetAsyncKeyState(VK_ESCAPE) & 0x8000) { PruebaStop(); s_p.status = "Prueba completa cortada con Esc. Todo quedo como estaba; el informe parcial esta en diagnostico."; return; }
    if (g_cfg.groups.size() != s_p.nGroups) { Finish(true); s_p.status = "Prueba completa cortada: se recargo la configuracion"; return; }
    if (s_p.wait > 0) { s_p.wait--; return; }
    if (!s_sub.home && s_p.gameCam) {   // (08/12) camara del juego: no hay pose que tomar ni pausa del modo foto
        s_sub.home = true; SubjectRefresh();
        Prog("camara normal del juego (sin camara libre); cara %s, pelota %s", s_sub.face ? "si" : "no", s_sub.ball ? "si" : "no");
        s_p.wait = 10; return;
    }
    if (!s_sub.home) {   // primera vez: la camara libre ya tomo la pose del juego
        float hp[3], hy = 0, hpt = 0;
        if (!FreeCamActive() || !FreeCamGetPose(hp, &hy, &hpt)) { s_p.wait = 5;   // el juego todavia no pidio una camara con la camara libre prendida
            if (Now() - s_p.startT > 8.0) { Finish(true); s_p.status = "Prueba completa: la camara libre no arranco (apretalo con el partido, la repeticion o el jugador del editor en pantalla)"; } return; }
        memcpy(s_sub.hp, hp, 12); s_sub.hyaw = hy; s_sub.hpitch = hpt; s_sub.home = true;
        SubjectRefresh(); FreeCamPhotoPause(true);
        Prog("camara del juego (%.2f, %.2f, %.2f) giro %.0f; cara %s, pelota %s", s_sub.hp[0], s_sub.hp[1], s_sub.hp[2], s_sub.hyaw * 57.2958f, s_sub.face ? "si" : "no", s_sub.ball ? "si" : "no");
        s_p.wait = 10; return;
    }
    // (03/12) al primer cuadro de la repeticion puede no haber todavia ninguna cara de la cancha: se espera hasta ~5 s a un jugador del partido
    if (s_p.tema < 0 && !s_sub.face && s_p.faceTries < 20) { s_p.faceTries++; SubjectRefresh(); s_p.wait = 15;
        if (s_sub.face) Prog("jugador de la cancha encontrado en (%.2f, %.2f, %.2f)", s_sub.c[0], s_sub.c[1], s_sub.c[2]);
        else if (s_p.faceTries == 20) Prog("ningun jugador de la cancha a la vista: las camaras de la cara y el cuerpo se saltan");
        return; }
    if (s_p.si >= s_p.steps.size()) {
        if (s_p.all && !s_p.sweepBuilt) { BuildSweep(); s_p.wait = 4; if (s_p.si < s_p.steps.size()) return; }
        if (!s_p.sunBuilt) { BuildSun(); s_p.wait = 4; if (s_p.si < s_p.steps.size()) return; }
        if (!s_p.clipsBuilt) { BuildClips(); s_p.wait = 4; if (s_p.si < s_p.steps.size()) return; }
        Finish(false); return; }
    PcStep& sp = s_p.steps[s_p.si];
    PcCamRes& cr = s_p.cam[sp.cam];
    char b[400];
    switch (s_p.phase) {
    case 0: {   // aplicar
        if (!s_p.gameCam) {   // (22/12 tc7k1c) los movimientos salen de su propia camara; al terminar vuelve la del juego
            const int want = (sp.kind == kSMove && !sp.vc) ? (sp.bCam >= 0 ? sp.bCam : (int)kCJuego) : -1;
            if (sp.kind == kSCam) s_p.mvCam = -1;
            else if (want >= 0 ? want != s_p.mvCam : s_p.mvCam > (int)kCJuego) {
                SubjectRefresh(); const char* why = ""; const int go = want >= 0 ? want : (int)kCJuego; const char* w2 = "";
                const bool ok = CamApply(go, &why); if (!ok) CamApply(kCJuego, &w2);
                s_p.mvCam = go; s_p.mvFar = !ok; s_p.mvLens = (ok && go != kCJuego) ? s_lens : -1.0f; memcpy(s_p.mvBase, s_camSet, 20); memcpy(s_p.mvTgt, s_camTgt, 12);
                if (ok) Prog("CAMBIO DE CAMARA: %s, en (%.2f, %.2f, %.2f) giro %.0f", kCamName[go], s_camSet[0], s_camSet[1], s_camSet[2], s_camSet[3] * 57.2958f);
                else Prog("CAMBIO DE CAMARA: %s no se puede (%s); sigue desde la del juego", kCamName[go], why);
                s_p.wait = 40; return; } }
        if (sp.clip) snprintf(b, sizeof b, "Prueba completa - grabaciones del viento %d/%d - %s: %s (Esc corta)", (int)(s_p.si - s_p.clipFirst) + 1, (int)(s_p.steps.size() - s_p.clipFirst), kCamName[sp.cam], sp.label.c_str());
        else if (sp.sweep) snprintf(b, sizeof b, "Prueba completa - recorrido de todas las opciones %d/%d - %s (Esc corta)", (int)(s_p.si - s_p.sweepFirst) + 1, (int)(s_p.steps.size() - s_p.sweepFirst), sp.label.c_str());
        else snprintf(b, sizeof b, "Prueba completa %d/%d - %s: %s (Esc corta)", (int)s_p.si + 1, (int)s_p.steps.size(), kCamName[sp.cam], sp.label.c_str());
        { const size_t p0 = sp.clip ? s_p.clipFirst : sp.sweep ? s_p.sweepFirst : 0;   // (22/12 tc7k1c) cuanto falta de esta parte, por lo que tardaron los pasos hechos
          if (s_p.partT <= 0 || s_p.partSi != p0) { s_p.partT = Now(); s_p.partSi = p0; }
          if (s_p.si > p0 + 5) { const double m = (Now() - s_p.partT) / (double)(s_p.si - p0) * (double)(s_p.steps.size() - s_p.si) / 60.0; const size_t l = strlen(b); snprintf(b + l, sizeof b - l, " - faltan unos %.0f min de esta parte", std::max(1.0, m)); } }
        s_p.status = b;
        Prog("paso %d: %s | %s%s", (int)s_p.si, kCamName[sp.cam], sp.label.c_str(), sp.idx >= 0 ? (" (" + std::string(1, "xyzw"[sp.comp & 3]) + std::to_string(sp.idx) + " = " + std::to_string(sp.val) + ")").c_str() : "");
        int settle = 12;
        // (30/11 07:5x, pruebas de Agustin: con el reloj casi parado la escena igual se corre; en 20 min de recorrido la foto base quedaba
        // ~0.006 lejos de todo y se comia los cambios chicos -> 1456 opciones "no hacen nada") foto de referencia justo antes de cada cambio
        s_p.pre.clear();
        if ((sp.sweep && (sp.kind == kSCard || sp.kind == kSOpt)) || sp.kind == kSShOff || sp.kind == kSSun) MenuTestGrab(sc, s_p.pre);
        switch (sp.kind) {
        case kSCam: {
            if (s_p.gameCam) { SubjectRefresh(); if (!sp.sweep && !sp.clip) { cr.ok = true; cr.why = ""; } Prog("  camara normal del juego (no se mueve)"); settle = 10; break; }
            SubjectRefresh();   // (03/12) siempre: la repeticion puede haber avanzado (grabaciones); el jugador fijado es el mismo
            if (sp.cam == kCJuego || !s_sub.face) { FreeCamSetPose(s_sub.hp, s_sub.hyaw, s_sub.hpitch); }
            const char* why = ""; s_alt = sp.alt; const bool ok = CamApply(sp.cam, &why); s_alt = 0;
            if (!sp.sweep && !sp.clip) { cr.ok = ok; cr.why = why; }   // la del recorrido no pisa el resultado de la camara
            if (!ok) { Prog("  camara saltada: %s", why); SkipCam(sp.cam); s_p.si++; return; }
            if (s_gGuess > 0.0f && (sp.cam == kCLejos || sp.cam == kCPasto)) Prog("  sin pelota ni cara: apunta al piso a %.1f m adelante de la camara del juego", s_gGuess);
            { const float* cp = s_camSet; const float cy = s_camSet[3], cpt = s_camSet[4];   // (03/12) para ver en el informe a quien y desde donde
              Prog("  camara en (%.2f, %.2f, %.2f) giro %.0f / %.0f%s | jugador %s (%.2f, %.2f, %.2f) | pelota %s (%.2f, %.2f, %.2f)", cp[0], cp[1], cp[2], cy * 57.2958f, cpt * 57.2958f,
                  sp.cam == kCJuego ? " (lente del juego)" : (" (lente de la prueba " + std::to_string(s_lens).substr(0, 5) + " rad, cerca 0.10 m)").c_str(), s_sub.face ? "si" : "no", s_sub.c[0], s_sub.c[1], s_sub.c[2], s_sub.ball ? "si" : "no", s_sub.b[0], s_sub.b[1], s_sub.b[2]); }
            settle = 45; break; }
        case kSBase: case kSState: break;
        case kSProf: s_p.profRuns0 = GpuShaderProfRuns(); GpuShaderProfKick(); s_p.profT0 = Now(); s_p.phase = 6; return;
        case kSCatOff: CatOff(s_p.touched, s_p.cats[sp.cat]); settle = 24; break;
        case kSCatSolo: for (int k = 0; k < (int)s_p.cats.size(); k++) if (k != sp.cat) CatOff(s_p.touched, s_p.cats[k]); settle = 30;
            // (22/12 tc7k1c) "sin el mod" de verdad: por tema no hay categorias que apagar (la prueba de las 19:51 lo midio con todo prendido) y las sombras con rayos seguian
            if (sp.cat < 0) { for (auto& ct : BuildCats()) CatOff(s_p.touched, ct); SetVal(s_p.touched, 800, 0, 0.0f); SetVal(s_p.touched, 808, 0, 0.0f); SetVal(s_p.touched, 802, 0, 0.0f);
                if (!s_p.bypassSet) { s_p.bypassSaved = g_cfg.bypass; s_p.bypassSet = true; } g_cfg.bypass = true; settle = 60; }
            break;
        case kSView: case kSSlider: SetVal(s_p.touched, sp.idx, sp.comp, sp.val);
            // (14/12 tc7k1c) los gestos de "Debug: expresiones" esperan su transicion (secs); las vistas con leyenda esperan a que
            // debugvista.cpp cuente que parte de la pantalla ocupa cada color (lee el cuadro cada 10)
            settle = sp.secs > 0.0f ? (int)(sp.secs * 60.0f) : ((sp.idx == 12 || sp.idx == 615 || sp.idx == 641) ? 30 : 12); break;
        case kSShList: { HiEnsure(); const int cam = sp.cam; std::vector<PcStep> add = ShaderSteps(cam);
            Prog("  shaders del mod en pantalla en %s: %d pasos (%d de la boca sin tocar)", kCamName[cam], (int)add.size(), s_p.shMouthSkip);
            s_p.steps.insert(s_p.steps.begin() + (s_p.si + 1), add.begin(), add.end()); s_p.si++; return; }   // (sp ya no vale despues del insert)
        case kSShOff: ShHangMark(sp); g_shaderOff = sp.sh; GpuMeterTotals(s_p.g0, s_p.g0N, s_p.z0); settle = 8; break;
        case kSShHi: if (!s_hiPS) { s_p.si++; return; } g_shaderHi = sp.sh; settle = 4; break;
        case kSClip: { const ClipVar& cv = kCV[std::clamp(sp.si, 0, kCVN - 1)]; SetVal(s_p.touched, 510, 0, cv.wind); settle = 75;
            if (cv.wear) { SetVal(s_p.touched, 437, 3, 20.0f); SetVal(s_p.touched, 441, 0, 1.0f); settle = 20; }
            FreeCamClockOverride(cv.clock);
            FreeCamPhotoPause(cv.clock < 0.03f); break; }   // (30/11 16:0x, prueba de verano: "normal" y "pausa" daban lo mismo) en la repeticion la pausa del modo foto manda antes que el reloj: se saca mientras graba
        case kSSun:
            if (sp.lv == -1) for (auto& ct : s_p.cats) CatOff(s_p.touched, ct);   // (15/12 q6o44g) lo mas cerca del juego original; el sol libre y el gesto se ponen despues
            if (sp.lv == -2 && !s_p.cats.empty()) CatOff(s_p.touched, s_p.cats.back());
            SetVal(s_p.touched, 101, 0, 1.0f); SetVal(s_p.touched, 450, 0, 1.0f); SetVal(s_p.touched, 450, 1, 0.0f); SetVal(s_p.touched, 450, 3, 0.0f);
            SetVal(s_p.touched, 455, 1, 0.0f); SetVal(s_p.touched, 455, 2, 0.0f); SetVal(s_p.touched, 101, 1, sp.val); SetVal(s_p.touched, 101, 2, sp.tv); settle = 30;
            if (sp.gIdx >= 0) { SetVal(s_p.touched, sp.gIdx, sp.gComp, sp.gVal); settle = 80; }   // (15/12 q6o44g) el gesto tarda ~1.2 s en llegar (w395)
            if (sp.lv > 0) SetVal(s_p.touched, 615, 0, (float)sp.lv);
            break;   // (30/11 07:5x: las 2 pruebas de Agustin grabaron con el reloj a 0.02: pelo, ropa, pasto y red casi quietos en las 3 variantes) reloj normal mientras graba   // el viento de prueba tarda en llegar
        case kSCard: HangMark(sp); SetVal(s_p.touched, sp.idx, sp.comp, sp.val); settle = 24; break;
        case kSMove: s_p.mvStart = Now(); s_p.mvFrames = 0; s_p.mvNoBrow = 0; s_p.mvNoMeas = 0; s_p.mvBlink = 0; s_p.mvLastOn = -1; s_p.mvShot = false;
            s_p.mvShotA = false; s_p.mvLastT = 0; s_p.mvDt = 0; s_p.mvDtSum = 0; s_p.mvDtMax = 0; s_p.mvDtN = 0; s_p.mvJerk = 0; GpuMeterTotals(s_p.mvG0, s_p.mvG0N, s_p.mvZ0); for (int k = 0; k < kDcN; k++) s_p.mvC0[k] = g_dbgCnt[k].load(); g_dbgTexReq.store(3); g_dbgInvReq.store(1);
            s_p.mvSeqT = 0; s_p.mvSeqN = 0; s_p.mvMoSum = 0; s_p.mvMoMax = 0; s_p.mvMoN = 0; s_p.recPrev.clear(); s_p.mvSeqDir.clear();
            if (sp.hIdx >= 0) SetVal(s_p.touched, sp.hIdx, sp.hComp, sp.hVal);   // (20/12) gesto u opcion sostenida durante el movimiento
            if (sp.gIdx >= 0) SetVal(s_p.touched, sp.gIdx, sp.gComp, sp.gVal);   // (20/12) vista de depuracion prendida durante el movimiento (se apaga al volver atras)
            s_p.mvFov0 = s_p.mvLens > 0.0f ? s_p.mvLens : FovNow(); s_p.phase = 9; return;   // la camara ya esta en su base (arriba)
        case kSOpt: HangMark(sp); if (sp.tv >= 0.0f) SetVal(s_p.touched, sp.tIdx, sp.tComp, sp.tv); SetVal(s_p.touched, sp.idx, sp.comp, sp.val); settle = 10;
            GpuMeterTotals(s_p.g0, s_p.g0N, s_p.z0); break;   // (30/11) ms de la placa mientras se asienta la opcion (sin medicion larga)
        }
        s_p.phase = 1; s_p.wait = settle; return; }
    case 1:   // medir
        if (sp.kind == kSCam) { s_p.si++; s_p.phase = 0; return; }   // la camara ya se asento
        if (sp.kind == kSState) { CreateDirectoryW(CamDir(sp.cam).c_str(), nullptr); WriteFile(CamDir(sp.cam) + L"sistemas.txt", SystemsText(sp.cam)); s_p.si++; s_p.phase = 0; return; }
        if (sp.kind == kSClip) {   // empieza a grabar
            s_p.recN = 0; s_p.recFrame = 0; s_p.recSum = 0; s_p.recMax = 0; s_p.recPrev.clear(); s_p.recEnd = Now() + kCV[std::clamp(sp.si, 0, kCVN - 1)].secs;
            s_p.recFirst.clear(); MenuTestGrab(sc, s_p.recFirst);
            wchar_t n[64]; swprintf(n, 64, L"%02d_%hs_vista%d_%d\\", sp.cam, kCamSlug[sp.cam], sp.alt, sp.si);
            s_p.recDir = s_p.dir + L"capturas\\grabaciones\\" + n; CreateDirectoryW((s_p.dir + L"capturas\\grabaciones").c_str(), nullptr); CreateDirectoryW(s_p.recDir.c_str(), nullptr);
            s_p.phase = 8; return; }
        if (StepMeasured(sp)) { MeasBegin(); s_p.measEnd = Now() + (sp.kind == kSBase ? 3.0 : sp.kind == kSCard ? 2.0 : 2.0); s_p.phase = 2; return; }
        s_p.phase = 3; return;
    case 2: if (Now() < s_p.measEnd) return;
        s_p.phase = 3; return;
    case 3: {   // foto (+ medicion)
        PcShot sh; sh.cam = sp.cam; sh.kind = sp.kind; sh.cat = sp.cat; sh.label = sp.label; sh.sweep = sp.sweep; sh.gi = sp.gi; sh.si = sp.si; sh.val = sp.val; sh.tv = sp.tv;
        if (StepMeasured(sp)) { MeasEnd(sh.pr, sh.gpuMs, sh.zone); sh.measured = true; }
        std::vector<float> cap; MenuTestGrab(sc, cap);
        { double sum = 0; int n = 0; for (float v : cap) { if (!std::isfinite(v)) { sh.nonFinite++; continue; } sum += v; n++; } sh.lum = n ? (float)(sum / n) : 0.0f; }
        if (sp.kind == kSOpt || sp.kind == kSShOff) { double g = 0, z[kGpuZoneN] = {}; int gn = 0; GpuMeterTotals(g, gn, z); if (gn > s_p.g0N) sh.gpuMs = (g - s_p.g0) / (gn - s_p.g0N); }
        sh.sh = sp.sh; sh.shType = sp.shType; sh.gpuBase = cr.gpuMs;
        if (sp.kind == kSShHi && cap.size() == cr.base.size() && !cap.empty()) { int nc = 0; for (size_t q = 0; q < cap.size(); q++) if (fabsf(cap[q] - cr.base[q]) > 0.08f) nc++; sh.cover = (float)nc / (float)cap.size(); }
        bool photo = true;
        if (sp.kind != kSBase) {
            if (sp.sweep) {   // contra la base del recorrido; las opciones de una tarjeta que estaba apagada, contra la foto con la tarjeta prendida
                const bool useCard = sp.kind == kSOpt && sp.tv >= 0.0f && s_p.cardRefGi == sp.gi && !s_p.cardRef.empty();
                const bool usePre = !useCard && s_p.pre.size() == cap.size() && !cap.empty();
                sh.diff = MenuTestDiff(useCard ? s_p.cardRef : usePre ? s_p.pre : cr.sbase, cap);
                if (sp.kind == kSCard) { if (sp.val >= 0.5f) { s_p.cardRef = cap; s_p.cardRefGi = sp.gi; } else { s_p.cardRef.clear(); s_p.cardRefGi = -1; } }
                if (sp.kind == kSOpt) photo = sh.diff > std::max(0.0025f, cr.snoise * 3.0f);   // de las opciones, solo las que cambian algo
            } else sh.diff = MenuTestDiff(((sp.kind == kSShOff || sp.kind == kSSun) && s_p.pre.size() == cap.size() && !cap.empty()) ? s_p.pre : cr.base, cap);
            if (sp.kind == kSShOff) photo = sh.diff > Thr(cr);
            if (sp.kind == kSShHi) photo = sh.cover > 0.0005f;
        }
        wchar_t nm[120]; std::wstring dir = ShotDir(sp.cam);
        if (sp.sweep && (sp.kind == kSCard || sp.kind == kSOpt)) { dir = SweepShotDir(sp.cat); swprintf(nm, 120, L"%04d_%ls.jpg", (int)(s_p.si - s_p.sweepFirst), Slug(sp.label, 60).c_str()); }
        else if (sp.kind == kSShOff || sp.kind == kSShHi) { dir = DataDir() + L"shaders\\" + CamSub(sp.cam); CreateDirectoryW((DataDir() + L"shaders").c_str(), nullptr);
            swprintf(nm, 120, L"%016llx_%ls.jpg", (unsigned long long)sp.sh, sp.kind == kSShOff ? L"apagado" : L"donde_dibuja"); }
        else if (sp.kind == kSSun) { dir = s_p.dir + L"capturas\\sol_libre\\" + CamSub(sp.cam); CreateDirectoryW((s_p.dir + L"capturas\\sol_libre").c_str(), nullptr);
            if (sp.gIdx >= 0) swprintf(nm, 120, L"%03d_%ls.jpg", sp.si, Slug(sp.label, 90).c_str());
            else swprintf(nm, 120, L"lado%03.0f_altura%02.0f.jpg", sp.val, sp.tv); }
        else if (sp.kind == kSView) swprintf(nm, 120, L"%03d_vista_%ls_%g.jpg", (int)s_p.si, Slug(sp.label, 44).c_str(), sp.val);
        else swprintf(nm, 120, L"%03d_%ls.jpg", (int)s_p.si, Slug(sp.label, 40).c_str());
        if (photo && sp.kind != kSBase && s_p.maxShots > 0 && s_p.nPhotos >= s_p.maxShots && sp.kind != kSShOff && sp.kind != kSShHi && sp.kind != kSSun) { photo = false; s_p.capped++; }   // el sol libre (12 fotos) no entra en el tope   // (08/12 xkjcco) tope de fotos de la seccion Debug
        if (photo) { EnsureComInit();
            if (frame) { CreateDirectoryW((s_p.dir + L"capturas\\opciones").c_str(), nullptr); CreateDirectoryW(dir.c_str(), nullptr); AsyncShot(frame, dir + nm); }
            sh.file = W2A(nm); if (sp.kind != kSShOff && sp.kind != kSShHi) s_p.nPhotos++; }
        ProbeRow(sp.label, sh.file, sh.diff, sh.lum);
        if ((sp.kind == kSView && (sp.idx == 12 || sp.idx == 615 || sp.idx == 641)) || (sp.kind == kSSun && sp.lv > 0)) { const std::string lg = DebugVistaText(); if (!lg.empty()) Prog("  leyenda y parte de la pantalla: %s", lg.c_str()); }   // (14/12 tc7k1c)
        if (sp.kind == kSBase) {
            if (s_p.grabA.empty()) {
                if (sp.sweep) { cr.sbase = cap; cr.spr = sh.pr; cr.sgpuMs = sh.gpuMs; cr.sok = true; }
                else { cr.base = cap; cr.pr = sh.pr; cr.gpuMs = sh.gpuMs; memcpy(cr.zone, sh.zone, sizeof cr.zone); }
                s_p.grabA = cap; s_p.wait = 15; s_p.phase = 7; s_p.shots.push_back(sh); CsvRow(sh); return; }
        }
        s_p.shots.push_back(sh); CsvRow(sh);
        {   std::string line = sh.file + " | " + sh.label; char d[64]; snprintf(d, sizeof d, " | diferencia con la base %.4f", sh.diff); line += d;
            if (sh.measured) line += "\r\n      " + PerfLine(sh.pr, sh.gpuMs, sh.zone);
            s_p.camShots[sp.cam].push_back(line); }
        s_p.phase = 4; return; }
    case 4:   // volver atras
        Undo(s_p.touched); BypassBack(); g_shaderOff = 0; g_shaderHi = 0; s_p.si++; s_p.phase = 0;
        if (sp.kind == kSClip) { FreeCamClockOverride(-1.0f); FreeCamPhotoPause(!s_p.gameCam); s_p.wait = 45; return; }   // vuelve el viento de antes (y el reloj en pausa)
        if (sp.kind == kSShOff || sp.kind == kSShHi) { s_p.wait = 3; return; }
        s_p.wait = (sp.kind == kSCatSolo || sp.kind == kSCatOff || sp.kind == kSCard) ? 12 : sp.kind == kSOpt ? 3 : 4; return;
    case 8: {   // grabando (clip del viento)
        if (Now() >= s_p.recEnd) {
            PcShot sh; sh.cam = sp.cam; sh.kind = kSClip; sh.label = sp.label; sh.si = sp.si; sh.val = sp.val; sh.alt = sp.alt;
            sh.motion = s_p.recN ? (float)(s_p.recSum / s_p.recN) : 0.0f; sh.motionMax = (float)s_p.recMax; sh.file = W2A(s_p.recDir.substr(s_p.dir.size()));
            { std::vector<float> last; MenuTestGrab(sc, last); if (last.size() == s_p.recFirst.size() && !last.empty()) sh.cover = MenuTestDiff(s_p.recFirst, last); }   // cambio total del primer al ultimo cuadro (desgaste que queda)
            s_p.shots.push_back(sh); CsvRow(sh);
            Prog("  %s: movimiento medio %.5f (maximo %.5f, %d cuadros)", sp.label.c_str(), sh.motion, sh.motionMax, s_p.recN);
            s_p.phase = 4; return; }
        s_p.recFrame++;
        if (frame && s_p.recFrame % 15 == 1) { EnsureComInit(); wchar_t n[32]; swprintf(n, 32, L"%03d.jpg", s_p.recFrame); AsyncShot(frame, s_p.recDir + n); }
        if (s_p.recFrame % 2 == 0) { std::vector<float> cap; MenuTestGrab(sc, cap);
            if (!s_p.recPrev.empty() && cap.size() == s_p.recPrev.size()) { const float m = MenuTestDiff(s_p.recPrev, cap); s_p.recSum += m; s_p.recMax = std::max(s_p.recMax, (double)m); s_p.recN++;
                const WindNow& w = g_windNow; char l[400];
                snprintf(l, sizeof l, "%s,%s,%d,%.3f,%.2f,%.0f,%.2f,%.2f,%.2f,%.3f,%.3f,%.5f\r\n", kCamSlug[sp.cam], (std::string(kCV[std::clamp(sp.si, 0, kCVN - 1)].name) + (sp.alt ? (sp.alt == 1 ? " vista 1" : " vista 2") : "")).c_str(), s_p.recFrame, kCV[std::clamp(sp.si, 0, kCVN - 1)].secs - (s_p.recEnd - Now()),
                    w.speed, w.dirDeg, w.gust, w.turb, w.outside, g_cfg.live[509][0], g_cfg.live[509][1], m);
                AppendFile(DataDir() + L"grabaciones.csv", l); }
            s_p.recPrev.swap(cap); }
        return; }
    case 9: {   // (08/12 xkjcco) camara en movimiento (seccion Debug): va, se queda y vuelve; la sonda anota cada cuadro
        const double t = Now() - s_p.mvStart, dur = std::max(1.0f, sp.secs);
        float u = (float)(t < 0.45 * dur ? t / (0.45 * dur) : t < 0.65 * dur ? 1.0 : std::max(0.0, 1.0 - (t - 0.65 * dur) / (0.35 * dur)));
        if (sp.inj) {   // (20/12) teclas / analogicos apretados casi todo el paso (entrada y salida suaves en los ejes); la foto a los 3/4
            const float k = (float)std::clamp(std::min(t / 0.4, (0.9 * dur - t) / 0.4), 0.0, 1.0);
            if (t < 0.9 * dur) KeyInjectSet(sp.in[0] * k, sp.in[1] * k, sp.in[2] * k, sp.in[3] * k, sp.dirs, (sp.btn && t > 0.3 && t < 0.55) ? sp.btn : 0); else KeyInjectOff();
            u = t >= 0.75 * dur ? 1.0f : 0.0f; }
        if (sp.vc) {   // (20/12 b) camara del mouse del visor del Editar: giro lineal a lo largo del paso, zona y distancia fijas (el suavizado del visor la lleva)
            const float yaw = sp.vcYaw0 + sp.vcSpan * (float)std::clamp(t / dur, 0.0, 1.0); s_vcNow[0] = yaw; s_vcNow[1] = sp.vcPitch; s_vcNow[2] = sp.vcZoom;
            MenuViewCamTest(true, yaw * 0.0174533f, sp.vcPitch * 0.0174533f, sp.vcZoom, sp.vcZone); }
        if (!s_p.gameCam && !sp.vc) { const float* b0 = s_p.mvBase; const float e = u * u * (3.0f - 2.0f * u);   // sale y llega sin golpe
            const float yaw0 = b0[3], f[3] = { sinf(yaw0) * cosf(b0[4]), sinf(b0[4]), cosf(yaw0) * cosf(b0[4]) }; const float orb = s_p.mvFar ? 0.0f : sp.orb;   // sin jugador a la vista: desde la camara del juego un giro grande la sacaria del estadio
            float p[3], yaw = yaw0 + (sp.tv + (s_p.mvFar ? std::clamp(sp.orb * 0.2f, -15.0f, 15.0f) : 0.0f)) * e * 0.0174533f, pitch = b0[4];
            for (int k = 0; k < 3; k++) p[k] = b0[k] + f[k] * sp.val * e;
            if (sp.pan != 0.0f) { const float w = sp.pan * (float)sin(6.2831853 * std::clamp(t / dur, 0.0, 1.0)); p[0] += cosf(yaw0) * w; p[2] -= sinf(yaw0) * w; }   // a un lado, al otro y al medio
            if (orb != 0.0f) { const float a = orb * e * 0.0174533f, cs = cosf(a), sn = sinf(a), dx = p[0] - s_p.mvTgt[0], dz = p[2] - s_p.mvTgt[2];
                p[0] = s_p.mvTgt[0] + dx * cs - dz * sn; p[2] = s_p.mvTgt[2] + dx * sn + dz * cs; yaw -= a; }
            if (sp.rise != 0.0f) { const float dx = s_p.mvTgt[0] - p[0], dz = s_p.mvTgt[2] - p[2], h = std::max(0.3f, sqrtf(dx * dx + dz * dz)), y1 = p[1] + sp.rise * e;
                pitch += atan2f(s_p.mvTgt[1] - y1, h) - atan2f(s_p.mvTgt[1] - p[1], h); p[1] = y1; }   // sigue mirando lo mismo
            p[1] = std::max(b0[1] < 0.3f ? b0[1] : 0.3f, p[1]);
            SetPoseLog(p, yaw, pitch);
            if (sp.fov > 1.0f) FreeCamTestLens(s_p.mvFov0 / (1.0f + (sp.fov - 1.0f) * e), s_p.mvLens > 0.0f ? kTestNear : -1.0f); }
        s_p.mvFrames++;
        { const double nw = Now(); if (s_p.mvLastT > 0) { s_p.mvDt = (nw - s_p.mvLastT) * 1000.0; if (s_p.mvDtN > 10 && s_p.mvDt > 2.0 * s_p.mvDtSum / s_p.mvDtN) s_p.mvJerk++;
            s_p.mvDtSum += s_p.mvDt; s_p.mvDtN++; s_p.mvDtMax = std::max(s_p.mvDtMax, s_p.mvDt); } s_p.mvLastT = nw; }
        const bool deep = s_p.probe == kPrSss || s_p.probe == kPrLuz || s_p.probe == kPrTodo || s_p.probe == kPrPier;
        int on = 0, cand = 0, draws = 0; bool meas = true; std::string photo;
        if (deep && sp.gIdx >= 0 && !s_p.mvShotA && t > (sp.inj ? 0.35 : 0.22) * dur) {   // (20/12) con una vista prendida: una foto mas, en pleno giro
            s_p.mvShotA = true; wchar_t nm[120]; swprintf(nm, 120, L"%03d_debug_%ls_a.jpg", (int)s_p.si, Slug(sp.label, 50).c_str());
            if (frame) { EnsureComInit(); CreateDirectoryW(ShotDir(sp.cam).c_str(), nullptr); AsyncShot(frame, ShotDir(sp.cam) + nm); s_p.nPhotos++; photo = W2A(nm);
                CreateDirectoryW(CamDir(sp.cam).c_str(), nullptr); WriteFile(CamDir(sp.cam) + nm + L".txt", DeepText(sp, photo, 0.35f));
                CreateDirectoryW((s_p.dir + L"capturas\\con_datos").c_str(), nullptr); s_hudShot = s_p.dir + L"capturas\\con_datos\\" + nm; } }
        if (!s_p.mvShot && u >= 1.0f && t > (sp.inj ? 0.74 : 0.5) * dur) {   // una foto en el punto mas lejos del recorrido
            s_p.mvShot = true; wchar_t nm[120]; swprintf(nm, 120, L"%03d_debug_%ls.jpg", (int)s_p.si, Slug(sp.label, 50).c_str());
            if (frame) { EnsureComInit(); CreateDirectoryW(ShotDir(sp.cam).c_str(), nullptr); AsyncShot(frame, ShotDir(sp.cam) + nm); s_p.nPhotos++; photo = W2A(nm);
                if (deep) { CreateDirectoryW(CamDir(sp.cam).c_str(), nullptr); WriteFile(CamDir(sp.cam) + nm + L".txt", DeepText(sp, photo, 0.75f));
                    CreateDirectoryW((s_p.dir + L"capturas\\con_datos").c_str(), nullptr); s_hudShot = s_p.dir + L"capturas\\con_datos\\" + nm; } } }
        // (20/12, Agustin: "grabar secuencias cortas") en los movimientos sin vista de depuracion: un cuadro cada 0.5 s a capturas/secuencias/NNN_paso
        if (deep && sp.gIdx < 0 && frame && t >= s_p.mvSeqT && s_p.mvSeqN < 24) { s_p.mvSeqT = t + 0.5;
            if (s_p.mvSeqDir.empty()) { wchar_t dn[100]; swprintf(dn, 100, L"%03d_%ls\\", (int)s_p.si, Slug(sp.label, 40).c_str()); s_p.mvSeqDir = s_p.dir + L"capturas\\secuencias\\" + dn;
                CreateDirectoryW((s_p.dir + L"capturas\\secuencias").c_str(), nullptr); CreateDirectoryW(s_p.mvSeqDir.c_str(), nullptr); }
            EnsureComInit(); wchar_t fn[32]; swprintf(fn, 32, L"%02d_%04dms.jpg", s_p.mvSeqN++, (int)(t * 1000.0)); AsyncShot(frame, s_p.mvSeqDir + fn); }
        if (s_p.probe == kPrCejas || !photo.empty() || s_p.mvFrames % 5 == 1) {
            char l[96]; snprintf(l, sizeof l, "%s (%.0f %%)", sp.label.c_str(), u * 100.0f);
            float mo = -1.0f, lum = 0.0f;
            if (deep) { std::vector<float> cap; MenuTestGrab(sc, cap);   // cuanto cambio la imagen desde la lectura anterior (5 cuadros): con la camara quieta, un salto = algo vibra o parpadea
                if (!cap.empty()) { double sum = 0; int n = 0; for (float v : cap) if (std::isfinite(v)) { sum += v; n++; } lum = n ? (float)(sum / n) : 0.0f;
                    if (cap.size() == s_p.recPrev.size()) { mo = MenuTestDiff(s_p.recPrev, cap); s_p.mvMoSum += mo; s_p.mvMoMax = std::max(s_p.mvMoMax, (double)mo); s_p.mvMoN++; }
                    s_p.recPrev.swap(cap); } }
            ProbeRow(l, photo, mo, lum, &on, &cand, &draws, &meas);
            if (s_p.probe == kPrCejas) { if (!meas) s_p.mvNoMeas++; if (cand > 0 && draws == 0) s_p.mvNoBrow++;
                const int now = draws > 0 ? 1 : 0; if (s_p.mvLastOn >= 0 && now != s_p.mvLastOn) s_p.mvBlink++; s_p.mvLastOn = now; } }
        if (t < dur) return;
        if (sp.inj) KeyInjectOff();
        if (!s_p.gameCam && !sp.vc) { FreeCamSetPose(s_p.mvBase, s_p.mvBase[3], s_p.mvBase[4]); if (sp.fov > 1.0f) FreeCamTestLens(s_p.mvLens, s_p.mvLens > 0.0f ? kTestNear : -1.0f); }
        char l[800];
        if (s_p.probe == kPrCejas) snprintf(l, sizeof l, "%s: %d cuadros; %d con caras cerca y SIN dibujar cejas con hebras; %d sin medidas; %d veces aparecen / desaparecen%s", sp.label.c_str(), s_p.mvFrames, s_p.mvNoBrow, s_p.mvNoMeas, s_p.mvBlink,
            (s_p.mvNoBrow == 0 && s_p.mvBlink == 0) ? " -> BIEN" : " -> FALLA");
        else if (deep) { const MvPerf m = MvPerfNow(); const int fr = std::max(1, m.frames);
            const double moAvg = s_p.mvMoN ? s_p.mvMoSum / s_p.mvMoN : 0.0; const bool still = !sp.inj && sp.val == 0.0f && sp.tv == 0.0f && sp.fov < 1.0f && sp.orb == 0.0f && sp.pan == 0.0f && sp.rise == 0.0f;
            { char q[200]; snprintf(q, sizeof q, "%s: cambio de imagen entre lecturas: medio %.5f, maximo %.5f%s%s", sp.label.c_str(), moAvg, s_p.mvMoMax,
                (still && s_p.mvMoMax > 0.004 && s_p.mvMoMax > 3.0 * moAvg) ? " -> SALTO CON LA CAMARA QUIETA (algo parpadea o vibra)" : "", s_p.mvSeqN ? " | secuencia en capturas\\secuencias" : ""); s_p.probeSum.push_back(q); Prog("  %s", q); }
            snprintf(l, sizeof l, "%s: %d cuadros, %.1f por segundo (cuadro promedio %.2f ms, peor %.2f ms, tirones %d), placa %.2f ms%s%s | por cuadro: caras con SSS en textura %.2f de %.2f, cuerpo %.2f de %.2f, shadow map %.0f dibujos, sombra por personaje %.0f",
                sp.label.c_str(), s_p.mvFrames, m.frames / m.secs, m.avg, s_p.mvDtMax, s_p.mvJerk, m.gpu, m.top >= 0 ? ", lo mas caro: " : "", m.top >= 0 ? kZoneNm2[m.top] : "",
                (double)m.c[kDcFaceDrawTex] / fr, (double)m.c[kDcFaceDraw] / fr, (double)m.c[kDcBodyDrawTex] / fr, (double)m.c[kDcBodyDraw] / fr, (double)m.c[kDcSmDraw] / fr, (double)m.c[kDcHsReplay] / fr); }
        else snprintf(l, sizeof l, "%s: %d cuadros", sp.label.c_str(), s_p.mvFrames);
        s_p.probeSum.push_back(l); Prog("  %s", l);
        { PcShot sh; sh.cam = sp.cam; sh.kind = kSMove; sh.label = sp.label; sh.file = photo; s_p.shots.push_back(sh); s_p.camShots[sp.cam].push_back((photo.empty() ? std::string("(sin foto)") : photo) + " | " + l); }
        s_p.phase = 4; s_p.wait = 20; return; }
    case 6:   // perfil por shader
        if (GpuShaderProfRuns() > s_p.profRuns0 || Now() - s_p.profT0 > 30.0) {
            cr.prof = GpuShaderProfRuns() > s_p.profRuns0 ? GpuShaderProfReport() : std::string("(el perfil por shader no termino en 30 s: hace falta [PES21FX] medidor = 1 en el ini)\r\n");
            s_p.si++; s_p.phase = 0; s_p.wait = 4; }
        return;
    case 7: {   // segunda foto de la base: ruido de la escena (viento, ropa, publico se mueven aunque el reloj este en pausa)
        std::vector<float> cap; MenuTestGrab(sc, cap); const float nz = MenuTestDiff(s_p.grabA, cap); s_p.grabA.clear();
        if (sp.sweep) cr.snoise = nz; else cr.noise = nz;
        { std::string line = s_p.shots.back().file + (sp.sweep ? " | base del recorrido de opciones\r\n      " + PerfLine(cr.spr, cr.sgpuMs, nullptr) : " | base\r\n      " + PerfLine(cr.pr, cr.gpuMs, cr.zone)); char d[96]; snprintf(d, sizeof d, "\r\n      ruido de la escena (dos fotos seguidas): %.4f", nz); line += d; s_p.camShots[sp.cam].push_back(line); }
        s_p.si++; s_p.phase = 0; s_p.wait = 4; return; }
    }
}

// ---------------------------------------------------------------- informe
static void WriteReport(bool cancelled) {
    if (s_p.dir.empty()) return;
    std::string o, perf; char b[1500];
    if (s_p.tema >= 0) { snprintf(b, sizeof b, "PRUEBA POR TEMA: %s. Una sola camara (la que habia en pantalla al apretar el boton), sin moverla. Fotos JPG calidad 0.98.\r\n", kTemas[s_p.tema].name); o += b; }
    snprintf(b, sizeof b, "PRUEBA COMPLETA%s - %s - escena: %s - %d pasos de %d - duro %.0f s\r\n", cancelled ? " (CORTADA)" : "", s_p.date, s_p.scene.c_str(), (int)s_p.si, (int)s_p.steps.size(), Now() - s_p.startT); o += b;
    o += "Diferencia de imagen: promedio de luminancia (0..1) en una grilla de 48x27 contra la base de la misma camara. Cuenta como 'cambia' si supera 3 veces el ruido de la escena (minimo 0.0025).\r\n";
    o += "Costo = lo que gana el cuadro con la categoria apagada (ms del cuadro de la base - ms sin ella). Todo con el reloj del juego en pausa.\r\n\r\n";
    o += "CAMARAS\r\n";
    for (int c = 0; c < kCamN; c++) { const PcCamRes& cr = s_p.cam[c]; if (!(s_p.camMask & (1u << c))) continue;
        if (!cr.ok) snprintf(b, sizeof b, "  %-28s SALTADA: %s\r\n", kCamName[c], cr.why.empty() ? "no llego" : cr.why.c_str());
        else snprintf(b, sizeof b, "  %-28s %.1f FPS, %.2f ms, ruido %.4f\r\n", kCamName[c], cr.pr.fps, cr.pr.frameMs, cr.noise);
        o += b; }
    // categorias
    o += "\r\nCATEGORIAS DEL MENU (apagando sus interruptores prendidos)\r\n";
    int nOk = 0, nNo = 0;
    for (int k = 0; k < (int)s_p.cats.size(); k++) { const PcCat& ct = s_p.cats[k];
        if (ct.toggles.empty()) { snprintf(b, sizeof b, "  %-24s sin tarjetas prendidas con interruptor (%d tarjetas): no se prueba\r\n", ct.name.c_str(), (int)ct.groups.size()); o += b; continue; }
        bool seen = false, tested = false; std::string where, cost;
        for (auto& sh : s_p.shots) { if (sh.cat != k || sh.kind != kSCatOff) continue; const PcCamRes& cr = s_p.cam[sh.cam]; tested = true;
            const bool ch = sh.diff > Thr(cr); seen = seen || ch;
            snprintf(b, sizeof b, "%s%s %s (%.4f)", where.empty() ? "" : ", ", kCamSlug[sh.cam], ch ? "se ve" : "no se ve", sh.diff); where += b;
            if (sh.measured && cr.pr.frames > 0 && sh.pr.frames > 0) {
                snprintf(b, sizeof b, "%s%s %+.2f ms (placa %+.2f, CPU %+.0f %%, placa 3D %+.0f %%, RAM %+.0f MB, VRAM %+.0f MB)", cost.empty() ? "" : "; ", kCamSlug[sh.cam],
                    cr.pr.frameMs - sh.pr.frameMs, cr.gpuMs - sh.gpuMs, cr.pr.procCpu - sh.pr.procCpu, (cr.pr.gpu3d >= 0 && sh.pr.gpu3d >= 0) ? cr.pr.gpu3d - sh.pr.gpu3d : 0.0f, cr.pr.wsMB - sh.pr.wsMB, cr.pr.vramMB - sh.pr.vramMB);
                cost += b; } }
        if (!tested) { snprintf(b, sizeof b, "  %-24s no se llego a probar\r\n", ct.name.c_str()); o += b; continue; }
        if (seen) nOk++; else nNo++;
        snprintf(b, sizeof b, "  %-24s %s (%d tarjetas prendidas)\r\n      imagen: %s\r\n      costo: %s\r\n      tarjetas:", ct.name.c_str(), seen ? "FUNCIONA" : "NO SE VE EN NINGUNA CAMARA (revisar: fallo o no hay nada de eso a la vista)",
            (int)ct.toggles.size(), where.c_str(), cost.empty() ? "sin medir" : cost.c_str()); o += b;
        for (int gi : ct.toggles) o += " " + g_cfg.groups[gi].title + ";"; o += "\r\n"; }
    if (s_p.solo || std::any_of(s_p.shots.begin(), s_p.shots.end(), [](const PcShot& x) { return x.kind == kSCatSolo; })) { o += "\r\nCADA CATEGORIA SOLA (las demas apagadas) Y SIN EL MOD (todas apagadas)\r\n";
        for (auto& sh : s_p.shots) if (sh.kind == kSCatSolo) { const PcCamRes& cr = s_p.cam[sh.cam];
            snprintf(b, sizeof b, "  %-18s %-30s imagen %.4f | %s | %s\r\n", kCamSlug[sh.cam], sh.label.c_str(), sh.diff, sh.measured ? PerfLine(sh.pr, sh.gpuMs, nullptr).c_str() : "", sh.file.c_str()); o += b; (void)cr; } }
    // vistas
    o += "\r\nVISTAS DE DEPURACION (funciona = cambia la imagen en esa camara)\r\n";
    int vOk = 0, vNo = 0;
    for (auto& sh : s_p.shots) if (sh.kind == kSView) { const bool ch = sh.diff > Thr(s_p.cam[sh.cam]); if (ch) vOk++; else vNo++;
        snprintf(b, sizeof b, "  %-15s %-12s %.4f  %-70.70s %s\r\n", kCamSlug[sh.cam], ch ? "funciona" : "NO CAMBIA", sh.diff, sh.label.c_str(), sh.file.c_str()); o += b; }
    // (30/11) recorrido de todas las opciones: resumen aca, todo el detalle en opciones.txt
    int oOk = 0, oNo = 0, tOk = 0, tNo = 0;
    if (s_p.all) {
        std::string op; char c2[1500];
        snprintf(c2, sizeof c2, "RECORRIDO DE TODAS LAS OPCIONES - %s - escena: %s\r\n"
            "Cada tarjeta dada vuelta (prendida -> apagada o apagada -> prendida, 1.2 s medidos) y cada opcion en cada valor (selector: cada opcion, hasta 6; slider: minimo y maximo).\r\n"
            "Las opciones de una tarjeta apagada se prueban con la tarjeta prendida y se comparan con la foto de la tarjeta prendida. 'cambia' = la imagen cambia mas de 3 veces el ruido.\r\n"
            "Costo de una tarjeta = ms del cuadro que suma tenerla prendida (base - apagada, o prendida - base). Opciones de cloth.ini sin probar: %d.\r\n",
            s_p.date, s_p.scene.c_str(), s_p.extSkipped); op += c2;
        o += "\r\nRECORRIDO DE TODAS LAS OPCIONES (cada tarjeta prendida / apagada y cada opcion; todo el detalle en opciones.txt)\r\n";
        if (!s_p.sweepBuilt) o += "  no se llego (la prueba se corto antes)\r\n";
        struct Cost { float ms; std::string t; }; std::vector<Cost> costs; std::string noCard, sus; int nSus = 0;
        float medFrame[kCamN] = {};
        for (int c = 0; c < kCamN; c++) { std::vector<float> f; for (auto& sh : s_p.shots) if (sh.sweep && sh.kind == kSCard && sh.cam == c && sh.measured && sh.pr.frames > 0) f.push_back(sh.pr.frameMs);
            if (!f.empty()) { std::nth_element(f.begin(), f.begin() + f.size() / 2, f.end()); medFrame[c] = f[f.size() / 2]; } }
        // (30/11) SOSPECHOSAS: foto negra / blanca / con NaN, cambio enorme de la imagen, o la placa sube mas de 2 ms al poner la opcion
        for (auto& sh : s_p.shots) { if (!sh.sweep || (sh.kind != kSCard && sh.kind != kSOpt)) continue; const PcCamRes& cr = s_p.cam[sh.cam]; std::string why;
            if (sh.nonFinite > 0) why += " NaN en la imagen;";
            if (sh.lum < 0.02f) why += " imagen NEGRA;"; else if (sh.lum > 0.95f) why += " imagen BLANCA;";
            if (sh.diff > 0.25f) why += " cambia muchisimo la imagen;";
            if (sh.kind == kSOpt && sh.gpuMs > 0 && cr.sgpuMs > 0 && sh.gpuMs > cr.sgpuMs + 2.0) { char t3[80]; snprintf(t3, sizeof t3, " placa %+.1f ms;", sh.gpuMs - cr.sgpuMs); why += t3; }
            if (why.empty()) continue; nSus++;
            if (nSus <= 60) { char t3[700]; snprintf(t3, sizeof t3, "  %-60.60s %s (luz media %.3f, diferencia %.4f) %s\r\n", (s_p.sweepSecs[sh.cat] + " > " + sh.label).c_str(), why.c_str(), sh.lum, sh.diff, sh.file.c_str()); sus += t3; } }
        for (size_t k = 0; k < s_p.sweepSecs.size(); k++) {
            const int c = s_p.sweepCam[k]; int nT = 0, nTok = 0, nO = 0, nOok = 0;
            op += "\r\n== " + s_p.sweepSecs[k] + " == (camara: " + std::string(c >= 0 ? kCamName[c] : "ninguna") + ")\r\n";
            int curGi = -1;
            for (auto& sh : s_p.shots) { if (!sh.sweep || sh.cat != (int)k || (sh.kind != kSCard && sh.kind != kSOpt)) continue;
                const PcCamRes& cr = s_p.cam[sh.cam]; const float thr = std::max(0.0025f, cr.snoise * 3.0f); const bool ch = sh.diff > thr;
                if (sh.gi != curGi && sh.kind == kSOpt) { curGi = sh.gi; op += "  [" + g_cfg.groups[sh.gi].title + "] (sin interruptor o sin cambiarlo)\r\n"; }
                if (sh.kind == kSCard) { curGi = sh.gi; nT++; if (ch) { nTok++; tOk++; } else { tNo++; noCard += "  " + s_p.sweepSecs[k] + " > " + sh.label + "\r\n"; }
                    std::string cost = "sin medir";
                    if (sh.measured && cr.spr.frames > 0 && sh.pr.frames > 0) {
                        // (30/11, prueba 03:07: todas las tarjetas daban +8.5 ms) la base del recorrido salio con 8 ms de mas en el cuadro (el
                        // procesador, la placa igual): el costo ahora es el de la PLACA (la placa limita al 94 %) y el cuadro contra la mediana
                        // de las tarjetas de la misma camara. CPU y RAM solo si las dos mediciones tienen muestra (si no: 'sin dato')
                        const bool off = sh.val < 0.5f; const double gms = off ? cr.sgpuMs - sh.gpuMs : sh.gpuMs - cr.sgpuMs;
                        const float med = medFrame[sh.cam] > 0 ? medFrame[sh.cam] : cr.spr.frameMs;
                        const float ms = off ? med - sh.pr.frameMs : sh.pr.frameMs - med;
                        std::string cr2 = "CPU y RAM sin dato";
                        if (sh.pr.wsMB > 1.0f && cr.spr.wsMB > 1.0f) { char t3[96]; snprintf(t3, sizeof t3, "CPU %+.0f %%, RAM %+.0f MB", off ? cr.spr.procCpu - sh.pr.procCpu : sh.pr.procCpu - cr.spr.procCpu, off ? cr.spr.wsMB - sh.pr.wsMB : sh.pr.wsMB - cr.spr.wsMB); cr2 = t3; }
                        snprintf(c2, sizeof c2, "cuesta %+.2f ms de placa (cuadro %+.2f ms contra la mediana, %s) | %.1f FPS con la tarjeta %s", gms, ms, cr2.c_str(), sh.pr.fps, off ? "apagada" : "prendida");
                        cost = c2; costs.push_back({ (float)gms, s_p.sweepSecs[k] + " > " + g_cfg.groups[sh.gi].title + (off ? "" : " (estaba apagada)") });
                    }
                    snprintf(c2, sizeof c2, "  [%s] %-10s %.4f | %s | %s\r\n", sh.label.c_str(), ch ? "CAMBIA" : "NO CAMBIA", sh.diff, cost.c_str(), sh.file.c_str()); op += c2;
                } else { nO++; if (ch) { nOok++; oOk++; } else oNo++;
                    snprintf(c2, sizeof c2, "      %-7s %.4f  placa %5.2f ms  luz %.3f  %-110.110s %s\r\n", ch ? "cambia" : "nada", sh.diff, sh.gpuMs, sh.lum, sh.label.c_str(), sh.file.empty() ? "(sin foto: no cambia)" : sh.file.c_str()); op += c2; }
            }
            snprintf(c2, sizeof c2, "  %-24s %-26.26s tarjetas %3d (cambian %3d, NO CAMBIAN %3d) | opciones %4d (cambian %4d, nada %4d)\r\n",
                s_p.sweepSecs[k].c_str(), c >= 0 ? kCamSlug[c] : "-", nT, nTok, nT - nTok, nO, nOok, nO - nOok); o += c2;
        }
        o += "\r\n  TARJETAS QUE NO CAMBIAN NADA EN SU CAMARA (revisar: fallo, o no hay nada de eso a la vista):\r\n" + (noCard.empty() ? std::string("  ninguna\r\n") : noCard);
        std::sort(costs.begin(), costs.end(), [](const Cost& a, const Cost& b2) { return a.ms > b2.ms; });
        snprintf(b, sizeof b, "\r\n  SOSPECHOSAS (%d): opciones o tarjetas que dejan la imagen negra / blanca / con NaN, la cambian muchisimo (> 0.25), o suben la placa mas de 2 ms:\r\n", nSus); o += b;
        o += sus.empty() ? std::string("  ninguna\r\n") : sus;
        o += "\r\n  LAS TARJETAS QUE MAS CUESTAN (ms de la placa):\r\n";
        for (size_t i = 0; i < costs.size() && i < 20; i++) { snprintf(b, sizeof b, "  %+6.2f ms  %s\r\n", costs[i].ms, costs[i].t.c_str()); o += b; }
        if (s_p.hangSkipped || !s_p.hangList.empty()) {
            snprintf(b, sizeof b, "\r\n  SALTEADAS: %d (colgaron el juego en una prueba anterior; lista en diagnostico\\opciones_que_cuelgan.txt, borrarla para probarlas de nuevo):\r\n", s_p.hangSkipped); o += b;
            for (auto& h : s_p.hangList) o += "    " + h + "\r\n"; }
        WriteFile(DataDir() + L"opciones.txt", op);
    }
    // (30/11) shaders del mod uno por uno
    {   std::string st = "SHADERS DEL MOD UNO POR UNO - " + std::string(s_p.date) + "\r\n"
            "apagado = el juego usa su shader original en vez del nuestro (diferencia con la base, ms de la placa con y sin el nuestro);\r\n"
            "donde dibuja = nuestro shader pintado de magenta (parte de la pantalla que ocupa). Fotos en datos_para_claude\\shaders\\NN_camara\\.\r\n";
        std::map<uint64_t, std::string> title; std::map<uint64_t, bool> anyCh; std::map<uint64_t, float> maxCost; int nOff = 0;
        for (int c = 0; c < kCamN; c++) { bool head = false;
            for (auto& sh : s_p.shots) { if (sh.cam != c || (sh.kind != kSShOff && sh.kind != kSShHi)) continue;
                if (!head) { st += "\r\n== " + std::string(kCamName[c]) + " ==\r\n"; head = true; }
                if (sh.kind == kSShOff) { nOff++; const bool ch = sh.diff > Thr(s_p.cam[c]); title[sh.sh] = sh.label; anyCh[sh.sh] = anyCh[sh.sh] || ch;
                    const float cost = (sh.gpuMs > 0 && sh.gpuBase > 0) ? (float)(sh.gpuBase - sh.gpuMs) : 0.0f; maxCost[sh.sh] = std::max(maxCost[sh.sh], cost);
                    snprintf(b, sizeof b, "  %-9s %.4f  el nuestro cuesta %+5.2f ms de placa  %-120.120s %s\r\n", ch ? "CAMBIA" : "no cambia", sh.diff, cost, sh.label.c_str(), sh.file.c_str()); st += b; }
                else { snprintf(b, sizeof b, "      donde dibuja: %5.1f %% de la pantalla  %s\r\n", sh.cover * 100.0f, sh.file.c_str()); st += b; } } }
        WriteFile(DataDir() + L"shaders.txt", st);
        snprintf(b, sizeof b, "\r\nSHADERS DEL MOD UNO POR UNO (detalle en shaders.txt; %d pruebas, %d shaders de la boca sin tocar)\r\n", nOff, s_p.shMouthSkip); o += b;
        std::string nc; int nNc = 0; for (auto& kv : anyCh) if (!kv.second) { nNc++; if (nNc <= 30) nc += "    " + title[kv.first] + "\r\n"; }
        snprintf(b, sizeof b, "  %d shaders distintos; %d no cambian la imagen en ninguna camara (reemplazo sin efecto visible aca):\r\n", (int)anyCh.size(), nNc); o += b; o += nc;
        std::vector<std::pair<float, uint64_t>> cs; for (auto& kv : maxCost) cs.push_back({ kv.second, kv.first }); std::sort(cs.rbegin(), cs.rend());
        o += "  los nuestros que mas cuestan de placa (contra el original del juego):\r\n";
        for (size_t i = 0; i < cs.size() && i < 12; i++) { snprintf(b, sizeof b, "    %+5.2f ms  %s\r\n", cs[i].first, title[cs[i].second].c_str()); o += b; } }
    // (30/11 07:58) sol libre
    {   bool head = false;
        for (int c : kSunCams) { std::string line; float mn = 9, mx = -1, dmx = 0; int n = 0, nan = 0;
            for (auto& sh : s_p.shots) if (sh.kind == kSSun && sh.cam == c) { n++; mn = std::min(mn, sh.lum); mx = std::max(mx, sh.lum); dmx = std::max(dmx, sh.diff); nan += sh.nonFinite;
                char q[96]; snprintf(q, sizeof q, " %.0f/%.0f:%.2f", sh.val, sh.tv, sh.lum); line += q; }
            if (!n) continue;
            if (!head) { o += "\r\nSOL LIBRE (sombras siguiendo al sol; lado/altura:luz media; fotos en capturas\\sol_libre)\r\n"; head = true; }
            snprintf(b, sizeof b, "  %-26s luz de %.2f a %.2f, cambio maximo %.3f%s%s\r\n    ", kCamName[c], mn, mx, dmx,
                dmx < 0.01f ? " -> el sol libre NO cambia esta camara (revisar x101 / x450)" : "", nan ? " -> HAY NaN" : ""); o += b + line + "\r\n"; } }
    // (30/11) grabaciones del viento
    {   o += "\r\nGRABACIONES DEL VIENTO Y DEL PASTO (3 s por variante del viento con el reloj normal; en las camaras del pasto ademas camara lenta 0.25 y desgaste acelerado, 5 s;\r\n  movimiento = diferencia media entre cuadros; cambio total = primer cuadro contra el ultimo; detalle por cuadro en grabaciones.csv)\r\n";
        for (int c : kClipCams) { float m[kCVN], tot[kCVN]; for (int v = 0; v < kCVN; v++) m[v] = tot[v] = -1; std::string dir;
            for (auto& sh : s_p.shots) if (sh.kind == kSClip && sh.cam == c && sh.alt == 0 && sh.si >= 0 && sh.si < kCVN) { m[sh.si] = sh.motion; tot[sh.si] = sh.cover; dir = sh.file; }
            {   std::string va; for (auto& sh : s_p.shots) if (sh.kind == kSClip && sh.cam == c && (sh.si == 0 || sh.si == 5)) { char q[80]; snprintf(q, sizeof q, " | vista %d %s %.5f", sh.alt, sh.si == 5 ? "pausa" : "normal", sh.motion); va += q; }
                if (!va.empty()) { snprintf(b, sizeof b, "  %-26s pausa contra normal:", kCamName[c]); o += b + va + "\r\n"; } }
            if (m[3] >= 0 || m[4] >= 0) { snprintf(b, sizeof b, "  %-26s camara lenta: movimiento %.5f (normal %.5f) | desgaste acelerado: movimiento %.5f, cambio total %.4f (normal %.4f) -> %s\r\n", kCamName[c],
                m[3], m[0], m[4], tot[4], tot[0], (tot[4] > tot[0] * 1.5f && tot[4] - tot[0] > 0.002f) ? "el desgaste SE VE crecer" : "el desgaste NO se ve crecer en 5 s (revisar: pasto del mod en la repeticion, x441, pisadas)"); o += b; }
            if (m[0] < 0 && m[1] < 0 && m[2] < 0) continue;
            const bool moves = m[2] > 0 && m[1] >= 0 && m[2] > m[1] * 1.5f && m[2] - m[1] > 0.0004f;
            snprintf(b, sizeof b, "  %-26s normal %.5f | calma %.5f | tormenta %.5f -> %s\r\n", kCamName[c], m[0], m[1], m[2],
                moves ? "el viento SE VE (tormenta mueve mas que la calma)" : "el viento NO se ve en esta camara (revisar si deberia: pelo, ropa, pasto)"); o += b; } }
    // errores del log durante la prueba
    std::string logPart, errs; int nErr = 0;
    if (FILE* f = _wfopen((g_cfg.baseDir + L"PES21FX.log").c_str(), L"rb")) {
        _fseeki64(f, s_p.logOff, SEEK_SET); std::vector<char> buf(1 << 16); size_t n;
        while ((n = fread(buf.data(), 1, buf.size(), f)) > 0 && logPart.size() < (24u << 20)) logPart.append(buf.data(), n);
        fclose(f); }
    WriteFile(DataDir() + L"log_durante_la_prueba.txt", logPart);
    { size_t p = 0; while (p < logPart.size()) { size_t e = logPart.find('\n', p); if (e == std::string::npos) e = logPart.size();
        std::string ln = logPart.substr(p, e - p); std::string lc = ln; for (auto& ch : lc) ch = (char)tolower((unsigned char)ch);
        // (30/11) los resumenes periodicos dicen "0 fallos", "fallidos 0", "no se pudo crear la copia 0": no son errores (eran 166 falsos)
        for (const char* z : { " 0 fallos", "fallos 0", "fallidos 0", "fallido 0", "fallo 0", "fallos: 0", "no se pudo crear la copia 0", " 0 errores", "errores 0", "error 0", "con error 0", " 0 con error" }) {
            size_t q = 0; const size_t zl = strlen(z);
            while ((q = lc.find(z, q)) != std::string::npos) { const char nx = q + zl < lc.size() ? lc[q + zl] : ' ';
                if (nx == 'x' || nx == '.' || isdigit((unsigned char)nx)) { q += zl; continue; }   // "fallo 0xc0000005" o "fallos 0.5" si cuentan
                lc.erase(q, zl); } }
        if (lc.find("error") != std::string::npos || lc.find("fallo") != std::string::npos || lc.find("no se pudo") != std::string::npos || lc.find("reiniciada") != std::string::npos) { if (nErr < 80) errs += "  " + ln + "\n"; nErr++; }
        p = e + 1; } }
    { std::lock_guard<std::mutex> lk(g_errMutex); for (auto& e : g_compileErrors) { errs += "  error de shader: " + e + "\r\n"; nErr++; } }
    snprintf(b, sizeof b, "\r\nERRORES Y AVISOS DEL LOG DURANTE LA PRUEBA: %d\r\n", nErr); o += b; o += errs.empty() ? "  ninguno\r\n" : errs;
    o += "\r\nREVISION DEL MOD\r\n" + DiagReportText() + "\r\n";
    snprintf(b, sizeof b, "\r\nEN CORTO: %d categorias funcionan, %d no se ven; %d vistas funcionan, %d no cambian; %d tarjetas cambian la imagen, %d no; %d opciones cambian, %d no hacen nada en esta escena; %d errores en el log.\r\n",
        nOk, nNo, vOk, vNo, tOk, tNo, oOk, oNo, nErr); o += b;
    o += "ARCHIVOS: shaders.txt (cada shader del mod apagado y pintado), grabaciones.csv (viento cuadro a cuadro), opciones.txt (cada tarjeta y cada opcion del recorrido), rendimiento.txt (todo lo medido por camara), datos.csv (una linea por foto), config.txt (valores de cada categoria), filas.txt (la tabla entera),\r\n"
         "capturas\\NN_nombre\\ = solo las fotos (capturas\\opciones\\NN_categoria\\ las del recorrido); datos_para_claude\\camaras\\NN_nombre\\ (fotos.txt con los datos de cada foto, sistemas.txt con el estado de la luz, el viento, el pasto y las expresiones),\r\n"
         "log_durante_la_prueba.txt, PES21FX.ini, progreso.txt (si la placa se reinicio, el ultimo paso anotado es el culpable).\r\n";
    if (s_p.probe != kPrNone) o += "SECCION DEBUG: sonda.csv (datos propios del tema por foto y cuadro a cuadro mientras la camara se mueve) y sonda_resumen.txt (cuadros sin cejas, parpadeos, fotos y tope).\r\n";
    WriteFile(DataDir() + L"LEEME.txt", o);
    // rendimiento
    snprintf(b, sizeof b, "RENDIMIENTO - PRUEBA COMPLETA - %s - escena: %s\r\n", s_p.date, s_p.scene.c_str()); perf += b;
    perf += PerfHardwareText() + "\r\n";
    for (int c = 0; c < kCamN; c++) { const PcCamRes& cr = s_p.cam[c]; if (!cr.ok) continue;
        perf += "==================== " + std::string(kCamName[c]) + " ====================\r\n";
        perf += PerfStatsText(cr.pr, "BASE (todo como lo tenes, 3 s, reloj en pausa)");
        perf += "  " + PerfLine(cr.pr, cr.gpuMs, cr.zone) + "\r\n\r\n";
        if (!cr.prof.empty()) perf += cr.prof + "\r\n";
        perf += "CATEGORIAS APAGADAS / SOLAS EN ESTA CAMARA:\r\n";
        for (auto& sh : s_p.shots) if (sh.cam == c && sh.measured && sh.kind != kSBase && !sh.sweep) {
            snprintf(b, sizeof b, "  %-30.30s ahorra %+6.2f ms del cuadro (%5.1f -> %5.1f FPS) | placa %+6.2f ms | CPU %+5.1f %% | placa 3D %s | RAM %+.0f MB | VRAM %+.0f MB | imagen %.4f\r\n",
                sh.label.c_str(), cr.pr.frameMs - sh.pr.frameMs, cr.pr.fps, sh.pr.fps, cr.gpuMs - sh.gpuMs, cr.pr.procCpu - sh.pr.procCpu,
                (cr.pr.gpu3d >= 0 && sh.pr.gpu3d >= 0) ? (std::to_string((int)lroundf(cr.pr.gpu3d)) + " -> " + std::to_string((int)lroundf(sh.pr.gpu3d)) + " %").c_str() : "sin dato",
                cr.pr.wsMB - sh.pr.wsMB, cr.pr.vramMB - sh.pr.vramMB, sh.diff); perf += b; }
        perf += "\r\n";
        std::string ft; for (auto& l : s_p.camShots[c]) ft += l + "\r\n";
        CreateDirectoryW(CamDir(c).c_str(), nullptr); WriteFile(CamDir(c) + L"fotos.txt", "FOTOS DE LA CAMARA: " + std::string(kCamName[c]) + "\r\n\r\n" + ft);
    }
    perf += "COMO LEERLO: 'espera a la placa' alta = la placa no da abasto. 'juego' alto con la placa baja = el limite es el procesador.\r\n";
    WriteFile(DataDir() + L"rendimiento.txt", perf);
    CopyFileW((g_cfg.baseDir + L"PES21FX.ini").c_str(), (DataDir() + L"PES21FX.ini").c_str(), FALSE);
    snprintf(b, sizeof b, "%s: %d categorias funcionan, %d no se ven; %d vistas andan, %d no cambian; %d tarjetas cambian, %d no; %d opciones cambian, %d no; %d errores. Fotos en PES21FX\\diagnostico\\%scapturas",
        cancelled ? "Prueba completa cortada" : "Prueba completa lista", nOk, nNo, vOk, vNo, tOk, tNo, oOk, oNo, nErr, W2A(s_p.dir.substr(g_cfg.baseDir.size() + 12)).c_str());
    s_p.status = b;
    Log("prueba completa: %s", b);
}

// ---------------------------------------------------------------- sueltos: camara, foto con datos, una categoria
static int s_camReq = -1; static double s_camReqT = 0;
// (30/11) exprbones.cpp publica la cara de cada jugador (antes solo con 'seguir la cara' prendido: la prueba completa no encontraba ninguna)
bool PruebaWantsHead() { return s_p.active || s_camReq >= 0 || g_menuOpen.load(std::memory_order_relaxed); }
void PruebaCamGo(int i) {
    if (s_p.active) return;
    if (i < 0) {   // soltar: vuelve la camara del juego
        s_camReq = -1; g_cfg.live[344][0] = 0.0f; FreeCamTestLens(-1.0f, -1.0f); s_sub = PcSubject(); s_p.status = "Camara: vuelve la del juego"; return; }
    if (!FreeCamActive()) { g_cfg.live[344][0] = 1.0f; g_cfg.live[346][0] = 0.0f; s_sub = PcSubject(); }
    s_camReq = std::clamp(i, 0, kCamN - 1); s_camReqT = Now();   // se pone en el proximo cuadro con la camara libre andando (PruebaFotoPresent)
}
static void CamReqPresent() {
    if (s_camReq < 0 || s_p.active) return;
    float p[3], y = 0, pt = 0;
    if (!FreeCamActive() || !FreeCamGetPose(p, &y, &pt)) { if (Now() - s_camReqT > 5.0) { s_p.status = "Camara: la camara libre no arranco"; s_camReq = -1; } return; }
    if (!s_sub.home) { memcpy(s_sub.hp, p, 12); s_sub.hyaw = y; s_sub.hpitch = pt; s_sub.home = true; }
    SubjectRefresh();
    const char* why = ""; s_p.status = CamApply(s_camReq, &why) ? std::string("Camara: ") + kCamName[s_camReq] : std::string("Camara ") + kCamName[s_camReq] + ": " + why;
    s_camReq = -1;
}
static int s_fotoReq = 0; static PerfWin s_fotoPw; static double s_fotoEnd = 0, s_fotoG0 = 0, s_fotoZ0[kGpuZoneN] = {}; static int s_fotoG0N = 0; static std::string s_fotoMsg;
void PruebaFotoNow() { if (s_fotoReq == 0 && !s_p.active) s_fotoReq = 1; }
const std::string& PruebaFotoMsg() { return s_fotoMsg; }
void PruebaFotoPresent(ID3D11Texture2D* frame) {
    CamReqPresent();
    if (s_fotoReq == 1) { PerfUse(true); s_fotoPw = PerfBegin(); GpuMeterTotals(s_fotoG0, s_fotoG0N, s_fotoZ0); s_fotoEnd = Now() + 2.0; s_fotoReq = 2; s_fotoMsg = "Foto con datos: midiendo 2 s..."; return; }
    if (s_fotoReq != 2 || Now() < s_fotoEnd) return;
    PerfEnd(s_fotoPw); PerfRun r = PerfCompute(s_fotoPw); PerfUse(false);
    double g = 0, z[kGpuZoneN] = {}; int gn = 0; GpuMeterTotals(g, gn, z); const int n = gn - s_fotoG0N; const double gpuMs = n > 0 ? (g - s_fotoG0) / n : 0;
    const int fr = r.frames > 0 ? r.frames : 1; for (int k = 0; k < kGpuZoneN; k++) z[k] = (z[k] - s_fotoZ0[k]) / fr;
    const std::wstring root = g_cfg.baseDir + L"diagnostico\\"; CreateDirectoryW(root.c_str(), nullptr); CreateDirectoryW((root + L"fotos").c_str(), nullptr);
    SYSTEMTIME st; GetLocalTime(&st); wchar_t nm[64]; swprintf(nm, 64, L"foto_%04d%02d%02d_%02d%02d%02d", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    const std::wstring base = root + L"fotos\\" + nm;
    EnsureComInit(); if (frame) AsyncShot(frame, base + L".jpg");
    std::string t = "FOTO CON DATOS - escena: " + SceneNow() + (s_isoMode ? (" - " + std::string(s_isoMode == 1 ? "solo " : "sin ") + s_isoName) : std::string()) + "\r\n\r\n";
    t += PerfStatsText(r, "2 s antes de la foto") + "\r\n  " + PerfLine(r, gpuMs, z) + "\r\n\r\n";
    s_sub.face = s_sub.ball = false; SubjectRefresh(); t += SystemsText(kCJuego);
    CreateDirectoryW((root + L"fotos\\datos_para_claude").c_str(), nullptr); WriteFile(root + L"fotos\\datos_para_claude\\" + nm + L".txt", t);
    char b[300]; snprintf(b, sizeof b, "Foto con datos: %.1f FPS, %.2f ms -> PES21FX\\diagnostico\\fotos\\%s.jpg (datos en fotos\\datos_para_claude)", r.fps, r.frameMs, W2A(nm).c_str()); s_fotoMsg = b;
    Log("prueba: %s", b); s_fotoReq = 0;
}
// mode 0 normal, 1 solo esta categoria, 2 todo menos esta
std::vector<std::string> PruebaCats() { std::vector<std::string> v; for (auto& c : BuildCats()) v.push_back(c.name); return v; }
int PruebaIsolateMode() { return s_isoMode; }
const std::string& PruebaIsolateName() { return s_isoName; }
void PruebaIsolate(const std::string& cat, int mode) {
    if (s_p.active) return;
    Undo(s_iso); s_isoMode = 0; s_isoName.clear();
    if (mode == 0) { Log("probar una categoria: vuelve todo como estaba"); return; }
    std::vector<PcCat> cats = BuildCats();
    for (auto& c : cats) { const bool same = c.name == cat; if ((mode == 1 && !same) || (mode == 2 && same)) CatOff(s_iso, c); }
    if (s_iso.empty()) { s_p.status = "Probar una categoria: no hay nada que apagar"; return; }
    s_isoMode = mode; s_isoName = cat;
    Log("probar una categoria: %s %s (%d interruptores apagados, no se guarda en el ini hasta volver a Normal)", mode == 1 ? "solo" : "todo menos", cat.c_str(), (int)s_iso.size());
}

} // namespace fx
