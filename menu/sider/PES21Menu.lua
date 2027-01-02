--[[
    PES21 Menu - carga el menu nuevo de Editar jugador (PES21MenuJuego.dll) adentro del juego.
    Este modulo no hace nada mas: no lee memoria del juego, no llama funciones del juego y no atiende eventos.
    La DLL abre el menu con una tecla (F9 de fabrica; se cambia en PES21Menu.ini, al lado de la DLL).
    Instalacion: copiar la carpeta PES21Menu (DLL, PES21Menu.ini y carpeta pagina) dentro de la carpeta modules de Sider,
    este archivo a modules, y agregar en sider.ini:
        lua.module = "PES21Menu.lua"
    Necesita luajit.ext.enabled = 1 (la misma opcion que ya usan PES21FX_match y edit21_db).
    Sin pcall: el entorno de los modulos de Sider no lo tiene.
]]
local m = {}

function m.init(ctx)
    if type(ffi) ~= "table" or type(ffi.cdef) ~= "function" then
        log("PES21Menu: sin ffi (luajit.ext.enabled = 1 en sider.ini); el menu nuevo no se carga")
        return
    end
    if type(ctx) ~= "table" or type(ctx.sider_dir) ~= "string" then
        log("PES21Menu: Sider no dijo su carpeta; el menu nuevo no se carga")
        return
    end
    ffi.cdef[[
        int pm21_MultiByteToWideChar(unsigned int cp, unsigned long flags, const char *s, int n, uint16_t *w, int wn) __asm__("MultiByteToWideChar");
        void *pm21_LoadLibraryW(const uint16_t *name) __asm__("LoadLibraryW");
        unsigned long pm21_GetLastError(void) __asm__("GetLastError");
    ]]
    local K = ffi.C
    local ruta = ctx.sider_dir .. "modules\\PES21Menu\\PES21MenuJuego.dll"
    local n = K.pm21_MultiByteToWideChar(65001, 0, ruta, -1, nil, 0)
    if n <= 0 then
        log("PES21Menu: no pude armar la ruta de la DLL")
        return
    end
    local w = ffi.new("uint16_t[?]", n + 1)
    K.pm21_MultiByteToWideChar(65001, 0, ruta, -1, w, n)
    -- LoadLibrary de Windows, no ffi.load: asi Lua no la descarga al limpiar su memoria. Cargarla dos veces no hace nada.
    local h = K.pm21_LoadLibraryW(w)
    if h == nil then
        log("PES21Menu: no se pudo cargar " .. ruta .. " (error " .. tostring(K.pm21_GetLastError()) .. ")")
    else
        log("PES21Menu: cargado " .. ruta)
    end
end

return m
