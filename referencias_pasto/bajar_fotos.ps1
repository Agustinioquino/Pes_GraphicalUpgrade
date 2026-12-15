# Baja las fotos de referencia (Poly Haven, Wikimedia Commons, Flickr) a la carpeta fotos\ y arma datos.js para el tablero.
$ErrorActionPreference = 'Stop'
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$raw = Get-Content -Raw -Encoding UTF8 (Join-Path $base 'fotos.js')
$json = $raw.Substring($raw.IndexOf('['), $raw.LastIndexOf(']') - $raw.IndexOf('[') + 1)
$fotos = $json | ConvertFrom-Json
$dir = Join-Path $base 'fotos'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$wc = New-Object Net.WebClient
$ua = 'PESReferenciasPasto/1.0 (https://github.com/Agustinioquino/Pes_GraphicalUpgrade)'
$sb = New-Object Text.StringBuilder
[void]$sb.Append('window.FOTOS_DATA={')
$i = 0; $fallas = 0
foreach ($f in $fotos) {
  $i++
  $dest = Join-Path $dir $f.archivo
  if (-not (Test-Path $dest)) {
    Write-Host ("[{0}/{1}] {2}" -f $i, $fotos.Count, $f.archivo)
    try { $wc.Headers['User-Agent'] = $ua; $wc.DownloadFile($f.url, $dest); Start-Sleep -Seconds 2 }
    catch { Write-Host ("  FALLO: " + $_.Exception.Message); $fallas++; continue }
  }
  $b64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes($dest))
  [void]$sb.Append('"' + $f.archivo + '":"data:image/jpeg;base64,' + $b64 + '",')
}
[void]$sb.Append('};')
[IO.File]::WriteAllText((Join-Path $base 'datos.js'), $sb.ToString())
Write-Host ("Listo: {0} fotos, {1} fallas. Abrir tablero.html" -f ($fotos.Count - $fallas), $fallas)
