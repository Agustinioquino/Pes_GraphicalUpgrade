// PES21 FX (22/12 tc7k1c) - PRUEBA DE LOS RAYOS SIN EL JUEGO (Agustin: "busques compares y encuentres errores antes de instalar algo en mi pc").
// Usa el rtshadow.cpp de verdad con una escena que imita como dibuja el PES: contextos diferidos (sombras en una lista, G-buffer en otra, sol
// en otra), VS de sombra que hace m_projection x m_viewWorld con la vista de la LUZ adentro, el mismo b2 reescrito para cada cascada, jugadores
// que se mueven y camara que se mueve. Compara la mascara pixel por pixel con un trazado hecho en la CPU contra los mismos triangulos.
// Corre con la placa de software de Windows (WARP). Sale 0 si todo da bien.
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

namespace fx {
Config g_cfg; std::mutex g_cfgMutex; DeviceState g_dev; UINT g_bbW = 0, g_bbH = 0;
static int s_present = 1; static FILE* s_logF = nullptr;
int PresentNo() { return s_present; }
double Now() { static LARGE_INTEGER f, z; LARGE_INTEGER t; if (!f.QuadPart) { QueryPerformanceFrequency(&f); QueryPerformanceCounter(&z); } QueryPerformanceCounter(&t); return (double)(t.QuadPart - z.QuadPart) / (double)f.QuadPart; }
void Log(const char* fmt, ...) { char b[4096]; va_list a; va_start(a, fmt); vsnprintf(b, sizeof b, fmt, a); va_end(a); printf("%s\n", b); fflush(stdout); if (s_logF) { fprintf(s_logF, "%s\n", b); fflush(s_logF); } }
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
static const char* kGbVS = R"(
cbuffer S : register(b2) { float4 s[30]; }; cbuffer O : register(b5) { float4 o[4]; }; cbuffer B : register(b6) { float4 b[3]; };
struct V { float4 p : SV_Position; float3 w : W; }; V main(float4 p : POSITION) { V v; float4 q = float4(dot(p, b[0]), dot(p, b[1]), dot(p, b[2]), 1); float4 r = float4(dot(q, o[0]), dot(q, o[1]), dot(q, o[2]), 1); v.w = r.xyz; v.p = float4(dot(r, s[0]), dot(r, s[1]), dot(r, s[2]), dot(r, s[3])); return v; })";
static const char* kGbPS = R"(
struct V { float4 p : SV_Position; float3 w : W; }; struct R { float4 a : SV_Target0, b : SV_Target1, c : SV_Target2; };
R main(V v) { R r; r.a = float4(v.w, 1); r.b = float4(normalize(cross(ddx(v.w), ddy(v.w))), 1); r.c = 1; return r; })";
static const char* kSunVS = "float4 main(uint id : SV_VertexID) : SV_Position { float2 p = float2((id << 1) & 2, id & 2); return float4(p * float2(2, -2) + float2(-1, 1), 0, 1); }";
static const char* kSunPS = "Texture2D<float> d : register(t2); Texture2D<float> m : register(t64); float4 main(float4 p : SV_Position) : SV_Target { return float4(m.Load(int3(p.xy, 0)), d.Load(int3(p.xy, 0)), 0, 1); }";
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
static ID3D11VertexShader *g_shVS, *g_gbVS, *g_sunVS; static ID3D11PixelShader *g_gbPS, *g_sunPS; static ID3D11GeometryShader* g_so; static ID3D11InputLayout* g_il;
static ID3D11DepthStencilView* g_shDSV; static ID3D11RasterizerState* g_rs; static ID3D11DepthStencilState* g_dssW; static ID3D11DepthStencilState* g_dssR;
static ID3D11Texture2D* g_depth; static ID3D11DepthStencilView* g_depthDSV; static ID3D11DepthStencilView* g_depthRO; static ID3D11ShaderResourceView* g_depthSRV; static ID3D11RenderTargetView* g_rt[4]; static ID3D11Texture2D* g_rtT[4];
static UINT W = 0, H = 0;
static void mkBuf(ID3D11Buffer** b, UINT n, UINT bind, const void* d, bool dyn) { D3D11_BUFFER_DESC bd{}; bd.ByteWidth = n; bd.BindFlags = bind; bd.Usage = dyn ? D3D11_USAGE_DYNAMIC : D3D11_USAGE_DEFAULT; bd.CPUAccessFlags = dyn ? D3D11_CPU_ACCESS_WRITE : 0; D3D11_SUBRESOURCE_DATA sd{}; sd.pSysMem = d; HR(D->CreateBuffer(&bd, d ? &sd : nullptr, b)); }
static void put(ID3D11DeviceContext* c, ID3D11Buffer* b, const void* d, size_t n) { D3D11_MAPPED_SUBRESOURCE m; HR(c->Map(b, 0, D3D11_MAP_WRITE_DISCARD, 0, &m)); memcpy(m.pData, d, n); c->Unmap(b, 0); }
static void screen(UINT w, UINT h) {
    W = w; H = h; D3D11_TEXTURE2D_DESC td{}; td.Width = w; td.Height = h; td.MipLevels = td.ArraySize = 1; td.SampleDesc.Count = 1; td.Format = DXGI_FORMAT_R32G8X24_TYPELESS; td.BindFlags = D3D11_BIND_DEPTH_STENCIL | D3D11_BIND_SHADER_RESOURCE;
    HR(D->CreateTexture2D(&td, nullptr, &g_depth)); D3D11_DEPTH_STENCIL_VIEW_DESC dd{}; dd.Format = DXGI_FORMAT_D32_FLOAT_S8X24_UINT; dd.ViewDimension = D3D11_DSV_DIMENSION_TEXTURE2D; HR(D->CreateDepthStencilView(g_depth, &dd, &g_depthDSV)); dd.Flags = D3D11_DSV_READ_ONLY_DEPTH; HR(D->CreateDepthStencilView(g_depth, &dd, &g_depthRO));
    D3D11_SHADER_RESOURCE_VIEW_DESC sv{}; sv.Format = DXGI_FORMAT_R32_FLOAT_X8X24_TYPELESS; sv.ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2D; sv.Texture2D.MipLevels = 1; HR(D->CreateShaderResourceView(g_depth, &sv, &g_depthSRV));
    td.Format = DXGI_FORMAT_R32G32B32A32_FLOAT; td.BindFlags = D3D11_BIND_RENDER_TARGET; for (int i = 0; i < 4; i++) { HR(D->CreateTexture2D(&td, nullptr, &g_rtT[i])); HR(D->CreateRenderTargetView(g_rtT[i], nullptr, &g_rt[i])); }
}
static std::vector<float> readTex(ID3D11Texture2D* t) { D3D11_TEXTURE2D_DESC d; t->GetDesc(&d); D3D11_TEXTURE2D_DESC s = d; s.Usage = D3D11_USAGE_STAGING; s.BindFlags = 0; s.CPUAccessFlags = D3D11_CPU_ACCESS_READ; s.MiscFlags = 0; ID3D11Texture2D* st; HR(D->CreateTexture2D(&s, nullptr, &st)); I->CopyResource(st, t); D3D11_MAPPED_SUBRESOURCE m; HR(I->Map(st, 0, D3D11_MAP_READ, 0, &m)); std::vector<float> o((size_t)d.Width * d.Height * 4); for (UINT y = 0; y < d.Height; y++) memcpy(&o[(size_t)y * d.Width * 4], (char*)m.pData + (size_t)y * m.RowPitch, d.Width * 16); I->Unmap(st, 0); st->Release(); return o; }

// lo que hace hooks.cpp RtShadowTry
static void capture(ID3D11DeviceContext* c, int person, int part, int cas) {
    if (!RtShadowCaptureOn()) return; const Part& p = g_parts[part]; ID3D11Buffer* so = nullptr; UINT off = 0;
    const int what = RtShadowWant(c, 1000ull + person * 100ull + part, cas, p.count, &so, &off); if (!what) return;
    c->GSSetShader(g_so, nullptr, 0); c->SOSetTargets(1, &so, &off); c->DrawIndexed(what == 1 ? p.count : 3, p.start, 0); ID3D11Buffer* n = nullptr; UINT z = 0; c->SOSetTargets(1, &n, &z); c->GSSetShader(nullptr, nullptr, 0);
}
struct Cam { V3 eye, at; float fovY; D3D11_VIEWPORT vp; };
static M4 camPV(const Cam& c) { const V3 Z = norm(c.at - c.eye), X = norm(cross({ 0, 1, 0 }, Z)), Y = cross(Z, X); M4 P{}; const float n = 0.1f, f = 500.0f, s = 1.0f / tanf(c.fovY * 0.5f); P.m[0] = s * c.vp.Height / c.vp.Width; P.m[5] = s; P.m[10] = -n / (f - n); P.m[11] = n * f / (f - n); P.m[14] = 1; return mul(P, rowsView(X, Y, Z, c.eye)); }
struct Lists { ID3D11CommandList *sh, *gb, *sun; };
static ID3D11DeviceContext *cSh, *cGb, *cSun; static ID3D11ShaderResourceView* g_mask = nullptr;
static void common(ID3D11DeviceContext* c) { const UINT st = 12, z = 0; c->IASetVertexBuffers(0, 1, &g_vb, &st, &z); c->IASetIndexBuffer(g_ib, DXGI_FORMAT_R32_UINT, 0); c->IASetInputLayout(g_il); c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST); c->RSSetState(g_rs); }
static ID3D11CommandList* finish(ID3D11DeviceContext* c) { ID3D11CommandList* l = nullptr; HR(c->FinishCommandList(FALSE, &l)); RtShadowOnFinish(c, l); return l; }
static ID3D11CommandList* recShadows(const std::vector<Person>& ps, V3 sun) {
    ID3D11DeviceContext* c = cSh; common(c); c->OMSetRenderTargets(0, nullptr, g_shDSV); c->ClearDepthStencilView(g_shDSV, D3D11_CLEAR_DEPTH, 0, 0); c->VSSetShader(g_shVS, nullptr, 0); c->PSSetShader(nullptr, nullptr, 0);
    const V3 Z = sun * -1.0f, X = norm(cross({ 0, 1, 0 }, Z)), Y = cross(Z, X);
    for (int cas = 0; cas < 3; cas++) {   // como el log: vista de la luz con traslacion propia de cada cascada, proyeccion ortografica con z invertida
        const float half = cas == 0 ? 8.0f : cas == 1 ? 25.0f : 80.0f; const M4 V = rowsView(X, Y, Z, sun * 60.0f + V3{ cas * 1.5f, 0, cas * -0.7f }); M4 P{}; P.m[0] = -1 / half; P.m[5] = -1 / half; P.m[3] = -0.0002f; P.m[10] = -1 / 200.0f; P.m[11] = 1; P.m[15] = 1;
        float b2[120] = {}; const M4 PV = mul(P, V); memcpy(b2, PV.m, 64); memcpy(b2 + 16, P.m, 64); memcpy(b2 + 32, V.m, 64); put(c, g_b2sh, b2, 480); c->VSSetConstantBuffers(2, 1, &g_b2sh);
        D3D11_VIEWPORT vp{ 0, cas * 512.0f, 512, 512, 0, 1 }; c->RSSetViewports(1, &vp);
        for (int i = 0; i < (int)ps.size(); i++) { const M4 VW = mul(V, worldOf(ps[i])); put(c, g_b5, VW.m, 64); c->VSSetConstantBuffers(5, 1, &g_b5); c->VSSetConstantBuffers(6, 1, &g_bones[i]);
            for (int k = 0; k < (int)g_parts.size(); k++) { c->DrawIndexed(g_parts[k].count, g_parts[k].start, 0); capture(c, i, k, cas); } }
    }
    return finish(c);
}
static ID3D11CommandList* recGB(const std::vector<Person>& ps, const Cam& cam) {
    ID3D11DeviceContext* c = cGb; common(c); c->OMSetRenderTargets(3, g_rt, g_depthDSV); const float z[4] = {}; for (int i = 0; i < 3; i++) c->ClearRenderTargetView(g_rt[i], z); c->ClearDepthStencilView(g_depthDSV, D3D11_CLEAR_DEPTH | D3D11_CLEAR_STENCIL, 0, 0); c->OMSetDepthStencilState(g_dssW, 0);
    c->RSSetViewports(1, &cam.vp); c->VSSetShader(g_gbVS, nullptr, 0); c->PSSetShader(g_gbPS, nullptr, 0); float b2[120] = {}; const M4 PV = camPV(cam); memcpy(b2, PV.m, 64); put(c, g_b2gb, b2, 480); c->VSSetConstantBuffers(2, 1, &g_b2gb);
    RtShadowNoteScene(c); const M4 id = ident(); put(c, g_b5, id.m, 64); c->VSSetConstantBuffers(5, 1, &g_b5); c->VSSetConstantBuffers(6, 1, &g_bones[0]);
    { const UINT st = 12, o = 0; c->IASetVertexBuffers(0, 1, &g_groundVB, &st, &o); c->Draw(6, 0); c->IASetVertexBuffers(0, 1, &g_vb, &st, &o); }
    for (int i = 0; i < (int)ps.size(); i++) { const M4 w = worldOf(ps[i]); put(c, g_b5, w.m, 64); c->VSSetConstantBuffers(5, 1, &g_b5); c->VSSetConstantBuffers(6, 1, &g_bones[i]); for (auto& p : g_parts) c->DrawIndexed(p.count, p.start, 0); }
    return finish(c);
}
static ID3D11CommandList* recSun(const Cam& cam) {
    ID3D11DeviceContext* c = cSun; c->OMSetRenderTargets(1, &g_rt[3], g_depthRO); c->OMSetDepthStencilState(g_dssR, 0); c->RSSetViewports(1, &cam.vp); c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST); c->RSSetState(g_rs); c->VSSetShader(g_sunVS, nullptr, 0); c->PSSetShader(g_sunPS, nullptr, 0);
    c->PSSetShaderResources(2, 1, &g_depthSRV); ID3D11ShaderResourceView* m = RtShadowBeforeSun(c); g_mask = m; c->PSSetShaderResources(64, 1, &m); c->Draw(3, 0); return finish(c);
}
static void exec(ID3D11CommandList* l) { RtShadowBeforeExec(I, l); I->ExecuteCommandList(l, FALSE); l->Release(); }
static void present() { static ID3D11Query* q = nullptr; if (!q) { const D3D11_QUERY_DESC d{ D3D11_QUERY_EVENT, 0 }; HR(D->CreateQuery(&d, &q)); } I->End(q); I->Flush(); BOOL ok = FALSE; while (I->GetData(q, &ok, sizeof ok, 0) == S_FALSE) Sleep(0); s_present++; RtShadowPresent(); }   // espera a la placa: asi la prueba da siempre lo mismo

static bool hitTri(V3 o, V3 d, V3 a, V3 b, V3 c, float& t) { const V3 e1 = b - a, e2 = c - a, p = cross(d, e2); const float det = dot(e1, p); if (fabsf(det) < 1e-12f) return false; const float id = 1 / det; const V3 s = o - a; const float u = dot(s, p) * id; if (u < 0 || u > 1) return false; const V3 q = cross(s, e1); const float v = dot(d, q) * id; if (v < 0 || u + v > 1) return false; t = dot(e2, q) * id; return t > 0; }
// distancia al primer choque (o -1) y quien tapa
static float traceCPU(const std::vector<Person>& ps, V3 o, V3 d, float tmin, int& who) { float best = -1; who = -1;
    for (int i = 0; i < (int)ps.size(); i++) { const float c = cosf(ps[i].yaw), s = sinf(ps[i].yaw); const V3 r = o - ps[i].pos; const V3 lo{ c * r.x - s * r.z, r.y, s * r.x + c * r.z }, ld{ c * d.x - s * d.z, d.y, s * d.x + c * d.z };
        for (auto& p : g_parts) { const V3 m = p.c - lo; const float b = dot(m, ld), h2 = dot(m, m) - b * b; if (h2 > p.rad * p.rad || b < -p.rad) continue;
            for (size_t k = 0; k < p.ix.size(); k += 3) { float t; if (hitTri(lo, ld, p.v[p.ix[k]], p.v[p.ix[k + 1]], p.v[p.ix[k + 2]], t) && t > tmin && (best < 0 || t < best)) { best = t; who = i; } } } }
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
    int gN = 0, gShadow = 0, gLit = 0, gMiss = 0, gFalse = 0, pen = 0, bN = 0, bMiss = 0, bFalse = 0, bShadow = 0, dark = 0; const float reach = sqrtf(ord[(std::min)(nearN, (int)ord.size()) - 1].first);
    for (UINT y = 0; y < H; y += 6) for (UINT x = 0; x < W; x += 6) { const size_t i = (size_t)y * W + x; const float m = sunRT[i * 4]; if (pos[i * 4 + 3] < 0.5f) continue; const V3 P{ pos[i * 4], pos[i * 4 + 1], pos[i * 4 + 2] };
        if (m < 0.98f) dark++; if (expectOff) continue; if (sqrtf(dot(P - cam.eye, P - cam.eye)) > 0.7f * reach && nearN < (int)ps.size()) continue;
        int who; if (P.y < 0.001f) { const float t = traceCPU(ps, P + V3{ 0, 0.004f, 0 }, sun, 0, who); gN++; if (m > 0.05f && m < 0.95f) { pen++; continue; } if (t > 0 && t < 39.0f && !isNear(who)) continue; if (t > 0 && t < 39.0f) { gShadow++; if (m > 0.5f) gMiss++; } else { gLit++; if (m < 0.5f) gFalse++; } }
        else { V3 n{ nor[i * 4], nor[i * 4 + 1], nor[i * 4 + 2] }; if (dot(n, cam.eye - P) < 0) n = n * -1.0f; const float nl = dot(n, sun); if (nl < 0.25f || (m > 0.05f && m < 0.95f)) continue; const float t = traceCPU(ps, P + n * 0.01f, sun, 0.05f, who); bN++; if (t > 0 && !isNear(who)) continue; if (t > 0.75f && t < 39.0f) { bShadow++; if (m > 0.5f) bMiss++; } else if (t < 0 && m < 0.5f) bFalse++; } }
    Log("%s: piso %d puntos (%d en sombra, %d al sol, %d penumbra), cuerpo %d (%d en sombra)", name, gN, gShadow, gLit, pen, bN, bShadow);
    if (expectOff) { check(dark == 0, "camara abierta: mascara toda blanca (puntos oscuros)", dark); return; }
    check(gShadow > 40, "hay sombra en el piso para comparar", gShadow); if (!strcmp(name, "cuerpo_a_cuerpo")) check(bShadow > 40, "hay sombra en los cuerpos para comparar", bShadow);
    check(gMiss <= 0.01 * gShadow + 1, "piso: sombra que falta", gShadow ? (double)gMiss / gShadow : 0); check(gFalse <= 0.004 * gLit + 1, "piso: sombra de mas", gLit ? (double)gFalse / gLit : 0);
    check(bMiss <= 0.03 * bShadow + 2, "cuerpo: sombra que falta", bShadow ? (double)bMiss / bShadow : 0); check(bFalse <= 0.004 * bN + 1, "cuerpo: sombra de mas", bN ? (double)bFalse / bN : 0);
}
static void mesh(int seg) { g_v.clear(); g_i.clear(); g_parts.clear();
    capsule({ 0, 1.0f, 0 }, { 0, 1.4f, 0 }, 0.17f, seg); capsule({ 0, 1.68f, 0 }, { 0, 1.72f, 0.01f }, 0.11f, seg); capsule({ -0.24f, 1.42f, 0 }, { -0.42f, 0.95f, 0.2f }, 0.05f, seg); capsule({ 0.24f, 1.42f, 0 }, { 0.5f, 1.35f, 0.35f }, 0.05f, seg); capsule({ -0.1f, 0.95f, 0 }, { -0.13f, 0.09f, 0.15f }, 0.08f, seg); capsule({ 0.1f, 0.95f, 0 }, { 0.14f, 0.09f, -0.25f }, 0.08f, seg);
    if (g_vb) g_vb->Release(); if (g_ib) g_ib->Release(); mkBuf(&g_vb, (UINT)g_v.size() * 12, D3D11_BIND_VERTEX_BUFFER, g_v.data(), false); mkBuf(&g_ib, (UINT)g_i.size() * 4, D3D11_BIND_INDEX_BUFFER, g_i.data(), false); Log("persona: %u triangulos en %d mallas", (UINT)g_i.size() / 3, (int)g_parts.size()); }

int wmain(int argc, wchar_t** argv) {
    s_shDir = argc > 1 ? argv[1] : L"."; s_logF = fopen("rayos_prueba.txt", "w");
    IDXGIFactory4* f = nullptr; HR(CreateDXGIFactory1(__uuidof(IDXGIFactory4), (void**)&f)); IDXGIAdapter* a = nullptr; HR(f->EnumWarpAdapter(__uuidof(IDXGIAdapter), (void**)&a));
    const D3D_FEATURE_LEVEL fl[] = { D3D_FEATURE_LEVEL_11_1, D3D_FEATURE_LEVEL_11_0 }; HRESULT hr = D3D11CreateDevice(a, D3D_DRIVER_TYPE_UNKNOWN, nullptr, D3D11_CREATE_DEVICE_DEBUG, fl, 2, D3D11_SDK_VERSION, &D, nullptr, &I); const bool dbg = SUCCEEDED(hr);
    if (!dbg) HR(D3D11CreateDevice(a, D3D_DRIVER_TYPE_UNKNOWN, nullptr, 0, fl, 2, D3D11_SDK_VERSION, &D, nullptr, &I)); Log("D3D11 WARP listo, capa de depuracion: %s", dbg ? "si" : "no");
    g_dev.dev = D; g_dev.imm = I; g_cfg.live[800][0] = 1;
    ID3D11InfoQueue* iq = nullptr; if (dbg) { D->QueryInterface(__uuidof(ID3D11InfoQueue), (void**)&iq); if (iq) iq->SetMessageCountLimit(4096); }
    { ID3DBlob* b = comp(kShVS, "vs_5_0"); HR(D->CreateVertexShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &g_shVS)); const D3D11_INPUT_ELEMENT_DESC ie{ "POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 0, D3D11_INPUT_PER_VERTEX_DATA, 0 }; HR(D->CreateInputLayout(&ie, 1, b->GetBufferPointer(), b->GetBufferSize(), &g_il));
      const D3D11_SO_DECLARATION_ENTRY e{ 0, "SV_Position", 0, 0, 4, 0 }; const UINT st = 16; HR(D->CreateGeometryShaderWithStreamOutput(b->GetBufferPointer(), b->GetBufferSize(), &e, 1, &st, 1, D3D11_SO_NO_RASTERIZED_STREAM, nullptr, &g_so)); }
    { ID3DBlob* b = comp(kGbVS, "vs_5_0"); HR(D->CreateVertexShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &g_gbVS)); b = comp(kGbPS, "ps_5_0"); HR(D->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &g_gbPS)); b = comp(kSunVS, "vs_5_0"); HR(D->CreateVertexShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &g_sunVS)); b = comp(kSunPS, "ps_5_0"); HR(D->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &g_sunPS)); }
    mkBuf(&g_b2sh, 480, D3D11_BIND_CONSTANT_BUFFER, nullptr, true); mkBuf(&g_b2gb, 480, D3D11_BIND_CONSTANT_BUFFER, nullptr, true); mkBuf(&g_b5, 64, D3D11_BIND_CONSTANT_BUFFER, nullptr, true); const float bone[12] = { 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0 }; g_bones.resize(25); for (auto& b : g_bones) mkBuf(&b, 48, D3D11_BIND_CONSTANT_BUFFER, bone, false);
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
        ID3D11CommandList* early = nullptr; std::vector<Person> cur = ps, next = ps; const double t0 = Now();
        for (int k = 0; k < frames; k++) { cur = next; for (int i = 0; i < (int)next.size(); i++) { next[i].pos.x += 0.05f * ((i & 1) ? 1 : -1); next[i].yaw += 0.03f; }
            ID3D11CommandList* sh = early ? early : recShadows(cur, sun); early = nullptr; const Cam c = cam(k); ID3D11CommandList* gb = recGB(cur, c); ID3D11CommandList* su = recSun(c); exec(sh); exec(gb); exec(su);
            if (k == frames - 1) compare(name, cur, c, sun, nearN, off);
            if (ahead && k < frames - 1) early = recShadows(next, sun);   // el juego empieza el cuadro siguiente antes del Present de este
            present(); }
        Log("  %d cuadros en %.1f s, mascara %s", frames, Now() - t0, g_mask ? "puesta" : "NO");
    };
    auto full = [](UINT w, UINT h) { return D3D11_VIEWPORT{ 0, 0, (float)w, (float)h, 0, 1 }; };
    mesh(24);
    const std::vector<Person> four = { { { 0, 0, 0 }, 0.3f }, { { 1.1f, 0, 0.9f }, 1.2f }, { { -1.3f, 0, 0.6f }, 2.5f }, { { 0.4f, 0, 2.6f }, 4.0f } };
    run("cerca", four, [&](int k) { return Cam{ { 0.2f * k * 0.1f, 2.0f, -5.0f }, { 0.1f, 0.8f, 0.6f }, 0.7f, full(1280, 720) }; }, 1280, 720, 14, 4, false, false);
    run("camara_que_gira", four, [&](int k) { const float g = 0.12f * k; return Cam{ { 5.5f * sinf(g), 1.7f, -5.5f * cosf(g) }, { 0, 0.8f, 0.6f }, 0.7f, full(1280, 720) }; }, 1280, 720, 16, 4, false, true);
    // sol a la espalda de la camara y gente encimada: sombra de uno sobre el cuerpo del otro y de los brazos sobre el propio cuerpo
    const std::vector<Person> tight = { { { 0, 0, 0 }, 0.3f }, { { -0.45f, 0, 0.6f }, 1.2f }, { { 0.9f, 0, 0.1f }, 5.5f }, { { 0.5f, 0, 0.75f }, 4.0f } };
    run("cuerpo_a_cuerpo", tight, [&](int k) { return Cam{ { 1.6f + 0.02f * k, 1.7f, 4.2f }, { 0.1f, 0.95f, 0.2f }, 0.65f, full(1280, 720) }; }, 1280, 720, 6, 4, false, false);
    run("vista_del_editar", four, [&](int) { return Cam{ { 0, 1.6f, -4.5f }, { 0, 0.9f, 0.4f }, 0.8f, D3D11_VIEWPORT{ 240, 0, 900, 720, 0, 1 } }; }, 1280, 720, 14, 4, false, false);
    std::vector<Person> all; for (int i = 0; i < 25; i++) all.push_back({ { (i % 5) * 3.1f - 6.0f + 0.4f * (i / 5), 0, (i / 5) * 3.4f - 1.0f }, i * 0.7f });
    run("camara_abierta", all, [&](int) { return Cam{ { 0, 21, -60 }, { 0, 0, 5 }, 0.45f, full(1280, 720) }; }, 1280, 720, 10, 4, true, false);
    mesh(66);   // ~52 mil triangulos por persona: 25 = 1.3 millones, como el log del partido
    run("cancha_llena", all, [&](int k) { return Cam{ { -5.5f + 0.02f * k, 1.9f, -6.0f }, { -4.5f, 0.8f, 0.5f }, 0.7f, full(1280, 720) }; }, 1280, 720, 14, 3, false, true);
    if (iq) { const UINT64 n = iq->GetNumStoredMessages(); int bad = 0; for (UINT64 i = 0; i < n; i++) { SIZE_T l = 0; iq->GetMessage(i, nullptr, &l); std::vector<char> b(l); auto* m = (D3D11_MESSAGE*)b.data(); if (SUCCEEDED(iq->GetMessage(i, m, &l)) && m->Severity <= D3D11_MESSAGE_SEVERITY_WARNING) { if (bad++ < 40) Log("D3D11: %s", m->pDescription); } } check(bad == 0, "avisos de la capa de depuracion del D3D11", bad); }
    Log(s_bad ? "RESULTADO: %d MAL" : "RESULTADO: TODO BIEN", s_bad); if (s_logF) fclose(s_logF); return s_bad ? 1 : 0;
}
