# Menu nuevo de Editar jugador: programa de prueba (no toca el juego). Aparte de la DLL de graficos (CMakeLists.txt de la raiz).
cmake_minimum_required(VERSION 3.20)
project(PES21Menu CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")   # sin DLL de Visual C++ que instalar

# SDK de WebView2 (cabecera + cargador estatico), del paquete oficial de NuGet
set(WV2_VERSION 1.0.4402.50)
set(WV2_DIR ${CMAKE_BINARY_DIR}/webview2)
if(NOT EXISTS ${WV2_DIR}/build/native/include/WebView2.h)
  file(DOWNLOAD https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/${WV2_VERSION}/microsoft.web.webview2.${WV2_VERSION}.nupkg ${CMAKE_BINARY_DIR}/webview2.zip STATUS WV2_ST)
  list(GET WV2_ST 0 WV2_CODE)
  if(NOT WV2_CODE EQUAL 0)
    message(FATAL_ERROR "No pude bajar el SDK de WebView2: ${WV2_ST}")
  endif()
  file(ARCHIVE_EXTRACT INPUT ${CMAKE_BINARY_DIR}/webview2.zip DESTINATION ${WV2_DIR})
endif()

add_executable(PES21Menu WIN32 host/pes21menu.cpp host/mirar.cpp host/mirartodo.cpp src/menudatos.cpp src/inflate.cpp)
target_include_directories(PES21Menu PRIVATE src ${WV2_DIR}/build/native/include)
target_compile_definitions(PES21Menu PRIVATE UNICODE _UNICODE _CRT_SECURE_NO_WARNINGS)
target_compile_options(PES21Menu PRIVATE /W4 /utf-8 /permissive-)
target_link_libraries(PES21Menu PRIVATE ${WV2_DIR}/build/native/x64/WebView2LoaderStatic.lib dcomp dwmapi shell32 ole32 version advapi32 ws2_32)

# El mismo menu adentro del juego: DLL que carga un modulo de Sider (sider/PES21Menu.lua). No engancha nada del juego.
add_library(PES21MenuJuego SHARED host/pes21menu.cpp src/menudatos.cpp src/inflate.cpp)
target_include_directories(PES21MenuJuego PRIVATE src ${WV2_DIR}/build/native/include)
target_compile_definitions(PES21MenuJuego PRIVATE MENU_DLL UNICODE _UNICODE _CRT_SECURE_NO_WARNINGS)
target_compile_options(PES21MenuJuego PRIVATE /W4 /utf-8 /permissive-)
target_link_libraries(PES21MenuJuego PRIVATE ${WV2_DIR}/build/native/x64/WebView2LoaderStatic.lib dcomp dwmapi shell32 ole32 version advapi32 ws2_32)

# Juego falso: carga la DLL y aprieta la tecla, para probar abrir / cerrar / volver a abrir en Windows sin PES (lo corre el CI)
add_executable(juego_falso prueba/juego_falso.cpp)
target_compile_definitions(juego_falso PRIVATE UNICODE _UNICODE)
target_compile_options(juego_falso PRIVATE /W4 /utf-8 /permissive-)

# DLL de prueba (prueba/dll_prueba.cpp): para averiguar por que el Switcher de Dream Patch se descarga con la DLL del menu adentro
foreach(N 1 2 3)
  if(N EQUAL 1)
    set(T prueba_vacia)
  elseif(N EQUAL 2)
    set(T prueba_hilo)
  else()
    set(T prueba_dcomp)
  endif()
  add_library(${T} SHARED prueba/dll_prueba.cpp)
  target_compile_definitions(${T} PRIVATE PRUEBA=${N} UNICODE _UNICODE)
  target_compile_options(${T} PRIVATE /W4 /utf-8 /permissive-)
  if(N EQUAL 3)
    target_link_libraries(${T} PRIVATE dcomp dwmapi version)
  endif()
endforeach()
