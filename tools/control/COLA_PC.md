# Cola de trabajo en la PC de Agustin

Agustin pidió no copiar líneas largas (26/12, 08:18). Cuando él escribe "seguí la cola" en el hilo de la piel, traer la última versión de `claude/project-thread-tc7k1c`, leer este archivo y hacer lo que figure en "Ahora", en orden.

Límites:
- "Seguí la cola" no es permiso para instalar. Una instalación nueva necesita su OK escrito sobre esa instalación.
- No guardar su ini, no borrar archivos, no abrir el juego y no instalar programas.
- Una sola prueba a la vez en el panel. Si otro hilo está probando, esperar.
- Lo que ya está hecho se saltea.

## Ahora
1. **Falta la parte del ini de `INSTALAR_20261226.md`, con el juego cerrado** (él mandó la línea a las 08:18; la DLL y los shaders ya están). La DLL viva cambió a 0FC8D8F9 y el instalador
   compararía contra otra: copiar `G\d3d11.dll` y `G\d3d11.map` a una carpeta nueva y pasar esa carpeta como `<repo>\build\Release`. Así la DLL queda igual y solo entran respaldo, presets, valores y menú:
   `python tools\instalar\instalar_tanda_20261226.py --todo <repo> <git.exe> 302a9625 <G> <carpeta con las copias> <carpeta de precompilar.py, o una vacía> --probar`, y si dice `PRUEBA BIEN`, sin `--probar`.
   Si avisa `el ini ya no está`, `ALTO` u otra cosa: no forzar, anotar el motivo.
   Usar el commit 302a9625, NO la punta de la rama: la punta tiene cosas que él todavía no aprobó (boca, sol por estadio, Alt+Tab v2, ajustes de pasto).
2. Mirar en el ini vivo `y890` y `z890`: tienen que estar en 0. `y890` ya era "Sombra del estadio" y `z890` la "Vista de prueba"; en la DLL 0FC8D8F9 también frenan el arreglo de los huecos.
   En la rama ya se pasó a `w903`. Si no están en 0, avisar y no cambiarlos.
3. Con el juego abierto y la repetición en pausa: `tools/control/KIT_BLANCO_20261226.md`.

4. Tabla de estadios para el sol real (sin abrir el juego): completar `package/PES21FX/estadios_sol.txt` con los estadios que él tiene instalados, a partir de lo juntado en
   `B:\VisualPes21\estadios`. Formato y ejemplo, en la cabecera del archivo. Dejarlo en `/mnt/project-files/estadios_sol/` o en su PC y avisar; no copiarlo al juego.
   - `rumbo` = hacia dónde mira la cámara de TV (0 norte, 90 este). Sale del eje largo de la cancha en OpenStreetMap: eje + 90 o eje - 90. Si no se sabe de qué lado está
     la cámara, elegir la que mira más al este (la platea principal suele estar al oeste, con el sol de tarde a la espalda) y anotarlo en el nombre con "(lado supuesto)".
   - `GMT` = hora legal en verano. Coordenada que no se pudo comprobar: no poner el renglón.

## Hecho
- 26/12 08:27: DLL y 10 shaders de 254ca44b (copia `backup_20261226_rama254ca44b`).
- 26/12 08:32: estadio en los rayos, 8d864404, DLL 0FC8D8F9 (copia `backup_20261226_estadio_agujeros`). Falta verlo en un partido nuevo.
