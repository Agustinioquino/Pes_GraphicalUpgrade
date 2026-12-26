# Cola de trabajo en la PC de Agustin

Agustin pidió no copiar líneas largas (26/12, 08:18). Cuando él escribe "seguí la cola" en el hilo de la piel, traer la última versión de `claude/project-thread-tc7k1c`, leer este archivo y hacer lo que figure en "Ahora", en orden.

Límites:
- "Seguí la cola" no es permiso para instalar. Una instalación nueva necesita su OK escrito sobre esa instalación.
- No guardar su ini, no borrar archivos, no abrir el juego y no instalar programas.
- Una sola prueba a la vez en el panel. Si otro hilo está probando, esperar.
- Lo que ya está hecho se saltea.

## Ahora
0. **Primero, con el juego cerrado:** `tools/control/INSTALAR_FRANJAS_20261226.md` (él ya dio el OK).
1. Con el juego abierto y la repetición en pausa: anotar en el registro si el estadio entró en los rayos (líneas "estadio:", con triángulos y dibujos que quedaron afuera). `y890` y `z890` tienen que estar en 0:
   `y890` es la mezcla de la sombra del estadio y `z890` la vista de prueba, y en la DLL 0FC8D8F9 también frenan ese arreglo. Si no están en 0, avisar y no cambiarlos.
2. `tools/control/KIT_BLANCO_20261226.md`. Medir también, en una cara al sol y a la sombra (R/G y brillo): w94 0 y 1, x616 y la sombra de la cabeza, de a uno. Es para saber qué agrisa y qué enrojece la piel.
3. **Nada de pasto.** Agustin, 08:31: "lo del pasto para el hilo del pasto". Al terminar 1 y 2, soltar el panel y avisar, para que siga ese hilo.
   No correr ya la parte del ini de `INSTALAR_20261226.md`: sus valores y el preset ya están puestos. Los renglones nuevos del menú entran con el punto 0.
4. Tabla de estadios para el sol real (sin abrir el juego): completar `package/PES21FX/estadios_sol.txt` con los estadios que él tiene instalados, a partir de lo juntado en
   `B:\VisualPes21\estadios`. Formato y ejemplo, en la cabecera del archivo. Dejarlo en `/mnt/project-files/estadios_sol/` o en su PC y avisar; no copiarlo al juego.
   - `rumbo` = hacia dónde mira la cámara de TV (0 norte, 90 este). Sale del eje largo de la cancha en OpenStreetMap: eje + 90 o eje - 90. Si no se sabe de qué lado está
     la cámara, elegir la que mira más al este (la platea principal suele estar al oeste, con el sol de tarde a la espalda) y anotarlo en el nombre con "(lado supuesto)".
   - `GMT` = hora legal en verano. Coordenada que no se pudo comprobar: no poner el renglón.

## Hecho
- 26/12 08:36: 9 valores de pantalla en su ini y preset `pasto_anterior.ini` (su pasto de las 05:49).
- 26/12 08:27: DLL y 10 shaders de 254ca44b (copia `backup_20261226_rama254ca44b`).
- 26/12 08:32: estadio en los rayos, 8d864404, DLL 0FC8D8F9 (copia `backup_20261226_estadio_agujeros`). Falta verlo en un partido nuevo.
