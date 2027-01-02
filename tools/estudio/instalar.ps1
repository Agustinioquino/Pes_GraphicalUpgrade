# Estudio: lo deja listo en esta PC en un solo paso (menos la d3d11.dll del mod, que la instala el hilo de siempre).
#   powershell -ExecutionPolicy Bypass -File instalar.ps1 -Sider "X:\...\Dream Patch Sider"
#   ... -Probar      dice lo que haria y no toca nada
#   ... -Deshacer    saca Estudio.lua de Sider (el programa queda en su carpeta, no molesta)
# Que hace:  1) arma Estudio.exe y EstudioCmd.exe en esta carpeta con el compilador que ya trae Windows
#            2) copia sider\Estudio.lua a la carpeta modules de Sider
#            3) pone  lua.module = "Estudio.lua"  PRIMERO en sider.ini (antes guarda una copia al lado)
#            4) copia los ejemplos que falten (nunca pisa los tuyos) y anota la carpeta de Sider en estudio.ini
#            5) corre "EstudioCmd revisar" y muestra que quedo puesto y que falta
# No toca ningun archivo del juego ni la DLL. Se niega a correr con el juego o Sider abiertos (el juego reescribe sus ini).
param([string]$Sider = "", [switch]$Deshacer, [switch]$Probar)
$ErrorActionPreference = "Stop"
$aqui = Split-Path -Parent $MyInvocation.MyCommand.Path
$RENGLON = 'lua.module = "Estudio.lua"'
$latin = [System.Text.Encoding]::GetEncoding(28591)      # un byte = una letra: el archivo vuelve a quedar byte por byte igual

function Decir([string]$t) { Write-Host $t }
function Fallar([string]$t) { Write-Host ("NO SE HIZO: " + $t); exit 1 }

# ---- 0) nada abierto
$abiertos = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -ieq "PES2021" -or $_.ProcessName -ieq "sider" })
if ($abiertos.Count -gt 0) { Fallar ("esta abierto " + (($abiertos | ForEach-Object { $_.ProcessName }) -join ", ") + ". Cerra el juego y Sider y corre esto de nuevo.") }

# ---- la carpeta de Sider: la del pedido, o la que ya este anotada en estudio.ini
$iniEstudio = Join-Path $aqui "estudio.ini"
if ($Sider -eq "" -and (Test-Path -LiteralPath $iniEstudio)) {
    foreach ($l in [System.IO.File]::ReadAllLines($iniEstudio, [System.Text.Encoding]::UTF8)) {
        if ($l -match '^\s*sider\s*=\s*(.+?)\s*$') { $Sider = $Matches[1] }
    }
}
if ($Sider -eq "") { Fallar 'falta la carpeta de Sider:  -Sider "X:\...\Dream Patch Sider"  (la que tiene sider.ini)' }
$Sider = $Sider.Trim().Trim('"').TrimEnd('\')
if (-not (Test-Path -LiteralPath $Sider -PathType Container)) { Fallar ("no existe la carpeta " + $Sider) }
$Sider = (Resolve-Path -LiteralPath $Sider).ProviderPath.TrimEnd('\')      # ruta entera: lo que sigue no depende de la carpeta donde se corra
$siderIni = Join-Path $Sider "sider.ini"
if (-not (Test-Path -LiteralPath $siderIni)) { Fallar ("en " + $Sider + " no hay sider.ini: esa no es la carpeta de Sider.") }
$modulos = Join-Path $Sider "modules"
if (-not (Test-Path -LiteralPath $modulos)) { Fallar ("en " + $Sider + " no hay carpeta modules.") }

# ---- sider.ini: devuelve el texto nuevo (o $null si ya esta bien). No escribe nada
function IniNuevo([string]$texto, [bool]$sacar) {
    $salto = "`r`n"; if ($texto -notmatch "`r`n") { $salto = "`n" }
    $partes = [regex]::Split($texto, '(?<=\n)')            # cada renglon con su salto de linea, tal cual estaba
    $esModulo = '^[ \t]*lua\.module[ \t]*='
    $esMio = '^[ \t]*lua\.module[ \t]*=[ \t]*"?Estudio\.lua"?[ \t]*\r?\n?$'
    $n = @($partes | Where-Object { $_ -match $esModulo }).Count
    $mios = @($partes | Where-Object { $_ -imatch $esMio }).Count
    $primero = $partes | Where-Object { $_ -match $esModulo } | Select-Object -First 1
    if ($sacar) {
        if ($mios -eq 0) { return $null }
        return (($partes | Where-Object { $_ -inotmatch $esMio }) -join "")
    }
    if ($n -eq 0) { throw "sider.ini no tiene ningun renglon lua.module: no se donde ponerlo. No lo toco." }
    if ($mios -eq 1 -and $primero -imatch $esMio) { return $null }
    $out = New-Object System.Text.StringBuilder; $puesto = $false
    foreach ($p in $partes) {
        if ($p -imatch $esMio) { continue }                                   # si estaba en otro lugar (o repetido), se saca de ahi
        if (-not $puesto -and $p -match $esModulo) { [void]$out.Append($RENGLON + $salto); $puesto = $true }
        [void]$out.Append($p)
    }
    return $out.ToString()
}

$bytes = [System.IO.File]::ReadAllBytes($siderIni)
if ($bytes.Length -ge 2 -and (($bytes[0] -eq 0xFF -and $bytes[1] -eq 0xFE) -or ($bytes[0] -eq 0xFE -and $bytes[1] -eq 0xFF))) { Fallar "sider.ini esta guardado como UTF-16: no lo toco. Hay que agregar el renglon a mano." }
$texto = $latin.GetString($bytes)
try { $nuevo = IniNuevo $texto $Deshacer.IsPresent } catch { Fallar $_.Exception.Message }
$sello = Get-Date -Format "yyyyMMdd_HHmmss"

function GuardarIni([string]$t) {
    $copia = $siderIni + ".antes_estudio_" + $sello
    [System.IO.File]::WriteAllBytes($copia, $bytes)
    $tmp = $siderIni + ".estudio_tmp"
    [System.IO.File]::WriteAllBytes($tmp, $latin.GetBytes($t))
    $vuelta = $latin.GetString([System.IO.File]::ReadAllBytes($tmp))
    if ($vuelta -ne $t) { Remove-Item -LiteralPath $tmp -Force; Fallar "no pude escribir sider.ini igual a lo pensado. No se toco." }
    # en un solo paso: nunca hay un momento sin sider.ini. OJO: con $null PowerShell manda "" y File.Replace falla; va [NullString]::Value
    try { [System.IO.File]::Replace($tmp, $siderIni, [NullString]::Value) }
    catch { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue; Fallar ("no pude cambiar sider.ini (" + $_.Exception.Message + "). Quedo como estaba.") }
    Decir ("sider.ini cambiado. Copia del anterior: " + $copia)
}

# ---- deshacer
if ($Deshacer) {
    $lua = Join-Path $modulos "Estudio.lua"
    if ($Probar) { Decir ("PROBAR: sacaria el renglon de sider.ini (" + $(if ($null -eq $nuevo) { "no esta" } else { "esta" }) + ") y borraria " + $lua); exit 0 }
    if ($null -ne $nuevo) { GuardarIni $nuevo } else { Decir "sider.ini no tenia el renglon del Estudio." }
    if (Test-Path -LiteralPath $lua) { Remove-Item -LiteralPath $lua -Force; Decir ("Borrado " + $lua) }
    Decir "Listo: Sider quedo sin el Estudio. El programa sigue en su carpeta y la DLL no se toco."
    exit 0
}

# ---- comprobar antes de tocar nada
$luaMio = Join-Path (Join-Path $aqui "sider") "Estudio.lua"
if (-not (Test-Path -LiteralPath $luaMio)) { Fallar ("falta " + $luaMio) }
$bat = Join-Path $aqui "compilar.bat"
if (-not (Test-Path -LiteralPath $bat)) { Fallar ("falta " + $bat) }
if ($texto -notmatch '(?m)^[ \t]*lua\.enabled[ \t]*=[ \t]*1') { Decir "AVISO: en sider.ini no veo lua.enabled = 1: Sider no va a cargar ningun modulo Lua." }

if ($Probar) {
    Decir ("PROBAR (no se toca nada). Carpeta de Sider: " + $Sider)
    Decir ("  copiaria " + $luaMio + " a " + $modulos)
    Decir ("  sider.ini: " + $(if ($null -eq $nuevo) { "ya tiene Estudio.lua primero, no se toca" } else { "pondria " + $RENGLON + " antes del primer lua.module (con copia del anterior)" }))
    Decir ("  armaria Estudio.exe y EstudioCmd.exe en " + $aqui + " y copiaria los ejemplos que falten")
    exit 0
}

# ---- 1) el programa (primero: si no arma, no se toco nada de Sider)
& $bat $aqui
if ($LASTEXITCODE -ne 0) { Fallar "no se pudo armar el programa (el error esta arriba). No se toco nada de Sider." }

# ---- 2) y 3) Sider
$luaDest = Join-Path $modulos "Estudio.lua"
if (Test-Path -LiteralPath $luaDest) {
    $a = [System.IO.File]::ReadAllBytes($luaDest); $b = [System.IO.File]::ReadAllBytes($luaMio)
    if ([System.Convert]::ToBase64String($a) -ne [System.Convert]::ToBase64String($b)) { Copy-Item -LiteralPath $luaDest -Destination ($luaDest + ".antes_" + $sello) -Force }
}
Copy-Item -LiteralPath $luaMio -Destination $luaDest -Force
Decir ("Copiado Estudio.lua a " + $modulos)
if ($null -ne $nuevo) { GuardarIni $nuevo } else { Decir "sider.ini ya tenia Estudio.lua primero: no se toco." }

# ---- 4) ejemplos que falten y la carpeta de Sider en estudio.ini
$ej = Join-Path $aqui "ejemplo"
if (Test-Path -LiteralPath $ej) {
    foreach ($f in Get-ChildItem -LiteralPath $ej -Recurse -File) {
        $rel = $f.FullName.Substring($ej.Length).TrimStart('\'); $dst = Join-Path $aqui $rel
        if (-not (Test-Path -LiteralPath $dst)) {
            $dir = Split-Path -Parent $dst
            if (-not (Test-Path -LiteralPath $dir)) { [void](New-Item -ItemType Directory -Path $dir -Force) }
            Copy-Item -LiteralPath $f.FullName -Destination $dst
            Decir ("Ejemplo copiado: " + $rel)
        }
    }
}
if (Test-Path -LiteralPath $iniEstudio) {
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    $partes = [regex]::Split([System.IO.File]::ReadAllText($iniEstudio, $utf8), '(?<=\n)')
    $hecho = $false; $cambio = $false
    for ($i = 0; $i -lt $partes.Length; $i++) {
        if (-not $hecho -and $partes[$i] -match '^[ \t]*sider[ \t]*=[ \t]*([^\r\n]*?)[ \t]*(\r?\n?)$') {
            $hecho = $true
            if ($Matches[1] -ne $Sider) { $partes[$i] = "sider = " + $Sider + $Matches[2]; $cambio = $true }      # vacio, o quedaba la carpeta de otra instalacion
        }
    }
    if (-not $hecho) { $partes += ("`r`nsider = " + $Sider + "`r`n"); $cambio = $true }
    if ($cambio) { [System.IO.File]::WriteAllText($iniEstudio, ($partes -join ""), $utf8); Decir ("estudio.ini: sider = " + $Sider) }
}

# ---- 5) revisar
Decir ""
& (Join-Path $aqui "EstudioCmd.exe") revisar
Decir ""
Decir "Listo. Falta solo la d3d11.dll nueva del mod (la instala el hilo de siempre, con el juego cerrado)."
exit 0
