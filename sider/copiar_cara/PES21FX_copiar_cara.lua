-- PES21FX_copiar_cara.lua 0.1 (14/12/2026, hilo del pelo): copia a disco la cara que el juego carga de verdad.
-- Cuando el juego termina de leer un archivo de Asset\model\character\face\real\<ID>\ (face.fpk y texturas), se guarda una copia
-- en Dream Patch Sider\content\PES21FX-copia-cara\<ID>\ . Solo lee el bloque que Sider entrega en livecpk_data_ready (igual que
-- TorsoBody_cuello.lua); no cambia nada del juego. Se saca despues de usarlo. Sin pcall ni rawget (no existen en este Sider).
local m = {}
local IDS = { ["7511"] = true }          -- caras a copiar
local DIR = nil
local done = {}
local nlog = 0
local KW = nil
local function say(s) if nlog < 80 then nlog = nlog + 1; log("copiar cara: " .. s) end end
local function kw()
    if KW ~= nil then return KW end
    KW = false
    if type(ffi) ~= "table" or type(ffi.cdef) ~= "function" then return KW end
    ffi.cdef[[
        int cpc_MultiByteToWideChar(unsigned int cp, unsigned long flags, const char *s, int n, uint16_t *w, int wn) __asm__("MultiByteToWideChar");
        void *cpc_CreateFileW(const uint16_t *name, unsigned long access, unsigned long share, void *sec, unsigned long disp, unsigned long flags, void *tmpl) __asm__("CreateFileW");
        int cpc_WriteFile(void *h, const char *buf, unsigned long n, unsigned long *done, void *ov) __asm__("WriteFile");
        int cpc_CreateDirectoryW(const uint16_t *name, void *sec) __asm__("CreateDirectoryW");
        int cpc_CloseHandle(void *h) __asm__("CloseHandle");
    ]]
    KW = ffi.C
    return KW
end
local function wide(p)
    local n = KW.cpc_MultiByteToWideChar(65001, 0, p, -1, nil, 0)
    local b = ffi.new("uint16_t[?]", n + 1)
    KW.cpc_MultiByteToWideChar(65001, 0, p, -1, b, n)
    return b
end
local function make_dir(d)
    if type(fs) == "table" and type(fs.make_dirs) == "function" then fs.make_dirs(d) end
    if kw() then KW.cpc_CreateDirectoryW(wide(d), nil) end
end
local function write(p, d)
    local f = io.open(p, "wb")
    if f then f:write(d); f:close(); return true end
    if not kw() then return false end
    local h = KW.cpc_CreateFileW(wide(p), 0x40000000, 0, nil, 2, 0x80, nil)      -- GENERIC_WRITE, CREATE_ALWAYS
    if ffi.cast("intptr_t", h) == -1 then return false end
    local n = ffi.new("unsigned long[1]")
    local ok = KW.cpc_WriteFile(h, d, #d, n, nil) ~= 0 and tonumber(n[0]) == #d
    KW.cpc_CloseHandle(h)
    return ok
end
local function data_ready(ctx, filename, data, size, total_size, offset)
    size, total_size, offset = tonumber(size), tonumber(total_size), tonumber(offset or 0)
    if not (DIR and filename and data and size and total_size) then return end
    if size <= 0 or size > 64 * 1024 * 1024 then return end
    local fn = string.lower(filename)
    local id, rest = fn:match("face[\\/]+real[\\/]+([^\\/]+)[\\/]+(.+)$")
    if not id or not IDS[id] then return end
    local name = rest:gsub("[\\/#]+", "_")
    if offset ~= 0 or size < total_size then name = name .. string.format(".parte_%08d_de_%d", offset, total_size) end
    if done[id .. name] then return end
    done[id .. name] = true
    local buf = memory.read(data, size)
    if type(buf) ~= "string" or #buf ~= size then say("no se pudo leer " .. filename); return end
    make_dir(DIR); make_dir(DIR .. id .. "\\")
    if write(DIR .. id .. "\\" .. name, buf) then say("copiado " .. filename .. " (" .. size .. " bytes) -> content\\PES21FX-copia-cara\\" .. id .. "\\" .. name)
    else say("NO se pudo escribir " .. name .. " (crear la carpeta content\\PES21FX-copia-cara\\" .. id .. ")") end
end
function m.init(ctx)
    DIR = ctx.sider_dir .. "content\\PES21FX-copia-cara\\"
    ctx.register("livecpk_data_ready", data_ready)
    log("copiar cara 0.1: activo, caras 7511 -> " .. DIR)
end
return m
