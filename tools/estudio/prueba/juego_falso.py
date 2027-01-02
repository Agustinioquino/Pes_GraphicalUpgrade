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
    # ---- lo del 31/12: cuadros por segundo, tiempo de la repeticion, camara real, imagen original y shader apagado
    fps, cuadro0, cuadro_t = 60.0, 0.0, time.time()
    pos, pos_max, meta, llego, t_llega, sin_tiempo = 300.0, 600.0, 300.0, 0, 0.0, 0
    t_cambio = 0.0          # cuando se movio por ultima vez la camara o el tiempo (para la "estela" de la fila 622)
    sucio = False           # la fila 623 deja algo distinto despues de mover el tiempo (no vuelve igual)
    rep = dict(modo=1, objetivo=10, giro=20.0, zoom=130.0); rep_vieja = None
    bypass, shader_off, alternados, byp_prueba = 0, "", 0, False
    # ---- lo del 01/01: galeria de repeticiones y cambio de flujo (el juego lee el json de la pantalla al llegar a ella)
    gal, gal_t, galeria_vacia, desvios = 0, 0.0, 0, 0   # gal: 0 lista, 1 cartel, 2 cargando, 3 repeticion abierta
    titila = 0   # un cuadrado que cambia de color de una foto a la otra (un cartel que parpadea aun en pausa)
    mancha = 0   # un cambio chico en un rincon de la imagen (para las tomas fijas)
    gal_carga, gal_cambia = 1.5, 0       # cuanto tarda en cargar la repeticion elegida; si al abrirse el juego le cambia el nombre a la pantalla
    ped_t, ped_txt, ped_serie = 0.0, "", ""   # Estudio.lua relee el pedido UNA vez por segundo, y anota cuando cambia la serie
    # ---- lo del 01/01 (b): partido directo (src/estudio_escena.cpp), telon y rastro de pantallas
    rastro = []             # [seq, nombre] de las ultimas 24 pantallas, tambien las que duran un instante
    esc_estado, esc_motivo, esc_ped, esc_hasta, esc_puesto, armados = "nada", "", None, 0.0, None, 0
    equipos = None          # los dos equipos en los ajustes del partido (None = "ninguno", como los deja ExhibiFlowInit)
    base = [101, 102, 103, 2000]   # los equipos que existen
    cerrado = 0             # el juego se cerro: llego a la pantalla previa al partido sin equipos
    sin_escena, tema = 0, 0.4   # DLL vieja sin /api/escena ni /api/telon; cuanto tarda ExhibiChangeCompeDesignKind (carga el tema del menu)
    telon, telon_hasta, telon_txt, telones, fotos_telon = 0, 0.0, "", 0, 0
    idle_carga = 0.0        # cuanto sigue cargando ya con Match/MatchIdle puesto (en el juego de verdad el partido no corre apenas aparece ese nombre)
    carga_partido = 1.2     # cuanto tarda Match/MatchSetup
    freno, freno_est, freno_motivo, frenos, apagadas, partes_ped = None, "nada", "", 0, [], []   # /api/etapas
    inventarios, recargas, recargas_todo = 0, 0, 0
    carga_t, carga_fin, carga_n = 0.0, 0.0, 0   # la ultima carga de partido, para /api/juego
    soltar_edad, sin_armar = 99.0, 0   # ver /api/escena?soltar=1; veces que el juego tomo el flujo cambiado del amistoso sin el mod armado
    # ---- lo del 01/01 (c): la DLL que lee bien la pantalla, saltos por codigo y partido sin crear la pantalla previa
    sin_pausa, pausa_no = 0, 0   # la DLL 4d742a96: sin pausa por codigo; cuantas veces el partido no la toma (un gol, una cinematica)
    vieja = 0               # la DLL de la tanda 1: sin paso_crudo, sin saltos, sin directo
    pegajoso = 0            # 1: como la DLL de la tanda 1, sigue diciendo "partido" en los menus despues del primero
    no_dibuja = 0           # cuantas veces contesta "el juego no esta dibujando" antes de aceptar el partido
    dir, dir_paso, dir_t, dir_falla = "no", 0, 0.0, 0   # dir_falla: 0 anda, 1 no disponible, 2 cae a la pantalla previa, 3 vuelve al menu, 4 queda esperando
    gestor = 0              # lo crea la pantalla previa (o el mod en el directo); sin el MatchMenuEnd no manda a ningun lado
    gancho_falla = 0        # 1: el mod no puede poner los equipos (el juego sigue de largo hacia MatchMenuEnd)
    salto_no, saltados = 0, 0   # salto_no = 1: el mod no puede; saltados = cuantos hizo
    suelta_solo = 0         # el mod acepta el pedido y enseguida lo da por fallido (para probar que el programa no sigue)


J.live[620][3] = 1.0
J.live[620][2] = -0.56
J.live[100][0] = 0.2
INICIAL = [f[:] for f in J.live]


def flujo(nodo, evento, defecto):
    """A donde manda el juego este evento: el json de fabrica, o el que entrega Estudio.lua mientras dura el pedido."""
    ped = os.path.join(J.sider, "estudio", "pedido.txt")
    if J.sin_lua: return defecto
    if time.time() - J.ped_t >= 1.0:   # como el Lua de verdad: no ve un pedido nuevo (ni que lo sacaron) hasta un segundo despues
        J.ped_t = time.time(); J.ped_txt = open(ped, encoding="utf-8").read() if os.path.exists(ped) else ""
    d = [[x.strip() for x in l.split("=", 1)] for l in J.ped_txt.splitlines() if "=" in l]
    if int(dict(d).get("vence", 0)) < time.time(): return defecto
    log = open(os.path.join(J.sider, "sider.log"), "a", encoding="utf-8")
    if dict(d).get("serie") != J.ped_serie:
        J.ped_serie = dict(d).get("serie"); log.write("[Estudio.lua] ESTUDIO pedido nuevo, serie %s\n" % J.ped_serie)
    for k, v in d:
        if k == "archivo" and v.lower().startswith("common\\script\\flow\\" + nodo.replace("/", "\\").lower() + ".json"):
            j = json.loads(open(v.split(">", 1)[1].strip(), encoding="latin-1").read())
            J.desvios += 1
            evento = next((x for x in j["events"] if x.lstrip("0123456789_") == evento), evento)   # el juego compara el nombre sin el numero de adelante
            if nodo == "Exhibition/ExhibiFlowInit" and J.esc_estado != "armado": J.sin_armar += 1   # LO QUE NUNCA PUEDE PASAR: pantallas cambiadas sin el mod esperando
            log.write("[Estudio.lua] ESTUDIO entrega common\\script\\flow\\%s.json <- %s\n" % (nodo.replace("/", "\\").lower(), v.split(">", 1)[1].strip()))
            return j["events"][evento]["to"]
    return defecto


def en_rep():
    if J.nodo == "Match/MatchDirectReplay" and J.gal == 2 and time.time() >= J.gal_t:
        J.gal = 3
        if J.gal_cambia: J.seq += 1; J.nodo = "Match/GaleriaViendo"; J.t_nodo = J.t_paso = J.gal_t   # el juego le cambia el nombre a la pantalla al abrir la repeticion
    return J.nodo in ("Match/MatchReplay", "Match/GaleriaViendo") or (J.nodo == "Match/MatchDirectReplay" and J.gal == 3)


DE_PASO = {"TopMenu/TopMenu": "TopMenu/TopMenuNew", "Exhibition/ExhibiFlowInit": "Exhibition/ExhibiSideSetting", "Exhibition/ExhibiFlowEnd": "TopMenu/TopMenu"}   # pantallas tipo process: siguen solas a donde diga su json


def anotar_rastro(nodo):
    J.rastro.append([J.seq, nodo]); del J.rastro[:-24]


def gancho_escena():
    """Lo que hace el gancho de estudio_escena.cpp justo antes de que ExhibiChangeCompeDesignKind lea los equipos."""
    if J.esc_estado != "armado": return
    if time.time() > J.esc_hasta: J.esc_estado, J.esc_motivo = "vencido", "el pedido vencio antes de que el juego llegara"; return
    if J.esc_ped["local"] == J.esc_ped["visita"]: J.cerrado = 1; return   # el mismo de los dos lados: la pantalla previa se cierra (el mod de verdad lo rechaza al armar)
    if J.gancho_falla: J.esc_estado, J.esc_motivo, J.dir = "fallo", "la base de equipos no esta cargada", "fallo" if J.esc_ped["directo"] else "no"; return
    if J.equipos is not None: J.esc_estado, J.esc_motivo = "fallo", "los ajustes del partido ya tenian equipos elegidos: no se piso nada"; return
    eq = [J.esc_ped["local"], J.esc_ped["visita"]]; cambiado = 0
    for l in (0, 1):
        if eq[l] not in J.base: eq[l] = next(x for x in J.base if x != eq[1 - l]); cambiado |= 1 << l
    J.equipos = tuple(eq); J.modo = 8
    J.esc_estado, J.esc_motivo = "puesto", "un equipo pedido no existe en la base: se uso otro" if cambiado else ""
    J.esc_puesto = dict(local=eq[0], visita=eq[1], cambiado=cambiado, modo_antes=7, paso=0, mando=0, lado=J.esc_ped["lado"], conectados=1)
    if J.esc_ped["directo"]: J.dir = "espera"


def ir(nodo, carga=0.0):
    """Cambia de pantalla; con carga, primero un rato sin pantalla quieta."""
    while nodo in DE_PASO and not carga:   # pantalla de paso: dura un instante (queda solo en el rastro) y sigue a donde diga su json
        J.seq += 1; anotar_rastro(nodo)
        if nodo == "Exhibition/ExhibiFlowInit": J.equipos = None
        nodo = flujo(nodo, "proceed", DE_PASO[nodo])
    if nodo == "Match/MatchDirectReplay": J.gal = 0
    J.seq += 1; J.t_nodo = J.t_paso = time.time(); J.cuenta = 0; J.lado = 0; J.anim = None
    if carga > 0:
        J.nodo, J.paso, J.sigue = nodo + "Load", 2, (time.time() + carga, nodo)
    else:
        J.nodo, J.paso, J.sigue = nodo, 6, None
        if nodo == "Exhibition/ExhibiChangeCompeDesignKind": gancho_escena(); J.paso = 3; J.gestor = 0; J.sigue = (time.time() + J.tema, flujo(nodo, "proceed", "Exhibition/ExhibiMatchMenu"))
        if nodo == "Exhibition/ExhibiMatchMenu" and J.equipos is None: J.cerrado = 1; J.nodo = "CERRADO"   # vector vacio de camisetas: el juego de verdad se cierra
        if nodo == "Exhibition/ExhibiMatchMenu" and not J.cerrado: J.gestor = 1
        if nodo == "MatchMenuSub/MatchMenuEnd":   # el gancho de MatchMenuEnd::vf27: con gestor no hace nada; sin el, prepara el partido, o se va por una de las dos salidas
            J.paso = 3
            if J.gestor: J.sigue = (time.time() + 0.1, "Exhibition/ExhibiMatchInit")
            elif J.dir != "espera": J.dir = "fallo"; J.sigue = (time.time() + 5, flujo(nodo, "kickoff_LobbyMatchMenu", "CERRADO"))
            elif J.dir_falla == 2: J.dir, J.dir_paso = "previa", 7; J.sigue = (time.time() + 0.1, flujo(nodo, "kickoff_MatchTrainingMatchMenu", "CERRADO"))
            elif J.dir_falla == 3: J.dir, J.dir_paso, J.esc_estado, J.esc_motivo = "fallo", 21, "fallo", "ese equipo no tiene uniformes cargados (el juego se cerraria)"; J.sigue = (time.time() + 5, flujo(nodo, "kickoff_LobbyMatchMenu", "CERRADO"))
            elif J.dir_falla == 4: pass
            else: J.dir, J.gestor = "preparado", 1; J.sigue = (time.time() + 0.3, flujo(nodo, "kickoff_ExhibiMatchMenu", "Exhibition/ExhibiMatchInit"))
        if nodo == "Exhibition/ExhibiMatchInit" and J.dir == "preparado": J.dir = "hecho"
        if nodo in ("TopMenu/TopMenuNew", "Intro/MenuTitle"): J.dir = "no"
        if nodo == "CERRADO": J.cerrado = 1
        if nodo == "Exhibition/ExhibiMatchInit": J.paso = 3; J.sigue = (time.time() + 0.1, "Match/MatchSetup")
        if nodo == "Match/MatchSetup": J.carga_t, J.carga_fin, J.carga_n = time.time(), 0.0, J.carga_n + 1
        if nodo == "Match/MatchIdle" and J.carga_t and not J.carga_fin: J.carga_fin = time.time()
        if nodo == "Match/MatchSetup":
            cargar_partido(); J.sigue = (time.time() + J.carga_partido, "Match/MatchIdle")
    anotar_rastro(J.nodo)


def saltar(que):
    """POST /api/escena?salto=...: lo que hace el juego al apretar, sin mando (estudio_escena.cpp EstudioEscenaSaltar)."""
    donde = dict(titulo="Intro/MenuTitle", menu="TopMenu/TopMenuNew", saque="Exhibition/ExhibiMatchMenu", salir="Match/MatchPause", pausa=None if J.sin_pausa else "Match/MatchIdle").get(que)
    if not donde: return "salto = titulo, menu, saque o salir"
    if J.salto_no: return "el menu no tomo el pedido (un cartel o un submenu encima?)"
    if J.nodo != donde or J.paso != 6: return "no esta puesta esa pantalla"
    if que == "pausa" and J.pausa_no > 0: J.pausa_no -= 1; return "el partido no tomo la pausa (una repeticion, una cinematica o el juego quieto)"
    if que in ("salir", "pausa") and J.modo != 8: return "este partido no es un amistoso: no se abandona"
    if que == "menu" and J.esc_estado != "armado": return "primero hay que armar el partido"
    if que == "saque" and J.esc_estado != "puesto": return "este partido no lo puso el Estudio"
    J.saltados += 1
    ir(dict(titulo="TopMenu/TopMenu", menu="TopMenu/TopMenu", saque="MatchMenuSub/MatchMenuEnd", salir="TopMenu/TopMenu", pausa="Match/MatchPause")[que], 0.6 if que in ("titulo", "salir") else 0)
    return ""


def cuadro_ahora():
    return int(J.cuadro0 + (time.time() - J.cuadro_t) * J.fps)


def tic():
    en_rep()
    if J.anim and time.time() >= J.anim: J.paso, J.t_paso, J.anim = 6, J.anim, None
    if J.freno and J.nodo == "Match/MatchSetup":   # la carga frenada (estudio_etapas.cpp): no avanza hasta que la sueltan o vence
        if J.freno["frenada"] and time.time() > J.freno["hasta"]: J.freno, J.freno_est, J.freno_motivo = None, "vencido", "paso el tope de tiempo y la carga siguio sola"
        else:
            if not J.freno["frenada"]: J.freno["frenada"] = 1; J.freno["hasta"] = time.time() + J.freno["seg"]
            J.freno_est = "frenado"; J.sigue = (time.time() + J.carga_partido, J.sigue[1] if J.sigue else "Match/MatchIdle")
    while J.sigue and time.time() >= J.sigue[0]:
        cuando = J.sigue[0]; antes = time.time(); ir(J.sigue[1]); J.t_nodo = J.t_paso = cuando   # la pantalla cambio a su hora, no cuando alguien pregunto
        if J.sigue: J.sigue = (cuando + (J.sigue[0] - antes), J.sigue[1])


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
    if n == "Intro/MenuTitle" and bt == "A": ir("TopMenu/TopMenu", 0.6)
    elif n == "Match/GaleriaViendo":
        if bt == "B": ir("TopMenu/TopMenu")
        else: J.ciegas += 1
    elif n == "Match/MatchDirectReplay":
        en_rep()
        if bt == "A" and J.gal == 0 and not J.galeria_vacia: J.gal = 1          # eligio la repeticion de la lista: aparece un cartel (la pantalla no cambia de nombre)
        elif bt == "A" and J.gal == 1: J.gal, J.gal_t = 2, time.time() + J.gal_carga   # confirmo: carga
        elif bt == "B" and J.gal in (0, 3): ir("TopMenu/TopMenu")               # salir de la galeria: vuelve al menu principal (o a donde diga su json)
        elif J.gal >= 2: J.ciegas += 1   # un boton mientras carga la repeticion, o ya dentro de ella (que no sea salir): a ciegas
    elif n == "TopMenu/TopMenuNew" and bt == "A": ir("Common/Aviso" if J.aviso else "Exhibition/ExhibiSideSetting")
    elif n == "Common/Aviso" and bt == "A": ir("Exhibition/ExhibiSideSetting")
    elif n == "Exhibition/ExhibiSideSetting":
        if bt == "DER": J.lado = 1; J.paso, J.t_paso, J.anim = 4, time.time(), time.time() + 0.5   # el cursor se mueve: medio segundo sin pantalla quieta, mismo nombre
        elif bt == "A" and J.lado: ir("Common/Raro" if J.sorpresa else "Exhibition/ExhibiTeamSel")
    elif n == "Exhibition/ExhibiTeamSel" and bt == "A":
        if sum(1 for x in J.botones_nodo if x == "A") >= 2: J.equipos = (101, 102); ir("Exhibition/ExhibiMatchMenu")
    elif n == "Exhibition/ExhibiMatchMenu" and bt == "A": ir("MatchMenuSub/MatchMenuEnd")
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
    import math
    cara = 90 + 70 * J.live[100][0] + (25 if J.cara and abs(J.cara.get("yaw", 0)) > 30 else 0) + (40 if J.pegado else 0)
    cara += (-30 if J.shader_off else 0) + (20 if J.sucio and J.live[623][0] > 0.5 else 0)
    fondo = 60 + (0 if J.curva else 50) + (30 * abs((time.time() * 0.2) % 2 - 1) if J.deriva and not J.pausa else 0)   # con "deriva" la escena cambia sola (nubes, reloj)
    fondo += (30 if J.bypass else 0) + (6 * (1 if J.fotos_n % 2 else -1) if J.live[624][0] > 0.5 else 0)                   # fila 624: parpadea de foto a foto
    # el giro de la camara libre corre el fondo; la camara real de la repeticion en pausa NO mueve la imagen (asi es en el juego)
    giro = J.cara.get("yaw", 0) if J.cara is not None and J.live[344][0] else float(J.camara.get("yaw", 0)) if J.camara and J.live[344][0] else 0.0
    corr = int(giro * 2)
    libre = bool(J.live[344][0])
    cerca = 0.16 / max(0.02, J.cara.get("half", 0.16)) if libre and J.cara is not None else 0.6 if not libre and J.rep["modo"] == 0 else 1.0   # la camara Baja real: el jugador se ve mas chico
    im = Image.new("RGB", (640, 360))
    d = ImageDraw.Draw(im)
    for x in range(0, 640, 8):
        xx = (x + corr) % 640; k = fondo * (0.6 + 0.8 * xx / 640) * (0.8 if (xx // 32) % 2 else 1.0); d.rectangle([x, 0, x + 8, 360], fill=(int(k * 0.6), int(k), int(k * 0.5)))
    bx = 320 + 100 * math.sin(J.pos / 10.0); d.ellipse([bx - 16, 264, bx + 16, 296], fill=(230, 230, 230))   # la pelota: depende del momento de la repeticion
    if J.cara is not None or not J.live[344][0]:
        c = int(max(0, min(255, cara))); rx, ry = 50 * cerca, 70 * cerca
        d.ellipse([320 - rx, 180 - ry, 320 + rx, 180 + ry], fill=(c, int(c * 0.8), int(c * 0.7)))
        d.ellipse([320 - 25 * cerca, 160, 320 - 10 * cerca, 172], fill=(20, 20, 20)); d.ellipse([320 + 10 * cerca, 160, 320 + 25 * cerca, 172], fill=(20, 20, 20))
    if J.live[622][0] > 0.5 and -0.05 < time.time() - J.t_cambio < 0.35:               # fila 622: "estela" un rato despues de mover la camara o el tiempo
        d.rectangle([250, 60, 390, 120], fill=(200, 200, 200))
    if J.mancha: d.rectangle([40, 40, 56, 56], fill=(150, 110, 60))
    if J.titila: d.rectangle([540, 260, 600, 320], fill=(240, 240, 40) if J.fotos_n % 2 else (30, 30, 200))
    for _ in range(300):
        x, y = r.randrange(640), r.randrange(360); p = im.getpixel((x, y)); im.putpixel((x, y), tuple(max(0, min(255, v + r.choice((-3, 3)))) for v in p))
    b = io.BytesIO(); im.save(b, "JPEG", quality=92); return b.getvalue()


# el menu del mod como lo da /api/menu: una tarjeta con interruptor, perilla y opciones (y una de tela, que el Estudio no muestra), y otra sin interruptor
MENU = {"lang": 0, "groups": [
    {"id": "piel", "title": "Piel nueva", "section": "Jugadores", "desc": "La piel de los jugadores.", "t": [700, 3], "special": "", "sliders": [
        {"i": 701, "c": 0, "label": "Brillo de la piel", "lo": 0.0, "hi": 4.0, "fmt": "%.2f", "help": "Cuanto brilla."},
        {"i": 702, "c": 1, "label": "Calidad", "lo": 0.0, "hi": 2.0, "fmt": "%.0f", "help": "", "options": ["Baja", "Media", "Alta"], "optVals": [0.0, 1.0, 2.0]},
        {"i": 0, "c": 0, "label": "Tela", "lo": 0.0, "hi": 1.0, "fmt": "%.2f", "help": "", "ext": "tela_x", "value": 0.5}]},
    {"id": "sol", "title": "Sol", "section": "Luz", "desc": "", "t": [-1, 0], "special": "", "sliders": [{"i": 703, "c": 2, "label": "Altura del sol", "lo": -1.0, "hi": 1.0, "fmt": "%.2f", "help": ""}]}]}
SETS = []   # lo ultimo que llego por /api/set: (fila, componente, valor)


def poner(i, c, v):
    SETS.append((i, c, round(v, 4))); del SETS[:-60]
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
            cuadro = cuadro_ahora()
            if J.t_llega and time.time() >= J.t_llega: J.t_llega = 0.0
            if p == "/falso":
                for k, v in q.items():
                    if k == "nodo": ir(v); J.botones_nodo = []
                    elif k == "fps": J.cuadro0, J.cuadro_t, J.fps = float(cuadro), time.time(), float(v)
                    elif k == "libre": J.live[344][0] = INICIAL[344][0] = float(v)   # Agustin tenia su camara libre prendida antes de la prueba
                    elif k == "rep_objetivo": J.rep["objetivo"] = int(v)
                    elif k == "a_mano": J.equipos = (7, 8)   # alguien eligio equipos a mano y esta en la pantalla previa
                    elif k == "reiniciar": del SETS[:]; J.freno, J.freno_est, J.freno_motivo, J.apagadas = None, "nada", "", []; J.esc_estado, J.esc_motivo, J.esc_ped, J.esc_puesto, J.equipos, J.cerrado, J.telon, J.rastro = "nada", "", None, None, None, 0, 0, []; J.dir, J.dir_paso, J.gestor, J.saltados = "no", 0, 0, 0; J.live[:] = [f[:] for f in INICIAL]; J.curva, J.cara, J.prueba, J.pausa, J.viejos = True, None, False, False, {}; J.ciegas = J.apretados = 0; J.partido["known"] = 0; J.pegado = False; J.sucio = False; J.pos = J.meta = 300.0; J.bypass, J.shader_off, J.alternados, J.camara = 0, "", 0, None; J.rep = dict(modo=1, objetivo=10, giro=20.0, zoom=130.0); J.rep_vieja = None
                    else: setattr(J, k, type(getattr(J, k))(float(v)) if not isinstance(getattr(J, k), str) else v)
                return self.dar(dict(sets=SETS, saltados=J.saltados, dir=J.dir, match=J.partido, rastro=J.rastro, freno=J.freno, frenos=J.frenos, apagadas=J.apagadas, partes_ped=J.partes_ped, inventarios=J.inventarios, recargas=J.recargas, recargas_todo=J.recargas_todo, soltar_edad=J.soltar_edad, sin_armar=J.sin_armar, esc_ped=J.esc_ped, telon_txt=J.telon_txt, cerrado=J.cerrado, esc_estado=J.esc_estado, equipos=J.equipos, telon=1 if J.telon and time.time() < J.telon_hasta else 0, telones=J.telones, fotos_telon=J.fotos_telon, armados=J.armados,
                                     nodo=J.nodo, ciegas=J.ciegas, apretados=J.apretados, guardados=J.guardados, prueba=J.prueba, pausa=J.pausa, curva=J.curva, fotos=J.fotos_n, soltados=J.soltados, libre_en_fotos=J.libre_en_fotos,
                                     pos=J.pos, bypass=J.bypass, shader_off=J.shader_off, alternados=J.alternados, rep=J.rep, gal=J.gal, desvios=J.desvios,
                                     iguales=all(abs(a - b) < 1e-6 for fa, fb in zip(J.live, INICIAL) for a, b in zip(fa, fb))))
            if p == "/api/ping":
                return self.dar(dict(mod="PES21FX", params=FILAS, frame=cuadro, menu=J.menu, bypass=J.bypass, freecam=0, bb=[640, 360], match=J.partido, preset="", dir="C:\\falso\\"))
            if p == "/api/pantalla":
                if J.sin_estudio: return self.dar('{"error":"no existe"}', code=404)
                esc = "menu_o_editar" if J.freno and J.freno["frenada"] else "repeticion" if en_rep() else "partido" if J.nodo.startswith("Match/") and J.nodo not in ("Match/MatchDirectReplay", "Match/MatchSetup", "Match/MatchSetupLoad") and not (J.nodo == "Match/MatchIdle" and time.time() - J.t_nodo < J.idle_carga) or J.pegajoso else "menu_o_editar"
                campos = ["?", "Flow", "", J.nodo.split("/")[0], J.nodo]
                return self.dar(dict({} if J.vieja else dict(paso_crudo=0 if J.paso == 6 else J.paso, pila=0), nodo=campos[J.campo], campo=J.campo, campos=campos, quieta_hace=round(time.time() - J.t_paso, 2), paso=J.paso, listo=1 if J.paso == 6 else 0, seq=J.seq, hace=round(time.time() - J.t_nodo, 2), modo=J.modo, online=1 if J.modo in (2,) or 24 <= J.modo <= 50 or 54 <= J.modo <= 60 else 0,
                                     rastro=J.rastro, escena=esc, adelante=J.adelante, mando_leido=J.apretados, gancho=1, grabando=1 if J.grabando else 0, anotados=len(J.anotado)))
            if p in ("/api/escena", "/api/telon") and (J.sin_escena or J.sin_estudio): return self.dar('{"error":"no existe"}', code=404)
            if p == "/api/telon":
                if post:
                    J.telon = 1 if q.get("on") == "1" and not (J.modo in (2,) or 24 <= J.modo <= 50 or 54 <= J.modo <= 60) else 0
                    if J.telon: J.telon_hasta, J.telon_txt = time.time() + min(120.0, float(q.get("seg", 45))), q.get("texto", ""); J.telones += 1
                on = 1 if J.telon and time.time() < J.telon_hasta else 0
                return self.dar(dict(ok=1, on=on, quedan=round(max(0.0, J.telon_hasta - time.time()), 1) if on else 0, texto=J.telon_txt))
            if p == "/api/escena":
                online = J.modo in (2,) or 24 <= J.modo <= 50 or 54 <= J.modo <= 60
                if J.esc_estado == "armado" and time.time() > J.esc_hasta: J.esc_estado, J.esc_motivo = "vencido", "el pedido vencio antes de que el juego llegara"
                if not post and q.get("equipos") == "1": return self.dar(dict(ok=1, equipos=[[x, 63 if x == 103 else 9] for x in J.base]))
                if post and "salto" in q and not J.vieja:
                    e = saltar(q["salto"]); return self.dar(dict(ok=0, error=e) if e else dict(ok=1))
                if post and q.get("soltar") == "1":
                    # cuanto hace que el programa saco el cambio de flujo del pedido a Sider (-1 = todavia esta): el mod no se puede desarmar antes de que Sider lo vea
                    pf = os.path.join(J.sider, "estudio", "pedido.txt"); tp = open(pf, encoding="utf-8").read() if os.path.exists(pf) else ""
                    J.soltar_edad = -1.0 if "script\\flow" in tp.lower() and "vence = 0" not in tp else time.time() - os.path.getmtime(pf) if os.path.exists(pf) else 99.0
                    if J.esc_estado == "armado": J.esc_estado, J.esc_motivo = "nada", ""
                elif post:
                    e = "en los modos online no se toca nada" if online else "ya hay un partido cargado: salir al menu principal primero" if J.nodo.startswith("Match/") or J.pegajoso else "faltan los equipos (local y visita, por numero)" if int(q.get("local", 0)) < 1 or int(q.get("visita", 0)) < 1 else ""
                    if not e and J.no_dibuja > 0: J.no_dibuja -= 1; e = "el juego no esta dibujando o no se pudo poner el gancho"
                    if not e and q.get("directo") == "1" and J.dir_falla == 1: e = "directo: no disponible (ver PES21FX.log)"
                    if not e and not J.vieja and J.dir in ("espera", "preparado", "fallo"): e = "el juego todavia esta entrando o saliendo del partido anterior: proba en unos segundos"
                    if e: return self.dar(dict(ok=0, error=e))
                    J.esc_ped = dict(directo=int(q.get("directo", 0)), estadio=int(q.get("estadio", 0)), hora=int(q.get("hora", -1)), clima=int(q.get("clima", -1)), estacion=int(q.get("estacion", -1)), minutos=int(q.get("minutos", 0)), local=int(q["local"]), visita=int(q["visita"]), mando=int(q.get("mando", 0)), lado=int(q.get("lado", 0)), importancia=int(q.get("importancia", -1)))
                    J.esc_hasta = time.time() + max(10.0, min(600.0, float(q.get("seg", 180)))); J.esc_estado, J.esc_motivo, J.esc_puesto = "armado", "", None; J.armados += 1
                    if J.suelta_solo: self.dar(dict(ok=1, estado="armado", pedido=J.esc_ped, quedan=100, gancho=1, motivo="")); J.esc_estado, J.esc_motivo = "fallo", "el juego no esta dibujando o no se pudo poner el gancho"; return
                return self.dar(dict({} if J.vieja else dict({} if J.sin_pausa else dict(pausa=1), salto="nada", directo=J.dir, directo_paso=J.dir_paso, estadio=(J.esc_ped["estadio"] or 65533) if J.dir == "hecho" else -1), ok=1, estado=J.esc_estado, pedido=J.esc_ped or {}, puesto=J.esc_puesto or dict(local=0, visita=0, cambiado=0, modo_antes=-1, paso=0),
                                     quedan=round(max(0.0, J.esc_hasta - time.time()), 1) if J.esc_estado == "armado" else 0, gancho=1 if J.esc_estado == "armado" else 0, motivo=J.esc_motivo))
            if p == "/api/datos":
                esc = "menu_o_editar" if J.freno and J.freno["frenada"] else "repeticion" if en_rep() else "partido" if J.nodo.startswith("Match/") and J.nodo not in ("Match/MatchDirectReplay", "Match/MatchSetup", "Match/MatchSetupLoad") and not (J.nodo == "Match/MatchIdle" and time.time() - J.t_nodo < J.idle_carga) else "menu_o_editar"
                ms = 6.0 + 4.0 * J.live[100][0]
                return self.dar("cuadro=%d\nhora=%.3f\nescena=%s\nmenu=%d\nprueba=%d\nvram_mb=%d\nvram_tope_mb=7000\nvram_pico_mb=3100\nshaders_activos=200\nshaders_fallidos=0\ncamara_libre=%d\nsigue_cara=%d\ngpu_total_ms=%.3f\ngpu_cuadros=%d\n" % (
                    cuadro, time.time() - J.t0, esc, J.menu, 1 if J.prueba else 0, J.vram, 1 if J.live[344][0] else 0, 1 if J.cara is not None and J.live[346][0] else 0, cuadro * ms if J.live[375][0] else 0, cuadro if J.live[375][0] else 0), "text/plain; charset=windows-1252")
            if p == "/api/etapas":
                if J.sin_escena: return self.dar('{"error":"no existe"}', code=404)
                cargado = J.nodo.startswith("Match/"); DE_A_UNA = [4, 8, 11, 14]
                if post:
                    mal = lambda t: self.dar(dict(ok=0, error=t))
                    if J.modo == 2 or 24 <= J.modo <= 50 or 54 <= J.modo <= 60: return mal("en los modos online no se toca nada")
                    if q.get("soltar") == "1": J.freno, J.freno_est, J.freno_motivo = None, "nada", ""
                    elif q.get("seguir") == "1":
                        if not J.freno or not J.freno["frenada"]: return mal("la carga no esta frenada")
                        k = J.freno["i"] + 1
                        if J.freno["paso"] and k < len(DE_A_UNA): J.freno.update(i=k, donde=DE_A_UNA[k])
                        else: J.freno, J.freno_est = None, "nada"
                    elif q.get("parte"):
                        if not cargado: return mal("no hay un partido, una cinematica ni una repeticion en marcha")
                        J.partes_ped.append((q["parte"], q.get("ver")))
                        if q["parte"] == "todas": J.apagadas = []
                        elif q["parte"] not in ("cancha", "publico"): return mal("no conozco esa parte del estadio")
                        else: J.apagadas = [x for x in J.apagadas if x != q["parte"]] + ([q["parte"]] if q.get("ver") == "0" else [])
                    else:
                        paso = q.get("paso") == "1"; J.frenos += 1; J.freno_est = "paso" if paso else "esperando"; J.freno_motivo = ""
                        J.freno = dict(paso=paso, i=0, donde=DE_A_UNA[0] if paso else int(q.get("frenar", 0)), sub=int(q.get("sub", 0)), seg=float(q.get("seg", 120)), hasta=time.time() + 600, frenada=0)
                fr = J.freno or dict(frenada=0, donde=-1, sub=-1, paso=False, hasta=0)
                return self.dar(dict(ok=1, estado=J.freno_est, frenada=fr["frenada"], donde=fr["donde"] if fr["frenada"] else -1, donde_sub=fr["sub"] if fr["frenada"] else -1, pedida=0, pedida_sub=-1, de_a_una=1 if fr["paso"] else 0, etapa=0, sub=0,
                                     quedan=round(max(0.0, fr["hasta"] - time.time()), 1), gancho=1 if J.freno else 0, motivo=J.freno_motivo,
                                     partes=[["cancha", "el pasto y las lineas", 1 if cargado else 0, 0 if "cancha" in J.apagadas else 1], ["publico", "la hinchada", 1 if cargado else 0, 0 if "publico" in J.apagadas else 1], ["red1", "red de un arco", 0, 1]]))
            if p == "/api/juego":
                if J.sin_escena: return self.dar('{"error":"no existe"}', code=404)
                cargando = J.nodo == "Match/MatchSetup"; jug = J.nodo.startswith("Match/") and not cargando
                hist = [] if not J.carga_t else [[0, "etapa 3.0  pantalla de carga"], [250, "escena del partido: jugador local 1 de 11"], [300, "etapa 11.0  ESTADIO"], [700, "estadio 9 creado (oculto)"], [800, "etapa 14.0  entrada a la cancha"]] + ([[int((J.carga_fin - J.carga_t) * 1000), "etapa 16.0  jugando"]] if jug and J.carga_fin else [])
                return self.dar(dict(ok=1, carga=dict(hay=1, etapa=11 if cargando else 16 if jug else 0, sub=0, nombre="ESTADIO" if cargando else "jugando" if jug else "sin carga", entrenamiento=0, tutorial=0, galeria=0, paso=8 if cargando else 0x1d if jug else -1, paso_nombre="jugador local 3 de 11" if cargando else ""),
                                     estadio=dict(hay=1 if cargando or jug else 0, id=9, hora=0, clima=0, visible=1 if jug else 0), escena_menu=-1,
                                     listas=[["jugadores", 22, 22 if jug else 5, 100, 400 if jug else -1], ["estadio", 40, 40, 300, 2700], ["luces", 0, 0, -1, -1]], gpu=dict(total=5.25, etapas=[["TOTAL", 0, 5.25], ["GEOMETRY", 1, 2.1], ["LIGHTING", 1, 1.5], ["sombra", 2, 0.4]]), serie=J.carga_n, historia=hist))
            if p == "/api/menu": return self.dar(MENU)
            if p == "/api/inventario": J.inventarios += 1; return self.dar("MODELOS de este cuadro: 3\nface_high.fmdl    ps 1c02aa55  vs 77\nstadium_st009.fmdl ps c6ef0001  vs 12\nball.fmdl          ps 0badf00d  vs 3\n", tipo="text/plain")
            if p == "/api/pasadas" and not post: return self.dar("PASADAS: 3\n 0 GEOMETRY\n 1 LIGHTING\n 2 FILTER\n", tipo="text/plain")
            if p == "/api/perfil":
                if J.live[375][0] < 0.5 or not J.prueba: return self.dar("prende x375 (el medidor) dentro de una prueba", tipo="text/plain", code=409)
                return self.dar("COSTO POR SHADER\n1c02aa55 piel 1.20 ms\nc6ef0001 pasto 0.80 ms\n", tipo="text/plain")
            if p in ("/api/shaders", "/api/reload") and post:
                if p == "/api/reload": J.recargas_todo += 1
                else: J.recargas += 1
                return self.dar(dict(ok=1))
            if p == "/api/params": return self.dar(dict(n=FILAS, live=J.live, base=J.live))
            rep_ab = en_rep()
            if p == "/api/tiempo":
                if J.sin_tiempo or J.sin_estudio: return self.dar('{"error":"no existe"}', code=404)
                if post:
                    if not (J.prueba and J.pausa): return self.dar(dict(ok=0, error="primero /api/prueba?on=1 y /api/pausa?on=1"), code=409)
                    if not rep_ab: return self.dar(dict(ok=0, error="no hay una repeticion abierta (o todavia no se movio)"))
                    if "mover" in q or "ir" in q:
                        meta = J.pos + float(q["mover"]) if "mover" in q else float(q["ir"])
                        if abs(meta - J.pos) > 120: return self.dar(dict(ok=0, error="muy lejos: hasta 120 cuadros por pedido"))
                        J.meta = meta; J.llego = 1 if 0 <= meta <= J.pos_max else 2; J.pos = min(J.pos_max, max(0.0, meta)) + (0.004 if J.llego == 1 else 0.0)
                        J.t_llega = time.time() + 0.15; J.t_cambio = J.t_llega
                        if J.live[623][0] > 0.5: J.sucio = True
                return self.dar(dict(ok=1 if rep_ab else 0, pos=round(J.pos, 4), yendo=1 if J.t_llega else 0, llego=J.llego, meta=J.meta))
            if p == "/api/repcam":
                if not rep_ab: return self.dar(dict(ok=0, error="no hay repeticion abierta"))
                if post:
                    if q.get("jugador") == "nadie": return self.dar(dict(ok=0, error="no encuentro a ese jugador en la repeticion"))
                    if "modo" in q or "objetivo" in q or "jugador" in q:
                        if J.prueba and J.rep_vieja is None: J.rep_vieja = (J.rep["modo"], J.rep["objetivo"])
                        J.live[344][0] = 0.0; J.live[346][0] = 0.0
                        if "modo" in q: J.rep["modo"] = int(q["modo"])
                        if "objetivo" in q: J.rep["objetivo"] = int(q["objetivo"])
                        if "jugador" in q: J.rep["objetivo"] = 7
                    if "giro" in q: J.rep["giro"] = float(q["giro"])
                    if "sumar" in q: J.rep["giro"] += float(q["sumar"])
                    if "zoom" in q: J.rep["zoom"] = min(7.5, max(3.0, float(q["zoom"]))) if J.rep["modo"] == 0 else min(600.0, max(40.0, float(q["zoom"])))
                    return self.dar(dict(ok=1, objetivo=J.rep["objetivo"]))
                return self.dar(dict(ok=1, jugador="Messi" if J.rep["objetivo"] else "", angulo_ok=1, frente_ok=1, frente=10.0, **J.rep))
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
                    J.prueba, J.viejos, J.pausa, J.cara, J.shader_off = False, {}, False, None, ""
                    if J.byp_prueba: J.bypass, J.byp_prueba = 0, False
                    if J.rep_vieja: J.rep["modo"], J.rep["objetivo"] = J.rep_vieja; J.rep_vieja = None
                return self.dar(dict(prueba=1 if J.prueba else 0))
            if p == "/api/pausa":
                if J.sin_estudio: return self.dar('{"error":"no existe"}', code=404)
                if q.get("on") == "1" and (J.modo in (2,) or 24 <= J.modo <= 50 or 54 <= J.modo <= 60): return self.dar(dict(pausa=0, error="en los modos online no se toca nada"))
                J.pausa = q.get("on") == "1" and J.prueba; return self.dar(dict(pausa=1 if J.pausa else 0))
            if p == "/api/cara":
                if q.get("jugador") == "nadie": return self.dar(dict(ok=0, error="ese jugador no esta en la cancha"))
                J.cara = {k: float(v) for k, v in q.items() if k != "jugador"}; J.t_cambio = time.time(); return self.dar(dict(ok=1, id=7511))
            if p == "/api/cam": J.camara = q; J.t_cambio = time.time(); return self.dar(dict(ok=1))
            if p == "/api/bypass":
                on = 1 if q.get("on") == "1" else 0
                if on != J.bypass: J.alternados += 1
                if on and J.prueba: J.byp_prueba = True
                elif not on: J.byp_prueba = False
                J.bypass = on; return self.dar(dict(bypass=on))
            if p == "/api/shader":
                h = q.get("off", "0").strip("0") and q.get("off", "")
                if h and not J.prueba: return self.dar(dict(ok=0, error="primero /api/prueba?on=1"), code=409)
                if (h or "") != J.shader_off: J.alternados += 1
                J.shader_off = h or ""; return self.dar(dict(ok=1))
            if p == "/api/shot":
                if J.telon and time.time() < J.telon_hasta: J.fotos_telon += 1   # una foto con la pantalla de carga puesta no sirve para nada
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
