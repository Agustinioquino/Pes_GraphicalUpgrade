// PES21 FX - pasto extra en toda la cancha (v3, 25/10: emision independiente + lista en la GPU).
// El juego dibuja hojas 3D en una grilla densa de 0.5 m solo cerca de la camara; lejos pone su variante minima cada
// 3 m, y en muchas camaras no dibuja pasto. El mod emite su propio pasto al terminar el dibujo de la BASE de la cancha
// (PS 5e92 / c956, que existe en todas las camaras) con el estado del dibujo de pasto del juego guardado la ultima vez que
// se vio (shaders, layout, buffers, texturas, estados; cb0 / cb4 copiados a buffers propios). Si todavia no se vio ese
// estado, emite como antes: en la primera parcela del juego del cuadro (estado ya puesto).
// La lista de parcelas la arma un compute shader (shaders\pes_grass_cull_cs.hlsl) con la camara del MISMO cuadro: grilla
// fija de la cancha en 3 niveles (celdas de 0.5 / 1 / 2 m); cada celda entra en el nivel que le toca por su tamano en
// pantalla (pixeles por metro), descarte por pantalla y tope fijo por nivel; UN DrawIndexedInstancedIndirect por nivel.
// El nivel lejano no tiene corte de distancia: la cancha entera queda cubierta en cualquier camara.
//   w58 on/off, x58 densidad (corre los umbrales de tamano); x59 alto, y59 ancho, z59 magenta; x61 calidad (malla y topes)
//   x63 (DLL) 1 = el mod no esta dibujando (latcheado desde lo ejecutado en la GPU; el VS no apaga el pasto del juego); y63 umbral
//   del pasto del juego (px/m, 0 = modo por distancia); z63 mitad del alto de pantalla (px)
#include "core.h"
#include <d3d11_1.h>
#include <DDSTextureLoader.h>
#include <ScreenGrab.h>
#include <atomic>
#include <cmath>
#include <vector>
#include <mutex>
#include <algorithm>
#include <cstring>
#include <unordered_map>
#include <map>

namespace fx {
std::atomic<int> g_grassLevelOff{0};   // (13/11) prueba automatica (menutest.cpp): bits 0..2 niveles, bit 3 hojas 3D
std::atomic<int> g_grassSeenFrame{-1000000};   // (13/11 sk9ema) ultimo cuadro con el pasto de la cancha (wind.cpp: bajo techo)
// (21/11 3icxbh) laboratorio de animaciones en el Editar (motorlab.cpp): el pasto del editor (x393) empieza en este z (m) y no entra al
// foso del banco del estadio puesto en la escena. 1e9 = sin corte
std::atomic<float> g_grassEdCutZ{1.0e9f};

static const uint64_t kGrassVS = 0x498b30bad256e8edULL;
static const uint64_t kGrassPS = 0x18afff0f79d9aaa5ULL;   // PS de las hojas (G-buffer): solo desde ese dibujo se guarda estado y se emite
// (25/10 c) 3 niveles x 6 subniveles de densidad (tarjetas por parcela: 9248 >> b), 8192 parcelas por ranura (con la
// camara cenital todas las celdas de un nivel caen en la misma ranura: a 4K el nivel 0 llega a ~4800 celdas)
static const int kSlotCap = 16384,   /* (09/12) 8192 -> 16384: con la ranura llena se perdian celdas distintas segun la camara */ kBins = 6, kSlots = 18;
// (11/11) ranura 18 = HOJAS 3D de primerisimo plano (celdas de 0.5 m pegadas a la camara, malla de hojas sueltas, forma armada en el VS)
static const int kBladeSlot = kSlots;
// (12/11) ranura 19 = HOJAS ANGOSTAS (escalon de primerisimo plano, x432): malla de 5 filas; la 18 queda con las hojas de siempre en 3 filas
static const int kBladeSlotN = kSlots + 1;
static const int kMaxInst = kSlotCap * (kSlots + 2);
static const UINT kBladeMax = 512, kBladeVpb = 9, kBladeIpb = 24;   // hojas de la malla (un trozo = 512), vertices / indices por hoja (3 filas x borde / nervio / borde)
static const UINT kBladeVpbN = 15, kBladeIpbN = 48;                // hoja angosta: 5 filas
static ID3D11Buffer* s_bladeIbN = nullptr;
static const UINT kBladeChunk = 512, kBladeCellMax = 16384;   // (11/11 n) hojas por trozo (una instancia) y tope por celda (32 trozos)
static ID3D11Buffer* s_bladePos = nullptr; static ID3D11Buffer* s_bladeUv = nullptr; static ID3D11Buffer* s_bladeIb = nullptr; static bool s_bladeTried = false;
static std::atomic<int> s_bladeCells{0}, s_bladePer{0}; static std::atomic<bool> s_bladeLast{false}; static float s_bladeThrLast = 0.0f;
// (11/11 n) hojas 3D por trozos: total pedido, trozos dibujados y la escala del tope por celda (la DLL la baja para que el total pedido
// quepa en 200000 x z408; se lee de cuadros anteriores con la escala que uso ese cuadro)
static std::atomic<int> s_bladeSum{0}, s_bladeChunks{0}; static std::atomic<float> s_bladeScale{1.0f};
struct GInst { float x, z, s, r; };   // instancia: posicion, escala, giro (multiplos de 90 grados)

static std::atomic<int> s_frame{0};   // numero de Present (lo sube GrassFrameBoundary)
// (26/10 d) una emision por GRABACION (contexto / lista de comandos), no por cuadro de Present: los dibujos se graban en
// contextos diferidos y su lista se ejecuta en otro intervalo de Present, asi que el contador de Present leido al grabar no
// identifica el cuadro de la GPU (quedaban cuadros con 0 emisiones = cancha pelada un cuadro, y otros con 2). Cada grabacion
// lleva una emision; la GPU decide cual de las que ejecuta en un cuadro dibuja de verdad (compuerta en el compute: la primera
// que llega tras el reinicio de Present, ver GrassFrameBoundary). Las demas salen con 0 instancias.
struct GRec { bool emitted = false, captured = false, clips = false, ball = false, base = false, r4 = false, snap0 = false; int pres = -1; int turfN = 0; };   // turfN (26/10 g): dibujos de la base en esta grabacion   // base (26/10 f): ya se dibujo la base de la cancha en esta grabacion
static std::mutex s_recMx; static std::unordered_map<ID3D11DeviceContext*, GRec> s_rec;
struct GList { int recPres; };
static std::unordered_map<ID3D11CommandList*, GList> s_lists;   // listas terminadas con una emision adentro (hasta que se ejecutan)
static std::atomic<int> s_recDeferred{0}, s_recImmediate{0};   // emisiones grabadas por tipo de contexto (log)
static int s_lagHist[3] = {}, s_execHist[3] = {};              // grabacion -> ejecucion (Presents: 0 / 1 / 2+), emisiones ejecutadas por cuadro (0 / 1 / 2+)
static int s_framesRead = 0;
static bool RecClaim(ID3D11DeviceContext* c, bool GRec::*f) {
    std::lock_guard<std::mutex> lk(s_recMx); GRec& r = s_rec[c]; int now = s_frame.load();
    if (r.pres >= 0 && now - r.pres > 4) r = GRec();   // contexto cuyo FinishCommandList no se vio: se suelta solo
    if (r.*f) return false;
    r.*f = true; r.pres = now; return true;
}
static void RecUnclaim(ID3D11DeviceContext* c, bool GRec::*f) { std::lock_guard<std::mutex> lk(s_recMx); auto it = s_rec.find(c); if (it != s_rec.end()) it->second.*f = false; }
static bool RecHas(ID3D11DeviceContext* c, bool GRec::*f) { std::lock_guard<std::mutex> lk(s_recMx); auto it = s_rec.find(c); return it != s_rec.end() && it->second.*f && it->second.pres >= 0 && s_frame.load() - it->second.pres <= 4; }
// FinishCommandList: lo grabado pasa a la lista; el contexto arranca de cero
void GrassOnFinishCL(ID3D11DeviceContext* c, ID3D11CommandList* l) {
    std::lock_guard<std::mutex> lk(s_recMx);
    auto it = s_rec.find(c); if (it == s_rec.end()) return;
    if (l && it->second.emitted && s_lists.size() < 64) s_lists[l] = { it->second.pres };
    s_rec.erase(it);
}
// ExecuteCommandList: cuantos Presents pasaron desde la grabacion (log); una lista anidada en otro contexto diferido le deja su emision
void GrassOnExecuteCL(ID3D11DeviceContext* c, ID3D11CommandList* l) {
    std::lock_guard<std::mutex> lk(s_recMx);
    auto it = s_lists.find(l); if (it == s_lists.end()) return;
    int lag = s_frame.load() - it->second.recPres; s_lagHist[lag <= 0 ? 0 : (lag == 1 ? 1 : 2)]++;
    if (c != g_dev.imm) { GRec& r = s_rec[c]; r.emitted = true; r.pres = s_frame.load(); }
    s_lists.erase(it);
}
static std::atomic<UINT> s_lodCount{0xffffffff}; static UINT s_lodStart = 0; static INT s_lodBase = 0;
struct Variant { UINT count, start; INT base; };
static std::mutex s_varMutex; static std::vector<Variant> s_variants;   // variantes de malla vistas (ordenadas por indices)
static void NoteVariant(UINT count, UINT start, INT base) {
    std::lock_guard<std::mutex> lk(s_varMutex);
    for (auto& v : s_variants) if (v.start == start) return;
    if (s_variants.size() >= 160) return;
    s_variants.push_back({ count, start, base });
    std::sort(s_variants.begin(), s_variants.end(), [](const Variant& a, const Variant& b) { return a.count < b.count; });
}
// (25/10) la variante con la cantidad de indices mas cercana al objetivo (antes: percentil de las vistas -> cambiaba
// segun lo que el juego hubiera dibujado antes)
static Variant PickVariantNear(UINT target) {
    std::lock_guard<std::mutex> lk(s_varMutex);
    if (s_variants.empty()) return { s_lodCount.load(), s_lodStart, s_lodBase };
    size_t bi = 0; long long bd = -1;
    for (size_t i = 0; i < s_variants.size(); i++) { long long d = (long long)s_variants[i].count - (long long)target; if (d < 0) d = -d; if (bd < 0 || d < bd) { bd = d; bi = i; } }
    return s_variants[bi];
}
static ID3D11Buffer* s_cb = nullptr;
static int s_lastCount = 0;
// (20/10) volcado unico del formato de vertices de la malla de pasto del juego (para armar una malla propia mas densa):
// se copian 512 bytes del VB en el dibujo y se leen en Present
static ID3D11Buffer* s_vbStage = nullptr; static std::atomic<int> s_vbState{0};   // 0 nada, 1 copiado (pendiente de leer), 2 listo
static UINT s_vbStride = 0, s_vbOffset = 0; static UINT s_ibFmt = 0;
int g_grassPatchesLastFrame = 0;
GrassDbg g_grassDbg;
static std::atomic<int> s_preLast{0};   // (2/11 paso 10) niveles con prepasada de profundidad en la ultima emision (para el log)
static void Why(const char* w) { g_grassDbg.why = w; }
UINT g_bbW = 0, g_bbH = 0;
static std::atomic<unsigned> s_passH{0};   // (28/11) alto del G-buffer cuando la base se acepto a otra resolucion (0 = la pantalla)

static std::mutex s_cbMx;
static void EnsureBuffers() {
    if (!g_dev.dev || s_cb) return;
    std::lock_guard<std::mutex> lk(s_cbMx);   // (2/11) varios hilos de grabacion entran a la vez: un solo cbuffer
    if (s_cb) return;
    D3D11_BUFFER_DESC d = {}; d.ByteWidth = 288; d.Usage = D3D11_USAGE_DEFAULT; d.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
    ID3D11Buffer* nb = nullptr;
    if (FAILED(g_dev.dev->CreateBuffer(&d, nullptr, &nb)) || !nb) { static bool once = false; if (!once) { once = true; Log("pasto extra: no se pudo crear el cbuffer"); } return; }
    s_cb = nb;
}

// ---------------------------------------------------------------- pasto v4 (20/10): malla propia de manojos curvos
// El juego dibuja cada parcela de 0.5 m con tarjetas planas (manojo de ~1.2 x 5.8 cm; 4624 por parcela de cerca, menos
// lejos: 27744 / ~9000 / ~6000 indices). Con x123 la DLL cambia esas tarjetas por las suyas, en el mismo formato de
// vertices (POSITION float3 en el slot 0, TEXCOORD0 half2 en el slot 3): raices propias bien repartidas, 3 tramos (2 en el
// nivel intermedio) y una curva por tarjeta (sale vertical y se dobla), giro, ancho y alto al azar. El VS del juego
// (reemplazado) las trata igual que a las del juego: altura, corte, viento, pisadas, atlas propio.
//   x123 on | y123 densidad (x las del juego) | z123 curvatura | w123 nivel minimo (0 = cerca y medio, 1 = solo cerca)
struct DenseLevel { ID3D11Buffer* pos = nullptr; ID3D11Buffer* uv = nullptr; ID3D11Buffer* ib = nullptr; UINT cards = 0, vertsPerCard = 0, idxPerCard = 0; };
static DenseLevel s_dense[2]; static std::atomic<bool> s_denseBuilt{false}; static float s_denseCurv = -1.0f;
// (25/10 c) mallas para las parcelas del mod (celdas de 0.5 / 1 / 2 m): 2 tramos, raices repartidas en la celda entera y los
// desplazamientos de la hoja (ancho, inclinacion, curva) en metros reales: antes el VS escalaba toda la posicion por la celda y
// las hojas de 2 m quedaban tumbadas 4x
static DenseLevel s_denseExt[3];
static std::mutex s_denseMx;   // (20/10) la malla se arma una vez, bajo llave: el pasto se dibuja desde varios hilos (contextos diferidos)
static std::atomic<int> g_denseDraws{0};
static inline uint16_t F16(float v) {   // float -> half (sin NaN/inf)
    uint32_t x; memcpy(&x, &v, 4); uint32_t sgn = (x >> 16) & 0x8000; int32_t e = ((x >> 23) & 0xff) - 127 + 15; uint32_t m = x & 0x7fffff;
    if (e <= 0) { if (e < -10) return (uint16_t)sgn; m |= 0x800000; uint32_t sh = (uint32_t)(14 - e); return (uint16_t)(sgn | ((m + (1u << (sh - 1))) >> sh)); }
    if (e >= 31) return (uint16_t)(sgn | 0x7bff);
    return (uint16_t)(sgn | (e << 10) | (m >> 13));
}
static std::atomic<float> s_adapt{1.0f};   // (27/10 o) densidad adaptativa por FPS (fila 333)
static float s_adaptV[2] = { 1.0f, 1.0f };  // (08/11 z) densidad adaptativa guardada por vista: [0] lejos (x333 / y333), [1] cerca (x410 / y410)
// (03/12) adaptativa v3: parte del tope total de hojas 3D (gPad[5].z). Log 03/12 00:34-00:36: hojas 3D en el tope 819k = pasto de cerca
// 45-60 ms de 85-95 ms del cuadro; la v2 bajaba solo las tarjetas (x0.60), los FPS no se movian (11 -> 11) y se rendia ("el limite es
// otro"). Ahora en vistas cercanas baja primero las hojas 3D (hasta y410, que la v2 ignoraba con su piso fijo 0.6) y despues las tarjetas;
// el compute reparte el tope por turnos (primer plano primero), asi que se ralea primero el anillo y la media distancia
static std::atomic<float> s_bladeAd{1.0f};
static std::atomic<float> s_bladeEdge{0.0f}, s_bladeEdgeThr{0.0f};
static std::atomic<int> s_ggGnd{0};   // (15/12 tc7k1c) dibujos del pasto del juego con la copia del suelo (log)   // (15/12 tc7k1c) borde real de las hojas 3D (fila 648)
static float Halton(int i, int b) { float f = 1.0f, r = 0.0f; while (i > 0) { f /= b; r += f * (i % b); i /= b; } return r; }
static void DenseRelease() { auto rel = [](DenseLevel& L) { if (L.pos) L.pos->Release(); if (L.uv) L.uv->Release(); if (L.ib) L.ib->Release(); L = DenseLevel(); }; for (auto& L : s_dense) rel(L); for (auto& L : s_denseExt) rel(L); s_denseBuilt = false; }
static void BuildDense(float curv) {
    DenseRelease(); if (!g_dev.dev) return;
    const UINT kMaxCards = 9248;                       // hasta 2x las 4624 tarjetas del juego
    uint32_t rs = 0x9E3779B9u; auto rnd = [&]() { rs ^= rs << 13; rs ^= rs >> 17; rs ^= rs << 5; return (rs & 0xffffff) / 16777216.0f; };
    for (int lvl = 0; lvl < 5; lvl++) {
        // 0 / 1: las del juego (3 / 2 tramos, parcela de 0.5 m); 2 / 3 / 4: las del mod (2 tramos, celda de 0.5 / 1 / 2 m)
        // (26/10 d) niveles 1 / 2 del mod de 1 tramo: a <= 110 px/m la curva del vertice medio no llega a 0.3 px y costaba 1.3 M vertices en la camara de TV
        int segs = lvl == 0 ? 3 : (lvl >= 3 ? 1 : 2); UINT vpc = (UINT)(segs + 1) * 2, ipc = (UINT)segs * 6;
        float rootScale = lvl == 3 ? 2.0f : (lvl == 4 ? 4.0f : 1.0f);
        std::vector<float> pos; pos.reserve(kMaxCards * vpc * 3); std::vector<uint16_t> uv; uv.reserve(kMaxCards * vpc * 2); std::vector<uint32_t> ib; ib.reserve(kMaxCards * ipc);
        rs = 0x9E3779B9u + lvl * 7919;
        for (UINT i = 0; i < kMaxCards; i++) {
            // raiz: secuencia de Halton (bien repartida, sin grilla) con un poco de ruido; las primeras N son un subconjunto parejo
            float rx = ((Halton((int)i + 1, 2) - 0.5f) * 0.5f + (rnd() - 0.5f) * 0.004f) * rootScale, rz = ((Halton((int)i + 1, 3) - 0.5f) * 0.5f + (rnd() - 0.5f) * 0.004f) * rootScale;
            float yaw = rnd() * 6.2831853f, h = 0.058f * (0.8f + 0.35f * rnd()), w = 0.012f * (0.8f + 0.4f * rnd());
            float ba = rnd() * 6.2831853f, bend = curv * (0.15f + 0.3f * rnd());     // curva: hacia donde y cuanto (fraccion del alto)
            float ta = rnd() * 6.2831853f, tilt = 0.12f * rnd();                      // inclinacion leve de toda la tarjeta
            float sx = cosf(yaw) * w * 0.5f, sz = sinf(yaw) * w * 0.5f, bx = cosf(ba), bz = sinf(ba), tx = cosf(ta), tz = sinf(ta);
            UINT v0 = (UINT)pos.size() / 3;
            for (int k = 0; k <= segs; k++) {
                float t = (float)k / segs;
                float cx = rx + tx * tilt * h * t + bx * bend * h * t * t, cz = rz + tz * tilt * h * t + bz * bend * h * t * t;
                float cy = h * t * (1.0f - 0.35f * bend * t);                                        // la curva acorta un poco el alto
                float taper = 1.0f - 0.3f * t;
                pos.push_back(cx - sx * taper); pos.push_back(cy); pos.push_back(cz - sz * taper);
                pos.push_back(cx + sx * taper); pos.push_back(cy); pos.push_back(cz + sz * taper);
                float v = 0.995f - 0.985f * t;                                                       // raiz abajo del atlas, punta arriba
                uv.push_back(F16(0.0f)); uv.push_back(F16(v)); uv.push_back(F16(1.0f)); uv.push_back(F16(v));
            }
            for (int k = 0; k < segs; k++) { UINT a = v0 + k * 2, b = a + 1, c2 = a + 2, d = a + 3;
                ib.push_back(a); ib.push_back(b); ib.push_back(c2); ib.push_back(b); ib.push_back(d); ib.push_back(c2); }
        }
        DenseLevel& L = lvl < 2 ? s_dense[lvl] : s_denseExt[lvl - 2]; L.cards = kMaxCards; L.vertsPerCard = vpc; L.idxPerCard = ipc;
        D3D11_BUFFER_DESC d = {}; D3D11_SUBRESOURCE_DATA sd = {};
        d.Usage = D3D11_USAGE_IMMUTABLE; d.BindFlags = D3D11_BIND_VERTEX_BUFFER;
        d.ByteWidth = (UINT)(pos.size() * 4); sd.pSysMem = pos.data(); if (FAILED(g_dev.dev->CreateBuffer(&d, &sd, &L.pos))) { L.pos = nullptr; }
        d.ByteWidth = (UINT)(uv.size() * 2); sd.pSysMem = uv.data(); if (FAILED(g_dev.dev->CreateBuffer(&d, &sd, &L.uv))) { L.uv = nullptr; }
        d.BindFlags = D3D11_BIND_INDEX_BUFFER; d.ByteWidth = (UINT)(ib.size() * 4); sd.pSysMem = ib.data(); if (FAILED(g_dev.dev->CreateBuffer(&d, &sd, &L.ib))) { L.ib = nullptr; }
        if (!L.pos || !L.uv || !L.ib) { Log("pasto v4: no se pudo crear la malla del nivel %d", lvl); DenseRelease(); return; }
    }
    s_denseBuilt = true; s_denseCurv = curv;
    Log("pasto v4: mallas de manojos curvos listas (%u tarjetas x %u/%u indices, curvatura %.2f)", kMaxCards, s_dense[0].idxPerCard, s_dense[1].idxPerCard, curv);
}
// (01/01 u0pb22, Agustin: "el juego va tan trabado quelas animaciones parece que ni cargan xd"; "en repeticiones estaria bien cargar todo el pasto
// que se pueda ver en camara"; "y usar lods"; "un preset para cargar todo al maximo sin lods para probar si cambia mucho lo visual") FILA 917.
// x917 = 1: jugando, CANCHA PINTADA (sin hojas a mas de 20 m: las franjas, las matas y el desgaste los dibuja la base); en la repeticion y las
// cinematicas, NIVELES por tamano en pantalla hasta donde la hoja mide ~1.5 px. 2 = siempre como jugando (medir). 3 = como 1 y, con la repeticion EN
// PAUSA, todo al maximo sin niveles, con freno. 0 = como antes. g_cfg.live de las otras filas y el ini NO se tocan. El cambio lo decide que camara
// puso el juego (partido o repeticion) y la pausa, NUNCA el angulo, la altura o el zoom
enum { kPastoPropio = 0, kPastoJugar = 1, kPastoLod = 2, kPastoMax = 3 };
struct JugarVal { int m, r, c; float v; };
static const JugarVal kJugar[] = {
    // jugando (lo que quede a menos de 20 m, en tomas de pelota parada). Medido 01/01: lo que ahorra es 885 con 887
    { 1, 325, 3, 1.0f }, { 1, 61, 0, 1.0f }, { 1, 58, 0, 1.0f }, { 1, 885, 0, 1.0f }, { 1, 887, 0, 1.5f }, { 1, 887, 1, 2.0f }, { 1, 889, 2, 0.0f },
    // repeticion: capas a media distancia y lejos contadas con el alto real (sin eso 887 no actua); de cerca (887 w) sin tope, como siempre
    { 2, 325, 3, 1.0f }, { 2, 885, 0, 1.0f }, { 2, 887, 0, 1.5f }, { 2, 887, 1, 2.0f }, { 2, 887, 3, 0.0f }, { 2, 889, 2, 0.0f },
    // todo al maximo
    { 3, 61, 0, 4.0f }, { 3, 58, 0, 2.0f }, { 3, 885, 0, 0.0f }, { 3, 889, 2, 0.0f },
};
static const UINT kCartaCap = 16384;   // (02/01) tope de trozos de 16 matas (262 mil matas); simulado: hasta 7100 a 1080p, 9081 a 1440p y 12498 a 4K
static ID3D11VertexShader* s_cartaVS = nullptr; static ID3D11PixelShader* s_cartaPS = nullptr; static ID3D11Buffer* s_cartaIb = nullptr; static ID3D11ShaderResourceView* s_cartaSRV = nullptr; static const int kCartaNx = 56, kCartaNz = 37, kCartaMax = 480;   // celdas de 2 m
 static std::atomic<bool> s_cartaOk{false}; static std::atomic<int> s_cartaUse{0};
static std::atomic<int> s_jugar{0}; static std::atomic<float> s_maxTope{500000.0f};
static const float kPintaDist = 20.0f, kLodAnchoPx = 1.5f, kLodRelleno = 0.5f, kMaxThr = 100.0f, kMaxTope = 4.0e6f; static const int kMaxPart = 16; static const UINT kMaxPartN = 1024;
// se lee UNA vez por emision: el cambio nunca cae en la mitad de un dibujo
static int JugarOn() { return s_jugar.load(std::memory_order_relaxed); }
static float GV(int m, int r, int c) { if (m) for (const JugarVal& j : kJugar) if (j.m == m && j.r == r && j.c == c) return j.v; return g_cfg.live[r][c]; }
// limite en px/m: ahi la hoja de la tarjeta (12 mm x y59) mide kLodAnchoPx
static float PintaPx() { const float w = g_cfg.live[59][1] > 0.05f ? g_cfg.live[59][1] : 1.0f; return std::clamp(kLodAnchoPx / (0.012f * w), 30.0f, 250.0f); }
// (11/11 m) alto del pasto NATURAL (w296 en mm, 0 = 28) sobre los 60 mm que suponian las cuentas de tarjetas; 1 = artificial o sin v3
static float NatCutK() {
    if (g_cfg.live[104][0] < 0.5f || g_cfg.live[407][0] > 0.5f) return 1.0f;
    const float mm = GrassLive(296, 3);
    return (mm > 1.0f ? std::clamp(mm, 10.0f, 90.0f) : 28.0f) / 60.0f;
}
// (02/01 u0pb22) TARJETAS DE MATAS al jugar: alto medio de la mata (m, el del pasto natural con w296 / y104) y limite en px/m: ahi una mata de 12 cm mide 3 px de
// ancho y, ya con todo lo que puede crecer (2.2 veces), ~2.5 px de alto
static float CartaAlto() {
    const bool nat = g_cfg.live[104][0] > 0.5f && g_cfg.live[407][0] < 0.5f; const int ty = (int)(g_cfg.live[104][1] + 0.5f);
    const float k = nat ? NatCutK() * (ty == 2 ? 1.45f : (ty == 0 ? 0.9f : 1.0f)) : 0.75f; return std::clamp(0.058f * k, 0.025f, 0.075f);
}
// (02/01, Agustin: "el juego no hace esos calculos ... no es un calculo que se recargue dependiendo de otros factores zoom movimiento de camara") lugar
// y azar de cada mata, UNA vez: lista por celda en orden fijo (las primeras N siempre bien repartidas, secuencia R2): bajar la cantidad es cortarla
static bool CartaOnLine(float x, float z) {   // cal (medidas reglamentarias), con lugar para media tarjeta
    const float ax = fabsf(x), az = fabsf(z), e = 0.26f, r = sqrtf(x * x + z * z), s = sqrtf((ax - 41.5f) * (ax - 41.5f) + z * z);
    return (ax < 52.8f && fabsf(az - 34.0f) < e) || (az < 34.3f && (fabsf(ax - 52.5f) < e || ax < e)) || fabsf(r - 9.15f) < e || r < 0.4f
        || (ax > 35.8f && ax < 52.7f && fabsf(az - 20.16f) < e) || (az < 20.4f && fabsf(ax - 36.0f) < e)
        || (ax > 46.8f && ax < 52.7f && fabsf(az - 9.16f) < e) || (az < 9.4f && fabsf(ax - 47.0f) < e)
        || s < 0.4f || (ax < 36.3f && fabsf(s - 9.15f) < e) || fabsf(sqrtf((ax - 52.5f) * (ax - 52.5f) + (az - 34.0f) * (az - 34.0f)) - 1.0f) < e;
}
static ID3D11ShaderResourceView* CartaMatas() {
    std::vector<uint32_t> d((size_t)kCartaNx * kCartaNz * kCartaMax * 2); uint32_t seed = 0x9E3779B9u;
    auto rnd = [&seed]() { seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5; return seed; };
    size_t o = 0;
    for (int j = 0; j < kCartaNz; j++) for (int i = 0; i < kCartaNx; i++) {
        const double hx = rnd() / 4294967296.0, hz = rnd() / 4294967296.0; const float cx = -55.5f + (i + 0.5f) * 2.0f, cz = -37.0f + (j + 0.5f) * 2.0f;
        for (int k = 0; k < kCartaMax; k++) {
            double u = hx + (k + 1) * 0.7548776662466927, v = hz + (k + 1) * 0.5698402909980532; u -= floor(u); v -= floor(v);
            d[o++] = (uint32_t)(u * 65535.0) | ((uint32_t)(v * 65535.0) << 16);
            d[o++] = (rnd() >> 8) | (CartaOnLine(cx + ((float)u - 0.5f) * 2.0f, cz + ((float)v - 0.5f) * 2.0f) ? 1u << 24 : 0u);
        }
    }
    D3D11_BUFFER_DESC b = {}; b.ByteWidth = (UINT)(d.size() * 4); b.Usage = D3D11_USAGE_IMMUTABLE; b.BindFlags = D3D11_BIND_SHADER_RESOURCE; b.MiscFlags = D3D11_RESOURCE_MISC_BUFFER_STRUCTURED; b.StructureByteStride = 8;
    D3D11_SUBRESOURCE_DATA sd = { d.data(), 0, 0 }; ID3D11Buffer* buf = nullptr; if (FAILED(g_dev.dev->CreateBuffer(&b, &sd, &buf)) || !buf) return nullptr;
    D3D11_SHADER_RESOURCE_VIEW_DESC v = {}; v.Format = DXGI_FORMAT_UNKNOWN; v.ViewDimension = D3D11_SRV_DIMENSION_BUFFER; v.Buffer.NumElements = (UINT)(d.size() / 2);
    ID3D11ShaderResourceView* s = nullptr; if (FAILED(g_dev.dev->CreateShaderResourceView(buf, &v, &s))) s = nullptr;
    buf->Release(); return s;
}
static float CartaPx() { return 40.0f; }   // (02/01) antes 25: por debajo de ~40 px/m la mata ya no suma nada visible (pes_grass_carta_vs, calm) y solo costaba
// (11/11 n, usuarios: "the grass blades has to get thinner"; Agustin: "y una mayor cantidad si pasa eso") w425 = ancho de las hojas del
// natural de cerca (hojas 3D y el ancho de cerca de las tarjetas; 0 / sin la linea = 1). Mas finas = mas tarjetas de cerca y mas hojas 3D (x 1 / ancho)
static float NatWidth() {
    if (g_cfg.live[104][0] < 0.5f || g_cfg.live[407][0] > 0.5f) return 1.0f;
    const float w = GrassLive(425, 3);
    return w > 0.05f ? std::clamp(w, 0.4f, 1.5f) : 1.0f;
}
static float BladeAmtEff() {   // cantidad de hojas 3D (z408) / ancho: con hojas mas finas, mas hojas para tapar igual
    const float amt = g_cfg.live[408][2] > 0.05f ? std::clamp(g_cfg.live[408][2], 0.1f, 3.0f) : 1.0f;
    return amt / NatWidth();
}
// (11/11 m) y403 = relleno del atlas bajo las hojas 3D (solo con las hojas 3D del natural prendidas: x104, x407 0, z412 0, z410)
static float NatFill() {
    const bool on = g_cfg.live[104][0] > 0.5f && g_cfg.live[407][0] < 0.5f && GrassLive(412, 2) < 0.5f && GrassLive(410, 2) > 0.5f;
    return on ? std::clamp(GrassLive(403, 1), 0.0f, 1.0f) : 0.0f;
}
// decide si este dibujo del juego se cambia por la malla propia; llena 'out' (con referencias) y devuelve true
static bool DensePick(UINT count, LodIA* out) {
    // (20/10) pasto v5 (x139): usa los manojos curvos del v4 aunque el v4 este apagado (densidad 1.25, curvatura 0.6)
    if (JugarOn() == kPastoJugar) return false;   // (01/01) jugando, sin la malla densa
    float P[4] = { g_cfg.live[123][0], g_cfg.live[123][1], g_cfg.live[123][2], g_cfg.live[123][3] };
    if (P[0] < 0.5f) { if (g_cfg.live[139][0] < 0.5f) return false; P[1] = 1.25f; P[2] = 0.6f; P[3] = 0.0f; }
    float curv = std::clamp(P[2], 0.0f, 1.5f);
    if (!s_denseBuilt.load() || fabsf(curv - s_denseCurv) > 0.01f) {
        // solo un hilo arma; los demas no esperan (dibujan las tarjetas del juego este cuadro). Un cambio de curvatura
        // reconstruye solo cuando nadie esta usando la malla: se arma en buffers nuevos y se cambian bajo la llave.
        std::unique_lock<std::mutex> lk(s_denseMx, std::try_to_lock);
        if (!lk.owns_lock()) return false;
        if (!s_denseBuilt.load() || fabsf(curv - s_denseCurv) > 0.01f) BuildDense(curv);
        if (!s_denseBuilt.load()) return false;
    }
    std::lock_guard<std::mutex> lk2(s_denseMx);   // AddRef de la malla bajo la llave (no se libera a mitad de camino)
    if (!s_denseBuilt.load()) return false;
    int lvl; if (count >= 20000) lvl = 0; else if (count >= 8000 && P[3] < 0.5f) lvl = 1; else return false;
    UINT gameCards = count / 6; float dens = P[1] > 0.05f ? std::clamp(P[1], 0.25f, 2.0f) : 1.0f;
    {   // (25/10 c) con el pasto del mod prendido, el lado del juego sigue a Calidad (x61) y Densidad (x58) como el del mod (empalme parejo en 240 px/m)
        if (g_cfg.live[58][3] > 0.5f) { static const float cMulQ[5] = { 0.6f, 1.0f, 1.4f, 1.8f, 2.4f }; const int jg = JugarOn(); int q = std::clamp((int)(GV(jg, 61, 0) + 0.5f), 0, 4);
            float d58 = GV(jg, 58, 0) > 0.05f ? std::clamp(GV(jg, 58, 0), 0.3f, 2.0f) : 1.0f; dens = std::clamp(dens * cMulQ[q] * d58, 0.25f, 2.0f); }
    }
    {   // (11/11 m, Agustin: "al ser mas corto se pierde la cantidad de hojas, asi como se ve la textura del pasto del piso") el natural de
        // 28 mm (w296) deja las tarjetas del juego a la mitad del alto de antes: mas tarjetas (hasta x1.6) y x1.15 con el relleno de y403
        // (debajo de las hojas 3D las tarjetas quedan mas bajas). Tope: 2x las del juego (las 9248 de la malla)
        const float K = NatCutK();
        if (K < 0.999f) { float f = (std::min)(powf(K, -0.6f), 1.6f); if (NatFill() > 0.001f) f *= 1.0f + 0.15f * NatFill(); dens = (std::min)(dens * f, 2.0f); }
    }
    UINT cards = (std::min)((UINT)(gameCards * dens + 0.5f), s_dense[lvl].cards); if (cards < 16) return false;
    DenseLevel& L = s_dense[lvl];
    *out = LodIA();
    out->vb[0] = L.pos; out->stride[0] = 12; out->offset[0] = 0;
    out->vb[3] = L.uv; out->stride[3] = 4; out->offset[3] = 0;
    out->ib = L.ib; out->ibFmt = DXGI_FORMAT_R32_UINT; out->ibOff = 0;
    out->count = cards * L.idxPerCard; out->start = 0; out->base = 0;
    out->AddRefAll(); g_denseDraws++;
    return true;
}
void GrassDenseReset() { DenseRelease(); }

// ---------------------------------------------------------------- pasto v3 (25/10): estado del dibujo de pasto del juego
// Todo lo que hace falta para dibujar hojas con el VS 498b + PS 18af desde otro dibujo (la base de la cancha). Los
// cbuffers del juego pueden ser ventanas de un buffer grande que cambia de lugar cada cuadro: cb0 y cb4 del VS y cb0 del
// PS se copian a buffers propios al capturar; cb2 (escena) se toma del dibujo desde el que se emite (misma camara).
struct GrassState {
    const ShaderEntry* vsE = nullptr; const ShaderEntry* psE = nullptr; ID3D11VertexShader* vs = nullptr; ID3D11PixelShader* ps = nullptr;
    ID3D11InputLayout* il = nullptr; D3D11_PRIMITIVE_TOPOLOGY topo = D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST;
    ID3D11Buffer* vb[4] = {}; UINT stride[4] = {}, voff[4] = {}; ID3D11Buffer* ib = nullptr; DXGI_FORMAT ibFmt = DXGI_FORMAT_R16_UINT; UINT ibOff = 0;
    ID3D11Buffer* vsCb0 = nullptr; UINT vsCb0F = 0, vsCb0N = 0; ID3D11Buffer* vsCb4 = nullptr; UINT vsCb4F = 0, vsCb4N = 0;
    ID3D11Buffer* psCb0 = nullptr; UINT psCb0F = 0, psCb0N = 0;
    ID3D11ShaderResourceView* vsSrv[7] = {}; ID3D11SamplerState* vsSmp[2] = {};
    ID3D11ShaderResourceView* psSrv = nullptr; ID3D11SamplerState* psSmp = nullptr;
    ID3D11BlendState* bs = nullptr; float bf[4] = { 1, 1, 1, 1 }; UINT bmask = 0xffffffff; ID3D11DepthStencilState* dss = nullptr; UINT sref = 0; ID3D11RasterizerState* rs = nullptr;
    bool valid = false;
    template<class F> void ForEach(F f) {
        f((IUnknown*)vs); f((IUnknown*)ps); f((IUnknown*)il); for (auto* b : vb) f((IUnknown*)b); f((IUnknown*)ib);
        f((IUnknown*)vsCb0); f((IUnknown*)vsCb4); f((IUnknown*)psCb0); for (auto* v : vsSrv) f((IUnknown*)v); for (auto* s : vsSmp) f((IUnknown*)s);
        f((IUnknown*)psSrv); f((IUnknown*)psSmp); f((IUnknown*)bs); f((IUnknown*)dss); f((IUnknown*)rs);
    }
    void AddRefAll() { ForEach([](IUnknown* p) { if (p) p->AddRef(); }); }
    void Release() { ForEach([](IUnknown* p) { if (p) p->Release(); }); *this = GrassState(); }
};
static std::mutex s_stMx; static GrassState s_state;        // ultimo estado visto del dibujo de pasto del juego
static std::atomic<int> s_startSt{0};   // (24/12) x889: estado propio para el partido: 0 = nada, 1 = armandose en otro hilo, 2 = listo, 3 = no se pudo / ya no hace falta
static std::atomic<int> s_capPres{-1};                      // Present en el que se guardo (edad del estado para la sombra plana t5)
static std::atomic<int> s_t5Same{0}, s_t5Diff{0};           // (26/10 d) la textura de sombra plana (t5) del dibujo vivo vs la guardada
// copias propias de los cbuffers del juego (ventanas): cb0 del VS (3 float4), cb4 del VS (5 float4), cb0 del PS (5 float4)
static ID3D11Buffer* s_cpVs0 = nullptr; static ID3D11Buffer* s_cpVs4 = nullptr; static ID3D11Buffer* s_cpPs0 = nullptr;
static ID3D11Buffer* s_cpVs2 = nullptr;   // copia de la escena del VS (b2) del dibujo de la base, para emitir despues con la misma camara
// compute: lista de parcelas en la GPU
static ID3D11ComputeShader* s_cs = nullptr; static bool s_csTried = false;
// (2/11) w325 prepasada de profundidad: PS solo-profundidad (shaders\pes_grass_depth_ps.hlsl, mismo recorte por alfa que 18afff) y
// variante del estado de profundidad con LESS_EQUAL para la segunda pasada (la hoja ya escrita pasa con igual profundidad)
static ID3D11PixelShader* s_depthPS = nullptr; static bool s_depthTried = false;
// (14/11, paso 2 del plan) variante del PS de las hojas (18afff con PES_BLADE3D = 1) para la pasada de color de las hojas 3D (ranuras 18 / 19)
static ID3D11PixelShader* s_blade3dPS = nullptr; static bool s_blade3dTried = false;
// (08/12 mlg551) variantes con [earlydepthstencil] para la pasada de color que sigue a la prepasada (tarjetas y hojas 3D)
static ID3D11PixelShader* s_cardsEzPS = nullptr; static ID3D11PixelShader* s_blade3dEzPS = nullptr; static bool s_ezTried = false;
static std::atomic<int> s_ezUse{0};
struct PreDss { ID3D11DepthStencilState *src = nullptr, *out = nullptr; }; static PreDss s_preD[4]; static int s_preNext = 0; static std::mutex s_preMx;
static ID3D11DepthStencilState* PrepassDSS2(ID3D11DepthStencilState* cur) {   // devuelve con referencia (o nullptr = usar el mismo)
    if (!g_dev.dev) return nullptr;
    std::lock_guard<std::mutex> lk(s_preMx);
    D3D11_DEPTH_STENCIL_DESC d = {};
    if (cur) cur->GetDesc(&d); else { d.DepthEnable = TRUE; d.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ALL; d.DepthFunc = D3D11_COMPARISON_LESS; d.StencilReadMask = d.StencilWriteMask = 0xff; }
    // (14/11) su log: las hojas usan GREATER_EQUAL (func 7, profundidad invertida); antes esto devolvia nullptr y la segunda pasada seguia
    // con el estado de la prepasada (escribiendo profundidad): ahora los _EQUAL tambien pasan y solo se les saca la escritura
    if (d.DepthFunc == D3D11_COMPARISON_LESS) d.DepthFunc = D3D11_COMPARISON_LESS_EQUAL;
    else if (d.DepthFunc == D3D11_COMPARISON_GREATER) d.DepthFunc = D3D11_COMPARISON_GREATER_EQUAL;
    else if (d.DepthFunc != D3D11_COMPARISON_LESS_EQUAL && d.DepthFunc != D3D11_COMPARISON_GREATER_EQUAL && d.DepthFunc != D3D11_COMPARISON_EQUAL) return nullptr;
    // (14/11, prueba de Agustin: de cerca 18afff = 91 de 106 ms) la segunda pasada ya NO escribe profundidad: la prepasada la dejo escrita
    // con el mismo VS y el mismo recorte. 18afff tiene discard, y un PS con discard que escribe profundidad (o stencil) obliga a la placa a
    // probar la profundidad DESPUES del PS: cada capa de hojas tapada se sombreaba entera igual. Sin escritura, la prueba va antes del PS
    // y solo se sombrea la hoja de adelante. El stencil tampoco se escribe de nuevo si sus operaciones son KEEP / REPLACE (la prepasada ya
    // lo dejo con el mismo valor); con INCR / DECR / INVERT se deja como estaba (escribir dos veces cambiaria el resultado)
    d.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ZERO;
    if (d.StencilEnable) {
        auto sOk = [](D3D11_STENCIL_OP o) { return o == D3D11_STENCIL_OP_KEEP || o == D3D11_STENCIL_OP_REPLACE; };
        auto fOk = [&](const D3D11_DEPTH_STENCILOP_DESC& f) { return sOk(f.StencilFailOp) && sOk(f.StencilDepthFailOp) && sOk(f.StencilPassOp); };
        if (fOk(d.FrontFace) && fOk(d.BackFace)) d.StencilWriteMask = 0;
    }
    // (08/11) cache por descripcion (statecache.cpp): antes un anillo de 4 que soltaba y recreaba estados por dibujo
    ID3D11DepthStencilState* n = CachedDSS(d); if (!n) return nullptr;
    n->AddRef(); return n;
}
static ID3D11Buffer* s_cullCb = nullptr;
static ID3D11Buffer* s_instG = nullptr; static ID3D11ShaderResourceView* s_instGSRV = nullptr; static ID3D11UnorderedAccessView* s_instGUAV = nullptr;
static ID3D11Buffer* s_count = nullptr; static ID3D11UnorderedAccessView* s_countUAV = nullptr;
static ID3D11Buffer* s_args = nullptr; static ID3D11UnorderedAccessView* s_argsUAV = nullptr;
// (26/10 d) reclamo del cuadro en la GPU: 96 B (u3). [0] emisiones ejecutadas desde el ultimo Present, [1..18] instancias por ranura de la
// emision que dibujo, [19] _m11 de su camara, [20..22] ojo. Se copia a un staging y se pone en cero en el contexto inmediato en cada Present:
// lo que se lee 3 cuadros despues es la verdad del cuadro ejecutado (los staging viejos se copiaban dentro de la lista diferida y el Map sin
// espera devolvia datos viejos)
static const int kClaimStages = 6;
static ID3D11Buffer* s_claim = nullptr; static ID3D11UnorderedAccessView* s_claimUAV = nullptr;
static ID3D11Buffer* s_claimStage[kClaimStages] = {}; static int s_claimTag[kClaimStages] = { -1, -1, -1, -1, -1, -1 };
static std::atomic<int> s_emitBase{0}, s_emitGame{0};   // emisiones por origen (para el log)
static std::atomic<int> s_ballStale1{0}, s_ballStaleN{0}, s_capEarly{0};   // (13/11 tanda 2) D10: emisiones desde la base con la pelota de hace 1-2 / mas Presents, capturas tempranas (log)
// (27/10 l) tanda 9a: con que estados salieron las hojas (log cada 3 s): stencil de la base, RT4 sin escribir, color del suelo (copia de RT0),
// sin ninguno (RT4 = 0: la hoja pierde la luz difusa del estadio); y dibujos del pasto del juego que no emitieron por no tener la base debajo (x299)
static std::atomic<int> s_emitSt{0}, s_emitRt4{0}, s_emitSnap{0}, s_emitBare{0}, s_skipNoBase{0};
// (02/12 c) x299 tambien con y290 = 0: Present en que se vio la base de la cancha en el G-buffer, Present de la ultima emision desde la base que
// salio bien y Present desde el que el pasto del juego espera a la base sin que la base emita (-1 = no espera)
static std::atomic<int> s_baseSeenPres{-100000}, s_baseEmitPres{-100000}, s_baseWaitPres{-1};
static bool BaseWillEmit() {
    const int f = s_frame.load();
    if (f - s_baseSeenPres.load() > 3) { s_baseWaitPres = -1; return false; }   // la base no se dibuja en estas camaras: emite el pasto del juego
    if (f - s_baseEmitPres.load() <= 3) { s_baseWaitPres = -1; return true; }    // la base viene emitiendo
    int w = s_baseWaitPres.load(); if (w < 0) { s_baseWaitPres = f; return true; }
    return f - w <= 6;   // la base se ve pero no emite desde hace 6 Presents: como antes (no se pierde el pasto)
}
// (25/10 b) copia propia de la escena (cb2 del VS, 21 float4) para el compute: se copia en la GPU desde la ventana que el juego
// tiene puesta (offset en constantes) en vez de enlazar el buffer del juego con offset al CS.
static ID3D11Buffer* s_sceneCb = nullptr;
static std::atomic<int> s_skipNoPs{0};   // dibujos del pasto del juego sin el PS de hojas (prepasada de profundidad / sombras): no se emite ahi
static std::atomic<int> s_offPass{0}; static UINT s_offW = 0, s_offH = 0, s_offRtv = 0;   // (26/10 d) dibujos del pasto del juego en pasadas de otro tamano (sombras): tamano del DSV
static float s_camM11 = 0, s_camEye[3] = { 0, 0, 0 }; static UINT s_cb2Off = 0, s_cb2N = 0, s_cb2Bytes = 0;
// en cada Present. Partido en vivo = camara del partido con el reloj del partido andando. Con el reloj quieto (pausa, pelota parada) sigue lo que
// habia mientras la camara este donde estaba; si salta a otro lado (cinematica), valores de Agustin. Repeticion: camara o visor de repeticiones
extern std::atomic<unsigned long long> g_replayMoveMs; static float BladeEdgePx();
static void JugarPub(int md) {   // en GrassFrameBoundary, antes de subir t120: shaders y compute ven el mismo modo en el mismo cuadro
    s_jugar.store(md); float* P = g_cfg.live[917]; const bool on = g_cfg.live[58][3] > 0.5f;
    const bool ca = s_cartaOk.load();   // y917 = 1: tarjetas de matas (la base va pintada debajo de ellas); 20 = sin sus shaders, hojas hasta 20 m
    P[1] = on && md == kPastoJugar ? (ca ? 1.0f : kPintaDist) : 0.0f; P[2] = on && md == kPastoMax ? kMaxThr : 0.0f; P[3] = on && (md == kPastoJugar || md == kPastoLod) ? (ca && md == kPastoJugar ? CartaPx() : PintaPx()) : 0.0f;
}
// freno de 'todo al maximo': el tope de hojas crece de a 1.4 veces mientras el cuadro va bien; un cuadro de mas de 400 ms lo apaga hasta que x917 cambie
static bool MaxOk(bool want) {
    static bool was = false, latch = false; static int n = 0; static double last = 0.0, sum = 0.0;
    if ((int)(g_cfg.live[917][0] + 0.5f) != 3) latch = false;
    const double t = Now(), dt = t - last; last = t;
    if (!want || latch) { if (was) Log("pasto todo al maximo (917): apagado"); was = false; return false; }
    if (!was) { was = true; n = 0; sum = 0.0; s_maxTope.store(500000.0f); Log("pasto todo al maximo (917): prendido en pausa, tope inicial 500000 hojas 3D"); return true; }
    n++; sum += dt;
    if (n > 2 && dt > 0.4) { latch = true; was = false; Log("pasto todo al maximo (917): FRENO, un cuadro de %.0f ms con tope %.0f hojas; apagado hasta volver a poner x917", dt * 1000.0, s_maxTope.load()); return false; }
    if (n % 6 == 0) { const double av = sum / 6.0; sum = 0.0; const float T = s_maxTope.load();
        if (av < 0.28 && T < kMaxTope) s_maxTope.store((std::min)(T * 1.4f, kMaxTope));
        static int nl = 0; if (nl++ < 400 && (n <= 60 || n % 60 == 0)) Log("pasto todo al maximo (917): cuadro %.0f ms, tope %.0f hojas 3D, pedidas %d, llegan hasta %.0f px/m", av * 1000.0, T, s_bladeSum.load(), BladeEdgePx()); }
    return true;
}
static void JugarTick() {
    const int m = (int)(g_cfg.live[917][0] + 0.5f); static bool on = false; static int md0 = 0;
    if (m < 1 || m == 2 || m > 3) { on = false; MaxOk(false); md0 = m == 2 ? kPastoJugar : kPastoPropio; JugarPub(md0); return; }
    static int tick = -1, quiet = 999, back = 0; static unsigned vis = 0; static bool haveEye = false; static float eye[3] = {};
    const int tk = g_simTick.load(std::memory_order_relaxed); const unsigned v = ReplayViewerTicks(); const int cam = CamPluginTipo();
    const bool viewer = v != vis; vis = v;
    const bool moved = tk >= 0 && tk != tick; tick = tk; quiet = moved ? 0 : (std::min)(quiet + 1, 999);
    if (tk < 0) haveEye = false;   // fuera del partido
    const bool was = on; const char* why = "";
    if (viewer || cam == 3) { on = false; back = 30; why = "repeticion"; }
    else if (FreeCamActive()) { on = false; why = "camara libre"; }
    else if (cam == 2) { on = true; why = "pelota parada"; }
    else {
        const float dx = s_camEye[0] - eye[0], dy = s_camEye[1] - eye[1], dz = s_camEye[2] - eye[2];
        const bool same = haveEye && dx * dx + dy * dy + dz * dz < 36.0f;
        if (cam == 1 && (quiet < 4 || back > 0)) { on = true; why = back > 0 ? "vuelve de la repeticion" : "partido"; }   // la posicion leida de la GPU llega 2-3 cuadros tarde
        else if (quiet >= 4 && !same) { on = false; why = "otra camara con el partido detenido"; }
        else if (cam == 1 && same) { on = true; why = "partido detenido, misma camara"; }
        if (back > 0) back--;
        if (cam == 1 && moved && back == 0) { memcpy(eye, s_camEye, sizeof eye); haveEye = true; }
    }
    int md = on ? kPastoJugar : ((tk >= 0 || viewer || back > 0 || cam == 3) ? kPastoLod : kPastoPropio);
    // pausa de la repeticion: el visor sigue llamando y el cursor quieto hace medio segundo (o la pausa de la camara libre)
    const unsigned long long mv = g_replayMoveMs.load(std::memory_order_relaxed); const FreeCamPadInfo fp = FreeCamPadState();
    static int still = 0; const bool quietR = (viewer || (back > 20 && md == md0)) && mv != 0 && (GetTickCount64() - mv > 500 || (FreeCamActive() && fp.paused && !fp.advancing));
    still = quietR ? (std::min)(still + 1, 999) : 0;
    if (MaxOk(m == 3 && md == kPastoLod && still >= 4)) md = kPastoMax;
    JugarPub(md); md0 = md;
    if (on != was) { static int n = 0; if (n++ < 200) Log("pasto para jugar (917): %s (%s; camara %d, tick %d)", on ? "cancha pintada" : "niveles de repeticion o valores propios", why, cam, tk); }
}
// (26/10 d) x63 latcheado: 1 = el mod no esta dibujando (el VS deja el pasto del juego). Antes se calculaba por cuadro con etiquetas
// de grabacion y oscilaba (cuadros sueltos con el pasto denso del juego sin cortar + DensePick); ahora sale de lo ejecutado en la GPU
// con histeresis: 6 cuadros leidos sin emision -> 1, 4 cuadros con emision -> 0
static std::atomic<bool> s_missing{true}; static int s_zeroRun = 0, s_okRun = 0, s_framesNoGrass = 0;
// (1/11) medidor de GPU del pasto del mod: por emision, marcas de tiempo antes del compute, despues, y al cerrar cada nivel (ranuras 0-5 /
// 6-11 / 12-17). Las consultas se graban en el contexto que emite (diferido o no) y se leen en el inmediato 3 Presents despues, sin esperar.
// Da los ms reales de GPU de cada nivel: con eso se ve cuanto gana cada paso de la optimizacion (shader liviano de lejos, prepasada, Hi-Z).
static const int kTimers = 8;
// (07/12 mlg551) ts[5] fin de la prepasada de profundidad, ts[6] / ts[7] antes / despues de las hojas 3D en la pasada de color:
// separa lo que cuesta recortar por alfa (prepasada) de lo que cuesta pintar (PS completo) y de las hojas 3D
struct GpuTimer { ID3D11Query* dis = nullptr; ID3D11Query* ts[8] = {}; std::atomic<int> tag{-1}; };   // tag: -1 libre, >= 0 cuadro en que se grabo
static GpuTimer s_tm[kTimers];
static double s_tmSum[4] = {}, s_tmMax[4] = {}, s_tmXSum[2] = {}, s_tmXMax[2] = {}; static int s_tmN = 0, s_tmDisjoint = 0, s_tmLost = 0;   // compute, nivel 0, 1, 2 (ms)
static std::atomic<int> s_tmState{0};   // 0 sin crear, 1 listas, 2 fallaron (sin medidor)
static std::atomic<float> s_grassMsEma{-1.0f};   // (13/11) ms de GPU del pasto por emision (compute + 3 niveles), promedio movil: lo usa la adaptativa v2
static std::atomic<bool> s_adaptTm{false};       // (13/11) la adaptativa v2 necesita los tiempos aunque el registro (w58) este apagado
static std::mutex s_tmMx;
static bool TimersReady() {   // (1/11 b) bajo llave y todo-o-nada: GrassEmit corre desde varios hilos; antes otro hilo podia tomar un juego a medio crear (End sobre null)
    int st = s_tmState.load(); if (st) return st == 1;
    std::lock_guard<std::mutex> lk(s_tmMx);
    if (s_tmState.load()) return s_tmState.load() == 1;
    D3D11_QUERY_DESC qd = {}; bool ok = g_dev.dev != nullptr;
    for (auto& t : s_tm) { if (!ok) break;
        qd.Query = D3D11_QUERY_TIMESTAMP_DISJOINT; if (FAILED(g_dev.dev->CreateQuery(&qd, &t.dis))) { t.dis = nullptr; ok = false; }
        qd.Query = D3D11_QUERY_TIMESTAMP; for (auto& q : t.ts) if (ok && FAILED(g_dev.dev->CreateQuery(&qd, &q))) { q = nullptr; ok = false; }
    }
    if (!ok) { for (auto& t : s_tm) { if (t.dis) t.dis->Release(); t.dis = nullptr; for (auto& q : t.ts) { if (q) q->Release(); q = nullptr; } } Log("pasto GPU: no se pudieron crear las consultas de tiempo (sin medidor)"); }
    s_tmState.store(ok ? 1 : 2);
    return ok;
}
static GpuTimer* TimerClaim(int frame) {
    for (auto& t : s_tm) { int e = -1; if (t.tag.compare_exchange_strong(e, frame)) {
        { bool bad = !t.dis; for (auto* q : t.ts) if (!q) bad = true; if (bad) { t.tag = -1; return nullptr; } }   // (1/11 b) nunca End/Begin sobre una consulta nula (cierre 19:27 PC: d3d11 del sistema con rdx = 0)
        return &t; } }
    return nullptr;
}
static std::atomic<float> s_farK{1.0f}, s_farMs{-1.0f}; static std::atomic<int> s_farN{0};   // (24/12) z889: parte de las capas de lejos que entra en el presupuesto, ms medidos en la camara de juego
float GrassFarBudget(float* ms) { if (ms) *ms = s_farMs.load(); return s_farK.load(); }
static void TimersRead(int f) {   // contexto inmediato
    for (auto& t : s_tm) { int tg = t.tag.load(); if (tg < 0 || tg > f - 3) continue;
        if (f - tg > 90) { t.tag = -1; s_tmLost++; continue; }   // lista diferida que nunca se ejecuto
        D3D11_QUERY_DATA_TIMESTAMP_DISJOINT d = {}; HRESULT hr = g_dev.imm->GetData(t.dis, &d, sizeof d, D3D11_ASYNC_GETDATA_DONOTFLUSH);
        if (hr != S_OK) continue;
        UINT64 v[8] = {}; bool all = true;
        for (int i = 0; i < 8 && all; i++) if (g_dev.imm->GetData(t.ts[i], &v[i], 8, D3D11_ASYNC_GETDATA_DONOTFLUSH) != S_OK) all = false;
        if (!all) continue;
        t.tag = -1;
        if (d.Disjoint || d.Frequency == 0) { s_tmDisjoint++; continue; }
        double tot = 0.0;
        for (int i = 0; i < 4; i++) { double ms = v[i + 1] >= v[i] ? (double)(v[i + 1] - v[i]) * 1000.0 / (double)d.Frequency : 0.0; s_tmSum[i] += ms; if (ms > s_tmMax[i]) s_tmMax[i] = ms; tot += ms; }
        { auto dms = [&](int a, int b) { return v[b] >= v[a] ? (double)(v[b] - v[a]) * 1000.0 / (double)d.Frequency : 0.0; };
          const double x[2] = { dms(1, 5), dms(6, 7) };   // prepasada (todos sus niveles), hojas 3D en la pasada de color
          for (int k = 0; k < 2; k++) { s_tmXSum[k] += x[k]; if (x[k] > s_tmXMax[k]) s_tmXMax[k] = x[k]; } }
        { const float e = s_grassMsEma.load(); s_grassMsEma.store(e < 0.0f ? (float)tot : e + ((float)tot - e) * 0.2f); }
        s_tmN++;
        // (24/12) z889 PRESUPUESTO del pasto en la camara de juego (ms de GPU): camara alta y casi nada en el nivel de cerca. Si se pasa, van menos
        // capas de lejos; vuelve de a poco y solo con margen (si no, la cantidad iria y vendria). Cada medida la mueve como mucho 4 %
        { auto dms = [&](int a, int b) { return v[b] >= v[a] ? (double)(v[b] - v[a]) * 1000.0 / (double)d.Frequency : 0.0; };
          const float B = GV(JugarOn(), 889, 2);
          if (B < 0.5f) s_farK.store(1.0f);
          else if (s_camEye[1] > 6.0f && dms(5, 2) < 0.6) {
              const float e = s_farMs.load(), m = e < 0.0f ? (float)tot : e + ((float)tot - e) * 0.15f; s_farMs.store(m);
              float k = s_farK.load();
              if (m > B * 1.05f) k *= (std::max)(0.96f, B / m); else if (m < B * 0.80f && k < 1.0f) k *= 1.01f;
              s_farK.store(std::clamp(k, 0.35f, 1.0f)); s_farN++;
          } }
    }
}

// (2/11) la creacion perezosa corria SIN llave desde varios hilos de grabacion a la vez (GrassOnBaseDraw por dibujo de la base, CaptureState,
// GrassEmit): dos hilos podian crear el mismo buffer dos veces y publicar la vista de uno con el buffer del otro (la CPU ponia en cero /
// copiaba un buffer y el CS escribia otro): contadores que nunca vuelven a cero (ranuras llenas en 8192 exactos, parcelas crecientes, 2 FPS)
// o reclamo del cuadro siempre 0 (parcelas 0, x63 1) durante toda la sesion. Ahora: una sola llave, cada par buffer + vista se arma en
// locales y se publica junto, y al final se comprueba que cada vista apunte a su buffer.
static std::mutex s_gpuMx; static std::atomic<bool> s_gpuReady{false};
static bool UavOf(ID3D11UnorderedAccessView* u, ID3D11Buffer* b) { if (!u || !b) return false; ID3D11Resource* r = nullptr; u->GetResource(&r); bool ok = r == b; if (r) r->Release(); return ok; }
static bool SrvOf(ID3D11ShaderResourceView* v, ID3D11Buffer* b) { if (!v || !b) return false; ID3D11Resource* r = nullptr; v->GetResource(&r); bool ok = r == b; if (r) r->Release(); return ok; }
static bool EnsureGPU() {
    if (s_gpuReady.load(std::memory_order_acquire)) return true;
    if (!g_dev.dev) return false;
    std::lock_guard<std::mutex> lk(s_gpuMx);
    if (s_gpuReady.load(std::memory_order_relaxed)) return true;
    if (!s_csTried) {
        s_csTried = true;
        if (ID3DBlob* b = CompileNamedShader(L"pes_grass_cull_cs.hlsl", "cs_5_0")) {
            if (FAILED(g_dev.dev->CreateComputeShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_cs))) s_cs = nullptr;
            b->Release();
        }
        Log("pasto v3: %s", s_cs ? "compute de parcelas listo" : "no se pudo compilar shaders\\pes_grass_cull_cs.hlsl (ver Errores)");
    }
    if (!s_cs) return false;
    if (!s_depthTried) {
        s_depthTried = true;
        if (ID3DBlob* b = CompileNamedShader(L"pes_grass_depth_ps.hlsl", "ps_5_0")) {
            if (FAILED(g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_depthPS))) s_depthPS = nullptr;
            b->Release();
        }
        Log("pasto v3: %s", s_depthPS ? "PS de la prepasada de profundidad listo (w325)" : "sin PS de prepasada (shaders\\pes_grass_depth_ps.hlsl no compilo: ver Errores); w325 sin efecto");
    }
    if (!s_blade3dTried) {
        s_blade3dTried = true;
        if (ID3DBlob* b = CompileNamedShader(L"pes_grass_blade3d_ps.hlsl", "ps_5_0")) {
            if (FAILED(g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_blade3dPS))) s_blade3dPS = nullptr;
            b->Release();
        }
        Log("pasto: %s", s_blade3dPS ? "variante de las hojas 3D lista (paso 2: PS 18afff sin el atlas de tarjetas en las hojas 3D)" : "sin variante de las hojas 3D (shaders\\pes_grass_blade3d_ps.hlsl no esta o no compilo): las hojas 3D siguen con 18afff");
    }
    { static bool tried = false; if (!tried) {   // (02/01) fila 917 jugando
        tried = true;
        if (ID3DBlob* b = CompileNamedShader(L"pes_grass_carta_vs.hlsl", "vs_5_0")) { if (FAILED(g_dev.dev->CreateVertexShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_cartaVS))) s_cartaVS = nullptr; b->Release(); }
        if (ID3DBlob* b = CompileNamedShader(L"pes_grass_carta_ps.hlsl", "ps_5_0")) { if (FAILED(g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_cartaPS))) s_cartaPS = nullptr; b->Release(); }
        uint16_t ib[16 * 2 * 6]; for (int q = 0; q < 32; q++) { const uint16_t v = (uint16_t)(q * 4), t[6] = { v, (uint16_t)(v + 1), (uint16_t)(v + 2), (uint16_t)(v + 1), (uint16_t)(v + 3), (uint16_t)(v + 2) }; memcpy(ib + q * 6, t, sizeof t); }
        D3D11_BUFFER_DESC d = {}; d.ByteWidth = sizeof ib; d.Usage = D3D11_USAGE_IMMUTABLE; d.BindFlags = D3D11_BIND_INDEX_BUFFER; D3D11_SUBRESOURCE_DATA sd = { ib, 0, 0 };
        if (FAILED(g_dev.dev->CreateBuffer(&d, &sd, &s_cartaIb))) s_cartaIb = nullptr;
        if (s_cartaVS && s_cartaPS) s_cartaSRV = CartaMatas();
        s_cartaOk.store(s_cartaVS && s_cartaPS && s_cartaIb && s_cartaSRV);
        Log("pasto tarjetas de matas (917 jugando): %s", s_cartaOk.load() ? "listas" : "NO (shaders\\pes_grass_carta_vs / _ps no estan o no compilaron): jugando, hojas hasta 20 m y cancha pintada");
    } }
    if (!s_ezTried) {
        s_ezTried = true;
        if (ID3DBlob* b = CompileNamedShader(L"pes_grass_cards_ez_ps.hlsl", "ps_5_0")) { if (FAILED(g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_cardsEzPS))) s_cardsEzPS = nullptr; b->Release(); }
        if (ID3DBlob* b = CompileNamedShader(L"pes_grass_blade3d_ez_ps.hlsl", "ps_5_0")) { if (FAILED(g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_blade3dEzPS))) s_blade3dEzPS = nullptr; b->Release(); }
        Log("pasto: prueba de profundidad antes del shader tras la prepasada: tarjetas %s, hojas 3D %s", s_cardsEzPS ? "lista" : "NO compilo", s_blade3dEzPS ? "lista" : "NO compilo");
    }
    if (!s_bladeTried) {
        // (11/11) malla de las hojas 3D: solo el orden de los triangulos (4 filas x borde / nervio / borde por hoja); la posicion y la uv las
        // arma el VS 498b30 con el numero de vertice (cb5[13].y = 1). Posiciones en 0: un VS sin hojas 3D no dibuja nada con esta malla
        s_bladeTried = true;
        // (12/11) dos mallas de indices sobre los mismos vertices: hoja comun de 3 filas (9 vertices, antes 4 filas / 12) y hoja angosta de 5 filas (15)
        std::vector<float> pos((size_t)kBladeMax * kBladeVpbN * 3, 0.0f); std::vector<uint16_t> uv((size_t)kBladeMax * kBladeVpbN * 2, F16(0.5f));
        std::vector<uint32_t> ib, ibN; ib.reserve((size_t)kBladeMax * kBladeIpb); ibN.reserve((size_t)kBladeMax * kBladeIpbN);
        for (UINT b = 0; b < kBladeMax; b++) {
            for (UINT r = 0; r < kBladeVpb / 3 - 1; r++) for (UINT c = 0; c < 2; c++) { const UINT a = b * kBladeVpb + r * 3 + c;
                ib.push_back(a); ib.push_back(a + 1); ib.push_back(a + 3); ib.push_back(a + 1); ib.push_back(a + 4); ib.push_back(a + 3); }
            for (UINT r = 0; r < kBladeVpbN / 3 - 1; r++) for (UINT c = 0; c < 2; c++) { const UINT a = b * kBladeVpbN + r * 3 + c;
                ibN.push_back(a); ibN.push_back(a + 1); ibN.push_back(a + 3); ibN.push_back(a + 1); ibN.push_back(a + 4); ibN.push_back(a + 3); } }
        D3D11_BUFFER_DESC d = {}; D3D11_SUBRESOURCE_DATA sd = {}; d.Usage = D3D11_USAGE_IMMUTABLE; d.BindFlags = D3D11_BIND_VERTEX_BUFFER;
        d.ByteWidth = (UINT)(pos.size() * 4); sd.pSysMem = pos.data(); if (FAILED(g_dev.dev->CreateBuffer(&d, &sd, &s_bladePos))) s_bladePos = nullptr;
        d.ByteWidth = (UINT)(uv.size() * 2); sd.pSysMem = uv.data(); if (FAILED(g_dev.dev->CreateBuffer(&d, &sd, &s_bladeUv))) s_bladeUv = nullptr;
        d.BindFlags = D3D11_BIND_INDEX_BUFFER; d.ByteWidth = (UINT)(ib.size() * 4); sd.pSysMem = ib.data(); if (FAILED(g_dev.dev->CreateBuffer(&d, &sd, &s_bladeIb))) s_bladeIb = nullptr;
        d.ByteWidth = (UINT)(ibN.size() * 4); sd.pSysMem = ibN.data(); if (FAILED(g_dev.dev->CreateBuffer(&d, &sd, &s_bladeIbN))) s_bladeIbN = nullptr;
        if (!s_bladePos || !s_bladeUv || !s_bladeIb || !s_bladeIbN) { if (s_bladePos) s_bladePos->Release(); if (s_bladeUv) s_bladeUv->Release(); if (s_bladeIb) s_bladeIb->Release(); if (s_bladeIbN) s_bladeIbN->Release(); s_bladePos = s_bladeUv = s_bladeIb = s_bladeIbN = nullptr; }
        Log("pasto v3: %s", s_bladeIb ? "mallas de las hojas 3D listas (trozos de 512 hojas: comun de 9 vertices y angosta de 15, z410 / x432)" : "no se pudo crear la malla de las hojas 3D: z410 sin efecto");
    }
    auto cb = [](UINT bytes, ID3D11Buffer** out) { if (*out) return; D3D11_BUFFER_DESC d = {}; d.ByteWidth = bytes; d.Usage = D3D11_USAGE_DEFAULT; d.BindFlags = D3D11_BIND_CONSTANT_BUFFER; ID3D11Buffer* nb = nullptr; if (SUCCEEDED(g_dev.dev->CreateBuffer(&d, nullptr, &nb)) && nb) *out = nb; };
    cb(256, &s_cullCb);   // (01/01) 240 -> 256: gPad[10]   // (24/12) 224 -> 240: gPad[9]   // (23/12 noche) 192 -> 224: gPad[7] / gPad[8]   // (11/11) 160 -> 176: gPad[5] = hojas 3D
    cb(64, &s_cpVs0); cb(80, &s_cpVs4); cb(80, &s_cpPs0); cb(352, &s_sceneCb); cb(512, &s_cpVs2);
    if (!s_instG || !s_instGSRV || !s_instGUAV) {
        if (s_instGSRV) { s_instGSRV->Release(); s_instGSRV = nullptr; } if (s_instGUAV) { s_instGUAV->Release(); s_instGUAV = nullptr; } if (s_instG) { s_instG->Release(); s_instG = nullptr; }
        D3D11_BUFFER_DESC d = {}; d.ByteWidth = kMaxInst * 16; d.Usage = D3D11_USAGE_DEFAULT; d.BindFlags = D3D11_BIND_SHADER_RESOURCE | D3D11_BIND_UNORDERED_ACCESS;
        d.MiscFlags = D3D11_RESOURCE_MISC_BUFFER_STRUCTURED; d.StructureByteStride = 16;
        ID3D11Buffer* nb = nullptr; ID3D11ShaderResourceView* ns = nullptr; ID3D11UnorderedAccessView* nu = nullptr;
        if (SUCCEEDED(g_dev.dev->CreateBuffer(&d, nullptr, &nb)) && nb) {
            D3D11_SHADER_RESOURCE_VIEW_DESC v = {}; v.Format = DXGI_FORMAT_UNKNOWN; v.ViewDimension = D3D11_SRV_DIMENSION_BUFFER; v.Buffer.FirstElement = 0; v.Buffer.NumElements = kMaxInst;
            D3D11_UNORDERED_ACCESS_VIEW_DESC u = {}; u.Format = DXGI_FORMAT_UNKNOWN; u.ViewDimension = D3D11_UAV_DIMENSION_BUFFER; u.Buffer.FirstElement = 0; u.Buffer.NumElements = kMaxInst;
            if (SUCCEEDED(g_dev.dev->CreateShaderResourceView(nb, &v, &ns)) && ns && SUCCEEDED(g_dev.dev->CreateUnorderedAccessView(nb, &u, &nu)) && nu) { s_instG = nb; s_instGSRV = ns; s_instGUAV = nu; }
            else { if (ns) ns->Release(); if (nu) nu->Release(); nb->Release(); }
        }
    }
    // par buffer + vista armado en locales y publicado junto (nunca se relee la variable estatica entre crear el buffer y su vista)
    auto raw = [](UINT bytes, UINT misc, ID3D11Buffer** b, ID3D11UnorderedAccessView** u) {
        if (*b && *u && UavOf(*u, *b)) return;
        if (*u) { (*u)->Release(); *u = nullptr; } if (*b) { (*b)->Release(); *b = nullptr; }
        D3D11_BUFFER_DESC d = {}; d.ByteWidth = bytes; d.Usage = D3D11_USAGE_DEFAULT; d.BindFlags = D3D11_BIND_UNORDERED_ACCESS; d.MiscFlags = D3D11_RESOURCE_MISC_BUFFER_ALLOW_RAW_VIEWS | misc;
        ID3D11Buffer* nb = nullptr; ID3D11UnorderedAccessView* nu = nullptr;
        if (FAILED(g_dev.dev->CreateBuffer(&d, nullptr, &nb)) || !nb) return;
        D3D11_UNORDERED_ACCESS_VIEW_DESC ud = {}; ud.Format = DXGI_FORMAT_R32_TYPELESS; ud.ViewDimension = D3D11_UAV_DIMENSION_BUFFER; ud.Buffer.NumElements = bytes / 4; ud.Buffer.Flags = D3D11_BUFFER_UAV_FLAG_RAW;
        if (FAILED(g_dev.dev->CreateUnorderedAccessView(nb, &ud, &nu)) || !nu) { nb->Release(); return; }
        *b = nb; *u = nu;
    };
    raw(256, 0, &s_count, &s_countUAV);   // (09/12) 128 -> 256: [32..63] lo pedido de hojas 3D por franja de distancia   // (11/11) 80 -> 96: [20] celdas con hojas 3D
    raw((kSlots + 2 + 2 * kMaxPart) * 20, D3D11_RESOURCE_MISC_DRAWINDIRECT_ARGS, &s_args, &s_argsUAV);   // (11/11) + ranura 18 (hojas 3D)
    raw(128, 0, &s_claim, &s_claimUAV);   // (11/11) 96 -> 112: [24] celdas y [25] hojas por celda de las hojas 3D; (11/11 n) 128: [26] total, [27] trozos, [28] tope usado
    for (auto& st : s_claimStage) if (!st) { D3D11_BUFFER_DESC d = {}; d.ByteWidth = 128; d.Usage = D3D11_USAGE_STAGING; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ; ID3D11Buffer* nb = nullptr; if (SUCCEEDED(g_dev.dev->CreateBuffer(&d, nullptr, &nb)) && nb) st = nb; }
    const bool ok = s_cullCb && s_sceneCb && s_cpVs0 && s_cpVs4 && s_cpPs0 && s_instG && s_instGSRV && s_instGUAV && s_count && s_countUAV && s_args && s_argsUAV && s_claim && s_claimUAV;
    const bool pairs = ok && UavOf(s_countUAV, s_count) && UavOf(s_argsUAV, s_args) && UavOf(s_claimUAV, s_claim) && UavOf(s_instGUAV, s_instG) && SrvOf(s_instGSRV, s_instG);
    static bool logged = false;
    if (ok && !logged) { logged = true; Log("pasto v3: recursos de GPU listos; pares buffer/vista %s (contadores %p/%p, reclamo %p/%p)", pairs ? "verificados" : "DESPAREJADOS (se recrean)", (void*)s_count, (void*)s_countUAV, (void*)s_claim, (void*)s_claimUAV); }
    if (ok && pairs) s_gpuReady.store(true, std::memory_order_release);
    return ok && pairs;
}

// (26/10 f) pasto tanda 6: estados propios de las hojas del mod.
// Sombras: el juego reparte el sol en dos pasadas por cuadro (e9c13241 con el mapa de sombras, d0e9d81c sin sombra), casi seguro
// por el stencil: el pasto del juego trae su sombra plana y va a la pasada sin sombra. Las hojas del mod se dibujaban con el estado
// del pasto del juego y en las camaras abiertas tapan la cancha entera: sin la sombra del estadio ni la de los jugadores (y con la
// sombra plana prendida o apagada segun la camara: "al acercar cambia la sombra"). x290: las hojas llevan la profundidad del pasto
// del juego y el stencil de la base de la cancha, asi el sol las ilumina como al suelo. y290: las hojas no escriben RT4 (luz
// horneada del estadio que dejo la base debajo). x291: lejos el color de la hoja se mezcla con el del suelo (alfa de o0, 18af).
static std::mutex s_bsMx;
static thread_local bool t_gameGB = false;   // (26/10 g) GrassOnDraw: el dibujo en curso es el pasto del juego en el G-buffer
static thread_local bool t_skipGame = false; // (2/11) x178: el dibujo del pasto propio del juego se omite (el mod cubre hasta la camara)
// (2/11 b) la bandera se consume al leerla: GrassOnDraw solo corre en los dibujos con el VS del pasto, asi que si quedaba puesta
// se omitian TODOS los dibujos siguientes del cuadro (cancha y jugadores desaparecian, imagen blanca/gris con siluetas).
bool GrassSkipGameDraw() { const bool s = t_skipGame; t_skipGame = false; return s; }
void GrassClearSkip() { t_skipGame = false; }
static ID3D11DepthStencilState* s_baseDss = nullptr; static UINT s_baseSref = 0; static bool s_baseDssOk = false;   // ultimo dibujo de la base
static ID3D11Device* s_hyDev = nullptr;
// caches chicos (4 entradas cada uno): la emision del mod y el pasto del juego piden combinaciones distintas en el mismo cuadro
struct HyDss { ID3D11DepthStencilState *out = nullptr, *g = nullptr, *b = nullptr; };
struct HyBs { ID3D11BlendState *out = nullptr, *src = nullptr; int mode = -1; };
static HyDss s_hyD[4]; static HyBs s_hyBl[4]; static int s_hyDNext = 0, s_hyBNext = 0;
static ID3D11Buffer* s_ggCbK[3] = {};   // (15/12 tc7k1c) b12 con y = 1: el pasto del juego lleva la copia del suelo (t10): {0,1} / {1,1}
static ID3D11Buffer* s_ggCb = nullptr;   // (26/10 g) b12 del VS en el pasto del juego: x = 1 si va con el stencil de la base (sin sombra plana)
// (26/10 g) copia de RT0 (el suelo ya dibujado) para el color lejano de las hojas (x291): el PS hace lerp(suelo, hoja, pesCf) sin mezcla
// por alfa. Con la mezcla por alfa cada capa de hojas volvia a mezclar sobre la anterior (con 4 capas el suelo quedaba en 6-50 % segun el
// orden, que cambia en cada cuadro: ruido y titileo entre 40 y 140 px/m)
static ID3D11Texture2D* s_r0Tex = nullptr; static ID3D11ShaderResourceView* s_r0Srv = nullptr; static D3D11_TEXTURE2D_DESC s_r0Desc = {};
static DXGI_FORMAT s_r0Fmt = DXGI_FORMAT_UNKNOWN; static UINT s_r0Mip = 0; static bool s_r0Failed = false;
// (11/11 j) y290 = 0 ("Propia"): copia de RT4 de la base (luz difusa / horneada del estadio) que el PS de las hojas (18afff, t44) escribe en su RT4
// con la del suelo en la raiz. Antes escribian 0: en la sombra el pasto corto quedaba gris oscuro (captura 15.21 de Agustin). Una por grabacion
static ID3D11Texture2D* s_r1Tex = nullptr; static ID3D11ShaderResourceView* s_r1Srv = nullptr; static D3D11_TEXTURE2D_DESC s_r1Desc = {};   // (02/01) RT1 (normal + tipo de material: 3 = cancha), tarjetas de matas
static DXGI_FORMAT s_r1Fmt = DXGI_FORMAT_UNKNOWN; static UINT s_r1Mip = 0; static bool s_r1Failed = false;
static ID3D11Texture2D* s_r4Tex = nullptr; static ID3D11ShaderResourceView* s_r4Srv = nullptr; static D3D11_TEXTURE2D_DESC s_r4Desc = {};
static DXGI_FORMAT s_r4Fmt = DXGI_FORMAT_UNKNOWN; static UINT s_r4Mip = 0; static bool s_r4Failed = false;
static std::atomic<int> s_r4Copies{0}, s_r4Binds{0};
static std::atomic<int> s_b3Draws{0};   // (14/11, paso 2) veces que las hojas 3D se dibujaron con la variante
// (12/11 23:45) w447 SOMBRA REAL EN LAS PUNTAS: copia del t14 de la composicion (619b86cb) = RT2 de la pasada del sol, cuyo .w es la visibilidad
// limpia del sol (e9c13 / b8a2 / 7dbbc con w447: sin pisos ni x440). Una por cuadro, despues de la composicion; las hojas (18afff) y la base de
// la cancha (5e92 / c956) del cuadro siguiente la leen en t48 (PESSunVisGate, pes_grass.hlsli) y en la sombra apagan lo que es solo del sol
static ID3D11Texture2D* s_svTex = nullptr; static ID3D11ShaderResourceView* s_svSrv = nullptr; static D3D11_TEXTURE2D_DESC s_svDesc = {};
static DXGI_FORMAT s_svFmt = DXGI_FORMAT_UNKNOWN; static UINT s_svMip = 0; static bool s_svFailed = false;
static std::atomic<int> s_svFrame{-100}, s_svCopies{0}, s_svBinds{0}, s_svBindsBase{0}, s_svStale{0}, s_svCut{0}, s_svSmall{0}, s_svNoT14{0}, s_svBadFmt{0}, s_svIsRt2{-1};
static std::atomic<int> s_svNotRt2{0}, s_svNoBlend{0};   // (13/11) composiciones sin copiar: t14 distinto del RT2 del sol / el RT2 del sol no escribe su alfa tal cual
static int s_svCutSeen = 0;   // corte de camara visto por la ultima copia (bajo s_bsMx)
static std::atomic<void*> s_svSunRT2{nullptr};   // RT2 de la ultima pasada del sol (solo se compara con el t14 de la composicion, sin referencia; distinto = no se copia)
static std::atomic<int> s_svBlendOk{-1};   // (13/11) mezcla del RT2 de la ultima pasada del sol: 1 = el .w queda tal cual, 0 = no (no se copia), -1 = sin ver
// (09/12 wn91iz) w447 v2 SOMBRA DEL SOL EN EL MUNDO (ver SunWorld* mas abajo): copias en la GPU de b2 / b5 de la pasada del sol y de b2 de la
// composicion (74 registros) y las texturas de sombra de esa pasada (t3 cascadas, t4 sombra precalculada del estadio, t5 su mascara)
static const UINT kSwRegs = 74;
static ID3D11Buffer* s_swCb = nullptr; static ID3D11ShaderResourceView* s_swSrv[3] = {};
static int s_swSunF = -100, s_swCompF = -100, s_swLastOkF = -100;   // bajo s_bsMx
static std::atomic<int> s_swSunN{0}, s_swCompN{0}, s_swBindN{0}, s_swBindBaseN{0}, s_swNoTex{0}, s_swNoCb{0}, s_swStale{0}, s_swNoComp{0};
static void SwNoteSun(ID3D11DeviceContext* c); static void SwNoteComp(ID3D11DeviceContext* c);
// (26/10 g) emision diferida: las hojas se dibujan despues del ULTIMO dibujo de la base de la grabacion (antes: despues del primero; si la
// cancha viene en varios dibujos, las partes dibujadas despues quedaban debajo de las hojas sin escribir RT0 / RT4 = suelo sin color ni luz).
// Se guarda la pasada (targets, viewports, stencil de la base y una copia de la escena del VS b2) y se emite antes del siguiente dibujo que
// no sea de la base, antes de cambiar los targets / limpiar la profundidad / terminar o ejecutar la lista
struct BasePend {
    ID3D11RenderTargetView* rtv[8] = {}; ID3D11DepthStencilView* dsv = nullptr;
    D3D11_VIEWPORT vp[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE] = {}; UINT nvp = 0;
    D3D11_RECT sc[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE] = {}; UINT nsc = 0;
    ID3D11DepthStencilState* dss = nullptr; UINT sref = 0; int pres = -1; int turfN = 0; bool b2 = false;
    void Release() { for (auto*& v : rtv) { if (v) v->Release(); v = nullptr; } if (dsv) dsv->Release(); dsv = nullptr; if (dss) dss->Release(); dss = nullptr; }
};
static std::mutex s_pendMx; static std::unordered_map<ID3D11DeviceContext*, BasePend> s_pend;
std::atomic<int> g_grassPendN{0};
static std::atomic<int> s_flushWhy[6]; static std::atomic<int> s_flushOther{0}, s_pendLost{0}, s_turfAfter{0}, s_turfMaxRec{0};   // log (estaticos: arrancan en 0)
static thread_local bool t_inEmit = false;   // dentro de GrassEmit: sus propios dibujos no disparan la emision pendiente
static void HyDropLocked() {
    for (auto& e : s_hyD) { if (e.out) e.out->Release(); if (e.g) e.g->Release(); if (e.b) e.b->Release(); e = HyDss(); }
    for (auto& e : s_hyBl) { if (e.out) e.out->Release(); if (e.src) e.src->Release(); e = HyBs(); }
    if (s_baseDss) s_baseDss->Release(); s_baseDss = nullptr; s_baseDssOk = false;
    if (s_ggCb) s_ggCb->Release(); s_ggCb = nullptr;
    for (auto*& b : s_ggCbK) { if (b) b->Release(); b = nullptr; }
    if (s_r0Srv) s_r0Srv->Release(); if (s_r0Tex) s_r0Tex->Release(); s_r0Srv = nullptr; s_r0Tex = nullptr; s_r0Failed = false;
    if (s_r1Srv) s_r1Srv->Release(); if (s_r1Tex) s_r1Tex->Release(); s_r1Srv = nullptr; s_r1Tex = nullptr; s_r1Failed = false;
    if (s_r4Srv) s_r4Srv->Release(); if (s_r4Tex) s_r4Tex->Release(); s_r4Srv = nullptr; s_r4Tex = nullptr; s_r4Failed = false;
    s_r0Desc = s_r1Desc = s_r4Desc = D3D11_TEXTURE2D_DESC();   // (13/11) sin esto SnapshotRT veia la misma descripcion y no volvia a crear las copias en el dispositivo nuevo
    if (s_svSrv) s_svSrv->Release(); if (s_svTex) s_svTex->Release(); s_svSrv = nullptr; s_svTex = nullptr; s_svFailed = false;   // (12/11 23:45) w447
    s_svDesc = D3D11_TEXTURE2D_DESC(); s_svFmt = DXGI_FORMAT_UNKNOWN; s_svMip = 0; s_svFrame = -100;   // la proxima composicion la vuelve a crear
    if (s_swCb) s_swCb->Release(); s_swCb = nullptr; for (auto*& v : s_swSrv) { if (v) v->Release(); v = nullptr; } s_swSunF = s_swCompF = s_swLastOkF = -100;   // (09/12 wn91iz) w447 v2
}
static D3D11_DEPTH_STENCIL_DESC DssDesc(ID3D11DepthStencilState* s) {
    D3D11_DEPTH_STENCIL_DESC d = {};
    if (s) { s->GetDesc(&d); return d; }
    d.DepthEnable = TRUE; d.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ALL; d.DepthFunc = D3D11_COMPARISON_LESS;   // estado por defecto de D3D11
    d.StencilEnable = FALSE; d.StencilReadMask = d.StencilWriteMask = 0xff;
    d.FrontFace.StencilFailOp = d.FrontFace.StencilDepthFailOp = d.FrontFace.StencilPassOp = D3D11_STENCIL_OP_KEEP; d.FrontFace.StencilFunc = D3D11_COMPARISON_ALWAYS;
    d.BackFace = d.FrontFace;
    return d;
}
// (26/10 g) el stencil de la base es otro que el del pasto del juego? Si es el mismo, el estado hibrido no cambia la pasada del sol que
// ilumina las hojas y no hay que apagarles la sombra plana (revision: sin esto se perdian las sombras de los jugadores)
static bool StencilDiffers(ID3D11DepthStencilState* g, UINT gr, ID3D11DepthStencilState* b, UINT br) {
    if (g == b && gr == br) return false;
    D3D11_DEPTH_STENCIL_DESC a = DssDesc(g), z = DssDesc(b);
    if (!a.StencilEnable && !z.StencilEnable) return false;
    return gr != br || a.StencilEnable != z.StencilEnable || a.StencilReadMask != z.StencilReadMask || a.StencilWriteMask != z.StencilWriteMask ||
           memcmp(&a.FrontFace, &z.FrontFace, sizeof(a.FrontFace)) != 0 || memcmp(&a.BackFace, &z.BackFace, sizeof(a.BackFace)) != 0;
}
static void DescDSS(char* out, size_t n, ID3D11DepthStencilState* s, UINT ref) {
    D3D11_DEPTH_STENCIL_DESC d = DssDesc(s);
    snprintf(out, n, "%sprof %d escribe %d func %d | stencil %d lee %02x escribe %02x ref %u | frente func %d pasa %d falla %d falla-prof %d | atras func %d pasa %d",
        s ? "" : "(por defecto) ", (int)d.DepthEnable, (int)d.DepthWriteMask, (int)d.DepthFunc, (int)d.StencilEnable, d.StencilReadMask, d.StencilWriteMask, ref,
        (int)d.FrontFace.StencilFunc, (int)d.FrontFace.StencilPassOp, (int)d.FrontFace.StencilFailOp, (int)d.FrontFace.StencilDepthFailOp, (int)d.BackFace.StencilFunc, (int)d.BackFace.StencilPassOp);
}
// profundidad del pasto del juego (g) + stencil de la base (b); devuelve con referencia (o nullptr)
static ID3D11DepthStencilState* BladeDSS(ID3D11DepthStencilState* g, ID3D11DepthStencilState* b) {
    if (!g_dev.dev) return nullptr;
    std::lock_guard<std::mutex> lk(s_bsMx);
    if (s_hyDev != g_dev.dev) { HyDropLocked(); s_hyDev = g_dev.dev; }
    D3D11_DEPTH_STENCIL_DESC dg = DssDesc(g), db = DssDesc(b);
    dg.StencilEnable = db.StencilEnable; dg.StencilReadMask = db.StencilReadMask; dg.StencilWriteMask = db.StencilWriteMask;
    dg.FrontFace = db.FrontFace; dg.BackFace = db.BackFace;
    ID3D11DepthStencilState* n = CachedDSS(dg); if (!n) return nullptr;   // (08/11) cache por descripcion (statecache.cpp)
    n->AddRef(); return n;
}
// mezcla de las hojas: mode 1 = sin escribir RT4, 2 = RT0 sin su alfa (el PS mezcla con la copia del suelo); devuelve con referencia
static ID3D11BlendState* BladeBlend(ID3D11BlendState* src, int mode) {
    if (!mode || !g_dev.dev) return nullptr;
    std::lock_guard<std::mutex> lk(s_bsMx);
    if (s_hyDev != g_dev.dev) { HyDropLocked(); s_hyDev = g_dev.dev; }
    D3D11_BLEND_DESC d = {};
    if (src) src->GetDesc(&d);
    else for (auto& r : d.RenderTarget) { r.SrcBlend = r.SrcBlendAlpha = D3D11_BLEND_ONE; r.DestBlend = r.DestBlendAlpha = D3D11_BLEND_ZERO; r.BlendOp = r.BlendOpAlpha = D3D11_BLEND_OP_ADD; r.RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_ALL; }
    if (!d.IndependentBlendEnable) { for (int i = 1; i < 8; i++) d.RenderTarget[i] = d.RenderTarget[0]; d.IndependentBlendEnable = TRUE; }
    if (mode & 1) d.RenderTarget[4].RenderTargetWriteMask = 0;
    if (mode & 4) d.RenderTarget[2].RenderTargetWriteMask &= (D3D11_COLOR_WRITE_ENABLE_RED | D3D11_COLOR_WRITE_ENABLE_GREEN | D3D11_COLOR_WRITE_ENABLE_BLUE);   // (02/01) RT2.w queda el de la base
    if (mode & 2) { auto& r = d.RenderTarget[0]; r.BlendEnable = FALSE;   // (26/10 g) el PS ya mezcla con la copia del suelo (t10); el alfa de RT0 queda el de la base
        r.RenderTargetWriteMask &= (D3D11_COLOR_WRITE_ENABLE_RED | D3D11_COLOR_WRITE_ENABLE_GREEN | D3D11_COLOR_WRITE_ENABLE_BLUE); }
    ID3D11BlendState* n = CachedBlend(d); if (!n) return nullptr;   // (08/11) cache por descripcion (statecache.cpp)
    n->AddRef(); return n;
}
// (26/10 g) copia del RT0 puesto (el suelo ya dibujado) a una textura propia; devuelve su vista con referencia o null
// (11/11 j) generalizada: idx 0 = RT0 (color del suelo, x291), 4 = RT4 (luz del estadio, y290 = 0); cada una con su textura
static ID3D11ShaderResourceView* SnapshotRT(ID3D11DeviceContext* c, UINT idx) {
    if (!g_dev.dev || (idx != 0 && idx != 1 && idx != 4)) return nullptr;
    ID3D11Texture2D*& s_r0Tex = idx == 4 ? s_r4Tex : idx == 1 ? s_r1Tex : fx::s_r0Tex; ID3D11ShaderResourceView*& s_r0Srv = idx == 4 ? s_r4Srv : idx == 1 ? s_r1Srv : fx::s_r0Srv;
    D3D11_TEXTURE2D_DESC& s_r0Desc = idx == 4 ? s_r4Desc : idx == 1 ? s_r1Desc : fx::s_r0Desc; DXGI_FORMAT& s_r0Fmt = idx == 4 ? s_r4Fmt : idx == 1 ? s_r1Fmt : fx::s_r0Fmt;
    UINT& s_r0Mip = idx == 4 ? s_r4Mip : idx == 1 ? s_r1Mip : fx::s_r0Mip; bool& s_r0Failed = idx == 4 ? s_r4Failed : idx == 1 ? s_r1Failed : fx::s_r0Failed;
    ID3D11RenderTargetView* rtvs[8] = {}; c->OMGetRenderTargets(idx + 1, rtvs, nullptr);
    ID3D11RenderTargetView* rtv = rtvs[idx];
    for (UINT i = 0; i < idx; i++) if (rtvs[i]) rtvs[i]->Release();
    if (!rtv) return nullptr;
    D3D11_RENDER_TARGET_VIEW_DESC rd; rtv->GetDesc(&rd);
    ID3D11Resource* res = nullptr; rtv->GetResource(&res); rtv->Release();
    ID3D11Texture2D* t = nullptr; if (res) { res->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&t); res->Release(); }
    if (!t) return nullptr;
    D3D11_TEXTURE2D_DESC td; t->GetDesc(&td);
    if (rd.ViewDimension != D3D11_RTV_DIMENSION_TEXTURE2D || td.SampleDesc.Count != 1 || td.ArraySize != 1 || (td.MiscFlags & D3D11_RESOURCE_MISC_TEXTURECUBE)) { t->Release(); return nullptr; }
    ID3D11Texture2D* dst = nullptr; ID3D11ShaderResourceView* out = nullptr;
    {
        std::lock_guard<std::mutex> lk(s_bsMx);
        if (s_hyDev != g_dev.dev) { HyDropLocked(); s_hyDev = g_dev.dev; }
        const bool same = s_r0Desc.Width == td.Width && s_r0Desc.Height == td.Height && s_r0Desc.MipLevels == td.MipLevels && s_r0Desc.Format == td.Format && s_r0Fmt == rd.Format && s_r0Mip == rd.Texture2D.MipSlice;
        if (!same) {
            if (s_r0Srv) s_r0Srv->Release(); if (s_r0Tex) s_r0Tex->Release(); s_r0Srv = nullptr; s_r0Tex = nullptr; s_r0Failed = false;
            s_r0Desc = td; s_r0Fmt = rd.Format; s_r0Mip = rd.Texture2D.MipSlice;
            D3D11_TEXTURE2D_DESC nd = td; nd.Usage = D3D11_USAGE_DEFAULT; nd.BindFlags = D3D11_BIND_SHADER_RESOURCE; nd.CPUAccessFlags = 0; nd.MiscFlags = 0;
            if (SUCCEEDED(g_dev.dev->CreateTexture2D(&nd, nullptr, &s_r0Tex)) && s_r0Tex) {
                D3D11_SHADER_RESOURCE_VIEW_DESC sd = {}; sd.Format = rd.Format; sd.ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2D; sd.Texture2D.MostDetailedMip = rd.Texture2D.MipSlice; sd.Texture2D.MipLevels = 1;
                if (FAILED(g_dev.dev->CreateShaderResourceView(s_r0Tex, &sd, &s_r0Srv))) s_r0Srv = nullptr;
            } else s_r0Tex = nullptr;
            if (!s_r0Tex || !s_r0Srv) { s_r0Failed = true; Log("pasto tanda 6: no se pudo crear la copia del suelo (RT%u %ux%u formato %d / vista %d): %s", idx, td.Width, td.Height, (int)td.Format, (int)rd.Format, idx == 4 ? "las hojas quedan sin la luz del estadio (y290 = 0)" : "las hojas lejanas quedan con su color"); }
        }
        if (!s_r0Failed && s_r0Tex && s_r0Srv) { dst = s_r0Tex; dst->AddRef(); out = s_r0Srv; out->AddRef(); }
    }
    if (dst) { c->CopyResource(dst, t); dst->Release(); }
    t->Release();
    return out;
}
// (26/10 f) diagnostico: estado de profundidad / stencil de los dibujos que reparten el sol (lo llama BeforeDraw), 3 veces cada uno
void GrassDiagState(ID3D11DeviceContext* c, uint64_t psHash) {
    const char* tag = psHash == 0xe9c13241d7bc9625ULL ? "sol con sombra (e9c13241)" : psHash == 0xd0e9d81c09b3da66ULL ? "sol sin sombra (d0e9d81c)"
        : psHash == 0x5e92f2343848915aULL ? "base de la cancha (5e92)" : psHash == 0xc9564b9b155f0a49ULL ? "base de la cancha (c956)"
        : psHash == 0x8d8f4e5fc80fc684ULL ? "base de la cancha (8d8f)" : psHash == 0x91d1b2f17d4f7671ULL ? "base de la cancha (91d1)" : nullptr;
    if (!tag) return;
    static std::mutex mx; static std::map<uint64_t, std::pair<int, double>> seen;
    double tn = Now();
    { std::lock_guard<std::mutex> lk(mx); auto& e = seen[psHash]; if (e.first >= 3 || tn < e.second) return; e.first++; e.second = tn + 20.0; }
    ID3D11DepthStencilState* d = nullptr; UINT r = 0; c->OMGetDepthStencilState(&d, &r);
    char b[400]; DescDSS(b, sizeof(b), d, r); if (d) d->Release();
    ID3D11RenderTargetView* rt[8] = {}; c->OMGetRenderTargets(8, rt, nullptr); int nrt = 0; for (auto* v : rt) if (v) { nrt++; v->Release(); }
    Log("pasto tanda 6: estado de %s (%s, %d targets): %s", tag, c->GetType() == D3D11_DEVICE_CONTEXT_DEFERRED ? "diferido" : "inmediato", nrt, b);
}
// lee el estado del contexto que usa el dibujo del pasto del juego (con referencias; los cbuffers con su ventana)
static void ReadState(ID3D11DeviceContext* c, GrassState& g) {
    c->VSGetShader(&g.vs, nullptr, nullptr); c->PSGetShader(&g.ps, nullptr, nullptr); c->IAGetInputLayout(&g.il); c->IAGetPrimitiveTopology(&g.topo);
    c->IAGetVertexBuffers(0, 4, g.vb, g.stride, g.voff); c->IAGetIndexBuffer(&g.ib, &g.ibFmt, &g.ibOff);
    ID3D11DeviceContext1* c1 = nullptr;
    if (SUCCEEDED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1)) && c1) {
        c1->VSGetConstantBuffers1(0, 1, &g.vsCb0, &g.vsCb0F, &g.vsCb0N); c1->VSGetConstantBuffers1(4, 1, &g.vsCb4, &g.vsCb4F, &g.vsCb4N);
        c1->PSGetConstantBuffers1(0, 1, &g.psCb0, &g.psCb0F, &g.psCb0N); c1->Release();
    } else { c->VSGetConstantBuffers(0, 1, &g.vsCb0); c->VSGetConstantBuffers(4, 1, &g.vsCb4); c->PSGetConstantBuffers(0, 1, &g.psCb0); }
    c->VSGetShaderResources(0, 7, g.vsSrv); c->VSGetSamplers(10, 2, g.vsSmp); c->PSGetShaderResources(7, 1, &g.psSrv); c->PSGetSamplers(10, 1, &g.psSmp);
    c->OMGetBlendState(&g.bs, g.bf, &g.bmask); c->OMGetDepthStencilState(&g.dss, &g.sref); c->RSGetState(&g.rs);
    g.valid = true;
}
static void SetCB(ID3D11DeviceContext* c, ID3D11DeviceContext1* c1, bool ps, UINT slot, ID3D11Buffer* b, UINT first, UINT num) {
    if (c1 && b && num) { if (ps) c1->PSSetConstantBuffers1(slot, 1, &b, &first, &num); else c1->VSSetConstantBuffers1(slot, 1, &b, &first, &num); }
    else { if (ps) c->PSSetConstantBuffers(slot, 1, &b); else c->VSSetConstantBuffers(slot, 1, &b); }
}
// pone el estado (sin los shaders: esos van por BindShadersRaw para que BeforeDraw los vea como el dibujo de pasto del juego)
static void WriteState(ID3D11DeviceContext* c, const GrassState& g) {
    c->IASetInputLayout(g.il); c->IASetPrimitiveTopology(g.topo);
    c->IASetVertexBuffers(0, 4, g.vb, g.stride, g.voff); c->IASetIndexBuffer(g.ib, g.ibFmt, g.ibOff);
    ID3D11DeviceContext1* c1 = nullptr; c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1);
    SetCB(c, c1, false, 0, g.vsCb0, g.vsCb0F, g.vsCb0N); SetCB(c, c1, false, 4, g.vsCb4, g.vsCb4F, g.vsCb4N); SetCB(c, c1, true, 0, g.psCb0, g.psCb0F, g.psCb0N);
    if (c1) c1->Release();
    c->VSSetShaderResources(0, 7, g.vsSrv); c->VSSetSamplers(10, 2, g.vsSmp); c->PSSetShaderResources(7, 1, &g.psSrv); c->PSSetSamplers(10, 1, &g.psSmp);
    c->OMSetBlendState(g.bs, g.bf, g.bmask); c->OMSetDepthStencilState(g.dss, g.sref); c->RSSetState(g.rs);
}
// copia la ventana de un cbuffer del juego a un buffer propio (bytes = tamano del propio)
static void CopyCBWindow(ID3D11DeviceContext* c, ID3D11Buffer* src, UINT first, UINT num, ID3D11Buffer* dst, UINT bytes) {
    if (!src || !dst) return;
    D3D11_BUFFER_DESC d; src->GetDesc(&d); UINT off = first * 16;
    if (off >= d.ByteWidth) return;
    UINT len = (std::min)(bytes, d.ByteWidth - off); if (num) len = (std::min)(len, num * 16);
    len &= ~15u; if (!len) return;
    D3D11_BOX bx = { off, 0, 0, off + len, 1, 1 }; c->CopySubresourceRegion(dst, 0, 0, 0, 0, src, 0, &bx);
}
// guarda el estado del dibujo de pasto del juego en curso (una vez por cuadro) para emitir desde la base de la cancha
static void CaptureState(ID3D11DeviceContext* c, const ShaderEntry* vs, const ShaderEntry* ps) {
    if (!EnsureGPU()) return;
    GrassState n; ReadState(c, n); n.vsE = vs; n.psE = ps;
    CopyCBWindow(c, n.vsCb0, n.vsCb0F, n.vsCb0N, s_cpVs0, 64);
    CopyCBWindow(c, n.vsCb4, n.vsCb4F, n.vsCb4N, s_cpVs4, 80);
    CopyCBWindow(c, n.psCb0, n.psCb0F, n.psCb0N, s_cpPs0, 80);
    // en el estado guardado quedan las copias (ventana entera, sin offset)
    if (n.vsCb0) n.vsCb0->Release(); if (n.vsCb4) n.vsCb4->Release(); if (n.psCb0) n.psCb0->Release();
    n.vsCb0 = s_cpVs0; n.vsCb4 = s_cpVs4; n.psCb0 = s_cpPs0; n.vsCb0F = n.vsCb4F = n.psCb0F = 0; n.vsCb0N = n.vsCb4N = n.psCb0N = 0;
    s_cpVs0->AddRef(); s_cpVs4->AddRef(); s_cpPs0->AddRef();
    { static std::atomic<int> nLog{0}; if (nLog.fetch_add(1) < 2) {   // (26/10 f) diagnostico: profundidad / stencil y mezcla del pasto del juego
        char b[400]; DescDSS(b, sizeof(b), n.dss, n.sref);
        std::string m = "pasto tanda 6: estado del pasto del juego: "; m += b; m += " | mezcla:";
        if (!n.bs) m += " (por defecto)";
        else { D3D11_BLEND_DESC bd; n.bs->GetDesc(&bd); char t[128]; snprintf(t, sizeof(t), " a2c %d indep %d", (int)bd.AlphaToCoverageEnable, (int)bd.IndependentBlendEnable); m += t;
            for (int i = 0; i < 5; i++) { const auto& r = bd.RenderTarget[bd.IndependentBlendEnable ? i : 0]; snprintf(t, sizeof(t), " | RT%d mezcla %d src %d dst %d mascara %x", i, (int)r.BlendEnable, (int)r.SrcBlend, (int)r.DestBlend, (unsigned)r.RenderTargetWriteMask); m += t; } }
        Log("%s", m.c_str()); } }
    GrassState old;
    { std::lock_guard<std::mutex> lk(s_stMx); old = s_state; s_state = n; }
    // (26/10 d) diagnostico: la textura de sombra plana (t5) del dibujo vivo es la misma que la guardada la vez anterior?
    // (si cambia por cuadro, la emision desde la base usa una vieja y la sombra de los jugadores sobre las hojas sale corrida)
    if (old.valid) {
        ID3D11Resource* a = nullptr; ID3D11Resource* b = nullptr;
        if (old.vsSrv[5]) old.vsSrv[5]->GetResource(&a); if (n.vsSrv[5]) n.vsSrv[5]->GetResource(&b);
        if (a == b) s_t5Same++; else s_t5Diff++;
        if (a) a->Release(); if (b) b->Release();
    }
    old.Release();
    s_capPres.store(s_frame.load());
}

// niveles de la grilla: celda, tope de instancias, objetivo de indices de la malla, ensanche de la hoja
struct Level { float cell; UINT cap; UINT target; float widthMul; };

// (23/12 noche, Agustin: "al acercar mucho la camara en ciertos angulos el pasto 3d no se renderiza completo") w885 PASTO COMPLETO HASTA LA
// CAMARA. El nivel 0 del mod se corta en x294 (T0) porque mas cerca iba el pasto del juego, pero en muchas camaras (repeticion, cinematica,
// camara libre) el juego no dibuja NADA de su pasto: en su registro del 23/12, 120 de 382 lecturas con hojas 3D en pantalla. Ahi quedaban
// solo las hojas 3D sueltas sobre el suelo. 1 = el nivel 0 llega hasta la camara cuando el juego lleva 4 cuadros sin dibujar el suyo;
// 2 = siempre (el del juego se apaga en el VS por y63); 0 = como antes
// (24/12, Agustin: "el pasto sigue viendose aplastado", capturas 22:28:20 a 22:28:36) LA FRANJA APLASTADA: con el tope de hojas 3D lleno, las
// hojas llegan solo hasta 1950-2420 px/m (fila 648) y las tarjetas del mod se cortaban en x294 = 1268: en el medio quedaba solo el pasto
// propio del juego, corto y acostado (en la captura 3 los bordes dan 1268 y ~2490 px/m; el registro, 1268 y 2414). Ahi el juego SI dibuja su
// pasto, asi que la condicion de arriba no lo veia. Ahora 1 tambien vale cuando las hojas 3D no llegan hasta x294. Se decide una vez por
// cuadro (los hilos que graban ven todos lo mismo) y al dejar de hacer falta se sostiene 2 s: sin idas y vueltas al mover la camara
static std::atomic<bool> s_fillNear{false};
static bool FillNear() { return s_fillNear.load(std::memory_order_relaxed); }
static float T0Game() { const float t0 = g_cfg.live[294][0]; return t0 >= 200.0f ? (std::min)(t0, 6000.0f) : 1000.0f; }
// borde real de las hojas 3D en px/m (de ahi hacia la camara hay hojas): 0 = sin dato, 1 = entran todas, 1e9 = ninguna en pantalla
static float BladeEdgePx() {
    const float e = s_bladeEdge.load(), t = s_bladeEdgeThr.load();
    if (t <= 1.0f) return 0.0f;
    if (e <= -50.0f) return 1.0f;
    if (e >= 50.0f) return 1.0e9f;
    return t * exp2f(e * 0.25f - 4.0f);
}
static void FillNearUpdate() {   // en GrassFrameBoundary, con s_missing y el borde ya al dia
    static double hold = -1.0;
    const int m = (int)(g_cfg.live[885][3] + 0.5f);
    bool f = false;
    if (m > 0 && g_cfg.live[58][3] > 0.5f && !s_missing.load()) {
        const float e = BladeEdgePx();
        const bool gap = e > T0Game() * 0.9f && e < 1.0e8f;
        const double now = Now();
        if (gap) hold = now + 2.0;
        f = m >= 2 || gap || now < hold || PresentNo() - g_grassSeenFrame.load(std::memory_order_relaxed) > 4;
    }
    if (f != s_fillNear.exchange(f)) { static int nLog = 0; if (nLog < 12) { nLog++; Log("pasto w885 = %d: el del mod %s (hojas 3D desde %.0f px/m, x294 = %.0f)", m, f ? "llega hasta la camara, el del juego no se dibuja" : "se corta en x294", BladeEdgePx(), T0Game()); } }
}

// umbrales de tamano en pantalla (pixeles por metro): mas = mas cerca. x58 (densidad) los corre: 1.5 = cada nivel llega
// 1.5x mas lejos. T0: hasta aca el pasto del juego (una hoja de 1.2 cm mide >= 2 px); T1 / T2: limites de los niveles.
static void Thresholds(float* T) {
    // (25/10 c) fijos: la densidad (x58) ya no corre los niveles, cambia cuantas tarjetas lleva cada parcela (densidad
    // constante en pantalla, ver GrassEmit). El pasto del juego queda solo pegado a la camara (>= 2000 px/m)
    // (26/10) T0 = 2000: el pasto del juego solo a menos de ~1 m de la camara. Con 240 la zona cercana (pasto denso del
    // juego, ~19 capas, muy oscura) chocaba con la del mod (6 capas): borde visible, pasto irregular y 13 FPS en primeros planos
    // (26/10 f) x294: T0 regulable desde el menu (Agustin: "el cambio al pasto de cerca solo pasa muy cerca"). (26/10 g) 1000 por defecto
    // (el doble de distancia; con 1000 o mas sigue sin la malla densa, ver DensePick): el pasto del juego ahora recibe los estados de las
    // hojas del mod (w290, GrassGameStates), sin el borde oscuro de cuando T0 era 240
    T[0] = T0Game(); T[1] = 110.0f; T[2] = 45.0f;
    // (2/11) x178 pasto del juego apagado (pedido de Agustin: 'cientos de tarjetas' que cuestan FPS y se ven peor): el nivel 0 del mod llega
    // hasta la camara y los dibujos del pasto del juego en el G-buffer se omiten (GrassOnDraw / BeforeDraw). Solo si el mod esta emitiendo
    if (g_cfg.live[178][0] > 0.5f && g_cfg.live[58][3] > 0.5f && !s_missing.load()) T[0] = 6000.0f;
    if (FillNear() || (JugarOn() == kPastoJugar && g_cfg.live[58][3] > 0.5f && !s_missing.load())) T[0] = 6000.0f;   // (01/01) 917 jugando: el pasto del juego tampoco
    T[3] = 8.0f;    // (25/10) limite inferior del nivel lejano cuando el cesped lejano de la base (y61) esta prendido. (26/10 d) 15 -> 8:
                    // con 15 las camaras abiertas quedaban sin hojas 3D en el tercio lejano (anillo fijo a 60-75 m); a 8-15 px/m
                    // son 50-90 tarjetas por celda de 2 m, barato
}

// (26/10 d) limite del cuadro: en hk_Present ANTES de UploadParams (asi x63 que se decide aca llega al t120 del cuadro que
// empieza, no uno despues). Lee el reclamo de los cuadros ya ejecutados, copia el de este y lo reinicia en el contexto inmediato
// (la primera emision que la GPU ejecute despues dibuja; las otras del mismo cuadro salen vacias), y decide x63 con histeresis.
void GrassFrameBoundary(UINT flags) {
    if (flags & DXGI_PRESENT_TEST) return;
    int f = s_frame.fetch_add(1) + 1;
    JugarTick();   // (01/01) fila 917
    const bool on = g_cfg.live[58][3] > 0.5f;
    if (g_dev.imm && s_tmState.load() == 1) TimersRead(f);
    if (g_dev.imm && s_claim && s_claimUAV) {
        for (int i = 0; i < kClaimStages; i++) if (s_claimStage[i] && s_claimTag[i] >= 0 && s_claimTag[i] <= f - 3) {
            D3D11_MAPPED_SUBRESOURCE m;
            if (SUCCEEDED(g_dev.imm->Map(s_claimStage[i], 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m))) {
                const UINT* q = (const UINT*)m.pData; int e = (int)q[0];
                s_execHist[e <= 0 ? 0 : (e == 1 ? 1 : 2)]++; s_framesRead++;
                // (2/11) vigilancia: emisiones grabadas y ejecutadas pero el reclamo leido siempre 0, o conteos imposibles (mas celdas que
                // la grilla) -> el buffer que toca el CS no es el que lee / limpia la CPU. Se anota cada 30 s con los punteros para el diagnostico.
                { static int zeroExec = 0, bigCnt = 0; static double nextLog = 0; const int exec = s_recImmediate + s_recDeferred;
                  // (2/11 b) umbrales de 10 s / 5 s seguidos: en cortes y repeticiones se graban emisiones que no llegan a ejecutarse (x63 1,
                  // reclamo 0 unos cuadros) y con 120 cuadros saltaba una falsa alarma con los pares bien (sesion 1ced45b 08:38:17)
                  if (e <= 0 && exec > 0) zeroExec++; else zeroExec = 0;
                  int tot = 0; if (e >= 1) for (int k = 1; k <= 3 * kBins; k++) tot += (int)q[k];
                  if (tot > 16384) bigCnt++; else if (e >= 1) bigCnt = 0;
                  if ((zeroExec >= 600 || bigCnt >= 300) && Now() >= nextLog) { nextLog = Now() + 30.0;
                      Log("pasto v3: RECLAMO INCONSISTENTE: %s (reclamo %d, parcelas leidas %d, emisiones grabadas %d; contadores %p/%p reclamo %p/%p, pares %s)",
                          zeroExec >= 600 ? "emisiones ejecutadas pero reclamo en 0 durante 10 s" : "mas parcelas que celdas durante 5 s: contadores sin reiniciar", e, tot, exec, (void*)s_count, (void*)s_countUAV, (void*)s_claim, (void*)s_claimUAV,
                          (UavOf(s_countUAV, s_count) && UavOf(s_claimUAV, s_claim)) ? "ok" : "DESPAREJADOS"); } }
                if (e >= 1) {
                    for (int k = 0; k < 3; k++) { int n = 0; for (int b = 0; b < kBins; b++) n += (int)q[1 + k * kBins + b]; g_grassDbg.ring[k] = n; }
                    s_lastCount = g_grassDbg.ring[0] + g_grassDbg.ring[1] + g_grassDbg.ring[2]; g_grassDbg.patches = s_lastCount;
                    memcpy(&s_camM11, &q[19], 4); memcpy(&s_camEye[0], &q[20], 4); memcpy(&s_camEye[1], &q[21], 4); memcpy(&s_camEye[2], &q[22], 4);
                    s_bladeCells.store((int)q[24]); s_bladePer.store((int)q[25]);   // (11/11) hojas 3D: celdas anotadas y hojas por celda
                    s_bladeSum.store((int)q[26]); s_bladeChunks.store((int)q[27]);
                    {   // (11/11 n) tope por celda: el total pedido en ese cuadro con su tope (q[28]) -> el tope que da 200000 x z408. Baja enseguida,
                        // sube de a poco (sin vaivenes por la demora de la lectura)
                        float used = 0.0f; memcpy(&used, &q[28], 4);
                        const float amt = BladeAmtEff();
                        const float base = (std::min)(4096.0f * amt, (float)kBladeCellMax), tot = 200000.0f * amt;
                        if (q[26] > 0 && used > 0.5f && base > 0.0f) {
                            const float tgt = std::clamp((used / base) * tot / (float)q[26], 0.02f, 1.0f), cur = s_bladeScale.load();
                            s_bladeScale.store(tgt < cur ? tgt : cur + (tgt - cur) * 0.15f);
                        }
                    }
                    {   // (15/12 tc7k1c) hasta donde llegan de verdad las hojas 3D (CS pasada 3, Claim [30] / [31]; 0 / 0 con un CS viejo)
                        float eB = 0.0f, tB = 0.0f; memcpy(&eB, &q[30], 4); memcpy(&tB, &q[31], 4);
                        if (std::isfinite(eB) && std::isfinite(tB)) { s_bladeEdge.store(eB); s_bladeEdgeThr.store(tB); }
                    }
                    g_grassDbg.lost = (int)q[23];   // (2/11 paso 10) celdas que no entraron en su ranura (CS: Count[19] -> Claim[23]; 0 con un CS viejo)
                    s_okRun++; s_zeroRun = 0;
                } else { s_zeroRun++; s_okRun = 0; if (on) s_framesNoGrass++; }
                g_dev.imm->Unmap(s_claimStage[i], 0); s_claimTag[i] = -1;
            }
        }
        for (int i = 0; i < kClaimStages; i++) if (s_claimStage[i] && s_claimTag[i] < 0) { g_dev.imm->CopyResource(s_claimStage[i], s_claim); s_claimTag[i] = f; break; }
        UINT z[4] = {}; g_dev.imm->ClearUnorderedAccessViewUint(s_claimUAV, z);
    }
    {   // el contexto inmediato arranca el cuadro de cero; listas con emision que nunca se ejecutaron se olvidan
        std::lock_guard<std::mutex> lk(s_recMx);
        if (g_dev.imm) s_rec.erase(g_dev.imm);
        for (auto it = s_rec.begin(); it != s_rec.end();) { if (it->second.pres >= 0 && f - it->second.pres > 120) it = s_rec.erase(it); else ++it; }   // contextos que ya no existen
        for (auto it = s_lists.begin(); it != s_lists.end();) { if (f - it->second.recPres > 8) it = s_lists.erase(it); else ++it; }
    }
    {   // (26/10 g) bases pendientes que nunca se emitieron (el inmediato arranca de cero; contextos abandonados): se sueltan
        std::lock_guard<std::mutex> lk(s_pendMx);
        for (auto it = s_pend.begin(); it != s_pend.end();) {
            if (it->first == g_dev.imm || f - it->second.pres > 4) { it->second.Release(); it = s_pend.erase(it); g_grassPendN--; s_pendLost++; } else ++it;
        }
    }
    {   // x63 latcheado (ver s_missing)
        bool operational = on && s_cs && s_denseBuilt.load();
        bool missing = s_missing.load();
        if (!operational) missing = true;
        else if (missing) { if (s_okRun >= 4) missing = false; }
        else if (s_zeroRun >= 6) missing = true;
        s_missing.store(missing);
        g_cfg.live[63][0] = missing ? 1.0f : 0.0f;
    }
    FillNearUpdate();
    // umbrales para el VS del pasto del juego (y63 = 0: modo viejo por distancia)
    float T[4]; Thresholds(T);
    { bool px = s_cs && on; g_cfg.live[63][1] = px ? T[0] : 0.0f; g_cfg.live[63][2] = 0.5f * (float)(g_bbH ? g_bbH : 1080); }
    // (15/12 tc7k1c, Agustin: "el pasto aparezca aplastado", "arreglar ese corte") fila 648, la escribe la DLL (no va al ini): x = borde de
    // las hojas 3D en franjas de 1/4 de octava de px/m (como binB del CS: 4 * (log2(px/m / umbral) + 4)); arriba de ese borde hay hojas
    // 3D y abajo solo tarjetas. y = umbral con el que se conto (0 = sin dato: el VS baja las tarjetas como antes). El VS (y403) baja el
    // relleno solo donde las hojas estan de verdad. Sin el pasto del mod: sin dato
    { float* R = g_cfg.live[648]; const bool okE = on && s_cs && s_bladeEdgeThr.load() > 1.0f;
      R[0] = okE ? s_bladeEdge.load() : 0.0f; R[1] = okE ? s_bladeEdgeThr.load() : 0.0f; }   // (15/12) z / w son de filmtone.cpp (exposicion de la cara)
    g_grassPatchesLastFrame = s_lastCount;
}

// (08/11 f) la primera vez por sesion que hay estado real del pasto (partido), se guardan sus texturas de la cancha para el editor
static void GrassSaveStadium() {
    static bool done = false;
    if (done || !g_dev.imm || g_cfg.baseDir.empty()) return;
    ID3D11ShaderResourceView* v[8] = {};
    { std::lock_guard<std::mutex> lk(s_stMx); if (!s_state.valid) return;
      for (int i = 0; i < 7; i++) { v[i] = s_state.vsSrv[i]; if (v[i]) v[i]->AddRef(); }
      v[7] = s_state.psSrv; if (v[7]) v[7]->AddRef(); }
    done = true;
    std::wstring dir = g_cfg.baseDir + L"textures\\"; CreateDirectoryW(dir.c_str(), nullptr); dir += L"pasto_editor\\"; CreateDirectoryW(dir.c_str(), nullptr);
    int ok = 0, fail = 0;
    for (int i = 0; i < 8; i++) {
        if (!v[i]) continue;
        ID3D11Resource* r = nullptr; v[i]->GetResource(&r);
        if (r) { wchar_t nm[16]; if (i < 7) swprintf(nm, 16, L"vs%d.dds", i); else wcscpy_s(nm, L"ps.dds");
            if (SUCCEEDED(DirectX::SaveDDSTextureToFile(g_dev.imm, r, (dir + nm).c_str()))) ok++; else fail++;
            r->Release(); }
        v[i]->Release();
    }
    // (08/11 j, Agustin: "que el pasto del editor sea el de alto detalle que se carga de cerca") tambien los cbuffers del pasto del
    // partido (VS b0 64 B, VS b4 80 B, PS b0 80 B: escala de la sombra plana, uv de la cancha, color / parametros del PS) en cb.bin,
    // para que el editor dibuje con los mismos valores que el pasto de cerca del partido y no con los del estado propio
    { ID3D11Buffer* src[3] = { s_cpVs0, s_cpVs4, s_cpPs0 }; const UINT sz[3] = { 64, 80, 80 }; unsigned char all[224] = {}; UINT at = 0; bool good = true;
      for (int i = 0; i < 3 && good; i++) {
          if (!src[i]) { good = false; break; }
          D3D11_BUFFER_DESC bd = {}; bd.ByteWidth = sz[i]; bd.Usage = D3D11_USAGE_STAGING; bd.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
          ID3D11Buffer* stg = nullptr; if (FAILED(g_dev.dev->CreateBuffer(&bd, nullptr, &stg)) || !stg) { good = false; break; }
          D3D11_BOX bx = { 0, 0, 0, sz[i], 1, 1 }; g_dev.imm->CopySubresourceRegion(stg, 0, 0, 0, 0, src[i], 0, &bx);
          D3D11_MAPPED_SUBRESOURCE ms = {}; if (SUCCEEDED(g_dev.imm->Map(stg, 0, D3D11_MAP_READ, 0, &ms))) { memcpy(all + at, ms.pData, sz[i]); g_dev.imm->Unmap(stg, 0); } else good = false;
          stg->Release(); at += sz[i]; }
      if (good) { FILE* f = nullptr; if (_wfopen_s(&f, (dir + L"cb.bin").c_str(), L"wb") == 0 && f) { fwrite(all, 1, sizeof all, f); fclose(f); ok++; } else fail++; } }
    Log("pasto en el editor: texturas y cbuffers de la cancha de este partido guardados (%d, %d fallaron) en PES21FX\\textures\\pasto_editor: el editor los usa desde la proxima sesion", ok, fail);
}

static void StartStateDrop(); void GrassStartKick();
void GrassPresent() {
    GrassStartKick();
    if (s_startSt.load(std::memory_order_relaxed) == 2) { bool real; { std::lock_guard<std::mutex> lk(s_stMx); real = s_state.valid; } if (real) StartStateDrop(); }
    GrassSaveStadium();
    float T[4]; Thresholds(T);
    // (27/10 o) densidad adaptativa (fila 333): la DLL mide el tiempo entre Presents y, si los FPS quedan por debajo del objetivo x333,
    // baja la densidad del pasto del mod (C base y piso de capas) hasta el minimo y333; cuando sobran FPS la vuelve a subir despacio.
    // Es la unica "cache" que paga: el costo del pasto es dibujar millones de triangulos chicos cada cuadro (camara, jugadores y luz
    // cambian), no calcular la lista de parcelas (el compute cuesta decimas de ms). 0 = apagado.
    { static double lastT = -1.0; static float ema = 0.0f; static double nextAdj = 0.0, nextLogA = 0.0; double tn = Now();
      if (lastT >= 0.0) { float dt = (float)std::clamp(tn - lastT, 0.0005, 0.5); ema = ema <= 0.0f ? dt : ema + (dt - ema) * 0.1f; }
      lastT = tn;
      // (08/11 z, Agustin: "fps objetivo en vistas cercanas") vista cercana = el nivel 0 (hojas de cerca) tiene mas parcelas que los otros dos
      // juntos (primeros planos, repeticiones de cerca); ahi mandan x410 / y410 si estan (0 = los generales). Cada vista guarda su densidad
      const bool nearV = g_grassDbg.ring[0] > g_grassDbg.ring[1] + g_grassDbg.ring[2] && g_grassDbg.ring[0] > 0;
      const bool useN = nearV && g_cfg.live[410][0] >= 20.0f;
      float target = useN ? g_cfg.live[410][0] : g_cfg.live[333][0];
      float floorA = useN ? (g_cfg.live[410][1] > 0.05f ? std::clamp(g_cfg.live[410][1], 0.2f, 1.0f) : 0.6f)
                          : (g_cfg.live[333][1] > 0.05f ? std::clamp(g_cfg.live[333][1], 0.2f, 1.0f) : 0.4f);
      { static bool lastNear = false; if (useN != lastNear) { lastNear = useN; s_adapt = s_adaptV[useN ? 1 : 0]; } }
      // (08/11 y, Agustin: "esas opciones no optimizan nada") con Calidad Ultra (x61 = 4) la adaptativa quedaba apagada sin avisar: el log no
      // tenia ninguna linea "pasto adaptativo" y mover x333 no cambiaba nada. Ahora vale en todas las calidades (x333 < 20 = apagada) y se anota
      s_adaptTm.store(target >= 20.0f, std::memory_order_relaxed);
      // (03/12) hojas 3D: fuera de las vistas cercanas (o con la adaptativa apagada) vuelven al 100 % de a poco (sin saltos al cambiar de toma)
      { static double nextBd = 0.0; if (!useN && tn >= nextBd) { nextBd = tn + 0.5; s_bladeAd.store((std::min)(1.0f, s_bladeAd.load() * 1.06f)); } }
      const bool bladesHere = useN && s_bladeLast.load() && s_bladeSum.load() > 20000;
      const float bdFloor = g_cfg.live[410][1] > 0.05f ? std::clamp(g_cfg.live[410][1], 0.2f, 1.0f) : 0.35f;
      // (03/12, prueba de Agustin: "esto cambia en otras camaras") durante la prueba completa la adaptativa queda quieta al 100 %: si no, cada
      // foto salia con otra cantidad de pasto (hojas 3D x1.00 -> x0.27 -> x1.00 en el log) y las comparaciones con la base median eso
      // (09/12, Agustin: "evita que el pasto cambie al rotar la camara o al cambiar la camara, para no perder cantidad de pasto"; el 06/12: "las
      // vistas con fps adaptativos no funcionan") la adaptativa queda siempre quieta al 100 %: cambiaba la cantidad de pasto segun la toma
      // (vista cercana / general por el conteo de parcelas, que cambia al girar) y no daba FPS
      if (true) { s_adapt = 1.0f; s_bladeAd.store(1.0f); s_adaptV[0] = s_adaptV[1] = 1.0f; nextAdj = tn + 1.0;
          if (tn >= nextLogA && g_cfg.live[58][3] > 0.5f && target >= 20.0f) { nextLogA = tn + 60.0; Log("pasto adaptativo: quieto al 100 %% siempre (09/12: la cantidad de pasto no cambia con la camara; x333 / x410 no se usan)"); } }
      else if (PruebaRunning()) { s_adapt = 1.0f; s_bladeAd.store(1.0f); s_adaptV[0] = s_adaptV[1] = 1.0f; nextAdj = tn + 1.0; }
      else if (target < 20.0f) { s_adapt = 1.0f; nextAdj = 0.0;
          if (tn >= nextLogA && g_cfg.live[58][3] > 0.5f) { nextLogA = tn + 30.0; Log("pasto adaptativo: apagado (x333 = %.0f; hace falta 20 o mas)", target); } }
      else if (tn >= nextAdj && ema > 0.0f) { nextAdj = tn + 0.5;
          float fps = 1.0f / ema; float a = s_adapt.load();
          // (11/11 l, Agustin: "la densidad automatica no funciona correctamente para ganar fps", captura a 15 FPS con x333 = 59: el pasto
          // quedo al minimo x0.61 y los FPS siguieron en 15) si bajar el pasto no sube los FPS el cuello de botella es otro (la luz, el
          // SSGI, la CPU): se vuelve al 100 % y la adaptativa descansa 60 s. Se mide desde que empieza a bajar (fps0 con a0)
          static float fps0 = 0.0f, a0 = 1.0f, bd0 = 1.0f; static double t0 = 0.0, restUntil = 0.0;
          float bd = s_bladeAd.load();
          // (13/11, Agustin: "la densidad adaptativa no funciona, se pierde calidad igual ... el pasto mas lejano carga una version de poca
          // cantidad") ADAPTATIVA v2. Su log: el pasto medio y lejano cuesta 0.1-0.4 ms y el de cerca 2-15 ms con el cuadro en 46-75 ms; la v1
          // recortaba SOLO el medio y el lejano (lo barato y lo que mas se ve ralo) y nunca el de cerca. Ahora: el medio y el lejano siempre al
          // 100 %; solo se recorta el de cerca, nunca por debajo de 0.6, y solo si el pasto pesa al menos el 25 % del cuadro (si pesa menos,
          // sacar pasto no puede llegar al objetivo: no se toca). Sin la medida de la GPU todavia, como antes pero solo el de cerca
          floorA = (std::max)(floorA, 0.6f);
          const float gMs = s_grassMsEma.load(), frMs = ema * 1000.0f, share = (gMs >= 0.0f && frMs > 0.0f) ? gMs / frMs : -1.0f;
          static double nextLogS = 0.0;
          if (tn < restUntil) { a = (std::min)(1.0f, a * 1.06f); bd = (std::min)(1.0f, bd * 1.06f); }
          else if (fps < target * 0.97f && share >= 0.0f && share < 0.25f) {
            a = (std::min)(1.0f, a * 1.06f); bd = (std::min)(1.0f, bd * 1.06f); fps0 = 0.0f;
            if (tn >= nextLogS && g_cfg.live[58][3] > 0.5f) { nextLogS = tn + 10.0; Log("pasto adaptativo v2: FPS %.0f (objetivo %.0f) pero el pasto es %.1f ms de %.1f ms del cuadro (%.0f %%): sacar pasto no llega, no se recorta", fps, target, gMs, frMs, 100.0f * share); }
          }
          else {
            if (fps < target * 0.97f) {
              if ((a >= 0.999f && bd >= 0.999f) || fps0 <= 0.0f) { fps0 = fps; a0 = a; bd0 = bd; t0 = tn; }
              // (03/12) primero las hojas 3D (lo mas caro), despues las tarjetas de cerca
              if (bladesHere && bd > bdFloor + 1e-3f) bd = (std::max)(bdFloor, bd * 0.88f); else a = (std::max)(floorA, a * 0.93f);
              const bool atFloor = a <= floorA + 1e-3f && (!bladesHere || bd <= bdFloor + 1e-3f);
              // a los 6 s de bajar (o en el minimo) se compara: menos del 30 % de pasto sacado con menos de 5 % de FPS ganados = inutil
              // (06/12, Agustin: "las vistas con fps adaptativos no funcionan, y solo hace que se vea peor pero no se gana mas rendimiento"; su
              // registro: FPS 12-14 con objetivo 54, hojas 3D en el minimo x0.27 y cerca x0.60 durante minutos, pasto 27 ms de un cuadro de 75)
              // en el minimo y todavia por debajo de la mitad del objetivo = el recorte ya no puede alcanzarlo: tambien vuelve al 100 %
              const bool farOff = atFloor && fps < target * 0.5f;
              if (tn - t0 > 6.0 && (farOff || ((atFloor || a * bd < a0 * bd0 * 0.75f) && fps < fps0 * 1.05f))) {
                  Log("pasto adaptativo: bajar el pasto no %s (%.0f con x%.2f / hojas 3D x%.2f -> %.0f con x%.2f / x%.2f, objetivo %.0f): el limite es otro, vuelve al 100 %% y descansa %d s", farOff ? "alcanza ni la mitad del objetivo" : "sube los FPS", fps0, a0, bd0, fps, a, bd, target, farOff ? 300 : 60);
                  a = 1.0f; bd = 1.0f; restUntil = tn + (farOff ? 300.0 : 60.0); fps0 = 0.0f; s_adaptV[0] = s_adaptV[1] = 1.0f;
              }
            } else { fps0 = 0.0f; if (fps > target * 1.10f) { if (a < 0.999f) a = (std::min)(1.0f, a * 1.06f); else bd = (std::min)(1.0f, bd * 1.06f); } }   // (27/10 q) 1.03 -> 1.06: volvia al 100 % en 15 s, ahora en 8; (03/12) primero las tarjetas, despues las hojas 3D
          }
          s_adapt = a; s_adaptV[useN ? 1 : 0] = a; if (useN) s_bladeAd.store(bd);
          if (tn >= nextLogA && g_cfg.live[58][3] > 0.5f) { nextLogA = tn + 10.0; Log("pasto adaptativo v3 (%s): FPS %.0f (objetivo %.0f), pasto %.1f ms (%.0f %% del cuadro) -> hojas 3D x%.2f (minimo %.2f, y410), cerca x%.2f, medio y lejos al 100 %% (minimo %.2f, calidad %d, parcelas %d/%d/%d)", useN ? "vista cercana, fila 410" : "general, fila 333", fps, target, gMs, share >= 0.0f ? 100.0f * share : -1.0f, s_bladeAd.load(), bdFloor, a, floorA, (int)(g_cfg.live[61][0] + 0.5f), g_grassDbg.ring[0], g_grassDbg.ring[1], g_grassDbg.ring[2]); } } }
    if (s_vbState.load() == 1 && s_vbStage && g_dev.imm) {
        D3D11_MAPPED_SUBRESOURCE m;
        if (SUCCEEDED(g_dev.imm->Map(s_vbStage, 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m))) {
            const unsigned char* b = (const unsigned char*)m.pData; const unsigned short* h = (const unsigned short*)m.pData; const float* fl = (const float*)m.pData;
            auto half = [](unsigned short x) { unsigned s = (x >> 15) & 1, e = (x >> 10) & 31, mt = x & 1023; float v; if (e == 0) v = ldexpf((float)mt, -24); else if (e == 31) v = 0.f; else v = ldexpf((float)(mt | 1024), (int)e - 25); return s ? -v : v; };
            std::string line = "pasto: formato de vertices (stride " + std::to_string(s_vbStride) + ", offset " + std::to_string(s_vbOffset) + ", IB fmt " + std::to_string(s_ibFmt) + ")\n  hex:";
            for (int i = 0; i < 48; i++) { char t[8]; snprintf(t, 8, " %02x", b[i]); line += t; if (i % 12 == 11) line += " |"; }
            line += "\n  como half:"; for (int i = 0; i < 24; i++) { char t[24]; snprintf(t, 24, " %.3f", half(h[i])); line += t; if (i % 6 == 5) line += " |"; }
            line += "\n  como float:"; for (int i = 0; i < 12; i++) { char t[24]; snprintf(t, 24, " %.3f", fl[i]); line += t; if (i % 3 == 2) line += " |"; }
            line += "\n  slot 1 hex:"; for (int i = 256; i < 256 + 32; i++) { char t[8]; snprintf(t, 8, " %02x", b[i]); line += t; if ((i - 256) % 8 == 7) line += " |"; }
            // (20/10) slot 1 = normal half4 @0, tangente half4 @8, uv half2 @16 (stride 20): se listan 12 vertices con su posicion
            line += "\n  vertices (pos | normal | tangente | uv):";
            for (int v = 0; v < 12; v++) { const float* pv = fl + v * 3; const unsigned short* hv = h + 128 + v * 10; char t[200];
                snprintf(t, sizeof t, "\n   %2d: (%.3f %.3f %.3f) | (%.2f %.2f %.2f) | (%.2f %.2f %.2f) | uv (%.3f %.3f)", v, pv[0], pv[1], pv[2], half(hv[0]), half(hv[1]), half(hv[2]), half(hv[4]), half(hv[5]), half(hv[6]), half(hv[8]), half(hv[9])); line += t; }
            line += "\n  indices:"; for (int i = 0; i < 48; i++) { char t[12]; snprintf(t, 12, " %u", (unsigned)h[384 + i]); line += t; if (i % 3 == 2) line += " |"; }
            Log("%s", line.c_str());
            g_dev.imm->Unmap(s_vbStage, 0); s_vbState = 2;
        }
    }
    static double nextLog = 0; double t = Now();
    if (t > nextLog && g_cfg.live[58][3] > 0.5f) { nextLog = t + 3.0;
        static int lastPres = 0; int pres = s_frame.load(); int dp = pres - lastPres; lastPres = pres;
        int eh[3], lh[3]; { std::lock_guard<std::mutex> lk(s_recMx); for (int k = 0; k < 3; k++) { eh[k] = s_execHist[k]; lh[k] = s_lagHist[k]; s_execHist[k] = 0; s_lagHist[k] = 0; } }
        int fr = s_framesRead; s_framesRead = 0; int fng = s_framesNoGrass; s_framesNoGrass = 0;
        int age = s_capPres.load() >= 0 ? pres - s_capPres.load() : -1;
        if (s_tmN > 0 || s_tmDisjoint > 0 || s_tmLost > 0) {   // (1/11) ms de GPU por nivel (promedio y maximo de las emisiones medidas en estos 3 s)
            double n = (std::max)(1, s_tmN);
            Log("pasto GPU (3 s): %d emisiones medidas | compute %.2f ms (max %.2f) | nivel 0 cerca %.2f (max %.2f) | nivel 1 medio %.2f (max %.2f) | nivel 2 lejos %.2f (max %.2f) | total %.2f ms por cuadro | descartadas: reloj %d, listas sin ejecutar %d",
                s_tmN, s_tmSum[0] / n, s_tmMax[0], s_tmSum[1] / n, s_tmMax[1], s_tmSum[2] / n, s_tmMax[2], s_tmSum[3] / n, s_tmMax[3], (s_tmSum[0] + s_tmSum[1] + s_tmSum[2] + s_tmSum[3]) / n, s_tmDisjoint, s_tmLost);
        { const int nf = s_farN.exchange(0); if (nf > 0) Log("pasto en la camara de juego (3 s): %d medidas, %.1f ms de un tope de %.1f (z889), capas de lejos al %.0f %%, ancho minimo %.1f px (y889), estado propio %d (x889)", nf, s_farMs.load(), g_cfg.live[889][2], s_farK.load() * 100.0f, g_cfg.live[889][1], s_startSt.load()); }
            Log("pasto GPU (3 s) detalle: prepasada de profundidad (todos sus niveles, dentro del nivel 0) %.2f ms (max %.2f) | hojas 3D en la pasada de color %.2f (max %.2f) | resto del nivel 0 (tarjetas cercanas pintadas) %.2f",
                s_tmXSum[0] / n, s_tmXMax[0], s_tmXSum[1] / n, s_tmXMax[1], (std::max)(0.0, (s_tmSum[1] - s_tmXSum[0] - s_tmXSum[1]) / n));
            for (int k = 0; k < 2; k++) { s_tmXSum[k] = 0; s_tmXMax[k] = 0; }
            for (int k = 0; k < 4; k++) { s_tmSum[k] = 0; s_tmMax[k] = 0; } s_tmN = 0; s_tmDisjoint = 0; s_tmLost = 0; }
        Log("pasto v3: llamadas %d, emisiones grabadas %d (desde la base %d, desde el pasto del juego %d; en contextos diferidos %d, inmediato %d) | GPU: %d Presents, %d cuadros leidos, emisiones ejecutadas por cuadro 0:%d 1:%d 2+:%d (cuadros sin pasto del mod %d), grabacion->ejecucion 0:%d 1:%d 2+:%d Presents, x63 %s | parcelas %d (niveles %d/%d/%d, perdidas por ranura llena %d, prepasada %d niveles), malla cercana %u idx, estado: %s | v4: %d dibujos con manojos curvos | camara del compute: m11 %.2f ojo (%.1f %.1f %.1f) cb2 off %u n %u de %u B, umbrales %.0f/%.0f/%.0f px/m, dibujos del pasto sin PS de hojas %d, en pasadas de otro tamano %d (DSV %ux%u, RTVs %u) | estado guardado hace %d Presents, t5 igual %d / distinta %d | base: hasta %d dibujos por grabacion, %d despues de las hojas; emision diferida por dibujo %d / targets %d / limpieza %d / fin %d / ejecucion %d / ClearState %d, con otros targets %d, perdidas %d | estados de las hojas: stencil base %d, sin RT4 %d, color suelo %d, sin nada %d; pasto del juego sin base debajo (x299) %d | pelota vieja en la base: de hace 1-2 Presents %d, mas %d (capturas antes de la emision pendiente %d)",
            g_grassDbg.calls, g_grassDbg.emits, s_emitBase.exchange(0), s_emitGame.exchange(0), s_recDeferred.exchange(0), s_recImmediate.exchange(0),
            dp, fr, eh[0], eh[1], eh[2], fng, lh[0], lh[1], lh[2], s_missing.load() ? "1 (mod sin dibujar: pasto del juego entero)" : "0",
            g_grassDbg.patches, g_grassDbg.ring[0], g_grassDbg.ring[1], g_grassDbg.ring[2], g_grassDbg.lost, s_preLast.load(), g_grassDbg.lod,
            g_grassDbg.why ? g_grassDbg.why : "-", g_denseDraws.exchange(0), s_camM11, s_camEye[0], s_camEye[1], s_camEye[2], s_cb2Off, s_cb2N, s_cb2Bytes, T[0], T[1], T[2], s_skipNoPs.exchange(0),
            s_offPass.exchange(0), s_offW, s_offH, s_offRtv, age, s_t5Same.exchange(0), s_t5Diff.exchange(0),
            s_turfMaxRec.exchange(0), s_turfAfter.exchange(0), s_flushWhy[0].exchange(0), s_flushWhy[1].exchange(0), s_flushWhy[2].exchange(0), s_flushWhy[3].exchange(0),
            s_flushWhy[4].exchange(0), s_flushWhy[5].exchange(0), s_flushOther.exchange(0), s_pendLost.exchange(0),
            s_emitSt.exchange(0), s_emitRt4.exchange(0), s_emitSnap.exchange(0), s_emitBare.exchange(0), s_skipNoBase.exchange(0),
            s_ballStale1.exchange(0), s_ballStaleN.exchange(0), s_capEarly.exchange(0));
        { const int cp = s_r4Copies.exchange(0), bd = s_r4Binds.exchange(0);   // (11/11 j)
          Log("pasto luz del estadio en las hojas (y290 = %.0f): copias de RT4 %d, dibujos con la copia %d%s", g_cfg.live[290][1], cp, bd, s_r4Failed ? " | NO SE PUDO CREAR LA COPIA" : ""); }
        { const int cu = s_cartaUse.exchange(0); if (cu) Log("pasto tarjetas de matas (917, 3 s): %d emisiones, %d matas en el ultimo cuadro leido (%d trozos, tope %u)%s, hasta %.0f px/m, alto %.0f mm", cu, g_grassDbg.ring[0] * 16, g_grassDbg.ring[0], kCartaCap, g_grassDbg.ring[0] >= (int)kCartaCap ? " TOPE LLENO" : "", g_cfg.live[917][3], CartaAlto() * 1000.0f); }
        if (s_bladeLast.load()) Log("pasto hojas 3D (z410): celdas %d, hojas por celda %d en promedio (%d hojas, %d trozos de %u), tope por celda x%.2f, umbral %.0f px/m, con la variante %d veces, profundidad antes del shader %d veces | borde real de las hojas 3D (x648) %.2f = %.0f px/m%s | pasto del juego con la copia del suelo %d dibujos", s_bladeCells.load(), s_bladePer.load(), s_bladeSum.load(), s_bladeChunks.load(), kBladeChunk, s_bladeScale.load(), s_bladeThrLast, s_b3Draws.load(), s_ezUse.load(),
            s_bladeEdge.load(), s_bladeEdgeThr.load() > 1.0f ? s_bladeEdgeThr.load() * exp2f(s_bladeEdge.load() * 0.25f - 4.0f) : 0.0f, s_bladeEdge.load() <= -50.0f ? " (todo entra en el tope)" : (s_bladeEdge.load() >= 50.0f ? " (sin pedido)" : ""), s_ggGnd.exchange(0));
        g_grassDbg.calls = 0; g_grassDbg.emits = 0; g_grassDbg.sparseLast = g_grassDbg.sparse; g_grassDbg.sparse = 0; }
}

// emite el pasto del mod en este cuadro. bound = el estado del dibujo de pasto del juego ya esta puesto (se llama desde
// ese dibujo); si no, se pone el guardado y se devuelve el del contexto al terminar.
// Devuelve true si los dibujos quedaron grabados (la grabacion ya lleva su emision).
static thread_local bool t_editor = false;   // (08/11 c) emision en el editor (x393): sin estados de la base, alcance y393
// (11/11 j) y290 = 0: la luz del estadio de la base (RT4) para las hojas, copiada UNA vez por grabacion (la primera hoja / recorte / pasto del
// juego despues de la base) y enlazada en t44 del PS de las hojas. null = no corresponde (y290 = 1, editor, sin la base debajo, sin copia)
static ID3D11ShaderResourceView* BaseRT4ForBlades(ID3D11DeviceContext* c, bool baseUnder) {
    if (!baseUnder || g_cfg.live[290][1] > 0.5f || t_editor || !g_dev.dev) return nullptr;
    if (RecClaim(c, &GRec::r4)) { ID3D11ShaderResourceView* s = SnapshotRT(c, 4); if (s) s_r4Copies++; return s; }
    std::lock_guard<std::mutex> lk(s_bsMx);
    if (s_r4Failed || !s_r4Srv || s_hyDev != g_dev.dev) return nullptr;
    s_r4Srv->AddRef(); return s_r4Srv;
}
// (12/11 23:45) w447 sombra real en las puntas: formatos de RT2 con alfa suficiente (la visibilidad del sol va en .w); coarse = alfa de 2 bits
static bool SunVisFmtOk(DXGI_FORMAT f, bool& coarse) {
    coarse = f == DXGI_FORMAT_R10G10B10A2_UNORM;
    switch (f) {
    case DXGI_FORMAT_R8G8B8A8_UNORM: case DXGI_FORMAT_R8G8B8A8_UNORM_SRGB: case DXGI_FORMAT_B8G8R8A8_UNORM: case DXGI_FORMAT_B8G8R8A8_UNORM_SRGB:
    case DXGI_FORMAT_R16G16B16A16_FLOAT: case DXGI_FORMAT_R16G16B16A16_UNORM: case DXGI_FORMAT_R32G32B32A32_FLOAT: case DXGI_FORMAT_R10G10B10A2_UNORM:
        return true;
    // (06/12) registro de Agustin: el t14 de la composicion es R8 (formato 60, vista 61) = la sombra del sol en un solo canal, y la copia
    // no se hacia nunca ("formato 405" cada 30 s): las hojas y la base creian estar siempre al sol. Un canal vale: PESSunVisGate lee .x
    case DXGI_FORMAT_R8_UNORM: case DXGI_FORMAT_R16_UNORM: case DXGI_FORMAT_R16_FLOAT: case DXGI_FORMAT_R32_FLOAT:
        return true;
    default: return false;
    }
}
// BeforeDraw de las 9 pasadas del sol: su RT2 (se compara con el t14 de la composicion; 13/11: si es otro no se copia) y su mezcla (vistas chicas no)
void GrassSunVisNoteSunPass(ID3D11DeviceContext* c, bool roof) {   // roof: esta variante lee la sombra del estadio en t4
    const bool puntas = GrassLive(447, 3) >= 0.001f;
    if (g_cfg.bypass || (!puntas && !RtShadowAmbOn() && !GrassAirRoofOn())) return;   // (22/12 tc7k1c) el rebote de luz con rayos tambien usa lo que copia SwNoteSun
    if (g_bbW) { D3D11_VIEWPORT vp[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nv = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE;
        c->RSGetViewports(&nv, vp); if (nv && (UINT)vp[0].Width * 4 < g_bbW * 3) return; }
    if (roof) SwNoteSun(c);   // (09/12 wn91iz) w447 v2: matrices y texturas de la sombra del sol para el pasto del cuadro siguiente
    if (!puntas) return;
    ID3D11RenderTargetView* rt[3] = {}; c->OMGetRenderTargets(3, rt, nullptr);
    const bool has2 = rt[2] != nullptr;
    if (rt[2]) { ID3D11Resource* r = nullptr; rt[2]->GetResource(&r); if (r) { s_svSunRT2.store((void*)r); r->Release(); } }
    for (auto* v : rt) if (v) v->Release();
    if (!has2) return;
    // (13/11) mezcla del RT2: si el alfa no se escribe tal cual (mascara sin A, o mezcla que no lo deja pasar) el .w seria el valor de la
    // limpieza en todos lados y las puntas al sol quedarian como en la sombra: entonces no se copia (como antes). Si el color del RT2 se
    // mezcla con el alfa del shader, el .w nuevo de e9c13 / b8a2 / 7dbbc cambiaria tambien el .xyz (la composicion): solo se avisa
    { ID3D11BlendState* bs = nullptr; FLOAT bf[4] = {}; UINT sm = 0; c->OMGetBlendState(&bs, bf, &sm);
      D3D11_BLEND_DESC bd = {}; bd.RenderTarget[0].RenderTargetWriteMask = (UINT8)D3D11_COLOR_WRITE_ENABLE_ALL;   // estado por defecto de D3D11
      if (bs) { bs->GetDesc(&bd); bs->Release(); }
      const D3D11_RENDER_TARGET_BLEND_DESC& b = bd.RenderTarget[bd.IndependentBlendEnable ? 2 : 0];
      auto sa = [](D3D11_BLEND f) { return f == D3D11_BLEND_SRC_ALPHA || f == D3D11_BLEND_INV_SRC_ALPHA || f == D3D11_BLEND_SRC_ALPHA_SAT || f == D3D11_BLEND_SRC1_ALPHA || f == D3D11_BLEND_INV_SRC1_ALPHA; };
      const bool okA = (b.RenderTargetWriteMask & D3D11_COLOR_WRITE_ENABLE_ALPHA) != 0
          && (!b.BlendEnable || (b.BlendOpAlpha == D3D11_BLEND_OP_ADD && b.SrcBlendAlpha == D3D11_BLEND_ONE) || b.BlendOpAlpha == D3D11_BLEND_OP_MAX);
      const bool okC = !b.BlendEnable || (!sa(b.SrcBlend) && !sa(b.DestBlend));
      const int v = okA ? 1 : 0;
      static std::atomic<int> lines{0};
      if (s_svBlendOk.exchange(v) != v && lines.fetch_add(1) < 8)
          Log("pasto w447: mezcla del RT2 de la pasada del sol: on %d src %d dst %d op %d | alfa %d %d %d | mascara %x -> %s%s",
              (int)b.BlendEnable, (int)b.SrcBlend, (int)b.DestBlend, (int)b.BlendOp, (int)b.SrcBlendAlpha, (int)b.DestBlendAlpha, (int)b.BlendOpAlpha, (unsigned)b.RenderTargetWriteMask,
              okA ? "se copia" : "el alfa no se escribe tal cual: no se copia (las puntas quedan como antes)", okC ? "" : " | AVISO: el .w cambia el .xyz del RT2 (la composicion)"); }
}
// despues del dibujo de la composicion (619b86cb, FX_DRAW de hooks.cpp; puede ser un contexto diferido): copia de t14 una vez por cuadro
void GrassSunVisAfterComposition(ID3D11DeviceContext* c) {
    if (g_cfg.bypass || !g_dev.dev || GrassLive(447, 3) < 0.001f) return;
    SwNoteComp(c);   // (09/12 wn91iz) w447 v2: la camara de este cuadro (b2 de la composicion)
    const int f = PresentNo();
    { static std::atomic<double> next{0.0}; const double tn = Now();   // registro cada 30 s (13/11: atomico, la composicion puede grabarse en varios hilos)
      double nx = next.load();
      if (tn >= nx && next.compare_exchange_strong(nx, tn + 30.0)) { const bool first = nx == 0.0;
        if (!first) { const int isRt2 = s_svIsRt2.load();
            Log("pasto w447 sombra real en las puntas (30 s): copias de la sombra %d, emisiones / dibujos de hojas con la copia %d, dibujos de la base con la copia %d | sin copia: vieja %d, corte de camara %d | composiciones sin copiar: vista chica %d, sin t14 %d, formato %d, t14 no es el RT2 del sol %d, mezcla del RT2 %d | t14 %s%s",
                s_svCopies.exchange(0), s_svBinds.exchange(0), s_svBindsBase.exchange(0), s_svStale.exchange(0), s_svCut.exchange(0), s_svSmall.exchange(0), s_svNoT14.exchange(0), s_svBadFmt.exchange(0), s_svNotRt2.exchange(0), s_svNoBlend.exchange(0),
                isRt2 > 0 ? "= RT2 de la pasada del sol" : (isRt2 == 0 ? "DISTINTO del RT2 de la pasada del sol" : "sin comparar"), s_svFailed ? " | NO SE PUDO CREAR LA COPIA" : ""); }
            Log("pasto w447 v2 sombra en el mundo (30 s): pasadas del sol copiadas %d, composiciones copiadas %d, dibujos de hojas %d, dibujos de la base %d | sin: texturas t3/t4 %d, cbuffer %d, composicion sin pasada del sol del cuadro %d, vieja %d | x617 %.2f y617 %.2f w617 %.2f",
                s_swSunN.exchange(0), s_swCompN.exchange(0), s_swBindN.exchange(0), s_swBindBaseN.exchange(0), s_swNoTex.exchange(0), s_swNoCb.exchange(0), s_swNoComp.exchange(0), s_swStale.exchange(0),
                g_cfg.live[617][0], g_cfg.live[617][1], g_cfg.live[617][3]); } }
    if ((g_cfg.live[104][0] < 0.5f && g_cfg.live[139][0] < 0.5f) || g_cfg.live[114][3] < 0.5f) return;   // sin el pasto v3 (x139 lo prende en la GPU) o de noche (114.w = dia soleado) las hojas no la leen
    if (s_svFrame.load() == f) return;   // una por cuadro
    if (g_bbW) { D3D11_VIEWPORT vp[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nv = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE;
        c->RSGetViewports(&nv, vp);
        if (nv && (UINT)vp[0].Width * 4 < g_bbW * 3) { s_svSmall++; return; } }   // composicion de otra camara del juego (vista chica): no es la de las hojas
    if (s_svBlendOk.load() == 0) { s_svNoBlend++; return; }   // (13/11) el RT2 del sol no guarda su .w tal cual (log de GrassSunVisNoteSunPass): como antes
    ID3D11ShaderResourceView* sv = nullptr; c->PSGetShaderResources(14, 1, &sv);
    if (!sv) { s_svNoT14++; return; }
    D3D11_SHADER_RESOURCE_VIEW_DESC vd; sv->GetDesc(&vd);
    ID3D11Resource* res = nullptr; sv->GetResource(&res); sv->Release();
    if (!res) { s_svNoT14++; return; }
    { void* sr = s_svSunRT2.load(); s_svIsRt2 = sr ? (sr == (void*)res ? 1 : 0) : -1; }
    const int isRt2 = s_svIsRt2.load();
    ID3D11Texture2D* t = nullptr; res->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&t); res->Release();
    if (!t) { s_svNoT14++; return; }
    D3D11_TEXTURE2D_DESC td; t->GetDesc(&td);
    bool coarse = false;
    const bool fmtOk = SunVisFmtOk(vd.Format, coarse);
    const bool dimOk = vd.ViewDimension == D3D11_SRV_DIMENSION_TEXTURE2D && td.SampleDesc.Count == 1 && td.ArraySize == 1 && !(td.MiscFlags & D3D11_RESOURCE_MISC_TEXTURECUBE);
    const bool ok = fmtOk && dimOk && isRt2 != 0;   // (13/11) t14 distinto del RT2 de la pasada del sol: no se copia (sin comparar, -1: si)
    { static std::atomic<int> lg{0}; if (lg.fetch_add(1) == 0)
        Log("pasto w447 sombra real en las puntas: t14 de la composicion %ux%u, formato %d (vista %d, dimension %d, muestras %u, capas %u), %s%s",
            td.Width, td.Height, (int)td.Format, (int)vd.Format, (int)vd.ViewDimension, td.SampleDesc.Count, td.ArraySize,
            isRt2 > 0 ? "es el RT2 de la pasada del sol" : (isRt2 == 0 ? "NO es el RT2 de la pasada del sol: no se copia (las puntas quedan como antes)" : "sin RT2 de la pasada del sol anotado para comparar"),
            !fmtOk ? " | formato sin canal de sombra legible: no se copia (las puntas quedan como antes)"
                : (!dimOk ? " | no es una textura 2D simple: no se copia (las puntas quedan como antes)"
                : ((ok && coarse) ? " | alfa de 2 bits (R10G10B10A2): la penumbra queda en 4 escalones" : ""))); }
    if (!ok) { t->Release(); if (fmtOk && dimOk) s_svNotRt2++; else s_svBadFmt++; return; }
    ID3D11Texture2D* dst = nullptr;
    {
        std::lock_guard<std::mutex> lk(s_bsMx);
        if (s_hyDev != g_dev.dev) { HyDropLocked(); s_hyDev = g_dev.dev; }
        const bool same = s_svDesc.Width == td.Width && s_svDesc.Height == td.Height && s_svDesc.MipLevels == td.MipLevels && s_svDesc.Format == td.Format && s_svFmt == vd.Format && s_svMip == vd.Texture2D.MostDetailedMip;
        if (!same) {   // como SnapshotRT: textura propia con la misma descripcion (solo lectura) y la vista en el formato del juego
            if (s_svSrv) s_svSrv->Release(); if (s_svTex) s_svTex->Release(); s_svSrv = nullptr; s_svTex = nullptr; s_svFailed = false;
            s_svDesc = td; s_svFmt = vd.Format; s_svMip = vd.Texture2D.MostDetailedMip; s_svFrame = -100;
            D3D11_TEXTURE2D_DESC nd = td; nd.Usage = D3D11_USAGE_DEFAULT; nd.BindFlags = D3D11_BIND_SHADER_RESOURCE; nd.CPUAccessFlags = 0; nd.MiscFlags = 0;
            if (SUCCEEDED(g_dev.dev->CreateTexture2D(&nd, nullptr, &s_svTex)) && s_svTex) {
                D3D11_SHADER_RESOURCE_VIEW_DESC sd = {}; sd.Format = vd.Format; sd.ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2D; sd.Texture2D.MostDetailedMip = vd.Texture2D.MostDetailedMip; sd.Texture2D.MipLevels = 1;
                if (FAILED(g_dev.dev->CreateShaderResourceView(s_svTex, &sd, &s_svSrv))) s_svSrv = nullptr;
            } else s_svTex = nullptr;
            if (!s_svTex || !s_svSrv) { s_svFailed = true; Log("pasto w447: no se pudo crear la copia de la sombra del sol (t14 %ux%u formato %d / vista %d): las puntas quedan como antes", td.Width, td.Height, (int)td.Format, (int)vd.Format); }
        }
        if (!s_svFailed && s_svTex && s_svSrv) { dst = s_svTex; dst->AddRef(); }
    }
    if (dst) {
        c->CopyResource(dst, t); dst->Release(); s_svCopies++;
        s_svFrame = f;
        std::lock_guard<std::mutex> lk(s_bsMx);
        CamCutSince(s_svCutSeen);   // los cortes de camara de antes de esta copia ya estan dibujados en ella
    }
    t->Release();
}
// la copia para las hojas (con referencia) o null = como antes: editor, w447 = 0, copia de hace mas de 2 cuadros (noche, sin composicion, otra
// vista) o de antes de un corte de camara (hasta la proxima composicion), sin copia
static ID3D11ShaderResourceView* SunVisForBlades() {
    if (t_editor || g_cfg.bypass || !g_dev.dev || GrassLive(447, 3) < 0.001f) return nullptr;
    const int age = PresentNo() - s_svFrame.load();
    if (age < 0 || age > 2) { s_svStale++; return nullptr; }
    std::lock_guard<std::mutex> lk(s_bsMx);
    if (CamCutPeek(s_svCutSeen)) { s_svCut++; return nullptr; }
    if (s_svFailed || !s_svSrv || s_hyDev != g_dev.dev) return nullptr;
    s_svSrv->AddRef(); return s_svSrv;
}
// ===== (09/12 wn91iz) w447 v2: SOMBRA DEL SOL EN EL MUNDO PARA EL PASTO =====
// Agustin 09/12: "la sombra real no funciona como deberia", "las sombras del pasto del estadio se ven con delay y lag al rotar camaras".
// Su registro (04:15-04:34) muestra la copia de pantalla de arriba andando (1100-1300 copias / 30 s), o sea el atraso es del metodo: la
// copia es del cuadro ANTERIOR y se corre con la velocidad (o3.xy) de cada pixel; al girar la camara la sombra del estadio queda corrida
// y de 1-2 cuadros de antes. Ahora las hojas y la base leen la sombra DONDE ESTAN EN EL MUNDO, con las mismas texturas del sol del juego:
//  - cascadas (t3 de la pasada del sol, atlas 1 x 3 con m_shadowProjection / m_shadowProjection2 de su b2): jugadores, pelota, arco
//  - sombra precalculada del estadio (t4 momentos + t5 mascara, proyeccion b5 m_localParam[0..4]): tribunas y techo
//  - camara de ese cuadro: b2 de la composicion 619b (V = P^-1 PV, la misma cuenta de las capsulas, PESViewBasis)
// Orden del cuadro (decompilacion 09/12, gr_init_dx11.lua): GEOMETRY_PASS (el pasto) va antes de SUN_SHADOW 30 / SUNLIGHT 40, asi que
// cuando se dibuja el pasto el atlas todavia tiene las cascadas del cuadro anterior: las mismas de las matrices copiadas. Todo en la GPU
// (contextos diferidos: CopySubresourceRegion, nada se lee en la CPU). Sin copias del mismo cuadro o viejas: como antes (copia de pantalla)
static bool SwOn() {
    if (t_editor || g_cfg.bypass || !g_dev.dev || GrassLive(447, 3) < 0.001f) return false;
    const float* r = g_cfg.live[617];
    return (r[0] == 0.f && r[1] == 0.f && r[2] == 0.f && r[3] == 0.f) || r[3] > 0.5f;   // fila vacia = prendido
}
static bool SwEnsureCbLocked() {
    if (s_swCb) return true;
    D3D11_BUFFER_DESC bd = {}; bd.ByteWidth = kSwRegs * 16; bd.Usage = D3D11_USAGE_DEFAULT; bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
    std::vector<float> z(kSwRegs * 4, 0.0f); D3D11_SUBRESOURCE_DATA sd = { z.data(), 0, 0 };
    if (FAILED(g_dev.dev->CreateBuffer(&bd, &sd, &s_swCb))) s_swCb = nullptr;
    return s_swCb != nullptr;
}
// copia nReg registros del cbuffer del PS en 'slot' (con su desplazamiento de SetConstantBuffers1) al registro dstReg de s_swCb
static bool SwCopyCbLocked(ID3D11DeviceContext* c, UINT slot, UINT dstReg, UINT nReg) {
    ID3D11Buffer* b = nullptr; UINT f = 0, n = 0;
    ID3D11DeviceContext1* c1 = nullptr; c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1);
    if (c1) { c1->PSGetConstantBuffers1(slot, 1, &b, &f, &n); c1->Release(); } else c->PSGetConstantBuffers(slot, 1, &b);
    if (!b) return false;
    D3D11_BUFFER_DESC bd = {}; b->GetDesc(&bd);
    const UINT off = n ? f * 16 : 0, bytes = nReg * 16;
    const bool ok = (bd.BindFlags & D3D11_BIND_CONSTANT_BUFFER) && off + bytes <= bd.ByteWidth && dstReg + nReg <= kSwRegs;
    if (ok) { D3D11_BOX bx = { off, 0, 0, off + bytes, 1, 1 }; c->CopySubresourceRegion(s_swCb, 0, dstReg * 16, 0, 0, b, 0, &bx); }
    b->Release(); return ok;
}
// BeforeDraw de la pasada del sol de pantalla completa (la primera del cuadro): b2 (30 registros: hasta m_shadowMapResolutions), b5 (14:
// hasta m_localParam[4]) y t3 / t4 / t5
// (02/01) la luz en el aire de 619b (335, fuerza x555) lee la sombra del estadio en el mundo
bool GrassAirRoofOn() {
    if (GrassLive(335, 0) <= 0.0f) return false;
    const float x = GrassLive(555, 0), y = GrassLive(555, 1), z = GrassLive(555, 2), w = GrassLive(555, 3);
    return (x == 0.0f && y == 0.0f && z == 0.0f && w == 0.0f) || (w > 0.5f && x > 0.0f);   // = PESAirK de 619b
}
static void SwNoteSun(ID3D11DeviceContext* c) {
    if (!SwOn() && (t_editor || g_cfg.bypass || !g_dev.dev || (!RtShadowAmbOn() && !GrassAirRoofOn()))) return;   // (22/12 tc7k1c) tambien la usa el rebote de luz con rayos
    const int f = PresentNo();
    { std::lock_guard<std::mutex> lk(s_bsMx); if (s_swSunF == f) return; }
    ID3D11ShaderResourceView* v[3] = {}; c->PSGetShaderResources(3, 3, v);
    if (!v[0] || !v[1]) { s_swNoTex++; for (auto* x : v) if (x) x->Release(); return; }
    std::lock_guard<std::mutex> lk(s_bsMx);
    if (s_hyDev != g_dev.dev) { HyDropLocked(); s_hyDev = g_dev.dev; }
    if (!SwEnsureCbLocked() || !SwCopyCbLocked(c, 2, 0, 30) || !SwCopyCbLocked(c, 5, 30, 14)) { s_swNoCb++; for (auto* x : v) if (x) x->Release(); return; }
    for (int i = 0; i < 3; i++) { if (s_swSrv[i]) s_swSrv[i]->Release(); s_swSrv[i] = v[i]; }
    s_swSunF = f; s_swSunN++;
    { static std::atomic<int> lg{0}; if (lg.fetch_add(1) == 0) {
        D3D11_SHADER_RESOURCE_VIEW_DESC d[3] = {}; UINT w[3] = {}, h[3] = {};
        for (int i = 0; i < 3; i++) if (v[i]) { v[i]->GetDesc(&d[i]); ID3D11Resource* r = nullptr; v[i]->GetResource(&r); ID3D11Texture2D* t = nullptr; if (r) { r->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&t); r->Release(); }
            if (t) { D3D11_TEXTURE2D_DESC td; t->GetDesc(&td); w[i] = td.Width; h[i] = td.Height; t->Release(); } }
        Log("pasto w447 v2 (sombra en el mundo): texturas de la pasada del sol: cascadas t3 %ux%u formato %d, estadio t4 %ux%u formato %d, mascara t5 %ux%u formato %d",
            w[0], h[0], (int)d[0].Format, w[1], h[1], (int)d[1].Format, w[2], h[2], (int)d[2].Format); } }
}
// despues de la composicion (619b, b2 todavia enlazado): la camara de ESE cuadro, solo si la pasada del sol de ese cuadro ya se copio
static void SwNoteComp(ID3D11DeviceContext* c) {
    if (!SwOn()) return;
    const int f = PresentNo();
    if (g_bbW) { D3D11_VIEWPORT vp[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nv = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE;
        c->RSGetViewports(&nv, vp); if (nv && (UINT)vp[0].Width * 4 < g_bbW * 3) return; }
    std::lock_guard<std::mutex> lk(s_bsMx);
    if (s_swCompF == f) return;
    if (s_swSunF != f || !s_swCb || s_hyDev != g_dev.dev) { s_swNoComp++; return; }
    if (!SwCopyCbLocked(c, 2, 44, 30)) { s_swNoCb++; return; }
    s_swCompF = f; s_swLastOkF = f; s_swCompN++;
}
// para las hojas y la base del cuadro siguiente: cbuffer + 3 texturas con referencias (false = como antes)
bool GrassSunWorldGet(ID3D11Buffer** cb, ID3D11ShaderResourceView* srv[3]) {
    *cb = nullptr; srv[0] = srv[1] = srv[2] = nullptr;
    if (!SwOn()) return false;
    std::lock_guard<std::mutex> lk(s_bsMx);
    const int age = PresentNo() - s_swLastOkF;
    if (age < 0 || age > 2 || !s_swCb || s_hyDev != g_dev.dev || !s_swSrv[0] || !s_swSrv[1]) { s_swStale++; return false; }
    *cb = s_swCb; s_swCb->AddRef();
    for (int i = 0; i < 3; i++) { srv[i] = s_swSrv[i]; if (srv[i]) srv[i]->AddRef(); }
    return true;
}
// (22/12 tc7k1c) para la composicion 619b (rebote de luz con rayos): solo la pasada del sol de este cuadro (registros 0..43), sin pedir la camara
bool GrassSunPassGet(ID3D11Buffer** cb, ID3D11ShaderResourceView* srv[2]) {
    *cb = nullptr; srv[0] = srv[1] = nullptr;
    std::lock_guard<std::mutex> lk(s_bsMx);
    const int age = PresentNo() - s_swSunF;
    if (age < 0 || age > 1 || !s_swCb || s_hyDev != g_dev.dev || !s_swSrv[1]) return false;
    *cb = s_swCb; s_swCb->AddRef();
    for (int i = 0; i < 2; i++) { srv[i] = s_swSrv[i + 1]; if (srv[i]) srv[i]->AddRef(); }
    return true;
}
// enlaza b10 / t37..t39 en el PS de las hojas guardando lo que habia (GrassStScope: swSet, b10, t37[3])
static void SwBindSave(ID3D11DeviceContext* c, GrassStScope& s) {
    ID3D11Buffer* cb = nullptr; ID3D11ShaderResourceView* v[3] = {};
    if (!GrassSunWorldGet(&cb, v)) return;
    c->PSGetConstantBuffers(10, 1, &s.b10); c->PSGetShaderResources(37, 3, s.t37);
    c->PSSetConstantBuffers(10, 1, &cb); c->PSSetShaderResources(37, 3, v);
    EstadioBindPS(c);   // (24/12 tc7k1c) t66 / t67: la sombra del estadio con rayos (PESSWRoofVis)
    cb->Release(); for (auto* x : v) if (x) x->Release();
    s.swSet = true; s_swBindN++;
}
static void SwRestore(ID3D11DeviceContext* c, GrassStScope& s) {
    if (!s.swSet) return;
    c->PSSetConstantBuffers(10, 1, &s.b10); c->PSSetShaderResources(37, 3, s.t37);
    if (s.b10) s.b10->Release(); for (auto*& x : s.t37) { if (x) x->Release(); x = nullptr; }
    s.b10 = nullptr; s.swSet = false;
}
// (08/11 d, Agustin: "no puedes cargar sin haber cargado un partido antes?") ESTADO PROPIO para el editor: sin partido visto no hay
// estado del pasto del juego (shaders, texturas de la cancha, cbuffers), asi que se arma uno equivalente una sola vez: los shaders del
// pasto del catalogo (los reemplazos del mod, 498b30 / 18afff: las reglas de t7 / t8 / t9 y t120 se aplican igual en BeforeDraw), un
// input layout propio sobre el VS del mod (POSITION0 slot 0, TEXCOORD0 slot 3 half2, igual que la malla propia), texturas de 1x1
// (cancha verde, sin mascara ni desgaste, sin sombra plana, normal plana), cbuffers con valores de cancha (uv de la cancha = raiz /
// 105 x 68 + 0.5, pelota lejos), muestreadores lineales, mezcla por defecto, profundidad segun como limpia el juego (0 o 1) sin
// stencil y sin recorte de caras. Se usa solo si no hay estado capturado; cuando se vio un partido, se usa el real.
static GrassState s_edSt; static std::mutex s_edMx; static bool s_edTried = false; static ID3D11Buffer* s_edPsCb = nullptr; static float s_edP0[20] = {};   // (08/11 j) copia del PS b0 del editor (cb.bin o propio)
static ID3D11ShaderResourceView* Tex1x1(float r, float g, float b, float a) {
    D3D11_TEXTURE2D_DESC d = {}; d.Width = d.Height = 1; d.MipLevels = d.ArraySize = 1; d.Format = DXGI_FORMAT_R32G32B32A32_FLOAT; d.SampleDesc.Count = 1; d.Usage = D3D11_USAGE_IMMUTABLE; d.BindFlags = D3D11_BIND_SHADER_RESOURCE;
    float px[4] = { r, g, b, a }; D3D11_SUBRESOURCE_DATA sd = { px, 16, 16 };
    ID3D11Texture2D* t = nullptr; ID3D11ShaderResourceView* v = nullptr;
    if (SUCCEEDED(g_dev.dev->CreateTexture2D(&d, &sd, &t)) && t) { g_dev.dev->CreateShaderResourceView(t, nullptr, &v); t->Release(); }
    return v;
}
static bool BuildEditorState() {
    std::lock_guard<std::mutex> lk(s_edMx);
    if (s_edSt.valid) return true;
    if (s_edTried) return false;
    s_edTried = true;
    const ShaderEntry* ve = FindShaderByHash(kGrassVS); const ShaderEntry* pe = FindShaderByHash(kGrassPS);
    if (!ve || !ve->repl || !pe || !pe->repl) { Log("pasto en el editor: el catalogo todavia no tiene los shaders del pasto (498b30 / 18afff) con reemplazo: sin estado propio"); s_edTried = false; return false; }
    GrassState g; g.vsE = ve; g.psE = pe;
    ve->repl->QueryInterface(__uuidof(ID3D11VertexShader), (void**)&g.vs); pe->repl->QueryInterface(__uuidof(ID3D11PixelShader), (void**)&g.ps);
    if (ID3DBlob* b = CompileNamedShader(L"498b30bad256e8ed-vs_replace.txt", "vs_5_0")) {
        D3D11_INPUT_ELEMENT_DESC el[2] = { { "POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 0, D3D11_INPUT_PER_VERTEX_DATA, 0 }, { "TEXCOORD", 0, DXGI_FORMAT_R16G16_FLOAT, 3, 0, D3D11_INPUT_PER_VERTEX_DATA, 0 } };
        g_dev.dev->CreateInputLayout(el, 2, b->GetBufferPointer(), b->GetBufferSize(), &g.il); b->Release();
    }
    g.topo = D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST;
    auto cbuf = [](const float* v, UINT bytes) { D3D11_BUFFER_DESC d = {}; d.ByteWidth = bytes; d.Usage = D3D11_USAGE_DEFAULT; d.BindFlags = D3D11_BIND_CONSTANT_BUFFER; D3D11_SUBRESOURCE_DATA sd = { v, 0, 0 }; ID3D11Buffer* nb = nullptr; g_dev.dev->CreateBuffer(&d, &sd, &nb); return nb; };
    float c0[12] = { 0, 0, 0, 0,  1, 1, 0, 0,  0, 0, 1, 1 };                                   // cb0[1].xy * cb0[2].zw = escala de la sombra plana (1)
    float c4[20] = { 0, 0, 0, 0,  1.0f / 105.0f, 1.0f / 68.0f, 0.5f, 0.5f,  0, 0, 1, 1,  999, 0, 999, 0,  999, 0, 999, 0 };   // uv de la cancha, pelota lejos
    float p0[20] = {}; p0[8] = 1920; p0[9] = 1080;                                              // m_renderBuffer.xy (se actualiza al emitir)
    // (08/11 j) cbuffers del pasto del ultimo partido (cb.bin, GrassSaveStadium): los mismos valores que el pasto de cerca del partido;
    // la pelota se manda lejos (no hay pelota en el editor) y m_renderBuffer.xy se actualiza al emitir
    bool cbFile = false;
    { unsigned char all[224] = {}; FILE* f = nullptr;
      if (_wfopen_s(&f, (g_cfg.baseDir + L"textures\\pasto_editor\\cb.bin").c_str(), L"rb") == 0 && f) { cbFile = fread(all, 1, sizeof all, f) == sizeof all; fclose(f); }
      if (cbFile) { float v0[16], v4[20]; memcpy(v0, all, 64); memcpy(v4, all + 64, 80); memcpy(s_edP0, all + 144, 80);
          v4[12] = 999; v4[14] = 999; v4[16] = 999; v4[18] = 999;
          g.vsCb0 = cbuf(v0, 64); g.vsCb4 = cbuf(v4, 80); g.psCb0 = cbuf(s_edP0, 80); } }
    if (!cbFile) { memcpy(s_edP0, p0, sizeof p0); g.vsCb0 = cbuf(c0, sizeof c0); g.vsCb4 = cbuf(c4, sizeof c4); g.psCb0 = cbuf(p0, sizeof p0); }
    s_edPsCb = g.psCb0; if (s_edPsCb) s_edPsCb->AddRef();
    // (08/11 f, Agustin: "podrias hacer que cargue de algun estadio?") texturas reales de la cancha guardadas del ultimo partido visto
    // (GrassSaveStadium: PES21FX\textures\pasto_editor\vs0..vs6.dds, ps.dds); si no hay, las de 1x1
    int fromFile = 0;
    auto load = [&](const wchar_t* name) -> ID3D11ShaderResourceView* {
        std::wstring path = g_cfg.baseDir + L"textures\\pasto_editor\\" + name;
        { std::wstring hd = path.substr(0, path.size() - 4) + L"_hd.dds";   // (08/11 h) version mejorada (no la pisa GrassSaveStadium)
          if (GetFileAttributesW(hd.c_str()) != INVALID_FILE_ATTRIBUTES) path = hd; }
        if (GetFileAttributesW(path.c_str()) == INVALID_FILE_ATTRIBUTES) return nullptr;
        ID3D11ShaderResourceView* v = nullptr;
        if (SUCCEEDED(DirectX::CreateDDSTextureFromFile(g_dev.dev, path.c_str(), nullptr, &v)) && v) { fromFile++; return v; }
        return nullptr;
    };
    const float k1[7][4] = { { 0.22f, 0.40f, 0.10f, 1 }, { 0, 0, 0, 0 }, { 0.5f, 0.5f, 0.5f, 1 }, { 0.5f, 0.5f, 0.5f, 1 }, { 0.22f, 0.40f, 0.10f, 1 }, { 0, 0, 0, 0 }, { 0.5f, 0.5f, 1.0f, 1 } };
    for (int i = 0; i < 7; i++) { wchar_t nm[16]; swprintf(nm, 16, L"vs%d.dds", i);
        g.vsSrv[i] = load(nm); if (!g.vsSrv[i]) g.vsSrv[i] = Tex1x1(k1[i][0], k1[i][1], k1[i][2], k1[i][3]); }
    g.psSrv = load(L"ps.dds"); if (!g.psSrv) g.psSrv = Tex1x1(0.25f, 0.45f, 0.12f, 1);
    Log("pasto en el editor: estado propio con %d de 8 texturas de la cancha del ultimo partido (PES21FX\\textures\\pasto_editor)%s, cbuffers %s", fromFile, fromFile ? "" : "; sin partido guardado: color fijo", cbFile ? "del partido (cb.bin)" : "propios (sin cb.bin: ver un partido)");
    D3D11_SAMPLER_DESC smp = {}; smp.Filter = D3D11_FILTER_MIN_MAG_MIP_LINEAR; smp.AddressU = smp.AddressV = smp.AddressW = D3D11_TEXTURE_ADDRESS_WRAP; smp.MaxLOD = D3D11_FLOAT32_MAX;
    g_dev.dev->CreateSamplerState(&smp, &g.vsSmp[0]); smp.AddressU = smp.AddressV = smp.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP; g_dev.dev->CreateSamplerState(&smp, &g.vsSmp[1]);
    if (g.vsSmp[0]) { g.psSmp = g.vsSmp[0]; g.psSmp->AddRef(); }
    D3D11_DEPTH_STENCIL_DESC dd = {}; dd.DepthEnable = TRUE; dd.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ALL;
    dd.DepthFunc = g_depthClearZero.load() > g_depthClearOne.load() ? D3D11_COMPARISON_GREATER_EQUAL : D3D11_COMPARISON_LESS_EQUAL;   // profundidad invertida si el juego limpia a 0
    { std::lock_guard<std::mutex> lkB(s_bsMx);   // (24/12) en un partido la base ya se dibujo: su misma comparacion (la que usa tambien el pasto del juego)
      if (s_baseDssOk && s_baseDss && s_hyDev == g_dev.dev) { D3D11_DEPTH_STENCIL_DESC bd; s_baseDss->GetDesc(&bd); if (bd.DepthEnable && bd.DepthFunc != D3D11_COMPARISON_ALWAYS) dd.DepthFunc = bd.DepthFunc; } }
    g_dev.dev->CreateDepthStencilState(&dd, &g.dss);
    D3D11_RASTERIZER_DESC rd = {}; rd.FillMode = D3D11_FILL_SOLID; rd.CullMode = D3D11_CULL_NONE; rd.DepthClipEnable = TRUE; g_dev.dev->CreateRasterizerState(&rd, &g.rs);
    const bool ok = g.vs && g.ps && g.il && g.vsCb0 && g.vsCb4 && g.psCb0 && g.vsSrv[0] && g.vsSmp[0] && g.vsSmp[1] && g.dss && g.rs;
    Log("pasto en el editor: estado propio %s (VS %p PS %p layout %p, profundidad %s)", ok ? "listo" : "INCOMPLETO: no se dibuja", (void*)g.vs, (void*)g.ps, (void*)g.il, dd.DepthFunc == D3D11_COMPARISON_GREATER_EQUAL ? "invertida" : "normal");
    if (!ok) { g.Release(); return false; }
    g.valid = true; s_edSt = g; return true;
}
// (24/12, Agustin: "el pasto en gameplay sigue sin verse") x889 PASTO DESDE EL SAQUE. La emision desde la base usa el estado capturado del pasto
// del juego, y el juego solo dibuja su pasto en tomas de cerca: hasta la primera (medido 22:26: 30 s de juego, 0 hojas, "todavia sin
// variante de malla") la camara de juego no tenia pasto 3D. Mientras no haya captura se usa el mismo estado propio del editor (los shaders del
// mod y las texturas de la cancha del ultimo partido, en carpeta textures/pasto_editor). Lejos la hoja toma el color del suelo ya dibujado, asi que
// la cancha de otro estadio no se nota; con la primera captura real se cambia solo y lo propio se suelta. Se arma en un hilo aparte (lee ~70 MB)
static DWORD WINAPI StartStateThread(LPVOID) {
    const double t0 = Now(); const bool ok = BuildEditorState();
    s_startSt.store(ok ? 2 : 3);
    Log("pasto desde el saque (x889): estado propio %s en %.0f ms", ok ? "listo" : "sin armar (se espera a la primera toma de cerca)", (Now() - t0) * 1000.0);
    return 0;
}
void GrassStartKick() {
    if (g_cfg.bypass || !g_dev.dev || g_cfg.live[889][0] < 0.5f || g_cfg.live[58][3] < 0.5f || s_startSt.load(std::memory_order_relaxed) != 0) return;
    { std::lock_guard<std::mutex> lk(s_stMx); if (s_state.valid) return; }
    const ShaderEntry* ve = FindShaderByHash(kGrassVS); const ShaderEntry* pe = FindShaderByHash(kGrassPS);
    if (!ve || !ve->repl || !pe || !pe->repl) return;   // el catalogo todavia se esta preparando: se prueba en el proximo cuadro
    { std::lock_guard<std::mutex> lk(s_bsMx); if (!s_baseDssOk) return; }   // la base de la cancha ya se dibujo (hay partido y se sabe su profundidad)
    int z = 0; if (!s_startSt.compare_exchange_strong(z, 1)) return;
    if (HANDLE h = CreateThread(nullptr, 0, StartStateThread, nullptr, 0, nullptr)) CloseHandle(h); else s_startSt.store(3);
}
static bool StartReady() { return s_startSt.load() == 2 && g_cfg.live[889][0] > 0.5f; }
// ya hay captura real: el estado propio no hace falta mas en el partido (sus texturas ocupan VRAM). Los dibujos en curso tienen sus referencias
static void StartStateDrop() {
    int two = 2; if (!s_startSt.compare_exchange_strong(two, 3)) return;
    std::lock_guard<std::mutex> lk(s_edMx); if (s_edSt.valid) { s_edSt.Release(); s_edSt = GrassState(); }
    Log("pasto desde el saque (x889): ya hay pasto real del partido, se suelta el estado propio");
}
static bool GrassEmit(ID3D11DeviceContext* c, bool bound, const BasePend* pend = nullptr) {
    struct InEmit { bool sv; InEmit() : sv(t_inEmit) { t_inEmit = true; } ~InEmit() { t_inEmit = sv; } } inEmit_;
    const float* p58 = g_cfg.live[58]; const float* p59 = g_cfg.live[59]; const int jg = t_editor ? 0 : JugarOn();   // (01/01) fila 917; el editor siempre con los valores propios
    // (02/01) tarjetas de matas: solo si la base de este cuadro ya sabe que van (y917 publicado en GrassFrameBoundary)
    const bool carta = jg == kPastoJugar && s_cartaOk.load() && fabsf(g_cfg.live[917][1] - 1.0f) < 0.01f;
    EnsureBuffers();
    if (!s_cb) { Why("sin buffers propios"); return false; }
    if (!EnsureGPU()) { Why("sin recursos de GPU para el pasto (ver Errores)"); return false; }
    if (s_lodCount.load() == 0xffffffff && !t_editor && !StartReady()) { Why("todavia sin variante de malla"); return false; }   // (08/11 d) el editor usa la malla propia
    GrassState st;
    if (!bound) {
        bool have; { std::lock_guard<std::mutex> lk(s_stMx); have = s_state.valid; if (have) { st = s_state; st.AddRefAll(); } }
        if (!have && !t_editor && StartReady()) {   // (24/12) x889: partido sin ninguna toma de cerca todavia
            std::lock_guard<std::mutex> lk(s_edMx); if (s_edSt.valid) { st = s_edSt; st.AddRefAll(); have = true;
                static std::atomic<int> nLog{0}; if (nLog.fetch_add(1) == 0) Log("pasto desde el saque (x889): primera emision con el estado propio, sin haber visto todavia el pasto del juego"); }
        }
        if (!have && t_editor && BuildEditorState()) {   // (08/11 d) editor sin partido visto: estado propio
            std::lock_guard<std::mutex> lk(s_edMx); st = s_edSt; st.AddRefAll(); have = true;
            ID3D11RenderTargetView* r0 = nullptr; c->OMGetRenderTargets(1, &r0, nullptr);   // m_renderBuffer.xy = tamano del target del visor
            if (r0) { ID3D11Resource* res = nullptr; r0->GetResource(&res); r0->Release(); ID3D11Texture2D* t = nullptr;
                if (res && SUCCEEDED(res->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&t)) && t) { D3D11_TEXTURE2D_DESC d; t->GetDesc(&d); float p0[20]; memcpy(p0, s_edP0, sizeof p0); p0[8] = (float)d.Width; p0[9] = (float)d.Height; c->UpdateSubresource(s_edPsCb, 0, nullptr, p0, 0, 0); t->Release(); }
                if (res) res->Release(); }
        }
        if (!have) { Why("todavia no se vio el pasto del juego (sin estado para emitir desde la base)"); return false; }
    }
    g_grassDbg.emits++; if (bound) s_emitGame++; else s_emitBase++;
    // (13/11 tanda 2) D10 pelota vieja: edad en Presents de la copia de b4 (pelota) que lee el VS, en cb5[14].y. Desde el pasto del juego es
    // su b4 vivo (0); desde la base, la copia de la ultima captura (s_cpVs4; 999 = nunca). Con 1-2 el VS extrapola la pelota, con mas no la usa
    const int ballAgeI = bound ? 0 : (s_capPres.load() >= 0 ? (std::max)(0, (std::min)(s_frame.load() - s_capPres.load(), 999)) : 999);
    if (!bound) { if (ballAgeI >= 1 && ballAgeI <= 2) s_ballStale1++; else if (ballAgeI > 2) s_ballStaleN++; }
    bool emitted = false;
    float T[4]; Thresholds(T);
    float tall = p59[0] > 0.05f ? p59[0] : 1.3f;
    float wide = p59[1] >= 0.0f ? p59[1] : 1.0f;
    int q = (int)(GV(jg, 61, 0) + 0.5f); q = (std::max)(0, (std::min)(q, 4));
    // (27/10 q) Calidad 4 = Ultra (pedido de Agustin: "cargar todas las parcelas como antes y el pasto al maximo"): cobertura 2.4x, hoja
    // minima de 1 px, todas las capas de muy cerca, hojas 3D hasta el fondo de la cancha (sin el limite del cesped lejano) y sin densidad adaptativa
    const bool ultra = q == 4;
    // (25/10 c) densidad constante en pantalla: cada parcela lleva las tarjetas que hacen falta para cubrir su tamano en
    // pantalla (tarjetas = C(p) * (celda * p)^2 / ancho_px, con p = pixeles por metro; C sube suave hacia la camara), con
    // la malla propia de manojos curvos (orden de Halton: las primeras N tarjetas estan bien repartidas) en 6 subniveles
    // (9248 >> b tarjetas) y un tope exacto por parcela que el VS aplica por SV_VertexID. Calidad (x61): cuanto cubre y el
    // ancho minimo de la hoja en pixeles (hojas de menos de ~1.4 px titilan). Densidad (x58) multiplica C.
    static const float cMul[5] = { 0.6f, 1.0f, 1.4f, 1.8f, 2.4f }, minPxQ[5] = { 1.8f, 1.5f, 1.3f, 1.2f, 1.4f };   // (1/11) Ultra 1.0 -> 1.4: las hojas de 1 px titilaban de lejos (Agustin)
    float dens = GV(jg, 58, 0) > 0.05f ? std::clamp(GV(jg, 58, 0), 0.3f, 2.0f) : 1.0f;
    dens *= s_adapt.load();   // (27/10 o) densidad adaptativa por FPS (fila 333, GrassPresent); (08/11 y) tambien en Ultra
    // (27/10 9c) x325: ancho minimo en px a mano (0 = el de la calidad). Con la camara quieta el TAA del juego promedia las hojas de
    // ~1.2 px con el suelo y el pasto se vuelve liso; moviendo, la historia se descarta y vuelven nitidas: hojas de 2 px no se pierden
    const float cBase = 0.30f * cMul[q] * dens, minPx = g_cfg.live[325][0] > 0.5f ? std::clamp(g_cfg.live[325][0], 1.f, 4.f) : minPxQ[q];
    Level L[3] = { { 0.5f, kSlotCap, 0, 1.0f }, { 1.0f, kSlotCap, 0, 1.0f }, { 2.0f, kSlotCap, 0, 1.0f } };   // (2/11 paso 10) ancho uniforme en los 3 niveles (el VS ya no escala por nivel)
    // (25/10) con el cesped lejano de la base prendido (y61) el nivel 3D lejano se apaga por debajo de T3 px/m y la base lo sigue
    // (25/10 c) el fundido entre niveles es por CANTIDAD de tarjetas en el compute (nivel saliente lim*k, entrante lim*(1-k), mismo
    // margen 0.88 / 1.12 que el pasto del juego), no por altura en el VS: antes en la banda se dibujaban los dos niveles enteros y
    // todas las hojas quedaban a media altura a una distancia fija de la camara
    // (26/10 d) margen del fundido entre niveles 0.12 -> 0.25 en T1 / T2 (la pendiente de tarjetas por cuadro al mover la camara baja a la
    // mitad); el empalme con el pasto del juego en T0 sigue en 0.12 (el VS del juego corta con 0.88 / 1.12 fijos)
    const bool farBase = g_cfg.live[61][1] > 0.001f && !ultra;   // (27/10 q) Ultra: hojas 3D en toda la cancha
    const float loFar = farBase ? T[3] : 0.0f; const float fadeM = 0.25f, fadeT0 = 0.12f;
    // malla propia (manojos curvos: nivel 0 de 2 tramos, niveles 1 / 2 de 1 tramo)
    float curv = g_cfg.live[123][0] > 0.5f ? std::clamp(g_cfg.live[123][2], 0.0f, 1.5f) : 0.6f;
    ID3D11Buffer* mPos[3] = {}; ID3D11Buffer* mUv[3] = {}; ID3D11Buffer* mIb[3] = {}; UINT mCards = 0, mIpc[3] = { 12, 6, 6 }, mVpc[3] = { 6, 4, 4 };
    {
        std::lock_guard<std::mutex> lk(s_denseMx);
        static float triedCurv = -2.0f;   // si la malla no se pudo crear, no se reintenta en cada cuadro (log y CPU)
        if ((s_denseBuilt.load() && fabsf(curv - s_denseCurv) > 0.01f) || (!s_denseBuilt.load() && fabsf(curv - triedCurv) > 0.01f)) { triedCurv = curv; BuildDense(curv); }
        if (s_denseBuilt.load()) for (int i = 0; i < 3; i++) { DenseLevel& D = s_denseExt[i]; mPos[i] = D.pos; mUv[i] = D.uv; mIb[i] = D.ib; mCards = D.cards; mIpc[i] = D.idxPerCard; mVpc[i] = D.vertsPerCard; mPos[i]->AddRef(); mUv[i]->AddRef(); mIb[i]->AddRef(); }
    }
    if (!mPos[0] || !mPos[1] || !mPos[2]) { Why("sin malla propia de manojos (ver Errores)"); if (!bound) st.Release(); return false; }
    g_grassDbg.lod = mCards * mIpc[0];
    // (26/10 d) nivel 0 mas fino: hoja de 3 mm de ensanche (la malla ya trae 1.2 cm de ancho propio; antes 1.2 + 1.2 cm sin
    // afinar = cintas), alto 1.0 cerca de la camara (x59 queda para lo lejano) y un piso de capas de hojas por pixel de
    // suelo (D) que crece de 150 a 400 px/m: el tope por banda (K = 6) dejaba 3-15x menos hojas por m2 que el pasto del juego
    // (26/10 e) reporte de 4ae2c94: en las camaras de juego (110-300 px/m) las hojas de 3 mm quedaban por debajo del pixel (alfombra
    // borrosa, "feo") y el nivel 0 costaba 33 FPS con la camara baja (7 capas de hojas por pixel de pantalla). Ahora el nivel 0 tiene
    // dos extremos por px/m: camaras de juego (hoja de 12 mm de ensanche, alto x59, tope de 4 capas sobre la banda) y camara al ras
    // (>= 700 px/m: 4 mm, alto 1.0, piso de 6 capas por pixel de suelo); entre 300 y 700 px/m se funde (VS cb5[12], CS gPad[2])
    // (26/10 f) y294 / z294: rampa de las hojas finas de cerca regulable (antes fija 300 / 700 px/m: el cambio a las hojas finas, altas y
    // tupidas de cerca recien se veia con la camara casi pegada al suelo); por defecto 200 / 450
    const float pR0 = g_cfg.live[294][1] >= 50.0f ? (std::min)(g_cfg.live[294][1], 3000.0f) : 300.0f;
    const float pR1 = g_cfg.live[294][2] >= pR0 + 20.0f ? (std::min)(g_cfg.live[294][2], 6000.0f) : (std::max)(pR0 * 2.3f, pR0 + 100.0f);
    // (11/11 n, Agustin: "las hojas finas con un limite de distancia para que se vean en los primeros planos") w425 solo en el ancho de
    // cerca (rampa y294 / z294 del nivel 0; el compute pone mas tarjetas solo ahi) y en las hojas 3D: de lejos el ancho y el costo de antes
    const float wGame = 0.012f * wide, wClose = 0.004f * wide * NatWidth(), pRamp0 = pR0, pRamp1 = pR1;
    // (27/10 m) tanda 10, w328: capas de hojas por pixel de suelo en el primer plano (0 = 6). Es el costo del plano cercano (25-30 FPS con la
    // camara al ras): 4 recorta un tercio de las hojas de muy cerca sin tocar las camaras de juego
    const float dNear = (g_cfg.live[328][3] >= 1.0f) ? std::clamp(g_cfg.live[328][3], 2.0f, 10.0f) : (ultra ? 10.0f : 6.0f);   // (27/10 q) Ultra: todas las capas; (2/11 paso 10) w328 a mano manda tambien en Ultra
    // (11/11 l, Agustin: "le faltan hojas de cerca") la adaptativa ya no ralea el nivel 0 (hojas de cerca) ni las hojas 3D: recorta los
    // niveles 1 y 2 (media distancia y lejos, donde se nota menos). densN = la densidad sin la adaptativa
    const float densN = GV(jg, 58, 0) > 0.05f ? std::clamp(GV(jg, 58, 0), 0.3f, 2.0f) : 1.0f;
    const float wEff0 = wGame, tallNear = 1.0f, Dfloor = dNear * cMul[q] * densN;
    // (11/11) hojas 3D de primerisimo plano: solo pasto natural (x407 0) con el atlas nuevo (z412 0) y el pasto v3 (x104)
    const bool bladeNat = g_cfg.live[104][0] > 0.5f && g_cfg.live[407][0] < 0.5f && GrassLive(412, 2) < 0.5f;
    const bool bladeOn = bladeNat && GrassLive(410, 2) > 0.5f && s_bladeIb && s_bladePos && s_bladeUv;
    const float bladeThrU = g_cfg.live[410][3] >= 100.0f ? std::clamp(g_cfg.live[410][3], 100.0f, 6000.0f) : 1200.0f, bladeThr = jg == kPastoMax ? kMaxThr : bladeThrU;   // (11/11 n) desde 100 px/m (antes 200)
    const float bladeAmt = BladeAmtEff();   // (11/11 m) tope 2 -> 3 (Agustin: "de cerca una mayor cantidad de hojas 3d"); (11/11 n) / ancho (w425)
    s_bladeLast.store(bladeOn); s_bladeThrLast = bladeThr;
    if (!bladeOn) s_bladeScale.store(1.0f);
    const float bladePerCell = (std::min)(4096.0f * bladeAmt, (float)kBladeCellMax);   // (11/11 n) la celda mas cercana; (12/11) el tope total lo reparte el compute en el mismo cuadro (sin s_bladeScale)
    // (12/11) x432 = hojas angostas de primerisimo plano: desde x432 veces el umbral de las hojas 3D (0 = sin escalon); y432 su ancho
    // (parte del de la hoja comun), z432 cuantas por cada hoja comun
    const float narrowK = GrassLive(432, 0);
    const float narrowThr = (bladeOn && narrowK >= 0.5f) ? bladeThrU * std::clamp(narrowK, 1.0f, 6.0f) : 0.0f;
    const float narrowMul = GrassLive(432, 2) > 0.05f ? std::clamp(GrassLive(432, 2), 0.5f, 3.0f) : 1.6f;
    const float halfL = 52.5f + 3.0f, halfW = 34.0f + 3.0f, halfH = 0.5f * (float)(s_passH.load() ? s_passH.load() : (g_bbH ? g_bbH : 1080));
    ID3D11DeviceContext1* c1 = nullptr; c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1);
    // estado del contexto que se toca (se devuelve al final)
    GrassState prev; ShaderBind oldSh = {};
    if (!bound) {
        ReadState(c, prev);
        ShaderBind b; b.vs = st.vsE; b.vsObj = st.vs; b.ps = st.psE; b.psObj = st.ps; oldSh = BindShadersRaw(c, b);
        WriteState(c, st);
        if (t_editor) {   // (08/11 c) editor: el stencil del pasto del juego marca la cancha; en el visor no existe -> solo profundidad
            D3D11_DEPTH_STENCIL_DESC d = DssDesc(st.dss); d.StencilEnable = FALSE;   // (08/11) cache por descripcion: no se suelta nunca
            if (ID3D11DepthStencilState* edDss = CachedDSS(d)) c->OMSetDepthStencilState(edDss, 0);
        }
    }
    ID3D11Buffer* oldCb5 = nullptr; UINT oldF5 = 0, oldN5 = 0;
    if (c1) c1->VSGetConstantBuffers1(5, 1, &oldCb5, &oldF5, &oldN5); else c->VSGetConstantBuffers(5, 1, &oldCb5);
    ID3D11ShaderResourceView* oldT = nullptr; c->VSGetShaderResources(121, 1, &oldT);
    // --- compute: lista de parcelas con la camara de este cuadro (cb2 del VS tal como esta enlazado) ---
    ID3D11Buffer* cb2 = nullptr; UINT f2 = 0, n2 = 0;
    if (c1) c1->VSGetConstantBuffers1(2, 1, &cb2, &f2, &n2); else c->VSGetConstantBuffers(2, 1, &cb2);
    bool ok = cb2 != nullptr;
    if (!ok) Why("sin cb2 (escena) en el VS");
    if (ok) {
        ID3D11ComputeShader* oldCS = nullptr; c->CSGetShader(&oldCS, nullptr, nullptr);
        ID3D11Buffer* oldCB[3] = {}; c->CSGetConstantBuffers(0, 3, oldCB);
        ID3D11UnorderedAccessView* oldUAV[4] = {}; c->CSGetUnorderedAccessViews(0, 4, oldUAV);
        c->CSSetShader(s_cs, nullptr, 0);
        {   // (25/10 b) la escena se copia a un buffer propio (desde la ventana del juego) y el CS la lee sin offset
            D3D11_BUFFER_DESC bd = {}; cb2->GetDesc(&bd);
            UINT off = (c1 && n2) ? f2 * 16 : 0, bytes = 336;
            if (off + bytes > bd.ByteWidth) bytes = off < bd.ByteWidth ? bd.ByteWidth - off : 0;
            s_cb2Off = off; s_cb2N = n2; s_cb2Bytes = bd.ByteWidth;
            if (bytes) { D3D11_BOX bx = { off, 0, 0, off + bytes, 1, 1 }; c->CopySubresourceRegion(s_sceneCb, 0, 0, 0, 0, cb2, 0, &bx); }
            c->CSSetConstantBuffers(2, 1, &s_sceneCb);
        }
        c->CSSetConstantBuffers(0, 1, &s_cullCb);
        UINT zeros[64] = {}; c->UpdateSubresource(s_count, 0, nullptr, zeros, 0, 0);
        ID3D11UnorderedAccessView* uavs[4] = { s_instGUAV, s_countUAV, s_argsUAV, s_claimUAV }; UINT ini[4] = { (UINT)-1, (UINT)-1, (UINT)-1, (UINT)-1 };
        c->CSSetUnorderedAccessViews(0, 4, uavs, ini);
        // gP0 (nivel, celda, pLo, pHi) gP1 (mitad alto, tope por ranura, primera ranura del nivel, celdas a lo largo)
        // gP2 (celdas a lo ancho, margen, semi largo, semi ancho) gP3 (ancho de la hoja m, ancho minimo px, C base, indices por tarjeta)
        // gP4 (tarjetas de la malla, subniveles, alto de la hoja, tope de capas) gPad[0] (piso de capas D, p0, p1 de la rampa, alto cerca / alto)
        // gPad[1] (margen del fundido en pHi, indices por tarjeta de los niveles 0 / 1 / 2)
        float cull[64];
        for (int k = 0; k < 64; k++) cull[k] = 0.f;
        cull[4] = halfH; cull[5] = (float)kSlotCap; cull[9] = fadeM; cull[10] = halfL; cull[11] = halfW;
        cull[13] = minPx; cull[14] = cBase; cull[15] = (float)mIpc[0]; cull[16] = (float)mCards; cull[17] = (float)kBins;
        // gP4.z alto de la hoja (m), gP4.w tope de capas de hojas por pixel: con la camara baja la celda se ve como una banda angosta y la
        // cuenta de frente ((celda * p)^2) sobraba 14-46x; el tope sigue a Calidad / Densidad
        cull[18] = 0.058f * tall; cull[19] = 4.0f * cMul[q] * dens;   // (26/10 e) tope de capas 6 -> 4 (camara baja: menos solapamiento)
        cull[21] = pRamp0; cull[22] = pRamp1; cull[23] = tallNear * NatCutK() / tall;   // (11/11 m) natural: alto cercano real (w296); antes se contaba como de 6 cm y salia la mitad de tarjetas
        // (23/12 noche, Agustin: "el pasto medio cercano desde cierta distancia se ve aplastado como si la pelota hubiera pasado por encima") x885
        // CONTAR CON EL ALTO REAL. Desde el 12/11 (w432 = 1) el VS dibuja la hoja del natural con el mismo alto a toda distancia (w296 y el tipo
        // y104: 46 mm con lo suyo), pero aca se seguia contando con x59 (137 mm): el compute ponia un tercio de las tarjetas a media distancia
        // (3 capas en vez de 9) y el pasto quedaba ralo y bajo justo detras de la zona tupida de cerca. 0 = como antes
        const bool natN = g_cfg.live[104][0] > 0.5f && g_cfg.live[407][0] < 0.5f;
        if (natN && GV(jg, 885, 0) > 0.5f) {
            const int ty = (int)(g_cfg.live[104][1] + 0.5f);
            const float real = NatCutK() * (ty == 2 ? 1.45f : (ty == 0 ? 0.9f : 1.0f)), eq = std::clamp(GrassLive(432, 3), 0.0f, 1.0f);
            const float farT = tall + (real - tall) * eq;
            cull[18] = 0.058f * farT; cull[23] = (jg == kPastoLod ? NatCutK() : real) / farT;   // (01/01) en la repeticion la cuenta de cerca queda como con x885 = 0
            cull[50] = GV(jg, 887, 0) >= 0.5f ? std::clamp(GV(jg, 887, 0), 0.5f, 30.0f) * (t_editor || GV(jg, 889, 2) < 0.5f ? 1.0f : s_farK.load()) : 0.0f;   // capas lejos / a media distancia (el tope solo vale contando con el alto real)
            cull[51] = GV(jg, 887, 1) >= 0.5f ? std::clamp(GV(jg, 887, 1), 0.5f, 30.0f) : 0.0f;
        }
        // (24/12) gPad[8].z borde real de las hojas 3D (px/m): las tarjetas se cuentan bajas (relleno y403) solo donde el VS las baja (fila 648).
        // gPad[8].w (w887) capas de cerca (0 = sin tope: el pasto de cerca queda igual de tupido)
        if (!t_editor) { cull[54] = BladeEdgePx(); if (cull[50] > 0.0f || cull[51] > 0.0f) cull[55] = GV(jg, 887, 3) >= 0.5f ? std::clamp(GV(jg, 887, 3), 3.0f, 30.0f) : 0.0f; }
        if (natN && !t_editor && GrassLive(432, 3) > 0.5f && g_cfg.live[885][1] > 0.01f) {   // y885 / z885: alto minimo en pantalla (misma cuenta que el VS)
            cull[48] = std::clamp(g_cfg.live[885][1], 0.0f, 8.0f); cull[49] = std::clamp(g_cfg.live[885][2], 1.0f, 3.0f);
        }
        if (!t_editor && bladeOn && FillNear() && g_cfg.live[178][0] < 0.5f) {   // z887: tarjetas debajo de las hojas 3D en lo que le tocaba al pasto del juego
            // (24/12) solo donde las hojas 3D estan de verdad: en la franja sin hojas van las tarjetas enteras (antes z887 raleaba desde x294)
            const float eP = BladeEdgePx();
            cull[52] = eP >= 1.0e8f ? 0.0f : (std::max)(T0Game(), eP * 1.1f); cull[53] = g_cfg.live[887][2] > 0.01f ? std::clamp(g_cfg.live[887][2], 0.1f, 1.0f) : 1.0f;
        }
        // (24/12, Agustin: "evita esos errores") gPad[9], con w885 >= 1: x entrada gradual de las hojas 3D (3 franjas = de 0 a todas en ~1.7 veces la
        // distancia, sin borde) | y descarte ajustado de las celdas que no se ven, con el alto maximo de una hoja (corte x tipo x zonas y matas x
        // la mayor entre crecer en gameplay z885 y las hojas sueltas y439). Lo que se ahorra afuera de la pantalla paga la franja nueva
        const bool newFill = !t_editor && g_cfg.live[885][3] > 0.5f;
        if (newFill) {
            const int ty = (int)(g_cfg.live[104][1] + 0.5f);
            const float hN = NatCutK() * (ty == 2 ? 1.45f : (ty == 0 ? 0.9f : 1.0f));
            const float hB = natN ? (GrassLive(432, 3) > 0.99f ? hN : (std::max)(hN, tall)) : (std::max)(tall, 1.5f) * 1.5f;
            cull[56] = 3.0f;
            cull[57] = std::clamp(0.058f * hB * 1.7f * (std::max)(std::clamp(g_cfg.live[885][2], 1.0f, 3.0f), std::clamp(g_cfg.live[439][1], 1.0f, 3.0f)), 0.10f, 0.80f);
        }
        // (24/12) gPad[9].z (y889): ancho minimo de la hoja en la camara de juego (px), por debajo de 70 px/m; vuelve al de siempre a 140 (igual en el VS)
        if (!t_editor && GV(jg, 889, 1) > 0.5f) cull[58] = std::clamp(GV(jg, 889, 1), 1.0f, 4.0f);
        cull[25] = (float)mIpc[0]; cull[26] = (float)mIpc[1]; cull[27] = (float)mIpc[2];
        cull[28] = wGame; cull[29] = wClose; cull[30] = pRamp0; cull[31] = pRamp1;   // gPad[2]: rampa del ancho del nivel 0 (como el VS)
        // (2/11 paso 10) gPad[3]: z333 tope de capas en las camaras de juego (x el de la Calidad; 0.6 natural), w333 alto minimo de la hoja en
        // pantalla (px; por debajo no se dibuja, rampa hasta 2.5x). El CS trae los mismos defectos si llegan ceros (DLL vieja)
        cull[32] = GV(jg, 333, 2) > 0.05f ? std::clamp(GV(jg, 333, 2), 0.3f, 1.0f) : 0.6f;
        cull[33] = g_cfg.live[333][3] > 0.05f ? std::clamp(g_cfg.live[333][3], 0.5f, 6.0f) : 1.2f;
        cull[34] = cull[33] * 2.5f;
        // (08/11) gPad[3].w: z58 alcance del pasto del mod en metros (Agustin: el pasto de cerca del mod sin el de toda la cancha, que
        // cuesta). 100 o mas (el ini trae 120) o 0 = toda la cancha, como antes
        { const float zr = g_cfg.live[58][2]; cull[35] = (zr > 1.0f && zr < 100.0f) ? std::clamp(zr, 5.0f, 100.0f) : 0.0f; }
        // (01/01) fila 917: alcance por metros (jugando) y por tamano en pantalla; relleno debajo de las hojas 3D; todo al maximo
        if (jg == kPastoJugar) cull[35] = cull[35] > 1.0f ? (std::min)(cull[35], kPintaDist) : kPintaDist;
        if (jg == kPastoJugar || jg == kPastoLod) cull[59] = PintaPx();
        if (carta) { cull[5] = (float)kCartaCap; cull[16] = 16.0f; cull[25] = 12.0f; cull[57] = 0.16f; cull[59] = g_cfg.live[917][3]; }   // (02/01) ranura 0: trozos de 16 matas x 12 indices
        cull[60] = jg == kPastoMax ? 1.0f : 0.0f; cull[61] = jg == kPastoLod ? kLodRelleno : 0.0f; cull[62] = jg == kPastoJugar ? kPintaDist : 0.0f;
        if (t_editor) { const float er = g_cfg.live[393][1]; cull[35] = er >= 1.0f ? std::clamp(er, 3.0f, 60.0f) : 8.0f; }   // (08/11 c) editor: solo alrededor del jugador
        // (08/11 i, Agustin: "el pasto no carga en el modo editar") con la camara libre (zoom x0.26, campo de vision 0.024 rad) cada celda
        // pasa de 1000 px/m (T0, donde empieza el pasto del juego) y el nivel 0 no emitia nada: en el editor no hay pasto del juego, asi
        // que el nivel 0 va sin tope; y el alcance se mide desde el jugador (origen), no desde la camara, que con zoom queda a 15-40 m
        if (t_editor) cull[36] = 1.0f;
        // (21/11) gPad[4].z = 1: corte en z (gPad[4].w): celdas por debajo de ese z no se emiten (laboratorio: el borde del foso del banco)
        if (t_editor) { const float zc = g_grassEdCutZ.load(std::memory_order_relaxed); if (zc < 1.0e8f) { cull[38] = 1.0f; cull[39] = zc; } }
        // (11/11 m) gPad[4].y: relleno del atlas bajo las hojas 3D (y403); gPad[5] (hojas 3D) ya en los niveles 0..2: el nivel 0 cuenta sus
        // tarjetas con el alto del relleno donde hay hojas 3D (antes gPad[5] se llenaba despues y en los niveles 0..2 valia 0)
        cull[37] = bladeOn ? NatFill() : 0.0f;
        cull[40] = bladeOn ? bladeThr : 0.0f; cull[41] = bladePerCell; cull[42] = 200000.0f * bladeAmt * s_bladeAd.load(); cull[43] = (float)kBladeIpb;   // (03/12) x adaptativa v3
        cull[44] = narrowThr; cull[45] = narrowMul; cull[46] = (float)kBladeIpbN;
        cull[47] = bladeOn ? std::clamp(g_cfg.live[441][3], 0.0f, 30.0f) : 0.0f;   // (02/12 e) w441: metros de hojas 3D sueltas mas alla del umbral w410 (gPad[6].w)
        // (26/10 d) reclamo del cuadro: la primera emision que la GPU ejecuta despues del Present se queda con el cuadro (Count[18] = 1);
        // las demas pasan por las celdas sin anotar nada y dibujan 0 instancias
        GpuTimer* tm = ((p58[3] > 0.5f || g_cfg.live[889][2] > 0.5f || s_adaptTm.load(std::memory_order_relaxed)) && TimersReady()) ? TimerClaim(s_frame.load()) : nullptr;   // (1/11) medidor de GPU (con el registro prendido; (13/11) o con la adaptativa)
        if (tm) { c->Begin(tm->dis); c->End(tm->ts[0]); }
        cull[0] = 4.0f; c->UpdateSubresource(s_cullCb, 0, nullptr, cull, 0, 0); c->Dispatch(1, 1, 1);
        const int lvOff = g_grassLevelOff.load(std::memory_order_relaxed);   // (13/11) prueba automatica: costo de cada nivel
        if (carta) {
            const UINT gw = kCartaNx, gh = kCartaNz;   // celdas de 2 m
            cull[0] = 7.0f; cull[1] = 2.0f; cull[7] = (float)gw; cull[8] = (float)gh;
            c->UpdateSubresource(s_cullCb, 0, nullptr, cull, 0, 0); c->Dispatch((gw + 7) / 8, (gh + 7) / 8, 1);
        } else
        for (int i = 0; i < 3; i++) {
            if (lvOff & (1 << i)) continue;   // sin su pasada, el nivel queda con 0 hojas (el contador se limpia arriba)
            UINT gw = (UINT)ceilf(2.0f * halfL / L[i].cell), gh = (UINT)ceilf(2.0f * halfW / L[i].cell);
            cull[0] = (float)i; cull[1] = L[i].cell; cull[2] = i == 2 ? loFar : T[i + 1]; cull[3] = T[i];
            if (t_editor && i == 0) cull[3] = 0.0f;   // (08/11 i) editor: nivel 0 sin tope (ver arriba)   // nivel 2: sin limite inferior (toda la cancha) salvo con cesped lejano en la base
            cull[6] = (float)(i * kBins); cull[7] = (float)gw; cull[8] = (float)gh;
            cull[12] = wEff0;   // ancho de la hoja en metros; (2/11 paso 10) el mismo en los 3 niveles (antes x1.6 x2 y x2 x4 por la celda: cintas a media distancia)
            cull[15] = (float)mIpc[i];
            cull[20] = i == 0 ? Dfloor : 0.0f; cull[24] = i == 0 ? fadeT0 : fadeM;
            cull[14] = i == 0 ? cBase : 0.30f * cMul[q] * densN; cull[19] = 4.0f * cMul[q] * (i == 0 ? dens : densN);   // (13/11) adaptativa v2: solo el nivel 0 (cerca, el caro); medio y lejos siempre al 100 % (antes al reves)
            c->UpdateSubresource(s_cullCb, 0, nullptr, cull, 0, 0);
            c->Dispatch((gw + 7) / 8, (gh + 7) / 8, 1);
        }
        // (11/11, Agustin: "solo de cerca siiiii", "para primerisimos primer plano nada mas") HOJAS 3D (z410, solo el natural): celdas de 0.5 m
        // que miden >= w410 px/m (1200 si 0); z408 cantidad (hojas por celda hasta 4096 x z408 y un tope total de 200000 x z408 x adaptativa, minimo 0.6)
        /* (11/11 m) cull[40..43] se llenan arriba, antes de los niveles 0..2 */ cull[40] = bladeThr; cull[41] = bladePerCell; cull[42] = 200000.0f * bladeAmt * s_bladeAd.load();   /* (11/11 l) sin adaptativa; (03/12) con la v3 */   // (11/11 g) 60000 -> 200000: en la captura 13.54 habia 219 hojas por celda de 0.5 m (se veia el suelo negro entre las hojas); la adaptativa no baja de 0.6 (solo primerisimos planos) cull[43] = (float)kBladeIpb;
        if (jg == kPastoMax) cull[42] = s_maxTope.load(); else
        if (newFill) cull[42] *= 0.75f;   // (24/12) sin las hojas de afuera de la pantalla, con 3/4 del tope llegan igual de lejos y cuestan menos
        if (bladeOn && !carta && !(lvOff & 8)) {
            UINT gw = (UINT)ceilf(2.0f * halfL / 0.5f), gh = (UINT)ceilf(2.0f * halfW / 0.5f);
            cull[0] = 5.0f; cull[1] = 0.5f; cull[7] = (float)gw; cull[8] = (float)gh;
            c->UpdateSubresource(s_cullCb, 0, nullptr, cull, 0, 0); c->Dispatch((gw + 7) / 8, (gh + 7) / 8, 1);   // suma de lo pedido
            cull[0] = 6.0f; c->UpdateSubresource(s_cullCb, 0, nullptr, cull, 0, 0); c->Dispatch((gw + 7) / 8, (gh + 7) / 8, 1);   // (12/11) anota, escalado al tope
        }
        cull[0] = 3.0f; c->UpdateSubresource(s_cullCb, 0, nullptr, cull, 0, 0); c->Dispatch(1, 1, 1);
        if (tm) c->End(tm->ts[1]);
        ID3D11UnorderedAccessView* nul[4] = {}; c->CSSetUnorderedAccessViews(0, 4, nul, nullptr);
        c->CSSetShader(oldCS, nullptr, 0); c->CSSetConstantBuffers(0, 3, oldCB); c->CSSetUnorderedAccessViews(0, 4, oldUAV, nullptr);
        if (oldCS) oldCS->Release(); for (auto* b : oldCB) if (b) b->Release(); for (auto* u : oldUAV) if (u) u->Release();
        cb2->Release();
        // --- malla propia en la entrada (posicion en el slot 0, uv en el slot 3, indices de 32 bits), una por nivel ---
        ID3D11Buffer* svVb[4] = {}; UINT svSt[4] = {}, svOf[4] = {}; c->IAGetVertexBuffers(0, 4, svVb, svSt, svOf);
        ID3D11Buffer* svIb = nullptr; DXGI_FORMAT svFmt = DXGI_FORMAT_UNKNOWN; UINT svIo = 0; c->IAGetIndexBuffer(&svIb, &svFmt, &svIo);
        int boundMesh = -1;
        // --- dibujos: uno por ranura (nivel x subnivel), indirectos (pasan por nuestro gancho: reglas y t120) ---
        c->VSSetShaderResources(121, 1, &s_instGSRV);
        // (26/10 f) estados propios de las hojas (ver BladeDSS / BladeBlend): sombra del sol como el suelo, luz horneada y color del suelo lejos
        ID3D11DepthStencilState* svDss = nullptr; UINT svSref = 0; c->OMGetDepthStencilState(&svDss, &svSref);
        ID3D11BlendState* svBs = nullptr; float svBf[4] = {}; UINT svBm = 0xffffffff; c->OMGetBlendState(&svBs, svBf, &svBm);
        bool stRoute = false, farBl = false; int bmSet = 0;
        if (g_cfg.live[290][0] > 0.5f && !t_editor) {
            ID3D11DepthStencilState* bD = nullptr; UINT bR = 0; bool have = false;
            if (!bound) { bD = pend ? pend->dss : prev.dss; bR = pend ? pend->sref : prev.sref; if (bD) bD->AddRef(); have = true; }   // el estado de la base (guardado si la emision es diferida)
            else { std::lock_guard<std::mutex> lk(s_bsMx); if (s_baseDssOk && s_hyDev == g_dev.dev) { bD = s_baseDss; bR = s_baseSref; if (bD) bD->AddRef(); have = true; } }
            if (have && StencilDiffers(svDss, svSref, bD, bR)) if (ID3D11DepthStencilState* h = BladeDSS(svDss, bD)) { c->OMSetDepthStencilState(h, bR); h->Release(); stRoute = true; }
            if (bD) bD->Release();
        }
        ID3D11ShaderResourceView* snap = nullptr; ID3D11ShaderResourceView* oldT10 = nullptr; bool t10Set = false;
        ID3D11ShaderResourceView* r4 = nullptr; ID3D11ShaderResourceView* oldT44 = nullptr; bool t44Set = false;   // (11/11 j) luz del estadio (y290 = 0)
        ID3D11ShaderResourceView* svv = nullptr; ID3D11ShaderResourceView* oldT48 = nullptr; bool t48Set = false;   // (12/11 23:45) w447: sombra del sol del cuadro anterior (t48)
        GrassStScope swS;   // (09/12 wn91iz) w447 v2: solo sus campos sw*
        { int bm = 0; const bool baseUnder = !t_editor && (!bound || RecHas(c, &GRec::base));   // (08/11 c) editor: sin RT4 ni copia del suelo (no hay cancha)   // sin la base dibujada antes no hay suelo con que mezclar ni luz en RT4
          if (g_cfg.live[290][1] > 0.5f && baseUnder) bm |= 1;
          if ((g_cfg.live[291][0] > 0.5f || carta) && baseUnder && (snap = SnapshotRT(c, 0)) != nullptr) bm |= 2;   // (26/10 g) sin la copia del suelo no hay mezcla
          if ((r4 = BaseRT4ForBlades(c, baseUnder)) != nullptr) { c->PSGetShaderResources(44, 1, &oldT44); c->PSSetShaderResources(44, 1, &r4); t44Set = true; s_r4Binds++; }
          if ((svv = SunVisForBlades()) != nullptr) { c->PSGetShaderResources(48, 1, &oldT48); c->PSSetShaderResources(48, 1, &svv); t48Set = true; s_svBinds++; }   // (12/11 23:45) w447
          SwBindSave(c, swS);   // (09/12 wn91iz) w447 v2: sombra del sol en el mundo (b10, t37..t39)
          if (carta && baseUnder) bm |= 4;
          if (bm) if (ID3D11BlendState* nb = BladeBlend(svBs, bm)) { c->OMSetBlendState(nb, svBf, svBm); nb->Release(); farBl = (bm & 2) != 0; bmSet = bm; }
          if (farBl) { c->PSGetShaderResources(10, 1, &oldT10); c->PSSetShaderResources(10, 1, &snap); t10Set = true; RecClaim(c, &GRec::snap0); } }   // (15/12 tc7k1c) snap0: el pasto del juego de esta grabacion usa la misma copia del suelo
        if (stRoute) s_emitSt++; if (bmSet & 1) s_emitRt4++; if (bmSet & 2) s_emitSnap++; if (!stRoute && !bmSet) s_emitBare++;
        { static std::atomic<int> nLog[3]; const int route = bound ? 0 : (pend ? 2 : 1);   // (27/10 l) dos lineas por camino (antes las 3 se iban en el primero)
          if (nLog[route].fetch_add(1) < 2) {
            char b[400] = "-"; if (stRoute) { ID3D11DepthStencilState* d = nullptr; UINT r = 0; c->OMGetDepthStencilState(&d, &r); DescDSS(b, sizeof(b), d, r); if (d) d->Release(); }
            Log("pasto tanda 6: hojas del mod (%s): stencil de la base %s, mezcla %d (1 = sin RT4, 2 = color con el suelo): %s", bound ? "desde el pasto del juego" : (pend ? "desde la base, diferida" : "desde la base"), stRoute ? "si" : "no", bmSet, b); } }
        float cbq[72];
        // (2/11) w325 prepasada de profundidad: 1 = nivel cercano (ranuras 0-5), 2 = todos. Primero solo profundidad con el PS liviano
        // (mismo recorte por alfa), despues el PS completo con LESS_EQUAL: cada pixel se sombrea una vez (la hoja de adelante) en vez de
        // hasta 6-10 capas. Con la camara pegada el nivel 0 costaba 11-23 ms. Solo si el estado de profundidad escribe profundidad.
        int preLevels = 0;
        if (!carta) { int w = (int)(GV(jg, 325, 3) + 0.5f); if (s_depthPS && w > 0) preLevels = w >= 2 ? 3 : 1; }
        ID3D11DepthStencilState* preCur = nullptr; UINT preRef = 0; ID3D11DepthStencilState* preDss2 = nullptr;
        if (preLevels) {
            c->OMGetDepthStencilState(&preCur, &preRef);
            D3D11_DEPTH_STENCIL_DESC dd = DssDesc(preCur);
            if (!dd.DepthEnable || dd.DepthWriteMask == D3D11_DEPTH_WRITE_MASK_ZERO) preLevels = 0;
            else { preDss2 = PrepassDSS2(preCur);
                   { static std::atomic<int> s_preLog{0};
                     if (s_preLog.fetch_add(1) < 2) { char b[400] = "-"; if (preDss2) DescDSS(b, sizeof(b), preDss2, preRef);
                       Log("pasto: segunda pasada de las hojas (tras la prepasada) %s: %s", preDss2 ? "sin escribir profundidad" : "con el mismo estado (no se pudo armar la variante)", b); } }
                   // sin la variante LESS_EQUAL la segunda pasada fallaria la profundidad contra la propia hoja: no hacer prepasada
                   if (!preDss2 && (dd.DepthFunc == D3D11_COMPARISON_LESS || dd.DepthFunc == D3D11_COMPARISON_GREATER)) preLevels = 0; }
            if (!preLevels && preCur) { preCur->Release(); preCur = nullptr; }
        }
        s_preLast.store(preLevels);
        ShaderBind preSaved = {}; bool preBound = false;
        ShaderBind ezSaved = {}; bool ezBound = false;   // (08/12 mlg551) PS original mientras corren las variantes early-z
        auto ezRestore = [&]() { if (!ezBound) return; ShaderBind tmp = BindShadersRaw(c, ezSaved); if (tmp.vsObj) tmp.vsObj->Release(); if (tmp.psObj) tmp.psObj->Release();
            if (ezSaved.vsObj) ezSaved.vsObj->Release(); if (ezSaved.psObj) ezSaved.psObj->Release(); ezSaved = {}; ezBound = false; };
        // (01/01) 917 todo al maximo: cada malla en hasta 16 dibujos de 1024 trozos, para que ninguno ocupe la placa demasiado tiempo
        auto bladeDraw = [&](int slot, int set) {
            if (jg != kPastoMax) { c->DrawIndexedInstancedIndirect(s_args, (UINT)slot * 20); return; }
            const int n = (std::min)(kMaxPart, (int)(s_maxTope.load() * 2.0f / (512.0f * kMaxPartN)) + 2);
            for (int k = 0; k < n; k++) { cbq[37] = (float)(slot * kSlotCap + k * (int)kMaxPartN); c->UpdateSubresource(s_cb, 0, nullptr, cbq, 0, 0); c->DrawIndexedInstancedIndirect(s_args, (UINT)(kSlots + 2 + set * kMaxPart + k) * 20); }
        };
        if (carta) {   // (02/01) fila 917 jugando: un solo dibujo, sin prepasada, con sus shaders cortos y los recursos del pasto del juego
            if (tm) c->End(tm->ts[5]);
            if (!snap) { static std::atomic<int> nl{0}; if (nl.fetch_add(1) < 5) Log("pasto tarjetas de matas (917): sin la copia del suelo en esta emision (base antes %d): no se dibujan, queda la cancha pintada", (int)(bound ? RecHas(c, &GRec::base) : true)); } else {
            for (int k = 0; k < 72; k++) cbq[k] = 0.f;
            cbq[0] = 0.0f; cbq[1] = halfH; cbq[2] = g_cfg.live[917][3]; cbq[3] = CartaAlto(); cbq[4] = (float)ballAgeI;
            c->UpdateSubresource(s_cb, 0, nullptr, cbq, 0, 0); c->VSSetConstantBuffers(5, 1, &s_cb);
            ShaderBind sv = BindShadersRaw(c, ShaderBind{}); ShaderBind e = sv; e.vsObj = s_cartaVS; e.psObj = s_cartaPS;
            BindShadersRaw(c, e);
            c->IASetIndexBuffer(s_cartaIb, DXGI_FORMAT_R16_UINT, 0);
            ID3D11RasterizerState* rs0 = nullptr; c->RSGetState(&rs0); bool rsSet = false;   // las dos caras de la tarjeta, siempre
            if (rs0) { D3D11_RASTERIZER_DESC rd; rs0->GetDesc(&rd); if (rd.CullMode != D3D11_CULL_NONE) { rd.CullMode = D3D11_CULL_NONE; if (ID3D11RasterizerState* n = CachedRS(rd)) { c->RSSetState(n); rsSet = true; } } }
            else { D3D11_RASTERIZER_DESC rd = {}; rd.FillMode = D3D11_FILL_SOLID; rd.CullMode = D3D11_CULL_NONE; rd.DepthClipEnable = TRUE; if (ID3D11RasterizerState* n = CachedRS(rd)) { c->RSSetState(n); rsSet = true; } }
            ID3D11ShaderResourceView* mt = SnapshotRT(c, 1); ID3D11ShaderResourceView* o45 = nullptr; c->PSGetShaderResources(45, 1, &o45); c->PSSetShaderResources(45, 1, &mt);   // tipo de material: que es cancha y que es jugador o pelota
            ID3D11ShaderResourceView* o122 = nullptr; c->VSGetShaderResources(122, 1, &o122); c->VSSetShaderResources(122, 1, &s_cartaSRV);
            c->DrawIndexedInstancedIndirect(s_args, 0);
            c->VSSetShaderResources(122, 1, &o122); if (o122) o122->Release();
            c->PSSetShaderResources(45, 1, &o45); if (o45) o45->Release(); if (mt) mt->Release();
            if (rsSet) c->RSSetState(rs0);
            if (rs0) rs0->Release();
            ShaderBind tmp = BindShadersRaw(c, sv); if (tmp.vsObj) tmp.vsObj->Release(); if (tmp.psObj) tmp.psObj->Release();
            if (sv.vsObj) sv.vsObj->Release(); if (sv.psObj) sv.psObj->Release();
            s_cartaUse++; }
            if (tm) for (int k : { 6, 7, 2, 3, 4 }) c->End(tm->ts[k]);
        } else
        for (int pass = preLevels ? 0 : 1; pass < 2; pass++) {
          if (pass == 0) {   // PS de profundidad con el mismo VS (las entradas del dibujo siguen siendo las de 18afff: reglas y t120 iguales)
            preSaved = BindShadersRaw(c, ShaderBind{}); ShaderBind pre = preSaved; pre.psObj = s_depthPS; ShaderBind tmp = BindShadersRaw(c, pre);
            if (tmp.vsObj) tmp.vsObj->Release(); if (tmp.psObj) tmp.psObj->Release(); preBound = true;
          } else if (preBound) {
            ShaderBind tmp = BindShadersRaw(c, preSaved); if (tmp.vsObj) tmp.vsObj->Release(); if (tmp.psObj) tmp.psObj->Release();
            if (preSaved.vsObj) preSaved.vsObj->Release(); if (preSaved.psObj) preSaved.psObj->Release(); preSaved = {}; preBound = false;
            if (preDss2) c->OMSetDepthStencilState(preDss2, preRef);
            // (08/12 mlg551) solo con el estado que NO escribe profundidad: ahi la prueba antes del shader da el mismo resultado
            if (preDss2 && s_cardsEzPS && g_cfg.live[915][0] > 0.5f && [&]{ D3D11_DEPTH_STENCIL_DESC q = DssDesc(preDss2); return !q.StencilEnable || q.StencilWriteMask == 0; }()) { ezSaved = BindShadersRaw(c, ShaderBind{}); ShaderBind e = ezSaved; e.psObj = s_cardsEzPS; ShaderBind tmp = BindShadersRaw(c, e);
                if (tmp.vsObj) tmp.vsObj->Release(); if (tmp.psObj) tmp.psObj->Release(); ezBound = true; s_ezUse++; }
          }
        if (pass == 1 && tm) c->End(tm->ts[5]);   // (07/12 mlg551) fin de la prepasada (sin prepasada: igual al fin del compute)
        for (int sl = 0; sl < kSlots; sl++) {
            int i = sl / kBins;
            if (pass == 0 && i >= preLevels) break;
            // (14/11, Agustin: "noto que no carga el pasto completo" con el paso 1) los niveles SIN prepasada (w325 = 1: el 1 y el 2) iban con
            // la variante sin escritura de profundidad ni de stencil: sin profundidad propia y sin la marca de la base. Vuelven al estado del juego
            if (pass == 1 && preDss2 && preCur && i == preLevels && sl % kBins == 0) { c->OMSetDepthStencilState(preCur, preRef); ezRestore(); }
            if (boundMesh != i) { ID3D11Buffer* vbs[4] = { mPos[i], svVb[1], svVb[2], mUv[i] }; UINT sts[4] = { 12, svSt[1], svSt[2], 4 }, ofs2[4] = { 0, svOf[1], svOf[2], 0 };
                c->IASetVertexBuffers(0, 4, vbs, sts, ofs2); c->IASetIndexBuffer(mIb[i], DXGI_FORMAT_R32_UINT, 0); boundMesh = i; }
            for (int k = 0; k < 72; k++) cbq[k] = 0.f;
            // cb5[8]: (vertices por tarjeta, marca, alto, ancho base)  cb5[9]: (magenta, offset de instancias, 1 = raices ya escaladas en la malla, -)
            // cb5[10]: (ancho minimo px, -, multiplicador de ancho, mitad del alto de pantalla)  cb5[11]: (pLo, pHi, 1 = por tamano, margen)
            // pLo / pHi = 0: el VS no funde por altura (el fundido es por cantidad en el compute)
            // cb5[9].w: 1 = el estado guardado (sombra plana t5) es reciente; emitiendo desde la base con un estado de hace mas de 30
            // Presents (camaras sin pasto del juego) la sombra plana no se aplica a las hojas del mod (seria de otro momento)
            // cb5[10].y: alto de las hojas cerca de la camara (el VS funde de x59 a este entre 110 y 250 px/m)
            cbq[32] = (float)mVpc[i]; cbq[33] = 1234.5f; cbq[34] = tall; cbq[35] = i == 0 ? wGame : 0.012f * wide;
            cbq[36] = p59[2] > 0.5f ? 1.f : 0.f; cbq[37] = (float)(sl * kSlotCap); cbq[38] = 1.0f;
            cbq[39] = (bound || (s_capPres.load() >= 0 && s_frame.load() - s_capPres.load() <= 30)) ? 1.0f : 0.0f;
            cbq[40] = minPx; cbq[41] = tallNear; cbq[42] = L[i].widthMul; cbq[43] = halfH;
            cbq[44] = 0.0f; cbq[45] = 0.0f; cbq[46] = 1.0f; cbq[47] = fadeM;
            // cb5[12] (26/10 e, solo nivel 0): ancho con la camara al ras, rampa p0 / p1 en px/m (alto y ancho se funden con ella)
            cbq[48] = i == 0 ? wClose : 0.0f; cbq[49] = i == 0 ? pRamp0 : 0.0f; cbq[50] = i == 0 ? pRamp1 : 0.0f;
            // cb5[12].w (26/10 f): 1 = hojas con el stencil de la base (el sol con sombra las ilumina: sin sombra plana), + 2 = color mezclado con el suelo
            cbq[51] = (stRoute ? 1.0f : 0.0f) + (farBl ? 2.0f : 0.0f);
            cbq[52] = L[i].cell;   // (26/10 g) lado de la celda: el raleo por desgaste mira un punto al azar de la celda, no su esquina
            cbq[55] = t_editor ? 1.0f : 0.0f;   // (11/11 m) cb5[13].w = 1 editor: el VS no achica las tarjetas como relleno (ahi las hojas 3D van alrededor del jugador)
            cbq[58] = jg ? GV(jg, 889, 1) : 0.0f;   // (01/01) cb5[14].z: y889 de la fila 917 (0 = el VS lee la fila 889)
            cbq[57] = (float)ballAgeI;   // (13/11 tanda 2) cb5[14].y: edad de la pelota (b4) en Presents (0 = de este cuadro)
            c->UpdateSubresource(s_cb, 0, nullptr, cbq, 0, 0);
            c->VSSetConstantBuffers(5, 1, &s_cb);
            c->DrawIndexedInstancedIndirect(s_args, (UINT)sl * 20);
            if (pass == 1 && tm && sl == kBins - 1) c->End(tm->ts[6]);
            if (sl == kBins - 1 && bladeOn) {   // (11/11) hojas 3D (ranura 18) despues del nivel 0, con sus mismos estados; en la prepasada tambien
                // (14/11, paso 2) en la pasada de color las hojas 3D usan la variante de 18afff (misma cuenta, sin lo que en ellas no corre)
                ShaderBind b3Saved = {}; const bool b3 = pass == 1 && s_blade3dPS != nullptr;
                if (b3) { b3Saved = BindShadersRaw(c, ShaderBind{}); ShaderBind v3 = b3Saved; v3.psObj = (ezBound && s_blade3dEzPS) ? s_blade3dEzPS : s_blade3dPS; ShaderBind tmp = BindShadersRaw(c, v3);
                          if (tmp.vsObj) tmp.vsObj->Release(); if (tmp.psObj) tmp.psObj->Release(); s_b3Draws++; }
                ID3D11Buffer* bvb[4] = { s_bladePos, svVb[1], svVb[2], s_bladeUv }; UINT bst[4] = { 12, svSt[1], svSt[2], 4 }, bof[4] = { 0, svOf[1], svOf[2], 0 };
                c->IASetVertexBuffers(0, 4, bvb, bst, bof); c->IASetIndexBuffer(s_bladeIb, DXGI_FORMAT_R32_UINT, 0); boundMesh = -2;
                cbq[32] = (float)kBladeVpb; cbq[37] = (float)(kBladeSlot * kSlotCap); cbq[52] = 0.5f; cbq[53] = 1.0f; cbq[54] = (float)kBladeChunk;   // cb5[13].y = 1: el VS arma la hoja; .z hojas por trozo (11/11 n)
                cbq[56] = 0.0f;   // cb5[14].x: 0 hoja comun, 1 hoja angosta (12/11)
                c->UpdateSubresource(s_cb, 0, nullptr, cbq, 0, 0);
                bladeDraw(kBladeSlot, 0);
                if (narrowThr > 0.0f) {   // (12/11) hojas angostas (ranura 19) con su malla de 5 filas
                    c->IASetIndexBuffer(s_bladeIbN, DXGI_FORMAT_R32_UINT, 0);
                    cbq[32] = (float)kBladeVpbN; cbq[37] = (float)(kBladeSlotN * kSlotCap); cbq[56] = 1.0f;
                    c->UpdateSubresource(s_cb, 0, nullptr, cbq, 0, 0);
                    bladeDraw(kBladeSlotN, 1);
                    cbq[56] = 0.0f;
                }
                if (b3) { ShaderBind tmp = BindShadersRaw(c, b3Saved); if (tmp.vsObj) tmp.vsObj->Release(); if (tmp.psObj) tmp.psObj->Release();
                          if (b3Saved.vsObj) b3Saved.vsObj->Release(); if (b3Saved.psObj) b3Saved.psObj->Release(); }
            }
            if (pass == 1 && tm && sl == kBins - 1) c->End(tm->ts[7]);
            if (pass == 1 && tm && sl % kBins == kBins - 1) c->End(tm->ts[2 + i]);   // fin del nivel i (la prepasada cuenta dentro del nivel)
        }
        }
        ezRestore();
        if (preDss2) { c->OMSetDepthStencilState(preCur, preRef); preDss2->Release(); }
        if (preCur) preCur->Release();
        if (tm) c->End(tm->dis);
        c->IASetVertexBuffers(0, 4, svVb, svSt, svOf); c->IASetIndexBuffer(svIb, svFmt, svIo);
        for (auto* b : svVb) if (b) b->Release(); if (svIb) svIb->Release();
        c->OMSetDepthStencilState(svDss, svSref); c->OMSetBlendState(svBs, svBf, svBm);
        if (svDss) svDss->Release(); if (svBs) svBs->Release();
        if (t10Set) c->PSSetShaderResources(10, 1, &oldT10);
        if (oldT10) oldT10->Release(); if (snap) snap->Release();
        if (t44Set) c->PSSetShaderResources(44, 1, &oldT44);
        if (oldT44) oldT44->Release(); if (r4) r4->Release();
        if (t48Set) c->PSSetShaderResources(48, 1, &oldT48);
        if (oldT48) oldT48->Release(); if (svv) svv->Release();
        SwRestore(c, swS);   // (09/12 wn91iz) w447 v2
        emitted = true;
        Why(bound ? "emitiendo (desde el pasto del juego)" : "emitiendo (desde la base de la cancha)");
    }
    for (int i = 0; i < 3; i++) { mPos[i]->Release(); mUv[i]->Release(); mIb[i]->Release(); }
    // --- devolver el estado ---
    c->VSSetShaderResources(121, 1, &oldT); if (oldT) oldT->Release();
    if (oldCb5) { if (c1 && oldN5) c1->VSSetConstantBuffers1(5, 1, &oldCb5, &oldF5, &oldN5); else c->VSSetConstantBuffers(5, 1, &oldCb5); oldCb5->Release(); }
    else { ID3D11Buffer* nulb = nullptr; c->VSSetConstantBuffers(5, 1, &nulb); }
    if (!bound) {
        WriteState(c, prev);
        BindShadersRaw(c, oldSh); if (oldSh.vsObj) oldSh.vsObj->Release(); if (oldSh.psObj) oldSh.psObj->Release();
        prev.Release(); st.Release();
    }
    if (c1) c1->Release();
    return emitted;
}

// (08/11 c) PASTO EN EL EDITOR (experimento, Agustin 08:02 / 10:05): x393 = 1 dibuja el pasto del mod alrededor del jugador en el
// modo editar (y los menus 3D sin sol), para juzgar la luz de prueba sobre el cesped. Se emite una vez por cuadro despues del
// dibujo de la cara en el G-buffer del visor (el estado del juego ya esta devuelto), con la camara del visor (cb2 del VS) y el
// estado del pasto guardado al ver un partido en la sesion (s_state) o, sin partido previo, el estado propio (BuildEditorState). El jugador del
// editor esta en el origen (los focos del fox2 apuntan al eje), igual que el centro de la cancha, asi que el pasto queda a sus pies.
// Nunca se guarda prendido (kDebugParams, config.cpp).
static int RtvCount(ID3D11DeviceContext* c);
static std::atomic<int> s_edFrame{-1}, s_edLog{0}, s_edOk{0};
void GrassEditorAfterFace(ID3D11DeviceContext* c) {
    if (g_cfg.bypass || !g_dev.dev || g_cfg.live[393][0] < 0.5f) return;
    // misma condicion que la luz de prueba: escena de menu sin el sol del partido; (21/11) con el laboratorio de animaciones (corte puesto) basta
    // con que no sea un partido: el Motor puede tener el sol del editor
    if (g_cfg.live[255][3] < 0.5f || (g_cfg.live[44][3] > 0.5f && g_grassEdCutZ.load(std::memory_order_relaxed) >= 1.0e8f)) return;
    const int f = s_frame.load();
    if (s_edFrame.load() == f) return;   // (08/11 j) ya emitido este cuadro: barato, antes de mirar los targets (ahora se llama tambien por el cuerpo)
    if (RtvCount(c) < 2) return;   // solo el G-buffer del visor (la cara tambien se dibuja en prepasadas)
    int prev = s_edFrame.load(); if (prev == f || !s_edFrame.compare_exchange_strong(prev, f)) return;   // una por cuadro
    t_editor = true;
    const bool ok = GrassEmit(c, false);
    t_editor = false;
    if (ok) { if (s_edOk.fetch_add(1) < 1) { bool real; { std::lock_guard<std::mutex> lk(s_stMx); real = s_state.valid; } Log("pasto en el editor: emitiendo alrededor del jugador (alcance %.0f m, %s)", g_cfg.live[393][1], real ? "con el pasto visto en el partido" : "con el estado propio: sin partido previo"); } }
    else if (s_edLog.fetch_add(1) < 3) Log("pasto en el editor: no se pudo emitir: %s", g_grassDbg.why ? g_grassDbg.why : "?");
}

// cuantos render targets hay puestos (el G-buffer tiene varios; una prepasada de profundidad, 0 o 1)
static int RtvCount(ID3D11DeviceContext* c) {
    ID3D11RenderTargetView* r[8] = {}; c->OMGetRenderTargets(8, r, nullptr);
    int n = 0; for (auto* v : r) if (v) { n++; v->Release(); }
    return n;
}

// pasada principal? (los targets de otro tamano son sombras / reflejos)
static bool MainPass(ID3D11DeviceContext* c) {
    if (!g_bbW) return true;
    ID3D11RenderTargetView* rtv = nullptr; c->OMGetRenderTargets(1, &rtv, nullptr);
    if (!rtv) return false;
    ID3D11Resource* res = nullptr; rtv->GetResource(&res); rtv->Release();
    ID3D11Texture2D* t = nullptr; UINT w = 0;
    if (res && SUCCEEDED(res->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&t)) && t) { D3D11_TEXTURE2D_DESC d; t->GetDesc(&d); w = d.Width; t->Release(); }
    if (res) res->Release();
    g_grassDbg.rtW = w;
    return w == g_bbW;
}
// (28/11, Agustin: "el pasto no se ve de lejos", log 28/11: en el partido en vivo "pasto v3: llamadas 0, emisiones 0 (desde la base 0)" y
// "base: hasta 0 dibujos por grabacion", pero la base 5e92 se dibuja con 5 targets; en la repeticion si emite. Desde el 16/11 11:38 ningun
// partido tuvo pasto del mod en juego) la base de la cancha se acepta tambien si es el G-buffer (5 targets o mas) con la MISMA forma que la
// pantalla aunque mida distinto (el juego dibuja la cancha a otra resolucion que el backbuffer). Cada rechazo se anota con sus medidas
static std::atomic<int> s_baseRej[4], s_baseOkScaled{0};
static std::atomic<unsigned> s_baseRejW{0}, s_baseRejH{0};
static bool BaseMainPass(ID3D11DeviceContext* c, int nrt) {
    if (MainPass(c)) return true;
    ID3D11RenderTargetView* rtv = nullptr; c->OMGetRenderTargets(1, &rtv, nullptr);
    if (!rtv) { s_baseRej[1]++; return false; }
    ID3D11Resource* res = nullptr; rtv->GetResource(&res); rtv->Release();
    ID3D11Texture2D* t = nullptr; UINT w = 0, h = 0;
    if (res && SUCCEEDED(res->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&t)) && t) { D3D11_TEXTURE2D_DESC d; t->GetDesc(&d); w = d.Width; h = d.Height; t->Release(); }
    if (res) res->Release();
    s_baseRejW.store(w); s_baseRejH.store(h);
    const bool sameShape = w >= 640 && h >= 360 && g_bbW && g_bbH && std::fabs((double)w * g_bbH - (double)h * g_bbW) <= 0.01 * (double)w * g_bbH;
    if (nrt >= 5 && sameShape) { s_baseOkScaled++; s_passH.store(h); return true; }
    s_baseRej[2]++;
    return false;
}
static void BaseDiagLog() {
    static double next = 0.0; const double tn = Now();
    if (tn < next) return; next = tn + 10.0;
    const int r0 = s_baseRej[0].exchange(0), r1 = s_baseRej[1].exchange(0), r2 = s_baseRej[2].exchange(0), r3 = s_baseRej[3].exchange(0), ok = s_baseOkScaled.exchange(0);
    if (r0 + r1 + r2 + r3 + ok == 0) return;
    static int nLog = 0; if (nLog++ >= 60) return;
    Log("pasto base (10 s): aceptada a otra resolucion %d | descartada: pasto apagado (w58) %d, sin target %d, otro tamano %d (ultimo %ux%u, pantalla %ux%u), menos de 2 targets %d",
        ok, r0, r1, r2, s_baseRejW.load(), s_baseRejH.load(), g_bbW, g_bbH, r3);
}
// (12/11 23:45) w447: la copia de la sombra del sol del cuadro anterior para la base de la cancha (BeforeDraw de 5e92 / c956, t48: la copa
// del suelo en la sombra sin lo que es solo del sol), solo en la pasada principal (la de las hojas) y con y433. Con referencia; null = como antes
ID3D11ShaderResourceView* GrassSunVisSRV(ID3D11DeviceContext* c) {
    if (g_cfg.bypass || !g_dev.dev || GrassLive(447, 3) < 0.001f || (g_cfg.live[104][0] < 0.5f && g_cfg.live[139][0] < 0.5f) || GrassLive(433, 1) < 0.001f) return nullptr;
    if (!MainPass(c)) return nullptr;
    ID3D11ShaderResourceView* v = SunVisForBlades();
    if (v) s_svBindsBase++;
    return v;
}
// (09/12 wn91iz) w447 v2: la sombra del sol en el mundo para la base (mismas condiciones que la copia de pantalla de arriba)
bool GrassSunWorldForBase(ID3D11DeviceContext* c, ID3D11Buffer** cb, ID3D11ShaderResourceView* srv[3]) {
    *cb = nullptr; srv[0] = srv[1] = srv[2] = nullptr;
    if (g_cfg.bypass || !g_dev.dev || (g_cfg.live[104][0] < 0.5f && g_cfg.live[139][0] < 0.5f) || GrassLive(433, 1) < 0.001f) return false;
    if (!MainPass(c)) return false;
    if (!GrassSunWorldGet(cb, srv)) return false;
    s_swBindBaseN++; return true;
}

void GrassOnDraw(ID3D11DeviceContext* c, const ShaderEntry* vs, const ShaderEntry* ps, UINT count, UINT start, INT base) {
    t_gameGB = false; t_skipGame = false;
    if (!vs || vs->hash != kGrassVS || g_cfg.bypass || !g_dev.dev) return;
    g_grassDbg.calls++;
    if (!vs->repl) { Why("el VS del pasto no tiene reemplazo (ver Errores)"); return; }
    if (s_vbState.load() == 0 && count > 1000) {   // volcado unico del formato de vertices (parcela densa)
        int z = 0; if (s_vbState.compare_exchange_strong(z, 1)) {
            ID3D11Buffer* vbs[4] = {}; UINT strides[4] = {}, offs[4] = {}; c->IAGetVertexBuffers(0, 4, vbs, strides, offs);
            ID3D11Buffer* ib = nullptr; DXGI_FORMAT ifmt = DXGI_FORMAT_UNKNOWN; UINT ioff = 0; c->IAGetIndexBuffer(&ib, &ifmt, &ioff); if (ib) ib->Release();
            ID3D11InputLayout* il = nullptr; c->IAGetInputLayout(&il);
            Log("pasto: layout: %s | VB strides %u %u %u %u (offsets %u %u %u %u)", il ? DescribeInputLayout(il).c_str() : "(sin layout)", strides[0], strides[1], strides[2], strides[3], offs[0], offs[1], offs[2], offs[3]);
            if (il) il->Release();
            s_vbStride = strides[0]; s_vbOffset = offs[0]; s_ibFmt = (UINT)ifmt;
            ID3D11Buffer* vb = vbs[0]; UINT stride = strides[0], off = offs[0];
            if (vb) { D3D11_BUFFER_DESC d = {}; d.ByteWidth = 1024; d.Usage = D3D11_USAGE_STAGING; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
                if (!s_vbStage) g_dev.dev->CreateBuffer(&d, nullptr, &s_vbStage);
                if (s_vbStage) { D3D11_BOX bx = { off + (UINT)base * stride, 0, 0, off + (UINT)base * stride + 256, 1, 1 }; c->CopySubresourceRegion(s_vbStage, 0, 0, 0, 0, vb, 0, &bx);
                    // segundo slot (normal, tangente, uv: 20 bytes por vertice) a continuacion, 512 bytes = 25 vertices
                    if (vbs[1] && strides[1]) { D3D11_BOX b2 = { offs[1] + (UINT)base * strides[1], 0, 0, offs[1] + (UINT)base * strides[1] + 512, 1, 1 }; c->CopySubresourceRegion(s_vbStage, 0, 256, 0, 0, vbs[1], 0, &b2); }
                    // (20/10) los primeros 128 bytes del IB de este dibujo (64 indices de 16 bits): estructura de las tarjetas
                    ID3D11Buffer* ibd = nullptr; DXGI_FORMAT ifd; UINT iod = 0; c->IAGetIndexBuffer(&ibd, &ifd, &iod);
                    if (ibd) { UINT isz = ifd == DXGI_FORMAT_R16_UINT ? 2 : 4; D3D11_BOX b3 = { iod + start * isz, 0, 0, iod + start * isz + 128, 1, 1 }; c->CopySubresourceRegion(s_vbStage, 0, 768, 0, 0, ibd, 0, &b3); ibd->Release(); } }
                else s_vbState = 2;
            } else s_vbState = 2;
            for (auto* b : vbs) if (b) b->Release();
        } }
    UINT prev = s_lodCount.load();
    while (count < prev && !s_lodCount.compare_exchange_weak(prev, count)) {}
    if (count <= s_lodCount.load()) { s_lodStart = start; s_lodBase = base; }
    NoteVariant(count, start, base);
    const float* p58 = g_cfg.live[58];
    bool extraOn = p58[3] > 0.5f;
    // con el pasto extra prendido y emitiendo, el escalado de las parcelas lejanas del juego no se usa (lo reemplazan los niveles)
    if ((!extraOn || s_missing.load()) && count == s_lodCount.load() && g_cfg.live[60][3] > 0.5f) { t_sparseGrass = true; g_grassDbg.sparse++; }
    if (!MainPass(c)) {
        if (extraOn) {
            Why("pasada secundaria (target de otro tamano)");
            // (26/10 d) diagnostico: el pasto del juego tambien se dibuja en la pasada de sombras del sol? (el VS lo corta igual que en
            // el G-buffer; si esta ahi, el corte decide los oclusores). Se anota el tamano del DSV una vez cada 64 dibujos.
            int n = s_offPass.fetch_add(1);
            if ((n & 63) == 0) {
                ID3D11RenderTargetView* r[8] = {}; ID3D11DepthStencilView* dsv = nullptr; c->OMGetRenderTargets(8, r, &dsv);
                UINT nr = 0; for (auto* v : r) if (v) { nr++; v->Release(); } s_offRtv = nr;
                if (dsv) { ID3D11Resource* res = nullptr; dsv->GetResource(&res); dsv->Release();
                    ID3D11Texture2D* t = nullptr; if (res && SUCCEEDED(res->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&t)) && t) { D3D11_TEXTURE2D_DESC d; t->GetDesc(&d); s_offW = d.Width; s_offH = d.Height; t->Release(); }
                    if (res) res->Release(); }
            }
        }
        return;
    }
    // (25/10 b) el juego dibuja su pasto tambien sin el PS de hojas (prepasada de profundidad, pasadas auxiliares con un
    // target del mismo tamano): si se emitiera ahi, las hojas del mod saldrian sin color (invisibles) y el estado guardado
    // para la base tendria un PS nulo. Solo cuenta el dibujo con el PS de hojas del G-buffer.
    if (!ps || (ps->hash != kGrassPS && RtvCount(c) < 2)) { s_skipNoPs++; if (extraOn) Why("dibujo del pasto del juego sin el PS de hojas / sin G-buffer (prepasada): se espera al del G-buffer"); return; }
    if (ps->hash == kGrassPS) { t_gameGB = true; g_grassSeenFrame.store(PresentNo(), std::memory_order_relaxed); }   // (13/11 sk9ema) viento bajo techo: se vio la cancha   // (26/10 g) dibujo del pasto del juego en el G-buffer: GrassGameStates le pone los estados de las hojas
    // (2/11) x178: con el mod emitiendo, el pasto del juego no se dibuja (se omite el DrawIndexed en BeforeDraw); la captura del estado,
    // la pelota, los recortes y la emision de abajo siguen igual. Se anota una vez.
    // (24/12) lo mismo con w885 (FillNear): el VS ya lo anulaba entero, eran ~4000 dibujos por nada
    if (ps->hash == kGrassPS && (g_cfg.live[178][0] > 0.5f || FillNear() || JugarOn() == kPastoJugar) && extraOn && !s_missing.load()) { t_skipGame = true;
        static std::atomic<int> nLog{0}; if (nLog.fetch_add(1) == 0) Log("pasto: x178 = 1 o w885, el pasto propio del juego no se dibuja (el nivel 0 del mod llega hasta la camara)"); }
    const int f = s_frame.load();
    // (25/10) estado del dibujo de pasto del juego, una vez por grabacion: con el se emite desde la base de la cancha
    if (extraOn && RecClaim(c, &GRec::captured)) CaptureState(c, vs, ps);
    if (RecClaim(c, &GRec::ball)) PitchBallNote(c, f);     // (20/10) posicion de la pelota para el pasto aplastado
    if (RecClaim(c, &GRec::clips)) {   // recortes de pasto volando (una vez por grabacion; el estado del pasto ya esta puesto)
        // (11/11 j, captura 15.21: "manchas negras") los recortes salian con el estado propio del pasto del juego: sin el stencil de la base (la
        // pasada del sol con mapa de sombras no los iluminaba) y RT4 = 0 (sin la luz del estadio): negros. Ahora con los mismos estados que las hojas
        const bool keepGB = t_gameGB; t_gameGB = true;
        GrassStScope cs; GrassGameStates(c, cs);
        PitchClipsDraw(c, f);
        GrassGameStatesRestore(c, cs);
        t_gameGB = keepGB;
    }
    // (20/10) pasto v4: tarjetas curvas propias en vez de las del juego (cerca). (26/10) Con el pasto del mod emitiendo y T0 >= 1000
    // el VS anula casi todas las parcelas del juego: no vale la pena cambiarles la malla (1.4x mas vertices que se anulan igual)
    { float T[4]; Thresholds(T); bool denseSkip = extraOn && T[0] >= 1000.0f && !s_missing.load();
      if (!t_grassSub.count && !denseSkip) DensePick(count, &t_grassSub); }
    if (!extraOn) { Why("apagado (w58)"); return; }
    // (27/10 l) tanda 9a, x299: si en esta grabacion la base de la cancha todavia no se dibujo, no se emite desde el pasto del juego: esas hojas
    // salian sin RT4 protegido (escribian 0 = sin la luz difusa / horneada del estadio) y sin el color del suelo (no hay copia de RT0), y si la GPU
    // las ejecutaba primero se quedaban con el cuadro. La emision desde la base (w294, despues del ultimo dibujo de la base) las dibuja bien
    // (02/12 c, video 12.37.47: "al mover la camara se pierde cantidad y la pintura de la cancha") la condicion pedia y290 = 1 y con y290 = 0
    // (su ini desde el 11/11) no corria: segun como el juego repartia los dibujos entre sus grabaciones, las hojas salian desde el pasto del
    // juego antes que la base: sin la copia de RT0 (color del suelo: cal, franjas, desgaste; y330 / x291 / z299) y sin la de RT4 (o4 = 0: sin la
    // luz del estadio), y al cuadro siguiente desde la base con todo. Ahora con y290 = 0 tambien espera a la base si la base se esta viendo
    if (g_cfg.live[299][0] > 0.5f && !RecHas(c, &GRec::base) && (g_cfg.live[290][1] > 0.5f || BaseWillEmit())) { s_skipNoBase++; Why("pasto del juego sin la base debajo: emite la base (x299)"); return; }
    if (!RecClaim(c, &GRec::emitted)) return;
    if (!GrassEmit(c, true)) { RecUnclaim(c, &GRec::emitted); return; }
    if (c == g_dev.imm) s_recImmediate++; else s_recDeferred++;
}

// (13/11 tanda 2) D10 PELOTA VIEJA (ball_synth.md C): GRASS_FLUSH corre antes que GrassOnDraw, asi que la emision pendiente de la base (w294)
// que dispara un dibujo del pasto del juego leia la copia de b4 (pelota) de la captura anterior (otro cuadro). hk_DrawIdx llama esto ANTES de
// GRASS_FLUSH, con un dibujo del pasto del juego en el G-buffer (PS de las hojas): guarda el estado (CaptureState) y la pelota (PitchBallNote)
// con los mismos reclamos de la grabacion, que GrassOnDraw ya no repite. La emision sigue con el stencil y el RT4 de la base (w294) pero con la
// pelota de este cuadro. Las demas emisiones desde la base llevan la edad de la copia en cb5[14].y (GrassEmit)
void GrassCaptureEarly(ID3D11DeviceContext* c, const ShaderEntry* vs, const ShaderEntry* ps) {
    if (t_inEmit || !vs || vs->hash != kGrassVS || !vs->repl || !ps || ps->hash != kGrassPS || g_cfg.bypass || !g_dev.dev) return;
    if (g_cfg.live[58][3] < 0.5f || !MainPass(c)) return;
    const int f = s_frame.load();
    if (RecClaim(c, &GRec::captured)) { CaptureState(c, vs, ps); s_capEarly++; }
    if (RecClaim(c, &GRec::ball)) PitchBallNote(c, f);
}

// (25/10) al terminar el dibujo de la base de la cancha (PS 5e92 / c956): si en esta grabacion todavia no se emitio pasto
// del mod, se emite con el estado guardado. La base existe en todas las camaras, el pasto del juego no.
// (26/10 g) con w294 = 1 la emision espera al siguiente dibujo que no sea de la base (ver BasePend / GrassBaseFlush)
static bool IsTurfPS(uint64_t h) { return h == 0x5e92f2343848915aULL || h == 0xc9564b9b155f0a49ULL || h == 0x8d8f4e5fc80fc684ULL || h == 0x91d1b2f17d4f7671ULL; }
void GrassOnBaseDraw(ID3D11DeviceContext* c) {
    if (g_cfg.bypass || !g_dev.dev) return;
    BaseDiagLog();
    if (g_cfg.live[58][3] < 0.5f) { s_baseRej[0]++; return; }
    const int nrtB = RtvCount(c);
    if (nrtB < 2) { s_baseRej[3]++; return; }   // (26/10 d) solo el G-buffer (una pasada auxiliar del mismo tamano se quedaria con el cuadro)
    if (!BaseMainPass(c, nrtB)) return;   // (28/11) antes MainPass solo (mismo ancho que la pantalla)
    s_baseSeenPres = s_frame.load();
    // (26/10 f) stencil de la base para las hojas (x290) y "la base ya esta dibujada" (mezcla con el suelo, x291)
    ID3D11DepthStencilState* d = nullptr; UINT r = 0; c->OMGetDepthStencilState(&d, &r);
    { std::lock_guard<std::mutex> lk(s_bsMx);
      if (s_hyDev != g_dev.dev) { HyDropLocked(); s_hyDev = g_dev.dev; }
      if (s_baseDss) s_baseDss->Release(); s_baseDss = d; s_baseSref = r; s_baseDssOk = true; if (d) d->AddRef(); }
    RecClaim(c, &GRec::base);
    int nTurf = 0; bool done = false;
    { std::lock_guard<std::mutex> lk(s_recMx); GRec& g = s_rec[c]; nTurf = ++g.turfN; done = g.emitted; }
    { int m = s_turfMaxRec.load(); while (nTurf > m && !s_turfMaxRec.compare_exchange_weak(m, nTurf)) {} }
    if (done) { s_turfAfter++; if (d) d->Release(); return; }   // otra parte de la base despues de las hojas (queda debajo: log)
    if (g_cfg.live[294][3] < 0.5f || !EnsureGPU() || !s_cpVs2) {   // w294 = 0: como antes, enseguida despues del primer dibujo de la base
        if (d) d->Release();
        if (!RecClaim(c, &GRec::emitted)) return;
        if (!GrassEmit(c, false)) { RecUnclaim(c, &GRec::emitted); return; }
        s_baseEmitPres = s_frame.load();
        if (c == g_dev.imm) s_recImmediate++; else s_recDeferred++;
        return;
    }
    std::lock_guard<std::mutex> lk(s_pendMx);
    auto it = s_pend.find(c);
    if (it == s_pend.end()) { it = s_pend.emplace(c, BasePend()).first; g_grassPendN++; }
    BasePend& p = it->second;
    p.turfN = nTurf;
    if (p.pres < 0) {   // la primera parte de la base fija la pasada (las siguientes son de la misma pasada: si no, el cambio de targets ya emitio)
        c->OMGetRenderTargets(8, p.rtv, &p.dsv);
        p.nvp = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetViewports(&p.nvp, p.vp);
        p.nsc = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetScissorRects(&p.nsc, p.sc);
        p.dss = d; d = nullptr; p.sref = r;
        ID3D11Buffer* b2 = nullptr; UINT f2 = 0, n2 = 0; ID3D11DeviceContext1* c1 = nullptr;
        if (SUCCEEDED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1)) && c1) { c1->VSGetConstantBuffers1(2, 1, &b2, &f2, &n2); c1->Release(); }
        else c->VSGetConstantBuffers(2, 1, &b2);
        if (b2) { CopyCBWindow(c, b2, f2, n2, s_cpVs2, 512); b2->Release(); p.b2 = true; }
        p.pres = s_frame.load();
    }
    if (d) d->Release();
}

// (26/10 g) emite la base pendiente de este contexto. why: 0 dibujo (psHash = su PS; los de la base no emiten), 1 cambio de targets
// (nRtv / rtv / dsv = los nuevos: si son los mismos no se emite), 2 limpieza de la profundidad, 3 fin de la grabacion, 4 ejecucion de una lista,
// 5 ClearState
void GrassBaseFlush(ID3D11DeviceContext* c, int why, uint64_t psHash, UINT nRtv, ID3D11RenderTargetView* const* rtv, ID3D11DepthStencilView* dsv) {
    if (t_inEmit || g_grassPendN.load(std::memory_order_relaxed) <= 0) return;
    if (why == 0 && IsTurfPS(psHash)) return;
    BasePend p;
    {
        std::lock_guard<std::mutex> lk(s_pendMx);
        auto it = s_pend.find(c); if (it == s_pend.end()) return;
        if (why == 1) {   // mismos targets (el juego vuelve a poner los de la pasada): sigue pendiente
            bool same = dsv == it->second.dsv;
            for (UINT i = 0; i < 8 && same; i++) same = (i < nRtv ? rtv[i] : nullptr) == it->second.rtv[i];
            if (same) return;
        }
        p = it->second; s_pend.erase(it); g_grassPendN--;
    }
    if (g_cfg.bypass || !g_dev.dev || g_cfg.live[58][3] < 0.5f || !RecClaim(c, &GRec::emitted)) { p.Release(); return; }
    t_inEmit = true;
    // la pasada de la base: si los targets cambiaron sin pasar por el gancho (raro), se ponen los de la base y se devuelve todo lo que el
    // runtime suelta al ponerlos (vistas de los shaders, UAVs)
    ID3D11RenderTargetView* cur[8] = {}; ID3D11DepthStencilView* curD = nullptr; c->OMGetRenderTargets(8, cur, &curD);
    bool same = curD == p.dsv; for (int i = 0; i < 8 && same; i++) same = cur[i] == p.rtv[i];
    struct Bank { ID3D11ShaderResourceView* v[3][D3D11_COMMONSHADER_INPUT_RESOURCE_SLOT_COUNT] = {}; ID3D11UnorderedAccessView* u[D3D11_1_UAV_SLOT_COUNT] = {}; };
    std::unique_ptr<Bank> bank;
    if (!same) {
        s_flushOther++;
        bank.reset(new Bank());
        c->PSGetShaderResources(0, D3D11_COMMONSHADER_INPUT_RESOURCE_SLOT_COUNT, bank->v[0]); c->VSGetShaderResources(0, D3D11_COMMONSHADER_INPUT_RESOURCE_SLOT_COUNT, bank->v[1]);
        c->CSGetShaderResources(0, D3D11_COMMONSHADER_INPUT_RESOURCE_SLOT_COUNT, bank->v[2]);
        for (auto* v : cur) if (v) v->Release(); if (curD) curD->Release();
        c->OMGetRenderTargetsAndUnorderedAccessViews(8, cur, &curD, 0, D3D11_PS_CS_UAV_REGISTER_COUNT, bank->u);
        c->OMSetRenderTargets(8, p.rtv, p.dsv);
    }
    D3D11_VIEWPORT svVp[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nSvVp = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetViewports(&nSvVp, svVp);
    D3D11_RECT svSc[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; UINT nSvSc = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; c->RSGetScissorRects(&nSvSc, svSc);
    ID3D11Buffer* svB2 = nullptr; UINT svF2 = 0, svN2 = 0; ID3D11DeviceContext1* c1 = nullptr;
    if (SUCCEEDED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1)) && c1) c1->VSGetConstantBuffers1(2, 1, &svB2, &svF2, &svN2); else c->VSGetConstantBuffers(2, 1, &svB2);
    if (p.nvp) c->RSSetViewports(p.nvp, p.vp);
    c->RSSetScissorRects(p.nsc, p.nsc ? p.sc : nullptr);
    if (p.b2) c->VSSetConstantBuffers(2, 1, &s_cpVs2);   // la camara de la base, congelada al dibujarla
    if (GrassEmit(c, false, &p)) { s_baseEmitPres = s_frame.load(); if (c == g_dev.imm) s_recImmediate++; else s_recDeferred++; if (why >= 0 && why < 6) s_flushWhy[why]++; }
    else RecUnclaim(c, &GRec::emitted);
    if (c1 && svB2 && svN2) c1->VSSetConstantBuffers1(2, 1, &svB2, &svF2, &svN2); else c->VSSetConstantBuffers(2, 1, &svB2);
    if (svB2) svB2->Release(); if (c1) c1->Release();
    c->RSSetViewports(nSvVp, nSvVp ? svVp : nullptr); c->RSSetScissorRects(nSvSc, nSvSc ? svSc : nullptr);
    if (bank) {
        UINT keep[D3D11_1_UAV_SLOT_COUNT]; for (auto& k : keep) k = (UINT)-1;
        UINT nr = 0; for (int i = 0; i < 8; i++) if (cur[i]) nr = i + 1;
        c->OMSetRenderTargetsAndUnorderedAccessViews(nr, cur, curD, nr, D3D11_PS_CS_UAV_REGISTER_COUNT - nr, bank->u + nr, keep);
        c->PSSetShaderResources(0, D3D11_COMMONSHADER_INPUT_RESOURCE_SLOT_COUNT, bank->v[0]); c->VSSetShaderResources(0, D3D11_COMMONSHADER_INPUT_RESOURCE_SLOT_COUNT, bank->v[1]);
        c->CSSetShaderResources(0, D3D11_COMMONSHADER_INPUT_RESOURCE_SLOT_COUNT, bank->v[2]);
        for (auto& st : bank->v) for (auto* v : st) if (v) v->Release();
        for (auto* u : bank->u) if (u) u->Release();
    }
    for (auto* v : cur) if (v) v->Release(); if (curD) curD->Release();
    t_inEmit = false;
    p.Release();
}

// (26/10 g) el pasto del juego (cerca de la camara, hasta T0 = x294) con los mismos estados que las hojas del mod (w290): stencil de la
// base (x290: la pasada del sol con mapa de sombras lo ilumina como al suelo; el VS le apaga la sombra plana) y RT4 sin escribir (y290:
// queda la luz del estadio de la base). Sin esto, bajar x294 dejaba una zona alrededor de la camara con otra sombra y otra luz
void GrassGameStates(ID3D11DeviceContext* c, GrassStScope& s) {
    const bool gb = t_gameGB; t_gameGB = false;
    if (!gb || g_cfg.bypass || !g_dev.dev || g_cfg.live[58][3] < 0.5f || g_cfg.live[290][3] < 0.5f) return;
    const bool baseHere = RecHas(c, &GRec::base);
    const bool st = g_cfg.live[290][0] > 0.5f, rt4 = g_cfg.live[290][1] > 0.5f && baseHere;   // RT4 solo con la base ya debajo
    ID3D11ShaderResourceView* r4 = BaseRT4ForBlades(c, baseHere);   // (11/11 j) y290 = 0: la luz del estadio de la base para escribir en RT4
    ID3D11ShaderResourceView* sv = SunVisForBlades();   // (12/11 23:45) w447: sombra del sol del cuadro anterior (t48)
    const bool sw = SwOn();   // (09/12 wn91iz) w447 v2
    // (15/12 tc7k1c, Agustin: "quiero arreglar ese corte", "y lo demas se tiene que arreglar") COPIA DEL SUELO TAMBIEN EN EL PASTO DEL JUEGO.
    // Las hojas del mod toman el color del suelo ya dibujado (cal, franjas, desgaste; x291 / y330) y el pasto del juego no: en w107 = 7 salia
    // magenta (sin copia) y en la vista 4 verde puro, una franja de otro tono entre el pasto del mod de cerca y el de lejos. Si en esta
    // grabacion la emision del mod ya copio el suelo (antes de cualquier hoja), el pasto del juego usa esa misma copia (t10) y el VS lo marca
    // (b12 y = 1 -> o8.w + 8, como las del mod). Sin esa copia en esta grabacion, como antes. x291 = 0 apaga las dos
    ID3D11ShaderResourceView* gnd = nullptr;
    if (g_cfg.live[291][0] > 0.5f && baseHere && RecHas(c, &GRec::snap0)) { std::lock_guard<std::mutex> lk(s_bsMx); if (s_hyDev == g_dev.dev && s_r0Srv && !s_r0Failed) { gnd = s_r0Srv; gnd->AddRef(); } }
    if (!st && !rt4 && !r4 && !sv && !sw && !gnd) return;
    c->OMGetDepthStencilState(&s.dss, &s.ref); c->OMGetBlendState(&s.bs, s.bf, &s.bm); s.on = true;
    if (sw) SwBindSave(c, s);
    if (r4) { c->PSGetShaderResources(44, 1, &s.t44); c->PSSetShaderResources(44, 1, &r4); r4->Release(); s.t44Set = true; s_r4Binds++; }
    if (sv) { c->PSGetShaderResources(48, 1, &s.t48); c->PSSetShaderResources(48, 1, &sv); sv->Release(); s.t48Set = true; s_svBinds++; }
    bool stOk = false;
    if (st) {
        ID3D11DepthStencilState* bD = nullptr; UINT bR = 0; bool have = false;
        { std::lock_guard<std::mutex> lk(s_bsMx); if (s_baseDssOk && s_hyDev == g_dev.dev) { bD = s_baseDss; bR = s_baseSref; if (bD) bD->AddRef(); have = true; } }
        if (have && StencilDiffers(s.dss, s.ref, bD, bR)) if (ID3D11DepthStencilState* h = BladeDSS(s.dss, bD)) {
            ID3D11Buffer* fl = nullptr;
            { std::lock_guard<std::mutex> lk(s_bsMx);
              if (s_hyDev != g_dev.dev) { HyDropLocked(); s_hyDev = g_dev.dev; }
              if (!s_ggCb) { const float one[4] = { 1.f, 0.f, 0.f, 0.f }; D3D11_BUFFER_DESC bd = {}; bd.ByteWidth = 16; bd.Usage = D3D11_USAGE_IMMUTABLE; bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
                  D3D11_SUBRESOURCE_DATA sd = { one, 0, 0 }; g_dev.dev->CreateBuffer(&bd, &sd, &s_ggCb); }
              fl = s_ggCb; if (fl) fl->AddRef(); }
            if (fl) {   // sin la marca el VS dejaria la sombra plana encima del mapa de sombras: no se cambia el stencil
                c->VSGetConstantBuffers(12, 1, &s.vsB12); c->VSSetConstantBuffers(12, 1, &fl); fl->Release(); s.b12 = true;
                c->OMSetDepthStencilState(h, bR); stOk = true;
            }
            h->Release();
        }
        if (bD) bD->Release();
    }
    bool gndOn = false;
    if (gnd) {   // (15/12 tc7k1c) copia del suelo (t10) y b12 con y = 1 (x = 1 si ademas va con el stencil de la base)
        ID3D11Buffer* fk = nullptr;
        { std::lock_guard<std::mutex> lk(s_bsMx);
          const int k = stOk ? 2 : 1;
          if (!s_ggCbK[k]) { const float v[4] = { stOk ? 1.f : 0.f, 1.f, 0.f, 0.f }; D3D11_BUFFER_DESC bd = {}; bd.ByteWidth = 16; bd.Usage = D3D11_USAGE_IMMUTABLE; bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
              D3D11_SUBRESOURCE_DATA sd = { v, 0, 0 }; g_dev.dev->CreateBuffer(&bd, &sd, &s_ggCbK[k]); }
          fk = s_ggCbK[k]; if (fk) fk->AddRef(); }
        if (fk) {
            if (!s.b12) { c->VSGetConstantBuffers(12, 1, &s.vsB12); s.b12 = true; }
            c->VSSetConstantBuffers(12, 1, &fk); fk->Release();
            c->PSGetShaderResources(10, 1, &s.t10); c->PSSetShaderResources(10, 1, &gnd); s.t10Set = true; s_ggGnd++; gndOn = true;
        }
        gnd->Release();
    }
    bool bmOk = false;
    // (15/12 tc7k1c) con la copia del suelo, RT0 como en las hojas del mod (modo 2: el PS ya mezcla, el alfa de RT0 queda el de la base)
    if (rt4 || gndOn) if (ID3D11BlendState* nb = BladeBlend(s.bs, (rt4 ? 1 : 0) | (gndOn ? 2 : 0))) { c->OMSetBlendState(nb, s.bf, s.bm); nb->Release(); bmOk = true; }
    { static std::atomic<int> nLog{0}; if (nLog.fetch_add(1) < 2) Log("pasto tanda 6: pasto del juego con los estados de las hojas: stencil de la base %s, RT4 sin escribir %s", stOk ? "si" : "no", bmOk ? "si" : "no"); }
}
void GrassGameStatesRestore(ID3D11DeviceContext* c, GrassStScope& s) {
    if (!s.on) return;
    c->OMSetDepthStencilState(s.dss, s.ref); c->OMSetBlendState(s.bs, s.bf, s.bm);
    if (s.b12) { c->VSSetConstantBuffers(12, 1, &s.vsB12); if (s.vsB12) s.vsB12->Release(); }
    if (s.t44Set) { c->PSSetShaderResources(44, 1, &s.t44); if (s.t44) s.t44->Release(); }
    if (s.t48Set) { c->PSSetShaderResources(48, 1, &s.t48); if (s.t48) s.t48->Release(); }   // (12/11 23:45) w447
    if (s.t10Set) { c->PSSetShaderResources(10, 1, &s.t10); if (s.t10) s.t10->Release(); }   // (15/12 tc7k1c) copia del suelo
    SwRestore(c, s);   // (09/12 wn91iz) w447 v2
    if (s.dss) s.dss->Release(); if (s.bs) s.bs->Release();
    s = GrassStScope();
}

} // namespace fx
