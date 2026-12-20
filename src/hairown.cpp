// PES21 FX (20/12, hilo "Mejorar el pelo real de las caras") - PASADA PROPIA DEL PELO CON HEBRAS (fila 802; shaders pes_hairown*).
// Agustin: "no se siente como strand hair real ... realmente a la luz, el desarrollo de cada hebra, el color, la definicion, la barba"
// y en la tarjeta: "Pasada propia del pelo primero".
// El juego dibuja las hebras del modelo (Messi) en su G-buffer: un dato por pixel, sin transparencia, con alfa por trama que el TAA
// borronea. Las hebras miden 0.3 mm: de cerca casi todas cubren menos de un pixel. Como en los motores con pelo de hebras (Frostbite):
//   1) en el G-buffer queda solo la parte de cada hebra que cubre medio pixel o mas (02f1 / c75f, sin trama: fila 803 x = 1)
//   2) aca se guarda cada dibujo de hebras del G-buffer: entrada de vertices, VS, y una COPIA de sus constantes (huesos, objeto, escena)
//      y del material, porque el juego las reescribe para el dibujo siguiente
//   3) apenas termina la composicion (619b, antes del TAA) se repiten esos dibujos con pes_hairown_ps: cobertura real como transparencia
//      (mezcla premultiplicada sobre la imagen), profundidad comparada a mano con la del juego (t11) y luz de fibra propia.
// Sin salida de flujo ni DrawAuto (la pasada de cejas del 08/11 con salida de flujo entre contextos diferidos dio TDR el 06/12):
// cada dibujo se repite con su cantidad de indices conocida. Copias: buffers propios del mismo tamano (unos KB por dibujo).
// Solo vista principal (viewport del tamano de la composicion). Maximo 64 dibujos por cuadro.
#include "core.h"
#include <d3d11.h>
#include <mutex>
#include <atomic>
#include <vector>

namespace fx {

static constexpr int kMaxDraws = 64, kVsCB = 14, kVsSRV = 16, kVB = 8;
struct OwnDraw {
    int frame = -1; bool shell = false;
    UINT cnt = 0, start = 0; INT base = 0;
    ID3D11InputLayout* il = nullptr; ID3D11Buffer* vb[kVB] = {}; UINT str[kVB] = {}, off[kVB] = {};
    ID3D11Buffer* ib = nullptr; DXGI_FORMAT ibFmt = DXGI_FORMAT_UNKNOWN; UINT ibOff = 0; D3D11_PRIMITIVE_TOPOLOGY topo = D3D11_PRIMITIVE_TOPOLOGY_UNDEFINED;
    ID3D11VertexShader* vs = nullptr;
    ID3D11Buffer* cbCopy[kVsCB] = {}; UINT cbSize[kVsCB] = {}; bool cbUsed[kVsCB] = {};
    ID3D11ShaderResourceView* vsSrv[kVsSRV] = {};
    ID3D11Buffer* matCopy = nullptr; UINT matSize = 0; bool matUsed = false;
    ID3D11ShaderResourceView* t0 = nullptr; ID3D11ShaderResourceView* t5 = nullptr;
    void ReleaseRefs() {
        if (il) il->Release(); il = nullptr;
        for (auto*& b : vb) { if (b) b->Release(); b = nullptr; }
        if (ib) ib->Release(); ib = nullptr;
        if (vs) vs->Release(); vs = nullptr;
        for (auto*& s : vsSrv) { if (s) s->Release(); s = nullptr; }
        if (t0) t0->Release(); t0 = nullptr; if (t5) t5->Release(); t5 = nullptr;
        for (bool& u : cbUsed) u = false; matUsed = false; frame = -1;
    }
};
static std::mutex s_mx;
static OwnDraw s_d[kMaxDraws]; static int s_n = 0; static int s_nFrame = -1;
static ID3D11PixelShader* s_ps[2] = {}; static bool s_psTried = false;
static ID3D11BlendState* s_bs = nullptr; static ID3D11DepthStencilState* s_dss = nullptr; static ID3D11RasterizerState* s_rs = nullptr;
static std::atomic<unsigned> s_compW{0}, s_compH{0};
static std::atomic<double> s_lastDraw{-10.0};
static std::atomic<int> s_capt{0}, s_skipView{0}, s_full{0}, s_drawn{0}, s_noFrame{0};
static double s_logT = 0;

bool HairOwnOn() { return g_cfg.live[802][0] > 0.5f; }

static ID3D11Buffer* CopyBuf(ID3D11DeviceContext* c, ID3D11Buffer* src, ID3D11Buffer*& dst, UINT& dstSize) {
    if (!src || !g_dev.dev) return nullptr;
    D3D11_BUFFER_DESC sd; src->GetDesc(&sd);
    if (sd.ByteWidth == 0 || sd.ByteWidth > 65536) return nullptr;
    if (!dst || dstSize != sd.ByteWidth) {   // lo viejo queda: puede seguir en una lista de comandos (como la mascara de la boca)
        D3D11_BUFFER_DESC bd{}; bd.ByteWidth = sd.ByteWidth; bd.Usage = D3D11_USAGE_DEFAULT; bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
        ID3D11Buffer* nb = nullptr; if (FAILED(g_dev.dev->CreateBuffer(&bd, nullptr, &nb)) || !nb) return nullptr;
        dst = nb; dstSize = sd.ByteWidth;
    }
    c->CopyResource(dst, src);
    return dst;
}

static bool MainView(ID3D11DeviceContext* c) {
    D3D11_VIEWPORT vp{}; UINT n = 1; c->RSGetViewports(&n, &vp);
    unsigned cw = s_compW.load(), ch = s_compH.load();
    if (!n || !cw || !ch) return false;
    return vp.TopLeftX >= -1.f && vp.TopLeftY >= -1.f && vp.TopLeftX + vp.Width <= cw * 1.03f && vp.TopLeftY + vp.Height <= ch * 1.03f
        && vp.Width >= 0.4f * cw && vp.Height >= 0.4f * ch;
}

// en el G-buffer, justo despues del dibujo de hebras del modelo (hooks.cpp HairStrandReplay): guardar todo lo que hace falta para repetirlo
void HairOwnCapture(ID3D11DeviceContext* c, UINT cnt, UINT start, INT base, bool shell) {
    if (!HairOwnOn() || !g_dev.dev || cnt == 0) return;
    if (!MainView(c)) { s_skipView.fetch_add(1, std::memory_order_relaxed); return; }
    const int f = PresentNo();
    std::lock_guard<std::mutex> lk(s_mx);
    if (s_nFrame != f) { for (int i = 0; i < s_n; i++) s_d[i].ReleaseRefs(); s_n = 0; s_nFrame = f; }
    if (s_n >= kMaxDraws) { s_full.fetch_add(1, std::memory_order_relaxed); return; }
    OwnDraw& d = s_d[s_n];
    d.ReleaseRefs();
    d.frame = f; d.shell = shell; d.cnt = cnt; d.start = start; d.base = base;
    c->IAGetInputLayout(&d.il);
    c->IAGetVertexBuffers(0, kVB, d.vb, d.str, d.off);
    c->IAGetIndexBuffer(&d.ib, &d.ibFmt, &d.ibOff);
    c->IAGetPrimitiveTopology(&d.topo);
    c->VSGetShader(&d.vs, nullptr, nullptr);
    c->VSGetShaderResources(0, kVsSRV, d.vsSrv);
    ID3D11Buffer* cb[kVsCB] = {}; c->VSGetConstantBuffers(0, kVsCB, cb);
    for (int i = 0; i < kVsCB; i++) if (cb[i]) { d.cbUsed[i] = CopyBuf(c, cb[i], d.cbCopy[i], d.cbSize[i]) != nullptr; cb[i]->Release(); }
    { ID3D11Buffer* m = nullptr; c->PSGetConstantBuffers(4, 1, &m); if (m) { d.matUsed = CopyBuf(c, m, d.matCopy, d.matSize) != nullptr; m->Release(); } }
    c->PSGetShaderResources(0, 1, &d.t0); c->PSGetShaderResources(5, 1, &d.t5);
    if (!d.il || !d.ib || !d.vs) { d.ReleaseRefs(); return; }
    s_n++;
    s_capt.fetch_add(1, std::memory_order_relaxed);
}

static void EnsureOwn() {
    if (!g_dev.dev) return;
    if (!s_psTried) { s_psTried = true;
        const wchar_t* fn[2] = { L"pes_hairown_ps.hlsl", L"pes_hairownb_ps.hlsl" };
        for (int i = 0; i < 2; i++) if (ID3DBlob* b = CompileNamedShader(fn[i], "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_ps[i]); b->Release(); }
        Log("pelo, pasada propia (802): shaders %s / %s", s_ps[0] ? "ok" : "FALLO", s_ps[1] ? "ok" : "FALLO"); }
    if (!s_bs) { D3D11_BLEND_DESC bd{}; bd.RenderTarget[0].BlendEnable = TRUE;
        bd.RenderTarget[0].SrcBlend = D3D11_BLEND_ONE; bd.RenderTarget[0].DestBlend = D3D11_BLEND_INV_SRC_ALPHA; bd.RenderTarget[0].BlendOp = D3D11_BLEND_OP_ADD;
        bd.RenderTarget[0].SrcBlendAlpha = D3D11_BLEND_ZERO; bd.RenderTarget[0].DestBlendAlpha = D3D11_BLEND_ONE; bd.RenderTarget[0].BlendOpAlpha = D3D11_BLEND_OP_ADD;
        bd.RenderTarget[0].RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_RED | D3D11_COLOR_WRITE_ENABLE_GREEN | D3D11_COLOR_WRITE_ENABLE_BLUE;
        g_dev.dev->CreateBlendState(&bd, &s_bs); }
    if (!s_dss) { D3D11_DEPTH_STENCIL_DESC dd{}; dd.DepthEnable = FALSE; dd.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ZERO; dd.DepthFunc = D3D11_COMPARISON_ALWAYS;
        g_dev.dev->CreateDepthStencilState(&dd, &s_dss); }
    if (!s_rs) { D3D11_RASTERIZER_DESC rd{}; rd.FillMode = D3D11_FILL_SOLID; rd.CullMode = D3D11_CULL_NONE; rd.DepthClipEnable = TRUE;
        g_dev.dev->CreateRasterizerState(&rd, &s_rs); }
}

// estado de la composicion que se pisa y se devuelve
struct OwnSaved {
    ID3D11RenderTargetView* rt[8] = {}; ID3D11DepthStencilView* dsv = nullptr;
    ID3D11InputLayout* il = nullptr; ID3D11Buffer* vb[kVB] = {}; UINT str[kVB] = {}, off[kVB] = {};
    ID3D11Buffer* ib = nullptr; DXGI_FORMAT ibFmt = DXGI_FORMAT_UNKNOWN; UINT ibOff = 0; D3D11_PRIMITIVE_TOPOLOGY topo = D3D11_PRIMITIVE_TOPOLOGY_UNDEFINED;
    ID3D11VertexShader* vs = nullptr; ID3D11PixelShader* ps = nullptr; ID3D11GeometryShader* gs = nullptr; ID3D11HullShader* hs = nullptr; ID3D11DomainShader* ds = nullptr;
    ID3D11Buffer* vsCb[kVsCB] = {}; ID3D11ShaderResourceView* vsSrv[kVsSRV] = {};
    ID3D11Buffer* psB4 = nullptr; ID3D11ShaderResourceView* psT0 = nullptr; ID3D11ShaderResourceView* psT5 = nullptr;
    ID3D11ShaderResourceView* psT30 = nullptr; ID3D11ShaderResourceView* psT63 = nullptr;
    ID3D11BlendState* bs = nullptr; float bf[4] = {}; UINT sm = 0; ID3D11DepthStencilState* dss = nullptr; UINT ref = 0; ID3D11RasterizerState* rs = nullptr;
};
static thread_local OwnSaved t_sv;
static thread_local int t_n = 0;

// despues de la composicion 619b (hooks.cpp): prepara el estado; devuelve cuantos dibujos hay para repetir (0 = nada)
int HairOwnBegin(ID3D11DeviceContext* c) {
    t_n = 0;
    ID3D11RenderTargetView* rt0 = nullptr; c->OMGetRenderTargets(1, &rt0, nullptr);
    UINT W = 0, H = 0;
    if (rt0) { ID3D11Resource* r = nullptr; rt0->GetResource(&r);
        if (r) { ID3D11Texture2D* t = nullptr; if (SUCCEEDED(r->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&t)) && t) { D3D11_TEXTURE2D_DESC d; t->GetDesc(&d); W = d.Width; H = d.Height; t->Release(); } r->Release(); }
        rt0->Release(); }
    if (W > 64 && H > 64) { s_compW.store(W); s_compH.store(H); }
    if (!HairOwnOn() || W <= 64) return 0;
    EnsureOwn();
    if (!s_ps[0] || !s_ps[1] || !s_bs || !s_dss || !s_rs) return 0;
    int n = 0;
    { std::lock_guard<std::mutex> lk(s_mx); n = (s_nFrame == PresentNo()) ? s_n : 0; if (s_n && s_nFrame != PresentNo()) s_noFrame.fetch_add(1, std::memory_order_relaxed); }
    if (n <= 0) return 0;
    OwnSaved& s = t_sv;
    c->OMGetRenderTargets(8, s.rt, &s.dsv);
    c->IAGetInputLayout(&s.il); c->IAGetVertexBuffers(0, kVB, s.vb, s.str, s.off); c->IAGetIndexBuffer(&s.ib, &s.ibFmt, &s.ibOff); c->IAGetPrimitiveTopology(&s.topo);
    c->VSGetShader(&s.vs, nullptr, nullptr); c->PSGetShader(&s.ps, nullptr, nullptr); c->GSGetShader(&s.gs, nullptr, nullptr); c->HSGetShader(&s.hs, nullptr, nullptr); c->DSGetShader(&s.ds, nullptr, nullptr);
    c->VSGetConstantBuffers(0, kVsCB, s.vsCb); c->VSGetShaderResources(0, kVsSRV, s.vsSrv);
    c->PSGetConstantBuffers(4, 1, &s.psB4); c->PSGetShaderResources(0, 1, &s.psT0); c->PSGetShaderResources(5, 1, &s.psT5);
    c->PSGetShaderResources(30, 1, &s.psT30); c->PSGetShaderResources(63, 1, &s.psT63);
    c->OMGetBlendState(&s.bs, s.bf, &s.sm); c->OMGetDepthStencilState(&s.dss, &s.ref); c->RSGetState(&s.rs);
    // comun a todos los dibujos
    c->OMSetRenderTargets(1, &s.rt[0], nullptr);
    c->GSSetShader(nullptr, nullptr, 0); c->HSSetShader(nullptr, nullptr, 0); c->DSSetShader(nullptr, nullptr, 0);
    { const float bf[4] = { 0, 0, 0, 0 }; c->OMSetBlendState(s_bs, bf, 0xffffffff); }
    c->OMSetDepthStencilState(s_dss, 0); c->RSSetState(s_rs);
    { ID3D11ShaderResourceView* hs = HeadShadowSRV(); c->PSSetShaderResources(30, 1, &hs); }
    { ID3D11ShaderResourceView* dm = HeadHairDomActive() ? HeadHairDomSRV() : nullptr; c->PSSetShaderResources(63, 1, &dm); }
    { ID3D11ShaderResourceView* prm = g_dev.paramSRV; c->VSSetShaderResources(120, 1, &prm); }
    t_n = n;
    return n;
}
// enlaza el dibujo i; devuelve false si ya no vale. Los parametros de dibujo salen por referencia
bool HairOwnBind(ID3D11DeviceContext* c, int i, UINT& cnt, UINT& start, INT& base) {
    std::lock_guard<std::mutex> lk(s_mx);
    if (i >= s_n || s_d[i].frame != PresentNo()) return false;
    OwnDraw& d = s_d[i];
    c->IASetInputLayout(d.il); c->IASetVertexBuffers(0, kVB, d.vb, d.str, d.off); c->IASetIndexBuffer(d.ib, d.ibFmt, d.ibOff); c->IASetPrimitiveTopology(d.topo);
    c->VSSetShader(d.vs, nullptr, 0);
    ID3D11Buffer* cb[kVsCB] = {}; for (int k = 0; k < kVsCB; k++) cb[k] = d.cbUsed[k] ? d.cbCopy[k] : nullptr;
    c->VSSetConstantBuffers(0, kVsCB, cb);
    c->VSSetShaderResources(0, kVsSRV, d.vsSrv);
    { ID3D11ShaderResourceView* prm = g_dev.paramSRV; c->VSSetShaderResources(120, 1, &prm); }
    c->PSSetShader(s_ps[d.shell ? 1 : 0], nullptr, 0);
    { ID3D11Buffer* m = d.matUsed ? d.matCopy : nullptr; c->PSSetConstantBuffers(4, 1, &m); }
    c->PSSetShaderResources(0, 1, &d.t0); c->PSSetShaderResources(5, 1, &d.t5);
    cnt = d.cnt; start = d.start; base = d.base;
    return true;
}
void HairOwnEnd(ID3D11DeviceContext* c, int drawn) {
    if (t_n <= 0) return;
    OwnSaved& s = t_sv;
    c->OMSetRenderTargets(8, s.rt, s.dsv);
    c->IASetInputLayout(s.il); c->IASetVertexBuffers(0, kVB, s.vb, s.str, s.off); c->IASetIndexBuffer(s.ib, s.ibFmt, s.ibOff); c->IASetPrimitiveTopology(s.topo);
    c->VSSetShader(s.vs, nullptr, 0); c->PSSetShader(s.ps, nullptr, 0); c->GSSetShader(s.gs, nullptr, 0); c->HSSetShader(s.hs, nullptr, 0); c->DSSetShader(s.ds, nullptr, 0);
    c->VSSetConstantBuffers(0, kVsCB, s.vsCb); c->VSSetShaderResources(0, kVsSRV, s.vsSrv);
    c->PSSetConstantBuffers(4, 1, &s.psB4); c->PSSetShaderResources(0, 1, &s.psT0); c->PSSetShaderResources(5, 1, &s.psT5);
    c->PSSetShaderResources(30, 1, &s.psT30); c->PSSetShaderResources(63, 1, &s.psT63);
    c->OMSetBlendState(s.bs, s.bf, s.sm); c->OMSetDepthStencilState(s.dss, s.ref); c->RSSetState(s.rs);
    auto rel = [](auto*& p) { if (p) p->Release(); p = nullptr; };
    for (auto*& r : s.rt) rel(r); rel(s.dsv); rel(s.il); for (auto*& b : s.vb) rel(b); rel(s.ib);
    rel(s.vs); rel(s.ps); rel(s.gs); rel(s.hs); rel(s.ds); for (auto*& b : s.vsCb) rel(b); for (auto*& v : s.vsSrv) rel(v);
    rel(s.psB4); rel(s.psT0); rel(s.psT5); rel(s.psT30); rel(s.psT63); rel(s.bs); rel(s.dss); rel(s.rs);
    t_n = 0;
    if (drawn > 0) { s_lastDraw.store(Now()); s_drawn.fetch_add(drawn, std::memory_order_relaxed);
        static std::atomic<int> lg{0}; if (lg.fetch_add(1) < 1) Log("pelo, pasada propia (802): primer cuadro con %d dibujos de hebras repetidos despues de la composicion", drawn); }
}
// Present: fila 803 (la leen 02f1 / c75f / pes_hairpx) y registro cada 30 s
void HairOwnPresent() {
    float* R = g_cfg.live[803];
    R[0] = (HairOwnOn() && Now() - s_lastDraw.load() < 0.5) ? 1.0f : 0.0f; R[1] = R[2] = R[3] = 0.0f;
    double t = Now();
    if (t - s_logT > 30.0) { s_logT = t;
        int a = s_capt.exchange(0), v = s_skipView.exchange(0), f = s_full.exchange(0), d = s_drawn.exchange(0), nf = s_noFrame.exchange(0);
        if (HairOwnOn() || a || d) Log("pelo, pasada propia (802) (30 s): %d dibujos de hebras guardados, %d repetidos, %d de otra vista, %d sin lugar, %d de otro cuadro | composicion %ux%u",
                                       a, d, v, f, nf, s_compW.load(), s_compH.load()); }
}

}  // namespace fx
