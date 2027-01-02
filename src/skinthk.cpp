// PES21 FX (14/12 tc7k1c) GROSOR Y CURVATURA HORNEADOS DE LA PIEL DE LA CARA. Agustin: "al sss le faltan mapas para un resultado
// preciso y de mayor calidad como un depth map, y otros mapas" -> eligio "grosor y curvatura horneados".
// textures\pes_skin_thick.dds (tools/sss_mapas/hornear_grosor_curvatura.py, horneado de los face_high.fmdl de la plantilla de Konami en
// las UV de la cara): R grosor local, G curvatura, B cavidad, A dato. El G-buffer no tiene donde guardarlo (ver hairtan.cpp), asi que
// como el buffer de hebras: cada dibujo de la piel de la cara (PS 5ce3 / ce188 con el VS del mod faab87ee / 455eb97b) se repite con
// pes_skinthk_ps / pes_skinthkb_ps sobre una textura RGBA8 del tamano del G-buffer, profundidad del juego en modo IGUAL sin escribirla
// (solo la piel que se ve), el mapa en t0 (el del juego vuelve despues). Las 5 pasadas del sol la leen en t62 (pes_skinthk.hlsli).
// Se limpia en cada Present. Fila 642: x = 1 apaga (la DLL no repite nada y los shaders vuelven a la medida sola).
// (14/12 v2) Cada cara con su propio mapa, horneado en el juego con su malla (skinbake.cpp): hooks.cpp SkinThkReplay lo pone en t0 en
// vez del generico cuando ya esta (w642 = 1 = solo el generico).
#include "core.h"
#include <d3d11.h>
#include <mutex>
#include <atomic>
#include <vector>
#include <DDSTextureLoader.h>

namespace fx {

static std::mutex s_mx;
static ID3D11Texture2D* s_tex = nullptr; static ID3D11RenderTargetView* s_rtv = nullptr; static ID3D11ShaderResourceView* s_srv = nullptr;
static UINT s_w = 0, s_h = 0;
static ID3D11PixelShader* s_ps[3] = {}; static bool s_psTried = false;   // 0 = 5ce3 (una UV), 1 = ce188 (dos UV, animacion facial), 2 = cuerpo aa7d (15/12)
static ID3D11ShaderResourceView* s_map = nullptr; static bool s_mapTried = false;
static ID3D11ShaderResourceView* s_mapArm = nullptr;   // (15/12) brazos y manos: textures\pes_body_thick_arm.dds
static ID3D11DepthStencilState* s_dss = nullptr;
static std::atomic<bool> s_dirty{false}, s_clean{false};
static std::atomic<int> s_draws{0}, s_fail{0};
static double s_logT = 0;

static std::vector<IUnknown*> s_retired;   // como hairtan: nada se libera con el juego andando
static void Retire(IUnknown* o) { if (o) s_retired.push_back(o); }
static void ReleaseTex() { Retire(s_srv); Retire(s_rtv); Retire(s_tex); s_srv = nullptr; s_rtv = nullptr; s_tex = nullptr; s_w = s_h = 0; s_clean = false; }

bool SkinThkOn() { return g_cfg.live[642][0] < 0.5f; }

// RTV del buffer (tamano de rt0), PS, estado de profundidad y el mapa horneado. nullptr = no se puede (el dibujo del juego queda igual)
ID3D11RenderTargetView* SkinThkBegin(ID3D11RenderTargetView* rt0, int kind, ID3D11PixelShader** ps, ID3D11DepthStencilState** dss, ID3D11ShaderResourceView** map) {
    if (!SkinThkOn() || !rt0 || !g_dev.dev) return nullptr;
    ID3D11Resource* r = nullptr; rt0->GetResource(&r); if (!r) return nullptr;
    D3D11_RESOURCE_DIMENSION dim = D3D11_RESOURCE_DIMENSION_UNKNOWN; r->GetType(&dim);
    D3D11_TEXTURE2D_DESC td{}; if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) ((ID3D11Texture2D*)r)->GetDesc(&td);
    r->Release();
    if (!td.Width || !td.Height || td.SampleDesc.Count != 1) { s_fail++; return nullptr; }
    std::lock_guard<std::mutex> lk(s_mx);
    if (!s_psTried) {
        s_psTried = true;
        if (ID3DBlob* b = CompileNamedShader(L"pes_skinthk_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_ps[0]); b->Release(); }
        if (ID3DBlob* b = CompileNamedShader(L"pes_skinthkb_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_ps[1]); b->Release(); }
        if (ID3DBlob* b = CompileNamedShader(L"pes_skinthkc_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_ps[2]); b->Release(); }
        Log("piel, grosor horneado (642): shaders %s, cuerpo %s", (s_ps[0] && s_ps[1]) ? "listos" : "NO compilaron (ver errores): el SSS usa solo la medida del sol", s_ps[2] ? "listo" : "NO compilo");
    }
    if (!s_mapTried) {
        s_mapTried = true;
        const std::wstring p = g_cfg.baseDir + L"textures\\pes_skin_thick.dds";
        if (GetFileAttributesW(p.c_str()) == INVALID_FILE_ATTRIBUTES || FAILED(DirectX::CreateDDSTextureFromFile(g_dev.dev, p.c_str(), nullptr, &s_map))) s_map = nullptr;
        Log("piel, grosor horneado (642): textures\\pes_skin_thick.dds %s", s_map ? "cargado" : "NO esta o no se pudo leer: solo las caras horneadas en el juego (skinbake.cpp)");
        const std::wstring pa = g_cfg.baseDir + L"textures\\pes_body_thick_arm.dds";
        if (GetFileAttributesW(pa.c_str()) == INVALID_FILE_ATTRIBUTES || FAILED(DirectX::CreateDDSTextureFromFile(g_dev.dev, pa.c_str(), nullptr, &s_mapArm))) s_mapArm = nullptr;
        Log("piel, grosor horneado (642): textures\\pes_body_thick_arm.dds (brazos y manos) %s", s_mapArm ? "cargado" : "NO esta o no se pudo leer");
    }
    if (!s_ps[0] || !s_ps[1]) return nullptr;   // (14/12) sin el generico igual sirve el horneado de cada cara (skinbake.cpp)
    if (s_w != td.Width || s_h != td.Height) {
        ReleaseTex();
        D3D11_TEXTURE2D_DESC md{}; md.Width = td.Width; md.Height = td.Height; md.MipLevels = 1; md.ArraySize = 1; md.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        md.SampleDesc.Count = 1; md.Usage = D3D11_USAGE_DEFAULT; md.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
        if (FAILED(g_dev.dev->CreateTexture2D(&md, nullptr, &s_tex)) || FAILED(g_dev.dev->CreateRenderTargetView(s_tex, nullptr, &s_rtv)) ||
            FAILED(g_dev.dev->CreateShaderResourceView(s_tex, nullptr, &s_srv))) { ReleaseTex(); s_fail++; Log("piel, grosor horneado: no se pudo crear la textura %ux%u", td.Width, td.Height); return nullptr; }
        s_w = td.Width; s_h = td.Height;
        Log("piel, grosor horneado: buffer %ux%u RGBA8", s_w, s_h);
        s_dirty = true;   // nace sin limpiar: se limpia en el proximo Present y recien ahi se usa
        return nullptr;
    }
    if (!s_clean.load()) return nullptr;
    if (!s_dss) {
        D3D11_DEPTH_STENCIL_DESC dd{}; dd.DepthEnable = TRUE; dd.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ZERO;
        dd.DepthFunc = D3D11_COMPARISON_EQUAL; dd.StencilEnable = FALSE;
        g_dev.dev->CreateDepthStencilState(&dd, &s_dss);
    }
    if (!s_dss) return nullptr;
    if (kind == 2 && (!s_ps[2] || !s_mapArm)) return nullptr;
    *ps = s_ps[kind == 2 ? 2 : (kind == 1 ? 1 : 0)]; *dss = s_dss; *map = kind == 2 ? s_mapArm : s_map;
    s_dirty = true; s_draws++;
    return s_rtv;
}

ID3D11ShaderResourceView* SkinThkSRV() {
    if (!SkinThkOn() || !s_clean.load()) return nullptr;
    std::lock_guard<std::mutex> lk(s_mx);
    return s_srv;
}

void SkinThkPresent() {
    if (s_dirty.exchange(false) && g_dev.imm) {
        std::lock_guard<std::mutex> lk(s_mx);
        if (s_rtv) { const float z[4] = { 0, 0.5f, 0, 0 }; g_dev.imm->ClearRenderTargetView(s_rtv, z); s_clean = true; }
    }
    double t = Now();
    if (t - s_logT > 30.0) {
        s_logT = t;
        int d = s_draws.exchange(0), f = s_fail.exchange(0);
        if (d || f) Log("piel, grosor horneado (30 s): %d dibujos de la piel de la cara con su grosor y curvatura, %d sin poder (buffer %ux%u)", d, f, s_w, s_h);
    }
}

void SkinThkReload() {
    std::lock_guard<std::mutex> lk(s_mx);
    Retire(s_ps[0]); Retire(s_ps[1]); Retire(s_ps[2]); s_ps[0] = s_ps[1] = s_ps[2] = nullptr; s_psTried = false;
    Retire(s_map); s_map = nullptr; Retire(s_mapArm); s_mapArm = nullptr; s_mapTried = false;
}

}   // namespace fx
