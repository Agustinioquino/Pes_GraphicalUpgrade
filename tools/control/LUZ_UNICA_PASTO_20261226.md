# Luz única del pasto (w444), 26/12

Pedido: que todo el pasto reaccione igual según el sol real y un poco la cámara; luz que cruza la hoja, sombras y brillo de algunas hebras.
En vivo, misma repetición, sin guardar el ini, sin cámara libre, sin cerrar el juego.

## 0. Primero, la sombra de contacto (pedido de Agustin: "guarde algo en el ini, revisa la sombra de contacto antes")
Agustin guardó el ini: anotar su CRC nuevo, copiarlo a un respaldo y partir de esos valores. No escribirlo.
La que llega a la luz es la fila 52, en el pase del sol. La 387 w no llega: se deja como la tenga él.
- `pes_contact3.hlsli`: CRC32 30FC4F25, 18997 bytes. Lo incluyen los 7 shaders del sol: pasar los 7 por fxc antes de copiar. Respaldar el vivo y sumarlo a `volver_atras.py`.
- Anotar los valores vivos de 52, 526 y 539 y el lente (|proyección y|) y la distancia de la toma.

Fotos en la misma toma, con recortes del pie contra el pasto, medias, borde del short, manos y pelota:
1. C0: como está
2. C1: 52 w 0 (sin contacto)
3. C2: 52 w 1, 526 x 2, 539 z 0
4. C3: 52 w 1, 526 x 2, 539 z 1
5. C4: C3 con 539 x 0.7, 539 y 6
6. Vistas 526 x 3 (cuánto oscurece) y 526 x 6 (magenta: el rayo mide menos de un pixel), con 539 z en 0 y en 1. Después volver 526 x a 2.

Medir cuántos píxeles de jugador y de pasto cambian más de 2 % entre C1 y cada una. Buscar rayas sueltas, puntos y sombra despegada del pie.
Dejar la mejor de C2 a C4 y seguir con la luz del pasto.

## Cargar la luz del pasto
- `619b86cb5691cdce-ps_replace.txt`: CRC32 E9ADB375, 284111 bytes. fxc primero; respaldar el vivo y sumarlo a `volver_atras.py`. Tarda unos 4,5 min.
- Si ya está cargado (mismo CRC), no copiarlo de nuevo.

## Fotos en la misma toma (repetición quieta; si se movió, repetir el par)
1. L0: w444 0 (como antes)
2. L1: w444 1, 81 w 0, 413 w 0 (esas dos son la luz por hoja vieja: con la única se suman dos veces)
3. L2: L1 con 886 y 0.6 y 886 z 0.8
4. L3: L1 con z444 0, w434 1

## Medir en cada una
- Pasto al sol: cercano / medio / lejano. Meta: menos de 10 % entre distancias, y matiz a menos de 3 %.
- Puntas / fondo entre hojas de cerca, y cuántos píxeles quedan a más de 3 veces la mediana (hebras encendidas: pocas, 1 a 5 %).
- Pasto a la sombra: no tiene que cambiar.
- ms por cuadro.
Recortes en `B:\VisualPes21\imagen_maxima\fotos\recortes\luz_pasto`. Dejar puesta la mejor de L1 a L3. Decir con franqueza lo que no se note.


## Si la imagen se rompe (pasto plano y amarillo, sin hojas 3D, pelota blanca, cuadro cerca de 40 ms)
Pasó dos veces el 26/12. No cambiar nada en ese momento. En orden:
1. Anotar la hora y copiar las últimas 400 líneas de `G\PES21FX\PES21FX.log`. Buscar "pasto", "sin", "recarga", "error", "medidor", "bypass".
2. GET /api/datos y las filas vivas 104, 407, 410, 412, 63, 889 y 434, comparadas con los valores de antes.
3. Foto y vista 615 x 9 (materiales).
4. Esperar 60 s sin tocar nada y repetir 2 y 3.
5. Revisar en el registro las dos roturas anteriores (tanda de sombras S2b a S4 y los efectos extra del pasto) por la hora de las fotos.
Ninguna foto rota se usa para comparar: repetir ese par.
