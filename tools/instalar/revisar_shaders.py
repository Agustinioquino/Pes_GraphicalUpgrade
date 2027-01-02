"""Compila con fxc (el compilador que usa el juego) los shaders que cambian desde <base>, contando los que incluyen un .hlsli cambiado.
Uso: python revisar_shaders.py <repo> <git.exe> <base>"""
import concurrent.futures as cf
import glob
import os
import re
import subprocess
import sys

repo, git, base = sys.argv[1:4]
D = os.path.join(repo, "package", "PES21FX", "shaders")
fx = sorted(glob.glob("C:/Program Files (x86)/Windows Kits/10/bin/*/x64/fxc.exe"))[-1]
camb = {os.path.basename(x) for x in subprocess.run([git, "-C", repo, "diff", "--name-only", base, "HEAD", "--", "package/PES21FX/shaders"],
                                                    check=True, capture_output=True, text=True).stdout.split()}
inc = {}
for f in os.listdir(D):
    if f.endswith((".txt", ".hlsl", ".hlsli")):
        inc[f] = set(re.findall(r'^\s*#include\s+"([^"]+)"', open(os.path.join(D, f), encoding="latin1").read(), re.M))
while True:   # arrastra a los que incluyen algo cambiado
    mas = {f for f, i in inc.items() if i & camb} - camb
    if not mas:
        break
    camb |= mas
lista = sorted(f for f in camb if f.endswith((".hlsl", "_replace.txt")))


def uno(f):
    m = re.search(r"[-_](ps|vs|gs|hs|ds)[_.]", f)
    r = subprocess.run([fx, "/nologo", "/O3", "/T", (m.group(1) if m else "cs") + "_5_0", "/E", "main", "/I", D, "/Fo", "NUL", os.path.join(D, f)],
                       capture_output=True, text=True, errors="replace")
    return f, r.returncode, (r.stdout + r.stderr)[-1500:]


with cf.ThreadPoolExecutor(6) as ex:
    mal = [x for x in ex.map(uno, lista) if x[1]]
for f, _, t in mal:
    print("====", f, "\n", t)
print("shaders revisados:", len(lista), "| con errores:", len(mal))
sys.exit(1 if mal else 0)
