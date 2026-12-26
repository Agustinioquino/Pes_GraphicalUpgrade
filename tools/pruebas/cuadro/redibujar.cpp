// Vuelve a hacer un dibujo grabado del juego (archivo .pesdraw de cuadro_grab.h) fuera del juego, con el pixel shader que se quiera probar.
// (25/12 tc7k1c) Corre en la PC de Agustin con el juego cerrado (con su placa) y en la nube bajo Wine sin placa: es DirectX 11 puro.
//
//   redibujar <dibujo.pesdraw> [--cso <carpeta>] [--ps <archivo.cso>] [--original] [--ini "x140=0,y68=0.5"] [--salida <prefijo>] [--warp]
//
//   --cso carpeta   donde estan los shaders del mod ya compilados por fxc (<hash>-ps_replace.cso; la rama build-... los trae en shadercso/)
//   --ps archivo    el pixel shader a probar (compilado). Sin esto usa el del mod que estaba puesto al grabar, o el del juego si no habia reemplazo
//   --original      usa el pixel shader ORIGINAL del juego (el que viene dentro del archivo)
//   --ini lista     cambia opciones del menu antes de dibujar (la tabla IniParams va grabada como textura t120): xN yN zN wN = valor
//   --salida pref   escribe <pref>_redibujo<i>.npy y <pref>_juego<i>.npy (float32, alto x ancho x 4, luz lineal sin revelar) por cada destino
// Imprime, por destino, la diferencia entre el redibujo y lo que dibujo el juego (con el mismo shader tiene que dar ~0: es la prueba del entorno).
#include <windows.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <string>
#include <vector>
#include "cuadro_grab.h"
using namespace cuadro;

struct Sub { uint32_t rowPitch, depthPitch; uint64_t bytes; const uint8_t* p; };
struct Chunk { uint32_t tag, a, b; const uint8_t* p; uint64_t n; ResHdr h{}; std::vector<Sub> subs; };
static std::vector<uint8_t> g_file; static std::vector<Chunk> g_ch; static ID3D11Device* dev; static ID3D11DeviceContext* ctx;

static std::vector<uint8_t> ReadAll(const char* path) { std::vector<uint8_t> v; FILE* f = fopen(path, "rb"); if (!f) return v; fseek(f, 0, SEEK_END); long long n = _ftelli64(f); fseek(f, 0, SEEK_SET); v.resize((size_t)n); fread(v.data(), 1, (size_t)n, f); fclose(f); return v; }
static bool EsRecurso(uint32_t t) { return t == kTagCB || t == kTagSRV || t == kTagRT || t == kTagDS || t == kTagVB || t == kTagIB; }
static bool Parse() {
    if (g_file.size() < 8 || memcmp(g_file.data(), "PESCUAD1", 8)) return false;
    size_t o = 8;
    while (o + 20 <= g_file.size()) {
        Chunk c; memcpy(&c.tag, &g_file[o], 4); memcpy(&c.a, &g_file[o + 4], 4); memcpy(&c.b, &g_file[o + 8], 4); memcpy(&c.n, &g_file[o + 12], 8); c.p = &g_file[o + 20]; o += 20 + (size_t)c.n;
        if (o > g_file.size()) return false;
        if (EsRecurso(c.tag) && c.n >= sizeof(ResHdr)) {
            memcpy(&c.h, c.p, sizeof(ResHdr)); const uint8_t* q = c.p + sizeof(ResHdr);
            for (uint32_t s = 0; s < c.h.nSub; s++) { Sub u; memcpy(&u.rowPitch, q, 4); memcpy(&u.depthPitch, q + 4, 4); memcpy(&u.bytes, q + 8, 8); u.p = q + 16; q += 16 + (size_t)u.bytes; c.subs.push_back(u); }
        }
        g_ch.push_back(c);
    }
    return true;
}
static const Chunk* Find(uint32_t tag, uint32_t a, uint32_t b) { for (auto& c : g_ch) if (c.tag == tag && c.a == a && c.b == b) return &c; return nullptr; }
static std::string Info(const char* key) {
    const Chunk* c = nullptr; for (auto& k : g_ch) if (k.tag == kTagInfo) c = &k; if (!c) return "";
    std::string t((const char*)c->p, (size_t)c->n), k = std::string(key) + "="; size_t i = 0;
    while (i < t.size()) { size_t e = t.find('\n', i); if (e == std::string::npos) e = t.size(); if (t.compare(i, k.size(), k) == 0) return t.substr(i + k.size(), e - i - k.size()); i = e + 1; }
    return "";
}

// recurso del archivo -> recurso de la placa. bind = para que se va a usar
static ID3D11Resource* Crear(const Chunk& c, UINT bind, std::vector<uint8_t>* parche = nullptr) {
    const ResHdr& h = c.h; std::vector<D3D11_SUBRESOURCE_DATA> sd(h.nSub);
    for (uint32_t s = 0; s < h.nSub && s < c.subs.size(); s++) { sd[s].pSysMem = (parche && s == 0) ? parche->data() : c.subs[s].p; sd[s].SysMemPitch = c.subs[s].rowPitch; sd[s].SysMemSlicePitch = c.subs[s].depthPitch; }
    if (c.subs.empty() || !c.subs[0].bytes) return nullptr;
    HRESULT hr = E_FAIL; ID3D11Resource* r = nullptr;
    if (h.dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) {
        D3D11_TEXTURE2D_DESC d{}; d.Width = h.width; d.Height = h.height; d.MipLevels = h.mips; d.ArraySize = h.array; d.Format = (DXGI_FORMAT)h.format; d.SampleDesc.Count = 1; d.BindFlags = bind; d.MiscFlags = h.misc & D3D11_RESOURCE_MISC_TEXTURECUBE;
        ID3D11Texture2D* t = nullptr; hr = dev->CreateTexture2D(&d, sd.data(), &t); r = t;
    } else if (h.dim == D3D11_RESOURCE_DIMENSION_TEXTURE3D) {
        D3D11_TEXTURE3D_DESC d{}; d.Width = h.width; d.Height = h.height; d.Depth = h.depth; d.MipLevels = h.mips; d.Format = (DXGI_FORMAT)h.format; d.BindFlags = bind;
        ID3D11Texture3D* t = nullptr; hr = dev->CreateTexture3D(&d, sd.data(), &t); r = t;
    } else if (h.dim == D3D11_RESOURCE_DIMENSION_TEXTURE1D) {
        D3D11_TEXTURE1D_DESC d{}; d.Width = h.width; d.MipLevels = h.mips; d.ArraySize = h.array; d.Format = (DXGI_FORMAT)h.format; d.BindFlags = bind;
        ID3D11Texture1D* t = nullptr; hr = dev->CreateTexture1D(&d, sd.data(), &t); r = t;
    } else if (h.dim == D3D11_RESOURCE_DIMENSION_BUFFER) {
        D3D11_BUFFER_DESC d{}; d.ByteWidth = h.byteWidth; d.BindFlags = bind; if (bind & D3D11_BIND_SHADER_RESOURCE) { d.MiscFlags = h.misc & (D3D11_RESOURCE_MISC_BUFFER_STRUCTURED | D3D11_RESOURCE_MISC_BUFFER_ALLOW_RAW_VIEWS); d.StructureByteStride = h.stride; }
        ID3D11Buffer* b = nullptr; hr = dev->CreateBuffer(&d, sd.data(), &b); r = b;
    }
    if (FAILED(hr)) { printf("  no se pudo crear el recurso (tag %.4s a %u b %u, formato %u, %ux%u): %08lx\n", (const char*)&c.tag, c.a, c.b, h.format, h.width, h.height, (unsigned long)hr); return nullptr; }
    return r;
}
static ID3D11ShaderResourceView* CrearSRV(ID3D11Resource* r, const ResHdr& h) {
    D3D11_SHADER_RESOURCE_VIEW_DESC d{}; d.Format = (DXGI_FORMAT)h.viewFormat; d.ViewDimension = (D3D11_SRV_DIMENSION)h.viewDim;
    switch (d.ViewDimension) {
    case D3D11_SRV_DIMENSION_TEXTURE2D: d.Texture2D.MostDetailedMip = h.mostMip; d.Texture2D.MipLevels = h.mipLevels; break;
    case D3D11_SRV_DIMENSION_TEXTURE2DARRAY: d.Texture2DArray.MostDetailedMip = h.mostMip; d.Texture2DArray.MipLevels = h.mipLevels; d.Texture2DArray.FirstArraySlice = h.firstSlice; d.Texture2DArray.ArraySize = h.arraySize; break;
    case D3D11_SRV_DIMENSION_TEXTURECUBE: d.TextureCube.MostDetailedMip = h.mostMip; d.TextureCube.MipLevels = h.mipLevels; break;
    case D3D11_SRV_DIMENSION_TEXTURE3D: d.Texture3D.MostDetailedMip = h.mostMip; d.Texture3D.MipLevels = h.mipLevels; break;
    case D3D11_SRV_DIMENSION_TEXTURE1D: d.Texture1D.MostDetailedMip = h.mostMip; d.Texture1D.MipLevels = h.mipLevels; break;
    case D3D11_SRV_DIMENSION_BUFFER: d.Buffer.FirstElement = h.mostMip; d.Buffer.NumElements = h.mipLevels; break;
    default: break;
    }
    ID3D11ShaderResourceView* v = nullptr; HRESULT hr = dev->CreateShaderResourceView(r, &d, &v);
    if (FAILED(hr)) { hr = dev->CreateShaderResourceView(r, nullptr, &v); if (FAILED(hr)) printf("  vista de textura fallo (formato %u dim %u): %08lx\n", h.viewFormat, h.viewDim, (unsigned long)hr); }
    return v;
}

// cualquier destino -> float32 RGBA en la CPU, pasando por la placa (asi sirve para todo formato que se pueda muestrear)
static ID3D11VertexShader* s_bvs; static ID3D11PixelShader* s_bps;
static const char* kVS = "void main(uint id:SV_VertexID, out float4 p:SV_Position){ float2 uv=float2((id<<1)&2,id&2); p=float4(uv*float2(2,-2)+float2(-1,1),0,1);}";
static const char* kPS = "Texture2D t:register(t0); float4 main(float4 p:SV_Position):SV_Target{ return t.Load(int3(p.xy,0)); }";
static bool AFloat(ID3D11Resource* tex, DXGI_FORMAT vf, UINT mip, UINT w, UINT h, std::vector<float>& out) {
    D3D11_SHADER_RESOURCE_VIEW_DESC sv{}; sv.Format = vf; sv.ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2D; sv.Texture2D.MostDetailedMip = mip; sv.Texture2D.MipLevels = 1;
    ID3D11ShaderResourceView* srv = nullptr; if (FAILED(dev->CreateShaderResourceView(tex, &sv, &srv))) return false;
    D3D11_TEXTURE2D_DESC d{}; d.Width = w; d.Height = h; d.MipLevels = 1; d.ArraySize = 1; d.Format = DXGI_FORMAT_R32G32B32A32_FLOAT; d.SampleDesc.Count = 1; d.BindFlags = D3D11_BIND_RENDER_TARGET;
    ID3D11Texture2D* rt = nullptr; dev->CreateTexture2D(&d, nullptr, &rt); ID3D11RenderTargetView* rtv = nullptr; dev->CreateRenderTargetView(rt, nullptr, &rtv);
    d.BindFlags = 0; d.Usage = D3D11_USAGE_STAGING; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ; ID3D11Texture2D* st = nullptr; dev->CreateTexture2D(&d, nullptr, &st);
    ctx->ClearState(); D3D11_VIEWPORT vp = { 0, 0, (float)w, (float)h, 0, 1 }; ctx->RSSetViewports(1, &vp); ctx->OMSetRenderTargets(1, &rtv, nullptr);
    ctx->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST); ctx->VSSetShader(s_bvs, nullptr, 0); ctx->PSSetShader(s_bps, nullptr, 0); ctx->PSSetShaderResources(0, 1, &srv); ctx->Draw(3, 0);
    ctx->CopyResource(st, rt); D3D11_MAPPED_SUBRESOURCE m; bool ok = SUCCEEDED(ctx->Map(st, 0, D3D11_MAP_READ, 0, &m));
    if (ok) { out.resize((size_t)w * h * 4); for (UINT y = 0; y < h; y++) memcpy(&out[(size_t)y * w * 4], (const uint8_t*)m.pData + (size_t)y * m.RowPitch, (size_t)w * 16); ctx->Unmap(st, 0); }
    srv->Release(); rtv->Release(); rt->Release(); st->Release(); return ok;
}
static void Npy(const std::string& path, const std::vector<float>& v, UINT w, UINT h) {
    FILE* f = fopen(path.c_str(), "wb"); if (!f) return; char hd[128]; int n = snprintf(hd, sizeof hd, "{'descr': '<f4', 'fortran_order': False, 'shape': (%u, %u, 4), }", h, w);
    std::string s(hd, n); while ((10 + s.size() + 1) % 64) s += ' '; s += '\n'; uint16_t hl = (uint16_t)s.size();
    fwrite("\x93NUMPY\x01\x00", 1, 8, f); fwrite(&hl, 2, 1, f); fwrite(s.data(), 1, s.size(), f); fwrite(v.data(), 4, v.size(), f); fclose(f);
}
static DXGI_FORMAT SinTipo(DXGI_FORMAT f) {   // formato para leer un recurso sin tipo
    switch (f) { case DXGI_FORMAT_R8G8B8A8_TYPELESS: return DXGI_FORMAT_R8G8B8A8_UNORM; case DXGI_FORMAT_B8G8R8A8_TYPELESS: return DXGI_FORMAT_B8G8R8A8_UNORM; case DXGI_FORMAT_R16G16B16A16_TYPELESS: return DXGI_FORMAT_R16G16B16A16_FLOAT;
    case DXGI_FORMAT_R32G32B32A32_TYPELESS: return DXGI_FORMAT_R32G32B32A32_FLOAT; case DXGI_FORMAT_R10G10B10A2_TYPELESS: return DXGI_FORMAT_R10G10B10A2_UNORM; case DXGI_FORMAT_R24G8_TYPELESS: return DXGI_FORMAT_R24_UNORM_X8_TYPELESS;
    case DXGI_FORMAT_R32_TYPELESS: return DXGI_FORMAT_R32_FLOAT; case DXGI_FORMAT_R16_TYPELESS: return DXGI_FORMAT_R16_UNORM; default: return f; }
}

int main(int argc, char** argv) {
    if (argc < 2) { printf("uso: redibujar <dibujo.pesdraw> [--cso carpeta] [--ps archivo.cso] [--original] [--ini \"x140=0,...\"] [--salida prefijo] [--warp]\n"); return 1; }
    std::string csoDir, psFile, ini, salida = "salida"; bool original = false, warp = false;
    for (int i = 2; i < argc; i++) { std::string a = argv[i]; if (a == "--cso" && i + 1 < argc) csoDir = argv[++i]; else if (a == "--ps" && i + 1 < argc) psFile = argv[++i]; else if (a == "--ini" && i + 1 < argc) ini = argv[++i];
        else if (a == "--salida" && i + 1 < argc) salida = argv[++i]; else if (a == "--original") original = true; else if (a == "--warp") warp = true; }
    g_file = ReadAll(argv[1]); if (!Parse()) { printf("no es un archivo de dibujo: %s\n", argv[1]); return 1; }
    D3D_FEATURE_LEVEL fl, want[] = { D3D_FEATURE_LEVEL_11_0 };
    HRESULT hr = D3D11CreateDevice(nullptr, warp ? D3D_DRIVER_TYPE_WARP : D3D_DRIVER_TYPE_HARDWARE, nullptr, 0, want, 1, D3D11_SDK_VERSION, &dev, &fl, &ctx);
    if (FAILED(hr)) hr = D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_WARP, nullptr, 0, want, 1, D3D11_SDK_VERSION, &dev, &fl, &ctx);
    if (FAILED(hr)) { printf("sin DirectX 11: %08lx\n", (unsigned long)hr); return 1; }
    { ID3DBlob* b = nullptr; D3DCompile(kVS, strlen(kVS), "v", nullptr, nullptr, "main", "vs_5_0", 0, 0, &b, nullptr); dev->CreateVertexShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_bvs);
      D3DCompile(kPS, strlen(kPS), "p", nullptr, nullptr, "main", "ps_5_0", 0, 0, &b, nullptr); dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_bps); }
    printf("dibujo: kind %s, %s indices, ps %s, vs %s\n", Info("kind").c_str(), Info("count").c_str(), Info("ps").c_str(), Info("vs").c_str());

    // la "verdad": lo que dibujo el juego
    struct Dest { UINT w = 0, h = 0, mip = 0; DXGI_FORMAT vf = DXGI_FORMAT_UNKNOWN; ID3D11Resource* tex = nullptr; ID3D11RenderTargetView* rtv = nullptr; std::vector<float> juego, antes; } dst[8];
    ID3D11RenderTargetView* rtvs[8] = {}; UINT nrt = 0;
    for (UINT i = 0; i < 8; i++) {
        const Chunk* a = Find(kTagRT, i, 0); if (!a) continue;
        Dest& D = dst[i]; D.mip = a->h.mostMip; D.w = a->h.width >> D.mip; D.h = a->h.height >> D.mip; if (!D.w) D.w = 1; if (!D.h) D.h = 1; D.vf = (DXGI_FORMAT)a->h.viewFormat; if (D.vf == DXGI_FORMAT_UNKNOWN) D.vf = SinTipo((DXGI_FORMAT)a->h.format);
        if (const Chunk* d = Find(kTagRT, i, 1)) { ID3D11Resource* t = Crear(*d, D3D11_BIND_SHADER_RESOURCE); if (t) { AFloat(t, D.vf, D.mip, D.w, D.h, D.juego); t->Release(); } }
        D.tex = Crear(*a, D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE); if (!D.tex) continue;
        AFloat(D.tex, D.vf, D.mip, D.w, D.h, D.antes);
        D3D11_RENDER_TARGET_VIEW_DESC rd{}; rd.Format = D.vf; rd.ViewDimension = D3D11_RTV_DIMENSION_TEXTURE2D; rd.Texture2D.MipSlice = D.mip;
        if (a->h.viewDim == D3D11_RTV_DIMENSION_TEXTURE2DARRAY) { rd.ViewDimension = D3D11_RTV_DIMENSION_TEXTURE2DARRAY; rd.Texture2DArray.MipSlice = D.mip; rd.Texture2DArray.FirstArraySlice = a->h.firstSlice; rd.Texture2DArray.ArraySize = a->h.arraySize; }
        if (FAILED(dev->CreateRenderTargetView(D.tex, &rd, &D.rtv))) printf("  destino %u: no se pudo crear la vista\n", i);
        rtvs[i] = D.rtv; nrt = i + 1;
    }
    ctx->ClearState();
    // profundidad (con su contenido de antes, si la placa lo permite)
    ID3D11DepthStencilView* dsv = nullptr;
    if (const Chunk* a = Find(kTagDS, 0, 0)) {
        ID3D11Resource* t = Crear(*a, D3D11_BIND_DEPTH_STENCIL);
        if (!t) { D3D11_TEXTURE2D_DESC d{}; d.Width = a->h.width; d.Height = a->h.height; d.MipLevels = 1; d.ArraySize = 1; d.Format = (DXGI_FORMAT)a->h.format; d.SampleDesc.Count = 1; d.BindFlags = D3D11_BIND_DEPTH_STENCIL; ID3D11Texture2D* t2 = nullptr; dev->CreateTexture2D(&d, nullptr, &t2); t = t2; printf("  OJO: la profundidad arranca vacia (no se pudo cargar la grabada)\n"); }
        if (t) { D3D11_DEPTH_STENCIL_VIEW_DESC dd{}; dd.Format = (DXGI_FORMAT)a->h.viewFormat; dd.ViewDimension = D3D11_DSV_DIMENSION_TEXTURE2D; dd.Texture2D.MipSlice = a->h.mostMip; dd.Flags = a->h.mipLevels;
            if (FAILED(dev->CreateDepthStencilView(t, &dd, &dsv))) { dd.Flags = 0; dev->CreateDepthStencilView(t, &dd, &dsv); } }
    }
    // shaders
    auto Bytecode = [&](int s, std::vector<uint8_t>& out) -> bool {
        const Chunk* c = nullptr; for (auto& k : g_ch) if (k.tag == kTagShader && k.a == (uint32_t)s) c = &k; if (!c) return false;
        uint64_t hash; memcpy(&hash, c->p, 8); static const char* suf[5] = { "vs", "hs", "ds", "gs", "ps" };
        if (s == 4 && !psFile.empty()) { out = ReadAll(psFile.c_str()); printf("  pixel shader: %s (%zu bytes)\n", psFile.c_str(), out.size()); return !out.empty(); }
        if (c->b && !(s == 4 && original) && !csoDir.empty()) { char n[512]; snprintf(n, sizeof n, "%s/%016llx-%s_replace.cso", csoDir.c_str(), (unsigned long long)hash, suf[s]); out = ReadAll(n); if (!out.empty()) { printf("  %s: el del mod (%s)\n", suf[s], n); return true; } printf("  OJO: falta %s; uso el original del juego\n", n); }
        else if (c->b && !(s == 4 && original)) printf("  OJO: %s estaba reemplazado por el mod y no se dio --cso: uso el original del juego\n", suf[s]);
        out.assign(c->p + 8, c->p + c->n); return !out.empty();
    };
    std::vector<uint8_t> bc; ID3D11VertexShader* vs = nullptr; ID3D11HullShader* hs = nullptr; ID3D11DomainShader* dsS = nullptr; ID3D11GeometryShader* gs = nullptr; ID3D11PixelShader* ps = nullptr; std::vector<uint8_t> vsbc;
    if (Bytecode(0, bc)) { dev->CreateVertexShader(bc.data(), bc.size(), nullptr, &vs); vsbc = bc; }
    if (Bytecode(1, bc)) dev->CreateHullShader(bc.data(), bc.size(), nullptr, &hs);
    if (Bytecode(2, bc)) dev->CreateDomainShader(bc.data(), bc.size(), nullptr, &dsS);
    if (Bytecode(3, bc)) dev->CreateGeometryShader(bc.data(), bc.size(), nullptr, &gs);
    if (Bytecode(4, bc)) { hr = dev->CreatePixelShader(bc.data(), bc.size(), nullptr, &ps); if (FAILED(hr)) { printf("el pixel shader no se pudo crear: %08lx\n", (unsigned long)hr); return 2; } }
    ctx->VSSetShader(vs, nullptr, 0); ctx->HSSetShader(hs, nullptr, 0); ctx->DSSetShader(dsS, nullptr, 0); ctx->GSSetShader(gs, nullptr, 0); ctx->PSSetShader(ps, nullptr, 0);
    // opciones del menu a cambiar: fila N, componente xyzw de la textura IniParams (t120 del pixel shader)
    std::map<uint64_t, float> cambios;
    for (size_t i = 0; i < ini.size();) { size_t e = ini.find(',', i); if (e == std::string::npos) e = ini.size(); std::string k = ini.substr(i, e - i); i = e + 1; while (!k.empty() && k[0] == ' ') k.erase(0, 1);
        size_t q = k.find('='); if (q == std::string::npos || k.size() < 3) continue; int comp = k[0] == 'x' ? 0 : k[0] == 'y' ? 1 : k[0] == 'z' ? 2 : k[0] == 'w' ? 3 : -1; if (comp < 0) continue;
        cambios[(uint64_t)atoi(k.c_str() + 1) * 4 + comp] = (float)atof(k.c_str() + q + 1); }
    // constantes, muestreadores y texturas de cada etapa
    std::map<const uint8_t*, ID3D11Resource*> hechos; int nTex = 0, nCB = 0;
    for (auto& c : g_ch) {
        if (c.tag == kTagCB) { ID3D11Buffer* b = (ID3D11Buffer*)Crear(c, D3D11_BIND_CONSTANT_BUFFER); if (!b) continue; nCB++;
            switch (c.a) { case 0: ctx->VSSetConstantBuffers(c.b, 1, &b); break; case 1: ctx->HSSetConstantBuffers(c.b, 1, &b); break; case 2: ctx->DSSetConstantBuffers(c.b, 1, &b); break; case 3: ctx->GSSetConstantBuffers(c.b, 1, &b); break; default: ctx->PSSetConstantBuffers(c.b, 1, &b); } }
        else if (c.tag == kTagSampler) { D3D11_SAMPLER_DESC d; memcpy(&d, c.p, sizeof d); ID3D11SamplerState* s = nullptr; dev->CreateSamplerState(&d, &s);
            switch (c.a) { case 0: ctx->VSSetSamplers(c.b, 1, &s); break; case 1: ctx->HSSetSamplers(c.b, 1, &s); break; case 2: ctx->DSSetSamplers(c.b, 1, &s); break; case 3: ctx->GSSetSamplers(c.b, 1, &s); break; default: ctx->PSSetSamplers(c.b, 1, &s); } }
        else if (c.tag == kTagSRV) {
            std::vector<uint8_t> parche; bool esIni = c.b == 120 && c.h.dim == D3D11_RESOURCE_DIMENSION_TEXTURE1D && c.h.format == DXGI_FORMAT_R32G32B32A32_FLOAT && !cambios.empty();
            if (esIni) { parche.assign(c.subs[0].p, c.subs[0].p + c.subs[0].bytes); for (auto& kv : cambios) if ((kv.first + 1) * 4 <= parche.size()) memcpy(&parche[kv.first * 4], &kv.second, 4); }
            ID3D11Resource* r = Crear(c, D3D11_BIND_SHADER_RESOURCE, esIni ? &parche : nullptr); if (!r) continue; nTex++;
            ID3D11ShaderResourceView* v = CrearSRV(r, c.h); if (!v) continue;
            switch (c.a) { case 0: ctx->VSSetShaderResources(c.b, 1, &v); break; case 1: ctx->HSSetShaderResources(c.b, 1, &v); break; case 2: ctx->DSSetShaderResources(c.b, 1, &v); break; case 3: ctx->GSSetShaderResources(c.b, 1, &v); break; default: ctx->PSSetShaderResources(c.b, 1, &v); }
        }
    }
    if (!cambios.empty()) printf("  opciones cambiadas: %zu (%s)\n", cambios.size(), ini.c_str());
    // malla
    const Chunk* lo = nullptr; for (auto& k : g_ch) if (k.tag == kTagLayout) lo = &k;
    if (lo && !vsbc.empty()) { uint32_t n; memcpy(&n, lo->p, 4); std::vector<LayoutElem> el(n); memcpy(el.data(), lo->p + 4, n * sizeof(LayoutElem)); std::vector<D3D11_INPUT_ELEMENT_DESC> d(n);
        for (uint32_t i = 0; i < n; i++) d[i] = { el[i].sem, el[i].idx, (DXGI_FORMAT)el[i].fmt, el[i].slot, el[i].off, (D3D11_INPUT_CLASSIFICATION)el[i].cls, el[i].step };
        ID3D11InputLayout* il = nullptr; if (FAILED(dev->CreateInputLayout(d.data(), n, vsbc.data(), vsbc.size(), &il))) printf("  OJO: no se pudo crear el formato de la malla\n"); ctx->IASetInputLayout(il); }
    for (auto& c : g_ch) if (c.tag == kTagVB) { ID3D11Buffer* b = (ID3D11Buffer*)Crear(c, D3D11_BIND_VERTEX_BUFFER); UINT st = c.b, of = c.h.mostMip; if (b) ctx->IASetVertexBuffers(c.a, 1, &b, &st, &of); }
    for (auto& c : g_ch) if (c.tag == kTagIB) { ID3D11Buffer* b = (ID3D11Buffer*)Crear(c, D3D11_BIND_INDEX_BUFFER); if (b) ctx->IASetIndexBuffer(b, (DXGI_FORMAT)c.a, c.b); }
    ctx->IASetPrimitiveTopology((D3D11_PRIMITIVE_TOPOLOGY)atoi(Info("topologia").c_str()));
    // estados
    for (auto& c : g_ch) {
        if (c.tag == kTagRaster) { D3D11_RASTERIZER_DESC d; memcpy(&d, c.p, sizeof d); ID3D11RasterizerState* s = nullptr; dev->CreateRasterizerState(&d, &s); ctx->RSSetState(s); }
        else if (c.tag == kTagBlend) { D3D11_BLEND_DESC d; memcpy(&d, c.p, sizeof d); FLOAT bf[4]; memcpy(bf, c.p + sizeof d, 16); UINT m; memcpy(&m, c.p + sizeof d + 16, 4); ID3D11BlendState* s = nullptr; if (c.a) dev->CreateBlendState(&d, &s); ctx->OMSetBlendState(s, bf, m); }
        else if (c.tag == kTagDepth) { D3D11_DEPTH_STENCIL_DESC d; memcpy(&d, c.p, sizeof d); UINT ref; memcpy(&ref, c.p + sizeof d, 4); ID3D11DepthStencilState* s = nullptr; if (c.a) dev->CreateDepthStencilState(&d, &s); ctx->OMSetDepthStencilState(s, ref); }
        else if (c.tag == kTagView) { uint32_t n; memcpy(&n, c.p, 4); if (n) ctx->RSSetViewports(n, (const D3D11_VIEWPORT*)(c.p + 4)); uint32_t m; memcpy(&m, c.p + 4 + n * sizeof(D3D11_VIEWPORT), 4); if (m) ctx->RSSetScissorRects(m, (const D3D11_RECT*)(c.p + 8 + n * sizeof(D3D11_VIEWPORT))); }
    }
    ctx->OMSetRenderTargets(nrt, rtvs, dsv);
    int kind = atoi(Info("kind").c_str()); UINT count = (UINT)strtoul(Info("count").c_str(), nullptr, 10), start = (UINT)strtoul(Info("start").c_str(), nullptr, 10), inst = (UINT)strtoul(Info("inst").c_str(), nullptr, 10), si = (UINT)strtoul(Info("startInst").c_str(), nullptr, 10); INT base = atoi(Info("base").c_str());
    printf("  %d texturas, %d bloques de constantes, %u destinos%s\n", nTex, nCB, nrt, dsv ? ", con profundidad" : "");
    DWORD t0 = GetTickCount();
    if (kind == 1) ctx->DrawIndexed(count, start, base); else if (kind == 2) ctx->DrawInstanced(count, inst, start, si); else if (kind == 3) ctx->DrawIndexedInstanced(count, inst, start, base, si); else ctx->Draw(count, start);
    ctx->Flush();
    int peor = 0;
    for (UINT i = 0; i < nrt; i++) {
        Dest& D = dst[i]; if (!D.tex) continue; std::vector<float> re; if (!AFloat(D.tex, D.vf, D.mip, D.w, D.h, re)) { printf("destino %u: no se pudo leer\n", i); continue; }
        char n[600]; snprintf(n, sizeof n, "%s_redibujo%u.npy", salida.c_str(), i); Npy(n, re, D.w, D.h);
        if (!D.juego.empty()) { snprintf(n, sizeof n, "%s_juego%u.npy", salida.c_str(), i); Npy(n, D.juego, D.w, D.h); }
        double sd = 0, mx = 0, cambio = 0; size_t N = re.size(), malos = 0;
        for (size_t k = 0; k < N; k++) { if (!D.juego.empty()) { double d = fabs((double)re[k] - D.juego[k]); if (!(d == d)) { malos++; continue; } sd += d; if (d > mx) mx = d; } if (!D.antes.empty()) cambio += fabs((double)re[k] - D.antes[k]); }
        printf("destino %u (%ux%u, formato %u): el dibujo cambio %.5f de promedio; contra el juego: diferencia media %.6f, maxima %.4f%s\n", i, D.w, D.h, (unsigned)D.vf, cambio / (double)N, D.juego.empty() ? -1.0 : sd / (double)N, mx, malos ? " (hay valores no numericos)" : "");
        if (!D.juego.empty() && sd / (double)N > 0.002) peor = 3;
    }
    printf("listo en %lu ms\n", (unsigned long)(GetTickCount() - t0));
    return peor;
}
