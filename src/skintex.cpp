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
#include "core.h"
#include <atomic>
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
static std::atomic<int> s_draws{0}, s_logged{0};

static bool StOn() { return g_cfg.live[626][0] < 0.5f; }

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
    ID3D11Buffer* gsB8 = nullptr; ID3D11Buffer* psB3 = nullptr; ID3D11ShaderResourceView* psT3 = nullptr; ID3D11ShaderResourceView* psT30 = nullptr; ID3D11ShaderResourceView* psT120 = nullptr;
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
    c->GSGetConstantBuffers(8, 1, &s.gsB8); c->PSGetConstantBuffers(3, 1, &s.psB3);
    c->PSGetShaderResources(3, 1, &s.psT3); c->PSGetShaderResources(30, 1, &s.psT30); c->PSGetShaderResources(120, 1, &s.psT120); c->PSGetSamplers(0, 2, s.psS);
    // destino: E del cuadro actual, todo el atlas como vista y el cuadro de este jugador como recorte (lo de fuera de 0..1 no pisa a otro)
    c->OMSetRenderTargets(1, &s_rtv[s_cur], nullptr);
    D3D11_VIEWPORT vp{ 0, 0, (float)kStAtlas, (float)kStAtlas, 0, 1 }; c->RSSetViewports(1, &vp);
    const LONG ox = (slot & 1) * kStSlot, oy = (slot >> 1) * kStSlot; D3D11_RECT rc{ ox, oy, ox + kStSlot, oy + kStSlot }; c->RSSetScissorRects(1, &rc);
    c->HSSetShader(nullptr, nullptr, 0); c->DSSetShader(nullptr, nullptr, 0); c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    c->GSSetShader(s_gs[vsB ? 1 : 0], nullptr, 0); c->PSSetShader(s_ps, nullptr, 0);
    c->RSSetState(s_rs); c->OMSetDepthStencilState(s_dss, 0); float bf[4] = {}; c->OMSetBlendState(s_bsOff, bf, 0xffffffff);
    c->GSSetConstantBuffers(8, 1, &s_slotCB[slot]); c->PSSetConstantBuffers(3, 1, &light); light->Release();
    ID3D11ShaderResourceView* sm = NamedSRVGet("ShadowMap"); c->PSSetShaderResources(3, 1, &sm); if (sm) sm->Release();
    ID3D11ShaderResourceView* hs = HeadShadowSRV(); c->PSSetShaderResources(30, 1, &hs);
    ID3D11ShaderResourceView* prm = g_dev.paramSRV; c->PSSetShaderResources(120, 1, &prm);
    ID3D11SamplerState* ss[2] = { s_sPt, s_sCmp }; c->PSSetSamplers(0, 2, ss);
    s_drawn[slot].store(1); s_draws.fetch_add(1);
    if (s_logged.fetch_add(1) < 2) Log("sss en textura: primer dibujo de la piel en el atlas (cuadro %d, VS %s)", slot, vsB ? "455eb97b" : "faab87ee");
    return true;
}
void SkinTexEnd(ID3D11DeviceContext* c) {
    StSaved& s = t_st;
    c->OMSetRenderTargets(8, s.rt, s.dsv); c->RSSetViewports(s.nvp, s.vp); c->RSSetScissorRects(s.nsc, s.sc);
    c->GSSetShader(s.gs, nullptr, 0); c->PSSetShader(s.ps, nullptr, 0); c->HSSetShader(s.hs, nullptr, 0); c->DSSetShader(s.ds, nullptr, 0);
    c->IASetPrimitiveTopology(s.topo); c->RSSetState(s.rs); c->OMSetDepthStencilState(s.dss, s.ref); c->OMSetBlendState(s.bs, s.bf, s.sm);
    c->GSSetConstantBuffers(8, 1, &s.gsB8); c->PSSetConstantBuffers(3, 1, &s.psB3);
    c->PSSetShaderResources(3, 1, &s.psT3); c->PSSetShaderResources(30, 1, &s.psT30); c->PSSetShaderResources(120, 1, &s.psT120); c->PSSetSamplers(0, 2, s.psS);
    for (auto* r : s.rt) if (r) r->Release(); if (s.dsv) s.dsv->Release();
    if (s.gs) s.gs->Release(); if (s.ps) s.ps->Release(); if (s.hs) s.hs->Release(); if (s.ds) s.ds->Release();
    if (s.rs) s.rs->Release(); if (s.dss) s.dss->Release(); if (s.bs) s.bs->Release();
    if (s.gsB8) s.gsB8->Release(); if (s.psB3) s.psB3->Release(); if (s.psT3) s.psT3->Release(); if (s.psT30) s.psT30->Release(); if (s.psT120) s.psT120->Release();
    for (auto* x : s.psS) if (x) x->Release();
    s = StSaved();
}

// d'Eon y Luebke 2007: varianzas (mm2) y pesos por color de las 6 gaussianas de la piel
static const float kVar[6] = { 0.0064f, 0.0484f, 0.187f, 0.567f, 1.99f, 7.41f };
static const float kW[6][3] = { { 0.233f, 0.455f, 0.649f }, { 0.100f, 0.336f, 0.344f }, { 0.118f, 0.198f, 0.0f },
                                { 0.113f, 0.007f, 0.007f }, { 0.358f, 0.004f, 0.0f }, { 0.078f, 0.0f, 0.0f } };
static void BlurPass(ID3D11DeviceContext* c, int src, int nrt, ID3D11RenderTargetView** rt, float dx, float dy, float sig, float mode, const float* w) {
    float cb[8] = { dx, dy, sig, mode, w ? w[0] : 0.f, w ? w[1] : 0.f, w ? w[2] : 0.f, 0.f };
    c->UpdateSubresource(s_blurCB, 0, nullptr, cb, 0, 0);
    ID3D11ShaderResourceView* nul = nullptr; c->PSSetShaderResources(0, 1, &nul);
    c->OMSetRenderTargets(nrt, rt, nullptr);
    c->PSSetShaderResources(0, 1, &s_srv[src]);
    c->Draw(3, 0);
}
static void RunBlur(ID3D11DeviceContext* c) {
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
    D3D11_VIEWPORT vp{ 0, 0, (float)kStAtlas, (float)kStAtlas, 0, 1 }; c->RSSetViewports(1, &vp);
    c->PSSetShader(s_blur, nullptr, 0); c->PSSetConstantBuffers(0, 1, &s_blurCB);
    float bf[4] = {};
    // A = w1 x E (la primera gaussiana, 0.08 mm, es mas fina que un texel: la luz tal cual)
    c->OMSetBlendState(s_bsOff, bf, 0xffffffff);
    BlurPass(c, s_cur, 1, &s_rtv[kA], 0, 0, 0, 2.0f, kW[0]);
    int prev = s_cur, g = kG0;
    for (int k = 1; k < 6; k++) {
        const float sig = sqrtf(kVar[k] - kVar[k - 1]);   // lo que le falta a la anterior para llegar a esta varianza
        c->OMSetBlendState(s_bsOff, bf, 0xffffffff);
        BlurPass(c, prev, 1, &s_rtv[kT], 1, 0, sig, 0.0f, nullptr);
        ID3D11RenderTargetView* two[2] = { s_rtv[g], s_rtv[kA] };
        c->OMSetBlendState(s_bsAcc, bf, 0xffffffff);
        BlurPass(c, kT, 2, two, 0, 1, sig, 1.0f, kW[k]);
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
void SkinTexPresent() {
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
    if (any) RunBlur(c);
    // cuadros del cuadro siguiente: las caras vistas, juntadas por cabeza (15 cm), las 4 cabezas mas cercanas (las que ya tenian cuadro,
    // 10 % de ventaja: no saltan cuando dos estan a la par)
    std::lock_guard<std::mutex> lk(s_mx);
    struct H { std::string head; float d; float p[3]; std::vector<std::string> ids; };
    std::vector<H> heads;
    for (const auto& id : s_seen) {
        float d = -1.f, p[3] = {};
        if (!FaceSelInfo(id, &d, p)) { s_noSel++; continue; }   // sin medida de distancia: no entra (las cejas con hebras miden las caras)
        if (d > 8.0f) continue;
        bool joined = false;
        for (auto& h : heads) { float dx = p[0] - h.p[0], dy = p[1] - h.p[1], dz = p[2] - h.p[2];
            if (dx * dx + dy * dy + dz * dz < 0.15f * 0.15f) { h.ids.push_back(id); if (d < h.d) h.d = d; joined = true; break; } }
        if (!joined) { H h; h.head = id; h.d = d; h.p[0] = p[0]; h.p[1] = p[1]; h.p[2] = p[2]; h.ids.push_back(id); heads.push_back(h); }
    }
    // la cabeza que ya tenia cuadro (por cualquiera de sus caras) lo conserva
    int keepSlot[64]; const int nh = (int)std::min<size_t>(heads.size(), 64);
    for (int i = 0; i < nh; i++) { keepSlot[i] = -1; for (auto& id : heads[i].ids) { auto it = s_idSlot.find(id); if (it != s_idSlot.end()) { keepSlot[i] = it->second; break; } }
        if (keepSlot[i] >= 0) heads[i].d *= 0.9f; }
    std::vector<int> order(nh); for (int i = 0; i < nh; i++) order[i] = i;
    std::sort(order.begin(), order.end(), [&](int a, int b) { return heads[a].d < heads[b].d; });
    std::string newHead[kStSlots]; std::map<std::string, int> newIdSlot; bool used[kStSlots] = {};
    std::vector<int> pending;
    for (int k = 0; k < (int)order.size() && k < kStSlots; k++) { int i = order[k]; int s = keepSlot[i];
        if (s >= 0 && !used[s]) { used[s] = true; newHead[s] = heads[i].head; for (auto& id : heads[i].ids) newIdSlot[id] = s; } else pending.push_back(i); }
    for (int i : pending) { int s = -1; for (int j = 0; j < kStSlots; j++) if (!used[j]) { s = j; break; } if (s < 0) break;
        used[s] = true; newHead[s] = heads[i].head; for (auto& id : heads[i].ids) newIdSlot[id] = s; }
    // valido = la misma cabeza tenia ese cuadro en este cuadro y se dibujo (el resultado difundido es de ella)
    int active = 0;
    for (int s = 0; s < kStSlots; s++) {
        bool same = !newHead[s].empty() && drawn[s];
        if (same) { same = false; for (auto& kv : newIdSlot) if (kv.second == s) { auto it = s_idSlot.find(kv.first); if (it != s_idSlot.end() && it->second == s) { same = true; break; } } }
        s_valid[s] = same; if (same) { active++; s_validN++; }
        float v[4] = { (float)((s & 1) * kStSlot) / kStAtlas, (float)((s >> 1) * kStSlot) / kStAtlas, (float)kStSlot / kStAtlas, same ? 1.0f : 0.0f };
        c->UpdateSubresource(s_slotCB[s], 0, nullptr, v, 0, 0);
    }
    for (int s = 0; s < kStSlots; s++) s_slotHead[s] = newHead[s];
    s_idSlot.swap(newIdSlot); s_seen.clear();
    g_cfg.live[626][2] = (float)active;   // las pasadas del sol: cerca de estas cabezas sin la difusion de pantalla (pes_skinpen)
    // la E del cuadro siguiente, limpia (la de este cuadro queda para que la cara la compare con la difundida)
    s_cur ^= 1; float z[4] = {}; c->ClearRenderTargetView(s_rtv[s_cur], z);
    static int s_logT = 0; if (++s_logT >= 1800) { s_logT = 0; Log("sss en textura: %d cabezas con cuadro valido, %d dibujos de piel en el atlas (ultimos 30 s) | Present sin dibujos saltados %d, caras sin distancia medida %d, cuadros con validez %d", active, s_draws.exchange(0), s_skipped.exchange(0), s_noSel.exchange(0), s_validN.exchange(0)); }
}

} // namespace fx
