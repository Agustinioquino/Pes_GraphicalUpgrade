// Juego falso para probar PES21MenuJuego.dll en Windows sin PES: una ventana propia, carga la DLL como lo haria Sider, y
// aprieta la tecla del menu (F9) cuatro veces: abrir, cerrar, abrir, cerrar. Despues se revisa PES21Menu.log.
// Uso: juego_falso.exe <ruta de PES21MenuJuego.dll>
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cstdio>

static LRESULT CALLBACK Proc(HWND h, UINT m, WPARAM w, LPARAM l) { if (m == WM_DESTROY) { PostQuitMessage(0); return 0; } return DefWindowProcW(h, m, w, l); }
static void Tecla(WORD vk) { INPUT in[2]{}; in[0].type = in[1].type = INPUT_KEYBOARD; in[0].ki.wVk = in[1].ki.wVk = vk; in[1].ki.dwFlags = KEYEVENTF_KEYUP; SendInput(1, &in[0], sizeof(INPUT)); Sleep(120); SendInput(1, &in[1], sizeof(INPUT)); }

// Ventanas de este proceso que son de OTRO hilo (visibles, escondidas o solo de mensajes). Con el menu cerrado tiene que dar 0:
// una ventana escondida en un hilo que no atiende mensajes cuelga a quien le mande uno (paso en el juego el 23/12).
static DWORD g_main = 0; static int g_otras = 0;
static BOOL CALLBACK Cuenta(HWND h, LPARAM) { DWORD pid = 0; const DWORD th = GetWindowThreadProcessId(h, &pid); if (pid == GetCurrentProcessId() && th != g_main) { wchar_t c[64] = L""; GetClassNameW(h, c, 64); printf("   ventana de otro hilo: %ls\n", c); g_otras++; } return TRUE; }
static int OtrasVentanas() {
    g_otras = 0; EnumWindows(Cuenta, 0);
    for (HWND h = nullptr; (h = FindWindowExW(HWND_MESSAGE, h, nullptr, nullptr)) != nullptr;) Cuenta(h, 0);
    return g_otras;
}

int wmain(int argc, wchar_t** argv) {
    if (argc < 2) { printf("falta la ruta de la DLL\n"); return 2; }
    WNDCLASSEXW wc{}; wc.cbSize = sizeof wc; wc.lpfnWndProc = Proc; wc.hInstance = GetModuleHandleW(nullptr); wc.lpszClassName = L"JuegoFalso"; wc.hbrBackground = (HBRUSH)GetStockObject(DKGRAY_BRUSH);
    RegisterClassExW(&wc);
    HWND h = CreateWindowExW(0, wc.lpszClassName, L"Juego falso", WS_POPUP | WS_VISIBLE, 0, 0, 1280, 720, nullptr, nullptr, wc.hInstance, nullptr);
    if (!h) { printf("sin ventana\n"); return 2; }
    SetForegroundWindow(h); g_main = GetCurrentThreadId();
    // "-" en vez de la DLL: no se carga nada adentro (prueba del menu como programa aparte, PES21Menu.exe --residente)
    if (wcscmp(argv[1], L"-")) { HMODULE d = LoadLibraryW(argv[1]); if (!d) { printf("LoadLibrary fallo: %lu\n", GetLastError()); return 3; } } else printf("sin DLL adentro (programa aparte)\n");
    printf("Listo. Ventana al frente: %s\n", GetForegroundWindow() == h ? "si" : "NO");
    // pasos (ms desde el arranque): abrir 2000, cerrar 12000, abrir 15000, cerrar 23000, salir 26000
    const DWORD t0 = GetTickCount(); const DWORD cuando[] = { 2000, 12000, 15000, 23000 }; int paso = 0;
    for (;;) {
        MSG m; while (PeekMessageW(&m, nullptr, 0, 0, PM_REMOVE)) { if (m.message == WM_QUIT) return 0; TranslateMessage(&m); DispatchMessageW(&m); }
        const DWORD t = GetTickCount() - t0;
        if (paso < 4 && t >= cuando[paso]) { wchar_t n[64] = L""; GetWindowTextW(GetForegroundWindow(), n, 64); printf("%lu ms: F9 (al frente: %ls)\n", t, n); Tecla(VK_F9); paso++; }
        { static const DWORD mira[] = { 1500, 13500, 24500 }; static int k = 0; if (k < 3 && t >= mira[k]) { const int n = OtrasVentanas(); printf("%lu ms: menu cerrado, ventanas de otros hilos: %d %s\n", t, n, n ? "MAL" : "bien"); k++; } }
        if (t > 26000) break;
        Sleep(10);
    }
    fflush(stdout);
    ExitProcess(0);   // el hilo de la DLL sigue vivo (como en el juego): salir como sale el juego
}
