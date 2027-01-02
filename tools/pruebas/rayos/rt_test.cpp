// PES21 FX (22/12 tc7k1c) - PRUEBA DE LOS RAYOS SIN EL JUEGO (Agustin: "busques compares y encuentres errores antes de instalar algo en mi pc").
// Usa el rtshadow.cpp de verdad con una escena que imita como dibuja el PES: contextos diferidos (sombras en una lista, G-buffer en otra, sol
// en otra), VS de sombra que hace m_projection x m_viewWorld con la vista de la LUZ adentro, el mismo b2 reescrito para cada cascada, jugadores
// que se mueven y camara que se mueve. Compara la mascara pixel por pixel con un trazado hecho en la CPU contra los mismos triangulos.
// Corre con la placa de software de Windows (WARP), o con la real si el segundo argumento es "placa". Sale 0 si todo da bien.
#include "core.h"
#include <d3d11_1.h>
#include <dxgi1_4.h>
#include <d3dcompiler.h>
#include <cstdarg>
#include <cstdio>
#include <cmath>
#include <algorithm>
#include <string>
#include <vector>
#include <functional>
#include <numeric>

namespace fx {
Config g_cfg; std::mutex g_cfgMutex; DeviceState g_dev; UINT g_bbW = 0, g_bbH = 0;
static int s_present = 1; static FILE* s_logF = nullptr;
int PresentNo() { return s_present; }
int GpuZoneBegin(ID3D11DeviceContext*, int) { return -1; } void GpuZoneEnd(ID3D11DeviceContext*, int) {}
static double s_clock = 0;   // reloj de mentira a 30 cuadros por segundo: lo que depende del tiempo (la memoria de la luz de ambiente) corre como en el juego
double Now() { return s_clock; }
double Real() { static LARGE_INTEGER f, z; LARGE_INTEGER t; if (!f.QuadPart) { QueryPerformanceFrequency(&f); QueryPerformanceCounter(&z); } QueryPerformanceCounter(&t); return (double)(t.QuadPart - z.QuadPart) / (double)f.QuadPart; }
void Log(const char* fmt, ...) { char b[4096]; va_list a; va_start(a, fmt); vsnprintf(b, sizeof b, fmt, a); va_end(a); printf("%s\n", b); fflush(stdout); if (s_logF) { fprintf(s_logF, "%s\n", b); fflush(s_logF); } }
bool EstadioOn() { return false; }   // (24/12) el estadio tiene su prueba aparte (tools/pruebas/estadio)
static std::wstring s_shDir;
ID3DBlob* CompileNamedShader(const wchar_t* file, const char* profile) {
    ID3DBlob* b = nullptr; ID3DBlob* e = nullptr; HRESULT hr = D3DCompileFromFile((s_shDir + L"\\" + file).c_str(), nullptr, D3D_COMPILE_STANDARD_FILE_INCLUDE, "main", profile, D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &b, &e);
    if (e) { Log("%ls: %s", file, (const char*)e->GetBufferPointer()); e->Release(); } return SUCCEEDED(hr) ? b : nullptr;
}
}
using namespace fx;

struct V3 { float x, y, z; };
static V3 operator+(V3 a, V3 b) { return { a.x + b.x, a.y + b.y, a.z + b.z }; } static V3 operator-(V3 a, V3 b) { return { a.x - b.x, a.y - b.y, a.z - b.z }; } static V3 operator*(V3 a, float s) { return { a.x * s, a.y * s, a.z * s }; }
static float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; } static V3 cross(V3 a, V3 b) { return { a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x }; } static V3 norm(V3 a) { return a * (1.0f / sqrtf(dot(a, a))); }
struct M4 { float m[16]; };   // filas (fila j en m[4 j ..]), como los cbuffers del juego
static M4 mul(const M4& a, const M4& b) { M4 r{}; for (int i = 0; i < 4; i++) for (int j = 0; j < 4; j++) for (int k = 0; k < 4; k++) r.m[i * 4 + j] += a.m[i * 4 + k] * b.m[k * 4 + j]; return r; }
static M4 ident() { M4 r{}; r.m[0] = r.m[5] = r.m[10] = r.m[15] = 1; return r; }
static M4 rowsView(V3 X, V3 Y, V3 Z, V3 o) { M4 r{}; const V3 a[3] = { X, Y, Z }; for (int i = 0; i < 3; i++) { r.m[i * 4] = a[i].x; r.m[i * 4 + 1] = a[i].y; r.m[i * 4 + 2] = a[i].z; r.m[i * 4 + 3] = -dot(a[i], o); } r.m[15] = 1; return r; }
static void inv4(const M4& a, double out[16]) { double A[4][8]; for (int i = 0; i < 4; i++) for (int j = 0; j < 8; j++) A[i][j] = j < 4 ? a.m[i * 4 + j] : (j - 4 == i);
    for (int c = 0; c < 4; c++) { int p = c; for (int r = c; r < 4; r++) if (fabs(A[r][c]) > fabs(A[p][c])) p = r; std::swap_ranges(A[c], A[c] + 8, A[p]); const double d = A[c][c]; for (int j = 0; j < 8; j++) A[c][j] /= d; for (int r = 0; r < 4; r++) if (r != c) { const double f = A[r][c]; for (int j = 0; j < 8; j++) A[r][j] -= f * A[c][j]; } }
    for (int i = 0; i < 4; i++) for (int j = 0; j < 4; j++) out[i * 4 + j] = A[i][j + 4]; }
#define HR(x) do { HRESULT h_ = (x); if (FAILED(h_)) { Log("ERROR %s:%d %s 0x%08x", __FILE__, __LINE__, #x, (unsigned)h_); exit(2); } } while (0)

static const char* kShVS = R"(
cbuffer S : register(b2) { float4 s[30]; }; cbuffer O : register(b5) { float4 o[4]; }; cbuffer B : register(b6) { float4 b[3]; };
float4 main(float4 p : POSITION) : SV_Position { float4 q = float4(dot(p, b[0]), dot(p, b[1]), dot(p, b[2]), 1); float4 r = float4(dot(q, o[0]), dot(q, o[1]), dot(q, o[2]), dot(q, o[3])); return float4(dot(r, s[4]), dot(r, s[5]), dot(r, s[6]), dot(r, s[7])); })";
static const char* kShVS1 = R"(
cbuffer S : register(b2) { float4 s[30]; }; cbuffer O : register(b5) { float4 o[4]; }; cbuffer B : register(b6) { float4 b[3]; }; struct V { float2 t : TEXCOORD0; float4 p : SV_Position; };
V main(float4 p : POSITION) { V v; float4 q = float4(dot(p, b[0]), dot(p, b[1]), dot(p, b[2]), 1); float4 r = float4(dot(q, o[0]), dot(q, o[1]), dot(q, o[2]), dot(q, o[3])); v.t = p.xy; v.p = float4(dot(r, s[4]), dot(r, s[5]), dot(r, s[6]), dot(r, s[7])); return v; })";
static const char* kGbVS = R"(
cbuffer S : register(b2) { float4 s[30]; }; cbuffer O : register(b5) { float4 o[4]; }; cbuffer B : register(b6) { float4 b[3]; };
struct V { float4 p : SV_Position; float3 w : W; }; V main(float4 p : POSITION) { V v; float4 q = float4(dot(p, b[0]), dot(p, b[1]), dot(p, b[2]), 1); float4 r = float4(dot(q, o[0]), dot(q, o[1]), dot(q, o[2]), 1); v.w = r.xyz; v.p = float4(dot(r, s[0]), dot(r, s[1]), dot(r, s[2]), dot(r, s[3])); return v; })";
static const char* kGbPS = R"(
struct V { float4 p : SV_Position; float3 w : W; }; struct R { float4 a : SV_Target0, b : SV_Target1, c : SV_Target2; }; cbuffer A : register(b0) { float4 body; float4 ground; };
R main(V v) { R r; r.a = float4(v.w, 1); r.b = float4(normalize(cross(ddx(v.w), ddy(v.w))), 1); r.c = v.w.y > 0.02 ? body : ground; return r; })";
static const char* kSunVS = "float4 main(uint id : SV_VertexID) : SV_Position { float2 p = float2((id << 1) & 2, id & 2); return float4(p * float2(2, -2) + float2(-1, 1), 0, 1); }";
// lo que hace la composicion 619b con t65 (pes_rtamb.hlsli de verdad), a resolucion entera
static const char* kAmbPS = "#include \"pes_rtamb.hlsli\"\nTexture2D<float4> dz : register(t0); cbuffer K : register(b0) { float4 prm; }; float4 main(float4 p : SV_Position) : SV_Target { return PESRtAmbAt(dz, prm, (uint2)p.xy); }";
static const char* kSunPS = "Texture2D<float> d : register(t2); Texture2D<float2> m : register(t64); float4 main(float4 p : SV_Position) : SV_Target { const float2 v = m.Load(int3(p.xy, 0)); return float4(v.x, d.Load(int3(p.xy, 0)), v.y, 1); }";
static ID3DBlob* comp(const char* src, const char* prof) { ID3DBlob* b = nullptr; ID3DBlob* e = nullptr; HRESULT hr = D3DCompile(src, strlen(src), nullptr, nullptr, nullptr, "main", prof, 0, 0, &b, &e); if (e) Log("%s", (const char*)e->GetBufferPointer()); if (FAILED(hr)) exit(2); return b; }

// ---- personas: capsulas (torso, cabeza, brazos, piernas), cada una una malla con su indice
struct Part { UINT start, count; std::vector<V3> v; std::vector<UINT> ix; V3 c; float rad; };
static std::vector<V3> g_v; static std::vector<UINT> g_i; static std::vector<Part> g_parts;
static void capsule(V3 a, V3 b, float r, int seg) {
    Part p; const V3 d = norm(b - a), s = norm(cross(d, fabsf(d.y) < 0.9f ? V3{ 0, 1, 0 } : V3{ 1, 0, 0 })), t = cross(d, s); const int rings = seg;
    for (int j = 0; j <= rings; j++) { const float u = (float)j / rings, ph = (u - 0.5f) * 3.14159265f; const V3 c = ph < 0 ? a : b; for (int i = 0; i <= seg; i++) { const float th = 6.2831853f * i / seg; p.v.push_back(c + d * (r * sinf(ph)) + s * (r * cosf(ph) * cosf(th)) + t * (r * cosf(ph) * sinf(th))); } }
    for (int j = 0; j < rings; j++) for (int i = 0; i < seg; i++) { const UINT k = j * (seg + 1) + i; const UINT q[6] = { k, k + 1, k + seg + 1, k + 1, k + seg + 2, k + seg + 1 }; for (UINT x : q) p.ix.push_back(x); }
    p.start = (UINT)g_i.size(); p.count = (UINT)p.ix.size(); const UINT base = (UINT)g_v.size(); for (auto& x : p.v) g_v.push_back(x); for (UINT x : p.ix) g_i.push_back(base + x);
    p.c = (a + b) * 0.5f; p.rad = r + 0.5f * sqrtf(dot(b - a, b - a)); g_parts.push_back(std::move(p));
}
struct Person { V3 pos; float yaw; };
static M4 worldOf(const Person& p) { M4 r = ident(); const float c = cosf(p.yaw), s = sinf(p.yaw); r.m[0] = c; r.m[2] = s; r.m[8] = -s; r.m[10] = c; r.m[3] = p.pos.x; r.m[7] = p.pos.y; r.m[11] = p.pos.z; return r; }

static ID3D11Device* D; static ID3D11DeviceContext* I;
static ID3D11Buffer *g_vb, *g_ib, *g_b2sh, *g_b2gb, *g_b5, *g_groundVB; static std::vector<ID3D11Buffer*> g_bones;
static ID3D11VertexShader *g_shVS, *g_shVS1, *g_gbVS, *g_sunVS; static ID3D11PixelShader *g_gbPS, *g_sunPS; static ID3D11InputLayout* g_il;
static ID3D11DepthStencilView* g_shDSV; static ID3D11RasterizerState* g_rs; static ID3D11DepthStencilState* g_dssW; static ID3D11DepthStencilState* g_dssR;
static ID3D11Texture2D* g_depth; static ID3D11DepthStencilView* g_depthDSV; static ID3D11DepthStencilView* g_depthRO; static ID3D11ShaderResourceView* g_depthSRV; static ID3D11RenderTargetView* g_rt[5]; static ID3D11Texture2D* g_rtT[5]; static ID3D11ShaderResourceView* g_albSRV; static ID3D11Buffer *g_albCB, *g_ambCB; static ID3D11PixelShader* g_ambPS; static float g_alb[8] = { 0.22f, 0.20f, 0.18f, 1, 0.22f, 0.20f, 0.18f, 1 };
static UINT W = 0, H = 0;
static void mkBuf(ID3D11Buffer** b, UINT n, UINT bind, const void* d, bool dyn) { D3D11_BUFFER_DESC bd{}; bd.ByteWidth = n; bd.BindFlags = bind; bd.Usage = dyn ? D3D11_USAGE_DYNAMIC : D3D11_USAGE_DEFAULT; bd.CPUAccessFlags = dyn ? D3D11_CPU_ACCESS_WRITE : 0; D3D11_SUBRESOURCE_DATA sd{}; sd.pSysMem = d; HR(D->CreateBuffer(&bd, d ? &sd : nullptr, b)); }
static void put(ID3D11DeviceContext* c, ID3D11Buffer* b, const void* d, size_t n) { D3D11_MAPPED_SUBRESOURCE m; HR(c->Map(b, 0, D3D11_MAP_WRITE_DISCARD, 0, &m)); memcpy(m.pData, d, n); c->Unmap(b, 0); }
static void screen(UINT w, UINT h) {
    W = w; H = h; D3D11_TEXTURE2D_DESC td{}; td.Width = w; td.Height = h; td.MipLevels = td.ArraySize = 1; td.SampleDesc.Count = 1; td.Format = DXGI_FORMAT_R32G8X24_TYPELESS; td.BindFlags = D3D11_BIND_DEPTH_STENCIL | D3D11_BIND_SHADER_RESOURCE;
    HR(D->CreateTexture2D(&td, nullptr, &g_depth)); D3D11_DEPTH_STENCIL_VIEW_DESC dd{}; dd.Format = DXGI_FORMAT_D32_FLOAT_S8X24_UINT; dd.ViewDimension = D3D11_DSV_DIMENSION_TEXTURE2D; HR(D->CreateDepthStencilView(g_depth, &dd, &g_depthDSV)); dd.Flags = D3D11_DSV_READ_ONLY_DEPTH; HR(D->CreateDepthStencilView(g_depth, &dd, &g_depthRO));
    D3D11_SHADER_RESOURCE_VIEW_DESC sv{}; sv.Format = DXGI_FORMAT_R32_FLOAT_X8X24_TYPELESS; sv.ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2D; sv.Texture2D.MipLevels = 1; HR(D->CreateShaderResourceView(g_depth, &sv, &g_depthSRV));
    td.Format = DXGI_FORMAT_R32G32B32A32_FLOAT; td.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE; for (int i = 0; i < 5; i++) { HR(D->CreateTexture2D(&td, nullptr, &g_rtT[i])); HR(D->CreateRenderTargetView(g_rtT[i], nullptr, &g_rt[i])); }
    HR(D->CreateShaderResourceView(g_rtT[2], nullptr, &g_albSRV));
}
static std::vector<float> readTex(ID3D11Texture2D* t) { D3D11_TEXTURE2D_DESC d; t->GetDesc(&d); D3D11_TEXTURE2D_DESC s = d; s.Usage = D3D11_USAGE_STAGING; s.BindFlags = 0; s.CPUAccessFlags = D3D11_CPU_ACCESS_READ; s.MiscFlags = 0; ID3D11Texture2D* st; HR(D->CreateTexture2D(&s, nullptr, &st)); I->CopyResource(st, t); D3D11_MAPPED_SUBRESOURCE m; HR(I->Map(st, 0, D3D11_MAP_READ, 0, &m)); std::vector<float> o((size_t)d.Width * d.Height * 4); for (UINT y = 0; y < d.Height; y++) memcpy(&o[(size_t)y * d.Width * 4], (char*)m.pData + (size_t)y * m.RowPitch, d.Width * 16); I->Unmap(st, 0); st->Release(); return o; }

// lo que hace hooks.cpp RtShadowTry. La mitad de las mallas usa el VS que saca TEXCOORD0 antes de la posicion, como 4ee98934 y ad793f52
static int s_lay[2] = { -1, -1 };
static void capture(ID3D11DeviceContext* c, int part, int cas) {
    if (!RtShadowCaptureOn()) return; const Part& p = g_parts[part]; RtTake t; const int what = RtShadowWant(c, 1000ull + part, cas, p.count, s_lay[part & 1], t);
    if (what & 1) { const UINT add = (UINT)-1; c->GSSetShader(t.gs, nullptr, 0); c->SOSetTargets(1, &t.so, &add); c->DrawIndexed(p.count, p.start, 0); }
    if (what & 2) { c->GSSetShader(t.gsP, nullptr, 0); c->SOSetTargets(1, &t.probe, &t.off); c->DrawIndexed(3, p.start, 0); }
    ID3D11Buffer* n = nullptr; UINT z = 0; c->SOSetTargets(1, &n, &z); c->GSSetShader(nullptr, nullptr, 0);
}
static float g_gbOff = 0; static bool g_soloCuerpo = false;   // lo que se ve, corrido de la malla de la pasada de sombras (metros); comparar solo los cuerpos
struct Cam { V3 eye, at; float fovY; D3D11_VIEWPORT vp; };
static M4 camPV(const Cam& c) { const V3 Z = norm(c.at - c.eye), X = norm(cross({ 0, 1, 0 }, Z)), Y = cross(Z, X); M4 P{}; const float n = 0.1f, f = 500.0f, s = 1.0f / tanf(c.fovY * 0.5f); P.m[0] = s * c.vp.Height / c.vp.Width; P.m[5] = s; P.m[10] = -n / (f - n); P.m[11] = n * f / (f - n); P.m[14] = 1; return mul(P, rowsView(X, Y, Z, c.eye)); }
struct Lists { ID3D11CommandList *sh, *gb, *sun; };
static ID3D11DeviceContext *cSh, *cGb, *cSun; static ID3D11ShaderResourceView* g_mask = nullptr;
static void common(ID3D11DeviceContext* c) { const UINT st = 12, z = 0; c->IASetVertexBuffers(0, 1, &g_vb, &st, &z); c->IASetIndexBuffer(g_ib, DXGI_FORMAT_R32_UINT, 0); c->IASetInputLayout(g_il); c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST); c->RSSetState(g_rs); }
static ID3D11CommandList* finish(ID3D11DeviceContext* c) { ID3D11CommandList* l = nullptr; HR(c->FinishCommandList(FALSE, &l)); RtShadowOnFinish(c, l); return l; }
// (22/12) como el juego: los huesos van cada cuadro en otro buffer de una reserva, y el orden de los jugadores cambia. Con buffers fijos y orden fijo
// la prueba daba bien y en el partido cada cuadro capturaba otras mallas
static const int kPool = 11; static ID3D11Buffer*& bonesOf(int i) { return g_bones[(i + s_present * 3 + (s_present / 4)) % kPool * 25 + i]; }
static ID3D11CommandList* recShadows(const std::vector<Person>& ps, V3 sun) {
    ID3D11DeviceContext* c = cSh; common(c); c->OMSetRenderTargets(0, nullptr, g_shDSV); c->ClearDepthStencilView(g_shDSV, D3D11_CLEAR_DEPTH, 0, 0); c->VSSetShader(g_shVS, nullptr, 0); c->PSSetShader(nullptr, nullptr, 0);
    const V3 Z = sun * -1.0f, X = norm(cross({ 0, 1, 0 }, Z)), Y = cross(Z, X);
    for (int cas = 0; cas < 3; cas++) {   // como el log: vista de la luz con traslacion propia de cada cascada, proyeccion ortografica con z invertida
        const float half = cas == 0 ? 8.0f : cas == 1 ? 25.0f : 80.0f; const M4 V = rowsView(X, Y, Z, sun * 60.0f + V3{ cas * 1.5f, 0, cas * -0.7f }); M4 P{}; P.m[0] = -1 / half; P.m[5] = -1 / half; P.m[3] = -0.0002f; P.m[10] = -1 / 200.0f; P.m[11] = 1; P.m[15] = 1;
        float b2[120] = {}; const M4 PV = mul(P, V); memcpy(b2, PV.m, 64); memcpy(b2 + 16, P.m, 64); memcpy(b2 + 32, V.m, 64); put(c, g_b2sh, b2, 480); c->VSSetConstantBuffers(2, 1, &g_b2sh);
        D3D11_VIEWPORT vp{ 0, cas * 512.0f, 512, 512, 0, 1 }; c->RSSetViewports(1, &vp);
        for (int j = 0; j < (int)ps.size(); j++) { const int i = (j * 7 + s_present) % (int)ps.size(); const M4 VW = mul(V, worldOf(ps[i])); put(c, g_b5, VW.m, 64); c->VSSetConstantBuffers(5, 1, &g_b5); c->VSSetConstantBuffers(6, 1, &bonesOf(i));
            for (int k = 0; k < (int)g_parts.size(); k++) { c->VSSetShader(k & 1 ? g_shVS1 : g_shVS, nullptr, 0); c->DrawIndexed(g_parts[k].count, g_parts[k].start, 0); capture(c, k, cas); } }
    }
    return finish(c);
}
static ID3D11CommandList* recGB(const std::vector<Person>& ps, const Cam& cam) {
    ID3D11DeviceContext* c = cGb; common(c); c->OMSetRenderTargets(3, g_rt, g_depthDSV); const float z[4] = {}; for (int i = 0; i < 3; i++) c->ClearRenderTargetView(g_rt[i], z); c->ClearDepthStencilView(g_depthDSV, D3D11_CLEAR_DEPTH | D3D11_CLEAR_STENCIL, 0, 0); c->OMSetDepthStencilState(g_dssW, 0);
    c->RSSetViewports(1, &cam.vp); c->VSSetShader(g_gbVS, nullptr, 0); c->PSSetShader(g_gbPS, nullptr, 0); float b2[120] = {}; const M4 PV = camPV(cam); memcpy(b2, PV.m, 64); put(c, g_b2gb, b2, 480); c->VSSetConstantBuffers(2, 1, &g_b2gb);
    put(c, g_albCB, g_alb, 32); c->PSSetConstantBuffers(0, 1, &g_albCB);
    RtShadowNoteScene(c); const M4 id = ident(); put(c, g_b5, id.m, 64); c->VSSetConstantBuffers(5, 1, &g_b5); c->VSSetConstantBuffers(6, 1, &g_bones[0]);
    { const UINT st = 12, o = 0; c->IASetVertexBuffers(0, 1, &g_groundVB, &st, &o); c->Draw(6, 0); c->IASetVertexBuffers(0, 1, &g_vb, &st, &o); }
    for (int i = 0; i < (int)ps.size(); i++) { M4 w = worldOf(ps[i]); w.m[3] += g_gbOff; put(c, g_b5, w.m, 64); c->VSSetConstantBuffers(5, 1, &g_b5); c->VSSetConstantBuffers(6, 1, &bonesOf(i)); for (auto& p : g_parts) c->DrawIndexed(p.count, p.start, 0); }
    return finish(c);
}
static ID3D11CommandList* recSun(const Cam& cam) {
    ID3D11DeviceContext* c = cSun; c->OMSetRenderTargets(1, &g_rt[3], g_depthRO); c->OMSetDepthStencilState(g_dssR, 0); c->RSSetViewports(1, &cam.vp); c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST); c->RSSetState(g_rs); c->VSSetShader(g_sunVS, nullptr, 0); c->PSSetShader(g_sunPS, nullptr, 0);
    c->PSSetShaderResources(2, 1, &g_depthSRV); ID3D11ShaderResourceView* m = RtShadowBeforeSun(c); g_mask = m; c->PSSetShaderResources(64, 1, &m); c->Draw(3, 0); return finish(c);
}
static void exec(ID3D11CommandList* l) { RtShadowBeforeExec(I, l); I->ExecuteCommandList(l, FALSE); l->Release(); }
static void present() { static ID3D11Query* q = nullptr; if (!q) { const D3D11_QUERY_DESC d{ D3D11_QUERY_EVENT, 0 }; HR(D->CreateQuery(&d, &q)); } I->End(q); I->Flush(); BOOL ok = FALSE; while (I->GetData(q, &ok, sizeof ok, 0) == S_FALSE) Sleep(0); s_present++; s_clock += 1.0 / 30.0; RtShadowPresent(); }   // espera a la placa: asi la prueba da siempre lo mismo

// la composicion: enlaza el albedo en t8 como el juego (asi la DLL aprende cual es) y lee la luz de ambiente
static bool compose(const Cam& cam) {
    I->PSSetShaderResources(8, 1, &g_albSRV); ID3D11ShaderResourceView* a = RtShadowAmbForComp(I); ID3D11ShaderResourceView* z = nullptr; I->PSSetShaderResources(8, 1, &z);
    const float n = 0.1f, f = 500.0f, k[4] = { 0, 0, n * f / (f - n), -n / (f - n) }, cl[4] = {}; put(I, g_ambCB, k, 16); I->ClearRenderTargetView(g_rt[4], cl); if (!a) return false;
    I->OMSetRenderTargets(1, &g_rt[4], nullptr); I->OMSetDepthStencilState(g_dssR, 0); I->RSSetViewports(1, &cam.vp); I->RSSetState(g_rs); I->IASetInputLayout(nullptr); I->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST); I->VSSetShader(g_sunVS, nullptr, 0); I->PSSetShader(g_ambPS, nullptr, 0);
    I->PSSetConstantBuffers(0, 1, &g_ambCB); I->PSSetShaderResources(0, 1, &g_depthSRV); I->PSSetShaderResources(65, 1, &a); I->Draw(3, 0);
    I->PSSetShaderResources(0, 1, &z); I->PSSetShaderResources(65, 1, &z); I->OMSetRenderTargets(0, nullptr, nullptr); return true;
}

static bool hitTri(V3 o, V3 d, V3 a, V3 b, V3 c, float& t) { const V3 e1 = b - a, e2 = c - a, p = cross(d, e2); const float det = dot(e1, p); if (fabsf(det) < 1e-12f) return false; const float id = 1 / det; const V3 s = o - a; const float u = dot(s, p) * id; if (u < 0 || u > 1) return false; const V3 q = cross(s, e1); const float v = dot(d, q) * id; if (v < 0 || u + v > 1) return false; t = dot(e2, q) * id; return t > 0; }
// distancia al primer choque (o -1) y quien tapa
static V3 g_hitN;   // normal de la cara tocada, en el mundo
static float traceCPU(const std::vector<Person>& ps, V3 o, V3 d, float tmin, int& who) { float best = -1; who = -1;
    for (int i = 0; i < (int)ps.size(); i++) { const float c = cosf(ps[i].yaw), s = sinf(ps[i].yaw); const V3 r = o - ps[i].pos; const V3 lo{ c * r.x - s * r.z, r.y, s * r.x + c * r.z }, ld{ c * d.x - s * d.z, d.y, s * d.x + c * d.z };
        for (auto& p : g_parts) { const V3 m = p.c - lo; const float b = dot(m, ld), h2 = dot(m, m) - b * b; if (h2 > p.rad * p.rad || b < -p.rad) continue;
            for (size_t k = 0; k < p.ix.size(); k += 3) { float t; if (hitTri(lo, ld, p.v[p.ix[k]], p.v[p.ix[k + 1]], p.v[p.ix[k + 2]], t) && t > tmin && (best < 0 || t < best)) { best = t; who = i; const V3 q = cross(p.v[p.ix[k + 1]] - p.v[p.ix[k]], p.v[p.ix[k + 2]] - p.v[p.ix[k]]); g_hitN = norm(V3{ c * q.x + s * q.z, q.y, -s * q.x + c * q.z }); } } } }
    return best; }
static void saveBmp(const char* name, const std::vector<unsigned char>& rgb, int w, int h) { FILE* f = fopen(name, "wb"); if (!f) return; const int row = (w * 3 + 3) & ~3; BITMAPFILEHEADER bf{}; bf.bfType = 0x4d42; bf.bfOffBits = 54; bf.bfSize = 54 + row * h; BITMAPINFOHEADER bi{}; bi.biSize = 40; bi.biWidth = w; bi.biHeight = h; bi.biPlanes = 1; bi.biBitCount = 24; fwrite(&bf, 14, 1, f); fwrite(&bi, 40, 1, f); std::vector<unsigned char> l(row); for (int y = h - 1; y >= 0; y--) { for (int x = 0; x < w; x++) for (int k = 0; k < 3; k++) l[x * 3 + k] = rgb[((size_t)y * w + x) * 3 + 2 - k]; fwrite(l.data(), 1, row, f); } fclose(f); }

static int s_bad = 0;
static void check(bool ok, const char* what, double v) { Log("  %s  %s (%.4f)", ok ? "BIEN" : "MAL ", what, v); if (!ok) s_bad++; }
// compara la mascara con la cuenta de la CPU. near = solo cuentan los choques de las personas mas cercanas (cuando no entran todas)
static void compare(const char* name, const std::vector<Person>& ps, const Cam& cam, V3 sun, int nearN, bool expectOff) {
    const auto pos = readTex(g_rtT[0]), nor = readTex(g_rtT[1]), sunRT = readTex(g_rtT[3]);
    std::vector<unsigned char> img((size_t)W * H * 3); for (size_t i = 0; i < (size_t)W * H; i++) { const float m = sunRT[i * 4]; const bool sky = pos[i * 4 + 3] < 0.5f; const V3 n{ nor[i * 4], nor[i * 4 + 1], nor[i * 4 + 2] }; const float l = sky ? 0 : fabsf(dot(n, sun)); const bool gr = pos[i * 4 + 1] < 0.04f; const float k = sky ? 0.5f : 0.15f + 0.85f * m * l; img[i * 3] = (unsigned char)(255 * k * (gr ? 0.5f : 0.95f)); img[i * 3 + 1] = (unsigned char)(255 * k * (gr ? 0.8f : 0.75f)); img[i * 3 + 2] = (unsigned char)(255 * k * (gr ? 0.4f : 0.65f)); }
    saveBmp((std::string("rayos_") + name + ".bmp").c_str(), img, W, H);
    std::vector<unsigned char> mi((size_t)W * H * 3); for (size_t i = 0; i < (size_t)W * H; i++) mi[i * 3] = mi[i * 3 + 1] = mi[i * 3 + 2] = (unsigned char)(255 * (std::clamp)(sunRT[i * 4], 0.0f, 1.0f)); saveBmp((std::string("rayos_") + name + "_mascara.bmp").c_str(), mi, W, H);
    std::vector<std::pair<float, int>> ord; for (int i = 0; i < (int)ps.size(); i++) ord.push_back({ dot(ps[i].pos - cam.eye, ps[i].pos - cam.eye), i }); std::sort(ord.begin(), ord.end());
    auto isNear = [&](int w) { for (int k = 0; k < nearN && k < (int)ord.size(); k++) if (ord[k].second == w) return true; return false; };
    int gN = 0, gShadow = 0, gLit = 0, gMiss = 0, gFalse = 0, pen = 0, bN = 0, bMiss = 0, bFalse = 0, bShadow = 0, dark = 0, cN = 0, cMiss = 0, eN = 0, eMiss = 0, cPen = 0, ePen = 0, dots = 0, dotN = 0, thin = 0; const float reach = sqrtf(ord[(std::min)(nearN, (int)ord.size()) - 1].first);
    for (UINT y = 0; y < H; y += 6) for (UINT x = 0; x < W; x += 6) { const size_t i = (size_t)y * W + x; const float m = sunRT[i * 4]; if (pos[i * 4 + 3] < 0.5f) continue; const V3 P{ pos[i * 4], pos[i * 4 + 1], pos[i * 4 + 2] };
        if (m < 0.98f) dark++; if (expectOff) continue; if (sqrtf(dot(P - cam.eye, P - cam.eye)) > 0.7f * reach && nearN < (int)ps.size()) continue;
        int who; if (P.y < 0.001f) { const float t = traceCPU(ps, P + V3{ 0, 0.004f, 0 }, sun, 0, who); gN++; if (m > 0.05f && m < 0.95f) { pen++; continue; } if (t > 0 && t < 39.0f && !isNear(who)) continue; if (t > 0 && t < 39.0f) { gShadow++; if (m > 0.5f) gMiss++; } else { gLit++; if (m < 0.5f) gFalse++; } }
        else { V3 n{ nor[i * 4], nor[i * 4 + 1], nor[i * 4 + 2] }; if (dot(n, cam.eye - P) < 0) n = n * -1.0f; const float nl = dot(n, sun);
            // (22/12) lo pegado al cuerpo (6 a 75 cm: hombro sobre el pecho, brazo sobre el torso), tambien con el sol rasante. Partido 20:48: se perdia
            if (nl > 0.12f) { int w2; const float t2 = traceCPU(ps, P + n * 0.01f, sun, 0.03f, w2); if (t2 > 0.08f && t2 < 0.75f && isNear(w2)) { if (m > 0.05f && m < 0.95f) cPen++; else { cN++; if (m > 0.5f) cMiss++; } } }
            // de espaldas al sol: lo propio lo resuelve el mapa del juego (parejo, sin puntitos ni rayas); solo cuenta otro cuerpo a mas de 70 cm
            if (nl < -0.1f && P.y > 0.05f) { int w2; const float t2 = traceCPU(ps, P, sun, 0.4f, w2); if (m > 0.05f && m < 0.95f) ePen++; else if (t2 < 0) { eN++; if (m < 0.5f) eMiss++; } else if (t2 > 0.8f && isNear(w2)) { eN++; if (m > 0.5f) eMiss++; } }
            if (nl < 0.25f || (m > 0.05f && m < 0.95f)) continue; const float t = traceCPU(ps, P + n * 0.01f, sun, 0.05f, who); bN++; if (t > 0 && !isNear(who)) continue; if (t > 0.75f && t < 39.0f) { bShadow++; if (m > 0.5f) bMiss++; } else if (t < 0 && m < 0.5f) bFalse++; } }
    Log("%s: piso %d puntos (%d en sombra, %d al sol, %d penumbra), cuerpo %d (%d en sombra)", name, gN, gShadow, gLit, pen, bN, bShadow);
    if (expectOff) { check(dark == 0, "camara abierta: mascara toda blanca (puntos oscuros)", dark); return; }
    // puntitos y rayas finas (lo que salio mal en 15796edf y 8ad8098c): un punto del cuerpo muy distinto de los dos que tiene a 2 pixeles, en x o en y. Todos los pixeles
    for (UINT y = 2; y + 2 < H; y++) for (UINT x = 2; x + 2 < W; x++) { auto at = [&](int dx, int dy, float& v) { const size_t i = ((size_t)(y + dy) * W + x + dx) * 4; v = sunRT[i]; return pos[i + 3] > 0.5f && pos[i + 1] > 0.05f; }; float c, a, b, u, d;
        if (!at(0, 0, c) || !at(-2, 0, a) || !at(2, 0, b) || !at(0, -2, u) || !at(0, 2, d)) continue; dotN++; auto odd = [&](float p, float q) { return (c - p) * (c - q) > 0 && (std::min)(fabsf(c - p), fabsf(c - q)) > 0.3f; }; if (!odd(a, b) && !odd(u, d)) continue;
        // una sombra angosta de verdad (cuello, mano, entre las piernas) no es un puntito: se pregunta a la cuenta de la CPU en ese pixel y en los 8 de al lado
        thin++; const bool dark = odd(a, b) ? c < a : c < u; bool real = false; for (int k = 0; k < 9 && !real; k++) { const size_t i = ((size_t)(y + k / 3 - 1) * W + x + k % 3 - 1) * 4; if (pos[i + 3] < 0.5f) continue; const V3 P{ pos[i], pos[i + 1], pos[i + 2] }; V3 n{ nor[i], nor[i + 1], nor[i + 2] }; if (dot(n, cam.eye - P) < 0) n = n * -1.0f;
            if (dot(n, sun) < 0.02f) continue; int w2; const float t2 = traceCPU(ps, P + n * 0.004f, sun, 0.01f, w2); real = (t2 > 0) == dark; }
        if (!real) dots++; }
    Log("  puntitos en los cuerpos: %d de %d (y %d de sombras angostas de verdad)", dots, dotN, thin - dots); check(dots <= 0.002 * dotN + 2, "cuerpo: sin puntitos ni rayas (parte)", dotN ? (double)dots / dotN : 0);
    Log("  pegado al cuerpo: %d puntos, %d sin sombra (y %d en penumbra)", cN, cMiss, cPen); if (cN > 20) check(cMiss <= 0.1 * cN + 1, "cuerpo: sombra pegada que falta", (double)cMiss / cN);
    Log("  de espaldas al sol: %d puntos, %d mal (y %d en penumbra)", eN, eMiss, ePen); if (eN > 20) check(eMiss <= 0.03 * eN + 1, "cuerpo: de espaldas al sol, parejo", (double)eMiss / eN);
    if (g_soloCuerpo) { check(cN + cPen > 20, "hay sombra pegada para comparar", cN); check(bFalse <= 0.01 * bN + 1, "ropa corrida: sombra de mas en el cuerpo", bN ? (double)bFalse / bN : 0); return; }
    check(gShadow > (strcmp(name, "camara_normal") ? 40 : 20), "hay sombra en el piso para comparar", gShadow); if (!strcmp(name, "cuerpo_a_cuerpo")) check(bShadow > 40, "hay sombra en los cuerpos para comparar", bShadow);
    check(gMiss <= 0.01 * gShadow + 1, "piso: sombra que falta", gShadow ? (double)gMiss / gShadow : 0); check(gFalse <= 0.004 * gLit + 1, "piso: sombra de mas", gLit ? (double)gFalse / gLit : 0);
    // y de la mascara: cuanto reemplaza a la sombra del juego. Pegado a una sombra trazada baja = casi todo; lejos o en el cuerpo = nada; junto a la de la cabeza = nada
    { int nearP = 0, nearBad = 0, farP = 0, farBad = 0, body = 0, headP = 0, headBad = 0; auto hit = [&](V3 P, float& h) { int who; const float t = traceCPU(ps, P + V3{ 0, 0.004f, 0 }, sun, 0, who); if (t <= 0 || t > 39.0f || !isNear(who)) return false; h = P.y + sun.y * t; return true; };
      for (UINT y = 0; y < H; y += 5) for (UINT x = 0; x < W; x += 5) { const size_t i = (size_t)y * W + x; if (pos[i * 4 + 3] < 0.5f) continue; const V3 P{ pos[i * 4], pos[i * 4 + 1], pos[i * 4 + 2] }; const float rep = sunRT[i * 4 + 2];
        if (P.y > 0.06f) { if (rep > 0.0f) body++; continue; } if (P.y > 0.001f || (sqrtf(dot(P - cam.eye, P - cam.eye)) > 0.7f * reach && nearN < (int)ps.size())) continue; float h; if (hit(P, h)) continue;
        float d0 = 9, hMax = 0, hNear = 0; for (int k = 0; k < 16; k++) for (float m = 0.02f; m < 0.30f; m += 0.02f) { const float a = k * 0.3926991f; if (hit(P + V3{ cosf(a) * m, 0, sinf(a) * m }, h)) { d0 = (std::min)(d0, m); if (m < 0.2f) hMax = (std::max)(hMax, h); if (m < 0.09f) hNear = (std::max)(hNear, h); } }
        if (d0 > 0.25f) { farP++; if (rep > 0.0f) farBad++; } else if (d0 < 0.05f && hMax < 1.2f) { nearP++; if (rep < 0.6f) nearBad++; } else if (d0 < 0.05f && hNear > 1.6f)   /* la cabeza a menos de 9 cm: ahi puede caer la sombra del pelo */ { headP++; if (rep > 0.5f) headBad++; } }
      Log("  reemplazo: %d puntos pegados a la sombra (%d mal), %d lejos (%d mal), %d junto a la cabeza (%d mal)", nearP, nearBad, farP, farBad, headP, headBad);
      check(nearP > 5 && nearBad <= 0.12 * nearP, "reemplazo: pegado a la sombra manda el rayo (parte que no)", nearP ? (double)nearBad / nearP : 1); check(farBad <= 0.002 * farP + 1, "reemplazo: lejos de la sombra no se toca el mapa", farP ? (double)farBad / farP : 0);
      check(body == 0, "reemplazo: los cuerpos no se tocan", body); check(headBad <= 0.2 * headP + 1, "reemplazo: junto a la sombra de la cabeza queda la del juego", headP ? (double)headBad / headP : 0); }
    check(bMiss <= 0.03 * bShadow + 2, "cuerpo: sombra que falta", bShadow ? (double)bMiss / bShadow : 0); check(bFalse <= 0.004 * bN + 1, "cuerpo: sombra de mas", bN ? (double)bFalse / bN : 0);
}
// (24/12, Agustin: "tiene que ser real con penumbra en las sombras mas lejanas") el borde de la sombra contra el disco del sol trazado en la CPU (150 rayos)
static float g_penE = 0; static int g_penN = 0;
static void comparePen(const char* name, const std::vector<Person>& ps, V3 sun, bool cuenta) {
    const auto pos = readTex(g_rtT[0]), nor = readTex(g_rtT[1]), sunRT = readTex(g_rtT[3]); const float size = RtSunSize() * 0.0047f; const V3 T = norm(cross(sun, { 0, 1, 0 })), B = cross(T, sun);
    std::vector<unsigned char> mi((size_t)W * H * 3); for (size_t i = 0; i < (size_t)W * H; i++) mi[i * 3] = mi[i * 3 + 1] = mi[i * 3 + 2] = (unsigned char)(255 * (std::clamp)(sunRT[i * 4], 0.0f, 1.0f)); saveBmp((std::string("rayos_") + name + ".bmp").c_str(), mi, W, H);
    for (int body = 0; body < 2; body++) { double e = 0, sg = 0, wide = 0; int n = 0, big = 0, all = 0, bigP = 0, fina = 0, ns[4] = {}; double es[4] = {}; for (UINT y = 3; y < H; y += body ? 5 : 4) for (UINT x = 3; x < W; x += body ? 5 : 4) { const size_t i = ((size_t)y * W + x) * 4; if (pos[i + 3] < 0.5f || (pos[i + 1] > 0.05f) != (body == 1) || (!body && pos[i + 1] > 0.002f)) continue; const V3 P{ pos[i], pos[i + 1], pos[i + 2] }; V3 N{ 0, 1, 0 };
            if (body) { N = { nor[i], nor[i + 1], nor[i + 2] }; if (dot(N, sun) < 0) N = N * -1.0f; if (dot(N, sun) < 0.35f) continue; } const float g = sunRT[i]; const V3 O = P + N * 0.006f; int who; float c = 0, tm = 0; int h = 0; auto ray = [&](float a, float rr) { return traceCPU(ps, O, norm(sun + (T * cosf(a) + B * sinf(a)) * (rr * size)), body ? 0.35f : 0.0f, who); };
            bool any = false, lit = false; for (int k = 0; k < 9; k++) { const float t = k ? ray(k * 0.785398f, 0.97f) : ray(0, 0); (t > 0 ? any : lit) = true; if (t > 0) tm = (std::max)(tm, t); } all++; if (!(any && lit) && (g < 0.02f || g > 0.98f)) { if ((any && g > 0.5f) || (!any && g < 0.5f)) big++; continue; } if (body && any && tm < 0.8f) continue;   /* lo pegado al cuerpo entra de a poco (reglas de la ropa) */
            { float px = 9; for (const size_t j : { i + 4, i - 4 }) if (pos[j + 3] > 0.5f) { const V3 q{ pos[j] - P.x, pos[j + 1] - P.y, pos[j + 2] - P.z }; px = (std::min)(px, sqrtf(dot(q, q))); } if (px < 1 && tm * size * 2.0f < px) { fina++; continue; } }   // penumbra mas fina que un pixel: ahi lo correcto es el borde suavizado de 1 pixel, no la cuenta de un punto
            for (int k = 0; k < 150; k++) h += ray(k * 2.3999632f, sqrtf((k + 0.5f) / 150)) <= 0; c = h / 150.0f; n++; { const int q = tm < 0.15f ? 0 : tm < 0.6f ? 1 : tm < 1.5f ? 2 : 3; ns[q]++; es[q] += fabsf(g - c); if (fabsf(g - c) > 0.3f && tm < 0.15f) bigP++; } e += fabsf(g - c); sg += g - c; wide += tm; if (fabsf(g - c) > 0.3f) big++; }
        Log("  borde en %s: %d puntos de %d en la penumbra (lo que tapa esta a %.1f m), diferencia media %.4f, corrida %.4f, muy distintos %d; mas finas que un pixel %d", body ? "los cuerpos" : "el piso", n, all, n ? wide / n : 0, n ? e / n : 0, n ? sg / n : 0, big, fina); Log("    segun a que distancia esta lo que tapa: menos de 15 cm %d puntos %.3f (muy distintos %d) | 15 a 60 cm %d, %.3f | 60 a 150 cm %d, %.3f | mas %d, %.3f", ns[0], ns[0] ? es[0] / ns[0] : 0, bigP, ns[1], ns[1] ? es[1] / ns[1] : 0, ns[2], ns[2] ? es[2] / ns[2] : 0, ns[3], ns[3] ? es[3] / ns[3] : 0);
        if (!body) { g_penE = n ? (float)(e / n) : 1; g_penN = n; } if (cuenta && n > 60) { check(e / n < (body ? 0.08 : 0.045), "borde igual al del sol real (diferencia media)", e / n); check(fabs(sg / n) < 0.03, "borde: ni mas claro ni mas oscuro", sg / n); check(big <= 0.02 * n + 2, "borde: muy distintos (parte)", (double)big / n); } }
}
// ---- luz de ambiente: la misma cuenta en la CPU con 128 rayos por punto (oclusion y sol que rebota con un albedo parejo)
static float smooth(float a, float b, float x) { const float t = (std::clamp)((x - a) / (b - a), 0.0f, 1.0f); return t * t * (3 - 2 * t); }
static void ambCPU(const std::vector<Person>& ps, V3 P, V3 N, V3 sun, float& occ, float& bounce) {
    const V3 T = norm(cross(fabsf(N.y) < 0.9f ? V3{ 0, 1, 0 } : V3{ 1, 0, 0 }, N)), B = cross(N, T); const int n = 128; occ = bounce = 0; const V3 O = P + N * 0.004f;
    for (int i = 0; i < n; i++) { const float u = (i + 0.5f) / n, st = sqrtf(u), ct = sqrtf(1 - u), a = i * 2.3999632f; const V3 d = T * (cosf(a) * st) + B * (sinf(a) * st) + N * ct; int who; const float t = traceCPU(ps, O, d, 0.003f, who);
        const float tf = P.y > 0.001f && d.y < -1e-3f ? O.y / -d.y : 9.0f; if (tf < 3.0f && (t < 0 || t > tf)) { V3 G = O + d * tf; G.y = 0.004f; const float wf = 1 - smooth(1.98f, 3.0f, tf); if (traceCPU(ps, G, sun, 0, who) > 0) bounce -= wf * sun.y * (0.15f / 0.20f) / n; continue; }   // (23/12) el pasto a la sombra de un cuerpo
        if (t < 0 || t > 3.0f) continue; const V3 H = O + d * t; if (H.y < 0) continue; const float w = 1 - smooth(1.98f, 3.0f, t); occ += w / n; V3 hn = g_hitN; if (dot(hn, d) > 0) hn = hn * -1.0f; const float nl = dot(hn, sun); { const float up = 0.5f + 0.5f * hn.y; bounce += w * (0.6f * 0.15f * sun.y * (1 - up) + 0.15f * up) / n; } if (nl <= 0.02f) continue;
        if (traceCPU(ps, H + hn * 0.004f, sun, 0.004f, who) > 0) continue; bounce += w * nl / n; }
}
static void compareAmb(const char* name, const std::vector<Person>& ps, const Cam& cam, V3 sun) {
    const auto pos = readTex(g_rtT[0]), nor = readTex(g_rtT[1]), am = readTex(g_rtT[4]); double e[2] = {}, b[2] = {}, eb[2] = {}, bb[2] = {}, mo[2] = {}, mb[2] = {}; int n[2] = {}, big[2] = {};
    std::vector<unsigned char> img((size_t)W * H * 3); for (size_t i = 0; i < (size_t)W * H; i++) for (int k = 0; k < 3; k++) img[i * 3 + k] = pos[i * 4 + 3] < 0.5f ? 40 : (unsigned char)(255 * (std::clamp)(0.7f * (1 - am[i * 4 + 3]) + 3 * am[i * 4 + k], 0.0f, 1.0f)); saveBmp((std::string("rayos_luz_") + name + ".bmp").c_str(), img, W, H);
    FILE* f = fopen((std::string("rayos_luz_") + name + ".csv").c_str(), "w"); if (f) fprintf(f, "x,y,cuerpo,occ_gpu,occ_cpu,reb_gpu,reb_cpu\n");
    for (UINT y = 5; y < H; y += 14) for (UINT x = 3; x < W; x += 14) { const size_t i = (size_t)y * W + x; if (pos[i * 4 + 3] < 0.5f) continue; const V3 P{ pos[i * 4], pos[i * 4 + 1], pos[i * 4 + 2] }, v = cam.eye - P; const float dist = sqrtf(dot(v, v)); if (dist * (std::min)(1.0f, cam.fovY / 0.7f) > 14.0f) continue;   // con zoom cuenta cuan lejos se ve
        const int c = P.y > 0.001f; V3 N{ 0, 1, 0 }; if (c) { N = V3{ nor[i * 4], nor[i * 4 + 1], nor[i * 4 + 2] }; if (dot(N, v) < 0) N = N * -1.0f; if (dot(N, v) < 0.2f * dist) continue; }
        else { bool nearP = false; for (auto& p : ps) { const float dx = p.pos.x - P.x, dz = p.pos.z - P.z; if (dx * dx + dz * dz < 2.0f * 2.0f) nearP = true; } if (!nearP) continue; }
        float o, r; ambCPU(ps, P, N, sun, o, r); const float go = am[i * 4 + 3], gr = am[i * 4 + 1] / 0.20f; if (f) fprintf(f, "%u,%u,%d,%.4f,%.4f,%.4f,%.4f\n", x, y, c, go, o, gr, r);
        n[c]++; b[c] += go - o; e[c] += fabsf(go - o); if (fabsf(go - o) > 0.15f) big[c]++; bb[c] += gr - r; eb[c] += fabsf(gr - r); mo[c] += o; mb[c] += r; }
    if (f) fclose(f);
    for (int c = 0; c < 2; c++) { const int k = (std::max)(n[c], 1); const char* w = c ? "cuerpo" : "piso"; Log("%s, luz de ambiente en %s: %d puntos; oclusion media %.3f (corrida %.4f, diferencia media %.4f, muy distintos %d); rebote medio %.4f (corrida %.4f, diferencia media %.4f)", name, w, n[c], mo[c] / k, b[c] / k, e[c] / k, big[c], mb[c] / k, bb[c] / k, eb[c] / k);
        check(n[c] > 100, "hay puntos para comparar", n[c]); check(fabs(b[c] / k) < 0.025, "oclusion: corrimiento medio", b[c] / k); check(e[c] / k < (c ? 0.05 : 0.03), "oclusion: diferencia media", e[c] / k); check(big[c] < 0.05 * k, "oclusion: puntos muy distintos (parte)", (double)big[c] / k);
        check(fabs(bb[c] / k) < 0.02, "rebote: corrimiento medio", bb[c] / k); check(eb[c] / k < 0.04, "rebote: diferencia media", eb[c] / k); }
}
// (23/12) cuanto cambia lo que se ve: piel pareja con sol 1 y ambiente 0.15 (la sonda del partido del 22/12 dio 0.11 a 0.24), sin y con los rayos, con la
// cuenta nueva de 619b (pesRtV, y808 1.5, z808 2 = el ini de Agustin; z810 1, con la mitad del color como hace 619b en la piel; cielo y pasto a ojo con los numeros de la sonda). Antes en la piel la oclusion de los rayos se perdia: "sin" = lo que se veia. No es el juego
static void visible(const char* name, const Cam& cam, V3 sun) {
    const auto pos = readTex(g_rtT[0]), nor = readTex(g_rtT[1]), su = readTex(g_rtT[3]), am = readTex(g_rtT[4]); std::vector<unsigned char> A((size_t)W * H * 3), B2(A); std::vector<float> d;
    for (size_t i = 0; i < (size_t)W * H; i++) { const bool sky = pos[i * 4 + 3] < 0.5f, body = !sky && pos[i * 4 + 1] > 0.05f; const float alb[3] = { body ? 0.42f : 0.10f, body ? 0.28f : 0.17f, body ? 0.21f : 0.05f }; float nl = 1, up = 1;
        if (!sky) { V3 n{ nor[i * 4], nor[i * 4 + 1], nor[i * 4 + 2] }; const V3 P{ pos[i * 4], pos[i * 4 + 1], pos[i * 4 + 2] }; if (dot(n, cam.eye - P) < 0) n = n * -1.0f; nl = body ? (std::max)(0.0f, dot(n, sun)) : sun.y; if (body) up = n.y; }
        const float sh = su[i * 4] * su[i * 4], amb = 1.0f / (1 + 6.6f * sh * nl), v0 = (std::max)(1 - 0.95f * am[i * 4 + 3] * 1.5f * amb, 0.001f); float s0 = 0, s1 = 0;
        for (int k = 0; k < 3; k++) { const float ex[3] = { 0.72f, 1.0f, 1.08f }, fl[3] = { 0.50f, 0.42f, 0.40f }, v = body ? (std::max)(powf(v0, ex[k]), 1 + (fl[k] - 1) * amb) : v0; const float E = 0.15f + sh * nl, sky3[3] = { 0.80f, 0.95f, 1.18f }, gr3[3] = { 0.80f, 1.25f, 0.45f }, m1 = body ? ((std::max)(0.114f + 0.122f * up, 0.0f) * (0.5f + 0.5f * sky3[k]) + 0.125f * (0.5f - 0.5f * up) * (0.5f + 0.5f * gr3[k])) / 0.177f : 1.0f, mm = 1 + amb * (m1 - 1), r = am[i * 4 + k] * 2, E1 = (std::max)(E + (std::max)(r, 0.0f) / (std::max)(v, 0.35f) + (std::min)(r, 0.0f), 0.7f * E) * v * (std::max)(mm, 0.0f); auto T = [&](float e) { return sky ? 160.0f : 255 * powf((std::min)(1.0f, e * alb[k] * 1.6f), 1 / 2.2f); };
            const float a = T(E), b = T(E1); A[i * 3 + k] = (unsigned char)a; B2[i * 3 + k] = (unsigned char)b; s0 += a / 3; s1 += b / 3; }
        if (body && sh * nl < 0.05f) d.push_back(s0 - s1); }
    saveBmp((std::string("rayos_ver_") + name + "_sin.bmp").c_str(), A, W, H); saveBmp((std::string("rayos_ver_") + name + "_con.bmp").c_str(), B2, W, H);
    if (d.empty()) return; std::sort(d.begin(), d.end()); double m = 0; for (float x : d) m += x / d.size(); Log("  %s, lo que se ve en la piel a la sombra: oscurece %.1f de 255 en promedio, la mitad mas de %.1f, uno de cada diez mas de %.1f, el que mas aclara %.1f", name, m, d[d.size() / 2], d[d.size() * 9 / 10], -d[0]);
}
static void mesh(int seg) { g_v.clear(); g_i.clear(); g_parts.clear();
    capsule({ 0, 1.0f, 0 }, { 0, 1.4f, 0 }, 0.17f, seg); capsule({ 0, 1.68f, 0 }, { 0, 1.72f, 0.01f }, 0.11f, seg); capsule({ -0.24f, 1.42f, 0 }, { -0.42f, 0.95f, 0.2f }, 0.05f, seg); capsule({ 0.24f, 1.42f, 0 }, { 0.5f, 1.35f, 0.35f }, 0.05f, seg); capsule({ -0.1f, 0.95f, 0 }, { -0.13f, 0.09f, 0.15f }, 0.08f, seg); capsule({ 0.1f, 0.95f, 0 }, { 0.14f, 0.09f, -0.25f }, 0.08f, seg);
    if (g_vb) g_vb->Release(); if (g_ib) g_ib->Release(); mkBuf(&g_vb, (UINT)g_v.size() * 12, D3D11_BIND_VERTEX_BUFFER, g_v.data(), false); mkBuf(&g_ib, (UINT)g_i.size() * 4, D3D11_BIND_INDEX_BUFFER, g_i.data(), false); Log("persona: %u triangulos en %d mallas", (UINT)g_i.size() / 3, (int)g_parts.size()); }

int wmain(int argc, wchar_t** argv) {
    s_shDir = argc > 1 ? argv[1] : L"."; s_logF = fopen("rayos_prueba.txt", "w");
    IDXGIFactory4* f = nullptr; HR(CreateDXGIFactory1(__uuidof(IDXGIFactory4), (void**)&f)); IDXGIAdapter* a = nullptr; const bool placa = argc > 2 && !wcscmp(argv[2], L"placa");   // "placa" = la placa de video real (en la PC de Agustin tarda segundos)
    if (placa) HR(f->EnumAdapters(0, &a)); else HR(f->EnumWarpAdapter(__uuidof(IDXGIAdapter), (void**)&a));
    const D3D_FEATURE_LEVEL fl[] = { D3D_FEATURE_LEVEL_11_1, D3D_FEATURE_LEVEL_11_0 }; HRESULT hr = D3D11CreateDevice(a, D3D_DRIVER_TYPE_UNKNOWN, nullptr, D3D11_CREATE_DEVICE_DEBUG, fl, 2, D3D11_SDK_VERSION, &D, nullptr, &I); const bool dbg = SUCCEEDED(hr);
    if (!dbg) HR(D3D11CreateDevice(a, D3D_DRIVER_TYPE_UNKNOWN, nullptr, 0, fl, 2, D3D11_SDK_VERSION, &D, nullptr, &I)); Log("D3D11 %s listo, capa de depuracion: %s", placa ? "con la placa" : "WARP", dbg ? "si" : "no");
    g_dev.dev = D; g_dev.imm = I; g_cfg.live[800][0] = 1; g_cfg.live[808][0] = 1;
    ID3D11InfoQueue* iq = nullptr; if (dbg) { D->QueryInterface(__uuidof(ID3D11InfoQueue), (void**)&iq); if (iq) iq->SetMessageCountLimit(4096); }
    { ID3DBlob* b = comp(kShVS, "vs_5_0"); HR(D->CreateVertexShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &g_shVS)); const D3D11_INPUT_ELEMENT_DESC ie{ "POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 0, D3D11_INPUT_PER_VERTEX_DATA, 0 }; HR(D->CreateInputLayout(&ie, 1, b->GetBufferPointer(), b->GetBufferSize(), &g_il));
s_lay[0] = RtShadowLayout(b->GetBufferPointer(), b->GetBufferSize()); b = comp(kShVS1, "vs_5_0"); HR(D->CreateVertexShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &g_shVS1)); s_lay[1] = RtShadowLayout(b->GetBufferPointer(), b->GetBufferSize()); check(s_lay[0] == 0 && s_lay[1] == 1, "los dos tipos de VS de sombra se reconocen", s_lay[0] * 10 + s_lay[1]); }
    { ID3DBlob* b = comp(kGbVS, "vs_5_0"); HR(D->CreateVertexShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &g_gbVS)); b = comp(kGbPS, "ps_5_0"); HR(D->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &g_gbPS)); mkBuf(&g_albCB, 32, D3D11_BIND_CONSTANT_BUFFER, nullptr, true); mkBuf(&g_ambCB, 16, D3D11_BIND_CONSTANT_BUFFER, nullptr, true);
      { ID3DBlob* x = nullptr; ID3DBlob* e = nullptr; char dir[600]; WideCharToMultiByte(CP_ACP, 0, (s_shDir + L"\\prueba.hlsl").c_str(), -1, dir, sizeof dir, nullptr, nullptr); HRESULT hr2 = D3DCompile(kAmbPS, strlen(kAmbPS), dir, nullptr, D3D_COMPILE_STANDARD_FILE_INCLUDE, "main", "ps_5_0", 0, 0, &x, &e); if (e) Log("%s", (const char*)e->GetBufferPointer()); HR(hr2); HR(D->CreatePixelShader(x->GetBufferPointer(), x->GetBufferSize(), nullptr, &g_ambPS)); }
      b = comp(kSunVS, "vs_5_0"); HR(D->CreateVertexShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &g_sunVS)); b = comp(kSunPS, "ps_5_0"); HR(D->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &g_sunPS)); }
    mkBuf(&g_b2sh, 480, D3D11_BIND_CONSTANT_BUFFER, nullptr, true); mkBuf(&g_b2gb, 480, D3D11_BIND_CONSTANT_BUFFER, nullptr, true); mkBuf(&g_b5, 64, D3D11_BIND_CONSTANT_BUFFER, nullptr, true); const float bone[12] = { 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0 }; g_bones.resize(25 * kPool); for (auto& b : g_bones) mkBuf(&b, 48, D3D11_BIND_CONSTANT_BUFFER, bone, false);
    { const V3 g[6] = { { -90, 0, -90 }, { -90, 0, 90 }, { 90, 0, 90 }, { -90, 0, -90 }, { 90, 0, 90 }, { 90, 0, -90 } }; mkBuf(&g_groundVB, sizeof g, D3D11_BIND_VERTEX_BUFFER, g, false); }
    { D3D11_TEXTURE2D_DESC td{}; td.Width = 512; td.Height = 1536; td.MipLevels = td.ArraySize = 1; td.SampleDesc.Count = 1; td.Format = DXGI_FORMAT_D32_FLOAT; td.BindFlags = D3D11_BIND_DEPTH_STENCIL; ID3D11Texture2D* t; HR(D->CreateTexture2D(&td, nullptr, &t)); HR(D->CreateDepthStencilView(t, nullptr, &g_shDSV)); }
    { D3D11_RASTERIZER_DESC r{}; r.FillMode = D3D11_FILL_SOLID; r.CullMode = D3D11_CULL_NONE; r.DepthClipEnable = TRUE; HR(D->CreateRasterizerState(&r, &g_rs)); D3D11_DEPTH_STENCIL_DESC d{}; d.DepthEnable = TRUE; d.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ALL; d.DepthFunc = D3D11_COMPARISON_GREATER_EQUAL; HR(D->CreateDepthStencilState(&d, &g_dssW)); d.DepthEnable = FALSE; d.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ZERO; HR(D->CreateDepthStencilState(&d, &g_dssR)); }
    HR(D->CreateDeferredContext(0, &cSh)); HR(D->CreateDeferredContext(0, &cGb)); HR(D->CreateDeferredContext(0, &cSun));
    { // b2 del atlas de la sombra por personaje (pes_hsworld_cs): A x inversa(V) x (V x mundo) tiene que dar A x mundo
      ID3DBlob* b = CompileNamedShader(L"pes_hsworld_cs.hlsl", "cs_5_0"); check(b != nullptr, "pes_hsworld_cs compila", 0);
      if (b) { ID3D11ComputeShader* cs; HR(D->CreateComputeShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &cs)); const V3 s = norm({ -0.47f, 0.65f, 0.61f }), Z = s * -1.0f, X = norm(cross({ 0, 1, 0 }, Z)), Y = cross(Z, X); const M4 V = rowsView(X, Y, Z, { 12, 40, -9 }); float game[128] = {}, box[128] = {}; memcpy(game + 32, V.m, 64); M4 A{}; for (int i = 0; i < 16; i++) A.m[i] = i == 15 ? 1.0f : i > 11 ? 0.0f : sinf(i * 1.7f + 0.3f); memcpy(box, A.m, 64);
        ID3D11Buffer *g, *bx, *u, *st; mkBuf(&g, 480, D3D11_BIND_CONSTANT_BUFFER, game, false); mkBuf(&bx, 512, D3D11_BIND_CONSTANT_BUFFER, box, false); mkBuf(&u, 512, D3D11_BIND_UNORDERED_ACCESS, nullptr, false); D3D11_UNORDERED_ACCESS_VIEW_DESC ud{}; ud.Format = DXGI_FORMAT_R32G32B32A32_FLOAT; ud.ViewDimension = D3D11_UAV_DIMENSION_BUFFER; ud.Buffer.NumElements = 32; ID3D11UnorderedAccessView* uv; HR(D->CreateUnorderedAccessView(u, &ud, &uv));
        D3D11_BUFFER_DESC sd{}; sd.ByteWidth = 512; sd.Usage = D3D11_USAGE_STAGING; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ; HR(D->CreateBuffer(&sd, nullptr, &st)); ID3D11Buffer* cb[2] = { g, bx }; I->CSSetShader(cs, nullptr, 0); I->CSSetConstantBuffers(0, 2, cb); I->CSSetUnorderedAccessViews(0, 1, &uv, nullptr); I->Dispatch(1, 1, 1); I->ClearState(); I->CopyResource(st, u); D3D11_MAPPED_SUBRESOURCE m; HR(I->Map(st, 0, D3D11_MAP_READ, 0, &m)); const float* o = (const float*)m.pData;
        M4 Q; memcpy(Q.m, o + 16, 64); const M4 R = mul(Q, V); float e = 0; for (int i = 0; i < 16; i++) e = (std::max)(e, fabsf(R.m[i] - A.m[i])); I->Unmap(st, 0); check(e < 2e-4f, "sombra por personaje: el cuerpo cae en su caja (error maximo)", e); } }
    const V3 sun = norm({ -0.47f, 0.65f, 0.61f });
    auto run = [&](const char* name, std::vector<Person> ps, std::function<Cam(int)> cam, UINT w, UINT h, int frames, int nearN, bool off, bool ahead) {
        Log("==== %s", name); if (W != w || H != h) { screen(w, h); g_bbW = w; g_bbH = h; }
        ID3D11CommandList* early = nullptr; std::vector<Person> cur = ps, next = ps; const double t0 = Real();
        for (int k = 0; k < frames; k++) { cur = next; for (int i = 0; i < (int)next.size(); i++) { next[i].pos.x += 0.05f * ((i & 1) ? 1 : -1); next[i].yaw += 0.03f; }
            ID3D11CommandList* sh = early ? early : recShadows(cur, sun); early = nullptr; const Cam c = cam(k); ID3D11CommandList* gb = recGB(cur, c); ID3D11CommandList* su = recSun(c); exec(sh); exec(gb); exec(su); const bool am = compose(c);
            if (k == frames - 1 && !strncmp(name, "penumbra", 8)) comparePen(name, cur, sun, !strstr(name, "antes")); else if (k == frames - 1) { compare(name, cur, c, sun, nearN, off); if (!off && nearN >= (int)ps.size()) { check(am, "la composicion recibe la luz de ambiente", am); if (strcmp(name, "camara_normal")) compareAmb(name, cur, c, sun); visible(name, c, sun); } else if (off) { const auto a = readTex(g_rtT[4]); float mx = 0; for (float x : a) mx = (std::max)(mx, x); check(mx == 0, "camara abierta: sin luz de ambiente de los rayos", mx); } }
            if (ahead && k < frames - 1) early = recShadows(next, sun);   // el juego empieza el cuadro siguiente antes del Present de este
            present(); }
        Log("  %d cuadros en %.1f s, mascara %s", frames, Real() - t0, g_mask ? "puesta" : "NO"); Log("  %s", RtShadowProbeText().c_str());
    };
    auto full = [](UINT w, UINT h) { return D3D11_VIEWPORT{ 0, 0, (float)w, (float)h, 0, 1 }; };
    mesh(24);
    const std::vector<Person> four = { { { 0, 0, 0 }, 0.3f }, { { 1.1f, 0, 0.9f }, 1.2f }, { { -1.3f, 0, 0.6f }, 2.5f }, { { 0.4f, 0, 2.6f }, 4.0f } };
    const bool solo = argc > 3 && !wcscmp(argv[3], L"penumbra");   // rt_test <shaders> placa penumbra: solo esas escenas
    if (!solo) run("cerca", four, [&](int k) { return Cam{ { 0.2f * k * 0.1f, 2.0f, -5.0f }, { 0.1f, 0.8f, 0.6f }, 0.7f, full(1280, 720) }; }, 1280, 720, 14, 4, false, false);
    if (!solo) run("camara_que_gira", four, [&](int k) { const float g = 0.12f * k; return Cam{ { 5.5f * sinf(g), 1.7f, -5.5f * cosf(g) }, { 0, 0.8f, 0.6f }, 0.7f, full(1280, 720) }; }, 1280, 720, 16, 4, false, true);
    // (24/12) la penumbra: la sombra entera (botin nitido, cabeza blanda), y la de la cabeza muy de cerca; con el sol real y con uno 3 veces mas grande
    for (int j = 0; j < 5; j++) { const bool antes = j < 2, zoom = j & 1; g_cfg.live[894][3] = antes ? 1.0f : 0.0f; g_cfg.live[894][0] = j == 4 ? 3.0f : 0.0f; const char* nm[5] = { "penumbra_entera_antes", "penumbra_cabeza_antes", "penumbra_entera", "penumbra_cabeza", "penumbra_entera_sol_x3" };
        run(nm[j], four, [&](int k) { return Cam{ { 2.6f + 0.01f * k, 2.4f, -5.0f }, zoom ? V3{ 1.0f, 0, -1.6f } : V3{ 0.8f, 0.2f, -0.9f }, zoom ? 0.10f : 0.42f, full(1280, 720) }; }, 1280, 720, 12, 4, false, false); }
    g_cfg.live[894][0] = g_cfg.live[894][3] = 0; check(g_penN > 200, "hubo penumbra para comparar", g_penN);
    if (solo) { Log(s_bad ? "RESULTADO: %d MAL" : "RESULTADO: TODO BIEN", s_bad); if (s_logF) fclose(s_logF); return s_bad ? 1 : 0; }
    // sol a la espalda de la camara y gente encimada: sombra de uno sobre el cuerpo del otro y de los brazos sobre el propio cuerpo
    const std::vector<Person> tight = { { { 0, 0, 0 }, 0.3f }, { { -0.45f, 0, 0.6f }, 1.2f }, { { 0.9f, 0, 0.1f }, 5.5f }, { { 0.5f, 0, 0.75f }, 4.0f } };
    run("cuerpo_a_cuerpo", tight, [&](int k) { return Cam{ { 1.6f + 0.02f * k, 1.7f, 4.2f }, { 0.1f, 0.95f, 0.2f }, 0.65f, full(1280, 720) }; }, 1280, 720, 6, 4, false, false);
    run("vista_del_editar", four, [&](int) { return Cam{ { 0, 1.6f, -4.5f }, { 0, 0.9f, 0.4f }, 0.8f, D3D11_VIEWPORT{ 240, 0, 900, 720, 0, 1 } }; }, 1280, 720, 14, 4, false, false);
    // quieto con la camara quieta, casi quieto cuando la camara se corre menos de un pixel, y el color de la ropa en lo que rebota
    { Log("==== luz_quieta"); std::vector<float> last, lpos, lsun; double dStill = 0, dSun = 0; std::vector<float> dg; unsigned triMin = ~0u, triMax = 0; std::vector<float> dl; Cam c{ { 1.6f, 1.7f, 4.2f }, { 0.1f, 0.95f, 0.2f }, 0.65f, full(1280, 720) };
      for (int k = 0; k < 16; k++) { if (k > 8) { c.eye.x += 0.0021f; c.at.x += 0.0021f; } if (k == 14) { g_alb[0] = 0.6f; g_alb[1] = g_alb[2] = 0.06f; }
          exec(recShadows(tight, sun)); exec(recGB(tight, c)); exec(recSun(c)); compose(c); const auto a = readTex(g_rtT[4]), p = readTex(g_rtT[0]), su = readTex(g_rtT[3]);
          if (k > 5 && k <= 8) for (size_t i = 0; i < a.size(); i++) { dStill = (std::max)(dStill, (double)fabsf(a[i] - last[i])); if (!(i & 3)) dSun = (std::max)(dSun, (double)fabsf(su[i] - lsun[i])); }
          if (k > 5) { RtStatus st; RtShadowGetStatus(st); triMin = (std::min)(triMin, st.tris); triMax = (std::max)(triMax, st.tris); } lsun = su;
          if (k > 9 && k < 14) for (size_t i = 0; i < (size_t)W * H; i++) { if (p[i * 4 + 3] < 0.5f || lpos[i * 4 + 3] < 0.5f || a[i * 4 + 3] + last[i * 4 + 3] <= 0) continue; const float dx = p[i * 4] - lpos[i * 4], dy = p[i * 4 + 1] - lpos[i * 4 + 1], dz = p[i * 4 + 2] - lpos[i * 4 + 2]; if (dx * dx + dy * dy + dz * dz < 0.01f * 0.01f) { dl.push_back(fabsf(a[i * 4 + 3] - last[i * 4 + 3])); if (p[i * 4 + 1] > 0.02f) dg.push_back(fabsf(a[i * 4 + 1] - last[i * 4 + 1])); } }
          if (k == 13) g_cfg.live[810][1] = -1;   // el color de lo que rebota se mira sin el descuento del pasto
          if (k == 15) { double r = 0, g = 0; for (size_t i = 0; i < (size_t)W * H; i++) if (p[i * 4 + 1] > 0.02f) { r += a[i * 4]; g += a[i * 4 + 1]; } check(r > 1.5 * g && g > 0, "la ropa roja rebota luz roja (rojo / verde)", g > 0 ? r / g : 0); }
          last = a; lpos = p; present(); }
      g_cfg.live[810][1] = 0; g_alb[0] = 0.22f; g_alb[1] = 0.20f; g_alb[2] = 0.18f; const UINT whole = (UINT)(g_i.size() / 3 * tight.size()); check(triMin >= whole && triMin % whole == 0 && triMax % whole == 0, "gente quieta: siempre todos enteros (menos triangulos que vio / los de todos)", (double)triMin / whole);   // despues de un corte entran repetidos de las otras cascadas: no cambian la sombra
      check(dSun < 0.004, "todo quieto: la sombra del sol no cambia entre cuadros (maximo)", dSun); check(dStill < 0.004, "todo quieto: la luz no cambia entre cuadros (maximo)", dStill);
      std::sort(dl.begin(), dl.end()); if (dl.empty()) check(false, "camara que se corre: sin puntos", 0); else { const double m = std::accumulate(dl.begin(), dl.end(), 0.0) / dl.size(); Log("  camara corrida ~0.4 pixeles por cuadro: cambio medio %.5f, 99 %% %.4f, 99.9 %% %.4f, maximo %.4f", m, dl[dl.size() * 99 / 100], dl[dl.size() * 999 / 1000], dl.back()); check(dl[dl.size() * 99 / 100] < 0.02, "camara que se corre: el 99 % cambia menos de 0.02", dl[dl.size() * 99 / 100]); }
      std::sort(dg.begin(), dg.end()); if (!dg.empty()) check(dg[dg.size() * 99 / 100] < 0.004, "camara que se corre: la luz que rebota, el 99 % cambia menos de 0.004", dg[dg.size() * 99 / 100]);
      // corte de camara: el primer cuadro no puede traer nada del anterior
      Cam c2{ { -2.4f, 1.3f, -3.2f }, { 0.2f, 0.85f, 0.3f }, 0.6f, full(1280, 720) }; exec(recShadows(tight, sun)); exec(recGB(tight, c2)); exec(recSun(c2)); compose(c2); compareAmb("luz_corte", tight, c2, sun); present();
      // un jugador que corre (7 m/s, 30 cuadros por segundo) con la camara quieta: sin estela en el pasto ni en el que tiene al lado
      { std::vector<Person> run2 = tight; run2[3].pos = { -1.6f, 0, 1.1f }; for (int k = 0; k < 10; k++) { run2[3].pos.x += 7.0f / 30.0f; exec(recShadows(run2, sun)); exec(recGB(run2, c)); exec(recSun(c)); compose(c); if (k == 9) compareAmb("luz_corriendo", run2, c, sun); present(); } } }
    // la ropa que se ve corrida 1.2 cm de la de la pasada de sombras (tela simulada): ni manchas de mas, ni pierde la sombra pegada. Sol alto y sol rasante de atras
    { const V3 suns[2] = { sun, norm({ -0.55f, 0.55f, -0.65f }) }; const char* nm[2] = { "ropa_corrida", "ropa_corrida_contraluz" };
      for (int j = 0; j < 2; j++) { Log("==== %s", nm[j]); const Cam c{ { 1.6f, 1.7f, 4.2f }, { 0.1f, 0.95f, 0.2f }, 0.65f, full(1280, 720) }; std::vector<Person> seen = tight; for (auto& p : seen) p.pos.x += 0.012f; g_gbOff = 0.012f; g_soloCuerpo = true;
        for (int k = 0; k < 12; k++) { exec(recShadows(tight, suns[j])); exec(recGB(tight, c)); exec(recSun(c)); if (k == 11) compare(nm[j], seen, c, suns[j], (int)tight.size(), false); present(); } g_gbOff = 0; g_soloCuerpo = false; } }
    { Log("==== solo_luz (sombra con rayos apagada)"); g_cfg.live[800][0] = 0; Cam c{ { 1.6f, 1.7f, 4.2f }, { 0.1f, 0.95f, 0.2f }, 0.65f, full(1280, 720) };
      for (int k = 0; k < 5; k++) { exec(recShadows(tight, sun)); exec(recGB(tight, c)); exec(recSun(c)); compose(c); if (k == 4) { const auto m = readTex(g_rtT[3]), a = readTex(g_rtT[4]); float mn = 1, mx = 0; for (size_t i = 0; i < (size_t)W * H; i++) { mn = (std::min)(mn, m[i * 4]); mx = (std::max)(mx, a[i * 4 + 3]); } check(mn == 1, "sin x800 la mascara del sol queda blanca", mn); check(mx > 0.3f, "sin x800 la luz de ambiente corre igual", mx); } present(); }
      g_cfg.live[800][0] = 1; g_cfg.live[808][0] = 0; for (int k = 0; k < 3; k++) { exec(recShadows(tight, sun)); exec(recGB(tight, c)); exec(recSun(c)); const bool a = compose(c); if (k == 2) check(!a, "con x808 = 0 no se enlaza nada", a); present(); } g_cfg.live[808][0] = 1; }
    // la camara normal del partido: jugadores de ~110 pixeles (Agustin 22/12: "esto deberia aplicarse a la vista original tambien")
    run("camara_normal", four, [&](int k) { return Cam{ { 0.05f * k, 8.0f, -30.0f }, { 0.1f, 0.6f, 0.6f }, 0.39f, full(1280, 720) }; }, 1280, 720, 12, 4, false, false);
    std::vector<Person> all; for (int i = 0; i < 25; i++) all.push_back({ { (i % 5) * 3.1f - 6.0f + 0.4f * (i / 5), 0, (i / 5) * 3.4f - 1.0f }, i * 0.7f });
    run("camara_abierta", all, [&](int) { return Cam{ { 0, 21, -60 }, { 0, 0, 5 }, 0.45f, full(1280, 720) }; }, 1280, 720, 10, 4, true, false);
    mesh(66);   // ~52 mil triangulos por persona: 25 = 1.3 millones, como el log del partido
    g_cfg.live[881][0] = 1;   // primero como antes: mallas enteras, los que entren
    run("cancha_llena", all, [&](int k) { return Cam{ { -5.5f + 0.02f * k, 1.9f, -6.0f }, { -4.5f, 0.8f, 0.5f }, 0.7f, full(1280, 720) }; }, 1280, 720, 14, 3, false, true);
    // partido 22/12 20:29: gente encimada con mas triangulos que lugar. Tiene que elegir menos gente y dejar de llenarse (si no, a alguno le faltan pedazos)
    { Log("==== monton"); std::vector<Person> pile; for (int i = 0; i < 10; i++) pile.push_back({ { (i % 4) * 1.15f - 1.7f, 0, (i / 4) * 1.15f }, i * 0.9f }); const Cam c{ { -0.4f, 1.8f, -4.5f }, { 0, 0.8f, 0.8f }, 0.7f, full(1280, 720) }; RtStatus a{}, b{};
      for (int k = 0; k < 60; k++) { exec(recShadows(pile, sun)); exec(recGB(pile, c)); exec(recSun(c)); compose(c); if (k == 45) RtShadowGetStatus(a); if (k == 59) RtShadowGetStatus(b); present(); }
      check(a.full > 0, "monton: al principio se llena (la prueba sirve)", a.full); check(b.full == a.full, "monton: despues ya no se llena (cuadros llenos)", (double)(b.full - a.full)); check(b.people >= 1 && b.tris > 40000 && b.tris < 440000, "monton: entra gente y sobra lugar (triangulos)", b.tris); Log("  %s", RtShadowProbeText().c_str()); }
    // (24/12) mallas livianas (fila 881): en la misma cancha llena entran TODOS y la sombra es la misma que con las mallas enteras. z881 = 2 millones: los 25
    g_cfg.live[881][0] = 0; g_cfg.live[881][2] = 2000;
    run("todos_livianos", all, [&](int k) { return Cam{ { -5.5f + 0.02f * k, 1.9f, -6.0f }, { -4.5f, 0.8f, 0.5f }, 0.7f, full(1280, 720) }; }, 1280, 720, 24, 25, false, true);
    { RtStatus st; RtShadowGetStatus(st); check(st.meshes == 25 * (int)g_parts.size(), "todos livianos: entran las mallas de los 25 (los que se cruzan cuentan como uno)", st.meshes); check(st.tris > 60000 && st.tris < 400000, "todos livianos: triangulos dentro del lugar", st.tris); }
    g_cfg.live[881][2] = 0;
    // (24/12, videos de Agustin: puntitos negros en la ropa) teleobjetivo desde la tribuna: todos quedan casi a la misma distancia (~85 m), uno o dos llenan
    // la pantalla y el resto queda afuera. El que se ve tiene que llevar la malla entera. Con w881 = 1 (sin mirar quien se ve) se reproduce la falla del
    // partido (triangulos de 45 mm en el que se mira): ahi solo se muestran los numeros
    for (int seen = 0; seen < 2; seen++) { const int bad0 = s_bad; g_cfg.live[881][3] = seen ? 0.0f : 1.0f;
        run(seen ? "teleobjetivo" : "teleobjetivo_como_antes (los MAL de aca no cuentan)", all, [&](int k) { const float x = 1.0f - 0.05f * k; return Cam{ { x - 45.0f, 28.0f, -60.0f }, { x, 0.9f, 5.8f }, 0.032f, full(1280, 720) }; }, 1280, 720, 40, 25, false, true);
        if (!seen) s_bad = bad0; }
    { Log("==== monton_liviano"); std::vector<Person> pile; for (int i = 0; i < 10; i++) pile.push_back({ { (i % 4) * 1.15f - 1.7f, 0, (i / 4) * 1.15f }, i * 0.9f }); const Cam c{ { -0.4f, 1.8f, -4.5f }, { 0, 0.8f, 0.8f }, 0.7f, full(1280, 720) }; RtStatus a{}, b{}; std::vector<float> last; double dS = 0, dA = 0;
      for (int k = 0; k < 60; k++) { exec(recShadows(pile, sun)); exec(recGB(pile, c)); exec(recSun(c)); compose(c); if (k == 30) RtShadowGetStatus(a); if (k == 59) { RtShadowGetStatus(b); compareAmb("monton_liviano", pile, c, sun); }
        if (k >= 50) { auto m = readTex(g_rtT[3]); const auto l = readTex(g_rtT[4]); for (size_t i = 0; i < l.size(); i += 4) { m[i + 1] = l[i + 3]; } if (!last.empty()) for (size_t i = 0; i < m.size(); i += 4) { dS = (std::max)(dS, (double)fabsf(m[i] - last[i])); dA = (std::max)(dA, (double)fabsf(m[i + 1] - last[i + 1])); } last = m; } present(); }
      check(b.people == 10, "monton liviano: entran los 10", b.people); check(b.full == a.full, "monton liviano: no se llena", (double)(b.full - a.full)); check(dS < 0.004, "monton liviano, todo quieto: la sombra no cambia entre cuadros (maximo)", dS); check(dA < 0.004, "monton liviano, todo quieto: la luz no cambia entre cuadros (maximo)", dA); Log("  %s", RtShadowProbeText().c_str()); }
    if (argc > 3) { const double t0 = Real(); ID3DBlob* b = CompileNamedShader(L"619b86cb5691cdce-ps_replace.txt", "ps_5_0"); check(b != nullptr, "la composicion 619b compila (segundos)", Real() - t0); }   // 4 minutos: solo si se pide
    if (iq) { const UINT64 n = iq->GetNumStoredMessages(); int bad = 0; for (UINT64 i = 0; i < n; i++) { SIZE_T l = 0; iq->GetMessage(i, nullptr, &l); std::vector<char> b(l); auto* m = (D3D11_MESSAGE*)b.data(); if (SUCCEEDED(iq->GetMessage(i, m, &l)) && m->Severity <= D3D11_MESSAGE_SEVERITY_WARNING) { if (bad++ < 40) Log("D3D11: %s", m->pDescription); } } check(bad == 0, "avisos de la capa de depuracion del D3D11", bad); }
    Log(s_bad ? "RESULTADO: %d MAL" : "RESULTADO: TODO BIEN", s_bad); if (s_logF) fclose(s_logF); return s_bad ? 1 : 0;
}
