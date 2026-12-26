cmake_minimum_required(VERSION 3.20)
project(cuadro CXX)
set(CMAKE_CXX_STANDARD 17)
# redibujar: repite un dibujo grabado del juego con el shader que se quiera probar. prueba_ida_vuelta: graba un dibujo de prueba sin el juego.
add_executable(redibujar redibujar.cpp)
add_executable(prueba_ida_vuelta prueba_ida_vuelta.cpp)
foreach(t redibujar prueba_ida_vuelta)
  target_link_libraries(${t} d3d11 d3dcompiler)
endforeach()
