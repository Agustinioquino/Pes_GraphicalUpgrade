// PES21 FX (22/12, hilo "Mejorar el pelo real de las caras") - MOVIMIENTO DEL PELO EN VIVO, EN LA PLACA (fila 806 z).
// Agustin: "ok ahora tratemos pasar todo al juego"; "el movimiento funciona con poses guardadas y para las poses que no probamos o animaciones
// nuevas, no es calcula en tiempo real?"; "podes usar mas de la memoria de video para apoyar al usod e la gpu y los fps".
// Una vez por cuadro, en Present: con la cabeza de ese momento (ExprCharPose, cualquier animacion) la placa mueve las 36760 hebras madre de Messi
// (pes_hairsim*_cs.hlsl) y deja guardado cuanto se corre y gira cada nodo de los pelos que se dibujan. Las pasadas del pelo (sombras, G-buffer,
// mapa de opacidad, pasada propia) solo leen ese resultado (t114, pes_hairsim_vs.hlsli). Memoria: unos 45 MB fijos, nada por cuadro.
// QUE EVITA CADA ERROR:
//   1) pelo que explota: topes en el shader (estiramiento, 8 cm, numeros rotos = peinado quieto) y arranque de nuevo en cortes (30 cm / 40 grados)
//   2) latigazo falso al entrar a cuadro: primero se acomoda con la cabeza a velocidad pareja (hairsim_pose.h)
//   3) costo cuando no se ve: sin hebras dibujadas en los ultimos cuadros no se calcula nada; en pausa tampoco
//   4) otro jugador: el lugar 0 del resultado dice de quien es (origen del modelo en el mundo)
//   5) falta el archivo, el modelo es de antes o algo falla: el pelo queda pegado a la cabeza, como hasta hoy
#include "core.h"
#include "hairsim_pose.h"
#include <d3d11.h>
#include <atomic>
#include <thread>
#include <vector>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <string>

namespace fx {
std::atomic<int> g_hairStrandFrame{-1000};      // ultimo cuadro en que se dibujo un pelo de hebras del modelo (headshadow.cpp HeadStrandNote)
namespace {
struct F3 { float x, y, z; };
struct SimHead { F3 r0, r1, r2, p; };
struct SimEnv { SimHead h0, h1, h2; F3 wdir; float wbase = 0, wgust = 0, wturb = 1, t = 0, dt = 0, zk = 1, mem = 1, calm = 1; };
struct SimCB { float c[15][4]; UINT n[4]; float o[4]; };                       // cbuffer PESHairSim (pes_hairsim_passes.hlsli)
static_assert(sizeof(SimCB) == 17 * 16, "PESHairSim");
struct Hdr { UINT magic, ver, strands, nodes, clusters, childs, cnodes, player; };
constexpr UINT kMagic = 0x31534850, kStrandB = 112, kStateB = 64;
Hdr s_h{};
ID3D11ComputeShader* s_cs[5] = {};
ID3D11Buffer *s_cb = nullptr, *s_out = nullptr, *s_none = nullptr;
ID3D11ShaderResourceView *s_strand = nullptr, *s_node = nullptr, *s_count = nullptr, *s_child = nullptr, *s_cnode = nullptr, *s_offSRV = nullptr, *s_outSRV = nullptr, *s_noneSRV = nullptr;
ID3D11UnorderedAccessView *s_state = nullptr, *s_sum = nullptr, *s_off = nullptr, *s_outUAV = nullptr;
std::atomic<int> s_load{0};                                                     // 0 nada, 1 cargando, 2 listo, -1 fallo
hsp::Drv s_drv; const void* s_skel = nullptr; unsigned s_poseFrame = 0; double s_clock = 0; bool s_on = false, s_still = false, s_named = false;
int s_nFrames = 0, s_nSteps = 0, s_nStart = 0; double s_logT = 0;

bool MkBuf(UINT bytes, UINT stride, const void* data, DXGI_FORMAT fmt, bool uav, ID3D11Buffer** b, ID3D11ShaderResourceView** v, ID3D11UnorderedAccessView** u) {
    D3D11_BUFFER_DESC d{}; d.ByteWidth = bytes; d.Usage = uav ? D3D11_USAGE_DEFAULT : D3D11_USAGE_IMMUTABLE; d.BindFlags = D3D11_BIND_SHADER_RESOURCE | (uav ? D3D11_BIND_UNORDERED_ACCESS : 0);
    const bool st = fmt == DXGI_FORMAT_UNKNOWN; if (st) { d.MiscFlags = D3D11_RESOURCE_MISC_BUFFER_STRUCTURED; d.StructureByteStride = stride; }
    std::vector<uint8_t> z; if (!data) { z.assign(bytes, 0); data = z.data(); }
    D3D11_SUBRESOURCE_DATA sd{}; sd.pSysMem = data; ID3D11Buffer* bb = nullptr; if (FAILED(g_dev.dev->CreateBuffer(&d, &sd, &bb))) return false;
    bool ok = true;
    if (v) { D3D11_SHADER_RESOURCE_VIEW_DESC s{}; s.Format = fmt; s.ViewDimension = D3D11_SRV_DIMENSION_BUFFER; s.Buffer.NumElements = bytes / stride; ok = SUCCEEDED(g_dev.dev->CreateShaderResourceView(bb, &s, v)); }
    if (ok && u) { D3D11_UNORDERED_ACCESS_VIEW_DESC s{}; s.Format = fmt; s.ViewDimension = D3D11_UAV_DIMENSION_BUFFER; s.Buffer.NumElements = bytes / stride; ok = SUCCEEDED(g_dev.dev->CreateUnorderedAccessView(bb, &s, u)); }
    if (b) *b = bb; else bb->Release();                                           // las vistas la retienen
    return ok;
}
bool ReadAll(const std::wstring& p, std::string& d) { FILE* f = _wfopen(p.c_str(), L"rb"); if (!f) return false; char b[65536]; size_t n; while ((n = fread(b, 1, sizeof b, f)) > 0) d.append(b, n); fclose(f); return true; }
void Load() {                                                                 // hilo aparte: el archivo (12 MB) y la compilacion no frenan el juego
    std::string d; const std::wstring p = g_cfg.baseDir + L"hair\\messi_7511_pelo.mov"; int st = -1; const char* why = "falta PES21FX\\hair\\messi_7511_pelo.mov";
    if (ReadAll(p, d) && d.size() > sizeof(Hdr)) {
        memcpy(&s_h, d.data(), sizeof s_h); const Hdr& h = s_h; const size_t need = sizeof(Hdr) + (size_t)h.strands * kStrandB + (size_t)h.nodes * 16 + (size_t)h.clusters * 4 + (size_t)h.childs * 8 + (size_t)h.cnodes * 4;
        why = "el archivo esta roto o es de otra version";
        if (h.magic == kMagic && h.ver == 1 && h.strands && h.strands < 65536 && h.nodes < (1u << 20) && h.clusters && h.clusters < 4096 && h.childs < (1u << 17) && h.cnodes < (1u << 20) && d.size() == need) {
            const char* q = d.data() + sizeof(Hdr); why = "no se pudieron crear los buffers";
            bool ok = MkBuf(h.strands * kStrandB, kStrandB, q, DXGI_FORMAT_UNKNOWN, false, nullptr, &s_strand, nullptr); q += (size_t)h.strands * kStrandB;
            ok = ok && MkBuf(h.nodes * 16, 16, q, DXGI_FORMAT_UNKNOWN, false, nullptr, &s_node, nullptr); q += (size_t)h.nodes * 16;
            ok = ok && MkBuf(h.clusters * 4, 4, q, DXGI_FORMAT_R32_UINT, false, nullptr, &s_count, nullptr); q += (size_t)h.clusters * 4;
            ok = ok && MkBuf(h.childs * 8, 8, q, DXGI_FORMAT_UNKNOWN, false, nullptr, &s_child, nullptr); q += (size_t)h.childs * 8;
            ok = ok && MkBuf(h.cnodes * 4, 4, q, DXGI_FORMAT_R32_UINT, false, nullptr, &s_cnode, nullptr);
            ok = ok && MkBuf(h.nodes * kStateB, kStateB, nullptr, DXGI_FORMAT_UNKNOWN, true, nullptr, nullptr, &s_state) && MkBuf(h.clusters * 39 * 4, 4, nullptr, DXGI_FORMAT_UNKNOWN, true, nullptr, nullptr, &s_sum);
            ok = ok && MkBuf(h.nodes * 16, 16, nullptr, DXGI_FORMAT_UNKNOWN, true, nullptr, &s_offSRV, &s_off) && MkBuf(h.cnodes * 16, 16, nullptr, DXGI_FORMAT_UNKNOWN, true, &s_out, &s_outSRV, &s_outUAV);
            D3D11_BUFFER_DESC cd{}; cd.ByteWidth = sizeof(SimCB); cd.Usage = D3D11_USAGE_DYNAMIC; cd.BindFlags = D3D11_BIND_CONSTANT_BUFFER; cd.CPUAccessFlags = D3D11_CPU_ACCESS_WRITE; ok = ok && SUCCEEDED(g_dev.dev->CreateBuffer(&cd, nullptr, &s_cb));
            if (ok) { why = "un shader pes_hairsim*_cs.hlsl no compilo";
                for (int i = 0; i < 5 && ok; i++) { const std::wstring f = L"pes_hairsim" + std::to_wstring(i) + L"_cs.hlsl"; ID3DBlob* b = CompileNamedShader(f.c_str(), "cs_5_0"); ok = b && SUCCEEDED(g_dev.dev->CreateComputeShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_cs[i])); if (b) b->Release(); }
                if (ok) st = 2; }
        }
    }
    if (st == 2) Log("pelo en vivo (806 z): listo, %u hebras madre, %u pelos, %u nodos dibujados, %.0f MB", s_h.strands, s_h.childs, s_h.cnodes - 1, (s_h.strands * 112.0 + s_h.nodes * (16.0 + 64 + 16) + s_h.childs * 8.0 + s_h.cnodes * 20.0) / 1048576.0);
    else Log("pelo en vivo (806 z): apagado, %s. El pelo queda pegado a la cabeza como antes", why);
    s_load.store(st);
}
// lo que el cs del juego tenia puesto (se devuelve igual)
struct CsSave {
    ID3D11DeviceContext* c; ID3D11ComputeShader* cs = nullptr; ID3D11Buffer* cb = nullptr; ID3D11ShaderResourceView* sv[5] = {}; ID3D11UnorderedAccessView* uv[3] = {};
    explicit CsSave(ID3D11DeviceContext* c_) : c(c_) { c->CSGetShader(&cs, nullptr, nullptr); c->CSGetConstantBuffers(0, 1, &cb); c->CSGetShaderResources(0, 5, sv); c->CSGetUnorderedAccessViews(0, 3, uv); }
    ~CsSave() { ID3D11UnorderedAccessView* z[3] = {}; c->CSSetUnorderedAccessViews(0, 3, z, nullptr); c->CSSetShaderResources(0, 5, sv); c->CSSetUnorderedAccessViews(0, 3, uv, nullptr); c->CSSetConstantBuffers(0, 1, &cb); c->CSSetShader(cs, nullptr, 0);
        if (cs) cs->Release(); if (cb) cb->Release(); for (auto* v : sv) if (v) v->Release(); for (auto* u : uv) if (u) u->Release(); }
};
SimCB s_k{};
void PutCB(ID3D11DeviceContext* c) { D3D11_MAPPED_SUBRESOURCE m; if (SUCCEEDED(c->Map(s_cb, 0, D3D11_MAP_WRITE_DISCARD, 0, &m))) { memcpy(m.pData, &s_k, sizeof s_k); c->Unmap(s_cb, 0); } }
void Run(ID3D11DeviceContext* c, int i, UINT n) { c->CSSetShader(s_cs[i], nullptr, 0); c->Dispatch((n + 63) / 64, 1, 1); }
void Step(ID3D11DeviceContext* c, const SimEnv& E, bool reset) {
    const SimHead* H[3] = { &E.h0, &E.h1, &E.h2 }; for (int k = 0; k < 3; k++) { const F3* r[4] = { &H[k]->r0, &H[k]->r1, &H[k]->r2, &H[k]->p }; for (int j = 0; j < 4; j++) { float* o = s_k.c[k * 4 + j]; o[0] = r[j]->x; o[1] = r[j]->y; o[2] = r[j]->z; } }
    const float w[3][4] = { { E.wdir.x, E.wdir.y, E.wdir.z, E.wbase }, { E.wgust, E.wturb, E.t, E.dt }, { E.zk, E.mem, E.calm, 0 } }; memcpy(s_k.c[12], w, sizeof w); s_k.n[3] = reset; PutCB(c);
    ID3D11ShaderResourceView* v[5] = { s_strand, s_node, s_count, nullptr, nullptr }; c->CSSetShaderResources(0, 5, v);
    ID3D11UnorderedAccessView* u[3] = { s_state, s_sum, nullptr }; c->CSSetUnorderedAccessViews(0, 3, u, nullptr);
    Run(c, 0, s_h.clusters * 39); if (!reset) Run(c, 1, s_h.strands); Run(c, 2, s_h.strands); s_nSteps++;
}
void Publish(ID3D11DeviceContext* c, bool fresh, const float* org) {               // corrimiento de las madres y de cada nodo dibujado
    s_k.n[3] = fresh; memcpy(s_k.o, org, 12); s_k.o[3] = 1.0f; PutCB(c);
    { ID3D11ShaderResourceView* v[5] = { s_strand, s_node, nullptr, nullptr, nullptr }; c->CSSetShaderResources(0, 5, v); ID3D11UnorderedAccessView* u[3] = { s_state, nullptr, s_off }; c->CSSetUnorderedAccessViews(0, 3, u, nullptr); }
    Run(c, 3, s_h.strands);
    { ID3D11UnorderedAccessView* u[3] = { s_outUAV, nullptr, nullptr }; c->CSSetUnorderedAccessViews(0, 3, u, nullptr); ID3D11ShaderResourceView* v[5] = { s_strand, s_node, s_child, s_cnode, s_offSRV }; c->CSSetShaderResources(0, 5, v); }
    Run(c, 4, s_h.cnodes);
}
void Off(ID3D11DeviceContext* c) { if (!s_on) return; s_on = false; s_drv.init = false; const UINT z[4] = {}; const D3D11_BOX b = { 0, 0, 0, 16, 1, 1 }; c->UpdateSubresource(s_out, 0, &b, z, 0, 0); }
}

// Present, contexto inmediato (expr.cpp HairPhysUpload): ps = personajes de este cuadro, clk = reloj del juego (pausa quieto, camara lenta lento)
void HairSimFrame(ID3D11DeviceContext* imm, const ExprCharPose* ps, int np, double clk) {
    if (!g_dev.dev) return;
    if (!s_noneSRV && !MkBuf(16, 16, nullptr, DXGI_FORMAT_UNKNOWN, true, &s_none, &s_noneSRV, nullptr)) return;
    if (!s_named) { NamedSetSRV("pes_hairsim", s_noneSRV); s_named = true; }              // t114 siempre con algo de este tipo (lugar 0 = apagado)
    const bool want = g_cfg.live[806][2] > 0.5f && PresentNo() - g_hairStrandFrame.load(std::memory_order_relaxed) < 8;
    int L = s_load.load();
    if (want && L == 0) { s_load.store(1); std::thread(Load).detach(); return; }
    if (L != 2) return;
    // Messi: por su numero; si el juego no lo dice (algunas pantallas), el unico personaje que hay
    const ExprCharPose* P = nullptr; int nOk = 0; const ExprCharPose* one = nullptr;
    for (int i = 0; want && i < np; i++) if (ps[i].worldOk && ps[i].skel) { nOk++; one = &ps[i]; if (ps[i].pid == s_h.player && (!P || ps[i].skel == s_skel)) P = &ps[i]; }
    if (!P && nOk == 1 && one->pid == 0) P = one;
    if (!P) { Off(imm); return; }
    static bool first = true; if (first) { first = false; NamedSetSRV("pes_hairsim", s_outSRV); }
    // cabeza: reposo -> mundo = mundo x (giro y lugar de la cabeza) x (su reposo)^-1, sin la escala del jugador
    const float* W = P->W; float s = 0; for (int k = 0; k < 3; k++) s += W[k] * W[k]; s = sqrtf(s); if (!(s > 1e-3f)) { Off(imm); return; }
    float qr[4] = { -P->headRestQ[0], -P->headRestQ[1], -P->headRestQ[2], P->headRestQ[3] }, qm[4]; hsp::QMul(P->headQ, qr, qm); hsp::QNorm(qm);
    hsp::Pose n; float mw[9]; for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) mw[i * 3 + j] = W[i * 4 + j] / s; float qw[4]; hsp::QFromM(mw, qw); hsp::QMul(qw, qm, n.q); hsp::QNorm(n.q);
    { const float x = qm[0], y = qm[1], z = qm[2], w = qm[3]; const float R[9] = { 1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y) };
      float m[3], d[3]; for (int k = 0; k < 3; k++) d[k] = hsp::kPiv[k] - P->headRestT[k]; for (int k = 0; k < 3; k++) m[k] = P->headT[k] + R[k * 3] * d[0] + R[k * 3 + 1] * d[1] + R[k * 3 + 2] * d[2]; for (int i = 0; i < 3; i++) n.c[i] = W[i * 4] * m[0] + W[i * 4 + 1] * m[1] + W[i * 4 + 2] * m[2] + W[i * 4 + 3]; }
    for (float v : n.c) if (!std::isfinite(v)) { Off(imm); return; } for (float v : n.q) if (!std::isfinite(v)) { Off(imm); return; }
    const float org[3] = { W[3], W[7], W[11] };                            // origen del modelo en el mundo
    // viento unico a la altura de la cabeza (como el resorte de las tarjetas)
    SimEnv E; if (g_windNow.on) { const float k = std::clamp(g_cfg.live[24][0] > 0.0f ? g_cfg.live[24][0] / 0.6f : 1.0f, 0.0f, 3.0f), a = g_windNow.dirDeg * 0.0174533f; E.wbase = (std::min)(g_windNow.speed * WindHeightK(g_windHeight, 1.75f) * sqrtf(k), 14.0f); E.wdir = { cosf(a), 0.0f, sinf(a) }; } else E.wdir = { 1, 0, 0 };
    s_drv.wind = E.wbase / 10.0f;
    { const float mm = HeadStrandMmPx(); s_drv.hz = mm > 1.5f ? 60.0f : 120.0f; }                  // de lejos (mas de 1.5 mm por pixel) la mitad de pasos: medido, la punta cambia 0.5 mm (mediana), 2.3 mm (p95)
    const double dt = clk - s_clock; const bool moved = P->frame != s_poseFrame && dt > 1e-5;
    const bool start = !s_on || !s_drv.init || P->skel != s_skel || dt < 0.0 || dt > 0.5 || (moved && s_drv.Jump(n));
    if (!start && !moved && s_still) return;                                                  // pausa: se publica una vez mas (vector de movimiento en cero) y despues nada
    GpuZoneScope gz(imm, kGzHairSim); CsSave keep(imm); s_k.n[0] = s_h.strands; s_k.n[1] = s_h.clusters; s_k.n[2] = s_h.cnodes; imm->CSSetConstantBuffers(0, 1, &s_cb);
    if (start) { s_drv.t = 0; s_drv.Start(n, E, hsp::kSettle, [&](const SimEnv& e, bool r) { Step(imm, e, r); }); s_nStart++; }
    else if (moved) s_drv.Frame(n, (float)dt, E, [&](const SimEnv& e, bool r) { Step(imm, e, r); });
    Publish(imm, start, org); s_on = true; s_skel = P->skel; s_still = !start && !moved;
    if (start || moved) { s_clock = clk; s_poseFrame = P->frame; }
    s_nFrames++; const double nw = Now();
    if (nw - s_logT > 30.0) { s_logT = nw; Log("pelo en vivo (806 z): %d cuadros, %d pasos, %d arranques; cabeza en %.2f %.2f %.2f, viento %.1f m/s", s_nFrames, s_nSteps, s_nStart, n.c[0], n.c[1], n.c[2], E.wbase); s_nFrames = s_nSteps = s_nStart = 0; }
}
void HairSimReload() { if (s_load.load() == -1) s_load.store(0); }                             // Ctrl+F5: volver a probar si faltaba el archivo
}
