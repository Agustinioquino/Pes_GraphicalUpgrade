# Prueba de instalar.ps1 con una carpeta de Sider de mentira. Corre en Windows (PowerShell 5.1):
#   powershell -ExecutionPolicy Bypass -File prueba_instalar.ps1
$ErrorActionPreference = "Stop"
$origen = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$base = Join-Path ([System.IO.Path]::GetTempPath()) ("estudio_inst_" + [System.Guid]::NewGuid().ToString("N").Substring(0, 8))
$prog = Join-Path $base "programa con espacio"; $sider = Join-Path $base "Dream Patch Sider"
[void](New-Item -ItemType Directory -Path $prog -Force); [void](New-Item -ItemType Directory -Path (Join-Path $sider "modules") -Force)
Copy-Item -Path (Join-Path $origen "*") -Destination $prog -Recurse -Force
$ini = Join-Path $sider "sider.ini"; $inst = Join-Path $prog "instalar.ps1"
$latin = [System.Text.Encoding]::GetEncoding(28591)
$bien = 0; $mal = 0
function Ver([bool]$ok, [string]$que, [string]$detalle = "") {
    if ($ok) { $script:bien++; Write-Host ("ok   " + $que) } else { $script:mal++; Write-Host ("MAL  " + $que); if ($detalle -ne "") { Write-Host ("       " + $detalle) } }
}
function Correr([string[]]$mas) {
    $a = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $inst) + $mas
    $o = & powershell.exe @a | Out-String
    return @{ c = $LASTEXITCODE; o = $o }
}
function Modulos() { return @([System.IO.File]::ReadAllLines($ini, $latin) | Where-Object { $_ -match '^\s*lua\.module\s*=' }) }

# un sider.ini parecido al de verdad: CRLF, un renglon comentado, letras con acento (bytes sueltos) y sin salto al final
$t0 = "[sider]`r`ndebug = 0`r`n; comentario con e" + [char]0xE9 + " y n" + [char]0xF1 + "`r`nlua.enabled = 1`r`n;lua.module = `"Estudio.lua`"`r`nlua.module = `"PES21FX_match.lua`"`r`nlua.module = `"lib\CommonLib.lua`"`r`n;lua.module = `"apagado.lua`"`r`nlua.module = `"StadiumServer.lua`"`r`ncpk.root = `".\livecpk\x`""
[System.IO.File]::WriteAllBytes($ini, $latin.GetBytes($t0))

$r = Correr @("-Sider", $sider, "-Probar")
Ver ($r.c -eq 0 -and $r.o -match "PROBAR" -and $latin.GetString([System.IO.File]::ReadAllBytes($ini)) -ceq $t0 -and -not (Test-Path (Join-Path $sider "modules\Estudio.lua")) -and -not (Test-Path (Join-Path $prog "EstudioCmd.exe"))) "-Probar dice lo que haria y no toca nada" $r.o

$r = Correr @("-Sider", (Join-Path $base "no_existe"))
Ver ($r.c -eq 1 -and $r.o -match "NO SE HIZO") "una carpeta que no es la de Sider: no hace nada" $r.o

$r = Correr @("-Sider", $sider)
$t1 = $latin.GetString([System.IO.File]::ReadAllBytes($ini)); $m = Modulos
Ver ($r.c -eq 0 -and $m.Count -eq 4 -and $m[0] -ceq 'lua.module = "Estudio.lua"' -and $m[1] -ceq 'lua.module = "PES21FX_match.lua"') "pone Estudio.lua como primer modulo" ($r.o + $t1)
Ver ($t1.Replace("lua.module = `"Estudio.lua`"`r`nlua.module = `"PES21FX", "lua.module = `"PES21FX") -ceq $t0) "el resto de sider.ini queda byte por byte igual (comentarios, acentos, final sin salto)" $t1
$copias = @(Get-ChildItem -LiteralPath $sider -Filter "sider.ini.antes_estudio_*")
Ver ($copias.Count -eq 1 -and $latin.GetString([System.IO.File]::ReadAllBytes($copias[0].FullName)) -ceq $t0) "deja una copia del sider.ini anterior"
Ver ((Test-Path (Join-Path $sider "modules\Estudio.lua")) -and (Test-Path (Join-Path $prog "Estudio.exe")) -and (Test-Path (Join-Path $prog "EstudioCmd.exe"))) "copia el modulo y arma los dos programas (carpeta con espacios)" $r.o
$ei = [System.IO.File]::ReadAllText((Join-Path $prog "estudio.ini"))
Ver ((Test-Path (Join-Path $prog "escenas\dia_verano.txt")) -and (Test-Path (Join-Path $prog "pruebas\movimiento_como_esta.txt")) -and $ei.Contains("sider = " + $sider)) "copia los ejemplos y anota la carpeta de Sider en estudio.ini" $ei
Ver ($r.o -match "bien   sider.ini: Estudio.lua es el primer modulo" -and $r.o -notmatch "FALTA  copiar Estudio.lua") "al final corre revisar y sale bien lo de Sider" $r.o

Set-Content -LiteralPath (Join-Path $prog "escenas\dia_verano.txt") -Value "titulo = mia" -Encoding ASCII
Start-Sleep -Milliseconds 1100
$r = Correr @()
$copias2 = @(Get-ChildItem -LiteralPath $sider -Filter "sider.ini.antes_estudio_*")
Ver ($r.c -eq 0 -and $latin.GetString([System.IO.File]::ReadAllBytes($ini)) -ceq $t1 -and $copias2.Count -eq 1 -and $r.o -match "no se toco" -and (Get-Content -LiteralPath (Join-Path $prog "escenas\dia_verano.txt") -Raw).Trim() -eq "titulo = mia") "correrlo dos veces no cambia nada, no pisa lo tuyo y recuerda la carpeta de Sider" $r.o

# Estudio.lua esta, pero no primero (y repetido): lo mueve
$t2 = $t0.Replace("lua.module = `"StadiumServer.lua`"", "lua.module = `"estudio.lua`"`r`nlua.module = `"StadiumServer.lua`"`r`nlua.module = Estudio.lua")
[System.IO.File]::WriteAllBytes($ini, $latin.GetBytes($t2))
Start-Sleep -Milliseconds 1100
$r = Correr @("-Sider", $sider); $m = Modulos
Ver ($r.c -eq 0 -and $m.Count -eq 4 -and $m[0] -ceq 'lua.module = "Estudio.lua"' -and $m[3] -ceq 'lua.module = "StadiumServer.lua"') "si Estudio.lua estaba en otro lugar o repetido, queda una sola vez y primero" ($m -join " / ")

Start-Sleep -Milliseconds 1100
$r = Correr @("-Deshacer")
Ver ($r.c -eq 0 -and $latin.GetString([System.IO.File]::ReadAllBytes($ini)) -ceq $t0 -and -not (Test-Path (Join-Path $sider "modules\Estudio.lua"))) "-Deshacer deja sider.ini como estaba y saca el modulo" $r.o

[System.IO.File]::WriteAllBytes($ini, $latin.GetBytes("[sider]`r`nlua.enabled = 1`r`n"))
$r = Correr @("-Sider", $sider)
Ver ($r.c -eq 1 -and $r.o -match "ningun renglon lua.module" -and $latin.GetString([System.IO.File]::ReadAllBytes($ini)) -eq "[sider]`r`nlua.enabled = 1`r`n") "un sider.ini sin modulos: no lo toca" $r.o

Write-Host ("" + $bien + " bien, " + $mal + " mal   (" + $base + ")")
if ($mal -gt 0) { exit 1 } else { exit 0 }
