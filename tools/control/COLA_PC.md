# Cola de trabajo en la PC de Agustin

Agustin pidió no copiar líneas largas (26/12, 08:18). Cuando él escribe "seguí la cola" en el hilo de la piel, traer la última versión de `claude/project-thread-tc7k1c`, leer este archivo y hacer lo que figure en "Ahora", en orden.

Límites:
- "Seguí la cola" no es permiso para instalar. Una instalación nueva necesita su OK escrito sobre esa instalación.
- No guardar su ini, no borrar archivos, no abrir el juego y no instalar programas.
- Una sola prueba a la vez en el panel. Si otro hilo está probando, esperar.
- Lo que ya está hecho se saltea.

## Instalado el 28/12 a las 04:xx (OK "instalá y guardá el parpadeo")
Commit `dfb674b0`, DLL `AB6FFCCB`, .map `C07F2A27`, ini `D1CA15D5` (w331 = 1), copia `PES21FX\backup_dfb674b0`. `PES21FX_rules.ini` vivo es el SUYO más la regla e448 (`25545F40`): tiene dos renglones del iris (`srv = 23` y `24`, pes_iris_polar_luz) que no están en la rama. Al instalar usar `--dejar PES21FX/PES21FX_rules.ini` hasta que se suban.
`compilar.ps1` deja el repo con `--depth 1`: antes de `instalar_rama.py` hacer `git fetch --unshallow`.
Cuando escriba "listo" (repetición en la Alta, en pausa, partido de día): `w331` 0 / 1 / 0 / 1; `rebote_motor_20261227.txt`; que él mueva la cámara cerca de un jugador y leer "personas pegadas a la camara (30 s)" y "camara en movimiento"; repetir 69758ab9, 66917213, 619b86cb y 68d58aa8; `pasada_shaders.py` en la Alta y con `--mover`.

## Ahora
0. INSTALADO el 27/12: commit 4754fcaa, DLL viva `5B7DF3A7`, copia `PES21FX\backup_4754fcaa`. Las filas 904 a 907 ya existen. Cuando él escribe "listo" (repetición en pausa, partido de día), con el `control.py` de esta rama:
   (27/12 21:00, Agustin: "si estas usando la camara libre estas enfocando a messi") NO usar la cámara libre ni `--jugador`: apunta mal. Solo `python control.py fotos camara_suya_20261227.txt <carpeta>`, con la cámara de la repetición que él tenga puesta. Baja = cuerpo, Alta = rostro o pelota con zoom.
   Medir R/G de la piel al sol y a la sombra (meta 1.54 a 1.89). `antes` y `antes_otra_vez` tienen que dar iguales; si no, la imagen se movió y no vale.
   No se guarda nada. Si una toma sale mal encuadrada, copiar las líneas "camara libre:" del registro de ese momento. Al terminar 0 y 1, soltar el panel para el hilo del pasto.
1. Empieza cuando él escribe "listo" (partido nuevo de día). Con el juego abierto y la repetición en pausa: anotar en el registro si el estadio entró en los rayos (líneas "estadio:", con triángulos y dibujos que quedaron afuera). `y890` y `z890` tienen que estar en 0:
   `y890` es la mezcla de la sombra del estadio y `z890` la vista de prueba, y en la DLL 0FC8D8F9 también frenaban ese arreglo (en la D55DA1B4 ya no). Si no están en 0, avisar y no cambiarlos.
   Guardar también las líneas "entrada:" y la segunda de "cadena de intercambio del juego" (Alt+Tab v2).
2. `tools/control/KIT_BLANCO_20261226.md`. Medir también, en una cara al sol y a la sombra (R/G y brillo): w94 0 y 1, x616 y la sombra de la cabeza, de a uno. Es para saber qué agrisa y qué enrojece la piel.
3. **Nada de pasto.** Agustin, 08:31: "lo del pasto para el hilo del pasto". Al terminar 1 y 2, soltar el panel y avisar, para que siga ese hilo.
   No correr ya la parte del ini de `INSTALAR_20261226.md`: sus valores y el preset ya están puestos. Los renglones nuevos del menú entran con el punto 0.
4. Sol real (ya instalado, x903 = 1), en la misma partida nueva: líneas "sol por estadio:" del registro (cuántos estadios, carpeta, altura, rumbo y lo que traía el juego), `stadium_path` en
   `PES21FX_match.ini`, y una foto con x903 en 0 y otra en 1, misma toma, sin guardar. Dejar al final el valor que tenía.
   Correr KIT_BLANCO y la piel con el sol que él tenga puesto, sin cambiarlo en el medio.

## Rayos livianos (x905): no instalar la DLL `dll_e7fa0ed_rayos_livianos`
Esa rama lee `g_cfg.live[905]` con `kParamCount` en 904: lee fuera de la tabla y el ini ignora x905. Corregido en la rama principal (`kParamCount` 906). Compilar de nuevo desde ahí cuando toque.
La DLL viva 0E9176CB (3ae6db7b) también viene con 904: ahí x905 no se puede prender ni desde el ini ni desde Insert, y la lectura de más cae en un dato que da siempre apagado. Sin apuro.
Fila nueva = subir `kParamCount` en `src/core.h`. Próxima libre: 911.

## INSTALADA el 27/12 (4754fcaa): tanda "sombra sin rojo" del 26/12 a la noche
DLL nueva (kParamCount 908) + `619b86cb5691cdce-ps_replace.txt` + `pes_lightmeter_cs.hlsl` + `viento_estadios.txt` + menús. Entra apagada (906 en 0) y se prueba en vivo:
- `y906` 0 / 1: tono conservado en la sombra (toda la imagen). `x906` 0 / 1: sin los tintes rojizos de la piel tapada. Medir R/G de la piel a la sombra; meta 1.54 a 1.89.
- `z906` 0 / 1: tribunas con su color (necesita 890 y los rayos). En el registro: "medidor de luz: color de las tribunas".
- Sudor: línea "sudor 2 (60 s)", ahora dice en cuántos jugadores leyó la resistencia y si reconoció la posición.
- Un preset guardado antes por número (`stadium_62.ini`) sigue valiendo y el registro avisa; los nuevos se guardan con la carpeta del estadio.

- 26/12 21:00: se suma lo que estaba apagado. `x902` (tribuna a la sombra), el color de tribunas y el límite de la sombra de contacto en el público buscaban el tipo 2 (calcomanías del pasto): ahora tipos 0 y 1 sin marca de material. Cinco presets `nuevo_*.ini` (todo junto, sombras, kit, piel, tribunas), no se aplican solos.
- Pasto (u0pb22, eae2e2ef, ya junto): fila 904, todo en 0 (`x904` matas sin cuadrícula, `w904` igualar matas y hojas 3D, `y904` lupa, `z904` vista en media pantalla). `498b30`, `18afff` y `pes_grass.hlsli` van juntos. Se ve recién al reiniciar el juego; lo prueba el hilo del pasto.
- Tecla de la vista original: Agustin no tiene Pausa (20:56). En su ini ya quedó `tecla_original = VK_END` (Fin), vale desde que reabra el juego; F9 descartada. Con el juego cerrado, confirmar que el renglón siga así (guardar desde el menú puede devolverlo a Pausa) y buscar `0x23` en los `.lua` activos de `Dream Patch Sider\modules`. Si alguno la usa sola, avisar.
- En `COLA` 1 a 4 seguir igual. El hilo del pasto usa el panel desde las 20:57: esperar a que lo suelte.
- Tabla del sol con 603 estadios: usar la de ESTA rama (`package/PES21FX/estadios_sol.txt`), no `estadios_sol_603_listo.txt`: en esa, `Classic\El Monumental` quedó con GMT -7 (es -3, el sol salía 4 horas corrido) y faltaba el crédito a OpenStreetMap. Copiarla también necesita su OK.

## Hecho
- 26/12 18:15: sol real por estadio, 3ae6db7b, DLL 0E9176CB, ini 3EDF9AC5 y después x903 = 1 (copias `backup_3ae6db7b` y `backup_sol_20261226`).
- 26/12 17:50: tabla de sol real, 551 estadios por carpeta, en `B:\VisualPes21\estadios\estadios_sol_carpetas.txt`. Sin copiar al juego.
- 26/12 08:57: camino B, f6894cd2, DLL D55DA1B4, ini 7F2497CE (copia `backup_f6894cd2`). Sin ver en el juego.
- 26/12 08:40: franjas con el sol apagadas, 5fb59586, misma DLL 0FC8D8F9, ini 321CCC70 (copia `backup_5fb59586`).
- 26/12 08:36: 9 valores de pantalla en su ini y preset `pasto_anterior.ini` (su pasto de las 05:49).
- 26/12 08:27: DLL y 10 shaders de 254ca44b (copia `backup_20261226_rama254ca44b`).
- 26/12 08:32: estadio en los rayos, 8d864404, DLL 0FC8D8F9 (copia `backup_20261226_estadio_agujeros`). Falta verlo en un partido nuevo.
