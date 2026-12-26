// Grabador de dibujos (25/12 tc7k1c). Agustin: "tus pruebas en que entorno se hacen podemos mejorar ese entorno para que funcione igual que
// el fox engine real"; "dale eso que me propusiste me gusta tienen que servir para el resto de hilos".
//
// Guarda TODO lo que un dibujo del juego necesita para volver a hacerse fuera del juego: los shaders, sus constantes, cada textura que lee,
// la malla, los estados, y la imagen de destino antes y despues. Con eso tools/pruebas/cuadro/redibujar.cpp repite el dibujo con otro pixel
// shader (el que se esta probando) sobre los datos reales del Fox Engine, en la PC de Agustin con el juego cerrado o en la nube sin placa.
//
// Uso (sirve con contexto diferido: todo se copia en la placa en el orden del dibujo y recien se lee en Present):
//   cuadro::Pend* p = cuadro::Pre(dev, ctx, args, lookup);   // justo antes del dibujo
//   <el dibujo>
//   cuadro::Post(ctx, p);                                    // justo despues: copia el destino ya dibujado
//   cuadro::Flush(immediateCtx, p, L"archivo.pesdraw");      // en Present, con el contexto inmediato: lee y escribe; borra p
//
// Archivo: "PESCUAD1" y despues trozos { u32 tag, u32 a, u32 b, u64 bytes, datos }. Tags en kTag*. Un archivo = un dibujo.
// Solo cabecera, sin dependencias fuera de d3d11.h: lo usan la DLL (MSVC) y la prueba de ida y vuelta (mingw + Wine).
#pragma once
#include <d3d11.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <map>
#include <string>
#include <vector>

namespace cuadro {

enum : uint32_t {
    kTagInfo = 0x4F464E49,   // 'INFO' texto clave=valor por linea
    kTagShader = 0x52444853, // 'SHDR' a = etapa (0 vs, 1 hs, 2 ds, 3 gs, 4 ps), b = 1 si la DLL lo reemplaza; datos = { u64 hash, bytecode original }
    kTagCB = 0x20204243,     // 'CB  ' a = etapa, b = slot
    kTagSampler = 0x504D4153,// 'SAMP' a = etapa, b = slot; datos = D3D11_SAMPLER_DESC
    kTagSRV = 0x20565253,    // 'SRV ' a = etapa, b = slot; datos = ResHdr + subrecursos
    kTagRT = 0x20205452,     // 'RT  ' a = indice, b = 0 antes / 1 despues
    kTagDS = 0x20205344,     // 'DS  ' a = 0, b = 0 antes / 1 despues
    kTagLayout = 0x54554F4C, // 'LOUT' datos = u32 n, n x { char sem[32]; u32 idx, fmt, slot, off, cls, step }
    kTagVB = 0x20204256,     // 'VB  ' a = slot, b = stride; datos = { u32 offset, bytes del buffer entero }
    kTagIB = 0x20204249,     // 'IB  ' a = formato DXGI, b = offset
    kTagRaster = 0x54534152, // 'RAST' D3D11_RASTERIZER_DESC
    kTagBlend = 0x444E4C42,  // 'BLND' D3D11_BLEND_DESC + float[4] factor + u32 mascara
    kTagDepth = 0x48545044,  // 'DPTH' D3D11_DEPTH_STENCIL_DESC + u32 ref
    kTagView = 0x57454956,   // 'VIEW' u32 n, n x D3D11_VIEWPORT, u32 m, m x D3D11_RECT
};

struct DrawArgs { int kind = 0; UINT count = 0, start = 0, inst = 0, startInst = 0; INT base = 0; };   // kind: 0 Draw, 1 DrawIndexed, 2 DrawInstanced, 3 DrawIndexedInstanced
struct ShaderCode { const void* data = nullptr; size_t size = 0; uint64_t hash = 0; bool replaced = false; };
struct LayoutElem { char sem[32]; uint32_t idx, fmt, slot, off, cls, step; };
struct Lookup {   // lo que el contexto no sabe devolver: el bytecode de un shader y los elementos de un input layout
    std::function<bool(ID3D11DeviceChild*, int stage, ShaderCode&)> shader;
    std::function<bool(ID3D11InputLayout*, std::vector<LayoutElem>&)> layout;
    std::string nota;   // texto libre que va al INFO (jugador, camara, version de la DLL)
};

// cabecera de un recurso guardado: dim 1 buffer, 2 tex1D, 3 tex2D, 4 tex3D. Despues, por subrecurso: { u32 rowPitch, u32 depthPitch, u64 bytes, datos }
struct ResHdr {
    uint32_t dim, viewFormat, viewDim, mostMip, mipLevels, firstSlice, arraySize;   // de la vista (viewDim = D3D11_SRV_DIMENSION o 0)
    uint32_t width, height, depth, mips, array, format, samples, misc, byteWidth, stride, nSub;   // del recurso
};

inline bool IsBC(UINT f) { return (f >= 70 && f <= 84) || (f >= 94 && f <= 99); }
// bytes por pixel aproximados (para el tope de memoria): comprimidas 1, 8 bits 1, 16 bits 2, 32 bits 4, 64 bits 8, 128 bits 16
inline size_t BytesPx(UINT f) { if (IsBC(f)) return 1; if (f >= 1 && f <= 4) return 16; if (f >= 9 && f <= 14) return 8; if ((f >= 48 && f <= 52) || (f >= 53 && f <= 59)) return 2; if (f >= 60 && f <= 65) return 1; if (f >= 5 && f <= 8) return 12; return 4; }

struct Copia { ID3D11Resource* src = nullptr; ID3D11Resource* stg = nullptr; ResHdr h{}; };   // src solo como clave (no se usa despues del dibujo)
struct Trozo { uint32_t tag, a, b; std::vector<uint8_t> data; int copia = -1; ResHdr h{}; };
struct Pend { ID3D11Device* dev = nullptr; std::vector<Copia> copias; std::vector<Trozo> trozos; std::vector<ID3D11Resource*> rt; ID3D11Resource* ds = nullptr; std::vector<ResHdr> rtH; ResHdr dsH{}; size_t bytesGPU = 0; size_t tope = (size_t)1536 << 20; int fuera = 0; };   // tope: memoria maxima de las copias de UN dibujo (lo que no entra queda afuera y se cuenta en "fuera")

namespace det {
template <class T> inline void Put(std::vector<uint8_t>& v, const T& x) { const uint8_t* p = (const uint8_t*)&x; v.insert(v.end(), p, p + sizeof(T)); }
inline void PutN(std::vector<uint8_t>& v, const void* p, size_t n) { v.insert(v.end(), (const uint8_t*)p, (const uint8_t*)p + n); }

// copia del recurso a uno de lectura (en la placa, en el orden del dibujo). Devuelve el indice en p->copias o -1
inline int Copiar(Pend* p, ID3D11DeviceContext* c, ID3D11Resource* r, bool fresca = false) {
    if (!r) return -1;
    if (!fresca) for (size_t i = 0; i < p->copias.size(); i++) if (p->copias[i].src == r) return (int)i;
    Copia k; k.src = r; D3D11_RESOURCE_DIMENSION dim; r->GetType(&dim); k.h.dim = (uint32_t)dim; HRESULT hr = E_FAIL;
    if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) {
        D3D11_TEXTURE2D_DESC d; ((ID3D11Texture2D*)r)->GetDesc(&d);
        k.h.width = d.Width; k.h.height = d.Height; k.h.depth = 1; k.h.mips = d.MipLevels; k.h.array = d.ArraySize; k.h.format = d.Format; k.h.samples = d.SampleDesc.Count; k.h.misc = d.MiscFlags; k.h.nSub = d.MipLevels * d.ArraySize;
        if (d.SampleDesc.Count > 1) return -1;   // con multimuestreo no se puede leer: queda afuera (el PES no lo usa)
        d.Usage = D3D11_USAGE_STAGING; d.BindFlags = 0; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ; d.MiscFlags = 0;
        const size_t est = (size_t)d.Width * d.Height * d.ArraySize * BytesPx(d.Format) * (d.MipLevels > 1 ? 4 : 3) / 3;
        if (p->bytesGPU + est > p->tope) { p->fuera++; return -1; }
        ID3D11Texture2D* t = nullptr; hr = p->dev->CreateTexture2D(&d, nullptr, &t); k.stg = t; p->bytesGPU += est;
    } else if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE3D) {
        D3D11_TEXTURE3D_DESC d; ((ID3D11Texture3D*)r)->GetDesc(&d);
        k.h.width = d.Width; k.h.height = d.Height; k.h.depth = d.Depth; k.h.mips = d.MipLevels; k.h.array = 1; k.h.format = d.Format; k.h.samples = 1; k.h.misc = d.MiscFlags; k.h.nSub = d.MipLevels;
        d.Usage = D3D11_USAGE_STAGING; d.BindFlags = 0; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ; d.MiscFlags = 0;
        ID3D11Texture3D* t = nullptr; hr = p->dev->CreateTexture3D(&d, nullptr, &t); k.stg = t;
    } else if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE1D) {
        D3D11_TEXTURE1D_DESC d; ((ID3D11Texture1D*)r)->GetDesc(&d);
        k.h.width = d.Width; k.h.height = 1; k.h.depth = 1; k.h.mips = d.MipLevels; k.h.array = d.ArraySize; k.h.format = d.Format; k.h.samples = 1; k.h.misc = d.MiscFlags; k.h.nSub = d.MipLevels * d.ArraySize;
        d.Usage = D3D11_USAGE_STAGING; d.BindFlags = 0; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ; d.MiscFlags = 0;
        ID3D11Texture1D* t = nullptr; hr = p->dev->CreateTexture1D(&d, nullptr, &t); k.stg = t;
    } else if (dim == D3D11_RESOURCE_DIMENSION_BUFFER) {
        D3D11_BUFFER_DESC d; ((ID3D11Buffer*)r)->GetDesc(&d);
        k.h.byteWidth = d.ByteWidth; k.h.stride = d.StructureByteStride; k.h.misc = d.MiscFlags; k.h.nSub = 1;
        d.Usage = D3D11_USAGE_STAGING; d.BindFlags = 0; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ; d.MiscFlags = 0; d.StructureByteStride = 0;
        ID3D11Buffer* b = nullptr; hr = p->dev->CreateBuffer(&d, nullptr, &b); k.stg = b;
    }
    if (FAILED(hr) || !k.stg) return -1;
    c->CopyResource(k.stg, r);
    p->copias.push_back(k); return (int)p->copias.size() - 1;
}
inline void Recurso(Pend* p, ID3D11DeviceContext* c, uint32_t tag, uint32_t a, uint32_t b, ID3D11Resource* r, const ResHdr* vista, bool fresca = false) {
    int i = Copiar(p, c, r, fresca); if (i < 0) return;
    Trozo t; t.tag = tag; t.a = a; t.b = b; t.copia = i; t.h = p->copias[i].h;
    if (vista) { t.h.viewFormat = vista->viewFormat; t.h.viewDim = vista->viewDim; t.h.mostMip = vista->mostMip; t.h.mipLevels = vista->mipLevels; t.h.firstSlice = vista->firstSlice; t.h.arraySize = vista->arraySize; }
    p->trozos.push_back(std::move(t));
}
template <class T> inline void Dato(Pend* p, uint32_t tag, uint32_t a, uint32_t b, const T& x) { Trozo t; t.tag = tag; t.a = a; t.b = b; Put(t.data, x); p->trozos.push_back(std::move(t)); }
inline ResHdr VistaSRV(ID3D11ShaderResourceView* v) {
    ResHdr h{}; D3D11_SHADER_RESOURCE_VIEW_DESC d; v->GetDesc(&d); h.viewFormat = d.Format; h.viewDim = d.ViewDimension;
    switch (d.ViewDimension) {
    case D3D11_SRV_DIMENSION_TEXTURE2D: h.mostMip = d.Texture2D.MostDetailedMip; h.mipLevels = d.Texture2D.MipLevels; break;
    case D3D11_SRV_DIMENSION_TEXTURE2DARRAY: h.mostMip = d.Texture2DArray.MostDetailedMip; h.mipLevels = d.Texture2DArray.MipLevels; h.firstSlice = d.Texture2DArray.FirstArraySlice; h.arraySize = d.Texture2DArray.ArraySize; break;
    case D3D11_SRV_DIMENSION_TEXTURECUBE: h.mostMip = d.TextureCube.MostDetailedMip; h.mipLevels = d.TextureCube.MipLevels; break;
    case D3D11_SRV_DIMENSION_TEXTURE3D: h.mostMip = d.Texture3D.MostDetailedMip; h.mipLevels = d.Texture3D.MipLevels; break;
    case D3D11_SRV_DIMENSION_TEXTURE1D: h.mostMip = d.Texture1D.MostDetailedMip; h.mipLevels = d.Texture1D.MipLevels; break;
    case D3D11_SRV_DIMENSION_BUFFER: h.mostMip = d.Buffer.FirstElement; h.mipLevels = d.Buffer.NumElements; break;
    default: break;
    }
    return h;
}
}   // namespace det

// Antes del dibujo. maxSRV: hasta que slot de textura mirar por etapa (el mod usa hasta t127)
inline Pend* Pre(ID3D11Device* dev, ID3D11DeviceContext* c, const DrawArgs& da, const Lookup& lk, UINT maxSRV = 128) {
    using namespace det;
    Pend* p = new Pend; p->dev = dev;
    ID3D11VertexShader* vs = nullptr; ID3D11HullShader* hs = nullptr; ID3D11DomainShader* dsh = nullptr; ID3D11GeometryShader* gs = nullptr; ID3D11PixelShader* ps = nullptr;
    c->VSGetShader(&vs, nullptr, nullptr); c->HSGetShader(&hs, nullptr, nullptr); c->DSGetShader(&dsh, nullptr, nullptr); c->GSGetShader(&gs, nullptr, nullptr); c->PSGetShader(&ps, nullptr, nullptr);
    ID3D11DeviceChild* sh[5] = { vs, hs, dsh, gs, ps }; uint64_t hashes[5] = {};
    for (int s = 0; s < 5; s++) {
        if (!sh[s]) continue;
        ShaderCode sc; Trozo t; t.tag = kTagShader; t.a = s;
        if (lk.shader && lk.shader(sh[s], s, sc)) { t.b = sc.replaced ? 1 : 0; hashes[s] = sc.hash; Put(t.data, sc.hash); if (sc.data) PutN(t.data, sc.data, sc.size); }
        else { uint64_t z = 0; Put(t.data, z); }
        p->trozos.push_back(std::move(t));
        ID3D11Buffer* cb[14] = {}; ID3D11SamplerState* sm[16] = {}; std::vector<ID3D11ShaderResourceView*> sr(maxSRV, nullptr);
        switch (s) {
        case 0: c->VSGetConstantBuffers(0, 14, cb); c->VSGetSamplers(0, 16, sm); c->VSGetShaderResources(0, maxSRV, sr.data()); break;
        case 1: c->HSGetConstantBuffers(0, 14, cb); c->HSGetSamplers(0, 16, sm); c->HSGetShaderResources(0, maxSRV, sr.data()); break;
        case 2: c->DSGetConstantBuffers(0, 14, cb); c->DSGetSamplers(0, 16, sm); c->DSGetShaderResources(0, maxSRV, sr.data()); break;
        case 3: c->GSGetConstantBuffers(0, 14, cb); c->GSGetSamplers(0, 16, sm); c->GSGetShaderResources(0, maxSRV, sr.data()); break;
        default: c->PSGetConstantBuffers(0, 14, cb); c->PSGetSamplers(0, 16, sm); c->PSGetShaderResources(0, maxSRV, sr.data()); break;
        }
        for (UINT i = 0; i < 14; i++) if (cb[i]) { Recurso(p, c, kTagCB, s, i, cb[i], nullptr); cb[i]->Release(); }
        for (UINT i = 0; i < 16; i++) if (sm[i]) { D3D11_SAMPLER_DESC d; sm[i]->GetDesc(&d); Dato(p, kTagSampler, s, i, d); sm[i]->Release(); }
        for (UINT i = 0; i < maxSRV; i++) if (sr[i]) { ID3D11Resource* r = nullptr; sr[i]->GetResource(&r); ResHdr v = VistaSRV(sr[i]); if (r) { Recurso(p, c, kTagSRV, s, i, r, &v); r->Release(); } sr[i]->Release(); }
        sh[s]->Release();
    }
    // malla
    ID3D11InputLayout* il = nullptr; c->IAGetInputLayout(&il); D3D11_PRIMITIVE_TOPOLOGY topo; c->IAGetPrimitiveTopology(&topo);
    if (il) { std::vector<LayoutElem> el; if (lk.layout && lk.layout(il, el)) { Trozo t; t.tag = kTagLayout; uint32_t n = (uint32_t)el.size(); Put(t.data, n); for (auto& e : el) Put(t.data, e); p->trozos.push_back(std::move(t)); } il->Release(); }
    ID3D11Buffer* vb[8] = {}; UINT st[8] = {}, of[8] = {}; c->IAGetVertexBuffers(0, 8, vb, st, of);
    for (UINT i = 0; i < 8; i++) if (vb[i]) { size_t k = p->trozos.size(); Recurso(p, c, kTagVB, i, st[i], vb[i], nullptr); if (p->trozos.size() > k) p->trozos.back().h.mostMip = of[i]; vb[i]->Release(); }
    ID3D11Buffer* ib = nullptr; DXGI_FORMAT ibf = DXGI_FORMAT_UNKNOWN; UINT ibo = 0; c->IAGetIndexBuffer(&ib, &ibf, &ibo);
    if (ib) { if (da.kind == 1 || da.kind == 3) Recurso(p, c, kTagIB, (uint32_t)ibf, ibo, ib, nullptr); ib->Release(); }
    // estados
    ID3D11RasterizerState* rs = nullptr; c->RSGetState(&rs); if (rs) { D3D11_RASTERIZER_DESC d; rs->GetDesc(&d); Dato(p, kTagRaster, 0, 0, d); rs->Release(); }
    ID3D11BlendState* bs = nullptr; FLOAT bf[4]; UINT bm = 0; c->OMGetBlendState(&bs, bf, &bm);
    { Trozo t; t.tag = kTagBlend; t.a = bs ? 1 : 0; D3D11_BLEND_DESC d{}; if (bs) { bs->GetDesc(&d); bs->Release(); } Put(t.data, d); PutN(t.data, bf, sizeof bf); Put(t.data, bm); p->trozos.push_back(std::move(t)); }
    ID3D11DepthStencilState* dss = nullptr; UINT sref = 0; c->OMGetDepthStencilState(&dss, &sref);
    { Trozo t; t.tag = kTagDepth; t.a = dss ? 1 : 0; D3D11_DEPTH_STENCIL_DESC d{}; if (dss) { dss->GetDesc(&d); dss->Release(); } Put(t.data, d); Put(t.data, sref); p->trozos.push_back(std::move(t)); }
    { Trozo t; t.tag = kTagView; UINT nv = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; D3D11_VIEWPORT vp[16]; c->RSGetViewports(&nv, vp); uint32_t n = nv; Put(t.data, n); PutN(t.data, vp, sizeof(D3D11_VIEWPORT) * nv);
      UINT nr = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; D3D11_RECT rc[16]; c->RSGetScissorRects(&nr, rc); uint32_t m = nr; Put(t.data, m); PutN(t.data, rc, sizeof(D3D11_RECT) * nr); p->trozos.push_back(std::move(t)); }
    // destino, antes
    ID3D11RenderTargetView* rtv[8] = {}; ID3D11DepthStencilView* dsv = nullptr; c->OMGetRenderTargets(8, rtv, &dsv);
    p->rt.assign(8, nullptr); p->rtH.assign(8, ResHdr{});
    for (UINT i = 0; i < 8; i++) if (rtv[i]) {
        ID3D11Resource* r = nullptr; rtv[i]->GetResource(&r); D3D11_RENDER_TARGET_VIEW_DESC d; rtv[i]->GetDesc(&d); ResHdr v{}; v.viewFormat = d.Format; v.viewDim = d.ViewDimension;
        if (d.ViewDimension == D3D11_RTV_DIMENSION_TEXTURE2D) v.mostMip = d.Texture2D.MipSlice; else if (d.ViewDimension == D3D11_RTV_DIMENSION_TEXTURE2DARRAY) { v.mostMip = d.Texture2DArray.MipSlice; v.firstSlice = d.Texture2DArray.FirstArraySlice; v.arraySize = d.Texture2DArray.ArraySize; }
        if (r) { Recurso(p, c, kTagRT, i, 0, r, &v, true); p->rt[i] = r; p->rtH[i] = v; }   // r queda tomado hasta Post
        rtv[i]->Release();
    }
    if (dsv) { ID3D11Resource* r = nullptr; dsv->GetResource(&r); D3D11_DEPTH_STENCIL_VIEW_DESC d; dsv->GetDesc(&d); ResHdr v{}; v.viewFormat = d.Format; v.viewDim = d.ViewDimension; v.mipLevels = d.Flags;
        if (d.ViewDimension == D3D11_DSV_DIMENSION_TEXTURE2D) v.mostMip = d.Texture2D.MipSlice; else if (d.ViewDimension == D3D11_DSV_DIMENSION_TEXTURE2DARRAY) { v.mostMip = d.Texture2DArray.MipSlice; v.firstSlice = d.Texture2DArray.FirstArraySlice; v.arraySize = d.Texture2DArray.ArraySize; }
        if (r) { Recurso(p, c, kTagDS, 0, 0, r, &v, true); p->ds = r; p->dsH = v; }
        dsv->Release(); }
    // texto
    { Trozo t; t.tag = kTagInfo; char b[768];
      int n = snprintf(b, sizeof b, "formato=1\nkind=%d\ncount=%u\nstart=%u\nbase=%d\ninst=%u\nstartInst=%u\ntopologia=%u\nvs=%016llx\nhs=%016llx\nds=%016llx\ngs=%016llx\nps=%016llx\nfuera_por_memoria=%d\nmemoria_mb=%u\n%s\n",
                       da.kind, da.count, da.start, da.base, da.inst, da.startInst, (unsigned)topo, (unsigned long long)hashes[0], (unsigned long long)hashes[1], (unsigned long long)hashes[2], (unsigned long long)hashes[3], (unsigned long long)hashes[4], p->fuera, (unsigned)(p->bytesGPU >> 20), lk.nota.c_str());
      PutN(t.data, b, (size_t)(n < (int)sizeof b ? n : (int)sizeof b - 1)); p->trozos.insert(p->trozos.begin(), std::move(t)); }
    return p;
}

// Despues del dibujo: el destino ya dibujado (la "verdad" contra la que se compara el redibujo)
inline void Post(ID3D11DeviceContext* c, Pend* p) {
    if (!p) return;
    for (uint32_t i = 0; i < p->rt.size(); i++) if (p->rt[i]) { det::Recurso(p, c, kTagRT, i, 1, p->rt[i], &p->rtH[i], true); p->rt[i]->Release(); p->rt[i] = nullptr; }
    if (p->ds) { det::Recurso(p, c, kTagDS, 0, 1, p->ds, &p->dsH, true); p->ds->Release(); p->ds = nullptr; }
}

inline void Soltar(Pend* p) { if (!p) return; for (auto& k : p->copias) if (k.stg) k.stg->Release(); for (auto r : p->rt) if (r) r->Release(); if (p->ds) p->ds->Release(); delete p; }

// En Present, con el contexto INMEDIATO: lee las copias y escribe el archivo. Devuelve los bytes escritos (0 = fallo). Borra p.
inline uint64_t Flush(ID3D11DeviceContext* imm, Pend* p, const wchar_t* path) {
    if (!p) return 0;
    FILE* f = _wfopen(path, L"wb"); if (!f) { Soltar(p); return 0; }
    uint64_t total = fwrite("PESCUAD1", 1, 8, f);
    for (auto& t : p->trozos) {
        std::vector<uint8_t> cuerpo;
        if (t.copia < 0) cuerpo.swap(t.data);
        else {
            Copia& k = p->copias[t.copia]; det::Put(cuerpo, t.h);
            for (uint32_t s = 0; s < t.h.nSub; s++) {
                D3D11_MAPPED_SUBRESOURCE m{}; if (FAILED(imm->Map(k.stg, s, D3D11_MAP_READ, 0, &m))) { uint32_t z = 0; uint64_t z8 = 0; det::Put(cuerpo, z); det::Put(cuerpo, z); det::Put(cuerpo, z8); continue; }
                uint64_t bytes;
                if (t.h.dim == D3D11_RESOURCE_DIMENSION_BUFFER) bytes = t.h.byteWidth;
                else {
                    uint32_t mip = t.h.mips ? s % t.h.mips : 0; uint32_t hh = t.h.height >> mip; if (!hh) hh = 1; uint32_t dd = t.h.dim == D3D11_RESOURCE_DIMENSION_TEXTURE3D ? (t.h.depth >> mip) : 1; if (!dd) dd = 1;
                    uint32_t filas = IsBC(t.h.format) ? (hh + 3) / 4 : hh;
                    if (t.h.dim == D3D11_RESOURCE_DIMENSION_TEXTURE3D) bytes = (uint64_t)m.DepthPitch * dd;
                    else if (t.h.dim == D3D11_RESOURCE_DIMENSION_TEXTURE1D) { uint32_t ww = t.h.width >> mip; if (!ww) ww = 1; bytes = m.RowPitch ? m.RowPitch : (uint64_t)ww * 16; }
                    else bytes = (uint64_t)m.RowPitch * filas;
                }
                uint32_t rp = m.RowPitch, dp = m.DepthPitch; det::Put(cuerpo, rp); det::Put(cuerpo, dp); det::Put(cuerpo, bytes); det::PutN(cuerpo, m.pData, (size_t)bytes);
                imm->Unmap(k.stg, s);
            }
        }
        uint64_t n = cuerpo.size(); fwrite(&t.tag, 4, 1, f); fwrite(&t.a, 4, 1, f); fwrite(&t.b, 4, 1, f); fwrite(&n, 8, 1, f); if (n) fwrite(cuerpo.data(), 1, (size_t)n, f); total += 20 + n;
    }
    fclose(f); Soltar(p); return total;
}

}   // namespace cuadro
