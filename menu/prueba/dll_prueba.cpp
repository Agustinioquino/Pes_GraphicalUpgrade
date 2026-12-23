// DLL de prueba para saber POR QUE DreamPatch Switcher.dll se descarga cuando la DLL del menu esta adentro del juego (23/12).
// Tres variantes, de menos a mas, cargadas por el mismo modulo de Sider con el nombre PES21MenuJuego.dll:
//   PRUEBA 1 (prueba_vacia.dll): no hace nada. Si el Switcher se va igual, el problema es cargar CUALQUIER DLL nueva.
//   PRUEBA 2 (prueba_hilo.dll): un hilo que duerme y mira la tecla F9 (lo que hace la DLL real con el menu cerrado).
//   PRUEBA 3 (prueba_dcomp.dll): como la 2, y ademas depende de dcomp.dll, dwmapi.dll y version.dll como la DLL real.
// Ninguna engancha ni llama nada del juego. Cada una deja una linea en prueba_dll.log al lado de la DLL.
#include <windows.h>
#include <cstdio>
#if PRUEBA >= 3
#include <dcomp.h>
#include <dwmapi.h>
#endif

static void Anota(HMODULE m, const char* t) {
    wchar_t r[MAX_PATH]; const DWORD n = GetModuleFileNameW(m, r, MAX_PATH); if (!n || n >= MAX_PATH - 16) return;
    wchar_t* b = wcsrchr(r, L'\\'); if (!b) return; wcscpy_s(b + 1, 16, L"prueba_dll.log");
    FILE* f = nullptr; if (_wfopen_s(&f, r, L"a") || !f) return; SYSTEMTIME s; GetLocalTime(&s);
    fprintf(f, "%02u:%02u:%02u.%03u prueba %d: %s\n", s.wHour, s.wMinute, s.wSecond, s.wMilliseconds, PRUEBA, t); fclose(f);
}
#if PRUEBA >= 2
static DWORD WINAPI Hilo(LPVOID m) {
    Anota((HMODULE)m, "hilo andando");
#if PRUEBA >= 3
    // solo para que la DLL dependa de las mismas DLL de Windows que la real (no se usa nada de esto)
    BOOL comp = FALSE; DwmIsCompositionEnabled(&comp); if (GetTickCount() == 1) { IDCompositionDevice* d = nullptr; DCompositionCreateDevice(nullptr, __uuidof(IDCompositionDevice), (void**)&d); DWORD h = 0; GetFileVersionInfoSizeW(L"", &h); }
#endif
    for (int i = 0;; i++) { Sleep(50); GetAsyncKeyState(VK_F9); if (i == 600) Anota((HMODULE)m, "30 segundos despues sigo andando"); }
}
#endif
BOOL WINAPI DllMain(HINSTANCE m, DWORD motivo, LPVOID) {
    if (motivo == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(m); Anota(m, "cargada");
#if PRUEBA >= 2
        HMODULE fijo = nullptr; GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN | GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, (LPCWSTR)&DllMain, &fijo);
        if (HANDLE h = CreateThread(nullptr, 0, Hilo, m, 0, nullptr)) CloseHandle(h);
#endif
    }
    return TRUE;
}
