r"""(26/12 tc7k1c) Instalador general: pone en el juego lo que cambio en package/ y la DLL entre lo que esta instalado y un commit de la rama.
SIEMPRE con el juego cerrado y con el OK escrito de Agustin. Si algo vivo no es lo esperado, no toca nada.

  python instalar_rama.py <repo> <git.exe> <commit instalado> <commit nuevo> <carpeta del juego> <carpeta con d3d11.dll y .map> <carpeta de precompilar.py> --viva <CRC de la DLL instalada> [--probar]
  python instalar_rama.py --volver <carpeta del juego> <carpeta de la copia>

Shaders y menus en / pt: se reemplazan solo si el archivo vivo es ALGUNA version que estuvo en la rama (los CRC salen de git, LF y CRLF). Si no lo es, se para.
OJO 26/12: al ini de Agustin le faltan los renglones de menu desde dac0e514: usar dac0e514 como commit instalado (los CRC salen de toda la historia, no de ese commit).
Ini: se suman filas y renglones nuevos del menu; ningun valor de Agustin cambia. estadios_sol.txt: solo si no esta (el suyo no se pisa);
con --estadios <archivo> entra esa tabla si la viva es una de la rama. Los modulos de package/sider van a <carpeta>\modules del juego, solo si ya estan ahi.
"""
import glob
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import instalar_tanda_20261226 as T


def main():
    a = sys.argv[1:]
    probar = "--probar" in a
    a = [x for x in a if x != "--probar"]
    sin_ini = "--sin-ini" in a   # no toca PES21FX.ini ni para sumar renglones del menu
    a = [x for x in a if x != "--sin-ini"]
    viva = None
    dejar = set()   # --dejar <ruta desde G>: ese archivo vivo tiene cambios suyos; no se toca ni frena (lo nuevo se pasa a mano, con copia)
    while "--dejar" in a:
        i = a.index("--dejar"); dejar.add(a[i + 1].replace("\\", "/").lower()); del a[i:i + 2]
    tabla = None   # --estadios <archivo>: tabla de estadios armada aparte (no esta en la rama)
    if "--estadios" in a:
        i = a.index("--estadios"); tabla = T.leer(a[i + 1]); del a[i:i + 2]
    if "--viva" in a:
        i = a.index("--viva"); viva = a[i + 1].upper(); del a[i:i + 2]
    if len(a) == 3 and a[0] == "--volver":
        if T.abierto():
            sys.exit("ALTO: el juego esta abierto")
        G, bk = a[1:]
        for l in open(os.path.join(bk, "lista.txt"), encoding="utf-8").read().splitlines():
            c, r = l.split("\t"); p = os.path.join(G, r)
            if c != "NUEVO":
                open(p, "wb").write(T.leer(os.path.join(bk, r)))
            elif os.path.exists(p):
                os.remove(p)
            print("vuelto:", r)
        return
    if len(a) != 7 or not viva:
        sys.exit(__doc__)
    if T.abierto():
        sys.exit("ALTO: el juego esta abierto")
    repo, git, V, C, G, build, cache = a
    P = os.path.join(G, "PES21FX")

    def g(*x):
        return subprocess.run([git, "-C", repo] + list(x), check=True, capture_output=True).stdout

    def versiones(ruta):   # CRC de todas las versiones que tuvo el archivo hasta el commit nuevo, con los dos fines de linea
        r, hs = set(), [V] + g("log", "--format=%H", C, "--", ruta).decode().split()   # V aparte: un clon corto (shallow) no trae la historia y daba todo por desconocido
        q = subprocess.run([git, "-C", repo, "cat-file", "--batch"], input="".join("%s:%s\n" % (h, ruta) for h in hs).encode("utf8"), check=True, capture_output=True).stdout
        i = 0
        while i < len(q):   # "<objeto> blob <largo>\n<datos>\n", o "... missing\n" si ese commit lo borro
            j = q.index(b"\n", i); cab = q[i:j].split()
            i = j + 1
            if cab[-1] == b"missing":
                continue
            n = int(cab[-1]); b = q[i:i + n].replace(b"\r\n", b"\n"); i += n + 1
            r |= {T.crc(b), T.crc(b.replace(b"\n", b"\r\n"))}
        return r
    mal, cambios = [], {}
    for f in ("d3d11.dll", "d3d11.map"):
        b, p = T.leer(os.path.join(build, f)), os.path.join(G, f)
        v = T.crc(T.leer(p)) if os.path.exists(p) else "ninguno"
        if f == "d3d11.dll" and v not in (viva, T.crc(b)):
            mal.append("la DLL viva es %s y se esperaba %s" % (v, viva))
        cambios[p] = b
    ini, sol = os.path.join(P, "PES21FX.ini"), os.path.join(P, "estadios_sol.txt")
    for ruta in g("-c", "core.quotepath=off", "diff", "--name-only", V, C, "--", "package").decode("utf8").splitlines():
        r = os.path.relpath(ruta, "package"); p = os.path.join(G, r)
        if r.replace("\\", "/") == "PES21FX/PES21FX.ini":
            continue
        if r.replace("\\", "/").lower() in dejar:
            print("  queda el suyo, pedido con --dejar:", r)
            continue
        if r.replace("\\", "/").startswith("sider/"):   # los modulos viven en la carpeta de Sider (la que tiene sider.ini), no en G\sider
            d = [x for x in glob.glob(os.path.join(glob.escape(G), "*", "modules", os.path.basename(r))) if r.endswith(".lua")]
            if not d:
                print("  no se toca (ese modulo no esta en su Sider):", r)   # activar uno nuevo pide tocar sider.ini: aparte y con su OK
                continue
            if len(d) > 1:
                mal.append("%s esta en mas de una carpeta: %s" % (r, d))
                continue
            p = d[0]
            r = os.path.relpath(p, G)
        try:
            b = g("show", C + ":" + ruta)
        except subprocess.CalledProcessError:
            mal.append("la rama borra %s: sacarlo a mano y con su OK" % r)
            continue
        if not os.path.exists(p):
            cambios[p] = b
        elif os.path.basename(p) == "estadios_sol.txt":
            print("  queda la tabla nueva:" if tabla else "  queda el suyo:", r)
        elif not re.search(r"\.(txt|hlsl|hlsli|ini|lua)$", p):
            mal.append("%s: tipo de archivo que este instalador no lleva" % r)
        elif re.search(r"_menu_(en|pt)\.ini$", p) and T.crc(T.leer(p)) not in versiones(ruta):
            print("  queda como esta (no es una version de la rama):", r)   # solo textos en otro idioma: no vale frenar por eso
        elif T.crc(T.leer(p)) not in versiones(ruta):
            mal.append("%s vivo es %s: no es ninguna version de la rama" % (r, T.crc(T.leer(p))))
        elif T.leer(p) != b:
            cambios[p] = b
    if tabla:
        buenos = re.findall(rb"(?m)^[^;#\r\n][^\r\n]*?=\s*-?[\d.]+\s*;\s*-?[\d.]+\s*;\s*-?[\d.]+\s*;\s*-?[\d.]+", tabla)
        print("tabla de estadios: %d renglones" % len(buenos))
        if len(buenos) < 1:
            mal.append("la tabla de estadios no tiene ningun renglon valido")
        elif os.path.exists(sol) and T.leer(sol) != tabla and T.crc(T.leer(sol)) not in versiones("package/PES21FX/estadios_sol.txt"):
            mal.append("estadios_sol.txt vivo tiene cambios suyos: no se pisa")
        else:
            cambios[sol] = tabla
    for n in sorted(f for f in os.listdir(cache) if f.endswith(".cso")):
        p = os.path.join(P, "shaders", "cache", n)
        if not os.path.exists(p):
            cambios[p] = T.leer(os.path.join(cache, n))
    vivo = T.leer(ini)
    nuevo, hecho = T.con_menu(vivo, g("show", V + ":package/PES21FX/PES21FX.ini"), g("show", C + ":package/PES21FX/PES21FX.ini"))
    print("ini: %d renglones y filas nuevas" % len(hecho))
    for h in hecho:
        print("  ", h.encode("ascii", "replace").decode()[:110])
    v, n = T.Ini(vivo), T.Ini(nuevo)
    s = v.sec("Constants")
    for i in range(*s):   # ultima mirada: ningun valor suyo cambio
        m = T.NUM.match(v.L[i].strip())
        if m and n.valor(m.group(1).lower()) != v.valor(m.group(1).lower()):
            mal.append("cambiaria %s del ini" % m.group(1))
    if nuevo != vivo and not sin_ini:
        cambios[ini] = nuevo
    boca = [os.path.relpath(p, G) for p in cambios if re.search(r"mouth|oral|boca|63fab", p, re.I)]
    if boca:
        mal.append("toca archivos de la boca: %s" % boca)
    if mal:
        sys.exit("ALTO, no se toco nada:\n  " + "\n  ".join(mal))
    if probar:
        print("PRUEBA BIEN: se escribirian %d archivos" % len(cambios))
        for p in cambios:
            print("  ", os.path.relpath(p, G))
        return
    bk = os.path.join(P, "backup_" + g("rev-parse", "--short=8", C).decode().strip())
    T.escribir(cambios, G, bk)
    print("listo. ini: %s. Copia: %s" % (T.crc(T.leer(ini)), bk))


if __name__ == "__main__":
    main()
