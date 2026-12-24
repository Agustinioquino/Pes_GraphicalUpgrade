"""Instala el arreglo de la franja de pasto aplastada (PR 143): d3d11.dll / .map, pes_grass_cull_cs.hlsl y los tres ini (menu887.py).
Uso: python instalar_franja_20261224.py <repo> <git.exe> <commit> <carpeta con d3d11.dll y .map> <carpeta del juego> [--probar]
No sigue si el juego esta abierto o si la DLL, el mapa o el shader vivos no son los del paquete anterior (87bb9abe, DLL 46D971BD).
Comprueba todo, guarda copia de seguridad y recien ahi escribe. En los ini solo cambia w887; lo que Agustin guardo desde el menu queda igual."""
import os
import re
import subprocess
import sys
import tempfile
import zlib

repo, git, commit, build, G = sys.argv[1:6]
probar = "--probar" in sys.argv
BASE = "87bb9abe"
BK = os.path.join(G, "PES21FX", "backup_20261224_franja_pasto")
VIVA = {"d3d11.dll": "46D971BD", "d3d11.map": "3C6F50FB"}
CS = "PES21FX/shaders/pes_grass_cull_cs.hlsl"
INIS = ("PES21FX.ini", "PES21FX_menu_en.ini", "PES21FX_menu_pt.ini")


def crcb(b):
    return "%08X" % zlib.crc32(b)


def leer(p):
    with open(p, "rb") as f:
        return f.read()


def show(ruta, c=None):   # bytes tal cual estan en el commit
    return subprocess.run([git, "-C", repo, "show", (c or commit) + ":" + ruta], check=True, capture_output=True).stdout


def valores(b):
    d = {}
    for l in b.decode("latin1").splitlines():
        m = re.match(r"([xyzw]\d+)\s*=\s*(.*)", l)
        if m:
            d.setdefault(m.group(1), []).append(m.group(2).strip())
    return d


if "PES2021.exe" in subprocess.run(["tasklist"], capture_output=True, text=True, errors="replace").stdout:
    sys.exit("ALTO: el juego esta abierto")
viejo, nuevo, mal = {}, {}, []
for f, v in VIVA.items():
    viejo[f], nuevo[f] = leer(os.path.join(G, f)), leer(os.path.join(build, f))
    if crcb(viejo[f]) != v:
        mal.append("%s vivo %s, se esperaba %s" % (f, crcb(viejo[f]), v))
viejo[CS], nuevo[CS] = leer(os.path.join(G, CS)), show("package/" + CS)
if viejo[CS].replace(b"\r\n", b"\n") != show("package/" + CS, BASE).replace(b"\r\n", b"\n"):
    mal.append(CS + " vivo no es el de " + BASE)
with tempfile.TemporaryDirectory() as t:
    guion = os.path.join(t, "menu887.py")
    open(guion, "wb").write(show("tools/instalar/menu887.py"))
    for n in INIS:
        f = "PES21FX/" + n
        viejo[f] = leer(os.path.join(G, f))
        a, r = os.path.join(t, n), os.path.join(t, "repo_" + n)
        open(a, "wb").write(viejo[f])
        open(r, "wb").write(show("package/" + f))
        p = subprocess.run([sys.executable, guion, a, r], capture_output=True, text=True)
        if p.returncode:
            mal.append("%s: %s" % (n, (p.stderr or p.stdout).strip()[-300:]))
            continue
        nuevo[f] = leer(a)
        va, vb = valores(viejo[f]), valores(nuevo[f])
        dif = {k: (va.get(k), vb.get(k)) for k in set(va) | set(vb) if va.get(k) != vb.get(k)}
        print(n, "valores que cambian:", dif)
        if set(dif) - {"w887"}:
            mal.append(n + ": cambian valores de mas")
if mal:
    sys.exit("ALTO, no se toco nada:\n  " + "\n  ".join(mal))
if probar:
    sys.exit("PRUEBA BIEN: se escribirian %d archivos" % len(nuevo))
if os.path.exists(BK):
    sys.exit("ALTO: ya existe " + BK)
for f, b in viejo.items():
    d = os.path.join(BK, f)
    os.makedirs(os.path.dirname(d), exist_ok=True)
    open(d, "wb").write(b)
    if leer(d) != b:
        sys.exit("ALTO: la copia de seguridad de %s no quedo igual; no se toco el juego" % f)
for f, b in nuevo.items():
    open(os.path.join(G, f), "wb").write(b)
for f, b in nuevo.items():
    print("%-45s %s -> %s %s" % (f, crcb(viejo[f]), crcb(b), "bien" if leer(os.path.join(G, f)) == b else "MAL"))
print("respaldo:", BK)
