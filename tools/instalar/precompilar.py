r"""Compila ANTES de instalar los shaders que cambian y los deja con el nombre que espera la DLL en shaders\cache, asi el primer arranque no se
queda en negro esperando (24/12: la composicion 619b tarda unos 4 minutos y el juego no dibujaba). Misma llave que hooks.cpp (Fnv64 / IncludesHash).
Uso: python precompilar.py <repo> <git.exe> <base> <commit> <carpeta del juego> <carpeta de salida>
     python precompilar.py --verificar <carpeta del juego> <shader> [<shader> ...]     (dice si la llave de lo que esta puesto existe en la cache)
De la carpeta del juego solo lee."""
import concurrent.futures as cf
import glob
import os
import re
import subprocess
import sys
import tempfile

M = (1 << 64) - 1


def fnv(b):
    h = 0
    for c in b:   # FNV-1 que arranca en 0, como en hooks.cpp
        h = ((h * 0x100000001B3) & M) ^ c
    return h


_memo = {}


def fnvf(b):
    if b not in _memo:
        _memo[b] = fnv(b)
    return _memo[b]


def incluidos(t):   # igual que scan() de hooks.cpp: tambien cuenta los que estan en un comentario
    out, p = [], 0
    while True:
        p = t.find(b"#include", p)
        if p < 0:
            return out
        p += 8
        nl, q = t.find(b"\n", p), t.find(b'"', p)
        if q < 0 or (nl >= 0 and q > nl):
            continue
        e = t.find(b'"', q + 1)
        if e < 0:
            return out
        out.append(t[q + 1:e])
        p = e + 1


def leer(d, n):
    try:
        with open(os.path.join(d, n), "rb") as f:
            return f.read()
    except OSError:
        return None


def nombre(d, f):   # nombre del .cso para el shader f con los archivos de la carpeta d
    src = leer(d, f)
    seen, todo, h = set(), [], 0

    def scan(t):
        for i in incluidos(t):
            if i not in seen:
                seen.add(i)
                todo.append(i)
    scan(src)
    while todo:
        i = todo.pop()
        b = leer(d, i.decode("latin1"))
        if b is None:
            h = (h + fnv(i) * 3) & M
            continue
        h = (h + ((fnvf(b) ^ ((fnv(i) << 1) & M)) * 0x9E3779B97F4A7C15)) & M
        scan(b)
    m = re.match(r"([0-9a-f]{16})-(ps|vs|cs)_replace\.txt$", f)
    k = fnvf(src) ^ (0x5045533231465831 if m else 0x50455346414345)
    if b"#include" in src:
        k ^= h
    if m:
        return "%s-%s_%016x.cso" % (m.group(1), m.group(2), k or 1)
    n = 0
    for c in f:
        n = (n * 31 + ord(c)) & M
    return "%016x-%s_5_0_%016x.cso" % (n, tipo(f), k)


def tipo(f):
    m = re.search(r"[-_](ps|vs|gs|hs|ds|cs)[_.]", f)
    return m.group(1)


if __name__ == "__main__":
    if sys.argv[1] == "--verificar":
        D = os.path.join(sys.argv[2], "PES21FX", "shaders")
        for f in sys.argv[3:]:
            n = nombre(D, f)
            print(f, n, "ESTA en la cache" if os.path.exists(os.path.join(D, "cache", n)) else "NO esta")
        sys.exit(0)
    repo, git, base, commit, G, sal = sys.argv[1:7]
    V = os.path.join(G, "PES21FX", "shaders")
    fx = sorted(glob.glob("C:/Program Files (x86)/Windows Kits/10/bin/*/x64/fxc.exe"))[-1]

    def g(*a):
        return subprocess.run([git, "-C", repo, *a], check=True, capture_output=True).stdout
    with tempfile.TemporaryDirectory() as t:   # como va a quedar la carpeta: lo que esta puesto + lo que cambia
        txt = [f for f in os.listdir(V) if f.endswith((".txt", ".hlsl", ".hlsli"))]
        for f in txt:
            open(os.path.join(t, f), "wb").write(leer(V, f))
        camb = {os.path.basename(x) for x in g("diff", "--name-only", base, commit, "--", "package/PES21FX/shaders").decode().split()}
        for f in camb:
            open(os.path.join(t, f), "wb").write(g("show", commit + ":package/PES21FX/shaders/" + f))
        inc = {f: {i.decode("latin1") for i in incluidos(leer(t, f))} for f in os.listdir(t)}
        while True:
            mas = {f for f, i in inc.items() if i & camb} - camb
            if not mas:
                break
            camb |= mas
        lista = [f for f in sorted(camb) if re.search(r"-(ps|vs|cs)_replace\.txt$|_(ps|vs|gs|hs|ds|cs)\.hlsl$", f)]
        lista.sort(key=lambda f: -os.path.getsize(os.path.join(t, f)))
        os.makedirs(sal, exist_ok=True)

        def uno(f):
            n = os.path.join(sal, nombre(t, f))
            if os.path.exists(n):
                return f, 0, "ya estaba"
            r = subprocess.run([fx, "/nologo", "/O3", "/T", tipo(f) + "_5_0", "/E", "main", "/I", t, "/Fo", n + ".tmp", os.path.join(t, f)],
                               capture_output=True, text=True, errors="replace")
            b = leer(sal, n + ".tmp") or b""
            if r.returncode or b[:4] != b"DXBC" or int.from_bytes(b[24:28], "little") != len(b):
                return f, 1, (r.stdout + r.stderr)[-1500:]
            os.replace(n + ".tmp", n)
            return f, 0, os.path.basename(n)
        with cf.ThreadPoolExecutor(6) as ex:
            res = list(ex.map(uno, lista))
    for f, c, m in res:
        print("MAL " if c else "bien", f, m)
    print("preparados:", len(res), "| con errores:", sum(c for _, c, _ in res))
    sys.exit(1 if any(c for _, c, _ in res) else 0)
