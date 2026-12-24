"""Instala el paquete del 24/12: rayos y Lumen para todos los jugadores (881), camara que sigue caras, carteles quietos, categorias del menu,
sol real (628 / 888), pelo, pasto de cerca (885..887) y piernas v12 (fila 880, shaders, dds, common_package.fpk y cuatro piezas de Messi).
Uso: python instalar_20261224.py <repo> <git.exe> <commit> <carpeta con d3d11.dll y .map> <carpeta del juego> <carpeta del paquete piernas_v12> [--probar]
No sigue si el juego esta abierto o si algun archivo vivo no es el del paquete anterior (e464444e). Comprueba todo, copia de seguridad y recien ahi escribe.
Los tres ini se editan por renglones (Agustin guardo cambios desde el menu): se comprueba que ningun valor suyo cambie."""
import os
import re
import subprocess
import sys
import tempfile
import zlib

repo, git, commit, build, G, PIERNAS = sys.argv[1:7]
BASE = "e464444e"
BK = os.path.join(G, "PES21FX", "backup_20261224_todo_junto")
VIVA = {"d3d11.dll": "CD92C385", "d3d11.map": "89E878F0"}
MESSI = "Dream Patch Sider\\livecpk\\Dream Patch 21 Faces\\Asset\\model\\character\\face\\real\\7511\\#Win\\"
SUELTOS = {   # paquete piernas v12: (vivo esperado, nuevo)
    "Dream Patch Sider\\livecpk\\TorsoBody\\Asset\\model\\character\\#Win\\common_package.fpk": ("03635FF5", "48F86163"),
    MESSI + "thigh_short.fmdl": ("A48CBCBA", "D79798A5"),
    MESSI + "thigh_middle.fmdl": ("E9EA308C", "CE51F173"),
    MESSI + "thigh_long.fmdl": ("03C1F72D", "33CA6CFB"),
    MESSI + "socks_middle.fmdl": ("3683931A", "16C4E6E3"),
}
INIS = ("PES21FX.ini", "PES21FX_menu_en.ini", "PES21FX_menu_pt.ini")


def crcb(b):
    return "%08X" % zlib.crc32(b)


def leer(p):
    with open(p, "rb") as f:
        return f.read()


def gitb(*a):
    return subprocess.run([git, "-C", repo, *a], check=True, capture_output=True).stdout


def show(ruta, c=None):   # bytes tal cual estan en el commit (sin cambio de fines de linea)
    return gitb("show", (c or commit) + ":" + ruta)


def valores(b):
    d = {}
    for l in b.decode("latin1").splitlines():
        m = re.match(r"([xyzw]\d+)\s*=\s*(.*)", l)
        if m:
            d.setdefault(m.group(1), []).append(m.group(2))
    return d


if "PES2021.exe" in subprocess.run(["tasklist"], capture_output=True, text=True, errors="replace").stdout:
    sys.exit("ALTO: el juego esta abierto")
mal, nuevo, viejo = [], {}, {}
for f, v in VIVA.items():
    viejo[f] = leer(os.path.join(G, f))
    nuevo[f] = leer(os.path.join(build, f))
    if crcb(viejo[f]) != v:
        mal.append("%s: vivo %s, esperado %s" % (f, crcb(viejo[f]), v))
for f, (v, n) in SUELTOS.items():
    viejo[f] = leer(os.path.join(G, f))
    nuevo[f] = leer(os.path.join(PIERNAS, os.path.basename(f)))
    if crcb(viejo[f]) != v:
        mal.append("%s: vivo %s, esperado %s" % (f, crcb(viejo[f]), v))
    if crcb(nuevo[f]) != n:
        mal.append("%s: el del paquete es %s, esperado %s" % (f, crcb(nuevo[f]), n))
for l in gitb("diff", "--name-status", BASE, commit, "--", "package/PES21FX/shaders", "package/PES21FX/textures").decode().splitlines():
    st, ruta = l.split("\t")
    f = ruta[len("package/"):].replace("/", "\\")
    p = os.path.join(G, f)
    assert st in "AM", l
    nuevo[f] = show(ruta)
    if st == "A":
        if os.path.exists(p) and leer(p) != nuevo[f]:
            mal.append(f + ": es nuevo y ya habia otro")
        continue
    viejo[f] = leer(p) if os.path.isfile(p) else b""
    if crcb(viejo[f]) != crcb(show(ruta, BASE)):
        mal.append("%s: vivo %s, esperado %s" % (f, crcb(viejo[f]), crcb(show(ruta, BASE))))
print("comprobados", len(nuevo), "| distintos", len(mal))
if mal:
    sys.exit("ALTO, no se cambio nada:\n" + "\n".join(mal))

tmp = tempfile.mkdtemp()
for n in INIS:
    f = "PES21FX\\" + n
    viejo[f] = leer(os.path.join(G, f))
    open(os.path.join(tmp, n), "wb").write(viejo[f])
    open(os.path.join(tmp, n + ".repo"), "wb").write(show("package/PES21FX/" + n))
for t in ("menu880.py", "menu881.py", "menu885.py", "menu628.py", "menu_categorias.py"):
    open(os.path.join(tmp, t), "wb").write(show("tools/instalar/" + t))
for n in INIS:
    for t in ("menu880.py", "menu881.py", "menu885.py", "menu628.py"):
        subprocess.run([sys.executable, os.path.join(tmp, t), os.path.join(tmp, n), os.path.join(tmp, n + ".repo")], check=True)
subprocess.run([sys.executable, os.path.join(tmp, "menu_categorias.py"), tmp], check=True)
for n in INIS:
    f = "PES21FX\\" + n
    nuevo[f] = leer(os.path.join(tmp, n))
    a, b = valores(viejo[f]), valores(nuevo[f])
    assert all(b.get(k) == v for k, v in a.items()), "cambiaria un valor de " + n
    print(n, "valores nuevos:", " ".join(sorted(set(b) - set(a))) or "ninguno", "|", crcb(viejo[f]), ">", crcb(nuevo[f]))
print("los", len(nuevo), "archivos nuevos estan armados; DLL", crcb(nuevo["d3d11.dll"]), len(nuevo["d3d11.dll"]), "map", crcb(nuevo["d3d11.map"]))
if "--probar" in sys.argv:
    sys.exit("PRUEBA OK: no se escribio nada")
if os.path.exists(BK):
    sys.exit("ALTO: ya existe " + BK)
for f, b in viejo.items():
    q = os.path.join(BK, f)
    os.makedirs(os.path.dirname(q), exist_ok=True)
    open(q, "wb").write(b)
    assert leer(q) == b
print("copia de seguridad lista en", BK)
for f, b in nuevo.items():
    open(os.path.join(G, f), "wb").write(b)
for f, b in nuevo.items():
    c = crcb(leer(os.path.join(G, f)))
    print(c, "OK" if c == crcb(b) else "MAL", f)
