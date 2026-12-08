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

} // namespace fx
