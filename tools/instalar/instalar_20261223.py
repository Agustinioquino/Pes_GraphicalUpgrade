"""Instala el paquete del 23/12 (DLL + 3 shaders + menus) y copia de seguridad de TODO lo que cambia, piernas v11 incluidas.
Los archivos de las piernas se copian aparte. Uso: python instalar_20261223.py <repo> <git.exe> <commit> <carpeta con d3d11.dll y .map> <carpeta del juego>
No sigue si el juego esta abierto o si algun archivo vivo no es el esperado. Primero comprueba y copia todo; recien despues escribe."""
import os
import shutil
import subprocess
import sys
import zlib

repo, git, commit, build, G = sys.argv[1:6]
FX, BK = os.path.join(G, "PES21FX"), os.path.join(G, "PES21FX", "backup_20261223_todo_junto")
aca = os.path.dirname(os.path.abspath(__file__))


def crc(p):
    return "%08X" % zlib.crc32(open(p, "rb").read())


def show(ruta, c=None):   # bytes tal cual estan en el commit (sin cambio de fines de linea)
    return subprocess.run([git, "-C", repo, "show", (c or commit) + ":" + ruta], check=True, capture_output=True).stdout


if "PES2021.exe" in subprocess.run(["tasklist"], capture_output=True, text=True, errors="replace").stdout:
    sys.exit("ALTO: el juego esta abierto")
nuevos = {"d3d11.dll": ("655658CD", "958284BC"), "d3d11.map": ("640FFA0D", "E66F57FB")}
for f, (_, n) in nuevos.items():
    assert crc(os.path.join(build, f)) == n, f + " compilado distinto"
sh = {"fccd955fa6f3e8eb-ps_replace.txt": "04AB3F68", "69758ab9d25e67d4-vs_replace.txt": "0011B346", "pes_expr.hlsli": "27F96DA7"}
shb = {f: show("package/PES21FX/shaders/" + f) for f in sh}
viejos = {f: "%08X" % zlib.crc32(show("package/PES21FX/shaders/" + f, "67e7683b")) for f in sh}
for f, n in sh.items():
    assert "%08X" % zlib.crc32(shb[f]) == n, f + " del repo distinto"
esperado = [(f, v[0]) for f, v in nuevos.items()] + [("PES21FX\\shaders\\" + f, c) for f, c in viejos.items()]
esperado += [(l.split(" ", 2)[2], l.split(" ", 2)[0]) for l in open(os.path.join(aca, "piernas_v11_crc.txt"), encoding="utf-8").read().splitlines()]
inis = {"PES21FX.ini": "es", "PES21FX_menu_en.ini": "en", "PES21FX_menu_pt.ini": "pt"}
mal = []
for f, c in esperado:
    p = os.path.join(G, f)
    v = crc(p) if os.path.isfile(p) else "NO ESTA"
    if v != c:
        mal.append("%s: vivo %s, esperado %s" % (f, v, c))
print("comprobados", len(esperado), "| distintos", len(mal))
print("\n".join(mal))
if any(m.startswith(("d3d11", "PES21FX\\shaders")) for m in mal):
    sys.exit("ALTO: la DLL o un shader vivo no es el esperado; no se cambio nada")
if os.path.exists(BK):
    sys.exit("ALTO: ya existe " + BK)
for f in [e[0] for e in esperado] + ["PES21FX\\" + i for i in inis]:   # copia de seguridad con las mismas carpetas
    p, q = os.path.join(G, f), os.path.join(BK, f)
    if os.path.isfile(p):
        os.makedirs(os.path.dirname(q), exist_ok=True)
        shutil.copy2(p, q)
        assert crc(p) == crc(q)
print("copia de seguridad lista en", BK)
tmp = os.path.join(BK, "_repo_ini")
os.makedirs(tmp)
for i, idioma in inis.items():
    r = os.path.join(tmp, i)
    open(r, "wb").write(show("package/PES21FX/" + i))
    m = os.path.join(aca, "menu650.py")
    open(m, "wb").write(show("tools/ojos/menu_650yz.py"))
    p = os.path.join(FX, i)
    subprocess.run([sys.executable, os.path.join(aca, "menu878.py"), p, r], check=True)
    subprocess.run([sys.executable, m, p, idioma], check=True)
for f, b in shb.items():
    open(os.path.join(FX, "shaders", f), "wb").write(b)
for f in ("d3d11.map", "d3d11.dll"):
    shutil.copy2(os.path.join(build, f), os.path.join(G, f))
for f in list(nuevos) + ["PES21FX\\shaders\\" + s for s in sh] + ["PES21FX\\" + i for i in inis]:
    print(crc(os.path.join(G, f)), f)
