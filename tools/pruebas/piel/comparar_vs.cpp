// (01/01 tc7k1c) Compara dos versiones compiladas (.cso) de los VS de la piel (1c02a92a) y de la sombra (c6ef0c75), y de las medias (1c9bde0e), vertice por vertice, con las
// mallas reales (reposo de pes_var_*.dds, datos de pes_limb_*.dds), huesos y tension sinteticos y las filas del PES21FX.ini, y toma el tiempo.
// Compilar: x86_64-w64-mingw32-g++ -O1 -std=c++17 -static -ld3d11
//   comparar_vs.exe <carpeta cso A> <carpeta cso B> <textures> <PES21FX.ini> [--tiempo] [--lod 0..1] [--malla 0..4]
// Diferencia esperada con el personaje entero en pantalla: 0 (redondeo). Sale con 1 si alguna pasa de 10 micrones o 2e-5 en la normal.
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <cstdio>
#include <cmath>
#include <cstring>
#include <string>
#include <vector>
#include <map>
#include <fstream>
#include <random>
#include <algorithm>
#ifndef NEED_BASE
#define NEED_BASE (32 * 64 * 32 + 1)   // pes_skintone.hlsli PES_SHIRT_BASE
#endif
#ifdef _MSC_VER
#pragma comment(lib, "d3d11.lib")
#endif
typedef std::vector<char> Bytes;
static Bytes Leer(const std::string& p) { std::ifstream f(p, std::ios::binary); return Bytes((std::istreambuf_iterator<char>(f)), {}); }
static ID3D11Device* dev; static ID3D11DeviceContext* ctx;
struct Dds { int w = 0, h = 0; std::vector<float> d; };
static Dds LeerDds(const std::string& p) { Bytes b = Leer(p); Dds t; if (b.size() < 148) { printf("falta %s\n", p.c_str()); exit(2); }
    t.h = *(int*)&b[12]; t.w = *(int*)&b[16]; t.d.resize((size_t)t.w * t.h * 4); memcpy(t.d.data(), &b[148], t.d.size() * 4); return t; }
static ID3D11ShaderResourceView* Tex(const Dds& t, bool uno = false) {
    ID3D11ShaderResourceView* v = nullptr; D3D11_SUBRESOURCE_DATA s{ t.d.data(), (UINT)t.w * 16, 0 };
    if (uno) { D3D11_TEXTURE1D_DESC d{ (UINT)t.w, 1, 1, DXGI_FORMAT_R32G32B32A32_FLOAT, D3D11_USAGE_DEFAULT, D3D11_BIND_SHADER_RESOURCE }; ID3D11Texture1D* x; dev->CreateTexture1D(&d, &s, &x); dev->CreateShaderResourceView(x, nullptr, &v); }
    else { D3D11_TEXTURE2D_DESC d{ (UINT)t.w, (UINT)t.h, 1, 1, DXGI_FORMAT_R32G32B32A32_FLOAT, { 1, 0 }, D3D11_USAGE_DEFAULT, D3D11_BIND_SHADER_RESOURCE }; ID3D11Texture2D* x; dev->CreateTexture2D(&d, &s, &x); dev->CreateShaderResourceView(x, nullptr, &v); }
    return v; }
static ID3D11Buffer* Buf(const void* p, UINT n, UINT bind, UINT misc = 0, UINT st = 0) { D3D11_BUFFER_DESC d{ n, D3D11_USAGE_DEFAULT, bind, 0, misc, st }; D3D11_SUBRESOURCE_DATA s{ p }; ID3D11Buffer* b = nullptr; dev->CreateBuffer(&d, p ? &s : nullptr, &b); return b; }
static std::vector<float> g_ini(4 * 2048, 0.0f);
static void LeerIni(const std::string& p) { std::ifstream f(p); std::string l; bool c = false;
    while (std::getline(f, l)) { if (!l.empty() && l[0] == '[') c = l.find("[Constants]") == 0; if (!c || l.size() < 4) continue; int r; float v; char k; 
        if (sscanf(l.c_str(), "%c%d = %f", &k, &r, &v) == 3 && r >= 0 && r < 2048) { int i = k == 'x' ? 0 : k == 'y' ? 1 : k == 'z' ? 2 : k == 'w' ? 3 : -1; if (i >= 0) g_ini[4 * r + i] = v; } } }
static void Fila(int r, float x, float y, float z, float w) { float* p = &g_ini[4 * r]; p[0] = x; p[1] = y; p[2] = z; p[3] = w; }
struct V { float p[4], n[4], c[4], t[4]; UINT bi[4]; float bw[4], uv[4][4]; };
struct Vs { ID3D11VertexShader* vs; ID3D11GeometryShader* so; ID3D11InputLayout* il; UINT st; };
static Vs Cargar(const std::string& p, int tipo) {   // 0 piel, 1 sombra, 2 medias
    Bytes b = Leer(p); Vs r{}; if (b.empty()) { printf("falta %s\n", p.c_str()); exit(2); }
    dev->CreateVertexShader(b.data(), b.size(), nullptr, &r.vs);
    D3D11_SO_DECLARATION_ENTRY a[] = { {0,"SV_Position",0,0,4,0},{0,"COLOR",0,0,4,0},{0,"TEXCOORD",0,0,2,0},{0,"TEXCOORD",9,0,2,0},{0,"TEXCOORD",4,0,4,0},{0,"TEXCOORD",5,0,4,0},{0,"TEXCOORD",6,0,4,0},{0,"TEXCOORD",7,0,4,0},{0,"TEXCOORD",8,0,4,0},{0,"TEXCOORD",10,0,4,0},{0,"TEXCOORD",12,0,4,0} };
    D3D11_SO_DECLARATION_ENTRY a2[] = { {0,"SV_Position",0,0,4,0},{0,"COLOR",0,0,4,0},{0,"TEXCOORD",0,0,4,0},{0,"TEXCOORD",4,0,4,0},{0,"TEXCOORD",5,0,4,0},{0,"TEXCOORD",6,0,4,0},{0,"TEXCOORD",7,0,4,0},{0,"TEXCOORD",8,0,4,0} };
    const bool piel = tipo != 1;
    r.st = tipo == 0 ? 160 : tipo == 2 ? 128 : 16; HRESULT hr = dev->CreateGeometryShaderWithStreamOutput(b.data(), b.size(), tipo == 2 ? a2 : a, tipo == 0 ? 11 : tipo == 2 ? 8 : 1, &r.st, 1, D3D11_SO_NO_RASTERIZED_STREAM, nullptr, &r.so);
    if (FAILED(hr)) { printf("SO %08lx %s\n", hr, p.c_str()); exit(2); }
#define E(s,i,f,o) { s, i, f, 0, (UINT)offsetof(V, o), D3D11_INPUT_PER_VERTEX_DATA, 0 }
    D3D11_INPUT_ELEMENT_DESC e[] = { E("POSITION",0,DXGI_FORMAT_R32G32B32A32_FLOAT,p), E("NORMAL",0,DXGI_FORMAT_R32G32B32A32_FLOAT,n), E("COLOR",0,DXGI_FORMAT_R32G32B32A32_FLOAT,c), E("TANGENT",0,DXGI_FORMAT_R32G32B32A32_FLOAT,t), E("BLENDINDICES",0,DXGI_FORMAT_R32G32B32A32_UINT,bi), E("BLENDWEIGHT",0,DXGI_FORMAT_R32G32B32A32_FLOAT,bw), E("TEXCOORD",0,DXGI_FORMAT_R32G32B32A32_FLOAT,uv[0]), E("TEXCOORD",1,DXGI_FORMAT_R32G32B32A32_FLOAT,uv[1]), E("TEXCOORD",2,DXGI_FORMAT_R32G32B32A32_FLOAT,uv[2]), E("TEXCOORD",3,DXGI_FORMAT_R32G32B32A32_FLOAT,uv[3]) };
    hr = dev->CreateInputLayout(e, piel ? 10 : 6, b.data(), b.size(), &r.il); if (FAILED(hr)) { printf("IL %08lx %s\n", hr, p.c_str()); exit(2); }
    return r; }
static void Mul(const float* A, const float* B, float* C) { float R[16]; for (int i = 0; i < 4; i++) for (int j = 0; j < 4; j++) { float s = 0; for (int k = 0; k < 4; k++) s += A[4 * i + k] * B[4 * k + j]; R[4 * i + j] = s; } memcpy(C, R, 64); }
int main(int na, char** av) {
    if (na < 5) { printf("uso: comparar_vs <cso A> <cso B> <textures> <ini> [--tiempo] [--lod v] [--malla 0..4]\n"); return 2; }
    bool tiempo = false; float lod = -1.0f; int sola = -1, nm = -1; for (int i = 5; i < na; i++) { std::string s = av[i]; if (s == "--tiempo") tiempo = true; else if (s == "--malla" && i + 1 < na) sola = atoi(av[++i]); else if (s == "--lod" && i + 1 < na) lod = (float)atof(av[++i]); }
    D3D_FEATURE_LEVEL fl = D3D_FEATURE_LEVEL_11_0; HRESULT hr = D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, 0, &fl, 1, D3D11_SDK_VERSION, &dev, nullptr, &ctx);
    if (FAILED(hr)) { printf("sin dispositivo %08lx\n", hr); return 2; }
    LeerIni(av[4]); const std::string T = std::string(av[3]) + "/";
    Fila(320, 1, g_ini[4*320+1] , 1, g_ini[4*320+3]); Fila(264, 0.3f, 0, 1, 0); g_ini[4*305] = 1;
    Vs A[3] = { Cargar(std::string(av[1]) + "/1c02a92ab4ae3362-vs_replace.cso", 0), Cargar(std::string(av[1]) + "/c6ef0c7519ec95a5-vs_replace.cso", 1), Cargar(std::string(av[1]) + "/1c9bde0e3060b6e0-vs_replace.cso", 2) };
    Vs B[3] = { Cargar(std::string(av[2]) + "/1c02a92ab4ae3362-vs_replace.cso", 0), Cargar(std::string(av[2]) + "/c6ef0c7519ec95a5-vs_replace.cso", 1), Cargar(std::string(av[2]) + "/1c9bde0e3060b6e0-vs_replace.cso", 2) };
    Dds ini; ini.w = 2048; ini.h = 1; 
    const char* M[][2] = { { "pes_var_thigh2_short", "pes_limb_thigh2_short" }, { "pes_var_thigh2_middle", "pes_limb_thigh2_middle" }, { "pes_var_thigh2_long", "pes_limb_thigh2_long" }, { "pes_var_arm", "pes_limb_arm" }, { "pes_var_torso_1", nullptr } };
    int malos = 0; 
    for (auto& m : M) { if (++nm != sola && sola >= 0) continue;
        Dds var = LeerDds(T + m[0] + ".dds"), limb; if (m[1]) limb = LeerDds(T + m[1] + ".dds");
        ID3D11ShaderResourceView* tv = Tex(var), * tl = m[1] ? Tex(limb) : nullptr; const int nv = var.w;
        double dp = 0, dn = 0, do_ = 0, ds = 0, dm = 0, dpA = 0; long fuera = 0, tot = 0, mal = 0; double ta[2] = {}, tb[2] = {};
        for (int seed = 0; seed < (tiempo ? 1 : 12); seed++) {
            std::mt19937 g(seed * 7 + 1); auto U = [&](float a, float b) { return a + (b - a) * (g() / 4294967296.0f); };
            std::vector<V> vb(nv);
            int hu[2][2] = { { 1, 2 }, { 3, 4 } };   // muslo / pierna por lado
            if (m[1]) for (int s = 0; s < 2; s++) { const float* S = &limb.d[4 * (1 + s)]; hu[s][0] = std::clamp((int)lround(S[0]), 0, 31); hu[s][1] = std::clamp((int)lround(S[1]), 0, 31); }
            for (int i = 0; i < nv; i++) { V& v = vb[i]; memset(&v, 0, sizeof v); const float* p = &var.d[4 * i]; const float* n = &var.d[4 * (8 * nv + i)]; const float* t = &var.d[4 * (9 * nv + i)];
                memcpy(v.p, p, 12); v.p[3] = 1; float l = sqrtf(n[0]*n[0]+n[1]*n[1]+n[2]*n[2]); for (int k = 0; k < 3; k++) { v.n[k] = l > 1e-4f ? n[k] / l : (k == 1); v.t[k] = t[k]; } v.t[3] = 1;
                const int s = p[0] > 0 ? 0 : 1; float w = m[1] ? std::clamp((p[1] - 0.45f) / 0.18f, 0.0f, 1.0f) : 0.5f;
                v.bi[0] = hu[s][w >= 0.5f ? 0 : 1]; v.bi[1] = hu[s][w >= 0.5f ? 1 : 0]; v.bw[0] = (std::max)(w, 1 - w); v.bw[1] = 1 - v.bw[0]; v.uv[0][0] = U(0, 1); v.uv[0][1] = U(0, 1); }
            // huesos: giros chicos y el cuadro anterior un poco distinto; personaje en (px, 0, pz)
            const float px = U(-30, 30), pz = U(-20, 20), yaw = U(-3, 3); std::vector<float> bo(4 * 2 * 3 * 32);
            for (int k = 0; k < 32; k++) for (int pr = 0; pr < 2; pr++) { const float ax = (k & 1 ? 0.3f : 0.9f) * sinf(seed * 1.3f + k) + (pr ? 0.02f : 0), y = yaw; 
                const float cx = cosf(ax), sx = sinf(ax), cy = cosf(y), sy = sinf(y); float R[3][3] = { { cy, 0, -sy }, { sx * sy, cx, sx * cy }, { cx * sy, -sx, cx * cy } };   // vector fila x R
                const float piv[3] = { 0, 0.9f, 0.05f }; float* o = &bo[(pr * 96 + k * 3) * 4];
                for (int c = 0; c < 3; c++) { for (int r = 0; r < 3; r++) o[4 * c + r] = R[r][c]; float d = piv[c] + (c == 0 ? px : c == 2 ? pz : 0) + (pr ? 0.01f * c : 0); for (int r = 0; r < 3; r++) d -= piv[r] * R[r][c]; o[4 * c + 3] = d; } }
            // tabla de esfuerzo: 22 personajes, este es el 5
            const int L0 = 1 + 29 * 64 + 1 + 58 * 64, NE = L0 + 65; std::vector<float> ef(4 * NE, 0.0f); ef[0] = 22; ef[1] = ef[2] = ef[3] = 1;
            float b0[3] = { bo[3], bo[7], bo[11] };
            for (int i = 0; i < 22; i++) { float* e = &ef[4 * (1 + i)]; e[0] = i == 5 ? b0[0] + 0.1f : U(-40, 40); e[1] = 0; e[2] = i == 5 ? b0[2] + 0.1f : U(-30, 30); e[3] = U(0, 1); }
            for (int i = 1 + 64; i < 1 + 29 * 64; i++) for (int k = 0; k < 4; k++) ef[4 * i + k] = i < 1 + 320 ? U(0, 1) : (k == 3 ? 1 : U(-0.008f, 0.008f));
            float* H = &ef[4 * (1 + 29 * 64)]; H[0] = 16; H[1] = 29; H[2] = 1;
            for (int i = 0; i < 128; i++) { float* o = H + 4 * (1 + 29 * i); for (int k = 0; k < 11 * 4; k++) o[k] = U(0, 1); o[43] = seed % 3 == 2 ? 0.4f : 1.0f; for (int k = 44; k < 51; k++) o[k] = U(0, 1); o[51] = 1; for (int k = 52; k < 116; k++) o[k] = U(-0.006f, 0.006f); }
            if (lod >= 0) { ef[4 * L0] = 1; for (int i = 0; i < 64; i++) ef[4 * (L0 + 1 + i)] = lod; }
            // camisetas: 22 en la lista, este con o sin
            std::vector<float> ne; const int base = NEED_BASE; ne.assign(base + 4 + 4 * 64 + 4, 0.0f); ne[base] = 22; ne[base + 1] = 1;
            for (int i = 0; i < 22; i++) { float* e = &ne[base + 4 + 4 * i]; e[0] = i == 7 && seed % 2 ? 0 : U(-40, 40); e[1] = 0; e[2] = i == 7 && seed % 2 ? 0 : U(-30, 30); e[3] = (float)(seed % 4 == 1 ? 4 : 1); }
            float sc[4 * 30] = {}, ob[4 * 18] = {}; 
            // matrices fila x matriz guardadas por columnas (como el juego)
            auto Col = [](const float* M, float* o) { for (int r = 0; r < 4; r++) for (int c = 0; c < 4; c++) o[4 * c + r] = M[4 * r + c]; };
            for (int caja = 0; caja < 3; caja++) {   // 0 camara, 1 caja de sombra propia sobre el, 2 caja sobre otro jugador a 6 m
                float W[16] = { 1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1 }, Vw[16], P[16] = {}; const float a = 0.7f, c = cosf(a), s = sinf(a);
                float Vr[16] = { c, s * 0.5f, s * 0.866f, 0, 0, 0.866f, -0.5f, 0, -s, c * 0.5f, c * 0.866f, 0, 0, 0, 0, 1 }; memcpy(Vw, Vr, 64);
                float ce[3] = { b0[0] * 0 + px + (caja == 2 ? 6.0f : 0), 1.0f, pz }; for (int k = 0; k < 3; k++) Vw[12 + k] = -(ce[0] * Vr[k] + ce[1] * Vr[4 + k] + ce[2] * Vr[8 + k]) + (k == 2 ? 12.0f : 0);
                if (caja) { P[0] = P[5] = 1 / 1.2f; P[10] = 1 / 40.0f; P[15] = 1; } else { P[0] = 4; P[5] = 7.1f; P[10] = 1.0f; P[11] = 1; P[14] = -0.1f; }
                float I[16] = { 1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1 }, PV[16]; Mul(Vw, P, PV); Col(PV, sc); Col(P, sc + 16); Col(Vw, sc + 32); Col(I, sc + 48); Col(I, sc + 64); Col(Vw, ob); Col(W, ob + 16); ob[32] = 1; ob[35] = 1;
                ini.d = g_ini; ID3D11ShaderResourceView* ti = Tex(ini, true); 
                ID3D11Buffer* be = Buf(ef.data(), (UINT)ef.size() * 4, D3D11_BIND_SHADER_RESOURCE, D3D11_RESOURCE_MISC_BUFFER_STRUCTURED, 16); ID3D11ShaderResourceView* te; dev->CreateShaderResourceView(be, nullptr, &te);
                ID3D11Buffer* bn = Buf(ne.data(), (UINT)ne.size() * 4, D3D11_BIND_SHADER_RESOURCE); D3D11_SHADER_RESOURCE_VIEW_DESC nd{}; nd.Format = DXGI_FORMAT_R32_FLOAT; nd.ViewDimension = D3D11_SRV_DIMENSION_BUFFER; nd.Buffer.NumElements = (UINT)ne.size(); ID3D11ShaderResourceView* tn; dev->CreateShaderResourceView(bn, &nd, &tn);
                ID3D11Buffer* c2 = Buf(sc, sizeof sc, D3D11_BIND_CONSTANT_BUFFER), * c5 = Buf(ob, sizeof ob, D3D11_BIND_CONSTANT_BUFFER), * c6 = Buf(bo.data(), (UINT)bo.size() * 4, D3D11_BIND_CONSTANT_BUFFER), * bv = Buf(vb.data(), nv * sizeof(V), D3D11_BIND_VERTEX_BUFFER);
                ctx->VSSetConstantBuffers(2, 1, &c2); ctx->VSSetConstantBuffers(5, 1, &c5); ctx->VSSetConstantBuffers(6, 1, &c6);
                ctx->VSSetShaderResources(120, 1, &ti); ctx->VSSetShaderResources(123, 1, &te); ctx->VSSetShaderResources(124, 1, &tn); ctx->VSSetShaderResources(126, 1, &tl); ctx->VSSetShaderResources(127, 1, &tv);
                UINT st = sizeof(V), of = 0; ctx->IASetVertexBuffers(0, 1, &bv, &st, &of); ctx->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_POINTLIST);
                for (int q = caja ? 1 : 0; q < (caja ? 2 : 3); q++) {   // camara: piel, sombra y medias; cajas: sombra
                    std::vector<float> R[2];
                    for (int ab = 0; ab < 2; ab++) { Vs& X = ab ? B[q] : A[q]; D3D11_BUFFER_DESC sd{ nv * X.st, D3D11_USAGE_DEFAULT, D3D11_BIND_STREAM_OUTPUT, 0, 0, 0 }, rd{ nv * X.st, D3D11_USAGE_STAGING, 0, D3D11_CPU_ACCESS_READ, 0, 0 }; ID3D11Buffer* so, * rb; dev->CreateBuffer(&sd, nullptr, &so); dev->CreateBuffer(&rd, nullptr, &rb);
                        ctx->IASetInputLayout(X.il); ctx->VSSetShader(X.vs, nullptr, 0); ctx->GSSetShader(X.so, nullptr, 0); ctx->SOSetTargets(1, &so, &of); 
                        D3D11_QUERY_DESC qd{ D3D11_QUERY_TIMESTAMP_DISJOINT, 0 }; ID3D11Query* qj, * q0, * q1; dev->CreateQuery(&qd, &qj); qd.Query = D3D11_QUERY_TIMESTAMP; dev->CreateQuery(&qd, &q0); dev->CreateQuery(&qd, &q1);
                        const int rep = tiempo ? 40 : 1; double mej = 1e9;
                        for (int vu = 0; vu < (tiempo ? 7 : 1); vu++) { ctx->Begin(qj); ctx->End(q0); for (int i = 0; i < rep; i++) { ctx->SOSetTargets(1, &so, &of); ctx->Draw(nv, 0); } ctx->End(q1); ctx->End(qj);
                            D3D11_QUERY_DATA_TIMESTAMP_DISJOINT j{}; UINT64 t0 = 0, t1 = 0; while (ctx->GetData(qj, &j, sizeof j, 0) == S_FALSE) Sleep(0); while (ctx->GetData(q0, &t0, 8, 0) == S_FALSE) Sleep(0); while (ctx->GetData(q1, &t1, 8, 0) == S_FALSE) Sleep(0);
                            if (!j.Disjoint && j.Frequency) mej = (std::min)(mej, (t1 - t0) * 1000.0 / j.Frequency / rep); }
                        if (tiempo) printf("  %-22s %s %s %s: %.4f ms por dibujo (%d vertices)\n", m[0], q == 1 ? "sombra" : q ? "medias" : "piel  ", caja == 0 ? "camara" : caja == 1 ? "caja propia" : "caja ajena ", ab ? "NUEVO" : "antes", mej, nv);
                        ID3D11Buffer* nu = nullptr; ctx->SOSetTargets(1, &nu, &of); ctx->CopyResource(rb, so); D3D11_MAPPED_SUBRESOURCE mm{}; ctx->Map(rb, 0, D3D11_MAP_READ, 0, &mm); R[ab].assign((float*)mm.pData, (float*)mm.pData + nv * X.st / 4); ctx->Unmap(rb, 0); so->Release(); rb->Release(); qj->Release(); q0->Release(); q1->Release(); }
                    const int f = A[q].st / 4;
                    for (int i = 0; i < nv; i++) { const float* x = &R[0][i * f], * y = &R[1][i * f]; tot++;
                        if (q == 0) { for (int k = 0; k < 3; k++) { dp = (std::max)(dp, (double)fabsf(x[36 + k] - y[36 + k])); dn = (std::max)(dn, (double)fabsf(x[24 + k] - y[24 + k])); dpA = (std::max)(dpA, (double)fabsf(x[36 + k])); } for (int k = 4; k < 32; k++) if (k < 24 || k == 27) do_ = (std::max)(do_, (double)fabsf(x[k] - y[k])); for (int k = 0; k < f; k++) if (!(fabsf(y[k]) < 1e7f)) mal++; }
                        else if (q == 2) { for (int k = 0; k < f; k++) { dm = (std::max)(dm, (double)fabsf(x[k] - y[k])); if (!(fabsf(y[k]) < 1e7f)) mal++; } }
                        else { const float* p = x; const bool lejos = caja && (fabsf(p[0]) > 1 + 1.0f / 1.2f || fabsf(p[1]) > 1 + 1.0f / 1.2f); double e = 0; for (int k = 0; k < 4; k++) e = (std::max)(e, (double)fabsf(x[k] - y[k])); const double u = caja ? 1.2 : 1.0 / 7.1;
                            if (e > 3e-6) { const bool mismo = lejos && ((p[0] > 1.8f && y[0] > 1.8f) || (p[0] < -1.8f && y[0] < -1.8f) || (p[1] > 1.8f && y[1] > 1.8f) || (p[1] < -1.8f && y[1] < -1.8f)); if (mismo) fuera++; else ds = (std::max)(ds, e * u); } if (!(e < 1e7)) mal++; } } }
                ti->Release(); te->Release(); be->Release(); tn->Release(); bn->Release(); c2->Release(); c5->Release(); c6->Release(); bv->Release(); }
        }
        printf("%-22s piel: posicion %.3f um, normal %.2e, resto %.2e | medias: %.2e | sombra: %.3f um, recortados fuera de la caja %ld de %ld, sin numero %ld\n", m[0], dp * 1e6, dn, do_, dm, ds * 1e6, fuera, tot, mal);
        if (dp > 1e-5 || dn > 2e-5 || ds > 1e-5 || dm > 1e-4 || mal) malos++;
    }
    printf(malos ? "DISTINTO en %d mallas%s\n" : "IGUAL\n", malos, lod >= 0 ? " (con --lod es lo esperado)" : ""); return malos ? 1 : 0;
}
