// PES21 FX (19/12 kwjiz1) - PUENTE DX12, PRUEBA 1: SOMBRA DEL SOL CON TRAZADO DE RAYOS
// Agustin (19/12): "dale una prueba pequena" del puente DX12. El juego sigue en DX11; la DLL abre al lado un dispositivo D3D12 en la
// MISMA placa y comparte con el D3D11 del juego tres recursos y una cerca (fence):
//   - geometria (D3D12 -> D3D11; desde el 19/12 b es una TEXTURA RGBA32F: el D3D11 no abre buffers de D3D12): bytes 0..511 = copia del b2 de la pasada del sol (m_projectionView), despues los triangulos
//     en el MUNDO de la pasada de sombras de los jugadores cercanos (hooks.cpp RtShadowCapture: salida de vertices del VS del juego)
//   - profundidad R32F: la pasada del sol de la DLL copia ahi la profundidad del juego (pes_rt_depth_ps)
//   - mascara R8: visibilidad del sol 0..1 que escribe el shader de rayos (src/rt/pes_rtshadow_cs.hlsl) y leen las 5 pasadas del sol (t64)
// Por cuadro: escena de rayos nueva (BLAS de construccion rapida + TLAS de 1 instancia identidad) y un rayo por pixel hacia el disco del sol.
// Sincronizacion: D3D11 Signal(v) -> D3D12 Wait(v), trazado, Signal(v+1) -> D3D11 Wait(v+1).
//   Modo 1 (mismo cuadro): si la pasada del sol llega en el contexto inmediato se traza ahi mismo, antes del dibujo.
//   Modo 2 (cuadro anterior): si llega en un contexto diferido (no puede esperar a la cerca) se copian los datos en la pasada del sol y se
//   traza en el Present; la mascara se usa en el cuadro siguiente (la sombra va un cuadro atrasada).
// Pensado para la RTX 4060 de 8 GB de Agustin: tope de 200 000 triangulos, 1 rayo por pixel (w800 hasta 4), ~60-70 MB de VRAM a 1080p (estimado: geometria 3 x 9.6 MB, escena de rayos ~25 MB, profundidad + mascara 10 MB); si algo falla
// (sin DXR 1.1, sin dxc, error de D3D12) se apaga sola para toda la sesion y lo dice el log. Apagada por defecto (x800 = 0).
//   800 (ini): x = 1 prende, y fuerza 0 = 1, z = 1 vista de prueba (solo los rayos), w rayos por pixel 0 = 1, max 4
//   801 (DLL): x = 1 mascara valida, y modo (1 / 2), z ms de GPU del trazado (promedio), w miles de triangulos del ultimo cuadro
#include "core.h"
#include <d3d11_4.h>
#include <d3d12.h>
#include <dxgi1_4.h>
#include <atomic>
#include <mutex>
#include <cmath>
#include <cstring>
#include <algorithm>
#include <vector>
#ifdef PES_HAVE_RTCS
#include "rtshadow_cs.h"
#endif

namespace fx {

static const int kRowUser = 800, kRowInfo = 801;
static const UINT kSceneBytes = 512;                 // copia del b2 de la pasada del sol al principio del buffer de geometria
static const UINT kMaxVerts = 600000;                // 200 000 triangulos (los 4 jugadores mas cercanos con cuerpo, ropa y botines)
static const UINT kStride = 16;                      // SV_Position float4
static const float kSunConeTan = 0.0047f;            // radio angular del sol 0.27 grados

struct RtConst { float sun[3]; float coneTan; UINT dim[2]; UINT frame; UINT rays; float maxDist; float biasN; float biasT; float maxView; };

// ---- estado D3D12 (lo usa solo el hilo de dibujo del juego: la pasada del sol en el inmediato o el Present)
static std::atomic<bool> s_failed{false};
static bool s_triedInit = false, s_ready = false;
static HMODULE s_d12dll = nullptr;
static ID3D12Device5* s_d12 = nullptr;
static ID3D12CommandQueue* s_q = nullptr;
static ID3D12CommandAllocator* s_alloc[2] = {};
static UINT64 s_allocFv[2] = {};
static int s_allocIx = 0;
static ID3D12GraphicsCommandList4* s_list = nullptr;
static ID3D12Fence* s_fence12 = nullptr;
static ID3D11Fence* s_fence11 = nullptr;
static UINT64 s_fv = 0;
static ID3D12RootSignature* s_rootSig = nullptr;
static ID3D12PipelineState* s_pso = nullptr;
static ID3D12DescriptorHeap* s_heap = nullptr;
static UINT s_descInc = 0;
// (19/12 b) el D3D11 del juego NO abre buffers creados en D3D12 (0x80070057): la geometria cruza como textura RGBA32F compartida
// (pes_rt_pack_cs la llena en D3D11) y el D3D12 la copia a su propio buffer s_geo12 (vertices del BLAS + b2 para el shader de rayos)
static const UINT kGeoW = 4096, kGeoRows = (kSceneBytes / 16 + kMaxVerts + kGeoW - 1) / kGeoW;
static ID3D12Resource* s_geo12 = nullptr;
static ID3D12Resource* s_geoTex12 = nullptr; static ID3D11Texture2D* s_geoTex11 = nullptr; static ID3D11UnorderedAccessView* s_geoUAV = nullptr;
static ID3D11ComputeShader* s_packCS = nullptr; static ID3D11Buffer* s_packCB = nullptr; static ID3D11ShaderResourceView* s_soSRV = nullptr;
static ID3D12Resource* s_blas = nullptr; static ID3D12Resource* s_blasScratch = nullptr;
static ID3D12Resource* s_tlas = nullptr; static ID3D12Resource* s_tlasScratch = nullptr;
static ID3D12Resource* s_inst = nullptr;
static ID3D12QueryHeap* s_qheap = nullptr; static ID3D12Resource* s_qread = nullptr; static UINT64 s_tsFreq = 0;
// ---- pantalla (se rehace si cambia el tamano)
static UINT s_w = 0, s_h = 0;
static ID3D12Resource* s_depth12 = nullptr; static ID3D11Texture2D* s_depth11 = nullptr; static ID3D11RenderTargetView* s_depthRTV = nullptr;
static ID3D12Resource* s_mask12 = nullptr; static ID3D11Texture2D* s_mask11 = nullptr; static ID3D11ShaderResourceView* s_maskSRV = nullptr;
// ---- D3D11 propio
static ID3D11Buffer* s_so = nullptr;        // destino de la salida de vertices (kMaxVerts x 16)
static ID3D11Buffer* s_nan = nullptr;       // lo mismo lleno de NaN: triangulos inactivos para los rayos (se copia sobre s_so en cada Present)
static ID3D11Buffer* s_capCB = nullptr;     // b2 de la captura: m_projectionView = m_projection = m_view = identidad
static ID3D11VertexShader* s_fsVS = nullptr; static ID3D11PixelShader* s_depthPS = nullptr;
static ID3D11ShaderResourceView* s_neutral = nullptr;   // 1x1 blanca: t64 cuando no hubo trazado
static ID3D11RasterizerState* s_rs = nullptr; static ID3D11DepthStencilState* s_dss = nullptr; static ID3D11BlendState* s_bs = nullptr;
// ---- por cuadro
static std::atomic<UINT> s_soNext{0};       // vertices ya repartidos en s_so este cuadro
static std::atomic<UINT> s_soLastFrame{0};  // total del cuadro anterior (piso de la cuenta de triangulos)
static std::atomic<int> s_overflow{0}, s_skip[4];
static std::atomic<int> s_sunFrame{-1};     // cuadro en el que ya se hizo lo de la pasada del sol
static std::atomic<int> s_pendingFrame{-1}; // modo 2: datos copiados en la pasada del sol, falta trazar en el Present
static std::atomic<UINT> s_pendingVerts{0};
static std::atomic<bool> s_maskValid{false};
static int s_mode = 0, s_maskFrame = -100;
static float s_sunW[3] = { 0, 1, 0 }; static bool s_sunOk = false;
static double s_msAcc = 0; static int s_msN = 0; static float s_msAvg = 0; static int s_runs = 0, s_runsLog = 0; static double s_logT = 0;
static UINT s_lastTris = 0;

static bool On() { return g_cfg.live[kRowUser][0] > 0.5f && !s_failed.load(std::memory_order_relaxed); }
static void Fail(const char* what, HRESULT hr) {
    if (!s_failed.exchange(true)) Log("rayos: APAGADO para esta sesion: %s (0x%08x)", what, (unsigned)hr);
    s_maskValid = false; s_ready = false;
}
template<class T> static void SafeRel(T*& p) { if (p) { p->Release(); p = nullptr; } }

static ID3D12Resource* MakeBuffer(UINT64 size, D3D12_HEAP_TYPE heap, D3D12_RESOURCE_STATES st, D3D12_RESOURCE_FLAGS fl, D3D12_HEAP_FLAGS hf = D3D12_HEAP_FLAG_NONE) {
    D3D12_HEAP_PROPERTIES hp{}; hp.Type = heap;
    D3D12_RESOURCE_DESC rd{}; rd.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER; rd.Width = size; rd.Height = 1; rd.DepthOrArraySize = 1; rd.MipLevels = 1;
    rd.SampleDesc.Count = 1; rd.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR; rd.Flags = fl;
    ID3D12Resource* r = nullptr;
    HRESULT hr = s_d12->CreateCommittedResource(&hp, hf, &rd, st, nullptr, __uuidof(ID3D12Resource), (void**)&r);
    return SUCCEEDED(hr) ? r : nullptr;
}
// recurso D3D12 compartido -> abierto en el D3D11 del juego
template<class T11> static bool Share(ID3D12Resource* r, T11** out) {
    HANDLE h = nullptr;
    HRESULT hr = s_d12->CreateSharedHandle(r, nullptr, GENERIC_ALL, nullptr, &h);
    if (FAILED(hr) || !h) { Log("rayos: CreateSharedHandle fallo (0x%08x)", (unsigned)hr); return false; }
    ID3D11Device1* d1 = nullptr;
    hr = g_dev.dev->QueryInterface(__uuidof(ID3D11Device1), (void**)&d1);
    if (SUCCEEDED(hr) && d1) { hr = d1->OpenSharedResource1(h, __uuidof(T11), (void**)out); d1->Release(); }
    CloseHandle(h);
    if (FAILED(hr) || !*out) { Log("rayos: el D3D11 del juego no pudo abrir el recurso compartido (0x%08x)", (unsigned)hr); return false; }
    return true;
}
// (21/12) compartir AL REVES. En la PC de Agustin el D3D11 del juego no abre NINGUN recurso creado en D3D12 (buffer el 19/12, textura
// el 20/12: 0x80070057 las dos veces; la cerca compartida si abre). Ahora la textura la crea el D3D11 (SHARED_NTHANDLE | SHARED) y el
// D3D12 la abre con OpenSharedHandle, el camino que usan D3D11On12 y los capturadores. Si el D3D12 la abre sin acceso simultaneo, la
// mascara (UAV en D3D12) lleva barreras explicitas COMMON <-> UNORDERED_ACCESS alrededor del Dispatch (s_maskBar).
static bool s_maskBar = false;
static bool Shared11(const D3D11_TEXTURE2D_DESC& d0, ID3D11Texture2D** out11, ID3D12Resource** out12, const char* what, bool* sim) {
    D3D11_TEXTURE2D_DESC d = d0; d.MiscFlags |= D3D11_RESOURCE_MISC_SHARED_NTHANDLE | D3D11_RESOURCE_MISC_SHARED;
    HRESULT hr = g_dev.dev->CreateTexture2D(&d, nullptr, out11);
    if (FAILED(hr) || !*out11) { Log("rayos: %s: el D3D11 no pudo crear la textura compartida (0x%08x)", what, (unsigned)hr); return false; }
    IDXGIResource1* r1 = nullptr; HANDLE h = nullptr;
    hr = (*out11)->QueryInterface(__uuidof(IDXGIResource1), (void**)&r1);
    if (SUCCEEDED(hr) && r1) { hr = r1->CreateSharedHandle(nullptr, DXGI_SHARED_RESOURCE_READ | DXGI_SHARED_RESOURCE_WRITE, nullptr, &h); r1->Release(); }
    if (FAILED(hr) || !h) { Log("rayos: %s: el D3D11 no pudo dar el handle compartido (0x%08x)", what, (unsigned)hr); SafeRel(*out11); return false; }
    hr = s_d12->OpenSharedHandle(h, __uuidof(ID3D12Resource), (void**)out12);
    CloseHandle(h);
    if (FAILED(hr) || !*out12) { Log("rayos: %s: el D3D12 no pudo abrir la textura del D3D11 (0x%08x)", what, (unsigned)hr); SafeRel(*out11); return false; }
    const D3D12_RESOURCE_DESC rd = (*out12)->GetDesc();
    const bool s = (rd.Flags & D3D12_RESOURCE_FLAG_ALLOW_SIMULTANEOUS_ACCESS) != 0; if (sim) *sim = s;
    Log("rayos: %s compartida al reves (la crea el D3D11, la abre el D3D12): %ux%u, acceso simultaneo %s, flags 0x%x", what, (unsigned)rd.Width, rd.Height, s ? "si" : "NO", (unsigned)rd.Flags);
    return true;
}

static bool InitD3D12() {
#ifndef PES_HAVE_RTCS
    Fail("la DLL se armo sin el shader de rayos (no habia dxc)", E_NOTIMPL); return false;
#else
    if (!g_dev.dev || !g_dev.imm) return false;
    HRESULT hr;
    // misma placa que el juego
    IDXGIDevice* xd = nullptr; IDXGIAdapter* ad = nullptr;
    hr = g_dev.dev->QueryInterface(__uuidof(IDXGIDevice), (void**)&xd);
    if (SUCCEEDED(hr) && xd) { hr = xd->GetAdapter(&ad); xd->Release(); }
    if (FAILED(hr) || !ad) { Fail("no se encontro la placa del juego", hr); return false; }
    DXGI_ADAPTER_DESC adesc{}; ad->GetDesc(&adesc);
    s_d12dll = LoadLibraryW(L"d3d12.dll");
    typedef HRESULT (WINAPI *PfnCreate)(IUnknown*, D3D_FEATURE_LEVEL, REFIID, void**);
    typedef HRESULT (WINAPI *PfnSerialize)(const D3D12_ROOT_SIGNATURE_DESC*, D3D_ROOT_SIGNATURE_VERSION, ID3DBlob**, ID3DBlob**);
    PfnCreate pCreate = s_d12dll ? (PfnCreate)GetProcAddress(s_d12dll, "D3D12CreateDevice") : nullptr;
    PfnSerialize pSerialize = s_d12dll ? (PfnSerialize)GetProcAddress(s_d12dll, "D3D12SerializeRootSignature") : nullptr;
    if (!pCreate || !pSerialize) { ad->Release(); Fail("no hay d3d12.dll", E_FAIL); return false; }
    hr = pCreate(ad, D3D_FEATURE_LEVEL_12_0, __uuidof(ID3D12Device5), (void**)&s_d12);
    ad->Release();
    if (FAILED(hr) || !s_d12) { Fail("D3D12CreateDevice", hr); return false; }
    { const LUID l12 = s_d12->GetAdapterLuid();   // (21/12) misma placa los dos? (si no, nada compartido abre)
      Log("rayos: placa del juego \"%ls\" (LUID %08x:%08x), placa del D3D12 LUID %08x:%08x%s", adesc.Description, (unsigned)adesc.AdapterLuid.HighPart, (unsigned)adesc.AdapterLuid.LowPart,
          (unsigned)l12.HighPart, (unsigned)l12.LowPart, (l12.HighPart == adesc.AdapterLuid.HighPart && l12.LowPart == adesc.AdapterLuid.LowPart) ? "" : "  <<< DISTINTAS"); }
    D3D12_FEATURE_DATA_D3D12_OPTIONS5 o5{};
    if (FAILED(s_d12->CheckFeatureSupport(D3D12_FEATURE_D3D12_OPTIONS5, &o5, sizeof o5)) || o5.RaytracingTier < D3D12_RAYTRACING_TIER_1_1) { Fail("la placa no tiene DXR 1.1 (RayQuery)", E_FAIL); return false; }
    ID3D11Device5* d5 = nullptr;
    if (FAILED(g_dev.dev->QueryInterface(__uuidof(ID3D11Device5), (void**)&d5)) || !d5) { Fail("el D3D11 del juego no tiene ID3D11Device5 (cercas compartidas)", E_NOINTERFACE); return false; }
    // cola, listas, cerca compartida
    D3D12_COMMAND_QUEUE_DESC qd{}; qd.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
    if (FAILED(hr = s_d12->CreateCommandQueue(&qd, __uuidof(ID3D12CommandQueue), (void**)&s_q))) { d5->Release(); Fail("CreateCommandQueue", hr); return false; }
    for (int i = 0; i < 2; i++) if (FAILED(hr = s_d12->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, __uuidof(ID3D12CommandAllocator), (void**)&s_alloc[i]))) { d5->Release(); Fail("CreateCommandAllocator", hr); return false; }
    if (FAILED(hr = s_d12->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, s_alloc[0], nullptr, __uuidof(ID3D12GraphicsCommandList4), (void**)&s_list))) { d5->Release(); Fail("CreateCommandList", hr); return false; }
    s_list->Close();
    if (FAILED(hr = s_d12->CreateFence(0, D3D12_FENCE_FLAG_SHARED, __uuidof(ID3D12Fence), (void**)&s_fence12))) { d5->Release(); Fail("CreateFence", hr); return false; }
    { HANDLE h = nullptr; hr = s_d12->CreateSharedHandle(s_fence12, nullptr, GENERIC_ALL, nullptr, &h);
      if (SUCCEEDED(hr) && h) { hr = d5->OpenSharedFence(h, __uuidof(ID3D11Fence), (void**)&s_fence11); CloseHandle(h); } }
    d5->Release();
    if (FAILED(hr) || !s_fence11) { Fail("cerca compartida D3D12 -> D3D11", hr); return false; }
    s_q->GetTimestampFrequency(&s_tsFreq);
    // firma: b0 constantes, t0 escena (raiz), t1 geometria (raiz), tabla t2 profundidad + u0 mascara
    D3D12_DESCRIPTOR_RANGE rg[2] = {};
    rg[0].RangeType = D3D12_DESCRIPTOR_RANGE_TYPE_SRV; rg[0].NumDescriptors = 1; rg[0].BaseShaderRegister = 2; rg[0].OffsetInDescriptorsFromTableStart = 0;
    rg[1].RangeType = D3D12_DESCRIPTOR_RANGE_TYPE_UAV; rg[1].NumDescriptors = 1; rg[1].BaseShaderRegister = 0; rg[1].OffsetInDescriptorsFromTableStart = 1;
    D3D12_ROOT_PARAMETER rp[4] = {};
    rp[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS; rp[0].Constants.ShaderRegister = 0; rp[0].Constants.Num32BitValues = sizeof(RtConst) / 4;
    rp[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_SRV; rp[1].Descriptor.ShaderRegister = 0;
    rp[2].ParameterType = D3D12_ROOT_PARAMETER_TYPE_SRV; rp[2].Descriptor.ShaderRegister = 1;
    rp[3].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE; rp[3].DescriptorTable.NumDescriptorRanges = 2; rp[3].DescriptorTable.pDescriptorRanges = rg;
    for (auto& p : rp) p.ShaderVisibility = D3D12_SHADER_VISIBILITY_ALL;
    D3D12_ROOT_SIGNATURE_DESC rsd{}; rsd.NumParameters = 4; rsd.pParameters = rp;
    ID3DBlob* sig = nullptr; ID3DBlob* err = nullptr;
    hr = pSerialize(&rsd, D3D_ROOT_SIGNATURE_VERSION_1, &sig, &err);
    if (FAILED(hr) || !sig) { if (err) { Log("rayos: firma: %s", (const char*)err->GetBufferPointer()); err->Release(); } Fail("D3D12SerializeRootSignature", hr); return false; }
    hr = s_d12->CreateRootSignature(0, sig->GetBufferPointer(), sig->GetBufferSize(), __uuidof(ID3D12RootSignature), (void**)&s_rootSig); sig->Release(); if (err) err->Release();
    if (FAILED(hr)) { Fail("CreateRootSignature", hr); return false; }
    D3D12_COMPUTE_PIPELINE_STATE_DESC pd{}; pd.pRootSignature = s_rootSig; pd.CS.pShaderBytecode = g_rtShadowCS; pd.CS.BytecodeLength = sizeof(g_rtShadowCS);
    if (FAILED(hr = s_d12->CreateComputePipelineState(&pd, __uuidof(ID3D12PipelineState), (void**)&s_pso))) { Fail("CreateComputePipelineState (shader de rayos sin firmar o invalido)", hr); return false; }
    D3D12_DESCRIPTOR_HEAP_DESC hd{}; hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV; hd.NumDescriptors = 2; hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
    if (FAILED(hr = s_d12->CreateDescriptorHeap(&hd, __uuidof(ID3D12DescriptorHeap), (void**)&s_heap))) { Fail("CreateDescriptorHeap", hr); return false; }
    s_descInc = s_d12->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
    // geometria compartida
    s_geo12 = MakeBuffer((UINT64)kGeoW * kGeoRows * 16, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_FLAG_NONE);
    if (!s_geo12) { Fail("buffer de geometria D3D12", E_OUTOFMEMORY); return false; }
    { D3D12_HEAP_PROPERTIES hp{}; hp.Type = D3D12_HEAP_TYPE_DEFAULT;
      D3D12_RESOURCE_DESC rd{}; rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D; rd.Width = kGeoW; rd.Height = kGeoRows; rd.DepthOrArraySize = 1; rd.MipLevels = 1;
      rd.SampleDesc.Count = 1; rd.Layout = D3D12_TEXTURE_LAYOUT_UNKNOWN; rd.Format = DXGI_FORMAT_R32G32B32A32_FLOAT;
      rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS | D3D12_RESOURCE_FLAG_ALLOW_SIMULTANEOUS_ACCESS;
      D3D11_TEXTURE2D_DESC td{}; td.Width = kGeoW; td.Height = kGeoRows; td.MipLevels = 1; td.ArraySize = 1; td.Format = DXGI_FORMAT_R32G32B32A32_FLOAT;
      td.SampleDesc.Count = 1; td.Usage = D3D11_USAGE_DEFAULT; td.BindFlags = D3D11_BIND_UNORDERED_ACCESS | D3D11_BIND_SHADER_RESOURCE;
      bool ok = Shared11(td, &s_geoTex11, &s_geoTex12, "textura de geometria", nullptr);   // (21/12) primero al reves
      if (!ok) {   // como antes: la crea el D3D12
          hr = s_d12->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_SHARED, &rd, D3D12_RESOURCE_STATE_COMMON, nullptr, __uuidof(ID3D12Resource), (void**)&s_geoTex12);
          ok = SUCCEEDED(hr) && Share(s_geoTex12, &s_geoTex11);
      }
      if (!ok || FAILED(hr = g_dev.dev->CreateUnorderedAccessView(s_geoTex11, nullptr, &s_geoUAV))) { Fail("textura de geometria compartida", hr); return false; } }
    // escena de rayos: tamanos para el tope de triangulos
    D3D12_RAYTRACING_GEOMETRY_DESC gd{}; gd.Type = D3D12_RAYTRACING_GEOMETRY_TYPE_TRIANGLES; gd.Flags = D3D12_RAYTRACING_GEOMETRY_FLAG_OPAQUE;
    gd.Triangles.VertexFormat = DXGI_FORMAT_R32G32B32_FLOAT; gd.Triangles.VertexCount = kMaxVerts; gd.Triangles.VertexBuffer.StrideInBytes = kStride;
    gd.Triangles.VertexBuffer.StartAddress = s_geo12->GetGPUVirtualAddress() + kSceneBytes;
    D3D12_BUILD_RAYTRACING_ACCELERATION_STRUCTURE_INPUTS bi{}; bi.Type = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL;
    bi.Flags = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_BUILD_FLAG_PREFER_FAST_BUILD; bi.NumDescs = 1; bi.DescsLayout = D3D12_ELEMENTS_LAYOUT_ARRAY; bi.pGeometryDescs = &gd;
    D3D12_RAYTRACING_ACCELERATION_STRUCTURE_PREBUILD_INFO pb{}; s_d12->GetRaytracingAccelerationStructurePrebuildInfo(&bi, &pb);
    s_blas = MakeBuffer(pb.ResultDataMaxSizeInBytes, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_RAYTRACING_ACCELERATION_STRUCTURE, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
    s_blasScratch = MakeBuffer(pb.ScratchDataSizeInBytes, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
    const UINT64 blasMB = (pb.ResultDataMaxSizeInBytes + pb.ScratchDataSizeInBytes) >> 20;
    D3D12_BUILD_RAYTRACING_ACCELERATION_STRUCTURE_INPUTS ti{}; ti.Type = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL;
    ti.Flags = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_BUILD_FLAG_PREFER_FAST_TRACE; ti.NumDescs = 1; ti.DescsLayout = D3D12_ELEMENTS_LAYOUT_ARRAY;
    D3D12_RAYTRACING_ACCELERATION_STRUCTURE_PREBUILD_INFO pt{}; s_d12->GetRaytracingAccelerationStructurePrebuildInfo(&ti, &pt);
    s_tlas = MakeBuffer(pt.ResultDataMaxSizeInBytes, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_RAYTRACING_ACCELERATION_STRUCTURE, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
    s_tlasScratch = MakeBuffer(pt.ScratchDataSizeInBytes, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
    s_inst = MakeBuffer(sizeof(D3D12_RAYTRACING_INSTANCE_DESC), D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ, D3D12_RESOURCE_FLAG_NONE);
    if (!s_blas || !s_blasScratch || !s_tlas || !s_tlasScratch || !s_inst) { Fail("memoria de la escena de rayos", E_OUTOFMEMORY); return false; }
    { D3D12_RAYTRACING_INSTANCE_DESC id{}; id.Transform[0][0] = id.Transform[1][1] = id.Transform[2][2] = 1.0f; id.InstanceMask = 0xFF;
      id.Flags = D3D12_RAYTRACING_INSTANCE_FLAG_TRIANGLE_CULL_DISABLE | D3D12_RAYTRACING_INSTANCE_FLAG_FORCE_OPAQUE; id.AccelerationStructure = s_blas->GetGPUVirtualAddress();
      void* p = nullptr; D3D12_RANGE nr{ 0, 0 };
      if (FAILED(s_inst->Map(0, &nr, &p)) || !p) { Fail("Map de la instancia", E_FAIL); return false; }
      memcpy(p, &id, sizeof id); s_inst->Unmap(0, nullptr); }
    D3D12_QUERY_HEAP_DESC qh{}; qh.Type = D3D12_QUERY_HEAP_TYPE_TIMESTAMP; qh.Count = 4;
    if (FAILED(s_d12->CreateQueryHeap(&qh, __uuidof(ID3D12QueryHeap), (void**)&s_qheap))) s_qheap = nullptr;
    s_qread = MakeBuffer(4 * sizeof(UINT64), D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_FLAG_NONE);
    // D3D11 propio: destino de la salida de vertices, su copia en NaN, b2 de la captura, copia de profundidad
    D3D11_BUFFER_DESC bd{}; bd.ByteWidth = kMaxVerts * kStride; bd.Usage = D3D11_USAGE_DEFAULT; bd.BindFlags = D3D11_BIND_STREAM_OUTPUT;
    bd.BindFlags = D3D11_BIND_STREAM_OUTPUT | D3D11_BIND_SHADER_RESOURCE;   // (19/12 b) + lectura del empaquetador
    if (FAILED(hr = g_dev.dev->CreateBuffer(&bd, nullptr, &s_so))) { Fail("buffer de salida de vertices", hr); return false; }
    { D3D11_SHADER_RESOURCE_VIEW_DESC sv{}; sv.Format = DXGI_FORMAT_R32G32B32A32_FLOAT; sv.ViewDimension = D3D11_SRV_DIMENSION_BUFFER; sv.Buffer.FirstElement = 0; sv.Buffer.NumElements = kMaxVerts;
      if (FAILED(hr = g_dev.dev->CreateShaderResourceView(s_so, &sv, &s_soSRV))) { Fail("vista del buffer de salida de vertices", hr); return false; }
      D3D11_BUFFER_DESC pc{}; pc.ByteWidth = 16; pc.Usage = D3D11_USAGE_DEFAULT; pc.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
      if (FAILED(hr = g_dev.dev->CreateBuffer(&pc, nullptr, &s_packCB))) { Fail("cbuffer del empaquetador", hr); return false; }
      ID3DBlob* cb = CompileNamedShader(L"pes_rt_pack_cs.hlsl", "cs_5_0");
      if (cb) { g_dev.dev->CreateComputeShader(cb->GetBufferPointer(), cb->GetBufferSize(), nullptr, &s_packCS); cb->Release(); }
      if (!s_packCS) { Fail("pes_rt_pack_cs no compilo", E_FAIL); return false; } }
    { std::vector<float> nanv((size_t)kMaxVerts * 4, std::nanf(""));
      D3D11_SUBRESOURCE_DATA sd{}; sd.pSysMem = nanv.data(); bd.BindFlags = 0; bd.Usage = D3D11_USAGE_IMMUTABLE;
      bd.BindFlags = D3D11_BIND_SHADER_RESOURCE;   // un buffer inmutable necesita algun uso: no se enlaza nunca
      if (FAILED(hr = g_dev.dev->CreateBuffer(&bd, &sd, &s_nan))) { Fail("buffer de NaN", hr); return false; } }
    { float cb[128] = {}; cb[0] = cb[5] = cb[10] = cb[15] = 1.0f; cb[16] = cb[21] = cb[26] = cb[31] = 1.0f; cb[32] = cb[37] = cb[42] = cb[47] = 1.0f;
      D3D11_BUFFER_DESC cd{}; cd.ByteWidth = 512; cd.Usage = D3D11_USAGE_IMMUTABLE; cd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
      D3D11_SUBRESOURCE_DATA sd{}; sd.pSysMem = cb;
      if (FAILED(hr = g_dev.dev->CreateBuffer(&cd, &sd, &s_capCB))) { Fail("b2 de la captura", hr); return false; } }
    ID3DBlob* vb = CompileNamedShader(L"pes_fs_vs.hlsl", "vs_5_0"); ID3DBlob* pbz = CompileNamedShader(L"pes_rt_depth_ps.hlsl", "ps_5_0");
    if (vb) { g_dev.dev->CreateVertexShader(vb->GetBufferPointer(), vb->GetBufferSize(), nullptr, &s_fsVS); vb->Release(); }
    if (pbz) { g_dev.dev->CreatePixelShader(pbz->GetBufferPointer(), pbz->GetBufferSize(), nullptr, &s_depthPS); pbz->Release(); }
    if (!s_fsVS || !s_depthPS) { Fail("pes_fs_vs / pes_rt_depth_ps no compilaron", E_FAIL); return false; }
    { D3D11_RASTERIZER_DESC rd{}; rd.FillMode = D3D11_FILL_SOLID; rd.CullMode = D3D11_CULL_NONE; rd.DepthClipEnable = TRUE; g_dev.dev->CreateRasterizerState(&rd, &s_rs);
      D3D11_DEPTH_STENCIL_DESC dd{}; dd.DepthEnable = FALSE; dd.StencilEnable = FALSE; g_dev.dev->CreateDepthStencilState(&dd, &s_dss);
      D3D11_BLEND_DESC bld{}; bld.RenderTarget[0].RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_ALL; g_dev.dev->CreateBlendState(&bld, &s_bs);
      D3D11_TEXTURE2D_DESC td{}; td.Width = td.Height = 1; td.MipLevels = 1; td.ArraySize = 1; td.Format = DXGI_FORMAT_R8_UNORM; td.SampleDesc.Count = 1;
      td.Usage = D3D11_USAGE_IMMUTABLE; td.BindFlags = D3D11_BIND_SHADER_RESOURCE; const uint8_t one[4] = { 255, 255, 255, 255 };
      D3D11_SUBRESOURCE_DATA sd{}; sd.pSysMem = one; sd.SysMemPitch = 4; ID3D11Texture2D* t = nullptr;
      if (SUCCEEDED(g_dev.dev->CreateTexture2D(&td, &sd, &t)) && t) { g_dev.dev->CreateShaderResourceView(t, nullptr, &s_neutral); t->Release(); } }
    if (!s_rs || !s_dss || !s_bs || !s_neutral) { Fail("estados D3D11", E_FAIL); return false; }
    g_dev.imm->CopyResource(s_so, s_nan);
    Log("rayos: puente DX12 listo en %ls (DXR tier %d): geometria compartida %llu MB, escena de rayos %llu MB, tope %u triangulos",
        adesc.Description, (int)o5.RaytracingTier, (unsigned long long)(((UINT64)kGeoW * kGeoRows * 16) >> 20), (unsigned long long)blasMB, kMaxVerts / 3);
    s_ready = true;
    return true;
#endif
}

static bool EnsureScreen(UINT w, UINT h) {
    if (s_depth12 && s_w == w && s_h == h) return true;
    // cambio de tamano: esperar a que el D3D12 termine con los viejos
    if (s_fence12 && s_fence12->GetCompletedValue() < s_fv) {
        HANDLE ev = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        if (ev) { s_fence12->SetEventOnCompletion(s_fv, ev); WaitForSingleObject(ev, 500); CloseHandle(ev); }
    }
    SafeRel(s_depthRTV); SafeRel(s_depth11); SafeRel(s_depth12); SafeRel(s_maskSRV); SafeRel(s_mask11); SafeRel(s_mask12);
    s_w = s_h = 0; s_maskValid = false;
    D3D12_HEAP_PROPERTIES hp{}; hp.Type = D3D12_HEAP_TYPE_DEFAULT;
    D3D12_RESOURCE_DESC rd{}; rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D; rd.Width = w; rd.Height = h; rd.DepthOrArraySize = 1; rd.MipLevels = 1;
    rd.SampleDesc.Count = 1; rd.Layout = D3D12_TEXTURE_LAYOUT_UNKNOWN;
    rd.Format = DXGI_FORMAT_R32_FLOAT; rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET | D3D12_RESOURCE_FLAG_ALLOW_SIMULTANEOUS_ACCESS;
    // (21/12) primero al reves (la crea el D3D11); si falla, como antes (la crea el D3D12)
    D3D11_TEXTURE2D_DESC td{}; td.Width = w; td.Height = h; td.MipLevels = 1; td.ArraySize = 1; td.SampleDesc.Count = 1; td.Usage = D3D11_USAGE_DEFAULT;
    td.Format = DXGI_FORMAT_R32_FLOAT; td.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
    HRESULT hr = S_OK;
    bool ok = Shared11(td, &s_depth11, &s_depth12, "profundidad", nullptr);
    if (!ok) { hr = s_d12->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_SHARED, &rd, D3D12_RESOURCE_STATE_COMMON, nullptr, __uuidof(ID3D12Resource), (void**)&s_depth12);
               ok = SUCCEEDED(hr) && Share(s_depth12, &s_depth11); }
    if (!ok || FAILED(g_dev.dev->CreateRenderTargetView(s_depth11, nullptr, &s_depthRTV))) { Fail("profundidad compartida", hr); return false; }
    rd.Format = DXGI_FORMAT_R8_UNORM; rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS | D3D12_RESOURCE_FLAG_ALLOW_SIMULTANEOUS_ACCESS;
    td.Format = DXGI_FORMAT_R8_UNORM; td.BindFlags = D3D11_BIND_UNORDERED_ACCESS | D3D11_BIND_SHADER_RESOURCE;
    bool sim = true;
    ok = Shared11(td, &s_mask11, &s_mask12, "mascara", &sim);
    if (!ok) { sim = true; hr = s_d12->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_SHARED, &rd, D3D12_RESOURCE_STATE_COMMON, nullptr, __uuidof(ID3D12Resource), (void**)&s_mask12);
               ok = SUCCEEDED(hr) && Share(s_mask12, &s_mask11); }
    s_maskBar = !sim;
    if (!ok || FAILED(g_dev.dev->CreateShaderResourceView(s_mask11, nullptr, &s_maskSRV))) { Fail("mascara compartida", hr); return false; }
    D3D12_CPU_DESCRIPTOR_HANDLE c0 = s_heap->GetCPUDescriptorHandleForHeapStart(), c1 = c0; c1.ptr += s_descInc;
    D3D12_SHADER_RESOURCE_VIEW_DESC sv{}; sv.Format = DXGI_FORMAT_R32_FLOAT; sv.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D; sv.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING; sv.Texture2D.MipLevels = 1;
    s_d12->CreateShaderResourceView(s_depth12, &sv, c0);
    D3D12_UNORDERED_ACCESS_VIEW_DESC uv{}; uv.Format = DXGI_FORMAT_R8_UNORM; uv.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
    s_d12->CreateUnorderedAccessView(s_mask12, nullptr, &uv, c1);
    s_w = w; s_h = h;
    Log("rayos: pantalla %ux%u (profundidad R32F + mascara R8 compartidas, %u MB)", w, h, (unsigned)(((UINT64)w * h * 5) >> 20));
    return true;
}

// sol en el MUNDO (la misma cuenta que la sombra por personaje, headshadow.cpp): LightCB en la vista del shader del sol -> mundo
static void UpdateSun() {
    std::vector<float> L, S; int lf = -1, sf = -1;
    if (!NamedCBRead("LightCB", L, &lf) || L.size() < 4 || !NamedCBRead("SceneCB", S, &sf) || S.size() < 88) return;
    if (NamedAge("LightCB") > 3) { s_sunOk = false; return; }
    auto sgn = [](float x) { return x < 0.0f ? -1.0f : 1.0f; };
    float Lv[3] = { L[0], L[1], L[2] };
    const float* PV = &S[0]; const float* pp = &S[84]; const float* P = &S[16];
    const float zs = sgn(pp[2] / ((fabsf(pp[3] - 0.5f) > 1e-4f) ? (0.5f - pp[3]) : 1e-4f));
    const float sx = sgn(pp[0]) * zs * sgn(S[16]), sy = sgn(pp[1]) * zs * sgn(S[21]);
    Lv[0] *= sx; Lv[1] *= sy; Lv[2] *= zs;
    float VV[3][4];
    for (int i = 0; i < 4; i++) {
        VV[2][i] = PV[12 + i];
        VV[0][i] = (PV[i] - P[2] * PV[12 + i] - (i == 3 ? P[3] : 0.0f)) / (fabsf(P[0]) > 1e-6f ? P[0] : 1e-6f);
        VV[1][i] = (PV[4 + i] - P[6] * PV[12 + i] - (i == 3 ? P[7] : 0.0f)) / (fabsf(P[5]) > 1e-6f ? P[5] : 1e-6f);
    }
    float Lw[3]; for (int i = 0; i < 3; i++) Lw[i] = Lv[0] * VV[0][i] + Lv[1] * VV[1][i] + Lv[2] * VV[2][i];
    const float l = sqrtf(Lw[0] * Lw[0] + Lw[1] * Lw[1] + Lw[2] * Lw[2]);
    if (l < 1e-6f) { s_sunOk = false; return; }
    for (int i = 0; i < 3; i++) s_sunW[i] = Lw[i] / l;
    s_sunOk = s_sunW[1] > 0.02f;   // sol bajo el horizonte (noche): no hay sombra del sol que trazar
}

// D3D11 (contexto inmediato): avisar al D3D12, trazar, y que el D3D11 espere el resultado
static bool RunTrace(UINT verts) {
    UINT tris = (std::min)(verts, kMaxVerts) / 3;
    if (!tris || !s_sunOk || !s_w) return false;
    // lista libre (la del cuadro de hace dos)
    const int ix = s_allocIx; s_allocIx ^= 1;
    if (s_fence12->GetCompletedValue() < s_allocFv[ix]) {
        HANDLE ev = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        if (ev) { s_fence12->SetEventOnCompletion(s_allocFv[ix], ev); DWORD wr = WaitForSingleObject(ev, 200); CloseHandle(ev);
            if (wr != WAIT_OBJECT_0) { Fail("el trazado anterior no termino en 200 ms", E_FAIL); return false; } }
    }
    // tiempo de GPU de la vez anterior con esta lista
    if (s_qread && s_qheap && s_allocFv[ix]) { UINT64* t = nullptr; D3D12_RANGE r{ ix * 2 * sizeof(UINT64), (ix * 2 + 2) * sizeof(UINT64) };
        if (SUCCEEDED(s_qread->Map(0, &r, (void**)&t)) && t) { const UINT64 a = t[ix * 2], b = t[ix * 2 + 1]; D3D12_RANGE nr{ 0, 0 }; s_qread->Unmap(0, &nr);
            if (b > a && s_tsFreq) { s_msAcc += (double)(b - a) * 1000.0 / (double)s_tsFreq; s_msN++; } } }
    HRESULT hr = s_alloc[ix]->Reset(); if (SUCCEEDED(hr)) hr = s_list->Reset(s_alloc[ix], s_pso);
    if (FAILED(hr)) { Fail("Reset de la lista D3D12", hr); return false; }
    ID3D12GraphicsCommandList4* L = s_list;
    if (s_qheap) L->EndQuery(s_qheap, D3D12_QUERY_TYPE_TIMESTAMP, ix * 2);
    {   // (19/12 b) textura compartida -> buffer propio (b2 + vertices), solo las filas usadas
        const UINT rows = (std::min)(kGeoRows, (kSceneBytes / 16 + tris * 3 + kGeoW - 1) / kGeoW);
        D3D12_RESOURCE_BARRIER tb0{}; tb0.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION; tb0.Transition.pResource = s_geo12; tb0.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
        tb0.Transition.StateBefore = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE; tb0.Transition.StateAfter = D3D12_RESOURCE_STATE_COPY_DEST; L->ResourceBarrier(1, &tb0);
        D3D12_TEXTURE_COPY_LOCATION dst{}; dst.pResource = s_geo12; dst.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        dst.PlacedFootprint.Offset = 0; dst.PlacedFootprint.Footprint.Format = DXGI_FORMAT_R32G32B32A32_FLOAT; dst.PlacedFootprint.Footprint.Width = kGeoW;
        dst.PlacedFootprint.Footprint.Height = rows; dst.PlacedFootprint.Footprint.Depth = 1; dst.PlacedFootprint.Footprint.RowPitch = kGeoW * 16;
        D3D12_TEXTURE_COPY_LOCATION src{}; src.pResource = s_geoTex12; src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX; src.SubresourceIndex = 0;
        D3D12_BOX box{ 0, 0, 0, kGeoW, rows, 1 };
        L->CopyTextureRegion(&dst, 0, 0, 0, &src, &box);
        tb0.Transition.StateBefore = D3D12_RESOURCE_STATE_COPY_DEST; tb0.Transition.StateAfter = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE; L->ResourceBarrier(1, &tb0);
    }
    D3D12_RAYTRACING_GEOMETRY_DESC gd{}; gd.Type = D3D12_RAYTRACING_GEOMETRY_TYPE_TRIANGLES; gd.Flags = D3D12_RAYTRACING_GEOMETRY_FLAG_OPAQUE;
    gd.Triangles.VertexFormat = DXGI_FORMAT_R32G32B32_FLOAT; gd.Triangles.VertexCount = tris * 3; gd.Triangles.VertexBuffer.StrideInBytes = kStride;
    gd.Triangles.VertexBuffer.StartAddress = s_geo12->GetGPUVirtualAddress() + kSceneBytes;
    D3D12_BUILD_RAYTRACING_ACCELERATION_STRUCTURE_DESC bb{}; bb.Inputs.Type = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL;
    bb.Inputs.Flags = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_BUILD_FLAG_PREFER_FAST_BUILD; bb.Inputs.NumDescs = 1; bb.Inputs.DescsLayout = D3D12_ELEMENTS_LAYOUT_ARRAY; bb.Inputs.pGeometryDescs = &gd;
    bb.DestAccelerationStructureData = s_blas->GetGPUVirtualAddress(); bb.ScratchAccelerationStructureData = s_blasScratch->GetGPUVirtualAddress();
    L->BuildRaytracingAccelerationStructure(&bb, 0, nullptr);
    D3D12_RESOURCE_BARRIER ub{}; ub.Type = D3D12_RESOURCE_BARRIER_TYPE_UAV; ub.UAV.pResource = s_blas; L->ResourceBarrier(1, &ub);
    D3D12_BUILD_RAYTRACING_ACCELERATION_STRUCTURE_DESC tb{}; tb.Inputs.Type = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL;
    tb.Inputs.Flags = D3D12_RAYTRACING_ACCELERATION_STRUCTURE_BUILD_FLAG_PREFER_FAST_TRACE; tb.Inputs.NumDescs = 1; tb.Inputs.DescsLayout = D3D12_ELEMENTS_LAYOUT_ARRAY;
    tb.Inputs.InstanceDescs = s_inst->GetGPUVirtualAddress();
    tb.DestAccelerationStructureData = s_tlas->GetGPUVirtualAddress(); tb.ScratchAccelerationStructureData = s_tlasScratch->GetGPUVirtualAddress();
    L->BuildRaytracingAccelerationStructure(&tb, 0, nullptr);
    ub.UAV.pResource = s_tlas; L->ResourceBarrier(1, &ub);
    L->SetComputeRootSignature(s_rootSig);
    L->SetDescriptorHeaps(1, &s_heap);
    RtConst k{}; k.sun[0] = s_sunW[0]; k.sun[1] = s_sunW[1]; k.sun[2] = s_sunW[2]; k.coneTan = kSunConeTan;
    k.dim[0] = s_w; k.dim[1] = s_h; k.frame = (UINT)PresentNo();
    const float wr = g_cfg.live[kRowUser][3]; k.rays = wr >= 1.0f ? (UINT)(std::min)(wr, 4.0f) : 1u;
    k.maxDist = 40.0f; k.biasN = 0.015f; k.biasT = 0.01f; k.maxView = 120.0f;
    L->SetComputeRoot32BitConstants(0, sizeof(RtConst) / 4, &k, 0);
    L->SetComputeRootShaderResourceView(1, s_tlas->GetGPUVirtualAddress());
    L->SetComputeRootShaderResourceView(2, s_geo12->GetGPUVirtualAddress());
    L->SetComputeRootDescriptorTable(3, s_heap->GetGPUDescriptorHandleForHeapStart());
    D3D12_RESOURCE_BARRIER mb{}; mb.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION; mb.Transition.pResource = s_mask12; mb.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
    if (s_maskBar) { mb.Transition.StateBefore = D3D12_RESOURCE_STATE_COMMON; mb.Transition.StateAfter = D3D12_RESOURCE_STATE_UNORDERED_ACCESS; L->ResourceBarrier(1, &mb); }
    L->Dispatch((s_w + 7) / 8, (s_h + 7) / 8, 1);
    if (s_maskBar) { mb.Transition.StateBefore = D3D12_RESOURCE_STATE_UNORDERED_ACCESS; mb.Transition.StateAfter = D3D12_RESOURCE_STATE_COMMON; L->ResourceBarrier(1, &mb); }
    if (s_qheap) { L->EndQuery(s_qheap, D3D12_QUERY_TYPE_TIMESTAMP, ix * 2 + 1); if (s_qread) L->ResolveQueryData(s_qheap, D3D12_QUERY_TYPE_TIMESTAMP, ix * 2, 2, s_qread, ix * 2 * sizeof(UINT64)); }
    if (FAILED(hr = L->Close())) { Fail("Close de la lista D3D12", hr); return false; }
    // D3D11 -> D3D12 -> D3D11
    ID3D11DeviceContext4* c4 = nullptr;
    if (FAILED(g_dev.imm->QueryInterface(__uuidof(ID3D11DeviceContext4), (void**)&c4)) || !c4) { Fail("el contexto del juego no tiene ID3D11DeviceContext4", E_NOINTERFACE); return false; }
    const UINT64 vIn = ++s_fv, vOut = ++s_fv;
    c4->Signal(s_fence11, vIn);
    g_dev.imm->Flush();
    s_q->Wait(s_fence12, vIn);
    ID3D12CommandList* lists[] = { L };
    s_q->ExecuteCommandLists(1, lists);
    hr = s_q->Signal(s_fence12, vOut);
    if (FAILED(hr)) { c4->Release(); Fail("Signal D3D12", hr); return false; }
    c4->Wait(s_fence11, vOut);
    c4->Release();
    s_allocFv[ix] = vOut;
    if (s_d12->GetDeviceRemovedReason() != S_OK) { Fail("el dispositivo D3D12 se cayo", s_d12->GetDeviceRemovedReason()); return false; }
    s_lastTris = tris; s_runs++;
    return true;
}

// ---------------------------------------------------------------- API para hooks.cpp
bool RtShadowCaptureOn() { return On() && s_ready && s_sunOk; }
void RtShadowNoteSkip(int why) { if (why >= 0 && why < 4) s_skip[why].fetch_add(1, std::memory_order_relaxed); }
// porcion propia del buffer de salida de vertices para un dibujo de la pasada de sombras
bool RtShadowAlloc(UINT verts, ID3D11Buffer** so, UINT* offBytes, ID3D11Buffer** cb) {
    if (!s_so || !s_capCB || !verts) return false;
    const UINT at = s_soNext.fetch_add(verts, std::memory_order_relaxed);
    if ((UINT64)at + verts > kMaxVerts) { s_overflow.fetch_add(1, std::memory_order_relaxed); return false; }
    *so = s_so; *offBytes = at * kStride; *cb = s_capCB;
    return true;
}
// primer dibujo de una pasada del sol del cuadro: copiar profundidad, b2 y triangulos a los recursos compartidos; en el inmediato, trazar.
// Devuelve lo que va en t64 (la mascara o la neutra), null si esta apagado
ID3D11ShaderResourceView* RtShadowBeforeSun(ID3D11DeviceContext* c) {
    if (!On()) return nullptr;
    if (!s_ready) return s_neutral;
    const int f = PresentNo();
    if (s_sunFrame.exchange(f) == f) return (s_maskValid && s_maskFrame >= f - 1) ? s_maskSRV : s_neutral;
    ID3D11ShaderResourceView* depth = nullptr; c->PSGetShaderResources(2, 1, &depth);
    ID3D11Buffer* scb = nullptr; c->PSGetConstantBuffers(2, 1, &scb);
    auto done = [&](ID3D11ShaderResourceView* r) { if (depth) depth->Release(); if (scb) scb->Release(); return r; };
    if (!depth || !scb) return done(s_neutral);
    D3D11_TEXTURE2D_DESC td{}; { ID3D11Resource* r = nullptr; depth->GetResource(&r); if (!r) return done(s_neutral);
        D3D11_RESOURCE_DIMENSION dim; r->GetType(&dim); if (dim == D3D11_RESOURCE_DIMENSION_TEXTURE2D) ((ID3D11Texture2D*)r)->GetDesc(&td); r->Release(); }
    if (td.Width < 640 || td.SampleDesc.Count != 1 || (g_bbW && td.Width < g_bbW * 3 / 4)) return done(s_maskValid ? s_maskSRV : s_neutral);   // sondas chicas
    if (!EnsureScreen(td.Width, td.Height)) return done(nullptr);
    // 1) profundidad -> R32F compartida (estado del juego guardado y devuelto)
    { ID3D11RenderTargetView* oRT[8] = {}; ID3D11DepthStencilView* oDS = nullptr; c->OMGetRenderTargets(8, oRT, &oDS);
      UINT nvp = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE; D3D11_VIEWPORT ovp[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE]; c->RSGetViewports(&nvp, ovp);
      ID3D11VertexShader* oVS = nullptr; ID3D11PixelShader* oPS = nullptr; ID3D11GeometryShader* oGS = nullptr; ID3D11HullShader* oHS = nullptr; ID3D11DomainShader* oDSh = nullptr;
      c->VSGetShader(&oVS, nullptr, nullptr); c->PSGetShader(&oPS, nullptr, nullptr); c->GSGetShader(&oGS, nullptr, nullptr); c->HSGetShader(&oHS, nullptr, nullptr); c->DSGetShader(&oDSh, nullptr, nullptr);
      ID3D11InputLayout* oIL = nullptr; c->IAGetInputLayout(&oIL); D3D11_PRIMITIVE_TOPOLOGY oTopo; c->IAGetPrimitiveTopology(&oTopo);
      ID3D11RasterizerState* oRS = nullptr; c->RSGetState(&oRS);
      ID3D11DepthStencilState* oDSS = nullptr; UINT oRef = 0; c->OMGetDepthStencilState(&oDSS, &oRef);
      ID3D11BlendState* oBS = nullptr; float oBF[4]; UINT oSM = 0; c->OMGetBlendState(&oBS, oBF, &oSM);
      ID3D11ShaderResourceView* oT0 = nullptr; c->PSGetShaderResources(0, 1, &oT0);
      c->OMSetRenderTargets(1, &s_depthRTV, nullptr);
      D3D11_VIEWPORT vp{ 0, 0, (float)td.Width, (float)td.Height, 0, 1 }; c->RSSetViewports(1, &vp);
      c->VSSetShader(s_fsVS, nullptr, 0); c->PSSetShader(s_depthPS, nullptr, 0); c->GSSetShader(nullptr, nullptr, 0); c->HSSetShader(nullptr, nullptr, 0); c->DSSetShader(nullptr, nullptr, 0);
      c->IASetInputLayout(nullptr); c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
      c->RSSetState(s_rs); c->OMSetDepthStencilState(s_dss, 0); float bf[4] = {}; c->OMSetBlendState(s_bs, bf, 0xffffffff);
      c->PSSetShaderResources(0, 1, &depth);
      c->Draw(3, 0);
      c->PSSetShaderResources(0, 1, &oT0); if (oT0) oT0->Release();
      c->OMSetRenderTargets(8, oRT, oDS); for (auto* r : oRT) if (r) r->Release(); if (oDS) oDS->Release();
      c->RSSetViewports(nvp, ovp);
      c->VSSetShader(oVS, nullptr, 0); c->PSSetShader(oPS, nullptr, 0); c->GSSetShader(oGS, nullptr, 0); c->HSSetShader(oHS, nullptr, 0); c->DSSetShader(oDSh, nullptr, 0);
      if (oVS) oVS->Release(); if (oPS) oPS->Release(); if (oGS) oGS->Release(); if (oHS) oHS->Release(); if (oDSh) oDSh->Release();
      c->IASetInputLayout(oIL); if (oIL) oIL->Release(); c->IASetPrimitiveTopology(oTopo);
      c->RSSetState(oRS); if (oRS) oRS->Release();
      c->OMSetDepthStencilState(oDSS, oRef); if (oDSS) oDSS->Release();
      c->OMSetBlendState(oBS, oBF, oSM); if (oBS) oBS->Release(); }
    // 2) b2 (m_projectionView) y triangulos -> buffer compartido

    // cuantos vertices: lo repartido hasta ahora, o lo del cuadro anterior si es mas (otros hilos pueden seguir grabando la pasada de
    // sombras); lo que sobra esta en NaN = triangulos inactivos
    UINT verts = (std::max)(s_soNext.load(), s_soLastFrame.load()); verts = (std::min)(verts, kMaxVerts); verts -= verts % 3;
    {   // (19/12 b) b2 + vertices -> textura compartida (pes_rt_pack_cs); estado de compute del juego guardado y devuelto
        const UINT pk[4] = { verts, 0, 0, 0 }; c->UpdateSubresource(s_packCB, 0, nullptr, pk, 0, 0);
        ID3D11ComputeShader* oCS = nullptr; c->CSGetShader(&oCS, nullptr, nullptr);
        ID3D11Buffer* oCB[3] = {}; c->CSGetConstantBuffers(0, 3, oCB);
        ID3D11ShaderResourceView* oT0 = nullptr; c->CSGetShaderResources(0, 1, &oT0);
        ID3D11UnorderedAccessView* oU0 = nullptr; c->CSGetUnorderedAccessViews(0, 1, &oU0);
        c->CSSetShader(s_packCS, nullptr, 0);
        c->CSSetConstantBuffers(0, 1, &s_packCB); c->CSSetConstantBuffers(2, 1, &scb);
        c->CSSetShaderResources(0, 1, &s_soSRV);
        UINT keep = (UINT)-1; c->CSSetUnorderedAccessViews(0, 1, &s_geoUAV, &keep);
        c->Dispatch((kSceneBytes / 16 + verts + 255) / 256, 1, 1);
        ID3D11UnorderedAccessView* nu = nullptr; c->CSSetUnorderedAccessViews(0, 1, &nu, &keep);
        c->CSSetShader(oCS, nullptr, 0); if (oCS) oCS->Release();
        c->CSSetConstantBuffers(0, 3, oCB); for (auto* b : oCB) if (b) b->Release();
        c->CSSetShaderResources(0, 1, &oT0); if (oT0) oT0->Release();
        c->CSSetUnorderedAccessViews(0, 1, &oU0, &keep); if (oU0) oU0->Release();
    }
    if (c == g_dev.imm) {   // modo 1: trazar ya y usar en este mismo dibujo
        s_mode = 1;
        if (RunTrace(verts)) { s_maskValid = true; s_maskFrame = f; return done(s_maskSRV); }
        return done(s_neutral);
    }
    s_mode = 2;             // modo 2: trazar en el Present, la mascara vale para el cuadro siguiente
    s_pendingVerts = verts; s_pendingFrame = f;
    return done((s_maskValid && s_maskFrame >= f - 1) ? s_maskSRV : s_neutral);
}

void RtShadowPresent() {
    float* I = g_cfg.live[kRowInfo];
    const int f = PresentNo();
    if (!On()) { I[0] = I[1] = I[2] = I[3] = 0.0f; s_maskValid = false; return; }
    if (!s_triedInit) { s_triedInit = true; InitD3D12(); }
    if (!s_ready) { I[0] = 0.0f; return; }
    UpdateSun();
    if (s_pendingFrame.exchange(-1) == f) { if (RunTrace(s_pendingVerts.load())) { s_maskValid = true; s_maskFrame = f; } }
    // limpiar para el cuadro siguiente: NaN en todo lo usado (dibujos que no escriban su porcion no dejan triangulos viejos)
    const UINT used = s_soNext.exchange(0);
    s_soLastFrame = (std::min)(used, kMaxVerts);
    if (used && s_so && s_nan) { const UINT u = (std::min)(used, kMaxVerts); D3D11_BOX b{ 0, 0, 0, u * kStride, 1, 1 }; g_dev.imm->CopySubresourceRegion(s_so, 0, 0, 0, 0, s_nan, 0, &b); }
    if (s_maskFrame < f - 2) s_maskValid = false;
    I[0] = s_maskValid ? 1.0f : 0.0f; I[1] = (float)s_mode; I[2] = s_msAvg; I[3] = (float)s_lastTris / 1000.0f;
    const double t = Now();
    if (t - s_logT > 10.0) {
        if (s_msN) { s_msAvg = (float)(s_msAcc / s_msN); }
        Log("rayos: %d trazados en 10 s (modo %d: %s), GPU %.2f ms por trazado, %u triangulos en el ultimo (tope %u), vertices repartidos %u, sin lugar %d, salteados: pelo de tarjetas %d, no lista de triangulos %d, con HS / GS %d, sin salida de vertices %d; sol en el mundo %.2f %.2f %.2f (%s)",
            s_runs - s_runsLog, s_mode, s_mode == 1 ? "mismo cuadro" : s_mode == 2 ? "cuadro anterior" : "sin pasada del sol", s_msAvg, s_lastTris, kMaxVerts / 3, used,
            s_overflow.exchange(0), s_skip[0].exchange(0), s_skip[1].exchange(0), s_skip[2].exchange(0), s_skip[3].exchange(0), s_sunW[0], s_sunW[1], s_sunW[2], s_sunOk ? "de dia" : "sin sol");
        if (s_msAvg > 2.0f) Log("rayos: AVISO: el trazado pasa de 2 ms por cuadro (%.2f): bajar w800 (rayos por pixel) o apagar x800", s_msAvg);
        s_runsLog = s_runs; s_msAcc = 0; s_msN = 0; s_logT = t;
    }
}

} // namespace fx
