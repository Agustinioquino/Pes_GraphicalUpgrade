#!/bin/bash
# Entorno de pruebas en la nube (25/12 tc7k1c): DirectX 11 sin placa de video, con Wine + Mesa (llvmpipe). Probado en Ubuntu 24.04.
#   ./nube.sh preparar            instala Wine, Xvfb y Mesa, compila redibujar.exe y prueba_ida_vuelta.exe con mingw, y corre la prueba de ida y vuelta
#   ./nube.sh redibujar <args>    corre redibujar.exe (los mismos argumentos que en Windows; las rutas de Linux van tal cual)
#   ./nube.sh cso <carpeta>       baja a <carpeta> los shaders del mod compilados por fxc de la rama build-<rama actual> (shadercso/)
# OJO: Wine 9 muere con "free(): invalid pointer" si hereda el entorno de la sesion: por eso todo corre con env -i.
set -e
AQUI="$(cd "$(dirname "$0")" && pwd)"; OUT="${CUADRO_OUT:-/tmp/cuadro}"; mkdir -p "$OUT"
W() { pgrep Xvfb >/dev/null || { Xvfb :97 -screen 0 1280x720x24 >/dev/null 2>&1 & sleep 2; }
      env -i HOME=/root PATH=/usr/bin:/bin USER=root WINEPREFIX="$OUT/wine" DISPLAY=:97 WINEDEBUG=-all LIBGL_ALWAYS_SOFTWARE=1 wine "$@"; }
case "$1" in
  preparar)
    which wine Xvfb x86_64-w64-mingw32-g++ >/dev/null 2>&1 || { export DEBIAN_FRONTEND=noninteractive; apt-get update -qq; apt-get install -y -qq --no-install-recommends wine64 wine libwine xvfb libgl1-mesa-dri libglx-mesa0 g++-mingw-w64-x86-64; }
    for t in redibujar prueba_ida_vuelta; do x86_64-w64-mingw32-g++ -O1 -std=c++17 -static -o "$OUT/$t.exe" "$AQUI/$t.cpp" -ld3d11 -ld3dcompiler_47; done
    [ -d "$OUT/wine" ] || W wineboot -i >/dev/null 2>&1 || true
    cd "$OUT" && W prueba_ida_vuelta.exe
    echo "== 1: mismo shader (tiene que dar diferencia 0)"; W redibujar.exe prueba.pesdraw --salida ida || true
    echo "== 2: con una opcion cambiada (tiene que dar diferencia)"; W redibujar.exe prueba.pesdraw --ini "x5=0.5" --salida ida_cambio || true
    echo "== 3: escena dificil, mismo shader (tiene que dar diferencia 0)"; W redibujar.exe prueba2.pesdraw --salida ida2 || true ;;
  redibujar) shift; cd "$OUT" && W "$OUT/redibujar.exe" "$@" ;;
  cso) R="$(git -C "$AQUI" rev-parse --abbrev-ref HEAD)"; git -C "$AQUI" fetch -q --depth 1 origin "build-$R"; mkdir -p "$2"; git -C "$(git -C "$AQUI" rev-parse --show-toplevel)" archive FETCH_HEAD shadercso | tar -x -C "$2"; ls "$2/shadercso" | wc -l ;;
  *) sed -n 2,6p "$0" ;;
esac
