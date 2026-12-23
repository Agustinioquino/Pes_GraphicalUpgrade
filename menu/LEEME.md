# Menú nuevo de Editar jugador (DLL aparte)

Agustin, 22/12: "no quiero formatos de konami quiero que sea este menu"; "si necesitas el navegador esta bien pero la idea es que
tome bien los datos propio del juego"; "tiene que ser variabel no todas las bases de datos son iguales"; "podemos separar este
trabajo de la dll de graficos?" (sí: esta carpeta no depende de `src/` ni de `d3d11.dll`).

## Qué hay

- `src/menudatos.cpp` / `.h`: lee la base que cargó el juego (cualquier parche) y arma lo que piden las pantallas: países, ligas,
  equipos, planteles, los 108 valores de cada jugador, apariencia, botines y guantes. No escribe nada. Sin Windows: se prueba afuera.
- `src/menudatos_tablas.inc`: tablas sacadas del exe (lector de Player.bin y fórmula de la media). Se generan con `herramientas/tablas_gen.py`.
- `prueba/prueba.cpp`: lee una base y escribe `arbol.json`, `listas.json` y `jug.json`.

## Probar afuera del juego

    g++ -std=c++17 -O2 -Wall -Wextra -o prueba menu/prueba/prueba.cpp menu/src/menudatos.cpp menu/src/inflate.cpp -Imenu/src
    ./prueba <carpeta con los .bin> <carpeta de salida> 7511 4522

Comprobado el 22/12 contra los JSON de la vista previa (hechos con Python): iguales, dato por dato, en la base de Agustin
(Dream Patch: 27.192 jugadores, 748 equipos, 28 ligas, 23 países) y en la de Konami (17.782 jugadores, 661 equipos, 25 ligas).

## Lo que falta (nada de esto está instalado)

1. La DLL del menú: ventana propia encima del juego con la página del menú, cargada por un módulo de Sider.
2. El puente página <-> juego (pedir datos, cambiar valores con las funciones del juego, pedir animaciones al jugador del Editar).
3. Abrirse sola en Editar jugador, ocultar la pantalla vieja y dejar el mando / teclado solo para el menú nuevo.
4. Leer los cambios del archivo EDIT desde la memoria del juego (hoy se lee la copia de la base que deja `edit21_db.lua`).

## Prueba de manejo (teclado, mouse y mando)

`PES21Menu.exe --pagina <carpeta de la página en modo juego> --prueba <carpeta de salida>` con el juego abierto: pone el juego al frente, toma el foco, manda cinco flechas y un clic a la página, espera 10 s por el mando, deja tres capturas (`1_antes.bmp`, `2_teclas.bmp`, `3_clic.bmp`) y cierra solo. En `PES21Menu.log` queda qué le llegó a la página, de quién era el foco y cuántos cuadros por segundo dibujó la página. Solo manda teclas si el foco es de su propia ventana.

El árbol trae ahora un sexto dato por jugador, la promesa (cuenta propia, no del juego), para armar "Más prometedores" sin ninguna lista guardada.

## Adentro del juego

`PES21MenuJuego.dll` es el mismo programa como DLL. La carga `sider/PES21Menu.lua` (una línea en sider.ini) desde `modules\PES21Menu\`, junto con `PES21Menu.ini` (tecla) y la carpeta `pagina`. No engancha ni llama ninguna función del juego ni de Sider: un hilo propio espera la tecla (F9) con el juego al frente, abre el menú encima y al cerrarlo (la misma tecla, o Salir) devuelve el teclado al juego. Lo único que lee de la memoria del juego es la clave del jugador en edición (edit::Manager +0xe0), con ReadProcessMemory sobre el propio proceso, para abrir directo en ese jugador. Registro: `PES21Menu.log` al lado de la DLL.

Falta: abrirse solo al entrar a Editar jugador y ocultar la pantalla vieja, que el mando no mueva el menú del juego, leer lo editado en el archivo EDIT y escribir los valores.
