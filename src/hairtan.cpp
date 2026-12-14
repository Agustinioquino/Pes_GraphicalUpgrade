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
static ID3D11PixelShader* s_ps[2] = {}; static bool s_psTried = false;   // 0 = tarjetas (02f1d510), 1 = cascara (c75f6047): entradas distintas
static ID3D11DepthStencilState* s_dss = nullptr;
static std::atomic<bool> s_dirty{false}, s_clean{false};
static std::atomic<int> s_draws{0}, s_fail{0};
static double s_logT = 0;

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
        D3D11_TEXTURE2D_DESC md{}; md.Width = td.Width; md.Height = td.Height; md.MipLevels = 1; md.ArraySize = 1; md.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        md.SampleDesc.Count = 1; md.Usage = D3D11_USAGE_DEFAULT; md.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
        if (FAILED(g_dev.dev->CreateTexture2D(&md, nullptr, &s_tex)) || FAILED(g_dev.dev->CreateRenderTargetView(s_tex, nullptr, &s_rtv)) ||
            FAILED(g_dev.dev->CreateShaderResourceView(s_tex, nullptr, &s_srv))) { ReleaseTex(); s_fail++; Log("pelo con hebras: no se pudo crear la textura %ux%u", td.Width, td.Height); return nullptr; }
        s_w = td.Width; s_h = td.Height;
        Log("pelo con hebras: buffer de hebras %ux%u RGBA8", s_w, s_h);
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
    double t = Now();
    if (t - s_logT > 30.0) {
        s_logT = t;
        int d = s_draws.exchange(0), f = s_fail.exchange(0);
        if (d || f) Log("pelo con hebras (30 s): %d dibujos de pelo con su direccion de hebra guardada, %d sin poder (buffer %ux%u)", d, f, s_w, s_h);
    }
}

void HairStrandReloadShaders() {
    std::lock_guard<std::mutex> lk(s_mx);
    Retire(s_ps[0]); Retire(s_ps[1]); s_ps[0] = s_ps[1] = nullptr; s_psTried = false;
}

}   // namespace fx
