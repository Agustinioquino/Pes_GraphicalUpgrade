"""Opciones del menu sin lector (25/12/2026, hilo tc7k1c).

El 22/12 solo 12 de 103 tarjetas del menu cambiaban la imagen en la prueba dentro del juego. Esa prueba no dice POR QUE: una opcion puede no verse porque nadie la lee, porque
otra la apaga, o porque en esa escena no habia nada que cambiara. Este programa contesta la primera pregunta sin abrir el juego: por cada control del menu (slider / choice /
toggle de PES21FX.ini) busca quien lee esa fila y esa componente

  - en los shaders:  IniParams.Load(int2(N, 0))  y despues  .x .y .z .w  sobre la variable (o directo)
  - en la DLL:       p[N][k], live[N][k], y las filas que se leen enteras (p[N] sin componente)

y separa:
  SIN LECTOR      nadie lee la fila: la opcion no puede hacer nada
  OTRA COMPONENTE la fila se lee, pero no esa componente (x / y / z / w)
  CON LECTOR      alguien la lee (puede seguir sin verse por otra causa: eso ya es prueba en el juego)

Uso:  python tools/menu_opciones_sin_lector.py [raiz del repo] [salida.md]
"""
import os
import re
import sys
from collections import defaultdict

RAIZ = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SAL = sys.argv[2] if len(sys.argv) > 2 else None
INI = os.path.join(RAIZ, "package", "PES21FX", "PES21FX.ini")
SH = (os.path.join(RAIZ, "package"), os.path.join(RAIZ, "src", "rt"))          # todos los shaders del paquete (PES21FX\\shaders, cloth-mod ...) y los de rayos
SRC = os.path.join(RAIZ, "src")
COMP = "xyzw"


def leer(p):
    with open(p, encoding="latin-1") as f:
        return f.read()


def sin_comentarios(t):
    t = re.sub(r"/\*.*?\*/", " ", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


# ---------------------------------------------------------------- controles del menu
controles = []          # (linea, tipo, componente, fila, nombre, seccion)
seccion = ""
for n, l in enumerate(leer(INI).split("\n"), 1):
    m = re.match(r"\s*(?:section|card|group|page|tab|header|titulo|title)\s*=\s*(.+)", l)
    if m:
        seccion = m.group(1).split("|")[0].strip()
    m = re.match(r"\s*(slider|choice|toggle)\s*=\s*([xyzw])(\d+)\s*(?:\|\s*([^|]*))?", l)
    if m:
        controles.append((n, m.group(1), m.group(2), int(m.group(3)), (m.group(4) or "").strip(), seccion))

# ---------------------------------------------------------------- lectores en los shaders
DINAMICOS = set()
lee = defaultdict(lambda: defaultdict(set))          # fila -> componente ("x".."w" o "*" = entera / no se sabe) -> archivos
for d, f in ((d_, f_) for r_ in SH for d_, _, fs_ in os.walk(r_) for f_ in fs_):
    if True:
        if not f.endswith((".hlsl", ".hlsli", ".txt", ".fx")):
            continue
        t = sin_comentarios(leer(os.path.join(d, f)))
        # nombre = IniParams.Load(int2(N,0))   (uno o varios por renglon, separados por coma)
        for m in re.finditer(r"(\w+)\s*=\s*IniParams\.Load\(\s*int2\(\s*(\d+)\s*,\s*0\s*\)\s*\)\s*(\.[xyzw]+)?", t):
            var, fila, sw = m.group(1), int(m.group(2)), m.group(3)
            if sw:                                   # float a = IniParams.Load(...).x;
                for c in sw[1:]:
                    lee[fila][c].add(f)
                continue
            usos = set()
            entera = False
            for u in re.finditer(r"\b%s\b(\.[xyzwrgba]+)?" % re.escape(var), t):
                if u.group(1):
                    for c in u.group(1)[1:]:
                        usos.add("xyzw"["rgba".index(c)] if c in "rgba" else c)
                else:
                    entera = True                    # se pasa entera a una funcion o se reasigna: no se sabe que componente
            # la propia asignacion cuenta como un uso "entero": se descuenta si hay algun uso con componente
            cuenta_entera = len(re.findall(r"\b%s\b(?!\s*\.[xyzwrgba])" % re.escape(var), t))
            for c in usos:
                lee[fila][c].add(f)
            if cuenta_entera > len(re.findall(r"\b%s\s*=\s*IniParams" % re.escape(var), t)) or not usos:
                lee[fila]["*"].add(f)
        # fila elegida con una cuenta:  IniParams.Load(int2(part == 1 ? 417 : (part == 2 ? 419 : 420), 0))  -> las tres filas, enteras
        for m in re.finditer(r"IniParams\.Load\(\s*int2\(([^;]*?),\s*0\s*\)\s*\)", t):
            e = m.group(1)
            if re.fullmatch(r"\s*\d+\s*", e):
                continue
            nums = [int(q) for q in re.findall(r"(?<![\w.])(\d{2,4})(?![\w.])", e)]
            for q in nums:
                lee[q]["*"].add(f)
            if not nums or re.search(r"[A-Za-z_]\w*\s*[+\-]", e):
                DINAMICOS.add(f)                     # la fila sale de una variable: no se puede saber cual sin correrlo
        # directo, sin variable:  IniParams.Load(int2(N,0)).x
        for m in re.finditer(r"IniParams\.Load\(\s*int2\(\s*(\d+)\s*,\s*0\s*\)\s*\)\s*(\.[xyzw]+)?", t):
            fila, sw = int(m.group(1)), m.group(2)
            if sw:
                for c in sw[1:]:
                    lee[fila][c].add(f)
            elif not re.search(r"=\s*$", t[max(0, m.start() - 4):m.start()]):
                lee[fila]["*"].add(f)                  # se pasa entera a una funcion: no se sabe que componente

# ---------------------------------------------------------------- lectores en la DLL
FUENTES = {}
for d, _, fs in os.walk(SRC):
    for f in fs:
        if not f.endswith((".cpp", ".h", ".inc")):
            continue
        FUENTES[f] = sin_comentarios(leer(os.path.join(d, f)))
for f, t in FUENTES.items():
    NOMBRES = {}                                     # por archivo (kRow vale 516 en banca.cpp y 890 en rtestadio.cpp): const int kRow = 516, kRowInfo = 801;  /  #define FILA 421
    for m in re.finditer(r"(?:constexpr|const|static)\s+(?:const\s+)?(?:int|unsigned|size_t)\s+([^;(){}]*);", t):
        for q in re.finditer(r"(\w+)\s*=\s*(\d{1,4})\s*(?=,|$)", m.group(1)):
            if q.group(1) != "kParamCount":
                NOMBRES[q.group(1)] = int(q.group(2))
    for m in re.finditer(r"#define\s+(\w+)\s+(\d{1,4})\s*$", t, flags=re.M):
        NOMBRES[m.group(1)] = int(m.group(2))

    def fila_de(a, NOMBRES=NOMBRES):                 # 421, kRowZonas o kRowZonas + 1
        m_ = re.fullmatch(r"\s*(\w+)\s*(?:\+\s*(\d+))?\s*", a)
        if not m_:
            return None
        b_ = int(m_.group(1)) if m_.group(1).isdigit() else NOMBRES.get(m_.group(1))
        return None if b_ is None else b_ + int(m_.group(2) or 0)

    # 1) tabla con dos indices [fila][0..3] (g_cfg.live, p, L, c.live ...) o [fila] sola sobre los nombres conocidos de la tabla de parametros
    for m in re.finditer(r"(\b[\w.>-]*\w)\s*\[\s*(\w+(?:\s*\+\s*\d+)?)\s*\]\s*(?:\[\s*(\w+)\s*\])?", t):
        tabla, a, b = m.group(1), m.group(2), m.group(3)
        fila = fila_de(a)
        if fila is None or fila < 1 or fila > 2000:
            continue
        de_params = bool(re.search(r"(?:^|[.>])(?:live|base|p|P|L|l|o)$", tabla)) or (not a.strip().isdigit())
        if b is not None and b.isdigit() and int(b) < 4:
            lee[fila][COMP[int(b)]].add(f)
        elif de_params:
            lee[fila]["*"].add(f)
    # 2) funciones que leen una fila y una componente: GrassLive(432, 0), Live(kRow, 2) ... (LS y parecidas son del menu: dibujan el control, no leen el valor)
    for m in re.finditer(r"\b(\w*(?:Live|Val|Param|Row|Fila|Cfg)\w*)\s*\(\s*(\w+)\s*,\s*([0-3])\s*[,)]", t):
        fila = fila_de(m.group(2))
        if fila is not None and 1 <= fila <= 2000:
            lee[fila][COMP[int(m.group(3))]].add(f)
    # 3) tablas { fila, componente, ... } que despues se recorren (musculo.cpp: {260, 0}); el menu (fisico.cpp, menuvisual.cpp, overlay.cpp) no cuenta
    if f not in ("fisico.cpp", "menuvisual.cpp", "overlay.cpp", "motorgizmo.cpp"):
        for m in re.finditer(r"\{\s*(\d{2,4})\s*,\s*([0-3])\s*[,}]", t):
            lee[int(m.group(1))][COMP[int(m.group(2))]].add(f)
    # 4) el nombre de la fila usado de otra forma (se pasa a una funcion, se suma a un puntero): fila entera
    for nom, fila in NOMBRES.items():
        if 1 <= fila <= 2000 and re.search(r"(?i)row|fila", nom) and len(re.findall(r"\b%s\b" % re.escape(nom), t)) > 1:
            lee[fila]["*"].add(f)

# ---------------------------------------------------------------- informe
sin, otra, con = [], [], []
for c in controles:
    n, tipo, k, fila, nombre, sec = c
    L = lee.get(fila)
    if not L or all(q == "*?" for q in L):
        (sin if not L else con).append(c)
        continue
    if k in L or "*" in L:
        con.append(c)
    else:
        otra.append(c)

o = []
o.append("# Opciones del menu segun el codigo (%d controles)\n" % len(controles))
o.append("- sin lector (nadie lee la fila): **%d**" % len(sin))
o.append("- la fila se lee pero no esa componente: **%d**" % len(otra))
o.append("- con lector: **%d**\n" % len(con))
for tit, lista in (("Sin lector", sin), ("Se lee la fila, pero no esa componente", otra)):
    o.append("## %s\n" % tit)
    o.append("| renglon del ini | control | nombre en el menu | lo que si se lee de esa fila |")
    o.append("|---|---|---|---|")
    for n, tipo, k, fila, nombre, sec in lista:
        L = lee.get(fila, {})
        det = "; ".join("%s: %s" % (q, ", ".join(sorted(v)[:3])) for q, v in sorted(L.items()) if q != "*?") or "nada"
        o.append("| %d | %s %s%d | %s | %s |" % (n, tipo, k, fila, nombre.encode("latin-1", "replace").decode("latin-1"), det))
    o.append("")
if DINAMICOS:
    o.append("Shaders que eligen la fila con una variable (pueden leer filas que aca figuran sin lector): %s\n" % ", ".join(sorted(DINAMICOS)))
txt = "\n".join(o)
if SAL:
    with open(SAL, "w", encoding="utf-8") as f:
        f.write(txt)
print("\n".join(o[:5]))
print("filas distintas con control: %d; sin lector: %d" % (len({c[3] for c in controles}), len({c[3] for c in sin})))
