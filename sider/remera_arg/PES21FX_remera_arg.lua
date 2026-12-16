-- PES21FX (15/12) remera y short nuevos de Argentina, solo en partidos donde juega Argentina (equipo 50).
-- Cambia 5 modelos (shirt_out, manga corta 001, cuello 38, short 001 y 002; misma malla, UV y pesos de Konami, otra caida)
-- y la textura de pliegues con costuras (shirts_normal / shirts_wet_normal). Remera, manga y cuello leen la trama propia
-- uni_pat_arg.ftex (va fija en livecpk TorsoBody: nada mas la usa). Fuera de esos partidos el juego carga lo de siempre.
-- Archivos: <carpeta de sider>\content\remera-arg\  (los mismos nombres que en el juego)
local m = { version = "1.1" }
local ARG = 50
local DIR
local activo = false
local ARCHIVOS = {
    ["shirt_out.fmdl"] = "uniform\\nocloth\\",
    ["sleeve_short_001.fmdl"] = "uniform\\nocloth\\",
    ["collar_038.fmdl"] = "uniform\\nocloth\\",
    ["pants_001.fmdl"] = "uniform\\nocloth\\",
    ["pants_002.fmdl"] = "uniform\\nocloth\\",
    ["shirts_normal.ftex"] = "common\\sourceimages\\",
    ["shirts_wet_normal.ftex"] = "common\\sourceimages\\",
}

local function basename(f) return string.lower(string.match(f, "([^\\/]+)$") or f) end

local function revisar(ctx)
    local a = (ctx.home_team == ARG) or (ctx.away_team == ARG)
    if a ~= activo then
        activo = a
        log(string.format("PES21FX_remera_arg: %s (local %s, visitante %s)", a and "ACTIVA" or "apagada",
            tostring(ctx.home_team), tostring(ctx.away_team)))
    end
end

function m.make_key(ctx, filename)
    revisar(ctx)
    if not activo then return nil end
    local f = string.lower((string.gsub(filename, "/", "\\")))
    local b = basename(f)
    local donde = ARCHIVOS[b]
    if donde and string.find(f, donde, 1, true) then return "remera_arg_" .. b end
    return nil
end

function m.get_filepath(ctx, filename, key)
    if key and string.sub(key, 1, 11) == "remera_arg_" then return DIR .. string.sub(key, 12) end
end

function m.set_teams(ctx, home, away) revisar(ctx) end
function m.set_kits(ctx) revisar(ctx) end

function m.init(ctx)
    DIR = ctx.sider_dir .. "content\\remera-arg\\"
    ctx.register("livecpk_make_key", m.make_key)
    ctx.register("livecpk_get_filepath", m.get_filepath)
    ctx.register("set_teams", m.set_teams)
    ctx.register("set_kits", m.set_kits)
    log("PES21FX_remera_arg " .. m.version .. ": listo (" .. DIR .. ")")
end

return m
