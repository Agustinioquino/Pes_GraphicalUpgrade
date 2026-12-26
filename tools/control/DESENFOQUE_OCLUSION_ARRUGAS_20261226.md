# Tanda en vivo 26/12: desenfoque, oclusion una por una, arrugas del kit

Juego ABIERTO, repeticion en pausa, camara del juego. **No guardar el ini, no instalar, no reiniciar.** No mover la repeticion ni la camara.
Si KIT_GRIS_20261226.md esta corriendo, terminarla primero. Regla de siempre: si la imagen se rompe, anotar lo que pide el final de KIT_GRIS y esperar 60 s.

## 0. Antes
- Anotar los valores vivos de las filas 22, 31, 41, 80, 137, 889, 132, 387, 458, 524, 534, 568, 612, 613, 808 (se devuelven al final).
- Copia de los 7 shaders vivos en `B:\VisualPes21\imagen_maxima\respaldo\tanda_desenfoque\`.
- Comparar el CRC32 de cada vivo con "antes". Si alguno NO coincide, no copiarlo: informar el archivo y seguir con los demas (otro hilo pudo tocarlo).

| archivo | antes | nuevo |
|---|---|---|
| b9d609bc416e6858-ps_replace.txt | 111C76C6 | A188E817 |
| 993cea4b52808534-ps_replace.txt | 93CF124F | EAF89989 |
| 7e647d9c43b453f9-ps_replace.txt | 28CB1433 | A6C2DA89 |
| a41e7343f874154f-ps_replace.txt | 93D3B493 | 4D389B14 |
| c7ae89b63e889007-ps_replace.txt | D1C32F27 | AB6D462C |
| 55297925e0c66085-ps_replace.txt | 2F4746CB | 67A06B8A |
| 619b86cb5691cdce-ps_replace.txt | E9ADB375 | E5323A84 |

(El CRC es del archivo de git tal cual, sin cambiar los finales de linea.)

## 1. Desenfoque
1. D0: foto con los shaders vivos. Copiar del log la ultima linea "bokeh del motor (30 s)".
2. Copiar `b9d609bc...` y `993cea4b...`; esperar en el log "recarga: ... shaders cambiados" sin errores.
3. D1: w889 = 0 (nuevo, sin grano). D2: w889 = 1 (el de antes). D3: w889 = 0 y z41 = 1.6 (lente mas abierta). D4: z41 = 0, x137 = 0, w41 = 1 (el VIEJO solo). D5: x137 = 1, w41 = 1 (los dos: tiene que dar igual que D1).
4. Recortes al 100 % sin achicar: publico, un cartel con letras, borde del jugador contra el fondo. ms de placa de D0, D1, D2, D3.
5. Dejar puesto D1 (w889 = 0, z41 = 0, x137 = 1, w41 como estaba).

## 2. Oclusion: una sola cosa por foto, volviendo a la base entre cada una
Para cada caso: foto normal, foto con la vista 615 = 1 y ms de placa. Medir el cambio (en %) contra la base en: piel a la sombra, camiseta a la sombra, short, pasto junto al botin, pasto lejos, publico bajo el techo.
O0 base. O1 x132 = 0 (GTAO). O2 x612 = 0 (la del juego rehecha). O3 x808 = 0 (rayos). O4 x568 al reves de como esta (capsulas). O5 x387 al reves (corto alcance). O6 x534 = 0 (techos y gradas). O7 w524 = 0 con x524 = 0.01 (pliegues). O8 x613 = 0 (reparto sol / ambiente). O9 x612 = 0 y x568 = 0 juntas. O10 = O0 otra vez: si no da igual que O0, decirlo, las medidas no valen.

## 3. Arrugas del kit
Copiar los 4 shaders de tela y esperar la recarga. A0 z22 = 0 (tiene que verse igual que antes). A1 z22 = 1. A2 z22 = 1.5.
Recortes: camiseta y short del jugador de adelante, y el companero del fondo. Dejar z22 = 1.

## 4. Luz a la sombra: kit, piel y tribuna (al final, porque el 619b tarda 4 a 6 minutos en compilar)
Copiar el 619b UNA sola vez y esperar en el log la linea de la recarga (volver a copiarlo reinicia la cuenta).
L0 todo en 0 (tiene que verse igual que antes). L1 z524 = 1 (kit). L2 z524 = 1 y w80 = 1 (kit y piel). L3 = L2 con z31 = 0.56 (tribuna bajo techo mas oscura y azulada). L4 z31 = 2 (vista de prueba: donde actua). L5 = L3 con z41 = 1.6 (fondo mas borroso).
NO tocar y80: es la fuerza de las costuras cosidas.
Medir en lineal, con blanco = 100: camiseta al sol y a la sombra, short, piel al sol y a la sombra, publico. La cuenta que importa: camiseta al sol dividido camiseta a la sombra (hoy ~10, real 4 a 6), y que el color de la sombra no quede verde.
Dejar puesto L3 para que Agustin lo mire, y decirlo.

## 5. Al terminar
Devolver todo lo anotado en 0 menos lo que dice "dejar". Informar: tabla con los % y los ms, rutas de las fotos y cualquier error del log. No guardar.
