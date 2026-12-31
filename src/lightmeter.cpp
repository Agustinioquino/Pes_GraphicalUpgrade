// PES21 FX - medidor de luz y luz ambiente calibrada (20/10).
// 1) MEDIDOR: cada 4 cuadros, justo despues de la composicion diferida (619b), un compute shader (pes_lightmeter_cs.hlsl)
//    mide la luz que recibe cada superficie (color final / albedo) en pasto horizontal, piel y camisetas, separada en
//    sol y sombra con la mascara de sombra del sol. Resultado: la relacion sol / sombra que de verdad ve el jugador y el
//    color de la sombra. Se anota en capturas\luz.txt y se ve en el menu (Iluminacion).
// 2) CALIBRACION: con cielo despejado la luz directa sobre el suelo es sin(altura) / C veces la del cielo (modelo de
//    cielo despejado de ASHRAE, C ~ 0.1); una transmision de TV comprime eso un poco. La DLL ajusta una ganancia de la luz
//    ambiente (volumen del motor + rellenos del mod) para que la relacion medida en el pasto llegue a la del cielo real
//    para esa altura del sol, de a poco y solo de dia con sol. Publica la ganancia en 125.x (la leen los shaders).
//   126: x on | y fuerza (0..1) | z contraste objetivo (1 = TV, 1.6 = fisico) | w cielo tapado por el estadio (0..1)
// 3) (12/12 tc7k1c, Agustin: "la luz de dia se ve plana, sin sombras diurnas ... le falta vida a las sombras y a la piel") PIEL:
//    el pasto calibra el ambiente de todo, pero la piel recibe ademas rellenos propios (rebote bajo la piel, cielo, SSGI) y el
//    volumen del estadio casi parejo en todas direcciones: medido en su prueba (12/12, de costado, sol a 43 grados) bajo la
//    mandibula llegaba 0.78 de la luz de la mejilla al sol. El medidor ahora separa la piel por su normal (al sol N.L > 0.6 sin
//    sombra / de espaldas N.L < -0.2) y calibra una ganancia del ambiente SOLO de la piel (623.x, la leen fda6 y 619b) para que
//    la relacion llegue a la de un cielo despejado para una cara (sol de frente contra la cara de espaldas, con el cielo, el
//    rebote del pasto y lo que tapa el estadio), comprimida igual que la del pasto (z126). 623: x ganancia aplicada, y relacion
//    medida (normalizada a sol de frente), z objetivo (la escribe la DLL, no tocar). 624: x = 1 apaga (0 o fila vacia = calibrada); y = 1 calibracion rapida de antes (13/12: ahora estable entre camaras).
#include "core.h"
#include <d3d11_1.h>
#include <atomic>
#include <cmath>
#include <map>
#include <mutex>
#include <algorithm>
#include <cstdio>

namespace fx {

static ID3D11ComputeShader* s_cs = nullptr; static bool s_csTried = false;
static ID3D11Buffer* s_buf = nullptr; static ID3D11UnorderedAccessView* s_uav = nullptr; static ID3D11Buffer* s_cb = nullptr;
static const int kRing = 3;
static ID3D11Buffer* s_stage[kRing] = {}; static std::atomic<int> s_stageFrame[kRing]; static std::atomic<int> s_ringW{0};
static std::atomic<int> s_frame{0}; static std::atomic<int> s_lastRun{-100};
static std::mutex s_srvMx; static std::map<ID3D11Resource*, ID3D11ShaderResourceView*> s_colorSRV;
struct MeterRes { float n[6] = {}, lum[6] = {}, r[6] = {}, g[6] = {}, b[6] = {}; float tn = 0, ta[3] = {}, tl = 0, skNdl = 0, en = 0, ea[3] = {}; bool valid = false; };   // (21/10) cancha: muestras, albedo, fraccion al sol
// (21/10) rebote del pasto: albedo promedio del pasto al sol y fraccion del pasto visible al sol, suavizados -> 158
static float s_turf[3] = {}, s_turfLit = 0.0f; static bool s_turfOk = false, s_turfSnap = true; static int s_turfMatch = -1; static double s_turfT = 0, s_turfSince = 0;
// (26/12 tc7k1c) color propio de las tribunas y la gente (fila 906 z), promedio de todo lo visto en el partido -> 907
static float s_stand[3] = {}; static double s_standN = 0; static int s_standMatch = -1; static bool s_standLog = false;
static MeterRes s_res;                       // ultima lectura (promedios)
static UINT s_mW = 0, s_mH = 0; static double s_resT = -100.0;   // (13/12 tc7k1c) tamano medido y hora de la ultima lectura (exposicion estable, filmtone.cpp)
static float s_gain = 1.0f, s_target = 0.0f, s_ratio[3] = {}, s_tintSh = 0.0f, s_tintLit = 0.0f;
static float s_skGain = 1.0f, s_skTarget = 0.0f, s_skRatio = 0.0f, s_skNdl = 0.0f;   // (12/12 tc7k1c) piel: ganancia propia del ambiente
static double s_lastUpd = 0;
static int s_calMatch = -1; static double s_calStart = 0;   // (13/12 tc7k1c) calibracion estable entre camaras
// (20/10) exposicion estable: brillo del pasto al sol (despues de la exposicion del motor) promediado corto y largo
static float s_eShort = 0.0f, s_eLong = 0.0f, s_expC = 1.0f; static int s_expMatch = -1; static double s_lastExp = 0;
// (23/10) cortes de camara del motor (camhook.cpp): la medida tomada despues de un corte es la primera de la toma nueva
static bool s_stageCut[kRing] = {}; static int s_meterCutSeen = 0; static bool s_expSnap = false;

// (13/12 tc7k1c) fraccion de la pantalla que es pasto (hasta 150 m), de la ultima lectura de menos de 1 s; -1 = sin dato.
// El pasto de la muestra de la cancha es 1 de cada 4 puntos de una grilla de paso 2 (pes_lightmeter_cs.hlsl turfS).
float LightMeterGrassFrac() {
    if (!s_res.valid || s_mW < 64 || s_mH < 64 || Now() - s_resT > 1.0) return -1.0f;
    double tot = (double)(s_mW / 2) * (double)(s_mH / 2) / 4.0;
    return (float)std::clamp(s_res.tn / tot, 0.0, 1.0);
}
// (14/12 68b8mw, Agustin: "la pupila reactiva creo que no detecta bien las luces") fraccion de la piel visible que esta AL SOL / a la luz
// principal (n[2] piel al sol, n[3] piel en sombra, con la mascara de sombra real). -1 = sin dato (menos de 300 puntos de piel o
// lectura de hace mas de 1 s). La usa la pupila (config.cpp, fila 93): un jugador a la sombra del estadio abre la pupila.
float LightMeterSkinSunFrac() {
    if (!s_res.valid || Now() - s_resT > 1.0) return -1.0f;
    float n = s_res.n[2] + s_res.n[3];
    return n >= 300.0f ? s_res.n[2] / n : -1.0f;
}
// (15/12 tc7k1c, Agustin: "la exposicion automatica debe ser de cerca cuando las sombras son muy marcadas") contraste de la piel visible:
// luz que recibe la piel al sol / la de la piel en sombra (irradiancia, sin la textura). -1 = sin dato (menos de 150 puntos de cada lado o
// lectura de hace mas de 1 s). Junto con cuanta pantalla es piel (puntos de la muestra) para saber si es un primer plano.
float LightMeterSkinContrast(float* skinPts) {
    if (skinPts) *skinPts = 0.0f;
    if (!s_res.valid || Now() - s_resT > 1.0) return -1.0f;
    if (skinPts) *skinPts = s_res.n[2] + s_res.n[3];
    if (s_res.n[2] < 150.0f || s_res.n[3] < 150.0f || s_res.lum[3] < 1e-4f) return -1.0f;
    return s_res.lum[2] / s_res.lum[3];
}
static bool MeterOn() { return g_cfg.live[126][0] > 0.5f; }   // y126 = 0: solo mide (sin calibrar)
std::atomic<bool> g_meterHook{false};

static void EnsureRes() {
    if (!g_dev.dev) return;
    if (!s_csTried) {
        s_csTried = true;
        ID3DBlob* b = CompileNamedShader(L"pes_lightmeter_cs.hlsl", "cs_5_0");
        if (b) { if (FAILED(g_dev.dev->CreateComputeShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_cs))) s_cs = nullptr; b->Release(); }
        Log("medidor de luz: %s", s_cs ? "shader listo" : "no se pudo compilar shaders\\pes_lightmeter_cs.hlsl");
        for (auto& f : s_stageFrame) f = -1;
    }
    if (!s_buf) {
        D3D11_BUFFER_DESC d = {}; d.ByteWidth = 256; d.Usage = D3D11_USAGE_DEFAULT; d.BindFlags = D3D11_BIND_UNORDERED_ACCESS; d.MiscFlags = D3D11_RESOURCE_MISC_BUFFER_ALLOW_RAW_VIEWS;
        if (SUCCEEDED(g_dev.dev->CreateBuffer(&d, nullptr, &s_buf))) {
            D3D11_UNORDERED_ACCESS_VIEW_DESC u = {}; u.Format = DXGI_FORMAT_R32_TYPELESS; u.ViewDimension = D3D11_UAV_DIMENSION_BUFFER; u.Buffer.NumElements = 64; u.Buffer.Flags = D3D11_BUFFER_UAV_FLAG_RAW;
            if (FAILED(g_dev.dev->CreateUnorderedAccessView(s_buf, &u, &s_uav))) s_uav = nullptr;
        }
    }
    if (!s_cb) { D3D11_BUFFER_DESC d = {}; d.ByteWidth = 16; d.Usage = D3D11_USAGE_DEFAULT; d.BindFlags = D3D11_BIND_CONSTANT_BUFFER; g_dev.dev->CreateBuffer(&d, nullptr, &s_cb); }
    for (auto& st : s_stage) if (!st) { D3D11_BUFFER_DESC d = {}; d.ByteWidth = 256; d.Usage = D3D11_USAGE_STAGING; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ; g_dev.dev->CreateBuffer(&d, nullptr, &st); }
}

static DXGI_FORMAT TypedFormat(DXGI_FORMAT f) {
    switch (f) {
    case DXGI_FORMAT_R16G16B16A16_TYPELESS: return DXGI_FORMAT_R16G16B16A16_FLOAT;
    case DXGI_FORMAT_R32G32B32A32_TYPELESS: return DXGI_FORMAT_R32G32B32A32_FLOAT;
    case DXGI_FORMAT_R10G10B10A2_TYPELESS: return DXGI_FORMAT_R10G10B10A2_UNORM;
    case DXGI_FORMAT_R8G8B8A8_TYPELESS: return DXGI_FORMAT_R8G8B8A8_UNORM;
    case DXGI_FORMAT_B8G8R8A8_TYPELESS: return DXGI_FORMAT_B8G8R8A8_UNORM;
    default: return f;
    }
}
static ID3D11ShaderResourceView* ColorSRV(ID3D11Resource* res) {
    std::lock_guard<std::mutex> lk(s_srvMx);
    auto it = s_colorSRV.find(res); if (it != s_colorSRV.end()) return it->second;
    ID3D11Texture2D* t = nullptr; ID3D11ShaderResourceView* v = nullptr;
    if (SUCCEEDED(res->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&t)) && t) {
        D3D11_TEXTURE2D_DESC d; t->GetDesc(&d);
        if (d.BindFlags & D3D11_BIND_SHADER_RESOURCE) {
            D3D11_SHADER_RESOURCE_VIEW_DESC sd = {}; sd.Format = TypedFormat(d.Format); sd.ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2D; sd.Texture2D.MipLevels = 1;
            if (FAILED(g_dev.dev->CreateShaderResourceView(t, &sd, &v))) v = nullptr;
        }
        t->Release();
    }
    if (s_colorSRV.size() > 8) { for (auto& kv : s_colorSRV) if (kv.second) kv.second->Release(); s_colorSRV.clear(); }
    s_colorSRV[res] = v;   // nullptr tambien (no reintentar). La vista retiene la textura: el puntero no se reutiliza
    return v;
}

// llamado despues del dibujo de la composicion, en el mismo contexto (puede ser diferido)
void LightMeterAfterComposition(ID3D11DeviceContext* c) {
    if (!MeterOn() || !g_dev.dev) return;
    int f = s_frame.load();
    int last = s_lastRun.load();
    if (f == last || (f - last < 4 && !CamCutPeek(s_meterCutSeen))) return;   // (23/10) tras un corte se mide en seguida
    if (!s_lastRun.compare_exchange_strong(last, f)) return;
    EnsureRes(); if (!s_cs || !s_uav || !s_cb) return;
    int w = s_ringW.load(); if (!s_stage[w]) return;
    // entradas de la composicion: t0 normal, t1 material, t8 albedo, t11 profundidad, t14 sombra; b2 escena; RT0 = salida
    ID3D11ShaderResourceView* in[15] = {}; c->PSGetShaderResources(0, 15, in);
    ID3D11Buffer* scb = nullptr; c->PSGetConstantBuffers(2, 1, &scb);
    ID3D11RenderTargetView* rtv[8] = {}; ID3D11DepthStencilView* dsv = nullptr; c->OMGetRenderTargets(8, rtv, &dsv);
    ID3D11ShaderResourceView* colorV = nullptr; UINT W = 0, H = 0;
    if (rtv[0]) {
        ID3D11Resource* r = nullptr; rtv[0]->GetResource(&r);
        if (r) { colorV = ColorSRV(r); ID3D11Texture2D* t = nullptr; if (SUCCEEDED(r->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&t)) && t) { D3D11_TEXTURE2D_DESC d; t->GetDesc(&d); W = d.Width; H = d.Height; t->Release(); } r->Release(); }
    }
    bool ok = colorV && in[0] && in[1] && in[8] && in[11] && in[14] && scb && W > 64 && H > 64 && (g_bbW == 0 || W == g_bbW);
    if (ok) {
        // guardar el estado de compute del juego
        ID3D11ComputeShader* pcs = nullptr; c->CSGetShader(&pcs, nullptr, nullptr);
        ID3D11ShaderResourceView* psrv[6] = {}; c->CSGetShaderResources(0, 6, psrv);
        ID3D11UnorderedAccessView* puav = nullptr; c->CSGetUnorderedAccessViews(0, 1, &puav);
        ID3D11Buffer* pcb0 = nullptr; ID3D11Buffer* pcb2 = nullptr; c->CSGetConstantBuffers(0, 1, &pcb0); c->CSGetConstantBuffers(2, 1, &pcb2);
        ID3D11Buffer* pcb1 = nullptr; c->CSGetConstantBuffers(1, 1, &pcb1); ID3D11ShaderResourceView* p120 = nullptr; c->CSGetShaderResources(120, 1, &p120);
        ID3D11Buffer* sysPS = nullptr; c->PSGetConstantBuffers(0, 1, &sysPS);   // (21/10) reloj del juego para las sombras de nubes
        // la salida de la composicion sigue enlazada como render target: desenlazar mientras se lee
        c->OMSetRenderTargets(0, nullptr, nullptr);
        const UINT stride = 2;
        UINT cbv[4] = { W, H, stride, 0 }; c->UpdateSubresource(s_cb, 0, nullptr, cbv, 0, 0);
        const UINT z[4] = { 0, 0, 0, 0 }; c->ClearUnorderedAccessViewUint(s_uav, z);
        ID3D11ShaderResourceView* srv[6] = { in[0], in[1], in[8], colorV, in[11], in[14] };
        c->CSSetShader(s_cs, nullptr, 0);
        c->CSSetShaderResources(0, 6, srv);
        c->CSSetUnorderedAccessViews(0, 1, &s_uav, nullptr);
        c->CSSetConstantBuffers(0, 1, &s_cb); c->CSSetConstantBuffers(2, 1, &scb);
        c->CSSetConstantBuffers(1, 1, &sysPS); { ID3D11ShaderResourceView* prm = g_dev.paramSRV; c->CSSetShaderResources(120, 1, &prm); }
        c->Dispatch((W / stride + 15) / 16, (H / stride + 15) / 16, 1);
        s_mW = W; s_mH = H;
        // restaurar
        ID3D11ShaderResourceView* nul[6] = {}; c->CSSetShaderResources(0, 6, nul);
        ID3D11UnorderedAccessView* nuav = nullptr; c->CSSetUnorderedAccessViews(0, 1, &nuav, nullptr);
        c->CSSetShader(pcs, nullptr, 0); c->CSSetShaderResources(0, 6, psrv);
        c->CSSetUnorderedAccessViews(0, 1, &puav, nullptr);
        c->CSSetConstantBuffers(0, 1, &pcb0); c->CSSetConstantBuffers(2, 1, &pcb2);
        c->CSSetConstantBuffers(1, 1, &pcb1); c->CSSetShaderResources(120, 1, &p120); if (pcb1) pcb1->Release(); if (p120) p120->Release(); if (sysPS) sysPS->Release();
        if (pcs) pcs->Release(); for (auto* v : psrv) if (v) v->Release(); if (puav) puav->Release(); if (pcb0) pcb0->Release(); if (pcb2) pcb2->Release();
        UINT nrt = 0; for (UINT i = 0; i < 8; i++) if (rtv[i]) nrt = i + 1;
        c->OMSetRenderTargets(nrt, rtv, dsv);
        c->CopyResource(s_stage[w], s_buf);
        s_stageCut[w] = CamCutSince(s_meterCutSeen);
        s_stageFrame[w] = f;
        s_ringW = (w + 1) % kRing;
    }
    for (auto* v : in) if (v) v->Release(); if (scb) scb->Release();
    for (auto* v : rtv) if (v) v->Release(); if (dsv) dsv->Release();
}

// relacion sol / sombra de un cielo despejado sobre el suelo, para la altura del sol (grados)
static float TargetRatio(float elevDeg) {
    const float* P = g_cfg.live[126];
    float turb = g_cfg.live[121][1] > 0.5f ? g_cfg.live[121][1] : 2.5f;
    float C = 0.09f + 0.015f * std::clamp(turb - 2.0f, 0.0f, 6.0f);                 // mas bruma = mas luz difusa
    float s = sinf(std::clamp(elevDeg, 2.0f, 90.0f) * 0.0174533f);
    float k = std::clamp(P[2] > 0.05f ? P[2] : 1.0f, 0.3f, 2.0f) * 0.5f;             // 1 = transmision de TV (comprime 50 %)
    float occl = std::clamp(P[3], 0.0f, 0.8f);                                        // el estadio tapa parte del cielo
    float r = 1.0f + k * s / (C * (1.0f - 0.5f * occl));                              // (20/10) a 40 grados ~4.8 (antes daba 7.5)
    return std::clamp(r, 1.5f, 9.0f);
}

// (12/12 tc7k1c) relacion de un cielo despejado para una CARA: piel mirando al sol (sol entero + el cielo y el rebote que ve)
// contra piel de espaldas al sol (solo cielo y rebote del pasto). Mismo modelo que TargetRatio (ASHRAE: difusa horizontal = C x
// directa normal; el estadio tapa w126 del cielo); la normal al sol mira hacia arriba sin(h), la de espaldas hacia abajo. Rebote:
// albedo del pasto medido (158) o 0.2. Se comprime como la del pasto (z126: 1 = TV)
static float SkinTargetRatio(float elevDeg, float turfAlb) {
    const float* P = g_cfg.live[126];
    float turb = g_cfg.live[121][1] > 0.5f ? g_cfg.live[121][1] : 2.5f;
    float C = 0.09f + 0.015f * std::clamp(turb - 2.0f, 0.0f, 6.0f);
    float s = sinf(std::clamp(elevDeg, 2.0f, 90.0f) * 0.0174533f);
    float k = std::clamp(P[2] > 0.05f ? P[2] : 1.0f, 0.3f, 2.0f) * 0.5f;
    float occl = std::clamp(P[3], 0.0f, 0.8f);
    float sky = C * (1.0f - 0.5f * occl);                       // cielo (difusa horizontal / directa normal)
    float rho = (turfAlb > 0.03f && turfAlb < 0.6f) ? turfAlb : 0.2f;
    float ground = rho * (s + sky);                              // lo que devuelve el pasto
    float lit = 1.0f + sky * 0.5f * (1.0f + s) + ground * 0.5f * (1.0f - s);
    float back = sky * 0.5f * (1.0f - s) + ground * 0.5f * (1.0f + s);
    float rPhys = lit / (std::max)(back, 1e-3f);
    return std::clamp(1.0f + k * (rPhys - 1.0f), 1.5f, 9.0f);
}

void LightMeterPresent() {
    float* p125 = g_cfg.live[125];
    s_frame++;
    if (!MeterOn()) { g_meterHook = false; s_gain += (1.0f - s_gain) * 0.05f; p125[0] = s_gain; g_cfg.live[128][0] = 1.0f; for (int c = 0; c < 4; c++) g_cfg.live[158][c] = g_cfg.live[907][c] = 0.0f;
        s_skGain += (1.0f - s_skGain) * 0.05f; g_cfg.live[623][0] = s_skGain; return; }
    if (!g_dev.imm) return;
    // lectura: el staging mas viejo ya listo
    int best = -1, bestF = 1 << 30;
    for (int i = 0; i < kRing; i++) { int sf = s_stageFrame[i].load(); if (sf >= 0 && sf <= s_frame - 3 && sf < bestF) { best = i; bestF = sf; } }
    if (best >= 0) {
        D3D11_MAPPED_SUBRESOURCE m;
        if (SUCCEEDED(g_dev.imm->Map(s_stage[best], 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m))) {
            const uint32_t* u = (const uint32_t*)m.pData; MeterRes r;
            for (int k = 0; k < 6; k++) { float n = (float)u[k * 5]; r.n[k] = n; if (n > 0) { r.lum[k] = u[k * 5 + 1] / 128.0f / n; r.r[k] = u[k * 5 + 2] / 128.0f / n; r.g[k] = u[k * 5 + 3] / 128.0f / n; r.b[k] = u[k * 5 + 4] / 128.0f / n; } }
            r.tn = (float)u[30];
            if (r.tn > 0) { for (int c = 0; c < 3; c++) r.ta[c] = u[31 + c] / 1024.0f / r.tn; r.tl = u[34] / 1024.0f / r.tn; }
            if (r.n[2] > 0) r.skNdl = u[35] / 1024.0f / r.n[2];   // (12/12) N.L medio de la piel al sol
            r.en = (float)u[36]; if (r.en > 0) for (int c = 0; c < 3; c++) r.ea[c] = u[37 + c] / 1024.0f / r.en;
            if (g_matchGen.load() != s_standMatch) { s_standMatch = g_matchGen.load(); s_standN = 0; s_standLog = false; }
            if (r.en > 400) {   // promedio acumulado: cada medida pesa menos, asi el rebote no cambia cuando la camara muestra otra tribuna
                s_standN = (std::min)(s_standN + 1.0, 600.0); const float a = (float)(1.0 / s_standN);
                for (int c = 0; c < 3; c++) s_stand[c] += (r.ea[c] - s_stand[c]) * a;
                if (s_standN >= 60.0 && !s_standLog) { s_standLog = true; Log("medidor de luz: color de las tribunas %.3f %.3f %.3f (60 medidas, %.0f puntos en la ultima)", s_stand[0], s_stand[1], s_stand[2], r.en); }
            }
            r.valid = true; s_res = r; s_resT = Now();
            { // (21/10) rebote del pasto: promedio de miles de puntos de la cancha (hasta 150 m), suavizado en el tiempo.
              // (23/10) el verde del pasto no cambia en el partido: los primeros 10 s se ajusta rapido (~2 s) y despues casi
              // nada (~60 s), asi un corte de camara (rayas del corte, primer plano) no lo hace "recalcular". La sombra del
              // suelo ya no sale de aca (la composicion la toma del shadow map del sol).
              if (g_matchGen.load() != s_turfMatch) { s_turfMatch = g_matchGen.load(); s_turfSnap = true; }
              double tN = Now(); double dT = std::clamp(tN - s_turfT, 0.0, 1.0); s_turfT = tN;
              if (r.tn > 300 && r.ta[1] > 0.01f) {
                  if (s_turfSnap || !s_turfOk) { for (int c = 0; c < 3; c++) s_turf[c] = r.ta[c]; s_turfLit = r.tl; s_turfOk = true; s_turfSnap = false; s_turfSince = tN; }
                  else {
                      double tauC = (tN - s_turfSince) < 10.0 ? 2.0 : 60.0;
                      float aC = (float)(1.0 - exp(-dT / tauC)), aL = (float)(1.0 - exp(-dT / 3.0));
                      for (int c = 0; c < 3; c++) s_turf[c] += (r.ta[c] - s_turf[c]) * aC;
                      s_turfLit += (r.tl - s_turfLit) * aL;
                  }
              }
            }
            g_dev.imm->Unmap(s_stage[best], 0);
            s_stageFrame[best] = -1;
            if (s_stageCut[best]) { s_stageCut[best] = false; s_expSnap = true; g_cutUse[2]++; }
            for (int c = 0; c < 3; c++) s_ratio[c] = (r.n[c * 2] > 150 && r.n[c * 2 + 1] > 150 && r.lum[c * 2 + 1] > 1e-4f) ? r.lum[c * 2] / r.lum[c * 2 + 1] : 0.0f;
            auto tint = [&](int k) { return r.n[k] > 150 ? r.b[k] / (std::max)(r.r[k], 1e-4f) : 0.0f; };
            s_tintLit = tint(0); s_tintSh = tint(1);
            // (12/12) piel: relacion normalizada a sol de frente: E_sol = S N.L + A -> (R - 1) / N.L + 1
            s_skNdl = r.skNdl;
            s_skRatio = (r.n[2] > 150 && r.n[3] > 150 && r.lum[3] > 1e-4f && r.skNdl > 0.3f) ? 1.0f + (r.lum[2] / r.lum[3] - 1.0f) / r.skNdl : 0.0f;
        }
    }
    // calibracion (cada ~0.25 s): de dia, con sol real, con pasto al sol y a la sombra en pantalla
    double t = Now();
    const float* P = g_cfg.live[126];
    float k = std::clamp(P[1], 0.0f, 1.0f);
    if (t - s_lastUpd >= 0.25) {
        double dt = (std::min)(t - s_lastUpd, 1.0); s_lastUpd = t;
        float elev = g_cfg.live[111][3]; bool sunny = g_cfg.live[114][3] > 0.5f;
        s_target = TargetRatio(elev);
        float gFull = s_gain;                                   // sin medida util (primer plano, sin sombra en el pasto): se mantiene
        if (!sunny || elev <= 4.0f) gFull = 1.0f;              // de noche / sin sol: la luz del juego
        else if (s_ratio[0] > 1.05f) {
            // la parte del sol no cambia con la ganancia: R - 1 = S / (g A)  ->  g' = g_aplicada (Rm - 1) / (Rt - 1)
            float gApp = p125[0] > 0.05f ? p125[0] : 1.0f;
            float gWant = gApp * (s_ratio[0] - 1.0f) / (s_target - 1.0f);
            // la ganancia aplicada es 1 + (gFull - 1) k  ->  gFull = 1 + (gWant - 1) / k
            gFull = k > 0.05f ? 1.0f + (gWant - 1.0f) / k : 1.0f;
        }
        // (02/11) piso 0.45 -> 0.2: en Villarreal (40 grados) la ganancia quedaba clavada en el piso con el pasto a 2.1 contra 4.9
        // del objetivo ("chato"); el modelo pedia ~0.16
        gFull = std::clamp(gFull, 0.2f, 1.8f);
        // (13/12 tc7k1c) ESTABILIDAD: en su luz.txt del 12/12 la ganancia saltaba 0.36 <-> 1.56 entre tomas (pasto sol/sombra 3.5 a 11
        // segun la camara: hojas 3D de cerca, pocas muestras de sombra) y la sombra de dia se aclaraba u oscurecia al cambiar de camara.
        // La luz del cielo no depende de la camara: solo cuentan medidas con bastante pasto al sol Y a la sombra, y despues de los
        // primeros 15 s del partido la ganancia se mueve en ~30 s (en escala log y con cada paso limitado). 624.y = 1 vuelve a lo de antes.
        bool calOld = g_cfg.live[624][1] > 0.5f;
        if (g_matchGen.load() != s_calMatch) { s_calMatch = g_matchGen.load(); s_calStart = t; }
        bool settle = t - s_calStart < 15.0;
        bool good = s_res.valid && s_res.n[0] >= 3000.0f && s_res.n[1] >= 3000.0f;
        float a = (float)(1.0 - exp(-dt / 2.5));
        if (calOld) s_gain += (gFull - s_gain) * a;
        else if (!sunny || elev <= 4.0f) s_gain += (gFull - s_gain) * a;
        else if (good) {
            float aS = settle ? a : (float)(1.0 - exp(-dt / 30.0));
            float d = std::clamp(std::log(gFull / (std::max)(s_gain, 0.05f)), -0.7f, 0.7f);
            s_gain *= std::exp(d * aS);
        }
        s_gain = std::clamp(s_gain, 0.2f, 1.8f);
        // (12/12 tc7k1c) piel: la misma cuenta con su propia ganancia (relativa a la del pasto). Sin medida util (sin piel de los
        // dos lados en pantalla) se mantiene; de noche, sin sol o con 624 apagada vuelve a 1
        const float* Q624 = g_cfg.live[624];
        bool skOn = Q624[0] < 0.5f;   // x624: 0 (o fila vacia) = calibrada, 1 = como antes
        s_skTarget = SkinTargetRatio(elev, s_turfOk ? 0.2126f * s_turf[0] + 0.7152f * s_turf[1] + 0.0722f * s_turf[2] : 0.0f);
        float gSk = s_skGain;
        if (!skOn || !sunny || elev <= 4.0f) gSk = 1.0f;
        else if (s_skRatio > 1.05f) {
            float gApp = g_cfg.live[623][0] > 0.05f ? g_cfg.live[623][0] : 1.0f;
            float gWant = gApp * (s_skRatio - 1.0f) / (s_skTarget - 1.0f);
            gSk = k > 0.05f ? 1.0f + (gWant - 1.0f) / k : 1.0f;
        }
        gSk = std::clamp(gSk, 0.3f, 1.5f);
        // (15/12 tc7k1c, Agustin: "las sombras no se ven ... con la fuerza necesaria") en su partida del 15/12 (luz.txt) la piel al sol
        // nunca llego a 1500 puntos (5 a 885: la cara al sol es poca pantalla) -> la ganancia de la piel quedo clavada en ~1 y el lado
        // en sombra de la cara medido 1.0 a 5.2 contra un objetivo de 4.9 a 9. Ahora alcanza con 400 de cada lado
        bool goodSk = s_res.valid && s_res.n[2] >= 400.0f && s_res.n[3] >= 400.0f;
        if (calOld || !skOn || !sunny || elev <= 4.0f) s_skGain += (gSk - s_skGain) * a;
        else if (goodSk) {   // (13/12) la piel tambien saltaba 0.44 <-> 1.38 entre tomas: mismas reglas que el pasto
            float aS = settle ? a : (float)(1.0 - exp(-dt / 30.0));
            float d = std::clamp(std::log(gSk / (std::max)(s_skGain, 0.05f)), -0.7f, 0.7f);
            s_skGain *= std::exp(d * aS);
        }
        s_skGain = std::clamp(s_skGain, 0.3f, 1.5f);
    }
    p125[0] = 1.0f + (s_gain - 1.0f) * k;
    p125[1] = s_ratio[0]; p125[2] = s_target; p125[3] = s_tintSh;
    { float* p623 = g_cfg.live[623]; p623[0] = 1.0f + (s_skGain - 1.0f) * k; p623[1] = s_skRatio; p623[2] = s_skTarget; p623[3] = s_skNdl; }   // (12/12) piel
    { float* t907 = g_cfg.live[907]; const bool ok = g_cfg.live[906][2] > 0.0f && s_standN > 0 && s_standMatch == g_matchGen.load();   // entra de a poco en las primeras 60 medidas
      for (int c = 0; c < 3; c++) t907[c] = ok ? s_stand[c] : 0.0f; t907[3] = ok ? (float)(std::min)(s_standN / 60.0, 1.0) : 0.0f; }
    { float* t158 = g_cfg.live[158];
      if (s_turfOk) { t158[0] = s_turf[0]; t158[1] = s_turf[1]; t158[2] = s_turf[2]; t158[3] = s_turfLit; } else for (int c = 0; c < 4; c++) t158[c] = 0.0f; }
    // exposicion estable entre camaras (129: x on, y fuerza, z segundos de memoria): el motor cambia la exposicion en cada
    // toma (primeros planos, repeticiones); una camara de TV expone para la cancha al sol y casi no salta. Se compara el
    // brillo del pasto al sol de esta toma (corto) con el de los ultimos ~40 s (largo) y se corrige la diferencia en el
    // tonemap (128.x). Sin pasto al sol en pantalla (primer plano, tribuna) se mantiene la ultima correccion.
    { const float* E = g_cfg.live[129]; float* o = g_cfg.live[128];
      if (g_matchGen.load() != s_expMatch) { s_expMatch = g_matchGen.load(); s_eShort = s_eLong = 0.0f; s_expC = 1.0f; }
      double dtE = (std::min)(t - s_lastExp, 0.5); s_lastExp = t;
      // (15/12 tc7k1c) solo tomas abiertas (30 % o mas de pasto, como el limite de EV de filmtone.cpp): de cerca quedaban 300 a 3000
      // puntos de pasto al sol alrededor del jugador (hojas 3D, sombra del cuerpo) y la correccion saltaba al acercar la camara
      float gfE = LightMeterGrassFrac();
      bool have = s_res.valid && s_res.n[0] > 300 && s_res.lum[0] > 1e-4f && gfE >= 0.3f;
      if (have) {
          float e = s_res.lum[0];
          if (s_eShort <= 0.0f || s_expSnap) s_eShort = e; if (s_eLong <= 0.0f) s_eLong = e;   // (23/10) toma nueva: su propia medida
          float mem = std::clamp(E[2] > 1.0f ? E[2] : 40.0f, 5.0f, 300.0f);
          s_eShort += (e - s_eShort) * (float)(1.0 - exp(-dtE / 0.4));
          s_eLong  += (e - s_eLong)  * (float)(1.0 - exp(-dtE / mem));
      }
      float cT = 1.0f;
      if (E[0] > 0.5f && s_eShort > 1e-4f && s_eLong > 1e-4f) cT = std::clamp(s_eLong / s_eShort, 0.6f, 1.15f);   // (20/10) baja mas de lo que sube: subir quemaba la cancha en algunas camaras
      cT = 1.0f + (cT - 1.0f) * std::clamp(E[1], 0.0f, 1.0f);
      if (!have && E[0] > 0.5f) cT = s_expC;   // sin medida: se mantiene
      if (s_expSnap && have && E[0] > 0.5f) s_expC = cT;   // (23/10) corte de camara: la correccion salta a la toma nueva (antes ~1 s de bombeo)
      else s_expC += (cT - s_expC) * (float)(1.0 - exp(-dtE / 0.5));
      s_expSnap = false;
      o[0] = E[0] > 0.5f ? s_expC : 1.0f; o[1] = s_eShort; o[2] = s_eLong; }
    g_meterHook = true;
}

std::string LightMeterSummary() {
    char b[420];
    if (!s_res.valid) return "medidor: sin datos";
    snprintf(b, sizeof b, "medidor: pasto sol/sombra %.2f (objetivo %.2f) | piel al sol/de espaldas %.2f (objetivo %.2f, N.L %.2f, ganancia piel %.2f, muestras %.0f/%.0f) | camisetas %.2f | sombra b/r %.2f (sol %.2f) | ganancia ambiente %.2f | exposicion %.2f | muestras pasto %.0f/%.0f",
        s_ratio[0], s_target, s_skRatio, s_skTarget, s_skNdl, g_cfg.live[623][0], s_res.n[2], s_res.n[3], s_ratio[2], s_tintSh, s_tintLit, g_cfg.live[125][0], g_cfg.live[128][0], s_res.n[0], s_res.n[1]);
    return b;
}

void LightMeterReloadShaders() { if (s_cs) { s_cs->Release(); s_cs = nullptr; } s_csTried = false; }

} // namespace fx
