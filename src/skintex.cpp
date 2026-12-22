// PES21 FX (13/12 tc7k1c) SSS EN LA TEXTURA DE LA PIEL. Agustin (13/12): "hace el sss en textura". Metodo de GPU Gems 3 cap. 14
// (d'Eon y Luebke, "Advanced Techniques for Realistic Real-Time Skin Rendering"), el plan de luz_color_20261210:
//   1) despues del dibujo de la piel de la cara en el G-buffer (5ce3 / ce188, VS faab87ee / 455eb97b del mod) se repite el MISMO dibujo
//      con el GS pes_skintex_a/b_gs, que despliega cada triangulo sobre su UV en el cuadro de 512 x 512 de ese jugador (atlas
//      1024 x 1024 = 4 cabezas), y el PS pes_skintex_ps guarda la luz del sol que llega a cada punto (sombra del atlas de las cabezas
//      t30 x shadow map del estadio) y los mm de piel por texel;
//   2) en el Present esa luz se difunde con la suma de 6 gaussianas de la piel (pes_skintex_blur_ps, 11 pasadas sobre 1024 x 1024);
//   3) en el cuadro siguiente la cara (5ce3) lee la luz difundida y la sin difundir de su cuadro (b8 = cuadro, t48 / t49) y suma la
//      diferencia positiva como luz propia del material (RT4).
// Cuadros: las 4 cabezas medidas mas cercanas (facegen: distancia real a la camara, las partes de una misma cabeza comparten cuadro).
// Un cuadro recien asignado no vale hasta el cuadro siguiente (todavia tiene la luz de otro jugador).
// Fila 626: x = 1 apaga (0 / vacia = prendido), y cuanto (0 = 1, lo lee 5ce3), z = cuadros en uso (lo escribe la DLL: las pasadas del
// sol dejan de sumar su difusion de pantalla cerca de esas cabezas), w reservado.
// (15/12 tc7k1c, Agustin: "quiero que el sss se aplique a las partes del cuerpo" / "primero el sss") EL CUERPO TAMBIEN: brazos, manos,
// muslos y torso (VS 1c02a92a + PS aa7d1833) de los 4 cuerpos mas cercanos, en un segundo atlas de 2048 x 2048 (un cuadro de 1024 por
// cuerpo, repartido por parte: cada parte tiene su propia textura y UV). El cuerpo se reconoce por sus huesos (b6 del VS: buffer +
// primer registro, la misma clave que brazos.cpp) y la distancia de cada cuerpo se mide en la GPU (pes_bodytex_m_*: 64 x 1, mezcla MIN,
// leida 2 cuadros despues). Fila 722: x = 1 apaga, y cuanto (0 = 1, lo lee aa7d), z cuerpos con cuadro valido (DLL).
#include "core.h"
#include <d3d11_1.h>
#include <atomic>
#include <cmath>
#include <cstring>
#include <mutex>
#include <map>
#include <set>
#include <vector>
#include <algorithm>

namespace fx {

static const int kStSlots = 4, kStAtlas = 1024, kStSlot = 512;
static bool s_tried = false;
static ID3D11GeometryShader* s_gs[2] = {};
static ID3D11PixelShader* s_ps = nullptr; static ID3D11PixelShader* s_blur = nullptr; static ID3D11VertexShader* s_fsvs = nullptr;
// E[2] = luz sin difundir (cuadro actual / anterior), T = temporal, G[2] = gaussianas encadenadas, A = resultado difundido
static ID3D11Texture2D* s_tex[6] = {}; static ID3D11RenderTargetView* s_rtv[6] = {}; static ID3D11ShaderResourceView* s_srv[6] = {};
enum { kE0 = 0, kE1 = 1, kT = 2, kG0 = 3, kG1 = 4, kA = 5 };
static int s_cur = 0;   // E que se escribe en este cuadro
static ID3D11Buffer* s_slotCB[kStSlots] = {}; static ID3D11Buffer* s_noneCB = nullptr; static ID3D11Buffer* s_blurCB = nullptr;
static ID3D11RasterizerState* s_rs = nullptr; static ID3D11RasterizerState* s_rsFs = nullptr; static ID3D11DepthStencilState* s_dss = nullptr;
static ID3D11BlendState* s_bsOff = nullptr; static ID3D11BlendState* s_bsAcc = nullptr;
static ID3D11SamplerState* s_sPt = nullptr; static ID3D11SamplerState* s_sCmp = nullptr;
static std::mutex s_mx;
static std::string s_slotHead[kStSlots];            // cabeza (cara representativa) de cada cuadro en este cuadro
static std::map<std::string, int> s_idSlot;         // cara -> cuadro (este cuadro)
static std::set<std::string> s_seen;                // caras de piel dibujadas en este cuadro
static bool s_valid[kStSlots] = {}; static std::atomic<int> s_drawn[kStSlots];
static std::atomic<int> s_skipped{0}, s_noSel{0}, s_validN{0};   // (14/12) diagnostico del log
static std::atomic<int> s_flips{0}; static float s_slotMem[kStSlots] = {};   // (19/12) cortes de la misma cabeza (log) y peso que sube de a poco
static std::atomic<int> s_draws{0}, s_logged{0};
// ---- cuerpo (15/12)
static const int kBtSlots = 4, kBtAtlas = 2048, kBtCell = 1024, kBtMeasN = 64, kBtRing = 8;   // (19/12) era 3: ver BodyTexPresent
static ID3D11GeometryShader* s_btGs = nullptr; static ID3D11GeometryShader* s_btMGs = nullptr; static ID3D11PixelShader* s_btMPs = nullptr;
static ID3D11Texture2D* s_btTex[6] = {}; static ID3D11RenderTargetView* s_btRtv[6] = {}; static ID3D11ShaderResourceView* s_btSrv[6] = {};
static int s_btCur = 0;
static ID3D11Buffer* s_btPartCB[kBtSlots][3] = {}; static ID3D11Buffer* s_btNoneCB = nullptr;
static ID3D11Buffer* s_psFaceCB = nullptr; static ID3D11Buffer* s_psBodyCB = nullptr;   // b9 del PS del atlas (sombra del estadio)
static ID3D11Texture2D* s_mTex = nullptr; static ID3D11RenderTargetView* s_mRtv = nullptr; static ID3D11Texture2D* s_mStage[kBtRing] = {};
static ID3D11Buffer* s_mCB[kBtMeasN] = {}; static ID3D11BlendState* s_bsMin = nullptr;
static int s_mFrame = 0;
struct BtKey { ID3D11Buffer* b; UINT f; bool operator<(const BtKey& o) const { return b < o.b || (b == o.b && f < o.f); } bool operator==(const BtKey& o) const { return b == o.b && f == o.f; } };
static std::map<BtKey, int> s_btMeasIdx;               // cuerpo -> columna de la medida (este cuadro)
static std::vector<BtKey> s_btMeasKeys[kBtRing];       // columnas de cada medida en vuelo
struct BtDist { float d; int age; };
static std::map<BtKey, BtDist> s_btDist;               // ultima distancia medida de cada cuerpo
static std::map<BtKey, int> s_btSlotOf;                // cuerpo -> cuadro (este cuadro)
static std::set<BtKey> s_btSeenReal, s_btPrevReal; static std::map<BtKey, int> s_btNewOrd; static int s_btRingRun = 0;   // (20/12 c) claves reales del cuadro / del anterior; orden de las nuevas
static std::set<BtKey> s_btSeen;
static BtKey s_btSlotKey[kBtSlots] = {};
static std::atomic<int> s_btDrawn[kBtSlots];
static std::atomic<int> s_btDraws{0}, s_btMeasDraws{0}, s_btLogged{0}, s_btValidN{0};
// (19/12) por que un cuadro del cuerpo no queda valido (log): cuerpos vistos, sin distancia, lejos, con cuadro sin dibujo, con cuadro de otra clave, Presents contados
static int s_btDgSeen = 0, s_btDgNoDist = 0, s_btDgFar = 0, s_btDgNoDraw = 0, s_btDgKey = 0, s_btDgFrames = 0, s_btDgNewKey = 0;
static int s_btDgRead = 0, s_btDgAgeSum = 0, s_btDgBusy = 0, s_btDgLost = 0;   // (19/12) lectura de las medidas: leidas, atraso, placa ocupada, tiradas

static bool StOn() { return g_cfg.live[626][0] < 0.5f; }
static bool BtOn() { return g_cfg.live[722][0] < 0.5f; }   // el cuerpo no depende de la cara (x626)
static bool s_btTried = false;

static void EnsureShaders() {
    if (s_tried || !g_dev.dev) return; s_tried = true;
    const wchar_t* gsf[2] = { L"pes_skintex_a_gs.hlsl", L"pes_skintex_b_gs.hlsl" };
    for (int i = 0; i < 2; i++) if (ID3DBlob* b = CompileNamedShader(gsf[i], "gs_5_0")) { g_dev.dev->CreateGeometryShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_gs[i]); b->Release(); }
    if (ID3DBlob* b = CompileNamedShader(L"pes_skintex_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_ps); b->Release(); }
    if (ID3DBlob* b = CompileNamedShader(L"pes_skintex_blur_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_blur); b->Release(); }
    if (ID3DBlob* b = CompileNamedShader(L"pes_fs_vs.hlsl", "vs_5_0")) { g_dev.dev->CreateVertexShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_fsvs); b->Release(); }
    D3D11_TEXTURE2D_DESC td{}; td.Width = td.Height = kStAtlas; td.MipLevels = 1; td.ArraySize = 1; td.Format = DXGI_FORMAT_R16G16B16A16_FLOAT;
    td.SampleDesc.Count = 1; td.Usage = D3D11_USAGE_DEFAULT; td.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
    bool texOk = true;
    for (int i = 0; i < 6; i++) {
        if (FAILED(g_dev.dev->CreateTexture2D(&td, nullptr, &s_tex[i])) || FAILED(g_dev.dev->CreateRenderTargetView(s_tex[i], nullptr, &s_rtv[i])) ||
            FAILED(g_dev.dev->CreateShaderResourceView(s_tex[i], nullptr, &s_srv[i]))) { texOk = false; break; }
    }
    for (int i = 0; i < kStSlots; i++) s_drawn[i].store(0);
    D3D11_BUFFER_DESC bd{}; bd.ByteWidth = 16; bd.Usage = D3D11_USAGE_DEFAULT; bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
    float z[4] = {}; D3D11_SUBRESOURCE_DATA sd{ z, 0, 0 };
    for (int i = 0; i < kStSlots; i++) g_dev.dev->CreateBuffer(&bd, &sd, &s_slotCB[i]);
    g_dev.dev->CreateBuffer(&bd, &sd, &s_noneCB);
    bd.ByteWidth = 32; g_dev.dev->CreateBuffer(&bd, nullptr, &s_blurCB);
    { bd.ByteWidth = 16; float pf[4] = { 0.f, 0.f, 0.f, 0.f }, pb[4] = { 0.03f, 1.f, 0.f, 0.f }; D3D11_SUBRESOURCE_DATA s1{ pf, 0, 0 }, s2{ pb, 0, 0 };
      g_dev.dev->CreateBuffer(&bd, &s1, &s_psFaceCB); g_dev.dev->CreateBuffer(&bd, &s2, &s_psBodyCB); }
    D3D11_RASTERIZER_DESC rd{}; rd.FillMode = D3D11_FILL_SOLID; rd.CullMode = D3D11_CULL_NONE; rd.DepthClipEnable = FALSE; rd.ScissorEnable = TRUE;
    g_dev.dev->CreateRasterizerState(&rd, &s_rs);
    rd.ScissorEnable = FALSE; rd.DepthClipEnable = TRUE; g_dev.dev->CreateRasterizerState(&rd, &s_rsFs);
    D3D11_DEPTH_STENCIL_DESC dd{}; dd.DepthEnable = FALSE; dd.StencilEnable = FALSE; g_dev.dev->CreateDepthStencilState(&dd, &s_dss);
    D3D11_BLEND_DESC bl{}; bl.RenderTarget[0].RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_ALL; g_dev.dev->CreateBlendState(&bl, &s_bsOff);
    bl.IndependentBlendEnable = TRUE; bl.RenderTarget[1].BlendEnable = TRUE;
    bl.RenderTarget[1].SrcBlend = D3D11_BLEND_ONE; bl.RenderTarget[1].DestBlend = D3D11_BLEND_ONE; bl.RenderTarget[1].BlendOp = D3D11_BLEND_OP_ADD;
    bl.RenderTarget[1].SrcBlendAlpha = D3D11_BLEND_ZERO; bl.RenderTarget[1].DestBlendAlpha = D3D11_BLEND_ONE; bl.RenderTarget[1].BlendOpAlpha = D3D11_BLEND_OP_ADD;
    bl.RenderTarget[1].RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_RED | D3D11_COLOR_WRITE_ENABLE_GREEN | D3D11_COLOR_WRITE_ENABLE_BLUE;
    g_dev.dev->CreateBlendState(&bl, &s_bsAcc);
    D3D11_SAMPLER_DESC sm{}; sm.Filter = D3D11_FILTER_MIN_MAG_MIP_POINT; sm.AddressU = sm.AddressV = sm.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP; sm.MaxLOD = D3D11_FLOAT32_MAX;
    g_dev.dev->CreateSamplerState(&sm, &s_sPt);
    sm.Filter = D3D11_FILTER_COMPARISON_MIN_MAG_LINEAR_MIP_POINT; sm.ComparisonFunc = D3D11_COMPARISON_LESS; g_dev.dev->CreateSamplerState(&sm, &s_sCmp);
    if (texOk) for (int i = 0; i < 6; i++) { float c[4] = {}; g_dev.imm->ClearRenderTargetView(s_rtv[i], c); }
    Log("sss en textura: shaders %s, atlas %s", (s_gs[0] && s_gs[1] && s_ps && s_blur && s_fsvs) ? "listos" : "NO compilaron (ver errores)", texOk ? "1024x1024 x6 listo" : "NO se pudo crear");
}
static bool StReady() { return s_gs[0] && s_gs[1] && s_ps && s_blur && s_fsvs && s_srv[kA] && s_rs && s_bsAcc && s_sCmp; }

void SkinTexReload() {
    for (auto*& g : s_gs) if (g) { g->Release(); g = nullptr; }
    if (s_ps) { s_ps->Release(); s_ps = nullptr; } if (s_blur) { s_blur->Release(); s_blur = nullptr; } if (s_fsvs) { s_fsvs->Release(); s_fsvs = nullptr; }
    for (int i = 0; i < 6; i++) { if (s_srv[i]) s_srv[i]->Release(); if (s_rtv[i]) s_rtv[i]->Release(); if (s_tex[i]) s_tex[i]->Release(); s_srv[i] = nullptr; s_rtv[i] = nullptr; s_tex[i] = nullptr; }
    for (auto*& b : s_slotCB) if (b) { b->Release(); b = nullptr; }
    if (s_noneCB) { s_noneCB->Release(); s_noneCB = nullptr; } if (s_blurCB) { s_blurCB->Release(); s_blurCB = nullptr; }
    if (s_rs) { s_rs->Release(); s_rs = nullptr; } if (s_rsFs) { s_rsFs->Release(); s_rsFs = nullptr; } if (s_dss) { s_dss->Release(); s_dss = nullptr; }
    if (s_bsOff) { s_bsOff->Release(); s_bsOff = nullptr; } if (s_bsAcc) { s_bsAcc->Release(); s_bsAcc = nullptr; }
    if (s_sPt) { s_sPt->Release(); s_sPt = nullptr; } if (s_sCmp) { s_sCmp->Release(); s_sCmp = nullptr; }
    { std::lock_guard<std::mutex> lk(s_mx); s_idSlot.clear(); for (auto& h : s_slotHead) h.clear(); for (bool& v : s_valid) v = false; }
    if (s_psFaceCB) { s_psFaceCB->Release(); s_psFaceCB = nullptr; } if (s_psBodyCB) { s_psBodyCB->Release(); s_psBodyCB = nullptr; }
    if (s_btGs) { s_btGs->Release(); s_btGs = nullptr; } if (s_btMGs) { s_btMGs->Release(); s_btMGs = nullptr; } if (s_btMPs) { s_btMPs->Release(); s_btMPs = nullptr; }
    for (int i = 0; i < 6; i++) { if (s_btSrv[i]) s_btSrv[i]->Release(); if (s_btRtv[i]) s_btRtv[i]->Release(); if (s_btTex[i]) s_btTex[i]->Release(); s_btSrv[i] = nullptr; s_btRtv[i] = nullptr; s_btTex[i] = nullptr; }
    for (auto& row : s_btPartCB) for (auto*& b : row) if (b) { b->Release(); b = nullptr; }
    if (s_btNoneCB) { s_btNoneCB->Release(); s_btNoneCB = nullptr; }
    if (s_mRtv) { s_mRtv->Release(); s_mRtv = nullptr; } if (s_mTex) { s_mTex->Release(); s_mTex = nullptr; }
    for (auto*& t : s_mStage) if (t) { t->Release(); t = nullptr; } for (auto*& b : s_mCB) if (b) { b->Release(); b = nullptr; }
    if (s_bsMin) { s_bsMin->Release(); s_bsMin = nullptr; }
    { std::lock_guard<std::mutex> lk(s_mx); s_btMeasIdx.clear(); for (auto& v : s_btMeasKeys) v.clear(); s_btDist.clear(); s_btSlotOf.clear(); s_btSeen.clear(); for (auto& k : s_btSlotKey) k = BtKey{}; }
    s_btTried = false;
    s_tried = false;
}

// dibujo de la piel de la cara (hooks.cpp, regla FaceGen del PS): cuadro de esta cara o -1. Enlaza b8 / t48 / t49 del PS (el que
// llama los anota para devolverlos) y deja *wantSlot para repetir el dibujo despues
int SkinTexPick(const std::string& id, ID3D11Buffer** cbOut, ID3D11ShaderResourceView** bOut, ID3D11ShaderResourceView** eOut) {
    *cbOut = s_noneCB; *bOut = nullptr; *eOut = nullptr;
    if (id.empty() || !StOn()) return -1;
    if (!s_tried) return -1;   // los shaders se compilan en el Present
    if (!StReady()) return -1;
    int slot = -1;
    { std::lock_guard<std::mutex> lk(s_mx); s_seen.insert(id); auto it = s_idSlot.find(id); if (it != s_idSlot.end()) slot = it->second; }
    if (slot < 0) return -1;
    *cbOut = s_slotCB[slot]; *bOut = s_srv[kA]; *eOut = s_srv[s_cur ^ 1];
    return slot;
}

// repetir el dibujo en el atlas (hooks.cpp, despues del dibujo del G-buffer): guarda el estado, pone el GS / PS / destino propios.
struct StSaved {
    ID3D11RenderTargetView* rt[8] = {}; ID3D11DepthStencilView* dsv = nullptr; UINT nvp = 0; D3D11_VIEWPORT vp[16] = {}; UINT nsc = 0; D3D11_RECT sc[16] = {};
    ID3D11GeometryShader* gs = nullptr; ID3D11PixelShader* ps = nullptr; ID3D11HullShader* hs = nullptr; ID3D11DomainShader* ds = nullptr;
    D3D11_PRIMITIVE_TOPOLOGY topo = D3D11_PRIMITIVE_TOPOLOGY_UNDEFINED; ID3D11RasterizerState* rs = nullptr; ID3D11DepthStencilState* dss = nullptr; UINT ref = 0;
    ID3D11BlendState* bs = nullptr; float bf[4] = {}; UINT sm = 0;
    ID3D11Buffer* gsB8 = nullptr; ID3D11Buffer* psB3 = nullptr; ID3D11Buffer* psB9 = nullptr; ID3D11ShaderResourceView* psT3 = nullptr; ID3D11ShaderResourceView* psT30 = nullptr; ID3D11ShaderResourceView* psT120 = nullptr;
    ID3D11SamplerState* psS[2] = {};
};
static thread_local StSaved t_st;
bool SkinTexBegin(ID3D11DeviceContext* c, int slot, bool vsB) {
    if (slot < 0 || slot >= kStSlots || !StReady()) return false;
    ID3D11Buffer* light = NamedCBGet("LightCB"); if (!light) return false;   // sin la luz del sol (todavia no hubo pasada del sol)
    StSaved& s = t_st; s = StSaved();
    c->OMGetRenderTargets(8, s.rt, &s.dsv); s.nvp = 16; c->RSGetViewports(&s.nvp, s.vp); s.nsc = 16; c->RSGetScissorRects(&s.nsc, s.sc);
    c->GSGetShader(&s.gs, nullptr, nullptr); c->PSGetShader(&s.ps, nullptr, nullptr); c->HSGetShader(&s.hs, nullptr, nullptr); c->DSGetShader(&s.ds, nullptr, nullptr);
    c->IAGetPrimitiveTopology(&s.topo); c->RSGetState(&s.rs); c->OMGetDepthStencilState(&s.dss, &s.ref); c->OMGetBlendState(&s.bs, s.bf, &s.sm);
    c->GSGetConstantBuffers(8, 1, &s.gsB8); c->PSGetConstantBuffers(3, 1, &s.psB3); c->PSGetConstantBuffers(9, 1, &s.psB9);
    c->PSGetShaderResources(3, 1, &s.psT3); c->PSGetShaderResources(30, 1, &s.psT30); c->PSGetShaderResources(120, 1, &s.psT120); c->PSGetSamplers(0, 2, s.psS);
    // destino: E del cuadro actual, todo el atlas como vista y el cuadro de este jugador como recorte (lo de fuera de 0..1 no pisa a otro)
    c->OMSetRenderTargets(1, &s_rtv[s_cur], nullptr);
    D3D11_VIEWPORT vp{ 0, 0, (float)kStAtlas, (float)kStAtlas, 0, 1 }; c->RSSetViewports(1, &vp);
    const LONG ox = (slot & 1) * kStSlot, oy = (slot >> 1) * kStSlot; D3D11_RECT rc{ ox, oy, ox + kStSlot, oy + kStSlot }; c->RSSetScissorRects(1, &rc);
    c->HSSetShader(nullptr, nullptr, 0); c->DSSetShader(nullptr, nullptr, 0); c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    c->GSSetShader(s_gs[vsB ? 1 : 0], nullptr, 0); c->PSSetShader(s_ps, nullptr, 0);
    c->RSSetState(s_rs); c->OMSetDepthStencilState(s_dss, 0); float bf[4] = {}; c->OMSetBlendState(s_bsOff, bf, 0xffffffff);
    c->GSSetConstantBuffers(8, 1, &s_slotCB[slot]); c->PSSetConstantBuffers(3, 1, &light); light->Release(); c->PSSetConstantBuffers(9, 1, &s_psFaceCB);
    ID3D11ShaderResourceView* sm = NamedSRVGet("ShadowMap"); c->PSSetShaderResources(3, 1, &sm); if (sm) sm->Release();
    ID3D11ShaderResourceView* hs = HeadShadowSRV(); c->PSSetShaderResources(30, 1, &hs);
    ID3D11ShaderResourceView* prm = g_dev.paramSRV; c->PSSetShaderResources(120, 1, &prm);
    ID3D11SamplerState* ss[2] = { s_sPt, s_sCmp }; c->PSSetSamplers(0, 2, ss);
    s_drawn[slot].store(1); s_draws.fetch_add(1); DbgCnt(kDcFaceAtlas);
    if (s_logged.fetch_add(1) < 2) Log("sss en textura: primer dibujo de la piel en el atlas (cuadro %d, VS %s)", slot, vsB ? "455eb97b" : "faab87ee");
    return true;
}
void SkinTexEnd(ID3D11DeviceContext* c) {
    StSaved& s = t_st;
    c->OMSetRenderTargets(8, s.rt, s.dsv); c->RSSetViewports(s.nvp, s.vp); c->RSSetScissorRects(s.nsc, s.sc);
    c->GSSetShader(s.gs, nullptr, 0); c->PSSetShader(s.ps, nullptr, 0); c->HSSetShader(s.hs, nullptr, 0); c->DSSetShader(s.ds, nullptr, 0);
    c->IASetPrimitiveTopology(s.topo); c->RSSetState(s.rs); c->OMSetDepthStencilState(s.dss, s.ref); c->OMSetBlendState(s.bs, s.bf, s.sm);
    c->GSSetConstantBuffers(8, 1, &s.gsB8); c->PSSetConstantBuffers(3, 1, &s.psB3); c->PSSetConstantBuffers(9, 1, &s.psB9);
    c->PSSetShaderResources(3, 1, &s.psT3); c->PSSetShaderResources(30, 1, &s.psT30); c->PSSetShaderResources(120, 1, &s.psT120); c->PSSetSamplers(0, 2, s.psS);
    for (auto* r : s.rt) if (r) r->Release(); if (s.dsv) s.dsv->Release();
    if (s.gs) s.gs->Release(); if (s.ps) s.ps->Release(); if (s.hs) s.hs->Release(); if (s.ds) s.ds->Release();
    if (s.rs) s.rs->Release(); if (s.dss) s.dss->Release(); if (s.bs) s.bs->Release();
    if (s.gsB8) s.gsB8->Release(); if (s.psB3) s.psB3->Release(); if (s.psB9) s.psB9->Release(); if (s.psT3) s.psT3->Release(); if (s.psT30) s.psT30->Release(); if (s.psT120) s.psT120->Release();
    for (auto* x : s.psS) if (x) x->Release();
    s = StSaved();
}

// d'Eon y Luebke 2007: varianzas (mm2) y pesos por color de las 6 gaussianas de la piel
static const float kVar[7] = { 0.0064f, 0.0484f, 0.187f, 0.567f, 1.99f, 7.41f, 36.0f };
static const float kW[6][3] = { { 0.233f, 0.455f, 0.649f }, { 0.100f, 0.336f, 0.344f }, { 0.118f, 0.198f, 0.0f },
                                { 0.113f, 0.007f, 0.007f }, { 0.358f, 0.004f, 0.0f }, { 0.078f, 0.0f, 0.0f } };
// (22/12 q6o44g) fila 805 x = 1: el perfil de la vista previa v41 (los mismos pesos que kSkW41 de pes_sss_real.hlsli, con la capa de 6 mm). Sin esto
// la luz del sol de la cara, que se difunde aca, seguia con el perfil de antes
static const float kW41[7][3] = { { 0.21f, 0.27f, 0.27f }, { 0.11f, 0.19f, 0.19f }, { 0.12f, 0.18f, 0.18f }, { 0.14f, 0.17f, 0.17f }, { 0.18f, 0.13f, 0.13f }, { 0.11f, 0.06f, 0.06f }, { 0.13f, 0.00f, 0.00f } };
static ID3D11ShaderResourceView** s_bSrv = s_srv;   // atlas que se difunde (cara o cuerpo) y lado del cuadro de cada jugador
static float s_bCell = 0.f;
static void BlurPass(ID3D11DeviceContext* c, int src, int nrt, ID3D11RenderTargetView** rt, float dx, float dy, float sig, float mode, const float* w) {
    float cb[8] = { dx, dy, sig, mode, w ? w[0] : 0.f, w ? w[1] : 0.f, w ? w[2] : 0.f, s_bCell };
    c->UpdateSubresource(s_blurCB, 0, nullptr, cb, 0, 0);
    ID3D11ShaderResourceView* nul = nullptr; c->PSSetShaderResources(0, 1, &nul);
    c->OMSetRenderTargets(nrt, rt, nullptr);
    c->PSSetShaderResources(0, 1, &s_bSrv[src]);
    c->Draw(3, 0);
}
static void RunBlur(ID3D11DeviceContext* c, ID3D11ShaderResourceView** srv, ID3D11RenderTargetView** rtv, int cur, int size, int cell) {
    s_bSrv = srv; s_bCell = (float)cell;
    ID3D11RenderTargetView* oRT[8] = {}; ID3D11DepthStencilView* oDS = nullptr; c->OMGetRenderTargets(8, oRT, &oDS);
    UINT nvp = 16; D3D11_VIEWPORT ovp[16]; c->RSGetViewports(&nvp, ovp);
    ID3D11VertexShader* oVS = nullptr; ID3D11PixelShader* oPS = nullptr; ID3D11GeometryShader* oGS = nullptr; ID3D11HullShader* oHS = nullptr; ID3D11DomainShader* oDSh = nullptr;
    c->VSGetShader(&oVS, nullptr, nullptr); c->PSGetShader(&oPS, nullptr, nullptr); c->GSGetShader(&oGS, nullptr, nullptr); c->HSGetShader(&oHS, nullptr, nullptr); c->DSGetShader(&oDSh, nullptr, nullptr);
    ID3D11InputLayout* oIL = nullptr; c->IAGetInputLayout(&oIL); D3D11_PRIMITIVE_TOPOLOGY oTopo; c->IAGetPrimitiveTopology(&oTopo);
    ID3D11RasterizerState* oRS = nullptr; c->RSGetState(&oRS); ID3D11DepthStencilState* oDSS = nullptr; UINT oRef = 0; c->OMGetDepthStencilState(&oDSS, &oRef);
    ID3D11BlendState* oBS = nullptr; float oBF[4]; UINT oSM = 0; c->OMGetBlendState(&oBS, oBF, &oSM);
    ID3D11ShaderResourceView* oT0 = nullptr; c->PSGetShaderResources(0, 1, &oT0); ID3D11Buffer* oB0 = nullptr; c->PSGetConstantBuffers(0, 1, &oB0);
    c->VSSetShader(s_fsvs, nullptr, 0); c->GSSetShader(nullptr, nullptr, 0); c->HSSetShader(nullptr, nullptr, 0); c->DSSetShader(nullptr, nullptr, 0);
    c->IASetInputLayout(nullptr); c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    c->RSSetState(s_rsFs); c->OMSetDepthStencilState(s_dss, 0);
    D3D11_VIEWPORT vp{ 0, 0, (float)size, (float)size, 0, 1 }; c->RSSetViewports(1, &vp);
    c->PSSetShader(s_blur, nullptr, 0); c->PSSetConstantBuffers(0, 1, &s_blurCB);
    float bf[4] = {};
    // A = w1 x E (la primera gaussiana, 0.08 mm, es mas fina que un texel: la luz tal cual)
    c->OMSetBlendState(s_bsOff, bf, 0xffffffff);
    const bool v41 = g_cfg.live[805][0] > 0.5f;
    BlurPass(c, cur, 1, &rtv[kA], 0, 0, 0, 2.0f, v41 ? kW41[0] : kW[0]);
    int prev = cur, g = kG0;
    for (int k = 1; k < (v41 ? 7 : 6); k++) {
        const float sig = sqrtf(kVar[k] - kVar[k - 1]);   // lo que le falta a la anterior para llegar a esta varianza
        c->OMSetBlendState(s_bsOff, bf, 0xffffffff);
        BlurPass(c, prev, 1, &rtv[kT], 1, 0, sig, 0.0f, nullptr);
        ID3D11RenderTargetView* two[2] = { rtv[g], rtv[kA] };
        c->OMSetBlendState(s_bsAcc, bf, 0xffffffff);
        BlurPass(c, kT, 2, two, 0, 1, sig, 1.0f, v41 ? kW41[k] : kW[k]);
        prev = g; g = (g == kG0) ? kG1 : kG0;
    }
    ID3D11ShaderResourceView* nul = nullptr; c->PSSetShaderResources(0, 1, &nul);
    c->OMSetRenderTargets(8, oRT, oDS); for (auto* r : oRT) if (r) r->Release(); if (oDS) oDS->Release();
    c->RSSetViewports(nvp, ovp);
    c->VSSetShader(oVS, nullptr, 0); c->PSSetShader(oPS, nullptr, 0); c->GSSetShader(oGS, nullptr, 0); c->HSSetShader(oHS, nullptr, 0); c->DSSetShader(oDSh, nullptr, 0);
    if (oVS) oVS->Release(); if (oPS) oPS->Release(); if (oGS) oGS->Release(); if (oHS) oHS->Release(); if (oDSh) oDSh->Release();
    c->IASetInputLayout(oIL); if (oIL) oIL->Release(); c->IASetPrimitiveTopology(oTopo);
    c->RSSetState(oRS); if (oRS) oRS->Release(); c->OMSetDepthStencilState(oDSS, oRef); if (oDSS) oDSS->Release();
    c->OMSetBlendState(oBS, oBF, oSM); if (oBS) oBS->Release();
    c->PSSetShaderResources(0, 1, &oT0); if (oT0) oT0->Release(); c->PSSetConstantBuffers(0, 1, &oB0); if (oB0) oB0->Release();
}

// Present: difundir la luz de este cuadro, elegir los cuadros del siguiente y limpiar la E que se va a escribir
static void FaceTexPresent() {
    if (!g_dev.dev || !g_dev.imm) return;
    if (!StOn()) { g_cfg.live[626][2] = 0.0f; std::lock_guard<std::mutex> lk(s_mx); s_seen.clear(); s_idSlot.clear(); for (auto& h : s_slotHead) h.clear(); return; }
    EnsureShaders();
    if (!StReady()) { g_cfg.live[626][2] = 0.0f; return; }
    ID3D11DeviceContext* c = g_dev.imm;
    bool any = false; bool drawn[kStSlots];
    // (14/12 tc7k1c, log del partido de Agustin: "0 cabezas con cuadro valido, 3962 dibujos de piel en el atlas") con dibujos en cada
    // cuadro ninguna cabeza quedaba valida. Si llega mas de un Present por cuadro del juego (otra cadena de intercambio, overlay), el
    // segundo no tenia dibujos: marcaba todo invalido, cambiaba de E y la limpiaba (se perdia la luz del cuadro). Ahora un Present sin
    // dibujos, con cuadros ya repartidos y dibujos hace poco, no toca nada (ni E, ni la validez, ni el reparto)
    static int s_idle = 0;
    bool anyNow = false; for (int i = 0; i < kStSlots; i++) anyNow = anyNow || s_drawn[i].load() != 0;
    { std::lock_guard<std::mutex> lk0(s_mx);
      if (!anyNow && !s_idSlot.empty() && s_idle < 6) { s_idle++; s_skipped++; return; } }
    s_idle = 0;
    for (int i = 0; i < kStSlots; i++) { drawn[i] = s_drawn[i].exchange(0) != 0; any = any || drawn[i]; }
    if (any) RunBlur(c, s_srv, s_rtv, s_cur, kStAtlas, 0);
    // cuadros del cuadro siguiente: las caras vistas, juntadas por cabeza (15 cm), las 4 cabezas mas cercanas (las que ya tenian cuadro,
    // 10 % de ventaja: no saltan cuando dos estan a la par)
    std::lock_guard<std::mutex> lk(s_mx);
    struct H { std::string head; float d; float p[3]; std::vector<std::string> ids; float d0 = 0.f; };
    std::vector<H> heads;
    for (const auto& id : s_seen) {
        float d = -1.f, p[3] = {};
        // (19/12 tc7k1c, videos de Agustin 19/12: "el sss al mover la camara muestra ciertos problemas") al girar la camara la piel saltaba
        // de palida a rojiza y vuelta en ~0.25 s: si la medida de distancia de una cara llegaba tarde (> 20 cuadros, pasa cuando la placa va
        // cargada) la cabeza perdia su cuadro, z626 bajaba a 0 y la cara cambiaba de golpe entre el SSS de la textura y la difusion de
        // pantalla. Ahora una cara que YA tiene cuadro se queda con el con una medida de hasta 4 s (240 cuadros); las nuevas siguen pidiendo 20
        const int maxAge = s_idSlot.count(id) ? 240 : 20;
        if (!FaceSelInfo(id, &d, p, maxAge)) { s_noSel++; continue; }   // sin medida de distancia: no entra (las cejas con hebras miden las caras)
        if (d > 8.0f) continue;
        bool joined = false;
        for (auto& h : heads) { float dx = p[0] - h.p[0], dy = p[1] - h.p[1], dz = p[2] - h.p[2];
            if (dx * dx + dy * dy + dz * dz < 0.15f * 0.15f) { h.ids.push_back(id); if (d < h.d) h.d = d; joined = true; break; } }
        if (!joined) { H h; h.head = id; h.d = d; h.p[0] = p[0]; h.p[1] = p[1]; h.p[2] = p[2]; h.ids.push_back(id); heads.push_back(h); }
    }
    // la cabeza que ya tenia cuadro (por cualquiera de sus caras) lo conserva
    int keepSlot[64]; const int nh = (int)std::min<size_t>(heads.size(), 64);
    for (int i = 0; i < nh; i++) { keepSlot[i] = -1; for (auto& id : heads[i].ids) { auto it = s_idSlot.find(id); if (it != s_idSlot.end()) { keepSlot[i] = it->second; break; } }
        heads[i].d0 = heads[i].d; if (keepSlot[i] >= 0) heads[i].d *= 0.9f; }
    std::vector<int> order(nh); for (int i = 0; i < nh; i++) order[i] = i;
    std::sort(order.begin(), order.end(), [&](int a, int b) { return heads[a].d < heads[b].d; });
    std::string newHead[kStSlots]; std::map<std::string, int> newIdSlot; bool used[kStSlots] = {}; float slotD[kStSlots] = {};
    std::vector<int> pending;
    for (int k = 0; k < (int)order.size() && k < kStSlots; k++) { int i = order[k]; int s = keepSlot[i];
        if (s >= 0 && !used[s]) { used[s] = true; slotD[s] = heads[i].d0; newHead[s] = heads[i].head; for (auto& id : heads[i].ids) newIdSlot[id] = s; } else pending.push_back(i); }
    for (int i : pending) { int s = -1; for (int j = 0; j < kStSlots; j++) if (!used[j]) { s = j; break; } if (s < 0) break;
        used[s] = true; slotD[s] = heads[i].d0; newHead[s] = heads[i].head; for (auto& id : heads[i].ids) newIdSlot[id] = s; }
    // valido = la misma cabeza tenia ese cuadro en este cuadro y se dibujo (el resultado difundido es de ella)
    int active = 0;
    static double s_stLastT = 0; const double stNow = Now(); const float stDt = s_stLastT > 0 ? (float)std::min(stNow - s_stLastT, 0.1) : 0.f; s_stLastT = stNow;
    for (int s = 0; s < kStSlots; s++) {
        bool same = !newHead[s].empty() && drawn[s];
        if (same) { same = false; for (auto& kv : newIdSlot) if (kv.second == s) { auto it = s_idSlot.find(kv.first); if (it != s_idSlot.end() && it->second == s) { same = true; break; } } }
        if (s_valid[s] && !same && newHead[s] == s_slotHead[s] && !newHead[s].empty()) s_flips++;   // la misma cabeza perdio el cuadro (log)
        s_valid[s] = same; if (same) { active++; s_validN++; }
        // (19/12 tc7k1c, Agustin: "revisa el movimiento de la camara") a 8 m (a zoom normal) la cara salia de golpe del atlas: al acercar /
        // alejar la camara o cambiar el zoom el SSS aparecia y desaparecia de un cuadro a otro. Ahora se va de a poco entre 6 y 8 m
        // (w del cuadro = cuanto; el PS de la cara multiplica)
        const float stFade = std::min(1.0f, std::max(0.02f, (8.0f - slotD[s]) / 2.0f));
        // (19/12) una cabeza que entra al cuadro (o vuelve) sube en ~0.4 s en vez de aparecer de golpe; si falta un cuadro suelto, al volver
        // sigue desde donde estaba (la memoria baja en ~0.4 s). Sin cuadro valido el peso es 0: el atlas de ese cuadro no es de ella
        if (newHead[s] != s_slotHead[s]) s_slotMem[s] = 0.0f;
        if (same) s_slotMem[s] = std::min(stFade, s_slotMem[s] + stDt / 0.4f);
        else s_slotMem[s] = std::max(0.0f, s_slotMem[s] - stDt / 0.4f);
        float v[4] = { (float)((s & 1) * kStSlot) / kStAtlas, (float)((s >> 1) * kStSlot) / kStAtlas, (float)kStSlot / kStAtlas, same ? std::max(0.02f, s_slotMem[s]) : 0.0f };
        c->UpdateSubresource(s_slotCB[s], 0, nullptr, v, 0, 0);
    }
    for (int s = 0; s < kStSlots; s++) s_slotHead[s] = newHead[s];
    s_idSlot.swap(newIdSlot); s_seen.clear();
    g_cfg.live[626][2] = (float)active;   // las pasadas del sol: cerca de estas cabezas sin la difusion de pantalla (pes_skinpen)
    // la E del cuadro siguiente, limpia (la de este cuadro queda para que la cara la compare con la difundida)
    s_cur ^= 1; float z[4] = {}; c->ClearRenderTargetView(s_rtv[s_cur], z);
    static int s_logT = 0; if (++s_logT >= 1800) { s_logT = 0; Log("sss en textura: %d cabezas con cuadro valido, %d dibujos de piel en el atlas (ultimos 30 s) | Present sin dibujos saltados %d, caras sin distancia medida %d, cuadros con validez %d, cortes de la misma cabeza %d", active, s_draws.exchange(0), s_skipped.exchange(0), s_noSel.exchange(0), s_validN.exchange(0), s_flips.exchange(0)); }
}

// ================================================================ CUERPO (15/12 tc7k1c)
static void EnsureBody() {
    if (s_btTried || !g_dev.dev) return; s_btTried = true;
    if (ID3DBlob* b = CompileNamedShader(L"pes_bodytex_gs.hlsl", "gs_5_0")) { g_dev.dev->CreateGeometryShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_btGs); b->Release(); }
    if (ID3DBlob* b = CompileNamedShader(L"pes_bodytex_m_gs.hlsl", "gs_5_0")) { g_dev.dev->CreateGeometryShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_btMGs); b->Release(); }
    if (ID3DBlob* b = CompileNamedShader(L"pes_bodytex_m_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_btMPs); b->Release(); }
    D3D11_TEXTURE2D_DESC td{}; td.Width = td.Height = kBtAtlas; td.MipLevels = 1; td.ArraySize = 1; td.Format = DXGI_FORMAT_R16G16B16A16_FLOAT;
    td.SampleDesc.Count = 1; td.Usage = D3D11_USAGE_DEFAULT; td.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
    bool texOk = true;
    for (int i = 0; i < 6; i++) {
        if (FAILED(g_dev.dev->CreateTexture2D(&td, nullptr, &s_btTex[i])) || FAILED(g_dev.dev->CreateRenderTargetView(s_btTex[i], nullptr, &s_btRtv[i])) ||
            FAILED(g_dev.dev->CreateShaderResourceView(s_btTex[i], nullptr, &s_btSrv[i]))) { texOk = false; break; }
    }
    // medida de la distancia: 64 x 1 R16F (una columna por cuerpo), mezcla MIN; 3 copias para leer sin esperar a la GPU
    D3D11_TEXTURE2D_DESC md{}; md.Width = kBtMeasN; md.Height = 1; md.MipLevels = 1; md.ArraySize = 1; md.Format = DXGI_FORMAT_R16_FLOAT; md.SampleDesc.Count = 1;
    md.Usage = D3D11_USAGE_DEFAULT; md.BindFlags = D3D11_BIND_RENDER_TARGET;
    bool mOk = SUCCEEDED(g_dev.dev->CreateTexture2D(&md, nullptr, &s_mTex)) && SUCCEEDED(g_dev.dev->CreateRenderTargetView(s_mTex, nullptr, &s_mRtv));
    md.Usage = D3D11_USAGE_STAGING; md.BindFlags = 0; md.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    for (int i = 0; i < kBtRing && mOk; i++) mOk = SUCCEEDED(g_dev.dev->CreateTexture2D(&md, nullptr, &s_mStage[i]));
    D3D11_BUFFER_DESC bd{}; bd.ByteWidth = 48; bd.Usage = D3D11_USAGE_DEFAULT; bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
    float z[12] = {}; D3D11_SUBRESOURCE_DATA sd{ z, 0, 0 };
    for (auto& row : s_btPartCB) for (auto*& b : row) g_dev.dev->CreateBuffer(&bd, &sd, &b);
    g_dev.dev->CreateBuffer(&bd, &sd, &s_btNoneCB);
    bd.ByteWidth = 16; bd.Usage = D3D11_USAGE_IMMUTABLE;
    for (int i = 0; i < kBtMeasN; i++) { float v[4] = { (float)i, 0.f, 0.f, 0.f }; D3D11_SUBRESOURCE_DATA s1{ v, 0, 0 }; g_dev.dev->CreateBuffer(&bd, &s1, &s_mCB[i]); }
    D3D11_BLEND_DESC bl{}; bl.RenderTarget[0].BlendEnable = TRUE; bl.RenderTarget[0].SrcBlend = D3D11_BLEND_ONE; bl.RenderTarget[0].DestBlend = D3D11_BLEND_ONE;
    bl.RenderTarget[0].BlendOp = D3D11_BLEND_OP_MIN; bl.RenderTarget[0].SrcBlendAlpha = D3D11_BLEND_ONE; bl.RenderTarget[0].DestBlendAlpha = D3D11_BLEND_ONE;
    bl.RenderTarget[0].BlendOpAlpha = D3D11_BLEND_OP_MIN; bl.RenderTarget[0].RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_RED;
    g_dev.dev->CreateBlendState(&bl, &s_bsMin);
    for (int i = 0; i < kBtSlots; i++) s_btDrawn[i].store(0);
    if (texOk) for (int i = 0; i < 6; i++) { float c[4] = {}; g_dev.imm->ClearRenderTargetView(s_btRtv[i], c); }
    if (mOk) { float c[4] = { 65504.f, 0, 0, 0 }; g_dev.imm->ClearRenderTargetView(s_mRtv, c); }
    Log("sss en textura del cuerpo: shaders %s, atlas %s, medida %s", (s_btGs && s_btMGs && s_btMPs) ? "listos" : "NO compilaron (ver errores)",
        texOk ? "2048x2048 x6 listo" : "NO se pudo crear", mOk ? "lista" : "NO se pudo crear");
}
static bool BtReady() { return StReady() && s_btGs && s_btMGs && s_btMPs && s_btSrv[kA] && s_mRtv && s_mStage[kBtRing - 1] && s_bsMin && s_psBodyCB && s_btNoneCB; }

// parte del cuerpo por la cantidad de indices del dibujo: 0 brazos y manos (textura arm), 1 muslos (thigh), 2 torso (torso, v 0..0.5); -1 otra
static int BtPartOf(UINT n) {
    static const UINT arm[] = { 37752, 37716, 37719, 37722, 37725, 37458, 37461, 34272, 34278 };
    static const UINT thigh[] = { 50340, 33102, 21690, 51876, 24525, 15996, 65283, 47616, 34560, 65289, 49158, 33030, 65292, 65295, 56841, 40710, 25350 };   // (19/12 vcc50i) + pierna entera v7/v8   // (15/12 vcc50i) + piernas nuevas
    static const UINT torso[] = { 26634, 27201, 34683 };
    for (UINT x : arm) if (x == n) return 0;
    if (n && (n == (UINT)(g_cfg.live[302][0] + 0.5f) || n == (UINT)(g_cfg.live[302][1] + 0.5f))) return 0;
    for (UINT x : thigh) if (x == n) return 1;
    for (UINT x : torso) if (x == n) return 2;
    return -1;
}
static bool BtKeyOf(ID3D11DeviceContext* c, BtKey* k) {
    ID3D11DeviceContext1* c1 = nullptr;
    if (FAILED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1)) || !c1) return false;
    ID3D11Buffer* b = nullptr; UINT f = 0, n = 0; c1->VSGetConstantBuffers1(6, 1, &b, &f, &n); c1->Release();
    if (!b) return false; b->Release();   // solo como clave
    k->b = b; k->f = f; return true;
}
ID3D11Buffer* BodyTexNoneCB() { return s_btNoneCB; }
int BodyTexPartOf(UINT indexCount) { return BtPartOf(indexCount); }

// dibujo de la piel del cuerpo (hooks.cpp, VS 1c02a92a + PS aa7d1833, DrawIndexed): cuadro de este cuerpo o -1; *cbOut = b8 del PS (siempre),
// *partOut = parte, *measOut = columna de la medida (-1 = no medir)
int BodyTexPick(ID3D11DeviceContext* c, UINT indexCount, ID3D11Buffer** cbOut, ID3D11ShaderResourceView** bOut, ID3D11ShaderResourceView** eOut, int* partOut, int* measOut) {
    *cbOut = s_btNoneCB; *bOut = nullptr; *eOut = nullptr; *partOut = -1; *measOut = -1;
    if (!BtOn() || !s_btTried || !BtReady()) return -1;
    const int part = BtPartOf(indexCount); if (part < 0) return -1;
    BtKey k; if (!BtKeyOf(c, &k)) return -1;
    int slot = -1;
    { std::lock_guard<std::mutex> lk(s_mx);
      // (20/12 c tc7k1c, prueba de piernas en el Editar: "cuerpos vistos 1606, clave nueva sin cuadro 776, cuadros repartidos sin dibujo
      // 882, 0 dibujos en el atlas") en el Editar el b6 del VS sale de un anillo: la clave (buffer + desplazamiento) cambia de un cuadro al
      // otro, el cuadro repartido en el Present quedaba para la clave vieja y el cuerpo nunca se dibujaba en el atlas (sin SSS en textura).
      // Una clave que no estaba el cuadro anterior se reemplaza por su ORDEN de aparicion entre las nuevas de este cuadro (estable con el
      // mismo orden de dibujo). En el partido las claves no cambian y siguen igual.
      // (20/12 d, Agustin: "soluciona esos posibles errores") solo en modo ANILLO: los ultimos 2 cuadros trajeron UN solo cuerpo y su clave
      // era nueva (el Editar). Ahi la clave nueva pasa a "el cuerpo" (orden 0) y solo la primera: con un cuerpo no hay orden que se cruce.
      // En el partido (claves estables, varios cuerpos, un corte de camara cambia todas una sola vez) no se usa nunca: ni salto entre
      // cuerpos ni cuadro perdido al aparecer un jugador.
      s_btSeenReal.insert(k);
      if (s_btRingRun >= 2 && !s_btPrevReal.count(k)) {
          auto oi = s_btNewOrd.find(k); int ord;
          if (oi != s_btNewOrd.end()) ord = oi->second; else { ord = (int)s_btNewOrd.size(); s_btNewOrd[k] = ord; }
          if (ord == 0) k = BtKey{ reinterpret_cast<ID3D11Buffer*>(static_cast<uintptr_t>(0x10)), 0xFFFFFFFFu };
      }
      s_btSeen.insert(k);
      auto mi = s_btMeasIdx.find(k);
      // una medida por cuerpo y cuadro (el primer dibujo de sus partes)
      if (mi == s_btMeasIdx.end() && (int)s_btMeasIdx.size() < kBtMeasN) { const int i = (int)s_btMeasIdx.size(); s_btMeasIdx[k] = i; *measOut = i; }
      auto it = s_btSlotOf.find(k); if (it != s_btSlotOf.end()) slot = it->second; }
    *partOut = part;
    if (slot < 0) return -1;
    *cbOut = s_btPartCB[slot][part]; *bOut = s_btSrv[kA]; *eOut = s_btSrv[s_btCur ^ 1];
    return slot;
}

bool BodyTexBegin(ID3D11DeviceContext* c, int slot, int part) {
    if (slot < 0 || slot >= kBtSlots || part < 0 || part > 2 || !BtReady()) return false;
    ID3D11Buffer* light = NamedCBGet("LightCB"); if (!light) return false;
    StSaved& s = t_st; s = StSaved();
    c->OMGetRenderTargets(8, s.rt, &s.dsv); s.nvp = 16; c->RSGetViewports(&s.nvp, s.vp); s.nsc = 16; c->RSGetScissorRects(&s.nsc, s.sc);
    c->GSGetShader(&s.gs, nullptr, nullptr); c->PSGetShader(&s.ps, nullptr, nullptr); c->HSGetShader(&s.hs, nullptr, nullptr); c->DSGetShader(&s.ds, nullptr, nullptr);
    c->IAGetPrimitiveTopology(&s.topo); c->RSGetState(&s.rs); c->OMGetDepthStencilState(&s.dss, &s.ref); c->OMGetBlendState(&s.bs, s.bf, &s.sm);
    c->GSGetConstantBuffers(8, 1, &s.gsB8); c->PSGetConstantBuffers(3, 1, &s.psB3); c->PSGetConstantBuffers(9, 1, &s.psB9);
    c->PSGetShaderResources(3, 1, &s.psT3); c->PSGetShaderResources(30, 1, &s.psT30); c->PSGetShaderResources(120, 1, &s.psT120); c->PSGetSamplers(0, 2, s.psS);
    c->OMSetRenderTargets(1, &s_btRtv[s_btCur], nullptr);
    D3D11_VIEWPORT vp{ 0, 0, (float)kBtAtlas, (float)kBtAtlas, 0, 1 }; c->RSSetViewports(1, &vp);
    const LONG ox = (slot & 1) * kBtCell, oy = (slot >> 1) * kBtCell; D3D11_RECT rc{ ox, oy, ox + kBtCell, oy + kBtCell }; c->RSSetScissorRects(1, &rc);
    c->HSSetShader(nullptr, nullptr, 0); c->DSSetShader(nullptr, nullptr, 0); c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    c->GSSetShader(s_btGs, nullptr, 0); c->PSSetShader(s_ps, nullptr, 0);
    c->RSSetState(s_rs); c->OMSetDepthStencilState(s_dss, 0); float bf[4] = {}; c->OMSetBlendState(s_bsOff, bf, 0xffffffff);
    c->GSSetConstantBuffers(8, 1, &s_btPartCB[slot][part]); c->PSSetConstantBuffers(3, 1, &light); light->Release(); c->PSSetConstantBuffers(9, 1, &s_psBodyCB);
    ID3D11ShaderResourceView* sm = NamedSRVGet("ShadowMap"); c->PSSetShaderResources(3, 1, &sm); if (sm) sm->Release();
    ID3D11ShaderResourceView* hs = HeadShadowSRV(); c->PSSetShaderResources(30, 1, &hs);
    ID3D11ShaderResourceView* prm = g_dev.paramSRV; c->PSSetShaderResources(120, 1, &prm);
    ID3D11SamplerState* ss[2] = { s_sPt, s_sCmp }; c->PSSetSamplers(0, 2, ss);
    s_btDrawn[slot].store(1); s_btDraws.fetch_add(1); DbgCnt(kDcBodyAtlas);
    if (s_btLogged.fetch_add(1) < 2) Log("sss en textura del cuerpo: primer dibujo en el atlas (cuadro %d, parte %d)", slot, part);
    return true;
}
// medida de la distancia de este cuerpo (columna meas): mismo dibujo, GS que deja 1 punto cada 16 triangulos en la textura de 64 x 1
bool BodyTexMeasureBegin(ID3D11DeviceContext* c, int meas) {
    if (meas < 0 || meas >= kBtMeasN || !BtReady()) return false;
    StSaved& s = t_st; s = StSaved();
    c->OMGetRenderTargets(8, s.rt, &s.dsv); s.nvp = 16; c->RSGetViewports(&s.nvp, s.vp); s.nsc = 16; c->RSGetScissorRects(&s.nsc, s.sc);
    c->GSGetShader(&s.gs, nullptr, nullptr); c->PSGetShader(&s.ps, nullptr, nullptr); c->HSGetShader(&s.hs, nullptr, nullptr); c->DSGetShader(&s.ds, nullptr, nullptr);
    c->IAGetPrimitiveTopology(&s.topo); c->RSGetState(&s.rs); c->OMGetDepthStencilState(&s.dss, &s.ref); c->OMGetBlendState(&s.bs, s.bf, &s.sm);
    c->GSGetConstantBuffers(8, 1, &s.gsB8); c->PSGetConstantBuffers(3, 1, &s.psB3); c->PSGetConstantBuffers(9, 1, &s.psB9);
    c->PSGetShaderResources(3, 1, &s.psT3); c->PSGetShaderResources(30, 1, &s.psT30); c->PSGetShaderResources(120, 1, &s.psT120); c->PSGetSamplers(0, 2, s.psS);
    c->OMSetRenderTargets(1, &s_mRtv, nullptr);
    D3D11_VIEWPORT vp{ 0, 0, (float)kBtMeasN, 1, 0, 1 }; c->RSSetViewports(1, &vp);
    D3D11_RECT rc{ 0, 0, kBtMeasN, 1 }; c->RSSetScissorRects(1, &rc);
    c->HSSetShader(nullptr, nullptr, 0); c->DSSetShader(nullptr, nullptr, 0); c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    c->GSSetShader(s_btMGs, nullptr, 0); c->PSSetShader(s_btMPs, nullptr, 0);
    c->RSSetState(s_rs); c->OMSetDepthStencilState(s_dss, 0); float bf[4] = {}; c->OMSetBlendState(s_bsMin, bf, 0xffffffff);
    c->GSSetConstantBuffers(8, 1, &s_mCB[meas]);
    s_btMeasDraws.fetch_add(1); DbgCnt(kDcBodyMeas);
    return true;
}

// Present del cuerpo: difundir, leer la medida de hace 2 cuadros, elegir los 4 cuerpos mas cercanos, limpiar la E y la medida
static void BodyTexPresent() {
    if (!g_dev.dev || !g_dev.imm) return;
    if (!BtOn()) { g_cfg.live[722][2] = 0.0f; std::lock_guard<std::mutex> lk(s_mx); s_btSeen.clear(); s_btSlotOf.clear(); s_btMeasIdx.clear(); s_btSeenReal.clear(); s_btPrevReal.clear(); s_btNewOrd.clear(); s_btRingRun = 0; return; }
    EnsureShaders(); EnsureBody();
    if (!BtReady()) { g_cfg.live[722][2] = 0.0f; return; }
    ID3D11DeviceContext* c = g_dev.imm;
    static int s_idle = 0;
    bool anyNow = false; for (int i = 0; i < kBtSlots; i++) anyNow = anyNow || s_btDrawn[i].load() != 0;
    { std::lock_guard<std::mutex> lk0(s_mx);
      if (!anyNow && s_btSeen.empty() && !s_btSlotOf.empty() && s_idle < 6) { s_idle++; return; } }   // Present de mas (como la cara)
    s_idle = 0;
    bool any = false, drawn[kBtSlots];
    for (int i = 0; i < kBtSlots; i++) { drawn[i] = s_btDrawn[i].exchange(0) != 0; any = any || drawn[i]; }
    if (any) RunBlur(c, s_btSrv, s_btRtv, s_btCur, kBtAtlas, kBtCell);
    std::lock_guard<std::mutex> lk(s_mx);
    // medida: la de este cuadro a su copia; leer sin esperar las copias que la placa ya termino.
    // (19/12 tc7k1c, log de Agustin 19/12: "cuerpos vistos 1800, sin distancia 1800", siempre) con 3 copias se leia la de 2 cuadros atras
    // y si la placa iba mas de 2 cuadros atrasada (4060 al 94 %: el juego encola 3) Map devolvia "todavia dibujando" y la medida se TIRABA:
    // nunca habia distancia y ningun cuerpo tomaba cuadro. Ahora 8 copias: cada cuadro se prueban todas las pendientes (la mas vieja
    // primero) y una que no esta lista se vuelve a probar el cuadro siguiente; solo se tira si la placa va 7 cuadros atrasada
    const int wr = s_mFrame % kBtRing;
    if (!s_btMeasKeys[wr].empty()) { s_btDgLost++; s_btMeasKeys[wr].clear(); }
    if (!s_btMeasIdx.empty()) {
        c->CopyResource(s_mStage[wr], s_mTex);
        s_btMeasKeys[wr].assign(s_btMeasIdx.size(), BtKey{});
        for (auto& kv : s_btMeasIdx) s_btMeasKeys[wr][kv.second] = kv.first;
    } else s_btMeasKeys[wr].clear();
    for (int age = kBtRing - 1; age >= 1; age--) {
        const int rd = (s_mFrame + kBtRing - age) % kBtRing;
        if (s_btMeasKeys[rd].empty()) continue;
        D3D11_MAPPED_SUBRESOURCE m{};
        if (SUCCEEDED(c->Map(s_mStage[rd], 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m)) && m.pData) {
            const uint16_t* h = (const uint16_t*)m.pData;
            for (size_t i = 0; i < s_btMeasKeys[rd].size() && i < (size_t)kBtMeasN; i++) {
                const uint16_t v = h[i]; const int e = (v >> 10) & 31, f = v & 1023;
                const float d = e == 0 ? f / 1024.f / 16384.f : ldexpf(1.f + f / 1024.f, e - 15);
                if (d > 0.f && d < 60000.f) s_btDist[s_btMeasKeys[rd][i]] = BtDist{ d, 0 };
            }
            c->Unmap(s_mStage[rd], 0);
            s_btMeasKeys[rd].clear(); s_btDgRead++; s_btDgAgeSum += age;
        } else s_btDgBusy++;
    }
    s_mFrame++;
    for (auto it = s_btDist.begin(); it != s_btDist.end();) { if (++it->second.age > 30) it = s_btDist.erase(it); else ++it; }
    // eleccion: cuerpos vistos con distancia medida (< 20 m), los 4 mas cercanos; el que ya tenia cuadro conserva con 10 % de ventaja
    struct Cand { BtKey k; float d; int keep; };
    std::vector<Cand> cs;
    s_btDgFrames++;
    for (const BtKey& k : s_btSeen) { auto it = s_btDist.find(k); s_btDgSeen++; if (it == s_btDist.end()) { s_btDgNoDist++; continue; } if (it->second.d > 20.f) { s_btDgFar++; continue; }
        if (!s_btSlotOf.count(k)) s_btDgNewKey++;
        auto si = s_btSlotOf.find(k); const int keep = si != s_btSlotOf.end() ? si->second : -1;
        cs.push_back({ k, it->second.d * (keep >= 0 ? 0.9f : 1.0f), keep }); }
    std::sort(cs.begin(), cs.end(), [](const Cand& a, const Cand& b) { return a.d < b.d; });
    std::map<BtKey, int> nso; bool used[kBtSlots] = {}; BtKey nk[kBtSlots] = {}; bool has[kBtSlots] = {};
    std::vector<int> pend;
    for (int i = 0; i < (int)cs.size() && i < kBtSlots; i++) { if (cs[i].keep >= 0 && !used[cs[i].keep]) { used[cs[i].keep] = true; nso[cs[i].k] = cs[i].keep; nk[cs[i].keep] = cs[i].k; has[cs[i].keep] = true; } else pend.push_back(i); }
    for (int i : pend) { int sl = -1; for (int j = 0; j < kBtSlots; j++) if (!used[j]) { sl = j; break; } if (sl < 0) break;
        used[sl] = true; nso[cs[i].k] = sl; nk[sl] = cs[i].k; has[sl] = true; }
    int active = 0;
    for (int sl = 0; sl < kBtSlots; sl++) {
        // valido = el mismo cuerpo tenia este cuadro en este cuadro y se dibujo
        const bool same = has[sl] && drawn[sl] && s_btSlotKey[sl] == nk[sl];
        if (same) { active++; s_btValidN++; } else if (has[sl]) { if (!drawn[sl]) s_btDgNoDraw++; else s_btDgKey++; }
        const float ox = (float)((sl & 1) * kBtCell) / kBtAtlas, oy = (float)((sl >> 1) * kBtCell) / kBtAtlas, A = (float)kBtAtlas;
        // brazos y manos arriba (1024 x 668), muslos abajo izquierda (506 x 344), torso v 0..0.5 abajo derecha (506 x 344); 12 texels entre partes
        const float part[3][8] = { { ox, oy, 1024.f / A, 668.f / A, 0.f, 0.f, 1.f, 1.f },
                                   { ox, oy + 680.f / A, 506.f / A, 344.f / A, 0.f, 0.f, 1.f, 1.f },
                                   { ox + 518.f / A, oy + 680.f / A, 506.f / A, 344.f / A, 0.f, 0.f, 1.f, 0.5f } };
        for (int p = 0; p < 3; p++) { float v[12]; memcpy(v, part[p], sizeof(part[p])); v[8] = same ? 1.f : 0.f; v[9] = A; v[10] = 0.f; v[11] = 0.f;
            c->UpdateSubresource(s_btPartCB[sl][p], 0, nullptr, v, 0, 0); }
        s_btSlotKey[sl] = has[sl] ? nk[sl] : BtKey{};
    }
    s_btSlotOf.swap(nso); s_btSeen.clear(); s_btMeasIdx.clear(); { bool ring = s_btSeenReal.size() == 1; for (const BtKey& rk : s_btSeenReal) if (s_btPrevReal.count(rk)) ring = false;
      s_btRingRun = ring ? (std::min)(s_btRingRun + 1, 100) : (s_btSeenReal.empty() ? s_btRingRun : 0); }
    s_btPrevReal.swap(s_btSeenReal); s_btSeenReal.clear(); s_btNewOrd.clear();
    g_cfg.live[722][2] = (float)active;
    s_btCur ^= 1; float z[4] = {}; c->ClearRenderTargetView(s_btRtv[s_btCur], z);
    { float mc[4] = { 65504.f, 0, 0, 0 }; c->ClearRenderTargetView(s_mRtv, mc); }
    static int s_logT = 0; if (++s_logT >= 1800) { s_logT = 0; Log("sss en textura del cuerpo: %d cuerpos con cuadro valido, %d dibujos en el atlas, %d medidas, %d cuerpos con distancia (ultimos 30 s, cuadros con validez %d)",
        active, s_btDraws.exchange(0), s_btMeasDraws.exchange(0), (int)s_btDist.size(), s_btValidN.exchange(0));
        Log("sss en textura del cuerpo, detalle: %d Presents contados, cuerpos vistos %d (sin distancia %d, a mas de 20 m %d, clave nueva sin cuadro %d), cuadros repartidos sin dibujo %d, con otra clave %d | medidas leidas %d (%.1f cuadros de atraso), placa ocupada %d, tiradas %d",
            s_btDgFrames, s_btDgSeen, s_btDgNoDist, s_btDgFar, s_btDgNewKey, s_btDgNoDraw, s_btDgKey, s_btDgRead, s_btDgRead ? (float)s_btDgAgeSum / s_btDgRead : 0.f, s_btDgBusy, s_btDgLost);
        s_btDgRead = s_btDgAgeSum = s_btDgBusy = s_btDgLost = 0;
        s_btDgFrames = s_btDgSeen = s_btDgNoDist = s_btDgFar = s_btDgNewKey = s_btDgNoDraw = s_btDgKey = 0; }
}

void SkinTexPresent() { FaceTexPresent(); BodyTexPresent(); }

// (20/12) prueba Debug "SSS y piel": estado del SSS del cuerpo en la ventana de 30 s en curso (los mismos contadores del log, sin reiniciarlos)
std::string BodyTexProbeText() {
    char b[400];
    snprintf(b, sizeof b, "cuerpos con cuadro valido %d | en esta ventana de 30 s: %d Presents, cuerpos vistos %d (sin distancia %d, a mas de 20 m %d, clave nueva sin cuadro %d), cuadros sin dibujo %d, con otra clave %d, medidas leidas %d, placa ocupada %d, tiradas %d, cuerpos con distancia %d, dibujos en el atlas %d",
        (int)g_cfg.live[722][2], s_btDgFrames, s_btDgSeen, s_btDgNoDist, s_btDgFar, s_btDgNewKey, s_btDgNoDraw, s_btDgKey, s_btDgRead, s_btDgBusy, s_btDgLost, (int)s_btDist.size(), s_btDraws.load());
    return b;
}
int SkinTexHudSlot(const char* id, float* weight) {   // cuadro del atlas de esta cara (-1 = sin SSS en textura) y su peso
    std::lock_guard<std::mutex> lk(s_mx); auto it = s_idSlot.find(id ? id : ""); if (it == s_idSlot.end()) return -1;
    if (weight) *weight = (it->second >= 0 && it->second < kStSlots) ? s_slotMem[it->second] : 0.0f; return it->second;
}
std::string SkinTexProbeText() {
    char b[300];
    snprintf(b, sizeof b, "cabezas con cuadro valido %d | en esta ventana de 30 s: dibujos de piel en el atlas %d, Present saltados %d, caras sin distancia medida %d, cuadros con validez %d, cortes de la misma cabeza %d",
        (int)g_cfg.live[626][2], s_draws.load(), s_skipped.load(), s_noSel.load(), s_validN.load(), s_flips.load());
    return b;
}

ID3D11ShaderResourceView* SkinTexDbgSRV(bool body) { return body ? s_btSrv[kA] : s_srv[kA]; }   // (22/12 tc7k1c) textura de trabajo a la vista (revision.cpp)
} // namespace fx
