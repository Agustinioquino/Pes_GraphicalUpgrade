"""Instala el estadio en los rayos (filas 890 a 893): d3d11.dll / .map, cinco shaders (uno nuevo: pes_estadio.hlsli) y tres ini.
Uso: python instalar_estadio_20261224.py <repo> <git.exe> <commit> <carpeta con d3d11.dll y .map> <carpeta del juego> [--probar]
No sigue si el juego esta abierto o si algo vivo no es lo del paquete anterior (504346dd, DLL 5D446289). Comprueba todo, guarda copia de seguridad y
recien ahi escribe. En los ini solo se SUMAN valores. Para volver atras: copiar el respaldo y borrar shaders\\pes_estadio.hlsli."""
import os
import re
import subprocess
import sys
import tempfile
import zlib

repo, git, commit, build, G = sys.argv[1:6]
probar = "--probar" in sys.argv
BASE = "504346dd"
BK = os.path.join(G, "PES21FX", "backup_20261224_estadio")
VIVA = {"d3d11.dll": "5D446289", "d3d11.map": "6EAB679D"}
SH = ["PES21FX/shaders/" + n for n in ("619b86cb5691cdce-ps_replace.txt", "b8a29991599380d3-ps_replace.txt", "e9c13241d7bc9625-ps_replace.txt", "pes_sunroof.hlsli")]
NUEVO = "PES21FX/shaders/pes_estadio.hlsli"
GUIONES = ("menu890.py",)
NUEVOS = {c + n for n in ("890", "891") for c in "xyzw"}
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
for f in SH:
    viejo[f], nuevo[f] = leer(os.path.join(G, f)), show("package/" + f)
    if viejo[f].replace(b"\r\n", b"\n") != show("package/" + f, BASE).replace(b"\r\n", b"\n"):
        mal.append(f + " vivo no es el de " + BASE)
if os.path.exists(os.path.join(G, NUEVO)):
    mal.append(NUEVO + " ya existe en el juego")
nuevo[NUEVO] = show("package/" + NUEVO)
cambian = subprocess.run([git, "-C", repo, "diff", "--name-only", BASE, commit, "--", "package"], check=True, capture_output=True, text=True).stdout.split()
faltan = set(cambian) - {"package/" + f for f in SH} - {"package/PES21FX/" + n for n in INIS} - {"package/" + NUEVO}
if faltan:
    mal.append("el commit cambia archivos que este instalador no lleva: %s" % sorted(faltan))
with tempfile.TemporaryDirectory() as t:
    for g in GUIONES:
        open(os.path.join(t, g), "wb").write(show("tools/instalar/" + g))
    for n in INIS:
        f = "PES21FX/" + n
        viejo[f] = leer(os.path.join(G, f))
        a, r = os.path.join(t, n), os.path.join(t, "repo_" + n)
        open(a, "wb").write(viejo[f])
        open(r, "wb").write(show("package/" + f))
        falla = ""
        for g in GUIONES:
            p = subprocess.run([sys.executable, os.path.join(t, g), a, r], capture_output=True, text=True)
            if p.returncode:
                falla = "%s con %s: %s" % (n, g, (p.stderr or p.stdout).strip()[-300:])
                break
        if falla:
            mal.append(falla)
            continue
        nuevo[f] = leer(a)
        va, vb = valores(viejo[f]), valores(nuevo[f])
        dif = {k: (va.get(k), vb.get(k)) for k in set(va) | set(vb) if va.get(k) != vb.get(k)}
        print(n, "valores que cambian:", dif)
        suma = {k for k, v in dif.items() if v[0] is None}
        if set(dif) - suma or suma != (NUEVOS if n == "PES21FX.ini" else set()):
            mal.append(n + ": cambian valores de mas o faltan nuevos")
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
    print("%-45s %s -> %s %s" % (f, crcb(viejo[f]) if f in viejo else "(nuevo)", crcb(b), "bien" if leer(os.path.join(G, f)) == b else "MAL"))
print("respaldo:", BK)
