"""Instala el segundo paquete del 23/12 (fila 879: brazo bajo la manga larga, guantes sin fisica, 16 musculos de pierna).
Uso: python instalar_20261223b.py <repo> <git.exe> <commit> <carpeta con d3d11.dll y .map> <carpeta del juego> [--probar]
No sigue si el juego esta abierto o si algun archivo vivo no es el esperado. Comprueba todo, copia de seguridad y recien ahi escribe.
Los menus y el cloth_sim.hlsl se arman aparte, se comprueban y se copian al final con el resto."""
import os
import shutil
import subprocess
import sys
import tempfile
import zlib

repo, git, commit, build, G = sys.argv[1:6]
BK = os.path.join(G, "PES21FX", "backup_20261223_manga_musculos")


def crcb(b):
    return "%08X" % zlib.crc32(b)


def leer(p):
    with open(p, "rb") as f:
        return f.read()


def show(ruta):   # bytes tal cual estan en el commit (sin cambio de fines de linea)
    return subprocess.run([git, "-C", repo, "show", commit + ":" + ruta], check=True, capture_output=True).stdout


if "PES2021.exe" in subprocess.run(["tasklist"], capture_output=True, text=True, errors="replace").stdout:
    sys.exit("ALTO: el juego esta abierto")
SH, TX, CS = "PES21FX\\shaders\\", "PES21FX\\textures\\pes_limb_thigh2_", "cloth-mod\\shaders\\cloth_sim.hlsl"
# archivo: (CRC vivo esperado, CRC nuevo; None = recien compilado)
plan = {
    "d3d11.map": ("E66F57FB", None), "d3d11.dll": ("958284BC", None),
    SH + "pes_skintone.hlsli": ("62504C51", "4FAABBFB"), SH + "pes_limbs.hlsli": ("0DDC73BC", "322EE7D9"),
    TX + "long.dds": ("94E95C0C", "14FF891B"), TX + "long_classic.dds": ("4ED01ED0", "3628DCDD"),
    TX + "middle.dds": ("14C4E009", "E28C5380"), TX + "middle_classic.dds": ("2FBA52CA", "FB08E6EE"),
    TX + "short.dds": ("243E9A39", "3C44E1EC"), TX + "short_classic.dds": ("F7106D3E", "12855171"),
    CS: ("784D0473", "17C42705"),
    "PES21FX\\PES21FX.ini": ("22F9B88F", "FDF4B545"),
    "PES21FX\\PES21FX_menu_en.ini": ("D2588954", "7C9D2B3F"), "PES21FX\\PES21FX_menu_pt.ini": ("061A1F25", "3DB5A5D1"),
}
mal = []
for f, (v, _) in plan.items():
    p = os.path.join(G, f)
    c = crcb(leer(p)) if os.path.isfile(p) else "NO ESTA"
    if c != v:
        mal.append("%s: vivo %s, esperado %s" % (f, c, v))
print("comprobados", len(plan), "| distintos", len(mal))
if mal:
    sys.exit("ALTO, no se cambio nada:\n" + "\n".join(mal))

tmp = tempfile.mkdtemp()
nuevo = {}
for f, (_, n) in plan.items():
    if f.startswith("d3d11"):
        b = leer(os.path.join(build, f))
    elif f.endswith(".ini") or f == CS:
        viejo = os.path.join(tmp, os.path.basename(f))
        shutil.copy2(os.path.join(G, f), viejo)
        tool = os.path.join(tmp, "tool.py")
        if f == CS:
            open(tool, "wb").write(show("tools/patch_cloth_sim_guantes.py"))
            subprocess.run([sys.executable, tool, viejo], check=True)
        else:
            open(tool, "wb").write(show("tools/instalar/menu879.py"))
            r = viejo + ".repo"
            open(r, "wb").write(show("package/PES21FX/" + os.path.basename(f)))
            subprocess.run([sys.executable, tool, viejo, r], check=True)
        b = leer(viejo)
    else:
        b = show("package/" + f.replace("\\", "/"))
    if n and crcb(b) != n:
        sys.exit("ALTO, no se cambio nada: %s armado %s, esperado %s" % (f, crcb(b), n))
    nuevo[f] = b
print("los", len(nuevo), "archivos nuevos estan armados y son los esperados")
if "--probar" in sys.argv:
    sys.exit("PRUEBA OK: no se escribio nada")
if os.path.exists(BK):
    sys.exit("ALTO: ya existe " + BK)
for f, (v, _) in plan.items():
    q = os.path.join(BK, f)
    os.makedirs(os.path.dirname(q), exist_ok=True)
    shutil.copy2(os.path.join(G, f), q)
    assert crcb(leer(q)) == v
print("copia de seguridad lista en", BK)
for f, b in nuevo.items():
    open(os.path.join(G, f), "wb").write(b)
for f, b in nuevo.items():
    c = crcb(leer(os.path.join(G, f)))
    print(c, "OK" if c == crcb(b) else "MAL", f)
