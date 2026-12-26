#!/usr/bin/env python3
"""Variantes de PRUEBA del shader de composicion 619b para probar EN VIVO filas que la DLL instalada
todavia no conoce (901 / 902): la fila se cambia por un valor fijo. No es para instalar: al terminar
la prueba se vuelve a poner el archivo original.
  variantes_619b.py <619b...-ps_replace.txt del repo> <carpeta de salida>
Salen: tribuna_1 (902 prendida), tribuna_ver (902 + vista celeste), tribuna_fuerte (luz 0.40, azul 0.9),
       sombra_fisica_ver (vista de la 901), sin_tinte_rojo (901 solo para sacar los tintes rojizos, fuerza minima)."""
import sys, os
src, out = sys.argv[1], sys.argv[2]
t = open(src, encoding="latin-1", newline="").read()
A, B = "IniParams.Load(int2(902,0))", "IniParams.Load(int2(901,0))"
assert t.count(A) >= 2 and t.count(B) >= 2, "no encuentro las filas 901 / 902 en el shader"
V = {"tribuna_1": {A: "float4(1,0,0,0)"}, "tribuna_ver": {A: "float4(2,0,0,0)"},
     "tribuna_fuerte": {A: "float4(1,0.40,0.9,0)"}, "sombra_fisica_ver": {B: "float4(2,0,0,0)"},
     "sin_tinte_rojo": {B: "float4(1,0.02,0.02,0)"}}
os.makedirs(out, exist_ok=True)
for n, r in V.items():
    s = t
    for k, v in r.items(): s = s.replace(k, v)
    open(os.path.join(out, n + ".txt"), "w", encoding="latin-1", newline="").write(s)
    print(n, len(s))
