// PES21 FX - "quinta textura" de la cara generada en vivo (18/10).
// Cuando un dibujo con regla `facegen` aparece con una textura de normal (t1) que no vimos, se anota un pedido;
// en el siguiente Present se dibuja (contexto inmediato) un triangulo de pantalla completa con
// shaders\pes_facegen_ps.hlsl leyendo las 4 texturas de esa cara, a dos texturas propias con mips. De ahi en mas,
// cada dibujo de esa cara las recibe en los slots pedidos. Cache por recurso; se vacia al empezar un partido nuevo
// (las texturas de cara del partido anterior se liberan y sus direcciones pueden reutilizarse).
#include "core.h"
#include <d3d11_1.h>
#include <unordered_map>
#include <vector>
#include <mutex>
#include <algorithm>
#include <cstring>
#include <cmath>
#include <string>
#include <DDSTextureLoader.h>
#include <ScreenGrab.h>
#include <WICTextureLoader.h>
#include <wincodec.h>
#include <objbase.h>
#include <cstdio>
#include <set>
#include <map>
#include <fstream>
#include <iterator>
#include <atomic>
#include <memory>
#include <thread>

namespace fx {

struct FaceEntry {
    ID3D11ShaderResourceView* a = nullptr; ID3D11ShaderResourceView* b = nullptr; ID3D11ShaderResourceView* c = nullptr;   // c = semillas de cejas
    ID3D11ShaderResourceView* d = nullptr;   // (04/11 d) mapa de la CEJA a resolucion completa: rgb color de sus pelos, a contorno
    ID3D11Buffer* seeds = nullptr; ID3D11UnorderedAccessView* seedsUAV = nullptr; ID3D11ShaderResourceView* seedsSRV = nullptr;
    ID3D11Buffer* args = nullptr; ID3D11UnorderedAccessView* argsUAV = nullptr;   // 18/10: argumentos de DrawInstancedIndirect (cuenta de semillas que escribe la cara)
    bool pending = false; bool failed = false;
    int lastUse = 0;   // (06/12) ultimo cuadro en que la uso un dibujo
    // 18/10 pelo: identidad de la cara (hash del mapa de normales), tipo asignado y sus parametros (b11); mapa propio del usuario
    std::string id, type; ID3D11Buffer* hairCB = nullptr; int hairGen = -1; bool userMap = false; UINT w = 0, h = 0;
};
// cbuffer b11 que leen el shader de cara y los de hebras (6 float4 = 96 bytes)
struct HairCB { float a[4]; float b[4]; float root[4]; float tip[4]; float brow[4]; float misc[4]; float browCol[4]; float browBack[4]; float browX[4]; };   // (04/11 l) browBack = color a contraluz (rgb, w mezcla), browX.x = hebras extra   // (04/11 i) browCol = color de ceja del jugador (rgb, w mezcla)
static std::atomic<int> s_hairGen{0};
void FaceGenHairChanged() { s_hairGen++; }
static float FaceSeed(const std::string& id) {   // 19/10: semilla 0..1 estable por cara (para variar dientes/encias por jugador)
    uint32_t h = 2166136261u; for (unsigned char ch : id) { h ^= ch; h *= 16777619u; } return (h & 0xffffff) / 16777216.0f; }
// (04/11) cejas por jugador (Agustin: "modificar el largo y la cantidad de hebras por jugador"). El "jugador actual" es la UNICA
// cara con hebras en los ultimos ~30 cuadros (editor, presentacion de un jugador). Sus valores (z77 cantidad, w77 largo) se
// aplican en vivo a esa cara; "Guardar cejas de este jugador" los escribe en PES21FX_hair.ini [cejas_cara] id = cantidad, largo.
static std::string BLower(std::string x) { for (auto& ch : x) ch = (char)tolower((unsigned char)ch); return x; }
static std::string BTrim(const std::string& x) { size_t a = x.find_first_not_of(" \t\r\n"), b = x.find_last_not_of(" \t\r\n"); return a == std::string::npos ? std::string() : x.substr(a, b - a + 1); }
static std::mutex s_browMx;
using BrowVals = std::vector<float>;   // (04/11 i) cantidad, largo, mezcla de color, r, g, b; (04/11 l) + mezcla contraluz, r, g, b, hebras extra
static BrowVals BrowDefault() { return { 1.f, 1.f, 0.f, 0.35f, 0.2f, 0.12f, 0.f, 0.55f, 0.3f, 0.15f, 0.f, 1.f, 1.f, 0.f }; }   // (04/11 m) + elevacion, grosor (multiplicadores); (06/11) + distancia a la piel (mm)
static void BrowPad(BrowVals& v) { BrowVals d = BrowDefault(); for (size_t i = v.size(); i < d.size(); i++) v.push_back(d[i]); }
static std::map<std::string, BrowVals> s_browLive;   // lo tocado en el menu en esta sesion (aun sin guardar)
static std::string s_browCur;                                        // jugador actual ("" = ninguno o varios)
static std::set<std::string> s_browSeen;                             // caras con hebras desde el ultimo corte
static bool BrowFaceGet(const std::string& id, BrowVals& v) {
    if (id.empty()) return false;
    { std::lock_guard<std::mutex> lk(s_browMx); auto it = s_browLive.find(id); if (it != s_browLive.end()) { v = it->second; return true; } }
    auto it = g_cfg.hair.browFace.find(BLower(id)); if (it == g_cfg.hair.browFace.end() || it->second.size() < 6) return false;
    v = it->second; BrowPad(v); return true;
}
// (12/11) aparicion de a poco: cuanto de las hebras lleva cada cara (1 = completas; caras sin medir = 1). Lo mueve BrowSelPresent.
static std::mutex s_fadeMx; static std::unordered_map<std::string, float> s_fadeOf;
static float BrowFadeOf(const std::string& id) { std::lock_guard<std::mutex> lk(s_fadeMx); auto it = s_fadeOf.find(id); return it == s_fadeOf.end() ? 1.f : it->second; }
static HairCB MakeHairCB(const HairType& t, bool userMap, const std::string& id = "") {
    HairCB cb{};
    cb.a[0] = t.largo; cb.a[1] = t.rizo; cb.a[2] = t.rigidez; cb.a[3] = t.peso;
    cb.b[0] = t.grosor; cb.b[1] = t.densidad; cb.b[2] = t.brillo; cb.b[3] = t.flequillo;
    for (int i = 0; i < 3; i++) { cb.root[i] = t.raiz[i] < 0 ? 0 : t.raiz[i]; cb.tip[i] = t.punta[i] < 0 ? 0 : t.punta[i]; }
    cb.root[3] = t.raiz[0] >= 0 ? 1.f : 0.f; cb.tip[3] = t.punta[0] >= 0 ? 1.f : 0.f;
    cb.brow[0] = t.cejaGrosor; cb.brow[1] = t.cejaDens; cb.brow[2] = t.cejaElev; cb.brow[3] = t.cejaLargo;
    { BrowVals v;   // (04/11) cejas por jugador: lo guardado en [cejas_cara] o lo que se esta tocando en el menu
      if (BrowFaceGet(id, v)) { BrowPad(v); cb.brow[1] *= v[0]; cb.brow[3] *= v[1]; cb.browCol[0] = v[3]; cb.browCol[1] = v[4]; cb.browCol[2] = v[5]; cb.browCol[3] = v[2];
        cb.browBack[0] = v[7]; cb.browBack[1] = v[8]; cb.browBack[2] = v[9]; cb.browBack[3] = v[6]; cb.browX[0] = v[10]; cb.brow[2] *= v[11] > 0.f ? v[11] : 1.f; cb.brow[0] *= v[12] > 0.f ? v[12] : 1.f; cb.browX[1] = v[13]; } }   // 0 = fila ausente en el ini: como todos
    cb.misc[0] = 1.f; cb.misc[1] = userMap ? 1.f : 0.f; cb.misc[2] = FaceSeed(id); cb.misc[3] = 1.f - BrowFadeOf(id);   // (12/11) w = cuanto falta de las hebras
    return cb;
}
// identidad estable de una cara: hash FNV-1a de un mip chico (<= 64 px) de su mapa de normales (copia a staging, contexto inmediato)
// (24/12 q6o44g) en dos partes: HuellaPedir copia el mip chico y HuellaLeer lo lee. Leerlo en el mismo cuadro obliga al juego a esperar que la placa
// termine TODO lo que tiene en cola (parte del tiron al aparecer una cara); con esperar = false devuelve false hasta que la copia este lista.
struct HuellaCopia { ID3D11Texture2D* st = nullptr; D3D11_TEXTURE2D_DESC d{}; UINT w = 0, h = 0; };
static bool HuellaPedir(ID3D11DeviceContext* c, ID3D11Resource* res, HuellaCopia& q) {
    D3D11_RESOURCE_DIMENSION dim; res->GetType(&dim); if (dim != D3D11_RESOURCE_DIMENSION_TEXTURE2D) return false;
    ID3D11Texture2D* tex = (ID3D11Texture2D*)res; D3D11_TEXTURE2D_DESC d; tex->GetDesc(&d);
    UINT mip = 0; UINT w = d.Width, h = d.Height;
    while ((w > 64 || h > 64) && mip + 1 < d.MipLevels) { mip++; w = (w + 1) / 2; h = (h + 1) / 2; }
    D3D11_TEXTURE2D_DESC sd = d; sd.Width = w; sd.Height = h; sd.MipLevels = 1; sd.ArraySize = 1; sd.Usage = D3D11_USAGE_STAGING;
    sd.BindFlags = 0; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ; sd.MiscFlags = 0; sd.SampleDesc.Count = 1; sd.SampleDesc.Quality = 0;
    if (FAILED(g_dev.dev->CreateTexture2D(&sd, nullptr, &q.st))) return false;
    c->CopySubresourceRegion(q.st, 0, 0, 0, 0, res, D3D11CalcSubresource(mip, 0, d.MipLevels), nullptr);
    q.d = d; q.w = w; q.h = h; return true;
}
static bool HuellaLeer(ID3D11DeviceContext* c, HuellaCopia& q, bool esperar, std::string& out) {
    ID3D11Texture2D* st = q.st; const D3D11_TEXTURE2D_DESC& d = q.d; const UINT w = q.w, h = q.h;
    D3D11_MAPPED_SUBRESOURCE m{}; out.clear();
    const HRESULT hr = c->Map(st, 0, D3D11_MAP_READ, esperar ? 0 : D3D11_MAP_FLAG_DO_NOT_WAIT, &m);
    if (hr == DXGI_ERROR_WAS_STILL_DRAWING) return false;
    if (SUCCEEDED(hr)) {
        bool bc = (d.Format >= DXGI_FORMAT_BC1_TYPELESS && d.Format <= DXGI_FORMAT_BC5_SNORM) || (d.Format >= DXGI_FORMAT_BC6H_TYPELESS && d.Format <= DXGI_FORMAT_BC7_UNORM_SRGB);
        bool bc8 = d.Format <= DXGI_FORMAT_BC1_UNORM_SRGB || (d.Format >= DXGI_FORMAT_BC4_TYPELESS && d.Format <= DXGI_FORMAT_BC4_SNORM);
        UINT rows = bc ? (h + 3) / 4 : h;
        UINT rowBytes = bc ? ((w + 3) / 4) * (bc8 ? 8 : 16) : w * 4;
        if (rowBytes > m.RowPitch) rowBytes = m.RowPitch;
        uint64_t hsh = 1469598103934665603ull;
        for (UINT y = 0; y < rows; y++) { const uint8_t* row = (const uint8_t*)m.pData + (size_t)y * m.RowPitch; for (UINT x = 0; x < rowBytes; x++) { hsh ^= row[x]; hsh *= 1099511628211ull; } }
        c->Unmap(st, 0);
        char buf[32]; snprintf(buf, sizeof(buf), "%012llx", (unsigned long long)(hsh & 0xffffffffffffull)); out = buf;
    }
    st->Release(); q.st = nullptr;
    return true;
}
std::string HashFaceTexture(ID3D11DeviceContext* c, ID3D11Resource* res) {   // (04/11) tambien caras_hd.cpp (pelo)
    HuellaCopia q; std::string out; if (!HuellaPedir(c, res, q)) return ""; HuellaLeer(c, q, true, out); return out;
}
static std::wstring Widen(const std::string& a) { return std::wstring(a.begin(), a.end()); }
static void EnsureCom() { static thread_local bool done = false; if (!done) { done = true; CoInitializeEx(nullptr, COINIT_MULTITHREADED); } }   // WIC (png): COM por hilo
void EnsureComInit() { EnsureCom(); }
static bool FileExists(const std::wstring& p) { return GetFileAttributesW(p.c_str()) != INVALID_FILE_ATTRIBUTES; }
// mapa de pelo propio del usuario: PES21FX\hair\<id>.png (o .dds)
static ID3D11ShaderResourceView* LoadUserHairMap(const std::string& id) {
    ID3D11ShaderResourceView* srv = nullptr;
    std::wstring base = g_cfg.baseDir + L"hair\\" + Widen(id);
    if (FileExists(base + L".png")) { EnsureCom(); if (FAILED(DirectX::CreateWICTextureFromFileEx(g_dev.dev, g_dev.imm, (base + L".png").c_str(), 0, D3D11_USAGE_DEFAULT, D3D11_BIND_SHADER_RESOURCE, 0, 0, DirectX::WIC_LOADER_IGNORE_SRGB, nullptr, &srv))) srv = nullptr; }
    if (!srv && FileExists(base + L".dds")) { if (FAILED(DirectX::CreateDDSTextureFromFile(g_dev.dev, (base + L".dds").c_str(), nullptr, &srv))) srv = nullptr; }
    return srv;
}
static const UINT kSeedCount = 65536;   // grilla 256x256 de la quinta textura
static const UINT kSeedBytes = 64;
// 18/10: estadisticas para el log (cada 10 s): consultas, aciertos, sin entradas, pendientes, dibujos de hebras
static std::atomic<int> s_stLook{0}, s_stHit{0}, s_stNoIn{0}, s_stPend{0}, s_stFull{0}, s_stDraw{0};
static double s_stNext = 0;
std::atomic<int> g_stFaceDraws{0}, g_stFaceRule{0}, g_stFaceT23{0}, g_stFaceT26{0}, g_stFaceCtxDef{0};   // 18/10 c: dibujos con el PS de cara, con regla, con t23/t26 enlazados al final, en contexto diferido
// (24/12 q6o44g) lectura de los mapas guardados de una cara en un hilo aparte: st 0 leyendo, 1 lista, 2 no sirvio (se generan)
struct CargaCara { std::atomic<int> st{0}; ID3D11ShaderResourceView* v[4] = {}; double ms = 0; };
struct FaceReq { ID3D11Resource* key; ID3D11ShaderResourceView* in[4]; UINT w, h; HuellaCopia hc; int fase = 0; std::string id; std::shared_ptr<CargaCara> job; double t0 = 0; int cuadros = 0; };

static std::unordered_map<ID3D11Resource*, FaceEntry> s_cache;
static std::vector<FaceReq> s_reqs;
static std::mutex s_mx;
static ID3D11VertexShader* s_vs = nullptr;
static ID3D11PixelShader* s_ps = nullptr;
static ID3D11SamplerState* s_samp = nullptr;
static ID3D11PixelShader* s_bmPS = nullptr;   // (04/11 d) mapa de la ceja (pes_browmap_ps.hlsl)
static bool s_shadersTried = false, s_shadersOk = false;
static int s_generated = 0;
int FaceGenCount() { return s_generated; }

static void ReleaseEntry(FaceEntry& e) {
    if (e.a) e.a->Release(); if (e.b) e.b->Release(); if (e.c) e.c->Release(); if (e.d) e.d->Release(); e.a = e.b = e.c = e.d = nullptr;
    if (e.seedsUAV) e.seedsUAV->Release(); if (e.seedsSRV) e.seedsSRV->Release(); if (e.seeds) e.seeds->Release();
    e.seedsUAV = nullptr; e.seedsSRV = nullptr; e.seeds = nullptr;
    if (e.argsUAV) e.argsUAV->Release(); if (e.args) e.args->Release(); e.argsUAV = nullptr; e.args = nullptr;
    if (e.hairCB) e.hairCB->Release(); e.hairCB = nullptr;
}
// (06/12 a4dd8m, Agustin: "las cejas con hebras provocan crash") LIBERACION DIFERIDA: FaceGenClear corre en el hilo que dibuja la
// cancha (OnTurfDrawn, al entrar al partido) mientras otros hilos del juego ya tienen en la mano los punteros de la cache (texturas de
// la cara, mapa de la ceja, cbuffer b11) entre FaceGenLookup y el dibujo de las hebras, SIN AddRef: se liberaban en el medio y el
// driver leia memoria liberada (el mismo cuelgue que el b11 del 19/10). Ahora lo que se saca de la cache se suelta 4 cuadros despues,
// en Present (contexto inmediato), cuando ningun dibujo de ese cuadro puede seguir usandolo
static std::vector<std::pair<int, FaceEntry>> s_grave;   // protegido por s_mx
static std::atomic<int> s_graveFrame{0};
static void BuryEntry(FaceEntry& e) { if (e.a || e.b || e.c || e.d || e.seeds || e.seedsUAV || e.seedsSRV || e.args || e.argsUAV || e.hairCB) s_grave.push_back({ s_graveFrame.load(), e }); e = FaceEntry(); }
// hebras de ceja: shaders propios (se compilan en Present, no en los hilos del juego)
// (04/11) v2: GS sobre la malla de la cara (pes_brow_a_gs = VS faab87ee, pes_brow_b_gs = VS 455eb97b) + el mismo PS de la v1
static ID3D11VertexShader* s_browVS = nullptr; static ID3D11PixelShader* s_browPS = nullptr; static bool s_browTried = false; static ID3D11RasterizerState* s_browRS = nullptr;
static ID3D11GeometryShader* s_browGS[2] = {};
static ID3D11GeometryShader* s_domGS[2] = {}; static ID3D11PixelShader* s_domPS = nullptr;   // (13/12) mapa de opacidad de las cejas (pes_browdom_*)
static ID3D11GeometryShader* s_atGS[2] = {};   // (07/11 c) hebras en el atlas de sombra de las cabezas (pes_browat_*_gs.hlsl, PES_ATLAS)
static ID3D11GeometryShader* s_lashGS = nullptr;
// (08/11 v, Agustin: "como se plasman los pelos de hebras en juegos modernos" / "todos los puntos") PASADA PROPIA DEL PELO: el GS de las
// hebras, al dibujarse en el G-buffer, deja tambien sus vertices en una salida de flujo (stream output); despues de la composicion
// diferida se vuelven a dibujar desde ahi (DrawAuto) con su propio sombreado de pelo (pes_hairfwd_ps: Marschner con la tangente,
// cobertura real con mezcla aditiva, sombra del estadio + atlas + grosor real). w382 = fuerza (0 = apagada)
static ID3D11GeometryShader* s_browGSso[2] = {};
static ID3D11Buffer* s_hfSO = nullptr; static ID3D11VertexShader* s_hfVS = nullptr; static ID3D11PixelShader* s_hfPS = nullptr;
// (08/11 z) cobertura real -> (08/11 z3) MODO MIXTO x425: la hebra sigue en el G-buffer y la pasada le suma un borde semitransparente
// (pes_hairfwdm_ps, mezcla premultiplicada). La cobertura sola (sin G-buffer, pes_hairfwdc_ps) se descarto: Agustin "se veian mejor antes"
static ID3D11PixelShader* s_hfcPS = nullptr; static ID3D11BlendState* s_hfcBlend = nullptr; static std::atomic<int> s_hfCovFrame{-1}; static std::atomic<int> s_hfT9{1};   // t9 = luz difusa de la composicion (la usa la cobertura)
static ID3D11InputLayout* s_hfIL = nullptr; static ID3D11Buffer* s_hfCB = nullptr; static ID3D11BlendState* s_hfBlend = nullptr;
static ID3D11DepthStencilState* s_hfDSS = nullptr; static ID3D11SamplerState* s_hfSamp = nullptr;
// (08/11 v, Agustin: "mejorar la sombra que plasma el pelo") la SOMBRA DE CONTACTO de las cejas tambien pasa a despues de la luz: antes
// multiplicaba el albedo en el G-buffer (oscurecia tambien la luz del cielo y en un estadio a la sombra igual marcaba la ceja sobre la
// piel). Ahora el GS de sombra deja la hebra proyectada en otra salida de flujo y tras la composicion se multiplica la imagen solo donde
// el sol llega de verdad (mascara del juego t14) y segun cuanta luz directa hay (pes_hairsh_ps)
static ID3D11GeometryShader* s_shGSso[2] = {}; static ID3D11Buffer* s_hfSO2 = nullptr; static ID3D11PixelShader* s_hsPS = nullptr; static ID3D11BlendState* s_hsBlend = nullptr;
static std::atomic<int> s_hfSoFrame2{-1}, s_hfStreamed2{0};
static std::atomic<int> s_hfFrame{0}, s_hfSoFrame{-1}, s_hfStreamed{0}, s_hfDraws{0};
static std::atomic<unsigned> s_compW{0}, s_compH{0};
static constexpr UINT kHfStride = 108;          // 27 floats: igual a GSOut de pes_brow_gs.hlsli
static constexpr UINT kHfBytes = 160u << 20;    // (08/11 y) 64 -> 160 MB: con las hebras v3 (16 segmentos de cerca) cada hebra ocupa ~3x; si se llena, el resto no entra en la pasada (sigue en el G-buffer)
static const D3D11_SO_DECLARATION_ENTRY kHfSO[] = {
    { 0, "SV_POSITION", 0, 0, 4, 0 }, { 0, "TEXCOORD", 0, 0, 3, 0 }, { 0, "TEXCOORD", 1, 0, 3, 0 }, { 0, "TEXCOORD", 2, 0, 3, 0 },
    { 0, "TEXCOORD", 3, 0, 2, 0 }, { 0, "TEXCOORD", 4, 0, 3, 0 }, { 0, "TEXCOORD", 5, 0, 3, 0 }, { 0, "TEXCOORD", 6, 0, 3, 0 },
    { 0, "TEXCOORD", 7, 0, 3, 0 } };
static bool VpInsideComp(const D3D11_VIEWPORT& vp, unsigned cw, unsigned ch);
static std::atomic<double> s_hfLastDraw{-10.0};
// (08/11 y, Agustin: "creo que estamos planteando mal la geometria de las hebras" -> "si, rehacer por pasos") HEBRAS v3 (x416): el GS
// de la cara deja solo la raiz de cada hebra (pes_brow_roots_*_gs, 8 float4) en s_v3Roots; despues un GS por hebra (pes_strand_gs) la
// arma con hasta 16 segmentos (DrawAuto sobre las raices). Mismo PS, misma pasada propia (s_v3GSso escribe en s_hfSO)
static ID3D11GeometryShader* s_v3RootGS[2] = {}; static ID3D11GeometryShader* s_v3GS = nullptr; static ID3D11GeometryShader* s_v3GSso = nullptr; static ID3D11GeometryShader* s_v3GSsoOnly = nullptr;
static ID3D11VertexShader* s_v3VS = nullptr; static ID3D11InputLayout* s_v3IL = nullptr; static ID3D11Buffer* s_v3Roots = nullptr;
static constexpr UINT kV3Stride = 128;            // 8 float4 (RootOut de pes_brow_gs.hlsli)
static constexpr UINT kV3Bytes = 4u << 20;        // 32768 raices por dibujo de cara (12/11: 8 -> 4 MB, tope duro de hebras por cara contra los cuadros de varios segundos)
static const D3D11_SO_DECLARATION_ENTRY kV3SO[] = {
    { 0, "TEXCOORD", 0, 0, 4, 0 }, { 0, "TEXCOORD", 1, 0, 4, 0 }, { 0, "TEXCOORD", 2, 0, 4, 0 }, { 0, "TEXCOORD", 3, 0, 4, 0 },
    { 0, "TEXCOORD", 4, 0, 4, 0 }, { 0, "TEXCOORD", 5, 0, 4, 0 }, { 0, "TEXCOORD", 6, 0, 4, 0 }, { 0, "TEXCOORD", 7, 0, 4, 0 } };
// (08/11 y) la pasada propia dibujo hace menos de medio segundo: recien ahi las cejas le dejan el brillo y la sombra (si no, en el
// editor sin composicion 619b salian negras y planas: sin brillo propio ni sombra de contacto)
bool HairFwdActive() { return Now() - s_hfLastDraw.load() < 0.5; }
bool HairCovThisFrame() { return s_hfCovFrame.load() == s_hfFrame.load(); }   // (08/11 z) las cejas v3 van solo a la pasada propia este cuadro
// (06/12 a4dd8m) APAGADA: TDR 0x887A0005 06/12 22:01:51 a los 10 s de prender w382 (log de cierres 20261206_220151); es la misma
// sospechosa del 11-12/11. Salida de flujo agregando entre caras de contextos diferidos + DrawAuto. w382 ya no hace nada
static bool HairFwdWanted() { return false; }
static void EnsureHairFwd() {
    if (!g_dev.dev) return;
    if (!s_hfSO) { D3D11_BUFFER_DESC bd{}; bd.ByteWidth = kHfBytes; bd.Usage = D3D11_USAGE_DEFAULT; bd.BindFlags = D3D11_BIND_STREAM_OUTPUT | D3D11_BIND_VERTEX_BUFFER;
        if (FAILED(g_dev.dev->CreateBuffer(&bd, nullptr, &s_hfSO))) s_hfSO = nullptr; }
    if (!s_hfCB) { D3D11_BUFFER_DESC bd{}; bd.ByteWidth = 48; bd.Usage = D3D11_USAGE_DEFAULT; bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
        if (FAILED(g_dev.dev->CreateBuffer(&bd, nullptr, &s_hfCB))) s_hfCB = nullptr; }
    if (!s_hfBlend) { D3D11_BLEND_DESC bd{}; bd.RenderTarget[0].BlendEnable = TRUE;
        bd.RenderTarget[0].SrcBlend = D3D11_BLEND_ONE; bd.RenderTarget[0].DestBlend = D3D11_BLEND_ONE; bd.RenderTarget[0].BlendOp = D3D11_BLEND_OP_ADD;
        bd.RenderTarget[0].SrcBlendAlpha = D3D11_BLEND_ZERO; bd.RenderTarget[0].DestBlendAlpha = D3D11_BLEND_ONE; bd.RenderTarget[0].BlendOpAlpha = D3D11_BLEND_OP_ADD;
        bd.RenderTarget[0].RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_RED | D3D11_COLOR_WRITE_ENABLE_GREEN | D3D11_COLOR_WRITE_ENABLE_BLUE;
        g_dev.dev->CreateBlendState(&bd, &s_hfBlend); }
    if (!s_hfDSS) { D3D11_DEPTH_STENCIL_DESC dd{}; dd.DepthEnable = FALSE; dd.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ZERO; dd.DepthFunc = D3D11_COMPARISON_ALWAYS; dd.StencilEnable = FALSE;
        g_dev.dev->CreateDepthStencilState(&dd, &s_hfDSS); }
    if (!s_hfSamp) { D3D11_SAMPLER_DESC sd{}; sd.Filter = D3D11_FILTER_MIN_MAG_MIP_POINT; sd.AddressU = sd.AddressV = sd.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP; sd.MaxLOD = D3D11_FLOAT32_MAX;
        g_dev.dev->CreateSamplerState(&sd, &s_hfSamp); }
    if (!s_hfVS) if (ID3DBlob* b = CompileNamedShader(L"pes_hairfwd_vs.hlsl", "vs_5_0")) {
        g_dev.dev->CreateVertexShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_hfVS);
        const D3D11_INPUT_ELEMENT_DESC il[] = {
            { "POSITION", 0, DXGI_FORMAT_R32G32B32A32_FLOAT, 0, 0, D3D11_INPUT_PER_VERTEX_DATA, 0 },
            { "TEXCOORD", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 16, D3D11_INPUT_PER_VERTEX_DATA, 0 },
            { "TEXCOORD", 1, DXGI_FORMAT_R32G32B32_FLOAT, 0, 28, D3D11_INPUT_PER_VERTEX_DATA, 0 },
            { "TEXCOORD", 2, DXGI_FORMAT_R32G32B32_FLOAT, 0, 40, D3D11_INPUT_PER_VERTEX_DATA, 0 },
            { "TEXCOORD", 3, DXGI_FORMAT_R32G32_FLOAT, 0, 52, D3D11_INPUT_PER_VERTEX_DATA, 0 },
            { "TEXCOORD", 4, DXGI_FORMAT_R32G32B32_FLOAT, 0, 60, D3D11_INPUT_PER_VERTEX_DATA, 0 },
            { "TEXCOORD", 5, DXGI_FORMAT_R32G32B32_FLOAT, 0, 72, D3D11_INPUT_PER_VERTEX_DATA, 0 },
            { "TEXCOORD", 6, DXGI_FORMAT_R32G32B32_FLOAT, 0, 84, D3D11_INPUT_PER_VERTEX_DATA, 0 },
            { "TEXCOORD", 7, DXGI_FORMAT_R32G32B32_FLOAT, 0, 96, D3D11_INPUT_PER_VERTEX_DATA, 0 } };
        if (FAILED(g_dev.dev->CreateInputLayout(il, 9, b->GetBufferPointer(), b->GetBufferSize(), &s_hfIL))) s_hfIL = nullptr;
        b->Release(); }
    if (!s_hfPS) if (ID3DBlob* b = CompileNamedShader(L"pes_hairfwd_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_hfPS); b->Release(); }
    if (!s_hfcPS) if (ID3DBlob* b = CompileNamedShader(L"pes_hairfwdm_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_hfcPS); b->Release(); }
    if (!s_hfcBlend) { D3D11_BLEND_DESC bd{}; bd.RenderTarget[0].BlendEnable = TRUE;   // (08/11 z) alfa = cobertura real de la hebra
        bd.RenderTarget[0].SrcBlend = D3D11_BLEND_ONE; bd.RenderTarget[0].DestBlend = D3D11_BLEND_INV_SRC_ALPHA;   // premultiplicado: el brillo suma entero bd.RenderTarget[0].BlendOp = D3D11_BLEND_OP_ADD;
        bd.RenderTarget[0].SrcBlendAlpha = D3D11_BLEND_ZERO; bd.RenderTarget[0].DestBlendAlpha = D3D11_BLEND_ONE; bd.RenderTarget[0].BlendOpAlpha = D3D11_BLEND_OP_ADD;
        bd.RenderTarget[0].RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_RED | D3D11_COLOR_WRITE_ENABLE_GREEN | D3D11_COLOR_WRITE_ENABLE_BLUE;
        g_dev.dev->CreateBlendState(&bd, &s_hfcBlend); }
    if (!s_hsPS) if (ID3DBlob* b = CompileNamedShader(L"pes_hairsh_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_hsPS); b->Release(); }
    if (!s_hfSO2) { D3D11_BUFFER_DESC bd{}; bd.ByteWidth = kHfBytes / 2; bd.Usage = D3D11_USAGE_DEFAULT; bd.BindFlags = D3D11_BIND_STREAM_OUTPUT | D3D11_BIND_VERTEX_BUFFER;
        if (FAILED(g_dev.dev->CreateBuffer(&bd, nullptr, &s_hfSO2))) s_hfSO2 = nullptr; }
    if (!s_hsBlend) { D3D11_BLEND_DESC bd{}; bd.RenderTarget[0].BlendEnable = TRUE;   // multiplicativa: destino x color del PS
        bd.RenderTarget[0].SrcBlend = D3D11_BLEND_ZERO; bd.RenderTarget[0].DestBlend = D3D11_BLEND_SRC_COLOR; bd.RenderTarget[0].BlendOp = D3D11_BLEND_OP_ADD;
        bd.RenderTarget[0].SrcBlendAlpha = D3D11_BLEND_ZERO; bd.RenderTarget[0].DestBlendAlpha = D3D11_BLEND_ONE; bd.RenderTarget[0].BlendOpAlpha = D3D11_BLEND_OP_ADD;
        bd.RenderTarget[0].RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_RED | D3D11_COLOR_WRITE_ENABLE_GREEN | D3D11_COLOR_WRITE_ENABLE_BLUE;
        g_dev.dev->CreateBlendState(&bd, &s_hsBlend); }
}
// (04/11 k, Agustin: "no solo brillo, luz real") SOMBRA DE CONTACTO de cada pelo sobre la piel de abajo, con la direccion real
// del sol / luz principal: antes de las hebras se repite el GS en modo sombra (la hebra proyectada sobre el plano de la piel
// siguiendo la luz) con un PS que multiplica el albedo del G-buffer (solo RT0, mezcla multiplicativa, sin escribir profundidad)
static ID3D11GeometryShader* s_shGS[3] = {};   // cabeza, cara animada, pestanas
static ID3D11PixelShader* s_shPS = nullptr; static ID3D11BlendState* s_shBlend = nullptr;   // (04/11 i) pestanas con hebras (pes_lash_gs.hlsl, VS 66917213)
static void EnsureBrowShaders() {
    if (s_browTried || !g_dev.dev) return;
    s_browTried = true;
    ID3DBlob* pb = CompileNamedShader(L"pes_brow_ps.hlsl", "ps_5_0");
    if (pb) { g_dev.dev->CreatePixelShader(pb->GetBufferPointer(), pb->GetBufferSize(), nullptr, &s_browPS); pb->Release(); }
    const wchar_t* gsf[2] = { L"pes_brow_a_gs.hlsl", L"pes_brow_b_gs.hlsl" };
    for (int i = 0; i < 2; i++) if (ID3DBlob* gb = CompileNamedShader(gsf[i], "gs_5_0")) { g_dev.dev->CreateGeometryShader(gb->GetBufferPointer(), gb->GetBufferSize(), nullptr, &s_browGS[i]);
        UINT st = kHfStride;   // (08/11 v) la misma hebra con salida de flujo para la pasada propia del pelo (se rasteriza igual, flujo 0)
        HRESULT hso = g_dev.dev->CreateGeometryShaderWithStreamOutput(gb->GetBufferPointer(), gb->GetBufferSize(), kHfSO, 9, &st, 1, 0, nullptr, &s_browGSso[i]);
        if (FAILED(hso)) { s_browGSso[i] = nullptr; Log("cejas: pasada propia del pelo: salida de flujo GS %d fallo (0x%08X)", i, (unsigned)hso); }
        gb->Release(); }
    EnsureHairFwd();
    {   // (08/11 y) hebras v3
        const wchar_t* rf[2] = { L"pes_brow_roots_a_gs.hlsl", L"pes_brow_roots_b_gs.hlsl" };
        for (int i = 0; i < 2; i++) if (ID3DBlob* gb = CompileNamedShader(rf[i], "gs_5_0")) { UINT st = kV3Stride;
            if (FAILED(g_dev.dev->CreateGeometryShaderWithStreamOutput(gb->GetBufferPointer(), gb->GetBufferSize(), kV3SO, 8, &st, 1, D3D11_SO_NO_RASTERIZED_STREAM, nullptr, &s_v3RootGS[i]))) s_v3RootGS[i] = nullptr;
            gb->Release(); }
        if (ID3DBlob* gb = CompileNamedShader(L"pes_strand_gs.hlsl", "gs_5_0")) {
            g_dev.dev->CreateGeometryShader(gb->GetBufferPointer(), gb->GetBufferSize(), nullptr, &s_v3GS);
            UINT st = kHfStride; if (FAILED(g_dev.dev->CreateGeometryShaderWithStreamOutput(gb->GetBufferPointer(), gb->GetBufferSize(), kHfSO, 9, &st, 1, 0, nullptr, &s_v3GSso))) s_v3GSso = nullptr;
            if (FAILED(g_dev.dev->CreateGeometryShaderWithStreamOutput(gb->GetBufferPointer(), gb->GetBufferSize(), kHfSO, 9, &st, 1, D3D11_SO_NO_RASTERIZED_STREAM, nullptr, &s_v3GSsoOnly))) s_v3GSsoOnly = nullptr;
            gb->Release(); }
        if (ID3DBlob* vb = CompileNamedShader(L"pes_strand_vs.hlsl", "vs_5_0")) {
            g_dev.dev->CreateVertexShader(vb->GetBufferPointer(), vb->GetBufferSize(), nullptr, &s_v3VS);
            D3D11_INPUT_ELEMENT_DESC ie[8];
            for (UINT k = 0; k < 8; k++) ie[k] = { "TEXCOORD", k, DXGI_FORMAT_R32G32B32A32_FLOAT, 0, 16 * k, D3D11_INPUT_PER_VERTEX_DATA, 0 };
            g_dev.dev->CreateInputLayout(ie, 8, vb->GetBufferPointer(), vb->GetBufferSize(), &s_v3IL);
            vb->Release(); }
        if (!s_v3Roots) { D3D11_BUFFER_DESC bd{}; bd.ByteWidth = kV3Bytes; bd.Usage = D3D11_USAGE_DEFAULT; bd.BindFlags = D3D11_BIND_STREAM_OUTPUT | D3D11_BIND_VERTEX_BUFFER;
            if (FAILED(g_dev.dev->CreateBuffer(&bd, nullptr, &s_v3Roots))) s_v3Roots = nullptr; }
        Log("cejas: hebras v3 (x416): raices GS %s %s, GS por hebra %s (flujo %s), VS %s, IL %s, buffer %s", s_v3RootGS[0] ? "si" : "NO", s_v3RootGS[1] ? "si" : "NO",
            s_v3GS ? "si" : "NO", s_v3GSso ? "si" : "NO", s_v3VS ? "si" : "NO", s_v3IL ? "si" : "NO", s_v3Roots ? "si" : "NO");
    }
    Log("cejas: pasada propia del pelo (w382): flujo %s %s, buffer %s, VS %s, PS %s", s_browGSso[0] ? "si" : "NO", s_browGSso[1] ? "si" : "NO", s_hfSO ? "si" : "NO", (s_hfVS && s_hfIL) ? "si" : "NO", s_hfPS ? "si" : "NO");
    { const wchar_t* shf[3] = { L"pes_browsh_a_gs.hlsl", L"pes_browsh_b_gs.hlsl", L"pes_lashsh_gs.hlsl" };
      for (int i = 0; i < 3; i++) if (ID3DBlob* gb = CompileNamedShader(shf[i], "gs_5_0")) { g_dev.dev->CreateGeometryShader(gb->GetBufferPointer(), gb->GetBufferSize(), nullptr, &s_shGS[i]);
          if (i < 2) { UINT st = kHfStride; if (FAILED(g_dev.dev->CreateGeometryShaderWithStreamOutput(gb->GetBufferPointer(), gb->GetBufferSize(), kHfSO, 9, &st, 1, 0, nullptr, &s_shGSso[i]))) s_shGSso[i] = nullptr; }   // (08/11 v)
          gb->Release(); }
      if (ID3DBlob* sb = CompileNamedShader(L"pes_browsh_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(sb->GetBufferPointer(), sb->GetBufferSize(), nullptr, &s_shPS); sb->Release(); }
      if (!s_shBlend) { D3D11_BLEND_DESC bd{}; bd.IndependentBlendEnable = TRUE;
          bd.RenderTarget[0].BlendEnable = TRUE; bd.RenderTarget[0].SrcBlend = D3D11_BLEND_ZERO; bd.RenderTarget[0].DestBlend = D3D11_BLEND_SRC_COLOR; bd.RenderTarget[0].BlendOp = D3D11_BLEND_OP_ADD;
          bd.RenderTarget[0].SrcBlendAlpha = D3D11_BLEND_ZERO; bd.RenderTarget[0].DestBlendAlpha = D3D11_BLEND_ONE; bd.RenderTarget[0].BlendOpAlpha = D3D11_BLEND_OP_ADD;
          bd.RenderTarget[0].RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_RED | D3D11_COLOR_WRITE_ENABLE_GREEN | D3D11_COLOR_WRITE_ENABLE_BLUE;
          for (int i = 1; i < 8; i++) bd.RenderTarget[i].RenderTargetWriteMask = 0;
          g_dev.dev->CreateBlendState(&bd, &s_shBlend); }
      Log("hebras: sombra de contacto sobre la piel: GS %s %s %s, PS %s", s_shGS[0] ? "si" : "NO", s_shGS[1] ? "si" : "NO", s_shGS[2] ? "si" : "NO", s_shPS ? "si" : "NO"); }
    { const wchar_t* atf[2] = { L"pes_browat_a_gs.hlsl", L"pes_browat_b_gs.hlsl" };
      for (int i = 0; i < 2; i++) if (ID3DBlob* gb = CompileNamedShader(atf[i], "gs_5_0")) { g_dev.dev->CreateGeometryShader(gb->GetBufferPointer(), gb->GetBufferSize(), nullptr, &s_atGS[i]); gb->Release(); }
      Log("cejas: hebras en el atlas de sombra de las cabezas: GS %s %s", s_atGS[0] ? "si" : "NO", s_atGS[1] ? "si" : "NO"); }
    { const wchar_t* dmf[2] = { L"pes_browdom_a_gs.hlsl", L"pes_browdom_b_gs.hlsl" };
      for (int i = 0; i < 2; i++) if (ID3DBlob* gb = CompileNamedShader(dmf[i], "gs_5_0")) { g_dev.dev->CreateGeometryShader(gb->GetBufferPointer(), gb->GetBufferSize(), nullptr, &s_domGS[i]); gb->Release(); }
      if (ID3DBlob* pb2 = CompileNamedShader(L"pes_browdom_ps.hlsl", "ps_5_0")) { g_dev.dev->CreatePixelShader(pb2->GetBufferPointer(), pb2->GetBufferSize(), nullptr, &s_domPS); pb2->Release(); }
      Log("cejas: mapa de opacidad: GS %s %s, PS %s", s_domGS[0] ? "si" : "NO", s_domGS[1] ? "si" : "NO", s_domPS ? "si" : "NO"); }
    if (ID3DBlob* lb = CompileNamedShader(L"pes_lash_gs.hlsl", "gs_5_0")) { g_dev.dev->CreateGeometryShader(lb->GetBufferPointer(), lb->GetBufferSize(), nullptr, &s_lashGS); lb->Release(); }
    Log("pestanas: hebras (sobre la tira de pestanas): GS %s", s_lashGS ? "si" : "NO (ver errores)");
    if (!s_browRS) { D3D11_RASTERIZER_DESC rd{}; rd.FillMode = D3D11_FILL_SOLID; rd.CullMode = D3D11_CULL_NONE; rd.DepthClipEnable = TRUE; g_dev.dev->CreateRasterizerState(&rd, &s_browRS); }
    Log("cejas: hebras v2 (pegadas a la malla de la cara): PS %s, GS cabeza %s, GS cara animada %s", s_browPS ? "si" : "NO", s_browGS[0] ? "si" : "NO", s_browGS[1] ? "si" : "NO (ver errores)");
}
bool BrowReady() { return s_browPS && (s_browGS[0] || s_browGS[1]); }

void FaceGenClear() {
    CarasHdClearKeys(); KitsHdClearKeys();   // (13/12) kits en alta: idem   // (04/11 b) pelo en alta: las direcciones de las texturas se reutilizan en el partido nuevo
    std::lock_guard<std::mutex> lk(s_mx);
    for (auto& kv : s_cache) BuryEntry(kv.second);   // (06/12) diferido: otros hilos pueden estar dibujando con estos punteros
    s_cache.clear();
    for (auto& r : s_reqs) for (int i = 0; i < 4; i++) if (r.in[i]) r.in[i]->Release();
    s_reqs.clear();
}
void FaceGenReloadShaders() {
    Lash3DReload();   // (03/12 55gg2s)
    std::lock_guard<std::mutex> lk(s_mx);
    if (s_vs) { s_vs->Release(); s_vs = nullptr; }
    if (s_ps) { s_ps->Release(); s_ps = nullptr; }
    if (s_bmPS) { s_bmPS->Release(); s_bmPS = nullptr; }
    s_shadersTried = false; s_shadersOk = false;
    if (s_browVS) { s_browVS->Release(); s_browVS = nullptr; }
    if (s_browPS) { s_browPS->Release(); s_browPS = nullptr; }
    for (auto*& g : s_browGS) if (g) { g->Release(); g = nullptr; }
    for (auto*& g : s_browGSso) if (g) { g->Release(); g = nullptr; }
    for (auto*& g : s_shGSso) if (g) { g->Release(); g = nullptr; }
    if (s_hsPS) { s_hsPS->Release(); s_hsPS = nullptr; } s_hfStreamed2 = 0;
    if (s_hfVS) { s_hfVS->Release(); s_hfVS = nullptr; } if (s_hfPS) { s_hfPS->Release(); s_hfPS = nullptr; } if (s_hfcPS) { s_hfcPS->Release(); s_hfcPS = nullptr; } if (s_hfIL) { s_hfIL->Release(); s_hfIL = nullptr; }
    s_hfStreamed = 0;
    for (auto*& g : s_atGS) if (g) { g->Release(); g = nullptr; }
    for (auto*& g : s_domGS) if (g) { g->Release(); g = nullptr; } if (s_domPS) { s_domPS->Release(); s_domPS = nullptr; }   // (13/12)
    if (s_lashGS) { s_lashGS->Release(); s_lashGS = nullptr; }
    for (auto*& g : s_shGS) if (g) { g->Release(); g = nullptr; }
    if (s_shPS) { s_shPS->Release(); s_shPS = nullptr; }
    s_browTried = false;
    // lo ya generado se rehace con el shader nuevo
    for (auto& kv : s_cache) BuryEntry(kv.second);   // (06/12) diferido: otros hilos pueden estar dibujando con estos punteros
    s_cache.clear();
}

// llamado antes de un dibujo con regla facegen (cualquier contexto): devuelve las dos texturas si ya existen
bool FaceGenLookup(ID3D11DeviceContext* c, ID3D11ShaderResourceView** outA, ID3D11ShaderResourceView** outB, FaceGenExtra* ex) {
    *outA = *outB = nullptr; if (ex) { ex->seedMap = nullptr; ex->browMap = nullptr; ex->seedsUAV = nullptr; ex->seedsSRV = nullptr; ex->hairCB = nullptr; ex->key = nullptr; ex->t0 = nullptr; ex->id.clear(); }
    ID3D11ShaderResourceView* in[4] = {};
    c->PSGetShaderResources(0, 4, in);
    s_stLook++;
    if (!in[1]) { s_stNoIn++; for (int i = 0; i < 4; i++) if (in[i]) in[i]->Release(); return false; }
    ID3D11Resource* key = nullptr; in[1]->GetResource(&key);
    if (ex) { ex->key = key; if (in[0]) { ID3D11Resource* r0 = nullptr; in[0]->GetResource(&r0); if (r0) { ex->t0 = r0; r0->Release(); } } }   // (20/10) identidad para el LOD (punteros, sin retener)
    bool found = false;
    {
        std::lock_guard<std::mutex> lk(s_mx);
        auto it = s_cache.find(key);
        if (it != s_cache.end()) {
            if (ex) ex->id = it->second.id;   // (04/11) tambien para la boca por jugador (bocajug.cpp)
            if (it->second.a) { s_stHit++; *outA = it->second.a; *outB = it->second.b; found = true;
                FaceEntry& fe = it->second; fe.lastUse = s_graveFrame.load();
                if (ex) { ex->seedMap = fe.c; ex->browMap = fe.d; ex->seedsUAV = fe.seedsUAV; ex->seedsSRV = fe.seedsSRV; ex->args = fe.args; ex->argsUAV = fe.argsUAV; ex->hairCB = fe.hairCB; } }
            else s_stPend++;
        } else if (in[0] && in[2] && in[3] && s_cache.size() < 96) {
            D3D11_RESOURCE_DIMENSION dim; key->GetType(&dim);
            if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) {
                D3D11_TEXTURE2D_DESC td; ((ID3D11Texture2D*)key)->GetDesc(&td);
                FaceReq r; r.key = key; r.w = td.Width > 2048 ? 2048 : td.Width; r.h = td.Height > 2048 ? 2048 : td.Height;
                for (int i = 0; i < 4; i++) { r.in[i] = in[i]; in[i]->AddRef(); }
                s_reqs.push_back(r);
                s_cache[key].pending = true;
            }
        }
    }
    key->Release();
    for (int i = 0; i < 4; i++) if (in[i]) in[i]->Release();
    return found;
}

static bool EnsureShaders() {
    if (s_shadersTried) return s_shadersOk;
    s_shadersTried = true;
    ID3DBlob* vb = CompileNamedShader(L"pes_facegen_vs.hlsl", "vs_5_0");
    ID3DBlob* pb = CompileNamedShader(L"pes_facegen_ps.hlsl", "ps_5_0");
    if (ID3DBlob* bb = CompileNamedShader(L"pes_browmap_ps.hlsl", "ps_5_0")) { if (g_dev.dev) g_dev.dev->CreatePixelShader(bb->GetBufferPointer(), bb->GetBufferSize(), nullptr, &s_bmPS); bb->Release(); }
    if (vb && pb && g_dev.dev) {
        if (SUCCEEDED(g_dev.dev->CreateVertexShader(vb->GetBufferPointer(), vb->GetBufferSize(), nullptr, &s_vs)) &&
            SUCCEEDED(g_dev.dev->CreatePixelShader(pb->GetBufferPointer(), pb->GetBufferSize(), nullptr, &s_ps))) s_shadersOk = true;
    }
    if (vb) vb->Release(); if (pb) pb->Release();
    if (!s_samp && g_dev.dev) {
        D3D11_SAMPLER_DESC sd{}; sd.Filter = D3D11_FILTER_MIN_MAG_MIP_LINEAR; sd.AddressU = sd.AddressV = sd.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP; sd.MaxLOD = D3D11_FLOAT32_MAX;
        g_dev.dev->CreateSamplerState(&sd, &s_samp);
    }
    if (!s_shadersOk) Log("facegen: no se pudieron compilar los shaders del generador (ver errores arriba)");
    else Log("facegen: generador compilado (shaders\\pes_facegen_ps.hlsl)");
    return s_shadersOk;
}

static bool MakeTarget(UINT w, UINT h, ID3D11Texture2D** tex, ID3D11RenderTargetView** rtv, ID3D11ShaderResourceView** srv) {
    D3D11_TEXTURE2D_DESC d{}; d.Width = w; d.Height = h; d.MipLevels = 0; d.ArraySize = 1; d.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    d.SampleDesc.Count = 1; d.Usage = D3D11_USAGE_DEFAULT; d.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE; d.MiscFlags = D3D11_RESOURCE_MISC_GENERATE_MIPS;
    if (FAILED(g_dev.dev->CreateTexture2D(&d, nullptr, tex))) return false;
    if (FAILED(g_dev.dev->CreateRenderTargetView(*tex, nullptr, rtv))) return false;
    if (FAILED(g_dev.dev->CreateShaderResourceView(*tex, nullptr, srv))) return false;
    return true;
}

// (08/11 y, Agustin: "que estos datos de hebras por jugador se guarden junto con la cara para ahorrar trabajo al cargar" y "asegurate
// de que se guarden correctamente") CACHE EN DISCO de los mapas de cada cara (A / B quinta textura, C mapa de pelo, D mapa de la ceja):
// PES21FX\hebras\<cara>_<version>_<a|b|c|d>.dds. La version es la huella de los dos shaders que los generan (pes_facegen_ps,
// pes_browmap_ps): si cambia un shader, los archivos viejos se ignoran solos y se vuelven a generar. Se guardan en un .tmp, se revisa
// el archivo escrito (cabecera DDS, ancho, alto y tamano) y recien ahi se renombra al nombre final; al cargar se revisa que las medidas
// coincidan con la cara. z416 = 1 usa la cache (0 = siempre generar)
static std::wstring FaceCacheVersion() {
    static std::wstring v; static bool done = false;
    if (done) return v; done = true;
    uint64_t h = 1469598103934665603ull;
    for (const wchar_t* f : { L"pes_facegen_ps.hlsl", L"pes_browmap_ps.hlsl" }) { std::string src;
        { std::ifstream in(g_cfg.baseDir + L"shaders\\" + f, std::ios::binary); if (!in) { v.clear(); return v; } src.assign(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>()); }
        for (unsigned char ch : src) { h ^= ch; h *= 1099511628211ull; } }
    wchar_t b[20]; swprintf(b, 20, L"%08x", (unsigned)(h ^ (h >> 32))); v = b; return v;
}
// (12/11, Agustin: "que se guarden los mapas con sider ... en una carpeta content") la cache va a la carpeta content de Sider:
// <juego>\<carpeta de Sider>\content\PES21FX-hebras\ (la de Sider se busca como la carpeta del juego que tiene sider.ini y content;
// primero "Dream Patch Sider"). Es solo una carpeta que lee la DLL: no hace falta ningun cpk.root en sider.ini. Sin Sider, PES21FX\hebras.
// Al cargar se busca primero en content y despues en PES21FX\hebras (lo ya guardado antes sigue sirviendo).
static bool DirExists(const std::wstring& p) { DWORD a = GetFileAttributesW(p.c_str()); return a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY); }
static const std::wstring& FaceCacheDir() {
    static std::wstring d; static bool done = false;
    if (done) return d; done = true;
    std::wstring base = g_cfg.baseDir; while (!base.empty() && (base.back() == L'\\' || base.back() == L'/')) base.pop_back();
    size_t sl = base.find_last_of(L"\\/"); std::wstring game = sl == std::wstring::npos ? std::wstring() : base.substr(0, sl + 1);
    std::wstring content;
    if (!game.empty()) {
        if (DirExists(game + L"Dream Patch Sider\\content") && GetFileAttributesW((game + L"Dream Patch Sider\\sider.ini").c_str()) != INVALID_FILE_ATTRIBUTES) content = game + L"Dream Patch Sider\\content\\";
        else { WIN32_FIND_DATAW fd; HANDLE h = FindFirstFileW((game + L"*").c_str(), &fd);
            if (h != INVALID_HANDLE_VALUE) { do { if (!(fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || fd.cFileName[0] == L'.') continue;
                std::wstring sd = game + fd.cFileName + L"\\";
                if (DirExists(sd + L"content") && GetFileAttributesW((sd + L"sider.ini").c_str()) != INVALID_FILE_ATTRIBUTES) { content = sd + L"content\\"; break; }
            } while (FindNextFileW(h, &fd)); FindClose(h); } }
    }
    if (!content.empty()) { d = content + L"PES21FX-hebras\\"; CreateDirectoryW(d.c_str(), nullptr); if (!DirExists(d)) d.clear(); }
    if (d.empty()) d = g_cfg.baseDir + L"hebras\\";
    Log("hebras: los mapas de las caras se guardan en %ls", d.c_str());
    return d;
}
static std::wstring FaceCacheName(const std::string& id, wchar_t k) { return std::wstring(id.begin(), id.end()) + L"_" + FaceCacheVersion() + L"_" + k + L".dds"; }
static std::wstring FaceCachePath(const std::string& id, wchar_t k) { return FaceCacheDir() + FaceCacheName(id, k); }
static std::wstring FaceCacheOldPath(const std::string& id, wchar_t k) { return g_cfg.baseDir + L"hebras\\" + FaceCacheName(id, k); }
static bool FaceCacheCheckFile(const std::wstring& p, UINT w, UINT h) {   // cabecera DDS + medidas + tamano completo del mip 0
    FILE* f = _wfopen(p.c_str(), L"rb"); if (!f) return false;
    uint32_t hd[32] = {}; size_t n = fread(hd, 4, 32, f); fseek(f, 0, SEEK_END); long sz = ftell(f); fclose(f);
    return n == 32 && hd[0] == 0x20534444u && hd[3] == h && hd[4] == w && sz >= (long)(128 + (size_t)w * h * 4);
}
// (24/12 q6o44g, Agustin: "hay como un tiron cuando cargo la cara de Messi de cerca") Los 4 mapas de una cara de 2048 son 52 MB sin comprimir y se
// leian, subian y achicaban (mips) de una en el hilo del juego. Ahora un hilo de prioridad baja los lee, calcula los mips en el procesador (promedio de
// 2 x 2, lo mismo que GenerateMips) y crea las texturas ya completas; el juego solo las toma cuando estan. Mientras tanto la cara sigue "pendiente", como
// siempre lo estuvo en sus primeros cuadros.
static bool CacheRutas(const std::string& id, UINT w, UINT h, std::wstring p[4], UINT ws[4], UINT hs[4]) {
    if (id.empty() || g_cfg.live[416][2] < 0.5f || FaceCacheVersion().empty()) return false;
    const wchar_t ks[4] = { L'a', L'b', L'c', L'd' };
    for (int i = 0; i < 4; i++) {
        ws[i] = i < 3 ? w : std::max(w / 2, 64u); hs[i] = i < 3 ? h : std::max(h / 2, 64u);
        p[i] = FaceCachePath(id, ks[i]);
        if (!FaceCacheCheckFile(p[i], ws[i], hs[i])) p[i] = FaceCacheOldPath(id, ks[i]);   // (12/11) lo guardado antes en PES21FX\\hebras
        if (!FaceCacheCheckFile(p[i], ws[i], hs[i])) return false;
    }
    return true;
}
static ID3D11ShaderResourceView* CacheLeer(const std::wstring& p, UINT w, UINT h) {
    FILE* f = _wfopen(p.c_str(), L"rb"); if (!f) return nullptr;
    uint32_t hd[37] = {}; size_t n = fread(hd, 4, 32, f); size_t off = 128;
    const bool dx10 = n == 32 && hd[21] == 0x30315844u;
    if (dx10) { n += fread(hd + 32, 4, 5, f); off = 148; }
    // RGBA de 8 bits, que es lo que escribe FaceCacheSave: por mascaras o con cabecera DX10 (28 = R8G8B8A8_UNORM)
    if (!(dx10 ? n == 37 && hd[32] == 28 : n == 32 && hd[22] == 32 && hd[23] == 0xffu && hd[24] == 0xff00u && hd[25] == 0xff0000u)) { fclose(f); return nullptr; }
    size_t tot = 0; UINT niv = 0; for (UINT a = w, b = h;; a = std::max(a / 2, 1u), b = std::max(b / 2, 1u)) { tot += (size_t)a * b * 4; niv++; if (a == 1 && b == 1) break; }
    std::vector<uint8_t> buf(tot); fseek(f, (long)off, SEEK_SET); const bool ok = fread(buf.data(), 1, (size_t)w * h * 4, f) == (size_t)w * h * 4; fclose(f);
    if (!ok) return nullptr;
    std::vector<D3D11_SUBRESOURCE_DATA> sd(niv); uint8_t* src = buf.data(); UINT sw = w, sh = h;
    for (UINT k = 0; k < niv; k++) {
        sd[k] = { src, sw * 4, 0 }; if (k + 1 == niv) break;
        uint8_t* dst = src + (size_t)sw * sh * 4; const UINT dw = std::max(sw / 2, 1u), dh = std::max(sh / 2, 1u); const UINT dx = sw > 1 ? 4 : 0, dy = sh > 1 ? sw * 4 : 0;
        for (UINT y = 0; y < dh; y++) { const uint8_t* q = src + (size_t)(sh > 1 ? y * 2 : 0) * sw * 4; uint8_t* o = dst + (size_t)y * dw * 4;
            for (UINT x = 0; x < dw; x++, o += 4, q += sw > 1 ? 8 : 4) for (int c = 0; c < 4; c++) o[c] = (uint8_t)((q[c] + q[c + dx] + q[c + dy] + q[c + dx + dy] + 2) >> 2); }
        src = dst; sw = dw; sh = dh;
    }
    D3D11_TEXTURE2D_DESC d{}; d.Width = w; d.Height = h; d.MipLevels = niv; d.ArraySize = 1; d.Format = DXGI_FORMAT_R8G8B8A8_UNORM; d.SampleDesc.Count = 1; d.Usage = D3D11_USAGE_IMMUTABLE; d.BindFlags = D3D11_BIND_SHADER_RESOURCE;
    ID3D11Texture2D* t = nullptr; ID3D11ShaderResourceView* v = nullptr;
    if (SUCCEEDED(g_dev.dev->CreateTexture2D(&d, sd.data(), &t))) { if (FAILED(g_dev.dev->CreateShaderResourceView(t, nullptr, &v))) v = nullptr; t->Release(); }
    return v;
}
static std::shared_ptr<CargaCara> CacheEnHilo(const std::string& id, UINT w, UINT h) {   // nullptr = no hay mapas guardados que sirvan
    struct Pedido { std::wstring p[4]; UINT ws[4], hs[4]; }; auto pd = std::make_shared<Pedido>();
    if (!CacheRutas(id, w, h, pd->p, pd->ws, pd->hs)) return nullptr;
    auto j = std::make_shared<CargaCara>();
    std::thread([pd, j] {
        SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_BELOW_NORMAL);
        const double t0 = Now(); bool ok = true;
        for (int i = 0; i < 4 && ok; i++) ok = (j->v[i] = CacheLeer(pd->p[i], pd->ws[i], pd->hs[i])) != nullptr;
        if (!ok) for (auto*& v : j->v) if (v) { v->Release(); v = nullptr; }
        j->ms = (Now() - t0) * 1000.0; j->st.store(ok ? 1 : 2);
    }).detach();
    return j;
}
static std::vector<FaceReq> s_espera;   // caras con la huella o los mapas en camino (solo el hilo de Present)
// adelanta una cara en espera; true = ya se puede armar (con r.job listo o para generarla)
static bool FaceReqAvanzar(ID3D11DeviceContext* c, FaceReq& r) {
    r.cuadros++;
    if (r.fase == 0) { r.t0 = Now(); ID3D11Resource* res = nullptr; r.in[1]->GetResource(&res); const bool ok = res && HuellaPedir(c, res, r.hc); if (res) res->Release(); if (!ok) return true; r.fase = 1; return false; }
    if (r.fase == 1) { if (!HuellaLeer(c, r.hc, r.cuadros > 30, r.id)) return false; SkinOwnGet(r.id); /* que sus mapas propios vayan entrando a la vez */ r.job = CacheEnHilo(r.id, r.w, r.h); if (!r.job) return true; r.fase = 2; return false; }
    return r.job->st.load() != 0;
}
static std::vector<std::string> s_saveQ;   // (12/11) caras generadas que faltan guardar en PES21FX\hebras
static void FaceCacheSave(ID3D11DeviceContext* c, const FaceEntry& e) {
    if (e.id.empty() || g_cfg.live[416][2] < 0.5f || FaceCacheVersion().empty() || !e.a || !e.b || !e.c || !e.d) return;
    CreateDirectoryW(FaceCacheDir().c_str(), nullptr);
    const wchar_t ks[4] = { L'a', L'b', L'c', L'd' }; ID3D11ShaderResourceView* v[4] = { e.a, e.b, e.c, e.d };
    int good = 0;
    for (int i = 0; i < 4; i++) {
        ID3D11Resource* r = nullptr; v[i]->GetResource(&r); if (!r) continue;
        D3D11_TEXTURE2D_DESC d{}; ((ID3D11Texture2D*)r)->GetDesc(&d);
        std::wstring fin = FaceCachePath(e.id, ks[i]), tmp = fin + L".tmp";
        HRESULT hr = DirectX::SaveDDSTextureToFile(c, r, tmp.c_str()); r->Release();
        if (SUCCEEDED(hr) && FaceCacheCheckFile(tmp, d.Width, d.Height) && MoveFileExW(tmp.c_str(), fin.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) good++;
        else { DeleteFileW(tmp.c_str()); Log("hebras: cara %s: el mapa %c NO se guardo bien (0x%08X): se vuelve a generar la proxima vez", e.id.c_str(), (char)ks[i], (unsigned)hr); }
    }
    if (good < 4) for (int i = 0; i < 4; i++) DeleteFileW(FaceCachePath(e.id, ks[i]).c_str());   // todo o nada: nunca una cara a medias
    else Log("hebras: cara %s: 4 mapas guardados y verificados en %ls (version %ls)", e.id.c_str(), FaceCacheDir().c_str(), FaceCacheVersion().c_str());
}

// en Present, contexto inmediato: genera hasta 2 caras por cuadro
static std::atomic<int> s_browFaces{0};   // caras con hebras dibujadas en este cuadro (x77 = maximo por pantalla)
static void BrowSelPresent(); static void BrowFadeApply();
void FaceGenPresent() {
    s_browFaces.store(0);
    {   // (06/12 a4dd8m) soltar lo sacado de la cache hace 4 cuadros o mas
        const int gf = s_graveFrame.fetch_add(1) + 1;
        std::lock_guard<std::mutex> lk(s_mx);
        for (size_t i = 0; i < s_grave.size();) { if (gf - s_grave[i].first >= 4) { ReleaseEntry(s_grave[i].second); s_grave[i] = s_grave.back(); s_grave.pop_back(); } else ++i; }
    }
    BrowSelPresent();   // (12/11) caras con hebras por cercania
    BrowFadeApply();    // (12/11) aparicion de a poco: rehace el cbuffer de las caras que cambiaron
    s_hfFrame.fetch_add(1);
    { static double hfNext = 0; double t = Now(); if (t > hfNext) { hfNext = t + 10.0; int d = s_hfDraws.exchange(0); if (d > 0) Log("cejas: pasada propia del pelo: %d dibujos en 10 s", d); } }
    { double t = Now(); if (t > s_stNext) { s_stNext = t + 10.0;
        if (s_stLook.load() > 0 || g_stFaceDraws.load() > 0) Log("facegen: 10 s: %d consultas, %d con texturas, %d pendientes, %d sin t1, %d en cache, %d dibujos de hebras | PS cara: %d dibujos, %d con regla, %d con t23, %d con t26, %d diferidos", s_stLook.load(), s_stHit.load(), s_stPend.load(), s_stNoIn.load(), (int)s_cache.size(), s_stDraw.load(), g_stFaceDraws.load(), g_stFaceRule.load(), g_stFaceT23.load(), g_stFaceT26.load(), g_stFaceCtxDef.load());
        s_stLook = 0; s_stHit = 0; s_stPend = 0; s_stNoIn = 0; s_stDraw = 0; g_stFaceDraws = 0; g_stFaceRule = 0; g_stFaceT23 = 0; g_stFaceT26 = 0; g_stFaceCtxDef = 0; } }
    if (!g_dev.dev || !g_dev.imm) return;
    // PES21FX_hair.ini recargado: tipo y parametros nuevos para cada cara ya generada (aca, en el hilo de Present)
    { static int seenGen = 0; int g = s_hairGen.load();
      if (g != seenGen) { seenGen = g; std::lock_guard<std::mutex> lk(s_mx);
        for (auto& kv : s_cache) { FaceEntry& fe = kv.second; if (!fe.hairCB) continue;
            const HairType* ht = HairTypeFor(fe.id, &fe.type);
            if (ht) { HairCB cb = MakeHairCB(*ht, fe.userMap, fe.id); g_dev.imm->UpdateSubresource(fe.hairCB, 0, nullptr, &cb, 0, 0); fe.hairGen = g; } } } }
    // (04/11) cejas por jugador: cada 30 cuadros, si una sola cara tuvo hebras es el "jugador actual"; al cambiar, los sliders
    // z77 / w77 toman sus valores; si el usuario los mueve, se aplican en vivo a su cbuffer
    // (04/11 i, Agustin: "un slider para el color", las cejas de Messi son del color de la barba) + fila 367 = color de ceja del
    // jugador: x mezcla (0 = color pintado de la cara, 1 = el elegido), y / z / w = rojo / verde / azul
    { static int frames = 0; static BrowVals last;
      auto cur6 = []() { return BrowVals{ g_cfg.live[77][2], g_cfg.live[77][3], g_cfg.live[367][0], g_cfg.live[367][1], g_cfg.live[367][2], g_cfg.live[367][3],
          g_cfg.live[369][0], g_cfg.live[369][1], g_cfg.live[369][2], g_cfg.live[369][3], g_cfg.live[370][0], g_cfg.live[370][1], g_cfg.live[370][2], g_cfg.live[370][3] }; };   // (06/11) w370 distancia a la piel   // (04/11 m) y370 elevacion, z370 grosor   // (04/11 l) 369 contraluz, x370 hebras extra
      std::string cur;
      { std::lock_guard<std::mutex> lk(s_browMx);
        if (++frames >= 30) { frames = 0; std::string nc = s_browSeen.size() == 1 ? *s_browSeen.begin() : std::string(); s_browSeen.clear();
            if (nc != s_browCur) { s_browCur = nc;
                if (!nc.empty()) { BrowVals v = BrowDefault(); v[3] = g_cfg.live[367][1]; v[4] = g_cfg.live[367][2]; v[5] = g_cfg.live[367][3]; v[7] = g_cfg.live[369][1]; v[8] = g_cfg.live[369][2]; v[9] = g_cfg.live[369][3];   // sin guardar: sin mezcla, el tono queda el ultimo elegido
                    auto it = s_browLive.find(nc);
                    if (it != s_browLive.end()) v = it->second;
                    else { auto jt = g_cfg.hair.browFace.find(BLower(nc)); if (jt != g_cfg.hair.browFace.end() && jt->second.size() >= 6) v = jt->second; }
                    BrowPad(v);
                    g_cfg.live[77][2] = v[0]; g_cfg.live[77][3] = v[1]; g_cfg.live[367][0] = v[2]; g_cfg.live[367][1] = v[3]; g_cfg.live[367][2] = v[4]; g_cfg.live[367][3] = v[5];
                    g_cfg.live[369][0] = v[6]; g_cfg.live[369][1] = v[7]; g_cfg.live[369][2] = v[8]; g_cfg.live[369][3] = v[9]; g_cfg.live[370][0] = v[10]; g_cfg.live[370][1] = v[11]; g_cfg.live[370][2] = v[12]; g_cfg.live[370][3] = v[13];
                    Log("cejas: jugador actual = cara %s (cantidad %.2f, largo %.2f, color %.2f: %.2f %.2f %.2f, contraluz %.2f: %.2f %.2f %.2f, extra %.0f, elevacion %.2f, grosor %.2f, distancia %.2f mm)", nc.c_str(), v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9], v[10], v[11], v[12], v[13]); }
                last = cur6(); } }
        cur = s_browCur; }
      // (08/11 y, Agustin: "en el modo editar que se vuelque solo si pasan unos 5 segundos") fuera del partido, la misma cara sola en
      // pantalla 5 s seguidos -> su mapa de pelo se escribe en hair\auto\<id>.png (una vez por cara y sesion; no pisa uno ya volcado).
      // w416 = 1 prende el volcado automatico
      { static std::string held; static double since = 0.0; static std::set<std::string> dumped;
        double tn = Now();
        if (cur.empty() || g_cfg.live[93][3] > 0.5f || g_cfg.live[416][3] < 0.5f) { held.clear(); }
        else if (cur != held) { held = cur; since = tn; }
        else if (tn - since >= 5.0 && !dumped.count(cur)) {
            dumped.insert(cur);
            std::wstring dir = g_cfg.baseDir + L"hair"; CreateDirectoryW(dir.c_str(), nullptr); dir += L"\\auto"; CreateDirectoryW(dir.c_str(), nullptr);
            std::wstring path = dir + L"\\" + Widen(cur) + L".png";
            if (FileExists(path)) Log("pelo: cara %s: hair\\auto\\%s.png ya existe (no se pisa)", cur.c_str(), cur.c_str());
            else { std::lock_guard<std::mutex> lk(s_mx);
                for (auto& kv : s_cache) { FaceEntry& fe = kv.second; if (fe.id != cur || !fe.c || fe.userMap) continue;
                    ID3D11Resource* res = nullptr; fe.c->GetResource(&res); if (!res) break;
                    EnsureCom();
                    HRESULT hr = DirectX::SaveWICTextureToFile(g_dev.imm, res, GUID_ContainerFormatPng, path.c_str(), nullptr, nullptr, false);
                    res->Release();
                    Log("pelo: cara %s vista 5 s en el editor: mapa de pelo volcado a hair\\auto\\%s.png (%s)", cur.c_str(), cur.c_str(), SUCCEEDED(hr) ? "ok" : "FALLO");
                    break; } }
        } }
      BrowVals now = cur6();
      if (!cur.empty() && now != last && now[0] > 0.f && now[1] > 0.f) {
          last = now;
          { std::lock_guard<std::mutex> lk(s_browMx); s_browLive[cur] = now; }
          std::lock_guard<std::mutex> lk(s_mx);
          for (auto& kv : s_cache) { FaceEntry& fe = kv.second; if (fe.id != cur || !fe.hairCB) continue;
              if (const HairType* ht = HairTypeFor(fe.id, &fe.type)) { HairCB cb = MakeHairCB(*ht, fe.userMap, fe.id); g_dev.imm->UpdateSubresource(fe.hairCB, 0, nullptr, &cb, 0, 0); } }
      } }
    // (12/11, Agustin: "que se guarden los mapas") guardado de la cache en disco de a UNA cara cada 0.5 s (cada guardado son 4 copias a
    // la CPU que esperan a la placa); la cara con mapa de pelo propio no se guarda (su mapa c no es el generado) y se vuelve a generar
    { static double nextSave = 0; double t = Now();
      if (!s_saveQ.empty() && t >= nextSave) { nextSave = t + 0.5;
        std::string id = s_saveQ.front(); s_saveQ.erase(s_saveQ.begin());
        std::lock_guard<std::mutex> lk(s_mx);
        for (auto& kv : s_cache) { const FaceEntry& fe = kv.second; if (fe.id != id) continue; if (!fe.userMap) FaceCacheSave(g_dev.imm, fe); break; } } }
    std::vector<FaceReq> todo;
    {
        std::lock_guard<std::mutex> lk(s_mx);
        const int n = (std::min)((int)s_reqs.size(), (std::max)(0, 4 - (int)s_espera.size()));
        s_espera.insert(s_espera.end(), s_reqs.begin(), s_reqs.begin() + n);
        s_reqs.erase(s_reqs.begin(), s_reqs.begin() + n);
    }
    // (24/12 q6o44g) una sola cara armada por cuadro (antes 2)
    for (size_t i = 0; i < s_espera.size();) { if (todo.empty() && FaceReqAvanzar(g_dev.imm, s_espera[i])) { todo.push_back(s_espera[i]); s_espera.erase(s_espera.begin() + i); } else i++; }
    if (todo.empty()) return;
    ID3D11DeviceContext* c = g_dev.imm;
    bool ok = EnsureShaders();
    EnsureBrowShaders();
    // --- guardar estado ---
    ID3D11RenderTargetView* oldRT[8] = {}; ID3D11DepthStencilView* oldDS = nullptr;
    c->OMGetRenderTargets(8, oldRT, &oldDS);
    UINT nvp = 1; D3D11_VIEWPORT oldVP[1] = {}; c->RSGetViewports(&nvp, oldVP); if (nvp == 0) nvp = 1;
    ID3D11VertexShader* oldVS = nullptr; ID3D11PixelShader* oldPS = nullptr; ID3D11GeometryShader* oldGS = nullptr; ID3D11HullShader* oldHS = nullptr; ID3D11DomainShader* oldDSh = nullptr;
    c->VSGetShader(&oldVS, nullptr, nullptr); c->PSGetShader(&oldPS, nullptr, nullptr); c->GSGetShader(&oldGS, nullptr, nullptr); c->HSGetShader(&oldHS, nullptr, nullptr); c->DSGetShader(&oldDSh, nullptr, nullptr);
    ID3D11ShaderResourceView* oldSRV[4] = {}; c->PSGetShaderResources(0, 4, oldSRV);
    ID3D11SamplerState* oldSamp = nullptr; c->PSGetSamplers(0, 1, &oldSamp);
    ID3D11BlendState* oldBS = nullptr; FLOAT bf[4]; UINT sm; c->OMGetBlendState(&oldBS, bf, &sm);
    ID3D11DepthStencilState* oldDSS = nullptr; UINT sref; c->OMGetDepthStencilState(&oldDSS, &sref);
    ID3D11RasterizerState* oldRS = nullptr; c->RSGetState(&oldRS);
    ID3D11InputLayout* oldIL = nullptr; c->IAGetInputLayout(&oldIL);
    D3D11_PRIMITIVE_TOPOLOGY oldTopo; c->IAGetPrimitiveTopology(&oldTopo);

    for (auto& r : todo) {
        FaceEntry e;
        if (ok) {
            ID3D11Texture2D *ta = nullptr, *tb = nullptr, *tc = nullptr, *td = nullptr; ID3D11RenderTargetView *ra = nullptr, *rb = nullptr, *rc = nullptr, *rd = nullptr;
            const std::string preId = r.id;
            const bool loaded = r.job && r.job->st.load() == 1;   // (08/11 y) mapas ya guardados de esta cara; (24/12) leidos en otro hilo
            if (loaded) { e.a = r.job->v[0]; e.b = r.job->v[1]; e.c = r.job->v[2]; e.d = r.job->v[3]; for (auto*& v : r.job->v) v = nullptr; }
            if (loaded || (MakeTarget(r.w, r.h, &ta, &ra, &e.a) && MakeTarget(r.w, r.h, &tb, &rb, &e.b) && MakeTarget(r.w, r.h, &tc, &rc, &e.c))) {
                // buffer de semillas de cejas (lo escribe el shader de cara en cada dibujo, lo lee el dibujo de hebras)
                D3D11_BUFFER_DESC bd{}; bd.ByteWidth = kSeedCount * kSeedBytes; bd.Usage = D3D11_USAGE_DEFAULT;
                bd.BindFlags = D3D11_BIND_UNORDERED_ACCESS | D3D11_BIND_SHADER_RESOURCE; bd.MiscFlags = D3D11_RESOURCE_MISC_BUFFER_STRUCTURED; bd.StructureByteStride = kSeedBytes;
                if (SUCCEEDED(g_dev.dev->CreateBuffer(&bd, nullptr, &e.seeds))) {
                    D3D11_UNORDERED_ACCESS_VIEW_DESC ud{}; ud.Format = DXGI_FORMAT_UNKNOWN; ud.ViewDimension = D3D11_UAV_DIMENSION_BUFFER; ud.Buffer.NumElements = kSeedCount;
                    g_dev.dev->CreateUnorderedAccessView(e.seeds, &ud, &e.seedsUAV);
                    D3D11_SHADER_RESOURCE_VIEW_DESC sd{}; sd.Format = DXGI_FORMAT_UNKNOWN; sd.ViewDimension = D3D11_SRV_DIMENSION_BUFFER; sd.Buffer.NumElements = kSeedCount;
                    g_dev.dev->CreateShaderResourceView(e.seeds, &sd, &e.seedsSRV);
                }
                // argumentos del dibujo indirecto: {vertices por instancia, instancias, 0, 0}; la cara los escribe (contador de semillas)
                { D3D11_BUFFER_DESC ad{}; ad.ByteWidth = 16; ad.Usage = D3D11_USAGE_DEFAULT; ad.BindFlags = D3D11_BIND_UNORDERED_ACCESS;
                  ad.MiscFlags = D3D11_RESOURCE_MISC_DRAWINDIRECT_ARGS | D3D11_RESOURCE_MISC_BUFFER_ALLOW_RAW_VIEWS;
                  if (SUCCEEDED(g_dev.dev->CreateBuffer(&ad, nullptr, &e.args))) {
                      D3D11_UNORDERED_ACCESS_VIEW_DESC au{}; au.Format = DXGI_FORMAT_R32_TYPELESS; au.ViewDimension = D3D11_UAV_DIMENSION_BUFFER; au.Buffer.NumElements = 4; au.Buffer.Flags = D3D11_BUFFER_UAV_FLAG_RAW;
                      g_dev.dev->CreateUnorderedAccessView(e.args, &au, &e.argsUAV);
                  } }
                if (!loaded) {
                ID3D11RenderTargetView* rts[3] = { ra, rb, rc };
                c->OMSetRenderTargets(3, rts, nullptr);
                D3D11_VIEWPORT vp{ 0, 0, (float)r.w, (float)r.h, 0, 1 }; c->RSSetViewports(1, &vp);
                c->VSSetShader(s_vs, nullptr, 0); c->PSSetShader(s_ps, nullptr, 0); c->GSSetShader(nullptr, nullptr, 0); c->HSSetShader(nullptr, nullptr, 0); c->DSSetShader(nullptr, nullptr, 0);
                c->PSSetShaderResources(0, 4, r.in); c->PSSetSamplers(0, 1, &s_samp);
                c->OMSetBlendState(nullptr, nullptr, 0xffffffff); c->OMSetDepthStencilState(nullptr, 0); c->RSSetState(nullptr);
                c->IASetInputLayout(nullptr); c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
                c->Draw(3, 0);
                ID3D11RenderTargetView* none[3] = {}; c->OMSetRenderTargets(3, none, nullptr);
                c->GenerateMips(e.a); c->GenerateMips(e.b); c->GenerateMips(e.c);
                // (04/11 d) mapa de la ceja (color + contorno) a la mitad de la resolucion: otra pasada con pes_browmap_ps
                if (s_bmPS && MakeTarget(std::max(r.w / 2, 64u), std::max(r.h / 2, 64u), &td, &rd, &e.d)) {
                    c->OMSetRenderTargets(1, &rd, nullptr);
                    D3D11_VIEWPORT vp2{ 0, 0, (float)std::max(r.w / 2, 64u), (float)std::max(r.h / 2, 64u), 0, 1 }; c->RSSetViewports(1, &vp2);
                    c->PSSetShader(s_bmPS, nullptr, 0);
                    c->Draw(3, 0);
                    ID3D11RenderTargetView* none1 = nullptr; c->OMSetRenderTargets(1, &none1, nullptr);
                    c->GenerateMips(e.d);
                }
                }   // !loaded
                s_generated++;
                e.w = r.w; e.h = r.h;
                // 18/10 pelo: identidad de la cara, tipo de pelo (PES21FX_hair.ini) y mapa de pelo propio (PES21FX\hair\<id>.dds)
                e.id = preId;
                if (loaded) Log("hebras: cara %s: mapas cargados de la cache (sin generar) en segundo plano: %.0f ms de lectura, %d cuadros", e.id.c_str(), r.job->ms, r.cuadros);
                else if (!e.id.empty()) s_saveQ.push_back(e.id);   // (12/11) se guarda despues, de a una cara cada medio segundo (antes 2 por cuadro al entrar al partido = tirones)
                if (!e.id.empty()) CarasHdNewFace(c, e.id, r.in);   // (04/11) caras en alta: volcar originales / buscar las reescaladas
                if (!e.id.empty()) {
                    ID3D11ShaderResourceView* usrv = LoadUserHairMap(e.id);
                    if (usrv) { if (e.c) e.c->Release(); e.c = usrv; e.userMap = true; }
                }
                const HairType* ht = HairTypeFor(e.id, &e.type);
                if (ht) {
                    HairCB cb = MakeHairCB(*ht, e.userMap, e.id);
                    D3D11_BUFFER_DESC cd{}; cd.ByteWidth = sizeof(HairCB); cd.Usage = D3D11_USAGE_DEFAULT; cd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
                    D3D11_SUBRESOURCE_DATA init{ &cb, 0, 0 };
                    g_dev.dev->CreateBuffer(&cd, &init, &e.hairCB); e.hairGen = s_hairGen.load();
                }
                Log("pelo: cara %s (%ux%u) -> tipo '%s'%s", e.id.empty() ? "?" : e.id.c_str(), r.w, r.h, e.type.c_str(), e.userMap ? ", mapa propio hair\\<id>.png" : "");
            } else { ReleaseEntry(e); e.failed = true; }
            if (ra) ra->Release(); if (rb) rb->Release(); if (rc) rc->Release(); if (rd) rd->Release(); if (ta) ta->Release(); if (tb) tb->Release(); if (tc) tc->Release(); if (td) td->Release();
        } else { e.failed = true; if (r.job) for (auto*& v : r.job->v) if (v) { v->Release(); v = nullptr; } }
        e.pending = false;
        e.lastUse = s_graveFrame.load();
        { std::lock_guard<std::mutex> lk(s_mx);
          // (06/12 a4dd8m) el juego vuelve a crear la textura de una cara (otra direccion = otra llave) y la entrada vieja de la MISMA cara
          // quedaba para siempre: 99 recargas en 10 min y facegen de 317 a 1235 MB de VRAM. Ahora la vieja se suelta (diferido)
          if (!e.id.empty() && !e.failed) for (auto jt = s_cache.begin(); jt != s_cache.end();) {
              if (jt->first != r.key && !jt->second.pending && jt->second.id == e.id && s_graveFrame.load() - jt->second.lastUse > 120) { BuryEntry(jt->second); jt = s_cache.erase(jt); } else ++jt; }
          auto it = s_cache.find(r.key); if (it != s_cache.end()) { BuryEntry(it->second); it->second = e; } else BuryEntry(e); }
        for (int i = 0; i < 4; i++) if (r.in[i]) r.in[i]->Release();
    }
    // --- restaurar estado ---
    c->OMSetRenderTargets(8, oldRT, oldDS); for (auto* v : oldRT) if (v) v->Release(); if (oldDS) oldDS->Release();
    c->RSSetViewports(nvp, oldVP);
    c->VSSetShader(oldVS, nullptr, 0); c->PSSetShader(oldPS, nullptr, 0); c->GSSetShader(oldGS, nullptr, 0); c->HSSetShader(oldHS, nullptr, 0); c->DSSetShader(oldDSh, nullptr, 0);
    if (oldVS) oldVS->Release(); if (oldPS) oldPS->Release(); if (oldGS) oldGS->Release(); if (oldHS) oldHS->Release(); if (oldDSh) oldDSh->Release();
    c->PSSetShaderResources(0, 4, oldSRV); for (auto* v : oldSRV) if (v) v->Release();
    c->PSSetSamplers(0, 1, &oldSamp); if (oldSamp) oldSamp->Release();
    c->OMSetBlendState(oldBS, bf, sm); if (oldBS) oldBS->Release();
    c->OMSetDepthStencilState(oldDSS, sref); if (oldDSS) oldDSS->Release();
    c->RSSetState(oldRS); if (oldRS) oldRS->Release();
    c->IASetInputLayout(oldIL); if (oldIL) oldIL->Release();
    c->IASetPrimitiveTopology(oldTopo);
}


std::string FaceGenOrigin(ID3D11ShaderResourceView* v) {
    if (!v) return "";
    std::lock_guard<std::mutex> lk(s_mx);
    for (auto& kv : s_cache) { FaceEntry& e = kv.second;
        if (v == e.a) return "generada: quinta textura A (cavidad/curvatura/grosor/vello) cara " + e.id;
        if (v == e.b) return "generada: quinta textura B (poros/brillo/convexidad) cara " + e.id;
        if (v == e.d) return "mapa de la ceja (color y contorno), cara " + e.id;
        if (v == e.c) return std::string(e.userMap ? "mapa de pelo PROPIO hair\\" : "mapa de pelo automatico, cara ") + e.id + (e.userMap ? ".png" : "");
        if (v == e.seedsSRV) return "semillas de cejas (buffer) cara " + e.id; }
    return "";
}

// 18/10 pelo: "Volcar mapas de pelo": escribe hair\auto\<id>.png (el mapa de pelo automatico de cada cara generada, listo para
// editar y copiar a hair\<id>.png) y hair\auto\lista.txt (id, tamano, tipo). Se llama desde el menu (Present, contexto inmediato).
int FaceGenExportHair(std::string& status) {
    if (!g_dev.imm) { status = "Sin dispositivo"; return 0; }
    std::wstring dir = g_cfg.baseDir + L"hair"; CreateDirectoryW(dir.c_str(), nullptr);
    dir += L"\\auto"; CreateDirectoryW(dir.c_str(), nullptr);
    int n = 0, fail = 0; std::string lista = "; id de cara ; tamano ; tipo asignado ; mapa propio\n";
    std::lock_guard<std::mutex> lk(s_mx);
    for (auto& kv : s_cache) {
        FaceEntry& e = kv.second; if (!e.c || e.id.empty()) continue;
        ID3D11Resource* res = nullptr; e.c->GetResource(&res); if (!res) continue;
        std::wstring path = dir + L"\\" + Widen(e.id) + L".png";
        EnsureCom();
        HRESULT hr = DirectX::SaveWICTextureToFile(g_dev.imm, res, GUID_ContainerFormatPng, path.c_str(), nullptr, nullptr, false);
        res->Release();
        if (SUCCEEDED(hr)) n++; else fail++;
        char line[256]; snprintf(line, sizeof(line), "%s ; %ux%u ; %s ; %s\n", e.id.c_str(), e.w, e.h, e.type.c_str(), e.userMap ? "si" : "no"); lista += line;
    }
    { FILE* f = _wfopen((dir + L"\\lista.txt").c_str(), L"wb"); if (f) { fwrite(lista.data(), 1, lista.size(), f); fclose(f); } }
    char buf[160]; snprintf(buf, sizeof(buf), "%d mapas de pelo en PES21FX\\hair\\auto (%d fallaron)", n, fail); status = buf;
    Log("pelo: %s", buf);
    return n;
}

// --- (04/11) cejas con hebras v2: se dibujan con el MISMO dibujo de la cara, apenas termina y antes de que la DLL devuelva
// su estado (asi siguen enlazados los huesos, los gestos esculpidos, el cbuffer de expresiones y los render targets).
// La DLL (hooks.cpp BrowStrands) llama Begin, repite el DrawIndexed original (sin pasar por los hooks) y llama End.
// v1 (18/10) usaba semillas que el PS de la cara escribia cada cuadro en un UAV: solo nacian donde la cara tenia pixeles
// (aparecian y desaparecian con la distancia) y en el editor salian cintas gigantes; por eso estaba solo en partido.
static constexpr uint64_t kVSHead = 0xfaab87ee4ef8b783ULL, kVSFaceAnim = 0x455eb97bc2c3a958ULL, kVSLash = 0x66917213728b4dc9ULL;
ID3D11GeometryShader* BrowDomGS(uint64_t vsHash) { return (vsHash == kVSLash || !s_domPS) ? nullptr : s_domGS[vsHash == kVSFaceAnim ? 1 : 0]; }   // (13/12) mapa de opacidad
ID3D11PixelShader* BrowDomPS() { return s_domPS; }
ID3D11GeometryShader* BrowAtlasGS(uint64_t vsHash) { return vsHash == kVSLash ? nullptr : s_atGS[vsHash == kVSFaceAnim ? 1 : 0]; }   // (07/11 c) hebras en el atlas de sombra
struct BrowSaved {
    ID3D11VertexShader* vs = nullptr; ID3D11PixelShader* ps = nullptr; ID3D11GeometryShader* gs = nullptr; ID3D11HullShader* hs = nullptr; ID3D11DomainShader* ds = nullptr;
    D3D11_PRIMITIVE_TOPOLOGY topo = D3D11_PRIMITIVE_TOPOLOGY_UNDEFINED; ID3D11RasterizerState* rs = nullptr;
    ID3D11DepthStencilState* dss = nullptr; UINT ref = 0;
    ID3D11Buffer* gsCB[12] = {}; ID3D11ShaderResourceView* gsT0 = nullptr; ID3D11ShaderResourceView* gsT26 = nullptr; ID3D11ShaderResourceView* gsT27 = nullptr; ID3D11ShaderResourceView* gsT120 = nullptr;
    ID3D11SamplerState* gsS0 = nullptr; ID3D11Buffer* psCB11 = nullptr; ID3D11ShaderResourceView* psT120 = nullptr;
    ID3D11ShaderResourceView* gsT23[2] = {}; ID3D11ShaderResourceView* gsT121 = nullptr;   // (04/11 e) relieve + aviso de teselacion
    ID3D11BlendState* blend = nullptr; float blendF[4] = {}; UINT blendM = 0xffffffff;   // (04/11 k) pasada de sombra
    bool shadowFwd = false, shadowSO = false;   // (08/11 v) sombra de contacto a la salida de flujo (se aplica tras la composicion)
    ID3D11DepthStencilState* strandDSS = nullptr; ID3D11DepthStencilState* shadowDSS = nullptr; ID3D11GeometryShader* strandGS = nullptr; ID3D11GeometryShader* shadowGS = nullptr;   // no se liberan (cache / globales)
};
static thread_local BrowSaved t_bs;
// (12/11, Agustin: "bajar el maximo de jugadores con hebras en pantalla a 3 y bajar la distancia") CARAS CON HEBRAS POR CERCANIA.
// Antes x77 contaba DIBUJOS en el orden en que el juego los manda: entraban las primeras 11 partes de cara del cuadro (a cualquier
// distancia; un jugador lejano le podia quitar las hebras al de adelante) y, como el mapa t44 se enlazaba antes del tope, a la
// cara que quedaba afuera se le borraba igual la ceja pintada (x382) y quedaba sin cejas. Ahora: cada dibujo de cara candidato copia
// la traslacion de su m_world (b5 del VS, bytes 112..127, lo mismo que lod.cpp) a un staging en anillo; en Present (2 cuadros despues)
// se mide la distancia real a la camara y se eligen las x77 caras MAS CERCANAS que esten a menos de y75 metros (con 10 % de ventaja
// para las que ya tenian hebras: no titilan cuando dos estan a la par). Solo esas pasan BrowWanted (hebras + borrado de la pintura) y
// sus pestanas (mismo bloque b5 del objeto en el cuadro). Sin medidas validas (camara desconocida) queda el tope por caras distintas.
static const int kSelNotes = 128, kSelRing = 8;   // (19/12) era 3: ver BrowSelPresent
static ID3D11Buffer* s_selStage[kSelRing] = {}; static int s_selW = 0; static int s_selN[kSelRing] = { -1, -1, -1, -1, -1, -1, -1, -1 };
static int s_selRead = 0, s_selAgeSum = 0, s_selBusy = 0, s_selLost = 0;   // (19/12) lectura del anillo (para el log del SSS en textura)
static std::string s_selNoteId[kSelRing][kSelNotes]; static std::atomic<int> s_selCount{0};
struct SelFace { float d = -1; int frame = -1; float p[3] = {}; };   // (09/12 esonaq) p = posicion medida (pie del modelo) para juntar las partes de una misma cabeza
static std::mutex s_selMx;
static std::unordered_map<std::string, SelFace> s_selDist;          // ultima distancia medida por cara
static std::set<std::string> s_selOn;                                // caras elegidas para este cuadro
static std::set<std::string> s_selTop;                               // las x77 mas cercanas (sin las que se estan yendo)
static std::vector<std::pair<std::string, float>> s_fadeDirty;      // caras cuyo cbuffer hay que rehacer (aparicion de a poco)
static int s_selFrame = 0, s_selValidFrame = -1000;                 // cuadro de Present y ultimo con medidas validas
// (08/12 esonaq, Agustin: "cejas con hebras desapareciendo al mover la camara, y desapareciendo todo el tiempo") log 06:38-06:52 PC:
// 20 de 20 lineas "0 de 0 cerca" y 6 con "SIN MEDIDAS". Con 30 cuadros sin medidas se pasaba al tope por orden (hebras en la primera
// cara que llegara, cerca o lejos) y al volver las medidas se apagaban: aparecer / desaparecer. Ahora la eleccion medida se mantiene
// hasta 10 s sin medidas
static const int kSelGap = 600;
static std::map<std::string, int> s_selFallback;                     // sin medidas: caras elegidas -> ultimo cuadro visto
// (06/12 a4dd8m, Agustin: "la ceja con hebras cargaba y descargaba") antes este conjunto se vaciaba en CADA Present: sin medidas, la
// cara que entraba dependia del orden de dibujo de ese cuadro y las hebras saltaban de una cara a otra. Ahora la eleccion se queda
// mientras la cara se siga dibujando (30 cuadros de gracia)
static std::map<std::pair<void*, UINT>, std::string> s_selObj[2];    // bloque b5 (buffer, primer constante) -> cara, cuadro actual y anterior
static std::atomic<int> s_lashFrameDraws{0};
static std::atomic<int> s_lashHairDraws{0};   // (07/12) pestanas con hebras 3D: tiras por cuadro
static std::atomic<int> s_browDraws{0}; static int s_browDrawsLast = 0, s_lashHairLast = 0;   // (08/12 xkjcco) dibujos de cejas con hebras del ultimo cuadro (seccion Debug)
static int BrowMaxFaces() { int n = (int)(g_cfg.live[77][0] + 0.5f); return n < 1 ? 3 : (n > 22 ? 22 : n); }
static float BrowMaxDist() { float d = g_cfg.live[75][1]; return d < 0.5f ? 5.0f : d; }
static ID3D11Buffer* SelVSCB5(ID3D11DeviceContext* c, UINT* first) {
    ID3D11Buffer* cb = nullptr; UINT num = 0; *first = 0; ID3D11DeviceContext1* c1 = nullptr;
    if (SUCCEEDED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1)) && c1) { c1->VSGetConstantBuffers1(5, 1, &cb, first, &num); c1->Release(); }
    else c->VSGetConstantBuffers(5, 1, &cb);
    return cb;
}
// (19/12 tc7k1c, Agustin: "segui mejorando el sss") la medida de distancia de cada cara (posicion del modelo en b5 -> anillo de lectura)
// estaba solo dentro de BrowPick: sin cejas con hebras (x74 = 0, o caras con cejas 3D propias como Messi 7511) nadie media y el SSS en
// textura nunca elegia una cabeza (log: "0 cabezas con cuadro valido ... caras sin distancia medida 28683"). Ahora la anotacion es
// aparte y la llaman las cejas y el SSS en textura (una vez por cara y cuadro).
static std::set<std::string> s_selNotedNow;   // caras ya anotadas en la ranura actual (bajo s_selMx)
static void SelNote(ID3D11DeviceContext* c, const std::string& id) {
    UINT first = 0; ID3D11Buffer* cb = SelVSCB5(c, &first);
    if (cb) {
        D3D11_BUFFER_DESC d; cb->GetDesc(&d); UINT off = first * 16 + 112;
        // (08/12 yu3j1e) cierre 03:38 PC en BrowSelPresent (s_selDist[id], tabla rota): las cejas se dibujan desde VARIOS hilos a la vez
        // y la anotacion (ranura w, indice, texto de la cara) se escribia sin llave mientras Present cambiaba de ranura y leia esos
        // textos. Ahora ranura + indice + texto bajo s_selMx, igual que en Present
        std::lock_guard<std::mutex> lk(s_selMx);
        int w = s_selW; int i = (s_selStage[w] && s_selNotedNow.insert(id).second) ? s_selCount.fetch_add(1) : kSelNotes;
        if (i < kSelNotes) {
            if (d.ByteWidth >= off + 16) { D3D11_BOX bx = { off, 0, 0, off + 16, 1, 1 }; c->CopySubresourceRegion(s_selStage[w], 0, (UINT)i * 16, 0, 0, cb, 0, &bx); s_selNoteId[w][i] = id; }
            else s_selNoteId[w][i].clear();
        }
        s_selObj[0][{ (void*)cb, first }] = id;
        cb->Release();
    }
}
void FaceSelNote(ID3D11DeviceContext* c, const std::string& id) { if (!id.empty()) SelNote(c, id); }
static bool BrowPick(ID3D11DeviceContext* c, const std::string& id) {
    if (g_cfg.live[75][2] > 2.5f) return true;   // diagnostico "todas" (z75 = 3): sin tope
    SelNote(c, id);
    std::lock_guard<std::mutex> lk(s_selMx);
    if (s_selFrame - s_selValidFrame <= kSelGap) return s_selOn.count(id) != 0;
    { auto it = s_selFallback.find(id); if (it != s_selFallback.end()) { it->second = s_selFrame; return true; } }   // sin medidas: las x77 caras ya elegidas
    if ((int)s_selFallback.size() >= BrowMaxFaces()) return false;
    s_selFallback[id] = s_selFrame; return true;
}
// (13/12 tc7k1c) SSS en la textura (skintex.cpp): distancia medida de una cara (vista en los ultimos 20 cuadros) y su posicion
// (19/12) maxAge: skintex deja a una cabeza que ya tiene cuadro seguir con una medida vieja (ver skintex.cpp, "se queda con su cuadro")
bool FaceSelInfo(const std::string& id, float* d, float p[3], int maxAge) {
    std::lock_guard<std::mutex> lk(s_selMx);
    auto it = s_selDist.find(id); if (it == s_selDist.end() || s_selFrame - it->second.frame > maxAge || it->second.d < 0.f) return false;
    *d = it->second.d; p[0] = it->second.p[0]; p[1] = it->second.p[1]; p[2] = it->second.p[2]; return true;
}
// (13/12 359zia) kits_hd: cuantas cabezas hay cerca y a que distancia (para el kit en 4K solo en los N jugadores mas cercanos)
int FaceHeadDists(float* out, int maxN) {
    std::lock_guard<std::mutex> lk(s_selMx);
    if (s_selFrame - s_selValidFrame > 20) return -1;
    struct Hd { float d, p[3]; }; std::vector<Hd> hs;
    for (const auto& kv : s_selDist) {
        const SelFace& f = kv.second; if (s_selValidFrame - f.frame > 20 || f.d < 0.f) continue;
        bool joined = false;
        for (auto& h : hs) { float dx = f.p[0] - h.p[0], dy = f.p[1] - h.p[1], dz = f.p[2] - h.p[2];
            if (dx * dx + dy * dy + dz * dz < 0.15f * 0.15f) { h.d = std::min(h.d, f.d); joined = true; break; } }
        if (!joined && hs.size() < 256) hs.push_back({ f.d, { f.p[0], f.p[1], f.p[2] } });
    }
    std::sort(hs.begin(), hs.end(), [](const Hd& a, const Hd& b) { return a.d < b.d; });
    int n = (int)std::min<size_t>(hs.size(), (size_t)maxN);
    for (int i = 0; i < n; i++) out[i] = hs[i].d;
    return n;
}
// pestanas: la cara del mismo objeto (bloque b5) en este cuadro o el anterior; si no se sabe de quien son, pasan (las corta el GS por
// distancia) pero nunca mas de 2 por cara elegida en el cuadro
static bool LashPick(ID3D11DeviceContext* c) {
    if (g_cfg.live[75][2] > 2.5f) return true;
    UINT first = 0; ID3D11Buffer* cb = SelVSCB5(c, &first);
    std::string id;
    if (cb) { std::lock_guard<std::mutex> lk(s_selMx); auto k = std::make_pair((void*)cb, first);
        auto it = s_selObj[0].find(k); if (it != s_selObj[0].end()) id = it->second; else { it = s_selObj[1].find(k); if (it != s_selObj[1].end()) id = it->second; } }
    if (cb) cb->Release();
    if (!id.empty()) { std::lock_guard<std::mutex> lk(s_selMx); if (s_selFrame - s_selValidFrame <= kSelGap && !s_selOn.count(id)) return false; }
    return s_lashFrameDraws.fetch_add(1) < 2 * BrowMaxFaces();
}
static void BrowSelPresent() {
    s_lashHairLast = s_lashHairDraws.load(); s_browDrawsLast = s_browDraws.exchange(0);
    s_lashFrameDraws.store(0); s_lashHairDraws.store(0);
    if (!g_dev.dev || !g_dev.imm) return;
    for (int i = 0; i < kSelRing; i++) if (!s_selStage[i]) {
        D3D11_BUFFER_DESC d = {}; d.ByteWidth = kSelNotes * 16; d.Usage = D3D11_USAGE_STAGING; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
        g_dev.dev->CreateBuffer(&d, nullptr, &s_selStage[i]); }
    std::lock_guard<std::mutex> lk(s_selMx);   // (08/12 yu3j1e) antes de cambiar de ranura (ver BrowPick)
    int w = s_selW; int n = std::min(s_selCount.exchange(0), kSelNotes);
    s_selNotedNow.clear();
    // (19/12 tc7k1c, log de Agustin 19/12: "caras sin distancia medida 1799" de 1800, con la anotacion ya separada de las cejas) con 3
    // ranuras se leia la de 2 cuadros atras y, si la placa iba mas atrasada (4060 al 94 %, el juego encola 3 cuadros), Map devolvia
    // "todavia dibujando" y la medida se TIRABA: casi nunca habia distancia. Ahora 8 ranuras: cada cuadro se prueban todas las pendientes
    // (la mas vieja primero) y la que no esta lista se vuelve a probar el cuadro siguiente; solo se tira si la placa va 7 cuadros atrasada
    s_selN[w] = n; const int nw = (w + 1) % kSelRing;
    if (s_selN[nw] > 0) s_selLost++;
    s_selN[nw] = -1; s_selW = nw;
    s_selFrame++;
    for (auto it = s_selFallback.begin(); it != s_selFallback.end();) { if (s_selFrame - it->second > 30 || (int)s_selFallback.size() > BrowMaxFaces()) it = s_selFallback.erase(it); else ++it; }
    s_selObj[1].swap(s_selObj[0]); s_selObj[0].clear();
    for (int age = kSelRing - 1; age >= 1 && g_eyeValid; age--) {
        const int rd = (nw + kSelRing - age) % kSelRing;   // age 1 = la recien cerrada (w)
        const int pending = s_selN[rd];
        if (pending <= 0 || !s_selStage[rd]) continue;
        D3D11_MAPPED_SUBRESOURCE m;
        if (FAILED(g_dev.imm->Map(s_selStage[rd], 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m))) { s_selBusy++; continue; }
        {
            const float* p = (const float*)m.pData; int good = 0;
            for (int i = 0; i < pending; i++) {
                const std::string& id = s_selNoteId[rd][i]; if (id.empty()) continue;
                // (08/12 esonaq) la traslacion de m_world es el PIE del modelo (la cara esta ~1.65 m mas arriba: en el Editar, con la camara a
                // 1 m de la cara, el pie quedaba a 2 m = afuera de y75), y el zoom cuenta: una toma de TV a 15 m con zoom ve la cara grande.
                // Distancia "a zoom normal" (60 grados, m_projection[1].y = 1.73) a la cara, la misma medida que usa el GS (ppm)
                float dx = p[i * 4] - g_eyePos[0], dy = p[i * 4 + 1] + 1.65f - g_eyePos[1], dz = p[i * 4 + 2] - g_eyePos[2];
                float d = sqrtf(dx * dx + dy * dy + dz * dz);
                if (!(d > 0.01f && d < 500.f)) continue;
                d *= 1.73f / std::max(g_projY, 0.05f);
                SelFace& f = s_selDist[id]; if (f.frame != s_selFrame) { f.d = d; f.frame = s_selFrame; } else f.d = std::min(f.d, d);
                f.p[0] = p[i * 4]; f.p[1] = p[i * 4 + 1]; f.p[2] = p[i * 4 + 2];
                good++;
            }
            g_dev.imm->Unmap(s_selStage[rd], 0);
            if (good > 0) s_selValidFrame = s_selFrame;
        }
        s_selN[rd] = -1; s_selRead++; s_selAgeSum += age;
    }
    { static int lt = 0; if (++lt >= 1800) { lt = 0;
        Log("caras, medida de distancia (30 s): %d leidas (%.1f cuadros de atraso), placa ocupada %d, tiradas %d, caras con distancia %d",
            s_selRead, s_selRead ? (float)s_selAgeSum / s_selRead : 0.f, s_selBusy, s_selLost, (int)s_selDist.size());
        s_selRead = s_selAgeSum = s_selBusy = s_selLost = 0; } }
    // elegir: vistas en los ultimos 20 cuadros, a menos de y75 m, las x77 mas cercanas (las que ya estaban, 10 % de ventaja)
    const float maxD = BrowMaxDist(); const int maxN = BrowMaxFaces();
    std::vector<std::pair<float, std::string>> cand;
    for (auto it = s_selDist.begin(); it != s_selDist.end();) {
        if (s_selFrame - it->second.frame > 600) { it = s_selDist.erase(it); continue; }
        if (s_selValidFrame - it->second.frame <= 20 && it->second.d <= maxD * (s_selTop.count(it->first) ? 1.05f : 1.0f))
            cand.push_back({ it->second.d * (s_selTop.count(it->first) ? 0.9f : 1.0f), it->first });
        ++it;
    }
    std::sort(cand.begin(), cand.end());
    // (09/12 esonaq) prueba Debug 09/12 03:02 PC (sonda.csv, "girar 25 grados"): la MISMA cabeza llega con 2-3 caras distintas (partes /
    // entradas del cache: 966b8f46d9, 4f4a2d62e4, d7c614c3bb, todas a 1.38 m en el mismo lugar). Con x77 = 1 se elegia una sola y al girar
    // el juego dibujaba la cabeza con otra: 0 dibujos de cejas con la cara "elegida" y despues la otra aparecia de a poco (0.03, 0.07...).
    // Ahora el tope x77 cuenta CABEZAS: toda cara medida a menos de 15 cm de una elegida entra con ella y arranca con su misma aparicion
    std::set<std::string> top; std::vector<const SelFace*> heads;
    for (int i = 0; i < (int)cand.size() && (int)heads.size() < maxN; i++) { top.insert(cand[i].second); heads.push_back(&s_selDist[cand[i].second]); }
    std::map<std::string, const SelFace*> joinOf;   // cara agregada -> cabeza elegida
    for (const auto& kv : s_selDist) {
        if (top.count(kv.first) || s_selValidFrame - kv.second.frame > 20) continue;
        for (const SelFace* h : heads) { float dx = kv.second.p[0] - h->p[0], dy = kv.second.p[1] - h->p[1], dz = kv.second.p[2] - h->p[2];
            if (dx * dx + dy * dy + dz * dz < 0.15f * 0.15f) { top.insert(kv.first); joinOf[kv.first] = h; break; } }
    }
    // (12/11, Agustin: "me gusta que vayan de a poco") cada cara sube o baja su parte de hebras en ~0.6 s hacia su objetivo: 1 dentro de
    // las x77 mas cercanas, bajando en el ultimo 20 % de y75 (las hebras se van de a una al alejarse), 0 afuera. Se sigue dibujando
    // mientras se va (como mucho x77 + 2 caras a la vez); la ceja pintada vuelve en la misma medida (5ce3 / ce188)
    static double lastT = 0; double tn = Now(); float dt = lastT > 0 ? (float)std::min(tn - lastT, 0.1) : 0.f; lastT = tn;
    const bool measured = s_selFrame - s_selValidFrame <= kSelGap;
    std::vector<std::pair<std::string, float>> changed;
    {   std::lock_guard<std::mutex> lf(s_fadeMx);
        for (const auto& id : top) if (!s_fadeOf.count(id)) {
            // (09/12 esonaq) una cara nueva de una cabeza que ya tenia hebras (otra parte / entrada del cache en el mismo lugar) arranca
            // con lo que lleva esa cabeza, no de 0
            float f0 = 0.f; auto me = s_selDist.find(id);
            if (me != s_selDist.end()) for (const auto& fo : s_fadeOf) { auto o = s_selDist.find(fo.first); if (o == s_selDist.end()) continue;
                float dx = o->second.p[0] - me->second.p[0], dy = o->second.p[1] - me->second.p[1], dz = o->second.p[2] - me->second.p[2];
                if (dx * dx + dy * dy + dz * dz < 0.15f * 0.15f) f0 = std::max(f0, fo.second); }
            s_fadeOf[id] = f0; }
        std::vector<std::pair<float, std::string>> leaving;
        for (auto it = s_fadeOf.begin(); it != s_fadeOf.end();) {
            float tgt = 0.f;
            if (!measured) tgt = 1.f;   // sin medidas: completas (manda el tope por orden)
            else if (top.count(it->first)) { auto dd = s_selDist.find(it->first); float d = dd != s_selDist.end() ? dd->second.d : 0.f;
                tgt = std::min(1.f, std::max(0.f, (maxD - d) / (0.2f * maxD))); }
            float f = it->second, nf = tgt > f ? std::min(tgt, f + dt / 0.6f) : std::max(tgt, f - dt / 0.6f);
            if (nf != f) { it->second = nf; changed.push_back({ it->first, nf }); }
            if (nf <= 0.f && tgt <= 0.f && !top.count(it->first)) { it = s_fadeOf.erase(it); continue; }
            if (!top.count(it->first)) leaving.push_back({ -nf, it->first });
            ++it;
        }
        std::set<std::string> on = top;   // las que se van: las de mas hebras primero, hasta 2
        std::sort(leaving.begin(), leaving.end());
        for (int i = 0; i < (int)leaving.size() && i < 2; i++) on.insert(leaving[i].second);
        s_selOn.swap(on);
    }
    s_selTop.swap(top);
    if (!changed.empty()) s_fadeDirty.insert(s_fadeDirty.end(), changed.begin(), changed.end());
    static double next = 0; double t = Now();
    if (t > next && !s_selDist.empty()) { next = t + 10.0;
        std::string ln; for (int i = 0; i < (int)cand.size() && i < 6; i++) { char b[48]; snprintf(b, sizeof b, "%s%s %.1f m", i ? ", " : "", cand[i].second.substr(0, 6).c_str(), s_selDist[cand[i].second].d); ln += b; }
        Log("cejas: caras con hebras %d de %d cerca (tope %d, hasta %.1f m)%s%s%s", (int)s_selOn.size(), (int)cand.size(), maxN, maxD,
            s_selFrame - s_selValidFrame <= kSelGap ? "" : " SIN MEDIDAS: tope por orden", ln.empty() ? "" : ": ", ln.c_str()); }
}
static void BrowFadeApply() {
    {   std::vector<std::pair<std::string, float>> dirty; { std::lock_guard<std::mutex> lk(s_selMx); dirty.swap(s_fadeDirty); }
        if (!dirty.empty() && g_dev.imm) { std::lock_guard<std::mutex> lk(s_mx);
            for (auto& kv : s_cache) { FaceEntry& fe = kv.second; if (!fe.hairCB || fe.id.empty()) continue;
                for (auto& d : dirty) if (d.first == fe.id) { if (const HairType* ht = HairTypeFor(fe.id, &fe.type)) { HairCB cb = MakeHairCB(*ht, fe.userMap, fe.id); g_dev.imm->UpdateSubresource(fe.hairCB, 0, nullptr, &cb, 0, 0); } break; } } } }
}
bool BrowWanted(ID3D11DeviceContext* c, const FaceGenExtra& ex, uint64_t vsHash) {
    if (!ex.seedMap || g_cfg.live[74][0] < 0.5f) return false;
    if (vsHash != kVSHead && vsHash != kVSFaceAnim) return false;
    // y77 = 0: como la v1, solo en partido (y24 lo pone PollMatch al ver el pasto)
    if (g_cfg.live[77][1] < 0.5f && g_cfg.live[93][3] < 0.5f) return false;
    const bool on = BrowPick(c, ex.id.empty() ? "k" + std::to_string((uintptr_t)ex.key) : ex.id);   // (12/11) solo las x77 caras mas cercanas a menos de y75 m
    if (on) s_browDraws.fetch_add(1);
    return on;
}
// (08/12 xkjcco, seccion Debug de la prueba por tema) estado de la eleccion del ultimo cuadro: medidas, candidatas, elegidas, dibujos y las
// 4 caras mas cercanas con su distancia (a zoom normal) y su parte de hebras. Lo lee pruebacompleta.cpp en Present
std::string BrowProbeText(int* onOut, int* candOut, int* drawsOut, bool* measuredOut) {
    std::lock_guard<std::mutex> lk(s_selMx);
    const bool measured = s_selFrame - s_selValidFrame <= kSelGap; const float maxD = BrowMaxDist();
    std::vector<std::pair<float, std::string>> nr;   // (no 'near': es una macro de windows.h)
    for (auto& kv : s_selDist) if (s_selFrame - kv.second.frame <= 20) nr.push_back({ kv.second.d, kv.first });
    std::sort(nr.begin(), nr.end());
    int cand = 0; for (auto& n : nr) if (n.first <= maxD) cand++;
    std::string o; char b[160];
    snprintf(b, sizeof b, "%s,%d,%d,%d,%d,%d,%d,%.2f,%d,%d,%.4f", measured ? "si" : "no", s_selFrame - s_selValidFrame, (int)nr.size(), cand, (int)s_selTop.size(), (int)s_selOn.size(),
        BrowMaxFaces(), maxD, s_browDrawsLast, s_lashHairLast, g_projY);
    o = b;
    for (int i = 0; i < 4; i++) {
        if (i < (int)nr.size()) { float f = -1.0f; { std::lock_guard<std::mutex> lf(s_fadeMx); auto it = s_fadeOf.find(nr[i].second); if (it != s_fadeOf.end()) f = it->second; }
            snprintf(b, sizeof b, ",%s,%.2f,%s,%.2f", nr[i].second.substr(0, 10).c_str(), nr[i].first, s_selOn.count(nr[i].second) ? "si" : "no", f); }
        else snprintf(b, sizeof b, ",,,,");
        o += b; }
    if (onOut) *onOut = (int)s_selOn.size(); if (candOut) *candOut = cand; if (drawsOut) *drawsOut = s_browDrawsLast; if (measuredOut) *measuredOut = measured;
    return o;
}
// (04/11 i, Agustin: "puedes darle hebras a las pestanas?") la tira de pestanas: VS 66917213 (reemplazo de expresiones) + PS del
// juego f0d74b9c; fila 368.x prende. Se repite con pes_lash_gs y el PS de las hebras (BrowStrandsBegin con vsHash = kVSLash)
bool LashWanted(ID3D11DeviceContext* c, uint64_t vsHash, uint64_t psHash) {
    if (vsHash != kVSLash || psHash != 0xf0d74b9c069f3ee3ULL) return false;
    if (Lash3DHair()) {   // (06/12 55gg2s) w562 = 2: hebras 3D (pes_lashhair_gs) con el PS de las hebras; no depende de la fila 368
        EnsureBrowShaders();
        if (!Lash3DHairReady() || !s_browPS || !s_browRS) return false;
        // (07/12) antes LashPick: con las cejas apagadas (x74 = 0) no hay medidas de caras y pasaban solo los 2 primeros dibujos de
        // pestanas del cuadro, de cualquier jugador. Ahora hasta 12 caras (24 tiras) por cuadro; el GS corta las que se ven chicas
        return s_lashHairDraws.fetch_add(1) < 24;
    }
    if (g_cfg.live[368][0] < 0.5f) return false;
    if (Lash3DOn()) return false;   // (03/12 55gg2s, Agustin: "las cejas con hebras funcionan mal") las pestanas 3D (562) reemplazan a las hebras
    if (!s_lashGS || !s_browPS) return false;   // los shaders se compilan en Present (EnsureBrowShaders)
    return LashPick(c);   // (12/11) solo las pestanas de las caras elegidas
}
bool BrowStrandsBegin(ID3D11DeviceContext* c, const FaceGenExtra* ex, uint64_t vsHash) {
    const bool lash = vsHash == kVSLash;
    if (!s_browPS || !s_browRS) return false;
    if (!lash && (!ex || !ex->seedMap || !ex->browMap)) return false;
    const bool lashHair = lash && Lash3DHair();   // (06/12 55gg2s) hebras 3D de pestanas
    ID3D11GeometryShader* gs = lash ? (lashHair ? Lash3DHairGS() : s_lashGS) : s_browGS[vsHash == kVSFaceAnim ? 1 : 0];
    if (!lash && HairFwdWanted() && s_browGSso[vsHash == kVSFaceAnim ? 1 : 0] && s_hfSO) gs = s_browGSso[vsHash == kVSFaceAnim ? 1 : 0];   // (08/11 v)
    if (!gs) return false;
    // (12/11) el tope de caras ya lo decide BrowWanted (las x77 mas cercanas); aca queda solo un tope de seguridad de dibujos por
    // cuadro (cada cara se dibuja en 1..4 partes): x77 x 6
    if (!lash && s_browFaces.fetch_add(1) >= BrowMaxFaces() * 6) return false;
    BrowSaved& s = t_bs; s = BrowSaved();
    c->VSGetShader(&s.vs, nullptr, nullptr); c->PSGetShader(&s.ps, nullptr, nullptr); c->GSGetShader(&s.gs, nullptr, nullptr); c->HSGetShader(&s.hs, nullptr, nullptr); c->DSGetShader(&s.ds, nullptr, nullptr);
    c->IAGetPrimitiveTopology(&s.topo); c->RSGetState(&s.rs); c->OMGetDepthStencilState(&s.dss, &s.ref);
    c->GSGetConstantBuffers(0, 12, s.gsCB); c->GSGetShaderResources(0, 1, &s.gsT0); c->GSGetShaderResources(26, 1, &s.gsT26); c->GSGetShaderResources(27, 1, &s.gsT27); c->GSGetShaderResources(120, 1, &s.gsT120);
    c->GSGetSamplers(0, 1, &s.gsS0); c->PSGetConstantBuffers(11, 1, &s.psCB11); c->PSGetShaderResources(120, 1, &s.psT120);
    c->GSGetShaderResources(23, 2, s.gsT23); c->GSGetShaderResources(121, 1, &s.gsT121);
    // profundidad: la cara se dibuja con "igual" (pre-pasada) y eso descartaria todas las hebras -> "menor o igual"
    // (o "mayor o igual" si el juego usa profundidad invertida), escribiendo profundidad
    D3D11_DEPTH_STENCIL_DESC dd{};
    if (s.dss) s.dss->GetDesc(&dd); else { dd.DepthEnable = TRUE; dd.StencilEnable = FALSE; }
    D3D11_COMPARISON_FUNC origFunc = dd.DepthFunc;
    bool reversed;
    if (origFunc == D3D11_COMPARISON_GREATER || origFunc == D3D11_COMPARISON_GREATER_EQUAL) reversed = true;
    else if (origFunc == D3D11_COMPARISON_LESS || origFunc == D3D11_COMPARISON_LESS_EQUAL) reversed = false;
    else reversed = g_depthClearZero.load() > g_depthClearOne.load();
    dd.DepthEnable = TRUE; dd.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ALL;
    dd.DepthFunc = reversed ? D3D11_COMPARISON_GREATER_EQUAL : D3D11_COMPARISON_LESS_EQUAL;
    ID3D11DepthStencilState* useDSS = nullptr;
    {   // (08/11) cache por descripcion (statecache.cpp): antes se soltaba y se recreaba cada vez que el stencil del juego cambiaba entre caras
        useDSS = CachedDSS(dd);
        D3D11_DEPTH_STENCIL_DESC dn = dd; dn.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ZERO;   // (04/11 k) sombra: prueba sin escribir
        t_bs.shadowDSS = CachedDSS(dn);
    }
    static std::atomic<int> s_logged{0};
    static std::atomic<int> s_lashLogged{0};
    if (lashHair) Lash3DHairNote();
    else if (lash) { if (s_lashLogged.fetch_add(1) < 2) Log("pestanas: dibujo de hebras sobre la tira (%u indices)", ex ? ex->browCount : 0u); }
    else if (s_logged.fetch_add(1) < 2) Log("cejas v2: primer dibujo de hebras (VS %s, profundidad del juego func %d, %s, cara %s)", vsHash == kVSFaceAnim ? "455eb97b" : "faab87ee", (int)origFunc, reversed ? "invertida" : "normal", ex->id.empty() ? "?" : ex->id.c_str());
    // el VS (reemplazo del mod) queda como esta: sus salidas son la entrada del GS. Teselacion fuera (el GS va despues del VS).
    c->HSSetShader(nullptr, nullptr, 0); c->DSSetShader(nullptr, nullptr, 0);
    c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    c->GSSetShader(gs, nullptr, 0); c->PSSetShader(s_browPS, nullptr, 0);
    ID3D11Buffer* b2 = nullptr; c->VSGetConstantBuffers(2, 1, &b2); c->GSSetConstantBuffers(2, 1, &b2); if (b2) b2->Release();
    if (!lash && ex->hairCB) { c->GSSetConstantBuffers(11, 1, &ex->hairCB); c->PSSetConstantBuffers(11, 1, &ex->hairCB); }
    else if (lash) { ID3D11Buffer* nb = nullptr; c->PSSetConstantBuffers(11, 1, &nb); }   // sin tipo de pelo: valores por defecto del PS
    ID3D11ShaderResourceView* t0 = nullptr; c->PSGetShaderResources(0, 1, &t0); c->GSSetShaderResources(0, 1, &t0); if (t0) t0->Release();
    // (13/12 68b8mw) hebras v3: t26 = perfil de la textura de pestanas original de esta cara (lash3d.cpp; nullptr = el GS la lee directo)
    ID3D11ShaderResourceView* hm = lash ? (lashHair ? Lash3DProfileFor(c, t0) : nullptr) : ex->seedMap; c->GSSetShaderResources(26, 1, &hm);
    ID3D11ShaderResourceView* bm = lash ? nullptr : ex->browMap; c->GSSetShaderResources(27, 1, &bm);
    ID3D11ShaderResourceView* prm = g_dev.paramSRV; c->GSSetShaderResources(120, 1, &prm); c->PSSetShaderResources(120, 1, &prm);
    { ID3D11SamplerState* sm = lashHair ? Lash3DAtlasSampler() : s_samp; c->GSSetSamplers(0, 1, &sm); }   // (06/12) lineal con borde fijo (la raiz se busca arriba de la banda)
    // (04/11 e, Agustin: "las cejas no salen desde el modelo del rostro o se ven separadas") si este dibujo de la cara esta teselado
    // (hay DS puesto), el GS repite el corrimiento del DS en la raiz: t121 = parametros (solo como aviso "teselado"), t23 / t24 =
    // las texturas del relieve que la teselacion le dio al DS. Sin teselacion t121 queda vacio y la raiz va sobre el triangulo.
    {
        ID3D11ShaderResourceView* rel[2] = {}; ID3D11ShaderResourceView* on = nullptr;
        if (s.ds) { c->DSGetShaderResources(23, 2, rel); on = g_dev.paramSRV; }
        // (04/11 m) teselacion por jugador: los multiplicadores de esta cara (b10 del DS) tambien al GS (gsCB 0..11 se restaura en End)
        { ID3D11Buffer* pb = nullptr; if (s.ds) c->DSGetConstantBuffers(10, 1, &pb); c->GSSetConstantBuffers(10, 1, &pb); if (pb) pb->Release(); }
        c->GSSetShaderResources(23, 2, rel); c->GSSetShaderResources(121, 1, &on);
        for (auto* r : rel) if (r) r->Release();
    }
    c->RSSetState(s_browRS);   // sin culling (cintas vistas de ambos lados)
    if (useDSS) c->OMSetDepthStencilState(useDSS, s.ref);
    s.strandDSS = useDSS; s.strandGS = gs;
    s.shadowGS = lashHair ? Lash3DHairShGS() : s_shGS[lash ? 2 : (vsHash == kVSFaceAnim ? 1 : 0)];
    if (!lash && HairFwdWanted() && HairFwdActive() && s_hfSO2 && s_hsPS && s_shGSso[vsHash == kVSFaceAnim ? 1 : 0]) { s.shadowGS = s_shGSso[vsHash == kVSFaceAnim ? 1 : 0]; s.shadowFwd = true; }   // (08/11 v)
    c->OMGetBlendState(&s.blend, s.blendF, &s.blendM);
    s_stDraw++;
    if (!lash && !ex->id.empty()) { std::lock_guard<std::mutex> lk(s_browMx); s_browSeen.insert(ex->id); }
    return true;
}
// (04/11 k) pasada de sombra de contacto (entre Begin y el dibujo de las hebras): GS en modo sombra, PS multiplicativo, sin
// escribir profundidad; la luz principal (b0 del PS de la cara / pestanas: m_dominantLightDir) tambien va al GS
bool BrowShadowOn(ID3D11DeviceContext* c) {
    BrowSaved& s = t_bs;
    if (!s.shadowGS || !s_shPS || !s_shBlend || !s.shadowDSS) return false;
    ID3D11Buffer* b0 = nullptr; c->PSGetConstantBuffers(0, 1, &b0); if (!b0) return false;
    c->GSSetConstantBuffers(0, 1, &b0); b0->Release();
    c->GSSetShader(s.shadowGS, nullptr, 0); c->PSSetShader(s_shPS, nullptr, 0);
    float bf[4] = { 1, 1, 1, 1 }; c->OMSetBlendState(s_shBlend, bf, 0xffffffff);
    c->OMSetDepthStencilState(s.shadowDSS, s.ref);
    s.shadowSO = false;
    if (s.shadowFwd) {   // (08/11 v) vista principal: solo a la salida de flujo (sin PS: el G-buffer no se toca); si no, como antes
        D3D11_VIEWPORT vp{}; UINT n = 1; c->RSGetViewports(&n, &vp);
        unsigned cw = s_compW.load(), ch = s_compH.load();
        if (n && VpInsideComp(vp, cw, ch)) {
            int f = s_hfFrame.load();
            UINT off = (s_hfSoFrame2.exchange(f) != f) ? 0u : (UINT)-1;
            c->SOSetTargets(1, &s_hfSO2, &off);
            c->PSSetShader(nullptr, nullptr, 0);
            s.shadowSO = true; s_hfStreamed2.store(1);
        }
    }
    return true;
}
void BrowShadowOff(ID3D11DeviceContext* c) {
    BrowSaved& s = t_bs;
    if (s.shadowSO) { ID3D11Buffer* nb = nullptr; UINT o = 0; c->SOSetTargets(1, &nb, &o); s.shadowSO = false; }
    c->GSSetShader(s.strandGS, nullptr, 0); c->PSSetShader(s_browPS, nullptr, 0);
    c->OMSetBlendState(s.blend, s.blendF, s.blendM);
    if (s.strandDSS) c->OMSetDepthStencilState(s.strandDSS, s.ref);
}
void BrowStrandsEnd(ID3D11DeviceContext* c) {
    BrowSaved& s = t_bs;
    c->OMSetBlendState(s.blend, s.blendF, s.blendM); if (s.blend) s.blend->Release();
    c->VSSetShader(s.vs, nullptr, 0); c->PSSetShader(s.ps, nullptr, 0); c->GSSetShader(s.gs, nullptr, 0); c->HSSetShader(s.hs, nullptr, 0); c->DSSetShader(s.ds, nullptr, 0);
    c->IASetPrimitiveTopology(s.topo); c->RSSetState(s.rs); c->OMSetDepthStencilState(s.dss, s.ref);
    c->GSSetConstantBuffers(0, 12, s.gsCB); c->GSSetShaderResources(0, 1, &s.gsT0); c->GSSetShaderResources(26, 1, &s.gsT26); c->GSSetShaderResources(27, 1, &s.gsT27); c->GSSetShaderResources(120, 1, &s.gsT120);
    c->GSSetSamplers(0, 1, &s.gsS0); c->PSSetConstantBuffers(11, 1, &s.psCB11); c->PSSetShaderResources(120, 1, &s.psT120);
    c->GSSetShaderResources(23, 2, s.gsT23); c->GSSetShaderResources(121, 1, &s.gsT121);
    for (auto* r : s.gsT23) if (r) r->Release(); if (s.gsT121) s.gsT121->Release();
    if (s.vs) s.vs->Release(); if (s.ps) s.ps->Release(); if (s.gs) s.gs->Release(); if (s.hs) s.hs->Release(); if (s.ds) s.ds->Release();
    if (s.rs) s.rs->Release(); if (s.dss) s.dss->Release();
    for (auto* b : s.gsCB) if (b) b->Release();
    if (s.gsT0) s.gsT0->Release(); if (s.gsT26) s.gsT26->Release(); if (s.gsT27) s.gsT27->Release(); if (s.gsT120) s.gsT120->Release(); if (s.gsS0) s.gsS0->Release();
    if (s.psCB11) s.psCB11->Release(); if (s.psT120) s.psT120->Release();
    s = BrowSaved();
}

// (08/11 y) hebras v3: 1) el dibujo de la cara solo deja las raices (sin rasterizar); 2) DrawAuto de las raices con el GS por hebra
bool BrowV3Roots(ID3D11DeviceContext* c, uint64_t vsHash) {
    BrowSaved& s = t_bs;
    if (true || g_cfg.live[416][0] < 0.5f || vsHash == kVSLash || !s.strandGS) return false;   // (06/12 a4dd8m) v3 APAGADA (salida de flujo + DrawAuto, TDR 11-12/11)
    ID3D11GeometryShader* rg = s_v3RootGS[vsHash == kVSFaceAnim ? 1 : 0];
    if (!rg || !s_v3GS || !s_v3VS || !s_v3IL || !s_v3Roots) return false;
    c->GSSetShader(rg, nullptr, 0);
    UINT off = 0; c->SOSetTargets(1, &s_v3Roots, &off);
    { static std::atomic<int> lg{0}; if (lg.fetch_add(1) < 2) Log("cejas: hebras v3: primer dibujo de raices (VS %s)", vsHash == kVSFaceAnim ? "455eb97b" : "faab87ee"); }
    return true;
}
void BrowV3Strands(ID3D11DeviceContext* c) {
    BrowSaved& s = t_bs;
    { ID3D11Buffer* nb = nullptr; UINT o = 0; c->SOSetTargets(1, &nb, &o); }
    ID3D11InputLayout* oIL = nullptr; c->IAGetInputLayout(&oIL);
    ID3D11Buffer* oVB = nullptr; UINT oStr = 0, oOff = 0; c->IAGetVertexBuffers(0, 1, &oVB, &oStr, &oOff);
    D3D11_PRIMITIVE_TOPOLOGY oTopo; c->IAGetPrimitiveTopology(&oTopo);
    ID3D11VertexShader* oVS = nullptr; c->VSGetShader(&oVS, nullptr, nullptr);
    ID3D11GeometryShader* keep = s.strandGS;
    c->IASetInputLayout(s_v3IL); UINT st = kV3Stride, of = 0; c->IASetVertexBuffers(0, 1, &s_v3Roots, &st, &of);
    c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_POINTLIST);
    c->VSSetShader(s_v3VS, nullptr, 0);
    c->PSSetShader(s_browPS, nullptr, 0);
    bool so = false;
    if (HairFwdWanted() && s_v3GSso) { s.strandGS = s_v3GSso; so = BrowSOOn(c); }
    // (08/11 z) cobertura real: si la pasada propia viene dibujando (y tiene su PS alfa), las hebras van SOLO al flujo (no al G-buffer)
    // (08/11 z3) modo mixto: la hebra se dibuja igual en el G-buffer (s_v3GSso) y la pasada le agrega el borde con mezcla
    const bool cov = so && g_cfg.live[425][0] > 0.5f && s_hfcPS && s_hfcBlend && s_hfT9.load() && HairFwdActive();
    if (cov) s_hfCovFrame.store(s_hfFrame.load());
    c->GSSetShader(so ? s_v3GSso : s_v3GS, nullptr, 0);
    { static std::atomic<int> lg{0}; if (cov && lg.fetch_add(1) < 1) Log("cejas: hebras v3 modo mixto (G-buffer + borde semitransparente %.2f px, opacidad %.2f)", g_cfg.live[425][1], g_cfg.live[425][2]); }
    c->DrawAuto();
    if (so) BrowSOOff(c);
    s.strandGS = keep;
    c->IASetInputLayout(oIL); c->IASetVertexBuffers(0, 1, &oVB, &oStr, &oOff); c->IASetPrimitiveTopology(oTopo);
    c->VSSetShader(oVS, nullptr, 0); c->GSSetShader(keep, nullptr, 0);
    if (oIL) oIL->Release(); if (oVB) oVB->Release(); if (oVS) oVS->Release();
    { static std::atomic<int> lg{0}; if (lg.fetch_add(1) < 2) Log("cejas: hebras v3: primer dibujo de hebras (pasada propia %s)", so ? "si" : "no"); }
}
// vista principal: viewport dentro de la composicion y de al menos 40 % de su ancho y alto (no miniaturas ni reflejos)
static bool VpInsideComp(const D3D11_VIEWPORT& vp, unsigned cw, unsigned ch) {
    if (!cw || !ch) return false;
    return vp.TopLeftX >= -1.f && vp.TopLeftY >= -1.f && vp.TopLeftX + vp.Width <= cw * 1.03f && vp.TopLeftY + vp.Height <= ch * 1.03f
        && vp.Width >= 0.4f * cw && vp.Height >= 0.4f * ch;
}
// (08/11 v) salida de flujo de las hebras: solo alrededor del dibujo de las hebras (no de la sombra de contacto ni del atlas) y solo en
// la vista principal (mismo tamano que la composicion del cuadro anterior: no las miniaturas ni los reflejos)
bool BrowSOOn(ID3D11DeviceContext* c) {
    BrowSaved& s = t_bs;
    if (!HairFwdWanted() || !s_hfSO || !s.strandGS || (s.strandGS != s_browGSso[0] && s.strandGS != s_browGSso[1] && s.strandGS != s_v3GSso)) return false;
    D3D11_VIEWPORT vp{}; UINT n = 1; c->RSGetViewports(&n, &vp);
    unsigned cw = s_compW.load(), ch = s_compH.load();
    // (08/11 w) tolerancia del 3 % (el editor puede dibujar la cara con un viewport apenas distinto al de la composicion)
    bool okVp = n && VpInsideComp(vp, cw, ch);   // (08/11 z) el visor del editor es un viewport parcial dentro de la composicion (1650x1440 en 2560x1440)
    { static std::atomic<int> lg{0}; if (lg.fetch_add(1) < 3) Log("cejas: pasada propia: dibujo de hebras con viewport %.0fx%.0f, composicion %ux%u -> %s", n ? vp.Width : 0.f, n ? vp.Height : 0.f, cw, ch, okVp ? "a la salida de flujo" : "NO (otra vista)"); }
    if (!okVp) return false;
    int f = s_hfFrame.load();
    UINT off = (s_hfSoFrame.exchange(f) != f) ? 0u : (UINT)-1;   // la primera cara del cuadro vacia el buffer, las demas agregan
    c->SOSetTargets(1, &s_hfSO, &off);
    s_hfStreamed.store(1);
    return true;
}
void BrowSOOff(ID3D11DeviceContext* c) { ID3D11Buffer* nb = nullptr; UINT o = 0; c->SOSetTargets(1, &nb, &o); }
// (08/11 v) PASADA PROPIA DEL PELO: apenas termina la composicion diferida (PS 619b86cb, RT0 = imagen HDR, t11 profundidad, t14 mascara de
// sombra del sol, b2 escena), antes del TAA y del postprocesado
void HairFwdAfterComposition(ID3D11DeviceContext* c) {
    ID3D11RenderTargetView* rt[8] = {}; ID3D11DepthStencilView* dsv = nullptr; c->OMGetRenderTargets(8, rt, &dsv);
    UINT W = 0, H = 0;
    if (rt[0]) { ID3D11Resource* r = nullptr; rt[0]->GetResource(&r);
        if (r) { ID3D11Texture2D* t = nullptr; if (SUCCEEDED(r->QueryInterface(__uuidof(ID3D11Texture2D), (void**)&t)) && t) { D3D11_TEXTURE2D_DESC d; t->GetDesc(&d); W = d.Width; H = d.Height; t->Release(); } r->Release(); } }
    if (W > 64 && H > 64) { s_compW.store(W); s_compH.store(H); }
    { static std::atomic<int> lg{0}; if (lg.fetch_add(1) < 2) Log("cejas: pasada propia: composicion %ux%u, w382 %.2f, hebras en el flujo %d, VS %d PS %d IL %d", W, H, g_cfg.live[382][3], s_hfStreamed.load(), s_hfVS ? 1 : 0, s_hfPS ? 1 : 0, s_hfIL ? 1 : 0); }
    bool sh2 = s_hfStreamed2.exchange(0) != 0;
    bool st1 = s_hfStreamed.exchange(0) != 0;
    bool go = W > 64 && HairFwdWanted() && (st1 || sh2) && s_hfVS && s_hfPS && s_hfIL && s_hfSO && s_hfCB && s_hfBlend && s_hfDSS && s_hfSamp && s_browRS;
    ID3D11ShaderResourceView* dep = nullptr; ID3D11ShaderResourceView* shm = nullptr;
    if (go) { c->PSGetShaderResources(11, 1, &dep); c->PSGetShaderResources(14, 1, &shm); go = dep && shm;
        ID3D11ShaderResourceView* t9 = nullptr; c->PSGetShaderResources(9, 1, &t9); s_hfT9.store(t9 ? 1 : 0);   // sin t9 la cobertura se apaga sola
        { static std::atomic<int> lg{0}; if (!t9 && lg.fetch_add(1) < 1) Log("cejas: cobertura real sin luz difusa (t9) en la composicion: vuelve al G-buffer"); }
        if (t9) t9->Release(); }
    if (go) {
        // guardar
        ID3D11InputLayout* oIL = nullptr; c->IAGetInputLayout(&oIL);
        D3D11_PRIMITIVE_TOPOLOGY oTopo; c->IAGetPrimitiveTopology(&oTopo);
        ID3D11Buffer* oVB = nullptr; UINT oStr = 0, oOff = 0; c->IAGetVertexBuffers(0, 1, &oVB, &oStr, &oOff);
        ID3D11VertexShader* oVS = nullptr; ID3D11PixelShader* oPS = nullptr; ID3D11GeometryShader* oGS = nullptr; ID3D11HullShader* oHS = nullptr; ID3D11DomainShader* oDS = nullptr;
        c->VSGetShader(&oVS, nullptr, nullptr); c->PSGetShader(&oPS, nullptr, nullptr); c->GSGetShader(&oGS, nullptr, nullptr); c->HSGetShader(&oHS, nullptr, nullptr); c->DSGetShader(&oDS, nullptr, nullptr);
        ID3D11ShaderResourceView* oT30 = nullptr; ID3D11ShaderResourceView* oT120 = nullptr; c->PSGetShaderResources(30, 1, &oT30); c->PSGetShaderResources(120, 1, &oT120);
        ID3D11Buffer* oB5 = nullptr; c->PSGetConstantBuffers(5, 1, &oB5);
        ID3D11Buffer* oVB2 = nullptr; ID3D11Buffer* oVB5 = nullptr; c->VSGetConstantBuffers(2, 1, &oVB2); c->VSGetConstantBuffers(5, 1, &oVB5);
        ID3D11Buffer* psB2 = nullptr; c->PSGetConstantBuffers(2, 1, &psB2);   // (08/11 z3) la proyeccion de la escena para el VS (borde)
        ID3D11SamplerState* oS15 = nullptr; c->PSGetSamplers(15, 1, &oS15);
        ID3D11BlendState* oBl = nullptr; float oBf[4]; UINT oBm = 0; c->OMGetBlendState(&oBl, oBf, &oBm);
        ID3D11DepthStencilState* oDss = nullptr; UINT oRef = 0; c->OMGetDepthStencilState(&oDss, &oRef);
        ID3D11RasterizerState* oRS = nullptr; c->RSGetState(&oRS);
        // constantes: color de la luz del cuadro (LightCB), fuerza, profundidad invertida, tamano
        // (08/11 z3) cb[8..10] = modo mixto (se prende recien para el dibujo 2: la sombra de contacto no se ensancha), borde px, opacidad
        float cb[12] = { 1.f, 1.f, 1.f, g_cfg.live[382][3], 0.f, (float)W, (float)H, 0.f, 0.f, g_cfg.live[425][1], g_cfg.live[425][2], 0.f };
        { std::vector<float> L; if (NamedCBRead("LightCB", L) && L.size() >= 8) { cb[0] = L[4]; cb[1] = L[5]; cb[2] = L[6]; cb[7] = 1.f; } }
        cb[4] = g_depthClearZero.load() > g_depthClearOne.load() ? 1.f : 0.f;
        c->UpdateSubresource(s_hfCB, 0, nullptr, cb, 0, 0);
        // dibujar
        c->OMSetRenderTargets(1, &rt[0], nullptr);
        c->IASetInputLayout(s_hfIL); c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        UINT st = kHfStride, of = 0; c->IASetVertexBuffers(0, 1, &s_hfSO, &st, &of);
        c->VSSetShader(s_hfVS, nullptr, 0); c->GSSetShader(nullptr, nullptr, 0); c->HSSetShader(nullptr, nullptr, 0); c->DSSetShader(nullptr, nullptr, 0);
        c->PSSetShader(s_hfPS, nullptr, 0);
        { ID3D11ShaderResourceView* hs = HeadShadowSRV(); c->PSSetShaderResources(30, 1, &hs); }
        { ID3D11ShaderResourceView* prm = g_dev.paramSRV; c->PSSetShaderResources(120, 1, &prm); }
        c->PSSetConstantBuffers(5, 1, &s_hfCB); c->PSSetSamplers(15, 1, &s_hfSamp);
        c->VSSetConstantBuffers(5, 1, &s_hfCB); c->VSSetConstantBuffers(2, 1, &psB2);
        float bf[4] = { 0, 0, 0, 0 }; c->OMSetBlendState(s_hfBlend, bf, 0xffffffff);
        c->OMSetDepthStencilState(s_hfDSS, 0); c->RSSetState(s_browRS);
        if (sh2 && s_hsPS && s_hsBlend && s_hfSO2) {   // 1) sombra de contacto de los pelos sobre la piel (multiplica, solo luz directa)
            c->IASetVertexBuffers(0, 1, &s_hfSO2, &st, &of);
            c->PSSetShader(s_hsPS, nullptr, 0); c->OMSetBlendState(s_hsBlend, bf, 0xffffffff);
            c->DrawAuto();
            UINT z = 0; c->SOSetTargets(1, &s_hfSO2, &z); ID3D11Buffer* nb = nullptr; c->SOSetTargets(1, &nb, &z);
            c->IASetVertexBuffers(0, 1, &s_hfSO, &st, &of); c->PSSetShader(s_hfPS, nullptr, 0); c->OMSetBlendState(s_hfBlend, bf, 0xffffffff);
        }
        if (st1) {   // 2) las hebras con su luz de pelo (suma; o con cobertura real y mezcla alfa si este cuadro van solo aca)
            const bool cov = s_hfCovFrame.load() == s_hfFrame.load() && s_hfcPS && s_hfcBlend && psB2;
            if (cov) { cb[8] = 1.f; c->UpdateSubresource(s_hfCB, 0, nullptr, cb, 0, 0);
                c->PSSetShader(s_hfcPS, nullptr, 0); c->OMSetBlendState(s_hfcBlend, bf, 0xffffffff); }
            c->DrawAuto(); }
        s_hfDraws++; s_hfLastDraw.store(Now());
        { static std::atomic<int> lg{0}; if (lg.fetch_add(1) < 1) Log("cejas: pasada propia del pelo: primer dibujo (%ux%u)", W, H); }
        // vaciar la salida de flujo para el cuadro siguiente
        { UINT z = 0; c->SOSetTargets(1, &s_hfSO, &z); ID3D11Buffer* nb = nullptr; c->SOSetTargets(1, &nb, &z); }
        // devolver
        c->OMSetRenderTargets(8, rt, dsv);
        c->IASetInputLayout(oIL); c->IASetPrimitiveTopology(oTopo); c->IASetVertexBuffers(0, 1, &oVB, &oStr, &oOff);
        c->VSSetShader(oVS, nullptr, 0); c->PSSetShader(oPS, nullptr, 0); c->GSSetShader(oGS, nullptr, 0); c->HSSetShader(oHS, nullptr, 0); c->DSSetShader(oDS, nullptr, 0);
        c->PSSetShaderResources(30, 1, &oT30); c->PSSetShaderResources(120, 1, &oT120); c->PSSetConstantBuffers(5, 1, &oB5); c->PSSetSamplers(15, 1, &oS15);
        c->VSSetConstantBuffers(2, 1, &oVB2); c->VSSetConstantBuffers(5, 1, &oVB5);
        if (oVB2) oVB2->Release(); if (oVB5) oVB5->Release(); if (psB2) psB2->Release();
        c->OMSetBlendState(oBl, oBf, oBm); c->OMSetDepthStencilState(oDss, oRef); c->RSSetState(oRS);
        if (oIL) oIL->Release(); if (oVB) oVB->Release(); if (oVS) oVS->Release(); if (oPS) oPS->Release(); if (oGS) oGS->Release(); if (oHS) oHS->Release(); if (oDS) oDS->Release();
        if (oT30) oT30->Release(); if (oT120) oT120->Release(); if (oB5) oB5->Release(); if (oS15) oS15->Release();
        if (oBl) oBl->Release(); if (oDss) oDss->Release(); if (oRS) oRS->Release();
    }
    if (dep) dep->Release(); if (shm) shm->Release();
    for (auto* r : rt) if (r) r->Release(); if (dsv) dsv->Release();
}

// (04/11) "Guardar cejas de este jugador": escribe [cejas_cara] <id> = cantidad, largo en PES21FX_hair.ini (reemplaza la linea si ya estaba)
std::string BrowSaveCurrent() {
    std::string cur; { std::lock_guard<std::mutex> lk(s_browMx); cur = s_browCur; }
    if (cur.empty()) return "Cejas: no hay un jugador solo en pantalla (abri el editor con un jugador de cerca)";
    float c = g_cfg.live[77][2], l = g_cfg.live[77][3];
    const float* K = g_cfg.live[367];   // (04/11 i) color: mezcla, r, g, b
    const float* B = g_cfg.live[369]; float X = g_cfg.live[370][0], E = g_cfg.live[370][1], G = g_cfg.live[370][2], D = g_cfg.live[370][3];   // (04/11 l) contraluz: mezcla, r, g, b; hebras extra
    const std::wstring path = g_cfg.baseDir + L"PES21FX_hair.ini";
    std::vector<std::string> lines; { std::ifstream f(path); std::string ln; while (std::getline(f, ln)) { if (!ln.empty() && ln.back() == '\r') ln.pop_back(); lines.push_back(ln); } }
    char val[256]; snprintf(val, sizeof(val), "%s = %.2f, %.2f, %.2f, %.3f, %.3f, %.3f, %.2f, %.3f, %.3f, %.3f, %.0f, %.2f, %.2f, %.2f", cur.c_str(), c, l, K[0], K[1], K[2], K[3], B[0], B[1], B[2], B[3], X, E, G, D);
    int sec = -1, end = (int)lines.size(), hit = -1;
    for (int i = 0; i < (int)lines.size(); i++) {
        std::string t = BLower(BTrim(lines[i]));
        if (!t.empty() && t[0] == '[') { if (sec >= 0 && end == (int)lines.size()) end = i; if (t.rfind("[cejas_cara]", 0) == 0) { sec = i; end = (int)lines.size(); } continue; }
        if (sec >= 0 && i < end) { size_t eq = t.find('='); if (eq != std::string::npos && BTrim(t.substr(0, eq)) == BLower(cur)) hit = i; }
    }
    if (hit >= 0) lines[hit] = val;
    else if (sec >= 0) { int at = end; while (at > sec + 1 && BTrim(lines[at - 1]).empty()) at--; lines.insert(lines.begin() + at, val); }
    else { lines.push_back(""); lines.push_back("[cejas_cara]"); lines.push_back("; (04/11) cejas por jugador: id = cantidad, largo, mezcla de color, rojo, verde, azul, mezcla contraluz, rojo, verde, azul, hebras extra, elevacion, grosor, distancia a la piel mm (los escribe el menu Cejas con hebras > Guardar)"); lines.push_back(val); }
    { std::ofstream f(path, std::ios::binary | std::ios::trunc); if (!f) return "Cejas: no se pudo escribir PES21FX_hair.ini";
      for (auto& ln : lines) f << ln << "\r\n"; }
    { std::lock_guard<std::mutex> lk(g_cfgMutex); g_cfg.hair.browFace[BLower(cur)] = { c, l, K[0], K[1], K[2], K[3], B[0], B[1], B[2], B[3], X, E, G }; }
    Log("cejas: guardado jugador %s: cantidad %.2f, largo %.2f, color %.2f: %.3f %.3f %.3f", cur.c_str(), c, l, K[0], K[1], K[2], K[3]);
    char msg[240]; snprintf(msg, sizeof(msg), "Cejas guardadas para la cara %s: cantidad %.2f, largo %.2f, color %.0f %%, contraluz %.0f %%, +%.0f hebras", cur.c_str(), c, l, K[0] * 100.f, B[0] * 100.f, X);
    return msg;
}

// (20/12) prueba Debug "SSS y piel": medida de distancia de las caras en la ventana de 30 s en curso
int FaceDistHud(FaceHud* out, int max) {   // caras con distancia medida en los ultimos 30 cuadros (posicion del pie del modelo)
    std::lock_guard<std::mutex> lk(s_selMx); int n = 0;
    for (auto& kv : s_selDist) { if (n >= max) break; if (s_selFrame - kv.second.frame > 30 || kv.second.d < 0) continue;
        FaceHud& f = out[n++]; snprintf(f.id, sizeof f.id, "%s", kv.first.c_str()); f.d = kv.second.d; f.p[0] = kv.second.p[0]; f.p[1] = kv.second.p[1]; f.p[2] = kv.second.p[2]; }
    return n;
}
std::string FaceDistProbeText() {
    char b[200];
    snprintf(b, sizeof b, "medidas leidas %d (%.1f cuadros de atraso), placa ocupada %d, tiradas %d, caras con distancia %d", s_selRead, s_selRead ? (float)s_selAgeSum / s_selRead : 0.f, s_selBusy, s_selLost, (int)s_selDist.size());
    return b;
}

} // namespace fx
