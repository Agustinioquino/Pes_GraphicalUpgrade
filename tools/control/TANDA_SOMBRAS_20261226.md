# Tanda de sombras y pasto, 26/12 (en vivo, misma repetición)

Sin guardar el ini, sin mover la cámara, sin cámara libre, sin cerrar el juego. Si la toma cambió o el juego se cerró: parar y avisar.

## A. Shaders (rama claude/project-thread-tc7k1c)
- `619b86cb5691cdce-ps_replace.txt`: CRC32 B2CB1E82, 277195 bytes
- `5e92f2343848915a-ps_replace.txt`: CRC32 C88025CD, 31451 bytes

Nadie los compiló todavía: pasarlos por fxc con los includes del repo antes de copiar. Con error no se copian; anotar la línea exacta.
Si git cambió los fines de línea el CRC no coincide: decirlo y no seguir. Respaldar los vivos y sumarlos a `volver_atras.py`.
Copiar los dos juntos y una sola vez: el 619b tarda unos 4,5 min y cada copia reinicia la cuenta. Esperar la línea de recarga del log.

## B. Pasto cercano lima
Meta: cercano / lejano hasta 1,15 en luz, y el mismo matiz (rojo/verde y azul/verde a menos de 3 %). De a uno y midiendo:
886 z en 1.5, 1.0, 0.7, 0.4; después 413 w y 81 w a la mitad. Dejar la combinación con menos cambios. No bajar la cantidad de hojas.

## C. Fotos: `sombras_reales_pasto_20261226.txt`
Agustin tenía apagadas 568 x, 88 y y quizá 387 w. Anotar 568 x, 88 x, 88 y, 387 w y 52 w; prenderlas solo para cada par y volverlas a su valor.
Recortes al 200 % (piernas, medias, botín contra el pasto, pelota) y porcentaje de píxeles que cambian más de 2 %.
- S1a / S1b: con z434 en 0 la sombra de contacto no debería cambiar al jugador; con 1, sí
- S2a / S2b: en la piel
- S3a / S3b: decir también si oscurece o aclara
- S4 y S5: solo en lo que está metido en el pasto, sin rayas sueltas más arriba
- S6 y S7: arena y recortes entre las hojas, sin titileo

Al final: z434 1, w434 1, z444 1, y los interruptores de Agustin como estaban.

## D. Límites
250 ms por cuadro, 7,7 GB de memoria de video, 80 grados. Anotar ms antes y después.
Recortes en `B:\VisualPes21\imagen_maxima\fotos\recortes\sombras`. Decir con franqueza lo que no se note.
