// PES21 FX (19/12 kwjiz1) - PUENTE DX12, PRUEBA 1: SOMBRA DEL SOL CON TRAZADO DE RAYOS
// Agustin (19/12): "dale una prueba pequena" del puente DX12. El juego sigue en DX11; la DLL abre al lado un dispositivo D3D12 en la
// MISMA placa y comparte con el D3D11 del juego tres recursos y una cerca (fence):
//   - geometria (desde el 19/12 b es una TEXTURA RGBA32F: el D3D11 no abre buffers de D3D12): bytes 0..511 = b2 del G-buffer (m_projectionView) y el
//     sol en el mundo, despues los triangulos en el MUNDO de la pasada de sombras de los jugadores cercanos (hooks.cpp RtShadowTry: salida de vertices del VS del juego)
//   - profundidad R32F: copia de la profundidad del juego (pes_rt_depth_ps)
//   - mascara R8: visibilidad del sol 0..1 que escribe el shader de rayos (src/rt/pes_rtshadow_cs.hlsl) y leen las 5 pasadas del sol (t64)
// Por cuadro: escena de rayos nueva (BLAS de construccion rapida + TLAS de 1 instancia identidad) y un rayo por pixel hacia el centro del sol.
// Sincronizacion: D3D11 Signal(v) -> D3D12 Wait(v), trazado, Signal(v+1) -> D3D11 Wait(v+1).
//   Modo 1: la pasada del sol llega en el contexto inmediato y se traza ahi mismo. Modo 2: llega en una lista diferida y se traza justo antes
//   de que el inmediato la ejecute. Los dos en el MISMO cuadro.
// Pensado para la RTX 4060 de 8 GB de Agustin: tope de 300 000 triangulos, 1 rayo por pixel, ~130 MB de VRAM a 1080p (estimado). Si algo falla
// (sin DXR 1.1, sin dxc, error de D3D12) se apaga sola para toda la sesion y lo dice el log. Apagada por defecto (x800 = 0).
// (22/12 tc7k1c, Agustin: "tenemos que mejorar esos rayos para que funcionen bien" / "y de manera optimizada") VUELTA 2. El log de su partido
// (22/12 16:36 a 17:21) mostro 4.5 % de los cuadros con trazado: el modo 2 comparaba el cuadro con PresentNo ya subido. Y ademas: 173
// dibujos (toda la cancha, 1.2 a 1.4 millones de triangulos) peleando 200 mil lugares por orden de llegada, mascara de un cuadro atras sin
// reproyectar y ruido que cambiaba cada cuadro. Ahora:
//   - MISMO CUADRO: el juego graba las sombras, el G-buffer y el sol en listas distintas (contextos 6 / 9 / 11, 8 / 10 y 3 del catalogo).
//     Lo capturado viaja con su lista (FinishCommandList) y se cuenta recien cuando el inmediato la ejecuta: ese es el orden real de la
//     placa, no PresentNo. Antes de ejecutar la lista que trae la pasada del sol se copia la profundidad, se arma la escena y se traza.
//   - COORDENADAS: los 4 VS de sombra (4ee98934, c6ef0c75, fc4ae056, ad793f52) hacen m_projection x m_viewWorld, y m_viewWorld ya trae la vista de
//     la LUZ: el b2 propio con "identidad" daba puntos en la vista de la luz, no en el mundo (los rayos chocaban contra gente corrida de lugar).
//     Ahora se captura el recorte de la cascada con el b2 del juego puesto y se vuelve al mundo con la inversa de su m_projectionView, copiada en
//     la misma lista (pes_rt_pack_cs). De ahi sale tambien el sol del cuadro (la vista de la luz), sin mezclar cbuffers de cuadros distintos.
//   - LOS CERCANOS: primero cada malla se conocia por su clave (indices + huesos b6) y se elegia por clave. En el partido (22/12 19:28) el juego pone
//     los huesos cada cuadro en otro buffer: cada malla parecia nueva, entraban de 1 a 28 mallas distintas por cuadro y un tercio de los cuadros
//     sin ninguna. Ahora NADA depende de reconocer un dibujo: cada 5 cuadros se lee donde esta el primer triangulo de cada dibujo, con eso se
//     arma la lista de personas (lugar y velocidad) y un GS (pes_rt_gs.hlsli) deja pasar solo los triangulos que estan al lado de las elegidas,
//     todos seguidos en un buffer. La CPU solo descarta los modelos (sin huesos) que no usa ninguna persona elegida.
//   - SOLO DONDE SE NOTA: con la camara abierta (jugadores de menos de ~130 pixeles) no se captura ni se traza; entra de a poco al acercarse.
//   - SIN VIBRACION: un rayo fijo por pixel al centro del sol y la penumbra por filtro segun la distancia al que tapa (pes_rtfilter_cs).
//   800 (ini): x = 1 prende, y fuerza 0 = 1, z = 1 vista de prueba (solo los rayos), w miles de triangulos 0 = 300 (max 300)
//   801 (DLL): x = 1 mascara valida, y modo (1 / 2), z ms de GPU del trazado (promedio), w miles de triangulos del ultimo cuadro
//   LUZ DE AMBIENTE CON LOS MISMOS RAYOS (22/12 tc7k1c, Agustin: "tenemos que mejorar la luz lumen hacerla real, acomodar las sombras y la luz
//   apoyarse de los rayos"): con la escena ya armada, otra pasada a media resolucion mide cuanta luz de ambiente tapan los cuerpos y cuanto sol
//   rebota en ellos (src/rt/pes_rtamb_cs + pes_rtambf_cs); la composicion 619b la lee en t65 (pes_rtamb.hlsli). Si falla se apaga solo esta parte
//   808 (ini): x = 1 prende, y oclusion 0 = 1, z rebote 0 = 1, w rayos por pixel de media resolucion 0 = 4 (max 8)
//   809 (DLL): x fuerza segun el tamano en pantalla (0 = nada este cuadro), y alcance en metros, z ms de GPU, w = 1 con el color de lo que rebota
#include "core.h"
#include <d3d11_4.h>
#include <d3d12.h>
#include <dxgi1_4.h>
#include <atomic>
#include <mutex>
#include <cmath>
#include <cstring>
#include <algorithm>
#include <vector>
#include <unordered_map>
#include <unordered_set>
#ifdef PES_HAVE_RTCS
#include "rtshadow_cs.h"
#include "rtfilter_cs.h"
#include "rtamb_cs.h"
#include "rtambf_cs.h"
#include "rtambf2_cs.h"
#endif

namespace fx {

static const int kRowUser = 800, kRowInfo = 801, kRowAmb = 808, kRowAmbInfo = 809, kRowLod = 881;
static const UINT kSceneBytes = 512;                 // copia del b2 de la pasada del sol al principio del buffer de geometria
static const UINT kPickVerts = 900000;               // 300 000 triangulos (unas 6 personas a ~50 mil cada una): tope para ELEGIR personas
// (23/12) lugar en la salida: medio tope mas, solo para repetir a los elegidos desde las otras cascadas mientras la camara se mueve. Antes el lugar era
// el mismo que el tope: de cerca se llenaba con las personas y la repeticion no entraba nunca (se perdian justo al girar)
static const UINT kMaxVerts = 1350000;
static const UINT kGsMax = 18000000;                  // freno de vertices por el GS entre dos Present. (23/12) el juego graba el cuadro que sigue ANTES del Present: la cuenta puede juntar dos cuadros y con 9 millones se caian mallas al girar ("sin lugar" 300 a 1300)
static const UINT kProbeN = 2048;                    // primeros triangulos de los dibujos (3 vertices cada uno)
static const UINT kZeroBytes = 1u << 20;             // buffer de ceros para vaciar la salida de vertices
static const int kPeopleMax = 32, kOutMax = 16;      // personas en la lista del GS, y las pegadas que no entran (igual que en pes_rt_gs.hlsli)
// (24/12) MALLAS LIVIANAS (fila 881). En el partido del 23/12 entraban 2 o 3 personas de 22 (unos 60 mil triangulos cada una, tope 300 mil). Ahora cada
// persona lleva un tamano de triangulo en metros (T) que crece con la distancia: el GS junta los triangulos mas chicos que eso (pes_rt_gs.hlsli) y entran todas.
// Medido sin el juego (cuerpo de 192 mil): T 12 mm = 90 mil, 20 mm = 29 mil, 30 mm = 14 mil, 45 mm = 7 mil; huecos en la sombra 0.01 / 0.07 / 0.6 / 2.3 %
static const float kLodMin = 0.003f, kLodMax = 0.045f, kLodOut = 0.060f, kLodTris = 11.6f, kLodPx = 45.0f;   // T minimo y maximo (m), triangulos de una persona = 11.6 / T^2, alto minimo en pixeles
static const UINT kLodGs = 1600000;                  // triangulos que mira el GS por cuadro como mucho (prueba del 23/12 a la noche: 910 mil de mitad, 1.8 millones uno de cada diez cuadros; los 23 que se ven piden 1.5 millones)
static const UINT kPvSlots = 64;                     // matrices de cascada copiadas (una por lista y cascada; anillo)
static const float kPxOff = 70.0f, kPxOn = 100.0f; // alto en pixeles del jugador mas cercano: debajo del primero no hay rayos, arriba del segundo enteros
static const UINT kAllocs = 3;                       // cuadros en vuelo del D3D12
static const UINT kStride = 16;                      // SV_Position float4
static const float kAmbLen = 3.0f;                   // largo de los rayos de ambiente (m): mas lejos ya no es "al lado"
static const float kSunConeTan = 0.0047f;            // radio angular del sol 0.27 grados
float RtSunSize() { const float v = g_cfg.live[894][0]; return v > 0.0f && g_cfg.live[894][3] <= 0.5f ? (std::clamp)(v, 0.25f, 6.0f) : 1.0f; }   // (24/12) x894: tamano del sol para la penumbra, 1 = el real

struct RtConst { UINT dim[2]; float vpXY[2]; float vpWH[2]; float coneTan, maxDist, maxView, k, pad[2]; UINT amb[4]; float ambF[4]; float ext[4]; };
struct RtProbe { UINT slot, pv, verts; int cas; uint64_t key; };
// lo que grabo un contexto (o una lista terminada, o lo que ya ejecuto el inmediato en este cuadro)
struct RtRec { std::vector<RtProbe> p; int calls[3] = {}, caps = 0, sample = -1; bool scene = false, sun = false, pvOk = false; int pvCas = -1; const void* pvB = nullptr; UINT pvOff = 0, pv = 0; ID3D11ShaderResourceView* depth = nullptr; D3D11_VIEWPORT vp{}; UINT w = 0, h = 0;
    bool Empty() const { return p.empty() && !caps && !calls[0] && !calls[1] && !calls[2] && !scene && !sun; }
    void Add(const RtRec& r) { p.insert(p.end(), r.p.begin(), r.p.end()); for (int i = 0; i < 3; i++) calls[i] += r.calls[i]; caps += r.caps; scene |= r.scene; if (r.pvOk) { pvOk = true; pv = r.pv; } } };
struct RtSamp { float p[3]; uint64_t key; UINT verts; };                                    // donde esta un dibujo
struct RtCasSamp { std::vector<RtSamp> v; int frame = -100000; float pv[16] = {}; };         // la ultima lectura completa de cada cascada
struct RtPerson { float p[3] = {}, v[3] = {}, d = 0; UINT verts[3] = {}, n[3] = {}; int cas = 0, f = 0; unsigned mask = 0, h1 = 0, h2 = 0; bool in = false; float T = 0; int vf = -100000; };   // vf = ultimo cuadro en que se vio (o su sombra); h1 / h2 = cascadas de los dos cuadros anteriores
//   // v en metros por cuadro; mask = cascadas de las que se toma

// ---- estado D3D12 (lo usa solo el hilo de dibujo del juego: la pasada del sol en el inmediato o el Present)
static std::atomic<bool> s_failed{false};
static bool s_triedInit = false, s_ready = false;
static HMODULE s_d12dll = nullptr;
static ID3D12Device5* s_d12 = nullptr;
static ID3D12CommandQueue* s_q = nullptr;
static ID3D12CommandAllocator* s_alloc[kAllocs] = {};
static UINT64 s_allocFv[kAllocs] = {};
static int s_allocIx = 0;
static ID3D12GraphicsCommandList4* s_list = nullptr;
static ID3D12Fence* s_fence12 = nullptr;
static ID3D11Fence* s_fence11 = nullptr;
static UINT64 s_fv = 0;
static ID3D12RootSignature* s_rootSig = nullptr;
static ID3D12PipelineState* s_pso = nullptr; static ID3D12PipelineState* s_psoF = nullptr;   // rayo / filtro
static ID3D12DescriptorHeap* s_heap = nullptr;
static UINT s_descInc = 0;
// (19/12 b) el D3D11 del juego NO abre buffers creados en D3D12 (0x80070057): la geometria cruza como textura RGBA32F compartida
// (pes_rt_pack_cs la llena en D3D11) y el D3D12 la copia a su propio buffer s_geo12 (vertices del BLAS + b2 para el shader de rayos)
static const UINT kGeoW = 4096, kGeoRows = (kSceneBytes / 16 + kMaxVerts + kGeoW - 1) / kGeoW;
static ID3D12Resource* s_geo12 = nullptr;
static ID3D12Resource* s_geoTex12 = nullptr; static ID3D11Texture2D* s_geoTex11 = nullptr; static ID3D11UnorderedAccessView* s_geoUAV = nullptr;
static ID3D11ComputeShader* s_packCS = nullptr; static ID3D11Buffer* s_packCB = nullptr; static ID3D11ShaderResourceView* s_soSRV = nullptr;
static ID3D12Resource* s_blas = nullptr; static ID3D12Resource* s_blasScratch = nullptr;
// (26/12 PC) x905 = 1: la malla de los rayos se actualiza (refit) en vez de rearmarse cuando entran los mismos triangulos de las mismas mallas;
// se rearma entera cada kRefitMax cuadros, al cambiar la cantidad o las mallas, y siempre que x905 = 0 (como antes)
static UINT s_blasTris = 0; static int s_blasSel = -1, s_blasAge = 0; static bool s_blasUpd = false; static unsigned s_refits = 0, s_builds = 0; static const int kRefitMax = 8;
static ID3D12Resource* s_tlas = nullptr; static ID3D12Resource* s_tlasScratch = nullptr;
static ID3D12Resource* s_inst = nullptr;
static ID3D12QueryHeap* s_qheap = nullptr; static ID3D12Resource* s_qread = nullptr; static UINT64 s_tsFreq = 0;
// ---- pantalla (se rehace si cambia el tamano)
static UINT s_w = 0, s_h = 0;
static ID3D12Resource* s_depth12 = nullptr; static ID3D11Texture2D* s_depth11 = nullptr; static ID3D11RenderTargetView* s_depthRTV = nullptr;
static ID3D12Resource* s_mask12 = nullptr; static ID3D11Texture2D* s_mask11 = nullptr; static ID3D11ShaderResourceView* s_maskSRV = nullptr; static ID3D11UnorderedAccessView* s_maskUAV = nullptr;
// ---- luz de ambiente con rayos (media resolucion)
static ID3D12PipelineState* s_psoA = nullptr; static ID3D12PipelineState* s_psoAF = nullptr; static ID3D12PipelineState* s_psoAF2 = nullptr; static bool s_ambBar = false, s_ambZero = false; static std::string s_ambFail;
static UINT s_w2 = 0, s_h2 = 0; static ID3D12Resource* s_ambRaw12 = nullptr; static ID3D12Resource* s_amb12 = nullptr; static ID3D11Texture2D* s_amb11 = nullptr;
static ID3D12Resource* s_ambTmp12 = nullptr; static ID3D12Resource* s_ambH12[2] = {}; static ID3D12Resource* s_ambZ12[2] = {}; static ID3D12Resource* s_ambCam12 = nullptr;   // promedio paso 1; luz y 1 / z del cuadro anterior (se alternan); camara de los dos cuadros
static int s_ambPar = 0, s_ambLast = -100; static double s_ambT = 0; static D3D11_VIEWPORT s_ambVp{};   // cual de los dos toca, y cuando y con que recuadro se trazo la ultima vez
static ID3D11ShaderResourceView* s_ambSRV = nullptr; static ID3D11UnorderedAccessView* s_ambUAV = nullptr;
static ID3D12Resource* s_alb12 = nullptr; static ID3D11Texture2D* s_alb11 = nullptr; static ID3D11RenderTargetView* s_albRTV = nullptr; static ID3D11PixelShader* s_albPS = nullptr;
static std::mutex s_gbMx; static ID3D11Resource* s_gbRes[4] = {}; static int s_albIx = -1; static D3D11_SHADER_RESOURCE_VIEW_DESC s_albDesc{};   // las 4 texturas del G-buffer de este cuadro y cual es el albedo (se aprende en la composicion)
static double s_msAmbAcc = 0; static int s_msAmbN = 0; static float s_msAmb = 0; static unsigned s_ambRuns = 0, s_ambLog = 0; static bool s_albUsed = false;
static ID3D12Resource* s_raw12 = nullptr;    // RGBA16F: visibilidad, distancia al que tapa, 1 / z, radio de penumbra en pixeles (solo D3D12)
// ---- D3D11 propio
static ID3D11Buffer* s_so = nullptr;        // triangulos elegidos, en el mundo y seguidos (kMaxVerts x 16)
static ID3D11Buffer* s_zero = nullptr; static ID3D11Buffer* s_ppl[3] = {}; static ID3D11GeometryShader* s_gs[2][2] = {};   // ceros; personas por cascada; GS [solo posicion][con TEXCOORD0]
static ID3D11VertexShader* s_rstVS = nullptr; static ID3D11GeometryShader* s_rstGS = nullptr; static ID3D11Buffer* s_cnt = nullptr; static ID3D11UnorderedAccessView* s_cntUAV = nullptr;
static ID3D11Buffer* s_probe = nullptr;     // primeros triangulos (kProbeN x 48), en el mundo
static ID3D11Buffer* s_probeSt[4] = {};     // lectura de las posiciones, sin esperar a la placa
static ID3D11Buffer* s_scene = nullptr; static ID3D11ShaderResourceView* s_sceneSRV = nullptr;   // copia del b2 del G-buffer (m_projectionView) del cuadro
static ID3D11Buffer* s_pv = nullptr; static ID3D11ShaderResourceView* s_pvSRV = nullptr;         // kPvSlots x 128 bytes: m_projectionView y m_view de cada cascada
static ID3D11VertexShader* s_fsVS = nullptr; static ID3D11PixelShader* s_depthPS = nullptr;
static ID3D11ShaderResourceView* s_neutral = nullptr;   // 1x1 blanca: t64 cuando no hubo trazado
static ID3D11RasterizerState* s_rs = nullptr; static ID3D11DepthStencilState* s_dss = nullptr; static ID3D11BlendState* s_bs = nullptr;
// ---- lo capturado
static std::mutex s_mx;                     // s_rec, s_lists, s_keys, anillo
static std::unordered_map<ID3D11DeviceContext*, RtRec> s_rec;
static std::unordered_map<ID3D11CommandList*, RtRec> s_lists;
static std::unordered_map<uint64_t, unsigned> s_geo;   // por modelo (indices, sin huesos): en que cascadas lo usa una persona elegida. Si no esta, no se sabe: se captura
static UINT s_gsSince = 0, s_gsLast = 0, s_probeHead = 0, s_probeSince = 0, s_pvHead = 0; static bool s_all = false, s_want = true, s_sel = false; static int s_selN = 0, s_people = 0; static UINT s_needVerts = 0; static float s_farSel = 0;
static RtCasSamp s_samp[3]; static std::vector<RtPerson> s_ppls; static int s_sampAsk = -100000, s_cutF = -100000, s_moveF = -100000; static float s_fwdL[3] = {}, s_turn = 0; static bool s_moving = false; static UINT s_wantV = 0; static int s_mvN[2] = {}, s_mvLoss[2] = {}, s_mvRun = 0, s_mvRunMax = 0; static float s_gotK = 1.0f, s_lodK = 1.0f, s_lodNear = 0, s_lodFar = 0; static bool s_lod = false;   // solo el hilo del inmediato
static UINT s_bound = 0, s_expect = 0, s_count = 0, s_cntMin = ~0u, s_cntMax = 0; static bool s_dirty = true; static unsigned s_totEmpty = 0, s_totFull = 0; static int s_full = 0, s_fullF = -100000; static float s_capK = 1.0f; static UINT s_heavy = 0, s_heavyN = 0; static int s_empty = 0, s_samples = 0, s_casN[3] = {};
static std::mutex s_scrMx;                  // recursos de pantalla (EnsureScreen contra el trazado)
static RtRec s_gpu;                         // solo el hilo del inmediato: lo ejecutado desde el ultimo trazado / Present
static bool s_traced = false, s_maskWhite = false;
// lectura: primeros triangulos | cuantos vertices entraron | matrices de cascada | b2 del G-buffer
static const UINT kStR = kProbeN * 3 * kStride, kStPv = kStR + 16, kStScene = kStPv + kPvSlots * 128, kStBytes = kStScene + 512;
struct ProbeRead { std::vector<RtProbe> p; int calls[3] = {}; bool people = false, mov = false; UINT want = 0, exp = 0; float h = 0; int frame = -1; };
static ProbeRead s_pr[4]; static int s_prIx = 0;
static std::atomic<int> s_overflow{0}, s_skip[4];
enum { kFar = 0, kNoScene, kNoTris, kNoScreen, kSameList, kLate, kWhyN };
static int s_why[kWhyN] = {}; static int s_presents = 0; static unsigned s_totFrames = 0, s_totWhy[4] = {}; static std::string s_failTxt;
static int s_mode = 0;
static std::atomic<int> s_sunSeen{-100000};             // ultimo cuadro con pasada del sol: sin sol no se captura nada
static float s_eye[3] = {}, s_eyeL[3] = {}, s_fwd[4] = {}, s_pxScale = 0; static bool s_eyeOk = false;   // camara de hace 1 a 3 cuadros (solo para elegir)
static float s_dtF = 0.0f;   // (26/12) segundos del ultimo cuadro
static float s_k = 0, s_view = 0, s_nearPx = 0, s_mainPV[16] = {}; static int s_seenN = 0; static float s_sunLog[3] = {};
static double s_msAcc = 0; static int s_msN = 0; static float s_msAvg = 0; static int s_runs = 0, s_runsLog = 0; static double s_logT = 0;
static UINT s_lastTris = 0; static unsigned s_totLoss = 0;

static bool SunOn() { return g_cfg.live[kRowUser][0] > 0.5f && !g_cfg.bypass && !s_failed.load(std::memory_order_relaxed); }
static bool AmbOn() { return g_cfg.live[kRowAmb][0] > 0.5f && !g_cfg.bypass && !s_failed.load(std::memory_order_relaxed) && s_ambFail.empty(); }
static bool On() { return SunOn() || AmbOn(); }
static int s_sunLogF = -100000;
static void AmbFail(const char* what, HRESULT hr) { if (s_ambFail.empty()) { s_ambFail = what; Log("rayos: luz de ambiente APAGADA para esta sesion: %s (0x%08x). La sombra del sol sigue", what, (unsigned)hr); } }
bool VramNow(double& useMB, double& budMB);   // revision.cpp
static int s_runF = -100000, s_backF = -100000, s_warm = 0, s_offF = -100000;   // (02/01) ultimo cuadro trazado, cuadro en que volvieron, cuantos faltan para trazar de nuevo, y ultimo cuadro con los rayos apagados (vista original, menu)
static double s_lostT = -1.0; static int s_revive = 0;   // (01/01 tc7k1c) cuando se cayo el dispositivo D3D12 (< 0 = no se cayo) y cuantas veces se volvio a armar
// (02/01 tc7k1c) CAJA NEGRA. Tres caidas del D3D12 el 02/01 (nvlddmkm 13, "MMU Fault" en un shader), las tres a menos de 1 s de volver de la vista original,
// con la memoria de la placa al 94 %. Si vuelve a pasar, el propio D3D12 dice que orden se estaba haciendo y que memoria se quiso leer
static void DredOn() {
    typedef HRESULT (WINAPI *Pfn)(REFIID, void**); Pfn f = s_d12dll ? (Pfn)GetProcAddress(s_d12dll, "D3D12GetDebugInterface") : nullptr;
    ID3D12DeviceRemovedExtendedDataSettings* q = nullptr; if (!f || FAILED(f(__uuidof(ID3D12DeviceRemovedExtendedDataSettings), (void**)&q)) || !q) return;
    q->SetAutoBreadcrumbsEnablement(D3D12_DRED_ENABLEMENT_FORCED_ON); q->SetPageFaultEnablement(D3D12_DRED_ENABLEMENT_FORCED_ON); q->Release();
}
static void DredLog() {
    ID3D12DeviceRemovedExtendedData* q = nullptr; if (!s_d12 || FAILED(s_d12->QueryInterface(__uuidof(ID3D12DeviceRemovedExtendedData), (void**)&q)) || !q) return;
    D3D12_DRED_AUTO_BREADCRUMBS_OUTPUT b{}; D3D12_DRED_PAGE_FAULT_OUTPUT f{};
    if (SUCCEEDED(q->GetAutoBreadcrumbsOutput(&b))) { int n = 0;
        for (const D3D12_AUTO_BREADCRUMB_NODE* k = b.pHeadAutoBreadcrumbNode; k && n < 8; k = k->pNext) { const UINT done = k->pLastBreadcrumbValue ? *k->pLastBreadcrumbValue : 0u; if (!k->BreadcrumbCount || done >= k->BreadcrumbCount) continue;   // 6 = Dispatch, 8 = copia de la geometria, 15 = barrera, 31 = armar la malla
            std::string t; for (UINT i = 0; i < k->BreadcrumbCount && i < 64; i++) { char x[16]; snprintf(x, sizeof x, i == done ? " [%d]" : " %d", (int)k->pCommandHistory[i]); t += x; }
            Log("rayos: caja negra: lista sin terminar \"%ls\", hechas %u de %u ordenes:%s", k->pCommandListDebugNameW ? k->pCommandListDebugNameW : L"?", done, k->BreadcrumbCount, t.c_str()); n++; }
        if (!n) Log("rayos: caja negra: todas las listas figuran terminadas"); }
    if (SUCCEEDED(q->GetPageFaultAllocationOutput(&f))) { std::string t; int n = 0;
        for (const D3D12_DRED_ALLOCATION_NODE* k = f.pHeadExistingAllocationNode; k && n < 12; k = k->pNext, n++) { char x[96]; snprintf(x, sizeof x, " %ls(%d)", k->ObjectNameW ? k->ObjectNameW : L"?", (int)k->AllocationType); t += x; }
        t += " | soltadas hace poco:"; n = 0;
        for (const D3D12_DRED_ALLOCATION_NODE* k = f.pHeadRecentFreedAllocationNode; k && n < 12; k = k->pNext, n++) { char x[96]; snprintf(x, sizeof x, " %ls(%d)", k->ObjectNameW ? k->ObjectNameW : L"?", (int)k->AllocationType); t += x; }
        Log("rayos: caja negra: direccion que fallo 0x%llx; ahi estaba:%s", (unsigned long long)f.PageFaultVA, t.c_str()); }
    Log("rayos: caja negra: %d cuadros desde que volvieron los rayos, %u triangulos", PresentNo() - s_backF, s_lastTris);
    q->Release();
}
static void Fail(const char* what, HRESULT hr) {
    if (s_lostT < 0.0 && s_d12 && s_d12->GetDeviceRemovedReason() != S_OK) { s_lostT = Now(); DredLog(); }
    if (!s_failed.exchange(true)) { s_failTxt = what; Log("rayos: APAGADO para esta sesion: %s (0x%08x)", what, (unsigned)hr); }
    s_ready = false;
}
template<class T> static void SafeRel(T*& p) { if (p) { p->Release(); p = nullptr; } }

static ID3D12Resource* MakeBuffer(UINT64 size, D3D12_HEAP_TYPE heap, D3D12_RESOURCE_STATES st, D3D12_RESOURCE_FLAGS fl, D3D12_HEAP_FLAGS hf = D3D12_HEAP_FLAG_NONE) {
    D3D12_HEAP_PROPERTIES hp{}; hp.Type = heap;
    D3D12_RESOURCE_DESC rd{}; rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER; rd.Width = size; rd.Height = 1; rd.DepthOrArraySize = 1; rd.MipLevels = 1;
    rd.SampleDesc.Count = 1; rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR; rd.Flags = fl;
    ID3D12Resource* r = nullptr;
    HRESULT hr = s_d12->CreateCommittedResource(&hp, hf, &rd, st, nullptr, __uuidof(ID3D12Resource), (void**)&r);
    return SUCCEEDED(hr) ? r : nullptr;
}
// recurso D3D12 compartido -> abierto en el D3D11 del juego
template<class T11> static bool Share(ID3D12Resource* r, T11** out) {
    HANDLE h = nullptr;
    HRESULT hr = s_d12->CreateSharedHandle(r, nullptr, GENERIC_ALL, nullptr, &h);
    if (FAILED(hr) || !h) { Log("rayos: CreateSharedHandle fallo (0x%08x)", (unsigned)hr); return false; }
    ID3D11Device1* d1 = nullptr;
    hr = g_dev.dev->QueryInterface(__uuidof(ID3D11Device1), (void**)&d1);
    if (SUCCEEDED(hr) && d1) { hr = d1->OpenSharedResource1(h, __uuidof(T11), (void**)out); d1->Release(); }
    CloseHandle(h);
    if (FAILED(hr) || !*out) { Log("rayos: el D3D11 del juego no pudo abrir el recurso compartido (0x%08x)", (unsigned)hr); return false; }
    return true;
}
// (21/12) compartir AL REVES. En la PC de Agustin el D3D11 del juego no abre NINGUN recurso creado en D3D12 (buffer el 19/12, textura
// el 20/12: 0x80070057 las dos veces; la cerca compartida si abre). Ahora la textura la crea el D3D11 (SHARED_NTHANDLE | SHARED) y el
// D3D12 la abre con OpenSharedHandle, el camino que usan D3D11On12 y los capturadores. Si el D3D12 la abre sin acceso simultaneo, la
// mascara (UAV en D3D12) lleva barreras explicitas COMMON <-> UNORDERED_ACCESS alrededor del Dispatch (s_maskBar).
static bool s_maskBar = false;
static bool Shared11(const D3D11_TEXTURE2D_DESC& d0, ID3D11Texture2D** out11, ID3D12Resource** out12, const char* what, bool* sim) {
    D3D11_TEXTURE2D_DESC d = d0; d.MiscFlags |= D3D11_RESOURCE_MISC_SHARED_NTHANDLE | D3D11_RESOURCE_MISC_SHARED;
    HRESULT hr = g_dev.dev->CreateTexture2D(&d, nullptr, out11);
    if (FAILED(hr) || !*out11) { Log("rayos: %s: el D3D11 no pudo crear la textura compartida (0x%08x)", what, (unsigned)hr); return false; }
    IDXGIResource1* r1 = nullptr; HANDLE h = nullptr;
    hr = (*out11)->QueryInterface(__uuidof(IDXGIResource1), (void**)&r1);
    if (SUCCEEDED(hr) && r1) { hr = r1->CreateSharedHandle(nullptr, DXGI_SHARED_RESOURCE_READ | DXGI_SHARED_RESOURCE_WRITE, nullptr, &h); r1->Release(); }
    if (FAILED(hr) || !h) { Log("rayos: %s: el D3D11 no pudo dar el handle compartido (0x%08x)", what, (unsigned)hr); SafeRel(*out11); return false; }
    hr = s_d12->OpenSharedHandle(h, __uuidof(ID3D12Resource), (void**)out12);
    CloseHandle(h);
    if (FAILED(hr) || !*out12) { Log("rayos: %s: el D3D12 no pudo abrir la textura del D3D11 (0x%08x)", what, (unsigned)hr); SafeRel(*out11); return false; }
    const D3D12_RESOURCE_DESC rd = (*out12)->GetDesc();
    const bool s = (rd.Flags & D3D12_RESOURCE_FLAG_ALLOW_SIMULTANEOUS_ACCESS) != 0; if (sim) *sim = s;
    Log("rayos: %s compartida al reves (la crea el D3D11, la abre el D3D12): %ux%u, acceso simultaneo %s, flags 0x%x", what, (unsigned)rd.Width, rd.Height, s ? "si" : "NO", (unsigned)rd.Flags);
    return true;
}

static bool InitD3D12() {
#ifndef PES_HAVE_RTCS
    Fail("la DLL se armo sin el shader de rayos (no habia dxc)", E_NOTIMPL); return false;
#else
    if (!g_dev.dev || !g_dev.imm) return false;
    HRESULT hr;
    // misma placa que el juego
    IDXGIDevice* xd = nullptr; IDXGIAdapter* ad = nullptr;
    hr = g_dev.dev->QueryInterface(__uuidof(IDXGIDevice), (void**)&xd);
    if (SUCCEEDED(hr) && xd) { hr = xd->GetAdapter(&ad); xd->Release(); }
    if (FAILED(hr) || !ad) { Fail("no se encontro la placa del juego", hr); return false; }
    DXGI_ADAPTER_DESC adesc{}; ad->GetDesc(&adesc);
    s_d12dll = LoadLibraryW(L"d3d12.dll");
    typedef HRESULT (WINAPI *PfnCreate)(IUnknown*, D3D_FEATURE_LEVEL, REFIID, void**);
    typedef HRESULT (WINAPI *PfnSerialize)(const D3D12_ROOT_SIGNATURE_DESC*, D3D_ROOT_SIGNATURE_VERSION, ID3DBlob**, ID3DBlob**);
    PfnCreate pCreate = s_d12dll ? (PfnCreate)GetProcAddress(s_d12dll, "D3D12CreateDevice") : nullptr;
    PfnSerialize pSerialize = s_d12dll ? (PfnSerialize)GetProcAddress(s_d12dll, "D3D12SerializeRootSignature") : nullptr;
    if (!pCreate || !pSerialize) { ad->Release(); Fail("no hay d3d12.dll", E_FAIL); return false; }
    DredOn();   // antes de crear el dispositivo
    hr = pCreate(ad, D3D_FEATURE_LEVEL_12_0, __uuidof(ID3D12Device5), (void**)&s_d12);
    ad->Release();
    if (FAILED(hr) || !s_d12) { Fail("D3D12CreateDevice", hr); return false; }
    if (s_d12->GetDeviceRemovedReason() != S_OK) { Fail("el D3D12 nuevo vino caido", s_d12->GetDeviceRemovedReason()); return false; }   // (01/01) hay un solo dispositivo por placa: si alguien retiene el viejo, vuelve el mismo
    { const LUID l12 = s_d12->GetAdapterLuid();   // (21/12) misma placa los dos? (si no, nada compartido abre)
      Log("rayos: placa del juego \"%ls\" (LUID %08x:%08x), placa del D3D12 LUID %08x:%08x%s", adesc.Description, (unsigned)adesc.AdapterLuid.HighPart, (unsigned)adesc.AdapterLuid.LowPart,
          (unsigned)l12.HighPart, (unsigned)l12.LowPart, (l12.HighPart == adesc.AdapterLuid.HighPart && l12.LowPart == adesc.AdapterLuid.LowPart) ? "" : "  <<< DISTINTAS"); }
    D3D12_FEATURE_DATA_D3D12_OPTIONS5 o5{};
    if (FAILED(s_d12->CheckFeatureSupport(D3D12_FEATURE_D3D12_OPTIONS5, &o5, sizeof o5)) || o5.RaytracingTier < D3D12_RAYTRACING_TIER_1_1) { Fail("la placa no tiene DXR 1.1 (RayQuery)", E_FAIL); return false; }
    ID3D11Device5* d5 = nullptr;
    if (FAILED(g_dev.dev->QueryInterface(__uuidof(ID3D11Device5), (void**)&d5)) || !d5) { Fail("el D3D11 del juego no tiene ID3D11Device5 (cercas compartidas)", E_NOINTERFACE); return false; }
    // cola, listas, cerca compartida
    D3D12_COMMAND_QUEUE_DESC qd{}; qd.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
    if (FAILED(hr = s_d12->CreateCommandQueue(&qd, __uuidof(ID3D12CommandQueue), (void**)&s_q))) { d5->Release(); Fail("CreateCommandQueue", hr); return false; }
    for (int i = 0; i < (int)kAllocs; i++) if (FAILED(hr = s_d12->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, __uuidof(ID3D12CommandAllocator), (void**)&s_alloc[i]))) { d5->Release(); Fail("CreateCommandAllocator", hr); return false; }
    if (FAILED(hr = s_d12->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, s_alloc[0], nullptr, __uuidof(ID3D12GraphicsCommandList4), (void**)&s_list))) { d5->Release(); Fail("CreateCommandList", hr); return false; }
    s_list->Close();
    if (FAILED(hr = s_d12->CreateFence(0, D3D12_FENCE_FLAG_SHARED, __uuidof(ID3D12Fence), (void**)&s_fence12))) { d5->Release(); Fail("CreateFence", hr); return false; }
    { HANDLE h = nullptr; hr = s_d12->CreateSharedHandle(s_fence12, nullptr, GENERIC_ALL, nullptr, &h);
      if (SUCCEEDED(hr) && h) { hr = d5->OpenSharedFence(h, __uuidof(ID3D11Fence), (void**)&s_fence11); CloseHandle(h); } }
    d5->Release();
    if (FAILED(hr) || !s_fence11) { Fail("cerca compartida D3D12 -> D3D11", hr); return false; }
    s_q->GetTimestampFrequency(&s_tsFreq);
    // firma: b0 constantes, t0 escena (raiz), t1 geometria (raiz), tabla t2 profundidad, t3 rayo crudo, t4 albedo, t5 entrada del promedio, t6 / t7 cuadro
    // anterior + u0 mascara, u1 rayo crudo, u2 ambiente crudo, u3 salida del promedio, u4 / u5 para el cuadro que viene; u6 camaras (raiz). Tres juegos de 12: trazados
    // y paso 1, y el paso 2 con los dos cuadros en cada orden
    D3D12_DESCRIPTOR_RANGE rg[2] = {};
    rg[0].RangeType = D3D12_DESCRIPTOR_RANGE_TYPE_SRV; rg[0].NumDescriptors = 6; rg[0].BaseShaderRegister = 2; rg[0].OffsetInDescriptorsFromTableStart = 0;
    rg[1].RangeType = D3D12_DESCRIPTOR_RANGE_TYPE_UAV; rg[1].NumDescriptors = 6; rg[1].BaseShaderRegister = 0; rg[1].OffsetInDescriptorsFromTableStart = 6;
    D3D12_DESCRIPTOR_RANGE rgG{}; rgG.RangeType = D3D12_DESCRIPTOR_RANGE_TYPE_SRV; rgG.NumDescriptors = 1; rgG.BaseShaderRegister = 1;   // (02/01) la geometria va por tabla (lugar 36): con limites, una lectura de mas da 0 y no una falla de la placa
    D3D12_ROOT_PARAMETER rp[5] = {};
    rp[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS; rp[0].Constants.ShaderRegister = 0; rp[0].Constants.Num32BitValues = sizeof(RtConst) / 4;
    rp[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_SRV; rp[1].Descriptor.ShaderRegister = 0;
    rp[2].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE; rp[2].DescriptorTable.NumDescriptorRanges = 1; rp[2].DescriptorTable.pDescriptorRanges = &rgG;
    rp[3].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE; rp[3].DescriptorTable.NumDescriptorRanges = 2; rp[3].DescriptorTable.pDescriptorRanges = rg;
    rp[4].ParameterType = D3D12_ROOT_PARAMETER_TYPE_UAV; rp[4].Descriptor.ShaderRegister = 6;
    for (auto& p : rp) p.ShaderVisibility = D3D12_SHADER_VISIBILITY_ALL;
    D3D12_ROOT_SIGNATURE_DESC rsd{}; rsd.NumParameters = 5; rsd.pParameters = rp;
    ID3DBlob* sig = nullptr; ID3DBlob* err = nullptr;
    hr = pSerialize(&rsd, D3D_ROOT_SIGNATURE_VERSION_1, &sig, &err);
    if (FAILED(hr) || !sig) { if (err) { Log("rayos: firma: %s", (const char*)err->GetBufferPointer()); err->Release(); } Fail("D3D12SerializeRootSignature", hr); return false; }
    hr = s_d12->CreateRootSignature(0, sig->GetBufferPointer(), sig->GetBufferSize(), __uuidof(ID3D12RootSignature), (void**)&s_rootSig); sig->Release(); if (err) err->Release();
    if (FAILED(hr)) { Fail("CreateRootSignature", hr); return false; }
    D3D12_COMPUTE_PIPELINE_STATE_DESC pd{}; pd.pRootSignature = s_rootSig; pd.CS.pShaderBytecode = g_rtShadowCS; pd.CS.BytecodeLength = sizeof(g_rtShadowCS);
    if (FAILED(hr = s_d12->CreateComputePipelineState(&pd, __uuidof(ID3D12PipelineState), (void**)&s_pso))) { Fail("CreateComputePipelineState (shader de rayos sin firmar o invalido)", hr); return false; }
    pd.CS.pShaderBytecode = g_rtFilterCS; pd.CS.BytecodeLength = sizeof(g_rtFilterCS);
    if (FAILED(hr = s_d12->CreateComputePipelineState(&pd, __uuidof(ID3D12PipelineState), (void**)&s_psoF))) { Fail("CreateComputePipelineState (filtro de la penumbra)", hr); return false; }
    pd.CS.pShaderBytecode = g_rtAmbCS; pd.CS.BytecodeLength = sizeof(g_rtAmbCS);
    if (FAILED(hr = s_d12->CreateComputePipelineState(&pd, __uuidof(ID3D12PipelineState), (void**)&s_psoA))) AmbFail("shader de la luz de ambiente", hr);
    pd.CS.pShaderBytecode = g_rtAmbFilterCS; pd.CS.BytecodeLength = sizeof(g_rtAmbFilterCS);
    if (FAILED(hr = s_d12->CreateComputePipelineState(&pd, __uuidof(ID3D12PipelineState), (void**)&s_psoAF))) AmbFail("filtro de la luz de ambiente", hr);
    pd.CS.pShaderBytecode = g_rtAmbFilter2CS; pd.CS.BytecodeLength = sizeof(g_rtAmbFilter2CS);
    if (FAILED(hr = s_d12->CreateComputePipelineState(&pd, __uuidof(ID3D12PipelineState), (void**)&s_psoAF2))) AmbFail("segundo filtro de la luz de ambiente", hr);
    D3D12_DESCRIPTOR_HEAP_DESC hd{}; hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV; hd.NumDescriptors = 37; hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
    if (FAILED(hr = s_d12->CreateDescriptorHeap(&hd, __uuidof(ID3D12DescriptorHeap), (void**)&s_heap))) { Fail("CreateDescriptorHeap", hr); return false; }
    s_descInc = s_d12->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
    // geometria compartida
    s_geo12 = MakeBuffer((UINT64)kGeoW * kGeoRows * 16, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_FLAG_NONE);
    if (!s_geo12) { Fail("buffer de geometria D3D12", E_OUTOFMEMORY); return false; }
    { D3D12_SHADER_RESOURCE_VIEW_DESC v{}; v.Format = DXGI_FORMAT_R32_TYPELESS; v.ViewDimension = D3D12_SRV_DIMENSION_BUFFER; v.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING; v.Buffer.NumElements = kGeoW * kGeoRows * 4; v.Buffer.Flags = D3D12_BUFFER_SRV_FLAG_RAW;
      D3D12_CPU_DESCRIPTOR_HANDLE h = s_heap->GetCPUDescriptorHandleForHeapStart(); h.ptr += (SIZE_T)36 * s_descInc; s_d12->CreateShaderResourceView(s_geo12, &v, h); }
    { D3D12_HEAP_PROPERTIES hp{}; hp.Type = D3D12_HEAP_TYPE_DEFAULT;
      D3D12_RESOURCE_DESC rd{}; rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D; rd.Width = kGeoW; rd.Height = kGeoRows; rd.DepthOrArraySize = 1; rd.MipLevels = 1;
      rd.SampleDesc.Count = 1; rd.Layout = D3D12_TEXTURE_LAYOUT_UNKNOWN; rd.Format = DXGI_FORMAT_R32G32B32A32_FLOAT;
      rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS | D3D12_RESOURCE_FLAG_ALLOW_SIMULTANEOUS_ACCESS;
      D3D11_TEXTURE2D_DESC td{}; td.Width = kGeoW; td.Height = kGeoRows; td.MipLevels = 1; td.ArraySize = 1; td.Format = DXGI_FORMAT_R32G32B32A32_FLOAT;
      td.SampleDesc.Count = 1; td.Usage = D3D11_USAGE_DEFAULT; td.BindFlags = D3D11_BIND_UNORDERED_ACCESS | D3D11_BIND_SHADER_RESOURCE;
      bool ok = Shared11(td, &s_geoTex11, &s_geoTex12, "textura de geometria", nullptr);   // (21/12) primero al reves
      if (!ok) {   // como antes: la crea el D3D12
          hr = s_d12->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_SHARED, &rd, D3D12_RESOURCE_STATE_COMMON, nullptr, __uuidof(ID3D12Resource), (void**)&s_geoTex12);
          ok = SUCCEEDED(hr) && Share(s_geoTex12, &s_geoTex11);
      }
      if (!ok || FAILED(hr = g_dev.dev->CreateUnorderedAccessView(s_geoTex11, nullptr, &s_geoUAV))) { Fail("textura de geometria compartida", hr); return false; }
      const float g0[4] = {}; g_dev.imm->ClearUnorderedAccessViewFloat(s_geoUAV, g0); }   // (02/01) nace en cero
    // escena de rayos: tamanos para el tope de triangulos
    D3D12_RAYTRACING_GEOMETRY_DESC gd{}; gd.Type = D3D12_RAYTRACING_GEOMETRY_TYPE_TRIANGLES; gd.Flags = D3D12_RAYTRACING_GEOMETRY_FLAG_OPAQUE;
    gd.Triangles.VertexFormat = DXGI_FORMAT_R32G32B32_FLOAT; gd.Triangles.VertexCount = kMaxVerts; gd.Triangles.VertexBuffer.StrideInBytes = kStride;
    gd.Triangles.VertexBuffer.StartAddress = s_geo12->GetGPUVirtualAddress() + kSceneBytes;
    D3D12_BUILD_RAYTRACING_ACCELERATION_STRUCTURE_INPUTS bi{}; bi.Type = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL;
    bi.Flags = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_BUILD_FLAG_PREFER_FAST_BUILD | D3D12_RAYTRACING_ACCELERATION_STRUCTURE_BUILD_FLAG_ALLOW_UPDATE; bi.NumDescs = 1; bi.DescsLayout = D3D12_ELEMENTS_LAYOUT_ARRAY; bi.pGeometryDescs = &gd;
    D3D12_RAYTRACING_ACCELERATION_STRUCTURE_PREBUILD_INFO pb{}; s_d12->GetRaytracingAccelerationStructurePrebuildInfo(&bi, &pb);   // (26/12) con ALLOW_UPDATE: el tamano sirve para las dos formas
    // (02/01) el tamano solo vale para las mismas opciones con que se arma: con x905 = 0 se arma SIN actualizacion y podia pedir mas lugar que el reservado (escribir afuera = falla de la placa)
    { D3D12_RAYTRACING_ACCELERATION_STRUCTURE_PREBUILD_INFO p2{}; const auto fl = bi.Flags; bi.Flags = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_BUILD_FLAG_PREFER_FAST_BUILD; s_d12->GetRaytracingAccelerationStructurePrebuildInfo(&bi, &p2); bi.Flags = fl;
      Log("rayos: malla %llu / %llu bytes con actualizacion, %llu / %llu sin", (unsigned long long)pb.ResultDataMaxSizeInBytes, (unsigned long long)pb.ScratchDataSizeInBytes, (unsigned long long)p2.ResultDataMaxSizeInBytes, (unsigned long long)p2.ScratchDataSizeInBytes);
      pb.ResultDataMaxSizeInBytes = (std::max)(pb.ResultDataMaxSizeInBytes, p2.ResultDataMaxSizeInBytes); pb.ScratchDataSizeInBytes = (std::max)(pb.ScratchDataSizeInBytes, p2.ScratchDataSizeInBytes); }
    pb.ScratchDataSizeInBytes = (std::max)(pb.ScratchDataSizeInBytes, pb.UpdateScratchDataSizeInBytes); s_blasUpd = false; s_blasTris = 0;
    s_blas = MakeBuffer(pb.ResultDataMaxSizeInBytes, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_RAYTRACING_ACCELERATION_STRUCTURE, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
    s_blasScratch = MakeBuffer(pb.ScratchDataSizeInBytes, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
    const UINT64 blasMB = (pb.ResultDataMaxSizeInBytes + pb.ScratchDataSizeInBytes) >> 20;
    D3D12_BUILD_RAYTRACING_ACCELERATION_STRUCTURE_INPUTS ti{}; ti.Type = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL;
    ti.Flags = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_BUILD_FLAG_PREFER_FAST_TRACE; ti.NumDescs = 1; ti.DescsLayout = D3D12_ELEMENTS_LAYOUT_ARRAY;
    D3D12_RAYTRACING_ACCELERATION_STRUCTURE_PREBUILD_INFO pt{}; s_d12->GetRaytracingAccelerationStructurePrebuildInfo(&ti, &pt);
    s_tlas = MakeBuffer(pt.ResultDataMaxSizeInBytes, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_RAYTRACING_ACCELERATION_STRUCTURE, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
    s_tlasScratch = MakeBuffer(pt.ScratchDataSizeInBytes, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
    s_inst = MakeBuffer(sizeof(D3D12_RAYTRACING_INSTANCE_DESC), D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ, D3D12_RESOURCE_FLAG_NONE);
    if (!s_blas || !s_blasScratch || !s_tlas || !s_tlasScratch || !s_inst) { Fail("memoria de la escena de rayos", E_OUTOFMEMORY); return false; }
    s_list->SetName(L"jugadores"); s_geo12->SetName(L"geometria"); s_blas->SetName(L"malla"); s_blasScratch->SetName(L"malla_trabajo"); s_tlas->SetName(L"escena"); s_tlasScratch->SetName(L"escena_trabajo"); s_inst->SetName(L"instancia");
    s_geoTex12->SetName(L"geometria_compartida");
    { D3D12_RAYTRACING_INSTANCE_DESC id{}; id.Transform[0][0] = id.Transform[1][1] = id.Transform[2][2] = 1.0f; id.InstanceMask = 0xFF;
      id.Flags = D3D12_RAYTRACING_INSTANCE_FLAG_TRIANGLE_CULL_DISABLE | D3D12_RAYTRACING_INSTANCE_FLAG_FORCE_OPAQUE; id.AccelerationStructure = s_blas->GetGPUVirtualAddress();
      void* p = nullptr; D3D12_RANGE nr{ 0, 0 };
      if (FAILED(s_inst->Map(0, &nr, &p)) || !p) { Fail("Map de la instancia", E_FAIL); return false; }
      memcpy(p, &id, sizeof id); s_inst->Unmap(0, nullptr); }
    D3D12_QUERY_HEAP_DESC qh{}; qh.Type = D3D12_QUERY_HEAP_TYPE_TIMESTAMP; qh.Count = kAllocs * 3;
    if (FAILED(s_d12->CreateQueryHeap(&qh, __uuidof(ID3D12QueryHeap), (void**)&s_qheap))) s_qheap = nullptr;
    s_qread = MakeBuffer(kAllocs * 3 * sizeof(UINT64), D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_FLAG_NONE);
    // D3D11 propio: destino de la salida de vertices, matrices de cascada, copia de profundidad
    D3D11_BUFFER_DESC bd{}; bd.ByteWidth = kMaxVerts * kStride; bd.Usage = D3D11_USAGE_DEFAULT; bd.BindFlags = D3D11_BIND_STREAM_OUTPUT;
    bd.BindFlags = D3D11_BIND_STREAM_OUTPUT | D3D11_BIND_SHADER_RESOURCE;   // (19/12 b) + lectura del empaquetador
    if (FAILED(hr = g_dev.dev->CreateBuffer(&bd, nullptr, &s_so))) { Fail("buffer de salida de vertices", hr); return false; }
    { D3D11_SHADER_RESOURCE_VIEW_DESC sv{}; sv.Format = DXGI_FORMAT_R32G32B32A32_FLOAT; sv.ViewDimension = D3D11_SRV_DIMENSION_BUFFER; sv.Buffer.FirstElement = 0; sv.Buffer.NumElements = kMaxVerts;
      if (FAILED(hr = g_dev.dev->CreateShaderResourceView(s_so, &sv, &s_soSRV))) { Fail("vista del buffer de salida de vertices", hr); return false; }
      D3D11_BUFFER_DESC pc{}; pc.ByteWidth = 16; pc.Usage = D3D11_USAGE_DEFAULT; pc.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
      if (FAILED(hr = g_dev.dev->CreateBuffer(&pc, nullptr, &s_packCB))) { Fail("cbuffer del empaquetador", hr); return false; }
      ID3DBlob* cb = CompileNamedShader(L"pes_rt_pack_cs.hlsl", "cs_5_0");
      if (cb) { g_dev.dev->CreateComputeShader(cb->GetBufferPointer(), cb->GetBufferSize(), nullptr, &s_packCS); cb->Release(); }
      if (!s_packCS) { Fail("pes_rt_pack_cs no compilo", E_FAIL); return false; }
      // cuantos vertices entraron, ceros, personas y los GS
      D3D11_BUFFER_DESC cb1{}; cb1.ByteWidth = 16; cb1.Usage = D3D11_USAGE_DEFAULT; cb1.BindFlags = D3D11_BIND_UNORDERED_ACCESS; D3D11_UNORDERED_ACCESS_VIEW_DESC ud{}; ud.Format = DXGI_FORMAT_R32_UINT; ud.ViewDimension = D3D11_UAV_DIMENSION_BUFFER; ud.Buffer.NumElements = 4;
      const UINT c0[4] = {}; D3D11_SUBRESOURCE_DATA ci{}; ci.pSysMem = c0;   // (02/01) en cero: si un cuadro no llega a escribir la cuenta, no se lee basura
      if (FAILED(hr = g_dev.dev->CreateBuffer(&cb1, &ci, &s_cnt)) || FAILED(hr = g_dev.dev->CreateUnorderedAccessView(s_cnt, &ud, &s_cntUAV))) { Fail("cuenta de vertices", hr); return false; }
      std::vector<uint8_t> z(kZeroBytes, 0); D3D11_SUBRESOURCE_DATA zd{}; zd.pSysMem = z.data(); D3D11_BUFFER_DESC zb{}; zb.ByteWidth = kZeroBytes; zb.Usage = D3D11_USAGE_IMMUTABLE; zb.BindFlags = D3D11_BIND_VERTEX_BUFFER;
      if (FAILED(hr = g_dev.dev->CreateBuffer(&zb, &zd, &s_zero))) { Fail("buffer de ceros", hr); return false; }
      pc.ByteWidth = 16 + (kPeopleMax + kOutMax) * 16 + kPeopleMax * 4; for (auto*& b : s_ppl) if (FAILED(hr = g_dev.dev->CreateBuffer(&pc, &zd, &b))) { Fail("cbuffer de las personas", hr); return false; }
      static const wchar_t* kGs[2][2] = { { L"pes_rt_e0_gs.hlsl", L"pes_rt_e1_gs.hlsl" }, { L"pes_rt_p0_gs.hlsl", L"pes_rt_p1_gs.hlsl" } }; const D3D11_SO_DECLARATION_ENTRY so = { 0, "WPOS", 0, 0, 4, 0 }; const UINT st = kStride;
      for (int i = 0; i < 4; i++) if (ID3DBlob* g = CompileNamedShader(kGs[i >> 1][i & 1], "gs_5_0")) { hr = g_dev.dev->CreateGeometryShaderWithStreamOutput(g->GetBufferPointer(), g->GetBufferSize(), &so, 1, &st, 1, D3D11_SO_NO_RASTERIZED_STREAM, nullptr, &s_gs[i >> 1][i & 1]); g->Release(); if (FAILED(hr)) break; }
      if (ID3DBlob* v = CompileNamedShader(L"pes_rt_reset_vs.hlsl", "vs_5_0")) { g_dev.dev->CreateVertexShader(v->GetBufferPointer(), v->GetBufferSize(), nullptr, &s_rstVS);
          g_dev.dev->CreateGeometryShaderWithStreamOutput(v->GetBufferPointer(), v->GetBufferSize(), &so, 1, &st, 1, D3D11_SO_NO_RASTERIZED_STREAM, nullptr, &s_rstGS); v->Release(); }
      if (!s_gs[0][0] || !s_gs[0][1] || !s_gs[1][0] || !s_gs[1][1] || !s_rstVS || !s_rstGS) { Fail("los GS de los rayos (pes_rt_e0 / e1 / p0 / p1 _gs, pes_rt_reset_vs) no se pudieron armar", hr); return false; } }
    // primeros triangulos (posicion de las mallas que no entran) y sus copias de lectura; b2 del G-buffer
    { D3D11_BUFFER_DESC pb1{}; pb1.ByteWidth = kProbeN * 3 * kStride; pb1.Usage = D3D11_USAGE_DEFAULT; pb1.BindFlags = D3D11_BIND_STREAM_OUTPUT;
      if (FAILED(hr = g_dev.dev->CreateBuffer(&pb1, nullptr, &s_probe))) { Fail("buffer de posiciones", hr); return false; }
      pb1.ByteWidth = kStBytes; pb1.Usage = D3D11_USAGE_STAGING; pb1.BindFlags = 0; pb1.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
      const std::vector<unsigned char> z0(kStBytes, 0); D3D11_SUBRESOURCE_DATA zi{}; zi.pSysMem = z0.data();   // (02/01) en cero: la primera lectura traia lo que habia en esa memoria
      for (auto*& b : s_probeSt) if (FAILED(hr = g_dev.dev->CreateBuffer(&pb1, &zi, &b))) { Fail("lectura de posiciones", hr); return false; }
      D3D11_BUFFER_DESC sb{}; sb.ByteWidth = kSceneBytes; sb.Usage = D3D11_USAGE_DEFAULT; sb.BindFlags = D3D11_BIND_SHADER_RESOURCE;
      D3D11_SHADER_RESOURCE_VIEW_DESC sv{}; sv.Format = DXGI_FORMAT_R32G32B32A32_FLOAT; sv.ViewDimension = D3D11_SRV_DIMENSION_BUFFER; sv.Buffer.NumElements = kSceneBytes / 16;
      if (FAILED(hr = g_dev.dev->CreateBuffer(&sb, nullptr, &s_scene)) || FAILED(hr = g_dev.dev->CreateShaderResourceView(s_scene, &sv, &s_sceneSRV))) { Fail("copia de la camara", hr); return false; }
      sb.ByteWidth = kPvSlots * 128; sv.Buffer.NumElements = kPvSlots * 8;
      if (FAILED(hr = g_dev.dev->CreateBuffer(&sb, nullptr, &s_pv)) || FAILED(hr = g_dev.dev->CreateShaderResourceView(s_pv, &sv, &s_pvSRV))) { Fail("matrices de cascada", hr); return false; } }
    ID3DBlob* vb = CompileNamedShader(L"pes_fs_vs.hlsl", "vs_5_0"); ID3DBlob* pbz = CompileNamedShader(L"pes_rt_depth_ps.hlsl", "ps_5_0");
    if (vb) { g_dev.dev->CreateVertexShader(vb->GetBufferPointer(), vb->GetBufferSize(), nullptr, &s_fsVS); vb->Release(); }
    if (pbz) { g_dev.dev->CreatePixelShader(pbz->GetBufferPointer(), pbz->GetBufferSize(), nullptr, &s_depthPS); pbz->Release(); }
    if (ID3DBlob* pa = CompileNamedShader(L"pes_rt_albedo_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(pa->GetBufferPointer(), pa->GetBufferSize(), nullptr, &s_albPS); pa->Release(); }   // sin el: rebote de color neutro
    if (!s_fsVS || !s_depthPS) { Fail("pes_fs_vs / pes_rt_depth_ps no compilaron", E_FAIL); return false; }
    { D3D11_RASTERIZER_DESC rd{}; rd.FillMode = D3D11_FILL_SOLID; rd.CullMode = D3D11_CULL_NONE; rd.DepthClipEnable = TRUE; g_dev.dev->CreateRasterizerState(&rd, &s_rs);
      D3D11_DEPTH_STENCIL_DESC dd{}; dd.DepthEnable = FALSE; dd.StencilEnable = FALSE; g_dev.dev->CreateDepthStencilState(&dd, &s_dss);
      D3D11_BLEND_DESC bld{}; bld.RenderTarget[0].RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_ALL; g_dev.dev->CreateBlendState(&bld, &s_bs);
      D3D11_TEXTURE2D_DESC td{}; td.Width = td.Height = 1; td.MipLevels = 1; td.ArraySize = 1; td.Format = DXGI_FORMAT_R8_UNORM; td.SampleDesc.Count = 1;
      td.Usage = D3D11_USAGE_IMMUTABLE; td.BindFlags = D3D11_BIND_SHADER_RESOURCE; const uint8_t one[4] = { 255, 255, 255, 255 };
      D3D11_SUBRESOURCE_DATA sd{}; sd.pSysMem = one; sd.SysMemPitch = 4; ID3D11Texture2D* t = nullptr;
      if (SUCCEEDED(g_dev.dev->CreateTexture2D(&td, &sd, &t)) && t) { g_dev.dev->CreateShaderResourceView(t, nullptr, &s_neutral); t->Release(); } }
    if (!s_rs || !s_dss || !s_bs || !s_neutral) { Fail("estados D3D11", E_FAIL); return false; }
    Log("rayos: puente DX12 listo en %ls (DXR tier %d): geometria compartida %llu MB, escena de rayos %llu MB, tope %u triangulos",
        adesc.Description, (int)o5.RaytracingTier, (unsigned long long)(((UINT64)kGeoW * kGeoRows * 16) >> 20), (unsigned long long)blasMB, kMaxVerts / 3);
    s_ready = true;
    return true;
#endif
}

static bool EnsureScreen(UINT w, UINT h) {
    if (s_depth12 && s_w == w && s_h == h) return true;
    // cambio de tamano: esperar a que el D3D12 termine con los viejos
    if (s_fence12 && s_fence12->GetCompletedValue() < s_fv) {
        HANDLE ev = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        if (ev) { s_fence12->SetEventOnCompletion(s_fv, ev); WaitForSingleObject(ev, 500); CloseHandle(ev); }
        if (s_fence12->GetCompletedValue() < s_fv) return false;   // (02/01) la placa todavia los usa: no se sueltan, se prueba en el cuadro que viene
    }
    SafeRel(s_depthRTV); SafeRel(s_depth11); SafeRel(s_depth12); SafeRel(s_maskSRV); SafeRel(s_maskUAV); SafeRel(s_mask11); SafeRel(s_mask12); SafeRel(s_raw12);
    SafeRel(s_ambRaw12); SafeRel(s_ambTmp12); for (int i = 0; i < 2; i++) { SafeRel(s_ambH12[i]); SafeRel(s_ambZ12[i]); } s_ambLast = -100; SafeRel(s_ambSRV); SafeRel(s_ambUAV); SafeRel(s_amb11); SafeRel(s_amb12); SafeRel(s_albRTV); SafeRel(s_alb11); SafeRel(s_alb12);
    s_w = s_h = 0;
    D3D12_HEAP_PROPERTIES hp{}; hp.Type = D3D12_HEAP_TYPE_DEFAULT;
    D3D12_RESOURCE_DESC rd{}; rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D; rd.Width = w; rd.Height = h; rd.DepthOrArraySize = 1; rd.MipLevels = 1;
    rd.SampleDesc.Count = 1; rd.Layout = D3D12_TEXTURE_LAYOUT_UNKNOWN;
    rd.Format = DXGI_FORMAT_R32_FLOAT; rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET | D3D12_RESOURCE_FLAG_ALLOW_SIMULTANEOUS_ACCESS;
    // (21/12) primero al reves (la crea el D3D11); si falla, como antes (la crea el D3D12)
    D3D11_TEXTURE2D_DESC td{}; td.Width = w; td.Height = h; td.MipLevels = 1; td.ArraySize = 1; td.SampleDesc.Count = 1; td.Usage = D3D11_USAGE_DEFAULT;
    td.Format = DXGI_FORMAT_R32_FLOAT; td.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
    HRESULT hr = S_OK;
    bool ok = Shared11(td, &s_depth11, &s_depth12, "profundidad", nullptr);
    if (!ok) { hr = s_d12->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_SHARED, &rd, D3D12_RESOURCE_STATE_COMMON, nullptr, __uuidof(ID3D12Resource), (void**)&s_depth12);
               ok = SUCCEEDED(hr) && Share(s_depth12, &s_depth11); }
    if (!ok || FAILED(g_dev.dev->CreateRenderTargetView(s_depth11, nullptr, &s_depthRTV))) { Fail("profundidad compartida", hr); return false; }
    rd.Format = DXGI_FORMAT_R8G8_UNORM; rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS | D3D12_RESOURCE_FLAG_ALLOW_SIMULTANEOUS_ACCESS;
    td.Format = DXGI_FORMAT_R8G8_UNORM; td.BindFlags = D3D11_BIND_UNORDERED_ACCESS | D3D11_BIND_SHADER_RESOURCE;
    bool sim = true;
    ok = Shared11(td, &s_mask11, &s_mask12, "mascara", &sim);
    if (!ok) { sim = true; hr = s_d12->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_SHARED, &rd, D3D12_RESOURCE_STATE_COMMON, nullptr, __uuidof(ID3D12Resource), (void**)&s_mask12);
               ok = SUCCEEDED(hr) && Share(s_mask12, &s_mask11); }
    s_maskBar = !sim;
    if (!ok || FAILED(g_dev.dev->CreateShaderResourceView(s_mask11, nullptr, &s_maskSRV)) || FAILED(g_dev.dev->CreateUnorderedAccessView(s_mask11, nullptr, &s_maskUAV))) { Fail("mascara compartida", hr); return false; }
    s_maskWhite = false;
    rd.Format = DXGI_FORMAT_R16G16B16A16_FLOAT; rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
    if (FAILED(hr = s_d12->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, nullptr, __uuidof(ID3D12Resource), (void**)&s_raw12))) { Fail("textura del rayo crudo", hr); return false; }
    auto H = [](UINT i) { D3D12_CPU_DESCRIPTOR_HANDLE h = s_heap->GetCPUDescriptorHandleForHeapStart(); h.ptr += (SIZE_T)i * s_descInc; return h; };
    auto srv = [&](ID3D12Resource* r, DXGI_FORMAT f, UINT i) { D3D12_SHADER_RESOURCE_VIEW_DESC v{}; v.Format = f; v.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D; v.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING; v.Texture2D.MipLevels = 1; s_d12->CreateShaderResourceView(r, &v, H(i)); };
    auto uav = [&](ID3D12Resource* r, DXGI_FORMAT f, UINT i) { D3D12_UNORDERED_ACCESS_VIEW_DESC v{}; v.Format = f; v.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D; s_d12->CreateUnorderedAccessView(r, nullptr, &v, H(i)); };
    const DXGI_FORMAT kF16 = DXGI_FORMAT_R16G16B16A16_FLOAT, kF32 = DXGI_FORMAT_R32_FLOAT;
    for (UINT b = 0; b < 36; b += 12) {   // los tres juegos: lo comun, y lo de la luz de ambiente vacio
        srv(s_depth12, kF32, b); srv(s_raw12, kF16, b + 1); srv(nullptr, DXGI_FORMAT_R8G8B8A8_UNORM, b + 2); srv(nullptr, kF16, b + 3); srv(nullptr, kF16, b + 4); srv(nullptr, kF32, b + 5);
        uav(s_mask12, DXGI_FORMAT_R8G8_UNORM, b + 6); uav(s_raw12, kF16, b + 7); uav(nullptr, kF16, b + 8); uav(nullptr, kF16, b + 9); uav(nullptr, kF16, b + 10); uav(nullptr, kF32, b + 11); }
    // luz de ambiente: albedo RGBA8 y resultado RGBA16F compartidos, crudo solo D3D12. Si algo falla queda apagada solo esa parte
    s_w2 = (w + 1) / 2; s_h2 = (h + 1) / 2; s_ambZero = false;
    td.Width = s_w2; td.Height = s_h2; rd.Width = s_w2; rd.Height = s_h2;
    if (s_ambFail.empty()) {
        hr = s_d12->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, nullptr, __uuidof(ID3D12Resource), (void**)&s_ambRaw12);
        auto tex = [&](DXGI_FORMAT f, ID3D12Resource** o) { if (FAILED(hr)) return; D3D12_RESOURCE_DESC q = rd; q.Format = f; hr = s_d12->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &q, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, nullptr, __uuidof(ID3D12Resource), (void**)o); };
        tex(kF16, &s_ambTmp12); for (int i = 0; i < 2; i++) { tex(kF16, &s_ambH12[i]); tex(kF32, &s_ambZ12[i]); }
        if (!s_ambCam12) s_ambCam12 = MakeBuffer(256, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS); if (!s_ambCam12) hr = E_FAIL;
        td.Format = DXGI_FORMAT_R16G16B16A16_FLOAT; td.BindFlags = D3D11_BIND_UNORDERED_ACCESS | D3D11_BIND_SHADER_RESOURCE; bool simA = true;
        if (FAILED(hr) || !Shared11(td, &s_amb11, &s_amb12, "luz de ambiente", &simA) || FAILED(hr = g_dev.dev->CreateShaderResourceView(s_amb11, nullptr, &s_ambSRV)) || FAILED(hr = g_dev.dev->CreateUnorderedAccessView(s_amb11, nullptr, &s_ambUAV))) AmbFail("texturas de la luz de ambiente", hr);
        else {
            s_ambBar = !simA; srv(s_ambRaw12, kF16, 3); uav(s_ambRaw12, kF16, 8); uav(s_ambTmp12, kF16, 9);
            for (int i = 0; i < 2; i++) { const UINT b = 12u + 12u * i; srv(s_ambTmp12, kF16, b + 3); srv(s_ambH12[1 - i], kF16, b + 4); srv(s_ambZ12[1 - i], kF32, b + 5); uav(s_amb12, kF16, b + 9); uav(s_ambH12[i], kF16, b + 10); uav(s_ambZ12[i], kF32, b + 11); }
            td.Format = DXGI_FORMAT_R8G8B8A8_UNORM; td.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
            if (s_albPS && Shared11(td, &s_alb11, &s_alb12, "albedo", nullptr) && SUCCEEDED(g_dev.dev->CreateRenderTargetView(s_alb11, nullptr, &s_albRTV))) srv(s_alb12, DXGI_FORMAT_R8G8B8A8_UNORM, 2);
            else { SafeRel(s_albRTV); SafeRel(s_alb11); SafeRel(s_alb12); Log("rayos: sin copia del albedo: la luz que rebota lleva un color neutro"); }
        }
    }
    { auto nm = [](ID3D12Resource* x, const wchar_t* n) { if (x) x->SetName(n); }; nm(s_depth12, L"profundidad"); nm(s_mask12, L"mascara"); nm(s_raw12, L"rayo_crudo"); nm(s_ambRaw12, L"ambiente_crudo"); nm(s_ambTmp12, L"ambiente_paso"); nm(s_ambCam12, L"camaras"); nm(s_amb12, L"ambiente"); nm(s_alb12, L"albedo");
      for (int i = 0; i < 2; i++) { nm(s_ambH12[i], L"ambiente_antes"); nm(s_ambZ12[i], L"ambiente_antes_z"); } }
    s_w = w; s_h = h;
    Log("rayos: pantalla %ux%u (profundidad R32F + mascara RG8 compartidas + rayo crudo RGBA16F, %u MB; luz de ambiente %ux%u, %u MB)", w, h, (unsigned)(((UINT64)w * h * 14) >> 20), s_w2, s_h2, (unsigned)(((UINT64)s_w2 * s_h2 * 52) >> 20));
    return true;
}

// D3D11 (contexto inmediato): avisar al D3D12, trazar, y que el D3D11 espere el resultado
static bool s_ambTimed[kAllocs] = {};
// (02/01) los rayos estuvieron parados (vista original, menu, nadie cerca) y con la placa llena Windows pudo sacar su memoria. Antes de volver a usarla se pide
// que este TODA de nuevo en la placa (MakeResident espera a que este); el Evict de despues solo devuelve la cuenta a como estaba. false = no hay lugar
static bool BackResident() {
    ID3D12Pageable* a[24]; UINT n = 0; auto add = [&](ID3D12Pageable* p) { if (p && n < 24) a[n++] = p; };
    add(s_geo12); add(s_geoTex12); add(s_blas); add(s_blasScratch); add(s_tlas); add(s_tlasScratch); add(s_inst); add(s_qread); add(s_heap); add(s_depth12); add(s_mask12); add(s_raw12);
    add(s_ambRaw12); add(s_ambTmp12); add(s_ambCam12); add(s_amb12); add(s_alb12); for (int i = 0; i < 2; i++) { add(s_ambH12[i]); add(s_ambZ12[i]); }
    const HRESULT hr = s_d12->MakeResident(n, a);
    if (FAILED(hr)) { static int said = 0; if (said++ < 3) Log("rayos: MakeResident 0x%08x", (unsigned)hr); return hr != E_OUTOFMEMORY && s_d12->GetDeviceRemovedReason() == S_OK; }   // solo sin lugar se espera; otro error no frena los rayos
    s_d12->Evict(n, a); return true;
}
static bool RunTrace(UINT verts, const D3D11_VIEWPORT& vp, bool sun, bool amb) {
    UINT tris = (std::min)(verts, kMaxVerts) / 3;
    if (!tris || !s_w) return false;
    const int gap = PresentNo() - s_runF; static int s_noRoomF = -100000;
    if (gap > 10) {
        if (PresentNo() - s_noRoomF < 60) return false;
        if (!BackResident()) { if (s_d12->GetDeviceRemovedReason() != S_OK) { Fail("el dispositivo D3D12 se cayo", s_d12->GetDeviceRemovedReason()); return false; }
            static bool said = false; if (!said) { said = true; Log("rayos: no hay lugar en la placa para volver a trazar, se prueba cada 60 cuadros"); } s_noRoomF = PresentNo(); return false; }
        s_backF = PresentNo(); s_warm = s_offF > s_runF ? 4 : 0; s_blasUpd = false;   // en un corte de camara (nadie cerca un rato) entran en el primer cuadro, sin salto de sombra
        if (gap < 100000 && s_warm) { double u = 0, b = 0; VramNow(u, b); Log("rayos: vuelven despues de %d cuadros parados, placa %.0f de %.0f MB", gap, u, b); } }
    const bool warm = s_warm > 0; if (warm) { s_warm--; sun = amb = false; }   // los primeros cuadros solo arman la escena: nada se traza contra una escena a medio volver
    // lista libre (la del cuadro de hace tres)
    const int ix = s_allocIx; s_allocIx = (ix + 1) % (int)kAllocs;
    static double s_tarde = -1.0;   // desde cuando va atrasada la placa. (02/01) vuelve a -1 tambien si la lista ya estaba lista al llegar: quedaba la hora vieja y el atraso siguiente apagaba los rayos hasta reabrir el juego
    if (s_fence12->GetCompletedValue() >= s_allocFv[ix]) s_tarde = -1.0;
    else {
        HANDLE ev = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        if (ev) { s_fence12->SetEventOnCompletion(s_allocFv[ix], ev);
            DWORD wr = WaitForSingleObject(ev, s_tarde >= 0.0 ? 0 : 200); CloseHandle(ev);
            if (wr != WAIT_OBJECT_0) {   // (01/01) placa muy cargada: este cuadro va sin rayos y se reintenta con la misma lista (antes quedaban apagados hasta reabrir el juego)
                s_allocIx = ix; const double t = Now(); if (s_tarde < 0.0) { s_tarde = t; Log("rayos: la placa va atrasada mas de 200 ms, estos cuadros van sin rayos"); }
                if (s_d12->GetDeviceRemovedReason() != S_OK) Fail("el dispositivo D3D12 se cayo", s_d12->GetDeviceRemovedReason()); else if (t - s_tarde > 5.0) Fail("el trazado anterior no termino en 5 s", E_FAIL);
                return false; }
            s_tarde = -1.0; }
    }
    // tiempo de GPU de la vez anterior con esta lista
    if (s_qread && s_qheap && s_allocFv[ix]) { UINT64* t = nullptr; D3D12_RANGE r{ ix * 3 * sizeof(UINT64), (ix * 3 + 3) * sizeof(UINT64) };
        if (SUCCEEDED(s_qread->Map(0, &r, (void**)&t)) && t) { const UINT64 a = t[ix * 3], b = t[ix * 3 + 1], b2 = t[ix * 3 + 2]; D3D12_RANGE nr{ 0, 0 }; s_qread->Unmap(0, &nr);
            if (b2 > b && s_tsFreq && s_ambTimed[ix]) { s_msAmbAcc += (double)(b2 - b) * 1000.0 / (double)s_tsFreq; s_msAmbN++; }
            if (b > a && s_tsFreq) { s_msAcc += (double)(b - a) * 1000.0 / (double)s_tsFreq; s_msN++; } } }
    HRESULT hr = s_alloc[ix]->Reset(); if (SUCCEEDED(hr)) hr = s_list->Reset(s_alloc[ix], s_pso);
    if (FAILED(hr)) { Fail("Reset de la lista D3D12", hr); return false; }
    ID3D12GraphicsCommandList4* L = s_list;
    if (s_qheap) L->EndQuery(s_qheap, D3D12_QUERY_TYPE_TIMESTAMP, ix * 3);
    {   // (19/12 b) textura compartida -> buffer propio (b2 + vertices), solo las filas usadas
        const UINT rows = (std::min)(kGeoRows, (kSceneBytes / 16 + tris * 3 + kGeoW - 1) / kGeoW);
        D3D12_RESOURCE_BARRIER tb0{}; tb0.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION; tb0.Transition.pResource = s_geo12; tb0.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
        tb0.Transition.StateBefore = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE; tb0.Transition.StateAfter = D3D12_RESOURCE_STATE_COPY_DEST; L->ResourceBarrier(1, &tb0);
        D3D12_TEXTURE_COPY_LOCATION dst{}; dst.pResource = s_geo12; dst.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        dst.PlacedFootprint.Offset = 0; dst.PlacedFootprint.Footprint.Format = DXGI_FORMAT_R32G32B32A32_FLOAT; dst.PlacedFootprint.Footprint.Width = kGeoW;
        dst.PlacedFootprint.Footprint.Height = rows; dst.PlacedFootprint.Footprint.Depth = 1; dst.PlacedFootprint.Footprint.RowPitch = kGeoW * 16;
        D3D12_TEXTURE_COPY_LOCATION src{}; src.pResource = s_geoTex12; src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX; src.SubresourceIndex = 0;
        D3D12_BOX box{ 0, 0, 0, kGeoW, rows, 1 };
        L->CopyTextureRegion(&dst, 0, 0, 0, &src, &box);
        tb0.Transition.StateBefore = D3D12_RESOURCE_STATE_COPY_DEST; tb0.Transition.StateAfter = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE; L->ResourceBarrier(1, &tb0);
    }
    D3D12_RAYTRACING_GEOMETRY_DESC gd{}; gd.Type = D3D12_RAYTRACING_GEOMETRY_TYPE_TRIANGLES; gd.Flags = D3D12_RAYTRACING_GEOMETRY_FLAG_OPAQUE;
    gd.Triangles.VertexFormat = DXGI_FORMAT_R32G32B32_FLOAT; gd.Triangles.VertexCount = tris * 3; gd.Triangles.VertexBuffer.StrideInBytes = kStride;
    gd.Triangles.VertexBuffer.StartAddress = s_geo12->GetGPUVirtualAddress() + kSceneBytes;
    D3D12_BUILD_RAYTRACING_ACCELERATION_STRUCTURE_DESC bb{}; bb.Inputs.Type = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL;
    const bool refitOn = g_cfg.live[905][0] > 0.5f;
    const bool refit = refitOn && s_blasUpd && s_blasTris == tris && s_blasSel == s_selN && s_blasAge < kRefitMax;
    bb.Inputs.Flags = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_BUILD_FLAG_PREFER_FAST_BUILD; bb.Inputs.NumDescs = 1; bb.Inputs.DescsLayout = D3D12_ELEMENTS_LAYOUT_ARRAY; bb.Inputs.pGeometryDescs = &gd;
    if (refitOn) bb.Inputs.Flags |= D3D12_RAYTRACING_ACCELERATION_STRUCTURE_BUILD_FLAG_ALLOW_UPDATE;
    if (refit) { bb.Inputs.Flags |= D3D12_RAYTRACING_ACCELERATION_STRUCTURE_BUILD_FLAG_PERFORM_UPDATE; bb.SourceAccelerationStructureData = s_blas->GetGPUVirtualAddress(); s_blasAge++; s_refits++; }
    else { s_blasAge = 0; s_builds++; s_blasTris = tris; s_blasSel = s_selN; s_blasUpd = refitOn; }
    bb.DestAccelerationStructureData = s_blas->GetGPUVirtualAddress(); bb.ScratchAccelerationStructureData = s_blasScratch->GetGPUVirtualAddress();
    L->BuildRaytracingAccelerationStructure(&bb, 0, nullptr);
    D3D12_RESOURCE_BARRIER ub{}; ub.Type = D3D12_RESOURCE_BARRIER_TYPE_UAV; ub.UAV.pResource = s_blas; L->ResourceBarrier(1, &ub);
    D3D12_BUILD_RAYTRACING_ACCELERATION_STRUCTURE_DESC tb{}; tb.Inputs.Type = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL;
    tb.Inputs.Flags = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_BUILD_FLAG_PREFER_FAST_TRACE; tb.Inputs.NumDescs = 1; tb.Inputs.DescsLayout = D3D12_ELEMENTS_LAYOUT_ARRAY;
    tb.Inputs.InstanceDescs = s_inst->GetGPUVirtualAddress();
    tb.DestAccelerationStructureData = s_tlas->GetGPUVirtualAddress(); tb.ScratchAccelerationStructureData = s_tlasScratch->GetGPUVirtualAddress();
    L->BuildRaytracingAccelerationStructure(&tb, 0, nullptr);
    ub.UAV.pResource = s_tlas; L->ResourceBarrier(1, &ub);
    L->SetComputeRootSignature(s_rootSig);
    L->SetDescriptorHeaps(1, &s_heap);
    RtConst k{}; k.dim[0] = s_w; k.dim[1] = s_h; k.vpXY[0] = vp.TopLeftX; k.vpXY[1] = vp.TopLeftY; k.vpWH[0] = vp.Width; k.vpWH[1] = vp.Height;
    k.coneTan = kSunConeTan * RtSunSize(); k.pad[0] = g_cfg.live[894][3] > 0.5f ? 1.0f : 0.0f; k.pad[1] = g_cfg.live[857][3] > 0.5f ? 1.0f : 0.0f; k.maxDist = 40.0f; k.maxView = s_view; k.k = s_k;
    k.ext[0] = g_cfg.live[912][0] > 0.5f ? 1.0f : 0.0f;   // (31/12) la mascara dice ademas, pixel por pixel, si ese jugador ESTA en la escena de rayos (y = 0.5 + 0.5 x cobertura)
    const float nr = g_cfg.live[kRowAmb][3]; k.amb[0] = s_w2; k.amb[1] = s_h2; k.amb[2] = nr > 0.5f ? (UINT)(std::clamp)(nr + 0.5f, 1.0f, 8.0f) : 6u;   // (24/12) 4 -> 6: con 4 costaba 0.33 a 0.45 ms en la prueba del 23/12
    k.amb[3] = s_albUsed ? 1u : 0u; k.ambF[0] = kAmbLen;
    { const float gl = g_cfg.live[810][1]; k.ambF[3] = gl > 0.0f ? (std::min)(gl, 2.0f) : gl < 0.0f ? 0.0f : 1.0f; }   // (23/12) la sombra propia en el rebote del pasto
    if (amb) {   // cuanto pesa este cuadro contra el anterior: 0.1 s de memoria a cualquier velocidad de cuadros. Sin anterior (corte, otra vista, recien prendida) vale entero
        const double t = Now(); const float dt = (float)(t - s_ambT); const bool cont = PresentNo() - s_ambLast <= 2 && !memcmp(&vp, &s_ambVp, sizeof vp);
        k.ambF[1] = cont ? (std::clamp)(1.0f - expf(-dt / 0.1f), 0.1f, 1.0f) : 1.0f; s_ambPar ^= 1; k.ambF[2] = (float)s_ambPar; s_ambT = t; s_ambLast = PresentNo(); s_ambVp = vp; }
    L->SetComputeRoot32BitConstants(0, sizeof(RtConst) / 4, &k, 0);
    L->SetComputeRootShaderResourceView(1, s_tlas->GetGPUVirtualAddress());
    { D3D12_GPU_DESCRIPTOR_HANDLE hg = s_heap->GetGPUDescriptorHandleForHeapStart(); hg.ptr += (UINT64)36 * s_descInc; L->SetComputeRootDescriptorTable(2, hg); }
    L->SetComputeRootDescriptorTable(3, s_heap->GetGPUDescriptorHandleForHeapStart());
    if (amb) L->SetComputeRootUnorderedAccessView(4, s_ambCam12->GetGPUVirtualAddress());
    auto trans = [&](ID3D12Resource* r, D3D12_RESOURCE_STATES from, D3D12_RESOURCE_STATES to) { D3D12_RESOURCE_BARRIER t{}; t.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION; t.Transition.pResource = r; t.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES; t.Transition.StateBefore = from; t.Transition.StateAfter = to; L->ResourceBarrier(1, &t); };
    const D3D12_RESOURCE_STATES kUA = D3D12_RESOURCE_STATE_UNORDERED_ACCESS, kSR = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, kCo = D3D12_RESOURCE_STATE_COMMON;
    if (sun) {
        if (s_maskBar) trans(s_mask12, kCo, kUA);
        L->Dispatch((s_w + 7) / 8, (s_h + 7) / 8, 1);
        trans(s_raw12, kUA, kSR);   // el filtro lee el rayo crudo
        L->SetPipelineState(s_psoF); L->Dispatch((s_w + 7) / 8, (s_h + 7) / 8, 1);
        trans(s_raw12, kSR, kUA);
        if (s_maskBar) trans(s_mask12, kUA, kCo);
    }
    if (s_qheap) L->EndQuery(s_qheap, D3D12_QUERY_TYPE_TIMESTAMP, ix * 3 + 1);
    if (amb) {
        const UINT gx = (s_w2 + 7) / 8, gy = (s_h2 + 7) / 8; const int o = 1 - s_ambPar;
        if (s_ambBar) trans(s_amb12, kCo, kUA);
        D3D12_RESOURCE_BARRIER cb{}; cb.Type = D3D12_RESOURCE_BARRIER_TYPE_UAV; cb.UAV.pResource = s_ambCam12; L->ResourceBarrier(1, &cb);
        L->SetPipelineState(s_psoA); L->Dispatch(gx, gy, 1);
        trans(s_ambRaw12, kUA, kSR);
        L->SetPipelineState(s_psoAF); L->Dispatch(gx, gy, 1);
        trans(s_ambRaw12, kSR, kUA); trans(s_ambTmp12, kUA, kSR); trans(s_ambH12[o], kUA, kSR); trans(s_ambZ12[o], kUA, kSR);
        D3D12_GPU_DESCRIPTOR_HANDLE h2 = s_heap->GetGPUDescriptorHandleForHeapStart(); h2.ptr += (UINT64)(12 + 12 * s_ambPar) * s_descInc; L->SetComputeRootDescriptorTable(3, h2);
        L->SetPipelineState(s_psoAF2); L->Dispatch(gx, gy, 1);
        trans(s_ambTmp12, kSR, kUA); trans(s_ambH12[o], kSR, kUA); trans(s_ambZ12[o], kSR, kUA);
        if (s_ambBar) trans(s_amb12, kUA, kCo);
    }
    s_ambTimed[ix] = amb;
    if (s_qheap) { L->EndQuery(s_qheap, D3D12_QUERY_TYPE_TIMESTAMP, ix * 3 + 2); if (s_qread) L->ResolveQueryData(s_qheap, D3D12_QUERY_TYPE_TIMESTAMP, ix * 3, 3, s_qread, ix * 3 * sizeof(UINT64)); }
    if (FAILED(hr = L->Close())) { Fail("Close de la lista D3D12", hr); return false; }
    // D3D11 -> D3D12 -> D3D11
    ID3D11DeviceContext4* c4 = nullptr;
    if (FAILED(g_dev.imm->QueryInterface(__uuidof(ID3D11DeviceContext4), (void**)&c4)) || !c4) { Fail("el contexto del juego no tiene ID3D11DeviceContext4", E_NOINTERFACE); return false; }
    const UINT64 vIn = ++s_fv, vOut = ++s_fv;
    c4->Signal(s_fence11, vIn);
    g_dev.imm->Flush();
    s_q->Wait(s_fence12, vIn);
    ID3D12CommandList* lists[] = { L };
    s_q->ExecuteCommandLists(1, lists);
    hr = s_q->Signal(s_fence12, vOut);
    if (FAILED(hr)) { c4->Release(); Fail("Signal D3D12", hr); return false; }
    c4->Wait(s_fence11, vOut);
    c4->Release();
    s_allocFv[ix] = vOut;
    if (s_d12->GetDeviceRemovedReason() != S_OK) { Fail("el dispositivo D3D12 se cayo", s_d12->GetDeviceRemovedReason()); return false; }
    s_runF = PresentNo(); if (warm) return false;
    s_runs++; if (amb) s_ambRuns++;
    return true;
}

// ---------------------------------------------------------------- captura (contextos diferidos)
// sol libre dibujado solo en el shader (fila 101 sin 452 = 2): la luz que se ve no es la de las cascadas, los rayos no van
static bool FreeSun() { return g_cfg.live[101][0] > 0.5f && g_cfg.live[452][3] < 1.5f; }
bool RtShadowCaptureOn() { return On() && s_ready && !FreeSun() && PresentNo() - s_sunSeen.load(std::memory_order_relaxed) < 30; }
void RtShadowNoteSkip(int why) { if (why >= 0 && why < 4) s_skip[why].fetch_add(1, std::memory_order_relaxed); }
static RtRec& RecOf(ID3D11DeviceContext* c) { return c == g_dev.imm ? s_gpu : s_rec[c]; }   // con s_mx tomado

// como sale la posicion del VS (tabla OSGN del bytecode): 0 = sola en o0, 1 = con TEXCOORD0.xy en o0 y la posicion en o1, -1 = otra cosa
int RtShadowLayout(const void* code, size_t n) {
    const uint8_t* b = (const uint8_t*)code; auto u = [&](size_t o) { uint32_t v = 0; if (o + 4 <= n) memcpy(&v, b + o, 4); return v; };
    if (!b || n < 36 || u(0) != 0x43425844u) return -1;   // DXBC
    for (uint32_t i = 0, k = u(28); i < k && i < 32; i++) { const size_t c = u(32 + i * 4); if (u(c) != 0x4e47534fu) continue;   // OSGN
        int reg = -1; bool tex = false; const size_t d = c + 8; const uint32_t m = u(d);
        for (uint32_t e = 0; e < m && e < 32; e++) { const size_t o = d + 8 + e * 24; const uint32_t r = u(o + 16), mask = u(o + 20) & 15u; const size_t nm = d + u(o); const char* s = nm + 9 <= n ? (const char*)b + nm : "";
            if (u(o + 8) == 1) reg = (int)r; else if (r == 0 && mask == 3u && u(o + 4) == 0 && !_strnicmp(s, "TEXCOORD", 9)) tex = true; }
        return reg == 0 ? 0 : reg == 1 && tex ? 1 : -1; }
    return -1;
}
// que hacer con este dibujo de la pasada de sombras. bit 0: entero, por el GS que elige (t.gs, sigue donde quedo t.so); bit 1: su primer triangulo,
// para saber donde esta (t.gsP, t.probe desde t.off). Deja puestos b10 y b11 del GS. key = el modelo, SIN los huesos (cambian de buffer cada cuadro)
int RtShadowWant(ID3D11DeviceContext* c, uint64_t key, int cas, UINT verts, int layout, RtTake& t) {
    if (!s_so || !s_pv || !verts || cas < 0 || cas > 2 || layout < 0 || layout > 1) return 0;
    UINT copyPv = kPvSlots; ID3D11Buffer* b = nullptr; UINT first = 0, num = 0; bool cap = false, probe = false;
    { std::lock_guard<std::mutex> lk(s_mx);
      RtRec& r = RecOf(c); if (r.sample < 0) r.sample = s_want ? 1 : 0;   // una lista mide todos sus dibujos o ninguno
      r.calls[cas]++; probe = r.sample == 1 && s_probeSince < kProbeN;
      auto it = s_geo.find(key); cap = s_sel && (it == s_geo.end() || (it->second & (1u << cas)));
      if (cap && s_gsSince + verts > kGsMax) { s_overflow.fetch_add(1, std::memory_order_relaxed); cap = false; }
    }
    if (!cap && !probe) return 0;
    // matriz de la cascada: b2 del VS en este momento. Va tambien al GS, y una copia por lista y cascada para el sol
    ID3D11DeviceContext1* c1 = nullptr; if (FAILED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1))) c1 = nullptr;
    if (c1) c1->VSGetConstantBuffers1(2, 1, &b, &first, &num); else c->VSGetConstantBuffers(2, 1, &b);
    D3D11_BUFFER_DESC bd{}; if (b) b->GetDesc(&bd); const UINT o = first * 16;
    if (!b || o + 192 > bd.ByteWidth) { if (b) b->Release(); if (c1) c1->Release(); return 0; }
    if (c1 && num >= 16) c1->GSSetConstantBuffers1(10, 1, &b, &first, &num); else c->GSSetConstantBuffers(10, 1, &b);
    c->GSSetConstantBuffers(11, 1, &s_ppl[cas]); if (c1) c1->Release();
    { std::lock_guard<std::mutex> lk(s_mx);
      RtRec& r = RecOf(c);
      if (!r.pvOk || r.pvCas != cas || r.pvB != b || r.pvOff != o) { r.pvOk = true; r.pvCas = cas; r.pvB = b; r.pvOff = o; r.pv = s_pvHead; s_pvHead = (s_pvHead + 1) % kPvSlots; copyPv = r.pv; }
      if (cap) { r.caps++; s_gsSince += verts; t.so = s_so; t.gs = s_gs[0][layout]; }
      if (probe) { r.p.push_back({ s_probeHead, r.pv, verts, cas, key }); t.probe = s_probe; t.gsP = s_gs[1][layout]; t.off = s_probeHead * 3 * kStride; s_probeHead = (s_probeHead + 1) % kProbeN; s_probeSince++; } }
    if (copyPv < kPvSlots) {
        D3D11_BOX b0{ o, 0, 0, o + 64, 1, 1 }, b1{ o + 128, 0, 0, o + 192, 1, 1 };   // m_projectionView y m_view
        c->CopySubresourceRegion(s_pv, 0, copyPv * 128, 0, 0, b, 0, &b0); c->CopySubresourceRegion(s_pv, 0, copyPv * 128 + 64, 0, 0, b, 0, &b1);
    }
    b->Release();
    return (cap ? 1 : 0) | (probe ? 2 : 0);
}
// la camara del cuadro: copia del b2 del VS en el primer dibujo del G-buffer de cada lista (al inmediato la pasada del sol todavia no llego)
void RtShadowNoteScene(ID3D11DeviceContext* c) {
    if (!s_scene || !RtShadowCaptureOn()) return;
    { std::lock_guard<std::mutex> lk(s_mx); if (c == g_dev.imm) { if (s_gpu.scene) return; } else { auto it = s_rec.find(c); if (it != s_rec.end() && it->second.scene) return; } }
    UINT nv = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; D3D11_VIEWPORT vp[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; c->RSGetViewports(&nv, vp);
    if (!nv || (g_bbW && vp[0].Width < g_bbW * 0.6f)) return;
    ID3D11RenderTargetView* rt[4] = {}; c->OMGetRenderTargets(4, rt, nullptr); const bool gb = rt[2] != nullptr;
    if (gb && AmbOn()) { std::lock_guard<std::mutex> lk(s_gbMx); for (int i = 0; i < 4; i++) { ID3D11Resource* r = nullptr; if (rt[i]) rt[i]->GetResource(&r); if (s_gbRes[i]) s_gbRes[i]->Release(); s_gbRes[i] = r; } }   // el albedo es una de estas (RtShadowAmbForComp)
    for (auto* r : rt) if (r) r->Release();
    if (!gb) return;   // solo el G-buffer
    ID3D11Buffer* b = nullptr; UINT first = 0, num = 0; ID3D11DeviceContext1* c1 = nullptr;
    if (SUCCEEDED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1)) && c1) { c1->VSGetConstantBuffers1(2, 1, &b, &first, &num); c1->Release(); } else c->VSGetConstantBuffers(2, 1, &b);
    if (!b) return;
    D3D11_BUFFER_DESC bd; b->GetDesc(&bd); const UINT off = first * 16, len = off < bd.ByteWidth ? (std::min)(kSceneBytes, bd.ByteWidth - off) & ~15u : 0;
    if (len >= 64) {
        D3D11_BOX bx{ off, 0, 0, off + len, 1, 1 }; c->CopySubresourceRegion(s_scene, 0, 0, 0, 0, b, 0, &bx);
        std::lock_guard<std::mutex> lk(s_mx); RecOf(c).scene = true;
    }
    b->Release();
}

// ---------------------------------------------------------------- inmediato: el trazado
static void MaskWhite() {   // sin trazado en este cuadro: todo al sol (nunca la mascara de otro cuadro)
    if (s_maskWhite || !s_maskUAV) return;
    const float one[4] = { 1, 0, 0, 0 }; g_dev.imm->ClearUnorderedAccessViewFloat(s_maskUAV, one);   // y = 0: no reemplaza nada
    s_maskWhite = true;
}
static void AmbClear() {   // sin trazado: nada que sumar (nunca lo de otro cuadro)
    if (s_ambZero || !s_ambUAV) return;
    const float z[4] = {}; g_dev.imm->ClearUnorderedAccessViewFloat(s_ambUAV, z); s_ambZero = true;
}
// el albedo del G-buffer de este cuadro, para leer (con referencia) o null
static ID3D11ShaderResourceView* AlbedoForTrace() {
    static ID3D11Resource* res[3] = {}; static ID3D11ShaderResourceView* view[3] = {}; static int next = 0;   // el juego puede alternar texturas
    ID3D11Resource* r = nullptr; D3D11_SHADER_RESOURCE_VIEW_DESC vd{};
    { std::lock_guard<std::mutex> lk(s_gbMx); if (s_albIx < 0 || !s_gbRes[s_albIx]) return nullptr; r = s_gbRes[s_albIx]; r->AddRef(); vd = s_albDesc; }
    ID3D11ShaderResourceView* out = nullptr;
    for (int i = 0; i < 3 && !out; i++) if (res[i] == r) out = view[i];
    if (!out) {
        D3D11_RESOURCE_DIMENSION dim; r->GetType(&dim); D3D11_TEXTURE2D_DESC td{}; if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) ((ID3D11Texture2D*)r)->GetDesc(&td);
        ID3D11ShaderResourceView* nv = nullptr;
        if (td.Width == s_w && td.Height == s_h && td.SampleDesc.Count == 1 && (td.BindFlags & D3D11_BIND_SHADER_RESOURCE) && SUCCEEDED(g_dev.dev->CreateShaderResourceView(r, &vd, &nv)) && nv) {
            SafeRel(view[next]); SafeRel(res[next]); view[next] = nv; res[next] = r; r->AddRef(); next = (next + 1) % 3; out = nv; }
    }
    if (out) out->AddRef(); r->Release(); return out;
}
static void TraceNow(ID3D11ShaderResourceView* depth, const D3D11_VIEWPORT& vp, UINT w, UINT h) {
    if (s_traced) return;   // segunda pasada del sol del mismo cuadro: vale la misma mascara
    std::lock_guard<std::mutex> lk(s_scrMx);
    ID3D11DeviceContext* c = g_dev.imm;
    if (!s_ready || !c || !s_w) return;
    s_traced = true;
    if (w != s_w || h != s_h || !depth) { s_why[kNoScreen]++; MaskWhite(); AmbClear(); return; }
    if (!s_gpu.scene) { s_why[kNoScene]++; MaskWhite(); AmbClear(); return; }
    // posiciones de los dibujos (si este cuadro se midieron), cascadas y camara: para la eleccion de los proximos cuadros
    ID3D11Buffer* st = nullptr;
    { ProbeRead& q = s_pr[s_prIx];
      if (q.frame < 0) {
          st = s_probeSt[s_prIx];
          bool some = false, whole = true; for (int i = 0; i < 3; i++) if (s_gpu.calls[i]) { int n = 0; for (auto& p : s_gpu.p) n += p.cas == i; if (n >= 0.9f * s_gpu.calls[i]) some = true; else whole = false; }
          if (some && whole) { std::lock_guard<std::mutex> l2(s_mx); s_want = false; s_sampAsk = PresentNo(); }   // medido entero: descansa unos cuadros
          if (!s_gpu.p.empty()) c->CopySubresourceRegion(st, 0, 0, 0, 0, s_probe, 0, nullptr);
          c->CopySubresourceRegion(st, 0, kStPv, 0, 0, s_pv, 0, nullptr); c->CopySubresourceRegion(st, 0, kStScene, 0, 0, s_scene, 0, nullptr);
          q.p = s_gpu.p; for (int i = 0; i < 3; i++) q.calls[i] = s_gpu.calls[i]; q.h = vp.Height; q.people = false; q.mov = s_moving; q.want = s_wantV; q.exp = s_lod && PresentNo() - s_cutF > 20 ? s_expect : 0; q.frame = PresentNo(); s_prIx = (s_prIx + 1) & 3;
      } }
    for (int i = 0; i < 3; i++) if (s_gpu.calls[i]) s_casN[i]++;
    if (s_k <= 0.0f) { s_why[kFar]++; MaskWhite(); AmbClear(); return; }
    if (!s_bound || !s_gpu.caps || !s_gpu.pvOk) { s_why[kNoTris]++; MaskWhite(); AmbClear(); return; }
    const UINT pk[4] = { s_bound, s_gpu.pv, kMaxVerts, 0 };
    const bool sun = SunOn(), amb = AmbOn() && s_psoA && s_psoAF && s_psoAF2 && s_ambUAV && s_ambCam12;
    const int zn = GpuZoneBegin(c, kGzRtPrep);   // (22/12) el perfil de Agustin daba 18 ms en este tramo: se mide aparte lo que se dibuja y lo que se espera al DX12
    // 1) profundidad -> R32F compartida (estado del juego guardado y devuelto)
    { ID3D11RenderTargetView* oRT[8] = {}; ID3D11DepthStencilView* oDS = nullptr; c->OMGetRenderTargets(8, oRT, &oDS);
      UINT nvp = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; D3D11_VIEWPORT ovp[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; c->RSGetViewports(&nvp, ovp);
      ID3D11VertexShader* oVS = nullptr; ID3D11PixelShader* oPS = nullptr; ID3D11GeometryShader* oGS = nullptr; ID3D11HullShader* oHS = nullptr; ID3D11DomainShader* oDSh = nullptr;
      c->VSGetShader(&oVS, nullptr, nullptr); c->PSGetShader(&oPS, nullptr, nullptr); c->GSGetShader(&oGS, nullptr, nullptr); c->HSGetShader(&oHS, nullptr, nullptr); c->DSGetShader(&oDSh, nullptr, nullptr);
      ID3D11InputLayout* oIL = nullptr; c->IAGetInputLayout(&oIL); D3D11_PRIMITIVE_TOPOLOGY oTopo; c->IAGetPrimitiveTopology(&oTopo);
      ID3D11RasterizerState* oRS = nullptr; c->RSGetState(&oRS);
      ID3D11DepthStencilState* oDSS = nullptr; UINT oRef = 0; c->OMGetDepthStencilState(&oDSS, &oRef);
      ID3D11BlendState* oBS = nullptr; float oBF[4]; UINT oSM = 0; c->OMGetBlendState(&oBS, oBF, &oSM);
      ID3D11ShaderResourceView* oT0 = nullptr; c->PSGetShaderResources(0, 1, &oT0);
      c->OMSetRenderTargets(1, &s_depthRTV, nullptr);
      D3D11_VIEWPORT dv{ 0, 0, (float)s_w, (float)s_h, 0, 1 }; c->RSSetViewports(1, &dv);
      c->VSSetShader(s_fsVS, nullptr, 0); c->PSSetShader(s_depthPS, nullptr, 0); c->GSSetShader(nullptr, nullptr, 0); c->HSSetShader(nullptr, nullptr, 0); c->DSSetShader(nullptr, nullptr, 0);
      c->IASetInputLayout(nullptr); c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
      c->RSSetState(s_rs); c->OMSetDepthStencilState(s_dss, 0); float bf[4] = {}; c->OMSetBlendState(s_bs, bf, 0xffffffff);
      c->PSSetShaderResources(0, 1, &depth);
      c->Draw(3, 0);
      // el color de lo que rebota: albedo a media resolucion (con el mismo estado)
      s_albUsed = false;
      if (amb && s_albRTV) if (ID3D11ShaderResourceView* al = AlbedoForTrace()) {
          c->OMSetRenderTargets(1, &s_albRTV, nullptr); D3D11_VIEWPORT av{ 0, 0, (float)s_w2, (float)s_h2, 0, 1 }; c->RSSetViewports(1, &av);
          c->PSSetShader(s_albPS, nullptr, 0); c->PSSetShaderResources(0, 1, &al); c->Draw(3, 0); al->Release(); s_albUsed = true; }
      c->PSSetShaderResources(0, 1, &oT0); if (oT0) oT0->Release();
      c->OMSetRenderTargets(8, oRT, oDS); for (auto* r : oRT) if (r) r->Release(); if (oDS) oDS->Release();
      c->RSSetViewports(nvp, ovp);
      c->VSSetShader(oVS, nullptr, 0); c->PSSetShader(oPS, nullptr, 0); c->GSSetShader(oGS, nullptr, 0); c->HSSetShader(oHS, nullptr, 0); c->DSSetShader(oDSh, nullptr, 0);
      if (oVS) oVS->Release(); if (oPS) oPS->Release(); if (oGS) oGS->Release(); if (oHS) oHS->Release(); if (oDSh) oDSh->Release();
      c->IASetInputLayout(oIL); if (oIL) oIL->Release(); c->IASetPrimitiveTopology(oTopo);
      c->RSSetState(oRS); if (oRS) oRS->Release();
      c->OMSetDepthStencilState(oDSS, oRef); if (oDSS) oDSS->Release();
      c->OMSetBlendState(oBS, oBF, oSM); if (oBS) oBS->Release(); }
    // 2) camara + sol + mallas -> textura compartida (pes_rt_pack_cs)
    { c->UpdateSubresource(s_packCB, 0, nullptr, pk, 0, 0);
      ID3D11ComputeShader* oCS = nullptr; c->CSGetShader(&oCS, nullptr, nullptr);
      ID3D11Buffer* oCB = nullptr; c->CSGetConstantBuffers(0, 1, &oCB);
      ID3D11ShaderResourceView* oT[3] = {}; c->CSGetShaderResources(0, 3, oT);
      ID3D11UnorderedAccessView* oU[2] = {}; c->CSGetUnorderedAccessViews(0, 2, oU);
      ID3D11ShaderResourceView* t[3] = { s_soSRV, s_sceneSRV, s_pvSRV }; const UINT keep[2] = { (UINT)-1, (UINT)-1 }; ID3D11UnorderedAccessView* u[2] = { s_geoUAV, s_cntUAV };
      c->CSSetShader(s_packCS, nullptr, 0); c->CSSetConstantBuffers(0, 1, &s_packCB); c->CSSetShaderResources(0, 3, t); c->CSSetUnorderedAccessViews(0, 2, u, keep);
      c->Dispatch((kSceneBytes / 16 + s_bound + 255) / 256, 1, 1);
      ID3D11UnorderedAccessView* nu[2] = {}; c->CSSetUnorderedAccessViews(0, 2, nu, keep);
      c->CSSetShaderResources(0, 3, oT); for (auto* r : oT) if (r) r->Release();   // primero sueltan lo nuestro: s_so vuelve a ser destino de la salida de vertices
      c->CSSetShader(oCS, nullptr, 0); if (oCS) oCS->Release();
      c->CSSetConstantBuffers(0, 1, &oCB); if (oCB) oCB->Release();
      c->CSSetUnorderedAccessViews(0, 2, oU, keep); for (auto* r : oU) if (r) r->Release();
      if (st) { c->CopySubresourceRegion(st, 0, kStR, 0, 0, s_cnt, 0, nullptr); s_pr[(s_prIx + 3) & 3].people = true; } }
    GpuZoneEnd(c, zn); const int zt = GpuZoneBegin(c, kGzRtTrace);
    const bool ok = RunTrace(s_bound, vp, sun, amb);
    GpuZoneEnd(c, zt);
    if (sun) s_maskWhite = false; if (!ok || !sun) MaskWhite();
    if (amb) s_ambZero = false; if (!ok || !amb) AmbClear();
}
static void GpuAdd(RtRec& r) {   // lo de una lista ya ejecutada, en el orden real de la placa
    if (s_traced) s_why[kLate] += r.caps; s_gpu.Add(r);
}
// la profundidad que lee la pasada del sol (t2). Si el juego le pasa una copia hecha en su misma lista, antes de ejecutarla tendria la del
// cuadro anterior: en ese caso se lee la original (la que esta puesta como profundidad de la pasada). Devuelve una referencia propia
static ID3D11ShaderResourceView* DepthForTrace(ID3D11DeviceContext* c, ID3D11ShaderResourceView* t2) {
    static std::mutex mx; static ID3D11Resource* res = nullptr; static ID3D11ShaderResourceView* view = nullptr; static bool said = false;
    ID3D11DepthStencilView* ds = nullptr; c->OMGetRenderTargets(0, nullptr, &ds);
    if (!ds) { t2->AddRef(); return t2; }
    ID3D11Resource* a = nullptr; ID3D11Resource* b = nullptr; t2->GetResource(&a); ds->GetResource(&b); ds->Release();
    ID3D11ShaderResourceView* out = nullptr; const bool same = a == b;
    if (!same && a && b) {
        std::lock_guard<std::mutex> lk(mx);
        if (res == b && view) out = view;
        else { D3D11_SHADER_RESOURCE_VIEW_DESC vd{}; t2->GetDesc(&vd); ID3D11ShaderResourceView* nv = nullptr;
            D3D11_RESOURCE_DIMENSION dim; b->GetType(&dim);
            if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) { D3D11_TEXTURE2D_DESC da{}, db{}; ((ID3D11Texture2D*)a)->GetDesc(&da); ((ID3D11Texture2D*)b)->GetDesc(&db);
                if ((db.BindFlags & D3D11_BIND_SHADER_RESOURCE) && da.Width == db.Width && da.Height == db.Height && da.Format == db.Format && db.SampleDesc.Count == 1 && SUCCEEDED(g_dev.dev->CreateShaderResourceView(b, &vd, &nv)) && nv) {
                    SafeRel(view); SafeRel(res); view = nv; res = b; b->AddRef(); out = nv; } } }
        if (out) out->AddRef();
    }
    if (!said) { said = true; Log("rayos: profundidad de la pasada del sol: %s", same ? "la misma que esta puesta (directa)" : out ? "es una copia: se lee la original" : "es otra textura y la original no se puede leer: puede ir un cuadro atrasada"); }
    if (a) a->Release(); if (b) b->Release();
    if (!out) { t2->AddRef(); out = t2; }
    return out;
}

// primer dibujo de una pasada del sol de la lista: anota la profundidad y el recuadro. El trazado se hace justo antes de que el inmediato
// ejecute esta lista (o aca mismo si el juego dibuja en el inmediato). Devuelve lo que va en t64, null si esta apagado
ID3D11ShaderResourceView* RtShadowBeforeSun(ID3D11DeviceContext* c) {
    if (!On()) return nullptr;
    if (!s_ready || FreeSun()) return s_neutral;
    { std::lock_guard<std::mutex> lk(s_mx); auto it = s_rec.find(c); if (it != s_rec.end() && it->second.sun) return s_maskSRV ? s_maskSRV : s_neutral; }
    ID3D11ShaderResourceView* t2 = nullptr; c->PSGetShaderResources(2, 1, &t2);
    if (!t2) return s_neutral;
    D3D11_TEXTURE2D_DESC td{}; { ID3D11Resource* r = nullptr; t2->GetResource(&r);
        if (r) { D3D11_RESOURCE_DIMENSION dim; r->GetType(&dim); if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) ((ID3D11Texture2D*)r)->GetDesc(&td); r->Release(); } }
    if (td.Width < 640 || td.SampleDesc.Count != 1 || (g_bbW && td.Width < g_bbW * 3 / 4)) { t2->Release(); return s_neutral; }   // sondas chicas
    UINT nv = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; D3D11_VIEWPORT vps[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; c->RSGetViewports(&nv, vps);
    D3D11_VIEWPORT vp{}; if (nv) vp = vps[0]; if (!nv || vp.Width < 16.0f) { vp.TopLeftX = vp.TopLeftY = 0; vp.Width = (float)td.Width; vp.Height = (float)td.Height; }
    s_sunSeen.store(PresentNo(), std::memory_order_relaxed);
    { std::lock_guard<std::mutex> lk(s_scrMx); if (!EnsureScreen(td.Width, td.Height)) { t2->Release(); return s_failed.load() ? nullptr : s_neutral; } }
    ID3D11ShaderResourceView* depth = DepthForTrace(c, t2); t2->Release();
    if (c == g_dev.imm) { s_mode = 1; TraceNow(depth, vp, td.Width, td.Height); depth->Release(); return s_maskSRV ? s_maskSRV : s_neutral; }
    s_mode = 2;
    std::lock_guard<std::mutex> lk(s_mx);
    RtRec& r = s_rec[c]; SafeRel(r.depth); r.sun = true; r.depth = depth; r.vp = vp; r.w = td.Width; r.h = td.Height;
    return s_maskSRV ? s_maskSRV : s_neutral;
}
// la composicion (619b): lo que va en t65, null si esta apagado. De paso aprende cual de las texturas del G-buffer es el albedo (su t8)
ID3D11ShaderResourceView* RtShadowAmbForComp(ID3D11DeviceContext* c) {
    if (!AmbOn() || !s_ready) return nullptr;
    ID3D11ShaderResourceView* t8 = nullptr; c->PSGetShaderResources(8, 1, &t8);
    bool same = false;   // solo la vista principal: una vista chica leeria un pedazo de la grande
    if (t8) { ID3D11Resource* r = nullptr; t8->GetResource(&r); std::lock_guard<std::mutex> lk(s_gbMx);
        if (r) { D3D11_RESOURCE_DIMENSION dim; r->GetType(&dim); if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) { D3D11_TEXTURE2D_DESC td; ((ID3D11Texture2D*)r)->GetDesc(&td); same = td.Width == s_w && td.Height == s_h; } }
        for (int i = 0; i < 4; i++) if (r && s_gbRes[i] == r) { if (s_albIx != i) Log("rayos: el albedo es la textura %d del G-buffer", i); s_albIx = i; t8->GetDesc(&s_albDesc); }
        if (r) r->Release(); t8->Release(); }
    return same ? s_ambSRV : nullptr;
}
ID3D11ShaderResourceView* RtShadowAmbSRV() { return s_ready ? s_ambSRV : nullptr; }
bool RtShadowAmbOn() { return AmbOn(); }
// FinishCommandList: lo grabado en este contexto pasa a la lista (l null = la grabacion fallo y se tira)
void RtShadowOnFinish(ID3D11DeviceContext* c, ID3D11CommandList* l) {
    std::lock_guard<std::mutex> lk(s_mx);
    if (s_rec.empty() && s_lists.empty()) return;
    if (l) { auto o = s_lists.find(l); if (o != s_lists.end()) { SafeRel(o->second.depth); s_lists.erase(o); } }   // direccion reusada de una lista que nunca se ejecuto
    auto it = s_rec.find(c); if (it == s_rec.end()) return;
    RtRec r = std::move(it->second); s_rec.erase(it);
    if (!l || r.Empty()) { SafeRel(r.depth); return; }
    if (s_lists.size() > 256) { for (auto& kv : s_lists) SafeRel(kv.second.depth); s_lists.clear(); }
    s_lists[l] = std::move(r);
}
// ExecuteCommandList, justo antes de la original
void RtShadowBeforeExec(ID3D11DeviceContext* c, ID3D11CommandList* l) {
    RtRec r;
    { std::lock_guard<std::mutex> lk(s_mx);
      if (s_lists.empty()) return;
      auto it = s_lists.find(l); if (it == s_lists.end()) return;
      r = std::move(it->second); s_lists.erase(it);
      if (c != g_dev.imm) {   // lista dentro de otra lista: viaja con la de afuera
          RtRec& d = s_rec[c]; d.Add(r); d.pvB = nullptr;
          if (r.sun) { SafeRel(d.depth); d.sun = true; d.depth = r.depth; d.vp = r.vp; d.w = r.w; d.h = r.h; }
          return;
      } }
    if (r.sun) {
        s_why[kSameList] += r.caps;   // sombras grabadas en la misma lista que el sol: todavia no estan en la placa
        if (On()) TraceNow(r.depth, r.vp, r.w, r.h);
        SafeRel(r.depth);
    }
    GpuAdd(r);
}

// ---------------------------------------------------------------- Present
static float Det3(const float* a, const float* b, const float* c) { return a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0]); }
// resuelve [a; b; c] x = r (filas de 3), Cramer
static bool Solve3(const float* a, const float* b, const float* c, const float r[3], float x[3]) {
    const float d = Det3(a, b, c); if (!(fabsf(d) > 1e-20f)) return false;
    for (int k = 0; k < 3; k++) { float q[3][3]; for (int i = 0; i < 3; i++) { q[0][i] = a[i]; q[1][i] = b[i]; q[2][i] = c[i]; } for (int i = 0; i < 3; i++) q[i][k] = r[i]; x[k] = Det3(q[0], q[1], q[2]) / d; }
    return true;
}
static bool ReadPositions() {   // true = hay lectura nueva de donde estan los dibujos
    bool fresh = false;
    for (int n = 0; n < 4; n++) {
        const int i = (s_prIx + n) & 3; ProbeRead& q = s_pr[i]; if (q.frame < 0) continue;   // de la mas vieja a la mas nueva
        D3D11_MAPPED_SUBRESOURCE m{};
        if (FAILED(g_dev.imm->Map(s_probeSt[i], 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m)) || !m.pData) continue;
        const float* f = (const float*)m.pData; const float* pv = f + kStPv / 4;
        for (int k = 0; k < 3; k++) { UINT got = 0; for (auto& p : q.p) got += p.cas == k;
            if (!got || got < 0.9f * q.calls[k] || q.frame < s_samp[k].frame) continue;   // a medias: vale la anterior
            RtCasSamp& s = s_samp[k]; s.v.clear(); s.frame = q.frame; fresh = true;
            for (auto& p : q.p) { if (p.cas != k) continue; const float* v = f + (size_t)p.slot * 12; memcpy(s.pv, pv + (size_t)p.pv * 32, sizeof s.pv);
                if (v[3] > 0.5f && fabsf(v[0]) < 1000.0f && fabsf(v[1]) < 200.0f && fabsf(v[2]) < 1000.0f) s.v.push_back({ { v[0], v[1], v[2] }, p.key, p.verts }); } }
        if (!q.p.empty()) { const float* V = pv + (size_t)q.p[0].pv * 32 + 24; for (int k = 0; k < 3; k++) s_sunLog[k] = V[1] > 0.0f ? V[k] : -V[k]; s_sunLogF = PresentNo(); }
        // (02/01) una cuenta que no entra en el buffer no es una cuenta (05:38:59: 178 millones de triangulos, 8 s antes de la primera falla): pedia el lugar entero y armaba la malla mas grande posible
        if (q.people) { UINT cnt = 0; memcpy(&cnt, f + kStR / 4, 4); if (cnt > kMaxVerts) { static int said = 0; if (said++ < 5) Log("rayos: cuenta imposible 0x%08x, no se usa", cnt); q.people = false; } }
        if (q.people) { UINT cnt = 0; memcpy(&cnt, f + kStR / 4, 4); s_count = cnt; const UINT t = cnt > 3 ? (cnt - 3) / 3 : 0; s_lastTris = t; s_cntMin = (std::min)(s_cntMin, t); s_cntMax = (std::max)(s_cntMax, t); if (!t) { s_empty++; s_totEmpty++; }
            if (q.exp > 30000 && cnt > 3000) { const float r = (float)cnt / (float)q.exp; if (r > 1.15f || r < 0.85f) s_lodK = (std::clamp)(s_lodK * powf(r, 0.1f), 0.3f, 3.0f); }   // la cuenta se corrige sola, de a poco
            if (q.want > 3000) { const int m = q.mov ? 1 : 0; s_gotK = (float)cnt / (float)q.want; s_mvN[m]++; if (s_gotK < 0.75f) { s_mvLoss[m]++; s_totLoss++; s_mvRun++; s_mvRunMax = (std::max)(s_mvRunMax, s_mvRun); } else s_mvRun = 0; }
            if (cnt + 3072 >= kMaxVerts) { s_full++; s_totFull++; } }
        // ojo de la camara: el punto con x = y = w = 0 en el recorte (filas 0, 1 y 3 de m_projectionView)
        { const float* P = f + kStScene / 4; const float r[3] = { -P[3], -P[7], -P[15] }; float x[3];
          if (Solve3(P, P + 4, P + 12, r, x) && fabsf(x[0]) < 5000.0f && fabsf(x[1]) < 5000.0f && fabsf(x[2]) < 5000.0f) {
              for (int k = 0; k < 3; k++) s_eye[k] = x[k]; for (int k = 0; k < 4; k++) s_fwd[k] = P[12 + k]; memcpy(s_mainPV, P, sizeof s_mainPV); s_eyeOk = true;
              s_pxScale = sqrtf(P[4] * P[4] + P[5] * P[5] + P[6] * P[6]) * 0.5f * q.h; } }
        g_dev.imm->Unmap(s_probeSt[i], 0); q.frame = -1; q.p.clear();
    }
    return fresh;
}
static float EyeDist(const float* p) {
    const float x = p[0] - s_eye[0], y = p[1] - s_eye[1], z = p[2] - s_eye[2]; float d = sqrtf(x * x + y * y + z * z);
    if (s_fwd[0] * p[0] + s_fwd[1] * p[1] + s_fwd[2] * p[2] + s_fwd[3] < -1.0f) d *= 3.0f;   // detras de la camara
    return d;
}
// (24/12, videos de Agustin 22:36: puntitos negros y bordes sucios en la ropa con el zoom de la repeticion) SE VE EN PANTALLA la persona, su sombra en el
// piso o la luz de ambiente que tapa: caja de 1.2 m alrededor y la misma caja corrida hasta donde cae su sombra (16 puntos). Afuera solo si todos quedan del
// mismo lado de un borde de la pantalla (con 15 % de margen: la camara leida es de hace 1 a 3 cuadros)
static bool SeenOnScreen(const float* p) {
    const float* M = s_mainPV; const float sy = (std::max)(s_sunLog[1], 0.05f), len = (std::min)(2.0f / sy, 14.0f); unsigned out = 31u;
    for (int i = 0; i < 16 && out; i++) { float q[3] = { p[0] + (i & 1 ? 1.2f : -1.2f), p[1] + (i & 2 ? 1.3f : -1.3f), p[2] + (i & 4 ? 1.2f : -1.2f) };
        if (i & 8) for (int k = 0; k < 3; k++) q[k] -= s_sunLog[k] * len;
        const float x = M[0] * q[0] + M[1] * q[1] + M[2] * q[2] + M[3], y = M[4] * q[0] + M[5] * q[1] + M[6] * q[2] + M[7], w = M[12] * q[0] + M[13] * q[1] + M[14] * q[2] + M[15], m = 1.15f * w;
        out &= (x > m ? 1u : 0u) | (x < -m ? 2u : 0u) | (y > m ? 4u : 0u) | (y < -m ? 8u : 0u) | (w < 0.0f ? 16u : 0u); }
    return !out;
}
// lectura nueva -> personas: los dibujos a menos de 0.9 m van juntos. Se siguen de una lectura a la otra por cercania (de ahi la velocidad)
static void FindPeople() {
    int F = -100000; for (auto& s : s_samp) F = (std::max)(F, s.frame);
    struct Pt { const RtSamp* s; int c; float d; }; std::vector<Pt> v;
    for (int c = 0; c < 3; c++) if (F - s_samp[c].frame <= 6) for (auto& a : s_samp[c].v) if (a.verts <= kPickVerts / 2) v.push_back({ &a, c, EyeDist(a.p) });
    std::stable_sort(v.begin(), v.end(), [](const Pt& a, const Pt& b) { return a.d < b.d; });
    struct Cl { float x, z, s[3]; int n; }; std::vector<Cl> cl; std::vector<RtPerson> ps;
    for (auto& a : v) { size_t k = 0; for (; k < cl.size(); k++) { const float dx = cl[k].x - a.s->p[0], dz = cl[k].z - a.s->p[2]; if (dx * dx + dz * dz < 0.9f * 0.9f) break; }
        if (k == cl.size()) { cl.push_back({ a.s->p[0], a.s->p[2], { 0, 0, 0 }, 0 }); ps.push_back({}); }
        for (int i = 0; i < 3; i++) cl[k].s[i] += a.s->p[i]; cl[k].n++; ps[k].verts[a.c] += a.s->verts; ps[k].n[a.c]++; }
    for (size_t k = 0; k < ps.size(); k++) { RtPerson& p = ps[k]; for (int i = 0; i < 3; i++) p.p[i] = cl[k].s[i] / cl[k].n; p.f = F;
        const RtPerson* o = nullptr; float od = 1.2f * 1.2f; for (auto& q : s_ppls) { const float t = (float)(F - q.f), dx = q.p[0] + q.v[0] * t - p.p[0], dz = q.p[2] + q.v[2] * t - p.p[2], d = dx * dx + dz * dz; if (d < od) { od = d; o = &q; } }
        // cascada: la que mas mallas suyas tiene; a igualdad queda la que ya tenia, si no la mas fina
        int best = 0; for (int c = 1; c < 3; c++) if (p.n[c] > p.n[best]) best = c; if (o && p.n[o->cas] == p.n[best]) best = o->cas;
        p.cas = best;
        if (o) { p.in = o->in; p.T = o->T; p.vf = o->vf; p.h1 = o->h1; p.h2 = o->h2; const int dt = F - o->f; if (dt > 0) for (int i = 0; i < 3; i += 2) p.v[i] = (std::clamp)((p.p[i] - o->p[i]) / dt, -0.6f, 0.6f); else for (int i = 0; i < 3; i++) p.v[i] = o->v[i]; }
        // cerca del borde de su cascada puede dejar de dibujarse ahi: se toma de todas (los repetidos no cambian la sombra)
        const float* M = s_samp[best].pv; const float x = M[0] * p.p[0] + M[1] * p.p[1] + M[2] * p.p[2] + M[3], y = M[4] * p.p[0] + M[5] * p.p[1] + M[6] * p.p[2] + M[7];
        p.mask = (std::max)(fabsf(x), fabsf(y)) > 0.8f ? 7u : 1u << best; }
    s_ppls.swap(ps); s_samples++;
}
// las personas mas cercanas a la camara que entran en el tope. Histeresis: la que ya estaba cuenta 15 % mas cerca (no entra y sale)
static void ChoosePeople(bool fresh) {
    const float wt = g_cfg.live[kRowUser][3]; const UINT cap = wt > 0.0f ? (UINT)(std::clamp)(wt * 3000.0f, 60000.0f, (float)kPickVerts) : kPickVerts;
    const int now = PresentNo(); if (!s_eyeOk) return;
    if (fresh) FindPeople();
    const float ex = s_eye[0] - s_eyeL[0], ey = s_eye[1] - s_eyeL[1], ez = s_eye[2] - s_eyeL[2]; const float step2 = ex * ex + ey * ey + ez * ez;
    // (23/12, Agustin: "las sombras dan problemas al mover la camara") GIRAR tambien mueve las cascadas: antes solo contaba correrse mas de 2 m
    { const float l = sqrtf(s_fwd[0] * s_fwd[0] + s_fwd[1] * s_fwd[1] + s_fwd[2] * s_fwd[2]), k = l > 1e-6f ? 1.0f / l : 0.0f; float fw[3], d = 0; for (int i = 0; i < 3; i++) { fw[i] = s_fwd[i] * k; d += fw[i] * s_fwdL[i]; s_fwdL[i] = fw[i]; }
      s_turn = acosf((std::clamp)(d, -1.0f, 1.0f)) * 57.2958f; }
    const bool cutc = step2 > 2.0f * 2.0f || s_turn > 12.0f;
    for (int i = 0; i < 3; i++) s_eyeL[i] = s_eye[i];
    if (cutc) s_cutF = now;
    if (s_turn > 0.12f || step2 > 0.03f * 0.03f) s_moveF = now;
    s_moving = now - s_moveF < 15; const bool mov = s_moving && g_cfg.live[857][1] < 0.5f;   // y857 = 1: sin el refuerzo (para comparar)
    const unsigned all3 = mov || now - s_cutF < 12 ? 7u : 0u;   // despues de un corte las cascadas cambian de lugar: de todas
    std::vector<RtPerson*> ord; UINT need = 0;
    int lv = 2;   // h1 / h2: lo que se grabo con la eleccion anterior todavia se dibuja; sin ellas, al cambiar de cascada la persona faltaba un cuadro entero
    auto maskOf = [&](const RtPerson& p) { return (lv == 2 ? p.mask | all3 : lv == 1 ? p.mask : 1u << p.cas) | p.h1 | p.h2; };   // repetir de otras cascadas solo si sobra lugar: nunca saca a una persona
    for (auto& p : s_ppls) { const float t = (float)(std::min)(now - p.f, 15); const float q[3] = { p.p[0] + p.v[0] * t, p.p[1], p.p[2] + p.v[2] * t }; p.d = EyeDist(q); need += p.verts[p.cas]; ord.push_back(&p); }
    s_needVerts = need; s_all = need <= cap - cap / 20 && (int)ord.size() <= kPeopleMax;
    const bool lod = g_cfg.live[kRowLod][0] < 0.5f && !s_all; s_lod = lod;   // x881 = 1: como antes (mallas enteras, las que entren)
    // los que se ven primero (se les sigue la cuenta 20 cuadros despues de salir). w881 = 1: sin mirar quien se ve, para comparar
    const bool useSeen = lod && g_cfg.live[kRowLod][3] < 0.5f; s_seenN = 0;
    for (auto* p : ord) { if (SeenOnScreen(p->p)) p->vf = now; if (now - p->vf < 20) s_seenN++; }
    auto seen = [&](const RtPerson* p) { return !useSeen || now - p->vf < 20; };
    s_nearPx = 0; if (!ord.empty()) { float d = 1e9f; for (auto* p : ord) d = (std::min)(d, p->d); s_nearPx = 1.8f * s_pxScale / (std::max)(d, 0.3f); }
    std::stable_sort(ord.begin(), ord.end(), [&](const RtPerson* a, const RtPerson* b) { const bool va = seen(a), vb = seen(b); return va != vb ? va : a->d * (a->in ? 0.85f : 1.0f) < b->d * (b->in ? 0.85f : 1.0f); });
    // (22/12, partido 20:29) la salida de vertices se llenaba: el GS deja pasar tambien a los que estan pegados a los elegidos, y lo que se cae es lo ultimo que se
    // dibuja (pedazos de jugadores). Si se lleno se elige menos gente y entera; vuelve de a poco cuando sobra lugar, y de una en un corte de camara
    if (cutc) { s_capK = 1.0f; s_fullF = now; }
    else if (fresh && now - s_fullF > 20) { if (s_count + 3072 >= kMaxVerts) { s_capK = (std::max)(0.25f, s_capK * 0.8f); s_fullF = now; } else if (s_capK < 1.0f && s_count < kMaxVerts * 0.6f && now - s_fullF > 240) { s_capK = (std::min)(1.0f, s_capK * 1.2f); s_fullF = now; } }
    s_all = s_all && s_capK >= 1.0f;
    // cuanto ocupa una persona con ese T. s_lodK = medido / calculado de los cuadros anteriores
    auto est = [&](const RtPerson& p, int c) { const UINT n = p.verts[c]; if (!(p.T > 0.0f)) return n; const float e = 3.0f * kLodTris / (p.T * p.T) * s_lodK; return e < (float)n ? (UINT)e : n; };
    const UINT capE = (UINT)((std::min)((float)cap, kPickVerts * 0.85f) * s_capK), capR = (UINT)(kMaxVerts * 0.85f * s_capK);   // personas, y con lo repetido de otras cascadas
    const float gsk = g_cfg.live[kRowLod][2]; const UINT gsV = 3u * (gsk > 0.0f ? (UINT)(std::clamp)(gsk * 1000.0f, 200000.0f, 5000000.0f) : kLodGs);
    if (lod) {
        // el que entra, por orden de cercania, mientras el GS no mire de mas; y el T de cada uno = q x distancia, con el q mas chico que hace entrar a todos
        float raw = 0; std::vector<RtPerson*> sel; for (auto* p : ord) { const float n = (float)p->verts[p->cas], px = 1.8f * s_pxScale / (std::max)(p->d, 0.3f);
            if (!sel.empty() && (px < kLodPx * (p->in ? 0.85f : 1.0f) || raw + n > (float)gsV * (p->in ? 1.1f : 1.0f) || (int)sel.size() >= kPeopleMax)) continue;
            raw += n; sel.push_back(p); }
        auto lodT = [](float q, float d) { const float t = q * (std::max)(d, 0.5f); return t < kLodMin ? 0.0f : (std::min)(t, kLodMax); };
        auto sum = [&](float q) { float a = 0; for (auto* p : sel) { const float n = (float)p->verts[p->cas], t = seen(p) ? lodT(q, p->d) : kLodOut; a += t > 0.0f ? (std::min)(n, 3.0f * kLodTris / (t * t) * s_lodK) : n; } return a; };
        const float det = g_cfg.live[kRowLod][1]; float lo = 0.0f, hi = 0.09f; const float room = capE * 0.85f;
        for (int i = 0; i < 14; i++) { const float q = 0.5f * (lo + hi); if (sum(q) > room) lo = q; else hi = q; }
        if (det > 0.0f) hi /= (std::clamp)(det, 0.25f, 1.0f);   // y881 < 1: mas livianas
        for (auto* p : ord) p->in = false;
        for (auto* p : sel) { p->in = true; const float t = seen(p) ? lodT(hi, p->d) : kLodOut;
            if (t == kLodOut) { p->T = kLodOut; continue; }   // nadie lo ve: lo justo para no perderlo en un corte de camara
            // en escalones y con margen: si el tamano cambiara de a poco, los triangulos entrarian y saldrian todo el tiempo (nada que vibre)
            if (t <= 0.0f) { if (p->T > 0.0f && (cutc || p->T > kLodMin * 1.5f)) p->T = 0.0f; }
            else { const float st = (std::min)(kLodMax, kLodMin * powf(2.0f, 0.5f * ceilf(2.0f * log2f(t / kLodMin) - 0.001f)));
                if (cutc || p->T <= 0.0f || t > p->T * 1.05f || st < p->T * 0.6f) p->T = st; } }
    } else for (auto& p : s_ppls) p.T = 0.0f;
    UINT tot = 0; bool full = false; s_lodNear = s_lodFar = 0; s_selN = 0; s_people = 0; s_farSel = 0; s_heavy = 0; s_heavyN = 0;
    for (auto* p : ord) { const UINT n = est(*p, p->cas); const bool in = lod ? p->in : s_all || (!full && s_people < kPeopleMax && (tot + n <= capE || !tot && n <= kPickVerts)); if (!lod && !in && n <= capE / 2) full = true;   // la primera persona que no entra cierra la lista (algo enorme no). La mas cercana entra siempre
        if (n > s_heavy) { s_heavy = n; s_heavyN = p->n[p->cas]; }
        p->in = in; if (in) { tot += n; s_people++; s_selN += p->n[p->cas]; if (s_people == 1) s_lodNear = p->T; if (seen(p)) s_lodFar = p->T; s_farSel = (std::max)(s_farSel, p->d); } }
    for (;; lv--) { UINT n = 0, g = 0; for (auto& p : s_ppls) if (p.in) for (int c = 0; c < 3; c++) if (maskOf(p) & (1u << c)) { n += est(p, c); g += p.verts[c]; } s_expect = n; if ((n <= capR && (!lod || g <= 2 * gsV)) || !lv) break; }
    s_wantV = tot;
    // cuanto se nota: alto en pixeles de la persona mas cercana. En un corte de camara vale el valor nuevo de una; si no, de a poco
    const float u = (std::clamp)((s_nearPx - kPxOff) / (kPxOn - kPxOff), 0.0f, 1.0f), kT = u * u * (3.0f - 2.0f * u), vT = s_all ? 120.0f : (std::max)(lod ? s_farSel * 1.15f + 1.0f : s_farSel, 2.0f);
    { static double tk = 0; const double tn = Now(); s_dtF = (float)(std::clamp)(tn - tk, 0.0, 0.25); tk = tn; }
    if (cutc || s_view <= 0.0f) { s_k = kT; s_view = vT; } else {
        // (26/12 tc7k1c) por TIEMPO y no por cuadro: a 8 cuadros por segundo el 0.15 por cuadro tardaba mas de 1 s y despues de un zoom quedaba la sombra blanda del juego
        auto a = [&](float tau) { return 1.0f - expf(-s_dtF / tau); };
        s_k += (kT - s_k) * a(0.10f); s_view += (vT - s_view) * (vT < s_view ? a(0.05f) : a(0.12f)); if (kT <= 0.0f && s_k < 0.02f) s_k = 0.0f; }
    // personas de cada cascada para el GS (se escribe entre un cuadro y otro: vale para todo lo que se ejecute despues)
    struct { float n[4]; float p[kPeopleMax][4]; float q[kOutMax][4]; float l[kPeopleMax]; } cb[3] = {};
    for (auto& p : s_ppls) { if (!p.in) continue; const float t = (float)(std::min)(now - p.f, 15), v = sqrtf(p.v[0] * p.v[0] + p.v[2] * p.v[2]), R = 1.5f + (std::min)(v * 2.0f, 0.5f);
        for (int c = 0; c < 3; c++) if (maskOf(p) & (1u << c)) { cb[c].l[(int)cb[c].n[0]] = p.T; float* o = cb[c].p[(int)cb[c].n[0]]; o[0] = p.p[0] + p.v[0] * t; o[1] = p.p[1]; o[2] = p.p[2] + p.v[2] * t; o[3] = R * R; cb[c].n[0] += 1.0f; } }
    if (s_capK < 1.0f) for (auto& p : s_ppls) { if (p.in) continue; const float t = (float)(std::min)(now - p.f, 15), x = p.p[0] + p.v[0] * t, z = p.p[2] + p.v[2] * t;   // falta lugar: los pegados a un elegido se quedan con lo suyo afuera
        for (int c = 0; c < 3; c++) { bool nr = false; for (int i = 0; i < (int)cb[c].n[0] && !nr; i++) { const float dx = cb[c].p[i][0] - x, dz = cb[c].p[i][2] - z; nr = dx * dx + dz * dz < 3.5f * 3.5f; }
            if (nr && cb[c].n[1] < kOutMax) { float* o = cb[c].q[(int)cb[c].n[1]]; o[0] = x; o[1] = p.p[1]; o[2] = z; cb[c].n[1] += 1.0f; } } }
    for (int c = 0; c < 3; c++) g_dev.imm->UpdateSubresource(s_ppl[c], 0, nullptr, &cb[c], 0, 0);

    // modelos que usa alguna de ellas, por cascada. Los que no se vieron en la ultima lectura no estan en la tabla: se capturan igual y elige el GS
    std::unordered_map<uint64_t, unsigned> geo;
    for (int c = 0; c < 3; c++) for (auto& a : s_samp[c].v) { unsigned& g = geo.try_emplace(a.key, 7u << 4).first->second; g &= ~(16u << c);
        if (!(g & (1u << c))) for (auto& p : s_ppls) if (p.in && (maskOf(p) & (1u << c))) { const float dx = a.p[0] - p.p[0], dz = a.p[2] - p.p[2]; if (dx * dx + dz * dz < 3.5f * 3.5f) { g |= 1u << c; break; } } }
    for (auto& g : geo) g.second = (g.second & 7u) | (g.second >> 4);
    for (auto& p : s_ppls) { p.h2 = p.h1; p.h1 = !p.in ? 0u : lv == 2 ? p.mask | all3 : lv == 1 ? p.mask : 1u << p.cas; }
    std::lock_guard<std::mutex> lk(s_mx);
    s_geo.swap(geo); s_sel = s_k > 0.0f && s_people > 0;
    if (cutc || now - s_sampAsk >= (std::min)(s_k <= 0.0f ? 10 : mov ? 2 : 5, s_dtF > 0.0f ? (std::max)(1, (int)(0.09f / s_dtF)) : 10)) s_want = true;   // (26/12) y nunca mas de ~0.09 s: con pocos cuadros por segundo la lista de jugadores quedaba vieja
}
// deja la salida de vertices vacia y en el principio para el cuadro que viene (el inmediato, entre el Present y la primera lista)
static void ResetCapture() {
    ID3D11DeviceContext* c = g_dev.imm;
    if (!s_sel) { s_bound = 0; s_dirty = true; return; }
    // lugares de este cuadro: lo que miden las personas elegidas, y nunca menos de lo que entro hace unos cuadros
    const UINT last = s_bound; UINT b = (std::max)((UINT)(s_expect * 1.3f), (UINT)(s_count * 1.15f)) + 6144u; b = (std::min)(kMaxVerts, (b + 3071u) / 3072u * 3072u);
    if (b < last && b > last - last / 5) b = last;   // no cambia por poco
    const bool full = s_dirty || b > last || s_count > last; s_bound = b; s_dirty = false;
    const UINT len = (full ? kMaxVerts : last) * kStride;
    for (UINT o = 0; o < len; o += kZeroBytes) { D3D11_BOX x{ 0, 0, 0, (std::min)(kZeroBytes, len - o), 1, 1 }; c->CopySubresourceRegion(s_so, 0, o, 0, 0, s_zero, 0, &x); }
    ID3D11VertexShader* oVS = nullptr; ID3D11PixelShader* oPS = nullptr; ID3D11GeometryShader* oGS = nullptr; ID3D11HullShader* oHS = nullptr; ID3D11DomainShader* oDS = nullptr; ID3D11InputLayout* oIL = nullptr; D3D11_PRIMITIVE_TOPOLOGY oT;
    c->VSGetShader(&oVS, nullptr, nullptr); c->PSGetShader(&oPS, nullptr, nullptr); c->GSGetShader(&oGS, nullptr, nullptr); c->HSGetShader(&oHS, nullptr, nullptr); c->DSGetShader(&oDS, nullptr, nullptr); c->IAGetInputLayout(&oIL); c->IAGetPrimitiveTopology(&oT);
    c->VSSetShader(s_rstVS, nullptr, 0); c->PSSetShader(nullptr, nullptr, 0); c->GSSetShader(s_rstGS, nullptr, 0); c->HSSetShader(nullptr, nullptr, 0); c->DSSetShader(nullptr, nullptr, 0); c->IASetInputLayout(nullptr); c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    UINT z = 0; c->SOSetTargets(1, &s_so, &z); c->Draw(3, 0); ID3D11Buffer* nb = nullptr; c->SOSetTargets(1, &nb, &z);
    c->VSSetShader(oVS, nullptr, 0); c->PSSetShader(oPS, nullptr, 0); c->GSSetShader(oGS, nullptr, 0); c->HSSetShader(oHS, nullptr, 0); c->DSSetShader(oDS, nullptr, 0); c->IASetInputLayout(oIL); c->IASetPrimitiveTopology(oT);
    if (oVS) oVS->Release(); if (oPS) oPS->Release(); if (oGS) oGS->Release(); if (oHS) oHS->Release(); if (oDS) oDS->Release(); if (oIL) oIL->Release();
}
// (01/01 tc7k1c) EL D3D12 SE CAYO (01/01 19:38, Agustin: "las sombras cargaron a medias"): al cargar el primer partido la placa reinicio su cola y los rayos y
// la sombra del estadio quedaban apagados hasta cerrar el juego. El D3D11 del juego sigue vivo: se suelta TODO lo del D3D12 y se arma de nuevo.
// Con cuidado: Windows cierra todo si la placa se reinicia 5 veces en 60 s, asi que se espera 90 s (y 5 minutos la segunda vez), dos veces como
// mucho por sesion, y solo si entra en la memoria de la placa. Con s_failed puesto ningun otro hilo usa nada de esto (On() da falso).
bool EstadioReset12();   // rtestadio.cpp
static void DropAll() {
    std::lock_guard<std::mutex> l1(s_scrMx); std::lock_guard<std::mutex> l2(s_mx);
    SafeRel(s_depthRTV); SafeRel(s_depth11); SafeRel(s_depth12); SafeRel(s_maskSRV); SafeRel(s_maskUAV); SafeRel(s_mask11); SafeRel(s_mask12); SafeRel(s_raw12);
    SafeRel(s_ambRaw12); SafeRel(s_ambTmp12); for (int i = 0; i < 2; i++) { SafeRel(s_ambH12[i]); SafeRel(s_ambZ12[i]); } SafeRel(s_ambCam12);
    SafeRel(s_ambSRV); SafeRel(s_ambUAV); SafeRel(s_amb11); SafeRel(s_amb12); SafeRel(s_albRTV); SafeRel(s_alb11); SafeRel(s_alb12); SafeRel(s_albPS);
    SafeRel(s_geoUAV); SafeRel(s_geoTex11); SafeRel(s_geoTex12); SafeRel(s_geo12); SafeRel(s_packCS); SafeRel(s_packCB); SafeRel(s_soSRV);
    SafeRel(s_blas); SafeRel(s_blasScratch); SafeRel(s_tlas); SafeRel(s_tlasScratch); SafeRel(s_inst); SafeRel(s_qheap); SafeRel(s_qread);
    SafeRel(s_so); SafeRel(s_zero); for (auto*& p : s_ppl) SafeRel(p); for (auto& g : s_gs) for (auto*& p : g) SafeRel(p);
    SafeRel(s_rstVS); SafeRel(s_rstGS); SafeRel(s_cntUAV); SafeRel(s_cnt); SafeRel(s_probe); for (auto*& p : s_probeSt) SafeRel(p);
    SafeRel(s_sceneSRV); SafeRel(s_scene); SafeRel(s_pvSRV); SafeRel(s_pv); SafeRel(s_fsVS); SafeRel(s_depthPS); SafeRel(s_neutral); SafeRel(s_rs); SafeRel(s_dss); SafeRel(s_bs);
    SafeRel(s_pso); SafeRel(s_psoF); SafeRel(s_psoA); SafeRel(s_psoAF); SafeRel(s_psoAF2); SafeRel(s_rootSig); SafeRel(s_heap);
    SafeRel(s_list); for (auto*& p : s_alloc) SafeRel(p); SafeRel(s_fence11); SafeRel(s_fence12); SafeRel(s_q); SafeRel(s_d12);
    for (auto& v : s_allocFv) v = 0; for (bool& v : s_ambTimed) v = false; s_allocIx = 0; s_fv = 0; s_w = s_h = s_w2 = s_h2 = 0; s_ambLast = -100;
    s_runF = -100000; s_warm = 0; s_blasUpd = false; s_blasTris = 0; s_blasSel = -1; s_blasAge = 0; s_maskWhite = s_ambZero = false; s_ambFail.clear();
    for (auto& q : s_pr) { q.frame = -1; q.p.clear(); } s_prIx = 0; s_sel = false; s_bound = 0; s_dirty = true;
}
static void Revive() {
    if (s_lostT < 0.0 || !s_failed.load() || (g_cfg.live[kRowUser][0] <= 0.5f && g_cfg.live[kRowAmb][0] <= 0.5f) || s_revive >= 2 || Now() - s_lostT < (s_revive ? 300.0 : 90.0)) return;
    static double next = 0; const double t = Now(); if (t < next) return; next = t + 5.0;
    if (!g_dev.dev || g_dev.dev->GetDeviceRemovedReason() != S_OK) return;
    double use = 0, bud = 0; const bool mem = VramNow(use, bud);
    if (mem && bud - use < 400.0) { static bool said = false; if (!said) { said = true; Log("rayos: se volveran a armar cuando haya lugar en la placa (%.0f de %.0f MB)", use, bud); } return; }
    if (!EstadioReset12()) return;   // esta leyendo la geometria: en un rato
    DropAll(); s_revive++; s_lostT = -1.0; s_failTxt.clear(); s_failed = false;
    Log("rayos: el D3D12 se habia caido: se arma de nuevo (vez %d de 2), placa %.0f de %.0f MB", s_revive, use, bud);
    InitD3D12();
}
void RtShadowPresent() {
    Revive();
    float* I = g_cfg.live[kRowInfo];
    { std::lock_guard<std::mutex> lk(s_mx); s_gpu = RtRec{}; s_gsLast = s_gsSince; s_gsSince = 0; s_probeSince = 0; } s_traced = false;
    float* J = g_cfg.live[kRowAmbInfo];
    if ((On() || EstadioOn()) && !s_triedInit) { s_triedInit = true; InitD3D12(); }   // (24/12) el estadio usa el mismo puente aunque la sombra y la luz de los jugadores esten apagadas
    if (!On()) { s_offF = PresentNo(); for (int i = 0; i < 4; i++) I[i] = J[i] = 0.0f; s_sel = false; s_bound = 0; s_dirty = true; return; }
    if (!s_ready) { I[0] = J[0] = 0.0f; return; }
    if (PresentNo() - s_sunSeen.load(std::memory_order_relaxed) > 30) s_offF = PresentNo();   // (02/01) menu o carga: al volver, unos cuadros solo arman la escena, igual que al venir de la vista original
    s_presents++; s_totFrames++;
    const bool fresh = ReadPositions(); ChoosePeople(fresh); ResetCapture();
    J[0] = AmbOn() && !FreeSun() ? s_k : 0.0f; J[1] = s_view; J[2] = s_msAmb; J[3] = s_albUsed ? 1.0f : 0.0f;
    I[0] = FreeSun() || !SunOn() ? 0.0f : 1.0f; I[1] = (float)s_mode; I[2] = s_msAvg; I[3] = (float)s_lastTris / 1000.0f;   // la mascara siempre es de este cuadro o blanca
    const double t = Now();
    if (t - s_logT > 10.0) {
        if (s_msN) { s_msAvg = (float)(s_msAcc / s_msN); }
        if (s_msAmbN) s_msAmb = (float)(s_msAmbAcc / s_msAmbN);
        if (AmbOn()) Log("rayos: luz de ambiente en %u cuadros, GPU %.2f ms, %s", s_ambRuns - s_ambLog, s_msAmb, s_albUsed ? "con el color de lo que rebota" : "color neutro (todavia sin el albedo)");
        s_ambLog = s_ambRuns; s_msAmbAcc = 0; s_msAmbN = 0;
        const int runs = s_runs - s_runsLog;
        Log("rayos: %d trazados en %d cuadros (%s), GPU %.2f ms | %u triangulos (de %u a %u en estos cuadros, vacios %d, llenos %d, tope x%.2f), %u por el GS, lugar %u | %s %d personas (%d mallas) hasta %.1f m, pedian %u triangulos; %d personas vistas en %d lecturas, %d modelos, la mas pesada %u triangulos en %u mallas | la mas cercana mide %.0f px, fuerza %.2f, alcance %.1f m, ojo %.1f %.1f %.1f | cascadas con dibujos %d / %d / %d cuadros | sin trazar: camara abierta %d, sin camara %d, sin mallas %d, otra pantalla %d | mallas tarde %d, en la lista del sol %d, sin lugar %d | salteados: pelo %d, no triangulos %d, HS / GS %d, sin salida %d | sol en el mundo %.3f %.3f %.3f",
            runs, s_presents, s_mode == 1 ? "en la pasada del sol" : s_mode == 2 ? "antes de la lista del sol" : "sin pasada del sol", s_msAvg, s_lastTris, s_cntMin == ~0u ? 0u : s_cntMin, s_cntMax, s_empty, s_full, s_capK, s_gsLast / 3, s_bound / 3,
            s_all ? "entran todas:" : "las mas cercanas:", s_people, s_selN, s_farSel, s_needVerts / 3, (int)s_ppls.size(), s_samples, (int)s_geo.size(), s_heavy / 3, s_heavyN, s_nearPx, s_k, s_view, s_eye[0], s_eye[1], s_eye[2], s_casN[0], s_casN[1], s_casN[2],
            s_why[kFar], s_why[kNoScene], s_why[kNoTris], s_why[kNoScreen], s_why[kLate], s_why[kSameList], s_overflow.exchange(0),
            s_skip[0].exchange(0), s_skip[1].exchange(0), s_skip[2].exchange(0), s_skip[3].exchange(0), s_sunLog[0], s_sunLog[1], s_sunLog[2]);
        Log("rayos: jugadores que faltaron: camara en movimiento %d de %d cuadros, quieta %d de %d; seguidos como mucho %d%s", s_mvLoss[1], s_mvN[1], s_mvLoss[0], s_mvN[0], s_mvRunMax, g_cfg.live[857][1] < 0.5f ? "" : " (refuerzo al girar APAGADO, y857 = 1)");
        if (s_lod) Log("rayos: mallas livianas: triangulo minimo %.1f mm en el jugador mas cercano, %.1f mm en el mas lejano de los %d que se ven; lugar calculado %u, entraron %u (correccion x%.2f)", s_lodNear * 1000.0f, s_lodFar * 1000.0f, s_seenN, s_expect / 3, s_lastTris, s_lodK);
        for (int i = 0; i < 2; i++) s_mvN[i] = s_mvLoss[i] = 0; s_mvRunMax = 0;
        s_cntMin = ~0u; s_cntMax = 0; s_empty = 0; s_full = 0; s_samples = 0; for (int& n : s_casN) n = 0;
        if (s_refits || g_cfg.live[905][0] > 0.5f) { Log("rayos: malla actualizada %u veces, armada entera %u (x905 = %.0f, rearmado cada %d como mucho)", s_refits, s_builds, g_cfg.live[905][0], kRefitMax); }
        s_refits = 0; s_builds = 0;
        if (s_msAvg > 2.5f) Log("rayos: AVISO: el trazado pasa de 2.5 ms por cuadro (%.2f): bajar w800 (miles de triangulos, 0 = 300) o apagar x800", s_msAvg);
        for (int i = 0; i < 4; i++) s_totWhy[i] += (unsigned)s_why[i]; for (int& w : s_why) w = 0; s_presents = 0; s_runsLog = s_runs; s_msAcc = 0; s_msN = 0; s_logT = t;
    }
}

// (22/12 tc7k1c) estado para la revision de sistemas y las vistas (hilo del Present)
void RtShadowGetStatus(RtStatus& o) {
    o = RtStatus(); o.on = g_cfg.live[kRowUser][0] > 0.5f; o.tried = s_triedInit; o.ready = s_ready; if (s_failed.load()) o.fail = s_failTxt;
    o.frames = s_totFrames; o.runs = (unsigned)s_runs; for (int i = 0; i < 4; i++) o.why[i] = s_totWhy[i] + (unsigned)s_why[i];
    o.ms = s_msN ? (float)(s_msAcc / s_msN) : s_msAvg; o.nearPx = s_nearPx; o.minPx = kPxOff; o.k = s_k; o.farM = s_farSel; o.people = s_people; o.meshes = s_selN; o.tris = s_lastTris; o.asked = s_needVerts / 3; o.all = s_all; o.empty = s_totEmpty; o.full = s_totFull; o.got = s_gotK; o.loss = s_totLoss; o.turn = s_turn; o.moving = s_moving;
    o.amb = g_cfg.live[kRowAmb][0] > 0.5f; o.ambFail = s_ambFail; o.ambRuns = s_ambRuns; o.ambMs = s_msAmbN ? (float)(s_msAmbAcc / s_msAmbN) : s_msAmb; o.albedo = s_albUsed;
}
std::string RtShadowProbeText() {
    RtStatus s; RtShadowGetStatus(s); char b[600];
    if (!s.on && !s.amb) return "rayos (RTX): sombra del sol apagada (x800 = 0) y luz de ambiente apagada (x808 = 0)";
    if (!s.fail.empty()) return "sombra del sol con rayos (RTX): NO arranco: " + s.fail;
    if (!s.ready) return "sombra del sol con rayos (RTX): prendida, todavia sin arrancar";
    snprintf(b, sizeof b, "sombra del sol con rayos (RTX): %s%u trazados en %u cuadros desde el arranque, %.2f ms de placa; %s %d personas (%d mallas) hasta %.1f m, %u triangulos de %u pedidos; el jugador mas cercano mide %.0f px (desde %.0f px se trazan), fuerza %.2f; sin trazar: camara abierta %u, sin camara %u, sin mallas %u, otra pantalla %u",
        s.on ? "" : "APAGADA; ", s.runs, s.frames, s.ms, s.all ? "entran todas:" : "las mas cercanas:", s.people, s.meshes, s.farM, s.tris, s.asked, s.nearPx, s.minPx, s.k, s.why[0], s.why[1], s.why[2], s.why[3]);
    std::string o = b;
    if (!s.amb) o += "\r\nluz de ambiente con rayos: apagada (x808 = 0)";
    else if (!s.ambFail.empty()) o += "\r\nluz de ambiente con rayos: NO arranco: " + s.ambFail;
    else { snprintf(b, sizeof b, "\r\nluz de ambiente con rayos: %u trazados, %.2f ms de placa, rebote %s", s.ambRuns, s.ambMs, s.albedo ? "con el color de cada cosa" : "de color neutro"); o += b; }
    return o;
}
ID3D11ShaderResourceView* RtShadowMaskSRV() { return s_ready ? s_maskSRV : nullptr; }
// (24/12 tc7k1c) lo que usa el estadio (rtestadio.cpp)
ID3D12Device5* RtShadowDevice12() { return s_ready ? s_d12 : nullptr; }
bool RtShadowShared11(const D3D11_TEXTURE2D_DESC& d, ID3D11Texture2D** o11, ID3D12Resource** o12, const char* what, bool* sim) { return Shared11(d, o11, o12, what, sim); }
ID3D11GeometryShader* RtShadowAllGS(int layout) { return s_ready && layout >= 0 && layout < 2 ? s_gs[1][layout] : nullptr; }
bool RtShadowSunWorld(float o[3]) { const float l = s_sunLog[0] * s_sunLog[0] + s_sunLog[1] * s_sunLog[1] + s_sunLog[2] * s_sunLog[2]; if (!(l >= 0.5f) || !(l < 2.0f) || PresentNo() - s_sunLogF > 600 || FreeSun()) return false; for (int k = 0; k < 3; k++) o[k] = s_sunLog[k] / sqrtf(l); return true; }

} // namespace fx
