// PES21 FX (03/12 55gg2s) PESTANAS 3D. Agustin: "mejorar la textura default de pestanas y reemplazarlo por un modelo 3D real ... el
// juego usa un modelo con hair cards para las pestanas, pero no en todas las caras son iguales" + "esas pestanas con sombras reales"
// + "niveles de alpha translucidos, materiales correctos, sombras reales, detalles y calidad sin requerir mucha pc ni romper los
// modelos faciales" + "las cejas con hebras funcionan mal en muchos sentidos" (no usar ese codigo).
// Sistema aparte de las hebras (fila 368, facegen.cpp): NO hay GS en el dibujo, NO se tocan los fmdl de las caras.
//  1) La tira de pestanas de cada cara (malla fox_eyelash_mat, ~216 v; VS 66917213 propio, PS f0d74b9c del juego = material,
//     G-buffer y alfa tramado del juego) se dibuja como siempre, y el VS la CURVA (raiz quieta en el parpado, punta hacia afuera).
//  2) Despues del dibujo se repite la misma malla con DrawIndexedInstanced: cada instancia es una CAPA mas (el VS la corre un poco
//     a lo largo del parpado, la acorta / alarga y la curva distinto): mas densidad y volumen real con la textura de ESA cara.
//  3) Sombra real: la tira (con sus capas y su curva) entra al atlas de sombra de la cabeza (pes_lashat_gs / _ps, como las cejas):
//     la pasada del sol oscurece el parpado y el ojo desde donde viene el sol de verdad.
// El VS sabe que dibujo es por su b13 (PESLash: x = 0x4C415348 'LASH', y = primera capa); cualquier otro dibujo con ese VS (el
// estadio usa el mismo VS 66917213) no tiene esa marca y queda exacto como antes.
// Fila 562: x capas extra (0..3), y curva (1 = normal), z cuanto tapan en el atlas (0 = sin sombra), w on. Fila vacia = apagado.
// (06/12, Agustin: "se ve mal, muchos pelos muy comprimido baja resolucion, pelo muy largo" + "podrias darle volumen 3d?" -> vista
// previa con hebras "perfecto") w562 = 2: HEBRAS 3D (pes_lashhair_gs.hlsl): el dibujo de la tira se repite con ese GS y el PS de las
// hebras de ceja (facegen.cpp, BrowStrandsBegin) y la tira plana del juego se dibuja con un PS que descarta (no se ve). En ese modo
// x562 = cantidad (0 = la de la vista previa, +25 % por punto), y = curva, z > 0 = sombra de contacto sobre el ojo / parpado.
#include "core.h"
#include <algorithm>
#include <cmath>

namespace fx {

static ID3D11Buffer* s_cb[2] = {};                 // capa base 0 (el dibujo del juego) / 1 (las capas extra)
static ID3D11GeometryShader* s_atGS = nullptr;
static ID3D11PixelShader* s_atPS = nullptr;
static ID3D11SamplerState* s_smp = nullptr;
static ID3D11GeometryShader* s_hairGS = nullptr;     // (06/12) w562 = 2: hebras 3D
static ID3D11GeometryShader* s_hairShGS = nullptr;   // su sombra de contacto
static ID3D11PixelShader* s_hidePS = nullptr;        // la tira plana del juego no se ve
static ID3D11GeometryShader* s_passGS = nullptr;     // (08/12 esonaq) la tira del juego pasa salvo donde van las hebras
static bool s_tried = false;
static std::atomic<int> s_draws{0}, s_atDraws{0};

static constexpr uint64_t kVSLash3D = 0x66917213728b4dc9ULL, kPSLash3D = 0xf0d74b9c069f3ee3ULL;

static void Ensure() {
    if (s_tried || !g_dev.dev) return;
    s_tried = true;
    for (int i = 0; i < 2; i++) {
        uint32_t d[4] = { 0x4C415348u, (uint32_t)i, 0, 0 };
        D3D11_BUFFER_DESC bd{}; bd.ByteWidth = 16; bd.Usage = D3D11_USAGE_IMMUTABLE; bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
        D3D11_SUBRESOURCE_DATA sd{}; sd.pSysMem = d;
        if (FAILED(g_dev.dev->CreateBuffer(&bd, &sd, &s_cb[i]))) s_cb[i] = nullptr;
    }
    if (ID3DBlob* b = CompileNamedShader(L"pes_lashat_gs.hlsl", "gs_5_0")) { g_dev.dev->CreateGeometryShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_atGS); b->Release(); }
    if (ID3DBlob* b = CompileNamedShader(L"pes_lashat_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_atPS); b->Release(); }
    { D3D11_SAMPLER_DESC sd{}; sd.Filter = D3D11_FILTER_MIN_MAG_MIP_LINEAR; sd.AddressU = sd.AddressV = sd.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP; sd.MaxLOD = D3D11_FLOAT32_MAX;
      if (FAILED(g_dev.dev->CreateSamplerState(&sd, &s_smp))) s_smp = nullptr; }
    if (ID3DBlob* b = CompileNamedShader(L"pes_lashhair_gs.hlsl", "gs_5_0")) { g_dev.dev->CreateGeometryShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_hairGS); b->Release(); }
    if (ID3DBlob* b = CompileNamedShader(L"pes_lashhairsh_gs.hlsl", "gs_5_0")) { g_dev.dev->CreateGeometryShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_hairShGS); b->Release(); }
    if (ID3DBlob* b = CompileNamedShader(L"pes_lashhide_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_hidePS); b->Release(); }
    if (ID3DBlob* b = CompileNamedShader(L"pes_lashpass_gs.hlsl", "gs_5_0")) { g_dev.dev->CreateGeometryShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_passGS); b->Release(); }
    Log("pestanas 3D (562): marcas %s %s, atlas GS %s PS %s, sampler %s; hebras 3D (w562 = 2): GS %s, sombra %s, tira oculta %s, tira de lejos (GS) %s", s_cb[0] ? "si" : "NO", s_cb[1] ? "si" : "NO", s_atGS ? "si" : "NO", s_atPS ? "si" : "NO", s_smp ? "si" : "NO",
        s_hairGS ? "si" : "NO", s_hairShGS ? "si" : "NO", s_hidePS ? "si" : "NO", s_passGS ? "si" : "NO");
}
void Lash3DReload() {
    for (auto*& b : s_cb) if (b) { b->Release(); b = nullptr; }
    if (s_atGS) { s_atGS->Release(); s_atGS = nullptr; }
    if (s_atPS) { s_atPS->Release(); s_atPS = nullptr; }
    if (s_smp) { s_smp->Release(); s_smp = nullptr; }
    if (s_hairGS) { s_hairGS->Release(); s_hairGS = nullptr; }
    if (s_hairShGS) { s_hairShGS->Release(); s_hairShGS = nullptr; }
    if (s_hidePS) { s_hidePS->Release(); s_hidePS = nullptr; }
    if (s_passGS) { s_passGS->Release(); s_passGS = nullptr; }
    s_tried = false;
    Lash3DProfileClear();   // (13/12) los perfiles se vuelven a leer
}
bool Lash3DOn() { return g_cfg.live[562][3] > 0.5f && g_cfg.live[562][3] < 1.5f; }   // tira 3D (curva + capas); w562 = 2 = hebras
bool Lash3DHair() { return g_cfg.live[562][3] >= 1.5f; }
bool Lash3DHairReady() { if (!Lash3DHair()) return false; Ensure(); return s_hairGS && s_hidePS && s_smp; }
ID3D11GeometryShader* Lash3DHairGS() { return s_hairGS; }
ID3D11GeometryShader* Lash3DHairShGS() { return g_cfg.live[562][2] > 0.001f ? s_hairShGS : nullptr; }
ID3D11PixelShader* Lash3DHidePS() { return s_hidePS; }
// (08/12 esonaq, Agustin: "por ahora las pestanas no se ven" / "las pestanas con hebras") la tira del juego ya no se oculta entera:
// en su dibujo va pes_lashpass_gs, que la deja pasar tal cual salvo donde el GS de las hebras dibuja (ojo de 30 px o mas). El GS y
// lo que lee (b2 = el del VS, t120 = parametros) se devuelven despues del dibujo (Lash3DPassEnd, mismo hilo).
struct PassSaved { bool on = false; ID3D11GeometryShader* gs = nullptr; ID3D11Buffer* b2 = nullptr; ID3D11ShaderResourceView* t120 = nullptr; };
static thread_local PassSaved t_pass;
bool Lash3DPassBegin(ID3D11DeviceContext* c) {
    if (t_pass.on || !s_passGS || !g_dev.paramSRV) return false;
    PassSaved& p = t_pass;
    c->GSGetShader(&p.gs, nullptr, nullptr); c->GSGetConstantBuffers(2, 1, &p.b2); c->GSGetShaderResources(120, 1, &p.t120);
    ID3D11Buffer* vb2 = nullptr; c->VSGetConstantBuffers(2, 1, &vb2); c->GSSetConstantBuffers(2, 1, &vb2); if (vb2) vb2->Release();
    ID3D11ShaderResourceView* prm = g_dev.paramSRV; c->GSSetShaderResources(120, 1, &prm);
    c->GSSetShader(s_passGS, nullptr, 0);
    p.on = true;
    static std::atomic<int> n{0}; if (n.fetch_add(1) == 0) Log("pestanas 3D: primer dibujo de la tira con el GS de lejos (tira del juego hasta 30 px de ojo, hebras desde ahi)");
    return true;
}
void Lash3DPassEnd(ID3D11DeviceContext* c) {
    PassSaved& p = t_pass; if (!p.on) return;
    c->GSSetShader(p.gs, nullptr, 0); c->GSSetConstantBuffers(2, 1, &p.b2); c->GSSetShaderResources(120, 1, &p.t120);
    if (p.gs) p.gs->Release(); if (p.b2) p.b2->Release(); if (p.t120) p.t120->Release();
    p = PassSaved();
}
void Lash3DHairNote() { static std::atomic<int> n{0}; if (n.fetch_add(1) == 0) Log("pestanas 3D: primer dibujo con hebras 3D (tira plana oculta)"); }
bool Lash3DIsLash(uint64_t vsHash, uint64_t psHash) { return vsHash == kVSLash3D && psHash == kPSLash3D; }
// antes del dibujo de la tira: la marca con la capa 0 en b13 del VS (la DLL guarda y devuelve el b13 anterior)
bool Lash3DBefore(ID3D11DeviceContext* c) {
    if (!Lash3DOn()) return false;
    Ensure();
    if (!s_cb[0]) return false;
    c->VSSetConstantBuffers(13, 1, &s_cb[0]);
    return true;
}
int Lash3DExtraLayers() { int n = (int)(g_cfg.live[562][0] + 0.5f); return n < 0 ? 0 : (n > 3 ? 3 : n); }
// capas extra: b13 = capa 1 (el VS suma SV_InstanceID)
bool Lash3DLayersBegin(ID3D11DeviceContext* c) {
    if (!s_cb[1] || Lash3DExtraLayers() <= 0) return false;
    c->VSSetConstantBuffers(13, 1, &s_cb[1]);
    if (s_draws.fetch_add(1) == 0) Log("pestanas 3D: primer dibujo con %d capas extra", Lash3DExtraLayers());
    return true;
}
// atlas: GS / PS / sampler propios; b13 del VS = capa 0 (se dibujan todas las capas con instancias 1 + extra)
bool Lash3DAtlasReady() { return Lash3DOn() && g_cfg.live[562][2] > 0.001f && s_atGS && s_atPS && s_smp && s_cb[0]; }
ID3D11GeometryShader* Lash3DAtlasGS() { return s_atGS; }
ID3D11PixelShader* Lash3DAtlasPS() { return s_atPS; }
ID3D11SamplerState* Lash3DAtlasSampler() { return s_smp; }
ID3D11Buffer* Lash3DCB(int i) { return s_cb[i & 1]; }
void Lash3DAtlasNote(int heads) { if (s_atDraws.fetch_add(1) == 0) Log("pestanas 3D: primera sombra en el atlas (%d cabezas)", heads); }

// ============================================================================================================================
// (13/12 68b8mw) PERFIL DE LAS PESTANAS ORIGINALES. Agustin: "toma mas de inspiracion las pestanas originales del juego" + "mejora
// no solo en shader ... con dll, desde el motor del juego". Cada cara trae su face_eyelash_alp (BC3, mascara en el alfa); el GS
// de las hebras v3 (pes_lashhair_gs) la copia: donde el juego pinta MECHONES, cuanto pinta y cuanto miden. Antes el GS lo buscaba
// leyendo la textura 48 a 600 veces por triangulo en cada cuadro y no veia los mechones; ahora la DLL la lee UNA vez por textura:
//  1) copia el mip 0 a una textura de lectura (CPU) en el contexto inmediato; 2) en un dibujo siguiente (sin esperar a la placa,
//  DO_NOT_WAIT) la lee y decodifica el alfa (BC1/BC2/BC3/BC4/BC5/RGBA8/R8/A8; BC7 y otros: sin perfil, el GS hace lo de antes);
//  3) arma el perfil 256 x 128 RGBA8 en el espacio UV de la textura (sirve para cualquier trazado) = misma cuenta que
//  tools/pestanas/lash_v3.py profile(): R = cobertura pintada (caja +-6 px en u, +-1 en v), G = largo pintado hacia abajo (v / 0.5),
//  B = 0.5 + 16 x (u del pico de mechon mas cercano - u), A = 1 - distancia en v a la fila de raices de la banda. El GS lo lee en t26.
// Tope 64 texturas (las mas viejas se sueltan). Fila 562.w = 2 como siempre; y635 = 1 apaga el perfil (el GS vuelve a leer la textura).
namespace {
constexpr int kPW = 256, kPH = 128;
struct ProfEntry { ID3D11Resource* res = nullptr; ID3D11Texture2D* staging = nullptr; ID3D11ShaderResourceView* srv = nullptr; DXGI_FORMAT fmt = DXGI_FORMAT_UNKNOWN; UINT w = 0, h = 0; int state = 0; uint64_t used = 0; };   // state 0 nuevo, 1 copiado, 2 listo, 3 sin perfil
std::mutex s_profMx;
std::vector<ProfEntry> s_prof;
uint64_t s_profTick = 0;
std::atomic<int> s_profBuilt{0}, s_profFail{0};

void ProfRelease(ProfEntry& e) {
    if (e.staging) e.staging->Release(); if (e.srv) e.srv->Release(); if (e.res) e.res->Release();
    e = ProfEntry();
}
inline int BCBlockBytes(DXGI_FORMAT f) {
    switch (f) {
    case DXGI_FORMAT_BC1_UNORM: case DXGI_FORMAT_BC1_UNORM_SRGB: case DXGI_FORMAT_BC4_UNORM: return 8;
    case DXGI_FORMAT_BC2_UNORM: case DXGI_FORMAT_BC2_UNORM_SRGB: case DXGI_FORMAT_BC3_UNORM: case DXGI_FORMAT_BC3_UNORM_SRGB: case DXGI_FORMAT_BC5_UNORM: return 16;
    default: return 0;
    }
}
// bloque de alfa de BC3 / BC4 (8 bytes) -> 16 valores 0..1
void DecodeAlphaBlock(const uint8_t* b, float out[16]) {
    float a0 = b[0] / 255.0f, a1 = b[1] / 255.0f, pal[8];
    pal[0] = a0; pal[1] = a1;
    if (b[0] > b[1]) for (int i = 1; i < 7; i++) pal[i + 1] = ((7 - i) * a0 + i * a1) / 7.0f;
    else { for (int i = 1; i < 5; i++) pal[i + 1] = ((5 - i) * a0 + i * a1) / 5.0f; pal[6] = 0.0f; pal[7] = 1.0f; }
    uint64_t bits = 0; for (int i = 0; i < 6; i++) bits |= (uint64_t)b[2 + i] << (8 * i);
    for (int i = 0; i < 16; i++) out[i] = pal[(bits >> (3 * i)) & 7];
}
// bloque de color de BC1 (8 bytes) -> rojo y alfa (1 bit) de los 16 pixeles
void DecodeBC1Block(const uint8_t* b, float red[16], float alpha[16]) {
    uint16_t c0 = (uint16_t)(b[0] | (b[1] << 8)), c1 = (uint16_t)(b[2] | (b[3] << 8));
    float r0 = ((c0 >> 11) & 31) / 31.0f, r1 = ((c1 >> 11) & 31) / 31.0f, pr[4], pa[4] = { 1, 1, 1, 1 };
    pr[0] = r0; pr[1] = r1;
    if (c0 > c1) { pr[2] = (2 * r0 + r1) / 3.0f; pr[3] = (r0 + 2 * r1) / 3.0f; }
    else { pr[2] = 0.5f * (r0 + r1); pr[3] = 0.0f; pa[3] = 0.0f; }
    uint32_t idx = (uint32_t)(b[4] | (b[5] << 8) | (b[6] << 16) | ((uint32_t)b[7] << 24));
    for (int i = 0; i < 16; i++) { int k = (idx >> (2 * i)) & 3; red[i] = pr[k]; alpha[i] = pa[k]; }
}
// mip 0 mapeado -> mascara 0..1 (w x h). false = formato que no se lee
bool DecodeMask(const D3D11_MAPPED_SUBRESOURCE& m, DXGI_FORMAT f, UINT w, UINT h, std::vector<float>& A) {
    A.assign((size_t)w * h, 0.0f);
    std::vector<float> R((size_t)w * h, 0.0f);
    const uint8_t* base = (const uint8_t*)m.pData;
    const int bb = BCBlockBytes(f);
    if (bb) {
        const UINT bw = (w + 3) / 4, bh = (h + 3) / 4;
        for (UINT by = 0; by < bh; by++) for (UINT bx = 0; bx < bw; bx++) {
            const uint8_t* b = base + (size_t)by * m.RowPitch + (size_t)bx * bb;
            float a[16], r[16];
            switch (f) {
            case DXGI_FORMAT_BC1_UNORM: case DXGI_FORMAT_BC1_UNORM_SRGB: DecodeBC1Block(b, r, a); break;
            case DXGI_FORMAT_BC2_UNORM: case DXGI_FORMAT_BC2_UNORM_SRGB: { float dummy[16]; DecodeBC1Block(b + 8, r, dummy);
                for (int i = 0; i < 16; i++) a[i] = ((b[i / 2] >> ((i & 1) * 4)) & 15) / 15.0f; } break;
            case DXGI_FORMAT_BC3_UNORM: case DXGI_FORMAT_BC3_UNORM_SRGB: { DecodeAlphaBlock(b, a); float dummy[16]; DecodeBC1Block(b + 8, r, dummy); } break;
            case DXGI_FORMAT_BC4_UNORM: DecodeAlphaBlock(b, r); for (int i = 0; i < 16; i++) a[i] = 1.0f; break;
            case DXGI_FORMAT_BC5_UNORM: DecodeAlphaBlock(b, r); for (int i = 0; i < 16; i++) a[i] = 1.0f; break;
            default: return false;
            }
            for (int i = 0; i < 16; i++) {
                UINT x = bx * 4 + (i & 3), y = by * 4 + (i >> 2);
                if (x < w && y < h) { A[(size_t)y * w + x] = a[i]; R[(size_t)y * w + x] = r[i]; }
            }
        }
    } else {
        for (UINT y = 0; y < h; y++) {
            const uint8_t* row = base + (size_t)y * m.RowPitch;
            for (UINT x = 0; x < w; x++) {
                float a, r;
                switch (f) {
                case DXGI_FORMAT_R8G8B8A8_UNORM: case DXGI_FORMAT_R8G8B8A8_UNORM_SRGB: r = row[x * 4] / 255.0f; a = row[x * 4 + 3] / 255.0f; break;
                case DXGI_FORMAT_B8G8R8A8_UNORM: case DXGI_FORMAT_B8G8R8A8_UNORM_SRGB: r = row[x * 4 + 2] / 255.0f; a = row[x * 4 + 3] / 255.0f; break;
                case DXGI_FORMAT_R8_UNORM: r = row[x] / 255.0f; a = 1.0f; break;
                case DXGI_FORMAT_A8_UNORM: a = row[x] / 255.0f; r = a; break;
                default: return false;
                }
                A[(size_t)y * w + x] = a; R[(size_t)y * w + x] = r;
            }
        }
    }
    // igual que el GS (g_useR): si el alfa esta lleno donde siempre hay vacio (hueco entre bandas, esquina de abajo), la mascara va en el rojo
    auto at = [&](const std::vector<float>& v, float u, float vv) { UINT x = (UINT)std::min<float>(u * w, (float)w - 1), y = (UINT)std::min<float>(vv * h, (float)h - 1); return v[(size_t)y * w + x]; };
    if (at(A, 0.5f, 0.379f) > 0.99f && at(A, 0.97f, 0.985f) > 0.99f) A.swap(R);
    return true;
}
// caja (2rx+1) x (2ry+1) con borde repetido (en el lugar)
void Box(std::vector<float>& a, int rx, int ry) {
    std::vector<float> t(a.size());
    if (rx) { for (int y = 0; y < kPH; y++) for (int x = 0; x < kPW; x++) { float s = 0; for (int k = -rx; k <= rx; k++) s += a[y * kPW + std::clamp(x + k, 0, kPW - 1)]; t[y * kPW + x] = s / (2 * rx + 1); } a.swap(t); }
    if (ry) { for (int y = 0; y < kPH; y++) for (int x = 0; x < kPW; x++) { float s = 0; for (int k = -ry; k <= ry; k++) s += a[std::clamp(y + k, 0, kPH - 1) * kPW + x]; t[y * kPW + x] = s / (2 * ry + 1); } a.swap(t); }
}
// la cuenta de lash_v3.py profile()
void BuildProfile(const std::vector<float>& src, UINT w, UINT h, std::vector<uint8_t>& out) {
    std::vector<float> a((size_t)kPW * kPH, 0.0f);
    for (int y = 0; y < kPH; y++) for (int x = 0; x < kPW; x++) {   // promedio de la caja de la textura que cae en cada pixel del perfil
        UINT x0 = (UINT)((uint64_t)x * w / kPW), x1 = std::max<UINT>(x0 + 1, (UINT)((uint64_t)(x + 1) * w / kPW));
        UINT y0 = (UINT)((uint64_t)y * h / kPH), y1 = std::max<UINT>(y0 + 1, (UINT)((uint64_t)(y + 1) * h / kPH));
        float s = 0; int n = 0;
        for (UINT yy = y0; yy < y1 && yy < h; yy++) for (UINT xx = x0; xx < x1 && xx < w; xx++) { s += src[(size_t)yy * w + xx]; n++; }
        a[y * kPW + x] = n ? s / n : 0.0f;
    }
    std::vector<float> R = a; Box(R, 6, 1);
    std::vector<float> col = a; Box(col, 3, 1);
    const int step = std::max(1, (int)std::lround(0.02 * kPH));
    std::vector<float> G((size_t)kPW * kPH, 0.0f);
    for (int y = 0; y < kPH; y++) for (int x = 0; x < kPW; x++) {
        float g = 0;
        for (int s = 1; s <= 24; s++) { int yy = y + s * step; float c = yy < kPH ? col[yy * kPW + x] : 0.0f; if (c < 0.05f) break; g += 0.02f; }
        G[y * kPW + x] = std::min(g / 0.5f, 1.0f);
    }
    const int nb = std::max(1, (int)(0.06 * kPH));
    std::vector<float> body((size_t)kPW * kPH, 0.0f);
    for (int y = 0; y < kPH; y++) for (int x = 0; x < kPW; x++) { float s = 0; for (int k = 1; k <= nb; k++) s += (y + k < kPH) ? a[(y + k) * kPW + x] : 0.0f; body[y * kPW + x] = s / nb; }
    Box(body, 3, 0); Box(body, 3, 0);   // mechones de ~1 mm (un pelo pintado solo no cuenta)
    std::vector<float> B((size_t)kPW * kPH, 0.5f);
    std::vector<int> pk;
    for (int y = 0; y < kPH; y++) {
        const float* r = &body[y * kPW];
        pk.clear();
        for (int x = 1; x < kPW - 1; x++) {
            if (!(r[x] >= r[x - 1] && r[x] > r[x + 1] && r[x] > 0.08f)) continue;
            float mn = r[x]; for (int k = std::max(0, x - 8); k <= std::min(kPW - 1, x + 8); k++) mn = std::min(mn, r[k]);
            if (r[x] - mn > 0.02f) pk.push_back(x);
        }
        if (pk.empty()) continue;
        for (int x = 0; x < kPW; x++) {
            int best = pk[0]; for (int j : pk) if (std::abs(j - x) < std::abs(best - x)) best = j;
            float off = (float)(best - x) / kPW;
            if (std::fabs(off) < 0.031f) B[y * kPW + x] = 0.5f + std::clamp(off * 16.0f, -0.5f, 0.5f);
        }
    }
    out.resize((size_t)kPW * kPH * 4);
    auto q = [](float v) { return (uint8_t)std::lround(std::clamp(v, 0.0f, 1.0f) * 255.0f); };
    // A = 1 - distancia en v hasta el borde de arriba de la banda pintada (ahi van las raices); banda = pintado a lo ancho (caja
    // +-24 px: un hueco entre dos pelos no corta la banda). Siempre >= 0.51: A > 0.25 tambien quiere decir "hay perfil"
    std::vector<float> Rw = a; Box(Rw, 24, 2);
    std::vector<float> D((size_t)kPW * kPH, 0.0f);
    for (int x = 0; x < kPW; x++) { int run = 0; for (int y = 0; y < kPH; y++) { run = Rw[y * kPW + x] > 0.02f ? run + 1 : 0; D[y * kPW + x] = run ? (run - 0.5f) / kPH : 0.0f; } }
    for (size_t i = 0; i < (size_t)kPW * kPH; i++) { out[i * 4] = q(R[i]); out[i * 4 + 1] = q(G[i]); out[i * 4 + 2] = q(B[i]); out[i * 4 + 3] = q(1.0f - std::min(D[i], 0.49f)); }
}
} // namespace

// el perfil de la textura de pestanas puesta en t0 del PS de este dibujo, o nullptr (todavia no / no se puede)
ID3D11ShaderResourceView* Lash3DProfileFor(ID3D11DeviceContext* c, ID3D11ShaderResourceView* tex) {
    if (!tex || !c || !g_dev.dev || g_cfg.live[635][1] > 0.5f) return nullptr;   // y635 = 1 apaga (era 629)
    if (c->GetType() != D3D11_DEVICE_CONTEXT_IMMEDIATE) return nullptr;   // la copia y la lectura solo en el contexto inmediato
    ID3D11Resource* res = nullptr; tex->GetResource(&res);
    if (!res) return nullptr;
    std::lock_guard<std::mutex> lk(s_profMx);
    ++s_profTick;
    ProfEntry* e = nullptr;
    for (auto& x : s_prof) if (x.res == res) { e = &x; break; }
    if (!e) {
        D3D11_RESOURCE_DIMENSION dim; res->GetType(&dim);
        if (dim != D3D11_RESOURCE_DIMENSION_TEXTURE2D) { res->Release(); return nullptr; }
        if (s_prof.size() >= 64) {   // la menos usada se suelta
            auto it = std::min_element(s_prof.begin(), s_prof.end(), [](const ProfEntry& l, const ProfEntry& r) { return l.used < r.used; });
            ProfRelease(*it); s_prof.erase(it);
        }
        s_prof.push_back(ProfEntry()); e = &s_prof.back();
        e->res = res; res->AddRef();   // se guarda con su referencia (el puntero no se reusa para otra textura mientras este aca)
        D3D11_TEXTURE2D_DESC d{}; ((ID3D11Texture2D*)res)->GetDesc(&d);
        e->fmt = d.Format; e->w = d.Width; e->h = d.Height;
        const bool known = BCBlockBytes(d.Format) || d.Format == DXGI_FORMAT_R8G8B8A8_UNORM || d.Format == DXGI_FORMAT_R8G8B8A8_UNORM_SRGB ||
            d.Format == DXGI_FORMAT_B8G8R8A8_UNORM || d.Format == DXGI_FORMAT_B8G8R8A8_UNORM_SRGB || d.Format == DXGI_FORMAT_R8_UNORM || d.Format == DXGI_FORMAT_A8_UNORM;
        if (!known || d.Width < 16 || d.Height < 16 || d.Width > 4096 || d.Height > 4096 || d.SampleDesc.Count != 1) {
            e->state = 3; s_profFail.fetch_add(1);
            Log("pestanas v3: textura de pestanas %ux%u formato %d sin perfil (el GS la lee directo)", d.Width, d.Height, (int)d.Format);
        }
    }
    res->Release();
    e->used = s_profTick;
    if (e->state == 2) return e->srv;
    if (e->state == 3) return nullptr;
    if (e->state == 0) {
        D3D11_TEXTURE2D_DESC sd{}; sd.Width = e->w; sd.Height = e->h; sd.MipLevels = 1; sd.ArraySize = 1; sd.Format = e->fmt; sd.SampleDesc.Count = 1;
        sd.Usage = D3D11_USAGE_STAGING; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
        if (FAILED(g_dev.dev->CreateTexture2D(&sd, nullptr, &e->staging))) { e->state = 3; s_profFail.fetch_add(1); return nullptr; }
        c->CopySubresourceRegion(e->staging, 0, 0, 0, 0, e->res, 0, nullptr);
        e->state = 1;
        return nullptr;   // se lee en un dibujo siguiente, sin esperar a la placa
    }
    // state 1: leer si la copia ya termino
    D3D11_MAPPED_SUBRESOURCE m{};
    HRESULT hr = c->Map(e->staging, 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m);
    if (hr == DXGI_ERROR_WAS_STILL_DRAWING) return nullptr;
    if (FAILED(hr)) { e->state = 3; s_profFail.fetch_add(1); e->staging->Release(); e->staging = nullptr; return nullptr; }
    std::vector<float> mask;
    const bool ok = DecodeMask(m, e->fmt, e->w, e->h, mask);
    c->Unmap(e->staging, 0);
    e->staging->Release(); e->staging = nullptr;
    if (!ok) { e->state = 3; s_profFail.fetch_add(1); return nullptr; }
    std::vector<uint8_t> px; BuildProfile(mask, e->w, e->h, px);
    D3D11_TEXTURE2D_DESC pd{}; pd.Width = kPW; pd.Height = kPH; pd.MipLevels = 1; pd.ArraySize = 1; pd.Format = DXGI_FORMAT_R8G8B8A8_UNORM; pd.SampleDesc.Count = 1;
    pd.Usage = D3D11_USAGE_IMMUTABLE; pd.BindFlags = D3D11_BIND_SHADER_RESOURCE;
    D3D11_SUBRESOURCE_DATA sdat{}; sdat.pSysMem = px.data(); sdat.SysMemPitch = kPW * 4;
    ID3D11Texture2D* pt = nullptr;
    if (FAILED(g_dev.dev->CreateTexture2D(&pd, &sdat, &pt)) || FAILED(g_dev.dev->CreateShaderResourceView(pt, nullptr, &e->srv))) {
        if (pt) pt->Release(); e->srv = nullptr; e->state = 3; s_profFail.fetch_add(1); return nullptr; }
    pt->Release();
    e->state = 2;
    int nB = s_profBuilt.fetch_add(1) + 1;
    if (nB <= 8 || (nB % 50) == 0) {
        double cov = 0; int peaks = 0;
        for (size_t i = 0; i < (size_t)kPW * kPH; i++) { cov += px[i * 4]; if (px[i * 4 + 2] == 128) peaks++; }
        Log("pestanas v3: perfil de la original listo (%u x %u formato %d; cobertura media %.3f; %d texturas con perfil, %d sin)", e->w, e->h, (int)e->fmt, cov / (255.0 * kPW * kPH), nB, s_profFail.load());
    }
    return e->srv;
}
void Lash3DProfileClear() {
    std::lock_guard<std::mutex> lk(s_profMx);
    for (auto& e : s_prof) ProfRelease(e);
    s_prof.clear();
}

} // namespace fx
