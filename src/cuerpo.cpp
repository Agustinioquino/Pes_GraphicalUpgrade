// PES21 FX (25/10) - la ropa choca con el cuerpo real (TorsoBody: torso, brazos, cuello).
// El simulador del mod de ropa (cloth_sim.hlsl, con las mejoras de PES21 FX) no conoce el cuerpo que hay debajo de la camiseta:
// adivina uno a partir de la propia camiseta en reposo. Con TorsoBody el cuerpo es una malla real (y la musculatura la deforma),
// asi que la tela flotaba en unos lados y el cuerpo la atravesaba en otros. Aca la piel del cuerpo (VS 1c02a92a) de cada
// personaje se deforma con los huesos de su dibujo (los mismos que usa el juego, con la musculatura incluida) y queda en el
// espacio del modelo en una tabla hash por personaje. El simulador de la ropa la lee (t122..t124) y empuja la tela afuera.
//
//   - Mallas: la primera vez que se ve una malla de piel se copian sus indices y vertices (posicion, normal, huesos, pesos) a
//     la CPU, se decodifican segun el input layout y, si es del torso / brazos / cuello (por altura y lugar: manos y piernas
//     quedan afuera), se suben a una copia propia (t0 de los CS).
//   - (25/10 e) En cada dibujo solo se COPIAN sus constantes (m_view de b2, el bloque por objeto b5 y los huesos b6) a un lugar
//     propio: nada de compute entre los dibujos del juego. Los registros de cada contexto diferido pasan a su lista de comandos
//     (FinishCommandList) y cuentan cuando la lista se ejecuta (ExecuteCommandList): en Present se procesa todo lo ejecutado en
//     el cuadro de una vez: pes_body_assign_cs.hlsl agrupa los dibujos por personaje (origen del modelo en el mundo a menos de
//     2 cm: el bloque b5 se reusa entre jugadores en el mismo cuadro, no sirve para separarlos), saca las pasadas repetidas de
//     la misma malla y da una tabla a cada personaje; pes_body_cs.hlsl deforma todos los vertices y llena las tablas.
//   - Cabecera de cada tabla: [0] cuadro (el que vera el simulador: fila 257), [1] partes, [2] vertices, [3] 1 = valida, [4..6]
//     origen del personaje en el mundo (el simulador lo compara con el de cada prenda), [7] primer registro.
//   - Parametros (fila 256): x prendido, y separacion de la tela con la piel (mm), z cuantos cm mas adentro puede ir la tela que
//     el cuerpo que adivina el mod, w empuje maximo por sub-paso (mm). Fila 257.x = numero de cuadro (lo escribe la DLL).
//   - El simulador corre antes que los dibujos del cuadro, asi que usa la piel del cuadro anterior: la lleva al momento de cada
//     sub-paso con los huesos de la propia prenda y le suma lo que la piel se movio por su cuenta (un brazo que se acerca).
#include "core.h"
#include <d3d11_1.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstring>
#include <map>
#include <mutex>
#include <string>
#include <unordered_map>
#include <vector>

extern std::atomic<float> g_camPV[16];   // config.cpp CamaraFrame (espacio global)
namespace fx {

static const UINT kCells = 8192, kTabStride = 16 + kCells, kTables = 128;
static const UINT kRing = 1u << 20;      // vertices deformados por cuadro (maximo)
static const UINT kStatic = 1u << 21;    // vertices de las mallas registradas ((27/10 d) 256 K se llenaba con 20 jugadores: torsos sin registrar = la ropa no choca)
                                         // (02/12 sg9jj5) 1 M tambien se llenaba con la banca real: ~49 personajes x ~21.7 K vertices (torso izq / der, abdomen,
                                         // brazos) = log 30/11 10:49 "copia propia llena" -> torsos sin registrar todo el partido = la camiseta los atraviesa. 2 M
                                         // (64 MB) y ademas, si igual se llena, se sueltan las mallas que no se dibujan hace 4 s y la malla vuelve a probar
static const UINT kMeshMax = 12288;      // vertices por malla
static const UINT kShirtMax = 24576;     // (27/10 d) camisetas (medicion, fila 327.w)
static const UINT kMeas = 64;            // medicion: 8 zonas x 8
static const UINT kNeed = 32 * 64 * 32;  // (31/10) mapa "torso bajo la camiseta" en el reposo (pes_body_measure_cs.hlsl / pes_skintone.hlsli)
static const UINT kSlots = 1024;         // lugares para las constantes de los dibujos (anillo: varios cuadros)
static const UINT kRecF4 = 208;          // float4 por lugar: [0..3] m_view (b2 filas 8..11), [4..12] b5 (filas 0..8), [16..207] b6
static const UINT kMaxRec = 512;         // dibujos por cuadro (tienen que coincidir con pes_body_assign_cs.hlsl)
static const UINT kMaxGroups = kRing / 64 + kMaxRec;
static const UINT kDiag = 64;
static const uint64_t kSkinVS = 0x1c02a92ab4ae3362ULL;

struct Elem { int slot = -1; UINT off = 0; DXGI_FORMAT fmt = DXGI_FORMAT_UNKNOWN; };
struct BodyMesh {
    ID3D11Buffer* ib = nullptr; DXGI_FORMAT ibFmt = DXGI_FORMAT_UNKNOWN; UINT ibOff = 0, start = 0, count = 0; INT base = 0;
    ID3D11Buffer* vb[4] = {}; UINT stride[4] = {}, off[4] = {};
    Elem pos, nrm, idx, wgt;
    int state = 0;                        // 0 nueva, 1 copiando indices, 2 copiando vertices, 3 lista, 4 descartada
    ID3D11Buffer* stIB = nullptr; ID3D11Buffer* stVB[4] = {};
    int tries = 0, id = 0, lastFrame = 0, kind = 0;   // kind: 0 piel, 1 camiseta (solo para medir, no entra en la tabla)
    int retryFrame = 0;                   // (02/12) copia llena: vuelve a probar desde este cuadro (no se descarta para siempre)
    UINT vmin = 0, vmax = 0, nv = 0, sBase = 0;
    float bmin[3] = { 0, 0, 0 }, bmax[3] = { 0, 0, 0 };
    std::string why;
};
struct Rec { UINT slot, sBase, nv, mesh, kind; };   // un dibujo de la piel (o de la camiseta): lugar de sus constantes y su malla

static std::mutex s_mx;
static std::unordered_map<uint64_t, BodyMesh*> s_meshes;
static std::vector<BodyMesh*> s_pending;
static std::unordered_map<ID3D11DeviceContext*, std::vector<Rec>> s_pendCtx;   // contexto diferido -> hasta FinishCommandList
static std::unordered_map<ID3D11CommandList*, std::vector<Rec>> s_pendList;    // lista de comandos -> hasta ExecuteCommandList
static std::vector<Rec> s_execRecs;                                             // ejecutados: van al lote del proximo Present
static UINT s_slotNext = 0;
static int s_nextId = 1;
static std::vector<std::pair<UINT, UINT>> s_free;              // huecos de la copia propia (inicio, cantidad)
static bool s_staticFull = false;   // (02/12) la copia propia se lleno: en el proximo Present se sueltan las mallas que no se dibujan hace 4 s
static int s_curFrame = 0;          // (02/12) cuadro del Present en curso (para StepMesh)
static int s_fullRetries = 0;       // (02/12) cuantas veces una malla espero lugar (para el registro)
static std::atomic<int> s_simSeen{-100000};
static std::atomic<int> s_skipWin{0};
static int s_logRecs = 0, s_logFrames = 0, s_logVerts = 0, s_logBatches = 0, s_dropRec = 0, s_dropRing = 0, s_dropList = 0;

// recursos (dispositivo del juego)
static ID3D11Device* s_dev = nullptr;
static ID3D11ComputeShader *s_csSkin = nullptr, *s_csAssign = nullptr, *s_csMeas = nullptr;
static ID3D11Buffer *s_static = nullptr, *s_ringV = nullptr, *s_ringN = nullptr, *s_tab = nullptr, *s_cb = nullptr;
static ID3D11Buffer *s_recData = nullptr, *s_desc = nullptr, *s_grp = nullptr, *s_recTab = nullptr, *s_diag = nullptr, *s_diagStage = nullptr;
static ID3D11ShaderResourceView *s_staticSRV = nullptr, *s_ringVSRV = nullptr, *s_ringNSRV = nullptr, *s_tabSRV = nullptr;
static ID3D11ShaderResourceView *s_recSRV = nullptr, *s_descSRV = nullptr, *s_grpSRV = nullptr;
static ID3D11UnorderedAccessView *s_ringVUAV = nullptr, *s_ringNUAV = nullptr, *s_tabUAV = nullptr, *s_recTabUAV = nullptr, *s_diagUAV = nullptr;
static int s_diagState = 0, s_diagFrame = 0;
// (27/10 d) medicion camiseta contra torso (pes_body_measure_cs.hlsl, fila 327.w): cada 20 s, lectura 2 cuadros despues
static ID3D11Buffer *s_meas = nullptr, *s_measStage = nullptr;
static ID3D11UnorderedAccessView* s_measUAV = nullptr;
static int s_measState = 0, s_measFrame = 0;
static std::atomic<bool> s_measWant{false};   // las camisetas entran al lote solo en el cuadro que se mide
// (31/10) mapa de cuanto asoma la piel por la camiseta, en el reposo del cuerpo: el CS de la medicion lo llena (u2), se lee con la
// medicion y se junta con lo anterior (lo viejo se apaga x0.7 por medicion); el VS de la piel lo lee en t124 (y320 = 2). Se guarda
// en PES21FX\torso_camiseta.bin para el menu (ahi no hay camisetas medibles). Ultimo elemento = celdas con algo (0 = sin mapa).
static ID3D11Buffer *s_need = nullptr, *s_needStage = nullptr, *s_map = nullptr;
static ID3D11UnorderedAccessView* s_needUAV = nullptr;
static ID3D11ShaderResourceView* s_mapSRV = nullptr;
static std::vector<float> s_mapCpu;
// (31/10 b) camiseta por jugador: en cada dibujo de la camiseta se copian m_view (b2 filas 8..11) y m_viewWorld (b5 filas 0..2) a un
// staging (anillo de 3, como el desgaste de la cancha); 2 cuadros despues la DLL saca el origen de cada personaje con camiseta y
// lo deja detras del mapa (t124): pes_skintone.hlsli PesCharHasShirt
// (28/11) Agustin, video de la previa: el arquero de espaldas con la piel de la espalda saliendo por agujeros grandes de la camiseta
// y otro jugador con una mancha de piel en el pecho. Con la banca de suplentes reales hay mas de 40 personajes con camiseta: el tope
// de 128 dibujos por cuadro (~4 por camiseta: cuello, cuerpo, mangas, ruedo) y el de 32 personajes dejaban afuera a algunos segun
// el orden de dibujo; ese personaje figuraba "sin camiseta" (sin x320, cuello hundido 5 mm en vez de z352, x349) y el torso
// atravesaba la tela. Ahora entran 512 dibujos y, si hay mas de 32 personajes (lo que lee el shader), quedan los 32 mas cerca de
// la camara (de lejos no se ve)
static const UINT kShMax = 64, kShTail = 4 + 4 * kShMax, kShSlot = 128, kShDraws = 512, kShStages = 8, kShCand = 128;   // (24/12 vcc50i) 8 copias en vez de 3: con el juego limitado por la placa se perdian 8 de cada 10 lecturas
static ID3D11Buffer* s_shStage[kShStages] = {};
static std::atomic<int> s_shW{0}, s_shCount{0};
static int s_shN[kShStages] = { -1, -1, -1, -1, -1, -1, -1, -1 };
static uint8_t s_shKind[kShStages][kShDraws];
static uint32_t s_shIdx[kShStages][kShDraws];   // (16/11) indices de cada dibujo de kit (para separar camiseta de short / medias en el registro)
static float s_shList[kShTail]; static int s_shAge = 1000, s_shMiss = 0; static double s_shLog = 0;
static bool s_mapDirty = false;
static std::wstring MapPath() { return g_cfg.baseDir + L"torso_camiseta.bin"; }
static bool Measuring() { return g_cfg.live[327][3] > 0.5f; }
static std::atomic<bool> s_ready{false};
static bool s_failed = false;

void BodySimSeen() { s_simSeen.store(PresentNo(), std::memory_order_relaxed); }

// (25/10 e) diagnostico: las instancias que ve el simulador de la ropa (t18, Inst de cloth_sim.hlsl: 160 bytes, matriz de mundo
// en + 48). Cada 20 s se copian las de hasta 8 despachos del cuadro para comparar su origen con el de los personajes del lote.
std::atomic<bool> g_bodyDiagArmed{false};
static const UINT kInstBytes = 160, kInstMax = 16;
static ID3D11Buffer* s_instStage[8] = {};
static UINT s_instGroups[8] = {}, s_instStride[8] = {};
static int s_instN = 0, s_instFrame = 0, s_instState = 0;
void BodyNoteClothDispatch(ID3D11DeviceContext* c, UINT groups) {
    if (s_instN >= 8 || !s_dev || c->GetType() != D3D11_DEVICE_CONTEXT_IMMEDIATE) return;
    ID3D11ShaderResourceView* v = nullptr; c->CSGetShaderResources(18, 1, &v);
    if (!v) return;
    ID3D11Resource* r = nullptr; v->GetResource(&r); v->Release();
    if (!r) return;
    D3D11_RESOURCE_DIMENSION dim = D3D11_RESOURCE_DIMENSION_UNKNOWN; r->GetType(&dim);
    if (dim == D3D11_RESOURCE_DIMENSION_BUFFER) {
        ID3D11Buffer* b = (ID3D11Buffer*)r; D3D11_BUFFER_DESC d; b->GetDesc(&d);
        const int k = s_instN;
        // la copia de lectura con el mismo tipo de buffer (estructurado, mismo paso): copiar entre buffers distintos puede no valer
        const bool structured = (d.MiscFlags & D3D11_RESOURCE_MISC_BUFFER_STRUCTURED) != 0;
        if (structured && d.StructureByteStride != kInstBytes) { r->Release(); return; }
        if (!s_instStage[k]) {
            D3D11_BUFFER_DESC sd{}; sd.ByteWidth = kInstBytes * kInstMax; sd.Usage = D3D11_USAGE_STAGING; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
            if (structured) { sd.MiscFlags = D3D11_RESOURCE_MISC_BUFFER_STRUCTURED; sd.StructureByteStride = kInstBytes; }
            if (FAILED(s_dev->CreateBuffer(&sd, nullptr, &s_instStage[k]))) s_instStage[k] = nullptr;
        }
        const UINT bytes = (std::min)(d.ByteWidth, kInstBytes * kInstMax) / kInstBytes * kInstBytes;
        if (s_instStage[k] && bytes) {
            D3D11_BOX bx = { 0, 0, 0, bytes, 1, 1 };
            c->CopySubresourceRegion(s_instStage[k], 0, 0, 0, 0, b, 0, &bx);
            s_instGroups[k] = (std::min)(groups, bytes / kInstBytes); s_instStride[k] = d.StructureByteStride;
            s_instN++;
        }
    }
    r->Release();
}
static void ReadInstances(ID3D11DeviceContext* imm) {
    char l[1600]; int k = snprintf(l, sizeof l, "ropa (lo que ve el simulador): %d despachos", s_instN);
    for (int i = 0; i < s_instN && k < (int)sizeof l - 200; i++) {
        D3D11_MAPPED_SUBRESOURCE mp;
        if (!s_instStage[i] || FAILED(imm->Map(s_instStage[i], 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &mp))) { k += snprintf(l + k, sizeof l - k, " | #%d sin leer", i); continue; }
        k += snprintf(l + k, sizeof l - k, " | #%d (%u prendas, paso %u):", i, s_instGroups[i], s_instStride[i]);
        for (UINT j = 0; j < s_instGroups[i] && j < 4 && k < (int)sizeof l - 120; j++) {
            const uint8_t* p = (const uint8_t*)mp.pData + j * kInstBytes;
            uint32_t flags; float w[12]; memcpy(&flags, p + 8, 4); memcpy(w, p + 48, 48);
            k += snprintf(l + k, sizeof l - k, " [banderas 0x%x origen (%.2f, %.2f, %.2f) escala %.3f]", flags, w[3], w[7], w[11], sqrtf(w[0] * w[0] + w[4] * w[4] + w[8] * w[8]));
        }
        imm->Unmap(s_instStage[i], 0);
    }
    Log("%s", l);
}

static ID3D11ComputeShader* CompileOne(const wchar_t* file) {
    ID3D11ComputeShader* cs = nullptr;
    if (ID3DBlob* b = CompileNamedShader(file, "cs_5_0")) { s_dev->CreateComputeShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &cs); b->Release(); }
    if (!cs) Log("cuerpo: no se pudo compilar %ls (la ropa no choca con el cuerpo real)", file);
    return cs;
}
static void CompileCS() {
    if (!s_dev) return;
    // los anteriores se dejan vivos (el lote del Present podria estar usandolos en otro hilo: no, pero no cuesta nada)
    if (ID3D11ComputeShader* a = CompileOne(L"pes_body_assign_cs.hlsl")) s_csAssign = a;
    if (ID3D11ComputeShader* b = CompileOne(L"pes_body_cs.hlsl")) s_csSkin = b;
    if (ID3D11ComputeShader* m = CompileOne(L"pes_body_measure_cs.hlsl")) s_csMeas = m;
}
void BodyReloadShaders() { std::lock_guard<std::mutex> lk(s_mx); if (s_dev) CompileCS(); }

static bool MakeBuf(UINT bytes, UINT stride, UINT bind, UINT misc, ID3D11Buffer** out, D3D11_USAGE usage = D3D11_USAGE_DEFAULT) {
    D3D11_BUFFER_DESC d{}; d.ByteWidth = bytes; d.Usage = usage; d.BindFlags = bind; d.MiscFlags = misc; d.StructureByteStride = stride;
    if (usage == D3D11_USAGE_DYNAMIC) d.CPUAccessFlags = D3D11_CPU_ACCESS_WRITE;
    return SUCCEEDED(s_dev->CreateBuffer(&d, nullptr, out)) && *out;
}
static bool TypedSRV(ID3D11Buffer* b, DXGI_FORMAT f, UINT n, ID3D11ShaderResourceView** out) {
    D3D11_SHADER_RESOURCE_VIEW_DESC sd{}; sd.ViewDimension = D3D11_SRV_DIMENSION_BUFFER; sd.Format = f; sd.Buffer.FirstElement = 0; sd.Buffer.NumElements = n;
    return SUCCEEDED(s_dev->CreateShaderResourceView(b, &sd, out)) && *out;
}
static bool TypedUAV(ID3D11Buffer* b, DXGI_FORMAT f, UINT n, ID3D11UnorderedAccessView** out) {
    D3D11_UNORDERED_ACCESS_VIEW_DESC ud{}; ud.ViewDimension = D3D11_UAV_DIMENSION_BUFFER; ud.Format = f; ud.Buffer.FirstElement = 0; ud.Buffer.NumElements = n;
    return SUCCEEDED(s_dev->CreateUnorderedAccessView(b, &ud, out)) && *out;
}
static bool CreateResources() {
    s_dev = g_dev.dev;
    const UINT SU = D3D11_BIND_SHADER_RESOURCE | D3D11_BIND_UNORDERED_ACCESS;
    bool ok = MakeBuf(kStatic * 32, 16, D3D11_BIND_SHADER_RESOURCE, D3D11_RESOURCE_MISC_BUFFER_STRUCTURED, &s_static) &&
              MakeBuf(kRing * 16, 16, SU, D3D11_RESOURCE_MISC_BUFFER_STRUCTURED, &s_ringV) &&
              MakeBuf(kRing * 4, 4, SU, D3D11_RESOURCE_MISC_BUFFER_STRUCTURED, &s_ringN) &&
              MakeBuf(kTables * kTabStride * 4, 0, SU, 0, &s_tab) &&
              MakeBuf(kSlots * kRecF4 * 16, 0, D3D11_BIND_SHADER_RESOURCE, 0, &s_recData) &&
              MakeBuf(kMaxRec * 32, 0, D3D11_BIND_SHADER_RESOURCE, 0, &s_desc, D3D11_USAGE_DYNAMIC) &&
              MakeBuf(kMaxGroups * 8, 0, D3D11_BIND_SHADER_RESOURCE, 0, &s_grp, D3D11_USAGE_DYNAMIC) &&
              MakeBuf(kMaxRec * 4, 0, D3D11_BIND_UNORDERED_ACCESS, 0, &s_recTab) &&
              MakeBuf(kDiag * 4, 0, D3D11_BIND_UNORDERED_ACCESS, 0, &s_diag) &&
              MakeBuf(16, 0, D3D11_BIND_CONSTANT_BUFFER, 0, &s_cb, D3D11_USAGE_DYNAMIC);
    if (ok) {
        D3D11_SHADER_RESOURCE_VIEW_DESC sd{}; sd.ViewDimension = D3D11_SRV_DIMENSION_BUFFER; sd.Format = DXGI_FORMAT_UNKNOWN;
        sd.Buffer.FirstElement = 0; sd.Buffer.NumElements = kStatic * 2; ok = ok && SUCCEEDED(s_dev->CreateShaderResourceView(s_static, &sd, &s_staticSRV));
        sd.Buffer.NumElements = kRing; ok = ok && SUCCEEDED(s_dev->CreateShaderResourceView(s_ringV, &sd, &s_ringVSRV));
        ok = ok && SUCCEEDED(s_dev->CreateShaderResourceView(s_ringN, &sd, &s_ringNSRV));
        D3D11_UNORDERED_ACCESS_VIEW_DESC ud{}; ud.ViewDimension = D3D11_UAV_DIMENSION_BUFFER; ud.Format = DXGI_FORMAT_UNKNOWN;
        ud.Buffer.FirstElement = 0; ud.Buffer.NumElements = kRing;
        ok = ok && SUCCEEDED(s_dev->CreateUnorderedAccessView(s_ringV, &ud, &s_ringVUAV)) && SUCCEEDED(s_dev->CreateUnorderedAccessView(s_ringN, &ud, &s_ringNUAV));
        ok = ok && TypedSRV(s_tab, DXGI_FORMAT_R32_UINT, kTables * kTabStride, &s_tabSRV) && TypedUAV(s_tab, DXGI_FORMAT_R32_UINT, kTables * kTabStride, &s_tabUAV) &&
             TypedSRV(s_recData, DXGI_FORMAT_R32G32B32A32_FLOAT, kSlots * kRecF4, &s_recSRV) &&
             TypedSRV(s_desc, DXGI_FORMAT_R32G32B32A32_UINT, kMaxRec * 2, &s_descSRV) &&
             TypedSRV(s_grp, DXGI_FORMAT_R32G32_UINT, kMaxGroups, &s_grpSRV) &&
             TypedUAV(s_recTab, DXGI_FORMAT_R32_UINT, kMaxRec, &s_recTabUAV) &&
             TypedUAV(s_diag, DXGI_FORMAT_R32_UINT, kDiag, &s_diagUAV);
    }
    if (ok && MakeBuf(kMeas * 4, 0, D3D11_BIND_UNORDERED_ACCESS, 0, &s_meas) && TypedUAV(s_meas, DXGI_FORMAT_R32_UINT, kMeas, &s_measUAV)) {
        D3D11_BUFFER_DESC sd{}; sd.ByteWidth = kMeas * 4; sd.Usage = D3D11_USAGE_STAGING; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
        if (FAILED(s_dev->CreateBuffer(&sd, nullptr, &s_measStage))) s_measStage = nullptr;
    }
    if (ok && MakeBuf(kNeed * 4, 0, D3D11_BIND_UNORDERED_ACCESS, 0, &s_need) && TypedUAV(s_need, DXGI_FORMAT_R32_UINT, kNeed, &s_needUAV) &&
        MakeBuf((kNeed + 1 + kShTail) * 4, 0, D3D11_BIND_SHADER_RESOURCE, 0, &s_map) && TypedSRV(s_map, DXGI_FORMAT_R32_FLOAT, kNeed + 1 + kShTail, &s_mapSRV)) {
        D3D11_BUFFER_DESC sd{}; sd.ByteWidth = kNeed * 4; sd.Usage = D3D11_USAGE_STAGING; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
        if (FAILED(s_dev->CreateBuffer(&sd, nullptr, &s_needStage))) s_needStage = nullptr;
        s_mapCpu.assign(kNeed + 1, 0.0f);
        if (FILE* f = _wfopen(MapPath().c_str(), L"rb")) {
            if (fread(s_mapCpu.data(), 4, kNeed + 1, f) != kNeed + 1) std::fill(s_mapCpu.begin(), s_mapCpu.end(), 0.0f);
            fclose(f);
        }
        for (float& v : s_mapCpu) if (!(v >= 0.0f && v < 100.0f)) v = 0.0f;   // archivo roto: nada
        { D3D11_BOX bx = { 0, 0, 0, (kNeed + 1) * 4, 1, 1 }; g_dev.imm->UpdateSubresource(s_map, 0, &bx, s_mapCpu.data(), 0, 0); }
        { std::vector<float> z(kShTail, 0.0f); D3D11_BOX bx = { (kNeed + 1) * 4, 0, 0, (kNeed + 1 + kShTail) * 4, 1, 1 }; g_dev.imm->UpdateSubresource(s_map, 0, &bx, z.data(), 0, 0); }
        for (auto*& st : s_shStage) { D3D11_BUFFER_DESC qd{}; qd.ByteWidth = kShDraws * kShSlot; qd.Usage = D3D11_USAGE_STAGING; qd.CPUAccessFlags = D3D11_CPU_ACCESS_READ; if (FAILED(s_dev->CreateBuffer(&qd, nullptr, &st))) st = nullptr; }
        if (s_mapCpu[kNeed] > 0) Log("torso bajo la camiseta: mapa guardado cargado (%.0f celdas)", s_mapCpu[kNeed]);
    }
    if (ok) {
        D3D11_BUFFER_DESC sd{}; sd.ByteWidth = kDiag * 4; sd.Usage = D3D11_USAGE_STAGING; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
        if (FAILED(s_dev->CreateBuffer(&sd, nullptr, &s_diagStage))) s_diagStage = nullptr;
    }
    if (!ok) { Log("cuerpo: no se pudieron crear los buffers (la ropa no choca con el cuerpo real)"); s_failed = true; return false; }
    // la tabla arranca en cero: ninguna cabecera valida hasta que se escriba
    const UINT z[4] = { 0, 0, 0, 0 };
    g_dev.imm->ClearUnorderedAccessViewUint(s_tabUAV, z);
    g_dev.imm->ClearUnorderedAccessViewUint(s_diagUAV, z);
    s_free.assign(1, { 0u, kStatic });
    CompileCS();
    Log("cuerpo: listo (%u KB de tablas, %u vertices por cuadro, copia de %u vertices, %u lugares de constantes)%s", kTables * kTabStride * 4 / 1024, kRing, kStatic, kSlots,
        (s_csSkin && s_csAssign) ? "" : " - SIN los CS");
    return true;
}
void BodyClothSRVs(ID3D11ShaderResourceView* out[3]) {
    const bool on = s_ready.load(std::memory_order_acquire);
    out[0] = on ? s_tabSRV : nullptr; out[1] = on ? s_ringVSRV : nullptr; out[2] = on ? s_ringNSRV : nullptr;
}

// ---------------------------------------------------------------- formatos de vertice
static UINT FmtBytes(DXGI_FORMAT f) {
    switch (f) {
    case DXGI_FORMAT_R32G32B32A32_FLOAT: case DXGI_FORMAT_R32G32B32A32_UINT: case DXGI_FORMAT_R32G32B32A32_SINT: return 16;
    case DXGI_FORMAT_R32G32B32_FLOAT: case DXGI_FORMAT_R32G32B32_UINT: case DXGI_FORMAT_R32G32B32_SINT: return 12;
    case DXGI_FORMAT_R16G16B16A16_FLOAT: case DXGI_FORMAT_R16G16B16A16_UNORM: case DXGI_FORMAT_R16G16B16A16_UINT:
    case DXGI_FORMAT_R16G16B16A16_SNORM: case DXGI_FORMAT_R16G16B16A16_SINT: case DXGI_FORMAT_R32G32_FLOAT: case DXGI_FORMAT_R32G32_UINT: return 8;
    case DXGI_FORMAT_R8G8B8A8_UNORM: case DXGI_FORMAT_R8G8B8A8_UINT: case DXGI_FORMAT_R8G8B8A8_SNORM: case DXGI_FORMAT_R8G8B8A8_SINT:
    case DXGI_FORMAT_B8G8R8A8_UNORM: case DXGI_FORMAT_R10G10B10A2_UNORM: case DXGI_FORMAT_R10G10B10A2_UINT: case DXGI_FORMAT_R11G11B10_FLOAT:
    case DXGI_FORMAT_R16G16_FLOAT: case DXGI_FORMAT_R16G16_UNORM: case DXGI_FORMAT_R16G16_SNORM: case DXGI_FORMAT_R16G16_UINT: case DXGI_FORMAT_R32_FLOAT: case DXGI_FORMAT_R32_UINT: return 4;
    default: return 0;
    }
}
static float Half(uint16_t h) {
    uint32_t s = (h >> 15) & 1, e = (h >> 10) & 31, m = h & 1023, f;
    if (e == 0) { if (!m) f = s << 31; else { e = 1; while (!(m & 1024)) { m <<= 1; e--; } m &= 1023; f = (s << 31) | ((e + 112) << 23) | (m << 13); } }
    else if (e == 31) f = (s << 31) | 0x7f800000u | (m << 13);
    else f = (s << 31) | ((e + 112) << 23) | (m << 13);
    float r; memcpy(&r, &f, 4); return r;
}
// componentes faltantes: (0, 0, 0, 1), como el IA
static bool ReadF(const uint8_t* p, DXGI_FORMAT f, float o[4]) {
    o[0] = o[1] = o[2] = 0.0f; o[3] = 1.0f;
    switch (f) {
    case DXGI_FORMAT_R32G32B32A32_FLOAT: memcpy(o, p, 16); return true;
    case DXGI_FORMAT_R32G32B32_FLOAT: memcpy(o, p, 12); return true;
    case DXGI_FORMAT_R32G32_FLOAT: memcpy(o, p, 8); return true;
    case DXGI_FORMAT_R16G16B16A16_FLOAT: for (int i = 0; i < 4; i++) { uint16_t h; memcpy(&h, p + 2 * i, 2); o[i] = Half(h); } return true;
    case DXGI_FORMAT_R16G16_FLOAT: for (int i = 0; i < 2; i++) { uint16_t h; memcpy(&h, p + 2 * i, 2); o[i] = Half(h); } return true;
    case DXGI_FORMAT_R16G16B16A16_UNORM: for (int i = 0; i < 4; i++) { uint16_t h; memcpy(&h, p + 2 * i, 2); o[i] = h / 65535.0f; } return true;
    case DXGI_FORMAT_R16G16B16A16_SNORM: for (int i = 0; i < 4; i++) { int16_t h; memcpy(&h, p + 2 * i, 2); o[i] = (std::max)(h / 32767.0f, -1.0f); } return true;
    case DXGI_FORMAT_R16G16_UNORM: for (int i = 0; i < 2; i++) { uint16_t h; memcpy(&h, p + 2 * i, 2); o[i] = h / 65535.0f; } return true;
    case DXGI_FORMAT_R16G16_SNORM: for (int i = 0; i < 2; i++) { int16_t h; memcpy(&h, p + 2 * i, 2); o[i] = (std::max)(h / 32767.0f, -1.0f); } return true;
    case DXGI_FORMAT_R8G8B8A8_UNORM: for (int i = 0; i < 4; i++) o[i] = p[i] / 255.0f; return true;
    case DXGI_FORMAT_B8G8R8A8_UNORM: o[0] = p[2] / 255.0f; o[1] = p[1] / 255.0f; o[2] = p[0] / 255.0f; o[3] = p[3] / 255.0f; return true;
    case DXGI_FORMAT_R8G8B8A8_SNORM: for (int i = 0; i < 4; i++) o[i] = (std::max)((int8_t)p[i] / 127.0f, -1.0f); return true;
    case DXGI_FORMAT_R10G10B10A2_UNORM: { uint32_t u; memcpy(&u, p, 4); o[0] = (u & 1023) / 1023.0f; o[1] = ((u >> 10) & 1023) / 1023.0f; o[2] = ((u >> 20) & 1023) / 1023.0f; o[3] = (u >> 30) / 3.0f; return true; }
    default: return false;
    }
}
static bool ReadU(const uint8_t* p, DXGI_FORMAT f, uint32_t o[4]) {
    o[0] = o[1] = o[2] = 0; o[3] = 1;
    switch (f) {
    case DXGI_FORMAT_R8G8B8A8_UINT: case DXGI_FORMAT_R8G8B8A8_UNORM: for (int i = 0; i < 4; i++) o[i] = p[i]; return true;
    case DXGI_FORMAT_R16G16B16A16_UINT: for (int i = 0; i < 4; i++) { uint16_t h; memcpy(&h, p + 2 * i, 2); o[i] = h; } return true;
    case DXGI_FORMAT_R32G32B32A32_UINT: memcpy(o, p, 16); return true;
    case DXGI_FORMAT_R32G32B32_UINT: memcpy(o, p, 12); return true;
    default: return false;
    }
}

static uint64_t Fnv(uint64_t h, uint64_t v) { for (int i = 0; i < 8; i++) { h ^= (v >> (8 * i)) & 255; h *= 0x100000001b3ULL; } return h; }

static void ReleaseMesh(BodyMesh* m) {
    if (m->ib) m->ib->Release(); m->ib = nullptr;
    for (auto*& b : m->vb) { if (b) b->Release(); b = nullptr; }
    if (m->stIB) m->stIB->Release(); m->stIB = nullptr;
    for (auto*& b : m->stVB) { if (b) b->Release(); b = nullptr; }
}
static bool AllocStatic(UINT n, UINT* out) {
    for (size_t i = 0; i < s_free.size(); i++) if (s_free[i].second >= n) {
        *out = s_free[i].first; s_free[i].first += n; s_free[i].second -= n;
        if (!s_free[i].second) s_free.erase(s_free.begin() + i);
        return true;
    }
    return false;
}
static void FreeStatic(UINT start, UINT n) {
    s_free.push_back({ start, n });
    std::sort(s_free.begin(), s_free.end());
    for (size_t i = 0; i + 1 < s_free.size();) {
        if (s_free[i].first + s_free[i].second == s_free[i + 1].first) { s_free[i].second += s_free[i + 1].second; s_free.erase(s_free.begin() + i + 1); }
        else i++;
    }
}

// ---------------------------------------------------------------- en cada dibujo de la piel del cuerpo
struct CBSlot { ID3D11Buffer* b = nullptr; UINT f = 0, n = 0; };
// ventana enlazada de un cbuffer (ID3D11DeviceContext1: el juego enlaza ventanas de buffers grandes): desplazamiento y largo
static bool CBWindow(const CBSlot& s, UINT need, UINT* off) {
    if (!s.b) return false;
    D3D11_BUFFER_DESC d; s.b->GetDesc(&d);
    UINT o = s.f * 16, len = d.ByteWidth;
    if (s.n && (o > 0 || s.n * 16 < d.ByteWidth)) len = o < d.ByteWidth ? (std::min)(s.n * 16, d.ByteWidth - o) : 0;
    if (len < need || o + need > d.ByteWidth) return false;
    *off = o; return true;
}
static void CopyPart(ID3D11DeviceContext* c, ID3D11Buffer* src, UINT srcOff, UINT bytes, UINT dstOff) {
    D3D11_BOX bx = { srcOff, 0, 0, srcOff + bytes, 1, 1 };
    c->CopySubresourceRegion(s_recData, 0, dstOff, 0, 0, src, 0, &bx);
}

void BodyOnDraw(ID3D11DeviceContext* c, UINT count, UINT start, INT base, int kind) {
    if (!s_ready.load(std::memory_order_acquire) || count < 3) return;
    const bool meas = Measuring();   // (27/10 d) la medicion corre tambien sin el mod de ropa
    if (kind == 1 && !meas) return;
    if (g_cfg.live[256][0] < 0.5f && !meas) return;
    const int frame = PresentNo();
    if (!meas && frame - s_simSeen.load(std::memory_order_relaxed) > 300) return;   // el mod de ropa no esta simulando (F5, menus sin ropa)
    ID3D11Device* cd = nullptr; c->GetDevice(&cd); if (cd) cd->Release();
    if (cd != s_dev) return;
    ID3D11Buffer* ib = nullptr; DXGI_FORMAT ibFmt = DXGI_FORMAT_UNKNOWN; UINT ibOff = 0; c->IAGetIndexBuffer(&ib, &ibFmt, &ibOff);
    ID3D11Buffer* vb[4] = {}; UINT stride[4] = {}, off[4] = {}; c->IAGetVertexBuffers(0, 4, vb, stride, off);
    ID3D11InputLayout* il = nullptr; c->IAGetInputLayout(&il);
    auto releaseIA = [&]() { if (ib) ib->Release(); for (auto* b : vb) if (b) b->Release(); if (il) il->Release(); };
    if (!ib || !il || (ibFmt != DXGI_FORMAT_R16_UINT && ibFmt != DXGI_FORMAT_R32_UINT)) { releaseIA(); return; }
    uint64_t key = 0xcbf29ce484222325ULL;
    key = Fnv(key, (uint64_t)ib); key = Fnv(key, ibOff); key = Fnv(key, start); key = Fnv(key, count); key = Fnv(key, (uint64_t)(int64_t)base);
    key = Fnv(key, (uint64_t)il); key = Fnv(key, (uint64_t)kind); for (int i = 0; i < 4; i++) { key = Fnv(key, (uint64_t)vb[i]); key = Fnv(key, off[i]); key = Fnv(key, stride[i]); }
    BodyMesh* m = nullptr;
    {
        std::lock_guard<std::mutex> lk(s_mx);
        auto it = s_meshes.find(key);
        if (it == s_meshes.end()) {
            if (s_meshes.size() >= 512) { releaseIA(); return; }
            m = new BodyMesh(); m->id = s_nextId++; m->lastFrame = frame; m->kind = kind;
            m->ib = ib; m->ibFmt = ibFmt; m->ibOff = ibOff; m->start = start; m->count = count; m->base = base;
            for (int i = 0; i < 4; i++) { m->vb[i] = vb[i]; m->stride[i] = stride[i]; m->off[i] = off[i]; }
            ib = nullptr; for (auto*& b : vb) b = nullptr;   // las referencias pasan a la malla
            // elementos del input layout (POSITION0, NORMAL0, BLENDINDICES0, BLENDWEIGHT0)
            std::vector<InputElemInfo> els;
            if (!InputLayoutInfo(il, els)) { m->state = 4; m->why = "input layout no anotado"; }
            else {
                UINT run[16] = {};
                for (auto& e : els) {
                    if (e.slot >= 16) continue;
                    const UINT o = (e.off == D3D11_APPEND_ALIGNED_ELEMENT) ? run[e.slot] : e.off;
                    run[e.slot] = o + FmtBytes((DXGI_FORMAT)e.fmt);
                    Elem* t = nullptr;
                    if (e.idx == 0 && !_stricmp(e.sem.c_str(), "POSITION")) t = &m->pos;
                    else if (e.idx == 0 && !_stricmp(e.sem.c_str(), "NORMAL")) t = &m->nrm;
                    else if (e.idx == 0 && !_stricmp(e.sem.c_str(), "BLENDINDICES")) t = &m->idx;
                    else if (e.idx == 0 && !_stricmp(e.sem.c_str(), "BLENDWEIGHT")) t = &m->wgt;
                    if (t && e.slot < 4) { t->slot = (int)e.slot; t->off = o; t->fmt = (DXGI_FORMAT)e.fmt; }
                }
                if (m->pos.slot < 0 || m->idx.slot < 0 || m->wgt.slot < 0) { m->state = 4; m->why = "sin POSITION / BLENDINDICES / BLENDWEIGHT"; }
                else if (!m->vb[m->pos.slot] || !m->vb[m->idx.slot] || !m->vb[m->wgt.slot] || (m->nrm.slot >= 0 && !m->vb[m->nrm.slot])) { m->state = 4; m->why = "falta un buffer de vertices"; }
            }
            s_meshes[key] = m;
            if (m->state == 0) s_pending.push_back(m);
            else ReleaseMesh(m);
            releaseIA();
            return;
        }
        m = it->second;
        m->lastFrame = frame;
    }
    releaseIA();
    if (m->state != 3) return;
    if (kind == 1 && !s_measWant.load(std::memory_order_relaxed)) return;
    // constantes del dibujo: m_view (b2 filas 8..11), bloque por objeto (b5 filas 0..8) y huesos (b6: actuales + anteriores)
    ID3D11DeviceContext1* c1 = nullptr;
    if (FAILED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1)) || !c1) return;
    CBSlot g2, g5, g6;
    c1->VSGetConstantBuffers1(2, 1, &g2.b, &g2.f, &g2.n); c1->VSGetConstantBuffers1(5, 1, &g5.b, &g5.f, &g5.n); c1->VSGetConstantBuffers1(6, 1, &g6.b, &g6.f, &g6.n);
    c1->Release();
    UINT o2 = 0, o5 = 0, o6 = 0;
    if (CBWindow(g2, 192, &o2) && CBWindow(g5, 144, &o5) && CBWindow(g6, 3072, &o6)) {
        UINT slot;
        { std::lock_guard<std::mutex> lk(s_mx); slot = s_slotNext++ % kSlots; }
        const UINT dst = slot * kRecF4 * 16;
        CopyPart(c, g2.b, o2 + 128, 64, dst);
        CopyPart(c, g5.b, o5, 144, dst + 64);
        CopyPart(c, g6.b, o6, 3072, dst + 256);
        const Rec r{ slot, m->sBase, m->nv, (UINT)m->id, (UINT)m->kind };
        std::lock_guard<std::mutex> lk(s_mx);
        std::vector<Rec>& list = (c->GetType() == D3D11_DEVICE_CONTEXT_DEFERRED) ? s_pendCtx[c] : s_execRecs;
        if (list.size() < 4096) list.push_back(r); else s_dropRec++;
    } else s_skipWin++;
    for (CBSlot* s : { &g2, &g5, &g6 }) if (s->b) s->b->Release();
}
// (25/10 e) los registros de un contexto diferido quedan en su lista de comandos; cuentan cuando la lista se ejecuta
void BodyOnFinish(ID3D11DeviceContext* c, ID3D11CommandList* l) {
    if (!s_ready.load(std::memory_order_acquire) || !l) return;
    std::lock_guard<std::mutex> lk(s_mx);
    auto it = s_pendCtx.find(c);
    if (it == s_pendCtx.end() || it->second.empty()) { s_pendList.erase(l); return; }
    if (s_pendList.size() >= 256) { s_pendList.clear(); s_dropList++; }   // listas que nunca se ejecutaron
    s_pendList[l] = std::move(it->second);
    it->second.clear();
}
void BodyOnExecute(ID3D11DeviceContext* c, ID3D11CommandList* l) {
    if (!s_ready.load(std::memory_order_acquire) || !l) return;
    std::lock_guard<std::mutex> lk(s_mx);
    auto it = s_pendList.find(l);
    if (it == s_pendList.end()) return;
    // una lista ejecutada dentro de otro contexto diferido pasa a ese contexto (cuenta cuando se ejecute la de afuera)
    std::vector<Rec>& dst = (c->GetType() == D3D11_DEVICE_CONTEXT_DEFERRED) ? s_pendCtx[c] : s_execRecs;
    dst.insert(dst.end(), it->second.begin(), it->second.end());
    s_pendList.erase(it);
}

// ---------------------------------------------------------------- registro de mallas (Present, contexto inmediato)
static ID3D11Buffer* Staging(UINT bytes) {
    D3D11_BUFFER_DESC d{}; d.ByteWidth = (bytes + 15) & ~15u; d.Usage = D3D11_USAGE_STAGING; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    ID3D11Buffer* b = nullptr; return SUCCEEDED(s_dev->CreateBuffer(&d, nullptr, &b)) ? b : nullptr;
}
static void Reject(BodyMesh* m, const char* why) {
    m->state = 4; m->why = why; ReleaseMesh(m);
    static int n = 0; if (n++ < 60) Log("cuerpo: %s %d descartada (%u indices desde %u, base %d): %s", m->kind ? "camiseta" : "malla", m->id, m->count, m->start, m->base, why);
}
// (26/10) bytes de un elemento de vertice: el ultimo vertice solo necesita llegar al final de sus elementos, no al paso entero
// (la parte de abajo de TorsoBody termina 8 bytes antes del final de su paso de 28 y se descartaba por "fuera del buffer")
static UINT FmtBytes(DXGI_FORMAT f, UINT fallback) {
    switch (f) {
    case DXGI_FORMAT_R32G32B32A32_FLOAT: case DXGI_FORMAT_R32G32B32A32_UINT: case DXGI_FORMAT_R32G32B32A32_SINT: return 16;
    case DXGI_FORMAT_R32G32B32_FLOAT: case DXGI_FORMAT_R32G32B32_UINT: case DXGI_FORMAT_R32G32B32_SINT: return 12;
    case DXGI_FORMAT_R32G32_FLOAT: case DXGI_FORMAT_R32G32_UINT: case DXGI_FORMAT_R32G32_SINT:
    case DXGI_FORMAT_R16G16B16A16_FLOAT: case DXGI_FORMAT_R16G16B16A16_UNORM: case DXGI_FORMAT_R16G16B16A16_SNORM:
    case DXGI_FORMAT_R16G16B16A16_UINT: case DXGI_FORMAT_R16G16B16A16_SINT: return 8;
    case DXGI_FORMAT_R32_FLOAT: case DXGI_FORMAT_R32_UINT: case DXGI_FORMAT_R32_SINT:
    case DXGI_FORMAT_R16G16_FLOAT: case DXGI_FORMAT_R16G16_UNORM: case DXGI_FORMAT_R16G16_SNORM: case DXGI_FORMAT_R16G16_UINT: case DXGI_FORMAT_R16G16_SINT:
    case DXGI_FORMAT_R8G8B8A8_UNORM: case DXGI_FORMAT_R8G8B8A8_SNORM: case DXGI_FORMAT_R8G8B8A8_UINT: case DXGI_FORMAT_R8G8B8A8_SINT:
    case DXGI_FORMAT_B8G8R8A8_UNORM: case DXGI_FORMAT_R10G10B10A2_UNORM: case DXGI_FORMAT_R10G10B10A2_UINT: case DXGI_FORMAT_R11G11B10_FLOAT: return 4;
    case DXGI_FORMAT_R16_FLOAT: case DXGI_FORMAT_R16_UNORM: case DXGI_FORMAT_R16_UINT: case DXGI_FORMAT_R16_SINT: case DXGI_FORMAT_R8G8_UNORM: case DXGI_FORMAT_R8G8_UINT: return 2;
    case DXGI_FORMAT_R8_UNORM: case DXGI_FORMAT_R8_UINT: return 1;
    default: return fallback;
    }
}
static void StepMesh(ID3D11DeviceContext* imm, BodyMesh* m) {
    const UINT isz = m->ibFmt == DXGI_FORMAT_R16_UINT ? 2 : 4;
    if (m->state == 0) {
        D3D11_BUFFER_DESC d; m->ib->GetDesc(&d);
        const UINT a = m->ibOff + m->start * isz, b = a + m->count * isz;
        if (b > d.ByteWidth) { Reject(m, "indices fuera del buffer"); return; }
        if (!(m->stIB = Staging(m->count * isz))) { Reject(m, "sin memoria para la copia"); return; }
        D3D11_BOX bx = { a, 0, 0, b, 1, 1 }; imm->CopySubresourceRegion(m->stIB, 0, 0, 0, 0, m->ib, 0, &bx);
        m->state = 1; m->tries = 0; return;
    }
    if (m->state == 1) {
        D3D11_MAPPED_SUBRESOURCE mp; HRESULT hr = imm->Map(m->stIB, 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &mp);
        if (hr == DXGI_ERROR_WAS_STILL_DRAWING) { if (++m->tries > 120) Reject(m, "la copia de los indices no llego"); return; }
        if (FAILED(hr)) { Reject(m, "no se pudieron leer los indices"); return; }
        UINT lo = 0xffffffffu, hi = 0;
        for (UINT i = 0; i < m->count; i++) { UINT v = isz == 2 ? ((const uint16_t*)mp.pData)[i] : ((const uint32_t*)mp.pData)[i]; lo = (std::min)(lo, v); hi = (std::max)(hi, v); }
        imm->Unmap(m->stIB, 0); m->stIB->Release(); m->stIB = nullptr;
        if (hi < lo) { Reject(m, "sin indices"); return; }
        m->vmin = lo; m->vmax = hi; m->nv = hi - lo + 1;
        if (m->nv > (m->kind ? kShirtMax : kMeshMax)) { Reject(m, m->kind ? "camiseta con demasiados vertices" : "demasiados vertices (manos o piernas)"); return; }
        const int slots[4] = { m->pos.slot, m->nrm.slot, m->idx.slot, m->wgt.slot };
        for (int s : slots) {
            if (s < 0 || m->stVB[s]) continue;
            D3D11_BUFFER_DESC d; m->vb[s]->GetDesc(&d);
            UINT used = 0;   // (26/10) hasta donde llegan los elementos que se leen de esta ranura dentro del paso
            if (m->pos.slot == s) used = (std::max)(used, m->pos.off + FmtBytes(m->pos.fmt, m->stride[s]));
            if (m->nrm.slot == s) used = (std::max)(used, m->nrm.off + FmtBytes(m->nrm.fmt, m->stride[s]));
            if (m->idx.slot == s) used = (std::max)(used, m->idx.off + FmtBytes(m->idx.fmt, m->stride[s]));
            if (m->wgt.slot == s) used = (std::max)(used, m->wgt.off + FmtBytes(m->wgt.fmt, m->stride[s]));
            used = (std::min)((std::max)(used, 1u), m->stride[s] ? m->stride[s] : 1u);
            const UINT64 a = (UINT64)m->off[s] + (UINT64)((INT64)m->base + lo) * m->stride[s], b = a + (UINT64)(m->nv - 1) * m->stride[s] + used;
            if (!m->stride[s] || b > d.ByteWidth) {
                char w[240]; snprintf(w, sizeof w, "vertices fuera del buffer (ranura %d: paso %u, desplazamiento %u, vertices %u..%u, el buffer tiene %u bytes = %u vertices; elementos pos %d normal %d huesos %d pesos %d)",
                                      s, m->stride[s], m->off[s], lo, hi, d.ByteWidth, m->stride[s] ? (d.ByteWidth - (std::min)(d.ByteWidth, m->off[s])) / m->stride[s] : 0,
                                      m->pos.slot, m->nrm.slot, m->idx.slot, m->wgt.slot);
                Reject(m, w); return;
            }
            if (!(m->stVB[s] = Staging((UINT)(b - a)))) { Reject(m, "sin memoria para la copia"); return; }
            D3D11_BOX bx = { (UINT)a, 0, 0, (UINT)b, 1, 1 }; imm->CopySubresourceRegion(m->stVB[s], 0, 0, 0, 0, m->vb[s], 0, &bx);
        }
        m->state = 2; m->tries = 0; return;
    }
    if (m->state == 2) {
        D3D11_MAPPED_SUBRESOURCE mp[4] = {}; bool mapped[4] = {};
        for (int s = 0; s < 4; s++) if (m->stVB[s]) {
            HRESULT hr = imm->Map(m->stVB[s], 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &mp[s]);
            if (FAILED(hr)) {
                for (int k = 0; k < 4; k++) if (mapped[k]) imm->Unmap(m->stVB[k], 0);
                if (hr == DXGI_ERROR_WAS_STILL_DRAWING) { if (++m->tries > 120) Reject(m, "la copia de los vertices no llego"); }
                else Reject(m, "no se pudieron leer los vertices");
                return;
            }
            mapped[s] = true;
        }
        std::vector<uint32_t> out((size_t)m->nv * 8);
        float bmin[3] = { 1e9f, 1e9f, 1e9f }, bmax[3] = { -1e9f, -1e9f, -1e9f }; bool ok = true; int weighted = 0;
        for (UINT v = 0; v < m->nv && ok; v++) {
            float P[4], N[4] = { 0, 1, 0, 0 }, W[4]; uint32_t I[4];
            const uint8_t* pp = (const uint8_t*)mp[m->pos.slot].pData + (size_t)v * m->stride[m->pos.slot] + m->pos.off;
            const uint8_t* pi = (const uint8_t*)mp[m->idx.slot].pData + (size_t)v * m->stride[m->idx.slot] + m->idx.off;
            const uint8_t* pw = (const uint8_t*)mp[m->wgt.slot].pData + (size_t)v * m->stride[m->wgt.slot] + m->wgt.off;
            ok = ReadF(pp, m->pos.fmt, P) && ReadU(pi, m->idx.fmt, I) && ReadF(pw, m->wgt.fmt, W);
            if (ok && m->nrm.slot >= 0) {
                const uint8_t* pn = (const uint8_t*)mp[m->nrm.slot].pData + (size_t)v * m->stride[m->nrm.slot] + m->nrm.off;
                ok = ReadF(pn, m->nrm.fmt, N);
                if (ok && (m->nrm.fmt == DXGI_FORMAT_R8G8B8A8_UNORM || m->nrm.fmt == DXGI_FORMAT_B8G8R8A8_UNORM || m->nrm.fmt == DXGI_FORMAT_R10G10B10A2_UNORM || m->nrm.fmt == DXGI_FORMAT_R16G16B16A16_UNORM))
                    for (int k = 0; k < 3; k++) N[k] = N[k] * 2.0f - 1.0f;   // normales guardadas en 0..1
            }
            if (!ok) break;
            for (int k = 0; k < 3; k++) { bmin[k] = (std::min)(bmin[k], P[k]); bmax[k] = (std::max)(bmax[k], P[k]); }
            const float nl = sqrtf(N[0] * N[0] + N[1] * N[1] + N[2] * N[2]);
            if (nl > 1e-6f) for (int k = 0; k < 3; k++) N[k] /= nl;
            uint32_t ip = 0, wp = 0;
            for (int k = 0; k < 4; k++) { ip |= ((std::min)(I[k], 255u)) << (8 * k); wp |= ((uint32_t)(std::clamp(W[k], 0.0f, 1.0f) * 255.0f + 0.5f)) << (8 * k); }
            if (wp) weighted++;
            uint32_t* o = &out[(size_t)v * 8];
            memcpy(o, P, 12); o[3] = ip; memcpy(o + 4, N, 12); o[7] = wp;
        }
        for (int s = 0; s < 4; s++) if (mapped[s]) imm->Unmap(m->stVB[s], 0);
        for (auto*& b : m->stVB) { if (b) b->Release(); b = nullptr; }
        if (!ok) { Reject(m, "formato de vertice no soportado"); return; }
        memcpy(m->bmin, bmin, sizeof(bmin)); memcpy(m->bmax, bmax, sizeof(bmax));
        // solo lo que puede tocar la camiseta: torso, brazos y cuello (en reposo, de 0.9 a 1.85 m); piernas y pies afuera
        // (02/12 sg9jj5) y558: tambien los MUSLOS (reposo 0.49..0.85 m): el short choca con el muslo real (cloth_sim parcheado con
        // tools/patch_cloth_sim_short_muslos.py). Captura 30/11: sentados en la banca, el short se metia en el muslo. Pantorrillas y pies no
        const float* P558 = g_cfg.live[558];
        const bool thighs = (P558[0] == 0.0f && P558[1] == 0.0f && P558[2] == 0.0f && P558[3] == 0.0f) || (P558[3] > 0.5f && P558[1] > 0.5f);
        if (bmax[1] < (thighs && m->kind == 0 ? 0.45f : 0.95f) || bmin[1] > 1.85f) { Reject(m, "fuera de la zona de la camiseta"); return; }
        // (25/10 e) las manos (al costado, lejos del eje: x 0.57..0.73 en el reposo de TorsoBody) tampoco: la manga no llega
        if (bmin[0] > 0.45f || bmax[0] < -0.45f) { Reject(m, "mano (la manga no llega)"); return; }
        UINT sb = 0;
        if (!AllocStatic(m->nv, &sb)) {
            // (02/12) antes se descartaba para siempre (ese torso no chocaba en todo el partido). Ahora espera 1 s y vuelve a probar;
            // mientras, el Present suelta las mallas que no se dibujan hace 4 s (jugadores que ya no estan, modelos viejos)
            s_staticFull = true; m->state = 0; m->tries = 0; m->retryFrame = s_curFrame + 60;
            if (s_fullRetries++ < 20) Log("cuerpo: %s %d espera lugar en la copia propia (%u vertices): se sueltan mallas viejas y se vuelve a probar", m->kind ? "camiseta" : "malla", m->id, m->nv);
            return;
        }
        m->sBase = sb;
        D3D11_BOX bx = { sb * 32, 0, 0, (sb + m->nv) * 32, 1, 1 };
        imm->UpdateSubresource(s_static, 0, &bx, out.data(), 0, 0);
        m->state = 3;
        // las referencias al buffer de indices y de vertices quedan: mientras la malla viva, ningun buffer nuevo reusa su direccion
        static int n = 0;
        if (n++ < 60) Log("cuerpo: %s %d lista: %u vertices (%u indices desde %u), reposo x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f, %d con pesos, formatos pos %d normal %d huesos %d pesos %d",
                          m->kind ? "camiseta" : "malla", m->id, m->nv, m->count, m->start, bmin[0], bmax[0], bmin[1], bmax[1], bmin[2], bmax[2], weighted, (int)m->pos.fmt, (int)m->nrm.fmt, (int)m->idx.fmt, (int)m->wgt.fmt);
    }
}

// ---------------------------------------------------------------- lote del cuadro (Present, contexto inmediato)
// todo lo que se ejecuto en el cuadro: tablas limpias, personajes (assign) y piel (skin) en dos despachos seguidos
static bool RunBatch(ID3D11DeviceContext* imm, std::vector<Rec>& recs, int frame) {
    D3D11_MAPPED_SUBRESOURCE mp;
    if (FAILED(imm->Map(s_desc, 0, D3D11_MAP_WRITE_DISCARD, 0, &mp))) return false;
    uint32_t* d = (uint32_t*)mp.pData;
    static std::vector<uint32_t> grp; grp.clear();
    UINT n = 0, ring = 0;
    std::stable_partition(recs.begin(), recs.end(), [](const Rec& r) { return r.kind == 0; });   // (27/10 d) la piel primero: si no entra todo, sobran camisetas
    for (const Rec& r : recs) {
        if (n >= kMaxRec) { s_dropRec++; continue; }
        if (ring + r.nv > kRing) { s_dropRing++; continue; }
        uint32_t* e = d + 8 * n;
        e[0] = r.slot; e[1] = r.sBase; e[2] = r.nv; e[3] = ring; e[4] = r.mesh; e[5] = r.kind; e[6] = e[7] = 0;
        for (UINT v0 = 0; v0 < r.nv; v0 += 64) { grp.push_back(n); grp.push_back(v0); }
        ring += r.nv; n++;
    }
    imm->Unmap(s_desc, 0);
    const UINT ng = (UINT)(grp.size() / 2);
    if (!n || !ng || ng > kMaxGroups) return false;
    if (FAILED(imm->Map(s_grp, 0, D3D11_MAP_WRITE_DISCARD, 0, &mp))) return false;
    memcpy(mp.pData, grp.data(), grp.size() * 4); imm->Unmap(s_grp, 0);
    if (FAILED(imm->Map(s_cb, 0, D3D11_MAP_WRITE_DISCARD, 0, &mp))) return false;
    const UINT prm[4] = { 0u, n, (UINT)frame, ng };
    memcpy(mp.pData, prm, sizeof(prm)); imm->Unmap(s_cb, 0);
    // estado del CS del contexto inmediato (se devuelve igual)
    ID3D11ComputeShader* pcs = nullptr; imm->CSGetShader(&pcs, nullptr, nullptr);
    ID3D11Buffer* pcb = nullptr; imm->CSGetConstantBuffers(0, 1, &pcb);
    ID3D11ShaderResourceView* psrv[8] = {}; imm->CSGetShaderResources(0, 8, psrv);
    ID3D11UnorderedAccessView* puav[5] = {}; imm->CSGetUnorderedAccessViews(0, 5, puav);
    const UINT z[4] = { 0, 0, 0, 0 };
    imm->ClearUnorderedAccessViewUint(s_tabUAV, z);
    { ID3D11Buffer* b = s_cb; imm->CSSetConstantBuffers(0, 1, &b); }
    // personajes
    { ID3D11ShaderResourceView* v[4] = { nullptr, s_descSRV, s_recSRV, nullptr }; imm->CSSetShaderResources(0, 4, v); }
    { ID3D11UnorderedAccessView* u[5] = { nullptr, nullptr, s_tabUAV, s_recTabUAV, s_diagUAV }; imm->CSSetUnorderedAccessViews(0, 5, u, nullptr); }
    imm->CSSetShader(s_csAssign, nullptr, 0);
    imm->Dispatch(1, 1, 1);
    // piel ((26/10) con t120: la forma grande de la variante del torso de cada personaje, pes_variants.hlsli)
    { ID3D11UnorderedAccessView* u[5] = { s_ringVUAV, s_ringNUAV, s_tabUAV, s_recTabUAV, nullptr }; imm->CSSetUnorderedAccessViews(0, 5, u, nullptr); }
    { ID3D11ShaderResourceView* v[4] = { s_staticSRV, s_descSRV, s_recSRV, s_grpSRV }; imm->CSSetShaderResources(0, 4, v); }
    ID3D11ShaderResourceView* pprm = nullptr; imm->CSGetShaderResources(120, 1, &pprm);
    { ID3D11ShaderResourceView* prm = g_dev.paramSRV; imm->CSSetShaderResources(120, 1, &prm); }
    imm->CSSetShader(s_csSkin, nullptr, 0);
    imm->Dispatch(ng, 1, 1);
    // (27/10 d) medicion: cada vertice de las camisetas contra la piel de su personaje (resumen por zona; se lee 2 cuadros despues)
    if (s_measWant && s_csMeas && s_measUAV && s_measStage && s_measState == 0 && recs.back().kind == 1) {
        s_measWant = false;
        { ID3D11UnorderedAccessView* u[5] = { s_measUAV, s_recTabUAV, s_needUAV, nullptr, nullptr }; imm->CSSetUnorderedAccessViews(0, 5, u, nullptr); }
        imm->ClearUnorderedAccessViewUint(s_measUAV, z);
        if (s_needUAV) imm->ClearUnorderedAccessViewUint(s_needUAV, z);
        { ID3D11ShaderResourceView* v[7] = { s_staticSRV, s_descSRV, nullptr, s_grpSRV, s_ringVSRV, s_tabSRV, s_ringNSRV }; imm->CSSetShaderResources(0, 7, v); }
        imm->CSSetShader(s_csMeas, nullptr, 0);
        imm->Dispatch(ng, 1, 1);
        imm->CopyResource(s_measStage, s_meas);
        if (s_needStage) imm->CopyResource(s_needStage, s_need);
        s_measState = 1; s_measFrame = frame;
    }
    imm->CSSetShaderResources(120, 1, &pprm); if (pprm) pprm->Release();
    imm->CSSetUnorderedAccessViews(0, 5, puav, nullptr);
    imm->CSSetShaderResources(0, 8, psrv);
    imm->CSSetConstantBuffers(0, 1, &pcb);
    imm->CSSetShader(pcs, nullptr, 0);
    if (pcs) pcs->Release(); if (pcb) pcb->Release();
    for (auto* v : psrv) if (v) v->Release(); for (auto* u : puav) if (u) u->Release();
    s_logRecs += (int)n; s_logVerts += (int)ring; s_logBatches++;
    return true;
}

// (27/10 d) resumen de la medicion (pes_body_measure_cs.hlsl): por zona de la camiseta, cuanto asoma la piel por fuera de la tela
static void ReadMeasure(ID3D11DeviceContext* imm) {
    D3D11_MAPPED_SUBRESOURCE mp;
    HRESULT hr = imm->Map(s_measStage, 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &mp);
    if (hr == DXGI_ERROR_WAS_STILL_DRAWING) return;
    s_measState = 0;
    if (FAILED(hr)) return;
    uint32_t q[kMeas]; memcpy(q, mp.pData, sizeof(q)); imm->Unmap(s_measStage, 0);
    // (31/10) mapa: lo nuevo (x100 mm) contra lo anterior apagado x0.7; solo si esta medicion vio camisetas con piel
    UINT seen = 0; for (int z = 0; z < 6; z++) seen += q[8 * z];
    if (seen && s_needStage && s_mapCpu.size() == kNeed + 1 && SUCCEEDED(imm->Map(s_needStage, 0, D3D11_MAP_READ, 0, &mp))) {
        const uint32_t* n = (const uint32_t*)mp.pData; UINT cells = 0; float mx = 0;
        for (UINT i = 0; i < kNeed; i++) {
            float v = (std::max)(s_mapCpu[i] * 0.7f, (std::min)(n[i] / 100.0f, 15.0f));
            if (v < 0.2f) v = 0.0f;
            s_mapCpu[i] = v; if (v > 0) { cells++; mx = (std::max)(mx, v); }
        }
        imm->Unmap(s_needStage, 0);
        s_mapCpu[kNeed] = (float)cells;
        { D3D11_BOX bx = { 0, 0, 0, (kNeed + 1) * 4, 1, 1 }; imm->UpdateSubresource(s_map, 0, &bx, s_mapCpu.data(), 0, 0); }
        s_mapDirty = true;
        Log("torso bajo la camiseta: mapa preciso %u celdas, maximo %.1f mm", cells, mx);
    }
    if (s_mapDirty) {
        static double nextSave = 0; const double t = Now();
        if (t > nextSave) {
            nextSave = t + 60.0; s_mapDirty = false;
            if (FILE* f = _wfopen(MapPath().c_str(), L"wb")) { fwrite(s_mapCpu.data(), 4, kNeed + 1, f); fclose(f); }
        }
    }
    static const char* zn[6] = { "escote", "hombros", "mangas", "axilas", "pecho/espalda", "costados/abajo" };
    char l[1400]; int k = snprintf(l, sizeof l, "ropa vs torso (camiseta de fabrica, piel sin x320 %.0f mm):", g_cfg.live[320][0]);
    UINT total = 0;
    for (int z = 0; z < 6 && k < (int)sizeof l - 200; z++) {
        const uint32_t* e = q + 8 * z; total += e[0];
        if (!e[0]) { k += snprintf(l + k, sizeof l - k, " | %s sin piel cerca", zn[z]); continue; }
        const float pts = (float)e[0], in = (float)(e[0] - e[1]);
        k += snprintf(l + k, sizeof l - k, " | %s %u puntos: asoma %.1f%% (mas de 3 mm %.1f%%, mas que x320 %.1f%%), maximo %.1f mm, medio %.2f mm; holgura media %.1f mm",
                      zn[z], e[0], 100.0f * e[1] / pts, 100.0f * e[2] / pts, 100.0f * e[3] / pts, e[4] / 100.0f, e[1] ? e[5] / 100.0f / e[1] : 0.0f, in > 0 ? e[6] / 100.0f / in : 0.0f);
    }
    if (!total) Log("ropa vs torso: ninguna camiseta con piel cerca (camisetas sin huesos o sin personaje)");
    else Log("%s", l);
}

ID3D11ShaderResourceView* TorsoNeedSRV() { return s_ready.load(std::memory_order_acquire) ? s_mapSRV : nullptr; }
// (31/10 b) en el dibujo de la camiseta (hooks.cpp): sus m_view y m_viewWorld al staging del cuadro; tipo = 0 / 1 / 2 (PS 7e64 / a41e / c7ae)
// (01/11) la lista hace falta con el torso bajo la camiseta (w320) o con el torso original sin camiseta (fila 349)
// (23/12 vcc50i) y con el brazo que no se dibuja bajo la manga larga (fila 879)
static bool SleeveHideOn() { return kParamCount > 879 && g_cfg.live[879][0] > 0.5f; }
static bool ShirtListOn() { return g_cfg.live[320][3] > 0.5f || (g_cfg.live[349][3] > 0.5f && g_cfg.live[349][0] > 0.0f) || (g_cfg.live[351][3] > 0.5f && g_cfg.live[351][0] > 0.0f) || SleeveHideOn(); }
// (23/12 vcc50i) MANGA LARGA: lo deja KitDrawIsShirt (la malla del dibujo en curso llega mas alla del codo) y lo lee TorsoShirtNote,
// que hooks.cpp llama enseguida para el mismo dibujo y en el mismo hilo
static thread_local bool t_kitLong = false;
static std::atomic<int> s_longSeen{0};   // dibujos de manga larga anotados (registro)
void TorsoShirtNote(ID3D11DeviceContext* c, int kind) {
    if (!s_ready.load(std::memory_order_acquire) || !ShirtListOn()) return;
    const int w = s_shW.load(std::memory_order_relaxed); ID3D11Buffer* st = s_shStage[w]; if (!st) return;
    ID3D11DeviceContext1* c1 = nullptr;
    if (FAILED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1)) || !c1) return;
    CBSlot g2, g5;
    c1->VSGetConstantBuffers1(2, 1, &g2.b, &g2.f, &g2.n); c1->VSGetConstantBuffers1(5, 1, &g5.b, &g5.f, &g5.n);
    c1->Release();
    UINT o2 = 0, o5 = 0;
    // (23/12 vcc50i) +8 = este dibujo es una manga larga (lo dejo KitDrawIsShirt); +16 = camiseta interior larga, lo dice hooks.cpp (no
    // crea entrada en la lista, solo marca). Con la camiseta interior oculta (x323) sus mallas no se dibujan: ahi no cuentan, el
    // brazo se tiene que ver
    const uint32_t ix = (uint32_t)kind >> 8;
    int kb = kind & 0xff;
    if (t_kitLong) kb |= 8;
    t_kitLong = false;
    const bool innerOff = (ix == 9990 || ix == 9714 || ix == 8640) && g_cfg.live[323][0] > 0.5f;
    if (innerOff) kb &= ~(8 | 16);
    if (CBWindow(g2, 192, &o2) && CBWindow(g5, 48, &o5) && !(innerOff && (kind & 16))) {
        const int i = s_shCount.fetch_add(1);
        if (i < (int)kShDraws) {
            if (kb & (8 | 16)) s_longSeen.fetch_add(1, std::memory_order_relaxed);
            s_shKind[w][i] = (uint8_t)kb; s_shIdx[w][i] = ix;
            D3D11_BOX b2 = { o2 + 128, 0, 0, o2 + 192, 1, 1 }, b5 = { o5, 0, 0, o5 + 48, 1, 1 };
            c->CopySubresourceRegion(st, 0, (UINT)i * kShSlot, 0, 0, g2.b, 0, &b2);
            c->CopySubresourceRegion(st, 0, (UINT)i * kShSlot + 64, 0, 0, g5.b, 0, &b5);
        }
    }
    for (CBSlot* q : { &g2, &g5 }) if (q->b) q->b->Release();
}
// (16/11) CAMISETA O NO: el short y las medias se dibujan con el mismo PS que la camiseta, asi que un jugador sin remera figuraba
// "con camiseta" (Agustin: con "Tamano sin camiseta" en 1 "no cambia nada"; ademas el torso se le hundia 9 mm bajo el cuello).
// Se mira la malla: las posiciones de reposo del kit van solas en el buffer 0 (12 bytes por vertice); se leen una vez los primeros
// vertices del dibujo y si ninguno pasa de 1.25 m de alto no es una camiseta. El resultado queda guardado EN el buffer
// (SetPrivateData: muere con el). Hasta leerlo, y si el formato no es el esperado, vale lo de antes (camiseta).
static const GUID kKitGuid = { 0x3b8e51c7, 0x52a4, 0x4f0d, { 0x8c, 0x16, 0x2a, 0x91, 0x7e, 0x40, 0xd3, 0x65 } };
struct KitNote { uint32_t cnt; struct { uint32_t first, n; int32_t st; } e[8]; };   // st: 0 pendiente, 1 camiseta, 2 otra prenda, (23/12) 3 manga larga, 4 manga sobre camiseta interior larga
struct KitPend { ID3D11Buffer* vb; UINT first, n, idx; ID3D11Buffer* ib; UINT ibOff; bool ib16; };   // (23/12) + los indices del dibujo: que vertices usa de verdad
extern thread_local UINT t_drawStart;   // hooks.cpp: primer indice del DrawIndexed en curso
static std::mutex s_kitMx; static std::vector<KitPend> s_kitPend;
bool KitDrawIsShirt(ID3D11DeviceContext* c, UINT count, INT base) {
    t_kitLong = false;
    if (count < 30) return true;
    ID3D11Buffer* vb = nullptr; UINT st = 0, of = 0; c->IAGetVertexBuffers(0, 1, &vb, &st, &of);
    if (!vb) return true;
    bool shirt = true;
    if (st == 12) {
        const UINT first = of + (UINT)(base > 0 ? base : 0) * 12u, n = count / 3;
        std::lock_guard<std::mutex> lk(s_kitMx);
        KitNote k{}; UINT sz = sizeof k;
        if (FAILED(vb->GetPrivateData(kKitGuid, &sz, &k)) || sz != sizeof k) { k = KitNote{}; }
        bool had = false;
        for (uint32_t i = 0; i < k.cnt && i < 8; i++) if (k.e[i].first == first && k.e[i].n == n) { had = true; shirt = k.e[i].st != 2; t_kitLong = k.e[i].st == 3 || (k.e[i].st == 4 && g_cfg.live[323][0] < 0.5f); break; }   // (23/12) 4 = manga sobre camiseta interior: con la interior oculta (x323) el brazo se ve
        if (!had && k.cnt < 8 && s_kitPend.size() < 64) {
            k.e[k.cnt].first = first; k.e[k.cnt].n = n; k.e[k.cnt].st = 0; k.cnt++;
            vb->SetPrivateData(kKitGuid, sizeof k, &k);
            ID3D11Buffer* ib = nullptr; DXGI_FORMAT fi = DXGI_FORMAT_UNKNOWN; UINT io = 0; c->IAGetIndexBuffer(&ib, &fi, &io);
            const bool i16 = fi == DXGI_FORMAT_R16_UINT;
            if (ib && !i16 && fi != DXGI_FORMAT_R32_UINT) { ib->Release(); ib = nullptr; }
            vb->AddRef(); s_kitPend.push_back({ vb, first, n, count, ib, io + t_drawStart * (i16 ? 2u : 4u), i16 });
        }
    }
    vb->Release();
    return shirt;
}
// Present (contexto inmediato): leer hasta 2 mallas de kit pendientes
// (23/12 vcc50i) MANGA LARGA. Agustin: "los brazos atraviesan las mangas largas y las mangas de arquero". Con manga larga, camiseta
// interior o manga de arquero el juego NO carga el brazo (solo un pedacito de piel en la muneca, que viene en el fmdl de la manga);
// el cuerpo propio (CuerpoPropio, cuerpo_u malla 4) lo dibuja siempre y en reposo ya asoma hasta 9-14 mm por la tela (medido contra
// sleeve_long_*, sleeve_glove*, s_inner*). Aca se mira si la malla del dibujo es una manga larga: se leen sus indices (que vertices
// usa de verdad: la cuenta vieja de "indices / 3" se pasa a la malla de al lado) y se cuentan los vertices que quedan alrededor
// del brazo entre 20 y 50 cm del hombro (a) y los que quedan del lado del hombro (b). Manga larga = a >= 24 y b >= 8 (medido: las
// largas dan a 168..930; corta, media, short y el pedacito de la muneca dan 0 en a o en b). El eje del brazo es el de
// pes_skintone.hlsli (PesArmPart). El resto lo hace el VS de la piel con la lista de camisetas: PesArmSleeveHide, fila 879.
static bool KitReadIdxRange(const KitPend& p, UINT* lo, UINT* hi) {
    if (!p.ib || p.idx < 3 || p.idx > 400000) return false;
    D3D11_BUFFER_DESC d; p.ib->GetDesc(&d);
    const UINT sz = p.ib16 ? 2u : 4u, bytes = p.idx * sz;
    if (p.ibOff > d.ByteWidth || bytes > d.ByteWidth - p.ibOff) return false;
    ID3D11Buffer* sg = nullptr;
    D3D11_BUFFER_DESC qd{}; qd.ByteWidth = bytes; qd.Usage = D3D11_USAGE_STAGING; qd.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    if (FAILED(g_dev.dev->CreateBuffer(&qd, nullptr, &sg)) || !sg) return false;
    D3D11_BOX bx = { p.ibOff, 0, 0, p.ibOff + bytes, 1, 1 };
    g_dev.imm->CopySubresourceRegion(sg, 0, 0, 0, 0, p.ib, 0, &bx);
    D3D11_MAPPED_SUBRESOURCE m; bool ok = false;
    if (SUCCEEDED(g_dev.imm->Map(sg, 0, D3D11_MAP_READ, 0, &m))) {
        UINT a = 0xffffffffu, b = 0;
        if (p.ib16) { const uint16_t* q = (const uint16_t*)m.pData; for (UINT i = 0; i < p.idx; i++) { const UINT v = q[i]; if (v == 0xffffu) continue; a = (std::min)(a, v); b = (std::max)(b, v); } }
        else { const uint32_t* q = (const uint32_t*)m.pData; for (UINT i = 0; i < p.idx; i++) { const UINT v = q[i]; if (v == 0xffffffffu) continue; a = (std::min)(a, v); b = (std::max)(b, v); } }
        g_dev.imm->Unmap(sg, 0);
        if (a <= b && b - a < 200000u) { *lo = a; *hi = b; ok = true; }
    }
    sg->Release();
    return ok;
}
static void KitClsPresent() {
    if (!g_dev.imm || !g_dev.dev) return;
    for (int round = 0; round < 2; round++) {
        KitPend p{};
        { std::lock_guard<std::mutex> lk(s_kitMx); if (s_kitPend.empty()) return; p = s_kitPend.back(); s_kitPend.pop_back(); }
        D3D11_BUFFER_DESC d; p.vb->GetDesc(&d);
        int st = 1; float y0 = 0.0f, y1 = 0.0f; bool read = false;
        UINT ilo = 0, ihi = 0; const bool idxOk = KitReadIdxRange(p, &ilo, &ihi);   // (23/12) vertices que usa el dibujo: [ilo, ihi] desde la base
        int armA = 0, armB = 0, allA = 0; bool armRead = false; UINT vbVerts = 0;
        if (p.first + 12 <= d.ByteWidth) {
            const UINT room = (d.ByteWidth - p.first) / 12u;
            const UINT nOld = (std::min)(p.n, room);                                  // lo de siempre: los primeros indices / 3 vertices (camiseta o no)
            // (23/12) el buffer entero (todas las mallas del mismo modelo: hasta 60 mil vertices); si es mas grande, solo este dibujo
            const UINT al = p.first % 12u, all = (d.ByteWidth - al) / 12u; const bool whole = all <= 60000u;
            const UINT r0 = whole ? al : p.first, own = whole ? (p.first - al) / 12u : 0u;   // own: primer vertice de este dibujo dentro de lo leido
            const UINT n = whole ? all : (idxOk ? (std::min)((std::max)(nOld, ihi + 1u), room) : nOld), bytes = n * 12u;
            ID3D11Buffer* sg = nullptr;
            D3D11_BUFFER_DESC qd{}; qd.ByteWidth = bytes; qd.Usage = D3D11_USAGE_STAGING; qd.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
            if (nOld >= 8 && SUCCEEDED(g_dev.dev->CreateBuffer(&qd, nullptr, &sg)) && sg) {
                D3D11_BOX bx = { r0, 0, 0, r0 + bytes, 1, 1 };
                g_dev.imm->CopySubresourceRegion(sg, 0, 0, 0, 0, p.vb, 0, &bx);
                D3D11_MAPPED_SUBRESOURCE m;
                if (SUCCEEDED(g_dev.imm->Map(sg, 0, D3D11_MAP_READ, 0, &m))) {
                    const float* f = (const float*)m.pData + own * 3; bool ok = true; y0 = 1e9f; y1 = -1e9f;
                    for (UINT i = 0; i < nOld; i++) {
                        const float x = f[i * 3], y = f[i * 3 + 1], z = f[i * 3 + 2];
                        if (!(fabsf(x) < 3.0f && fabsf(y) < 3.0f && fabsf(z) < 3.0f)) { ok = false; break; }   // no son posiciones de un personaje
                        y0 = (std::min)(y0, y); y1 = (std::max)(y1, y);
                    }
                    // (23/12) manga larga: a = vertices alrededor del brazo entre 20 y 50 cm del hombro, b = del lado del hombro
                    auto arm = [](const float* v, int* a, int* b) {
                        const float qx = fabsf(v[0]) - 0.2631f, qy = v[1] - 1.3704f, qz = v[2] - 0.0195f;
                        if (!(qx < 3.0f && fabsf(qy) < 3.0f && fabsf(qz) < 3.0f)) return;
                        const float sA = qx * 0.7611f - qy * 0.6432f - qz * 0.0839f;
                        const float px = qx - sA * 0.7611f, py = qy + sA * 0.6432f, pz = qz + sA * 0.0839f;
                        if (sA < 0.12f) { if (b) (*b)++; }
                        else if (sA > 0.20f && sA < 0.50f && px * px + py * py + pz * pz < 0.13f * 0.13f) (*a)++;
                    };
                    if (ok && idxOk && own + ihi < n) { armRead = true; for (UINT i = ilo; i <= ihi; i++) arm(f + i * 3, &armA, &armB); }
                    if (ok && whole) { vbVerts = n; const float* g = (const float*)m.pData; for (UINT i = 0; i < n; i++) arm(g + i * 3, &allA, nullptr); }
                    g_dev.imm->Unmap(sg, 0);
                    if (ok) { read = true; st = y1 > 1.25f ? 1 : 2; }
                    if (st == 1 && armRead && armB >= 8) st = armA >= 24 ? 3 : (allA >= 24 ? 4 : 1);   // 3 = esta malla es la manga larga; 4 = es una manga y otra malla del mismo modelo es larga (camiseta interior)
                }
                sg->Release();
            }
        }
        {
            std::lock_guard<std::mutex> lk(s_kitMx);
            KitNote k{}; UINT sz = sizeof k;
            if (SUCCEEDED(p.vb->GetPrivateData(kKitGuid, &sz, &k)) && sz == sizeof k) {
                for (uint32_t i = 0; i < k.cnt && i < 8; i++) if (k.e[i].first == p.first && k.e[i].n == p.n) k.e[i].st = st;
                p.vb->SetPrivateData(kKitGuid, sizeof k, &k);
            }
        }
        static int nlog = 0;
        if (nlog++ < 80) {
            char ex[200]; ex[0] = 0;
            if (read && st != 2) { if (armRead) snprintf(ex, sizeof ex, " (vertices %u..%u: %d del codo a la muneca, %d del lado del hombro; modelo entero %u vertices, %d del codo a la muneca)", ilo, ihi, armA, armB, vbVerts, allA); else snprintf(ex, sizeof ex, " (manga sin medir: indices sin leer)"); }
            if (read) Log("kit: malla de %u indices, alto %.2f..%.2f m -> %s%s", p.idx, y0, y1, st == 2 ? "otra prenda (no cuenta como camiseta)" : st == 3 ? "camiseta, MANGA LARGA" : st == 4 ? "camiseta, manga con CAMISETA INTERIOR larga en el mismo modelo" : "camiseta", ex);
            else Log("kit: malla de %u indices sin leer (queda como camiseta)", p.idx);
        }
        if (p.ib) p.ib->Release();
        p.vb->Release();
    }
}
// (24/12 vcc50i) LA CAMISETA QUEDA PEGADA AL PERSONAJE, NO A UN LUGAR. Agustin: "al mover el gameclock y avanzar las animaciones en el modo repetir
// los brazos vuelven a renderizarse" / "este es un error constante". La lista de camisetas llega 2 o 3 cuadros tarde y el shader busca al personaje a
// menos de 30 cm: al adelantar la repeticion el jugador salta metros por cuadro, no se encontraba y volvian el brazo y el pecho. Ahora cada lectura se
// asigna a un personaje (su nodo de la escena) comparando con donde estaba en ESE cuadro (se guardan 16 cuadros de lugares), y la lista que ve el shader
// se arma con el lugar de AHORA: en Present y otra vez justo antes de ejecutar la primera lista del cuadro (BodyShirtRefresh). Con el lugar anterior de
// los que se movieron, por si el dibujo va un cuadro corrido. Lo que no es de ningun nodo va como antes. 884 (ini): x 1 = como antes (para comparar)
static const int kShHist = 16;   // mas que kShStages + 2
struct ShNode { void* node = nullptr; bool has = false; float type = 0; int miss = 0, lmiss = 0; float a[kShHist][3] = {}, b[kShHist][3] = {}; int fa[kShHist] = {}, fb[kShHist] = {}; float last[3] = {}, prev[3] = {}; bool okL = false, okP = false; };
static ShNode s_shNode[kCharSlots];
static int s_shNo = 16, s_shF[kShStages] = {}, s_shOff[5] = {}, s_shMatched = 0, s_shLoose = 0;   // s_shOff: con que cuadro coincidio cada lectura (registro)
static float s_shU[kShMax][4]; static int s_shUn = 0; static DWORD s_shTid = 0; static bool s_shFresh = false;
static bool ShOld() { return kParamCount > 884 && g_cfg.live[884][0] > 0.5f; }
static float ShDepth(const float p[3], bool* on) {   // distancia a la camara (w) del pecho y si esta en pantalla
    float c[4]; for (int j = 0; j < 4; j++) c[j] = g_camPV[4 * j].load(std::memory_order_relaxed) * p[0] + g_camPV[4 * j + 1].load(std::memory_order_relaxed) * (p[1] + 1.2f) + g_camPV[4 * j + 2].load(std::memory_order_relaxed) * p[2] + g_camPV[4 * j + 3].load(std::memory_order_relaxed);
    *on = c[3] > 0.3f && c[3] < 80.0f && fabsf(c[0]) < c[3] * 0.95f && fabsf(c[1]) < c[3] * 0.95f; return c[3];
}
static void ShSample(bool exec) {
    static CharInfo ci[kCharSlots]; static bool alive[kCharSlots]; CharSnapshot(ci, alive);
    const int h = s_shNo % kShHist;
    for (int i = 0; i < kCharSlots; i++) {
        ShNode& S = s_shNode[i]; void* nd = alive[i] ? ci[i].node : nullptr;
        if (S.node != nd) { S = ShNode(); S.node = nd; }
        if (!nd) continue;
        float p[3]; if (!CharNodeWorldPos(nd, p)) { S.okL = S.okP = false; continue; }
        memcpy(exec ? S.b[h] : S.a[h], p, 12); (exec ? S.fb : S.fa)[h] = s_shNo;
        const float dx = p[0] - S.last[0], dy = p[1] - S.last[1], dz = p[2] - S.last[2];
        if (S.okL && dx * dx + dy * dy + dz * dz > 1e-4f) { memcpy(S.prev, S.last, 12); S.okP = true; } else if (!exec) S.okP = false;
        memcpy(S.last, p, 12); S.okL = true;
    }
}
// una lectura (lugares de los dibujos cerrados en el cuadro F): de que personaje es cada una
static void ShAssign(const float (*L)[4], int n, int F) {
    bool seen[kCharSlots] = {}, lng[kCharSlots] = {}, was[kCharSlots]; s_shUn = 0;
    for (int i = 0; i < kCharSlots; i++) was[i] = s_shNode[i].has && fmodf(s_shNode[i].type, 1.0f) > 0.125f; s_shMatched = s_shLoose = 0;
    for (int k = 0; k < n; k++) {
        int best = -1, off = 0; float bd = 0.09f;
        for (int i = 0; i < kCharSlots; i++) { ShNode& S = s_shNode[i]; if (!S.node) continue;
            for (int o = -2; o <= 2; o++) { const int f = F + o, h = ((f % kShHist) + kShHist) % kShHist;
                for (int e = 0; e < 2; e++) { if ((e ? S.fb : S.fa)[h] != f) continue; const float* p = e ? S.b[h] : S.a[h];
                    const float dx = p[0] - L[k][0], dz = p[2] - L[k][2], d = dx * dx + dz * dz; if (fabsf(p[1] - L[k][1]) < 1.0f && d < bd) { bd = d; best = i; off = o; } } } }
        if (best < 0) { s_shLoose++; if (s_shUn < (int)kShMax) memcpy(s_shU[s_shUn++], L[k], 16); continue; }
        ShNode& S = s_shNode[best]; s_shMatched++; if (S.okP) s_shOff[off + 2]++;   // solo cuentan los que se mueven: quietos coinciden con cualquiera
        if (!seen[best]) S.type = L[k][3]; else if (fmodf(L[k][3], 1.0f) > 0.125f && fmodf(S.type, 1.0f) < 0.125f) S.type += 0.25f;
        S.has = true; S.miss = 0; seen[best] = true; if (fmodf(L[k][3], 1.0f) > 0.125f) lng[best] = true;
    }
    // la manga larga (la interior del arquero es otro dibujo) no se olvida porque falte en una lectura: hacen falta 10 seguidas sin ella
    for (int i = 0; i < kCharSlots; i++) { ShNode& S = s_shNode[i]; if (!seen[i]) continue; if (lng[i]) S.lmiss = 0; else if (was[i] && ++S.lmiss < 10) S.type += 0.25f; else S.lmiss = 0; }
    // se saco la remera (festejo): 10 lecturas en pantalla sin ninguna. Fuera de pantalla se recuerda: al volver ya esta en la lista
    for (int i = 0; i < kCharSlots; i++) { ShNode& S = s_shNode[i]; if (!S.has || seen[i] || !S.okL) continue; bool on; ShDepth(S.last, &on); if (on && ++S.miss >= 10) { S.has = false; S.miss = 0; } }
}
static bool ShBuild() {   // la lista del shader con los lugares de ahora
    struct E { float k; int i; } e[kCharSlots]; int ne = 0;
    for (int i = 0; i < kCharSlots; i++) { ShNode& S = s_shNode[i]; if (!S.node || !S.has || !S.okL) continue; bool on; const float w = ShDepth(S.last, &on); e[ne++] = { on ? w : 1000.0f + fabsf(w), i }; }
    if (!ne && !s_shUn) return false;
    std::sort(e, e + ne, [](const E& x, const E& y) { return x.k < y.k; });
    float* O = s_shList + 4; int n = 0;
    auto put = [&](const float* p, float t) { if (n >= (int)kShMax) return; O[4 * n] = p[0]; O[4 * n + 1] = p[1]; O[4 * n + 2] = p[2]; O[4 * n + 3] = t; n++; };
    for (int k = 0; k < s_shUn && k < 8; k++) put(s_shU[k], s_shU[k][3]);   // sin nodo (menus): los mas cercanos primero
    ne = (std::min)(ne, 32);   // los 32 mas cerca, como siempre; el lugar anterior solo de los que saltaron mas de 15 cm (corriendo no llega: no cuesta nada)
    for (int k = 0; k < ne; k++) put(s_shNode[e[k].i].last, s_shNode[e[k].i].type);
    for (int k = 0; k < ne; k++) { const ShNode& S = s_shNode[e[k].i]; const float dx = S.last[0] - S.prev[0], dz = S.last[2] - S.prev[2]; if (S.okP && dx * dx + dz * dz > 0.0225f) put(S.prev, S.type); }
    for (int k = 8; k < s_shUn; k++) put(s_shU[k], s_shU[k][3]);
    s_shList[0] = (float)n; s_shList[1] = 1.0f; return true;
}
static void ShUpload() { D3D11_BOX bx = { (kNeed + 1) * 4, 0, 0, (kNeed + 1 + kShTail) * 4, 1, 1 }; g_dev.imm->UpdateSubresource(s_map, 0, &bx, s_shList, 0, 0); }
void BodyShirtRefresh() {   // hooks.cpp: contexto inmediato, antes de ejecutar cada lista; hace algo una vez por cuadro
    if (!s_shFresh || s_shList[1] < 0.5f || !s_map || GetCurrentThreadId() != s_shTid) return;
    s_shFresh = false; ShSample(true); if (ShBuild()) ShUpload();
}
// (31/10 b) en Present: cierra el cuadro de las camisetas y lee el de hace 2 (sin esperar a la GPU)
static void TorsoShirtPresent() {
    KitClsPresent();
    if (!s_map || !s_shStage[0]) return;
    const int w = s_shW.load();
    const int raw = s_shCount.exchange(0);   // (28/11) puede pasar el tope (se cuentan aunque no entren)
    s_shN[w] = (std::min)(raw, (int)kShDraws); s_shF[w] = s_shNo; s_shTid = GetCurrentThreadId();
    const bool byNode = ShirtListOn() && !ShOld(); if (byNode) ShSample(false);   // (24/12 vcc50i) donde esta cada personaje en este cuadro
    // (24/12 vcc50i) registro de Agustin (repeticion a 7-15 cuadros por segundo): 350 lecturas perdidas de unas 420. Se probaba una sola vez, a los 2
    // cuadros, y si la placa no habia terminado se tiraba: la lista quedaba vieja y volvia el brazo aun caminando. Ahora se prueba de la mas nueva (2
    // cuadros) a la mas vieja (kShStages - 1) y vale la primera terminada; las que siguen en la placa quedan para el cuadro que viene
    const int nw = (w + 1) % kShStages; int rd = (w + kShStages - 2) % kShStages; D3D11_MAPPED_SUBRESOURCE m{}; HRESULT hr = E_FAIL;
    if (ShirtListOn()) for (int age = 2; age <= (byNode ? (int)kShStages - 1 : 2); age++) {
        const int q = (w + kShStages - age) % kShStages; if (s_shN[q] < 0) continue;
        if (SUCCEEDED(hr = g_dev.imm->Map(s_shStage[q], 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m))) {
            rd = q; for (int o = age + 1; o < (int)kShStages; o++) s_shN[(w + kShStages - o) % kShStages] = -1;   // las mas viejas ya no aportan
            break; }
    }
    const int pn = s_shN[rd];
    bool changed = false; int got = -1;   // (28/11) personajes leidos en este cuadro (-1 = sin lectura)
    if (!ShirtListOn()) { if (s_shList[1] != 0.0f) { s_shList[0] = s_shList[1] = 0.0f; changed = true; } s_shAge = 1000; }
    else if (pn >= 0) {
        if (SUCCEEDED(hr)) {
            static float L[kShCand][4], D[kShCand]; int n = 0;
            static float X[128][3]; int nx = 0;   // (23/12 vcc50i) dibujos con + 16 (camiseta interior larga, los anota hooks.cpp): no crean entrada, solo marcan manga larga en la que ya existe
            for (int i = 0; i < pn; i++) {
                const float* q = (const float*)((const uint8_t*)m.pData + i * kShSlot);
                const float d[3] = { q[19] - q[3], q[23] - q[7], q[27] - q[11] };   // traslacion de m_viewWorld - traslacion de m_view (vista)
                const float o[3] = { q[0] * d[0] + q[4] * d[1] + q[8] * d[2], q[1] * d[0] + q[5] * d[1] + q[9] * d[2], q[2] * d[0] + q[6] * d[1] + q[10] * d[2] };
                if (!(fabsf(o[0]) < 200.0f && fabsf(o[1]) < 20.0f && fabsf(o[2]) < 200.0f)) continue;   // NaN o basura
                const float r0 = q[0] * q[0] + q[1] * q[1] + q[2] * q[2];
                if (!(r0 > 0.5f && r0 < 2.0f)) continue;   // sin rotacion de vista valida
                if (s_shKind[rd][i] & 16) {   // sin repetidos (la interior se dibuja varias veces por cuadro: G-buffer, sombras)
                    bool rep = false; for (int k = 0; k < nx && !rep; k++) rep = fabsf(X[k][0] - o[0]) < 0.05f && fabsf(X[k][1] - o[1]) < 0.05f && fabsf(X[k][2] - o[2]) < 0.05f;
                    if (!rep && nx < 128) { X[nx][0] = o[0]; X[nx][1] = o[1]; X[nx][2] = o[2]; nx++; }
                    continue; }
                bool dup = false;
                for (int k = 0; k < n; k++) if (fabsf(L[k][0] - o[0]) < 0.05f && fabsf(L[k][1] - o[1]) < 0.05f && fabsf(L[k][2] - o[2]) < 0.05f) {
                    dup = true; if ((s_shKind[rd][i] & 4) && L[k][3] < 3.5f) L[k][3] += 4.0f;
                    if ((s_shKind[rd][i] & 8) && fmodf(L[k][3], 1.0f) < 0.125f) L[k][3] += 0.25f;   // (23/12 vcc50i) alguna parte es manga larga: + 0.25 (PesArmSleeveHide)
                    break; }   // (01/11) alguna parte ajustada: el personaje lleva ajustada
                if (dup || n >= (int)kShCand) continue;
                L[n][0] = o[0]; L[n][1] = o[1]; L[n][2] = o[2]; L[n][3] = (float)(s_shKind[rd][i] & 7) + ((s_shKind[rd][i] & 8) ? 0.25f : 0.0f);
                D[n] = q[19] * q[19] + q[23] * q[23] + q[27] * q[27];   // (28/11) distancia a la camara al cuadrado (traslacion de m_viewWorld)
                n++;
            }
            g_dev.imm->Unmap(s_shStage[rd], 0);
            s_shN[rd] = -1;
            for (int j = 0; j < nx; j++) for (int k = 0; k < n; k++)
                if (fabsf(L[k][0] - X[j][0]) < 0.05f && fabsf(L[k][1] - X[j][1]) < 0.05f && fabsf(L[k][2] - X[j][2]) < 0.05f) { if (fmodf(L[k][3], 1.0f) < 0.125f) L[k][3] += 0.25f; break; }
            const int found = n;
            if (n > (int)kShMax) {   // (28/11) quedan los 32 mas cerca de la camara (orden por seleccion: n <= 128)
                for (int a = 0; a < (int)kShMax; a++) {
                    int b = a; for (int k = a + 1; k < n; k++) if (D[k] < D[b]) b = k;
                    if (b != a) { float t[4]; memcpy(t, L[a], 16); memcpy(L[a], L[b], 16); memcpy(L[b], t, 16); std::swap(D[a], D[b]); }
                }
                n = (int)kShMax;
            }
            got = n;
            { static int nfull = 0; if ((found > (int)kShMax || pn >= (int)kShDraws) && nfull++ < 10) Log("torso bajo la camiseta: %d personajes con camiseta en %d dibujos (tope %u personajes / %u dibujos: quedan los mas cerca de la camara)", found, pn, kShMax, kShDraws); }
            if (n > 0) {
                if (byNode) ShAssign(L, n, s_shF[rd]);
                s_shList[0] = (float)n; s_shList[1] = 1.0f; memcpy(s_shList + 4, L, n * 16); s_shAge = 0; changed = true;
                const double t = Now();
                if (t > s_shLog) {
                    s_shLog = t + 30.0; char line[900]; int ln = 0; line[0] = 0;
                    for (int k = 0; k < n && ln < 820; k++) ln += snprintf(line + ln, sizeof line - ln, " (%.1f, %.2f, %.1f)%s%s", L[k][0], L[k][1], L[k][2], fmodf(L[k][3], 4.0f) > 1.5f ? " c7ae" : fmodf(L[k][3], 4.0f) > 0.5f ? " a41e" : "", L[k][3] > 3.5f ? " ajustada" : ""), ln += (fmodf(L[k][3], 1.0f) > 0.125f && ln < 820) ? snprintf(line + ln, sizeof line - ln, " MANGA LARGA") : 0;
                    // (16/11) el short y las medias usan el mismo PS que la camiseta: un jugador sin remera figura "con camiseta".
                    // Se anotan los indices de los primeros dibujos para elegir como separarlos
                    char idx[400]; int li = 0; idx[0] = 0;
                    for (int i = 0; i < pn && i < 24 && li < 380; i++) li += snprintf(idx + li, sizeof idx - li, " %u", s_shIdx[rd][i]);
                    int nl = 0; for (int k = 0; k < n; k++) if (fmodf(L[k][3], 1.0f) > 0.125f) nl++;
                    if (byNode) { Log("camisetas por personaje: %d lecturas asignadas a su personaje, %d sueltas; con el cuadro -2 / -1 / 0 / +1 / +2: %d %d %d %d %d (solo los que se mueven)", s_shMatched, s_shLoose, s_shOff[0], s_shOff[1], s_shOff[2], s_shOff[3], s_shOff[4]); memset(s_shOff, 0, sizeof s_shOff); }
                    Log("torso bajo la camiseta: %d personajes con camiseta (de %d encontrados en %d dibujos, %d cuadros sin lectura), %d con MANGA LARGA (fila 879 %s, %d dibujos de manga larga desde el ultimo aviso):%s | indices:%s", n, found, pn, s_shMiss, nl, SleeveHideOn() ? "prendida: su brazo no se dibuja" : "apagada", s_longSeen.exchange(0), line, idx); s_shMiss = 0;
                }
            } else if (++s_shAge == 30) { s_shList[0] = 0.0f; s_shList[1] = 0.0f; changed = true; s_shUn = 0; for (ShNode& S : s_shNode) S.has = false; }   // 30 cuadros sin camisetas: vale la fila 320.z
        } else { if (!byNode) s_shN[rd] = -1; s_shMiss++; }   // ningun cuadro terminado todavia: la lista sigue (y con x884 = 0 el personaje ya tiene su lugar de ahora)
    }
    // (28/11) diagnostico: en los 24 cuadros tras cada corte de camara (hasta 30 cortes) que lista quedo: personajes / dibujos
    // leidos, '-' = cuadro sin lectura (la GPU no termino: queda la lista anterior). Para ver si la piel asoma por la camiseta al
    // cambiar de plano porque el personaje falta en la lista
    {
        static int cutSeen = -1, cutLogs = 0, cutPos = 0; static char cutLine[600];
        const int cf = CamLastCutFrame(), age = PresentNo() - cf;
        if (cf != cutSeen && age >= 0 && age < 4 && cutLogs < 30) { cutSeen = cf; cutPos = snprintf(cutLine, sizeof cutLine, "torso bajo la camiseta tras el corte del cuadro %d (personajes/dibujos por cuadro):", cf); }
        if (cf == cutSeen && cutPos > 0 && cutPos < (int)sizeof cutLine - 24) {
            cutPos += got >= 0 ? snprintf(cutLine + cutPos, sizeof cutLine - cutPos, " %d/%d", got, pn)
                                                                   : snprintf(cutLine + cutPos, sizeof cutLine - cutPos, " -");
            if (age >= 24) { Log("%s", cutLine); cutPos = 0; cutLogs++; }
        }
    }
    s_shN[nw] = -1; s_shW.store(nw);
    if (byNode && s_shList[1] > 0.5f && ShBuild()) changed = true;   // tambien en los cuadros sin lectura: el personaje se movio
    s_shFresh = byNode; s_shNo++;
    if (changed) ShUpload();
}

void BodyPresent() {
    if (!g_dev.dev || !g_dev.imm || s_failed) return;
    if (!s_ready.load(std::memory_order_acquire)) {
        if (g_dev.dev != s_dev && s_dev) return;   // otro dispositivo: no se mezcla
        std::lock_guard<std::mutex> lk(s_mx);
        if (!CreateResources()) return;
        s_ready.store(true, std::memory_order_release);
    }
    if (g_dev.dev != s_dev) return;
    TorsoShirtPresent();   // (31/10 b) camiseta por jugador
    const int frame = PresentNo();   // el numero que la DLL sube en este Present (fila 257): el que vera el simulador
    std::vector<BodyMesh*> dead;
    std::vector<Rec> recs;
    {
        std::lock_guard<std::mutex> lk(s_mx);
        recs.swap(s_execRecs);
        // mallas nuevas: hasta 3 pasos por cuadro (cada malla tarda 3 cuadros: indices, vertices, subida)
        int steps = 0;
        s_curFrame = frame;
        for (size_t i = 0; i < s_pending.size() && steps < 3;) {
            BodyMesh* m = s_pending[i];
            if (m->retryFrame > frame) { i++; continue; }   // (02/12) esperando lugar en la copia propia
            StepMesh(g_dev.imm, m); steps++;
            if (m->state >= 3) s_pending.erase(s_pending.begin() + i); else i++;
        }
        // mallas que no se dibujan hace 30 s: se sueltan (el juego cambio de modelos)
        // (02/12) con la copia llena: las que no se dibujan hace 4 s (120 cuadros)
        const int idleMax = s_staticFull ? 120 : 1800;
        if ((frame & 63) == 0 || s_staticFull) for (auto it = s_meshes.begin(); it != s_meshes.end();) {
            BodyMesh* m = it->second;
            if (frame - m->lastFrame > idleMax && m->state >= 3) {
                if (m->state == 3) FreeStatic(m->sBase, m->nv);
                ReleaseMesh(m); dead.push_back(m); it = s_meshes.erase(it);
            } else ++it;
        }
        s_staticFull = false;
    }
    for (auto* m : dead) delete m;
    s_logFrames++;
    bool ran = false;
    if (!recs.empty() && s_csSkin && s_csAssign && (g_cfg.live[256][0] > 0.5f || Measuring())) ran = RunBatch(g_dev.imm, recs, frame);
    if (s_measState == 1 && frame >= s_measFrame + 2) ReadMeasure(g_dev.imm);
    // resumen del lote (personajes encontrados y donde estan): copia cada 20 s, lectura 2 cuadros despues
    if (s_diagState == 1 && s_diagStage && frame >= s_diagFrame + 2) {
        D3D11_MAPPED_SUBRESOURCE mp;
        HRESULT hr = g_dev.imm->Map(s_diagStage, 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &mp);
        if (SUCCEEDED(hr)) {
            uint32_t q[kDiag]; memcpy(q, mp.pData, sizeof(q)); g_dev.imm->Unmap(s_diagStage, 0);
            s_diagState = 0;
            if (q[1] > 0) {
                char l[900]; int k = snprintf(l, sizeof l, "cuerpo (lote del cuadro %u): %u dibujos de piel -> %u personajes, %u repetidos (otra pasada), %u sin tabla", q[0], q[1], q[2], q[3], q[4]);
                for (UINT c = 0; c < 8 && c < q[2] && k < (int)sizeof l - 80; c++) {
                    float w[3]; memcpy(w, &q[16 + 4 * c], 12);
                    k += snprintf(l + k, sizeof l - k, "%s(%.2f, %.2f, %.2f) %u partes", c ? "; " : "; personajes en ", w[0], w[1], w[2], q[19 + 4 * c]);
                }
                Log("%s", l);
            }
        } else if (hr != DXGI_ERROR_WAS_STILL_DRAWING) s_diagState = 0;
    }
    // instancias del simulador copiadas en el cuadro anterior: se dejan de copiar y se leen 2 cuadros despues
    if (s_instState == 1 && frame >= s_instFrame + 1) { g_bodyDiagArmed = false; s_instState = 2; }
    if (s_instState == 2 && frame >= s_instFrame + 3) { if (s_instN) ReadInstances(g_dev.imm); s_instState = 0; }
    static double nextLog = 0; const double t = Now();
    if (t > nextLog && (ran || s_logBatches > 0 || frame - s_simSeen.load() < 300)) {
        nextLog = t + 20.0;
        if (Measuring()) s_measWant = true;
        if (s_instState == 0 && frame - s_simSeen.load() < 300) { s_instN = 0; s_instFrame = frame; s_instState = 1; g_bodyDiagArmed = true; }
        if (ran && s_diagStage && s_diagState == 0) { g_dev.imm->CopyResource(s_diagStage, s_diag); s_diagState = 1; s_diagFrame = frame; }
        int ready = 0, rej = 0, pend = 0, shirts = 0;
        { std::lock_guard<std::mutex> lk(s_mx); for (auto& kv : s_meshes) { if (kv.second->state == 3) { ready++; shirts += kv.second->kind; } else if (kv.second->state == 4) rej++; else pend++; } }
        if (Measuring()) Log("cuerpo: %d camisetas listas para medir", shirts);
        Log("cuerpo: %d mallas de piel listas (%d descartadas, %d en camino); por cuadro %.1f dibujos de piel, %.0f vertices (%d lotes en %d cuadros)%s%s%s%s",
            ready, rej, pend, s_logBatches ? s_logRecs / (float)s_logBatches : 0.0f, s_logBatches ? s_logVerts / (float)s_logBatches : 0.0f, s_logBatches, s_logFrames,
            s_dropRec ? " (mas de 512 dibujos: se saltearon)" : "", s_dropRing ? " (mas de 1 M de vertices: se saltearon)" : "",
            s_skipWin.load() ? " (dibujos con constantes incompletas)" : "", s_dropList ? " (listas de comandos sin ejecutar)" : "");
        s_logRecs = s_logFrames = s_logVerts = s_logBatches = 0; s_dropRec = s_dropRing = s_dropList = 0; s_skipWin = 0;
    }
}

} // namespace fx
