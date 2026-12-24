-- Estudio.lua v1 - PES 2021 / Sider 7 (PES21 FX, 24/12/2026)
-- Lo usa el programa Estudio (tools/estudio) para decirle al juego QUE CARGAR sin copiar nada adentro del juego:
--   * estadio, hora, clima y estacion del proximo partido
--   * archivos sueltos: cuando el juego pide "tal archivo" se le entrega otro que esta en cualquier carpeta del disco
--   * carpetas enteras armadas como las del juego (common\..., Asset\...): se entrega todo lo que haya adentro
--   * anotar en sider.log los archivos que el juego pide y que tengan cierto texto en el nombre
-- El pedido es un texto: <sider>\estudio\pedido.txt. Lo escribe el programa y VENCE SOLO a los 90 segundos si el programa no lo
-- renueva (el programa no lo renueva en los modos online). Para sacarlo antes el programa escribe "vence = 0".
-- Sin pedido este modulo no hace nada: devuelve nil en todo.
-- No lee ni escribe memoria del juego. No usa pcall, rawget, select ni setmetatable (el Sider de Agustin no los tiene).
-- Tiene que ir PRIMERO en la lista de lua.module de sider.ini: el primer modulo que entrega un archivo es el que gana.
-- Cuando fuerza el estadio o las condiciones, Sider ya no llama en ese evento a los modulos que siguen (PES21FX_match.lua, StadiumServer).
-- Para que PES21FX_match.lua igual anote lo que quedo, se deja en ctx (la tabla que comparten todos los modulos: el la lee en
-- after_set_conditions) y se saca en el partido siguiente.
--
-- pedido.txt, un dato por linea:
--   vence = 1798100000          hora de Windows en segundos; pasada esa hora el pedido no vale
--   serie = 1798099000          cambia con cada pedido nuevo: asi Sider no usa lo que recordaba del pedido anterior
--   estadio = 9                 hora = dia | noche      clima = sol | lluvia | nieve      estacion = verano | invierno
--   archivo = common\...\edit_idle_loop.gani > C:\pruebas\mi_animacion.gani        (o solo el nombre: edit_idle_loop.gani > ...)
--   carpeta = C:\pruebas\mi_estadio
--   anotar = fixdemo

local m = { version = "2" }
local RUTA = nil          -- <sider>\estudio\pedido.txt
local P = nil             -- pedido vigente (tabla) o nil
local TEXTO = nil         -- el texto del que salio P
local ultimo, llamadas = -10, 0
local HORA = { dia = 0, noche = 1 }
local CLIMA = { sol = 0, lluvia = 1, nieve = 2 }
local ESTACION = { verano = 0, invierno = 1 }

local function reloj()
    if type(os) == "table" and type(os.clock) == "function" then return os.clock() end
    return nil
end
local function ahora()
    if type(os) == "table" and type(os.time) == "function" then return os.time() end
    return nil
end
local function recortar(s) return (string.gsub(string.gsub(s, "^%s+", ""), "%s+$", "")) end
local function norm(f)
    f = string.lower(string.gsub(f, "/", "\\"))
    if string.sub(f, 1, 1) == "\\" then f = string.sub(f, 2) end
    return f
end
local function nombre(f)   -- lo que queda despues de la ultima barra
    local i, j = 0, string.find(f, "\\", 1, true)
    while j do i = j; j = string.find(f, "\\", i + 1, true) end
    return string.sub(f, i + 1)
end
local function existe(ruta)
    local f = io.open(ruta, "rb")
    if f then f:close(); return true end
    return false
end

local function entender(t)
    local p = { archivo = {}, base = {}, carpetas = {}, anotar = {}, visto = {}, anotados = 0, hallado = {}, dijo = {} }
    for l in string.gmatch(t, "[^\r\n]+") do
        local k, v = string.match(l, "^%s*([%a_]+)%s*=%s*(.-)%s*$")
        if k and v and v ~= "" then
            k = string.lower(k)
            if k == "vence" or k == "serie" or k == "estadio" then p[k] = tonumber(v)
            elseif k == "hora" then p.hora = HORA[string.lower(v)]
            elseif k == "clima" then p.clima = CLIMA[string.lower(v)]
            elseif k == "estacion" then p.estacion = ESTACION[string.lower(v)]
            elseif k == "anotar" then p.anotar[#p.anotar + 1] = string.lower(v)
            elseif k == "carpeta" then
                if string.sub(v, -1) ~= "\\" then v = v .. "\\" end
                p.carpetas[#p.carpetas + 1] = v
            elseif k == "archivo" then
                local a, b = string.match(v, "^(.-)%s*>%s*(.+)$")
                if a and b and a ~= "" then
                    a = norm(recortar(a))
                    if string.find(a, "\\", 1, true) then p.archivo[a] = b else p.base[a] = b end
                end
            end
        end
    end
    local h = ahora()
    if not p.vence or not p.serie or not h or h > p.vence then return nil end   -- sin fecha, vencido o sin reloj: no vale
    p.pre = "est|" .. tostring(p.serie) .. "|"
    return p
end

-- relee el pedido como mucho una vez por segundo (o cada 500 archivos si no hay reloj)
local function mirar(ya)
    llamadas = llamadas + 1
    local r = reloj()
    if not ya then
        if r then
            if r - ultimo < 1 then return end
        elseif llamadas % 500 ~= 1 then return end
    end
    if r then ultimo = r end
    if not RUTA then return end
    local f = io.open(RUTA, "rb")
    local t = nil
    if f then t = f:read("*a"); f:close() end
    if not t or t == TEXTO then   -- no se pudo abrir (el programa lo esta escribiendo, o no hay) o no cambio: vale lo que habia, hasta que venza
        local h = ahora()
        if P and (not h or h > P.vence) then log("ESTUDIO pedido vencido"); P = nil end
        return
    end
    local antes = P
    local p = entender(t)
    if p and antes and antes.serie == p.serie then   -- el mismo pedido renovado: se conserva lo ya averiguado
        p.visto, p.anotados, p.hallado, p.dijo = antes.visto, antes.anotados, antes.hallado, antes.dijo
    elseif p then
        log("ESTUDIO pedido nuevo, serie " .. tostring(p.serie))
    elseif antes then
        log("ESTUDIO pedido vencido")
    end
    P, TEXTO = p, t
end

-- ruta del disco que reemplaza a este archivo del juego, o nil
local function reemplazo(f)
    local r = P.archivo[f] or P.base[nombre(f)]
    if r then return r end
    if #P.carpetas == 0 then return nil end
    r = P.hallado[f]
    if r == nil then
        r = false
        for i = 1, #P.carpetas do
            if existe(P.carpetas[i] .. f) then r = P.carpetas[i] .. f; break end
        end
        P.hallado[f] = r
    end
    return r or nil
end

-- lo forzado queda a la vista de los demas modulos en ctx; se saca en el partido siguiente (solo si nadie mas mantiene ese dato)
local CAMPOS = { "stadium", "timeofday", "weather", "weather_effects", "season" }
local puesto = {}
local function dejar(ctx, k, v)
    if type(ctx) ~= "table" or v == nil then return end
    if not puesto[k] then puesto[k] = { nadie = (ctx[k] == nil) } end
    puesto[k].puse = v
    ctx[k] = v
end
local function sacar(ctx, desde, hasta)
    if type(ctx) ~= "table" then return end
    for i = desde, hasta do
        local k = CAMPOS[i]
        local p = puesto[k]
        if p then
            if p.nadie and ctx[k] == p.puse then ctx[k] = nil end
            puesto[k] = nil
        end
    end
end

function m.make_key(ctx, filename)
    mirar(false)
    if not P or type(filename) ~= "string" then return end
    local f = norm(filename)
    if #P.anotar > 0 and P.anotados < 600 and not P.visto[f] then
        for i = 1, #P.anotar do
            if string.find(f, P.anotar[i], 1, true) then
                P.visto[f] = true; P.anotados = P.anotados + 1
                log("ESTUDIO pide " .. f)
                break
            end
        end
    end
    if reemplazo(f) then return P.pre .. f end
end

function m.get_filepath(ctx, filename, key)
    if not P or type(key) ~= "string" or string.sub(key, 1, #P.pre) ~= P.pre then return end
    local f = string.sub(key, #P.pre + 1)
    local r = reemplazo(f)
    if r and not P.dijo[f] then
        P.dijo[f] = true
        log("ESTUDIO entrega " .. f .. " <- " .. r)
    end
    return r
end

function m.set_stadium(ctx, options)
    mirar(true)
    sacar(ctx, 1, 1)
    if P and P.estadio then
        dejar(ctx, "stadium", P.estadio)
        log("ESTUDIO estadio " .. tostring(P.estadio))
        return { stadium = P.estadio }
    end
end

function m.set_conditions(ctx, options)
    mirar(true)
    sacar(ctx, 2, 5)
    if not P or type(options) ~= "table" or not (P.hora or P.clima or P.estacion) then return end
    if P.hora then options.timeofday = P.hora end
    if P.clima then
        options.weather = P.clima
        options.weather_effects = (P.clima == 0) and 0 or 2   -- 2 = que caiga la lluvia / la nieve
    end
    if P.estacion then options.season = P.estacion end
    dejar(ctx, "timeofday", options.timeofday); dejar(ctx, "weather", options.weather)
    dejar(ctx, "weather_effects", options.weather_effects); dejar(ctx, "season", options.season)
    log("ESTUDIO condiciones hora " .. tostring(options.timeofday) .. " clima " .. tostring(options.weather) .. " estacion " .. tostring(options.season))
    return options
end

function m.init(ctx)
    local d = (type(ctx) == "table" and ctx.sider_dir) and tostring(ctx.sider_dir) or ""
    if d ~= "" and string.sub(d, -1) ~= "\\" and string.sub(d, -1) ~= "/" then d = d .. "\\" end
    RUTA = d .. "estudio\\pedido.txt"
    ctx.register("livecpk_make_key", m.make_key)
    ctx.register("livecpk_get_filepath", m.get_filepath)
    ctx.register("set_stadium", m.set_stadium)
    ctx.register("set_conditions", m.set_conditions)
    log("ESTUDIO " .. m.version .. " listo (pedido: " .. RUTA .. "; reloj " .. (ahora() and "si" or "NO: apagado") .. ")")
end

return m
