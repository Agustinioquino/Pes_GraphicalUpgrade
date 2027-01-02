# Entorno de pruebas: grabar un dibujo del juego y volver a hacerlo afuera

Sirve para probar un cambio de shader (luz, sombras, piel, pelo, pasto, color) con los datos REALES de un cuadro del juego, sin abrir el
juego y sin la PC de Agustin. No reemplaza la prueba final en el juego: la acorta.

## Como funciona

1. **Grabar** (una vez, con el juego abierto y la DLL que trae `src/cuadro.cpp`): el panel del mod guarda UN dibujo con todo lo que
   necesita: shaders originales del juego, constantes, texturas, malla, estados y el destino antes y despues.

       curl -X POST "http://127.0.0.1:21021/api/cuadro?ps=619b86cb5691cdce&nombre=luz_dia_messi"
       curl "http://127.0.0.1:21021/api/cuadro"          # como va

   Queda en `PES21FX\capturas\cuadros\<nombre>.pesdraw`. Opciones: `vs=<hash>`, `min=<indices minimos>` (para quedarse con la malla
   grande: la cara y no un ojo), `saltar=<n>` (pasar n dibujos de ese shader antes), `nota=`.
   Que shader dibuja cada cosa en este cuadro: `GET /api/inventario`.

2. **Redibujar** (en la nube o en cualquier Windows):

       redibujar <dibujo.pesdraw> --cso <carpeta de shaders compilados> [--ps mio.cso] [--original] [--ini "x140=0,y68=0.5"] [--salida prefijo]

   - sin `--ps`: usa el shader del mod que estaba puesto (`<hash>-ps_replace.cso` de `--cso`), o el del juego si no habia reemplazo
   - `--original`: el pixel shader del juego (para comparar mod contra original con los mismos datos)
   - `--ini`: cambia opciones del menu (filas de la tabla t120) sin tocar el archivo
   - escribe `<prefijo>_redibujo<i>.npy` y `<prefijo>_juego<i>.npy` (float32 RGBA, lineal, HDR) y dice la diferencia contra lo que dibujo el juego

   La primera corrida de cada dibujo, sin cambiar nada, **tiene que dar diferencia ~0**: es la prueba de que el entorno copia al juego.

## En la nube (sin placa de video)

    tools/pruebas/cuadro/nube.sh preparar          # instala Wine + Mesa, compila y corre las 3 pruebas de ida y vuelta
    tools/pruebas/cuadro/nube.sh cso /tmp/cso      # shaders del mod compilados con fxc (rama build-<rama>)
    tools/pruebas/cuadro/nube.sh redibujar /mnt/project-files/cuadros/luz_dia_messi.pesdraw --cso /tmp/cso/shadercso --salida /tmp/luz

Probado el 25/12: los shaders reales del mod (619b, 5ce3, GTAO) cargan y corren; el de composicion 619b tarda 16 s la primera vez y 0.3 s despues.
Un shader nuevo se compila con fxc en GitHub (`build.yml`) o en la PC de Agustin; el compilador de Wine solo sirve para shaders chicos.

## La sesion completa

1. En la PC, con un partido de dia en repeticion pausada: `python tools/control/cuadros_grabar.py B:\\VisualPes21\\cuadros --jugador Messi`
   (6 tomas: cara de frente, dos perfiles, nuca, cuerpo y camara de juego; cada una con foto comun al lado).
2. `python tools/pruebas/cuadro/empaquetar.py achicar B:\\VisualPes21\\cuadros` y pasar las partes a `/mnt/project-files/cuadros/`.
3. En la nube: `empaquetar.py armar`, `nube.sh redibujar ...` sin cambiar nada (tiene que dar ~0) y despues con `--ini "x901=1"` o `--ps`.
4. `python tools/pruebas/cuadro/medir_luz.py base_redibujo0.npy opcion_redibujo0.npy --salida hoja.png`: sol contra sombra, color de la
   sombra y piel contra el blanco de la camiseta, en luz lineal de verdad, y la hoja para mirar con zoom.

## Reglas

- Los `.pesdraw` traen texturas del juego: **no van al repositorio** (es publico). Viven en la PC de Agustin y en `/mnt/project-files/cuadros/`.
- Es UN dibujo, no el cuadro entero. Para luz, sombra y piel ya compuesta se graba el dibujo de composicion (`619b86cb5691cdce`): sus
  entradas son el G-buffer, las sombras y la tabla de opciones de ese cuadro. Para el material de la cara, el dibujo de la cara (`5ce3ed8702271bc1`).
- Hoy NO se pueden repetir: dibujos con teselacion o hebras (el mod pone ahi shaders propios que el archivo todavia no guarda), dibujos
  indirectos (pasto v3) y mallas que el mod cambia por otra (LOD de caras).
- Tope de memoria por dibujo: 1.5 GB de copias; lo que no entra queda afuera y el archivo lo dice (`fuera_por_memoria`).
- Lo que se decide con esto se confirma despues en el juego (regla del proyecto).

## Archivos

- `cuadro_grab.h`: grabador (lo usa la DLL y la prueba). Formato "PESCUAD1": trozos `{tag, a, b, bytes, datos}`.
- `redibujar.cpp`: repite el dibujo. `prueba_ida_vuelta.cpp`: dos escenas de prueba sin el juego (texturas comprimidas, cubo, sombra en
  arreglo, dos destinos, instancias). `nube.sh`: arma el entorno en Linux. `CMakeLists.txt`: para compilar en Windows.
