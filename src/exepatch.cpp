// PES21 FX - parches EN MEMORIA del motor (20/10). El exe en disco nunca se toca: con el volcado del exe desempaquetado
// (exedump.cpp) se ubicaron las funciones que leen la configuracion grafica desde los scripts Lua del juego (Fox Engine:
// GrPluginPesShadow.ShadowResolution, GrShadowSettings.DirectionalLightShadowResolution / CascadeShadowRangeScale, ...).
// Se enganchan con MinHook: primero se registra en el log lo que el juego usa y, si el usuario lo pide en PES21FX.ini
// ([Motor]), se cambian los valores recien leidos antes de que el motor los use (la textura de sombras se crea despues).
// Todo esta protegido por la version del exe (sello de tiempo 62787C6A) y la firma de bytes de cada funcion: si no
// coinciden no se engancha nada.
#include "core.h"
#include <MinHook.h>
#include <tlhelp32.h>
#include <vector>
#include <atomic>
#include <cstring>
#include <algorithm>
#include <cmath>

namespace fx {

static const unsigned kExeStamp = 0x62787C6A;
// cada lector: prologo [mov [rsp+10],rbx ; push rdi ; sub rsp,20 ; mov rdi,rdx ; mov rbx,rcx] (16 bytes)
static const unsigned char kReaderSig[16] = { 0x48,0x89,0x5c,0x24,0x10,0x57,0x48,0x83,0xec,0x20,0x48,0x8b,0xfa,0x48,0x8b,0xd9 };
// cada busqueda en el mapa de configuraciones: [mov r11,rsp ; push rdi ; sub rsp,40 ; mov qword [r11-18],-2]
static const unsigned char kLookupSig[8]  = { 0x4c,0x8b,0xdc,0x57,0x48,0x83,0xec,0x40 };
static const unsigned char kLookupSig2[10] = { 0x4c,0x8b,0xdc,0x55,0x56,0x57,0x48,0x83,0xec,0x40 };   // GrShadowSettings (guarda rbp/rsi)

typedef int  (__fastcall *ReaderFn)(void* self, void* L, void* a3, void* key);
typedef void*(__fastcall *LookupFn)(void* map, void* key);

struct Patch { const char* name; uintptr_t reader, lookup; ReaderFn oReader; LookupFn oLookup; int kind; };
static Patch s_p[3] = {
    { "GrPluginPesShadow.ShadowResolution",  0x1416b9a10, 0x1416b4b50, nullptr, nullptr, 0 },
    { "GrShadowSettings",                   0x1416c70c0, 0x1416bfeb0, nullptr, nullptr, 1 },
    { "GrPluginPlanarShadowCombiner.ShadowQuality", 0x1416bdcc0 - 0x10, 0x1416bb1e0, nullptr, nullptr, 2 },
};
static thread_local int t_capIdx = -1; static thread_local void* t_capPtr = nullptr;

template<int I> static void* __fastcall hk_Lookup(void* map, void* key) {
    void* r = s_p[I].oLookup(map, key);
    if (t_capIdx == I) t_capPtr = r;
    return r;
}
// resolucion pedida para el mapa de sombras del sol: [Motor] sombra_resolucion manda; si no, el menu (x142... y142 = 1 -> 5120).
// El juego apila las 3 cascadas en vertical (4096 x 12288 en calidad alta) y D3D11 no admite texturas de mas de 16384:
// 5120 (x3 = 15360) es lo maximo que entra; 8192 (el preset maximo de Konami) no se podria crear en PC.
static int WantShadowRes() {
    if (g_cfg.motorShadowRes > 0) return (std::min)(g_cfg.motorShadowRes, 5440);
    return g_cfg.live[142][1] > 0.5f ? 5120 : 0;
}
static void Apply(int i, void* p) {
    if (!p) { Log("motor: %s leido pero no se pudo ubicar la estructura", s_p[i].name); return; }
    int* v = (int*)p; float* f = (float*)p;
    int want = WantShadowRes();
    if (i == 0) {
        Log("motor: %s = %d", s_p[i].name, v[0]);
        if (want > 0 && v[0] > 0 && v[0] != want) { Log("motor:   -> %d (sombras del sol mas finas)", want); v[0] = want; }
    } else if (i == 1) {
        Log("motor: %s: direccional %d, spot %d, point %d, escala de cascadas %.3f, mezcla de cascadas %.3f", s_p[i].name, v[0], v[1], v[2], f[3], f[4]);
        if (want > 0 && v[0] > 0 && v[0] != want) { Log("motor:   direccional -> %d", want); v[0] = want; }
        if (g_cfg.motorCascadeScale > 0.0f && f[3] > 0.0f) { Log("motor:   escala de cascadas -> %.3f", g_cfg.motorCascadeScale); f[3] = g_cfg.motorCascadeScale; }
    } else {
        Log("motor: %s = %d", s_p[i].name, v[0]);
    }
}
template<int I> static int __fastcall hk_Reader(void* self, void* L, void* a3, void* key) {
    t_capIdx = I; t_capPtr = nullptr;
    int r = s_p[I].oReader(self, L, a3, key);
    t_capIdx = -1;
    Apply(I, t_capPtr);
    return r;
}

static bool SigOk(uintptr_t a, const unsigned char* sig, size_t n) {
    MEMORY_BASIC_INFORMATION mi{};
    if (!VirtualQuery((void*)a, &mi, sizeof mi) || mi.State != MEM_COMMIT || (mi.Protect & (PAGE_NOACCESS | PAGE_GUARD))) return false;
    return memcmp((const void*)a, sig, n) == 0;
}

void ExePatchInstall() {
    if (!g_cfg.motorPatch) { Log("motor: parches en memoria apagados (motor = 0)"); return; }
    HMODULE mod = GetModuleHandleW(nullptr);
    auto dos = (const IMAGE_DOS_HEADER*)mod; auto nt = (const IMAGE_NT_HEADERS64*)((const char*)mod + dos->e_lfanew);
    if ((uintptr_t)mod != 0x140000000ull || nt->FileHeader.TimeDateStamp != kExeStamp) {
        Log("motor: exe distinto (base %p, sello %08X): sin parches", (void*)mod, (unsigned)nt->FileHeader.TimeDateStamp); return;
    }
    void* readers[3] = { (void*)&hk_Reader<0>, (void*)&hk_Reader<1>, (void*)&hk_Reader<2> };
    void* lookups[3] = { (void*)&hk_Lookup<0>, (void*)&hk_Lookup<1>, (void*)&hk_Lookup<2> };
    int n = 0;
    for (int i = 0; i < 3; i++) {
        Patch& p = s_p[i];
        if (!SigOk(p.reader, kReaderSig, sizeof kReaderSig) || !(SigOk(p.lookup, kLookupSig, sizeof kLookupSig) || SigOk(p.lookup, kLookupSig2, sizeof kLookupSig2))) { Log("motor: %s: la firma no coincide, se omite", p.name); continue; }
        if (MH_CreateHook((void*)p.lookup, lookups[i], (void**)&p.oLookup) != MH_OK || MH_CreateHook((void*)p.reader, readers[i], (void**)&p.oReader) != MH_OK) { Log("motor: %s: no se pudo enganchar", p.name); continue; }
        MH_EnableHook((void*)p.lookup); MH_EnableHook((void*)p.reader); n++;
    }
    Log("motor: %d lectores de configuracion enganchados (sombra_resolucion = %d, sombra_cascadas = %.2f)", n, g_cfg.motorShadowRes, g_cfg.motorCascadeScale);
}

// ---------------------------------------------------------------- LOD de modelos (20/10, x142)
// El motor elige el nivel de detalle de cada modelo (jugadores, publico, estadio) con un factor de tamano en pantalla que
// usa una "resolucion de LOD" global (0x14374cd94; en PES 2021 vale 1800 aunque la pantalla sea 1080: Konami ya lo sube).
// Funcion del motor en 0x141686380: factor = resolucion x LodScale x ModelLodScale / ... -> mas resolucion = cada modelo se
// considera mas grande en pantalla = conserva la malla detallada hasta mas lejos. La DLL la multiplica por x142 (1 = juego).
// Si el juego la cambia (menu de opciones) se toma el valor nuevo como base.
// ---------------------------------------------------------------- el sol que gira con la camara (27/10, sol_parche)
// Registro de la partida 27fdac4 (27/10): la luz del sol en espacio de vista que el motor sube al cbuffer de la luz es
// luz_vista = A x sol_cielo con A = vista -> mundo (la traspuesta de la que corresponde): la luz gira el doble de lo que gira
// la camara y solo coincide con el cielo en la camara de TV. El shadow map se arma con esa misma luz, por eso sol y sombra
// pegan de otro lado al cambiar de camara. La cuenta esta en 0x14171e220 (rcx = render, rdx = camara, r8 = luz; la llama el
// bucle de luces de 0x1416ee820): en 0x14171e2a7 hace v = d.x * fila0 + d.y * fila1 + d.z * fila2 con las filas de la matriz de
// vista en rdx + 0x1f0 (la misma disposicion que m_view del cbuffer, donde el shader proyecta con las columnas). El parche
// reescribe esos 57 bytes para que haga v = (fila0 . d, fila1 . d, fila2 . d), con el mismo largo y los mismos registros
// (xmm0 queda con la constante x [r8+0x40] como antes; xmm1 y xmm3 ya eran descartables). Usa insertps (SSE4.1) y haddps (SSE3).
static const uintptr_t kSunFixAt = 0x14171e2a7ull;
static const unsigned char kSunFixOld[57] = {
    0x0f,0x28,0xd1, 0x0f,0x28,0xc1, 0x0f,0xc6,0xd1,0x55, 0x0f,0x59,0x92,0x00,0x02,0x00,0x00, 0x0f,0xc6,0xc1,0x00,
    0x0f,0x59,0x82,0xf0,0x01,0x00,0x00, 0x0f,0xc6,0xc9,0xaa, 0x0f,0x59,0x8a,0x10,0x02,0x00,0x00, 0x0f,0x58,0xd0,
    0x0f,0x28,0x05,0xb8,0xcd,0x2e,0x01, 0x41,0x0f,0x59,0x40,0x40, 0x0f,0x58,0xd1 };
static const unsigned char kSunFixNew[57] = {
    0x66,0x0f,0x3a,0x21,0xc9,0x08,            // insertps xmm1,xmm1,8   (w = 0: la fila 3 no entra)
    0x0f,0x28,0x92,0xf0,0x01,0x00,0x00,       // movaps xmm2,[rdx+1f0]
    0x0f,0x59,0xd1,                           // mulps  xmm2,xmm1
    0x0f,0x28,0x82,0x00,0x02,0x00,0x00,       // movaps xmm0,[rdx+200]
    0x0f,0x59,0xc1,                           // mulps  xmm0,xmm1
    0x0f,0x59,0x8a,0x10,0x02,0x00,0x00,       // mulps  xmm1,[rdx+210]
    0xf2,0x0f,0x7c,0xd0,                      // haddps xmm2,xmm0      -> (f0.d parcial, f1.d parcial)
    0xf2,0x0f,0x7c,0xc9,                      // haddps xmm1,xmm1
    0xf2,0x0f,0x7c,0xd1,                      // haddps xmm2,xmm1      -> (f0.d, f1.d, f2.d, f2.d)
    0x0f,0x28,0x05,0xb5,0xcd,0x2e,0x01,       // movaps xmm0,[rip+...] = 0x142a0b090 (la misma constante, 3 bytes antes)
    0x41,0x0f,0x59,0x40,0x40 };               // mulps  xmm0,[r8+40]
static bool s_sunFixDone = false; static int s_sunFixTries = 0;
static void SunFixPresent() {
    if (s_sunFixDone || !g_cfg.motorSunFix) return;
    if (!SigOk(kSunFixAt, kSunFixOld, sizeof kSunFixOld)) {
        if (SigOk(kSunFixAt, kSunFixNew, sizeof kSunFixNew)) { s_sunFixDone = true; Log("motor: sol_parche ya estaba puesto"); return; }
        if (++s_sunFixTries == 30) Log("motor: sol_parche: los bytes de 0x14171e2a7 no coinciden con los esperados (exe distinto?): no se parchea");
        return;
    }
    // ningun otro hilo puede estar ejecutando esos bytes mientras se reescriben: se suspenden todos y se mira su RIP
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
    if (snap == INVALID_HANDLE_VALUE) return;
    std::vector<HANDLE> held; bool busy = false;
    THREADENTRY32 te{}; te.dwSize = sizeof te; DWORD me = GetCurrentThreadId(), pid = GetCurrentProcessId();
    for (BOOL ok = Thread32First(snap, &te); ok; ok = Thread32Next(snap, &te)) {
        if (te.th32OwnerProcessID != pid || te.th32ThreadID == me) continue;
        HANDLE th = OpenThread(THREAD_GET_CONTEXT | THREAD_SUSPEND_RESUME, FALSE, te.th32ThreadID);
        if (!th) continue;
        if (SuspendThread(th) == (DWORD)-1) { CloseHandle(th); continue; }
        held.push_back(th);
        CONTEXT c{}; c.ContextFlags = CONTEXT_CONTROL;
        if (GetThreadContext(th, &c) && c.Rip >= kSunFixAt - 0x100 && c.Rip < kSunFixAt + sizeof kSunFixOld + 0x100) busy = true;
    }
    CloseHandle(snap);
    bool written = false;
    if (!busy) {
        DWORD old = 0;
        if (VirtualProtect((void*)kSunFixAt, sizeof kSunFixNew, PAGE_EXECUTE_READWRITE, &old)) {
            memcpy((void*)kSunFixAt, kSunFixNew, sizeof kSunFixNew);
            DWORD tmp = 0; VirtualProtect((void*)kSunFixAt, sizeof kSunFixNew, old, &tmp);
            FlushInstructionCache(GetCurrentProcess(), (void*)kSunFixAt, sizeof kSunFixNew);
            written = true;
        }
    }
    for (HANDLE th : held) { ResumeThread(th); CloseHandle(th); }
    if (written) { s_sunFixDone = true; Log("motor: sol_parche puesto en 0x14171e2a7: el sol en vista se calcula con las columnas de la matriz de vista (luz y sombra fijas al cielo)"); }
    else if (!busy) { s_sunFixDone = true; Log("motor: sol_parche: no se pudo escribir el codigo (VirtualProtect)"); }
}

// ---------------------------------------------------------------- la sombra que gira con la camara (27/10, sombra_parche)
// Con sol_parche la luz queda fija al cielo, pero m_shadowProjection (cbuffer de escena b2, id 0xc2) seguia en
// cielo + 2 x (camara + 90) (hasta 89 grados; 0 solo en TV). La matriz de la camara del motor (camara + 0x1f0, log
// "sol: matriz de vista del motor") es mundo -> vista en convencion de fila con la traslacion bien (fila 3) pero la rotacion
// 3x3 TRASPUESTA (la misma confusion que corrige sol_parche). El motor la invierte y la multiplica por la matriz de la luz:
//   * 0x1416de354 (escena: m_shadowProjection, la que usan las pasadas del sol para la sombra proyectada)
//   * 0x14171e34a (luz direccional: b5 c9..c12 = m_localParam[0..3], la proyeccion de g_CloudTexture = sombra estatica
//     del estadio y de las nubes)
// El parche reemplaza las cuatro cargas por un salto a codigo propio que carga la misma matriz con la 3x3 traspuesta (fila 3
// igual) y vuelve. En TV (rotacion simetrica) da exactamente lo mismo que el juego. Emulado con unicorn sobre los bytes del
// juego con las matrices reales del log: reproduce lo medido sin parche (74.1 / 0.0 / 3.1 grados) y da 0.0 con el parche.
// (La primera version, 7a8f7d8, trasponia la matriz entera en 0x14171e34a sola: no tocaba la sombra del sol.)
// sombra_parche: 0 = como el juego, 1 = (31/10) corrige la camara de sombras en el exe (0x1416c61e9, abajo), 2 = la
// correccion vieja de m_shadowProjection en el cbuffer de escena (hooks.cpp; no sirve sola), 3 = solo registro (sin corregir: anota las matrices de la camara, la del cuadro anterior y las del shader).
static const uintptr_t kShadowFixAt = 0x14171e34aull, kShadowFixBack = 0x14171e37aull;
static const unsigned char kShadowFixOld[48] = {
    0x0f,0x28,0xb2,0x00,0x02,0x00,0x00, 0x44,0x0f,0x28,0xa2,0x20,0x02,0x00,0x00, 0x44,0x0f,0x28,0xd6,
    0xf3,0x41,0x0f,0x10,0x98,0xdc,0x00,0x00,0x00, 0x41,0x0f,0x28,0xe4, 0x44,0x0f,0x28,0xba,0x10,0x02,0x00,0x00,
    0x44,0x0f,0x28,0x8a,0xf0,0x01,0x00,0x00 };
static const unsigned char kCaveLoadT[] = {          // carga las 4 filas y las traspone (xmm9, xmm6, xmm15, xmm12)
    0x44,0x0f,0x28,0x8a,0xf0,0x01,0x00,0x00, 0x0f,0x28,0xb2,0x00,0x02,0x00,0x00, 0x44,0x0f,0x28,0xba,0x10,0x02,0x00,0x00,
    0x44,0x0f,0x28,0xa2,0x20,0x02,0x00,0x00,
    0x45,0x0f,0x28,0xd1, 0x44,0x0f,0x14,0xd6, 0x41,0x0f,0x28,0xe1, 0x0f,0x15,0xe6, 0x41,0x0f,0x28,0xef, 0x41,0x0f,0x14,0xec,
    0x45,0x0f,0x28,0xdf, 0x45,0x0f,0x15,0xdc, 0x45,0x0f,0x28,0xca, 0x44,0x0f,0x16,0xcd, 0x0f,0x28,0xf5, 0x41,0x0f,0x12,0xf2,
    0x44,0x0f,0x28,0xfc, 0x45,0x0f,0x16,0xfb, 0x45,0x0f,0x28,0xe3, 0x44,0x0f,0x12,0xe4 };
static const unsigned char kCaveKeepT[] = {          // la columna 3 y la fila 3 como estaban (queda traspuesta solo la 3x3)
    0x66,0x44,0x0f,0x3a,0x21,0x8a,0xfc,0x01,0x00,0x00,0x30, 0x66,0x0f,0x3a,0x21,0xb2,0x0c,0x02,0x00,0x00,0x30,
    0x66,0x44,0x0f,0x3a,0x21,0xba,0x1c,0x02,0x00,0x00,0x30, 0x44,0x0f,0x28,0xa2,0x20,0x02,0x00,0x00 };
static const unsigned char kCaveTail[] = {           // movss xmm3,[r8+dc]; movaps xmm10,xmm6; movaps xmm4,xmm12; jmp [rip+0]
    0xf3,0x41,0x0f,0x10,0x98,0xdc,0x00,0x00,0x00, 0x44,0x0f,0x28,0xd6, 0x41,0x0f,0x28,0xe4, 0xff,0x25,0x00,0x00,0x00,0x00 };
// escena (0x1416de354, rbx = camara): carga xmm10/xmm9/xmm0/xmm12 con la 3x3 traspuesta (w = 0) y vuelve a 0x1416de373
static const uintptr_t kSceneFixAt = 0x1416de354ull, kSceneFixBack = 0x1416de373ull;
static const unsigned char kSceneFixOld[31] = {
    0x44,0x0f,0x28,0x93,0xf0,0x01,0x00,0x00, 0x44,0x0f,0x28,0x8b,0x00,0x02,0x00,0x00, 0x0f,0x28,0x83,0x10,0x02,0x00,0x00,
    0x44,0x0f,0x28,0xa3,0x20,0x02,0x00,0x00 };
static const unsigned char kSceneCaveT[] = {          // traspone la 3x3 de xmm10/xmm9/xmm0 (ya cargadas), w = 0
    0x41,0x0f,0x28,0xca, 0x41,0x0f,0x14,0xc9, 0x41,0x0f,0x28,0xd2, 0x41,0x0f,0x15,0xd1, 0x0f,0x57,0xe4, 0x0f,0x28,0xd8,
    0x0f,0x14,0xdc, 0x0f,0x28,0xe8, 0x0f,0x15,0xec, 0x44,0x0f,0x28,0xd1, 0x44,0x0f,0x16,0xd3, 0x44,0x0f,0x28,0xcb,
    0x44,0x0f,0x12,0xc9, 0x0f,0x28,0xc2, 0x0f,0x16,0xc5 };
// ---------------------------------------------------------------- la camara de sombras del sol (31/10, sombra_parche 1)
// Prueba del 31/10: corregir solo la lectura (sombra_parche 2 en el cbuffer, o w337 en el shader) deja las sombras "en cualquier
// lado": el mapa de sombras se DIBUJA con la misma matriz torcida. La arma 0x1416c2ad0 (rcx = sombra, rdx = ?, r8 = camara):
// base de la luz desde su direccion en mundo (0x1416c0000), caja ortogonal por cascada (0x1416c0320) y, al final (0x1416c61e9),
// carga las 4 filas de la matriz de la camara (+0x1f0: rotacion vista -> mundo, fila 3 = traslacion mundo -> vista), la
// "invierte" (3x3 traspuesta, -t x 3x3 traspuesta) y la multiplica por mundo -> luz. Como la 3x3 ya es vista -> mundo, esa
// inversa queda girada el doble de la camara (igual que el sol sin sol_parche). El resultado va a camara + 0x40 y sombra + 0x70:
// de ahi salen el cbuffer de escena (m_shadowProjection) y la pasada de profundidad, por eso hay que corregirlo en la fuente.
// El parche salta a un codigo propio que carga esas 3 filas TRASPUESTAS (w = 0) y vuelve: la inversa del juego da entonces
// [3x3 ; -t x 3x3] = vista -> mundo de verdad, y la sombra queda fija al cielo con cualquier camara. Se quita en vivo (0).
static const uintptr_t kCasterFixAt = 0x1416c61e9ull, kCasterFixBack = 0x1416c6216ull;
static const unsigned char kCasterFixOld[45] = {
    0x41,0x0f,0x28,0xa5,0xf0,0x01,0x00,0x00, 0x0f,0x29,0xa5,0x90,0x05,0x00,0x00,     // movaps xmm4,[r13+1f0]; movaps [rbp+590],xmm4
    0x41,0x0f,0x28,0xad,0x00,0x02,0x00,0x00, 0x0f,0x29,0xad,0xa0,0x05,0x00,0x00,     // movaps xmm5,[r13+200]; movaps [rbp+5a0],xmm5
    0x41,0x0f,0x28,0x9d,0x10,0x02,0x00,0x00, 0x0f,0x29,0x9d,0xb0,0x05,0x00,0x00 };   // movaps xmm3,[r13+210]; movaps [rbp+5b0],xmm3
static const unsigned char kCasterCave[] = {
    0x41,0x0f,0x28,0xa5,0xf0,0x01,0x00,0x00,  // movaps xmm4,[r13+1f0]   fila 0 (A)
    0x41,0x0f,0x28,0xad,0x00,0x02,0x00,0x00,  // movaps xmm5,[r13+200]   fila 1 (B)
    0x41,0x0f,0x28,0x9d,0x10,0x02,0x00,0x00,  // movaps xmm3,[r13+210]   fila 2 (C)
    0x0f,0x57,0xd2,                           // xorps xmm2,xmm2
    0x0f,0x28,0xc4, 0x0f,0x14,0xc5,           // movaps xmm0,xmm4; unpcklps xmm0,xmm5  -> (A0 B0 A1 B1)
    0x0f,0x28,0xcb, 0x0f,0x14,0xca,           // movaps xmm1,xmm3; unpcklps xmm1,xmm2  -> (C0 0 C1 0)
    0x0f,0x15,0xe5,                           // unpckhps xmm4,xmm5                    -> (A2 B2 A3 B3)
    0x0f,0x15,0xda,                           // unpckhps xmm3,xmm2                    -> (C2 0 C3 0)
    0x0f,0x28,0xe9, 0x0f,0x12,0xe8,           // movaps xmm5,xmm1; movhlps xmm5,xmm0   -> (A1 B1 C1 0) = fila 1 traspuesta
    0x0f,0x16,0xc1,                           // movlhps xmm0,xmm1                     -> (A0 B0 C0 0) = fila 0 traspuesta
    0x0f,0x16,0xe3,                           // movlhps xmm4,xmm3                     -> (A2 B2 C2 0) = fila 2 traspuesta
    0x0f,0x28,0xdc, 0x0f,0x28,0xe0,           // movaps xmm3,xmm4; movaps xmm4,xmm0
    0x0f,0x29,0xa5,0x90,0x05,0x00,0x00,       // movaps [rbp+590],xmm4
    0x0f,0x29,0xad,0xa0,0x05,0x00,0x00,       // movaps [rbp+5a0],xmm5
    0x0f,0x29,0x9d,0xb0,0x05,0x00,0x00,       // movaps [rbp+5b0],xmm3
    0xff,0x25,0x00,0x00,0x00,0x00 };          // jmp [rip+0] -> kCasterFixBack
static bool s_casterOn = false; static int s_casterTries = 0;
static bool s_shadowFixDone = false, s_sceneFixDone = false; static int s_shadowFixTries = 0, s_sceneFixTries = 0;
static unsigned char* s_cave = nullptr;
static volatile uintptr_t* s_caveCam = nullptr; static volatile uintptr_t* s_caveObj = nullptr; static double s_camLogT = 0; static int s_camLogs = 0;

// Escribe codigo del juego con los demas hilos suspendidos; si alguno esta cerca de esos bytes no se escribe (se reintenta).
static int WriteGameCode(uintptr_t at, const void* bytes, size_t n) {   // 1 escrito, 0 ocupado, -1 error
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
    if (snap == INVALID_HANDLE_VALUE) return 0;
    std::vector<HANDLE> held; bool busy = false;
    THREADENTRY32 te{}; te.dwSize = sizeof te; DWORD me = GetCurrentThreadId(), pid = GetCurrentProcessId();
    for (BOOL ok = Thread32First(snap, &te); ok; ok = Thread32Next(snap, &te)) {
        if (te.th32OwnerProcessID != pid || te.th32ThreadID == me) continue;
        HANDLE th = OpenThread(THREAD_GET_CONTEXT | THREAD_SUSPEND_RESUME, FALSE, te.th32ThreadID);
        if (!th) continue;
        if (SuspendThread(th) == (DWORD)-1) { CloseHandle(th); continue; }
        held.push_back(th);
        CONTEXT c{}; c.ContextFlags = CONTEXT_CONTROL;
        if (GetThreadContext(th, &c) && c.Rip >= at - 0x100 && c.Rip < at + n + 0x100) busy = true;
    }
    CloseHandle(snap);
    int r = 0;
    if (!busy) {
        DWORD old = 0; r = -1;
        if (VirtualProtect((void*)at, n, PAGE_EXECUTE_READWRITE, &old)) {
            memcpy((void*)at, bytes, n);
            DWORD tmp = 0; VirtualProtect((void*)at, n, old, &tmp);
            FlushInstructionCache(GetCurrentProcess(), (void*)at, n);
            r = 1;
        }
    }
    for (HANDLE th : held) { ResumeThread(th); CloseHandle(th); }
    return r;
}


// (31/10) sombra_parche 1: pone (o quita, si vuelve a 0 en vivo) el salto de 0x1416c61e9 al codigo propio de 0x300 de la cueva.
static void CasterFixPresent() {
    bool want = g_cfg.motorShadowFix == 1 || g_cfg.motorShadowFix == 4;   // 4 = exe + cbuffer (por si el cbuffer no sale de camara + 0x40)
    if (want == s_casterOn || s_casterTries >= 30) return;
    if (!s_cave) {
        s_cave = (unsigned char*)VirtualAlloc(nullptr, 4096, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
        if (!s_cave) { s_casterTries = 30; Log("motor: sombra_parche: no se pudo reservar memoria para el codigo"); return; }
    }
    static bool caveReady = false;
    if (!caveReady) {
        unsigned char* q = s_cave + 0x300;
        // (01/11) registro: mov [rip+d], r13 (la camara) en 0x3e0 y mov [rip+d], r12d (mascara de la traslacion) en 0x3e8
        int32_t d1 = (int32_t)((intptr_t)(s_cave + 0x3e0) - (intptr_t)(q + 7));
        q[0] = 0x4c; q[1] = 0x89; q[2] = 0x2d; memcpy(q + 3, &d1, 4); q += 7;
        int32_t d2 = (int32_t)((intptr_t)(s_cave + 0x3e8) - (intptr_t)(q + 7));
        q[0] = 0x44; q[1] = 0x89; q[2] = 0x25; memcpy(q + 3, &d2, 4); q += 7;
        memset(s_cave + 0x3e0, 0, 16);
        memcpy(q, kCasterCave, sizeof kCasterCave); q += sizeof kCasterCave;
        uint64_t back = kCasterFixBack; memcpy(q, &back, 8);
        FlushInstructionCache(GetCurrentProcess(), s_cave + 0x300, 0x100);
        caveReady = true;
    }
    if (want) {
        if (!SigOk(kCasterFixAt, kCasterFixOld, sizeof kCasterFixOld)) {
            if (++s_casterTries == 30) Log("motor: sombra_parche: los bytes de 0x1416c61e9 no coinciden con los esperados (exe distinto u otro mod): la camara de sombras no se parchea");
            return;
        }
        unsigned char j[45]; memset(j, 0x90, sizeof j); j[0] = 0xff; j[1] = 0x25; memset(j + 2, 0, 4); uint64_t t = (uint64_t)(uintptr_t)(s_cave + 0x300); memcpy(j + 6, &t, 8);
        int r = WriteGameCode(kCasterFixAt, j, sizeof j);
        if (r == 1) { s_casterOn = true; s_casterTries = 0; Log("motor: sombra_parche 1 puesto en 0x1416c61e9: la camara de sombras del sol se arma con la rotacion de la camara traspuesta (mapa de sombras y m_shadowProjection fijos al cielo)"); }
        else if (r < 0) { s_casterTries = 30; Log("motor: sombra_parche: no se pudo escribir 0x1416c61e9 (VirtualProtect)"); }
    } else {
        int r = WriteGameCode(kCasterFixAt, kCasterFixOld, sizeof kCasterFixOld);
        if (r == 1) { s_casterOn = false; Log("motor: sombra_parche 1 quitado de 0x1416c61e9 (camara de sombras como el juego)"); }
        else if (r < 0) { s_casterTries = 30; Log("motor: sombra_parche: no se pudo restaurar 0x1416c61e9"); }
    }
}

static void ShadowFixPresent() {
    // (27/10) los modos 1 y 2 ya no tocan el exe: la matriz se corrige en el cbuffer de escena (hooks.cpp, SceneShadowFix).
    // El sitio 0x1416de354 resulto ser la reproyeccion de la camara (vista del cuadro anterior x inversa de la actual): trasponerla
    // rompia el TAA ("se ve peor"). Solo el modo 3 engancha ahi, sin cambiar nada, para anotar las matrices.
    CasterFixPresent();   // (31/10) sombra_parche 1: la camara de sombras en el exe
    if ((s_shadowFixDone && s_sceneFixDone) || g_cfg.motorShadowFix != 3) return;
    if (!s_cave) {
        s_cave = (unsigned char*)VirtualAlloc(nullptr, 4096, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
        if (!s_cave) { s_shadowFixDone = s_sceneFixDone = true; Log("motor: sombra_parche: no se pudo reservar memoria para el codigo"); return; }
        // 0x000: luz direccional (0x14171e34a). mov [rip + d], rdx guarda la camara en la palabra de 0x200
        unsigned char* p = s_cave;
        unsigned char* movAt = p; p += 7;
        memcpy(p, kCaveLoadT, sizeof kCaveLoadT); p += sizeof kCaveLoadT;
        memcpy(p, kCaveKeepT, sizeof kCaveKeepT); p += sizeof kCaveKeepT;
        memcpy(p, kCaveTail, sizeof kCaveTail); p += sizeof kCaveTail;
        uint64_t back = kShadowFixBack; memcpy(p, &back, 8);
        s_caveCam = (volatile uintptr_t*)(s_cave + 0x200); *s_caveCam = 0;
        int32_t disp = (int32_t)((intptr_t)(s_cave + 0x200) - (intptr_t)(movAt + 7));
        movAt[0] = 0x48; movAt[1] = 0x89; movAt[2] = 0x15; memcpy(movAt + 3, &disp, 4);
        // 0x100: escena (0x1416de354). mov [rip + d], rbx guarda el objeto (camara + matrices de la luz) en la palabra de 0x208;
        // despues las 4 cargas originales y, si no es solo registro (modo 3), la 3x3 traspuesta
        unsigned char* q = s_cave + 0x100;
        s_caveObj = (volatile uintptr_t*)(s_cave + 0x208); *s_caveObj = 0;
        int32_t disp2 = (int32_t)((intptr_t)(s_cave + 0x208) - (intptr_t)(q + 7));
        q[0] = 0x48; q[1] = 0x89; q[2] = 0x1d; memcpy(q + 3, &disp2, 4); q += 7;
        memcpy(q, kSceneFixOld, sizeof kSceneFixOld); q += sizeof kSceneFixOld;
        (void)kSceneCaveT;   // la 3x3 traspuesta ya no se usa (ver arriba)
        static const unsigned char kJmp[] = { 0xff,0x25,0x00,0x00,0x00,0x00 };
        memcpy(q, kJmp, sizeof kJmp); q += sizeof kJmp;
        uint64_t back2 = kSceneFixBack; memcpy(q, &back2, 8);
        FlushInstructionCache(GetCurrentProcess(), s_cave, 4096);
    }
    auto jmpTo = [](unsigned char* out, size_t n, const void* to) {
        memset(out, 0x90, n); out[0] = 0xff; out[1] = 0x25; memset(out + 2, 0, 4); uint64_t t = (uint64_t)(uintptr_t)to; memcpy(out + 6, &t, 8);
    };
    if (!s_sceneFixDone) {
        if (!SigOk(kSceneFixAt, kSceneFixOld, sizeof kSceneFixOld)) {
            if (++s_sceneFixTries == 30) { s_sceneFixDone = true; Log("motor: sombra_parche: los bytes de 0x1416de354 no coinciden con los esperados (exe distinto u otro mod): la sombra del sol no se parchea"); }
        } else {
            unsigned char j[31]; jmpTo(j, sizeof j, s_cave + 0x100);
            int r = WriteGameCode(kSceneFixAt, j, sizeof j);
            if (r == 1) { s_sceneFixDone = true; Log(g_cfg.motorShadowFix == 3 ? "motor: sombra_parche 3 puesto en 0x1416de354: solo registro (las matrices de la camara y de la luz del shadow map van al log, sin corregir nada)"
                                                   : "motor: sombra_parche puesto en 0x1416de354: m_shadowProjection (sombra del sol) se arma con la rotacion de la camara traspuesta (sombra fija al cielo)"); }
            else if (r < 0) { s_sceneFixDone = true; Log("motor: sombra_parche: no se pudo escribir 0x1416de354 (VirtualProtect)"); }
        }
    }
    if (!s_shadowFixDone) {
        if (g_cfg.motorShadowFix != 0) s_shadowFixDone = true;   // 0x14171e34a ya no se parchea (la sombra del estadio queda como el juego)
        else if (!SigOk(kShadowFixAt, kShadowFixOld, sizeof kShadowFixOld)) {
            if (++s_shadowFixTries == 30) { s_shadowFixDone = true; Log("motor: sombra_parche: los bytes de 0x14171e34a no coinciden con los esperados: la sombra del estadio no se parchea"); }
        } else {
            unsigned char j[48]; jmpTo(j, sizeof j, s_cave);
            int r = WriteGameCode(kShadowFixAt, j, sizeof j);
            if (r == 1) { s_shadowFixDone = true; Log("motor: sombra_parche puesto en 0x14171e34a: sombra estatica del estadio y de las nubes (g_CloudTexture) con la rotacion traspuesta"); }
            else if (r < 0) { s_shadowFixDone = true; Log("motor: sombra_parche: no se pudo escribir 0x14171e34a (VirtualProtect)"); }
        }
    }
}

// cada 15 s (12 veces) anota, desde el objeto que lee la cuenta del shadow map (0x1416de354): la matriz de vista del motor
// (+0x1f0), las dos matrices de la luz (+0x2f0 y +0x330) y la rotacion de la luz ([+0x4a0] + 0x30): con eso se ve en cual
// de las dos vive el giro con la camara. Si solo corrio el parche de la luz direccional (0x14171e34a), la camara sola.
static void ShadowFixCamLog() {
    if (s_camLogs >= 12) return;
    double t = Now(); if (t < s_camLogT) return; s_camLogT = t + 15.0;
    uintptr_t obj = s_caveObj ? *s_caveObj : 0, cam = s_caveCam ? *s_caveCam : 0;
    if (!obj && !cam) return;
    uintptr_t base = obj ? obj : cam;
    auto rd = [](uintptr_t at, float* m, size_t n) { SIZE_T got = 0; return ReadProcessMemory(GetCurrentProcess(), (const void*)at, m, n * 4, &got) && got == n * 4; };
    float m[16]; if (!rd(base + 0x1f0, m, 16)) return;
    s_camLogs++;
    Log("sol: matriz de vista del motor (objeto %p, filas) %.3f %.3f %.3f %.3f | %.3f %.3f %.3f %.3f | %.3f %.3f %.3f %.3f | %.3f %.3f %.3f %.3f",
        (void*)base, m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7], m[8], m[9], m[10], m[11], m[12], m[13], m[14], m[15]);
    if (!obj) return;
    float l[16], l2[16]; uintptr_t sub = 0; SIZE_T got = 0;
    if (rd(obj + 0x2f0, l, 16))
        Log("sol: matriz de la luz del shadow map (+0x2f0, filas) %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.3f %.3f %.3f %.3f",
            l[0], l[1], l[2], l[3], l[4], l[5], l[6], l[7], l[8], l[9], l[10], l[11], l[12], l[13], l[14], l[15]);
    if (rd(obj + 0x330, l2, 16))
        Log("sol: segunda matriz de la luz (+0x330, filas) %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.3f %.3f %.3f %.3f",
            l2[0], l2[1], l2[2], l2[3], l2[4], l2[5], l2[6], l2[7], l2[8], l2[9], l2[10], l2[11], l2[12], l2[13], l2[14], l2[15]);
    if (ReadProcessMemory(GetCurrentProcess(), (const void*)(obj + 0x4a0), &sub, 8, &got) && got == 8 && sub && rd(sub + 0x30, l, 12))
        Log("sol: rotacion de la luz ([+0x4a0] + 0x30, filas) %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f",
            l[0], l[1], l[2], l[3], l[4], l[5], l[6], l[7], l[8], l[9], l[10], l[11]);
    if (sub && rd(sub + 0x70, l, 4)) Log("sol: direccion de la luz en mundo ([+0x4a0] + 0x70) %.4f %.4f %.4f %.4f", l[0], l[1], l[2], l[3]);
    // lo que recibe el shader en el mismo momento: m_view (c8) y m_shadowProjection (c12) del cbuffer de escena
    std::vector<float> S;
    if (NamedCBRead("SceneCB", S) && S.size() >= 64) {
        Log("sol: m_view del shader (c8..c11) %.3f %.3f %.3f %.3f | %.3f %.3f %.3f %.3f | %.3f %.3f %.3f %.3f | %.3f %.3f %.3f %.3f",
            S[32], S[33], S[34], S[35], S[36], S[37], S[38], S[39], S[40], S[41], S[42], S[43], S[44], S[45], S[46], S[47]);
        Log("sol: m_shadowProjection del shader (c12..c15) %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.3f %.3f %.3f %.3f",
            S[48], S[49], S[50], S[51], S[52], S[53], S[54], S[55], S[56], S[57], S[58], S[59], S[60], S[61], S[62], S[63]);
    }
}

// (01/11) "segun el estadio las sombras se desfasan" con sombra_parche 1 (55 y 47 si, 34 y 29 no) aunque la direccion coincide:
// cada 15 s (12 veces) anota la camara que recibe el parche (+0x1f0..+0x220), la mascara de la traslacion (r12d), lo que
// sale en camara + 0x40 (vista -> luz) y m_view / m_shadowProjection del shader, para comparar un estadio bueno con uno malo.
static double s_casterLogT = 0; static int s_casterLogs = 0;
static void CasterFixLog() {
    if (s_casterLogs >= 12) return;
    double t = Now(); if (t < s_casterLogT) return; s_casterLogT = t + 15.0;
    uintptr_t cam = (s_casterOn && s_cave) ? *(volatile uintptr_t*)(s_cave + 0x3e0) : 0; unsigned r12 = (s_casterOn && s_cave) ? *(volatile unsigned*)(s_cave + 0x3e8) : 0;
    if (!cam) {   // (02/11) sin el parche: igual se anotan m_view y m_shadowProjection para comparar con la pasada de sombras
        std::vector<float> S0;
        if (NamedCBRead("SceneCB", S0) && S0.size() >= 64 && (S0[48] != 0.0f || S0[49] != 0.0f || S0[50] != 0.0f)) { s_casterLogs++;   // (sin la previa: matriz en 0)
            Log("sombra_parche %d: m_view (c8..c11) %.3f %.3f %.3f %.3f | %.3f %.3f %.3f %.3f | %.3f %.3f %.3f %.3f | %.3f %.3f %.3f %.3f", g_cfg.motorShadowFix,
                S0[32], S0[33], S0[34], S0[35], S0[36], S0[37], S0[38], S0[39], S0[40], S0[41], S0[42], S0[43], S0[44], S0[45], S0[46], S0[47]);
            Log("sombra_parche %d: m_shadowProjection (c12..c15) %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.3f %.3f %.3f %.3f", g_cfg.motorShadowFix,
                S0[48], S0[49], S0[50], S0[51], S0[52], S0[53], S0[54], S0[55], S0[56], S0[57], S0[58], S0[59], S0[60], S0[61], S0[62], S0[63]); }
        return;
    }
    auto rd = [](uintptr_t at, float* m, size_t n) { SIZE_T got = 0; return ReadProcessMemory(GetCurrentProcess(), (const void*)at, m, n * 4, &got) && got == n * 4; };
    float m[20], o[16];
    if (!rd(cam + 0x1f0, m, 20)) return;
    s_casterLogs++;
    Log("sombra_parche 1: camara %p r12d %08X | +0x1f0 %.3f %.3f %.3f %.3f | %.3f %.3f %.3f %.3f | %.3f %.3f %.3f %.3f | +0x220 %.3f %.3f %.3f %.3f | +0x230 %.3f %.3f %.3f %.3f",
        (void*)cam, r12, m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7], m[8], m[9], m[10], m[11], m[12], m[13], m[14], m[15], m[16], m[17], m[18], m[19]);
    if (rd(cam + 0x40, o, 16))
        Log("sombra_parche 1: camara + 0x40 (vista -> luz) %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.3f %.3f %.3f %.3f",
            o[0], o[1], o[2], o[3], o[4], o[5], o[6], o[7], o[8], o[9], o[10], o[11], o[12], o[13], o[14], o[15]);
    std::vector<float> S;
    if (NamedCBRead("SceneCB", S) && S.size() >= 64) {
        Log("sombra_parche 1: m_view (c8..c11) %.3f %.3f %.3f %.3f | %.3f %.3f %.3f %.3f | %.3f %.3f %.3f %.3f | %.3f %.3f %.3f %.3f",
            S[32], S[33], S[34], S[35], S[36], S[37], S[38], S[39], S[40], S[41], S[42], S[43], S[44], S[45], S[46], S[47]);
        Log("sombra_parche 1: m_shadowProjection (c12..c15) %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.4f %.4f %.4f %.4f | %.3f %.3f %.3f %.3f",
            S[48], S[49], S[50], S[51], S[52], S[53], S[54], S[55], S[56], S[57], S[58], S[59], S[60], S[61], S[62], S[63]);
    }
}

// (15/12 tc7k1c, Agustin: "al juego le falta calcular sombras en ciertas partes ... sombras que el juego no considera sombras") SOMBRA DEL
// ESTADIO QUE SIGUE AL SOL. La sombra del techo y las tribunas sobre la cancha es un mapa precalculado (PluginShadow::vf8 -> FUN_1416c0410
// "PrecomputeShadow") que el motor dibuja con la direccion del sol del momento y NO vuelve a dibujar hasta que GrShadowSettings
// (S = *0x143756950) tiene S+0xa1 = 1 (FUN_14175b680 levanta la marca del precalculador y deja S+0xa1 = 0). Con el sol que se mueve
// (Daylight Engine en tiempo real, sol libre) esa sombra quedaba con el sol de la carga: sombras del estadio corridas o que faltan.
// Aca: cuando el sol del mod (fila 111, mundo) giro mas de 0.5 grados desde el ultimo dibujo se escribe S+0xa1 = 1 (como mucho una vez por
// segundo: ExePatchPresent). Solo con el exe conocido y la memoria escribible. [Motor] sombra_estadio_sigue_sol = 0 lo apaga.
// (24/12 tc7k1c) pedirla a mano una vez (rtestadio.cpp): si el partido ya estaba cargado, la geometria del estadio sale de ese dibujo
bool StadiumShadowRedraw() {
    HMODULE mod = GetModuleHandleW(nullptr); auto dos = (const IMAGE_DOS_HEADER*)mod; auto nt = (const IMAGE_NT_HEADERS64*)((const char*)mod + dos->e_lfanew); MEMORY_BASIC_INFORMATION mi{};
    if ((uintptr_t)mod != 0x140000000ull || nt->FileHeader.TimeDateStamp != kExeStamp || !VirtualQuery((void*)0x143756950ull, &mi, sizeof mi) || mi.State != MEM_COMMIT || (mi.Protect & (PAGE_NOACCESS | PAGE_GUARD))) return false;
    const uintptr_t S = *(uintptr_t*)0x143756950ull; if (S < 0x10000ull || !VirtualQuery((void*)(S + 0xa1), &mi, sizeof mi) || mi.State != MEM_COMMIT || !(mi.Protect & (PAGE_READWRITE | PAGE_EXECUTE_READWRITE))) return false;
    *(volatile unsigned char*)(S + 0xa1) = 1; return true;
}
static void StadiumShadowPresent() {
    static int s_ok = -1; static float s_last[3] = { 0, 0, 0 }; static bool s_have = false; static int s_n = 0;
    if (!g_cfg.motorStadiumShadow || s_ok == 0) return;
    uintptr_t* pS = (uintptr_t*)0x143756950ull;
    if (s_ok < 0) {
        HMODULE mod = GetModuleHandleW(nullptr);
        auto dos = (const IMAGE_DOS_HEADER*)mod; auto nt = (const IMAGE_NT_HEADERS64*)((const char*)mod + dos->e_lfanew);
        MEMORY_BASIC_INFORMATION mi{};
        s_ok = ((uintptr_t)mod == 0x140000000ull && nt->FileHeader.TimeDateStamp == kExeStamp && VirtualQuery((void*)pS, &mi, sizeof mi)
             && mi.State == MEM_COMMIT && !(mi.Protect & (PAGE_NOACCESS | PAGE_GUARD))) ? 1 : 0;
        Log("motor: sombra del estadio que sigue al sol %s", s_ok ? "lista" : "no disponible (exe distinto)");
        if (!s_ok) return;
    }
    const float* w = g_cfg.live[312][3] > 0.5f ? g_cfg.live[312] : g_cfg.live[111];   // (26/10) el sol estable: no gira en las repeticiones
    float l2 = w[0] * w[0] + w[1] * w[1] + w[2] * w[2];
    if (l2 < 0.25f || g_cfg.live[114][3] < 0.5f) return;   // sin sol del mod o de noche / nublado
    float il = 1.0f / sqrtf(l2), d[3] = { w[0] * il, w[1] * il, w[2] * il };
    if (!s_have) { s_have = true; for (int k = 0; k < 3; k++) s_last[k] = d[k]; return; }   // el primer dibujo lo hace el juego al cargar
    if (d[0] * s_last[0] + d[1] * s_last[1] + d[2] * s_last[2] > 0.999962f) return;   // menos de 0.5 grados
    uintptr_t S = *pS; if (S < 0x10000ull) return;
    MEMORY_BASIC_INFORMATION mi{};
    if (!VirtualQuery((void*)(S + 0xa1), &mi, sizeof mi) || mi.State != MEM_COMMIT || !(mi.Protect & (PAGE_READWRITE | PAGE_EXECUTE_READWRITE))) return;
    *(volatile unsigned char*)(S + 0xa1) = 1;
    for (int k = 0; k < 3; k++) s_last[k] = d[k];
    if (s_n < 20 || (s_n % 200) == 0) Log("motor: sombra del estadio redibujada con el sol nuevo (%d): %.3f %.3f %.3f, altura %.1f", s_n + 1, d[0], d[1], d[2], g_cfg.live[111][3]);
    s_n++;
}

static int s_lodBase = -1, s_lodLast = -1; static bool s_lodChecked = false, s_lodOk = false; static double s_lodT = 0;
// ---------------------------------------------------------------- (21/12) FRANJA DE LAS CASCADAS DEL SOL (fila 804)
// PluginShadow::MainExec (0x1416c2ad0, rcx = PluginShadow). Leido del exe (21/12, desensamblado de 0x1416c320a..0x1416c32cb): con
// el bit 1 de PS+0x124 el juego recorta el inicio y el fin de las 3 cascadas a la franja de profundidad donde hay jugadores:
// cerca = max(cerca de la camara, PS+0x100), lejos = min(fin de la sombra, PS+0x104) (PS+0x104 = jugador mas lejano + 10 m, lo pone
// SceneUpdateJob FUN_1419b0310 cada cuadro). Las 3 cascadas se reparten esa franja: franja mas corta = mas texeles por cm.
// El gancho (1) REGISTRA cada 10 s que franja usa cada camara (para saber cuanto detalle hay hoy) y (2) con la fila 804 achica la
// franja SOLO durante la llamada (el valor del juego se repone al volver):
//   804.x = largo maximo de la franja en metros desde el jugador mas cercano (0 / fila vacia = sin tocar, como el juego)
//   804.y = metros de margen despues del jugador mas lejano (0 = los 10 del juego; minimo 1)
// Lo que quede mas lejos que la franja pierde la sombra de cascada (le queda la precalculada del estadio): por eso viene apagada.
static const uintptr_t kShadowExec = 0x1416c2ad0ull;
static const unsigned char kShadowExecSig[24] = { 0x40,0x55,0x56,0x57,0x41,0x54,0x41,0x55,0x41,0x56,0x41,0x57,0x48,0x8d,0xac,0x24,0x80,0xed,0xff,0xff,0xb8,0x80,0x13,0x00 };
typedef void (*ShadowExecFn)(void*, void*, void*);
static ShadowExecFn o_shadowExec = nullptr;
static std::atomic<int> s_seCalls{0}, s_seRange{0}, s_seSphere{0}, s_seCut{0};
static std::atomic<float> s_seMin{0}, s_seMax{0}, s_seMaxUsed{0};
// (24/12 tc7k1c) la pasada de la sombra del estadio (0x1416c0410) corre DENTRO de esta funcion: si el pedido (S+0xa1) o el trabajo de varios cuadros
// (ShadowRendering = PS+0x128: +0x1c activo, +0x28 cuadro, +0x2c cuantos) estan prendidos. Se cuenta para saber si el motor la hizo cuando se la pidieron
static std::atomic<int> s_spPed{0}, s_spRun{0}, s_spStep{-1}, s_spOf{-1};
std::string StadiumPassText() {
    char t[160]; if (!o_shadowExec) return "sin gancho en la pasada de sombras";
    snprintf(t, sizeof t, "el motor tomo el pedido %d veces y dibujo la pasada en %d cuadros (paso %d de %d)", s_spPed.exchange(0), s_spRun.exchange(0), s_spStep.load(), s_spOf.load()); return t;
}
// (31/12 tc7k1c, Agustin: "opciones de mezclar las sombras originales del motor y recalcularlas en tiempo real o con mejor calidad") TRAMOS DE LA SOMBRA DEL
// SOL (fila 914). Leido de 0x1416c2ad0: la luz elegida (PS+0x60) trae +0x60 sesgo, +0x68 alcance, +0x6c primer tramo, +0x70 extra, +0x74 desvanecido. Los
// cortes salen de ahi en cada cuadro: base = cerca + primer; corte i = base x (alcance / base)^(i / 3), pero el bucle DIBUJA SOLO
// 3 tramos (0x1416c2ad0, local_1378 < 3; el atlas es N x 3N): con 35 / 240 la sombra llega a ~126 m, no a 240. Achicar el primero REPARTE distinto: con 12 / 240 los
// tramos quedan en 12 / 33 / 88 (mejor hasta 12, peor de 33 a 66, y de 88 a 126 se pierde). Ademas sube el detalle de los modelos en la sombra (cuesta placa). Con franja de jugadores (bit 2) el juego recalcula el primer tramo y manda la fila 804.
//   914.x = primer tramo en metros (0 = el del estadio), y = alcance en metros (0 = el del estadio), z = multiplica el sesgo (0 = 1), w la escribe la DLL (alcance en uso)
// Se guarda lo del estadio y se repone al volver a 0. Un valor distinto del que puse = el juego cargo otro: pasa a ser la base. El desvanecido que lee el shader
// (ficha luz+0x38, +0x84 = -(alcance + extra - desvanecido), FUN_14171f5b0) se rehace igual que el juego, si no la sombra se cortaria de golpe
struct CasField { float base, put; bool have; };
struct CasLuz { unsigned char* L; CasField f[3]; unsigned uso; };   // por luz: el juego elige la luz por escena y puede alternar
static CasLuz s_cfT[4] = {}; static unsigned s_cfUso = 0; static std::atomic<float> s_cfLog[4] = {}, s_cfBase[3] = {};   // s_cfBase = lo del estadio de la ultima luz (solo registro)
static void CascadeFields(unsigned char* L) {
    static const int kOff[3] = { 0x6c, 0x68, 0x60 };
    float cur[3], extra, fade; for (int i = 0; i < 3; ++i) memcpy(&cur[i], L + kOff[i], 4); memcpy(&extra, L + 0x70, 4); memcpy(&fade, L + 0x74, 4);
    if (!std::isfinite(cur[0]) || !std::isfinite(cur[1]) || !std::isfinite(cur[2]) || !std::isfinite(extra) || !std::isfinite(fade) || cur[0] < 0.0f || cur[1] < 1.0f || cur[1] > 5000.0f || fabsf(cur[2]) > 1.0f) return;
    int e = -1, old = 0; for (int i = 0; i < 4; ++i) { if (s_cfT[i].L == L) e = i; if (s_cfT[i].uso < s_cfT[old].uso) old = i; }
    if (e < 0) { e = old; s_cfT[e] = CasLuz{}; s_cfT[e].L = L; }
    s_cfT[e].uso = ++s_cfUso; CasField* s_cf = s_cfT[e].f;
    for (int i = 0; i < 3; ++i) if (!s_cf[i].have || cur[i] != s_cf[i].put) { s_cf[i].base = cur[i]; s_cf[i].put = cur[i]; s_cf[i].have = true; }
    const float x = g_cfg.live[914][0], y = g_cfg.live[914][1], z = g_cfg.live[914][2]; const bool on = !g_cfg.bypass;
    float want[3] = { s_cf[0].base, s_cf[1].base, s_cf[2].base };
    if (on && std::isfinite(y) && y >= 10.0f) want[1] = (std::min)(y, 1000.0f);
    if (on && std::isfinite(x) && x >= 0.5f) want[0] = x;
    if (want[0] != s_cf[0].base || want[1] != s_cf[1].base) want[0] = (std::min)(want[0], want[1] * 0.9f);   // el primer tramo nunca pasa el alcance
    if (on && std::isfinite(z) && z > 0.0f) want[2] = s_cf[2].base * (std::min)(z, 8.0f);
    bool ch = false; for (int i = 0; i < 3; ++i) if (want[i] != cur[i]) { memcpy(L + kOff[i], &want[i], 4); ch = ch || i == 1; } 
    for (int i = 0; i < 3; ++i) s_cf[i].put = want[i];
    if (ch) { unsigned char* d = *(unsigned char**)(L + 0x38); if ((uintptr_t)d >= 0x10000ull && !((uintptr_t)d & 7)) { const float f = -(std::max)(want[1] + extra - fade, 0.0f); memcpy(d + 0x84, &f, 4); } }
    s_cfLog[0].store(want[0], std::memory_order_relaxed); s_cfLog[1].store(want[1], std::memory_order_relaxed); s_cfLog[2].store(want[2], std::memory_order_relaxed); s_cfLog[3].store(extra, std::memory_order_relaxed);
    for (int i = 0; i < 3; ++i) s_cfBase[i].store(s_cf[i].base, std::memory_order_relaxed);
}
static void CascadeFieldsSafe(unsigned char* p) {
    __try { unsigned char* L = *(unsigned char**)(p + 0x60); if ((uintptr_t)L >= 0x10000ull && !((uintptr_t)L & 7)) CascadeFields(L); } __except (EXCEPTION_EXECUTE_HANDLER) {}
}
static void hk_ShadowExec(void* ps, void* a, void* b) {
    unsigned char* p = (unsigned char*)ps;
    if (p) CascadeFieldsSafe(p);
    float oldMax = 0.0f; bool put = false;
    if (p) {
        const unsigned fl = *(const unsigned*)(p + 0x124);
        s_seCalls.fetch_add(1, std::memory_order_relaxed);
        if (fl & 1) s_seSphere.fetch_add(1, std::memory_order_relaxed);
        if (fl & 2) {
            float mn, mx; memcpy(&mn, p + 0x100, 4); memcpy(&mx, p + 0x104, 4);
            s_seRange.fetch_add(1, std::memory_order_relaxed); s_seMin.store(mn, std::memory_order_relaxed); s_seMax.store(mx, std::memory_order_relaxed);
            const float len = g_cfg.live[804][0], mar = g_cfg.live[804][1];
            float nx = mx;
            if (mar >= 1.0f && std::isfinite(mar)) nx = mx - 10.0f + (std::min)(mar, 10.0f);
            if (len >= 2.0f && std::isfinite(len) && std::isfinite(mn)) nx = (std::min)(nx, (std::max)(mn, 0.0f) + len);
            if (std::isfinite(mn) && std::isfinite(mx) && nx < mx && nx > mn + 1.0f) { oldMax = mx; memcpy(p + 0x104, &nx, 4); put = true; s_seCut.fetch_add(1, std::memory_order_relaxed); }
            s_seMaxUsed.store(put ? nx : mx, std::memory_order_relaxed);
        }
    }
    const uintptr_t S = *(uintptr_t*)0x143756950ull; if (S >= 0x10000ull && *(volatile unsigned char*)(S + 0xa1)) s_spPed.fetch_add(1, std::memory_order_relaxed);
    const unsigned char* R = p ? *(unsigned char**)(p + 0x128) : nullptr; int k0 = 0; if ((uintptr_t)R >= 0x10000ull) memcpy(&k0, R + 0x28, 4);
    o_shadowExec(ps, a, b);
    if ((uintptr_t)R >= 0x10000ull) { int k = 0, n = 0; memcpy(&k, R + 0x28, 4); memcpy(&n, R + 0x2c, 4); if (k != k0 || R[0x1c]) { s_spRun.fetch_add(1, std::memory_order_relaxed); s_spStep.store(k); s_spOf.store(n); } }
    if (put) memcpy(p + 0x104, &oldMax, 4);
}
static void ShadowRangePresent() {
    static bool tried = false, ok = false; static double logT = 0.0;
    if (!tried) {
        tried = true;
        if (!SigOk(kShadowExec, kShadowExecSig, sizeof kShadowExecSig)) Log("cascadas (804): la firma de 0x1416c2ad0 no coincide (exe distinto u otro mod): sin registro ni franja");
        else if (MH_CreateHook((void*)kShadowExec, (void*)&hk_ShadowExec, (void**)&o_shadowExec) != MH_OK || MH_EnableHook((void*)kShadowExec) != MH_OK) Log("cascadas (804): no se pudo enganchar 0x1416c2ad0");
        else { ok = true; Log("cascadas (804): enganchado; franja maxima %.1f m, margen %.1f m (0 = como el juego)", g_cfg.live[804][0], g_cfg.live[804][1]); }
    }
    if (!ok) return;
    const double t = Now(); if (t - logT < 10.0) return; logT = t;
    const int c = s_seCalls.exchange(0), r = s_seRange.exchange(0), sp = s_seSphere.exchange(0), cut = s_seCut.exchange(0);
    if (!c) return;
    const float mn = s_seMin.load(), mx = s_seMax.load(), us = s_seMaxUsed.load();
    g_cfg.live[914][3] = s_cfLog[1].load();
    { static float l0 = -1, l1 = -1, l2 = -99; const float q0 = s_cfLog[0].load(), q1 = s_cfLog[1].load(), q2 = s_cfLog[2].load();
      if (q0 != l0 || q1 != l1 || q2 != l2) { l0 = q0; l1 = q1; l2 = q2; Log("sombra del sol del motor (914): primer tramo %.1f m, alcance %.1f m + %.1f, sesgo %.4f (del estadio: %.1f, %.1f, %.4f)", q0, q1, s_cfLog[3].load(), q2, s_cfBase[0].load(), s_cfBase[1].load(), s_cfBase[2].load()); } }
    if (r) Log("cascadas (804) (10 s): %d pasadas, %d con franja de jugadores (ultima: de %.1f a %.1f m de la camara = %.1f m de largo%s), %d con esfera, %d recortadas por la fila 804 (hasta %.1f m)",
               c, r, mn, mx, mx - mn, (mx - mn) > 40.0f ? ", LARGA: poco detalle de cerca" : "", sp, cut, us);
    else   Log("cascadas (804) (10 s): %d pasadas, ninguna con franja de jugadores (cascadas enteras del juego), %d con esfera", c, sp);
}
// la franja que uso el juego en la ultima pasada (para el .txt de las capturas): false = sin franja
bool ShadowRangeInfo(float* mn, float* mx, float* used) {
    if (!o_shadowExec) return false;
    if (mn) *mn = s_seMin.load(); if (mx) *mx = s_seMax.load(); if (used) *used = s_seMaxUsed.load();
    return true;
}

void ExePatchPresent() {
    ShadowRangePresent();
    if (!g_cfg.motorPatch) return;
    double t = Now(); if (t - s_lodT < 1.0) return; s_lodT = t;
    SolRelojPresent();   // (02/11) hora del dia, sol y sunLux del motor (solo registro)
    SunFixPresent();   // (27/10) el sol que gira con la camara
    ShadowFixPresent(); ShadowFixCamLog(); CasterFixLog(); ShadowCasterLogPresent(); StadiumShadowPresent();   // (27/10) la sombra que gira con la camara
    volatile int* g = (volatile int*)0x14374cd94ull;
    if (!s_lodChecked) {
        s_lodChecked = true;
        HMODULE mod = GetModuleHandleW(nullptr);
        auto dos = (const IMAGE_DOS_HEADER*)mod; auto nt = (const IMAGE_NT_HEADERS64*)((const char*)mod + dos->e_lfanew);
        MEMORY_BASIC_INFORMATION mi{};
        s_lodOk = (uintptr_t)mod == 0x140000000ull && nt->FileHeader.TimeDateStamp == kExeStamp && VirtualQuery((void*)g, &mi, sizeof mi)
               && mi.State == MEM_COMMIT && (mi.Protect & (PAGE_READWRITE | PAGE_EXECUTE_READWRITE | PAGE_WRITECOPY | PAGE_EXECUTE_WRITECOPY));
        if (!s_lodOk) { Log("motor: LOD de modelos no disponible (exe distinto o memoria protegida %08X)", (unsigned)mi.Protect); return; }
    }
    if (!s_lodOk) return;
    int cur = *g;
    if (cur <= 100 || cur > 30000) return;
    if (s_lodBase < 0 || (cur != s_lodBase && cur != s_lodLast)) { s_lodBase = cur; Log("motor: resolucion de LOD del juego = %d", cur); }
    float m = g_cfg.live[142][0]; if (m < 1.01f) m = 1.0f; if (m > 3.0f) m = 3.0f;
    int want = (int)(s_lodBase * m + 0.5f);
    if (cur != want) { *g = want; Log("motor: resolucion de LOD %d -> %d (x%.2f: mallas detalladas hasta mas lejos)", cur, want, m); }
    s_lodLast = want;
}

} // namespace fx
