// PES21 FX (24/12 tc7k1c) - EL ESTADIO EN LOS RAYOS (filas 890 a 893)
// Agustin 24/12: "quiero un cambio notorio y mejor en el lumen y con la ayuda de rtx, darle sombras reales, iluminacion global, mejores sombras en el
// estadio". Hasta hoy la escena de rayos tenia solo jugadores: la sombra del techo y de las tribunas era la del juego y la luz de ambiente no sabia
// que hay un estadio alrededor.
// DE DONDE SALE LA GEOMETRIA: al cargar el partido el motor dibuja el estadio ENTERO una vez desde el sol (FUN_1416c0410 "PrecomputeShadow", caja de
// 270 x 50 x 230 m). OJO (partido del 24/12 01:17, "esperando la pasada" para siempre): lo opaco NO va a un mapa propio, va al MISMO mapa de las cascadas
// de los jugadores (ancho x 3 anchos; FUN_1418028b0 lo toma prestado) y de ahi se copia a los momentos; propio solo tiene el de lo que lleva agujeros.
// Por eso se pide la pasada con el partido ya andando y se mira ese mapa SOLO esos cuadros; de lo grabado se queda la matriz que abarca un estadio (las
// cascadas son mucho mas chicas) y un solo cuadro de los 4 que el motor repite. Ese dibujo se repite con un GS que devuelve cada triangulo al mundo (el mismo "primer triangulo de cada
// dibujo" de los jugadores, pes_rt_p0 / p1_gs) y cada dibujo escribe en SU lugar del buffer: no importa en que hilo ni en que orden se grabo.
// QUE SE HACE: 1) se lee en la CPU (una vez, en un hilo aparte), se tiran los planos de la cancha, lo repetido y lo raro, y se ordena por lugar;
// 2) escena de rayos fija en el D3D12, en una cola de COMPUTO propia: no frena al juego; 3) de a poco (ms por cuadro con tope) se calculan dos cosas
// que quedan fijas mientras no cambie el sol: el sol sobre la cancha (pes_est_sol_cs) y la luz de alrededor (pes_est_luz_cs). Leerlas despues cuesta
// unas pocas lecturas por pixel, en todas las camaras, y no vibran. 4) terminado, la escena se suelta: no queda memoria de placa ocupada salvo los
// dos resultados (~25 MB). Si algo no cierra (matriz rara, sin triangulos, otro exe) no se publica nada y queda la sombra del juego; lo dice el log.
#include "core.h"
#include <d3d11_4.h>
#include <d3d12.h>
#include <dxgi1_4.h>
#include <atomic>
#include <mutex>
#include <thread>
#include <memory>
#include <cmath>
#include <cstring>
#include <algorithm>
#include <vector>
#include <unordered_map>
#include <unordered_set>
#ifdef PES_HAVE_RTCS
#include "est_sol_cs.h"
#include "est_luz_cs.h"
#endif

namespace fx {
ID3D12Device5* RtShadowDevice12();   // rtshadow.cpp
bool RtShadowShared11(const D3D11_TEXTURE2D_DESC& d, ID3D11Texture2D** out11, ID3D12Resource** out12, const char* what, bool* sim);
ID3D11GeometryShader* RtShadowAllGS(int layout);

static const int kRow = 890, kRowL = 891, kRowS = 892, kRowI = 893;
static const UINT kStr = 16, kMaxV = 9000000;            // 3 millones de triangulos: 144 MB, solo mientras se lee
static const UINT kPvN = 16384;                             // una matriz por dibujo leido (1 MB)
static const UINT kChunk = 131072;                       // triangulos por pedazo de escena
static const float kX0 = -62.0f, kZ0 = -44.0f, kSX = 124.0f, kSZ = 88.0f;   // zona de la cancha (igual que pes_estadio.hlsli)
static const UINT kMapW = 4096, kMapH = 2912, kVolX = 64, kVolZ = 48, kVolY = 6, kVolRays = 512;
static const float kSunTan = 0.0047f;
static bool s_reb2 = false;   // (27/12) 909 x: segundo rebote entre tribunas y techo con que se calcula

struct Cap { UINT off, n, pv; uint64_t vs, ps; int f; int tex; };   // tex: textura de alfa del PS con agujeros (indice en s_tex), -1 = opaco
struct Geo { std::vector<float> p; std::vector<uint32_t> nrm; float lo[3], hi[3]; UINT tris = 0; };   // 9 floats por triangulo
struct Cons { float reg[4], sun[4]; UINT n[4], m[4]; };

static std::mutex s_mx;                                   // captura (contextos diferidos)
static ID3D11Buffer* s_so = nullptr; static ID3D11Buffer* s_pv = nullptr; static ID3D11Buffer* s_st = nullptr;
static std::vector<Cap> s_cap; static UINT s_head = 0, s_pvN = 0; static int s_f0 = -1, s_fLast = -1;
static std::unordered_map<uint64_t, std::pair<UINT, UINT>> s_byVs;   // VS -> dibujos, vertices (para el log)
static UINT s_full = 0, s_skLay = 0, s_skBone = 0, s_skMask = 0, s_skTopo = 0; static std::atomic<UINT> s_skCas{0}, s_skGs{0}, s_skCb{0}; static std::unordered_map<uint64_t, UINT> s_skVs;   // VS que no entraron
static std::atomic<int> s_winF{-1000}; static const int kWin = 12;   // cuadro en que se pidio la pasada, y cuantos cuadros se mira el mapa
static int s_sid = -2; static double s_tIn = 0;   // estadio de esta geometria / desde cuando se ve la cancha
static bool s_recOn = false; static std::atomic<bool> s_newCap{false};   // se esta grabando (con s_mx) / avisa al Present que empezo otra pasada
static std::atomic<bool> s_have{false};   // hay geometria de este estadio
static std::atomic<bool> s_arm{false}; static std::atomic<int> s_sunF{-100000}; static std::atomic<int> s_seenRT{0};
enum { kIdle = 0, kRec, kCopy, kWork, kBuild, kSol, kLuz, kDone, kOff };
static std::atomic<int> s_state{kIdle}; static std::string s_why; static bool s_init = false;
static const char* kStN[] = { "esperando la pasada del estadio", "grabando", "leyendo", "ordenando", "armando la escena", "calculando el sol", "calculando la luz", "listo", "apagado" };
static int s_copyF = -100, s_noCapN = 0; static double s_tCap = 0, s_tState = 0; static bool s_ask = false, s_dry = false; std::string StadiumPassText();   // exepatch.cpp
static std::shared_ptr<Geo> s_geo; static std::atomic<int> s_workR{0}; static std::shared_ptr<Geo> s_workGeo; static std::string s_workTxt; static float s_capSun[3] = {};
// (26/12 PC, REPARTO_RAYOS punto 1) LOS DIBUJOS CON AGUJEROS. El partido de Agustin (26/12 05:42) dio "no sirve: matriz rara en 130": de los 650
// dibujos de la pasada, los 520 del estadio (VS 4ee98934) tienen un PS con discard y se tiraban todos por eso, aunque casi todos son opacos
// (techo, tribunas, paredes); quedaban solo los 130 de las cascadas. Ahora entran, se guarda la textura t0 de su PS y antes de leer los
// triangulos un compute mide en 256 puntos (mip de ~32 px) que parte de la textura pasa el recorte (alfa >= 0.5). Se tiran solo los de
// cobertura < w903 (0 = 0.6): redes, rejas, publico en tarjetas. w903 = -1: como antes (sin dibujos con agujeros).
static const UINT kTexMax = 2048;
static std::vector<ID3D11ShaderResourceView*> s_tex; static std::unordered_map<ID3D11ShaderResourceView*, int> s_texIx;   // con s_mx
static std::vector<float> s_cov; static UINT s_holesIn = 0, s_holesNoTex = 0;
static ID3D11ComputeShader* s_covCS = nullptr; static ID3D11Buffer* s_covBuf = nullptr; static ID3D11UnorderedAccessView* s_covUAV = nullptr; static ID3D11Buffer* s_covSt = nullptr;
static ID3D11Buffer* s_covCB = nullptr; static ID3D11SamplerState* s_covSmp = nullptr; static bool s_covTried = false; static UINT s_covN = 0;
static const char* kCovCS =
    "Texture2D<float4> T : register(t0); SamplerState S : register(s0); RWBuffer<float> O : register(u0);\n"
    "cbuffer C : register(b0) { uint idx; float lod; uint2 pad; };\n"
    "groupshared float g[256];\n"
    "[numthreads(16, 16, 1)] void main(uint3 t : SV_GroupThreadID, uint gi : SV_GroupIndex) {\n"
    "  g[gi] = T.SampleLevel(S, (t.xy + 0.5) / 16.0, lod).a >= 0.5 ? 1.0 : 0.0; GroupMemoryBarrierWithGroupSync();\n"
    "  [unroll] for (uint s = 128; s > 0; s >>= 1) { if (gi < s) g[gi] += g[gi + s]; GroupMemoryBarrierWithGroupSync(); }\n"
    "  if (gi == 0) O[idx] = g[0] / 256.0; }\n";
static void TexFree() { for (auto* v : s_tex) if (v) v->Release(); s_tex.clear(); s_texIx.clear(); }
// en el contexto inmediato, al cerrar la grabacion: una pasada por textura. Deja el estado del CS como estaba
static bool CovRun(ID3D11DeviceContext* c) {
    s_covN = 0; if (s_tex.empty()) return true;
    if (!s_covTried) { s_covTried = true;
        if (ID3DBlob* b = CompileSourceShader("pes_est_cov_cs", kCovCS, "cs_5_0")) { g_dev.dev->CreateComputeShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_covCS); b->Release(); }
        D3D11_BUFFER_DESC d{}; d.ByteWidth = kTexMax * 4; d.Usage = D3D11_USAGE_DEFAULT; d.BindFlags = D3D11_BIND_UNORDERED_ACCESS; g_dev.dev->CreateBuffer(&d, nullptr, &s_covBuf);
        if (s_covBuf) { D3D11_UNORDERED_ACCESS_VIEW_DESC u{}; u.Format = DXGI_FORMAT_R32_FLOAT; u.ViewDimension = D3D11_UAV_DIMENSION_BUFFER; u.Buffer.NumElements = kTexMax; g_dev.dev->CreateUnorderedAccessView(s_covBuf, &u, &s_covUAV); }
        d.BindFlags = 0; d.Usage = D3D11_USAGE_STAGING; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ; g_dev.dev->CreateBuffer(&d, nullptr, &s_covSt);
        D3D11_BUFFER_DESC cb{}; cb.ByteWidth = 16; cb.Usage = D3D11_USAGE_DEFAULT; cb.BindFlags = D3D11_BIND_CONSTANT_BUFFER; g_dev.dev->CreateBuffer(&cb, nullptr, &s_covCB);
        D3D11_SAMPLER_DESC sd{}; sd.Filter = D3D11_FILTER_MIN_MAG_MIP_LINEAR; sd.AddressU = sd.AddressV = sd.AddressW = D3D11_TEXTURE_ADDRESS_WRAP; sd.MaxLOD = D3D11_FLOAT32_MAX; g_dev.dev->CreateSamplerState(&sd, &s_covSmp);
        if (!s_covCS || !s_covUAV || !s_covSt || !s_covCB || !s_covSmp) Log("estadio: no se pudo armar la medida del alfa: los dibujos con agujeros entran todos"); }
    if (!s_covCS || !s_covUAV || !s_covSt || !s_covCB || !s_covSmp) return false;
    ID3D11ComputeShader* oCS = nullptr; ID3D11ClassInstance* oCI[256]; UINT oNCI = 256; c->CSGetShader(&oCS, oCI, &oNCI);
    ID3D11ShaderResourceView* oT = nullptr; c->CSGetShaderResources(0, 1, &oT); ID3D11UnorderedAccessView* oU = nullptr; c->CSGetUnorderedAccessViews(0, 1, &oU);
    ID3D11Buffer* oB = nullptr; c->CSGetConstantBuffers(0, 1, &oB); ID3D11SamplerState* oS = nullptr; c->CSGetSamplers(0, 1, &oS);
    c->CSSetShader(s_covCS, nullptr, 0); c->CSSetSamplers(0, 1, &s_covSmp); c->CSSetConstantBuffers(0, 1, &s_covCB); UINT keep = (UINT)-1; c->CSSetUnorderedAccessViews(0, 1, &s_covUAV, &keep);
    const UINT n = (std::min)((UINT)s_tex.size(), kTexMax);
    for (UINT i = 0; i < n; i++) { ID3D11ShaderResourceView* v = s_tex[i]; float lod = 0;
        { ID3D11Resource* r = nullptr; v->GetResource(&r); D3D11_RESOURCE_DIMENSION dim; if (r) { r->GetType(&dim); if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) { D3D11_TEXTURE2D_DESC t; ((ID3D11Texture2D*)r)->GetDesc(&t); lod = (std::max)(0.0f, log2f((float)(std::max)(t.Width, t.Height)) - 5.0f); } r->Release(); } }
        UINT k[4]; k[0] = i; memcpy(&k[1], &lod, 4); k[2] = k[3] = 0; c->UpdateSubresource(s_covCB, 0, nullptr, k, 0, 0);
        c->CSSetShaderResources(0, 1, &v); c->Dispatch(1, 1, 1); }
    ID3D11ShaderResourceView* nt = nullptr; c->CSSetShaderResources(0, 1, &nt);
    c->CopyResource(s_covSt, s_covBuf); s_covN = n;
    c->CSSetShader(oCS, oNCI ? oCI : nullptr, oNCI); c->CSSetShaderResources(0, 1, &oT); c->CSSetUnorderedAccessViews(0, 1, &oU, &keep); c->CSSetConstantBuffers(0, 1, &oB); c->CSSetSamplers(0, 1, &oS);
    if (oCS) oCS->Release(); for (UINT i = 0; i < oNCI; i++) if (oCI[i]) oCI[i]->Release(); if (oT) oT->Release(); if (oU) oU->Release(); if (oB) oB->Release(); if (oS) oS->Release();
    return true;
}
static float s_sun[3] = {}, s_pubSun[3] = {}; static float s_wSol = 0, s_wLuz = 0; static bool s_pub = false; static float s_size = 1.0f;   // s_size: tamano del sol (x894) con que se calcula

// ---- D3D12
static ID3D12Device5* s_d = nullptr; static ID3D12CommandQueue* s_q = nullptr; static ID3D12CommandAllocator* s_al = nullptr; static ID3D12GraphicsCommandList4* s_l = nullptr; static ID3D12Fence* s_fe = nullptr; static UINT64 s_fv = 0;
static ID3D12RootSignature* s_rs = nullptr; static ID3D12PipelineState* s_psS = nullptr; static ID3D12PipelineState* s_psL = nullptr; static ID3D12DescriptorHeap* s_hp = nullptr; static UINT s_inc = 0;
static ID3D12QueryHeap* s_qh = nullptr; static ID3D12Resource* s_qr = nullptr; static UINT64 s_freq = 0;
static ID3D11Texture2D* s_t11[2][2] = {}; static ID3D12Resource* s_t12[2][2] = {}; static ID3D11ShaderResourceView* s_srv[2][2] = {}; static bool s_bar[2][2] = {};   // [juego][0 sol, 1 luz]
static DXGI_FORMAT s_fSol = DXGI_FORMAT_R8_UNORM; static int s_front = 0;
static ID3D12Resource *s_vb = nullptr, *s_nrU = nullptr, *s_nrD = nullptr, *s_scr = nullptr, *s_tlas = nullptr, *s_tscr = nullptr, *s_inst = nullptr; static std::vector<ID3D12Resource*> s_blas;
static UINT s_step = 0, s_batch = 0, s_lastBatch = 0; static double s_msTot = 0; static float s_msLast = 0; static UINT64 s_vramMB = 0;

template<class T> static void Rel(T*& p) { if (p) { p->Release(); p = nullptr; } }
static bool On() { return g_cfg.live[kRow][0] > 0.5f && s_state.load() != kOff; }
bool EstadioOn() { return On(); }
static void Go(int st) { s_state.store(st); s_tState = Now(); }
static void Off(const char* w, HRESULT hr) { s_why = w; Log("estadio: APAGADO para esta sesion: %s (0x%08x). Queda la sombra del juego", w, (unsigned)hr); s_wSol = s_wLuz = 0; s_pub = false; s_arm = false; Go(kOff); }

// ---------------------------------------------------------------- captura
// OMSetRenderTargets: 1 = el mapa de las cascadas (ancho x 3 anchos, sin color) en los cuadros en que se pidio la pasada del estadio
static bool Win() { return PresentNo() - s_winF.load(std::memory_order_relaxed) <= kWin; }
int EstadioBind(UINT n, ID3D11RenderTargetView* const* rt, ID3D11DepthStencilView* d) {
    if (!d || !s_arm.load(std::memory_order_relaxed) || !Win()) return 0;
    if (rt) for (UINT i = 0; i < n && i < 8; i++) if (rt[i]) return 0;
    ID3D11Resource* r = nullptr; d->GetResource(&r); if (!r) return 0; int k = 0; D3D11_RESOURCE_DIMENSION dim; r->GetType(&dim);
    if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) { D3D11_TEXTURE2D_DESC t; ((ID3D11Texture2D*)r)->GetDesc(&t); if (t.Height == t.Width * 3 && t.Width >= 512 && t.SampleDesc.Count == 1) { k = 1; if (s_seenRT.fetch_add(1) == 0) Log("estadio: el mapa de sombras del juego es de %ux%u (formato %d)", t.Width, t.Height, (int)t.Format); } }
    r->Release(); return k;
}
void EstadioNoteSkip(int why, uint64_t vs) { if (!Win()) return; std::lock_guard<std::mutex> lk(s_mx); if (why == 0) s_skLay++; else if (why == 1) s_skBone++; else if (why == 2) s_skMask++; else s_skTopo++; if (why != 1 && s_skVs.size() < 64) s_skVs[vs]++; }
// el bytecode: tiene huesos en la entrada (VS) / descarta pixeles (PS con agujeros)?
static bool Chunk(const uint8_t* b, size_t n, uint32_t tag, uint32_t tag2, size_t& at, uint32_t& len) {
    auto u = [&](size_t o) { uint32_t v = 0; if (o + 4 <= n) memcpy(&v, b + o, 4); return v; }; if (!b || n < 36 || u(0) != 0x43425844u) return false;
    for (uint32_t i = 0, k = u(28); i < k && i < 32; i++) { const size_t c = u(32 + i * 4); if (u(c) == tag || u(c) == tag2) { at = c + 8; len = u(c + 4); return at + len <= n; } } return false;
}
bool EstadioVsSkinned(const void* code, size_t n) {
    const uint8_t* b = (const uint8_t*)code; size_t d; uint32_t l; if (!Chunk(b, n, 0x4e475349u, 0x4e475349u, d, l)) return false;   // ISGN
    uint32_t m = 0; memcpy(&m, b + d, 4); for (uint32_t e = 0; e < m && e < 32; e++) { uint32_t no = 0; if (d + 8 + e * 24 + 4 > n) break; memcpy(&no, b + d + 8 + e * 24, 4); if (d + no + 12 <= n && !_strnicmp((const char*)b + d + no, "BLENDINDICES", 12)) return true; } return false;
}
bool EstadioPsDiscards(const void* code, size_t n) {
    const uint8_t* b = (const uint8_t*)code; size_t d; uint32_t l; if (!Chunk(b, n, 0x58454853u, 0x52444853u, d, l)) return false;   // SHEX / SHDR
    const uint32_t nt = l / 4; auto t = [&](uint32_t i) { uint32_t v; memcpy(&v, b + d + (size_t)i * 4, 4); return v; };
    for (uint32_t i = 2; i < nt;) { const uint32_t k = t(i), op = k & 0x7ffu; if (op == 13u) return true; uint32_t len = op == 53u ? (i + 1 < nt ? t(i + 1) : 0) : (k >> 24) & 127u; if (!len) break; i += len; } return false;
}
// un dibujo de la pasada del estadio: donde escribe. Deja puesto b10 del GS con la matriz de la pasada
bool EstadioHolesOld() { return g_cfg.live[903][3] < -0.001f; }   // w903 negativo (y890 y z890 ya eran la mezcla y la vista de prueba de la tarjeta): los dibujos con agujeros no entran (como hasta el 26/12)
bool EstadioWant(ID3D11DeviceContext* c, UINT verts, int layout, uint64_t vs, uint64_t ps, EstTake& t, bool holes, ID3D11ShaderResourceView* alpha) {
    if (!s_arm.load() || !g_dev.dev || !verts || !Win()) return false;
    { D3D11_VIEWPORT vp{}; UINT nv = 1; c->RSGetViewports(&nv, &vp); if (nv && vp.TopLeftY > 1.0f) s_skCas++; }   // solo se cuenta: que matriz es la del estadio se decide en Work
    ID3D11GeometryShader* gs = RtShadowAllGS(layout); if (!gs) { s_skGs++; return false; }
    ID3D11Buffer* b = nullptr; UINT first = 0, num = 0; ID3D11DeviceContext1* c1 = nullptr;
    if (FAILED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1))) c1 = nullptr;
    if (c1) c1->VSGetConstantBuffers1(2, 1, &b, &first, &num); else c->VSGetConstantBuffers(2, 1, &b);
    D3D11_BUFFER_DESC bd{}; if (b) b->GetDesc(&bd); const UINT o = first * 16; bool ok = b && o + 64 <= bd.ByteWidth; UINT copy = kPvN;
    if (ok) { std::lock_guard<std::mutex> lk(s_mx); const int f = PresentNo(); const int st = s_state.load();
        if (!s_recOn) {   // solo la pedida: cuando gira el sol el motor la rehace por su cuenta, pero el estadio es el mismo y no se lee otra vez
            if (st == kCopy || st == kWork || f - s_copyF < 3 || !s_ask) ok = false;
            else { s_cap.clear(); s_byVs.clear(); TexFree(); s_holesIn = s_holesNoTex = 0; s_head = s_pvN = 0; s_full = 0; s_f0 = f; s_tCap = Now(); s_ask = false; s_recOn = true; s_newCap = true; } }
        if (ok && !s_so) { D3D11_BUFFER_DESC d{}; d.ByteWidth = kMaxV * kStr; d.Usage = D3D11_USAGE_DEFAULT; d.BindFlags = D3D11_BIND_STREAM_OUTPUT | D3D11_BIND_VERTEX_BUFFER; g_dev.dev->CreateBuffer(&d, nullptr, &s_so);
            d.ByteWidth = kPvN * 64; d.BindFlags = D3D11_BIND_VERTEX_BUFFER; if (!s_pv) g_dev.dev->CreateBuffer(&d, nullptr, &s_pv); if (!s_so || !s_pv) { Rel(s_so); ok = false; s_full++; } }
        if (ok && s_head + verts > kMaxV) { s_full++; ok = false; }
        if (ok) { const UINT pv = s_pvN < kPvN ? s_pvN++ : kPvN; copy = pv;   // una copia por dibujo: el juego reescribe el mismo buffer entre el estadio y las cascadas
            int tex = -1;
            if (holes) { s_holesIn++;
                if (!alpha) s_holesNoTex++;
                else { auto it = s_texIx.find(alpha); if (it != s_texIx.end()) tex = it->second; else if (s_tex.size() < kTexMax) { tex = (int)s_tex.size(); alpha->AddRef(); s_tex.push_back(alpha); s_texIx[alpha] = tex; } } }
            s_cap.push_back({ s_head, verts, pv, vs, ps, f, tex }); auto& q = s_byVs[vs]; q.first++; q.second += verts; t.gs = gs; t.so = s_so; t.off = s_head * kStr; s_head += verts; s_fLast = f; } }
    if (ok) { if (c1 && num >= 16) c1->GSSetConstantBuffers1(10, 1, &b, &first, &num); else c->GSSetConstantBuffers(10, 1, &b);
        if (copy < kPvN) { D3D11_BOX x{ o, 0, 0, o + 64, 1, 1 }; c->CopySubresourceRegion(s_pv, 0, copy * 64, 0, 0, b, 0, &x); } }
    else if (!b || o + 64 > bd.ByteWidth) s_skCb++;
    if (b) b->Release(); if (c1) c1->Release(); return ok;
}
void EstadioNoteSun() { s_sunF.store(PresentNo(), std::memory_order_relaxed); }   // pasada del sol que usa el mapa del estadio (b8a2 / e9c1)

// ---------------------------------------------------------------- hilo aparte: de los vertices a la geometria
static uint32_t Spread(uint32_t v) { v &= 1023; v = (v | v << 16) & 0x030000FF; v = (v | v << 8) & 0x0300F00F; v = (v | v << 4) & 0x030C30C3; return (v | v << 2) & 0x09249249; }
static void Work(const float* V, const float* PV, std::vector<Cap> cap, std::wstring dump, std::vector<float> cov, float thr) {
    // (26/12) los dibujos con agujeros de poca cobertura (redes, rejas, publico en tarjetas) se quedan en la mascara del juego
    UINT holesOut = 0, holesKeep = 0, hist[5] = {};
    for (auto& d : cap) if (d.tex >= 0) { const float k = d.tex < (int)cov.size() ? cov[d.tex] : 1.0f; hist[(std::min)(4, (int)(k * 5.0f))]++; if (k < thr) { d.n = 0; holesOut++; } else holesKeep++; }
    if (holesOut + holesKeep) Log("estadio: dibujos con agujeros: %u quedan, %u afuera (cobertura < %.2f); cobertura 0-20 %% %u, 20-40 %u, 40-60 %u, 60-80 %u, 80-100 %u", holesKeep, holesOut, thr, hist[0], hist[1], hist[2], hist[3], hist[4]);
    char tx[700]; auto G = std::make_shared<Geo>(); s_workTxt.clear(); s_workGeo.reset(); float sun[3] = {};
    // la matriz: tiene que ser una camara paralela (fila w = 0 0 0 w) que abarca un estadio. De su eje de profundidad sale el sol de la pasada
    std::vector<int> good(kPvN + 1, -1); float half = 0;
    auto check = [&](UINT i) { if (i >= kPvN) return false; if (good[i] >= 0) return good[i] == 1; const float* m = PV + i * 16; const float wx = fabsf(m[12]) + fabsf(m[13]) + fabsf(m[14]);
        const float lx = sqrtf(m[0] * m[0] + m[1] * m[1] + m[2] * m[2]), ly = sqrtf(m[4] * m[4] + m[5] * m[5] + m[6] * m[6]), lz = sqrtf(m[8] * m[8] + m[9] * m[9] + m[10] * m[10]);
        const bool ok = wx < 1e-5f && fabsf(m[15] - 1.0f) < 1e-3f && lx > 1e-6f && ly > 1e-6f && lz > 1e-8f && 1.0f / lx > 60.0f && 1.0f / ly > 20.0f; good[i] = ok;
        if (ok) { half = 1.0f / lx; const float s = m[9] >= 0 ? 1.0f : -1.0f; for (int k = 0; k < 3; k++) sun[k] = s * m[8 + k] / lz; } return ok; };
    UINT badPv = 0, empty = 0, flat = 0, thin = 0, dup = 0, total = 0; std::unordered_set<uint64_t> seen; std::vector<std::pair<uint32_t, uint32_t>> ord; std::vector<const float*> tri;
    // un solo cuadro: el que mas triangulos trae con la matriz del estadio (el motor repite la pasada 4 veces corrida medio punto)
    std::unordered_map<int, UINT> perF; for (auto& d : cap) if (check(d.pv)) perF[d.f] += d.n; int bestF = -1; UINT bestN = 0; for (auto& q : perF) if (q.second > bestN || (q.second == bestN && q.first < bestF)) { bestN = q.second; bestF = q.first; }
    { std::string v; std::unordered_map<uint64_t, std::pair<UINT, UINT>> by; for (auto& d : cap) if (d.f == bestF && check(d.pv)) { auto& q = by[d.vs]; q.first++; q.second += d.n / 3; } for (auto& q : by) { char x[80]; snprintf(x, sizeof x, " %016llx %u dibujos %u triangulos;", (unsigned long long)q.first, q.second.first, q.second.second); if (v.size() < 700) v += x; }
      Log("estadio: %u cuadros con la matriz del estadio, se usa uno con %u triangulos |%s", (UINT)perF.size(), bestN / 3, v.c_str()); }
    for (auto& d : cap) { total += d.n / 3; if (!check(d.pv)) { badPv++; continue; } if (d.f != bestF) continue; const float* v = V + (size_t)d.off * 4;
        if (d.n < 3 || v[3] < 0.5f) { empty++; continue; }
        uint64_t h = d.n * 0x9E3779B97F4A7C15ull; for (UINT i = 0; i < (std::min)(d.n, 24u) * 4; i++) { uint32_t q; memcpy(&q, v + i, 4); h = (h ^ q) * 0x100000001b3ull; h ^= h >> 31; } if (!seen.insert(h).second) { dup++; continue; }
        for (UINT i = 0; i + 2 < d.n; i += 3, v += 12) { if (v[3] < 0.5f || v[7] < 0.5f || v[11] < 0.5f) continue; bool ok = true; for (int k = 0; k < 11 && ok; k++) if ((k & 3) != 3) ok = fabsf(v[k]) < 600.0f; if (!ok) continue;
            if ((std::max)(v[1], (std::max)(v[5], v[9])) < 0.12f) { flat++; continue; }   // el piso: la sombra cae ahi
            const float ax = v[4] - v[0], ay = v[5] - v[1], az = v[6] - v[2], bx = v[8] - v[0], by = v[9] - v[1], bz = v[10] - v[2], nx = ay * bz - az * by, ny = az * bx - ax * bz, nz = ax * by - ay * bx;
            if (nx * nx + ny * ny + nz * nz < 1e-12f) { thin++; continue; } tri.push_back(v); } }
    UINT n = (UINT)tri.size();
    if (n < 500) snprintf(tx, sizeof tx, "no sirve: %u dibujos, %u triangulos, quedan %u (matriz rara en %u, vacios %u, planos del piso %u)", (UINT)cap.size(), total, n, badPv, empty, flat);
    else {
        for (int k = 0; k < 3; k++) { G->lo[k] = 1e9f; G->hi[k] = -1e9f; } for (auto* v : tri) for (int j = 0; j < 3; j++) for (int k = 0; k < 3; k++) { G->lo[k] = (std::min)(G->lo[k], v[j * 4 + k]); G->hi[k] = (std::max)(G->hi[k], v[j * 4 + k]); }
        ord.resize(n); for (UINT i = 0; i < n; i++) { uint32_t c = 0; for (int k = 0; k < 3; k++) { const float m = (tri[i][k] + tri[i][4 + k] + tri[i][8 + k]) / 3.0f; c |= Spread((uint32_t)((m - G->lo[k]) / (std::max)(G->hi[k] - G->lo[k], 1e-3f) * 1023.0f)) << k; } ord[i] = { c, i }; }
        std::sort(ord.begin(), ord.end()); G->p.resize((size_t)n * 9); G->nrm.resize(n); G->tris = n;
        for (UINT i = 0; i < n; i++) { const float* v = tri[ord[i].second]; float* p = &G->p[(size_t)i * 9]; for (int j = 0; j < 3; j++) for (int k = 0; k < 3; k++) p[j * 3 + k] = v[j * 4 + k];
            const float a[3] = { p[3] - p[0], p[4] - p[1], p[5] - p[2] }, b[3] = { p[6] - p[0], p[7] - p[1], p[8] - p[2] }; float q[3] = { a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0] }; const float l = sqrtf(q[0] * q[0] + q[1] * q[1] + q[2] * q[2]); uint32_t w = 0;
            for (int k = 0; k < 3; k++) w |= (uint32_t)(std::clamp)((q[k] / l * 0.5f + 0.5f) * 1023.0f + 0.5f, 0.0f, 1023.0f) << (10 * k); G->nrm[i] = w; }
        snprintf(tx, sizeof tx, "%u triangulos de %u en %u dibujos; caja %.0f a %.0f, %.1f a %.1f, %.0f a %.0f m; media caja de la luz %.0f m, sol %.3f %.3f %.3f; afuera: piso %u, sin area %u, dibujos repetidos %u, vacios %u, matriz rara %u",
            n, total, (UINT)cap.size(), G->lo[0], G->hi[0], G->lo[1], G->hi[1], G->lo[2], G->hi[2], half, sun[0], sun[1], sun[2], flat, thin, dup, empty, badPv);
        // copia para revisarla sin el juego: "EST1", cuantos, sol, y 9 floats por triangulo. Una sola vez por estadio
        if (!dump.empty()) { UINT old = 0; if (FILE* f = _wfopen(dump.c_str(), L"rb")) { UINT h[2] = {}; if (fread(h, 4, 2, f) == 2) old = h[1]; fclose(f); }
            if (old != n) if (FILE* f = _wfopen(dump.c_str(), L"wb")) { const UINT h[2] = { 0x31545345u, n }; fwrite(h, 4, 2, f); fwrite(sun, 4, 3, f); fwrite(G->p.data(), 36, n, f); fclose(f); } }
        if (sun[1] > 0.03f) { memcpy(s_capSun, sun, sizeof sun); s_workGeo = G; }
    }
    s_workTxt = tx; s_workR.store(1);
}

// ---------------------------------------------------------------- D3D12
static ID3D12Resource* Buf(UINT64 size, D3D12_HEAP_TYPE heap, D3D12_RESOURCE_STATES st, bool uav) {
    D3D12_HEAP_PROPERTIES hp{}; hp.Type = heap; D3D12_RESOURCE_DESC rd{}; rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER; rd.Width = (std::max)(size, (UINT64)256); rd.Height = 1; rd.DepthOrArraySize = 1; rd.MipLevels = 1; rd.SampleDesc.Count = 1; rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR; rd.Flags = uav ? D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS : D3D12_RESOURCE_FLAG_NONE;
    ID3D12Resource* r = nullptr; return SUCCEEDED(s_d->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd, st, nullptr, __uuidof(ID3D12Resource), (void**)&r)) ? r : nullptr;
}
static void FreeScene() { Rel(s_vb); Rel(s_nrU); Rel(s_nrD); Rel(s_scr); Rel(s_tlas); Rel(s_tscr); Rel(s_inst); for (auto*& b : s_blas) Rel(b); s_blas.clear(); s_vramMB = 0; }   // solo con la cola quieta
static bool Quiet() { return !s_fe || s_fe->GetCompletedValue() >= s_fv; }
static bool Init() {
#ifndef PES_HAVE_RTCS
    Off("la DLL se armo sin los shaders de rayos", E_NOTIMPL); return false;
#else
    if (s_init) return true; if (!(s_d = RtShadowDevice12())) return false;   // el puente todavia no arranco
    HRESULT hr; D3D12_COMMAND_QUEUE_DESC qd{}; qd.Type = D3D12_COMMAND_LIST_TYPE_COMPUTE;
    if (FAILED(hr = s_d->CreateCommandQueue(&qd, __uuidof(ID3D12CommandQueue), (void**)&s_q)) || FAILED(hr = s_d->CreateCommandAllocator(qd.Type, __uuidof(ID3D12CommandAllocator), (void**)&s_al)) ||
        FAILED(hr = s_d->CreateCommandList(0, qd.Type, s_al, nullptr, __uuidof(ID3D12GraphicsCommandList4), (void**)&s_l)) || FAILED(hr = s_d->CreateFence(0, D3D12_FENCE_FLAG_NONE, __uuidof(ID3D12Fence), (void**)&s_fe))) { Off("cola de computo", hr); return false; }
    s_l->Close(); s_l->SetName(L"estadio"); s_q->GetTimestampFrequency(&s_freq);
    typedef HRESULT (WINAPI *PfnSer)(const D3D12_ROOT_SIGNATURE_DESC*, D3D_ROOT_SIGNATURE_VERSION, ID3DBlob**, ID3DBlob**); HMODULE m = GetModuleHandleW(L"d3d12.dll"); PfnSer ser = m ? (PfnSer)GetProcAddress(m, "D3D12SerializeRootSignature") : nullptr; if (!ser) { Off("d3d12.dll", E_FAIL); return false; }
    // b0 constantes, t0 escena, t1 normales, tabla u0 (sol) u1 (luz)
    D3D12_DESCRIPTOR_RANGE rg{}; rg.RangeType = D3D12_DESCRIPTOR_RANGE_TYPE_UAV; rg.NumDescriptors = 2; D3D12_ROOT_PARAMETER rp[4] = {}; rp[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS; rp[0].Constants.Num32BitValues = sizeof(Cons) / 4;
    rp[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_SRV; rp[2].ParameterType = D3D12_ROOT_PARAMETER_TYPE_SRV; rp[2].Descriptor.ShaderRegister = 1; rp[3].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE; rp[3].DescriptorTable.NumDescriptorRanges = 1; rp[3].DescriptorTable.pDescriptorRanges = &rg;
    D3D12_ROOT_SIGNATURE_DESC sd{}; sd.NumParameters = 4; sd.pParameters = rp; ID3DBlob* sig = nullptr; ID3DBlob* er = nullptr; hr = ser(&sd, D3D_ROOT_SIGNATURE_VERSION_1, &sig, &er); if (er) er->Release(); if (FAILED(hr) || !sig) { Off("firma", hr); return false; }
    hr = s_d->CreateRootSignature(0, sig->GetBufferPointer(), sig->GetBufferSize(), __uuidof(ID3D12RootSignature), (void**)&s_rs); sig->Release(); if (FAILED(hr)) { Off("CreateRootSignature", hr); return false; }
    D3D12_COMPUTE_PIPELINE_STATE_DESC pd{}; pd.pRootSignature = s_rs; pd.CS = { g_estSolCS, sizeof g_estSolCS }; if (FAILED(hr = s_d->CreateComputePipelineState(&pd, __uuidof(ID3D12PipelineState), (void**)&s_psS))) { Off("shader del sol", hr); return false; }
    pd.CS = { g_estLuzCS, sizeof g_estLuzCS }; if (FAILED(hr = s_d->CreateComputePipelineState(&pd, __uuidof(ID3D12PipelineState), (void**)&s_psL))) { Off("shader de la luz", hr); return false; }
    D3D12_DESCRIPTOR_HEAP_DESC hd{}; hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV; hd.NumDescriptors = 4; hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE; if (FAILED(hr = s_d->CreateDescriptorHeap(&hd, __uuidof(ID3D12DescriptorHeap), (void**)&s_hp))) { Off("CreateDescriptorHeap", hr); return false; }
    s_inc = s_d->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
    D3D12_QUERY_HEAP_DESC qh{}; qh.Type = D3D12_QUERY_HEAP_TYPE_TIMESTAMP; qh.Count = 2; if (FAILED(s_d->CreateQueryHeap(&qh, __uuidof(ID3D12QueryHeap), (void**)&s_qh))) s_qh = nullptr; s_qr = Buf(16, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST, false);
    for (int j = 0; j < 2; j++) for (int k = 0; k < 2; k++) {   // dos juegos: uno se ve y el otro se calcula
        D3D11_TEXTURE2D_DESC t{}; t.Width = k ? kVolX : kMapW; t.Height = k ? kVolZ * kVolY * 6 : kMapH; t.MipLevels = t.ArraySize = 1; t.SampleDesc.Count = 1; t.Usage = D3D11_USAGE_DEFAULT; t.BindFlags = D3D11_BIND_UNORDERED_ACCESS | D3D11_BIND_SHADER_RESOURCE; t.Format = k ? DXGI_FORMAT_R16G16B16A16_FLOAT : s_fSol; bool sim = true;
        bool ok = RtShadowShared11(t, &s_t11[j][k], &s_t12[j][k], k ? "luz del estadio" : "sol del estadio", &sim); if (!ok && !k && s_fSol == DXGI_FORMAT_R8_UNORM) { t.Format = s_fSol = DXGI_FORMAT_R8G8_UNORM; ok = RtShadowShared11(t, &s_t11[j][k], &s_t12[j][k], "sol del estadio (RG8)", &sim); }
        if (!ok || FAILED(hr = g_dev.dev->CreateShaderResourceView(s_t11[j][k], nullptr, &s_srv[j][k]))) { Off("texturas compartidas", E_FAIL); return false; } s_bar[j][k] = !sim;
        D3D12_UNORDERED_ACCESS_VIEW_DESC v{}; v.Format = t.Format; v.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D; D3D12_CPU_DESCRIPTOR_HANDLE h = s_hp->GetCPUDescriptorHandleForHeapStart(); h.ptr += (SIZE_T)(j * 2 + k) * s_inc; s_d->CreateUnorderedAccessView(s_t12[j][k], nullptr, &v, h); }
    s_init = true; Log("estadio: listo para calcular (mapa del sol %ux%u = %.1f cm por punto, volumen %ux%ux%u, cola de computo aparte)", kMapW, kMapH, kSX / kMapW * 100.0f, kVolX, kVolZ, kVolY); return true;
#endif
}
static bool Begin() { HRESULT hr = s_al->Reset(); if (SUCCEEDED(hr)) hr = s_l->Reset(s_al, nullptr); if (FAILED(hr)) { Off("Reset", hr); return false; } if (s_qh) s_l->EndQuery(s_qh, D3D12_QUERY_TYPE_TIMESTAMP, 0); return true; }
static bool End() {
    if (s_qh && s_qr) { s_l->EndQuery(s_qh, D3D12_QUERY_TYPE_TIMESTAMP, 1); s_l->ResolveQueryData(s_qh, D3D12_QUERY_TYPE_TIMESTAMP, 0, 2, s_qr, 0); }
    HRESULT hr = s_l->Close(); if (FAILED(hr)) { Off("Close", hr); return false; } ID3D12CommandList* l[] = { s_l }; s_q->ExecuteCommandLists(1, l); hr = s_q->Signal(s_fe, ++s_fv); if (FAILED(hr) || s_d->GetDeviceRemovedReason() != S_OK) { Off("el D3D12 se cayo", hr); return false; } return true;
}
static float LastMs() { UINT64* t = nullptr; D3D12_RANGE r{ 0, 16 }, z{ 0, 0 }; float ms = 0; if (s_qr && s_freq && SUCCEEDED(s_qr->Map(0, &r, (void**)&t)) && t) { if (t[1] > t[0]) ms = (float)((double)(t[1] - t[0]) * 1000.0 / (double)s_freq); s_qr->Unmap(0, &z); } return ms; }
static void Uav(ID3D12Resource* r) { D3D12_RESOURCE_BARRIER b{}; b.Type = D3D12_RESOURCE_BARRIER_TYPE_UAV; b.UAV.pResource = r; s_l->ResourceBarrier(1, &b); }
static void Trans(ID3D12Resource* r, D3D12_RESOURCE_STATES a, D3D12_RESOURCE_STATES z) { D3D12_RESOURCE_BARRIER t{}; t.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION; t.Transition.pResource = r; t.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES; t.Transition.StateBefore = a; t.Transition.StateAfter = z; s_l->ResourceBarrier(1, &t); }
static void Table(int back) { s_l->SetComputeRootSignature(s_rs); s_l->SetDescriptorHeaps(1, &s_hp); D3D12_GPU_DESCRIPTOR_HANDLE h = s_hp->GetGPUDescriptorHandleForHeapStart(); h.ptr += (UINT64)(back * 2) * s_inc; s_l->SetComputeRootDescriptorTable(3, h); }

// un pedazo de la escena por cuadro; en el ultimo, la escena entera
static bool BuildStep() {
    const UINT n = s_geo->tris, chunks = (n + kChunk - 1) / kChunk; D3D12_RAYTRACING_GEOMETRY_DESC gd{}; gd.Type = D3D12_RAYTRACING_GEOMETRY_TYPE_TRIANGLES; gd.Flags = D3D12_RAYTRACING_GEOMETRY_FLAG_OPAQUE; gd.Triangles.VertexFormat = DXGI_FORMAT_R32G32B32_FLOAT; gd.Triangles.VertexBuffer.StrideInBytes = 12;
    D3D12_BUILD_RAYTRACING_ACCELERATION_STRUCTURE_DESC bb{}; bb.Inputs.Type = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL; bb.Inputs.Flags = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_BUILD_FLAG_PREFER_FAST_TRACE; bb.Inputs.NumDescs = 1; bb.Inputs.DescsLayout = D3D12_ELEMENTS_LAYOUT_ARRAY; bb.Inputs.pGeometryDescs = &gd; D3D12_RAYTRACING_ACCELERATION_STRUCTURE_PREBUILD_INFO pb{};
    if (!s_vb) {   // vertices y normales a la placa
        s_vb = Buf((UINT64)n * 36, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ, false); s_nrU = Buf((UINT64)n * 4, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ, false); s_nrD = Buf((UINT64)n * 4, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_COPY_DEST, false);
        gd.Triangles.VertexCount = kChunk * 3; s_d->GetRaytracingAccelerationStructurePrebuildInfo(&bb.Inputs, &pb); s_scr = Buf(pb.ScratchDataSizeInBytes, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, true); void* p = nullptr; D3D12_RANGE z{ 0, 0 };
        if (!s_vb || !s_nrU || !s_nrD || !s_scr || FAILED(s_vb->Map(0, &z, &p))) { Off("memoria de la escena del estadio", E_OUTOFMEMORY); return false; } memcpy(p, s_geo->p.data(), (size_t)n * 36); s_vb->Unmap(0, nullptr);
        if (FAILED(s_nrU->Map(0, &z, &p))) { Off("memoria de las normales", E_OUTOFMEMORY); return false; } memcpy(p, s_geo->nrm.data(), (size_t)n * 4); s_nrU->Unmap(0, nullptr); s_vramMB = pb.ScratchDataSizeInBytes >> 20;
        if (!Begin()) return false; s_l->CopyBufferRegion(s_nrD, 0, s_nrU, 0, (UINT64)n * 4); Trans(s_nrD, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE); return End(); }
    if (s_blas.size() < chunks) { const UINT i = (UINT)s_blas.size(), c = (std::min)(kChunk, n - i * kChunk); gd.Triangles.VertexCount = c * 3; gd.Triangles.VertexBuffer.StartAddress = s_vb->GetGPUVirtualAddress() + (UINT64)i * kChunk * 36;
        s_d->GetRaytracingAccelerationStructurePrebuildInfo(&bb.Inputs, &pb); ID3D12Resource* r = Buf(pb.ResultDataMaxSizeInBytes, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_RAYTRACING_ACCELERATION_STRUCTURE, true); if (!r) { Off("memoria de la escena del estadio", E_OUTOFMEMORY); return false; } s_blas.push_back(r); s_vramMB += pb.ResultDataMaxSizeInBytes >> 20;
        bb.DestAccelerationStructureData = r->GetGPUVirtualAddress(); bb.ScratchAccelerationStructureData = s_scr->GetGPUVirtualAddress(); if (!Begin()) return false; s_l->BuildRaytracingAccelerationStructure(&bb, 0, nullptr); Uav(r); Uav(s_scr); return End(); }
    std::vector<D3D12_RAYTRACING_INSTANCE_DESC> in(chunks); for (UINT i = 0; i < chunks; i++) { auto& d = in[i]; d = {}; d.Transform[0][0] = d.Transform[1][1] = d.Transform[2][2] = 1.0f; d.InstanceMask = 0xFF; d.InstanceID = i * kChunk; d.Flags = D3D12_RAYTRACING_INSTANCE_FLAG_TRIANGLE_CULL_DISABLE | D3D12_RAYTRACING_INSTANCE_FLAG_FORCE_OPAQUE; d.AccelerationStructure = s_blas[i]->GetGPUVirtualAddress(); }
    s_inst = Buf(chunks * sizeof(D3D12_RAYTRACING_INSTANCE_DESC), D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ, false); bb.Inputs.Type = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL; bb.Inputs.NumDescs = chunks; bb.Inputs.pGeometryDescs = nullptr; if (s_inst) bb.Inputs.InstanceDescs = s_inst->GetGPUVirtualAddress();
    s_d->GetRaytracingAccelerationStructurePrebuildInfo(&bb.Inputs, &pb); s_tlas = Buf(pb.ResultDataMaxSizeInBytes, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_RAYTRACING_ACCELERATION_STRUCTURE, true); s_tscr = Buf(pb.ScratchDataSizeInBytes, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, true); void* p = nullptr; D3D12_RANGE z{ 0, 0 };
    if (!s_inst || !s_tlas || !s_tscr || FAILED(s_inst->Map(0, &z, &p))) { Off("memoria de la escena del estadio", E_OUTOFMEMORY); return false; } memcpy(p, in.data(), chunks * sizeof in[0]); s_inst->Unmap(0, nullptr); bb.DestAccelerationStructureData = s_tlas->GetGPUVirtualAddress(); bb.ScratchAccelerationStructureData = s_tscr->GetGPUVirtualAddress();
    if (!Begin()) return false; s_l->BuildRaytracingAccelerationStructure(&bb, 0, nullptr); Uav(s_tlas); if (!End()) return false; s_step = 0; s_batch = 32; Go(kSol); return true;
}
// una tanda de la cuenta; el tamano se ajusta solo para gastar los ms pedidos
static bool BakeStep(bool luz) {
    const int back = 1 - s_front; const UINT total = luz ? kVolX * kVolZ * kVolY : kMapH; UINT n = (std::min)(s_batch, total - s_step); if (!Begin()) return false; Table(back);
    Cons k{}; k.reg[0] = kX0; k.reg[1] = kZ0; k.reg[2] = kSX; k.reg[3] = kSZ; memcpy(k.sun, s_sun, 12); k.sun[3] = kSunTan * s_size; k.n[0] = luz ? kVolX : kMapW; k.n[1] = luz ? kVolZ : kMapH; k.n[2] = s_step; k.n[3] = n; k.m[0] = kVolRays; k.m[1] = s_reb2 ? 1u : 0u; k.m[3] = s_geo->tris;
    ID3D12Resource* t = s_t12[back][luz]; const D3D12_RESOURCE_STATES ua = D3D12_RESOURCE_STATE_UNORDERED_ACCESS, co = D3D12_RESOURCE_STATE_COMMON; if (s_bar[back][luz]) Trans(t, co, ua);
    s_l->SetPipelineState(luz ? s_psL : s_psS); s_l->SetComputeRoot32BitConstants(0, sizeof k / 4, &k, 0); s_l->SetComputeRootShaderResourceView(1, s_tlas->GetGPUVirtualAddress()); s_l->SetComputeRootShaderResourceView(2, s_nrD->GetGPUVirtualAddress());
    if (luz) s_l->Dispatch((n + 31) / 32, 1, 1); else s_l->Dispatch(kMapW / 8, (n + 7) / 8, 1);
    if (s_bar[back][luz]) Trans(t, ua, co); if (!End()) return false; s_step += n; s_lastBatch = n; return true;
}
static float Ang(const float* a, const float* b) { return acosf((std::clamp)(a[0] * b[0] + a[1] * b[1] + a[2] * b[2], -1.0f, 1.0f)) * 57.29578f; }

// (01/01 tc7k1c) el D3D12 se cayo: suelta todo lo suyo para que rtshadow.cpp arme otro dispositivo. false = hay una lectura en curso, probar despues
bool EstadioReset12() {
    const int st = s_state.load(); if ((st == kRec && g_cfg.live[kRow][0] > 0.5f) || st == kCopy || st == kWork) return false;
    if (s_pub) { s_pub = false; return false; }   // otro hilo puede estar poniendo las tablas: primero dejan de darse y se sueltan en la vuelta que viene (5 s)
    FreeScene(); for (int j = 0; j < 2; j++) for (int k = 0; k < 2; k++) { Rel(s_srv[j][k]); Rel(s_t12[j][k]); Rel(s_t11[j][k]); s_bar[j][k] = false; }
    Rel(s_l); Rel(s_al); Rel(s_qh); Rel(s_qr); Rel(s_hp); Rel(s_psS); Rel(s_psL); Rel(s_rs); Rel(s_fe); Rel(s_q); s_d = nullptr;   // el dispositivo es de rtshadow.cpp
    s_fv = 0; s_step = 0; s_batch = 0; s_lastBatch = 0; s_front = 0; s_msLast = 0; s_msTot = 0; s_init = false; s_pub = false; s_wSol = s_wLuz = 0;
    s_have = false; s_geo.reset(); s_noCapN = 0; s_sid = -2; s_arm = false; s_why.clear(); Go(kIdle); return true;
}
void EstadioPresent() {
    float* S = g_cfg.live[kRowS]; float* I = g_cfg.live[kRowI]; static float redoL = 0; static double tLog = 0;
    if (g_cfg.live[kRow][0] <= 0.5f || s_state.load() == kOff) { s_arm = false; S[3] = 0; I[0] = 0; I[3] = (float)s_state.load(); return; }
    if (!Init()) { S[3] = 0; I[0] = 0; return; }
    if (!s_arm.load()) { s_arm = true; Log("estadio: listo para pedirle al juego la pasada con que dibuja la sombra del estadio"); }
    if (s_newCap.exchange(false)) Go(kRec);
    const int now = PresentNo(); const double t = Now(); int st = s_state.load(); const float dt = 1.0f / 40.0f; const bool inMatch = now - s_sunF.load() < 30;
    ID3D11DeviceContext* c = g_dev.imm; if (!inMatch) s_tIn = t;
    // otro estadio (lo informa Sider), o un rato largo sin ver la cancha y no se sabe cual es: lo calculado ya no vale
    // (02/01) con stadium-server varios estadios comparten el numero: cuenta tambien la carpeta
    { int sid = g_cfg.match.known ? g_cfg.match.stadium : -1; if (sid >= 0 && !g_cfg.match.stadiumPath.empty()) sid = (int)((((unsigned)std::hash<std::string>{}(g_cfg.match.stadiumPath) << 8) ^ (unsigned)sid) & 0x7fffffffu); static int s_gapF = 0; const bool back = inMatch && s_gapF > 900 && sid < 0; s_gapF = inMatch ? 0 : s_gapF + 1;
      if ((st == kDone || st == kIdle) && Quiet() && (sid != s_sid || back)) { if (s_have.load()) { Log("estadio: es otro (%d, antes %d): se lee de nuevo", sid, s_sid); FreeScene(); } s_have = false; s_pub = false; s_wSol = s_wLuz = 0; s_geo.reset(); s_noCapN = 0; s_sid = sid; Go(kIdle); st = kIdle; } }
    // se cerro la ventana y no se leyo nada: por que (el partido del 24/12 04:00 no dejo ningun dato)
    if (s_dry && !Win()) { s_dry = false; std::lock_guard<std::mutex> lk(s_mx); if (!s_recOn && st == kIdle) { std::string w; for (auto& q : s_skVs) { char x[48]; snprintf(x, sizeof x, " %016llx x%u;", (unsigned long long)q.first, q.second); if (w.size() < 900) w += x; }
        Log("estadio: NO se leyo nada en %d cuadros: %s; mapa de sombras puesto %d veces; afuera: VS que sale de otra forma %u, con huesos %u, con agujeros %u, otra cosa %u, sin GS %u, sin matriz %u |%s", kWin, StadiumPassText().c_str(), s_seenRT.load(), s_skLay, s_skBone, s_skMask, s_skTopo, s_skGs.load(), s_skCb.load(), w.c_str()); } }
    if (st == kRec) {   // termino la pasada: unos cuadros despues ya la ejecuto la placa
        std::lock_guard<std::mutex> lk(s_mx);
        if (!Win() && now - s_fLast > 4) { s_recOn = false; { Rel(s_st); D3D11_BUFFER_DESC d{}; d.ByteWidth = s_head * kStr + kPvN * 64; d.Usage = D3D11_USAGE_STAGING; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ; g_dev.dev->CreateBuffer(&d, nullptr, &s_st); }
            if (!s_st || !s_so) { Log("estadio: sin memoria para leer %u MB", (s_head * kStr) >> 20); Rel(s_so); Go(kIdle); }
            else { D3D11_BOX b{ 0, 0, 0, s_head * kStr, 1, 1 }; c->CopySubresourceRegion(s_st, 0, 0, 0, 0, s_so, 0, &b); c->CopySubresourceRegion(s_st, 0, s_head * kStr, 0, 0, s_pv, 0, nullptr); s_copyF = now; Go(kCopy);
                CovRun(c);   // (26/12) cobertura del alfa de cada textura de los dibujos con agujeros
                Log("estadio: dibujos con agujeros que entraron %u (sin textura %u, texturas distintas %u, medidas %u)", s_holesIn, s_holesNoTex, (UINT)s_tex.size(), s_covN);
                std::string v; for (auto& q : s_byVs) { char x[80]; snprintf(x, sizeof x, " %016llx: %u dibujos %u triangulos;", (unsigned long long)q.first, q.second.first, q.second.second / 3); if (v.size() < 900) v += x; }
                std::string w; for (auto& q : s_skVs) { char x[48]; snprintf(x, sizeof x, " %016llx x%u;", (unsigned long long)q.first, q.second); if (w.size() < 500) w += x; }
                Log("estadio: %d cuadros leidos (jugadores y estadio juntos): %u dibujos, %u triangulos, %u matrices; no entraron: sin lugar %u, VS que sale de otra forma %u, con huesos %u, con agujeros %u, otra cosa %u, en otra parte del mapa %u |%s | afuera:%s", s_fLast - s_f0 + 1, (UINT)s_cap.size(), s_head / 3, s_pvN, s_full, s_skLay, s_skBone, s_skMask, s_skTopo, s_skCas.load(), v.c_str(), w.c_str()); } }
    } else if (st == kCopy) { D3D11_MAPPED_SUBRESOURCE m{};
        std::vector<float> cov; bool covOk = s_covN == 0;
        if (!covOk) { D3D11_MAPPED_SUBRESOURCE q{}; if (SUCCEEDED(c->Map(s_covSt, 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &q)) && q.pData) { cov.assign((const float*)q.pData, (const float*)q.pData + s_covN); c->Unmap(s_covSt, 0); covOk = true; } }
        if (covOk && SUCCEEDED(c->Map(s_st, 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m)) && m.pData) { s_workR = 0; Go(kWork); const float* v = (const float*)m.pData; TexFree();
            const float thr = g_cfg.live[903][3] > 0.0f ? (std::min)(g_cfg.live[903][3], 1.0f) : 0.6f;
            std::thread(Work, v, v + (size_t)s_head * 4, s_cap, g_cfg.baseDir.empty() ? std::wstring() : g_cfg.baseDir + L"estadio_captura.bin", std::move(cov), thr).detach(); }
    } else if (st == kWork && s_workR.load() && Quiet()) { c->Unmap(s_st, 0); Rel(s_st);
        Log("estadio: %s (%.1f s desde la pasada)", s_workTxt.c_str(), t - s_tCap);
        { std::lock_guard<std::mutex> lk(s_mx); Rel(s_so); }
        s_have = s_workGeo != nullptr; if (s_workGeo) { s_geo = s_workGeo; s_workGeo.reset(); s_noCapN = 0; if (!RtShadowSunWorld(s_sun) || Ang(s_sun, s_capSun) > 3.0f) memcpy(s_sun, s_capSun, 12); s_size = RtSunSize(); s_reb2 = g_cfg.live[909][0] > 0.5f; s_msTot = 0; FreeScene(); Go(kBuild); } else Go(kIdle);
    } else if (st >= kBuild && st <= kLuz && Quiet()) {
        const float ms = s_fv ? LastMs() : 0; if (ms > 0) { s_msLast = ms; s_msTot += ms; } const float want = g_cfg.live[kRowL][2] > 0.0f ? (std::clamp)(g_cfg.live[kRowL][2], 0.2f, 8.0f) : 1.5f;
        if (st != kBuild && s_step && ms > 0.01f) s_batch = (UINT)(std::clamp)((float)s_lastBatch * (std::clamp)(want / ms, 0.25f, 2.0f), st == kSol ? 8.0f : 32.0f, st == kSol ? 1024.0f : 8192.0f) & ~(st == kSol ? 7u : 31u);
        if (st == kBuild) BuildStep();
        else if (st == kSol) { if (s_step < kMapH) BakeStep(false); else { s_step = 0; s_batch = 64; Go(kLuz); } }
        else if (s_step < kVolX * kVolZ * kVolY) BakeStep(true);
        else { s_front = 1 - s_front; memcpy(s_pubSun, s_sun, 12); s_pub = true; Go(kDone); Log("estadio: LISTO en %.1f s: %u triangulos, %.0f ms de placa repartidos, escena %llu MB (se suelta), sol %.3f %.3f %.3f", t - s_tCap, s_geo->tris, s_msTot, (unsigned long long)s_vramMB, s_sun[0], s_sun[1], s_sun[2]); }
    } else if (st == kDone) { if (s_tlas && Quiet() && t - s_tState > 20.0) FreeScene();
        float sn[3]; const bool okS = RtShadowSunWorld(sn) && sn[1] > 0.03f; if (!okS) memcpy(sn, s_pubSun, 12); if (inMatch && t - s_tState > 3.0 && (Ang(sn, s_pubSun) > 0.35f || fabsf(RtSunSize() / s_size - 1.0f) > 0.02f || (g_cfg.live[909][0] > 0.5f) != s_reb2)) { s_reb2 = g_cfg.live[909][0] > 0.5f;   // el sol se movio: se calcula otra vez, mientras se ve el de antes
            memcpy(s_sun, sn, 12); s_size = RtSunSize(); s_tCap = t; s_msTot = 0; s_step = 0; s_batch = 32; if (s_tlas) Go(kSol); else Go(kBuild); } }
    // el boton "calcular de nuevo" y el partido que no paso por la pasada (la DLL llego tarde): se le pide al motor que la dibuje otra vez
    const float rd = g_cfg.live[kRowL][3]; const bool btn = rd > 0.5f && redoL <= 0.5f; redoL = rd; st = s_state.load();
    if ((btn && (st == kDone || st == kIdle)) || (st == kIdle && !s_have.load() && inMatch && t - s_tIn > 2.0 && t - s_tState > (s_noCapN ? 8.0 : 0.0) && s_noCapN < 3)) { if (!btn) s_noCapN++; s_tState = t; { std::lock_guard<std::mutex> lk(s_mx); s_ask = true; s_skLay = s_skBone = s_skMask = s_skTopo = 0; s_skCas = s_skGs = s_skCb = 0; s_skVs.clear(); } StadiumPassText(); s_seenRT = 0; s_dry = true; s_winF = now; const bool ok = StadiumShadowRedraw(); Log("estadio: se le pide al motor que dibuje la sombra del estadio otra vez%s", ok ? "" : ": NO se pudo (exe distinto o sin partido)"); }
    // publicado: entra de a poco. Con otro sol (mas de 2 grados) o fuera del partido no vale
    float cur[3]; const bool same = !RtShadowSunWorld(cur) || Ang(cur, s_pubSun) < 2.0f, val = s_pub && inMatch && same; s_wSol = (std::clamp)(s_wSol + (val ? dt : -dt * 4), 0.0f, 1.0f); 
    // (27/12 tc7k1c) 909 y: con el sol libre girando, el cielo que tapan las tribunas NO depende del sol: sigue valiendo mientras se calcula de nuevo. Lo que
    // devuelven las tribunas al sol se va suave entre 4 y 25 grados (909 z, lo lee pes_estadio.hlsli); en ese rato cubre el rebote del juego (908)
    { float* K = g_cfg.live[909]; if (K[1] > 0.5f) { s_wLuz = (std::clamp)(s_wLuz + (s_pub && inMatch ? dt : -dt * 4), 0.0f, 1.0f); const float g = RtShadowSunWorld(cur) ? Ang(cur, s_pubSun) : 0.0f, q = (std::clamp)((25.0f - g) / 21.0f, 0.0f, 1.0f);
        K[2] = q * q * (3.0f - 2.0f * q); } else { s_wLuz = s_wSol; K[2] = 1.0f; } }
    if (!s_pub) s_wSol = s_wLuz = 0;
    for (int k = 0; k < 3; k++) S[k] = s_pubSun[k]; S[3] = s_wSol; I[0] = s_wLuz; I[1] = s_geo ? s_geo->tris / 1000.0f : 0.0f; I[2] = (float)s_msTot; I[3] = (float)s_state.load();
    if (t - tLog > 30.0) { tLog = t; if (inMatch) Log("%s", EstadioText().c_str()); }
}
std::string EstadioText() {
    char b[400]; if (g_cfg.live[kRow][0] <= 0.5f) return "estadio en los rayos: apagado (x890 = 0)"; const int st = s_state.load(); if (st == kOff) return "estadio en los rayos: NO arranco: " + s_why;
    snprintf(b, sizeof b, "estadio en los rayos: %s; %u triangulos, vale %.2f, %.0f ms de placa en total (ultima tanda %.2f), sol %.3f %.3f %.3f", kStN[st], s_geo ? s_geo->tris : 0u, s_wSol, s_msTot, s_msLast, s_pubSun[0], s_pubSun[1], s_pubSun[2]); return b;
}
// t66 y t67 del PS. Nadie mas usa esos lugares: quedan puestos. Sin calculo van vacios y el shader deja lo del juego
void EstadioBindPS(ID3D11DeviceContext* c) { ID3D11ShaderResourceView* v[2] = {}; if (s_pub) { v[0] = s_srv[s_front][0]; v[1] = s_srv[s_front][1]; } c->PSSetShaderResources(66, 2, v); }
ID3D11ShaderResourceView* EstadioSRV(int k) { return s_pub ? s_srv[s_front][k & 1] : nullptr; }
} // namespace fx
