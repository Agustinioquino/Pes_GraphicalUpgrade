// PES21 FX (27/10) - brazos, manos y muslos de TorsoBody para las caras reales.
// Las caras reales del parche traen face\real\<id>\sourceimages\#windx11\arm_bsm.ftex y thigh_bsm.ftex (el atlas de Konami a
// 2048 con el tono que eligio cada facemaker). El juego las usa en las mallas del brazo, de las manos y del muslo en lugar de
// arm_N_bsm / thigh_N_bsm de TorsoBody (4096), mientras el torso si usa torso_N_bsm de TorsoBody: salto de tono y de detalle
// justo en la linea de la manga (borde de arm.fmdl con pants_*_sub) y en el muslo, con o sin los shaders del mod.
// Aca, en esos dibujos (VS de la piel 1c02a92a, reconocidos por su cantidad de indices como en manos.cpp), si t0 no es una
// textura de 4096 se enlaza la de TorsoBody del tono del jugador. El tono N sale de la textura del torso del mismo personaje:
// el dibujo del torso lleva torso_N_bsm en t0; se copia un mip chico de esa textura a staging (en Present, contexto inmediato)
// y se compara byte a byte con el mismo mip de torso_1..6_bsm.ftex de TorsoBody (son los mismos datos: el juego las creo de
// esos archivos). El personaje de cada dibujo se reconoce por su bloque de huesos (b6: buffer + desplazamiento); si no
// coincide con ningun torso del cuadro vale el ultimo torso dibujado en ese contexto (el juego dibuja las mallas de un
// personaje seguidas).
// Fila 321: x prendido, y tambien muslos, z tono forzado (0 = el del torso, 1..6), w log de cada dibujo (los primeros).
// Las texturas se leen de livecpk\<carpeta>\Asset\model\character\common\sourceimages\#windx11 (la primera carpeta de livecpk
// de Sider que tenga arm_1_bsm.ftex de 4096; o la carpeta escrita en PES21FX\torsobody_texturas.txt) con un lector de FTEX
// propio (inflate.cpp) y se crean una sola vez por tono, con todos sus mips y en sRGB si la del juego lo es.
#include "core.h"
#include <d3d11_1.h>
#include <algorithm>
#include <atomic>
#include <cstring>
#include <map>
#include <mutex>
#include <string>
#include <unordered_map>
#include <vector>

namespace fx {

bool InflateZlib(const uint8_t* in, size_t n, std::vector<uint8_t>& out, size_t expect);   // inflate.cpp

namespace {

static const uint64_t kSkinVS = 0x1c02a92ab4ae3362ULL;
// mallas (cantidad de indices del dibujo): = kLimbs / kVars de manos.cpp
static const UINT kArmIdx[] = { 37458, 37461, 34272, 34278 };                     // arm, arm_cap, arm_glove, arm_glove_cap
static const UINT kThighIdx[] = { 50340, 33102, 21690, 51876, 24525, 15996,      // thigh_short / middle / long y classic
                                   65283, 47616, 34560, 65289, 49158, 33030,
                                   65292, 65295, 56841, 40710, 25350 };   // (19/12 vcc50i) pierna entera    // (15/12 vcc50i) las piernas nuevas (misma textura thigh_N_bsm)
static const UINT kTorsoIdx[] = { 26634, 27201, 34683 };                          // pants_*_sub mallas 1..3
static const int kTones = 6;

struct FtexInfo { uint16_t fmt = 0, w = 0, h = 0; int mips = 0; std::vector<std::vector<uint8_t>> data; };

static inline uint16_t Rd16(const std::vector<uint8_t>& d, size_t o) { return (uint16_t)(d[o] | (d[o + 1] << 8)); }
static inline uint32_t Rd32(const std::vector<uint8_t>& d, size_t o) { return (uint32_t)d[o] | ((uint32_t)d[o + 1] << 8) | ((uint32_t)d[o + 2] << 16) | ((uint32_t)d[o + 3] << 24); }

static bool ReadAll(const std::wstring& path, std::vector<uint8_t>& out) {
    HANDLE h = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr);
    if (h == INVALID_HANDLE_VALUE) return false;
    LARGE_INTEGER sz; if (!GetFileSizeEx(h, &sz) || sz.QuadPart <= 0 || sz.QuadPart > (1 << 28)) { CloseHandle(h); return false; }
    out.resize((size_t)sz.QuadPart);
    size_t got = 0;
    while (got < out.size()) {
        DWORD rd = 0; DWORD want = (DWORD)std::min<size_t>(out.size() - got, 1u << 24);
        if (!ReadFile(h, out.data() + got, want, &rd, nullptr) || rd == 0) { CloseHandle(h); return false; }
        got += rd;
    }
    CloseHandle(h);
    return true;
}
// cabecera y mips [from, to) de una FTEX (tools/ftex.py): 64 bytes de cabecera, tabla de mips de 16 bytes y, por mip, una tabla
// de trozos de 8 bytes (comprimido u16, descomprimido u16 (0 = 65536), desplazamiento u32 con el bit 31 = sin comprimir)
static bool ReadFtex(const std::vector<uint8_t>& d, FtexInfo& f, int from, int to) {
    if (d.size() < 64 || memcmp(d.data(), "FTEX", 4) != 0) return false;
    f.fmt = Rd16(d, 8); f.w = Rd16(d, 10); f.h = Rd16(d, 12); f.mips = d[16];
    if (f.mips < 1 || f.mips > 16 || d.size() < 64 + 16 * (size_t)f.mips) return false;
    f.data.resize(f.mips);
    for (int i = from; i < to && i < f.mips; i++) {
        const size_t e = 64 + 16 * (size_t)i;
        uint32_t off = Rd32(d, e), usz = Rd32(d, e + 4); uint16_t cc = Rd16(d, e + 14);
        std::vector<uint8_t> m; m.reserve(usz);
        for (int k = 0; k < cc; k++) {
            const size_t t = (size_t)off + 8 * (size_t)k; if (t + 8 > d.size()) return false;
            uint16_t c = Rd16(d, t), u = Rd16(d, t + 2); uint32_t o = Rd32(d, t + 4);
            const bool raw = (o & 0x80000000u) != 0; o &= 0x7fffffffu;
            const size_t s = (size_t)off + o; if (s + c > d.size()) return false;
            if (raw || (c == u && d[s] != 0x78)) m.insert(m.end(), d.begin() + s, d.begin() + s + c);
            else { std::vector<uint8_t> t2; if (!InflateZlib(&d[s], c, t2, u ? u : 65536)) return false; m.insert(m.end(), t2.begin(), t2.end()); }
        }
        if (m.size() != usz) return false;
        f.data[i] = std::move(m);
    }
    return true;
}
static bool FmtOf(uint16_t ftexFmt, bool srgb, DXGI_FORMAT* fmt, UINT* blk) {
    switch (ftexFmt) {
    case 2: *fmt = srgb ? DXGI_FORMAT_BC1_UNORM_SRGB : DXGI_FORMAT_BC1_UNORM; *blk = 8; return true;
    case 3: *fmt = srgb ? DXGI_FORMAT_BC2_UNORM_SRGB : DXGI_FORMAT_BC2_UNORM; *blk = 16; return true;
    case 4: *fmt = srgb ? DXGI_FORMAT_BC3_UNORM_SRGB : DXGI_FORMAT_BC3_UNORM; *blk = 16; return true;
    case 9: *fmt = DXGI_FORMAT_BC5_UNORM; *blk = 16; return true;
    case 11: *fmt = srgb ? DXGI_FORMAT_BC7_UNORM_SRGB : DXGI_FORMAT_BC7_UNORM; *blk = 16; return true;
    }
    return false;
}
static bool IsSrgb(DXGI_FORMAT f) {
    return f == DXGI_FORMAT_BC1_UNORM_SRGB || f == DXGI_FORMAT_BC2_UNORM_SRGB || f == DXGI_FORMAT_BC3_UNORM_SRGB || f == DXGI_FORMAT_BC7_UNORM_SRGB || f == DXGI_FORMAT_R8G8B8A8_UNORM_SRGB;
}
static ID3D11ShaderResourceView* MakeTexture(const FtexInfo& f, bool srgb, const char* what) {
    DXGI_FORMAT fmt; UINT blk;
    if (!FmtOf(f.fmt, srgb, &fmt, &blk)) { Log("brazos de TorsoBody: %s: formato FTEX %u no previsto", what, f.fmt); return nullptr; }
    std::vector<D3D11_SUBRESOURCE_DATA> sd(f.mips);
    for (int i = 0; i < f.mips; i++) {
        const UINT w = std::max<UINT>(1, f.w >> i), h = std::max<UINT>(1, f.h >> i);
        const size_t need = (size_t)((w + 3) / 4) * ((h + 3) / 4) * blk;
        if (f.data[i].size() != need) { Log("brazos de TorsoBody: %s: mip %d tiene %zu bytes, esperaba %zu", what, i, f.data[i].size(), need); return nullptr; }
        sd[i].pSysMem = f.data[i].data(); sd[i].SysMemPitch = ((w + 3) / 4) * blk; sd[i].SysMemSlicePitch = (UINT)need;
    }
    D3D11_TEXTURE2D_DESC td{}; td.Width = f.w; td.Height = f.h; td.MipLevels = f.mips; td.ArraySize = 1; td.Format = fmt;
    td.SampleDesc.Count = 1; td.Usage = D3D11_USAGE_IMMUTABLE; td.BindFlags = D3D11_BIND_SHADER_RESOURCE;
    ID3D11Texture2D* t = nullptr; ID3D11ShaderResourceView* v = nullptr;
    if (FAILED(g_dev.dev->CreateTexture2D(&td, sd.data(), &t)) || !t) { Log("brazos de TorsoBody: %s: no se pudo crear la textura", what); return nullptr; }
    g_dev.dev->CreateShaderResourceView(t, nullptr, &v); t->Release();
    return v;
}

// ---------------------------------------------------------------- estado
static std::mutex s_mx;
static bool s_init = false, s_ok = false;
static std::wstring s_dir;                        // carpeta #windx11 de TorsoBody (con barra final)
static int s_cmpMip = -1; static UINT s_cmpW = 0; // mip de comparacion (64 px) y su ancho
static std::vector<uint8_t> s_torsoFp[kTones + 1];   // mip de comparacion de torso_N_bsm (1..6)
enum Kind { K_ARM = 0, K_THIGH = 1, K_TORSO = 2 };   // (torso: para el cuello de las caras reales, pes_collar.hlsli en t29 de los PS de la cara)
static const wchar_t* const kKindFile[3] = { L"arm_%d_bsm.ftex", L"thigh_%d_bsm.ftex", L"torso_%d_bsm.ftex" };
static ID3D11ShaderResourceView* s_tex[3][kTones + 1] = {};
static bool s_texFail[3][kTones + 1] = {};
static bool s_srgb = true, s_srgbKnown = false;
static std::unordered_map<ID3D11Resource*, int> s_texTone;   // textura del juego -> tono (1..6; 0 = no es un torso de TorsoBody; -1 = pendiente)
struct Pend { ID3D11Resource* res; ID3D11Texture2D* st; int tries; };
static std::vector<Pend> s_pend;
struct KeyN { ID3D11Buffer* b; UINT f; int n; };
static std::vector<KeyN> s_keys;                  // bloque de huesos -> tono, dibujos del cuadro
static thread_local int t_lastTone = 0;           // ultimo torso dibujado en este contexto
static std::vector<KeyN> s_keysPrev;              // (16/11) las claves del cuadro anterior (el brazo puede dibujarse antes que su torso)
static thread_local int t_armTorsoTone = 0;       // (16/11) tono del torso del personaje del ultimo brazo de cara real (franja de union, t46)
static std::atomic<int> s_logs{0};
static std::atomic<unsigned> s_swaps{0}, s_unknown{0};
// (27/10 b) fila 327: tono de la cara. La textura de brazo de cada cara real se mide una vez en la GPU (pes_tono_brazo_cs.hlsl:
// su mip de 64 px contra el de arm_1..6 de TorsoBody) y el tono queda guardado EN la textura (SetPrivateData: muere con ella,
// sin referencias ni direcciones reusadas). El torso del mismo personaje (misma clave b6 en el cuadro anterior) pasa a
// torso_M de ese tono; brazos, manos y muslos a arm_M / thigh_M: todo el cuerpo del mismo juego de texturas y del tono de la cara.
static const GUID kToneGuid = { 0x6d1f3a52, 0x8b47, 0x4c1e, { 0x9a, 0x21, 0x5e, 0x77, 0x0c, 0x3d, 0xb4, 0x27 } };
struct FPend { ID3D11Resource* res; ID3D11ShaderResourceView* srv; ID3D11Buffer* st; UINT mip; int tries; };
static std::vector<FPend> s_fpend;
static std::vector<KeyN> s_faceKeys, s_faceKeysPrev;   // clave b6 -> tono de la cara (cuadro actual / anterior)
static ID3D11ComputeShader* s_toneCS = nullptr; static bool s_toneTried = false;
static ID3D11Buffer* s_toneBuf = nullptr; static ID3D11UnorderedAccessView* s_toneUAV = nullptr; static ID3D11Buffer* s_toneCB = nullptr;
static ID3D11ShaderResourceView* s_armRef[kTones] = {};   // mip de 64 px de arm_1..6 (referencia del shader)
static std::atomic<unsigned> s_torsoSwaps{0}, s_torsoMiss{0};

static std::wstring Widen(const std::string& a) {
    int n = MultiByteToWideChar(CP_UTF8, 0, a.c_str(), -1, nullptr, 0);
    std::wstring w(n ? n - 1 : 0, L'\0'); if (n) MultiByteToWideChar(CP_UTF8, 0, a.c_str(), -1, w.data(), n);
    return w;
}
static bool Exists(const std::wstring& p) { return GetFileAttributesW(p.c_str()) != INVALID_FILE_ATTRIBUTES; }
static std::wstring Trim(std::wstring s) {
    while (!s.empty() && (s.back() == L' ' || s.back() == L'\r' || s.back() == L'\n' || s.back() == L'\t' || s.back() == L'"')) s.pop_back();
    size_t i = 0; while (i < s.size() && (s[i] == L' ' || s[i] == L'\t' || s[i] == L'"')) i++;
    return s.substr(i);
}
// la carpeta #windx11 de TorsoBody: PES21FX\torsobody_texturas.txt (una linea) o la primera raiz de livecpk de Sider que tenga
// arm_1_bsm.ftex de 4096 de ancho
static std::wstring FindDir() {
    std::vector<uint8_t> txt;
    if (ReadAll(g_cfg.baseDir + L"torsobody_texturas.txt", txt)) {
        std::string a(txt.begin(), txt.end()); size_t nl = a.find_first_of("\r\n"); if (nl != std::string::npos) a = a.substr(0, nl);
        std::wstring d = Trim(Widen(a));
        if (!d.empty() && d.back() != L'\\') d += L'\\';
        if (Exists(d + L"arm_1_bsm.ftex")) return d;
        Log("brazos de TorsoBody: torsobody_texturas.txt apunta a %ls pero ahi no esta arm_1_bsm.ftex", d.c_str());
    }
    const std::wstring game = g_cfg.baseDir + L"..\\";
    WIN32_FIND_DATAW fd; HANDLE h = FindFirstFileW((game + L"*").c_str(), &fd);
    if (h == INVALID_HANDLE_VALUE) return L"";
    std::wstring best;
    do {
        if (!(fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || fd.cFileName[0] == L'.') continue;
        const std::wstring sd = game + fd.cFileName + L"\\";
        if (!Exists(sd + L"sider.ini")) continue;
        WIN32_FIND_DATAW fr; HANDLE hr = FindFirstFileW((sd + L"livecpk\\*").c_str(), &fr);
        if (hr == INVALID_HANDLE_VALUE) continue;
        do {
            if (!(fr.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || fr.cFileName[0] == L'.') continue;
            const std::wstring d = sd + L"livecpk\\" + fr.cFileName + L"\\Asset\\model\\character\\common\\sourceimages\\#windx11\\";
            if (!Exists(d + L"arm_1_bsm.ftex")) continue;
            std::vector<uint8_t> hdr; FtexInfo f;
            if (ReadAll(d + L"arm_1_bsm.ftex", hdr) && ReadFtex(hdr, f, 0, 0) && f.w >= 4096) { best = d; break; }
            Log("brazos de TorsoBody: %ls tiene arm_1_bsm.ftex pero no es de 4096: se sigue buscando", d.c_str());
        } while (FindNextFileW(hr, &fr));
        FindClose(hr);
        if (!best.empty()) break;
    } while (FindNextFileW(h, &fd));
    FindClose(h);
    return best;
}
// huellas de torso_1..6: el mip de 64 px
static void Init() {
    if (s_init) return;
    s_init = true;
    s_dir = FindDir();
    if (s_dir.empty()) { Log("brazos de TorsoBody: no encontre la carpeta de texturas de TorsoBody (livecpk\\*\\Asset\\model\\character\\common\\sourceimages\\#windx11 con arm_1_bsm.ftex de 4096): apagado"); return; }
    int got = 0;
    for (int n = 1; n <= kTones; n++) {
        wchar_t name[48]; swprintf(name, 48, L"torso_%d_bsm.ftex", n);
        std::vector<uint8_t> d; FtexInfo f;
        if (!ReadAll(s_dir + name, d) || !ReadFtex(d, f, 0, 0)) { Log("brazos de TorsoBody: falta o no se lee %ls", name); continue; }
        int mip = 0; UINT w = f.w; while (w > 64 && mip + 1 < f.mips) { mip++; w >>= 1; }
        if (s_cmpMip < 0) { s_cmpMip = mip; s_cmpW = w; }
        if (mip != s_cmpMip || w != s_cmpW) { Log("brazos de TorsoBody: %ls no tiene el mismo tamano que torso_1: no se puede reconocer ese tono", name); continue; }
        if (!ReadFtex(d, f, mip, mip + 1)) { Log("brazos de TorsoBody: %ls: no se pudo leer el mip %d", name, mip); continue; }
        s_torsoFp[n] = std::move(f.data[mip]); got++;
    }
    for (int a = 1; a <= kTones; a++) for (int b = a + 1; b <= kTones; b++)
        if (!s_torsoFp[a].empty() && s_torsoFp[a] == s_torsoFp[b]) Log("brazos de TorsoBody: torso_%d y torso_%d tienen el mismo mip de %u px: no se distinguen", a, b, s_cmpW);
    s_ok = got > 0;
    Log("brazos de TorsoBody: carpeta %ls, huellas de %d torsos (mip %d, %u px)%s", s_dir.c_str(), got, s_cmpMip, s_cmpW, s_ok ? "" : ": apagado");
}
static ID3D11ShaderResourceView* Tone(int n, Kind kind) {
    if (n < 1 || n > kTones) return nullptr;
    ID3D11ShaderResourceView** slot = &s_tex[kind][n]; bool* fail = &s_texFail[kind][n];
    if (*slot || *fail) return *slot;
    wchar_t name[48]; swprintf(name, 48, kKindFile[kind], n);
    std::vector<uint8_t> d; FtexInfo f; char what[48]; snprintf(what, sizeof what, "%ls", name);
    if (!ReadAll(s_dir + name, d) || !ReadFtex(d, f, 0, 99)) { Log("brazos de TorsoBody: falta o no se lee %ls", name); *fail = true; return nullptr; }
    *slot = MakeTexture(f, s_srgb, what);
    if (!*slot) *fail = true;
    else Log("brazos de TorsoBody: %ls cargada (%ux%u, %d mips, formato %u%s)", name, f.w, f.h, f.mips, f.fmt, s_srgb ? ", sRGB" : "");
    return *slot;
}
// (27/10 b) tono de la cara guardado en la textura: -2 = sin medir, -1 = en la GPU, 0 = no se pudo, 1..6
static int FaceToneGet(ID3D11Resource* r) { int v = 0; UINT sz = sizeof v; if (FAILED(r->GetPrivateData(kToneGuid, &sz, &v)) || sz != sizeof v) return -2; return v; }
static void FaceToneSet(ID3D11Resource* r, int v) { r->SetPrivateData(kToneGuid, sizeof v, &v); }
static bool ToneInit() {
    if (s_toneTried) return s_toneCS && s_toneUAV && s_toneCB;
    if (!s_srgbKnown) return false;   // las referencias van con la misma vista (sRGB o no) que las texturas del juego
    s_toneTried = true;
    if (ID3DBlob* b = CompileNamedShader(L"pes_tono_brazo_cs.hlsl", "cs_5_0")) { if (FAILED(g_dev.dev->CreateComputeShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_toneCS))) s_toneCS = nullptr; b->Release(); }
    D3D11_BUFFER_DESC bd{}; bd.ByteWidth = 64; bd.Usage = D3D11_USAGE_DEFAULT; bd.BindFlags = D3D11_BIND_UNORDERED_ACCESS; bd.MiscFlags = D3D11_RESOURCE_MISC_BUFFER_ALLOW_RAW_VIEWS;
    if (SUCCEEDED(g_dev.dev->CreateBuffer(&bd, nullptr, &s_toneBuf))) {
        D3D11_UNORDERED_ACCESS_VIEW_DESC u{}; u.Format = DXGI_FORMAT_R32_TYPELESS; u.ViewDimension = D3D11_UAV_DIMENSION_BUFFER; u.Buffer.NumElements = 16; u.Buffer.Flags = D3D11_BUFFER_UAV_FLAG_RAW;
        if (FAILED(g_dev.dev->CreateUnorderedAccessView(s_toneBuf, &u, &s_toneUAV))) s_toneUAV = nullptr;
    }
    D3D11_BUFFER_DESC cd{}; cd.ByteWidth = 16; cd.Usage = D3D11_USAGE_DEFAULT; cd.BindFlags = D3D11_BIND_CONSTANT_BUFFER; g_dev.dev->CreateBuffer(&cd, nullptr, &s_toneCB);
    int got = 0;
    for (int n = 1; n <= kTones; n++) {
        wchar_t name[48]; swprintf(name, 48, L"arm_%d_bsm.ftex", n);
        std::vector<uint8_t> d; FtexInfo f;
        if (!ReadAll(s_dir + name, d) || !ReadFtex(d, f, 0, 0)) { Log("brazos de TorsoBody: tono de la cara: falta o no se lee %ls", name); continue; }
        int mip = 0; while ((f.w >> mip) > 64 && mip + 1 < f.mips) mip++;
        if ((f.w >> mip) != 64 || (f.h >> mip) != 64 || !ReadFtex(d, f, mip, mip + 1)) { Log("brazos de TorsoBody: tono de la cara: %ls no tiene un mip de 64 px", name); continue; }
        FtexInfo g; g.fmt = f.fmt; g.w = 64; g.h = 64; g.mips = 1; g.data.push_back(std::move(f.data[mip]));
        char what[48]; snprintf(what, sizeof what, "%ls (64 px)", name);
        if ((s_armRef[n - 1] = MakeTexture(g, s_srgb, what)) != nullptr) got++;
    }
    const bool ok = s_toneCS && s_toneUAV && s_toneCB && got == kTones;
    Log("brazos de TorsoBody: tono de la cara %s (shader %s, %d de %d referencias)", ok ? "listo" : "APAGADO", s_toneCS ? "si" : "no se pudo compilar shaders\\pes_tono_brazo_cs.hlsl", got, kTones);
    if (!ok && s_toneCS) { s_toneCS->Release(); s_toneCS = nullptr; }
    return ok;
}
// textura de brazo de una cara real (t0 del dibujo): su tono si ya se midio; si no, se anota para medirla en el proximo Present
static int FaceToneOf(ID3D11DeviceContext* c, ID3D11Resource* r, const D3D11_TEXTURE2D_DESC& td) {
    int ft = FaceToneGet(r);
    if (ft != -2) return ft;
    UINT mip = 0; while ((td.Width >> mip) > 64 && mip + 1 < td.MipLevels) mip++;
    ID3D11ShaderResourceView* v = nullptr;
    if ((td.Width >> mip) != 64 || td.Width != td.Height || s_fpend.size() >= 64) { if (td.Width != td.Height || (td.Width >> mip) != 64) FaceToneSet(r, 0); return 0; }
    c->PSGetShaderResources(0, 1, &v);
    if (!v) return 0;
    FaceToneSet(r, -1);
    r->AddRef();
    s_fpend.push_back({ r, v, nullptr, mip, 0 });
    return -1;
}
// Present (contexto inmediato, con s_mx): medir hasta 4 texturas por cuadro y leer las que la GPU ya termino
static void FaceTonePresent() {
    if (s_fpend.empty()) return;
    ID3D11DeviceContext* c = g_dev.imm;
    int sent = 0;
    for (size_t i = 0; i < s_fpend.size();) {
        FPend& p = s_fpend[i];
        bool done = false; int tone = 0;
        if (!p.st) {
            if (!ToneInit()) { if (s_toneTried) done = true; else { i++; continue; } }
            else if (sent < 4) {
                D3D11_BUFFER_DESC sd{}; sd.ByteWidth = 64; sd.Usage = D3D11_USAGE_STAGING; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
                if (FAILED(g_dev.dev->CreateBuffer(&sd, nullptr, &p.st)) || !p.st) { p.st = nullptr; done = true; }
                else {
                    ID3D11ComputeShader* pcs = nullptr; c->CSGetShader(&pcs, nullptr, nullptr);
                    ID3D11ShaderResourceView* psrv[7] = {}; c->CSGetShaderResources(0, 7, psrv);
                    ID3D11UnorderedAccessView* puav = nullptr; c->CSGetUnorderedAccessViews(0, 1, &puav);
                    ID3D11Buffer* pcb = nullptr; c->CSGetConstantBuffers(0, 1, &pcb);
                    const UINT cbv[4] = { p.mip, (UINT)(std::clamp(g_cfg.live[327][1] > 0.0f ? g_cfg.live[327][1] : 0.12f, 0.01f, 1.0f) * 1000.0f), 0, 0 };
                    c->UpdateSubresource(s_toneCB, 0, nullptr, cbv, 0, 0);
                    ID3D11ShaderResourceView* srv[7] = { p.srv, s_armRef[0], s_armRef[1], s_armRef[2], s_armRef[3], s_armRef[4], s_armRef[5] };
                    c->CSSetShader(s_toneCS, nullptr, 0); c->CSSetShaderResources(0, 7, srv);
                    c->CSSetUnorderedAccessViews(0, 1, &s_toneUAV, nullptr); c->CSSetConstantBuffers(0, 1, &s_toneCB);
                    c->Dispatch(1, 1, 1);
                    ID3D11ShaderResourceView* nul[7] = {}; c->CSSetShaderResources(0, 7, nul);
                    c->CSSetShader(pcs, nullptr, 0); c->CSSetShaderResources(0, 7, psrv); c->CSSetUnorderedAccessViews(0, 1, &puav, nullptr); c->CSSetConstantBuffers(0, 1, &pcb);
                    if (pcs) pcs->Release(); for (auto* v : psrv) if (v) v->Release(); if (puav) puav->Release(); if (pcb) pcb->Release();
                    c->CopyResource(p.st, s_toneBuf);
                    sent++;
                }
            }
        } else {
            D3D11_MAPPED_SUBRESOURCE m{};
            if (SUCCEEDED(c->Map(p.st, 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m))) {
                uint32_t u[10]; memcpy(u, m.pData, sizeof u); c->Unmap(p.st, 0);
                const unsigned cnt = u[0];
                double dist[kTones]; int best = 0;
                for (int k = 0; k < kTones; k++) { dist[k] = cnt ? u[1 + k] / 1000.0 / cnt : 9.0; if (!best || dist[k] < dist[best - 1]) best = k + 1; }
                tone = cnt >= 48 ? best : 0;
                static int nlog = 0;
                if (nlog++ < 80) Log("brazos de TorsoBody: textura de brazo de la cara %p: %u de 4096 texeles de piel, color %u %u %u, distancia a arm_1..6 %.3f %.3f %.3f %.3f %.3f %.3f -> %s",
                    (void*)p.res, cnt, cnt ? u[7] / cnt : 0, cnt ? u[8] / cnt : 0, cnt ? u[9] / cnt : 0, dist[0], dist[1], dist[2], dist[3], dist[4], dist[5],
                    tone ? ("tono " + std::to_string(tone)).c_str() : "sin tono (pocos texeles de piel)");
                done = true;
            } else if (++p.tries > 120) done = true;
        }
        if (done) {
            FaceToneSet(p.res, tone);
            if (p.st) p.st->Release(); p.srv->Release(); p.res->Release();
            s_fpend.erase(s_fpend.begin() + i);
        } else i++;
    }
}
static bool In(const UINT* v, size_t n, UINT x) { for (size_t i = 0; i < n; i++) if (v[i] == x) return true; return false; }
static ID3D11Resource* Tex0(ID3D11DeviceContext* c, D3D11_TEXTURE2D_DESC* desc) {   // con AddRef
    ID3D11ShaderResourceView* v = nullptr; c->PSGetShaderResources(0, 1, &v);
    if (!v) return nullptr;
    ID3D11Resource* r = nullptr; v->GetResource(&r); v->Release();
    if (!r) return nullptr;
    D3D11_RESOURCE_DIMENSION dim; r->GetType(&dim);
    if (dim != D3D11_RESOURCE_DIMENSION_TEXTURE2D) { r->Release(); return nullptr; }
    ((ID3D11Texture2D*)r)->GetDesc(desc);
    return r;
}
static bool KeyOf(ID3D11DeviceContext* c, ID3D11Buffer** b, UINT* f) {
    ID3D11DeviceContext1* c1 = nullptr;
    if (FAILED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1)) || !c1) return false;
    UINT n = 0; *b = nullptr; *f = 0;
    c1->VSGetConstantBuffers1(6, 1, b, f, &n); c1->Release();
    if (*b) { (*b)->Release(); return true; }   // solo se usa como clave (sin tener la referencia)
    return false;
}
}   // namespace

// (03/11, Agustin: "con barba aveces se muestran las texturas de los brazos") registro: es una de las texturas de TorsoBody que
// enlaza la DLL (arm / thigh / torso de cada tono o su referencia de 64 px)? 0 = no; 1 = arm, 2 = thigh, 3 = torso, 4 = referencia
int ArmsModTextureKind(ID3D11ShaderResourceView* v) {
    if (!v) return 0;
    for (int k = 0; k < 3; k++) for (int n = 0; n <= kTones; n++) if (s_tex[k][n] == v) return 1 + k;
    for (int n = 0; n < kTones; n++) if (s_armRef[n] == v) return 4;
    return 0;
}
// dibujo del VS de la piel: si es un brazo / mano / muslo con una textura que no es la de TorsoBody, la textura de TorsoBody
// del tono del jugador para enlazar en t0 (el que llama la devuelve despues del dibujo); nullptr = no cambiar nada
ID3D11ShaderResourceView* ArmsTextureFor(ID3D11DeviceContext* c, uint64_t vsHash, UINT indexCount) {
    // (01/11) con la tarjeta de brazos apagada (x321 0) pero el cuello de las caras reales prendido (x322) igual se reconoce el
    // tono del torso dibujado (solo para t29 de la cara, ArmsTorsoTextureForFace): no se cambia ninguna textura del cuerpo
    const bool arms = g_cfg.live[321][0] > 0.5f, collar = g_cfg.live[322][0] > 0.5f;
    // (16/11, Agustin: no reemplazar las texturas arm / thigh de la cara, igualar "el color del torso") x327 = 2, SOLO EL TORSO: con la
    // tarjeta de brazos apagada el brazo de la cara real se mide igual (no se le cambia nada) y el torso del mismo personaje pasa a
    // torso_M del tono mas cercano a ese brazo
    const bool soloTorso = !arms && g_cfg.live[327][0] > 1.5f;
    if (vsHash != kSkinVS || (!arms && !collar && !soloTorso) || !g_dev.dev) return nullptr;
    const bool torso = In(kTorsoIdx, 3, indexCount);
    if (!arms && !torso && !soloTorso) return nullptr;
    const bool arm = In(kArmIdx, 4, indexCount) || (indexCount && (indexCount == (UINT)(g_cfg.live[302][0] + 0.5f) || indexCount == (UINT)(g_cfg.live[302][1] + 0.5f)));
    const bool thigh = !arm && g_cfg.live[321][1] > 0.5f && In(kThighIdx, 12, indexCount);
    if (!torso && !arm && !thigh) return nullptr;
    std::lock_guard<std::mutex> lk(s_mx);
    Init();
    if (!s_ok) return nullptr;
    D3D11_TEXTURE2D_DESC td{}; ID3D11Resource* r = Tex0(c, &td);
    if (!r) return nullptr;
    const bool verbose = g_cfg.live[321][3] > 0.5f && s_logs.load(std::memory_order_relaxed) < 60;
    if (torso) {
        // el torso de TorsoBody (4096): que tono es (huella pendiente hasta que Present la lea)
        int tone = 0;
        if (td.Width >= 4096) {
            auto it = s_texTone.find(r);
            if (it == s_texTone.end()) { s_texTone[r] = -1; r->AddRef(); s_pend.push_back({ r, nullptr, 0 }); }
            else tone = it->second;
            if (!s_srgbKnown) { s_srgb = IsSrgb(td.Format); s_srgbKnown = true; }
        }
        r->Release();
        if (tone <= 0) return nullptr;
        if (!arms && !soloTorso) { t_lastTone = tone; return nullptr; }   // solo el tono para el cuello (el torso queda con su textura)
        ID3D11Buffer* b = nullptr; UINT f = 0;
        const bool key = KeyOf(c, &b, &f);
        int use = tone;
        if (g_cfg.live[327][0] > 0.5f) {   // (27/10 b) tono de la cara del mismo personaje (sus brazos del cuadro anterior)
            int m = 0;
            if (key) for (const KeyN& k : s_faceKeysPrev) if (k.b == b && k.f == f) { m = k.n; break; }
            if (key && !m) for (const KeyN& k : s_faceKeys) if (k.b == b && k.f == f) { m = k.n; break; }
            if (m > 0) use = m; else s_torsoMiss++;
        }
        t_lastTone = use;
        if (key) {
            bool had = false; for (KeyN& k : s_keys) if (k.b == b && k.f == f) { k.n = use; had = true; break; }
            if (!had && s_keys.size() < 256) s_keys.push_back({ b, f, use });
        }
        if (use == tone) return nullptr;
        ID3D11ShaderResourceView* tv = Tone(use, K_TORSO);
        if (tv) { s_torsoSwaps++; if (verbose) { s_logs++; Log("brazos de TorsoBody: torso_%d_bsm -> torso_%d_bsm (tono de la cara)", tone, use); } }
        return tv;
    }
    // brazo, mano o muslo: solo si la textura no es la de TorsoBody (la de una cara real: el atlas de Konami a 2048 / 1024)
    if (td.Width >= 4096 || td.Width < 1024 || td.Width != td.Height) { r->Release(); return nullptr; }
    if (soloTorso) {   // (16/11) solo medir el brazo de la cara y anotarlo para su torso: la textura queda como esta
        if (arm) {
            const int ft = FaceToneOf(c, r, td);
            ID3D11Buffer* b = nullptr; UINT f = 0;
            const bool key = KeyOf(c, &b, &f);
            // tono con el que se dibuja el torso de este personaje (para la franja alta del brazo, pes_armband en el PS aa7d)
            int tt = 0;
            if (key) for (const KeyN& k : s_keys) if (k.b == b && k.f == f) { tt = k.n; break; }
            if (key && !tt) for (const KeyN& k : s_keysPrev) if (k.b == b && k.f == f) { tt = k.n; break; }
            if (!tt) tt = ft > 0 ? ft : t_lastTone;
            t_armTorsoTone = tt;
            if (ft > 0 && key) { bool had = false; for (KeyN& k : s_faceKeys) if (k.b == b && k.f == f) { k.n = ft; had = true; break; } if (!had && s_faceKeys.size() < 256) s_faceKeys.push_back({ b, f, ft }); }
        }
        r->Release(); return nullptr;
    }
    int tone = (int)(g_cfg.live[321][2] + 0.5f);
    if (tone < 1 || tone > kTones) {
        tone = 0;
        ID3D11Buffer* b = nullptr; UINT f = 0;
        const bool key = KeyOf(c, &b, &f);
        // (27/10 b) fila 327: el brazo (no el muslo: thigh_bsm tiene otro mapa) se mide y manda el tono de todo el cuerpo
        if (!thigh && g_cfg.live[327][0] > 0.5f) {
            const int ft = FaceToneOf(c, r, td);
            if (ft > 0) {
                tone = ft;
                if (key) { bool had = false; for (KeyN& k : s_faceKeys) if (k.b == b && k.f == f) { k.n = ft; had = true; break; } if (!had && s_faceKeys.size() < 256) s_faceKeys.push_back({ b, f, ft }); }
            }
        }
        if (!tone && key) for (const KeyN& k : s_keys) if (k.b == b && k.f == f) { tone = k.n; break; }
        if (!tone) tone = t_lastTone;
    }
    r->Release();
    if (!tone) { s_unknown++; if (verbose) { s_logs++; Log("brazos de TorsoBody: %s de %ux%u sin torso conocido todavia (%u indices)", thigh ? "muslo" : "brazo / mano", td.Width, td.Height, indexCount); } return nullptr; }
    if (!s_srgbKnown) { s_srgb = IsSrgb(td.Format); s_srgbKnown = true; }
    ID3D11ShaderResourceView* v = Tone(tone, thigh ? K_THIGH : K_ARM);
    if (v) { s_swaps++; if (verbose) { s_logs++; Log("brazos de TorsoBody: %s de %ux%u (%u indices) -> %s_%d_bsm de TorsoBody", thigh ? "muslo" : "brazo / mano", td.Width, td.Height, indexCount, thigh ? "thigh" : "arm", tone); } }
    return v;
}

// (16/11) despues de ArmsTextureFor: si el dibujo fue un brazo de cara real en modo "solo el torso" (x327 = 2), torso_N del tono
// de su torso para t46 del PS de la piel (franja alta del brazo llevada al tono del torso, sin cambiar la textura); nullptr = nada
ID3D11ShaderResourceView* ArmsTorsoForArm() {
    const int tone = t_armTorsoTone; t_armTorsoTone = 0;
    if (tone < 1 || tone > kTones) return nullptr;
    std::lock_guard<std::mutex> lk(s_mx);
    if (!s_ok) return nullptr;
    return Tone(tone, K_TORSO);
}

// dibujo de la cara (PS 5ce3 / ce188): torso_N_bsm de TorsoBody del tono del jugador para t29 (pes_collar.hlsli: el cuello de la
// cara real toma el color del torso en la union). El tono: el forzado (z321) o el del ultimo torso dibujado en este contexto.
ID3D11ShaderResourceView* ArmsTorsoTextureForFace() {
    if (g_cfg.live[322][0] < 0.5f || !g_dev.dev) return nullptr;   // (01/11) ya no hace falta x321 (Agustin lo tiene apagado)
    int tone = g_cfg.live[321][0] > 0.5f ? (int)(g_cfg.live[321][2] + 0.5f) : 0;
    if (tone < 1 || tone > kTones) tone = t_lastTone;
    if (!tone) return nullptr;
    std::lock_guard<std::mutex> lk(s_mx);
    Init();
    if (!s_ok) return nullptr;
    return Tone(tone, K_TORSO);
}

// Present (contexto inmediato): leer las huellas pendientes de los torsos del juego y olvidar las claves del cuadro
void ArmsPresent() {
    std::lock_guard<std::mutex> lk(s_mx);
    s_keysPrev.swap(s_keys); s_keys.clear();
    s_faceKeysPrev.swap(s_faceKeys); s_faceKeys.clear();
    if (!g_dev.imm || !g_dev.dev) return;
    static double s_statT = 0;
    if (g_cfg.live[327][0] > 0.5f && Now() - s_statT > 20.0) {
        s_statT = Now();
        const unsigned a = s_torsoSwaps.exchange(0), b = s_torsoMiss.exchange(0);
        if (a || b) Log("brazos de TorsoBody: tono de la cara en 20 s: %u torsos cambiados de tono, %u dibujos de torso sin el tono de su cara (clave b6 sin brazo medido)", a, b);
    }
    FaceTonePresent();
    if (s_pend.empty()) return;
    for (size_t i = 0; i < s_pend.size();) {
        Pend& p = s_pend[i];
        bool done = false;
        if (!p.st) {
            D3D11_TEXTURE2D_DESC d; ((ID3D11Texture2D*)p.res)->GetDesc(&d);
            int mip = 0; UINT w = d.Width; while (w > s_cmpW && mip + 1 < (int)d.MipLevels) { mip++; w >>= 1; }
            if (w != s_cmpW) { s_texTone[p.res] = 0; done = true; }
            else {
                D3D11_TEXTURE2D_DESC sd = d; sd.Width = sd.Height = w; sd.MipLevels = 1; sd.ArraySize = 1; sd.Usage = D3D11_USAGE_STAGING;
                sd.BindFlags = 0; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ; sd.MiscFlags = 0; sd.SampleDesc.Count = 1; sd.SampleDesc.Quality = 0;
                if (FAILED(g_dev.dev->CreateTexture2D(&sd, nullptr, &p.st)) || !p.st) { s_texTone[p.res] = 0; done = true; }
                else g_dev.imm->CopySubresourceRegion(p.st, 0, 0, 0, 0, p.res, D3D11CalcSubresource(mip, 0, d.MipLevels), nullptr);
            }
        } else {
            D3D11_MAPPED_SUBRESOURCE m{};
            HRESULT hr = g_dev.imm->Map(p.st, 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m);
            if (SUCCEEDED(hr)) {
                int tone = 0;
                const UINT rows = (s_cmpW + 3) / 4;
                for (int n = 1; n <= kTones && !tone; n++) {
                    const std::vector<uint8_t>& fp = s_torsoFp[n];
                    if (fp.empty()) continue;
                    const size_t rowBytes = fp.size() / rows;
                    if (rowBytes * rows != fp.size() || rowBytes > m.RowPitch) continue;
                    bool eq = true;
                    for (UINT y = 0; y < rows && eq; y++) eq = memcmp((const uint8_t*)m.pData + (size_t)y * m.RowPitch, fp.data() + (size_t)y * rowBytes, rowBytes) == 0;
                    if (eq) tone = n;
                }
                g_dev.imm->Unmap(p.st, 0);
                s_texTone[p.res] = tone;
                Log("brazos de TorsoBody: textura del torso %p (%u px) -> %s", (void*)p.res, s_cmpW, tone ? ("tono " + std::to_string(tone)).c_str() : "no es un torso de TorsoBody");
                done = true;
            } else if (++p.tries > 120) { s_texTone[p.res] = 0; done = true; }
        }
        if (done) { if (p.st) p.st->Release(); s_pend.erase(s_pend.begin() + i); }   // la referencia a p.res queda en s_texTone (asi el puntero no se reusa)
        else i++;
    }
}

void ArmsStats(unsigned* swaps, unsigned* unknown) { if (swaps) *swaps = s_swaps.load(); if (unknown) *unknown = s_unknown.load(); }

}   // namespace fx
