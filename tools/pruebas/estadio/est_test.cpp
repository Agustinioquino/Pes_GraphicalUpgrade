// PES21 FX (24/12 tc7k1c) - PRUEBA DEL ESTADIO EN LOS RAYOS SIN EL JUEGO. Usa rtestadio.cpp y rtshadow.cpp de verdad con un estadio de mentira
// (tribunas inclinadas, techo que sobresale, vigas, una torre, la cancha) dibujado como el motor hace su sombra: contextos diferidos, mapa cuadrado
// de 4096, camara paralela desde el sol. Compara el mapa del sol y el volumen de luz con la misma cuenta hecha en la CPU contra las piezas exactas,
// y lee los dos con la funcion de los shaders (pes_estadio.hlsli). Despues cambia el sol y lo pide de nuevo. Sale 0 si todo da bien.
#include "core.h"
#include <d3d11_1.h>
#include <dxgi1_4.h>
#include <dxgi1_3.h>
#include <d3dcompiler.h>
#include <cstdarg>
#include <cstdio>
#include <cmath>
#include <algorithm>
#include <string>
#include <vector>
#include <random>

namespace fx {
Config g_cfg; std::mutex g_cfgMutex; DeviceState g_dev; UINT g_bbW = 1920, g_bbH = 1080;
static int s_present = 1; static bool s_redraw = false;
int PresentNo() { return s_present; }
int GpuZoneBegin(ID3D11DeviceContext*, int) { return -1; } void GpuZoneEnd(ID3D11DeviceContext*, int) {}
double Now() { static LARGE_INTEGER f, z; LARGE_INTEGER t; if (!f.QuadPart) { QueryPerformanceFrequency(&f); QueryPerformanceCounter(&z); } QueryPerformanceCounter(&t); return (double)(t.QuadPart - z.QuadPart) / (double)f.QuadPart; }
void Log(const char* fmt, ...) { static FILE* lf = fopen("estadio_prueba.txt", "w"); char b[4096]; va_list a; va_start(a, fmt); vsnprintf(b, sizeof b, fmt, a); va_end(a); printf("%s\n", b); fflush(stdout); if (lf) { fprintf(lf, "%s\n", b); fflush(lf); } }
static std::wstring s_shDir;
ID3DBlob* CompileNamedShader(const wchar_t* file, const char* profile) {
    ID3DBlob* b = nullptr; ID3DBlob* e = nullptr; HRESULT hr = D3DCompileFromFile((s_shDir + L"\\" + file).c_str(), nullptr, D3D_COMPILE_STANDARD_FILE_INCLUDE, "main", profile, D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &b, &e);
    if (e) { Log("%ls: %s", file, (const char*)e->GetBufferPointer()); e->Release(); } return SUCCEEDED(hr) ? b : nullptr;
}
std::string StadiumPassText() { return "prueba"; } bool StadiumShadowRedraw() { s_redraw = true; return true; }
}
using namespace fx;
#define HR(x) do { HRESULT h_ = (x); if (FAILED(h_)) { Log("ERROR %d %s 0x%08x", __LINE__, #x, (unsigned)h_); exit(2); } } while (0)
struct V3 { float x, y, z; };
static V3 operator+(V3 a, V3 b) { return { a.x + b.x, a.y + b.y, a.z + b.z }; } static V3 operator-(V3 a, V3 b) { return { a.x - b.x, a.y - b.y, a.z - b.z }; } static V3 operator*(V3 a, float s) { return { a.x * s, a.y * s, a.z * s }; }
static float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; } static V3 cross(V3 a, V3 b) { return { a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x }; } static V3 norm(V3 a) { return a * (1.0f / sqrtf(dot(a, a))); }
static int g_bad = 0; static void check(bool ok, const char* w, double v) { Log("  %s %s (%.4f)", ok ? "bien" : "MAL ", w, v); if (!ok) g_bad++; }

// ---- el estadio: paralelogramos exactos para la CPU, cortados en triangulos chicos para la placa
struct Quad { V3 o, u, v; int nu, nv; bool inst; };
static std::vector<Quad> g_q; static std::vector<V3> g_tri; struct Dr { UINT at, n, inst; }; static std::vector<Dr> g_dr; static const int kInst = 24; static const float kStep = 5.0f;
static void quad(V3 o, V3 u, V3 v, int nu, int nv) { const UINT at = (UINT)g_tri.size(); for (int i = 0; i < nu; i++) for (int j = 0; j < nv; j++) { auto P = [&](int a, int b) { return o + u * ((float)a / nu) + v * ((float)b / nv); }; const V3 a = P(i, j), b = P(i + 1, j), c = P(i + 1, j + 1), d = P(i, j + 1); for (V3 x : { a, b, c, a, c, d }) g_tri.push_back(x); }
    g_q.push_back({ o, u, v, nu, nv, false }); g_dr.push_back({ at, (UINT)g_tri.size() - at, 0 }); }
static void box(V3 a, V3 b, int inst) { const V3 d = b - a, X{ d.x, 0, 0 }, Y{ 0, d.y, 0 }, Z{ 0, 0, d.z }; const UINT at = (UINT)g_tri.size(); const Quad f[6] = { { a, X, Y }, { a, X, Z }, { a, Y, Z }, { a + X, Y, Z }, { a + Y, X, Z }, { a + Z, X, Y } };
    for (auto& q : f) { for (V3 x : { q.o, q.o + q.u, q.o + q.u + q.v, q.o, q.o + q.u + q.v, q.o + q.v }) g_tri.push_back(x); for (int i = 0; i < (inst ? inst : 1); i++) g_q.push_back({ q.o + V3{ i * kStep, 0, 0 }, q.u, q.v, 1, 1, false }); } g_dr.push_back({ at, (UINT)g_tri.size() - at, (UINT)inst }); }
static void stadium() {
    for (int s = -1; s <= 1; s += 2) { const float f = (float)s;
        quad({ -80, 1, 47 * f }, { 160, 0, 0 }, { 0, 21, 35 * f }, 260, 90); quad({ 66 * f, 1, -60 }, { 0, 0, 120 }, { 26 * f, 17, 0 }, 200, 60);   // tribunas
        quad({ -90, 27, 38 * f }, { 180, 0, 0 }, { 0, 4, 46 * f }, 300, 90); quad({ 90 * f, 0, -84 }, { 0, 0, 168 }, { 0, 26, 0 }, 160, 40); quad({ -90, 0, 84 * f }, { 180, 0, 0 }, { 0, 31, 0 }, 160, 40); }   // techos y paredes
    box({ -60, 30, -30 }, { -59.6f, 30.5f, 30 }, kInst);   // vigas finas que cruzan la cancha: semisombra ancha
    box({ -76, 0, -58 }, { -73, 55, -55 }, 0); box({ 57, 0, 2 }, { 57.12f, 2.44f, 2.12f }, 0);   // torre, y un palo pegado al piso: borde nitido
}
static const float kFarT = 500.0f; static V3 g_n;
static float traceT(V3 o, V3 d, float t0, float t1) { float best = -1; for (auto& q : g_q) { const V3 n = cross(q.u, q.v); const float dn = dot(n, d); if (fabsf(dn) < 1e-9f) continue; const float t = dot(n, q.o - o) / dn; if (t <= t0 || t >= (best > 0 ? best : t1)) continue; const V3 h = o + d * t - q.o; const float uu = dot(q.u, q.u), vv = dot(q.v, q.v), uv = dot(q.u, q.v), hu = dot(h, q.u), hv = dot(h, q.v), D = uu * vv - uv * uv, a = (hu * vv - hv * uv) / D, b = (hv * uu - hu * uv) / D; if (a < 0 || a > 1 || b < 0 || b > 1) continue; best = t; g_n = norm(n); } return best; }
static float sunVis(V3 o, V3 L, int n = 600) { const V3 T = norm(cross(fabsf(L.y) < 0.9f ? V3{ 0, 1, 0 } : V3{ 1, 0, 0 }, L)), B = cross(L, T); int hit = 0; for (int i = 0; i < n; i++) { const float r = sqrtf((i + 0.5f) / n) * 0.0047f, a = i * 2.3999632f; hit += traceT(o, norm(L + (T * cosf(a) + B * sinf(a)) * r), 0, kFarT) > 0; } return 1 - (float)hit / n; }
// luz de alrededor con la definicion de pes_est_luz_cs, por integracion con normal N y muchos rayos
static void around(V3 P, V3 N, V3 L, float o[4]) { const int n = 6000; double a[4] = {}, w = 0; for (int k = 0; k < n; k++) { const float y = 1 - 2 * (k + 0.5f) / n, r = sqrtf((std::max)(1 - y * y, 0.0f)), an = k * 2.3999632f; const V3 d{ cosf(an) * r, y, sinf(an) * r }; const float c = dot(d, N); if (c <= 0) continue; w += c;
        const float t = traceT(P, d, 0, d.y < -1e-4f ? (std::min)(kFarT, P.y / -d.y) : kFarT); if (t < 0) { if (d.y >= 0) a[3] += c; continue; } V3 hn = g_n; if (dot(hn, d) > 0) hn = hn * -1.0f; const float nl = dot(hn, L); const float up = 0.5f + 0.5f * hn.y; float E = 0.6f * 0.15f * L.y * (1 - up) + 0.15f * up; if (nl > 0.02f && traceT(P + d * t + hn * 0.02f, L, 0.01f, kFarT) < 0) E += nl; const float s[3] = { 0.24f, 0.22f, 0.20f }; for (int j = 0; j < 3; j++) a[j] += c * s[j] * E; } for (int j = 0; j < 4; j++) o[j] = (float)(a[j] / w); }

static ID3D11Device* D; static ID3D11DeviceContext* I;
static const char* kVS = "cbuffer S : register(b2) { float4 s[30]; }; float4 main(float3 p : POSITION, uint i : SV_InstanceID) : SV_Position { float4 q = float4(p + float3(i * 5.0, 0, 0), 1); return float4(dot(q, s[0]), dot(q, s[1]), dot(q, s[2]), dot(q, s[3])); }";
static const char* kVS1 = "cbuffer S : register(b2) { float4 s[30]; }; struct V { float2 t : TEXCOORD0; float4 p : SV_Position; }; V main(float3 p : POSITION) { V v; float4 q = float4(p, 1); v.t = p.xy; v.p = float4(dot(q, s[0]), dot(q, s[1]), dot(q, s[2]), dot(q, s[3])); return v; }";
static const char* kCS = "Texture1D<float4> IniParams : register(t120);\n#include \"pes_estadio.hlsli\"\nStructuredBuffer<float4> P : register(t0); StructuredBuffer<float4> N : register(t1); RWStructuredBuffer<float4> O : register(u0);\n"
    "[numthreads(64,1,1)] void main(uint3 i : SV_DispatchThreadID) { float4 e; float c; bool ok = PESEstLuz(P[i.x].xyz, N[i.x].xyz, e, c); O[i.x * 2] = float4(PESEstSol(0.5, P[i.x].xyz), c, e.a, ok); O[i.x * 2 + 1] = e; }";
static ID3DBlob* comp(const char* src, const char* prof, const char* dir = nullptr) { ID3DBlob* b = nullptr; ID3DBlob* e = nullptr; HRESULT hr = D3DCompile(src, strlen(src), dir, nullptr, dir ? D3D_COMPILE_STANDARD_FILE_INCLUDE : nullptr, "main", prof, 0, 0, &b, &e); if (e) Log("%s", (const char*)e->GetBufferPointer()); if (FAILED(hr)) exit(2); return b; }
static ID3D11Buffer* buf(UINT bytes, UINT bind, const void* p, UINT stride = 0, bool dyn = false) { D3D11_BUFFER_DESC d{}; d.ByteWidth = bytes; d.BindFlags = bind; d.Usage = dyn ? D3D11_USAGE_DYNAMIC : D3D11_USAGE_DEFAULT; d.CPUAccessFlags = dyn ? D3D11_CPU_ACCESS_WRITE : 0; d.StructureByteStride = stride; d.MiscFlags = stride ? D3D11_RESOURCE_MISC_BUFFER_STRUCTURED : 0; D3D11_SUBRESOURCE_DATA s{ p }; ID3D11Buffer* b = nullptr; HR(D->CreateBuffer(&d, p ? &s : nullptr, &b)); return b; }
static ID3D11VertexShader *g_vs, *g_vs1; static ID3D11InputLayout* g_il; static int g_lay[2]; static ID3D11Buffer *g_vb, *g_b2, *g_pitch; static ID3D11DepthStencilView* g_dsv; static ID3D11DeviceContext* g_def[2]; static IDXGIAdapter3* g_ad;
static float vram() { DXGI_QUERY_VIDEO_MEMORY_INFO i{}; if (g_ad) g_ad->QueryVideoMemoryInfo(0, DXGI_MEMORY_SEGMENT_GROUP_LOCAL, &i); return i.CurrentUsage / 1048576.0f; }

// la pasada del motor: todo el estadio desde el sol, en dos listas que se ejecutan al reves de como se grabaron
// jit = corrimiento de medio punto de cada uno de los 4 cuadros; antes y despues van dibujos de los jugadores (cascada chica) con el MISMO buffer reescrito
static void drawPass(V3 L, int jit = 0) {
    const V3 X = norm(cross({ 0, 0, 1 }, L)), Y = cross(L, X); float m[120] = {}; const V3 ax[3] = { X * (1 / 135.0f), Y * (1 / 115.0f), L * (-1 / 400.0f) }; for (int i = 0; i < 3; i++) { m[i * 4] = ax[i].x; m[i * 4 + 1] = ax[i].y; m[i * 4 + 2] = ax[i].z; } m[11] = 0.5f; m[15] = 1; m[3] = (jit & 1) * 0.5f / 4096; m[7] = (jit >> 1) * 0.5f / 4096; float mc[120]; memcpy(mc, m, sizeof m); for (int i = 0; i < 8; i++) mc[i] *= 9.0f;
    ID3D11CommandList* cl[2] = {}; for (int t = 0; t < 2; t++) { ID3D11DeviceContext* c = g_def[t]; auto mat = [&](const float* q) { D3D11_MAPPED_SUBRESOURCE mp; HR(c->Map(g_b2, 0, D3D11_MAP_WRITE_DISCARD, 0, &mp)); memcpy(mp.pData, q, sizeof m); c->Unmap(g_b2, 0); };
        if (!t) c->ClearDepthStencilView(g_dsv, D3D11_CLEAR_DEPTH, 1, 0); D3D11_VIEWPORT vp{ 0, (float)(jit % 3) * 4096, 4096, 4096, 0, 1 }; c->RSSetViewports(1, &vp); c->OMSetRenderTargets(0, nullptr, g_dsv); const int k = EstadioBind(0, nullptr, g_dsv); c->IASetInputLayout(g_il); c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST); c->VSSetConstantBuffers(2, 1, &g_b2); const UINT st = 12, z = 0;
        auto dr = [&](ID3D11Buffer* vb, UINT at, UINT n, UINT inst, int lay) { c->IASetVertexBuffers(0, 1, &vb, &st, &z); c->VSSetShader(lay ? g_vs1 : g_vs, nullptr, 0); const UINT ni = inst ? inst : 1; c->DrawInstanced(n, ni, at, 0); EstTake q; if (k != 1 || !EstadioWant(c, n * ni, g_lay[lay], 100 + lay, 0, q)) return; c->GSSetShader(q.gs, nullptr, 0); c->SOSetTargets(1, &q.so, &q.off); c->DrawInstanced(n, ni, at, 0); ID3D11Buffer* nb = nullptr; c->SOSetTargets(1, &nb, &z); c->GSSetShader(nullptr, nullptr, 0); };
        auto deco = [&] { mat(mc); dr(g_vb, g_dr[0].at, g_dr[0].n, 0, 0); D3D11_VIEWPORT v2 = vp; v2.TopLeftY = 4096; c->RSSetViewports(1, &v2); mat(mc); dr(g_vb, g_dr[1].at, g_dr[1].n, 0, 0); c->RSSetViewports(1, &vp); }; deco(); mat(m);
        if (!t) dr(g_pitch, 0, 6, 0, 0); for (size_t i = 0; i < g_dr.size(); i++) if ((i & 1) == (size_t)t) dr(g_vb, g_dr[i].at, g_dr[i].n, g_dr[i].inst, g_dr[i].inst ? 0 : (int)(i / 2) & 1); dr(g_vb, g_dr[1].at, g_dr[1].n, 0, 1); deco();   // el segundo pedazo, repetido
        HR(c->FinishCommandList(FALSE, &cl[t])); }
    for (int t = 1; t >= 0; t--) { I->ExecuteCommandList(cl[t], FALSE); cl[t]->Release(); }
}
static void frame(bool sun);
static void pass4(V3 L) { for (int j = 0; j < 4; j++) { drawPass(L, j); frame(true); } }
static void frame(bool sun) { if (sun) EstadioNoteSun(); s_present++; EstadioPresent(); RtShadowPresent(); I->Flush(); Sleep(3); }

static void compare(const char* name, V3 L) {
    Log("== %s: sol %.3f %.3f %.3f", name, L.x, L.y, L.z); std::mt19937 rng(7); auto R = [&](float a, float b) { return a + (b - a) * (rng() / 4294967296.0f); };
    // mapa del sol, punto por punto
    ID3D11Resource* r = nullptr; ID3D11ShaderResourceView* sv = EstadioSRV(0); check(sv != nullptr, "hay mapa", sv != nullptr); if (!sv) return; sv->GetResource(&r); D3D11_TEXTURE2D_DESC td; ((ID3D11Texture2D*)r)->GetDesc(&td); td.Usage = D3D11_USAGE_STAGING; td.BindFlags = td.MiscFlags = 0; td.CPUAccessFlags = D3D11_CPU_ACCESS_READ; ID3D11Texture2D* st; HR(D->CreateTexture2D(&td, nullptr, &st)); I->CopyResource(st, r); D3D11_MAPPED_SUBRESOURCE m; HR(I->Map(st, 0, D3D11_MAP_READ, 0, &m)); const UINT bpp = td.Format == DXGI_FORMAT_R8_UNORM ? 1 : 2;
    { std::vector<unsigned char> im; const int w = 1024, h = 728; im.resize(w * h * 3); for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { const unsigned char v = ((unsigned char*)m.pData)[(size_t)y * 4 * m.RowPitch + x * 4 * bpp]; for (int k = 0; k < 3; k++) im[((size_t)(h - 1 - y) * w + x) * 3 + k] = v; } BITMAPFILEHEADER bf{}; bf.bfType = 0x4d42; bf.bfOffBits = 54; bf.bfSize = 54 + w * h * 3; BITMAPINFOHEADER bi{ 40, w, h, 1, 24 }; if (FILE* f = fopen((std::string("estadio_sol_") + name + ".bmp").c_str(), "wb")) { fwrite(&bf, 14, 1, f); fwrite(&bi, 40, 1, f); fwrite(im.data(), 1, im.size(), f); fclose(f); } }
    double e = 0, eE = 0; int n = 0, big = 0, nE = 0, sh = 0; for (int i = 0; i < 6000; i++) { const UINT x = rng() % 4096, y = rng() % 2912; const V3 P{ -62 + (x + 0.5f) / 4096 * 124, 0.01f, -44 + (y + 0.5f) / 2912 * 88 }; const float g = ((unsigned char*)m.pData)[(size_t)y * m.RowPitch + x * bpp] / 255.0f, c = sunVis(P, L, 200), d = fabsf(g - c); n++; e += d; if (d > 0.12f) big++; if (c < 0.5f) sh++; if (c > 0.02f && c < 0.98f) { nE++; eE += d; } }
    I->Unmap(st, 0); st->Release(); r->Release(); Log("  %d puntos, %d a la sombra, %d en el borde", n, sh, nE); check(sh > 300 && sh < 5700, "hay sol y sombra", sh); check(e / n < 0.004, "sol: diferencia media", e / n); check(big <= 6, "sol: puntos muy distintos", big); if (nE) check(eE / nE < 0.05, "sol en la semisombra: diferencia media", eE / nE);
    // lo mismo leido con el shader, en puntos del aire (jugadores), y el volumen de luz
    static ID3D11ComputeShader* cs = nullptr; if (!cs) { char dir[600]; WideCharToMultiByte(CP_ACP, 0, (s_shDir + L"\\prueba.hlsl").c_str(), -1, dir, sizeof dir, nullptr, nullptr); ID3DBlob* b = comp(kCS, "cs_5_0", dir); HR(D->CreateComputeShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &cs)); }
    const int K = 640; std::vector<float> p(K * 4), nn(K * 4); for (int i = 0; i < K; i++) { p[i * 4] = R(-56, 56); p[i * 4 + 1] = i & 1 ? R(0.0f, 2.2f) : 0.01f; p[i * 4 + 2] = R(-38, 38); V3 d = i & 1 ? norm({ R(-1, 1), R(-1, 1) + 0.01f, R(-1, 1) }) : V3{ 0, 1, 0 }; if (i % 8 == 1) d = { 0, 0, d.z > 0 ? 1.0f : -1.0f }; nn[i * 4] = d.x; nn[i * 4 + 1] = d.y; nn[i * 4 + 2] = d.z; }
    ID3D11Buffer *b0 = buf(K * 16, D3D11_BIND_SHADER_RESOURCE, p.data(), 16), *b1 = buf(K * 16, D3D11_BIND_SHADER_RESOURCE, nn.data(), 16), *bo = buf(K * 32, D3D11_BIND_UNORDERED_ACCESS, nullptr, 16); ID3D11ShaderResourceView *s0, *s1, *sp; ID3D11UnorderedAccessView* uo; HR(D->CreateShaderResourceView(b0, nullptr, &s0)); HR(D->CreateShaderResourceView(b1, nullptr, &s1)); HR(D->CreateUnorderedAccessView(bo, nullptr, &uo));
    D3D11_TEXTURE1D_DESC t1{ (UINT)kParamCount, 1, 1, DXGI_FORMAT_R32G32B32A32_FLOAT, D3D11_USAGE_DEFAULT, D3D11_BIND_SHADER_RESOURCE }; D3D11_SUBRESOURCE_DATA sd{ g_cfg.live }; ID3D11Texture1D* tp; HR(D->CreateTexture1D(&t1, &sd, &tp)); HR(D->CreateShaderResourceView(tp, nullptr, &sp));
    ID3D11ShaderResourceView* v01[2] = { s0, s1 }; ID3D11ShaderResourceView* ve[2] = { EstadioSRV(0), EstadioSRV(1) }; I->CSSetShader(cs, nullptr, 0); I->CSSetShaderResources(0, 2, v01); I->CSSetShaderResources(66, 2, ve); I->CSSetShaderResources(120, 1, &sp); I->CSSetUnorderedAccessViews(0, 1, &uo, nullptr); I->Dispatch(K / 64, 1, 1); I->ClearState();
    D3D11_BUFFER_DESC bd{}; bd.ByteWidth = K * 32; bd.Usage = D3D11_USAGE_STAGING; bd.CPUAccessFlags = D3D11_CPU_ACCESS_READ; ID3D11Buffer* rb; HR(D->CreateBuffer(&bd, nullptr, &rb)); I->CopyResource(rb, bo); HR(I->Map(rb, 0, D3D11_MAP_READ, 0, &m)); const float* o = (const float*)m.pData;
    double es = 0, ek = 0, eb = 0, mk = 0, mb = 0, bk = 0, bb = 0; int ns = 0, nb = 0, nk = 0, no = 0; float lo = 9, hi = 0;
    for (int i = 0; i < K; i++) { const V3 P{ p[i * 4], p[i * 4 + 1], p[i * 4 + 2] }, N{ nn[i * 4], nn[i * 4 + 1], nn[i * 4 + 2] }; const float* q = o + i * 8; if (q[3] < 0.5f) { no++; continue; } const float c = sunVis(P, L, 300); if (P.x < 56 || P.z > 3 || P.z < 1) { ns++; es += fabsf(q[0] - c); if (fabsf(q[0] - c) > 0.25f) nb++; }
        if (i % 4 > 1) continue; float a[4]; V3 P2 = P; P2.y = (std::max)(P.y, 0.1f); around(P2, N, L, a); nk++; ek += fabsf(q[1] - a[3]); bk += q[1] - a[3]; mk += a[3]; eb += fabsf(q[5] - a[1]); bb += q[5] - a[1]; mb += a[1]; lo = (std::min)(lo, q[2]); hi = (std::max)(hi, q[2]); }
    I->Unmap(rb, 0); check(no == 0, "el shader tiene datos en todos los puntos (sin)", no); check(es / ns < 0.012, "sol leido en el aire: diferencia media", es / ns); check(nb <= 0.015 * ns, "sol leido en el aire: muy distintos", nb);
    Log("  cielo que se ve: medio %.3f, contra el centro de %.2f a %.2f; rebote medio %.4f", mk / nk, lo, hi, mb / nk); check(fabs(bk / nk) < 0.02, "cielo: corrimiento medio", bk / nk); check(ek / nk < 0.04, "cielo: diferencia media", ek / nk); check(fabs(bb / nk) < 0.006, "rebote: corrimiento medio", bb / nk); check(eb / nk < 0.012, "rebote: diferencia media", eb / nk);
    for (IUnknown* x : { (IUnknown*)b0, (IUnknown*)b1, (IUnknown*)bo, (IUnknown*)s0, (IUnknown*)s1, (IUnknown*)sp, (IUnknown*)uo, (IUnknown*)tp, (IUnknown*)rb }) x->Release();
}
static bool runUntilDone(float maxS, float& peak) { const double t0 = Now(); double worst = 0; int n = 0; while (Now() - t0 < maxS) { const double a = Now(); frame(true); worst = (std::max)(worst, Now() - a); n++; peak = (std::max)(peak, vram()); if (g_cfg.live[893][3] == 7.0f && g_cfg.live[892][3] > 0.999f) { Log("  listo en %.1f s, %d cuadros; cuadro mas largo en la CPU %.1f ms (con 3 de espera)", Now() - t0, n, worst * 1000); return true; } if (g_cfg.live[893][3] == 8.0f) return false; } return false; }

int wmain(int argc, wchar_t** argv) {
    s_shDir = argc > 1 ? argv[1] : L"."; const bool placa = argc > 2 && !wcscmp(argv[2], L"placa"); IDXGIFactory4* f = nullptr; HR(CreateDXGIFactory1(__uuidof(IDXGIFactory4), (void**)&f)); IDXGIAdapter* a = nullptr; if (placa) HR(f->EnumAdapters(0, &a)); else HR(f->EnumWarpAdapter(__uuidof(IDXGIAdapter), (void**)&a)); a->QueryInterface(__uuidof(IDXGIAdapter3), (void**)&g_ad);
    const D3D_FEATURE_LEVEL fl[] = { D3D_FEATURE_LEVEL_11_1, D3D_FEATURE_LEVEL_11_0 }; const bool dbg = SUCCEEDED(D3D11CreateDevice(a, D3D_DRIVER_TYPE_UNKNOWN, nullptr, D3D11_CREATE_DEVICE_DEBUG, fl, 2, D3D11_SDK_VERSION, &D, nullptr, &I)); if (!dbg) HR(D3D11CreateDevice(a, D3D_DRIVER_TYPE_UNKNOWN, nullptr, 0, fl, 2, D3D11_SDK_VERSION, &D, nullptr, &I)); Log("placa: %s, capa de depuracion: %s", placa ? "la real" : "WARP", dbg ? "si" : "no");
    ID3D11InfoQueue* iq = nullptr; if (dbg) D->QueryInterface(__uuidof(ID3D11InfoQueue), (void**)&iq); g_dev.dev = D; g_dev.imm = I; g_cfg.live[890][0] = 1;
    ID3DBlob* b = comp(kVS, "vs_5_0"); HR(D->CreateVertexShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &g_vs)); g_lay[0] = RtShadowLayout(b->GetBufferPointer(), b->GetBufferSize()); const D3D11_INPUT_ELEMENT_DESC ie{ "POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 0, D3D11_INPUT_PER_VERTEX_DATA, 0 }; HR(D->CreateInputLayout(&ie, 1, b->GetBufferPointer(), b->GetBufferSize(), &g_il));
    check(!EstadioVsSkinned(b->GetBufferPointer(), b->GetBufferSize()), "VS del estadio: sin huesos", 0); b = comp("float4 main(float4 p : POSITION, uint4 i : BLENDINDICES) : SV_Position { return p + i; }", "vs_5_0"); check(EstadioVsSkinned(b->GetBufferPointer(), b->GetBufferSize()), "VS con huesos reconocido", 1);
    b = comp("Texture2D t : register(t0); float4 main(float4 p : SV_Position) : SV_Target { float4 c = t.Load(int3(p.xy, 0)); clip(c.a - 0.5); return c; }", "ps_5_0"); check(EstadioPsDiscards(b->GetBufferPointer(), b->GetBufferSize()), "PS con agujeros reconocido", 1); b = comp("float4 main(float4 p : SV_Position) : SV_Target { return p; }", "ps_5_0"); check(!EstadioPsDiscards(b->GetBufferPointer(), b->GetBufferSize()), "PS liso", 0);
    b = comp(kVS1, "vs_5_0"); HR(D->CreateVertexShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &g_vs1)); g_lay[1] = RtShadowLayout(b->GetBufferPointer(), b->GetBufferSize());
    stadium(); g_vb = buf((UINT)g_tri.size() * 12, D3D11_BIND_VERTEX_BUFFER, g_tri.data()); { const V3 p[6] = { { -90, 0, -90 }, { -90, 0, 90 }, { 90, 0, 90 }, { -90, 0, -90 }, { 90, 0, 90 }, { 90, 0, -90 } }; g_pitch = buf(sizeof p, D3D11_BIND_VERTEX_BUFFER, p); } g_b2 = buf(480, D3D11_BIND_CONSTANT_BUFFER, nullptr, 0, true);
    { D3D11_TEXTURE2D_DESC t{ 4096, 12288, 1, 1, DXGI_FORMAT_D32_FLOAT, { 1, 0 }, D3D11_USAGE_DEFAULT, D3D11_BIND_DEPTH_STENCIL }; ID3D11Texture2D* x; HR(D->CreateTexture2D(&t, nullptr, &x)); HR(D->CreateDepthStencilView(x, nullptr, &g_dsv)); } for (auto& c : g_def) HR(D->CreateDeferredContext(0, &c));
    Log("estadio de mentira: %zu triangulos en %zu dibujos", g_tri.size() / 3, g_dr.size()); for (int i = 0; i < 5; i++) frame(false); if (g_cfg.live[893][3] == 8.0f) { Log("NO ARRANCO"); return 1; }
    I->ClearDepthStencilView(g_dsv, D3D11_CLEAR_DEPTH, 1, 0); frame(false); for (int i = 0; i < 30; i++) frame(false);   // el mapa de mentira (192 MB) recien ocupa memoria al usarlo: que no se cuente como del mod
    const float v0 = vram(); float peak = v0; const V3 L1 = norm({ 0.45f, 0.75f, 0.48f }), L2 = norm({ -0.7f, 0.42f, -0.25f });
    drawPass(L1); for (int i = 0; i < 4; i++) frame(true); check(g_cfg.live[893][3] == 0.0f, "sin pedirla no se lee nada", g_cfg.live[893][3]);
    { const double t1 = Now(); while (!s_redraw && Now() - t1 < 6) frame(true); check(s_redraw, "a los 2 s de partido se pide sola", Now() - t1); s_redraw = false; } pass4(L1); if (!runUntilDone(60, peak)) { Log("MAL: no termino. %s", EstadioText().c_str()); return 1; } Log("  VRAM: antes %.0f MB, maximo %.0f, al terminar %.0f", v0, peak, vram()); compare("sol_alto", L1);
    drawPass(L2); for (int i = 0; i < 20; i++) frame(true); check(g_cfg.live[893][3] == 7.0f, "en pleno partido la pasada repetida no se vuelve a leer", g_cfg.live[893][3]);
    g_cfg.live[891][3] = 1; frame(true); g_cfg.live[891][3] = 0; check(s_redraw, "el boton pide la pasada", s_redraw); if (s_redraw) pass4(L2); peak = 0; if (!runUntilDone(60, peak)) { Log("MAL: el segundo no termino. %s", EstadioText().c_str()); return 1; } compare("sol_bajo", L2);
    const double t0 = Now(); while (Now() - t0 < 22) frame(true); Log("  VRAM con la escena suelta %.0f MB (al empezar %.0f)", vram(), v0); I->ClearState(); for (auto*& c : g_def) { c->Release(); c = nullptr; } I->Flush(); frame(true); const float v1 = vram(); { IDXGIDevice3* dx = nullptr; if (SUCCEEDED(D->QueryInterface(__uuidof(IDXGIDevice3), (void**)&dx))) { dx->Trim(); dx->Release(); } } for (int i = 0; i < 30; i++) frame(true);
    Log("  VRAM soltando las listas del juego de mentira %.0f MB, y vaciando lo que el controlador guarda para reusar %.0f MB", v1, vram()); check(vram() - v0 < 90, "memoria que queda ocupada de verdad (MB)", vram() - v0);
    UINT64 warn = 0; if (iq) { const UINT64 n = iq->GetNumStoredMessages(); for (UINT64 i = 0; i < n; i++) { SIZE_T l = 0; iq->GetMessage(i, nullptr, &l); std::vector<char> mb(l); auto* ms = (D3D11_MESSAGE*)mb.data(); if (SUCCEEDED(iq->GetMessage(i, ms, &l)) && ms->Severity <= D3D11_MESSAGE_SEVERITY_WARNING) { if (warn++ < 8) Log("  D3D11: %s", ms->pDescription); } } } check(warn == 0, "avisos de la capa de depuracion", (double)warn);
    Log(g_bad ? "%d COSAS MAL" : "TODO BIEN", g_bad); return g_bad ? 1 : 0;
}
