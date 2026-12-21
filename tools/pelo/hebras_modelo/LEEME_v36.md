# Pelo v36: como se ve (21/12, 19:09 a 19:40 hora local)
Pedido de Agustin: "centrate en el aspecto visual que observas de cambio y se puede mejorar?", "si encontras mas fallos mejor", "revisa erores de antialiasing".
La fisica es la misma (`fisica35.py`, `strands_v34.npz`). Cambian `pelo_hijos.py`, `pelo_luz_mov.py`, `fisica35_video.py` y una linea de `prev4.py` (sa_ref).

| Fallo | Causa | Arreglo |
|---|---|---|
| Franja clara en costado y nuca, pelo gris | brillo blanco x1.8 y todos los pelos con la misma inclinacion | HRK 1.0, HTRT 0.1, inclinacion / tono / brillo propios (INCL, TONOV, BRILLOV) |
| Sombra negra azulada | poco ambiente y con el color del cielo | AMBH 1.6, AMBNEU 0.6; sombra mas blanda lejos (BORRA) |
| Naranja | melanina muy saturada | GRISP 0.30, AZULP 0.6 |
| Pelos quebrados | 83 % de las hebras con una esquina de mas de 30 grados | suavizar (SUAVE 4) + curva al dibujar |
| Grupos de tres iguales | hijos con la misma curva y largo | ONDA 0.9 mm, LARGOV 0.30, JUNTA 0.4 |
| Peine negro en la frente | mechones de hasta 88 hebras naciendo en 1 mm, hebras de 0.65 mm | MECHON 2.3 mm, ANCHOMAX 360, borde mas ralo |
| Cejas, barba y patillas punteadas | se dibujaban como triangulos, un pelo mide menos que una muestra | clase Relleno: van por el mismo dibujo que el pelo; en la cara siguen dando sombra (scL) |
| Borde dentado de la frente | cara y fondo mezclados con 4 muestras | 16 muestras (cub) y dos capas, adelante y atras |

Medido (560 px): costado p90 / p10 8.6 -> 4.3 (fotos 2.2 a 2.4). Camara corrida 0.1 pixel, salto medio en niveles de 255 (v35 -> v36): cejas 3.4 -> 1.8, barba 9.0 -> 2.8, costado 3.8 -> 2.1, arriba 2.8 -> 2.4.
En la nube: 45 a 56 s por cuadro con 2 vistas y dos procesos. Sin probar en la placa.

Correr: igual que v35. HRK, HTRT, HROUGH y KCE los fija `pelo_luz_mov.py` aunque el lanzador mande los de v35 (para probar otros: HRK_V36, etc.). Los `rebote_reposo_*.npz` de v35 sirven.

Falta: borde de la barba muy marcado, cejas oscuras y parejas, contorno liso, punto negro en la coronilla.
