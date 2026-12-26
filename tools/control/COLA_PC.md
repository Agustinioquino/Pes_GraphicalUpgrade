# Cola de trabajo en la PC de Agustin

Agustin pidió no copiar líneas largas (26/12, 08:18). Cuando él escribe "seguí la cola" en el hilo de la piel, traer la última versión de `claude/project-thread-tc7k1c`, leer este archivo y hacer lo que figure en "Ahora", en orden.

Límites:
- "Seguí la cola" no es permiso para instalar. Una instalación nueva necesita su OK escrito sobre esa instalación.
- No guardar su ini, no borrar archivos, no abrir el juego y no instalar programas.
- Una sola prueba a la vez en el panel. Si otro hilo está probando, esperar.
- Lo que ya está hecho se saltea.

## Ahora
1. Empieza cuando él escribe "listo" (partido nuevo de día). Con el juego abierto y la repetición en pausa: anotar en el registro si el estadio entró en los rayos (líneas "estadio:", con triángulos y dibujos que quedaron afuera). `y890` y `z890` tienen que estar en 0:
   `y890` es la mezcla de la sombra del estadio y `z890` la vista de prueba, y en la DLL 0FC8D8F9 también frenaban ese arreglo (en la D55DA1B4 ya no). Si no están en 0, avisar y no cambiarlos.
   Guardar también las líneas "entrada:" y la segunda de "cadena de intercambio del juego" (Alt+Tab v2).
2. `tools/control/KIT_BLANCO_20261226.md`. Medir también, en una cara al sol y a la sombra (R/G y brillo): w94 0 y 1, x616 y la sombra de la cabeza, de a uno. Es para saber qué agrisa y qué enrojece la piel.
3. **Nada de pasto.** Agustin, 08:31: "lo del pasto para el hilo del pasto". Al terminar 1 y 2, soltar el panel y avisar, para que siga ese hilo.
   No correr ya la parte del ini de `INSTALAR_20261226.md`: sus valores y el preset ya están puestos. Los renglones nuevos del menú entran con el punto 0.
4. `tools/control/INSTALAR_SOL_20261226.md`: solo si él escribe "instalá el sol". Va antes que 1 y 2 si el juego está cerrado.

## Rayos livianos (x905): no instalar la DLL `dll_e7fa0ed_rayos_livianos`
Esa rama lee `g_cfg.live[905]` con `kParamCount` en 904: lee fuera de la tabla y el ini ignora x905. Corregido en la rama principal (`kParamCount` 906). Compilar de nuevo desde ahí cuando toque.
Fila nueva = subir `kParamCount` en `src/core.h`. Próxima libre: 906.

## Hecho
- 26/12 17:50: tabla de sol real, 551 estadios por carpeta, en `B:\VisualPes21\estadios\estadios_sol_carpetas.txt`. Sin copiar al juego.
- 26/12 08:57: camino B, f6894cd2, DLL D55DA1B4, ini 7F2497CE (copia `backup_f6894cd2`). Sin ver en el juego.
- 26/12 08:40: franjas con el sol apagadas, 5fb59586, misma DLL 0FC8D8F9, ini 321CCC70 (copia `backup_5fb59586`).
- 26/12 08:36: 9 valores de pantalla en su ini y preset `pasto_anterior.ini` (su pasto de las 05:49).
- 26/12 08:27: DLL y 10 shaders de 254ca44b (copia `backup_20261226_rama254ca44b`).
- 26/12 08:32: estadio en los rayos, 8d864404, DLL 0FC8D8F9 (copia `backup_20261226_estadio_agujeros`). Falta verlo en un partido nuevo.
