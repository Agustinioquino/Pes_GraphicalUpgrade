// PES21 FX - FOTO EN 2K CON TODOS LOS EFECTOS (15/12 wa64mk, pedido de Agustin: "un super resolution para capturas",
// "solo quiero sacar fotos en 2k"; con DLDSR de NVIDIA se pierden efectos del juego y del mod).
//
// El juego sigue dibujando en su resolucion (1920x1080): no cambia NADA del render, asi que todos los efectos (los del
// juego y los del mod: SSS, GTAO, SSGI, sombras, bloom, desenfoque, color) salen igual que en pantalla. La foto grande
// se arma juntando varios cuadros del juego, cada uno con la camara girada una fraccion de pixel (superresolucion
// multicuadro, "drizzle"):
//   1. Ctrl + Alt + K (o x757 = 1 desde el menu / una tecla del ini) con la repeticion en PAUSA o la escena quieta.
//   2. Cuadro de referencia sin giro, despues N cuadros (y757, 0 = 12) con el objetivo de la camara corrido una
//      fraccion de pixel (secuencia de Halton). En cada uno se pide un corte de camara para que el TAA del juego y las
//      historias del mod arranquen limpias en la posicion nueva, y se espera z757 cuadros (0 = 30) a que converjan.
//   3. En un hilo aparte: el corrimiento real de cada cuadro se MIDE contra la referencia (Lucas-Kanade de traslacion,
//      2 niveles, subpixel), no se supone; cada pixel de cada cuadro se reparte en la grilla de 2560x1440 con un peso
//      gaussiano; segunda pasada robusta (lo que se movio entre cuadros, pasto con viento, particulas, pesa menos);
//      enfoque suave (w757, 0 = 0.3, negativo = sin enfoque).
//   4. PES21FX\capturas\2k\HHMMSS_2560x1440.png (PNG sin perdida) + una linea en el log con los corrimientos medidos.
// Al terminar la camara vuelve sola a su lugar (un corte mas). Un pitido corto al empezar y dos al guardar.
// La camara entra por el gancho de CameraSystem (camhook.cpp, partido / repeticion / camara libre). Si el gancho no
// esta (otra version del exe) la foto no arranca y lo dice el log. En el visor del Editar no hay gancho: no funciona.
#include "core.h"
#include <wincodec.h>
#include <atomic>
#include <thread>
#include <vector>
#include <string>
#include <cmath>
#include <cstring>
#include <algorithm>

namespace fx {

static const int kRow = 757;                         // x = 1 empezar (la DLL lo vuelve a 0), y muestras, z cuadros de espera, w enfoque
static std::atomic<bool> s_camOn{false}, s_cutReq{false};
static std::atomic<float> s_offA{0.0f}, s_offB{0.0f}, s_fov{0.0f};
static std::atomic<int> s_camCalls{0};
static std::atomic<bool> s_busy{false};               // capturando o procesando

struct Frame { std::vector<unsigned char> rgb; float ox = 0, oy = 0; };   // ox / oy = giro pedido en pixeles nominales
enum Phase { Idle, Settle, Done };
static Phase s_phase = Idle;
static int s_wait = 0, s_waitN = 30, s_sample = 0, s_nSamples = 12, s_calls0 = 0;
static float s_sharpen = 0.3f;
static UINT s_w = 0, s_h = 0;
static std::vector<Frame> s_frames;
static Frame s_end;                                   // referencia repetida al final: dice si la escena se movio
static ID3D11Texture2D* s_st = nullptr; static UINT s_stW = 0, s_stH = 0; static DXGI_FORMAT s_stFmt = DXGI_FORMAT_UNKNOWN;
static bool s_keyWas = false;

static float Halton(int i, int b) { float f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i /= b; } return r; }

// gancho de camara (hilo de render del juego, despues de la camara libre): gira el objetivo alrededor de la posicion
void SuperShotCam(unsigned char* b) {
    if (!b || !s_camOn.load()) return;
    s_camCalls++;
    float pos[3], tgt[3], up[3], fov; int proj;
    memcpy(pos, b, 12); memcpy(tgt, b + 0x0c, 12); memcpy(up, b + 0x18, 12); memcpy(&proj, b + 0x2c, 4); memcpy(&fov, b + 0x30, 4);
    // si el juego no rehace el parametro en cada cuadro (llega lo mismo que escribimos) se parte del objetivo original:
    // los giros no se acumulan
    static float s_lastOut[3] = { 1e30f, 0, 0 }, s_lastIn[3] = {};
    if (memcmp(tgt, s_lastOut, 12) == 0) memcpy(tgt, s_lastIn, 12); else memcpy(s_lastIn, tgt, 12);
    if (proj == 0 && fov == fov && fov > 0.0f) s_fov = fov > 3.2f ? fov * 0.0174533f : fov;   // la camara del partido lo trae en grados
    float f[3] = { tgt[0] - pos[0], tgt[1] - pos[1], tgt[2] - pos[2] };
    const float L = sqrtf(f[0] * f[0] + f[1] * f[1] + f[2] * f[2]); if (L < 1e-4f) return;
    for (float& v : f) v /= L;
    float r[3] = { f[1] * up[2] - f[2] * up[1], f[2] * up[0] - f[0] * up[2], f[0] * up[1] - f[1] * up[0] };
    const float rl = sqrtf(r[0] * r[0] + r[1] * r[1] + r[2] * r[2]); if (rl < 1e-4f) return;
    for (float& v : r) v /= rl;
    const float u[3] = { r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0] };
    float fv = s_fov.load(); if (!(fv > 0.01f && fv < 2.5f)) fv = 0.6f;
    const float pxAng = 2.0f * tanf(0.5f * fv) / (float)std::max(1u, s_h ? s_h : 1080u);   // tangente por pixel (vertical)
    const float a = s_offA.load() * pxAng, c = s_offB.load() * pxAng;
    for (int i = 0; i < 3; i++) tgt[i] = pos[i] + (f[i] + r[i] * a + u[i] * c) * L;
    memcpy(b + 0x0c, tgt, 12); memcpy(s_lastOut, tgt, 12);
    b[0x48] = s_cutReq.exchange(false) ? 0 : 1;      // 0 = corte: el TAA y las historias arrancan de nuevo en la posicion nueva
}

// ---- lectura del cuadro ----
static bool Grab(ID3D11Texture2D* frame, std::vector<unsigned char>& out) {
    D3D11_TEXTURE2D_DESC d; frame->GetDesc(&d);
    if (!s_st || s_stW != d.Width || s_stH != d.Height || s_stFmt != d.Format) {
        if (s_st) { s_st->Release(); s_st = nullptr; }
        D3D11_TEXTURE2D_DESC sd = d; sd.Usage = D3D11_USAGE_STAGING; sd.BindFlags = 0; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ; sd.MiscFlags = 0; sd.MipLevels = 1; sd.ArraySize = 1;
        if (FAILED(g_dev.dev->CreateTexture2D(&sd, nullptr, &s_st))) { s_st = nullptr; return false; }
        s_stW = d.Width; s_stH = d.Height; s_stFmt = d.Format;
    }
    g_dev.imm->CopyResource(s_st, frame);
    D3D11_MAPPED_SUBRESOURCE m;
    if (FAILED(g_dev.imm->Map(s_st, 0, D3D11_MAP_READ, 0, &m))) return false;   // espera a la GPU: la escena esta quieta, no importa el tiron
    out.resize((size_t)d.Width * d.Height * 3);
    auto U8 = [](float v) { return (unsigned char)(v <= 0 ? 0 : v >= 1 ? 255 : (int)(v * 255.0f + 0.5f)); };
    auto h2f = [](uint16_t h) { uint32_t s = (h >> 15) & 1, e = (h >> 10) & 31, mt = h & 1023; float v = e == 0 ? ldexpf((float)mt, -24) : e == 31 ? 1.0f : ldexpf((float)(mt | 1024), (int)e - 25); return s ? -v : v; };
    for (UINT y = 0; y < d.Height; y++) {
        const unsigned char* row = (const unsigned char*)m.pData + (size_t)y * m.RowPitch;
        unsigned char* o = out.data() + (size_t)y * d.Width * 3;   // RGB
        switch (d.Format) {
        case DXGI_FORMAT_B8G8R8A8_UNORM: case DXGI_FORMAT_B8G8R8A8_UNORM_SRGB: case DXGI_FORMAT_B8G8R8A8_TYPELESS: case DXGI_FORMAT_B8G8R8X8_UNORM:
            for (UINT x = 0; x < d.Width; x++) { o[x * 3] = row[x * 4 + 2]; o[x * 3 + 1] = row[x * 4 + 1]; o[x * 3 + 2] = row[x * 4]; } break;
        case DXGI_FORMAT_R10G10B10A2_UNORM: case DXGI_FORMAT_R10G10B10A2_TYPELESS:
            for (UINT x = 0; x < d.Width; x++) { uint32_t p = ((const uint32_t*)row)[x]; o[x * 3] = (unsigned char)((p & 1023) >> 2); o[x * 3 + 1] = (unsigned char)(((p >> 10) & 1023) >> 2); o[x * 3 + 2] = (unsigned char)(((p >> 20) & 1023) >> 2); } break;
        case DXGI_FORMAT_R16G16B16A16_FLOAT: case DXGI_FORMAT_R16G16B16A16_TYPELESS:
            for (UINT x = 0; x < d.Width; x++) { const uint16_t* q = (const uint16_t*)row + x * 4; o[x * 3] = U8(h2f(q[0])); o[x * 3 + 1] = U8(h2f(q[1])); o[x * 3 + 2] = U8(h2f(q[2])); } break;
        default:   // R8G8B8A8
            for (UINT x = 0; x < d.Width; x++) { o[x * 3] = row[x * 4]; o[x * 3 + 1] = row[x * 4 + 1]; o[x * 3 + 2] = row[x * 4 + 2]; } break;
        }
    }
    g_dev.imm->Unmap(s_st, 0);
    return true;
}

// ---- procesado (hilo aparte) ----
struct Img { int w = 0, h = 0; std::vector<float> v; float at(int x, int y) const { x = std::clamp(x, 0, w - 1); y = std::clamp(y, 0, h - 1); return v[(size_t)y * w + x]; }
    float bil(float x, float y) const { const int x0 = (int)floorf(x), y0 = (int)floorf(y); const float fx_ = x - x0, fy = y - y0;
        return (at(x0, y0) * (1 - fx_) + at(x0 + 1, y0) * fx_) * (1 - fy) + (at(x0, y0 + 1) * (1 - fx_) + at(x0 + 1, y0 + 1) * fx_) * fy; } };
static Img Luma(const std::vector<unsigned char>& rgb, int w, int h) {
    Img I; I.w = w; I.h = h; I.v.resize((size_t)w * h);
    for (size_t i = 0; i < I.v.size(); i++) I.v[i] = (0.2126f * rgb[i * 3] + 0.7152f * rgb[i * 3 + 1] + 0.0722f * rgb[i * 3 + 2]) * (1.0f / 255.0f);
    return I;
}
static Img Half(const Img& a) { Img b; b.w = a.w / 2; b.h = a.h / 2; b.v.resize((size_t)b.w * b.h);
    for (int y = 0; y < b.h; y++) for (int x = 0; x < b.w; x++) b.v[(size_t)y * b.w + x] = 0.25f * (a.at(2 * x, 2 * y) + a.at(2 * x + 1, 2 * y) + a.at(2 * x, 2 * y + 1) + a.at(2 * x + 1, 2 * y + 1));
    return b; }
// corrimiento d tal que F(x) ~ R(x + d) (Lucas-Kanade de traslacion sobre el centro de la imagen)
static void LK(const Img& R, const Img& F, float& dx, float& dy, int step) {
    const int x0 = R.w / 5, x1 = R.w - R.w / 5, y0 = R.h / 5, y1 = R.h - R.h / 5;
    for (int it = 0; it < 12; it++) {
        double a = 0, b = 0, c = 0, ex = 0, ey = 0;
        for (int y = y0; y < y1; y += step) for (int x = x0; x < x1; x += step) {
            const float px = x + dx, py = y + dy;
            const float gx = 0.5f * (R.bil(px + 1, py) - R.bil(px - 1, py)), gy = 0.5f * (R.bil(px, py + 1) - R.bil(px, py - 1));
            const float e = F.v[(size_t)y * F.w + x] - R.bil(px, py);
            a += gx * gx; b += gx * gy; c += gy * gy; ex += gx * e; ey += gy * e;
        }
        const double det = a * c - b * b; if (fabs(det) < 1e-12) return;
        const float sx = (float)((c * ex - b * ey) / det), sy = (float)((a * ey - b * ex) / det);
        dx += sx; dy += sy;
        if (fabsf(sx) < 0.002f && fabsf(sy) < 0.002f) break;
    }
}

static bool SavePng(const std::wstring& path, int w, int h, const std::vector<unsigned char>& bgr) {
    CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    IWICImagingFactory* f = nullptr;
    if (FAILED(CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&f))) || !f) return false;
    IWICStream* s = nullptr; IWICBitmapEncoder* e = nullptr; IWICBitmapFrameEncode* fr = nullptr; IPropertyBag2* props = nullptr;
    WICPixelFormatGUID pf = GUID_WICPixelFormat24bppBGR;
    bool ok = SUCCEEDED(f->CreateStream(&s)) && SUCCEEDED(s->InitializeFromFilename(path.c_str(), GENERIC_WRITE))
           && SUCCEEDED(f->CreateEncoder(GUID_ContainerFormatPng, nullptr, &e)) && SUCCEEDED(e->Initialize(s, WICBitmapEncoderNoCache))
           && SUCCEEDED(e->CreateNewFrame(&fr, &props)) && SUCCEEDED(fr->Initialize(props)) && SUCCEEDED(fr->SetSize(w, h)) && SUCCEEDED(fr->SetPixelFormat(&pf))
           && SUCCEEDED(fr->WritePixels(h, w * 3, (UINT)bgr.size(), (BYTE*)bgr.data())) && SUCCEEDED(fr->Commit()) && SUCCEEDED(e->Commit());
    if (props) props->Release(); if (fr) fr->Release(); if (e) e->Release(); if (s) s->Release(); f->Release();
    return ok;
}

static void Process(std::vector<Frame> frames, Frame endRef, int w, int h, float sharpen, std::wstring path) {
    const DWORD t0 = GetTickCount();
    const Img R = Luma(frames[0].rgb, w, h), R2 = Half(R);
    std::vector<float> dxs(frames.size(), 0.0f), dys(frames.size(), 0.0f);
    std::string shifts;
    for (size_t k = 1; k < frames.size(); k++) {
        const Img F = Luma(frames[k].rgb, w, h), F2 = Half(F);
        float dx = 0, dy = 0;
        LK(R2, F2, dx, dy, 2); dx *= 2; dy *= 2;      // grueso a media resolucion (aguanta 1-2 pixeles)
        LK(R, F, dx, dy, 2);                         // fino
        dxs[k] = dx; dys[k] = dy;
        char t[48]; snprintf(t, sizeof t, " (%.2f %.2f)", dx, dy); shifts += t;
    }
    // la escena se movio? (referencia del principio contra la del final, mismo giro)
    double mv = 0; if (!endRef.rgb.empty()) { for (size_t i = 0; i < endRef.rgb.size(); i += 7) mv += fabs((int)endRef.rgb[i] - (int)frames[0].rgb[i]); mv /= (endRef.rgb.size() / 7.0) * 255.0; }

    const float s = std::clamp(1440.0f / (float)h, 1.25f, 2.0f);
    const int W = (int)lroundf(w * s), H = (int)lroundf(h * s);
    const float sig = 0.45f * s, inv2s2 = 1.0f / (2.0f * sig * sig);   // en pixeles de salida
    std::vector<float> acc((size_t)W * H * 3, 0.0f), wt((size_t)W * H, 0.0f), base;
    for (int pass = 0; pass < 2; pass++) {
        std::fill(acc.begin(), acc.end(), 0.0f); std::fill(wt.begin(), wt.end(), 0.0f);
        for (size_t k = 0; k < frames.size(); k++) {
            const unsigned char* src = frames[k].rgb.data();
            for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
                const float ox = (x + dxs[k] + 0.5f) * s - 0.5f, oy = (y + dys[k] + 0.5f) * s - 0.5f;
                const int cx = (int)floorf(ox + 0.5f), cy = (int)floorf(oy + 0.5f);
                const unsigned char* p = src + ((size_t)y * w + x) * 3;
                const float r = p[0] * (1.0f / 255.0f), g = p[1] * (1.0f / 255.0f), bl = p[2] * (1.0f / 255.0f);
                float rob = 1.0f;
                if (pass == 1 && cx >= 0 && cy >= 0 && cx < W && cy < H) {   // lo que no coincide con la primera pasada pesa menos
                    const float* q = &base[((size_t)cy * W + cx) * 3];
                    const float dd = std::max(fabsf(r - q[0]), std::max(fabsf(g - q[1]), fabsf(bl - q[2]))) / 0.06f;
                    rob = 1.0f / (1.0f + dd * dd);
                }
                for (int yy = cy - 1; yy <= cy + 1; yy++) { if (yy < 0 || yy >= H) continue;
                    for (int xx = cx - 1; xx <= cx + 1; xx++) { if (xx < 0 || xx >= W) continue;
                        const float ddx = xx - ox, ddy = yy - oy, ww = expf(-(ddx * ddx + ddy * ddy) * inv2s2) * rob;
                        float* a = &acc[((size_t)yy * W + xx) * 3]; a[0] += r * ww; a[1] += g * ww; a[2] += bl * ww; wt[(size_t)yy * W + xx] += ww; } }
            }
        }
        std::vector<float> out((size_t)W * H * 3);
        for (size_t i = 0; i < wt.size(); i++) {
            if (wt[i] > 1e-4f) { out[i * 3] = acc[i * 3] / wt[i]; out[i * 3 + 1] = acc[i * 3 + 1] / wt[i]; out[i * 3 + 2] = acc[i * 3 + 2] / wt[i]; }
            else if (!base.empty()) { out[i * 3] = base[i * 3]; out[i * 3 + 1] = base[i * 3 + 1]; out[i * 3 + 2] = base[i * 3 + 2]; }
            else { out[i * 3] = out[i * 3 + 1] = out[i * 3 + 2] = 0.0f; }
        }
        base.swap(out);
    }
    // enfoque suave (mascara de desenfoque 3x3)
    std::vector<unsigned char> bgr((size_t)W * H * 3);
    auto B = [&](int x, int y, int c) { x = std::clamp(x, 0, W - 1); y = std::clamp(y, 0, H - 1); return base[((size_t)y * W + x) * 3 + c]; };
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) for (int c = 0; c < 3; c++) {
        float v = B(x, y, c);
        if (sharpen > 0.0f) {
            const float bl = (4 * v + 2 * (B(x - 1, y, c) + B(x + 1, y, c) + B(x, y - 1, c) + B(x, y + 1, c)) + B(x - 1, y - 1, c) + B(x + 1, y - 1, c) + B(x - 1, y + 1, c) + B(x + 1, y + 1, c)) / 16.0f;
            v += sharpen * (v - bl);
        }
        bgr[((size_t)y * W + x) * 3 + (2 - c)] = (unsigned char)std::clamp((int)lroundf(v * 255.0f), 0, 255);
    }
    std::wstring p = path; wchar_t sz[48]; swprintf(sz, 48, L"_%dx%d%s.png", W, H, mv > 0.01 ? L"_escena-movida" : L""); p += sz;
    const bool ok = SavePng(p, W, H, bgr);
    Log("foto 2k: %s %dx%d desde %d cuadros %ux%u en %.1f s (escena movida %.3f%s; corrimientos medidos en pixeles:%s)", ok ? "guardada" : "NO SE PUDO GUARDAR", W, H, (int)frames.size(), w, h,
        (GetTickCount() - t0) / 1000.0, mv, mv > 0.01 ? " = NO estaba quieta: usar la repeticion en pausa" : "", shifts.c_str());
    if (ok) { MessageBeep(MB_OK); Sleep(180); MessageBeep(MB_OK); }
    s_busy = false;
}

static void Finish(bool ok, const char* why) {
    s_camOn = false; s_offA = 0; s_offB = 0;
    s_phase = Idle;
    if (!ok) { Log("foto 2k: cancelada (%s)", why); s_frames.clear(); s_end = Frame(); s_busy = false; MessageBeep(MB_ICONHAND); return; }
    std::wstring dir = g_cfg.baseDir + L"capturas"; CreateDirectoryW(dir.c_str(), nullptr); dir += L"\\2k"; CreateDirectoryW(dir.c_str(), nullptr);
    SYSTEMTIME st; GetLocalTime(&st); wchar_t nm[32]; swprintf(nm, 32, L"\\%02d%02d%02d", st.wHour, st.wMinute, st.wSecond);
    std::thread(Process, std::move(s_frames), std::move(s_end), (int)s_w, (int)s_h, s_sharpen, dir + nm).detach();
    s_frames.clear(); s_end = Frame();
}

// Present, despues de la copia del cuadro (s_frameTex de hooks.cpp)
void SuperShotPresent(ID3D11Texture2D* frame, bool focused) {
    if (!g_dev.dev || !g_dev.imm) return;
    float* row = g_cfg.live[kRow];
    const bool key = focused && (GetAsyncKeyState('K') & 0x8000) && (GetAsyncKeyState(VK_CONTROL) & 0x8000) && (GetAsyncKeyState(VK_MENU) & 0x8000) && !(GetAsyncKeyState(VK_SHIFT) & 0x8000);
    const bool press = key && !s_keyWas; s_keyWas = key;
    const bool asked = row[0] > 0.5f; if (asked) row[0] = 0.0f;
    if (s_phase == Idle) {
        if (!(press || asked)) return;
        if (s_busy.load()) { Log("foto 2k: todavia se esta armando la anterior"); return; }
        if (!frame) { Log("foto 2k: sin copia del cuadro (optimizar_present apagado?)"); return; }
        D3D11_TEXTURE2D_DESC d; frame->GetDesc(&d); s_w = d.Width; s_h = d.Height;
        s_nSamples = row[1] >= 4.0f ? std::min(32, (int)row[1]) : 12;
        s_waitN = row[2] >= 4.0f ? std::min(240, (int)row[2]) : 30;
        s_sharpen = row[3] < 0.0f ? 0.0f : row[3] > 0.0f ? std::min(1.5f, row[3]) : 0.3f;
        s_frames.clear(); s_end = Frame(); s_sample = 0; s_wait = 0;
        s_offA = 0; s_offB = 0; s_cutReq = true; s_calls0 = s_camCalls.load(); s_camOn = true; s_busy = true;
        s_phase = Settle;
        Log("foto 2k: empieza (%ux%u, %d cuadros + referencia, %d cuadros de espera cada uno, enfoque %.2f)", s_w, s_h, s_nSamples, s_waitN, s_sharpen);
        MessageBeep(MB_OK);
        return;
    }
    if (press) { Finish(false, "otra vez Ctrl + Alt + K"); return; }
    D3D11_TEXTURE2D_DESC d; if (!frame) { Finish(false, "sin cuadro"); return; } frame->GetDesc(&d);
    if (d.Width != s_w || d.Height != s_h) { Finish(false, "cambio el tamano de la pantalla"); return; }
    if (++s_wait < s_waitN) return;
    if (s_camCalls.load() - s_calls0 < 2) { Finish(false, "la camara del juego no pasa por el gancho (camhook): solo partido / repeticion / camara libre"); return; }
    Frame fr; fr.ox = s_offA.load(); fr.oy = s_offB.load();
    if (!Grab(frame, fr.rgb)) { Finish(false, "no se pudo leer el cuadro"); return; }
    if (s_sample <= s_nSamples) s_frames.push_back(std::move(fr)); else s_end = std::move(fr);
    s_sample++;
    if (s_sample > s_nSamples + 1) { Finish(true, nullptr); return; }
    if (s_sample <= s_nSamples) { s_offA = Halton(s_sample, 2) - 0.5f; s_offB = Halton(s_sample, 3) - 0.5f; }   // +-0.5 pixel
    else { s_offA = 0; s_offB = 0; }                                                                    // referencia final
    s_cutReq = true; s_wait = 0; s_calls0 = s_camCalls.load();
}

bool SuperShotBusy() { return s_busy.load(); }

} // namespace fx
