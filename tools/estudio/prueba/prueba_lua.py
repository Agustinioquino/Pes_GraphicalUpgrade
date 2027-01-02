"""Estudio.lua en un Sider falso (LuaJIT, con SOLO los globales que tiene el Sider de Agustin). python prueba_lua.py"""
import os, sys, tempfile, time
from lupa import luajit21 as lj

AQUI = os.path.dirname(os.path.abspath(__file__))
OK = [0, 0]


def ver(cond, que):
    OK[0 if cond else 1] += 1
    print(("ok   " if cond else "MAL  ") + que)


ENTORNO = """local env = { assert = assert, io = io, ipairs = ipairs, pairs = pairs, math = math, string = string, table = table, tonumber = tonumber,
                      tostring = tostring, type = type, os = { clock = function() return py_clock() end, time = function() return py_time() end }, log = function(s) py_log(s) end }"""


def sider(d, reloj):
    lua = lj.LuaRuntime(unpack_returned_tuples=True)
    logs = []
    lua.globals().py_log = lambda s: logs.append(str(s))
    lua.globals().py_clock = lambda: reloj[0]
    lua.globals().py_time = lambda: reloj[1]
    cargar = lua.eval("""function(src, dir)
        """ + ENTORNO + """
        local f = assert(loadstring(src, "Estudio.lua")); setfenv(f, env)   -- un global que Sider no da -> error aca
        local m = f(); local reg = {}
        m.init({ sider_dir = dir, register = function(n, fn) reg[n] = fn end })
        return reg
    end""")
    return cargar(open(os.path.join(AQUI, "..", "sider", "Estudio.lua"), encoding="utf-8").read(), d), logs, lua


def con_el_otro_modulo(d, sider_mantiene):
    """Estudio.lua PRIMERO y despues el PES21FX_match.lua de verdad, con el reparto de eventos de Sider: en set_stadium y
    set_conditions el primer modulo que devuelve algo corta la cadena; after_set_conditions les llega a todos. Devuelve una
    funcion partido(estadio, hora, clima, estacion) -> lo que quedo anotado en PES21FX_match.ini."""
    lua = lj.LuaRuntime(unpack_returned_tuples=True)
    reloj = [0.0, 1000]
    lua.globals().py_log = lambda s: None
    lua.globals().py_clock = lambda: reloj[0]
    lua.globals().py_time = lambda: reloj[1]
    armar = lua.eval("""function(src1, src2, dir, mantiene)
        local ctx = { sider_dir = dir }
        local mods = {}
        for i, src in ipairs({ src1, src2 }) do
            """ + ENTORNO + """
            local f = assert(loadstring(src, "modulo" .. i)); setfenv(f, env)
            local m = f(); local reg = {}
            ctx.register = function(n, fn) reg[n] = fn end
            m.init(ctx); mods[i] = reg
        end
        return function(estadio, hora, clima, estacion)
            local final = { stadium = estadio, timeofday = hora, weather = clima, weather_effects = 0, season = estacion }
            for _, r in ipairs(mods) do
                if r.set_stadium then
                    local v = r.set_stadium(ctx, { stadium = estadio })
                    if type(v) == "table" then final.stadium = v.stadium; break elseif v ~= nil then final.stadium = v; break end
                end
            end
            if mantiene then ctx.stadium = final.stadium end
            for _, r in ipairs(mods) do
                if r.set_conditions then
                    local v = r.set_conditions(ctx, { timeofday = hora, weather = clima, weather_effects = 0, season = estacion })
                    if type(v) == "table" then final.timeofday, final.weather, final.season = v.timeofday, v.weather, v.season; break end
                end
            end
            if mantiene then ctx.timeofday, ctx.weather, ctx.season = final.timeofday, final.weather, final.season end
            for _, r in ipairs(mods) do if r.after_set_conditions then r.after_set_conditions(ctx) end end
            return final
        end
    end""")
    raiz = os.path.join(AQUI, "..", "..", "..")
    partido = armar(open(os.path.join(AQUI, "..", "sider", "Estudio.lua"), encoding="utf-8").read(),
                    open(os.path.join(raiz, "package", "sider", "PES21FX_match.lua"), encoding="utf-8").read(), d, sider_mantiene)

    def jugar(*a):
        reloj[0] += 2; partido(*a)
        t = dict(l.split(" = ") for l in open(d + "PES21FX_match.ini", newline="").read().split("\r\n") if " = " in l)
        return tuple(int(t[k]) for k in ("stadium", "timeofday", "weather", "season"))
    return jugar, reloj


def main():
    d = tempfile.mkdtemp() + os.sep
    # el modulo arma las rutas con la barra de Windows. En Linux esa barra es una letra mas del nombre: se crean los archivos con ese nombre
    ped = d + "estudio\\pedido.txt"
    suelto = d + "mi.gani"; open(suelto, "wb").write(b"x")
    carp = d + "carp"; enc = carp + "\\common\\a\\b.ftex"
    if os.sep == "\\":
        os.makedirs(d + "estudio"); os.makedirs(carp + "\\common\\a")
    open(enc, "wb").write(b"y")
    reloj = [0.0, 1000]
    reg, logs, lua = sider(d, reloj)
    mk, gf, st, co = reg["livecpk_make_key"], reg["livecpk_get_filepath"], reg["set_stadium"], reg["set_conditions"]
    ctx = None

    def pedido(vence, serie, *l):
        open(ped, "w", newline="").write("vence = %d\r\nserie = %d\r\n" % (vence, serie) + "".join(x + "\r\n" for x in l))

    def pasa(s=1.5):
        reloj[0] += s; reloj[1] += int(s)

    ver(mk(ctx, "common\\x\\edit_idle_loop.gani") is None and st(ctx, lua.eval("{}")) is None, "sin pedido no hace nada")
    pedido(1090, 7, "estadio = 9", "hora = dia", "clima = lluvia", "estacion = verano", "archivo = edit_idle_loop.gani > " + suelto,
           "archivo = Common/Demo/Cut.fdc > " + suelto, "carpeta = " + carp, "anotar = fixdemo")
    pasa()
    k = mk(ctx, "common\\x\\Edit_Idle_Loop.gani")
    ver(k == "est|7|common\\x\\edit_idle_loop.gani" and gf(ctx, "x", k) == suelto, "archivo por nombre solo, sin importar mayusculas")
    k = mk(ctx, "common/demo/cut.fdc")
    ver(k is not None and gf(ctx, "x", k) == suelto, "archivo por ruta completa, con barras al reves")
    k = mk(ctx, "common\\a\\b.ftex")
    ver(k is not None and gf(ctx, "x", k) == enc, "archivo encontrado en la carpeta pedida")
    ver(mk(ctx, "common\\a\\otro.ftex") is None, "lo que no esta en la carpeta sigue su camino normal")
    ver(gf(ctx, "x", "common\\a\\b.ftex") is None and gf(ctx, "x", "est|6|common\\a\\b.ftex") is None and gf(ctx, "x", None) is None, "no contesta claves que no son de este pedido")
    r = st(ctx, lua.eval("{stadium = 1}"))
    ver(r is not None and r["stadium"] == 9, "estadio pedido")
    o = lua.eval("{timeofday = 1, weather = 0, weather_effects = 0, season = 1}")
    r = co(ctx, o)
    ver(r is not None and (r["timeofday"], r["weather"], r["weather_effects"], r["season"]) == (0, 1, 2, 0), "hora, clima y estacion pedidos")
    mk(ctx, "common\\demo\\fixdemo\\ent\\a.fdc"); mk(ctx, "common\\demo\\fixdemo\\ent\\a.fdc")
    ver(sum("pide common\\demo\\fixdemo\\ent\\a.fdc" in x for x in logs) == 1, "anota una sola vez lo que el juego pide")
    ver(sum("entrega" in x for x in logs) == 3, "anota una vez cada archivo que entrega")
    pedido(1200, 7, "estadio = 9", "archivo = edit_idle_loop.gani > " + suelto); pasa()
    mk(ctx, "nada")
    ver(not any("nuevo, serie 7" in x for x in logs[-1:]) and sum("pedido nuevo" in x for x in logs) == 1, "renovar el mismo pedido no lo cuenta como nuevo")
    reloj[1] = 1300; pasa()
    ver(mk(ctx, "common\\x\\edit_idle_loop.gani") is None and st(ctx, lua.eval("{}")) is None and co(ctx, o) is None, "vencido: deja de entregar y de forzar")
    pedido(5000, 8, "archivo = edit_idle_loop.gani > " + suelto); pasa()
    ver(mk(ctx, "common\\x\\edit_idle_loop.gani") == "est|8|common\\x\\edit_idle_loop.gani", "pedido nuevo: clave nueva")
    os.rename(ped, ped + ".x"); pasa()
    ver(mk(ctx, "common\\x\\edit_idle_loop.gani") is not None, "si un momento no puede leer el pedido, sigue con el que tenia")
    reloj[1] = 5001; pasa()
    ver(mk(ctx, "common\\x\\edit_idle_loop.gani") is None, "y lo suelta igual cuando vence")
    reloj[1] = 1300; pedido(5000, 10, "archivo = edit_idle_loop.gani > " + suelto); pasa()
    ver(mk(ctx, "common\\x\\edit_idle_loop.gani") is not None, "otro pedido")
    open(ped, "w").write("vence = 0\r\n"); pasa()
    ver(mk(ctx, "common\\x\\edit_idle_loop.gani") is None, "soltar (vence = 0): deja de entregar enseguida")
    open(ped, "w").write("estadio = 3\r\n"); pasa()
    ver(st(ctx, lua.eval("{}")) is None, "un pedido sin fecha de vencimiento no vale")
    open(ped, "wb").write(b"\xff\xfe\x00basura = = >\r\nvence = x\r\narchivo = >\r\n= 3\r\n"); pasa()
    ver(mk(ctx, "a") is None and st(ctx, lua.eval("{}")) is None, "un pedido roto no rompe nada")
    pedido(9000, 9, "estadio = 4"); pasa(0.2)
    ver(mk(ctx, "a") is None and st(ctx, lua.eval("{}"))["stadium"] == 4, "los archivos miran el pedido una vez por segundo; el estadio lo mira siempre")
    # ---- con el modulo del mod (PES21FX_match.lua) despues: lo que el mod cree del partido tiene que ser lo que quedo de verdad
    for mantiene in (False, True):
        como = " (Sider %s esos datos en ctx)" % ("mantiene" if mantiene else "no mantiene")
        d2 = tempfile.mkdtemp() + os.sep
        if os.sep == "\\": os.makedirs(d2 + "estudio")
        jugar, rj = con_el_otro_modulo(d2, mantiene)
        ver(jugar(5, 1, 0, 1) == (5, 1, 0, 1), "sin pedido el mod anota el partido tal cual" + como)
        open(d2 + "estudio\\pedido.txt", "w", newline="").write("vence = 1090\r\nserie = 3\r\nestadio = 9\r\nhora = dia\r\nclima = lluvia\r\nestacion = verano\r\n")
        ver(jugar(5, 1, 0, 1) == (9, 0, 1, 0), "con estadio y condiciones forzados el mod anota lo forzado" + como)
        open(d2 + "estudio\\pedido.txt", "w", newline="").write("vence = 1090\r\nserie = 4\r\nhora = dia\r\n")
        ver(jugar(7, 1, 2, 1) == (7, 0, 2, 1), "forzando solo la hora, lo demas es lo del juego" + como)
        open(d2 + "estudio\\pedido.txt", "w", newline="").write("vence = 1090\r\nserie = 5\r\nestadio = 12\r\n")
        ver(jugar(7, 1, 2, 1) == (12, 1, 2, 1), "forzando solo el estadio" + como)
        rj[1] = 2000
        ver(jugar(3, 1, 1, 1) == (3, 1, 1, 1) and jugar(4, 0, 0, 0) == (4, 0, 0, 0), "vencido el pedido, los partidos siguientes se anotan tal cual" + como)
    print("%d bien, %d mal" % tuple(OK))
    return OK[1]


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
