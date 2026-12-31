**YA INSTALADO el 26/12 a las 18:15** (3ae6db7b, prendido). No repetir.

# Sol real por estadio: clave por carpeta y tabla de 551 estadios

**Solo si Agustin escribe en el hilo "instalá el sol".** Con el juego cerrado; no abrirlo. G = `D:\SteamLibrary\steamapps\common\eFootball PES 2021`.
Instalado hoy: f6894cd2, DLL D55DA1B4. Commit nuevo, fijo: `5f8ca44c164fc8e236522f488093f8eab05067b5` (no la punta). No cambia ningún shader ni el ini.

1. Traer la rama y compilar ese commit: `compilar.ps1 -Commit 5f8ca44c164fc8e236522f488093f8eab05067b5`.
2. `python tools\instalar\instalar_rama.py <repo> <git.exe> f6894cd2 5f8ca44c164fc8e236522f488093f8eab05067b5 <G> <carpeta con la DLL y el mapa nuevos> <carpeta vacía> --estadios B:\VisualPes21\estadios\estadios_sol_carpetas.txt --viva D55DA1B4 --probar`
   La prueba tiene que decir `PRUEBA BIEN` y nombrar **cuatro** archivos: `d3d11.dll`, `d3d11.map`, `modules\PES21FX_match.lua` de su Sider y `PES21FX\estadios_sol.txt`, con la cantidad de renglones de la tabla.
   Si falta el .lua ("no se toca") o dice `ALTO`: no instalar y anotar el motivo. Sin el .lua la DLL no sabe la carpeta y el sol por estadio no haría nada.
3. Lo mismo sin `--probar`. Verificar CRC, que el ini siga en 7F2497CE (o el CRC que tenga en ese momento, si él guardó) y que la boca no se tocó. Copia: `PES21FX\backup_5f8ca44c`; volver: `--volver <G> <esa carpeta>`.
4. Queda apagado (x903 = 0).

## Con el juego abierto, después de los puntos 1 y 2 de la cola
Partido nuevo de día. `PES21FX_match.ini` tiene que traer `stadium_path` con la carpeta del estadio. Prender por el panel `903 0 1` (sin guardar) y anotar la línea "sol por estadio:" del registro:
carpeta, altura y rumbo del sol, y lo que traía el juego. Foto con 0 y con 1, misma toma. Si la sombra sale del lado contrario al de una foto real de ese estadio, el lado de la cámara está al revés: sumar 180 al rumbo de ese renglón.
Volver a 0 al terminar.
