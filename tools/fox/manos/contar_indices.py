#!/usr/bin/env python3
"""Suma triangulos degenerados (v, v, v: no se dibujan) al final de cada malla para que cada dibujo tenga su propia cantidad de
indices y la DLL (manos.cpp: x302 / y302, kLimbs, kVars) los distinga. Las de TorsoBody hacian lo mismo (60405 / 60408 / 60411 / 60414).
uso: contar_indices.py entrada.fmdl salida.fmdl extra_malla0 [extra_malla1 ...]"""
import sys, types
import numpy as np
sys.path.insert(0, '/home/user/w/tools'); sys.path.insert(0, '/home/user/repo/tools/fox')
sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
from subdividir_publico import read_mesh, rebuild
from fmdl import Fmdl
src, dst = sys.argv[1], sys.argv[2]; extra = [int(x) for x in sys.argv[3:]]
F = Fmdl(src); new = {}
for m, k in enumerate(extra):
    M = read_mesh(F, m)
    T = np.asarray(M['faces']).reshape(-1, 3)
    # quitar degenerados previos (se puede correr de nuevo)
    T = T[~((T[:, 0] == T[:, 1]) & (T[:, 1] == T[:, 2]))]
    T = np.concatenate([T, np.zeros((k, 3), T.dtype)]) if k else T
    new[m] = (M['nvert'], T, M['streams'])
open(dst, 'wb').write(rebuild(F, new))
G = Fmdl(dst)
print(dst, [len(np.asarray(read_mesh(G, m)['faces']).reshape(-1, 3)) * 3 for m in range(G.b0[3][0])])
