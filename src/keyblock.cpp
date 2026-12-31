// PES21 FX (31/10) - BLOQUEAR LAS TECLAS DEL JUEGO MIENTRAS SE ESCRIBE EN EL MENU (pedido de Agustin)
// El menu (Insert) ya se tragaba los mensajes WM_KEY* cuando ImGui pedia el teclado, pero el juego no lee el teclado por
// mensajes: lo consulta directo (DirectInput8 y/o GetAsyncKeyState / GetKeyState / GetKeyboardState, y WM_INPUT si usa raw
// input). Al escribir en el buscador del menu (Ctrl+F) el juego recibia las mismas teclas y movia menus / jugadores.
// Aca se enganchan esas consultas: mientras g_blockGameKeys esta prendido le devuelven "ninguna tecla apretada" al juego.
// Las llamadas que salen de esta DLL (el menu, las teclas rapidas, ImGui) pasan siempre: se reconoce por la direccion de
// retorno. [PES21FX] bloquear_teclado: 0 = nunca, 1 = solo mientras se escribe en un campo de texto (por defecto),
// 2 = siempre que el menu esta abierto.
#include "core.h"
#include <MinHook.h>
#include "menuvisual.h"   // (14/11 n) MvPadPolling: la lectura del mando de la DLL por winmm pasa siempre
#include <mutex>
#include <algorithm>
#include <cmath>
#include <vector>
#include <intrin.h>
#define DIRECTINPUT_VERSION 0x0800
#include <dinput.h>
#pragma intrinsic(_ReturnAddress)

namespace fx {

std::atomic<bool> g_blockGameKeys{false};
// (14/11, Agustin: "que al abrir el menu con l3+r3 por ejemplo se bloqueen los botones o el juego no los detecte") el MANDO tambien:
// XInputGetState (xinput1_3 que importa el juego, 1_4 y 9_1_0) devuelve el mando quieto y DirectInput (joystick: DualShock /
// DualSense sin Steam Input) devuelve los botones sueltos, la cruceta al centro y los ejes como estaban al abrir. El menu lee el
// mando desde esta DLL (menuvisual.cpp e ImGui): esas llamadas pasan siempre. [PES21FX] bloquear_mando 0 = nunca, 1 = con el menu abierto
std::atomic<bool> g_blockGamePad{false};
// (14/11 n) SHARE / SELECT en la repeticion: mantenido 0.6 s prende / apaga la camara libre (overlay.cpp), pero el juego usa el mismo
// boton para esconder / mostrar su barra de la repeticion, asi que al mantenerlo la barra tambien se escondia y despues no habia barra
// para pasar el mouse. Con g_shareMask (visor de repeticiones abierto, camara_share 1) el juego no ve SHARE mientras esta apretado; si
// se suelta antes de 0.6 s el juego recibe un toque corto (120 ms): esconder / mostrar la barra anda igual que siempre.
std::atomic<bool> g_shareMask{false};
static std::mutex s_shMx; static bool s_shHeld = false; static ULONGLONG s_shDownT = 0, s_shInjUntil = 0;
static bool ShareSee(bool down) {   // lo que el juego debe ver de SHARE con el boton fisico 'down'
    std::lock_guard<std::mutex> lk(s_shMx);
    const ULONGLONG now = GetTickCount64();
    if (!g_shareMask.load(std::memory_order_relaxed) && !s_shHeld) return down || now < s_shInjUntil;
    if (down) { if (!s_shHeld) { s_shHeld = true; s_shDownT = now; } return false; }
    if (s_shHeld) { s_shHeld = false; if (now - s_shDownT < 600) s_shInjUntil = now + 120; }
    return now < s_shInjUntil;
}
static bool ShareActive() { if (g_shareMask.load(std::memory_order_relaxed)) return true; std::lock_guard<std::mutex> lk(s_shMx); return s_shHeld || GetTickCount64() < s_shInjUntil; }
static uintptr_t s_selfB = 0, s_selfE = 0;
// (20/12 tc7k1c, Agustin: "un debug de sss y de piel asi como de luz sombras ... que recorra moviendo las camaras in game con el teclado y
// moviendo lentamente con las flechitas y el analogico") la prueba Debug (pruebacompleta.cpp) mueve la camara DEL JUEGO como si se apretaran
// las flechas y los analogicos: lo que lee el juego (XInput, DirectInput teclado, GetAsyncKeyState / GetKeyState) recibe ademas lo inyectado.
// Ejes en -1..1, dirs: 1 arriba, 2 abajo, 4 izquierda, 8 derecha. Con el mando desconectado, el usuario 0 aparece conectado mientras dura
static std::atomic<bool> s_injOn{false}; static std::atomic<int> s_injAx[4]; static std::atomic<int> s_injDirs{0}; static std::atomic<int> s_injBtn{0}; static std::atomic<unsigned> s_injPk{0};
void KeyInjectSet(float lx, float ly, float rx, float ry, int dirs, int btn) {   // btn: botones de XInput (wButtons) apretados, p. ej. 0x8000 = Y: cambia la camara de la repeticion
    const float a[4] = { lx, ly, rx, ry };
    for (int i = 0; i < 4; i++) s_injAx[i].store((int)lroundf(std::clamp(a[i], -1.0f, 1.0f) * 32767.0f));
    s_injDirs.store(dirs & 15); s_injBtn.store(btn & 0xF3F0); s_injOn.store(lx != 0.0f || ly != 0.0f || rx != 0.0f || ry != 0.0f || (dirs & 15) != 0 || (btn & 0xF3F0) != 0);
}
void KeyInjectOff() { KeyInjectSet(0, 0, 0, 0, 0, 0); }
// (24/12 estudio) mientras el programa Estudio maneja el juego, si NO hay un mando de verdad el mando 0 figura conectado y quieto tambien ENTRE boton
// y boton (si no, el juego lo veria enchufarse y desenchufarse en cada uno). Con un mando de verdad enchufado no cambia nada: sigue todo por el camino
// de siempre (bloqueo con el menu abierto, SHARE). estudio.cpp anota los botones que ve el juego (EstudioMando)
static std::atomic<bool> s_injConn{false};
void KeyInjectConnect(bool on) { s_injConn.store(on); }
void EstudioMando(unsigned botones, int lx, int ly);
// (23/12, Agustin: "revisa que mueva correctamente la camara") tres pruebas apretaron teclas y la camara no se movio ni un centimetro (0.00 m) sin que
// nada lo dijera. Cuantas veces leyo el juego cada entrada MIENTRAS habia algo inyectado: si todas dan 0, el juego lee por otro lado
static std::atomic<unsigned> s_rd[4];   // 0 GetAsyncKeyState / GetKeyState / GetKeyboardState, 1 DirectInput estado, 2 DirectInput buffer, 3 XInput
static void Rd(int i) { if (s_injOn.load(std::memory_order_relaxed)) s_rd[i].fetch_add(1, std::memory_order_relaxed); }
void KeyInjectReads(unsigned out[4]) { for (int i = 0; i < 4; i++) out[i] = s_rd[i].load(); }
static bool InjVk(int vk) { if (!s_injOn.load(std::memory_order_relaxed)) return false; const int d = s_injDirs.load(std::memory_order_relaxed);
    return (vk == VK_UP && (d & 1)) || (vk == VK_DOWN && (d & 2)) || (vk == VK_LEFT && (d & 4)) || (vk == VK_RIGHT && (d & 8)); }
static SHORT AddAx(SHORT v, int add) { return (SHORT)std::clamp((int)v + add, -32767, 32767); }

static std::atomic<int> s_hits[7];   // + 5 XInput, 6 DirectInput joystick   // 0 DirectInput estado, 1 DirectInput datos, 2 GetAsyncKeyState, 3 GetKeyState, 4 GetKeyboardState
static const char* const kHitName[7] = { "DirectInput (estado)", "DirectInput (buffer)", "GetAsyncKeyState", "GetKeyState", "GetKeyboardState", "XInput (mando)", "DirectInput (mando)" };

static bool FromSelf(void* ra) { const uintptr_t a = (uintptr_t)ra; return a >= s_selfB && a < s_selfE; }
static void Hit(int i) { if (s_hits[i].fetch_add(1) == 0) Log(i >= 5 ? "mando: el juego lee por %s (bloqueado con el menu abierto)" : "teclado: el juego lee por %s (bloqueado mientras escribis en el menu)", kHitName[i]); }

typedef SHORT(WINAPI* PFN_GAKS)(int);
typedef SHORT(WINAPI* PFN_GKS)(int);
typedef BOOL(WINAPI* PFN_GKBS)(PBYTE);
static PFN_GAKS o_GetAsyncKeyState = nullptr;
static PFN_GKS o_GetKeyState = nullptr;
static PFN_GKBS o_GetKeyboardState = nullptr;

static bool ArrowVk(int vk) { return vk >= VK_LEFT && vk <= VK_DOWN; }
static SHORT WINAPI hk_GetAsyncKeyState(int vk) {
    if (ArrowVk(vk) && !FromSelf(_ReturnAddress())) Rd(0);
    if (g_blockGameKeys.load(std::memory_order_relaxed) && !FromSelf(_ReturnAddress()) && vk != g_cfg.menuKey) {
        o_GetAsyncKeyState(vk);   // consume el bit de "se apreto desde la ultima consulta"
        Hit(2); return InjVk(vk) ? (SHORT)0x8000 : 0;
    }
    if (InjVk(vk) && !FromSelf(_ReturnAddress())) { o_GetAsyncKeyState(vk); return (SHORT)0x8000; }
    return o_GetAsyncKeyState(vk);
}
static SHORT WINAPI hk_GetKeyState(int vk) {
    if (ArrowVk(vk) && !FromSelf(_ReturnAddress())) Rd(0);
    if (g_blockGameKeys.load(std::memory_order_relaxed) && !FromSelf(_ReturnAddress()) && vk != g_cfg.menuKey) { Hit(3); return InjVk(vk) ? (SHORT)0x8000 : 0; }
    if (InjVk(vk) && !FromSelf(_ReturnAddress())) return (SHORT)0x8000;
    return o_GetKeyState(vk);
}
static BOOL WINAPI hk_GetKeyboardState(PBYTE k) {
    const BOOL r = o_GetKeyboardState(k);
    if (!FromSelf(_ReturnAddress())) Rd(0);
    if (r && k && g_blockGameKeys.load(std::memory_order_relaxed) && !FromSelf(_ReturnAddress())) { memset(k, 0, 256); Hit(4); }
    if (r && k && s_injOn.load(std::memory_order_relaxed) && !FromSelf(_ReturnAddress())) { const int vks[4] = { VK_UP, VK_DOWN, VK_LEFT, VK_RIGHT }; for (int v : vks) if (InjVk(v)) k[v] |= 0x80; }
    return r;
}

// DirectInput8: las vtables de IDirectInputDevice8A/W son compartidas por todos los dispositivos de la clase, asi que se
// enganchan creando un teclado propio (no hace falta que el juego ya haya creado el suyo)
typedef HRESULT(STDMETHODCALLTYPE* PFN_GDS)(IDirectInputDevice8W*, DWORD, LPVOID);
typedef HRESULT(STDMETHODCALLTYPE* PFN_GDD)(IDirectInputDevice8W*, DWORD, LPDIDEVICEOBJECTDATA, LPDWORD, DWORD);
static PFN_GDS o_GDS[2] = {}; static PFN_GDD o_GDD[2] = {};

static int DevType(IDirectInputDevice8W* d) {
    // el tipo no cambia: se pregunta una vez por dispositivo (DIDEVCAPS es igual en A y W)
    static std::mutex m; static std::vector<std::pair<void*, int>> known;
    std::lock_guard<std::mutex> lk(m);
    for (auto& k : known) if (k.first == d) return k.second;
    DIDEVCAPS caps{}; caps.dwSize = sizeof(caps);
    const int t = SUCCEEDED(d->GetCapabilities(&caps)) ? (int)GET_DIDEVICE_TYPE(caps.dwDevType) : 0;
    if (known.size() < 64) known.push_back({ d, t });
    return t;
}
static bool IsKeyboard(IDirectInputDevice8W* d) { return DevType(d) == DI8DEVTYPE_KEYBOARD; }
static bool IsPad(IDirectInputDevice8W* d) { const int t = DevType(d); return t != 0 && t != DI8DEVTYPE_KEYBOARD && t != DI8DEVTYPE_MOUSE && t != DI8DEVTYPE_DEVICE; }
// ultimo estado del joystick que vio el juego sin bloquear: los ejes quedan como estaban (el centro de cada eje depende del mando)
static std::mutex s_joyMx; static std::vector<std::pair<void*, DIJOYSTATE2>> s_joyLast;
static void JoyBlock(IDirectInputDevice8W* d, DWORD cb, void* data) {
    std::lock_guard<std::mutex> lk(s_joyMx);
    DIJOYSTATE2* last = nullptr; for (auto& j : s_joyLast) if (j.first == d) { last = &j.second; break; }
    if (!g_blockGamePad.load(std::memory_order_relaxed)) {   // sin bloquear: se guarda
        if (!last) { if (s_joyLast.size() >= 16) return; s_joyLast.push_back({ d, DIJOYSTATE2{} }); last = &s_joyLast.back().second; }
        memcpy(last, data, std::min<size_t>(cb, sizeof(DIJOYSTATE2)));
        if (ShareActive()) { BYTE* bt = ((DIJOYSTATE*)data)->rgbButtons; bt[8] = ShareSee((bt[8] & 0x80) != 0) ? 0x80 : 0; }   // (14/11 n) SHARE / CREATE = boton 9 del DualShock / DualSense
        return;
    }
    DIJOYSTATE* js = (DIJOYSTATE*)data;
    if (last) memcpy(js, last, offsetof(DIJOYSTATE, rgdwPOV)); else memset(js, 0, offsetof(DIJOYSTATE, rgdwPOV));   // ejes
    for (int i = 0; i < 4; i++) js->rgdwPOV[i] = 0xFFFFFFFF;                                                           // cruceta al centro
    memset(js->rgbButtons, 0, sizeof(js->rgbButtons));
    if (cb == sizeof(DIJOYSTATE2)) { DIJOYSTATE2* j2 = (DIJOYSTATE2*)data; memset(j2->rgbButtons, 0, sizeof(j2->rgbButtons)); }
    Hit(6);
}
template<int W> static HRESULT STDMETHODCALLTYPE hk_GDS(IDirectInputDevice8W* d, DWORD cb, LPVOID data) {
    const HRESULT hr = o_GDS[W](d, cb, data);
    if (cb == 256 && !FromSelf(_ReturnAddress())) Rd(1);
    if (SUCCEEDED(hr) && data && cb == 256 && g_blockGameKeys.load(std::memory_order_relaxed) && !FromSelf(_ReturnAddress())) { memset(data, 0, cb); Hit(0); }
    else if (SUCCEEDED(hr) && data && (cb == sizeof(DIJOYSTATE) || cb == sizeof(DIJOYSTATE2)) && !FromSelf(_ReturnAddress()) && !MvPadPolling() && IsPad(d)) JoyBlock(d, cb, data);
    if (SUCCEEDED(hr) && data && cb == 256 && s_injOn.load(std::memory_order_relaxed) && !FromSelf(_ReturnAddress())) {   // (20/12) flechas inyectadas
        BYTE* k = (BYTE*)data; const int dd = s_injDirs.load(std::memory_order_relaxed);
        if (dd & 1) k[DIK_UP] = 0x80; if (dd & 2) k[DIK_DOWN] = 0x80; if (dd & 4) k[DIK_LEFT] = 0x80; if (dd & 8) k[DIK_RIGHT] = 0x80; }
    return hr;
}
template<int W> static HRESULT STDMETHODCALLTYPE hk_GDD(IDirectInputDevice8W* d, DWORD cb, LPDIDEVICEOBJECTDATA od, LPDWORD n, DWORD fl) {
    const HRESULT hr = o_GDD[W](d, cb, od, n, fl);   // se vacia el buffer igual: al cerrar el menu no llegan las teclas viejas
    if (s_injOn.load(std::memory_order_relaxed) && !FromSelf(_ReturnAddress()) && IsKeyboard(d)) Rd(2);
    if (SUCCEEDED(hr) && n && g_blockGameKeys.load(std::memory_order_relaxed) && !FromSelf(_ReturnAddress()) && IsKeyboard(d)) { *n = 0; Hit(1); }
    else if (SUCCEEDED(hr) && n && *n && g_blockGamePad.load(std::memory_order_relaxed) && !FromSelf(_ReturnAddress()) && !MvPadPolling() && IsPad(d)) { *n = 0; Hit(6); }
    return hr;
}

// (22/12, Agustin: "el modo ventana a pantalla completa no me deja cambiar de ventana con alt tab") el juego pide teclado Y mouse de
// DirectInput EXCLUSIVOS + de adelante (FUN_141b623e0 -> SetCooperativeLevel con los valores de FUN_141b618f0: +0x1c teclado = 6,
// +0x20 mouse = 6 = DISCL_EXCLUSIVE | DISCL_FOREGROUND). Teclado exclusivo: Windows no atiende Alt+Tab ni la tecla Windows. Mouse
// exclusivo: el puntero queda atrapado en la ventana del juego (no se puede pasar al otro monitor ni hacer clic en otra ventana).
// (26/12, Agustin: con dos monitores sigue sin poder poner otra ventana encima del juego ni volver al escritorio; en el log del 26/12
// la linea del teclado nunca aparecio) v2: con ventana_sin_bordes = 1 teclado y mouse pasan a NO exclusivo + de adelante, y se anota
// en el log CADA pedido (tipo, banderas, quien llama) para ver que pasa de verdad. Los mandos quedan como los pide el juego.
typedef HRESULT(STDMETHODCALLTYPE* PFN_SCL)(IDirectInputDevice8W*, HWND, DWORD);
static PFN_SCL o_SCL[2] = {};
static std::atomic<int> s_sclLog{0};
template<int W> static HRESULT STDMETHODCALLTYPE hk_SCL(IDirectInputDevice8W* d, HWND h, DWORD fl) {
    const int t = d ? DevType(d) : 0;
    const bool kb = t == DI8DEVTYPE_KEYBOARD, ms = t == DI8DEVTYPE_MOUSE;
    DWORD nf = fl;
    if (g_cfg.borderless && (kb || ms) && (fl & DISCL_EXCLUSIVE) && !FromSelf(_ReturnAddress()))
        nf = (fl & ~(DWORD)(DISCL_EXCLUSIVE | DISCL_NOWINKEY)) | DISCL_NONEXCLUSIVE;
    HRESULT hr = o_SCL[W](d, h, nf);
    const bool fallback = FAILED(hr) && nf != fl;
    if (fallback) hr = o_SCL[W](d, h, fl);
    if (s_sclLog.fetch_add(1) < 24)
        Log("entrada: SetCooperativeLevel %s (tipo %d) pedido %lX -> %lX%s, ventana %p, llama %s: %s", kb ? "TECLADO" : ms ? "MOUSE" : "otro", t, fl,
            fallback ? fl : nf, nf != fl ? (fallback ? " (no exclusivo fallo, queda el del juego)" : " (no exclusivo por la ventana sin bordes)") : "",
            (void*)h, ModOff(_ReturnAddress()).c_str(), SUCCEEDED(hr) ? "ok" : "error");
    return hr;
}

// (26/12) otras formas de atrapar teclado / mouse que no pasan por SetCooperativeLevel: se anotan y, con la ventana sin bordes, se
// sueltan las que bloquean Alt+Tab o atrapan el puntero.
//  - RegisterRawInputDevices: RIDEV_NOHOTKEYS (sin Alt+Tab / Windows) y RIDEV_CAPTUREMOUSE (puntero atrapado) se sacan.
//  - SetWindowsHookEx teclado de bajo nivel (13): se envuelve el procedimiento para que Alt+Tab, Alt+Esc, Ctrl+Esc y la tecla
//    Windows sigan de largo a Windows sin pasar por el gancho de otro modulo.
//  - ClipCursor: si la ventana del juego no esta adelante no se encierra el puntero (al perder el foco ademas se suelta, overlay.cpp).
typedef BOOL(WINAPI* PFN_RRID)(PCRAWINPUTDEVICE, UINT, UINT);
static PFN_RRID o_RRID = nullptr; static std::atomic<int> s_rridLog{0};
static BOOL WINAPI hk_RRID(PCRAWINPUTDEVICE dv, UINT n, UINT cb) {
    if (!dv || !n || n > 16 || cb != sizeof(RAWINPUTDEVICE) || FromSelf(_ReturnAddress())) return o_RRID(dv, n, cb);
    RAWINPUTDEVICE c[16]; memcpy(c, dv, n * sizeof(RAWINPUTDEVICE));
    for (UINT i = 0; i < n; i++) {
        const DWORD f0 = c[i].dwFlags;
        if (g_cfg.borderless && !(f0 & RIDEV_REMOVE)) c[i].dwFlags &= ~(DWORD)(RIDEV_NOHOTKEYS | RIDEV_CAPTUREMOUSE);
        if (s_rridLog.fetch_add(1) < 16) Log("entrada: RegisterRawInputDevices pagina %X uso %X banderas %lX -> %lX, llama %s", c[i].usUsagePage, c[i].usUsage, f0, c[i].dwFlags, ModOff(_ReturnAddress()).c_str());
    }
    return o_RRID(c, n, cb);
}
static std::atomic<HOOKPROC> s_llProc[4]; static std::atomic<int> s_llN{0};
static LRESULT LLKbFilter(int i, int code, WPARAM w, LPARAM l) {
    if (code == HC_ACTION && g_cfg.borderless) {
        const KBDLLHOOKSTRUCT* k = (const KBDLLHOOKSTRUCT*)l;
        const bool alt = (k->flags & LLKHF_ALTDOWN) != 0, ctrl = (GetAsyncKeyState(VK_CONTROL) & 0x8000) != 0;
        const bool sys = k->vkCode == VK_LWIN || k->vkCode == VK_RWIN || (alt && (k->vkCode == VK_TAB || k->vkCode == VK_ESCAPE)) || (ctrl && k->vkCode == VK_ESCAPE)
                      || ((k->vkCode == VK_MENU || k->vkCode == VK_LMENU || k->vkCode == VK_RMENU) && (GetAsyncKeyState(VK_TAB) & 0x8000));
        if (sys) return CallNextHookEx(nullptr, code, w, l);
    }
    HOOKPROC p = s_llProc[i].load();
    return p ? p(code, w, l) : CallNextHookEx(nullptr, code, w, l);
}
template<int I> static LRESULT CALLBACK LLKbThunk(int code, WPARAM w, LPARAM l) { return LLKbFilter(I, code, w, l); }
static const HOOKPROC kLLThunk[4] = { &LLKbThunk<0>, &LLKbThunk<1>, &LLKbThunk<2>, &LLKbThunk<3> };
typedef HHOOK(WINAPI* PFN_SWHE)(int, HOOKPROC, HINSTANCE, DWORD);
static PFN_SWHE o_SWHEW = nullptr, o_SWHEA = nullptr;
static HHOOK SwheCommon(PFN_SWHE orig, int id, HOOKPROC fn, HINSTANCE mod, DWORD th, void* ra, const char* aw) {
    if (FromSelf(ra) || (id != WH_KEYBOARD_LL && id != WH_MOUSE_LL && id != WH_KEYBOARD)) return orig(id, fn, mod, th);
    HOOKPROC use = fn;
    if (id == WH_KEYBOARD_LL && fn && g_cfg.borderless) { const int i = s_llN.fetch_add(1); if (i < 4) { s_llProc[i].store(fn); use = kLLThunk[i]; } }
    const HHOOK hh = orig(id, use, mod, th);
    Log("entrada: SetWindowsHookEx%s tipo %d (%s) hilo %lu, llama %s%s: %s", aw, id, id == WH_KEYBOARD_LL ? "teclado bajo nivel" : id == WH_MOUSE_LL ? "mouse bajo nivel" : "teclado",
        th, ModOff(ra).c_str(), use != fn ? " - envuelto: Alt+Tab y la tecla Windows pasan de largo" : "", hh ? "ok" : "error");
    return hh;
}
static HHOOK WINAPI hk_SWHEW(int id, HOOKPROC fn, HINSTANCE mod, DWORD th) { return SwheCommon(o_SWHEW, id, fn, mod, th, _ReturnAddress(), "W"); }
static HHOOK WINAPI hk_SWHEA(int id, HOOKPROC fn, HINSTANCE mod, DWORD th) { return SwheCommon(o_SWHEA, id, fn, mod, th, _ReturnAddress(), "A"); }
typedef BOOL(WINAPI* PFN_CLIP)(const RECT*);
static PFN_CLIP o_CLIP = nullptr; static std::atomic<int> s_clipLog{0};
static BOOL WINAPI hk_CLIP(const RECT* r) {
    if (r && g_cfg.borderless && !FromSelf(_ReturnAddress())) {
        const HWND fg = GetForegroundWindow(); DWORD pid = 0; if (fg) GetWindowThreadProcessId(fg, &pid);
        const bool front = pid == GetCurrentProcessId();
        if (s_clipLog.fetch_add(1) < 8) Log("entrada: ClipCursor %ld,%ld-%ld,%ld llama %s%s", r->left, r->top, r->right, r->bottom, ModOff(_ReturnAddress()).c_str(), front ? "" : " - el juego no esta adelante: no se encierra el puntero");
        if (!front) return o_CLIP(nullptr);
    }
    return o_CLIP(r);
}
void KeyBlockFocusLost() { if (g_cfg.borderless && o_CLIP) o_CLIP(nullptr); else if (g_cfg.borderless) ClipCursor(nullptr); }   // overlay.cpp WM_ACTIVATEAPP

static void HookFn(void* target, void* detour, void** orig, const char* name) {
    if (!target) return;
    const MH_STATUS s = MH_CreateHook(target, detour, orig);
    if (s == MH_OK) { const MH_STATUS e = MH_EnableHook(target); if (e != MH_OK) Log("teclado: no se pudo prender el gancho %s (%d)", name, (int)e); }
    else if (s != MH_ERROR_ALREADY_CREATED) Log("teclado: no se pudo enganchar %s (%d)", name, (int)s);
    else Log("teclado: %s ya estaba enganchada (se usa el gancho anterior)", name);
}

static void HookDirectInput() {
    HMODULE di = LoadLibraryW(L"dinput8.dll");
    typedef HRESULT(WINAPI* PFN_DI8C)(HINSTANCE, DWORD, REFIID, LPVOID*, LPUNKNOWN);
    PFN_DI8C create = di ? (PFN_DI8C)GetProcAddress(di, "DirectInput8Create") : nullptr;
    if (!create) { Log("teclado: dinput8.dll no disponible"); return; }
    for (int w = 0; w < 2; w++) {
        IUnknown* dinput = nullptr;
        if (FAILED(create(GetModuleHandleW(nullptr), DIRECTINPUT_VERSION, w ? IID_IDirectInput8W : IID_IDirectInput8A, (void**)&dinput, nullptr)) || !dinput) continue;
        IUnknown* dev = nullptr;
        HRESULT hr = w ? ((IDirectInput8W*)dinput)->CreateDevice(GUID_SysKeyboard, (IDirectInputDevice8W**)&dev, nullptr)
                       : ((IDirectInput8A*)dinput)->CreateDevice(GUID_SysKeyboard, (IDirectInputDevice8A**)&dev, nullptr);
        if (SUCCEEDED(hr) && dev) {
            void** vt = *(void***)dev;   // 9 = GetDeviceState, 10 = GetDeviceData
            if (w) { HookFn(vt[9], (void*)&hk_GDS<1>, (void**)&o_GDS[1], "GetDeviceState W"); HookFn(vt[10], (void*)&hk_GDD<1>, (void**)&o_GDD[1], "GetDeviceData W"); }
            else   { HookFn(vt[9], (void*)&hk_GDS<0>, (void**)&o_GDS[0], "GetDeviceState A"); HookFn(vt[10], (void*)&hk_GDD<0>, (void**)&o_GDD[0], "GetDeviceData A"); }
            if (w) HookFn(vt[13], (void*)&hk_SCL<1>, (void**)&o_SCL[1], "SetCooperativeLevel W");   // 13 = SetCooperativeLevel (22/12 Alt+Tab)
            else   HookFn(vt[13], (void*)&hk_SCL<0>, (void**)&o_SCL[0], "SetCooperativeLevel A");
            dev->Release();
        }
        dinput->Release();
    }
    // A y W pueden compartir la misma funcion: entonces queda enganchada una vez (detour del A) y el W no se usa
    if (!o_GDS[1]) o_GDS[1] = o_GDS[0];
    if (!o_GDD[1]) o_GDD[1] = o_GDD[0];
    if (!o_SCL[1]) o_SCL[1] = o_SCL[0];
}

// XInput: estado del mando quieto (conectado) con el numero de paquete propio, que cambia una vez al bloquear y otra al soltar
struct XGamepadB { WORD wButtons; BYTE bLeftTrigger, bRightTrigger; SHORT sThumbLX, sThumbLY, sThumbRX, sThumbRY; };
struct XStateB { DWORD dwPacketNumber; XGamepadB Gamepad; };
typedef DWORD(WINAPI* PFN_XGS)(DWORD, XStateB*);
static constexpr int kXgsN = 8; static PFN_XGS o_XGS[kXgsN] = {};
template<int I> static DWORD WINAPI hk_XGS(DWORD user, XStateB* st) {
    DWORD r = o_XGS[I](user, st);
    if (user == 0 && !FromSelf(_ReturnAddress())) Rd(3);
    if (st && user == 0 && (s_injOn.load(std::memory_order_relaxed) || (r != 0 && s_injConn.load(std::memory_order_relaxed))) && !FromSelf(_ReturnAddress())) {   // (20/12) analogicos y cruceta inyectados (prueba Debug)
        if (r != 0) { memset(st, 0, sizeof(*st)); r = 0; }
        st->Gamepad.sThumbLX = AddAx(st->Gamepad.sThumbLX, s_injAx[0].load()); st->Gamepad.sThumbLY = AddAx(st->Gamepad.sThumbLY, s_injAx[1].load());
        st->Gamepad.sThumbRX = AddAx(st->Gamepad.sThumbRX, s_injAx[2].load()); st->Gamepad.sThumbRY = AddAx(st->Gamepad.sThumbRY, s_injAx[3].load());
        st->Gamepad.wButtons = (WORD)(st->Gamepad.wButtons | (WORD)s_injDirs.load() | (WORD)s_injBtn.load());   // XINPUT_GAMEPAD_DPAD_UP 1, DOWN 2, LEFT 4, RIGHT 8
        st->dwPacketNumber = 0x40000000u + (s_injPk.fetch_add(1) & 0x0FFFFFFFu);
        EstudioMando(st->Gamepad.wButtons, st->Gamepad.sThumbLX, st->Gamepad.sThumbLY);
        return r; }
    if (r == 0 && st && g_blockGamePad.load(std::memory_order_relaxed) && !FromSelf(_ReturnAddress())) {
        const DWORD pk = st->dwPacketNumber; memset(st, 0, sizeof(*st)); st->dwPacketNumber = pk ^ 0x80000000u; Hit(5);
    } else if (r == 0 && st && !FromSelf(_ReturnAddress()) && ShareActive()) {   // (14/11 n) SHARE / BACK mantenido: no lo ve el juego
        const bool down = (st->Gamepad.wButtons & 0x0020) != 0, see = ShareSee(down);
        if (see != down) { st->Gamepad.wButtons = (WORD)(see ? (st->Gamepad.wButtons | 0x0020) : (st->Gamepad.wButtons & ~0x0020)); st->dwPacketNumber ^= 0x20000000u; }
    }
    if (r == 0 && st && user == 0 && !FromSelf(_ReturnAddress())) EstudioMando(st->Gamepad.wButtons, st->Gamepad.sThumbLX, st->Gamepad.sThumbLY);
    return r;
}
// (23/12) los modulos quedan FIJOS en memoria (PIN): si el juego o Steam soltaban la DLL de XInput y la volvian a cargar, el enganche se perdia y
// el bloqueo del mando y las teclas de las pruebas dejaban de llegar sin aviso (causa probable de las pruebas con 0.00 m de movimiento). Se puede
// llamar otra vez (KeyInjectRescan, al empezar una prueba): engancha las que se cargaron despues
static void HookXInput() {
    const wchar_t* dlls[3] = { L"xinput1_3.dll", L"xinput1_4.dll", L"xinput9_1_0.dll" };
    static void* seen[kXgsN] = {}; static int n = 0; const int n0 = n;
    static void* const det[kXgsN] = { (void*)&hk_XGS<0>, (void*)&hk_XGS<1>, (void*)&hk_XGS<2>, (void*)&hk_XGS<3>, (void*)&hk_XGS<4>, (void*)&hk_XGS<5>, (void*)&hk_XGS<6>, (void*)&hk_XGS<7> };
    for (int i = 0; i < 3; i++) {
        HMODULE m = GetModuleHandleW(dlls[i]); if (!m && i == 0) m = LoadLibraryW(dlls[i]);   // la del juego (importada): se carga igual
        if (!m) continue;
        { HMODULE pin = nullptr; GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN, dlls[i], &pin); }
        for (int ord = 0; ord < 2 && n < kXgsN; ord++) {   // XInputGetState y XInputGetStateEx (ordinal 100: con el boton guia)
            void* f = ord == 0 ? (void*)GetProcAddress(m, "XInputGetState") : (void*)GetProcAddress(m, (LPCSTR)100);
            if (!f) continue; bool dup = false; for (int j = 0; j < n; j++) dup |= seen[j] == f; if (dup) continue;
            seen[n] = f;
            HookFn(f, det[n], (void**)&o_XGS[n], "XInputGetState"); n++;
        }
    }
    if (n != n0 || n == 0) Log("mando: %d funciones de XInput enganchadas (el juego no ve el mando con el menu abierto, bloquear_mando = %d)", n, g_cfg.blockPad);
}
void KeyInjectRescan() { HookXInput(); }

// llamado una vez despues de MH_Initialize (InstallHooks)
void KeyBlockInstall() {
    HMODULE self = nullptr;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, (LPCWSTR)&KeyBlockInstall, &self);
    if (self) {
        const auto* dos = (const IMAGE_DOS_HEADER*)self;
        const auto* nt = (const IMAGE_NT_HEADERS*)((const uint8_t*)self + dos->e_lfanew);
        s_selfB = (uintptr_t)self; s_selfE = s_selfB + nt->OptionalHeader.SizeOfImage;
    }
    HMODULE u = GetModuleHandleW(L"user32.dll"); if (!u) u = LoadLibraryW(L"user32.dll");
    if (u) {
        HookFn((void*)GetProcAddress(u, "GetAsyncKeyState"), (void*)&hk_GetAsyncKeyState, (void**)&o_GetAsyncKeyState, "GetAsyncKeyState");
        HookFn((void*)GetProcAddress(u, "GetKeyState"), (void*)&hk_GetKeyState, (void**)&o_GetKeyState, "GetKeyState");
        HookFn((void*)GetProcAddress(u, "GetKeyboardState"), (void*)&hk_GetKeyboardState, (void**)&o_GetKeyboardState, "GetKeyboardState");
        HookFn((void*)GetProcAddress(u, "RegisterRawInputDevices"), (void*)&hk_RRID, (void**)&o_RRID, "RegisterRawInputDevices");   // (26/12) Alt+Tab
        HookFn((void*)GetProcAddress(u, "SetWindowsHookExW"), (void*)&hk_SWHEW, (void**)&o_SWHEW, "SetWindowsHookExW");
        HookFn((void*)GetProcAddress(u, "SetWindowsHookExA"), (void*)&hk_SWHEA, (void**)&o_SWHEA, "SetWindowsHookExA");
        HookFn((void*)GetProcAddress(u, "ClipCursor"), (void*)&hk_CLIP, (void**)&o_CLIP, "ClipCursor");
    }
    HookDirectInput();
    HookXInput();
    Log("teclado: bloqueo de teclas del juego listo (bloquear_teclado = %d: 0 nunca, 1 al escribir, 2 con el menu abierto)", g_cfg.blockKeys);
}

} // namespace fx
