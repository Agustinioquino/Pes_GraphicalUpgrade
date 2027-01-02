# v35 del pelo de Messi (vista previa, no es el juego)

Archivos nuevos: `fisica35.py`, `fisica35_video.py`, `pelo_luz_mov.py`, `pelo_hijos.py`, `zonas_pelo.py` (los cinco van juntos).
Mediciones: `fis_comparar.py`, `fis_frenada.py`, `fis_caida.py`, `fis_fuerzas.py`. `cara_pose.py` es el de la PC. `prev4.py`: el de q6o44g 8420f9a (probado con ese; hair_dom acepta `piel`).

## Correr
1. Hebras: `strands_v34.npz` (si no esta: `groom34.py strands_v24.npz strands_v34.npz`).
2. Fisica: `STR=.../strands_v34.npz FILL=.../fill_v25c.npz TURBF=0.5 BRISA=0.8 RAFAGA=1.5 HEAD_GANI=... fisica35.py sim_dir 9`
   NO mandar valores viejos por entorno (FT, ZETA, KC, KREP, FRIC, VARF, FASEP, TRR, RAIZK, SUELTOS): v35 ya trae los suyos.
   Viento: `WIND_TEST=1 RAMPA=1` en vez de HEAD_GANI. Pruebas: `FRENADA=1` (frena y queda quieto), `CAIDA=1` (levanta el pelo y lo suelta).
3. Dibujo: `fisica35_video.py sim_dir salida.mp4` con el mismo STR / FILL / HEAD_GANI y los valores de la cara de siempre.
   `PELOS=3` pelos por hebra (110 mil). `MEZCLA=0.45` cuanto varian finos y gruesos. `HILOS=n` hilos por proceso si se dibuja con varios.
   Antes de lanzar los procesos en paralelo correr una vez con `SOLO_CARAS=1`: guarda `sim_dir/rebote_reposo_*.npz` para todos.

## Valores por zona (mapa de Agustin: 1 flequillo, 2 arriba adelante, 3 arriba al medio, 4 coronilla, 5 costados y nuca)
`ZHZ` = Hz de cada zona (mas bajo = se mueve mas), `ZFRENO` = freno, `ZSUELTO` = cuanto se despeina y tarda en volver.

## Medido (puntas, p95 en mm, zonas 1 / 2 / 3 / 4 / 5)
| prueba | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| festejo (gani principal, cabeza entera, 4 s) | 16.9 | 13.7 | 13.3 | 9.5 | 2.0 |
| caminar ganando (solo pelo >= 25 mm) | 16.5 | 14.6 | 14.0 | 9.4 | 6.7 |
| chocar los cinco | 8.7 | 8.4 | 8.8 | 3.7 | 3.9 |
| caminar perdiendo | 10.9 | 9.9 | 10.6 | 6.0 | 4.1 |
| abrazo largo | 11.6 | 10.4 | 10.8 | 6.6 | 3.8 |
| viento en rampa hasta 12 m/s (8 s) | 21.1 | 14.3 | 12.6 | 7.6 | 9.1 |

Frenada: el pico llega 2 cuadros despues, 1 rebote (1 a 2), quieto en 0.20 s, 90 % peinado en 0.37 s. Caida desde 17 mm: 0.06 s (una piedra: 0.06 s).
Fuerza de la inercia sobre un pelo de 4 cm: 2.2 uN tipica, 3.3 p95 (pesa 2.6 uN). Las puntas van a 17-19 grados de donde empuja la inercia, un cuadro despues.
Mechones vecinos: parecido 0.85 (v34 0.97). Dentro del mechon 0.95.
Dibujo contra la imagen aprobada (quieto, pelo de arriba): RGB 44 37 36 contra 44 36 34; claros y oscuros p10/50/90 10/32/78 contra 8/30/79.
Al correr la camara 0.1 pixel por cuadro: 0.37 niveles de titileo contra 1.9 del dibujo anterior.
Costo (nube, 4 nucleos, sin placa, 3 vistas de 560 px): 100-110 s por cuadro y 5.4 GB de RAM por proceso.

## Cambios en el video fuera del pelo
- El parpadeo salia al reves (cerrado al empezar y al terminar, abierto en el medio): el clip es aditivo respecto de su primer cuadro. Corregido en `fisica35_video.py`.
- La vista de cerca sigue mas pegada a la cabeza (CAMSUAVE x 0.35): con el zoom la cabeza se salia del cuadro.

## Posibles errores
- Con viento de 12 m/s las puntas se hunden hasta 3 mm en la simulacion; el dibujo las saca a la piel (pueden verse apoyadas).
- El borde claro de los costados (rayas verticales) sigue: viene del peinado / textura, no de la fisica.
- Las zonas 4 y 5 en las pruebas de solo pelo largo dan mas alto que en la cabeza entera (faltan los pelos cortos).
