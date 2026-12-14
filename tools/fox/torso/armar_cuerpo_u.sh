#!/bin/sh
# (14/12 azl302) cuerpo_u del modelo unico: cuello soldado a la cara (v2) -> union del brazo + perfil del biceps -> dorsal.
# uso: armar_cuerpo_u.sh <cuerpo_u de entrada> <face_high.fmdl> <salida>
set -e
D=$(dirname "$0"); T=$(mktemp -d)
python3 "$D/cuello/soldar_cuello.py" "$1" "$2" "$T/a.fmdl"
python3 "$D/brazo/unir_brazo.py" "$T/a.fmdl" "$T/b.fmdl"
python3 "$D/brazo/esculpir_dorsal.py" "$T/b.fmdl" "$3"
rm -rf "$T"
