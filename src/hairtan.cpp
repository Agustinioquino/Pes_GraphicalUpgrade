// PES21 FX (14/12, hilo "Mejorar el pelo real de las caras") - BUFFER DE HEBRAS DEL PELO. Agustin: "quiero que se vea como hair strand
// real que reaccione al sol como lo puede hacer el pelo real" + "pensa en los materiales de los pelos, y su reaccion a la luz".
// El pelo real no se ilumina con una normal: cada fibra es un cilindro y sus brillos dependen de la DIRECCION de la fibra (Marschner
// 2003: R = reflejo blanco, TT = luz que la atraviesa, TRT = segundo reflejo con el color del pelo). El G-buffer del juego no tiene
// donde guardar esa direccion (normal 11+11 bits, 6 de translucidez, 4 de tipo: todo ocupado), y por eso el pelo se iluminaba como
// una superficie lisa con una normal torcida a mano para UNA luz.
// Aca la DLL repite cada dibujo del pelo del juego (PS c75f6047 / 02f1d510, sin cambiarlos) con pes_hairtan_ps.hlsl sobre una
// textura propia RGBA8 del tamano del G-buffer, con la profundidad del juego en modo IGUAL y sin escribirla: queda marcado solo el
// pixel de pelo que de verdad se ve (los que el juego descarto por alfa no escribieron profundidad y no pasan).
//   xy = direccion de la hebra en la vista (octaedro), z = pigmento (raiz de la luminancia del color), w = hebra (1..255; 0 = vacio)
// La leen las 5 pasadas del sol en t61 (pes_hair_bsdf.hlsli), solo donde el G-buffer final sigue marcado como pelo (252/255).
// Se limpia en cada Present. Fila 638: x = 1 apaga todo (pelo como antes). Fila 639 la escribe la DLL: x = 1 el buffer esta vivo.
#include "core.h"
#include <d3d11.h>
#include <mutex>
#include <atomic>
#include <vector>

namespace fx {

static std::mutex s_mx;
static ID3D11Texture2D* s_tex = nullptr; static ID3D11RenderTargetView* s_rtv = nullptr; static ID3D11ShaderResourceView* s_srv = nullptr;
static UINT s_w = 0, s_h = 0;
static ID3D11PixelShader* s_domPS = nullptr; static bool s_domPSTried = false;   // (15/12 q6o44g) pes_hairdom_ps (mapa de opacidad de 4 capas)
static ID3D11PixelShader* s_ps[2] = {}; static bool s_psTried = false;   // 0 = tarjetas (02f1d510), 1 = cascara (c75f6047): entradas distintas
static ID3D11DepthStencilState* s_dss = nullptr;
static std::atomic<bool> s_dirty{false}, s_clean{false};
static std::atomic<int> s_draws{0}, s_fail{0};
static double s_logT = 0;
static std::atomic<int> s_geoDraws{0};   // hebras reales desde las tarjetas (fila 640)
// (14/12 18:5x, Agustin: "seguro que se renderiza? no note ningun cambio") CONTADOR REAL DE LA PLACA: cada dibujo repetido va
// dentro de una consulta de estadisticas del pipeline (D3D11_QUERY_PIPELINE_STATISTICS): cuantos triangulos solto el GS, cuantos
// quedaron en pantalla y cuantos pixeles pinto el PS. Se lee en Present sin esperar (DO_NOT_FLUSH) y va al log cada 30 s.
static constexpr int kGeoQ = 16;
static ID3D11Query* s_geoQ[kGeoQ] = {}; static int s_geoQSt[kGeoQ] = {};   // 0 libre, 1 grabando, 2 esperando el resultado
static bool s_geoQTried = false;
static thread_local int t_geoQ = -1;
static uint64_t s_geoGsTri = 0, s_geoRasTri = 0, s_geoPix = 0, s_geoIn = 0; static int s_geoQRead = 0;

// Igual que la mascara de la boca (cierre CFG del 05/11): nada se libera mientras el juego corre; lo viejo queda guardado
static std::vector<IUnknown*> s_retired;
static void Retire(IUnknown* o) { if (o) s_retired.push_back(o); }
static void ReleaseTex() {
    Retire(s_srv); Retire(s_rtv); Retire(s_tex);
    s_srv = nullptr; s_rtv = nullptr; s_tex = nullptr; s_w = s_h = 0; s_clean = false;
}

bool HairStrandOn() { return g_cfg.live[638][0] < 0.5f; }

// RTV del buffer de hebras del tamano de rt0 (el G-buffer del dibujo del pelo), el PS y el estado de profundidad. nullptr = no se puede
ID3D11RenderTargetView* HairStrandBegin(ID3D11RenderTargetView* rt0, bool shell, ID3D11PixelShader** ps, ID3D11DepthStencilState** dss) {
    if (!HairStrandOn() || !rt0 || !g_dev.dev) return nullptr;
    ID3D11Resource* r = nullptr; rt0->GetResource(&r); if (!r) return nullptr;
    D3D11_RESOURCE_DIMENSION dim = D3D11_RESOURCE_DIMENSION_UNKNOWN; r->GetType(&dim);
    D3D11_TEXTURE2D_DESC td{}; if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) ((ID3D11Texture2D*)r)->GetDesc(&td);
    r->Release();
    if (!td.Width || !td.Height || td.SampleDesc.Count != 1) { s_fail++; return nullptr; }
    std::lock_guard<std::mutex> lk(s_mx);
    if (!s_psTried) {
        s_psTried = true;
        if (ID3DBlob* b = CompileNamedShader(L"pes_hairtan_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_ps[0]); b->Release(); }
        if (ID3DBlob* b = CompileNamedShader(L"pes_hairtanb_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_ps[1]); b->Release(); }
        Log("pelo con hebras: shaders del buffer de hebras %s", (s_ps[0] && s_ps[1]) ? "listos" : "NO compilaron (ver errores): el pelo se ilumina como antes");
    }
    if (!s_ps[0] || !s_ps[1]) return nullptr;
    if (s_w != td.Width || s_h != td.Height) {
        ReleaseTex();
        D3D11_TEXTURE2D_DESC md{}; md.Width = td.Width; md.Height = td.Height; md.MipLevels = 1; md.ArraySize = 1; md.Format = DXGI_FORMAT_R16G16B16A16_UNORM;   // (24/12) 16 bits: en los 8 de abajo de z viaja la clase del pelo y cuanto cielo le llega (fila 899); + 8 MB a 1080
       
        md.SampleDesc.Count = 1; md.Usage = D3D11_USAGE_DEFAULT; md.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
        if (FAILED(g_dev.dev->CreateTexture2D(&md, nullptr, &s_tex)) || FAILED(g_dev.dev->CreateRenderTargetView(s_tex, nullptr, &s_rtv)) ||
            FAILED(g_dev.dev->CreateShaderResourceView(s_tex, nullptr, &s_srv))) { ReleaseTex(); s_fail++; Log("pelo con hebras: no se pudo crear la textura %ux%u", td.Width, td.Height); return nullptr; }
        s_w = td.Width; s_h = td.Height;
        Log("pelo con hebras: buffer de hebras %ux%u RGBA16", s_w, s_h);
        // nace sin limpiar (D3D11 no garantiza ceros): se limpia en el contexto inmediato en el proximo Present; mientras, nadie la lee
        s_dirty = true;
        return nullptr;
    }
    if (!s_clean.load()) return nullptr;
    if (!s_dss) {
        // profundidad IGUAL a la que acaba de escribir el dibujo del juego (mismo VS, mismos datos = mismo valor), sin escribir
        D3D11_DEPTH_STENCIL_DESC dd{}; dd.DepthEnable = TRUE; dd.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ZERO;
        dd.DepthFunc = D3D11_COMPARISON_EQUAL; dd.StencilEnable = FALSE;
        g_dev.dev->CreateDepthStencilState(&dd, &s_dss);
    }
    if (!s_dss) return nullptr;
    *ps = s_ps[shell ? 1 : 0]; *dss = s_dss;
    s_dirty = true; s_draws++;
    return s_rtv;
}

// (15/12 q6o44g, Agustin: "por ahora esto solo para la cara de messi", "apoyate del dll") MODELOS CON HEBRAS REALES: un dibujo de pelo con
// 60000 indices o mas es una malla de hebras del modelo (las tarjetas de una cara no llegan; el juego dibuja hasta 65535 por malla). Se
// recuerda su textura de pelo (t0) y todo dibujo de pelo con esa textura (tambien las mallas chicas: cejas, pestanas, resto) se marca
// en el buffer de hebras (b13 del PS, pes_hairtan.hlsli) para que la luz del sol lo trate como hebras de verdad.
static void* s_modelTex[16] = {}; static int s_modelTexN = 0; static ID3D11Buffer* s_flagCB[2] = {};
static void* s_modelBuf[32] = {}; static int s_modelBufI = 0; static double s_modelSeen = -10.0;
static void StrandBufs(ID3D11DeviceContext* c, void* b[2]) {   // solo se comparan las direcciones, sin guardar referencias
    ID3D11Buffer* ib = nullptr; DXGI_FORMAT f; UINT o = 0; c->IAGetIndexBuffer(&ib, &f, &o); b[0] = ib; if (ib) ib->Release();
    ID3D11Buffer* vb = nullptr; UINT st = 0, of = 0; c->IAGetVertexBuffers(0, 1, &vb, &st, &of); b[1] = vb; if (vb) vb->Release();
}
ID3D11Buffer* HairStrandModelCB(ID3D11DeviceContext* c, UINT idxCount) {
    ID3D11ShaderResourceView* t0 = nullptr; c->PSGetShaderResources(0, 1, &t0);
    void* res = nullptr; if (t0) { ID3D11Resource* r = nullptr; t0->GetResource(&r); res = r; if (r) r->Release(); t0->Release(); }
    std::lock_guard<std::mutex> lk(s_mx);
    bool model = false; for (int i = 0; i < s_modelTexN; i++) if (s_modelTex[i] == res) { model = true; break; }
    if (idxCount >= 60000) {   // (22/12) y sus memorias de indices y vertices: las otras mallas del mismo modelo (con otra textura) salen de ahi
        void* b[2] = {}; StrandBufs(c, b); s_modelSeen = Now();
        for (void* p : b) { bool have = !p; for (int i = 0; i < 32 && !have; i++) have = s_modelBuf[i] == p; if (!have) { s_modelBuf[s_modelBufI] = p; s_modelBufI = (s_modelBufI + 1) % 32; } } }
    if (!model && res && idxCount >= 60000) { s_modelTex[s_modelTexN < 16 ? s_modelTexN++ : 15] = res; model = true;
        Log("pelo con hebras: modelo con hebras reales visto (malla de %u indices); su pelo se marca para la luz de hebras", idxCount); }
    for (int k = 0; k < 2; k++) if (!s_flagCB[k]) { const float v[4] = { (float)k, 0, 0, 0 }; D3D11_BUFFER_DESC bd{}; bd.ByteWidth = 16; bd.Usage = D3D11_USAGE_IMMUTABLE; bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
        D3D11_SUBRESOURCE_DATA sd{}; sd.pSysMem = v; if (FAILED(g_dev.dev->CreateBuffer(&bd, &sd, &s_flagCB[k]))) s_flagCB[k] = nullptr; }
    return s_flagCB[model ? 1 : 0];
}

// (15/12 q6o44g) el dibujo actual es pelo de un modelo con hebras reales? (misma regla que HairStrandModelCB, sin registrar texturas nuevas)
std::atomic<unsigned long long> g_hairGeoPelos{0}, g_hairGeoDibujos{0}, g_hairGeoCeros{0};
bool HairStrandIsModel(ID3D11DeviceContext* c, UINT idxCount) {
    return HairStrandModelCB(c, idxCount) == s_flagCB[1] && s_flagCB[1] != nullptr;
}
// (22/12 q6o44g, Agustin: "el pelo con los shaders sale con una forma distinta") esta malla es de un modelo que YA trae sus hebras? Las
// cascaras chicas del modelo (2853 y 3015 indices, con la textura de la cara) no llevan la textura del pelo, asi que HairStrandIsModel no las
// reconocia y la fila 640 les hacia crecer pelos gruesos y palidos encima de los nuestros (nuca, patillas, barba, cejas)
bool HairStrandOwnsMesh(ID3D11DeviceContext* c, UINT idxCount) {
    if (HairStrandIsModel(c, idxCount)) return true;
    void* b[2] = {}; StrandBufs(c, b);
    std::lock_guard<std::mutex> lk(s_mx);
    if (Now() - s_modelSeen > 1.0) return false;
    for (void* p : b) if (p) for (void* m : s_modelBuf) if (m == p) return true;
    return idxCount == 2853 || idxCount == 3015;   // respaldo si el juego separa la memoria de cada malla: las dos cascaras de Messi 7511
}
// (15/12 q6o44g) PS del mapa de opacidad de 4 capas del pelo (headshadow.cpp / hooks.cpp HairDomReplay); se compila la primera vez
ID3D11PixelShader* HairDomPS() {
    std::lock_guard<std::mutex> lk(s_mx);
    if (!s_domPSTried && g_dev.dev) {
        s_domPSTried = true;
        if (ID3DBlob* b = CompileNamedShader(L"pes_hairdom_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_domPS); b->Release(); }
        Log("pelo con hebras: PS del mapa de opacidad de 4 capas %s", s_domPS ? "listo" : "NO compilo (ver errores): la luz que cruza el pelo sigue con la cuenta vieja");
    }
    return s_domPS;
}

// SRV para las pasadas del sol (nullptr si esta apagado o todavia no hay textura limpia)
ID3D11ShaderResourceView* HairStrandSRV() {
    if (!HairStrandOn() || !s_clean.load()) return nullptr;
    std::lock_guard<std::mutex> lk(s_mx);
    return s_srv;
}

// Present (contexto inmediato): limpiar para el cuadro siguiente, avisar a los shaders (fila 639) y registro cada 30 s
void HairStrandPresent() {
    if (s_dirty.exchange(false) && g_dev.imm) {
        std::lock_guard<std::mutex> lk(s_mx);
        if (s_rtv) { const float z[4] = { 0, 0, 0, 0 }; g_dev.imm->ClearRenderTargetView(s_rtv, z); s_clean = true; }
    }
    // fila 639 (no va al ini): x = 1 el buffer existe y esta limpio -> los PS del pelo dejan de torcer la normal y el sol usa las hebras
    { float* R = g_cfg.live[639]; R[0] = (HairStrandOn() && s_clean.load() && s_ps[0] && s_ps[1]) ? 1.0f : 0.0f; R[1] = R[2] = R[3] = 0.0f; }
    HairOwnPresent();   // (20/12 q6o44g) fila 803: pasada propia del pelo viva
    if (g_dev.imm) {   // resultados de la placa del contador de pelos (fila 640)
        std::lock_guard<std::mutex> lk(s_mx);
        for (int i = 0; i < kGeoQ; i++) if (s_geoQ[i] && s_geoQSt[i] == 2) {
            D3D11_QUERY_DATA_PIPELINE_STATISTICS st{};
            if (g_dev.imm->GetData(s_geoQ[i], &st, sizeof(st), D3D11_ASYNC_GETDATA_DONOTFLUSH) == S_OK) {
                g_hairGeoPelos += st.GSPrimitives / 2; g_hairGeoDibujos++; if (st.IAPrimitives > 0 && st.GSPrimitives == 0) g_hairGeoCeros++;
                s_geoIn += st.IAPrimitives; s_geoGsTri += st.GSPrimitives; s_geoRasTri += st.CPrimitives; s_geoPix += st.PSInvocations; s_geoQRead++;
                s_geoQSt[i] = 0;
            }
        }
    }
    double t = Now();
    if (t - s_logT > 30.0) {
        s_logT = t;
        int d = s_draws.exchange(0), f = s_fail.exchange(0);
        if (d || f) Log("pelo con hebras (30 s): %d dibujos de pelo con su direccion de hebra guardada, %d sin poder (buffer %ux%u)", d, f, s_w, s_h);
        if (int g = s_geoDraws.load()) { if (g > 1) { s_geoDraws = 1;
            std::lock_guard<std::mutex> lk(s_mx);
            Log("pelo, hebras reales (640) (30 s): %d dibujos de tarjetas con hebras | placa (%d dibujos medidos): %llu triangulos de tarjeta entraron, "
                "el GS solto %llu triangulos (%llu pelos), %llu quedaron en pantalla, %llu pixeles pintados%s", g - 1, s_geoQRead,
                (unsigned long long)s_geoIn, (unsigned long long)s_geoGsTri, (unsigned long long)(s_geoGsTri / 2), (unsigned long long)s_geoRasTri,
                (unsigned long long)s_geoPix, s_geoQRead == 0 ? " (SIN MEDIDAS: la placa no devolvio resultados)" : (s_geoGsTri == 0 ? " -> NO SALE NINGUN PELO" : ""));
            s_geoGsTri = s_geoRasTri = s_geoPix = s_geoIn = 0; s_geoQRead = 0; } }
    }
}

// ============================================================================================================================
// (14/12 q6o44g) HEBRAS REALES A PARTIR DE LAS TARJETAS (fila 640; pes_hairstrand_gs.hlsl). Agustin: "convertir esos pelos en hebras
// reales respetando las formas tamanos angulos colores ... sin consumir toda mi pc" + "una sola cabeza ... en modo editar primero
// para ver rendimiento". El dibujo de las tarjetas (PS 02f1 + VS 2f1af485) se repite con el GS: el PS sigue siendo el del juego.
// El GS lee: b2 = el del VS (proyeccion, pantalla), t120 = parametros, t0 = la textura del pelo que tiene puesta el PS.
// Sin recorte de caras (las cintas miran a la camara con cualquier orden de vertices). Todo se devuelve despues (mismo hilo).
static ID3D11GeometryShader* s_geoGS = nullptr; static bool s_geoTried = false;
static ID3D11PixelShader* s_geoPS = nullptr;   // (v3) el PS de las cejas con hebras (pes_brow_ps.hlsl): luz como las cejas
static ID3D11SamplerState* s_geoSmp = nullptr;
static ID3D11RasterizerState* s_geoRS = nullptr;
struct GeoSaved { bool on = false; ID3D11PixelShader* ps = nullptr; ID3D11Buffer* psB11 = nullptr; ID3D11Buffer* gsB4 = nullptr; ID3D11DepthStencilState* dss = nullptr; UINT ref = 0; ID3D11GeometryShader* gs = nullptr; ID3D11Buffer* b2 = nullptr; ID3D11ShaderResourceView* t120 = nullptr; ID3D11ShaderResourceView* t0 = nullptr;
                  ID3D11SamplerState* s0 = nullptr; ID3D11RasterizerState* rs = nullptr; };
static thread_local GeoSaved t_geo;

bool HairGeoOn() { return g_cfg.live[640][0] > 0.5f; }

bool HairGeoBegin(ID3D11DeviceContext* c) {
    if (!HairGeoOn() || t_geo.on || !g_dev.dev || !g_dev.paramSRV) return false;
    {
        std::lock_guard<std::mutex> lk(s_mx);
        if (!s_geoTried) {
            s_geoTried = true;
            if (ID3DBlob* b = CompileNamedShader(L"pes_hairstrand_gs.hlsl", "gs_5_0")) { g_dev.dev->CreateGeometryShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_geoGS); b->Release(); }
            if (ID3DBlob* b = CompileNamedShader(L"pes_brow_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_geoPS); b->Release(); }
            D3D11_SAMPLER_DESC sd{}; sd.Filter = D3D11_FILTER_MIN_MAG_MIP_LINEAR; sd.AddressU = sd.AddressV = sd.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP; sd.MaxLOD = D3D11_FLOAT32_MAX;
            if (FAILED(g_dev.dev->CreateSamplerState(&sd, &s_geoSmp))) s_geoSmp = nullptr;
            Log("pelo, hebras reales desde las tarjetas (640): GS %s, PS de las cejas %s, sampler %s", s_geoGS ? "listo" : "NO compilo (ver errores)", s_geoPS ? "listo" : "NO compilo", s_geoSmp ? "si" : "NO");
        }
        if (!s_geoGS || !s_geoPS || !s_geoSmp) return false;
    }
    GeoSaved& p = t_geo;
    c->GSGetShader(&p.gs, nullptr, nullptr);
    if (p.gs) { p.gs->Release(); p.gs = nullptr; return false; }   // el dibujo ya trae un GS (no deberia): no se toca
    c->GSGetConstantBuffers(2, 1, &p.b2); c->GSGetShaderResources(120, 1, &p.t120); c->GSGetShaderResources(0, 1, &p.t0); c->GSGetSamplers(0, 1, &p.s0);
    c->RSGetState(&p.rs);
    c->PSGetShader(&p.ps, nullptr, nullptr); c->PSGetConstantBuffers(11, 1, &p.psB11); c->GSGetConstantBuffers(4, 1, &p.gsB4);
    c->OMGetDepthStencilState(&p.dss, &p.ref);
    {
        std::lock_guard<std::mutex> lk(s_mx);
        if (!s_geoRS) {
            D3D11_RASTERIZER_DESC rd{};
            if (p.rs) p.rs->GetDesc(&rd); else { rd.FillMode = D3D11_FILL_SOLID; rd.DepthClipEnable = TRUE; }
            rd.CullMode = D3D11_CULL_NONE;
            if (FAILED(g_dev.dev->CreateRasterizerState(&rd, &s_geoRS))) s_geoRS = nullptr;
        }
    }
    ID3D11Buffer* vb2 = nullptr; c->VSGetConstantBuffers(2, 1, &vb2); c->GSSetConstantBuffers(2, 1, &vb2); if (vb2) vb2->Release();
    ID3D11ShaderResourceView* prm = g_dev.paramSRV; c->GSSetShaderResources(120, 1, &prm);
    ID3D11ShaderResourceView* tex = nullptr; c->PSGetShaderResources(0, 1, &tex); c->GSSetShaderResources(0, 1, &tex); if (tex) tex->Release();
    c->GSSetSamplers(0, 1, &s_geoSmp);
    if (s_geoRS) c->RSSetState(s_geoRS);
    c->GSSetShader(s_geoGS, nullptr, 0);
    // (v3) PS de las cejas con hebras; b11 vacio (sin tipo de pelo de ceja: valores por defecto); el material del pelo (b4) al GS
    c->PSSetShader(s_geoPS, nullptr, 0);
    { ID3D11Buffer* nb = nullptr; c->PSSetConstantBuffers(11, 1, &nb); }
    { ID3D11Buffer* m4 = nullptr; c->PSGetConstantBuffers(4, 1, &m4); c->GSSetConstantBuffers(4, 1, &m4); if (m4) m4->Release(); }
    {   // profundidad: "menor o igual" escribiendo (o "mayor o igual" si es invertida), como las cejas con hebras
        D3D11_DEPTH_STENCIL_DESC dd{};
        if (p.dss) p.dss->GetDesc(&dd); else { dd.DepthEnable = TRUE; dd.StencilEnable = FALSE; }
        const D3D11_COMPARISON_FUNC f = dd.DepthFunc;
        bool reversed;
        if (f == D3D11_COMPARISON_GREATER || f == D3D11_COMPARISON_GREATER_EQUAL) reversed = true;
        else if (f == D3D11_COMPARISON_LESS || f == D3D11_COMPARISON_LESS_EQUAL) reversed = false;
        else reversed = g_depthClearZero.load() > g_depthClearOne.load();
        dd.DepthEnable = TRUE; dd.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ALL;
        dd.DepthFunc = reversed ? D3D11_COMPARISON_GREATER_EQUAL : D3D11_COMPARISON_LESS_EQUAL;
        if (ID3D11DepthStencilState* ds = CachedDSS(dd)) c->OMSetDepthStencilState(ds, p.ref);
    }
    p.on = true;
    {
        std::lock_guard<std::mutex> lk(s_mx);
        if (!s_geoQTried) {
            s_geoQTried = true;
            D3D11_QUERY_DESC qd{}; qd.Query = D3D11_QUERY_PIPELINE_STATISTICS;
            for (auto& q : s_geoQ) if (FAILED(g_dev.dev->CreateQuery(&qd, &q))) q = nullptr;
        }
        t_geoQ = -1;
        for (int i = 0; i < kGeoQ; i++) if (s_geoQ[i] && s_geoQSt[i] == 0) { s_geoQSt[i] = 1; t_geoQ = i; break; }
    }
    if (t_geoQ >= 0) c->Begin(s_geoQ[t_geoQ]);
    if (s_geoDraws.fetch_add(1) == 0) Log("pelo, hebras reales (640): primer dibujo de tarjetas repetido con el GS de hebras");
    return true;
}
// justo despues del dibujo de los pelos (antes de la copia al buffer de hebras, que no se cuenta)
void HairGeoDrawn(ID3D11DeviceContext* c) {
    if (t_geoQ < 0) return;
    c->End(s_geoQ[t_geoQ]); std::lock_guard<std::mutex> lk(s_mx); s_geoQSt[t_geoQ] = 2; t_geoQ = -1;
}
void HairGeoEnd(ID3D11DeviceContext* c) {
    GeoSaved& p = t_geo; if (!p.on) return;
    HairGeoDrawn(c);
    c->GSSetShader(nullptr, nullptr, 0);
    c->GSSetConstantBuffers(2, 1, &p.b2); c->GSSetShaderResources(120, 1, &p.t120); c->GSSetShaderResources(0, 1, &p.t0); c->GSSetSamplers(0, 1, &p.s0);
    c->RSSetState(p.rs);
    c->PSSetShader(p.ps, nullptr, 0); c->PSSetConstantBuffers(11, 1, &p.psB11); c->GSSetConstantBuffers(4, 1, &p.gsB4); c->OMSetDepthStencilState(p.dss, p.ref);
    if (p.ps) p.ps->Release(); if (p.psB11) p.psB11->Release(); if (p.gsB4) p.gsB4->Release(); if (p.dss) p.dss->Release();
    if (p.b2) p.b2->Release(); if (p.t120) p.t120->Release(); if (p.t0) p.t0->Release(); if (p.s0) p.s0->Release(); if (p.rs) p.rs->Release();
    p = GeoSaved();
}

void HairStrandReloadShaders() {
    std::lock_guard<std::mutex> lk(s_mx);
    Retire(s_geoGS); s_geoGS = nullptr; Retire(s_geoPS); s_geoPS = nullptr; s_geoTried = false;
    Retire(s_ps[0]); Retire(s_ps[1]); s_ps[0] = s_ps[1] = nullptr; s_psTried = false;
    Retire(s_domPS); s_domPS = nullptr; s_domPSTried = false;   // (15/12 q6o44g)
}

}   // namespace fx
