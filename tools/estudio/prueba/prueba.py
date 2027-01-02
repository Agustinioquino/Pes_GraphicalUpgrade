"""Prueba del Estudio contra el juego falso (prueba/juego_falso.py).   python prueba.py CARPETA_CON_LOS_EXE
En Windows corre los .exe tal cual; en Linux, con mono (y la ventana con xvfb-run)."""
import re, json, os, shutil, socket, subprocess, sys, tempfile, threading, time, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
WIN = os.name == "nt"
EXE = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
OK = [0, 0]


def ver(cond, que, detalle=""):
    OK[0 if cond else 1] += 1
    print(("ok   " if cond else "MAL  ") + que + ("" if cond or not detalle else "\n       " + detalle.strip().replace("\n", "\n       ")), flush=True)


def main():
    d = tempfile.mkdtemp(prefix="estudio_")
    for f in os.listdir(EXE):
        if f.lower().endswith(".exe"): shutil.copy(os.path.join(EXE, f), d)
    sider = os.path.join(d, "sider"); os.makedirs(sider)
    for c in ("caminos", "escenas", "pruebas"): os.makedirs(os.path.join(d, c))
    s = socket.socket(); s.bind(("127.0.0.1", 0)); puerto = s.getsockname()[1]; s.close()
    open(os.path.join(d, "estudio.ini"), "w").write("puerto = %d\nsider = %s\nproceso = no_hay_ninguno\nespera_ventana = 2\nlatido = 1\nespera_pantalla = 6\nespera_escena = 5\n" % (puerto, sider))
    mio = os.path.join(d, "mi_animacion.gani"); open(mio, "wb").write(b"gani")
    otro = os.path.join(d, "otra.gani"); open(otro, "wb").write(b"gani")

    def cmd(*a, tope=120):
        r = subprocess.run(([] if WIN else ["mono"]) + [os.path.join(d, "EstudioCmd.exe")] + list(a), capture_output=True, text=True, timeout=tope, cwd=d)
        return r.returncode, r.stdout + r.stderr

    def falso(**q):
        u = "http://127.0.0.1:%d/falso" % puerto + ("?" + "&".join("%s=%s" % kv for kv in q.items()) if q else "")
        return json.loads(urllib.request.urlopen(urllib.request.Request(u, data=b"" if q else None), timeout=5).read())

    c, o = cmd("estado")
    ver(c == 0 and "cerrado" in o, "con el juego cerrado lo dice", o)
    c, o = cmd("probar", "nada")
    ver(c == 1 and "No encuentro" in o, "una lista que no existe: lo dice y no hace nada", o)

    # ---- abrir con un programa que pide un toque de la persona (Dream Patch Switcher). Hace de ese programa uno ya abierto: este mismo Python
    ini0 = open(os.path.join(d, "estudio.ini")).read()
    yo = shutil.copy(os.path.realpath(sys.executable), os.path.join(d, "lanzador_falso" + (".exe" if WIN else ""))) if not WIN else sys.executable
    lanza = None if WIN else subprocess.Popen([yo, "-c", "import time; time.sleep(600)"], env=dict(os.environ, PYTHONHOME=sys.base_prefix))
    time.sleep(0.5)
    open(os.path.join(d, "estudio.ini"), "w").write(ini0 + "abrir = %s\nabrir_boton = Iniciar\nespera_boton = 3\n" % yo)
    c, o = cmd("abrir")
    ver(c == 1 and "ya esta abierto" in o and 'aprieta "Iniciar"' in o and "Nadie apreto" in o, "abrir con el Switcher: pide el toque y, si nadie lo da, lo dice", o)
    open(os.path.join(d, "estudio.ini"), "w").write(ini0 + "abrir = %s\nabrir_boton = Iniciar\nespera_boton = 60\n" % yo)
    open(os.path.join(sider, "sider.ini"), "w").write('lua.module = "Otro.lua"\n')
    res = []; h = threading.Thread(target=lambda: res.append(cmd("abrir"))); h.start(); time.sleep(12)   # en Windows cada pregunta a un puerto cerrado tarda 2 s: el aviso tiene que salir antes de que el juego aparezca
    juego = subprocess.Popen([sys.executable, os.path.join(AQUI, "juego_falso.py"), str(puerto), sider], stdout=subprocess.PIPE)
    juego.stdout.readline(); h.join(); c, o = res[0]
    ver(c == 0 and "TE TOCA A VOS" in o and "Intro/MenuTitle" in o, "abrir con el Switcher: apenas el juego aparece sigue solo", o)
    ver("NO esta en sider.ini (hoy trae 1 modulos)" in o, "al abrir avisa si sider.ini perdio Estudio.lua", o)
    if lanza: lanza.kill(); lanza.wait(); os.remove(yo)
    os.remove(os.path.join(sider, "sider.ini")); open(os.path.join(d, "estudio.ini"), "w").write(ini0)
    try:
        c, o = cmd("estado")
        ver(c == 0 and "Intro/MenuTitle" in o and "3000 de 7000" in o, "estado: pantalla y placa", o)

        falso(sin_pausa=1)   # de aca a "(01/01 b)" se prueba el mando fingido: START dentro del partido tambien va por el mando y queda anotado
        # ---- ensenarle el camino apretando botones, y despues que lo haga solo
        cmd("grabar")
        pasos = ["A", "A", "DER", "A", "A", "A", "A"]
        for b in pasos:
            c, o = cmd("apretar", b); time.sleep(0.9)
        time.sleep(4.0)                       # carga del partido y cinematica del saque
        c, o = cmd("apretar", "START"); time.sleep(0.5)
        c, o = cmd("apretar", "ABAJO", "ABAJO", "A")
        ver("Match/MatchReplay" in o, "apretando botones a mano se llega a la repeticion", o)
        c, o = cmd("apretar", "X")            # ya en la escena: no tiene que quedar en el camino
        c, o = cmd("guardar", "amistoso")
        cam = open(os.path.join(d, "caminos", "amistoso.txt")).read()
        ver(c == 0 and cam.strip().endswith("Match/MatchReplay | FIN") and "Exhibition/ExhibiSideSetting | DER" in cam and " X " not in cam, "el camino anotado queda guardado y se entiende", o + cam)
        falso(nodo="Intro/MenuTitle", reiniciar=1)
        c, o = cmd("ir", "amistoso")
        f = falso()
        ver(c == 0 and f["nodo"] == "Match/MatchReplay", "con el camino guardado llega solo a la repeticion", o)
        ver(f["ciegas"] == 0, "nunca apreto un boton mientras la pantalla cambiaba", str(f))
        falso(nodo="TopMenu/TopMenuNew", reiniciar=1)
        c, o = cmd("ir", "amistoso")
        ver(c == 0 and falso()["nodo"] == "Match/MatchReplay", "si el juego ya esta mas adelante, se engancha desde ahi", o)
        c, o = cmd("ir", "amistoso")
        ver(c == 0 and "Llego" in o and falso()["apretados"] == f["apretados"] + f["saltados"] - 1, "si ya esta en la escena no aprieta nada", o + str(falso()))

        # ---- un cartel que a veces aparece, y una pantalla que nadie espera
        falso(nodo="Intro/MenuTitle", reiniciar=1, aviso=1)
        c, o = cmd("ir", "amistoso", tope=200)
        f = falso()
        ver(c == 1 and "Common/Aviso" in o and "no dice que hacer" in o and f["nodo"] == "Common/Aviso" and os.path.exists(os.path.join(d, "trabado.jpg")), "cartel inesperado: para, lo dice y deja la foto; no aprieta nada ahi", o + str(f))
        open(os.path.join(d, "caminos", "con_cartel.txt"), "w").write(cam.replace("Exhibition/ExhibiSideSetting | DER", "? Common/Aviso | A\nExhibition/ExhibiSideSetting | DER", 1))
        for con in (1, 0):
            falso(nodo="Intro/MenuTitle", reiniciar=1, aviso=con)
            c, o = cmd("ir", "con_cartel")
            ver(c == 0 and falso()["nodo"] == "Match/MatchReplay", "paso opcional: llega %s el cartel" % ("con" if con else "sin"), o)
        falso(nodo="Intro/MenuTitle", reiniciar=1, aviso=0, sorpresa=1)
        c, o = cmd("ir", "amistoso", tope=200)
        f = falso()
        ver(c == 1 and "Common/Raro" in o and f["ciegas"] == 0, "pantalla desconocida: para sin apretar nada", o + str(f))
        falso(sorpresa=0)

        # ---- botones seguidos con la pantalla animando, y una pantalla por la que se pasa dos veces
        open(os.path.join(d, "caminos", "rapido.txt"), "w").write(cam.replace("Exhibition/ExhibiSideSetting | DER | ", "Exhibition/ExhibiSideSetting | DER | 50 ; ", 1))
        falso(nodo="Intro/MenuTitle", reiniciar=1)
        c, o = cmd("ir", "rapido")
        f = falso()
        ver(c == 0 and f["nodo"] == "Match/MatchReplay" and f["ciegas"] == 0, "entre boton y boton espera a que la pantalla termine de moverse", o + str(f) + open(os.path.join(d, "caminos", "rapido.txt")).read())
        open(os.path.join(d, "caminos", "dos_veces.txt"), "w").write("Menu/Lista | A\nMenu/Sub | B\nMenu/Lista | X\nMatch/MatchReplay | FIN\n")
        falso(nodo="Menu/Lista", reiniciar=1)
        c, o = cmd("ir", "dos_veces", tope=200)
        f = falso()
        ver(c == 1 and "mas de una vez" in o and f["apretados"] == 0, "si no se sabe en cual de las dos pasadas esta el juego, no aprieta nada", o + str(f))
        open(os.path.join(d, "caminos", "desde_inicio.txt"), "w").write("Menu/Inicio | A\nMenu/Lista | A\nMenu/Sub | B\nMenu/Lista | X\nMatch/MatchReplay | FIN\n")
        falso(nodo="Menu/Inicio", reiniciar=1)
        c, o = cmd("ir", "desde_inicio", tope=200)
        f = falso()
        ver(c == 0 and f["nodo"] == "Match/MatchReplay" and f["apretados"] == 4 and f["ciegas"] == 0, "empezando antes, pasa dos veces por la misma pantalla y hace lo que toca en cada pasada", o + str(f))
        open(os.path.join(d, "caminos", "ida_vuelta.txt"), "w").write("Menu/Sub | B\nMenu/Lista | A\nMenu/Sub | B\nMenu/Lista | X\nMatch/MatchReplay | FIN\n")
        falso(nodo="Menu/Sub", reiniciar=1)
        c, o = cmd("ir", "ida_vuelta", tope=200)
        ver(c == 1 and "mas de una vez" in o, "lo mismo si empieza en la otra pantalla repetida", o)
        c, o = cmd("campo", "3"); c2, o2 = cmd("pantalla"); cmd("campo", "4"); c3, o3 = cmd("pantalla")
        ver("Menu," in o2 and "Menu/Sub" in o3 and "Textos del nodo" in o2, "se puede elegir cual de los textos del nodo es el nombre de la pantalla", o2 + o3)

        # ---- online y mando que no se lee
        falso(nodo="Intro/MenuTitle", reiniciar=1, modo=30)
        c1, o1 = cmd("ir", "amistoso"); c2, o2 = cmd("cargar", "estadio=3"); c3, o3 = cmd("apretar", "A")
        f = falso()
        ver(c1 == 1 and "online" in o1 and c2 == 1 and "online" in o2 and c3 == 1 and "online" in o3 and f["apretados"] == 0 and not os.path.exists(os.path.join(sider, "estudio", "pedido.txt")), "modo online: no aprieta, no carga, no deja pedido", o1 + o2 + o3)
        falso(modo=8, lee_mando=0)
        c, o = cmd("apretar", "A")
        ver(c == 1 and "no lee el mando" in o, "si el juego no lee el mando lo dice (y no insiste para siempre)", o)
        falso(lee_mando=1)
        c, o = cmd("apretar", "Z")
        ver(c == 1 and "No conozco el boton" in o, "boton mal escrito", o)

        # ---- escena: pedido + camino + comprobacion
        open(os.path.join(d, "escenas", "dia.txt"), "w").write("titulo = Dia de verano\nestadio = 9\nhora = dia\nclima = sol\nestacion = verano\narchivo = edit_idle_loop.gani > %s\narchivo = common\\demo\\no_se_usa.gani > %s\ncamino = amistoso\npausa = si\ncamara = cara 0 0 0.16 0\n" % (mio, otro))
        falso(nodo="Intro/MenuTitle", reiniciar=1)
        c, o = cmd("escena", "dia")
        ped = open(os.path.join(sider, "estudio", "pedido.txt")).read()
        ver(c == 0 and "estadio 9, dia, sol, verano" in o and "El juego cargo tu archivo: edit_idle_loop.gani" in o and "NO pidio este archivo en esta escena: common\\demo\\no_se_usa.gani" in o, "escena: el juego queda en lo pedido y dice que archivo cargo y cual no", o)
        ver(int(ped.split()[2]) > time.time() + 60 and "serie = " in ped, "el pedido se renueva mientras trabaja", ped)
        falso(nodo="Intro/MenuTitle", reiniciar=1, sin_lua=1)
        c, o = cmd("escena", "dia")
        ver(c == 1 and "NO ve la escena pedida" in o and "no aparece Estudio.lua" in o, "si el juego no hizo caso al pedido, lo dice", o)
        falso(sin_lua=0)
        antes = falso()["soltados"]
        c, o = cmd("soltar")
        ver(open(os.path.join(sider, "estudio", "pedido.txt")).read().strip() == "vence = 0" and falso()["soltados"] == antes + 1, "soltar deja el pedido sin efecto y desenchufa el mando fingido", o)
        c, o = cmd("cargar", "archivo=a.gani > %s" % os.path.join(d, "no_esta.gani"))
        c2, o2 = cmd("cargar", "archivo=a.ftex > %s" % mio)
        c3, o3 = cmd("cargar", "estadio=cancha")
        ver(c == 1 and "No encuentro" in o and c2 == 1 and "mismo tipo" in o2 and c3 == 1 and "numero" in o3, "pedidos mal armados: los rechaza antes de mandarlos", o + o2 + o3)

        # ---- lista de pruebas en la escena
        open(os.path.join(d, "pruebas", "luz.txt"), "w").write("cuadros | 8\nsiempre | | x345=1\nefecto | | x100=0.8\nnada | | x200=5\ncurva | | w620=0\notra_camara | cara 60 0 0.16 0 | x200=1\n")
        falso(nodo="Intro/MenuTitle", reiniciar=1)
        c, o = cmd("probar", "luz", "dia", tope=300)
        f = falso()
        res = sorted(x for x in os.listdir(os.path.join(d, "resultados"))); r = os.path.join(d, "resultados", res[-1]) if res else ""
        txt = open(os.path.join(r, "resultados.txt"), encoding="utf-8-sig").read() if r else ""
        ver(c == 0 and "efecto: ACTUA" in txt and "nada: no se nota" in txt and "curva: ACTUA" in txt and "otra_camara: no se nota" in txt, "pruebas: distingue lo que actua de lo que no se nota", o + txt)
        ver("Todo volvio a como estaba" in txt and f["iguales"] and not f["prueba"] and not f["pausa"] and f["curva"], "al terminar todo vuelve a su valor (tambien la curva de color)", str(f) + txt)
        ver("NO quedo igual" not in txt and "casi lisa" not in txt, "sin falsas alarmas en una corrida limpia", txt)
        ver(all(os.path.exists(os.path.join(r, x)) for x in ("hoja_1.jpg", "index.html", "01_efecto.jpg", "00_como_esta_camara1.jpg")) and f["guardados"] == 0, "deja las fotos, la hoja y la pagina; nunca guarda el ini", str(os.listdir(r) if r else ""))
        ver("ms por cuadro" in txt and "Placa 6.80 -> 9.20" in txt, "mide el costo en la placa", txt)
        open(os.path.join(d, "pruebas", "siempre_curva.txt"), "w").write("cuadros | 6\nsiempre | | w620=0\na | cara 0 0 0.16 0 | x100=0.8\nb | | x100=0.8\n")
        c, o = cmd("probar", "siempre_curva", tope=200)
        f = falso()
        fb = [v for k, v in f["libre_en_fotos"].items() if k.endswith("_b")]
        ver(c == 0 and f["curva"] and f["iguales"] and "Todo volvio" in o, "si la lista apaga la curva de color para todas las pruebas, al final vuelve a prender", o + str(f))
        ver(fb == [0.0], "una prueba sin camara, despues de otra con camara, se saca con la camara del juego", str(f["libre_en_fotos"]))

        open(os.path.join(d, "pruebas", "sola.txt"), "w").write("cuadros | 6\nuna | | x100=0.9\n")
        falso(deriva=1)
        c, o = cmd("probar", "sola", tope=200)
        ver(c == 0 and ("se mueve sola" in o or "se movio sola" in o), "si la escena se mueve sola durante la prueba, avisa", o)
        falso(deriva=0)
        open(os.path.join(d, "pruebas", "pega.txt"), "w").write("cuadros | 6\npega | cara 0 0 0.16 0 | x621=1\n")
        c, o = cmd("probar", "pega", tope=200)
        ver(c == 0 and "NO quedo igual" in o and "Todo volvio" in o, "si un efecto queda puesto aunque el valor vuelva, avisa", o)
        # ---- (31/12) pruebas en movimiento: parpadeo, girar, acercar, avanzar / retroceder el tiempo y corte de camara
        falso(reiniciar=1)
        def ultimo():
            res = sorted(os.listdir(os.path.join(d, "resultados"))); r = os.path.join(d, "resultados", res[-1])
            return r, open(os.path.join(r, "resultados.txt"), encoding="utf-8-sig").read()
        def renglon(txt, nombre):
            return next((l for l in txt.splitlines() if l.startswith(nombre + ":")), "")
        open(os.path.join(d, "escenas", "aca.txt"), "w").write("titulo = Donde este el juego\npausa = si\ncamara = cara 0 0 0.16 0\n")
        open(os.path.join(d, "pruebas", "mov.txt"), "w").write("cuadros | 30\nmovimiento | todo | giro=8, zoom=1.3, tiempo=15\nigual | | x200=5\nestela | | x622=1\nhistoria | | x623=1\n")
        c, o = cmd("probar", "mov", "aca", tope=600)
        f = falso(); r, txt = ultimo()
        ver(c == 0 and "En movimiento: igual que como esta" in renglon(txt, "igual") and "al volver al mismo momento queda distinto" in renglon(txt, "igual"), "en movimiento: una prueba que no cambia nada sale igual que como esta, con las 8 medidas", o + txt)
        e = renglon(txt, "estela")
        peor = lambda l: l.split("EMPEORA (")[1].split(")")[0] if "EMPEORA (" in l else ""
        ver("al girar la camara tarda" in peor(e) and "al mover el tiempo tarda" in peor(e) and "queda distinto" not in peor(e) and "no se nota" in e, "en movimiento: un efecto que deja estela al mover la camara o el tiempo se marca aunque quieto no se note", e)
        h = renglon(txt, "historia")
        ver("al volver al mismo momento queda distinto" in peor(h) and "al volver del giro queda distinto" not in peor(h) and "tarda" not in peor(h), "en movimiento: lo que queda distinto despues de avanzar y volver el tiempo se marca (y solo eso)", h)
        mov = os.listdir(os.path.join(r, "mov")) if os.path.isdir(os.path.join(r, "mov")) else []
        ver(abs(f["pos"] - 300) < 0.02 and f["iguales"] and not f["prueba"] and not f["pausa"] and "Todo volvio" in txt, "en movimiento: al terminar la repeticion queda en el mismo momento y todo vuelve", str(f))
        ver(any(x.startswith("00_como_esta_camara1_tiempo_1") for x in mov) and any("estela_giro" in x for x in mov) and not any("_igual_" in x for x in mov) and "(en movimiento empeora)" in open(os.path.join(r, "index.html"), encoding="utf-8").read(), "en movimiento: guarda las fotos de lo que empeora y lo marca en la pagina", str(mov))
        c, o = cmd("probar", "mov", tope=300)
        ver(c == 0 and "necesitan la escena en pausa" in o and "En movimiento" not in ultimo()[1].split("Cada foto")[1], "sin pausa no hace las pruebas en movimiento y lo dice", o)
        open(os.path.join(d, "pruebas", "titila.txt"), "w").write("cuadros | 10\nmovimiento | parpadeo\nquieto | | x200=5\ntitila | | x624=1\n")
        c, o = cmd("probar", "titila", "aca", tope=300)
        r, txt = ultimo()
        ver(c == 0 and "EMPEORA (parpadeo quieto)" in renglon(txt, "titila") and "igual que como esta" in renglon(txt, "quieto"), "parpadeo con todo quieto: lo mide y lo marca", txt)
        open(os.path.join(d, "pruebas", "tiempo.txt"), "w").write("cuadros | 10\nmovimiento | tiempo\nuna | | x200=5\n")
        falso(pos=595)
        c, o = cmd("probar", "tiempo", "aca", tope=300)
        f = falso()
        ver(c == 0 and "no se prueba avanzar" in o and "tiempo=-15" in o and abs(f["pos"] - 595) < 0.02, "si la repeticion se termina para ese lado: lo dice, sigue con lo demas y vuelve al mismo momento", o + str(f))
        falso(pos=300, sin_tiempo=1)
        c, o = cmd("probar", "tiempo", "aca", tope=300)
        ver(c == 0 and "no trae el control del tiempo" in o and "tiempo=-15" not in o, "con una DLL sin control del tiempo: lo dice y sigue con lo demas", o)
        falso(sin_tiempo=0)

        # ---- la imagen original (bypass) y apagar un shader: solo si la placa no esta al tope
        open(os.path.join(d, "pruebas", "orig.txt"), "w").write("cuadros | 8\nnormal | | x100=0.8\noriginal | | bypass=1\nsin_piel | | sin_shader=5ce3ed8702271bc1\n")
        n0 = falso()["alternados"]
        c, o = cmd("probar", "orig", tope=300)
        f = falso(); r, txt = ultimo()
        ver(c == 0 and "original: ACTUA" in txt and "sin_piel: ACTUA" in txt and f["bypass"] == 0 and f["shader_off"] == "" and f["alternados"] == n0 + 4, "imagen original y shader apagado: se prueban y quedan apagados al terminar", txt + str(f))
        falso(fps=9)
        c, o = cmd("probar", "orig", tope=400)
        f = falso(); r, txt = ultimo()
        ver(c == 0 and "normal: ACTUA" in txt and txt.count("SALTEADA") == 2 and "original:" not in txt.split("Cada foto")[1] and f["alternados"] == n0 + 4, "con la placa al tope (9 cuadros por segundo) no alterna la imagen original ni apaga shaders", txt + str(f))
        falso(fps=60, bypass=1)
        c, o = cmd("probar", "sola")
        f = falso()
        ver(c == 1 and "imagen original" in o and not f["prueba"], "si el mod esta en imagen original (bypass) no empieza", o)
        falso(bypass=0)
        open(os.path.join(d, "pruebas", "mal_orig.txt"), "w").write("siempre | | bypass=1\nuna | | x100=1\n")
        open(os.path.join(d, "pruebas", "mal_orig2.txt"), "w").write("una | | bypass=1, sin_shader=5ce3ed8702271bc1\n")
        c, o = cmd("probar", "mal_orig"); c2, o2 = cmd("probar", "mal_orig2")
        ver(c == 1 and "renglon 1" in o and "siempre" in o and c2 == 1 and "una cosa por vez" in o2, "bypass en \"siempre\", o bypass y sin_shader juntos: lo rechaza antes de empezar", o + o2)
        falso(modo=30)
        c, o = cmd("probar", "sola"); c2, o2 = cmd("probar", "sola", "aca")
        f = falso()
        ver(c == 1 and "modo online" in o and c2 == 1 and "modo online" in o2 and not f["prueba"] and not f["pausa"], "en un modo online no corre ninguna lista", o + o2 + str(f))
        falso(modo=8)

        # ---- camaras: cuerpo, y la camara real de la repeticion (baja / alta)
        rep0 = falso()["rep"]
        open(os.path.join(d, "pruebas", "camaras.txt"), "w").write("cuadros | 8\nc1 | cuerpo 0 0 0.3 0 | x100=0.8\nc2 | baja 20 4 | x100=0.8\nc3 | alta 0 200 Messi | x100=0.8\nc4 | | x100=0.8\n")
        c, o = cmd("probar", "camaras", tope=300)
        f = falso(); r, txt = ultimo()
        fc = {k.split("_", 4)[-1]: v for k, v in f["libre_en_fotos"].items() if "_c" in k}
        ver(c == 0 and all(("c%d: ACTUA" % i) in txt for i in (1, 2, 3, 4)) and f["rep"] == rep0 and f["iguales"], "camaras cuerpo, baja y alta: prueban y al terminar la camara de la repeticion queda como la tenia", txt + str(f))
        ver(fc.get("c1") == 1.0 and fc.get("c2") == 0.0 and fc.get("c3") == 0.0 and fc.get("c4") == 0.0, "la camara real de la repeticion se usa sin la camara libre", str(f["libre_en_fotos"]))
        falso(libre=1)   # con SU camara libre prendida de antes: la camara real la apaga, y al terminar tiene que volver prendida
        c, o = cmd("probar", "camaras", tope=300)
        f = falso()
        ver(c == 0 and f["iguales"] and f["rep"] == rep0 and "NO volvieron" not in o, "si tenia su camara libre prendida, despues de usar la camara real vuelve prendida", o + str(f))
        falso(libre=0)
        open(os.path.join(d, "pruebas", "movreal.txt"), "w").write("cuadros | 10\nmovimiento | todo\nuna | alta 0 200 | x200=5\n")
        c, o = cmd("probar", "movreal", "aca", tope=300)
        f = falso(); r, txt = ultimo(); u = renglon(txt, "una")
        ver(c == 0 and "no se prueban giro, zoom ni corte" in txt and "al mover el tiempo tarda" in u and "al girar" not in u and "corte" not in u and f["rep"] == rep0 and abs(f["pos"] - 300) < 0.02, "con la camara real en pausa: solo parpadeo y tiempo, lo dice, y deja camara y momento como estaban", txt + str(f))
        open(os.path.join(d, "pruebas", "cam_mal.txt"), "w").write("una | baja 20 4 nadie | x100=1\n")
        open(os.path.join(d, "pruebas", "cam_mal2.txt"), "w").write("una | bajo 20 4 | x100=1\n")
        c, o = cmd("probar", "cam_mal"); c2, o2 = cmd("probar", "cam_mal2")
        f = falso()
        ver(c == 1 and "no encuentro a ese jugador" in o and c2 == 1 and "No entiendo la camara" in o2 and f["rep"] == rep0 and f["iguales"] and not f["prueba"], "camara real con un jugador que no esta, o camara mal escrita: lo dice y no deja nada tocado", o + o2 + str(f))

        # ---- revisar: que esta puesto y que falta
        c, o = cmd("revisar")
        ver(c == 1 and "FALTA  copiar Estudio.lua" in o, "revisar: dice lo que falta", o)
        os.makedirs(os.path.join(sider, "modules"), exist_ok=True); open(os.path.join(sider, "modules", "Estudio.lua"), "w").write("-- prueba\n")
        open(os.path.join(sider, "sider.ini"), "w").write("[sider]\r\nlua.module = \"otro.lua\"\r\nlua.module = \"Estudio.lua\"\r\n")
        c, o = cmd("revisar")
        ver(c == 1 and "no es el PRIMER" in o, "revisar: avisa si Estudio.lua no es el primer modulo de Sider", o)
        open(os.path.join(sider, "sider.ini"), "w").write("[sider]\r\nlua.module = \"Estudio.lua\"\r\nlua.module = \"otro.lua\"\r\n")
        c, o = cmd("revisar")
        ver(c == 0 and "FALTA" not in o and "control del tiempo" in o and "camara real" in o and "cuadros por segundo" in o, "revisar: con todo puesto no falta nada", o)

        falso(reiniciar=1)
        falso(menu=1)
        c, o = cmd("probar", "sola")
        ver(c == 1 and "menu del mod" in o, "con el menu del mod abierto no empieza", o)
        falso(menu=0, vram=7500)
        c, o = cmd("probar", "sola")
        f = falso()
        ver(c == 1 and "memoria de la placa" in o and f["iguales"] and not f["prueba"], "placa llena: no empieza y no deja nada tocado", o + str(f))
        falso(vram=3000)
        open(os.path.join(d, "pruebas", "fila.txt"), "w").write("una | | x5000=1\n")
        open(os.path.join(d, "escenas", "rara.txt"), "w").write("estdio = 9\nhora = dia\n")
        c, o = cmd("probar", "fila"); c2, o2 = cmd("escena", "rara")
        f = falso()
        ver(c == 1 and "no tiene estas filas" in o and c2 == 1 and "estdio" in o2 and f["iguales"] and not f["prueba"], "una fila que el mod no tiene o una palabra mal escrita en la escena: lo dice antes de tocar nada", o + o2 + str(f))
        open(os.path.join(d, "pruebas", "mala.txt"), "w").write("una | | x100=abc\n")
        open(os.path.join(d, "pruebas", "nadie.txt"), "w").write("una | cara 0 0 0.16 0 nadie | x100=1\n")
        c, o = cmd("probar", "mala"); c2, o2 = cmd("probar", "nadie")
        f = falso()
        ver(c == 1 and "renglon 1" in o and c2 == 1 and "no esta en la cancha" in o2 and f["iguales"] and not f["prueba"], "lista mal escrita o jugador que no esta: lo dice y no deja nada tocado", o + o2 + str(f))

        # ---- mod viejo (sin la parte del Estudio): las pruebas andan igual
        falso(sin_estudio=1); cmd("soltar")
        c, o = cmd("estado"); c2, o2 = cmd("probar", "sola"); c3, o3 = cmd("ir", "amistoso")
        ver(c == 0 and "todavia no trae" in o and c2 == 0 and "una" in o2 and c3 == 1 and "todavia no trae" in o3, "con la DLL de hoy: fotos y pruebas si, llevar el juego solo no (y lo dice)", o + o2 + o3)
        falso(sin_estudio=0)

        # ---- (01/01) carga directa: cambio de flujo + galeria de repeticiones
        fl = os.path.join(d, "flujo"); os.makedirs(os.path.join(fl, "originales", "TopMenu")); os.makedirs(os.path.join(fl, "originales", "Match"))
        ORIG = '{\n\t"events":{\n\t\t"proceed":{\n\t\t\t"to":"TopMenu/TopMenuNew",\n\t\t\t"go":"forward"\n\t\t},\n\t\t"return":{\n\t\t\t"to":"TopMenu/TopMenuNew",\n\t\t\t"go":"backward"\n\t\t},\n\t\t"00_proceed_fade":{\n\t\t\t"to":"TopMenu/TopMenuNew",\n\t\t\t"go":"forward"\n\t\t}\n\t},\n\t"data":{\n\t\t"type":"process",\n\t\t"mark":"home"\n\t}\n}\n'
        open(os.path.join(fl, "originales", "TopMenu", "TopMenu.json"), "w", newline="").write(ORIG)
        open(os.path.join(fl, "nodos.txt"), "w").write("TopMenu/TopMenu\nTopMenu/TopMenuNew\nMatch/MatchDirectReplay\nMatch/MatchIdle\nIntro/MenuTitle\nIntro/ProcSystemDataLoad\nOnline/Lobby/Algo\n")
        CAM = "Intro/MenuTitle | A\nMatch/MatchDirectReplay | A | 2500 | hasta=repeticion veces=2\nMatch/MatchDirectReplay | FIN\n"
        open(os.path.join(d, "caminos", "galeria.txt"), "w").write(CAM)
        ESC = "titulo = Repeticion guardada\nflujo = TopMenu/TopMenu.proceed+00_proceed_fade+return > Match/MatchDirectReplay\ncamino = galeria\n"
        open(os.path.join(d, "escenas", "guardada.txt"), "w").write(ESC)
        ped = os.path.join(sider, "estudio", "pedido.txt")
        falso(nodo="Intro/MenuTitle", reiniciar=1, desvios=0); time.sleep(1.0)
        c, o = cmd("revisar")
        ver("bien   carga directa: lista de pantallas y 1 archivos de flujo originales" in o, "revisar: dice si esta lo de la carga directa", o)
        falso(gal_carga=4.0)   # la repeticion tarda en cargar MAS que la espera del renglon (2,5 s): no tiene que apretar otra vez mientras carga
        c, o = cmd("escena", "guardada"); f = falso(gal_carga=1.5); arm = [x for x in os.listdir(os.path.join(fl, "armado")) if x.endswith(".json")]
        hecho = open(os.path.join(fl, "armado", arm[0]), newline="").read() if arm else ""
        ver(c == 0 and f["nodo"] == "Match/MatchDirectReplay" and f["gal"] == 3 and f["desvios"] == 1 and "repeticion abierta (2 botones)" in o and "Llego" in o and f["ciegas"] == 0 and f["apretados"] + f["saltados"] == 3,
            "carga directa: del titulo a la repeticion guardada sin pasar por los menus", o + str(f))
        ver(len(arm) == 1 and hecho == ORIG.replace('"to":"TopMenu/TopMenuNew"', '"to":"Match/MatchDirectReplay"') and hecho.count("Match/MatchDirectReplay") == 3,
            "el archivo de flujo cambiado es el original con otro destino y nada mas", hecho)
        ver("cambio de flujo sacado" in o and o.index("cambio de flujo sacado") < o.index("repeticion abierta") and open(ped).read().strip() == "vence = 0" and "El juego cargo tu archivo: common\\script\\flow\\topmenu\\topmenu.json" in o,
            "al llegar saca el cambio de flujo y dice que el juego lo tomo", o + open(ped).read())
        cmd("apretar", "B"); time.sleep(0.5); f = falso()
        ver(f["nodo"] == "TopMenu/TopMenuNew" and f["desvios"] == 1, "al salir de la repeticion el juego vuelve al menu de siempre (no entra otra vez solo)", str(f))
        c, o = cmd("escena", "guardada")   # desde el menu principal el camino no sabe seguir: tiene que parar y sacar el cambio igual
        ver(c == 1 and "cambio de flujo sacado" in o and open(ped).read().strip() == "vence = 0", "si el camino se corta, el cambio de flujo se saca igual", o + open(ped).read())
        falso(nodo="Intro/MenuTitle", reiniciar=1, galeria_vacia=1); time.sleep(1.0)
        c, o = cmd("escena", "guardada"); f = falso(galeria_vacia=0)
        ver(c == 1 and "2 veces y no aparecio la repeticion" in o and open(ped).read().strip() == "vence = 0" and f["apretados"] + f["saltados"] == 3, "galeria sin repeticiones: aprieta lo justo, para y lo dice", o + str(f))
        # la repeticion abierta le cambia el nombre a la pantalla: igual tiene que darse cuenta de que llego
        falso(nodo="Intro/MenuTitle", reiniciar=1, gal_cambia=1); time.sleep(1.0)
        c, o = cmd("escena", "guardada"); f = falso(gal_cambia=0)
        ver(c == 0 and "Llego: Match/GaleriaViendo" in o and f["ciegas"] == 0 and f["apretados"] + f["saltados"] == 3, "si al abrirse la repeticion cambia el nombre de la pantalla, igual llega (y no aprieta de mas)", o + str(f))
        # pedido mezclado: cambio de flujo + un archivo comun. Al sacar el flujo, lo demas sigue con otro numero de serie
        open(os.path.join(d, "escenas", "mezcla.txt"), "w").write(ESC + "archivo = edit_idle_loop.gani > %s\n" % os.path.join(d, "algo.gani"))
        open(os.path.join(d, "algo.gani"), "w").write("x")
        falso(nodo="Intro/MenuTitle", reiniciar=1); time.sleep(1.0)
        c, o = cmd("escena", "mezcla"); t = open(ped).read()
        ver(c == 0 and "script\\flow" not in t and "edit_idle_loop.gani > " in t and "serie = " in t and "cambio de flujo sacado" in o and "El juego cargo tu archivo: common\\script\\flow\\topmenu\\topmenu.json" in o,
            "pedido con flujo y otro archivo: se saca solo el flujo, lo demas sigue, y se sabe que el juego lo tomo", o + t)
        cmd("soltar")
        # un cambio de flujo que quedo de un Estudio que se cerro mal: el proximo NO lo renueva, lo saca
        viejo = "vence = %d\r\nserie = 5\r\narchivo = common\\script\\flow\\topmenu\\topmenu.json > %s\r\n"
        open(ped, "w", newline="").write(viejo % (time.time() + 60, os.path.join(fl, "armado", arm[0]) if arm else "x"))
        falso(nodo="TopMenu/TopMenuNew", reiniciar=1); time.sleep(1.0); c, o = cmd("apretar", "ARRIBA")
        ver(open(ped).read().strip() == "vence = 0" and "no era de esta corrida" in o, "un cambio de flujo huerfano (Estudio cerrado mal): no se renueva, se saca", o + open(ped).read())
        open(ped, "w", newline="").write(viejo % (time.time() - 500, "x")); t0 = open(ped).read(); cmd("apretar", "ARRIBA")
        ver(open(ped).read() == t0, "un pedido ya vencido no se revive", open(ped).read())
        c, o = cmd("cargar", "flujo=TopMenu/TopMenu.proceed > Match/MatchDirectReplay")
        ver(c == 1 and "solo se puede pedir dentro de una escena" in o and open(ped).read() == t0, "cargar suelto no acepta un cambio de flujo", o)
        c, o = cmd("cargar", "archivo=common\\script\\flow\\topmenu\\topmenu.json > " + os.path.join(fl, "originales", "TopMenu", "TopMenu.json"))
        ver(c == 1 and "no se cambian con" in o and open(ped).read() == t0, "un archivo de flujo no entra por la puerta de \"archivo\"", o)
        os.remove(ped); n_arm = len(os.listdir(os.path.join(fl, "armado")))
        falso(nodo="Intro/MenuTitle", reiniciar=1); time.sleep(1.0); malos = []
        for que, como in (("flujo = TopMenu/TopMenu.proceed > Match/NoExiste", "no esta en la lista de pantallas"), ("flujo = TopMenu/TopMenu.no_hay > Match/MatchDirectReplay", "no tiene el evento"),
                          ("flujo = TopMenu/TopMenu.proceed > Online/Lobby/Algo", "online"), ("flujo = Intro/MenuTitle.proceed > TopMenu/TopMenu", "no se saltean"),
                          ("flujo = Match/MatchIdle.03_match_replay > TopMenu/TopMenu", "Falta el original"), ("flujo = TopMenu/TopMenu > Match/MatchDirectReplay", "se pide asi"),
                          ("flujo = topmenu/topmenu.proceed > Match/MatchDirectReplay", "con sus mayusculas"), ("flujo = intro/menutitle.proceed > TopMenu/TopMenu", "no se saltean"),
                          ("flujo = Intro/ProcSystemDataLoad.proceed > TopMenu/TopMenu", "no se saltean"), ("flujo = TopMenu/TopMenu.proceed+proceed > Match/MatchDirectReplay", "dos veces"),
                          ("flujo = TopMenu/TopMenu.proceed > Match/MatchDirectReplay\nflujo = TopMenu/TopMenu.proceed > TopMenu/TopMenuNew", "pedido dos veces")):
            open(os.path.join(d, "escenas", "mala.txt"), "w").write("%s\ncamino = galeria\n" % que)
            c, o = cmd("escena", "mala"); malos.append((c, como in o, o))
        f = falso()
        ver(all(c == 1 and si for c, si, _ in malos) and f["nodo"] == "Intro/MenuTitle" and f["apretados"] == 0 and not os.path.exists(ped) and len(os.listdir(os.path.join(fl, "armado"))) == n_arm,
            "cambios de flujo mal pedidos (destino o evento que no existe, online, titulo y cargas del arranque, sin original, mal escrito, minusculas, repetidos): los rechaza sin escribir nada", "\n".join(str(x) for x in malos))
        open(os.path.join(d, "escenas", "sin_camino.txt"), "w").write("flujo = TopMenu/TopMenu.proceed > Match/MatchDirectReplay\n")
        c, o = cmd("escena", "sin_camino")
        ver(c == 1 and "necesita su camino" in o, "una escena con cambio de flujo y sin camino no se acepta", o)
        falso(nodo="Match/MatchReplay", reiniciar=1, seq=0); c, o = cmd("estado"); falso(nodo="Intro/MenuTitle", reiniciar=1)
        ver(c == 0 and "el juego no informa la pantalla aca" in o and "cargando" not in o, "dentro de la repeticion, si el juego no informa la pantalla, lo dice (y no dice cargando)", o)

        # ---- (01/01) tomas fijas: la misma vista, el mismo momento, y decir si la imagen cambio
        td = os.path.join(d, "tomas", "t1"); ini = os.path.join(d, "estudio.ini")
        open(ini, "a").write("sesion_fija = uno\n")
        falso(nodo="Match/MatchReplay", reiniciar=1, mancha=0, titila=0); time.sleep(0.5)
        c, o = cmd("toma", "guardar", "t1", "cara", "0", "0", "0.16", "0"); f = falso()
        ficha = open(os.path.join(td, "toma.txt")).read() if os.path.exists(os.path.join(td, "toma.txt")) else ""
        ver(c == 0 and os.path.exists(os.path.join(td, "base.jpg")) and "momento = 300" in ficha and "camara = cara 0 0 0.16 0" in ficha and "sesion = uno" in ficha and f["iguales"] and not f["prueba"] and not f["pausa"] and abs(f["pos"] - 300) < 0.05,
            "toma fija: guarda la foto, el momento y la camara, y deja todo como estaba", o + ficha + str(f))
        c, o = cmd("toma", "comparar", "t1")
        ver(c == 0 and "Toma t1: IGUAL" in o and "IGUAL que la referencia" in o, "toma fija sin cambios: IGUAL", o)
        falso(pos=340.0)
        c, o = cmd("toma", "comparar", "t1"); f = falso()
        ver(c == 0 and "Toma t1: IGUAL" in o and abs(f["pos"] - 340) < 0.05 and f["iguales"] and not f["prueba"] and not f["pausa"], "toma fija: vuelve al momento guardado para comparar y despues deja la repeticion donde estaba", o + str(f))
        falso(pos=40.0)   # mas lejos que lo que el mod mueve de una vez (120 cuadros): va por tramos
        c, o = cmd("toma", "comparar", "t1"); f = falso()
        ver(c == 0 and "Toma t1: IGUAL" in o and abs(f["pos"] - 40) < 0.05, "toma fija: llega a un momento lejano por tramos y vuelve", o + str(f))
        falso(pos=300.0, mancha=1)
        c, o = cmd("toma", "comparar", "t1"); donde = re.search(r"lo mas fuerte a (\d+) % del ancho y (\d+) % del alto", o)
        ver(c == 3 and "Toma t1: CAMBIO EN UNA ZONA" in o and donde and 5 <= int(donde.group(1)) <= 10 and 10 <= int(donde.group(2)) <= 16 and os.path.getsize(os.path.join(td, "dif.jpg")) > 1000 and os.path.exists(os.path.join(d, "tomas", "index.html")),
            "toma fija: un cambio chico en un rincon lo encuentra y dice donde", o)
        falso(titila=1)   # algo parpadea en otro rincon: no tiene que tapar el cambio chico
        c, o = cmd("toma", "comparar", "t1"); donde = re.search(r"lo mas fuerte a (\d+) % del ancho y (\d+) % del alto", o)
        ver(c == 3 and "CAMBIO EN UNA ZONA" in o and donde and int(donde.group(1)) <= 10 and "parpadean solas" in o, "toma fija: una zona que parpadea sola no tapa un cambio en otro lado", o)
        falso(mancha=0)
        c, o = cmd("toma", "comparar", "t1")
        ver(c == 0 and "Toma t1: IGUAL" in o and "parpadean solas" in o, "toma fija: lo que parpadea solo no se cuenta como cambio, y se dice", o)
        falso(titila=0, curva=0)
        c, o = cmd("toma", "comparar", "todas")
        ver(c == 3 and "Toma t1: CAMBIO." in o and "1 de 1 tomas NO quedaron iguales" in o, "toma fija: un cambio de toda la imagen lo marca como CAMBIO", o)
        falso(nodo="Match/MatchReplay", reiniciar=1); time.sleep(0.5); b0 = open(os.path.join(td, "base.jpg"), "rb").read()
        c, o = cmd("toma", "guardar", "t1", "cara", "25", "0", "0.16", "0")
        ver(c == 0 and "base_anterior.jpg" in o and open(os.path.join(td, "base_anterior.jpg"), "rb").read() == b0, "guardar encima de una toma deja la anterior al lado", o)
        c, o = cmd("toma", "guardar", "t2"); c2, o2 = cmd("toma", "comparar", "t2"); falso(rep_objetivo=3); c3, o3 = cmd("toma", "comparar", "t2"); falso(rep_objetivo=10)
        ver(c == 0 and c2 == 0 and "Toma t2: IGUAL" in o2 and c3 == 3 and "la camara del juego no es la de la toma" in o3, "toma con la camara del juego: si despues el juego tiene otra camara, no compara y lo dice", o + o2 + o3)
        c, o = cmd("toma", "guardar", "t3", "alta", "0", "130")
        ver(c == 1 and "baja / alta" in o and not os.path.exists(os.path.join(d, "tomas", "t3")), "toma con camara real (baja / alta): no se acepta, no encuadra en pausa", o)
        open(ini, "a").write("sesion_fija = dos\n")
        c, o = cmd("toma", "comparar", "todas"); open(ini, "a").write("sesion_fija = uno\n")
        ver(c == 3 and o.count("el juego se cerro y se abrio de nuevo") == 2 and "IGUAL" not in o.replace("iguales", ""), "toma de otra vez que se abrio el juego: no compara (el momento ya no vale) y lo dice", o)
        c, o = cmd("toma", "comparar", "no_hay")
        ver(c == 1 and "no hay con que comparar" in o, "comparar una toma que no existe: lo dice (no inventa un IGUAL)", o)
        falso(nodo="TopMenu/TopMenuNew", reiniciar=1); time.sleep(0.5)
        c, o = cmd("toma", "comparar", "t1"); f = falso()
        ver(c == 1 and "necesita una repeticion abierta" in o and f["iguales"] and not f["prueba"], "toma fija sin repeticion abierta: lo dice y no toca nada", o + str(f))
        c, o = cmd("tomas")
        ver(c == 0 and o.split() == ["t1", "t2"], "lista de tomas fijas", o)

        # ---- (01/01 b) partido directo: el mod pone los equipos, Sider dos pantallas cambiadas, y la pantalla de carga encima
        falso(sin_pausa=0)
        os.makedirs(os.path.join(fl, "originales", "Exhibition"), exist_ok=True)
        open(os.path.join(fl, "originales", "Exhibition", "ExhibiFlowInit.json"), "w", newline="").write('{\n\t"events":{\n\t\t"proceed":{\n\t\t\t"to":"Exhibition/ExhibiSideSetting",\n\t\t\t"go":"forward"\n\t\t}\n\t},\n\t"data":{\n\t\t"type":"process"\n\t}\n}\n')
        open(os.path.join(fl, "nodos.txt"), "a").write("Exhibition/ExhibiFlowInit\nExhibition/ExhibiChangeCompeDesignKind\nExhibition/ExhibiSideSetting\n")
        os.makedirs(os.path.join(fl, "originales", "MatchMenuSub"), exist_ok=True)
        open(os.path.join(fl, "nodos.txt"), "a").write("MatchMenuSub/MatchMenuEnd\nExhibition/ExhibiMatchMenu\nExhibition/ExhibiFlowEnd\n")
        ori = [os.path.join(fl, "originales", *x) for x in (("Exhibition", "ExhibiChangeCompeDesignKind.json"), ("MatchMenuSub", "MatchMenuEnd.json"))]
        def originales(si):
            for f, ev in zip(ori, (dict(proceed="Exhibition/ExhibiMatchMenu"), {"01_kickoff_MatchTrainingMatchMenu": "Match/MatchTrainingSetting", "02_kickoff_ExhibiMatchMenu": "Exhibition/ExhibiMatchInit", "03_kickoff_LobbyMatchMenu": "Match/MatchSetup"})):
                if si: open(f, "w").write(json.dumps(dict(events={k: dict(to=v, go="forward") for k, v in ev.items()}, data=dict(type="process")), indent=1, separators=(",", ":")))
                elif os.path.exists(f): os.remove(f)
        originales(1); CAMP = open(os.path.join(AQUI, "..", "ejemplo", "caminos", "partido_directo.txt"), encoding="utf-8").read()   # el camino que se entrega, no uno de mentira
        open(os.path.join(d, "caminos", "partido_directo.txt"), "w").write(CAMP)
        open(os.path.join(d, "escenas", "p1.txt"), "w").write("titulo = Partido directo\npartido = 101 102\nestadio = 9\nhora = dia\n")
        falso(nodo="Intro/MenuTitle", reiniciar=1, desvios=0, telones=0, fotos_telon=0, armados=0, idle_carga=3); time.sleep(1.0)   # como en el juego: 3 s con MatchIdle puesto y el partido sin correr
        c, o = cmd("revisar")
        ver("bien   partido directo sin menus y pantalla de carga" in o, "revisar: dice si la DLL trae el partido directo", o)
        c, o = cmd("escena", "p1"); f = falso(idle_carga=0); t = open(ped).read()
        ver(c == 0 and f["equipos"] == [101, 102] and not f["cerrado"] and f["nodo"].startswith("Match/") and f["apretados"] == 0 and f["saltados"] == 1 and "estadio 9, dia" in o and not any("ExhibiMatchMenu" in x[1] for x in f["rastro"])
            and [f["esc_ped"][k] for k in ("directo", "estadio", "hora", "clima", "estacion", "lado", "mando")] == [1, 9, 0, -1, -1, 1, -1],
            "partido directo: del titulo al partido con los equipos pedidos, sin un solo boton y sin que el juego abra la pantalla previa", o + str(f))
        ver("el mod puso el partido: local 101, visita 102" in o and "entra directo al partido, sin la pantalla previa (estadio 9)" in o and o.index("el mod puso el partido") < o.index("partido cargado") and "cambio de flujo sacado" in o
            and o.index("cambio de flujo sacado") < o.index("partido cargado") and "script\\flow" not in t and "estadio = 9" in t
            and "El juego cargo tu archivo: common\\script\\flow\\topmenu\\topmenu.json" in o and "El juego cargo tu archivo: common\\script\\flow\\exhibition\\exhibiflowinit.json" in o,
            "partido directo: cuenta lo que hizo, saca el cambio de flujo antes de que cargue el partido y lo demas del pedido sigue", o + t)
        ver(f["telones"] >= 1 and f["telon"] == 0 and f["esc_estado"] == "puesto", "pantalla de carga: se pone mientras llega y se saca al terminar", str(f))
        ver(c == 0 and "el juego no esta listo" not in o and "Llego" in o and "el juego esta cargando el partido" in o and "Escena: partido" in o and "partido cargado" in o, "partido directo: dice que el partido esta cargado", o)
        # desde el menu principal, con el juego que al principio no acepta el pedido, y sin pedir estadio (va el del local)
        open(os.path.join(d, "escenas", "p5.txt"), "w").write("partido = 101 103 minutos=3\nestadio = local\nclima = lluvia\n")
        falso(nodo="TopMenu/TopMenuNew", reiniciar=1, no_dibuja=2); time.sleep(1.0); c, o = cmd("escena", "p5"); f = falso()
        ver(c == 0 and f["equipos"] == [101, 103] and f["apretados"] == 0 and f["saltados"] == 1 and "espero y vuelvo a probar" in o and "menu principal: pasado por el mod" in o and [f["esc_ped"][k] for k in ("estadio", "clima", "minutos")] == [0, 1, 3] and "estadio =" not in open(ped).read(),
            "partido directo desde el menu principal: si el juego no esta listo reintenta, y sin estadio va el del local", o + str(f))
        c, o = cmd("escena", "p5"); ver(c == 1 and "Ya hay un partido cargado" in o and "salir" in o, "con un partido abierto dice como salir", o)
        time.sleep(1.5); falso(pausa_no=1); c, o = cmd("salir"); f = falso()
        ver(c == 0 and f["nodo"] == "TopMenu/TopMenuNew" and "en el menu principal" in o and f["apretados"] == 0 and f["saltados"] == 3, "orden \"salir\": pausa el partido por codigo (aunque la primera vez no la tome) y vuelve al menu principal, sin mando", o + str(f))
        falso(nodo="Match/MatchIdle", reiniciar=1, modo=8); time.sleep(1.0); c, o = cmd("apretar", "START"); f = falso()
        ver(c == 0 and f["nodo"] == "Match/MatchPause" and f["apretados"] == 0, "START dentro del partido: la pausa va por codigo, sin mando", o + str(f))
        falso(nodo="Match/MatchIdle", reiniciar=1, modo=8, sin_pausa=1); time.sleep(1.0); c, o = cmd("salir"); f = falso(sin_pausa=0)
        ver(c == 0 and f["nodo"] == "TopMenu/TopMenuNew" and f["apretados"] >= 1 and f["saltados"] == 1, "\"salir\" con la DLL anterior (sin pausa por codigo): START con el mando fingido", o + str(f))
        c, o = cmd("salir"); ver(c == 1 and "No hay un partido abierto" in o, "\"salir\" sin partido: lo dice y no aprieta", o)
        c, o = cmd("escena", "p5"); f = falso(); ver(c == 0 and f["equipos"] == [101, 103], "despues de salir se puede cargar otro partido", o + str(f))
        # lo que puede fallar sin la pantalla previa: cada caso sigue por el camino de siempre, o vuelve al menu y lo dice
        for que, extra, dice, previa in (("la DLL no puede", dict(dir_falla=1), "pasa por la pantalla previa", 1), ("algo no se pudo preparar", dict(dir_falla=2), "sigue por ella", 1), ("faltan los originales", dict(dir_falla=0), "faltan dos originales", 1)):
            if "originales" in que: originales(0)
            falso(nodo="Intro/MenuTitle", reiniciar=1, **extra); time.sleep(1.0); c, o = cmd("escena", "p1"); f = falso(dir_falla=0); originales(1)
            ver(c == 0 and dice in o and f["equipos"] == [101, 102] and f["apretados"] == 0 and f["saltados"] == 2 and not f["cerrado"] and f["sin_armar"] == 0 and any("ExhibiMatchMenu" in x[1] for x in f["rastro"]) and "saque inicial: pasado por el mod" in o,
                "partido directo cuando %s: sigue por la pantalla previa" % que, o + str(f))
        falso(nodo="Intro/MenuTitle", reiniciar=1, dir_falla=3); time.sleep(1.0); c, o = cmd("escena", "p1"); time.sleep(5.5); f = falso(dir_falla=0)
        ver(c == 1 and "no tiene uniformes" in o and "vuelve solo al menu principal" in o and f["nodo"] == "TopMenu/TopMenuNew" and not f["cerrado"] and f["sin_armar"] == 0 and f["telon"] == 0, "partido que no se puede jugar: lo dice y el juego queda en el menu principal", o + str(f))
        falso(nodo="Intro/MenuTitle", reiniciar=1, gancho_falla=1, tema=3.0); time.sleep(1.0); c, o = cmd("escena", "p1"); time.sleep(6.0); f = falso(gancho_falla=0, tema=0.4)
        ver(c == 1 and "la base de equipos no esta cargada" in o and "vuelve solo al menu principal" in o and not f["cerrado"] and f["sin_armar"] == 0 and f["nodo"] == "TopMenu/TopMenuNew" and not any(x[1].startswith("Match/") for x in f["rastro"]),
            "si el mod no puede poner los equipos, el cambio de flujo recien se saca cuando la salida de vuelta al menu ya esta tomada", o + str(f))
        # "salir" nunca abandona otra cosa que un amistoso, ni aprieta en una pantalla que no es la del partido corriendo
        falso(nodo="Match/MatchIdle", reiniciar=1, modo=3); c, o = cmd("salir"); falso(modo=8, nodo="Match/MatchHalfTime"); c2, o2 = cmd("salir"); f = falso()
        ver(c == 1 and "no es un amistoso" in o and c2 == 1 and "No aprieto nada" in o2 and f["apretados"] == 0 and f["saltados"] == 0, "\"salir\" en otro modo o en otra pantalla del partido: no toca nada", o + o2 + str(f))
        # despues de un partido, la DLL anterior sigue diciendo "partido" en el menu
        falso(nodo="TopMenu/TopMenuNew", reiniciar=1, pegajoso=1, vieja=1); c, o = cmd("salir"); c2, o2 = cmd("escena", "p1"); f = falso(pegajoso=0, vieja=0)
        ver(c == 1 and "No hay un partido abierto" in o and c2 == 1 and "falla de la DLL instalada" in o2 and f["apretados"] == 0, "DLL anterior despues de un partido: no le cree que hay uno en el menu, y dice que hay que reabrir el juego", o + o2 + str(f))
        # lluvia con el estadio del local: 101 juega en el 9; 103 en el 63, que no tiene luz de lluvia
        open(os.path.join(d, "escenas", "p6.txt"), "w").write("partido = 103 101\nclima = lluvia\n"); falso(nodo="Intro/MenuTitle", reiniciar=1); c, o = cmd("escena", "p6"); f = falso()
        ver(c == 1 and "(63) no tiene luz de lluvia" in o and f["saltados"] == 0 and f["esc_estado"] == "nada", "lluvia con un local cuyo estadio no tiene luz de lluvia: lo rechaza", o + str(f))
        # estadios.txt: un numero que el juego tiene en su lista pero sin modelo cargaria el partido sin estadio
        open(os.path.join(d, "estadios.txt"), "w").write("; con modelo\n002 005 061\n"); falso(nodo="Intro/MenuTitle", reiniciar=1); c, o = cmd("escena", "p1"); f = falso(); os.remove(os.path.join(d, "estadios.txt"))
        ver(c == 1 and "El estadio 9 no tiene modelo" in o and "2 5 61" in o and f["armados"] >= 1 and f["esc_estado"] == "nada" and f["saltados"] == 0, "estadio sin modelo en esta instalacion: no lo carga y dice cuales hay", o + str(f))
        # la DLL de la tanda 1 (la que esta puesta hoy): todo como antes, con el mando
        falso(nodo="Intro/MenuTitle", reiniciar=1, vieja=1); time.sleep(1.0); c, o = cmd("escena", "p1"); f = falso()
        ver(c == 0 and f["equipos"] == [101, 102] and f["apretados"] == 2 and f["ciegas"] == 0 and f["saltados"] == 0 and f["esc_ped"]["mando"] == 0 and "falta la DLL nueva" in o, "con la DLL anterior sigue andando como antes", o + str(f))
        falso(nodo="TopMenu/TopMenuNew", reiniciar=1); time.sleep(1.0); c, o = cmd("escena", "p1"); f = falso(vieja=0)
        ver(c == 1 and "no sabe salir sola del menu principal" in o and f["apretados"] == 0 and "script\\flow" not in open(ped).read(), "con la DLL anterior y el juego en el menu principal: lo dice y no aprieta nada", o + str(f))
        # el mod no puede pasar el titulo por codigo: se aprieta el boton de siempre
        falso(nodo="Intro/MenuTitle", reiniciar=1, salto_no=1); time.sleep(1.0); c, o = cmd("escena", "p1"); f = falso(salto_no=0)
        ver(c == 0 and f["apretados"] == 1 and "no pudo pasar esta pantalla" in o and f["equipos"] == [101, 102], "si el salto del titulo no sale, aprieta el boton", o + str(f))
        ver(f["sin_armar"] == 0, "el juego nunca tomo las pantallas cambiadas sin el mod esperando", str(f))
        ver("carga 0.3 s: etapa 11.0  ESTADIO" in o and "estadio 9 creado" in o and "jugador local" not in o and "Etapas de la carga (" in o and "pantalla de carga 0.3 s, ESTADIO 0.5 s" in o and o.index("etapa 11.0") < o.index("partido cargado")
            and f["telon_txt"].startswith("Cargando el partido: "), "la carga se cuenta por etapas con su tiempo, y la pantalla de carga dice en cual va", o + str(f))
        c, o = cmd("juego"); c2, o2 = cmd("estado")
        ver(c == 0 and "Carga: partido en juego" in o and "Estadio: 9, dia, sol, a la vista" in o and "jugadores 22 de 22, estadio 40 de 40" in o and "Lo que mas tardo en cargar: estadio 2.4 s, jugadores 0.3 s" in o and "luces" not in o and "5.25 ms de placa por cuadro  (GEOMETRY 2.10, LIGHTING 1.50)" in o
            and "      sombra" in o and "Ultima carga, paso a paso" in o and "Juego: partido en juego. 5.25 ms de placa" in o2, "orden \"juego\": etapa, estadio, listas de carga, ms de placa por etapa y la ultima carga", o + o2)
        open(os.path.join(d, "escenas", "p2.txt"), "w").write("partido = 555 102 juega=visita\n")
        falso(nodo="Intro/MenuTitle", reiniciar=1, tema=0.01); time.sleep(1.0)   # la pantalla donde actua el mod dura un instante: solo se ve en el rastro
        c, o = cmd("escena", "p2"); f = falso(tema=0.4)
        ver(c == 0 and f["equipos"] == [101, 102] and not f["cerrado"] and "OJO: un equipo pedido no existe" in o and f["esc_ped"]["lado"] == 2 and f["sin_armar"] == 0 and "cambio de flujo sacado" in o and open(ped).read().strip() == "vence = 0",
            "partido con un equipo que no existe: el mod usa otro, lo dice, y el juego no se cierra", o + str(f))
        t0 = open(ped).read(); a0 = falso()
        falso(sin_escena=1); c, o = cmd("juego"); c2, o2 = cmd("estado"); falso(sin_escena=0)
        ver(c == 1 and "falta la DLL nueva" in o and c2 == 0 and "Juego:" not in o2, "con una DLL que no informa que hace el juego: lo dice, y el estado sale igual", o + o2)
        for que, nodo, extra, dice in (("DLL sin el partido directo", "Intro/MenuTitle", dict(sin_escena=1), "no trae el partido directo"), ("con un partido ya cargado", "Match/MatchIdle", {}, "Ya hay un partido cargado"),
                                       ("en un modo online", "Intro/MenuTitle", dict(modo=30), "online")):
            falso(nodo=nodo, reiniciar=1, **extra); a0 = falso(); c, o = cmd("escena", "p1"); f = falso(sin_escena=0, modo=8)
            ver(c == 1 and dice in o and f["apretados"] == a0["apretados"] and f["desvios"] == a0["desvios"] and "script\\flow" not in open(ped).read() and f["telon"] == 0 and not f["cerrado"],
                "partido directo %s: lo dice y no cambia el flujo ni aprieta nada" % que, o + str(f))
        # el mod suelta el pedido (vencio, fallo): el programa saca el cambio de flujo ANTES de apretar nada, asi el juego nunca llega sin equipos
        falso(nodo="Intro/MenuTitle", reiniciar=1, suelta_solo=1); a0 = falso(); c, o = cmd("escena", "p1"); f = falso(suelta_solo=0)
        ver(c == 1 and "El mod solto el partido" in o and f["sin_armar"] == 0 and f["apretados"] == a0["apretados"] and "script\\flow" not in open(ped).read() and f["telon"] == 0 and not f["cerrado"] and f["nodo"] == "Intro/MenuTitle",
            "si el mod deja de esperar, el programa saca el cambio de flujo y no aprieta nada (el juego nunca llega sin equipos)", o + str(f))
        # camino que no sabe que hacer en la pantalla previa: para, saca la pantalla de carga antes de la foto, y el juego queda sano
        open(os.path.join(d, "caminos", "corto.txt"), "w").write("Intro/MenuTitle | A\nTopMenu/TopMenu | ESPERAR\nMatch/MatchIdle | FIN\n")
        open(os.path.join(d, "escenas", "p3.txt"), "w").write("partido = 101 103\ncamino = corto\n")
        falso(nodo="Intro/MenuTitle", reiniciar=1, fotos_telon=0, dir_falla=2); time.sleep(1.0); c, o = cmd("escena", "p3", tope=200); f = falso(dir_falla=0)
        ver(c == 1 and "Exhibition/ExhibiMatchMenu" in o and "no dice que hacer" in o and f["fotos_telon"] == 0 and f["telon"] == 0 and f["equipos"] == [101, 103] and not f["cerrado"] and "script\\flow" not in open(ped).read(),
            "partido directo trabado en la pantalla previa: para, la foto sale sin la pantalla de carga, flujo sacado y equipos puestos", o + str(f))
        # cortado ANTES de que el juego pase por las pantallas cambiadas (el camino no sabe que hacer en el titulo): el mod sigue armado hasta que Sider
        # ya vio que el cambio se saco (tarda hasta un segundo); desarmarlo antes deja un rato el flujo cambiado sin nadie que ponga los equipos
        open(os.path.join(d, "caminos", "nada.txt"), "w").write("Match/MatchIdle | FIN\n")
        open(os.path.join(d, "escenas", "p4.txt"), "w").write("partido = 101 103\ncamino = nada\n")
        falso(nodo="Intro/MenuTitle", reiniciar=1, soltar_edad=99); time.sleep(1.0); c, o = cmd("escena", "p4", tope=200); f = falso()
        ver(c == 1 and 2.0 <= f["soltar_edad"] < 30 and f["esc_estado"] == "nada" and f["sin_armar"] == 0 and "script\\flow" not in open(ped).read(),
            "partido cortado antes de llegar: primero se saca el cambio de flujo y el mod se desarma recien 2 segundos despues", o + str(f))
        # la pantalla previa a un partido que abrio otro (no la armo el Estudio): no se aprieta el saque
        falso(reiniciar=1); falso(a_mano=1, nodo="Exhibition/ExhibiMatchMenu"); time.sleep(1.0); a0 = falso(); c, o = cmd("escena", "p1", tope=200); f = falso()
        ver(c == 1 and "no armo el Estudio" in o and f["apretados"] == a0["apretados"] and f["nodo"] == "Exhibition/ExhibiMatchMenu" and f["equipos"] == [7, 8] and "script\\flow" not in open(ped).read(),
            "pantalla previa de un partido armado a mano: el Estudio no aprieta el saque ni lo da por suyo", o + str(f))
        malos = []
        for que, como in (("partido = 101", "Un partido se pide asi"), ("partido = 101 101", "tienen que ser distintos"), ("partido = 101 102 juega=todos", "no entiendo"), ("partido = 101 102\nflujo = TopMenu/TopMenu.proceed > Match/MatchDirectReplay", "no lleva"),
                          ("partido = 101 102\nestadio = 50\nclima = lluvia", "luz de lluvia"), ("partido = 101 102\ntelon = quizas", "si o no")):
            open(os.path.join(d, "escenas", "mala.txt"), "w").write(que + "\n"); falso(nodo="Intro/MenuTitle", reiniciar=1); a0 = falso(); c, o = cmd("escena", "mala"); f = falso()
            if not (c == 1 and como in o and f["apretados"] == a0["apretados"] and f["armados"] == a0["armados"]): malos.append(que + " -> " + o)
        ver(not malos, "partidos mal pedidos (sin visita, palabra rara, con flujo propio, lluvia en un estadio sin luz de lluvia, telon mal): los rechaza sin tocar nada", "\n".join(malos))
        malos = []
        for que, como in (("Exhibition/ExhibiMatchMenu | A | 3000 | hasta=final", "hasta=repeticion"), ("Exhibition/ExhibiMatchMenu | A | 3000 | hasta=partido espera=2", "espera=S"), ("Exhibition/ExhibiMatchMenu | A | 3000 | espera=20", "solo van junto")):
            open(os.path.join(d, "caminos", "malo.txt"), "w").write(que + "\nExhibition/ExhibiMatchMenu | FIN\n"); c, o = cmd("ir", "malo")
            if not (c == 1 and como in o): malos.append(que + " -> " + o)
        ver(not malos, "caminos mal escritos en la cuarta columna: lo dice", "\n".join(malos))
        falso(nodo="Intro/MenuTitle", reiniciar=1); time.sleep(1.0)
        c, o = cmd("partido", "103", "101", "estadio=9", "juega=local"); f = falso()
        ver(c == 0 and f["equipos"] == [103, 101] and f["esc_ped"]["lado"] == 1 and "estadio 9" in o and not f["cerrado"], "orden \"partido LOCAL VISITA\": arma la escena sin archivo", o + str(f))
        c, o = cmd("equipos")
        ver(c == 0 and "4 equipos" in o and "2000/9" in o, "lista de equipos del juego", o)
        c, o = cmd("telon", "Cambiando", "texturas"); f = falso(); c2, o2 = cmd("telon", "no"); f2 = falso()
        ver(c == 0 and f["telon"] == 1 and f["telon_txt"] == "Cambiando texturas" and c2 == 0 and f2["telon"] == 0, "pantalla de carga a pedido: se pone con su texto y se saca", o + o2 + str(f))
        # lo viejo sigue igual con la cadena nueva de pantallas de paso
        falso(nodo="Intro/MenuTitle", reiniciar=1, desvios=0); time.sleep(1.0)
        c, o = cmd("escena", "guardada"); f = falso()
        ver(c == 0 and "repeticion abierta" in o and "cambio de flujo sacado" in o and f["desvios"] == 1 and open(ped).read().strip() == "vence = 0", "la carga directa por la galeria sigue andando igual", o + str(f))

        # ---- (01/01 c) el menu del mod en vivo: por ordenes (lo lee Claude) y en la ventana (lo mueve Agustin)
        falso(nodo="Match/MatchIdle", reiniciar=1); c, o = cmd("menu"); c2, o2 = cmd("menu", "sol"); c3, o3 = cmd("menu", "brillo")
        ver(c == 0 and "2 tarjetas" in o and "Jugadores > Piel nueva   [interruptor w700 = 0]" in o and "x701" in o and "(de 0 a 4)" in o and "0 Baja, 1 Media, 2 Alta" in o and "Tela" not in o
            and "1 tarjetas" in o2 and "z703" in o2 and "Piel" not in o2 and "1 tarjetas" in o3 and "Piel nueva" in o3,
            "orden \"menu\": las tarjetas del mod con sus filas, valores y rangos (y busca por texto)", o + o2 + o3)
        # frenar la carga por etapas, estadio solo y partes del estadio
        falso(nodo="Intro/MenuTitle", reiniciar=1, tema=0.4, carga_partido=1.0)
        open(os.path.join(d, "escenas", "solo.txt"), "w").write("partido = 101 102 juega=nadie\nfrenar = estadio_solo\nestadio = 9\n")
        c, o = cmd("escena", "solo"); f = falso(); c2, o2 = cmd("estadio", "cancha", "no"); f2 = falso(); c3, o3 = cmd("estadio"); c4, o4 = cmd("estadio", "todas", "si"); f4 = falso(); c5, o5 = cmd("seguir"); time.sleep(1.6); f5 = falso()
        ver(c == 0 and "carga frenada donde se pidio" in o and "CARGA FRENADA en la etapa de los jugadores: el estadio a la vista con la cinematica" in o and f["nodo"] == "Match/MatchSetup" and f["telon"] == 0 and "script\\flow" not in open(os.path.join(sider, "estudio", "pedido.txt")).read()
            and c5 == 0 and "La carga sigue sola" in o5 and f5["nodo"] == "Match/MatchIdle", "escena \"estadio solo\": la carga queda frenada con el estadio a la vista, sin la pantalla de carga, y sigue cuando se pide", o + o5 + str(f) + str(f5))
        ver(c2 == 0 and f2["apagadas"] == ["cancha"] and c3 == 0 and "cancha          APAGADA" in o3 and "red1            no cargada" in o3 and c4 == 0 and f4["apagadas"] == [], "partes del estadio: apaga una, las lista y vuelve todo", o2 + o3 + o4)
        falso(nodo="Intro/MenuTitle", reiniciar=1, tema=0.4, carga_partido=1.0); c, o = cmd("frenar", "de_a_una"); open(os.path.join(d, "escenas", "normal.txt"), "w").write("partido = 101 102 juega=nadie\ntelon = no\n")
        h = threading.Thread(target=lambda: res.update(r=cmd("escena", "normal"))); res = {}; h.start(); pasos = []
        for _ in range(60):
            time.sleep(0.5); c2, o2 = cmd("frenar")
            if "CARGA FRENADA" in o2: pasos.append(re.search(r"etapa (\d+)", o2).group(1)); cmd("seguir")
            elif not h.is_alive(): break
        h.join(60)
        ver(c == 0 and "se frena en cada etapa" in o and pasos == ["4", "8", "11", "14"] and res["r"][0] == 0 and "carga frenada donde se pidio" in res["r"][1] and falso()["nodo"] in ("Match/MatchSetup", "Match/MatchIdle"), "de a una: se frena en cada etapa y sigue con la orden", o + str(pasos) + str(res))
        c, o = cmd("frenar", "cocina"); c2, o2 = cmd("frenar"); c3, o3 = cmd("seguir"); open(os.path.join(d, "escenas", "malf.txt"), "w").write("frenar = estadio\nestadio = 9\n"); c4, o4 = cmd("escena", "malf")
        ver(c == 1 and "No se frenar en" in o and c2 == 0 and "estadio_solo" in o2 and c3 == 1 and "no esta frenada" in o3 and c4 == 1 and "va en una escena con" in o4, "frenar mal pedido: lo dice y no toca nada", o + o2 + o3 + o4)
        falso(modo=30); c, o = cmd("frenar", "estadio"); c2, o2 = cmd("estadio", "cancha", "no"); f = falso(modo=8); ver(c == 1 and c2 == 1 and "online" in o and "online" in o2 and f["apagadas"] == [], "en un modo online no frena la carga ni toca el estadio", o + o2)
        # vistas propias y recarga en vivo, por ordenes
        c, o = cmd("ver"); c1, o1 = cmd("ver", "dibujo"); c2, o2 = cmd("ver", "dibujo", "stadium"); c3, o3 = cmd("ver", "pasadas"); c4, o4 = cmd("ver", "costo"); f = falso(); c5, o5 = cmd("ver", "nada")
        ver(c == 0 and "dibujo" in o and "costo" in o and c1 == 0 and "face_high.fmdl" in o1 and "ball.fmdl" in o1 and c2 == 0 and "stadium_st009" in o2 and "face_high" not in o2 and c3 == 0 and "LIGHTING" in o3 and c5 == 1 and "No conozco la vista" in o5,
            "orden \"ver\": que se dibuja ahora y las pasadas del motor, con filtro por texto", o + o1 + o2 + o3 + o5)
        ver(c4 == 0 and "1c02aa55 piel 1.20 ms" in o4 and not f["prueba"] and f["iguales"], "ver costo: prende el medidor dentro de una prueba, lee el costo por shader y deja todo como estaba", o4 + str(f))
        c, o = cmd("recargar", "shaders"); f = falso(); falso(fps=4); c2, o2 = cmd("recargar", "shaders"); f2 = falso(fps=60); c3, o3 = cmd("recargar", "todo"); f3 = falso()
        ver(c == 0 and "Shaders recargados" in o and f["recargas"] == 1 and c2 == 1 and "cuadros por segundo" in o2 and f2["recargas"] == 1 and c3 == 0 and f3["recargas_todo"] == 1,
            "recargar en vivo: shaders o todo, y nunca con el juego lento (regla de la placa)", o + o2 + o3)
        a0 = falso()
        v = ([] if WIN else ["xvfb-run", "-a", "mono"]) + [os.path.join(d, "Estudio.exe"), "ventana", "--probar", "vivo"]
        r = subprocess.run(v, capture_output=True, text=True, timeout=120, cwd=d); f = falso()
        lv = [x for x in os.listdir(os.path.join(d, "pruebas")) if x.startswith("vivo_")]; tv = open(os.path.join(d, "pruebas", lv[0])).read() if lv else ""
        ver(r.returncode == 0 and [701, 0, 4.0] in f["sets"] and [700, 3, 1.0] in f["sets"] and [702, 1, 2.0] in f["sets"], "menu en vivo en la ventana: mover una perilla, un interruptor y una opcion llega al juego", r.stdout + r.stderr + str(f["sets"]))
        ver(f["alternados"] == a0["alternados"] + 2 and f["bypass"] == 0 and not f["prueba"] and f["iguales"], "menu en vivo: al cerrar la ventana vuelve todo (valores, imagen original, prueba cerrada)", str(f))
        ver(f["inventarios"] == a0["inventarios"] + 1 and "VISTA: MODELOS de este cuadro: 3 | face_high.fmdl" in r.stdout, "vistas en ventana aparte: abre, lee lo que se dibuja y cierra", r.stdout + r.stderr)
        ver("ETAPAS: " in r.stdout and "cancha APAGADA, publico" in r.stdout and ["cancha", "0"] in f["partes_ped"] and f["partes_ped"][-1] == ["todas", "1"] and f["apagadas"] == [], "ventana de etapas: apaga una parte del estadio y al cerrarla vuelve completo", r.stdout + r.stderr)
        ver(len(lv) == 1 and "todo_junto | | w700=1,x701=4,y702=2" in tv and "solo_x701 | | x701=4" in tv and "w700=0,x701=0,y702=0" in tv, "menu en vivo: lo cambiado se guarda como lista de pruebas, con lo que habia antes anotado", tv)
        if lv:
            falso(nodo="Match/MatchIdle", reiniciar=1); c, o = cmd("probar", lv[0][:-4])
            ver(c == 0 and falso()["iguales"], "la lista guardada desde el menu en vivo corre como cualquier otra", o)

        # ---- la ventana abre y cierra
        v = ([] if WIN else ["xvfb-run", "-a", "mono"]) + [os.path.join(d, "Estudio.exe"), "ventana", "--probar"]
        r = subprocess.run(v, capture_output=True, text=True, timeout=90, cwd=d)
        ver(r.returncode == 0, "la ventana abre y cierra sin errores", r.stdout + r.stderr)
    finally:
        juego.kill()
    print("%d bien, %d mal   (%s)" % (OK[0], OK[1], d))
    return OK[1]


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
