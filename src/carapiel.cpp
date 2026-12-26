// PES21 FX (24/12 tc7k1c) - CARAS CONVERTIDAS DIBUJADAS CON EL SHADER DE PIEL. Agustin: "pq algunas caras no se detectan como piel".
// El juego dibuja la cara de Dibu, Enzo y Nico Paz con el VS 66917213 + PS 2403607a: un material comun con recorte que tambien usan el pelo y
// objetos del estadio. Ese PS deja o1.z = 0 (sin translucidez) y o2.z = 1 (sin la marca de piel), asi que no les llega nada de lo que el mod hace
// en la piel: luz que cruza, penumbra con color, oclusion rojiza, dos brillos, poros, arrugas ni teselacion.
// COMO SE RECONOCE LA CARA: el juego repite las mallas de la piel de la cabeza con el VS de cabeza (faab87ee) + PS 9753c16e. La malla que pasa por
// ahi es piel; el pelo y los objetos no pasan nunca. Se anota esa malla (indices, vertices, rango) con la disposicion de vertices que el juego usa
// para ese VS, y cuando la misma malla llega con 66917213 + 2403607a se dibuja como una cara de Konami: faab87ee + 5ce3ed87.
// QUE SE LE DA AL PS: las texturas 0..2 son las mismas en los dos. La 3 (translucidez) no viene: va un mapa negro con mipmaps y 5ce3 pone el nivel que
// corresponde al tono de esa piel (fila 625). Las 4..7 (suciedad y arrugas del juego) van vacias y los pesos del material (b4) en cero; solo se copia
// el primer valor del material original (sale en o2.w), que 5ce3 lee de m_materials[7] cuando m_materials[6].x = 895 (en una cara de Konami no pasa).
// Fila 895: x 0 = si, 1 = no (como antes). "Ver original" no pasa por aca.
#include "core.h"
#include <d3d11_1.h>
#include <atomic>
#include <map>
#include <mutex>
#include <tuple>

namespace fx {

static constexpr uint64_t kVSComun = 0x66917213728b4dc9ULL, kPSComun = 0x2403607a538cad41ULL, kVSCabeza = 0xfaab87ee4ef8b783ULL, kPSCabeza2 = 0x9753c16ede2a18aaULL,
                          kPSPiel = 0x5ce3ed8702271bc1ULL;
using MallaKey = std::tuple<ID3D11Buffer*, ID3D11Buffer*, UINT, UINT, INT>;   // indices, vertices, cantidad, inicio, base
static std::mutex s_mx;
static std::map<MallaKey, ID3D11InputLayout*> s_mallas;   // con s_mx; la disposicion queda con referencia
static ID3D11Buffer* s_mat = nullptr; static ID3D11ShaderResourceView* s_trm = nullptr; static ID3D11SamplerState* s_smp[2] = {}; static bool s_listo = false, s_fallo = false;   // con s_mx
static std::atomic<int> s_n{0}, s_sinMat{0}, s_igual{0};

static MallaKey LaMalla(ID3D11DeviceContext* c, UINT n, UINT ini, INT base) {   // los punteros solo se comparan: no se guardan referencias
    ID3D11Buffer *ib = nullptr, *vb = nullptr; DXGI_FORMAT f; UINT off = 0, st = 0, vo = 0;
    c->IAGetIndexBuffer(&ib, &f, &off); c->IAGetVertexBuffers(0, 1, &vb, &st, &vo);
    MallaKey k{ ib, vb, n, ini + off, base + (INT)vo };
    if (ib) ib->Release(); if (vb) vb->Release();
    return k;
}
static bool Recursos() {   // con s_mx
    if (s_listo || s_fallo) return s_listo;
    ID3D11Device* dev = g_dev.dev; if (!dev) return false;
    float m[32] = {}; m[4] = 1.0f; m[24] = 895.0f;   // [1].x exponente del velo de borde (fuerza 0), [6].x = 895: "material de cara convertida"
    D3D11_BUFFER_DESC bd{}; bd.ByteWidth = sizeof m; bd.Usage = D3D11_USAGE_DEFAULT; bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
    D3D11_SUBRESOURCE_DATA sd{ m, 0, 0 };
    static const uint8_t kCero[8 * 8 * 4] = {}; D3D11_SUBRESOURCE_DATA mip[4]; for (int i = 0; i < 4; i++) mip[i] = { kCero, 32u >> i, 0 };
    D3D11_TEXTURE2D_DESC td{}; td.Width = td.Height = 8; td.MipLevels = 4; td.ArraySize = 1; td.Format = DXGI_FORMAT_R8G8B8A8_UNORM; td.SampleDesc.Count = 1;
    td.Usage = D3D11_USAGE_IMMUTABLE; td.BindFlags = D3D11_BIND_SHADER_RESOURCE;
    D3D11_SAMPLER_DESC s{}; s.Filter = D3D11_FILTER_MIN_MAG_MIP_LINEAR; s.AddressU = s.AddressV = s.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP; s.ComparisonFunc = D3D11_COMPARISON_NEVER;
    s.MaxLOD = D3D11_FLOAT32_MAX; s.MaxAnisotropy = 1;
    ID3D11Texture2D* t = nullptr;
    bool ok = SUCCEEDED(dev->CreateBuffer(&bd, &sd, &s_mat)) && SUCCEEDED(dev->CreateTexture2D(&td, mip, &t)) && SUCCEEDED(dev->CreateShaderResourceView(t, nullptr, &s_trm)) &&
              SUCCEEDED(dev->CreateSamplerState(&s, &s_smp[0]));
    s.Filter = D3D11_FILTER_ANISOTROPIC; s.MaxAnisotropy = 8;
    ok = ok && SUCCEEDED(dev->CreateSamplerState(&s, &s_smp[1]));
    if (t) t->Release();
    s_listo = ok; s_fallo = !ok;
    Log("caras convertidas con el shader de piel (fila 895): recursos %s", ok ? "listos" : "NO se pudieron crear (quedan como antes)");
    return ok;
}

void CaraPielBegin(ID3D11DeviceContext* c, const ShaderEntry* ps, const ShaderEntry* vs, UINT n, UINT ini, INT base, CaraPielScope& s) {
    if (!ps || !vs) return;
    if (vs->hash == kVSCabeza && ps->hash == kPSCabeza2) {   // malla de piel de cabeza
        const MallaKey k = LaMalla(c, n, ini, base); std::lock_guard<std::mutex> lk(s_mx);
        if (s_mallas.size() < 1024 && !s_mallas.count(k)) { ID3D11InputLayout* il = nullptr; c->IAGetInputLayout(&il); if (il) s_mallas[k] = il; }
        return;
    }
    if (vs->hash != kVSComun || ps->hash != kPSComun || g_cfg.live[895][0] > 0.5f) return;
    ID3D11InputLayout* il = nullptr;
    { const MallaKey k = LaMalla(c, n, ini, base); std::lock_guard<std::mutex> lk(s_mx); auto it = s_mallas.find(k); if (it == s_mallas.end() || !Recursos()) return; il = it->second; }
    // con prueba de profundidad "igual" otro VS (el que mueve la piel) dejaria agujeros
    { ID3D11DepthStencilState* ds = nullptr; UINT ref = 0; c->OMGetDepthStencilState(&ds, &ref);
      if (ds) { D3D11_DEPTH_STENCIL_DESC dd; ds->GetDesc(&dd); ds->Release(); if (dd.DepthEnable && dd.DepthFunc == D3D11_COMPARISON_EQUAL) { s_igual++; return; } } }
    const ShaderEntry *ev = FindShaderByHash(kVSCabeza), *ep = FindShaderByHash(kPSPiel);
    if (!ev || !ep || !ev->repl || !ep->repl) return;
    ID3D11DeviceContext1* c1 = nullptr; if (FAILED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1)) || !c1) return;
    c1->PSGetConstantBuffers1(4, 1, &s.mat, &s.matIni, &s.matN);
    UINT bytes = 0; if (s.mat) { D3D11_BUFFER_DESC d; s.mat->GetDesc(&d); bytes = d.ByteWidth; }
    if (bytes < s.matIni * 16 + 16) { s_sinMat++; if (s.mat) { s.mat->Release(); s.mat = nullptr; } c1->Release(); return; }
    const D3D11_BOX bx = { s.matIni * 16, 0, 0, s.matIni * 16 + 16, 1, 1 };
    c->CopySubresourceRegion(s_mat, 0, 7 * 16, 0, 0, s.mat, 0, &bx);
    c->IAGetInputLayout(&s.il); c->PSGetShaderResources(3, 5, s.srv); c->PSGetSamplers(4, 1, &s.smp[0]); c->PSGetSamplers(11, 1, &s.smp[1]); c->PSGetSamplers(13, 1, &s.smp[2]);
    ShaderBind b; b.vs = ev; b.ps = ep; b.vsObj = (ID3D11VertexShader*)ev->repl; b.psObj = (ID3D11PixelShader*)ep->repl;
    s.old = BindShadersRaw(c, b);
    ID3D11ShaderResourceView* v[5] = { s_trm, nullptr, nullptr, nullptr, nullptr };
    c->IASetInputLayout(il); c->PSSetShaderResources(3, 5, v); c->PSSetConstantBuffers(4, 1, &s_mat);
    c->PSSetSamplers(4, 1, &s_smp[0]); c->PSSetSamplers(11, 1, &s_smp[0]); c->PSSetSamplers(13, 1, &s_smp[1]);
    c1->Release(); s.on = true; s_n++;
}
void CaraPielEnd(ID3D11DeviceContext* c, CaraPielScope& s) {
    const ShaderBind q = BindShadersRaw(c, s.old);
    for (IUnknown* o : { (IUnknown*)s.old.vsObj, (IUnknown*)s.old.psObj, (IUnknown*)q.vsObj, (IUnknown*)q.psObj }) if (o) o->Release();
    c->IASetInputLayout(s.il); c->PSSetShaderResources(3, 5, s.srv); c->PSSetSamplers(4, 1, &s.smp[0]); c->PSSetSamplers(11, 1, &s.smp[1]); c->PSSetSamplers(13, 1, &s.smp[2]);
    ID3D11DeviceContext1* c1 = nullptr;
    if (s.matN && SUCCEEDED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1)) && c1) { c1->PSSetConstantBuffers1(4, 1, &s.mat, &s.matIni, &s.matN); c1->Release(); }
    else c->PSSetConstantBuffers(4, 1, &s.mat);
    if (s.il) s.il->Release();
    for (auto* v : s.srv) if (v) v->Release();
    for (auto* v : s.smp) if (v) v->Release();
    s.mat->Release();
    s = CaraPielScope();
}
void CaraPielPresent() {   // una linea cada 30 s mientras haya caras convertidas
    static double s_t = 0; static int s_cuadros = 0, s_lineas = 0; s_cuadros++;
    const double t = GetTickCount64() / 1000.0; if (t - s_t < 30.0) return;
    const int n = s_n.exchange(0), sm = s_sinMat.exchange(0), ig = s_igual.exchange(0), q = s_cuadros; s_t = t; s_cuadros = 0;
    size_t m; { std::lock_guard<std::mutex> lk(s_mx); m = s_mallas.size(); }
    if ((n || sm || ig) && s_lineas < 60) { s_lineas++; Log("caras convertidas con el shader de piel: %.2f dibujos por cuadro (%d en %d cuadros), %d mallas de cabeza conocidas; sin tocar: %d sin material, %d con profundidad igual",
        q ? (float)n / q : 0.f, n, q, (int)m, sm, ig); }
}

}  // namespace fx
