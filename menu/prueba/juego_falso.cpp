// Juego falso para probar PES21MenuJuego.dll en Windows sin PES: una ventana propia, carga la DLL como lo haria Sider, y
// aprieta la tecla del menu (F9) cuatro veces: abrir, cerrar, abrir, cerrar. Despues se revisa PES21Menu.log.
// Uso: juego_falso.exe <ruta de PES21MenuJuego.dll>
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>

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

// Bloque de edicion falso para probar --mirartodo: las mismas direcciones y los mismos lugares que lee mirartodo.cpp, con un cambio
// conocido por segundo. En la prueba tienen que aparecer todos en mirar_todo.txt, con su nombre.
static unsigned char* g_blq = nullptr;
static void P32(size_t o, unsigned v) { memcpy(g_blq + 8 + o, &v, 4); }
static void P16(size_t o, unsigned v) { const unsigned short s = (unsigned short)v; memcpy(g_blq + 8 + o, &s, 2); }
static DWORD WINAPI Cambia(LPVOID) {
    for (int k = 0;; k++) {
        Sleep(700); unsigned char* b = g_blq + 8; const int v = (k / 7) & 1;
        switch (k % 7) {
        case 0: strcpy((char*)b + 0x8ed2fc + 0x24c + 0x68, v ? "Equipo nuevo" : "Equipo viejo"); break;          // nombre del equipo 101
        case 1: b[0xa09880 + 4 + 0xa0 + 0x63] = (unsigned char)(1 - v); break;                                      // tactica 2: estilo de ataque
        case 2: P32(0xa09880 + 4 + 0x6c, 5 + v); break;                                                              // instruccion avanzada de ataque 1
        case 3: P32(0x9d4648 + 4 + 8, 900 + v); break;                                                               // convocado del lugar 3
        case 4: if (!v) { memmove(b + 0x7c + 0x138 * 2, b + 0x7c + 0x138, 0x138 * 3); memset(b + 0x7c + 0x138, 0, 0x138); P32(0x7c + 0x138, 15); P16(0x10, 5); }   // jugador 15 creado entre el 10 y el 20
                else { memmove(b + 0x7c + 0x138, b + 0x7c + 0x138 * 2, 0x138 * 3); P16(0x10, 4); } break;            // y borrado
        case 5: P32(0xa08650 + 32 * 4 * 2 + 4, 700 + v); break;                                                      // organizacion: lista 2, lugar 2
        case 6: strcpy((char*)b + 0x974c84 + 0x22, v ? "Liga B" : "Liga A"); break;                                   // nombre del campeonato
        }
    }
}
static void ArmaEdicion() {
    unsigned char* z = (unsigned char*)VirtualAlloc((void*)0x143700000ull, 0x110000, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    if (!z) { printf("no pude armar la edicion falsa (%lu)\n", GetLastError()); return; }
    g_blq = (unsigned char*)calloc(1, 0xa7c860); static unsigned long long mgr[100] = {}; if (!g_blq) return;
    const unsigned long long vtA = 0x142ba6a10ull; memcpy(g_blq, &vtA, 8); mgr[0] = 0x142ba6ac0ull; mgr[0x70 / 8] = (unsigned long long)g_blq;
    P16(0x10, 4); P16(0x14, 2); P16(0x18, 1); P16(0x20, 1); P16(0x24, 1);
    for (int i = 0; i < 4; i++) P32(0x7c + i * 0x138, 10 * (i + 1));
    P32(0x8ed2fc, 100); P32(0x8ed2fc + 0x24c, 101); P16(0x974c84 + 0x18, 7); P32(0x9d4648, 100); P32(0xa09880, 100);
    void* m = mgr; memcpy((void*)0x1438040a8ull, &m, 8); CloseHandle(CreateThread(nullptr, 0, Cambia, nullptr, 0, nullptr)); printf("edicion falsa armada\n");
}

int wmain(int argc, wchar_t** argv) {
    if (argc < 2) { printf("falta la ruta de la DLL\n"); return 2; }
    WNDCLASSEXW wc{}; wc.cbSize = sizeof wc; wc.lpfnWndProc = Proc; wc.hInstance = GetModuleHandleW(nullptr); wc.lpszClassName = L"JuegoFalso"; wc.hbrBackground = (HBRUSH)GetStockObject(DKGRAY_BRUSH);
    RegisterClassExW(&wc);
    HWND h = CreateWindowExW(0, wc.lpszClassName, L"Juego falso", WS_POPUP | WS_VISIBLE, 0, 0, 1280, 720, nullptr, nullptr, wc.hInstance, nullptr);
    if (!h) { printf("sin ventana\n"); return 2; }
    SetForegroundWindow(h); g_main = GetCurrentThreadId();
    // "-" en vez de la DLL: no se carga nada adentro (prueba del menu como programa aparte, PES21Menu.exe --residente)
    if (wcscmp(argv[1], L"-")) { HMODULE d = LoadLibraryW(argv[1]); if (!d) { printf("LoadLibrary fallo: %lu\n", GetLastError()); return 3; } } else { printf("sin DLL adentro (programa aparte)\n"); ArmaEdicion(); }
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
