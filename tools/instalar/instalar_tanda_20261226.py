r"""(26/12 tc7k1c) Guarda lo que Agustin tenia en pantalla y NO habia guardado, deja su pasto de antes en un ini de respaldo, e instala la tanda
(DLL + shaders + renglones del menu). SIEMPRE con el juego cerrado: si PES2021.exe esta abierto no hace nada.

  python instalar_tanda_20261226.py --valores <repo> <git.exe> <commit> <carpeta del juego> [--probar]
        1) respaldo del ini tal cual (PES21FX\respaldo_ini) + preset "Pasto anterior" (menu Insert, Presets)  2) valores de pantalla
        3) devuelve el atajo Ctrl+Shift+F4 (w52 = 0 de [KeyPESContactToggle]) si falta. No toca DLL ni shaders.
  python instalar_tanda_20261226.py --todo <repo> <git.exe> <commit> <carpeta del juego> <carpeta con d3d11.dll y .map> <carpeta de precompilar.py> [--probar]
        lo anterior si no se hizo, mas DLL, mapa, shaders, cache y renglones nuevos del menu. Si algo vivo no es lo esperado, no toca nada.
  python instalar_tanda_20261226.py --volver <carpeta del juego>        deja todo como estaba antes de --todo
"""
import difflib
import os
import re
import subprocess
import sys
import zlib

BASE = "dac0e514"
VIVA = {"d3d11.dll": "2F5FFA98", "d3d11.map": "832D7C8D"}
# CRC que puede tener hoy cada shader vivo: lo instalado el 24/12 y todas las versiones de esta rama desde entonces (LF o CRLF)
CONOCIDOS = {
"498b30bad256e8ed-vs_replace.txt": [ "07FBCC62", "5307E5CA", "822886A5", "C6F420A4"],
"55297925e0c66085-ps_replace.txt": [ "2CDD0C9A", "2F4746CB", "67A06B8A", "69220242", "6F9B7B20", "8D0470D7", "ADED2A9D", "B5343232"],
"5e92f2343848915a-ps_replace.txt": [ "3C05C9EB", "A406984D", "C88025CD", "F1CB9D0F"],
"5f32caac5c76ab76-ps_replace.txt": [ "1309F21F", "54811A38", "73FDC734", "97B2FD69", "D7E47D5A", "EF06EE81"],
"619b86cb5691cdce-ps_replace.txt": [ "00BD859B", "03E22E1F", "113ECD4A", "28A69EA6", "4C320C95", "51FAC5D3", "5D826B25", "6DCCD797", "78C0EDD3", "8AD4B1CC", "952F6E26", "B2CB1E82", "D2F3CA03", "E5323A84", "E9ADB375", "EB900D6B", "F7306005", "FA78D3F0"],
"7e647d9c43b453f9-ps_replace.txt": [ "15340909", "28CB1433", "2E701921", "7E59C196", "8B3AA73F", "A6C2DA89"],
"993cea4b52808534-ps_replace.txt": [ "150A18C1", "93CF124F", "E7CD1781", "EAF89989"],
"a41e7343f874154f-ps_replace.txt": [ "3BC77EFD", "4D389B14", "8BDDC5EA", "93D3B493", "99982BCA", "AAC9C3E8"],
"aadffecf2090e4f1-ps_replace.txt": [ "20229274", "94EB4222", "96A4F902", "98754DC0", "D1026FB0", "F2B053FD"],
"b9d609bc416e6858-ps_replace.txt": [ "111C76C6", "4AD2FEED", "A188E817", "C0B1BF19"],
"c7ae89b63e889007-ps_replace.txt": [ "25F5D6B0", "39B61725", "54E2DFD4", "AB6D462C", "C19C07C9", "D1C32F27"],
"pes_contact3.hlsli": [ "00BB2A20", "1ADD1D6C", "30FC4F25", "43E7FD30", "563085FB", "BCAB088D", "CBA03C12", "E56721A9"],
"pes_contacto_amb.hlsli": [ "18CE8278", "B47D07D4"],
"pes_ssgi_ps.hlsl": [ "5C7D9670", "64291F5F", "669057E1", "AC6BEF25"],
"pes_sss_real.hlsli": [ "40F304DF", "9330D31D", "A05FBB28", "FE610849"]
}
# lo que estaba en pantalla el 26/12 a las 08:09 (el panel del mod lo mostro; no estaba guardado)
PANTALLA = """w800 300|x857 0|y857 0|x161 1|y4 0|w132 0.6|w891 0|z620 0.35|w2 0|z29 0.7|x433 0.65|z633 1|y633 0.35|y620 6700|x133 0|z45 0
x81 0|y81 0|z81 2|w81 1|w52 0|z810 -1|w22 1|z22 1|w633 1|x39 0.75|y39 0.08|x69 0.5|w41 1|x41 0.5|w626 0|x626 1|x722 1|x614 0|x808 1|y808 1.5|z808 2|w808 8|y800 1
z434 1|w434 1|z444 0|w444 0|x444 1|w413 1|z414 1|w414 0.72|x412 0.25|y412 1.11|z412 0|x410 54|z315 1|w315 1|x47 0.23|x11 0.28
x131 1|y131 0.3|z131 600|w131 0.7|x335 0.19|y335 210|z335 0.43|w335 57"""
PANTALLA = dict(p.split() for p in PANTALLA.replace("\n", "|").split("|"))
# los valores de pasto para probar mas realismo van en un preset aparte: no cambian nada hasta que se aplican desde el menu
PRUEBA = """; PRUEBA, sin ver en el juego: una sola cuenta de luz para todo el pasto y sin el ruido por celda (posible causa de las rayitas).
[Preset]
name = Pasto: luz unica (prueba 26/12)
author = PES21 FX
stadium = -1

[Constants]
w444 = 1
w81 = 0
w413 = 0
y10 = 0
z444 = 0
"""
NUM = re.compile(r"([xyzw]\d*)\s*=\s*(.*)$")


def crc(b):
    return "%08X" % zlib.crc32(b)


def leer(p):
    with open(p, "rb") as f:
        return f.read()


def abierto():
    return "PES2021.exe" in subprocess.run(["tasklist"], capture_output=True, text=True, errors="replace").stdout


class Ini:
    """Edita por lineas: latin-1, conserva los fines de linea y todo lo que no se pide cambiar."""
    def __init__(s, b):
        s.nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"
        s.L = [l.rstrip(b"\r").decode("latin1") for l in b.split(b"\n")]

    def bytes(s):
        return s.nl.join(l.encode("latin1") for l in s.L)

    def sec(s, n):   # (primera linea despues del titulo, fin) o None
        a = [i for i, l in enumerate(s.L) if l.strip().lower() == "[" + n.lower() + "]"]
        if not a:
            return None
        e = next((i for i in range(a[0] + 1, len(s.L)) if s.L[i].startswith("[")), len(s.L))
        return a[0] + 1, e

    def donde(s, k, n="Constants"):
        a, e = s.sec(n)
        return [i for i in range(a, e) if (m := NUM.match(s.L[i].strip())) and m.group(1).lower() == k]

    def valor(s, k):
        i = s.donde(k)
        return NUM.match(s.L[i[-1]].strip()).group(2).split(";")[0].strip() if i else None

    def poner(s, k, v):
        i = s.donde(k)
        for j in i:
            s.L[j] = "%s = %s" % (k, v)
        if i:
            return
        a, e = s.sec("Constants")
        fila = [j for j in range(a, e) if (m := NUM.match(s.L[j].strip())) and m.group(1)[1:] == k[1:]]
        while not fila and not s.L[e - 1].strip():
            e -= 1
        s.L.insert((fila[-1] if fila else e - 1) + 1, "%s = %s" % (k, v))


def pasto(ini):   # opciones de las tarjetas "Pasto" del menu, con el valor que tienen en este ini
    ks, sec, es = [], None, False
    for l in ini.L:
        if l.startswith("["):
            es = False
        elif re.match(r"section\s*=\s*Pasto", l):
            es = True
        elif es and (m := re.match(r"(?:toggle|slider|choice)\s*=\s*([xyzw]\d*)\b", l)) and m.group(1) not in ks:
            ks.append(m.group(1))
    return [(k, ini.valor(k)) for k in ks if ini.valor(k) is not None]


def con_valores(b):
    n = Ini(b)
    dif = []
    for k, v in PANTALLA.items():
        a = n.valor(k)
        if a is None or abs(float(a) - float(v)) > 1e-4:
            n.poner(k, v)
            dif.append("%s: %s -> %s" % (k, a, v))
    t = n.sec("KeyPESContactToggle")
    if t and not n.donde("w52", "KeyPESContactToggle"):
        a, e = t
        while e > a and not n.L[e - 1].strip():
            e -= 1
        n.L.insert(e, "w52 = 0")
        dif.append("atajo Ctrl+Shift+F4 repuesto")
    return n.bytes(), dif


def clave(l):   # "slider = x22 | ..." -> "slider = x22"
    return l.split("|")[0].strip() if re.match(r"(slider|choice|toggle|desc|title|section)\s*=", l) else None


def con_menu(b, vieja, nueva):   # suma al ini vivo los renglones y las filas nuevas del paquete; nunca cambia un valor suyo
    n, V, N, hecho = Ini(b), Ini(vieja), Ini(nueva), []
    sec = None
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, V.L, N.L, autojunk=False).get_opcodes():
        for j in range(j1, j2) if tag != "equal" else ():
            l = N.L[j]
            sec = next(N.L[x].strip()[1:-1] for x in range(j, -1, -1) if N.L[x].startswith("["))
            m = NUM.match(l.strip())
            if sec.lower() == "constants":
                if m and n.valor(m.group(1).lower()) is None:
                    n.poner(m.group(1).lower(), m.group(2)); hecho.append(l.strip())
                continue
            if sec == "PES21FX":
                if l.startswith("tecla_original") and not any(x.startswith("tecla_original") for x in n.L):
                    n.L.insert(next(i for i, x in enumerate(n.L) if x.startswith("menu_key")) + 1, l); hecho.append(l)
                continue
            if not sec.lower().startswith("menu"):
                continue
            if n.sec(sec) is None:   # tarjeta nueva entera
                a, e = N.sec(sec)
                sig = n.sec(N.L[e].strip()[1:-1]) if e < len(N.L) else None
                p = sig[0] - 1 if sig else n.sec("MenuAmbJugador")[0] - 1
                n.L[p:p] = N.L[a - 1:e]; hecho.append("[" + sec + "]")
                continue
            c = clave(l)
            if not c:
                continue
            a, e = n.sec(sec)
            ya = [x for x in range(a, e) if clave(n.L[x]) == c]
            if ya:
                if n.L[ya[0]] != l and c.startswith(("slider", "choice")):
                    n.L[ya[0]] = l; hecho.append("cambia " + c)
                continue
            q = j - 1
            while clave(N.L[q]) is None:
                q -= 1
            an = [x for x in range(a, e) if clave(n.L[x]) == clave(N.L[q])]
            while not an and e > a and not n.L[e - 1].strip():
                e -= 1
            n.L.insert((an[0] if an else e - 1) + 1, l); hecho.append(c)
    return n.bytes(), hecho


def escribir(cambios, G, bk):   # cambios: ruta -> bytes. Copia primero, verifica, y si algo falla vuelve todo atras
    os.makedirs(bk, exist_ok=True)
    antes = {p: leer(p) if os.path.exists(p) else None for p in cambios}
    lis = os.path.join(bk, "lista.txt")
    ya = {l.split("\t")[1] for l in open(lis, encoding="utf-8").read().splitlines()} if os.path.exists(lis) else set()
    with open(lis, "a", encoding="utf-8") as f:
        for p, b in antes.items():
            r = os.path.relpath(p, G)
            if r in ya:   # corrido dos veces: vale la primera copia
                continue
            d = os.path.join(bk, r)
            if b is not None and not os.path.exists(d):
                os.makedirs(os.path.dirname(d), exist_ok=True)
                open(d, "wb").write(b)
                if leer(d) != b:
                    sys.exit("ALTO: la copia de %s no quedo igual; no se toco el juego" % r)
            f.write("%s\t%s\n" % ("NUEVO" if b is None else crc(b), r))
    try:
        for p, b in cambios.items():
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").write(b)
            if leer(p) != b:
                raise OSError("no quedo igual: " + p)
    except OSError as e:
        for p, b in antes.items():
            if b is None:
                if os.path.exists(p):
                    os.remove(p)
            else:
                open(p, "wb").write(b)
        sys.exit("ALTO: %s. Se volvio todo atras" % e)
    for p, b in cambios.items():
        print("  %-60s %s -> %s" % (os.path.relpath(p, G), "nuevo" if antes[p] is None else crc(antes[p]), crc(b)))


def main():
    a = [x for x in sys.argv[1:] if x != "--probar"]
    probar = "--probar" in sys.argv
    if not a or a[0] not in ("--valores", "--todo", "--volver"):
        sys.exit(__doc__)
    if abierto():
        sys.exit("ALTO: el juego esta abierto")
    if a[0] == "--volver":
        G = a[1]; bk = os.path.join(G, "PES21FX", "backup_20261226_tanda")
        for l in open(os.path.join(bk, "lista.txt"), encoding="utf-8").read().splitlines():
            c, r = l.split("\t")
            p = os.path.join(G, r)
            if c == "NUEVO":
                if os.path.exists(p):
                    os.remove(p)
            else:
                open(p, "wb").write(leer(os.path.join(bk, r)))
            print("vuelto:", r)
        return
    repo, git, C, G = a[1:5]
    P = os.path.join(G, "PES21FX")
    ini = os.path.join(P, "PES21FX.ini")

    def show(ruta, c=C):
        return subprocess.run([git, "-C", repo, "show", c + ":" + ruta], check=True, capture_output=True).stdout
    vivo = leer(ini)
    marca = os.path.join(P, "respaldo_ini", "PES21FX_pasto_anterior_20261226.ini")
    cambios, nuevo = {}, vivo
    if not os.path.exists(marca):   # una sola vez: despues el ini puede traer cosas que el haya tocado
        g = pasto(Ini(vivo))
        if len(g) < 40:
            sys.exit("ALTO: solo %d opciones de pasto encontradas en su ini" % len(g))
        pre = ["; Pasto como estaba guardado el 26/12 antes de los retoques. Menu Insert, Presets, Aplicar. \"Quitar\" vuelve a tus valores.", "[Preset]",
               "name = Pasto anterior (26/12)", "author = Agustin", "stadium = -1", "", "[Constants]"] + ["%s = %s" % x for x in g]
        cambios[marca] = vivo
        cambios[os.path.join(P, "presets", "pasto_anterior.ini")] = "\r\n".join(pre + [""]).encode("latin1")
        cambios[os.path.join(P, "presets", "pasto_luz_unica_prueba.ini")] = PRUEBA.replace("\n", "\r\n").encode("latin1")
        nuevo, dif = con_valores(vivo)
        print("respaldo del pasto: %d opciones. Valores de pantalla que no estaban guardados: %d" % (len(g), len(dif)))
        for d in dif:
            print("  ", d)
    else:
        print("los valores de pantalla ya estaban puestos: no se repiten")
    mal = []
    if a[0] == "--todo":
        build, cache = a[5:7]
        for f, v in VIVA.items():
            b, p = leer(os.path.join(build, f)), os.path.join(G, f)
            if crc(leer(p)) not in (v, crc(b)):
                mal.append("%s vivo es %s y se esperaba %s" % (f, crc(leer(p)), v))
            cambios[p] = b
        dif = subprocess.run([git, "-C", repo, "diff", "--name-only", BASE, C, "--", "package"], check=True, capture_output=True, text=True).stdout.split()
        SH = [os.path.basename(f) for f in dif if "/shaders/" in f]
        otros = [f for f in dif if "/shaders/" not in f and f != "package/PES21FX/PES21FX.ini"]
        if otros:
            mal.append("el commit cambia archivos que este instalador no lleva: %s" % otros)
        for n in SH:
            p, b = os.path.join(P, "shaders", n), show("package/PES21FX/shaders/" + n)
            v = crc(leer(p)) if os.path.exists(p) else None
            if v is not None and v != crc(b) and v not in CONOCIDOS.get(n, []):
                mal.append("%s vivo es %s: no es ninguna version conocida" % (n, v))
            cambios[p] = b
        for n in sorted(f for f in os.listdir(cache) if f.endswith(".cso")):
            p = os.path.join(P, "shaders", "cache", n)
            if not os.path.exists(p):
                cambios[p] = leer(os.path.join(cache, n))
        nuevo, hecho = con_menu(nuevo, show("package/PES21FX/PES21FX.ini", BASE), show("package/PES21FX/PES21FX.ini"))
        print("renglones del menu y filas nuevas:", len(hecho))
        for h in hecho:
            print("  ", h.encode("ascii", "replace").decode()[:110])
    cambios[ini] = nuevo
    boca = [os.path.relpath(p, G) for p in cambios if re.search(r"mouth|oral|boca|63fab", p, re.I)]
    if boca:
        mal.append("toca archivos de la boca: %s" % boca)
    if mal:
        sys.exit("ALTO, no se toco nada:\n  " + "\n  ".join(mal))
    if probar:
        print("PRUEBA BIEN: se escribirian %d archivos" % len(cambios))
        return
    escribir(cambios, G, os.path.join(P, "backup_20261226_tanda" if a[0] == "--todo" else "backup_20261226_valores"))
    print("listo. ini:", crc(leer(ini)))


if __name__ == "__main__":
    main()
