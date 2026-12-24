# Página del menú en modo juego

Es la misma página de la vista previa del menú nuevo, sin su estadio ni su jugador 3D: atrás se ve el juego y todos los datos
se le piden al programa (o a la DLL) por mensajes. No guarda ninguna lista de jugadores.

- `juego.js`: reemplaza al visor de la vista previa. Trae el puente con el programa (`PUENTE.pide('arbol' | 'jugador <id>' | 'listas' | 'registro <texto>')`), arma países, ligas, equipos, mejores medias y más prometedores con lo que contesta el lector de la base, y deja en objetos lo que el menú le pedía a la escena 3D (cámara, animación, hora, clima) para que después lo lea el juego.
- `juego.css`: fondo transparente y lo que no va en el juego.
- `armar_juego.py`: arma la carpeta `pub_juego/` a partir de la vista previa ya armada (`pub/index.html` y `menu.js`, cuya fuente está en los archivos del proyecto, `body_mod/menu_nuevo_fuente`). Cambia solo los lugares donde la vista previa leía sus propios archivos de jugadores y los textos que hablaban de la vista previa.

Parámetros de la dirección: `?juego=1` siempre; `&registro=1` anota en el registro del programa cada tecla, clic y botón del mando que llega; `&tapa=N` cuánto del ancho tapa el fondo oscuro (de fábrica 54).
