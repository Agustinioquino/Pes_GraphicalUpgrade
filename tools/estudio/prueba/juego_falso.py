"""Juego falso para probar el Estudio sin el PES: contesta como el panel del mod (src/panel.cpp + src/estudio.cpp) y hace de Sider
con Estudio.lua (lee el pedido al cargar el partido). Menus de mentira con las mismas trampas que los de verdad: pantallas que cargan,
botones que hay que apretar dos veces, un cartel que a veces aparece y una pantalla que nadie espera.

    python juego_falso.py PUERTO CARPETA_SIDER
POST /falso?clave=valor cambia el estado (solo para las pruebas); GET /falso lo devuelve."""
import io, json, os, random, sys, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from PIL import Image, ImageDraw

FILAS = 900
BOT = {1: "ARRIBA", 2: "ABAJO", 4: "IZQ", 8: "DER", 16: "START", 32: "BACK", 0x1000: "A", 0x2000: "B", 0x4000: "X", 0x8000: "Y"}
L = threading.RLock()


class J:
    t0 = time.time()
    nodo, paso, seq, t_nodo, t_paso = "Intro/MenuTitle", 6, 1, time.time(), time.time()
    anim = None             # hasta cuando la pantalla esta "animando" (paso 4) sin cambiar de nombre
    campo = 4               # cual de los 5 textos del nodo se da como nombre
    libre_en_fotos = {}     # nombre de cada foto -> como estaba la camara libre (x344) al sacarla
    sigue = None            # (cuando, nodo): pantalla a la que pasa solo
    cuenta = 0              # botones apretados dentro de la pantalla actual
    lado = 0
    modo, lee_mando, adelante, menu, aviso, sorpresa, sin_lua, sin_estudio, deriva, vram = 8, 1, 1, 0, 0, 0, 0, 0, 0, 3000
    ciegas, apretados, guardados, fotos_n, soltados = 0, 0, 0, 0, 0
    live = [[0.0] * 4 for _ in range(FILAS)]
    prueba, viejos, pausa, curva, cara, camara, pegado = False, {}, False, True, None, None, False
    grabando, t_grab, anotado = False, 0.0, []
    fotos = {}
    partido = dict(known=0, stadium=-1, timeofday=-1, weather=-1, season=-1)
    sider = ""


J.live[620][3] = 1.0
J.live[620][2] = -0.56
J.live[100][0] = 0.2
INICIAL = [f[:] for f in J.live]


def ir(nodo, carga=0.0):
    """Cambia de pantalla; con carga, primero un rato sin pantalla quieta."""
    J.seq += 1; J.t_nodo = J.t_paso = time.time(); J.cuenta = 0; J.lado = 0; J.anim = None
    if carga > 0:
        J.nodo, J.paso, J.sigue = nodo + "Load", 2, (time.time() + carga, nodo)
    else:
        J.nodo, J.paso, J.sigue = nodo, 6, None
        if nodo == "Match/MatchSetup":
            cargar_partido(); J.sigue = (time.time() + 1.2, "Match/MatchIdle")


def tic():
    if J.anim and time.time() >= J.anim: J.paso, J.t_paso, J.anim = 6, J.anim, None
    while J.sigue and time.time() >= J.sigue[0]:
        cuando = J.sigue[0]; ir(J.sigue[1]); J.t_nodo = J.t_paso = cuando   # la pantalla cambio a su hora, no cuando alguien pregunto
        if J.sigue: J.sigue = (cuando + 1.2, J.sigue[1])


def cargar_partido():
    """Lo que harian Estudio.lua y PES21FX_match.lua al cargar un partido."""
    J.partido = dict(known=1, stadium=1, timeofday=1, weather=0, season=0)
    ped = os.path.join(J.sider, "estudio", "pedido.txt")
    if J.sin_lua or not os.path.exists(ped):
        return
    d = [l.split("=", 1) for l in open(ped, encoding="utf-8").read().splitlines() if "=" in l]
    d = [(k.strip(), v.strip()) for k, v in d]
    uno = dict(d)
    if int(uno.get("vence", 0)) < time.time():
        return
    log = open(os.path.join(J.sider, "sider.log"), "a", encoding="utf-8")
    log.write("[Estudio.lua] ESTUDIO pedido nuevo, serie %s\n" % uno.get("serie"))
    if "estadio" in uno: J.partido["stadium"] = int(uno["estadio"]); log.write("[Estudio.lua] ESTUDIO estadio %s\n" % uno["estadio"])
    if "hora" in uno: J.partido["timeofday"] = ["dia", "noche"].index(uno["hora"])
    if "clima" in uno: J.partido["weather"] = ["sol", "lluvia", "nieve"].index(uno["clima"])
    if "estacion" in uno: J.partido["season"] = ["verano", "invierno"].index(uno["estacion"])
    for k, v in d:
        if k == "archivo" and "no_se_usa" not in v:
            a, b = [x.strip() for x in v.split(">", 1)]
            log.write("[Estudio.lua] ESTUDIO entrega common\\x\\%s <- %s\n" % (a, b) if "\\" not in a else "[Estudio.lua] ESTUDIO entrega %s <- %s\n" % (a, b))
    log.close()


def apretar(b):
    """Un boton del mando en la pantalla actual."""
    J.apretados += 1
    if J.paso != 6 or time.time() - J.t_nodo < 0.3:
        J.ciegas += 1; return   # la pantalla esta cambiando o animando: un boton aca es "a ciegas" (y el juego no lo toma)
    n, bt = J.nodo, BOT.get(b, "?")
    J.cuenta += 1
    if n == "Intro/MenuTitle" and bt == "A": ir("TopMenu/TopMenuNew", 0.6)
    elif n == "TopMenu/TopMenuNew" and bt == "A": ir("Common/Aviso" if J.aviso else "Exhibition/ExhibiSideSetting")
    elif n == "Common/Aviso" and bt == "A": ir("Exhibition/ExhibiSideSetting")
    elif n == "Exhibition/ExhibiSideSetting":
        if bt == "DER": J.lado = 1; J.paso, J.t_paso, J.anim = 4, time.time(), time.time() + 0.5   # el cursor se mueve: medio segundo sin pantalla quieta, mismo nombre
        elif bt == "A" and J.lado: ir("Common/Raro" if J.sorpresa else "Exhibition/ExhibiTeamSel")
    elif n == "Exhibition/ExhibiTeamSel" and bt == "A":
        if sum(1 for x in J.botones_nodo if x == "A") >= 2: ir("Exhibition/ExhibiMatchMenu")
    elif n == "Exhibition/ExhibiMatchMenu" and bt == "A": ir("Match/MatchSetup")
    elif n == "Match/MatchIdle" and bt == "START":
        if time.time() - J.t_nodo > 1.5: ir("Match/MatchPause")      # antes de eso "salta la cinematica": no pausa
    elif n == "Match/MatchPause":
        if bt == "B": ir("Match/MatchIdle")
        elif bt == "A" and J.botones_nodo[-3:] == ["ABAJO", "ABAJO", "A"]: ir("Match/MatchReplay")
    elif n == "Common/Raro": J.ciegas += 1
    elif n == "Menu/Inicio" and bt == "A": ir("Menu/Lista")
    elif n == "Menu/Lista":       # una pantalla por la que se pasa dos veces
        if bt == "A": ir("Menu/Sub")
        elif bt == "X": ir("Match/MatchReplay")
    elif n == "Menu/Sub" and bt == "B": ir("Menu/Lista")


J.botones_nodo = []


def foto():
    """La 'imagen del juego': depende de los valores puestos, con un poco de ruido."""
    J.fotos_n += 1
    r = random.Random(J.fotos_n)
    cara = 90 + 70 * J.live[100][0] + (25 if J.cara and abs(J.cara.get("yaw", 0)) > 30 else 0) + (40 if J.pegado else 0)
    fondo = 60 + (0 if J.curva else 50) + (30 * abs((time.time() * 0.2) % 2 - 1) if J.deriva and not J.pausa else 0)   # con "deriva" la escena cambia sola (nubes, reloj)
    im = Image.new("RGB", (640, 360))
    d = ImageDraw.Draw(im)
    for x in range(0, 640, 8): k = fondo * (0.6 + 0.8 * x / 640); d.rectangle([x, 0, x + 8, 360], fill=(int(k * 0.6), int(k), int(k * 0.5)))
    if J.cara is not None:
        c = int(max(0, min(255, cara)))
        d.ellipse([270, 110, 370, 250], fill=(c, int(c * 0.8), int(c * 0.7)))
        d.ellipse([295, 160, 310, 172], fill=(20, 20, 20)); d.ellipse([330, 160, 345, 172], fill=(20, 20, 20))
    for _ in range(300):
        x, y = r.randrange(640), r.randrange(360); p = im.getpixel((x, y)); im.putpixel((x, y), tuple(max(0, min(255, v + r.choice((-3, 3)))) for v in p))
    b = io.BytesIO(); im.save(b, "JPEG", quality=92); return b.getvalue()


def poner(i, c, v):
    if J.prueba: J.viejos.setdefault((i, c), J.live[i][c])
    antes = J.live[i][c]; J.live[i][c] = v
    if i == 621 and v: J.pegado = True   # un efecto que NO se va al devolver el valor (para probar que el Estudio lo nota)
    if i == 620:   # la curva de color: apagarla es inmediato; para volver a prenderla hay que mover OTRO valor de la fila (igual que la DLL del 24/12)
        if c == 3 and v < 0.5: J.curva = False
        elif c != 3 and v != antes and J.live[620][3] > 0.5: J.curva = True


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def dar(self, cuerpo, tipo="application/json", code=200):
        if isinstance(cuerpo, (dict, list)): cuerpo = json.dumps(cuerpo)
        if isinstance(cuerpo, str): cuerpo = cuerpo.encode("utf-8")
        self.send_response(code); self.send_header("Content-Type", tipo); self.send_header("Content-Length", str(len(cuerpo))); self.send_header("Connection", "close"); self.end_headers(); self.wfile.write(cuerpo)

    def do_GET(self): self.atender(False)
    def do_POST(self): self.atender(True)

    def atender(self, post):
        u = urllib.parse.urlsplit(self.path); q = dict(urllib.parse.parse_qsl(u.query)); p = u.path
        cuerpo = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode() if post else ""
        with L:
            tic()
            cuadro = int((time.time() - J.t0) * 60)
            if p == "/falso":
                for k, v in q.items():
                    if k == "nodo": ir(v); J.botones_nodo = []
                    elif k == "reiniciar": J.live[:] = [f[:] for f in INICIAL]; J.curva, J.cara, J.prueba, J.pausa, J.viejos = True, None, False, False, {}; J.ciegas = J.apretados = 0; J.partido["known"] = 0; J.pegado = False
                    else: setattr(J, k, type(getattr(J, k))(float(v)) if not isinstance(getattr(J, k), str) else v)
                return self.dar(dict(nodo=J.nodo, ciegas=J.ciegas, apretados=J.apretados, guardados=J.guardados, prueba=J.prueba, pausa=J.pausa, curva=J.curva, fotos=J.fotos_n, soltados=J.soltados, libre_en_fotos=J.libre_en_fotos,
                                     iguales=all(abs(a - b) < 1e-6 for fa, fb in zip(J.live, INICIAL) for a, b in zip(fa, fb))))
            if p == "/api/ping":
                return self.dar(dict(mod="PES21FX", params=FILAS, frame=cuadro, menu=J.menu, bypass=0, freecam=0, bb=[640, 360], match=J.partido, preset="", dir="C:\\falso\\"))
            if p == "/api/pantalla":
                if J.sin_estudio: return self.dar('{"error":"no existe"}', code=404)
                esc = "repeticion" if J.nodo == "Match/MatchReplay" else "partido" if J.nodo.startswith("Match/") else "menu_o_editar"
                campos = ["?", "Flow", "", J.nodo.split("/")[0], J.nodo]
                return self.dar(dict(nodo=campos[J.campo], campo=J.campo, campos=campos, quieta_hace=round(time.time() - J.t_paso, 2), paso=J.paso, listo=1 if J.paso == 6 else 0, seq=J.seq, hace=round(time.time() - J.t_nodo, 2), modo=J.modo, online=1 if J.modo in (2,) or 24 <= J.modo <= 50 or 54 <= J.modo <= 60 else 0,
                                     escena=esc, adelante=J.adelante, mando_leido=J.apretados, gancho=1, grabando=1 if J.grabando else 0, anotados=len(J.anotado)))
            if p == "/api/datos":
                esc = "repeticion" if J.nodo == "Match/MatchReplay" else "partido" if J.nodo.startswith("Match/") else "menu_o_editar"
                ms = 6.0 + 4.0 * J.live[100][0]
                return self.dar("cuadro=%d\nhora=%.3f\nescena=%s\nmenu=%d\nprueba=%d\nvram_mb=%d\nvram_tope_mb=7000\nvram_pico_mb=3100\nshaders_activos=200\nshaders_fallidos=0\ncamara_libre=%d\nsigue_cara=%d\ngpu_total_ms=%.3f\ngpu_cuadros=%d\n" % (
                    cuadro, time.time() - J.t0, esc, J.menu, 1 if J.prueba else 0, J.vram, 1 if J.live[344][0] else 0, 1 if J.cara is not None and J.live[346][0] else 0, cuadro * ms if J.live[375][0] else 0, cuadro if J.live[375][0] else 0), "text/plain; charset=windows-1252")
            if p == "/api/params": return self.dar(dict(n=FILAS, live=J.live, base=J.live))
            if p == "/api/mando" and not post: return self.dar("".join("%d\t%d\t%d\t%s\n" % x for x in J.anotado), "text/plain; charset=utf-8")
            if p.startswith("/capturas/"):
                n = p[10:]
                return self.dar(J.fotos[n], "image/jpeg") if n in J.fotos else self.dar("no existe", "text/plain", 404)
            if not post: return self.dar("no", "text/plain", 404)
            if p == "/api/set":
                n = 0
                for l in cuerpo.splitlines():
                    x = l.split()
                    if len(x) == 3: poner(int(x[0]), int(x[1]), float(x[2])); n += 1
                return self.dar(dict(ok=n, bad=0))
            if p == "/api/save": J.guardados += 1; return self.dar(dict(ok=1))
            if p == "/api/prueba":
                if q.get("on") == "1":
                    if not J.prueba: J.prueba, J.viejos = True, {}
                else:
                    for (i, c), v in J.viejos.items(): J.live[i][c] = v
                    J.prueba, J.viejos, J.pausa, J.cara = False, {}, False, None
                return self.dar(dict(prueba=1 if J.prueba else 0))
            if p == "/api/pausa":
                if J.sin_estudio: return self.dar('{"error":"no existe"}', code=404)
                J.pausa = q.get("on") == "1" and J.prueba; return self.dar(dict(pausa=1 if J.pausa else 0))
            if p == "/api/cara":
                if q.get("jugador") == "nadie": return self.dar(dict(ok=0, error="ese jugador no esta en la cancha"))
                J.cara = {k: float(v) for k, v in q.items() if k != "jugador"}; return self.dar(dict(ok=1, id=7511))
            if p == "/api/cam": J.camara = q; return self.dar(dict(ok=1))
            if p == "/api/shot":
                J.fotos[q["name"] + ".jpg"] = foto(); J.libre_en_fotos[q["name"]] = J.live[344][0]; return self.dar(dict(ok=1, file=q["name"] + ".jpg"))
            if p == "/api/mando":
                if J.sin_estudio: return self.dar('{"error":"no existe"}', code=404)
                if "grabar" in q:
                    J.grabando = q["grabar"] == "1"
                    if J.grabando: J.anotado, J.t_grab = [], time.time()
                    return self.dar(dict(ok=1))
                if "campo" in q: J.campo = int(q["campo"]); return self.dar(dict(ok=1))
                b = int(q.get("b", 0))
                if b == 0: J.soltados += 1; return self.dar(dict(ok=1))
                if J.modo in (2,) or 24 <= J.modo <= 50 or 54 <= J.modo <= 60: return self.dar(dict(ok=0, error="en los modos online no se aprieta nada"))
                if J.menu: return self.dar(dict(ok=0, error="el menu del mod esta abierto"))
                if "seq" in q and int(q["seq"]) != J.seq: return self.dar(dict(ok=0, error="la pantalla cambio"))
                if not J.lee_mando: time.sleep(0.3); return self.dar(dict(ok=0, error="el juego no miro el mando en 2 segundos"))
                J.botones_nodo = (J.botones_nodo if getattr(J, "bn_seq", None) == J.seq else []) + [BOT.get(b, "?")]; J.bn_seq = J.seq
                if J.grabando: J.anotado.append((int((time.time() - J.t_grab) * 1000), int(q.get("ms", 90)), b, J.nodo)); J.t_grab = time.time() + int(q.get("ms", 90)) / 1000.0
                apretar(b); return self.dar(dict(ok=1))
            self.dar('{"error":"no existe"}', code=404)


if __name__ == "__main__":
    J.sider = sys.argv[2]
    s = ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H); s.daemon_threads = True
    print("juego falso en", sys.argv[1], flush=True); s.serve_forever()
