"""Instala la DLL grande (dac0e514: pelo 897 a 900, color 896, caras convertidas 895, lector de escudos y caras) con sus shaders, menus y valores
nuevos y, si se le pasa el paquete, la cara y los mapas de Messi 7511.
Uso: python instalar_pelo_20261224.py <repo> <git.exe> <carpeta con d3d11.dll y .map> <carpeta cache de precompilar.py> <carpeta del juego>
                                      [--messi <paquete 20261224_messi_mapas> <carpeta viva de Messi 7511>] [--probar]
Va encima de la DLL A0D45F52 (24/12 12:02 UTC). No sigue si el juego esta abierto o si algo vivo no es lo esperado. Comprueba todo, guarda copia
y recien ahi escribe; si una escritura falla, vuelve todo atras. En los ini solo se SUMAN valores."""
import os
import re
import struct
import subprocess
import sys
import tempfile
import zlib

a = sys.argv[1:]
probar = "--probar" in a
messi = None
if "--messi" in a:
    i = a.index("--messi"); messi = a[i + 1:i + 3]; del a[i:i + 3]
repo, git, build, cache, G = [x for x in a if x != "--probar"]
C, BASE = "dac0e514730f51ffe80634ac2a23fcd8f109fb79", "299c248e"
BK = os.path.join(G, "PES21FX", "backup_20261224_pelo")
VIVA = {"d3d11.dll": "A0D45F52", "d3d11.map": "CD17DC95"}
FINAL = {"d3d11.dll": "2F5FFA98", "d3d11.map": "832D7C8D"}
INIS = ("PES21FX.ini", "PES21FX_menu_en.ini", "PES21FX_menu_pt.ini")
GUIONES = ("menu637.py", "filas895_896.py", "filas897_900.py")
NUEVOS = {"y637", "z637", "x895", "x628"} | {c + "896" for c in "xyzw"} | {"x897", "x898", "y898", "z898", "x900", "y900"} | {c + "899" for c in "xyzw"}
AQUI = os.path.dirname(os.path.abspath(__file__))
# paquete de Messi: ruta en el paquete -> (vivo antes, despues)
MAPAS = {"966b8f46d9e7.dds": ("D223EA48", "A9BEEE95"), "966b8f46d9e7_poros.dds": (None, "431F0CDE"), "966b8f46d9e7_poros2.dds": (None, "B8CE0283"),
         "966b8f46d9e7_sss.dds": (None, "646D06B5"), "966b8f46d9e7_zonas.dds": (None, "A071A1A6")}
TEX = {"face_bsm_alp.ftex": ("580881D1", "C5BD2934"), "face_nrm.ftex": ("232CA757", "E2D90153"), "face_srm.ftex": ("3714FAE1", "E127E1AB")}
CARA = ("8D62ADBA", "8ABECF39")   # el vivo es el del movimiento (22/12); el nuevo salio de ese, no del D7E385CD que dice su crc.txt


def crcb(b):
    return "%08X" % zlib.crc32(b)


def leer(p):
    with open(p, "rb") as f:
        return f.read()


def show(ruta, c=C):   # bytes tal cual estan en el commit
    return subprocess.run([git, "-C", repo, "show", c + ":" + ruta], check=True, capture_output=True).stdout


def valores(b):
    d = {}
    for l in b.decode("latin1").splitlines():
        m = re.match(r"([xyzw]\d+)\s*=\s*(.*)", l)
        if m:
            d.setdefault(m.group(1), []).append(m.group(2).strip())
    return d


def piezas(b):   # archivos de adentro de un fpk
    r = {}
    for i in range(struct.unpack_from("<I", b, 0x24)[0]):
        off, _, n, _, so, _, sl, _ = struct.unpack_from("<8I", b, 0x30 + i * 0x30)
        r[b[so:so + sl].decode("latin1")] = zlib.crc32(b[off:off + n])
    return r


if "PES2021.exe" in subprocess.run(["tasklist"], capture_output=True, text=True, errors="replace").stdout:
    sys.exit("ALTO: el juego esta abierto")
viejo, nuevo, mal = {}, {}, []   # ruta completa -> bytes (viejo None = no existia)


def sumar(ruta, b, antes, que):   # antes = CRC aceptados de lo vivo (None = no existia)
    v = leer(ruta) if os.path.exists(ruta) else None
    viejo[ruta], nuevo[ruta] = v, b
    c = crcb(v) if v is not None else None
    if c not in antes and c != crcb(b):
        mal.append("%s vivo %s, se esperaba %s" % (que, c, antes))


for f in FINAL:
    b = leer(os.path.join(build, f))
    if crcb(b) != FINAL[f]:
        mal.append("%s compilado no es %s" % (f, FINAL[f]))
    sumar(os.path.join(G, f), b, (VIVA[f],), f)
cambian = subprocess.run([git, "-C", repo, "diff", "--name-only", BASE, C, "--", "package"], check=True, capture_output=True, text=True).stdout.split()
SH = [os.path.basename(f) for f in cambian if "/shaders/" in f]
faltan = {f for f in cambian if "/shaders/" not in f} - {"package/PES21FX/" + n for n in INIS}
if faltan:
    mal.append("el commit cambia archivos que este instalador no lleva: %s" % sorted(faltan))
for n in SH:
    f = "package/PES21FX/shaders/" + n
    lf = show(f, BASE).replace(b"\r\n", b"\n")
    sumar(os.path.join(G, "PES21FX", "shaders", n), show(f), (crcb(lf), crcb(lf.replace(b"\n", b"\r\n")), crcb(show(f).replace(b"\r\n", b"\n"))), n)
with tempfile.TemporaryDirectory() as t:
    for n in INIS:
        p = os.path.join(G, "PES21FX", n)
        w, r = os.path.join(t, n), os.path.join(t, "repo_" + n)
        viejo[p] = leer(p)
        open(w, "wb").write(viejo[p])
        open(r, "wb").write(show("package/PES21FX/" + n))
        falla = ""
        for g in GUIONES:
            q = subprocess.run([sys.executable, os.path.join(AQUI, g), w, r], capture_output=True, text=True)
            if q.returncode and "ya estaba" not in q.stderr:
                falla = "%s con %s: %s" % (n, g, (q.stderr or q.stdout).strip()[-300:])
                break
        if falla:
            mal.append(falla)
            continue
        nuevo[p] = leer(w)
        va, vb = valores(viejo[p]), valores(nuevo[p])
        dif = {k: (va.get(k), vb.get(k)) for k in set(va) | set(vb) if va.get(k) != vb.get(k)}
        lv, ln = viejo[p].splitlines(), nuevo[p].splitlines()
        fuera = [l for l in lv if l not in set(ln)]
        print(n, "lineas %d -> %d," % (len(lv), len(ln)), "valores nuevos:", {k: v[1] for k, v in sorted(dif.items())})
        if any(v[0] is not None for v in dif.values()) or not set(dif) <= NUEVOS or (n == "PES21FX.ini" and not NUEVOS <= set(vb)):
            mal.append(n + ": cambian valores de mas o faltan nuevos")
        if [l for l in fuera if not l.startswith(b"choice = x802 |")]:
            mal.append(n + ": se perderian lineas suyas: %r" % fuera[:3])
if messi:
    paq, viva = messi
    for n, (x, y) in MAPAS.items():
        b = leer(os.path.join(paq, "PES21FX", "mapas_piel", n))
        if crcb(b) != y:
            mal.append("paquete: %s llego mal" % n)
        sumar(os.path.join(G, "PES21FX", "mapas_piel", n), b, (x,), n)
    for n, (x, y) in TEX.items():
        b = leer(os.path.join(paq, "sourceimages", n))
        if crcb(b) != y:
            mal.append("paquete: %s llego mal" % n)
        sumar(os.path.join(viva, "sourceimages", "#windx11", n), b, (x,), n)
    b = b"".join(leer(os.path.join(paq, "face.fpk.part%d" % i)) for i in range(5))
    p = os.path.join(viva, "#Win", "face.fpk")
    if crcb(b) != CARA[1]:
        mal.append("paquete: face.fpk llego mal")
    sumar(p, b, (CARA[0],), "face.fpk")
    if not mal:   # regla fija: la boca no se toca. Adentro solo puede cambiar el pelo
        pv, pn = piezas(viejo[p]), piezas(b)
        dist = {k for k in set(pv) | set(pn) if pv.get(k) != pn.get(k)}
        print("face.fpk, cambia adentro:", sorted(dist))
        if dist - {"hair_high.fmdl"}:
            mal.append("face.fpk cambia mas que el pelo: %s" % sorted(dist))
csos = [n for n in os.listdir(cache) if n.endswith(".cso")]
sys.path.insert(0, AQUI)
import precompilar  # noqa: E402
with tempfile.TemporaryDirectory() as t:   # como va a quedar la carpeta de shaders: todo lo que cambia tiene que estar ya compilado
    V = os.path.join(G, "PES21FX", "shaders")
    for n in os.listdir(V):
        if n.endswith((".txt", ".hlsl", ".hlsli")):
            open(os.path.join(t, n), "wb").write(leer(os.path.join(V, n)))
    for n in SH:
        open(os.path.join(t, n), "wb").write(nuevo[os.path.join(V, n)])
    for n in SH:
        if n.endswith("_replace.txt") and precompilar.nombre(t, n) not in csos:
            mal.append("falta precompilar " + n)
if mal:
    sys.exit("ALTO, no se toco nada:\n  " + "\n  ".join(mal))
if probar:
    sys.exit("PRUEBA BIEN: se escribirian %d archivos y se suman %d shaders ya compilados a la cache" % (len(nuevo), len(csos)))
if os.path.exists(BK):
    sys.exit("ALTO: ya existe " + BK)


def en_copia(p):   # la carpeta de Messi puede estar fuera de la del juego
    for raiz, n in ((G, "juego"), (messi[1] if messi else G, "messi_7511")):
        if os.path.normcase(os.path.abspath(p)).startswith(os.path.normcase(os.path.abspath(raiz)) + os.sep) and not (messi and n == "juego" and p.startswith(messi[1])):
            return os.path.join(BK, n, os.path.relpath(p, raiz))
    raise SystemExit("ALTO: ruta rara " + p)


lista = []
for p, b in viejo.items():
    if b is None:
        lista.append("NUEVO (borrar para volver atras)\t" + p)
        continue
    d = en_copia(p)
    os.makedirs(os.path.dirname(d), exist_ok=True)
    open(d, "wb").write(b)
    if leer(d) != b:
        sys.exit("ALTO: la copia de seguridad de %s no quedo igual; no se toco el juego" % p)
    lista.append("%s\t%s\t%s" % (crcb(b), d, p))
open(os.path.join(BK, "lista.txt"), "w", encoding="utf-8").write("\n".join(lista) + "\n")
try:
    for n in csos:
        d = os.path.join(G, "PES21FX", "shaders", "cache", n)
        if not os.path.exists(d):
            open(d, "wb").write(leer(os.path.join(cache, n)))
    for p, b in nuevo.items():
        open(p, "wb").write(b)
        if leer(p) != b:
            raise OSError("no quedo igual: " + p)
except OSError as e:
    for p, b in viejo.items():
        if b is None:
            if os.path.exists(p):
                os.remove(p)
        else:
            open(p, "wb").write(b)
    sys.exit("ALTO: %s. Se volvio todo atras" % e)
for p, b in nuevo.items():
    print("%-50s %s -> %s bien" % (os.path.basename(p), crcb(viejo[p]) if viejo[p] is not None else "(nuevo)", crcb(leer(p))))
print("respaldo:", BK)
