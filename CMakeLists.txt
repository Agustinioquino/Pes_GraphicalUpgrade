cmake_minimum_required(VERSION 3.20)
project(PES21FX LANGUAGES C CXX ASM_MASM)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")   # sin depender del runtime de VC instalado

include(FetchContent)
FetchContent_Declare(minhook
  GIT_REPOSITORY https://github.com/TsudaKageyu/minhook.git
  GIT_TAG        v1.3.3)
FetchContent_Declare(imgui
  GIT_REPOSITORY https://github.com/ocornut/imgui.git
  GIT_TAG        v1.91.5)
FetchContent_Declare(directxtk
  GIT_REPOSITORY https://github.com/microsoft/DirectXTK.git
  GIT_TAG        oct2024)
FetchContent_GetProperties(minhook)
if(NOT minhook_POPULATED)
  FetchContent_Populate(minhook)
endif()
FetchContent_GetProperties(imgui)
if(NOT imgui_POPULATED)
  FetchContent_Populate(imgui)
endif()
FetchContent_GetProperties(directxtk)
if(NOT directxtk_POPULATED)
  FetchContent_Populate(directxtk)
endif()

add_library(minhook STATIC
  ${minhook_SOURCE_DIR}/src/buffer.c
  ${minhook_SOURCE_DIR}/src/hook.c
  ${minhook_SOURCE_DIR}/src/trampoline.c
  ${minhook_SOURCE_DIR}/src/hde/hde64.c)
target_include_directories(minhook PUBLIC ${minhook_SOURCE_DIR}/include)

add_library(PES21FX SHARED
  src/main.cpp
  src/d3d11_proxy.cpp
  src/d3d11_exports.asm
  src/d3d11.def
  src/config.cpp
  src/hooks.cpp
  src/overlay.cpp
  src/siderui.cpp
  src/lang.cpp
  src/presets.cpp
  src/catalog.cpp
  src/grass.cpp
  src/statecache.cpp
  src/menutest.cpp
  src/pruebacompleta.cpp
  src/facegen.cpp
  src/lash3d.cpp
<<<<<<< HEAD
  src/inspect.cpp src/ssss.cpp src/headshadow.cpp src/pitchwear.cpp src/wind.cpp src/redes.cpp src/banderin.cpp src/banca.cpp src/lod.cpp src/lightmeter.cpp src/sombramotor.cpp src/pasadas.cpp src/gtao.cpp src/ssgi.cpp src/exedump.cpp src/asyncshot.cpp src/supershot.cpp src/exepatch.cpp src/camhook.cpp src/filmtone.cpp src/dof.cpp src/rebotemotor.cpp src/personacerca.cpp src/skintex.cpp src/soleditor.cpp src/solibre.cpp src/solestadio.cpp src/solgizmo.cpp src/camnombre.cpp src/debugvista.cpp src/revision.cpp src/sudor.cpp src/musculo.cpp src/musculo_ui.cpp src/personajes.cpp src/fisico.cpp src/codewatch.cpp src/memwatch.cpp src/skintone.cpp src/glass.cpp src/ring.cpp src/cuerpo.cpp src/manos.cpp src/sunwatch.cpp src/solreloj.cpp src/grassdist.cpp src/brazos.cpp src/inflate.cpp src/keyblock.cpp src/expr.cpp src/exprbones.cpp src/faceinject.cpp src/facetess.cpp src/arrugasjug.cpp src/bocajug.cpp src/tiempo.cpp src/freecam.cpp src/caras_hd.cpp src/carapiel.cpp src/caramalla.cpp src/mouthmask.cpp src/hairtan.cpp src/hairown.cpp src/hairsim.cpp src/skinthk.cpp src/skinbake.cpp src/skinown.cpp src/skinbake_core.cpp src/gpumeter.cpp src/gani.cpp src/panel.cpp src/estudio.cpp src/estudio_escena.cpp src/cmdlistguard.cpp src/relwatch.cpp src/cobertura.cpp src/rastro.cpp src/rastro_v4.cpp src/publico.cpp src/solluz.cpp src/motorlink.cpp src/menumouse.cpp src/motorpage.cpp src/motorgizmo.cpp src/motorgrid.cpp src/motorextra.cpp src/motorsound.cpp src/borderless.cpp src/motorscene.cpp src/motorvista.cpp src/motorjug.cpp src/motorpj.cpp src/motorlab.cpp src/perfrec.cpp src/tiron.cpp src/menuvisual.cpp src/repeticion.cpp src/kits_hd.cpp src/rtshadow.cpp src/rtestadio.cpp src/archivojuego.cpp src/cuadro.cpp src/vivo_base.cpp src/vivo_plat_win.cpp src/vivo_win.cpp
=======
  src/inspect.cpp src/ssss.cpp src/headshadow.cpp src/pitchwear.cpp src/wind.cpp src/redes.cpp src/banderin.cpp src/banca.cpp src/lod.cpp src/lightmeter.cpp src/sombramotor.cpp src/pasadas.cpp src/gtao.cpp src/ssgi.cpp src/exedump.cpp src/asyncshot.cpp src/supershot.cpp src/exepatch.cpp src/camhook.cpp src/filmtone.cpp src/dof.cpp src/rebotemotor.cpp src/personacerca.cpp src/skintex.cpp src/soleditor.cpp src/solibre.cpp src/solestadio.cpp src/solgizmo.cpp src/camnombre.cpp src/debugvista.cpp src/revision.cpp src/sudor.cpp src/musculo.cpp src/musculo_ui.cpp src/personajes.cpp src/fisico.cpp src/codewatch.cpp src/memwatch.cpp src/skintone.cpp src/glass.cpp src/ring.cpp src/cuerpo.cpp src/manos.cpp src/sunwatch.cpp src/solreloj.cpp src/grassdist.cpp src/brazos.cpp src/inflate.cpp src/keyblock.cpp src/expr.cpp src/exprbones.cpp src/faceinject.cpp src/facetess.cpp src/arrugasjug.cpp src/bocajug.cpp src/tiempo.cpp src/freecam.cpp src/caras_hd.cpp src/carapiel.cpp src/caramalla.cpp src/mouthmask.cpp src/hairtan.cpp src/hairown.cpp src/hairsim.cpp src/skinthk.cpp src/skinbake.cpp src/skinown.cpp src/skinbake_core.cpp src/gpumeter.cpp src/gani.cpp src/panel.cpp src/estudio.cpp src/estudio_escena.cpp src/cmdlistguard.cpp src/relwatch.cpp src/cobertura.cpp src/rastro.cpp src/rastro_v4.cpp src/publico.cpp src/solluz.cpp src/motorlink.cpp src/menumouse.cpp src/motorpage.cpp src/motorgizmo.cpp src/motorgrid.cpp src/motorextra.cpp src/motorsound.cpp src/borderless.cpp src/motorscene.cpp src/motorvista.cpp src/motorjug.cpp src/motorpj.cpp src/motorlab.cpp src/perfrec.cpp src/tiron.cpp src/menuvisual.cpp src/repeticion.cpp src/kits_hd.cpp src/rtshadow.cpp src/rtestadio.cpp src/archivojuego.cpp src/cuadro.cpp
>>>>>>> 407ff62babfe5b19a8d3c3f4bac3ddfe2b3b499d
  ${imgui_SOURCE_DIR}/imgui.cpp
  ${imgui_SOURCE_DIR}/imgui_draw.cpp
  ${imgui_SOURCE_DIR}/imgui_tables.cpp
  ${imgui_SOURCE_DIR}/imgui_widgets.cpp
  ${imgui_SOURCE_DIR}/backends/imgui_impl_dx11.cpp
  ${imgui_SOURCE_DIR}/backends/imgui_impl_win32.cpp
  ${directxtk_SOURCE_DIR}/Src/DDSTextureLoader.cpp
  ${directxtk_SOURCE_DIR}/Src/ScreenGrab.cpp
  ${directxtk_SOURCE_DIR}/Src/WICTextureLoader.cpp)
target_include_directories(PES21FX PRIVATE src ${imgui_SOURCE_DIR} ${imgui_SOURCE_DIR}/backends
  ${directxtk_SOURCE_DIR}/Inc ${directxtk_SOURCE_DIR}/Src)
target_compile_definitions(PES21FX PRIVATE WIN32_LEAN_AND_MEAN NOMINMAX UNICODE _UNICODE)
target_link_libraries(PES21FX PRIVATE minhook dxgi dxguid ole32 uuid windowscodecs ws2_32)
set_target_properties(PES21FX PROPERTIES OUTPUT_NAME "d3d11" PREFIX "")
# (07/11) mapa del enlazador (d3d11.map, junto a la DLL): el medidor de VRAM lo lee para nombrar el archivo del mod que creo cada recurso
if(MSVC)
  target_link_options(PES21FX PRIVATE "/MAP")
endif()
# (19/12 kwjiz1) puente DX12, prueba 1: el shader de rayos (DXR 1.1, cs_6_5) lo compila dxc del Windows SDK y queda dentro de la DLL
# (rtshadow_cs.h). Si no hay dxc la DLL se arma igual, sin la sombra de rayos (el log lo dice).
file(GLOB _pes_dxc "C:/Program Files (x86)/Windows Kits/10/bin/10.*/x64/dxc.exe")
if(_pes_dxc)
  list(SORT _pes_dxc ORDER DESCENDING)
  list(GET _pes_dxc 0 PES_DXC)
  message(STATUS "dxc para el shader de rayos: ${PES_DXC}")
  set(_pes_rt_h ${CMAKE_BINARY_DIR}/gen/rtshadow_cs.h)
  add_custom_command(OUTPUT ${_pes_rt_h}
    COMMAND ${CMAKE_COMMAND} -E make_directory ${CMAKE_BINARY_DIR}/gen
    COMMAND "${PES_DXC}" -nologo -T cs_6_5 -E main -O3 -Vn g_rtShadowCS -Fh ${_pes_rt_h} ${CMAKE_SOURCE_DIR}/src/rt/pes_rtshadow_cs.hlsl
    DEPENDS ${CMAKE_SOURCE_DIR}/src/rt/pes_rtshadow_cs.hlsl ${CMAKE_SOURCE_DIR}/src/rt/pes_rt_inc.hlsli ${CMAKE_SOURCE_DIR}/src/rt/pes_rt_sun.hlsli
    COMMENT "dxc: shader de rayos")
  # (22/12 tc7k1c) pasada 2: la penumbra
  set(_pes_rtf_h ${CMAKE_BINARY_DIR}/gen/rtfilter_cs.h)
  add_custom_command(OUTPUT ${_pes_rtf_h}
    COMMAND ${CMAKE_COMMAND} -E make_directory ${CMAKE_BINARY_DIR}/gen
    COMMAND "${PES_DXC}" -nologo -T cs_6_5 -E main -O3 -Vn g_rtFilterCS -Fh ${_pes_rtf_h} ${CMAKE_SOURCE_DIR}/src/rt/pes_rtfilter_cs.hlsl
    DEPENDS ${CMAKE_SOURCE_DIR}/src/rt/pes_rtfilter_cs.hlsl ${CMAKE_SOURCE_DIR}/src/rt/pes_rt_inc.hlsli ${CMAKE_SOURCE_DIR}/src/rt/pes_rt_sun.hlsli
    COMMENT "dxc: filtro de la penumbra de los rayos")
  # (22/12 tc7k1c) luz de ambiente con los mismos rayos: trazado (cs_6_5) y promedio (cs_6_0)
  set(_pes_rta_h ${CMAKE_BINARY_DIR}/gen/rtamb_cs.h)
  add_custom_command(OUTPUT ${_pes_rta_h}
    COMMAND ${CMAKE_COMMAND} -E make_directory ${CMAKE_BINARY_DIR}/gen
    COMMAND "${PES_DXC}" -nologo -T cs_6_5 -E main -O3 -Vn g_rtAmbCS -Fh ${_pes_rta_h} ${CMAKE_SOURCE_DIR}/src/rt/pes_rtamb_cs.hlsl
    DEPENDS ${CMAKE_SOURCE_DIR}/src/rt/pes_rtamb_cs.hlsl ${CMAKE_SOURCE_DIR}/src/rt/pes_rt_inc.hlsli
    COMMENT "dxc: luz de ambiente con rayos")
  set(_pes_rtaf_h ${CMAKE_BINARY_DIR}/gen/rtambf_cs.h)
  add_custom_command(OUTPUT ${_pes_rtaf_h}
    COMMAND ${CMAKE_COMMAND} -E make_directory ${CMAKE_BINARY_DIR}/gen
    COMMAND "${PES_DXC}" -nologo -T cs_6_0 -E main -O3 -Vn g_rtAmbFilterCS -Fh ${_pes_rtaf_h} ${CMAKE_SOURCE_DIR}/src/rt/pes_rtambf_cs.hlsl
    DEPENDS ${CMAKE_SOURCE_DIR}/src/rt/pes_rtambf_cs.hlsl ${CMAKE_SOURCE_DIR}/src/rt/pes_rt_inc.hlsli
    COMMENT "dxc: promedio de la luz de ambiente")
  set(_pes_rtaf2_h ${CMAKE_BINARY_DIR}/gen/rtambf2_cs.h)
  add_custom_command(OUTPUT ${_pes_rtaf2_h}
    COMMAND ${CMAKE_COMMAND} -E make_directory ${CMAKE_BINARY_DIR}/gen
    COMMAND "${PES_DXC}" -nologo -T cs_6_0 -E main -O3 -D PASO=2 -Vn g_rtAmbFilter2CS -Fh ${_pes_rtaf2_h} ${CMAKE_SOURCE_DIR}/src/rt/pes_rtambf_cs.hlsl
    DEPENDS ${CMAKE_SOURCE_DIR}/src/rt/pes_rtambf_cs.hlsl ${CMAKE_SOURCE_DIR}/src/rt/pes_rt_inc.hlsli
    COMMENT "dxc: segundo promedio de la luz de ambiente, con el cuadro anterior")
  # (24/12 tc7k1c) el estadio en los rayos: mapa del sol de la cancha y luz de alrededor (rtestadio.cpp)
  foreach(_e sol luz)
    set(_pes_est_${_e}_h ${CMAKE_BINARY_DIR}/gen/est_${_e}_cs.h)
    set(_pes_est_v g_estSolCS)
    if(_e STREQUAL luz)
      set(_pes_est_v g_estLuzCS)
    endif()
    add_custom_command(OUTPUT ${_pes_est_${_e}_h}
      COMMAND ${CMAKE_COMMAND} -E make_directory ${CMAKE_BINARY_DIR}/gen
      COMMAND "${PES_DXC}" -nologo -T cs_6_5 -E main -O3 -Vn ${_pes_est_v} -Fh ${_pes_est_${_e}_h} ${CMAKE_SOURCE_DIR}/src/rt/pes_est_${_e}_cs.hlsl
      DEPENDS ${CMAKE_SOURCE_DIR}/src/rt/pes_est_${_e}_cs.hlsl ${CMAKE_SOURCE_DIR}/src/rt/pes_est_inc.hlsli
      COMMENT "dxc: el estadio en los rayos (${_e})")
  endforeach()
  target_sources(PES21FX PRIVATE ${_pes_rt_h} ${_pes_rtf_h} ${_pes_rta_h} ${_pes_rtaf_h} ${_pes_rtaf2_h} ${_pes_est_sol_h} ${_pes_est_luz_h})
  target_include_directories(PES21FX PRIVATE ${CMAKE_BINARY_DIR}/gen)
  target_compile_definitions(PES21FX PRIVATE PES_HAVE_RTCS=1)
else()
  message(WARNING "dxc no encontrado: la DLL sale sin la sombra de rayos")
endif()
