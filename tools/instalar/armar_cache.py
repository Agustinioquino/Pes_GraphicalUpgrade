#!/usr/bin/env python3
"""(22/12 tc7k1c) Arma shaders\\cache_lista.bin: los shaders ya compilados en GitHub, con el nombre que les pone la cache de la DLL.

uso: armar_cache.py <carpeta shadercso> <shaders del repo (lo que compilo GitHub)> <shaders de la PC con el paquete encima> <salida.bin>

El nombre lleva el hash de la fuente de LA PC con sus includes (hooks.cpp: Fnv64, IncludesHash, CachePath, NamedHash). Un shader solo entra si
su fuente y todos sus includes son iguales a los del repo (sin contar los fines de linea): si no, la PC lo compila sola.
"""
import os, re, struct, sys
M = (1 << 64) - 1

def fnv(b):
    h = 0
    for c in b: h = (h * 0x100000001b3 & M) ^ c
    return h

class Dir:
    def __init__(s, d): s.d = d; s.c = {}; s.f = {}
    def read(s, n):
        if n not in s.c:
            p = os.path.join(s.d, n); s.c[n] = open(p, 'rb').read() if os.path.isfile(p) else None
        return s.c[n]
    def fnv(s, n):
        if n not in s.f: s.f[n] = fnv(s.read(n))
        return s.f[n]

def nombres(b):   # los #include "x" de un texto
    return [m.group(1).decode('latin-1') for m in re.finditer(rb'#include[^\n"]*"([^"]*)"', b)]

def includes(d, src):   # (hash, archivos) como IncludesHash
    seen, todo, h = [], [], 0
    def scan(t):
        for f in nombres(t):
            if f not in seen: seen.append(f); todo.append(f)
    scan(src)
    while todo:
        f = todo.pop(); b = d.read(f); nf = fnv(f.encode('latin-1'))
        if b is None: h = (h + nf * 3) & M; continue
        h = (h + (d.fnv(f) ^ (nf << 1 & M)) * 0x9E3779B97F4A7C15) & M; scan(b)
    return h, seen

def nombre_repl(d, n):
    k = d.fnv(n) ^ 0x5045533231465831
    if b'#include' in d.read(n): k ^= includes(d, d.read(n))[0]
    return '%s-%s_%016x.cso' % (n[:16], n[17:19], k or 1)

def nombre_propio(d, n, prof):
    k = d.fnv(n) ^ 0x50455346414345
    if b'#include' in d.read(n): k ^= includes(d, d.read(n))[0]
    h = 0
    for c in n: h = (h * 31 + ord(c)) & M
    return '%016x-%s_%016x.cso' % (h, prof, k)

def igual(repo, pc, n):
    norm = lambda b: None if b is None else b.replace(b'\r\n', b'\n')
    a, b = norm(repo.read(n)), norm(pc.read(n))
    if a is None or a != b: return False
    return all(norm(repo.read(f)) is not None and norm(repo.read(f)) == norm(pc.read(f)) for f in includes(repo, repo.read(n))[1])

def main():
    cso, repo, pc, out = sys.argv[1], Dir(sys.argv[2]), Dir(sys.argv[3]), sys.argv[4]
    ent, dist, sin = [], [], []
    for n in sorted(os.listdir(sys.argv[3])):
        r = re.fullmatch(r'[0-9a-fA-F]{16}-(ps|vs|cs)_replace\.txt', n); o = re.fullmatch(r'pes_.*_(ps|vs|gs|hs|ds|cs)\.hlsl', n)
        if not r and not o: continue
        f = os.path.join(cso, n.rsplit('.', 1)[0] + '.cso')
        if not igual(repo, pc, n): dist.append(n); continue
        if not os.path.isfile(f): sin.append(n); continue
        b = open(f, 'rb').read(); assert b[:4] == b'DXBC' and struct.unpack_from('<I', b, 24)[0] == len(b), f
        if r: ent.append((nombre_repl(pc, n), b))
        if o or n.startswith('498b30bad256e8ed-vs'): ent.append((nombre_propio(pc, n, (r or o).group(1) + '_5_0'), b))
    with open(out, 'wb') as w:
        w.write(b'PESC' + struct.pack('<I', len(ent)))
        for n, b in ent: w.write(struct.pack('<H', len(n)) + n.encode() + struct.pack('<I', len(b)) + b)
    print('%d compilados, %.1f MB' % (len(ent), os.path.getsize(out) / 1e6))
    print('distintos a los del repo (los compila la PC):', dist or 'ninguno'); print('sin compilar en GitHub:', sin or 'ninguno')

if __name__ == '__main__': main()
