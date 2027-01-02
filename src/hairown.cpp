// PES21 FX (20/12, hilo "Mejorar el pelo real de las caras") - PASADA PROPIA DEL PELO CON HEBRAS (fila 802; shaders pes_hairown*).
// Agustin: "no se siente como strand hair real ... realmente a la luz, el desarrollo de cada hebra, el color, la definicion, la barba"
// y en la tarjeta: "Pasada propia del pelo primero". Despues: "aprovecha mas el motor" y, con la lista de posibles errores, "quiero que
// esos errores no pasen".
// El juego dibuja las hebras del modelo (Messi) en su G-buffer: un dato por pixel, sin transparencia, con alfa por trama que el TAA
// borronea. Las hebras miden 0.3 mm: lejos de 1 m casi todas cubren menos de medio pixel. Como en los motores con pelo de hebras
// (Frostbite): en el G-buffer queda la parte de cada hebra que cubre medio pixel o mas; el resto se dibuja aparte, despues de la
// composicion, con su cobertura real como transparencia.
// COMO SE EVITA CADA ERROR (v2):
//   1) que falte una hebra en un cuadro: cada dibujo de hebras se guarda ANTES de dibujarse en el G-buffer (HairOwnArm) y solo si quedo
//      guardado se le enlaza la marca (b12 del VS y del PS, pes_hairpx / 02f1 / c75f) que lo deja sin la parte fina. Lo que no se puede
//      guardar (otra vista, lista llena, LOD, composicion que no aparece) queda con la trama de siempre. Listas por cuadro en anillo de 3:
//      la composicion repite la lista mas vieja sin repetir de su tamano (aunque los hilos del juego graben cuadros cruzados). Si una lista
//      se pierde (marcada y nunca repetida), la marca se suspende: 2 s, y 60 s si pasa 3 veces en un minuto (lo dice el registro)
//   2) borde con otra luz: la luz de ambiente se mide en lo que el juego dibujo al lado (pelo grueso o piel hacia la raiz de la hebra,
//      t9 de la composicion, con la misma cuenta de 619b para sacar la parte del sol) y la direccion la pone la sonda del jugador (655)
//   3) hebras delante de lo que las tapa: prueba de profundidad del hardware contra la profundidad del juego (vista de solo lectura de la
//      misma textura que lee la composicion, con la comparacion del dibujo del pelo); sin vista posible, la prueba a mano del shader
//   4) fps: se mide con el medidor de GPU (zona "pelo, pasada propia"); la prueba de profundidad temprana descarta lo tapado
//   5) Editar: tambien despues de la composicion del editor (f807): ahi no hay sol del juego (b13 en cero) y la luz sale de lo de al lado
// Sin salida de flujo ni DrawAuto (la pasada de cejas del 08/11 con salida de flujo entre contextos diferidos dio TDR el 06/12):
// cada dibujo se repite con su cantidad de indices conocida. Copias: buffers propios del mismo tamano (unos KB por dibujo).
#include "core.h"
#include <d3d11.h>
#include <mutex>
#include <cmath>
#include <atomic>
#include <algorithm>
#include <vector>

namespace fx {

static constexpr int kMaxDraws = 128, kVsCB = 14, kVsSRV = 16, kVB = 8, kRing = 3;
static constexpr int kVsHi0 = 113, kVsHiN = 5;   // t113 fisica del pelo, t116 / t117 barba (pes_hairphys / pes_beard)
struct OwnDraw {
    bool shell = false;
    UINT cnt = 0, start = 0; INT base = 0; ID3D11Buffer* mark = nullptr;   // mark: b12 del VS (sin referencia propia)
    ID3D11InputLayout* il = nullptr; ID3D11Buffer* vb[kVB] = {}; UINT str[kVB] = {}, off[kVB] = {};
    ID3D11Buffer* ib = nullptr; DXGI_FORMAT ibFmt = DXGI_FORMAT_UNKNOWN; UINT ibOff = 0; D3D11_PRIMITIVE_TOPOLOGY topo = D3D11_PRIMITIVE_TOPOLOGY_UNDEFINED;
    ID3D11VertexShader* vs = nullptr;
    ID3D11Buffer* cbCopy[kVsCB] = {}; UINT cbSize[kVsCB] = {}; bool cbUsed[kVsCB] = {};
    ID3D11ShaderResourceView* vsSrv[kVsSRV] = {}; ID3D11ShaderResourceView* vsHi[kVsHiN] = {};
    ID3D11Buffer* matCopy = nullptr; UINT matSize = 0; bool matUsed = false;
    ID3D11ShaderResourceView* t0 = nullptr; ID3D11ShaderResourceView* t5 = nullptr;
    int zf = 0;   // 0 sin prueba, 1 menor o igual, 2 mayor o igual (la del dibujo del pelo en el G-buffer)
    void ReleaseRefs() {
        if (il) il->Release(); il = nullptr;
        for (auto*& b : vb) { if (b) b->Release(); b = nullptr; }
        if (ib) ib->Release(); ib = nullptr;
        if (vs) vs->Release(); vs = nullptr;
        for (auto*& s : vsSrv) { if (s) s->Release(); s = nullptr; }
        for (auto*& s : vsHi) { if (s) s->Release(); s = nullptr; }
        if (t0) t0->Release(); t0 = nullptr; if (t5) t5->Release(); t5 = nullptr;
        for (bool& u : cbUsed) u = false; matUsed = false;
    }
};
struct OwnList { int frame = -1; int n = 0; bool replayed = false; D3D11_VIEWPORT vp{}; OwnDraw d[kMaxDraws]; };
static std::mutex s_mx;
static OwnList s_L[kRing];
static ID3D11PixelShader* s_ps[2] = {}; static std::atomic<bool> s_psOk{false}; static bool s_psTried = false;
static ID3D11BlendState* s_bs = nullptr; static ID3D11DepthStencilState* s_dssOff = nullptr; static ID3D11DepthStencilState* s_dssZ[3] = {};
static ID3D11RasterizerState* s_rs = nullptr;
static ID3D11Buffer* s_flagCB = nullptr; static ID3D11Buffer* s_zeroCB = nullptr;
static ID3D11Resource* s_dsvRes = nullptr; static ID3D11DepthStencilView* s_dsv = nullptr; static bool s_dsvTried = false;
static std::atomic<unsigned> s_compW{0}, s_compH{0};
// (22/12 q6o44g, Agustin: el pelo "no reacciona a la luz como deberia ni se renderiza bien con el antialiasing") VISTAS que se componen ahora.
// Antes se comparaba la vista del G-buffer con el tamano de la TEXTURA de la composicion: en el visor del Editar el jugador va en una vista
// de 1238x1080 dentro de 1920x1080, nunca coincidia y la pasada propia dibujaba 0 pelos. Ahora se guarda la vista (viewport) de cada composicion
struct CompView { float x, y, w, h; double t; };
static CompView s_view[4] = {}; static std::mutex s_viewMx;
static bool SameView(const D3D11_VIEWPORT& a, float x, float y, float w, float h) { return fabsf(a.TopLeftX - x) <= 2.f && fabsf(a.TopLeftY - y) <= 2.f && fabsf(a.Width - w) <= 0.03f * w + 1.f && fabsf(a.Height - h) <= 0.03f * h + 1.f; }
static void ViewSeen(const D3D11_VIEWPORT& v) {
    std::lock_guard<std::mutex> lk(s_viewMx); int old = 0; const double t = Now();
    for (int i = 0; i < 4; i++) { if (s_view[i].t > 0 && SameView(v, s_view[i].x, s_view[i].y, s_view[i].w, s_view[i].h)) { s_view[i] = { v.TopLeftX, v.TopLeftY, v.Width, v.Height, t }; return; } if (s_view[i].t < s_view[old].t) old = i; }
    s_view[old] = { v.TopLeftX, v.TopLeftY, v.Width, v.Height, t };
}
static bool ViewRecent(const D3D11_VIEWPORT& v) {   // se compuso hace menos de 0.25 s y no es una miniatura al lado de la mayor
    std::lock_guard<std::mutex> lk(s_viewMx); const double t = Now(); float big = 0; bool ok = false;
    for (auto& s : s_view) if (s.t > 0 && t - s.t < 0.25) { big = big > s.w * s.h ? big : s.w * s.h; if (SameView(v, s.x, s.y, s.w, s.h)) ok = true; }
    return ok && v.Width * v.Height >= 0.3f * big;
}
static std::atomic<double> s_lastDraw{-10.0}, s_compSeen{-10.0}, s_blockUntil{-10.0};
std::atomic<unsigned> g_hairOwnTotal{0}, g_hairSimTotal{0};
static std::atomic<int> s_capt{0}, s_skipView{0}, s_full{0}, s_late{0}, s_drawn{0}, s_lost{0}, s_hwZ{0}, s_swZ{0}, s_editor{0}, s_blocked{0};
static double s_lostT[3] = { -1e9, -1e9, -1e9 }; static int s_lostI = 0;
static double s_logT = 0;

bool HairOwnOn() { return g_cfg.live[802][0] > 0.5f; }

static ID3D11Buffer* ConstCB(float x, float y = 1.0f) {
    D3D11_BUFFER_DESC bd{}; bd.ByteWidth = 16; bd.Usage = D3D11_USAGE_IMMUTABLE; bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
    const float v[4] = { x, y, 0, 0 }; D3D11_SUBRESOURCE_DATA sd{}; sd.pSysMem = v;
    ID3D11Buffer* b = nullptr; if (FAILED(g_dev.dev->CreateBuffer(&bd, &sd, &b))) b = nullptr; return b;
}
// (22/12 q6o44g, Agustin 05:15 local: "no son muchos triangulos?") MENOS PELOS DE LEJOS. El modelo de juego41.py trae los pelos en tandas parejas
// (1/8, 1/8, 1/4, 1/2 y la pelusa) y cada malla dice su tanda en la cantidad de triangulos (1024 k + 256 + tanda). Segun los milimetros por
// pixel de la cabeza mas cercana (0.45 o menos: todos; de ahi para lejos, la parte justa hasta 1 de cada 8) no se dibujan las tandas que
// sobran en ninguna pasada, y pes_hairpx.hlsli ensancha las que quedan (b12.y = parte de los pelos): la tanda del limite entra o sale de a
// poco, sin salto. En un corte de camara van todos hasta tener la medida nueva. x802 = 3: siempre todos (para comparar).
// (24/12 q6o44g, Agustin: "la distancia de renderizado deberiamos optimizar") Esto estaba atado a la pasada propia: con x802 = 0 (lo que se usa) iban TODAS
// las hebras a cualquier distancia, en la imagen y en cada sombra. Ahora es aparte, fila 900: x 0 = menos hebras de lejos, 1 = siempre todas; y = milimetros
// por pixel hasta donde van todas (0 = 0.45)
static std::atomic<bool> s_lodOk{false};
bool HairLodOn() { return g_cfg.live[900][0] < 0.5f || HairOwnOn(); }
static constexpr int kLodN = 57;                                     // parte = (8 + i) / 64
static ID3D11Buffer* s_lodCB[2][kLodN] = {};                         // [marca de la pasada propia][parte]
static std::atomic<int> s_lodI{kLodN - 1}; static int s_lodHold = 0, s_lodCut = 0; static std::atomic<int> s_lodCutSeen{0};
static std::mutex s_lodMx; static int s_lodFrame = -1, s_lodLatch = kLodN - 1; static std::atomic<int> s_lodSkip{0};
static int LodIdx() {                                                // la misma para todo el cuadro
    std::lock_guard<std::mutex> lk(s_lodMx); const int f = PresentNo();
    if (f != s_lodFrame) { s_lodFrame = f; s_lodLatch = CamCutPeek(s_lodCutSeen.load()) ? kLodN - 1 : s_lodI.load(); }
    return s_lodLatch;
}
int HairLodTanda(UINT cnt) { const UINT t = cnt / 3; if (cnt % 3 || t < 256) return -1; const int m = (int)(t % 1024) - 256; return m < 5 ? (m >= 0 ? m : -1) : -1; }
static bool LodOut(int t, float f) { return t == 1 ? f <= 0.125f : t == 2 ? f <= 0.25f : t == 3 ? f <= 0.5f : t == 4 ? f < 0.5f : false; }
// dibujo del pelo en el G-buffer: true = esta tanda no va en este cuadro
bool HairLodSkip(ID3D11DeviceContext* c, UINT cnt, UINT start) {
    const int t = HairLodTanda(cnt); if (t < 0 || !HairLodOn() || !s_lodOk.load() || !HairStrandIsModel(c, cnt)) return false;
    HeadStrandNote(c, cnt, start);
    if (!LodOut(t, (8 + LodIdx()) / 64.0f)) return false;
    s_lodSkip.fetch_add(1, std::memory_order_relaxed); return true;
}
// sombras del juego y su repeticion: ahi la cinta no se ensancha, asi que va el doble de pelos que en la imagen
bool HairLodSkipShadow(ID3D11DeviceContext* c, UINT cnt, UINT start) {
    const int t = HairLodTanda(cnt); if (t < 1 || !HairLodOn() || !s_lodOk.load()) return false;
    const float f = (std::min)(1.0f, (8 + LodIdx()) / 32.0f); if (!LodOut(t, f)) return false;
    return HeadStrandKnown(c, cnt, start);
}
ID3D11Buffer* HairOwnFlagCB(bool own) { ID3D11Buffer* b = s_lodCB[own ? 1 : 0][LodIdx()]; return b ? b : (own ? s_flagCB : s_zeroCB); }
static void LodPresent() {
    if (!s_lodOk.load() && g_dev.dev && HairLodOn()) {               // las dos marcas en cero y una por parte: 1 KB en total
        if (!s_flagCB) s_flagCB = ConstCB(1.0f);
        if (!s_zeroCB) s_zeroCB = ConstCB(0.0f, 0.0f);
        bool ok = s_flagCB && s_zeroCB; for (int k = 0; k < 2; k++) for (int i = 0; i < kLodN; i++) { if (!s_lodCB[k][i]) s_lodCB[k][i] = ConstCB((float)k, (8 + i) / 64.0f); ok = ok && s_lodCB[k][i]; }
        s_lodOk.store(ok); static bool lg = false; if (!lg) { lg = true; Log("pelo con hebras: menos hebras de lejos (900) %s", ok ? "listo" : "FALLO (van todas)"); }
    }
    if (CamCutSince(s_lodCut)) s_lodHold = 8;
    s_lodCutSeen.store(s_lodCut);
    const float mm = HeadStrandMmPx();                               // -1 = no se sabe
    int want = kLodN - 1;
    const float all = g_cfg.live[900][1] > 0.0f ? std::clamp(g_cfg.live[900][1], 0.1f, 5.0f) : 0.45f;
    if (mm > 0.0f && s_lodHold <= 0 && g_cfg.live[802][0] < 2.5f && g_cfg.live[900][0] < 0.5f) want = std::clamp((int)std::ceil(64.0f * all / mm) - 8, 0, kLodN - 1);
    if (s_lodHold > 0) s_lodHold--;
    const int cur = s_lodI.load(); static int s_tick = 0; s_tick++;
    s_lodI.store(want >= cur ? want : ((s_tick & 1) ? cur - 1 : cur));   // sube en seguida, baja de a poco (medio segundo o mas)
}

static ID3D11Buffer* CopyBuf(ID3D11DeviceContext* c, ID3D11Buffer* src, ID3D11Buffer*& dst, UINT& dstSize) {
    if (!src || !g_dev.dev) return nullptr;
    D3D11_BUFFER_DESC sd; src->GetDesc(&sd);
    if (sd.ByteWidth == 0 || sd.ByteWidth > 65536 || !(sd.BindFlags & D3D11_BIND_CONSTANT_BUFFER)) return nullptr;
    if (!dst || dstSize != sd.ByteWidth) {   // lo viejo queda: puede seguir en una lista de comandos (como la mascara de la boca)
        D3D11_BUFFER_DESC bd{}; bd.ByteWidth = sd.ByteWidth; bd.Usage = D3D11_USAGE_DEFAULT; bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
        ID3D11Buffer* nb = nullptr; if (FAILED(g_dev.dev->CreateBuffer(&bd, nullptr, &nb)) || !nb) return nullptr;
        dst = nb; dstSize = sd.ByteWidth;
    }
    c->CopyResource(dst, src);
    return dst;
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
    if (!s_dssOff) { D3D11_DEPTH_STENCIL_DESC dd{}; dd.DepthEnable = FALSE; dd.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ZERO; dd.DepthFunc = D3D11_COMPARISON_ALWAYS;
        g_dev.dev->CreateDepthStencilState(&dd, &s_dssOff); }
    for (int k = 1; k <= 2; k++) if (!s_dssZ[k]) { D3D11_DEPTH_STENCIL_DESC dd{}; dd.DepthEnable = TRUE; dd.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ZERO;
        dd.DepthFunc = k == 1 ? D3D11_COMPARISON_LESS_EQUAL : D3D11_COMPARISON_GREATER_EQUAL; g_dev.dev->CreateDepthStencilState(&dd, &s_dssZ[k]); }
    if (!s_rs) { D3D11_RASTERIZER_DESC rd{}; rd.FillMode = D3D11_FILL_SOLID; rd.CullMode = D3D11_CULL_NONE; rd.DepthClipEnable = TRUE;
        g_dev.dev->CreateRasterizerState(&rd, &s_rs); }
    if (!s_flagCB) s_flagCB = ConstCB(1.0f);
    if (!s_zeroCB) s_zeroCB = ConstCB(0.0f, 0.0f);
    for (int k = 0; k < 2; k++) for (int i = 0; i < kLodN; i++) if (!s_lodCB[k][i]) s_lodCB[k][i] = ConstCB((float)k, (8 + i) / 64.0f);   // (22/12) parte de los pelos
    s_psOk.store(s_ps[0] && s_ps[1] && s_bs && s_dssOff && s_rs && s_flagCB && s_zeroCB);
}

// en el G-buffer, ANTES del dibujo de hebras del modelo (hooks.cpp): si se puede repetir despues de la composicion se guarda todo lo que
// hace falta y devuelve true; solo entonces hooks.cpp enlaza la marca (b12) que deja la parte fina fuera del G-buffer
bool HairOwnArm(ID3D11DeviceContext* c, UINT cnt, UINT start, INT base, bool shell) {
    if (!HairOwnOn() || !g_dev.dev || cnt == 0 || !s_psOk.load() || !s_flagCB) return false;
    const double t = Now();
    if (t < s_blockUntil.load()) { s_blocked.fetch_add(1, std::memory_order_relaxed); return false; }
    if (t - s_compSeen.load() > 0.25) return false;   // no hay composicion en pantalla (cargas, menus)
    D3D11_VIEWPORT vp{}; UINT nv = 1; c->RSGetViewports(&nv, &vp);
    if (!nv || !ViewRecent(vp)) { s_skipView.fetch_add(1, std::memory_order_relaxed); return false; }
    if (!HairStrandIsModel(c, cnt)) return false;
    const int f = PresentNo();
    std::lock_guard<std::mutex> lk(s_mx);
    OwnList& L = s_L[((f % kRing) + kRing) % kRing];
    if (L.frame != f) {
        if (L.n > 0 && !L.replayed) {   // marcada y nunca repetida: ese cuadro perdio la parte fina -> suspender la marca
            s_lost.fetch_add(1, std::memory_order_relaxed);
            s_lostT[s_lostI] = t; s_lostI = (s_lostI + 1) % 3;
            bool three = t - s_lostT[0] < 60.0 && t - s_lostT[1] < 60.0 && t - s_lostT[2] < 60.0;
            s_blockUntil.store(t + (three ? 60.0 : 2.0));
            Log("pelo, pasada propia (802): una lista de %d dibujos no se repitio (cuadro %d); marca suspendida %.0f s", L.n, L.frame, three ? 60.0 : 2.0);
        }
        for (int i = 0; i < L.n; i++) L.d[i].ReleaseRefs();
        L.frame = f; L.n = 0; L.replayed = false; L.vp = vp;
        if (t < s_blockUntil.load()) return false;
    }
    if (!SameView(vp, L.vp.TopLeftX, L.vp.TopLeftY, L.vp.Width, L.vp.Height)) { s_skipView.fetch_add(1, std::memory_order_relaxed); return false; }   // una lista = una sola vista
    if (L.replayed) { s_late.fetch_add(1, std::memory_order_relaxed); return false; }   // la composicion de este cuadro ya paso
    if (L.n >= kMaxDraws) { s_full.fetch_add(1, std::memory_order_relaxed); return false; }
    OwnDraw& d = L.d[L.n];
    d.ReleaseRefs();
    d.shell = shell; d.cnt = cnt; d.start = start; d.base = base; d.mark = HairOwnFlagCB(true);
    c->IAGetInputLayout(&d.il);
    c->IAGetVertexBuffers(0, kVB, d.vb, d.str, d.off);
    c->IAGetIndexBuffer(&d.ib, &d.ibFmt, &d.ibOff);
    c->IAGetPrimitiveTopology(&d.topo);
    c->VSGetShader(&d.vs, nullptr, nullptr);
    c->VSGetShaderResources(0, kVsSRV, d.vsSrv);
    c->VSGetShaderResources(kVsHi0, kVsHiN, d.vsHi);
    c->PSGetShaderResources(0, 1, &d.t0); c->PSGetShaderResources(5, 1, &d.t5);
    d.zf = 0;
    { ID3D11DepthStencilState* ds = nullptr; UINT ref = 0; c->OMGetDepthStencilState(&ds, &ref);
      if (ds) { D3D11_DEPTH_STENCIL_DESC dd; ds->GetDesc(&dd); ds->Release();
        if (dd.DepthEnable) d.zf = (dd.DepthFunc == D3D11_COMPARISON_LESS || dd.DepthFunc == D3D11_COMPARISON_LESS_EQUAL) ? 1 : (dd.DepthFunc == D3D11_COMPARISON_GREATER || dd.DepthFunc == D3D11_COMPARISON_GREATER_EQUAL) ? 2 : 0; } }
    if (!d.il || !d.ib || !d.vs || !d.t0) { d.ReleaseRefs(); return false; }
    ID3D11Buffer* cb[kVsCB] = {}; c->VSGetConstantBuffers(0, kVsCB, cb);
    bool ok = true;
    for (int i = 0; i < kVsCB; i++) if (cb[i]) { d.cbUsed[i] = CopyBuf(c, cb[i], d.cbCopy[i], d.cbSize[i]) != nullptr; if (!d.cbUsed[i]) ok = false; cb[i]->Release(); }
    { ID3D11Buffer* m = nullptr; c->PSGetConstantBuffers(4, 1, &m); if (m) { d.matUsed = CopyBuf(c, m, d.matCopy, d.matSize) != nullptr; m->Release(); } }
    if (!ok) { d.ReleaseRefs(); return false; }   // sin todas las constantes no se puede repetir igual: queda con la trama
    L.n++;
    s_capt.fetch_add(1, std::memory_order_relaxed);
    return true;
}

// estado de la composicion que se pisa y se devuelve
struct OwnSaved {
    ID3D11RenderTargetView* rt[8] = {}; ID3D11DepthStencilView* dsv = nullptr;
    ID3D11InputLayout* il = nullptr; ID3D11Buffer* vb[kVB] = {}; UINT str[kVB] = {}, off[kVB] = {};
    ID3D11Buffer* ib = nullptr; DXGI_FORMAT ibFmt = DXGI_FORMAT_UNKNOWN; UINT ibOff = 0; D3D11_PRIMITIVE_TOPOLOGY topo = D3D11_PRIMITIVE_TOPOLOGY_UNDEFINED;
    ID3D11VertexShader* vs = nullptr; ID3D11PixelShader* ps = nullptr; ID3D11GeometryShader* gs = nullptr; ID3D11HullShader* hs = nullptr; ID3D11DomainShader* ds = nullptr;
    ID3D11Buffer* vsCb[kVsCB] = {}; ID3D11ShaderResourceView* vsSrv[kVsSRV] = {}; ID3D11ShaderResourceView* vsHi[kVsHiN] = {}; ID3D11ShaderResourceView* vsT120 = nullptr;
    ID3D11Buffer* psB4 = nullptr; ID3D11Buffer* psB13 = nullptr; ID3D11ShaderResourceView* psT44[2] = {};
    ID3D11ShaderResourceView* psT30 = nullptr; ID3D11ShaderResourceView* psT63 = nullptr; ID3D11ShaderResourceView* psT46 = nullptr; ID3D11ShaderResourceView* psT47 = nullptr; ID3D11Buffer* psB5 = nullptr;
    ID3D11BlendState* bs = nullptr; float bf[4] = {}; UINT sm = 0; ID3D11DepthStencilState* dss = nullptr; UINT ref = 0; ID3D11RasterizerState* rs = nullptr;
};
static thread_local OwnSaved t_sv;
// (22/12 noche, pruebas en su partido: con la pasada propia el pelo salia blanco / gris / cian y SOLO apagada daba el castano del juego)
// COPIA DE LA IMAGEN YA COMPUESTA antes de la pasada (t47): es el pelo tal como lo pinta el juego en cada pixel, el ancla del color (w805 > 0)
// y la vista w802 = 8. Una textura del tamano de la pantalla (1080p RGBA16F = 16 MB), una copia por cuadro solo si la pasada dibuja.
static std::mutex s_scnMx; static ID3D11Texture2D* s_scn = nullptr; static ID3D11ShaderResourceView* s_scnSRV = nullptr; static D3D11_TEXTURE2D_DESC s_scnD{};
static ID3D11ShaderResourceView* SceneCopy(ID3D11DeviceContext* c, ID3D11RenderTargetView* rtv) {
    if (!rtv || !g_dev.dev) return nullptr;
    ID3D11Resource* r = nullptr; rtv->GetResource(&r); if (!r) return nullptr;
    ID3D11Texture2D* t = nullptr; r->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&t); r->Release(); if (!t) return nullptr;
    D3D11_TEXTURE2D_DESC d; t->GetDesc(&d);
    D3D11_RENDER_TARGET_VIEW_DESC rd; rtv->GetDesc(&rd);
    ID3D11ShaderResourceView* out = nullptr;
    if (d.SampleDesc.Count == 1 && d.ArraySize == 1) {
        std::lock_guard<std::mutex> lk(s_scnMx);
        if (!s_scn || s_scnD.Width != d.Width || s_scnD.Height != d.Height || s_scnD.Format != d.Format) {   // la vieja queda (puede seguir en una lista de comandos)
            D3D11_TEXTURE2D_DESC nd = d; nd.MipLevels = 1; nd.BindFlags = D3D11_BIND_SHADER_RESOURCE; nd.CPUAccessFlags = 0; nd.MiscFlags = 0; nd.Usage = D3D11_USAGE_DEFAULT;
            ID3D11Texture2D* nt = nullptr; ID3D11ShaderResourceView* nv = nullptr;
            D3D11_SHADER_RESOURCE_VIEW_DESC sv{}; sv.Format = rd.Format; sv.ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2D; sv.Texture2D.MipLevels = 1;
            if (SUCCEEDED(g_dev.dev->CreateTexture2D(&nd, nullptr, &nt)) && nt && SUCCEEDED(g_dev.dev->CreateShaderResourceView(nt, &sv, &nv))) { s_scn = nt; s_scnSRV = nv; s_scnD = d; Log("pelo, pasada propia (802): copia de la imagen compuesta %ux%u formato %d (ancla del color)", d.Width, d.Height, (int)rd.Format); }
            else { if (nt) nt->Release(); s_scnD = d; }
        }
        if (s_scn && d.MipLevels == 1) { c->CopyResource(s_scn, t); out = s_scnSRV; }
        else if (s_scn) { c->CopySubresourceRegion(s_scn, 0, 0, 0, 0, t, 0, nullptr); out = s_scnSRV; }
    }
    t->Release();
    return out;
}
static thread_local int t_n = 0, t_list = -1, t_zf = 0;
static thread_local bool t_hw = false;

// vista de solo lectura de la profundidad que lee la composicion (t11), para la prueba de profundidad del hardware
static ID3D11DepthStencilView* DepthRO(ID3D11DeviceContext* c, UINT W, UINT H, UINT samples) {
    ID3D11ShaderResourceView* sv = nullptr; c->PSGetShaderResources(11, 1, &sv);
    if (!sv) return nullptr;
    ID3D11Resource* r = nullptr; sv->GetResource(&r); sv->Release();
    if (!r) return nullptr;
    ID3D11DepthStencilView* out = nullptr;
    if (r == s_dsvRes && s_dsv) out = s_dsv;
    else {
        ID3D11Texture2D* t = nullptr;
        if (SUCCEEDED(r->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&t)) && t) {
            D3D11_TEXTURE2D_DESC td; t->GetDesc(&td); t->Release();
            DXGI_FORMAT f = DXGI_FORMAT_UNKNOWN;
            switch (td.Format) {
                case DXGI_FORMAT_R24G8_TYPELESS: case DXGI_FORMAT_D24_UNORM_S8_UINT: f = DXGI_FORMAT_D24_UNORM_S8_UINT; break;
                case DXGI_FORMAT_R32_TYPELESS: case DXGI_FORMAT_D32_FLOAT: f = DXGI_FORMAT_D32_FLOAT; break;
                case DXGI_FORMAT_R32G8X24_TYPELESS: case DXGI_FORMAT_D32_FLOAT_S8X24_UINT: f = DXGI_FORMAT_D32_FLOAT_S8X24_UINT; break;
                case DXGI_FORMAT_R16_TYPELESS: case DXGI_FORMAT_D16_UNORM: f = DXGI_FORMAT_D16_UNORM; break;
                default: break;
            }
            if (f != DXGI_FORMAT_UNKNOWN && (td.BindFlags & D3D11_BIND_DEPTH_STENCIL) && td.Width == W && td.Height == H && td.SampleDesc.Count == samples && td.ArraySize == 1) {
                D3D11_DEPTH_STENCIL_VIEW_DESC dd{}; dd.Format = f;
                dd.ViewDimension = samples > 1 ? D3D11_DSV_DIMENSION_TEXTURE2DMS : D3D11_DSV_DIMENSION_TEXTURE2D;
                dd.Flags = D3D11_DSV_READ_ONLY_DEPTH | ((f == DXGI_FORMAT_D24_UNORM_S8_UINT || f == DXGI_FORMAT_D32_FLOAT_S8X24_UINT) ? D3D11_DSV_READ_ONLY_STENCIL : 0);
                ID3D11DepthStencilView* nv = nullptr;
                if (SUCCEEDED(g_dev.dev->CreateDepthStencilView(r, &dd, &nv)) && nv) {
                    if (s_dsv) s_dsv->Release(); if (s_dsvRes) s_dsvRes->Release();
                    s_dsv = nv; s_dsvRes = r; r->AddRef(); out = nv;
                }
            }
            if (!s_dsvTried) { s_dsvTried = true; Log("pelo, pasada propia (802): profundidad del juego %ux%u formato %d (%s)", td.Width, td.Height, (int)td.Format, out ? "prueba del hardware" : "sin vista: prueba a mano en el shader"); }
        }
    }
    r->Release();
    return out;
}

// despues de la composicion (619b partido / f807 editor, hooks.cpp): prepara el estado; devuelve cuantos dibujos hay para repetir (0 = nada)
int HairOwnBegin(ID3D11DeviceContext* c, bool editor) {
    t_n = 0; t_list = -1; t_hw = false;
    ID3D11RenderTargetView* rt0 = nullptr; c->OMGetRenderTargets(1, &rt0, nullptr);
    UINT W = 0, H = 0, S = 1;
    if (rt0) { ID3D11Resource* r = nullptr; rt0->GetResource(&r);
        if (r) { ID3D11Texture2D* t = nullptr; if (SUCCEEDED(r->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&t)) && t) { D3D11_TEXTURE2D_DESC d; t->GetDesc(&d); W = d.Width; H = d.Height; S = d.SampleDesc.Count; t->Release(); } r->Release(); }
        rt0->Release(); }
    if (W <= 64 || H <= 64) return 0;
    // la vista principal es la composicion mas grande que se ve (las chicas: miniaturas, espejos)
    if (W * H >= (UINT)(0.9f * s_compW.load() * s_compH.load()) || Now() - s_compSeen.load() > 0.5) { s_compW.store(W); s_compH.store(H); s_compSeen.store(Now()); }
    D3D11_VIEWPORT cvp{}; { UINT nv = 1; c->RSGetViewports(&nv, &cvp); if (!nv || cvp.Width < 64.f || cvp.Height < 64.f) return 0; }
    ViewSeen(cvp);
    if (!HairOwnOn()) return 0;
    EnsureOwn();
    if (!s_psOk.load()) return 0;
    int n = 0;
    { std::lock_guard<std::mutex> lk(s_mx);
      const int cur = PresentNo(); int best = -1;
      for (int k = 0; k < kRing; k++) { const OwnList& L = s_L[k];
          if (L.n > 0 && !L.replayed && L.frame >= cur - 2 && L.frame <= cur + 1 && SameView(cvp, L.vp.TopLeftX, L.vp.TopLeftY, L.vp.Width, L.vp.Height) && (best < 0 || L.frame < s_L[best].frame)) best = k; }
      if (best >= 0) { s_L[best].replayed = true; n = s_L[best].n; t_list = best; t_zf = s_L[best].d[0].zf; } }
    if (n <= 0) return 0;
    OwnSaved& s = t_sv;
    c->OMGetRenderTargets(8, s.rt, &s.dsv);
    c->IAGetInputLayout(&s.il); c->IAGetVertexBuffers(0, kVB, s.vb, s.str, s.off); c->IAGetIndexBuffer(&s.ib, &s.ibFmt, &s.ibOff); c->IAGetPrimitiveTopology(&s.topo);
    c->VSGetShader(&s.vs, nullptr, nullptr); c->PSGetShader(&s.ps, nullptr, nullptr); c->GSGetShader(&s.gs, nullptr, nullptr); c->HSGetShader(&s.hs, nullptr, nullptr); c->DSGetShader(&s.ds, nullptr, nullptr);
    c->VSGetConstantBuffers(0, kVsCB, s.vsCb); c->VSGetShaderResources(0, kVsSRV, s.vsSrv); c->VSGetShaderResources(kVsHi0, kVsHiN, s.vsHi); c->VSGetShaderResources(120, 1, &s.vsT120);
    c->PSGetConstantBuffers(4, 1, &s.psB4); c->PSGetConstantBuffers(13, 1, &s.psB13); c->PSGetShaderResources(44, 2, s.psT44);
    c->PSGetShaderResources(30, 1, &s.psT30); c->PSGetShaderResources(63, 1, &s.psT63);
    c->OMGetBlendState(&s.bs, s.bf, &s.sm); c->OMGetDepthStencilState(&s.dss, &s.ref); c->RSGetState(&s.rs);
    // comun a todos los dibujos
    ID3D11DepthStencilView* dro = (t_zf > 0) ? DepthRO(c, W, H, S) : nullptr;
    t_hw = dro != nullptr;
    (t_hw ? s_hwZ : s_swZ).fetch_add(1, std::memory_order_relaxed);
    if (editor) s_editor.fetch_add(1, std::memory_order_relaxed);
    c->OMSetRenderTargets(1, &s.rt[0], dro);
    c->GSSetShader(nullptr, nullptr, 0); c->HSSetShader(nullptr, nullptr, 0); c->DSSetShader(nullptr, nullptr, 0);
    { const float bf[4] = { 0, 0, 0, 0 }; c->OMSetBlendState(s_bs, bf, 0xffffffff); }
    c->OMSetDepthStencilState(t_hw ? s_dssZ[t_zf] : s_dssOff, 0); c->RSSetState(s_rs);
    { ID3D11ShaderResourceView* hs = HeadShadowSRV(); c->PSSetShaderResources(30, 1, &hs); }
    { ID3D11ShaderResourceView* dm = HeadHairDomActive() ? HeadHairDomSRV() : nullptr; c->PSSetShaderResources(63, 1, &dm); }
    c->PSGetShaderResources(46, 1, &s.psT46);
    c->PSGetShaderResources(47, 1, &s.psT47);
    { ID3D11ShaderResourceView* sc = (g_cfg.live[805][3] > 0.0f || g_cfg.live[802][3] > 7.5f) ? SceneCopy(c, s.rt[0]) : nullptr; c->PSSetShaderResources(47, 1, &sc); }
    { ID3D11ShaderResourceView* rf = editor ? SSSSRefSRV() : nullptr; c->PSSetShaderResources(46, 1, &rf); }   // (22/12) luz de prueba: su intensidad de referencia
    s.psB5 = VistaBind(c, &cvp, W, H);   // (22/12) parte de la textura que ocupa la escena (pes_vista.hlsli)
    if (editor) c->PSSetConstantBuffers(13, 1, &s_zeroCB);   // el editor no trae el sol del juego: b13 en cero (no lo que haya quedado)
    t_n = n;
    return n;
}
// enlaza el dibujo i; devuelve false si ya no vale. Los parametros de dibujo salen por referencia
bool HairOwnBind(ID3D11DeviceContext* c, int i, UINT& cnt, UINT& start, INT& base) {
    std::lock_guard<std::mutex> lk(s_mx);
    if (t_list < 0 || i >= s_L[t_list].n) return false;
    OwnDraw& d = s_L[t_list].d[i];
    c->IASetInputLayout(d.il); c->IASetVertexBuffers(0, kVB, d.vb, d.str, d.off); c->IASetIndexBuffer(d.ib, d.ibFmt, d.ibOff); c->IASetPrimitiveTopology(d.topo);
    c->VSSetShader(d.vs, nullptr, 0);
    ID3D11Buffer* cb[kVsCB] = {}; for (int k = 0; k < kVsCB; k++) cb[k] = d.cbUsed[k] ? d.cbCopy[k] : nullptr;
    c->VSSetConstantBuffers(0, kVsCB, cb);
    { ID3D11Buffer* fb = d.mark ? d.mark : s_flagCB; c->VSSetConstantBuffers(12, 1, &fb); }   // la misma marca que en el G-buffer: la misma cobertura y los mismos pelos en pes_hairpx
    c->VSSetShaderResources(0, kVsSRV, d.vsSrv);
    c->VSSetShaderResources(kVsHi0, kVsHiN, d.vsHi);
    { ID3D11ShaderResourceView* prm = g_dev.paramSRV; c->VSSetShaderResources(120, 1, &prm); }
    c->PSSetShader(s_ps[d.shell ? 1 : 0], nullptr, 0);
    { ID3D11Buffer* m = d.matUsed ? d.matCopy : nullptr; c->PSSetConstantBuffers(4, 1, &m); }
    { ID3D11ShaderResourceView* tx[2] = { d.t0, d.t5 }; c->PSSetShaderResources(44, 2, tx); }   // t0 / t5 de la composicion quedan (normal y material del G-buffer)
    cnt = d.cnt; start = d.start; base = d.base;
    return true;
}
void HairOwnEnd(ID3D11DeviceContext* c, int drawn) {
    if (t_n <= 0) return;
    OwnSaved& s = t_sv;
    c->OMSetRenderTargets(8, s.rt, s.dsv);
    c->IASetInputLayout(s.il); c->IASetVertexBuffers(0, kVB, s.vb, s.str, s.off); c->IASetIndexBuffer(s.ib, s.ibFmt, s.ibOff); c->IASetPrimitiveTopology(s.topo);
    c->VSSetShader(s.vs, nullptr, 0); c->PSSetShader(s.ps, nullptr, 0); c->GSSetShader(s.gs, nullptr, 0); c->HSSetShader(s.hs, nullptr, 0); c->DSSetShader(s.ds, nullptr, 0);
    c->VSSetConstantBuffers(0, kVsCB, s.vsCb); c->VSSetShaderResources(0, kVsSRV, s.vsSrv); c->VSSetShaderResources(kVsHi0, kVsHiN, s.vsHi); c->VSSetShaderResources(120, 1, &s.vsT120);
    c->PSSetConstantBuffers(4, 1, &s.psB4); c->PSSetConstantBuffers(13, 1, &s.psB13); c->PSSetShaderResources(44, 2, s.psT44);
    c->PSSetShaderResources(30, 1, &s.psT30); c->PSSetShaderResources(63, 1, &s.psT63);
    c->PSSetShaderResources(46, 1, &s.psT46); if (s.psT46) s.psT46->Release(); s.psT46 = nullptr; c->PSSetShaderResources(47, 1, &s.psT47); if (s.psT47) s.psT47->Release(); s.psT47 = nullptr; VistaUnbind(c, s.psB5); s.psB5 = nullptr;
    c->OMSetBlendState(s.bs, s.bf, s.sm); c->OMSetDepthStencilState(s.dss, s.ref); c->RSSetState(s.rs);
    auto rel = [](auto*& p) { if (p) p->Release(); p = nullptr; };
    for (auto*& r : s.rt) rel(r); rel(s.dsv); rel(s.il); for (auto*& b : s.vb) rel(b); rel(s.ib);
    rel(s.vs); rel(s.ps); rel(s.gs); rel(s.hs); rel(s.ds); for (auto*& b : s.vsCb) rel(b); for (auto*& v : s.vsSrv) rel(v); for (auto*& v : s.vsHi) rel(v); rel(s.vsT120);
    rel(s.psB4); rel(s.psB13); rel(s.psT44[0]); rel(s.psT44[1]); rel(s.psT30); rel(s.psT63); rel(s.bs); rel(s.dss); rel(s.rs);
    t_n = 0; t_list = -1;
    if (drawn > 0) { s_lastDraw.store(Now()); s_drawn.fetch_add(drawn, std::memory_order_relaxed); g_hairOwnTotal.fetch_add((unsigned)drawn, std::memory_order_relaxed);
        static std::atomic<int> lg{0}; if (lg.fetch_add(1) < 1) Log("pelo, pasada propia (802): primer cuadro con %d dibujos de hebras repetidos despues de la composicion", drawn); }
}
// Present: fila 803 (informativa) y registro cada 30 s
void HairOwnPresent() {
    float* R = g_cfg.live[803];
    R[0] = (HairOwnOn() && Now() - s_lastDraw.load() < 0.5) ? 1.0f : 0.0f; R[1] = Now() < s_blockUntil.load() ? 1.0f : 0.0f; LodPresent(); R[2] = (8 + s_lodI.load()) / 64.0f; R[3] = HeadStrandMmPx();   // z = parte de los pelos que se dibuja, w = mm por pixel
    double t = Now();
    if (t - s_logT > 30.0) { s_logT = t;
        if (const int sk = s_lodSkip.exchange(0)) Log("pelo con hebras (900) (30 s): %d mallas de hebras sin dibujar por distancia; ahora va 1 de cada %.1f pelos (%.2f mm por pixel)", sk, 64.0f / (8 + s_lodI.load()), HeadStrandMmPx());
        int a = s_capt.exchange(0), v = s_skipView.exchange(0), f = s_full.exchange(0), l = s_late.exchange(0), d = s_drawn.exchange(0), lo = s_lost.exchange(0);
        int hw = s_hwZ.exchange(0), sw = s_swZ.exchange(0), ed = s_editor.exchange(0), bl = s_blocked.exchange(0);
        if (HairOwnOn() || a || d) Log("pelo, pasada propia (802) (30 s): %d dibujos guardados y marcados, %d repetidos, %d listas perdidas, %d de otra vista, %d sin lugar, %d tarde, %d suspendidos | composiciones con prueba de profundidad del hardware %d / a mano %d (editor %d) | composicion %ux%u | costo: medidor de GPU, zona \"pelo, pasada propia\"",
                                       a, d, lo, v, f, l, bl, hw, sw, ed, s_compW.load(), s_compH.load()); }
}

}  // namespace fx
