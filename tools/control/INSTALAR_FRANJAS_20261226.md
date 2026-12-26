# Sumar las franjas del corte con el sol (apagadas) y los renglones que faltan del menú

OK escrito de Agustin: 08:35 del 26/12, tarjeta "¿Sumo las franjas con el sol a esta instalación, apagadas?", respuesta "Sí, sumarlas ahora". Los renglones del menú y los demás shaders son los de `INSTALAR_20261226.md`, que mandó a las 08:18.
Con el juego cerrado. No abrir el juego. G = `D:\SteamLibrary\steamapps\common\eFootball PES 2021`.

## Qué camino seguir
- Agustin escribió "seguí la cola" (08:38): camino A, el de abajo, con el commit fijo y sin cambiar la DLL.
- Solo si Agustin escribe en el hilo **"instalá todo"**: camino B. Es la rama hasta `f6894cd2c58fcde5dcb7b64a3b69579cc2315d05`, compilada, con la DLL nueva. Suma apagados boca con rayos (z857) y sol por estadio (x903), y prendido el arreglo de Alt+Tab v2.
  Igual que A, pero con ese commit en los pasos 2 y 4, y en el paso 3 la carpeta con la DLL y el mapa compilados de ese mismo commit. Los errores de fxc frenan todo igual.
- Si ya se compiló la punta de la rama, no instalar esa DLL sin ese "instalá todo".

## Camino A
Commit fijo: `5fb5958615f0dd6511118d2ddeab67e93a6ee131`. NO usar la punta de la rama: tiene cosas sin aprobar (boca, sol por estadio, Alt+Tab v2, luz del pasto en el 619b). No se compila ni se cambia la DLL.

1. Traer la rama. Los programas se corren desde la punta; el commit fijo va como argumento.
2. fxc: `python tools\instalar\precompilar.py <repo> <git.exe> 302a9625 5fb5958615f0dd6511118d2ddeab67e93a6ee131 <G> <carpeta nueva fuera del juego>`
   Tiene que terminar en `con errores: 0` (incluye la variante de las hojas 3D y el 5f32caac, que usan pes_grass.hlsli). **Si da un error, no instalar nada de esto**, anotar el texto, y él abre con lo que ya está.
3. Copiar `G\d3d11.dll` y `G\d3d11.map` a otra carpeta nueva (así la DLL queda igual).
4. `python tools\instalar\instalar_rama.py <repo> <git.exe> dac0e514 5fb5958615f0dd6511118d2ddeab67e93a6ee131 <G> <carpeta del paso 3> <carpeta del paso 2> --viva 0FC8D8F9 --probar`
   Si dice `PRUEBA BIEN`, lo mismo sin `--probar`. Si dice `ALTO`, no se tocó nada: anotar el motivo y no forzar.
5. Comprobar: `z57 = 0` en el ini, sus 9 valores de las 08:36 igual que antes, y la boca sin cambios. Volver atrás: `instalar_rama.py --volver <G> <carpeta de la copia que imprime>`.
6. Informar: CRC del ini, archivos escritos, carpeta de la copia y resultado de fxc. Decir que ya se puede abrir el juego.
