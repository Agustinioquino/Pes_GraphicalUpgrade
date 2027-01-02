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

## Segunda vuelta (21/12 noche, regla de Agustin: "busca fotorealismo")

Cada cambio se compara con sus fotos (`/mnt/project-files/pelo/referencias_agustin_20261221`), mismo angulo y luz.

| Falla | Causa | Arreglo |
|---|---|---|
| Contraluz rubio casi blanco | la luz cruzaba el pelo sin tenirse lo suficiente | `KTT` 0.34 (cuanta cruza) y `KABS` 2.5 (cuanto la tine), fijos en `pelo_luz_mov.LUZ` |
| Brillo azulado arriba (rojo / azul 0.65, foto 1.18) | reflejo del cielo sin neutralizar | `AMBNEU` 0.9 -> 1.13 |
| Franjas horizontales en la nuca y los costados, con cualquier luz | las raices vienen en hileras y en mechones de ~3 mm (tarjetas del juego) | `FILAS` 3 mm: cada pelo corto se corre sobre el cuero, y largos mas variados |
| Nuca en punta en V | estaba en las hebras, en la textura de la cara y en la sombra horneada (`own`, canal azul) | `NUCA_Y` 1.640 + `nuca_tex36.py` (textura nueva y `_mascara.png`) |
| Patilla maciza hasta la barba | idem: hebras, relleno y textura | `PATILLA_Y` 1.688: se pierde de a poco delante de la oreja |
| Barba color paja y pareja | poca melanina, 18 % de canas, todos los pelos iguales | melanina x1.5, `GRIS_BAR36` 0.07, menton doble, largos y gruesos mezclados. Mide 0.25 de la piel, como la foto |
| Cejas en bloque | todos los pelos iguales | 25 % menos pelos, mas finos, tono propio |
| Noche plana | cuatro reflectores iguales | `luces36.py`: una imagen lineal por luz, pesos 1 / 0.2 / 0.9 / 1.1, fondo de tribuna |

Tercera vuelta (20:20 local, Agustin: "el brillo en el pelo no deberia ser un poco mas?", "tenes que adaptar las fisicas? con el pelo nuevo"):

| Falla | Causa | Arreglo |
|---|---|---|
| Peinado chato y peinado al costado (foto 2026: parado, con volumen) | en `strands_v34.npz` la punta del pelo de arriba queda 1 a 4 mm sobre el cuero | `groom36.py` -> `strands_v36.npz`: cada hebra de arriba gira sobre su raiz (`LEVANTA` 38 grados) y se acorta 22 %. Punta a 6 / 11 / 17 mm del cuero. HAY QUE SIMULAR DE NUEVO con `STR=strands_v36.npz` |
| Pelo al sol apagado tras sacar el azul (p90 0.025, foto 0.034) | demasiada melanina para la luz que entra al pelo | `KCE` 1.5, `HRK` 1.2, `HTRT` 0.3 -> p90 0.037, rojo / azul 1.28 (foto 1.18). Barba x2.0 y cejas x0.93 para que no cambien |
| Cejas en mancha | la textura de la cara trae la ceja pintada casi negra | `nuca_tex36.py` la aclara a la mitad bajo los pelos |
| Piel pelada entre patilla y barba | no habia pelos en esa franja | copias cortas y finas de los pelos de abajo de la patilla, apoyadas sobre la piel (clase `Relleno`, `puente`) |

Fisica (20:27 a 20:36 local): `fisica35.py` ahora es la copia v37 (con `PRUEBA37`) + `PARADO` 2.4: las hebras que salen a 30 grados o mas del cuero suben 2.4 veces de frecuencia (7746 hebras, 9.8 Hz). Festejo 1.5 s, alto p50 de las paradas (reposo 12.5 mm): sin `PARADO` 7.1 a 18.6 mm, con `PARADO` 9.2 a 15.9 mm; punta p95 18.8 -> 10.5 mm. Con `strands_v34.npz` casi no cambia nada (casi no hay hebras paradas).
Barba, cejas y nuca: `Relleno.mover(f)` en `fisica35_video.py`, sin memoria: punta = (gravedad vista desde la cabeza - aceleracion de la raiz) / w^2, con f = `FREF_BAR` 6.1 Hz x (20.5 mm / largo)^2. Medido en el festejo (sacudon 3.5 a 4.5 m/s2): barba p95 0.02 mm (max 0.14), cejas 0.08 (0.17), nuca 0.14 (0.22). `FREF_BAR=0` la apaga.
Resumen para Agustin: `pelo_v36_nuevo_y_aprendido_20261221.md`.

PASO NUEVO antes de dibujar: `python nuca_tex36.py <textura de la cara> <salida.png>` y usar `FACETEX=<salida.png>`; `fisica35_video.py` busca `<salida>_mascara.png` al lado.
Del v37 del hilo q6o44g: quedan enganchados `PRUEBA37`, `SUDOR` (viento37 / sudor37) y `PELOSS` (aca vale 2). `CURVA`, `ALISA` y `DESVIO` ya no hacen falta: los reemplazan `curvar`, `suavizar` e `INCL` de `pelo_hijos.py`. Barba, cejas, pestanas y pelusa ya no pasan por el dibujo de `prev4` (`PELOAA`, `KCE_BAR` no les llegan).

Falta: el peinado es mas largo y chato que en las fotos 2026, cejas algo macizas (la textura de abajo es oscura), hueco de piel entre patilla y barba, probar en la placa.

## v36b (21/12, 22:11 a 22:45 local)

Pedidos de Agustin: "me gusta el movimiento de las version de las 7, podrias darle un poco mas de ese movimiento"; "no busques acercarla si no darle un poco mas de movimiento en las zonas que deberia"; "podes dividir en zonas denuevo y hacer algo natural"; "verifica la forma de las cejas y que no quede la sombra vieja, ademas de proyectar sombra ocn este pelo".

| Falla | Causa | Arreglo |
|---|---|---|
| Arriba se movia poco (frente 11 mm, arriba adelante 6 mm p95) | `PARADO` 2.4 muy duro; ademas, al cortar el pelo, 1959 hebras del flequillo caian en "arriba adelante" (zonas_pelo pide 30 mm) | `zonas_pelo.zonas36`: 6 zonas con el largo de antes de cortar, la 6 es el borde entre arriba y los costados. `groom36.py` las guarda en `zona`; `fisica35.py` las usa si estan |
| Si se ablanda, el pelo parado se aplasta | el resorte era igual para los dos lados | `PARADO` 1.4 (se balancea) y `APLASTA` 3 (solo al hundirse es 3 veces mas duro) |
| Barra oscura bajo cada ceja y bloque oscuro en la patilla | error de `nuca_tex36.py` v36: el promedio de piel de radio 25 se quedaba sin datos y daba negro | se completa con radios 60 y 140. HAY QUE VOLVER A HACER LA TEXTURA |
| Sombra del peinado viejo en sien y frente | mapa horneado `own` (azul): sombra de las tarjetas del juego, encima de la de las hebras | `sin_sombra_vieja` en `fisica35_video.py`: quedan parpados, nariz, boca y orejas. `OCCVIEJA=1` = como antes |
| Ceja y patilla macizas en la piel | la sombra salia del relleno original, no de los pelos que se dibujan | `sombra_como_se_ve`: cada pelo hace sombra con su ancho y largo de dibujo. `SOMVIEJA=1` = como antes |
| Cejas negras y con la cola cuadrada (0.04 de la piel; foto de estudio 0.36, borrosa) | mucho pigmento, borde parejo | `CEJA_SA` 0.62 y cola que se afina |

Con `strands_v34.npz` o `strands_v36.npz` (sin `zona`) la fisica queda igual que antes.

Medido en el festejo (4 s, punta p50 / p95 en mm, zonas nuevas), v36 -> v36b: frente parada 2.8 / 10.5 -> 5.8 / 14.2; arriba adelante 1.9 / 6.1 -> 5.1 / 11.1; arriba al medio 3.8 / 9.6 -> 6.1 / 12.2; coronilla 3.3 / 7.7 -> 4.2 / 9.2; costados y nuca 0.3 / 2.1 -> 0.3 / 1.9; borde 3.7 / 10.8 -> 2.4 / 7.6. Alto p50 del pelo parado (reposo 15.0): 11.1 a 20.6 mm (v36 11.4 a 17.5). Viento de 9 a 15 m/s, 1.5 s, cabeza quieta: p95 12 a 21 mm, no se rompe; la punta entra en la piel hasta 2.9 mm (p99) antes del choque del dibujo.
Sombra del pelo en la frente (sol az -35, el 48): sale de las hebras de cada cuadro; tapa 0.25 en reposo y 0.23 a 0.25 en el festejo.
Sin probar: la placa, video entero, viento largo, clips que no son el festejo.

## v36c (21/12, 22:52 a 23:10 local)

Pedido de Agustin: "arregla esa linea del costado y a las cejas dale un poco mas del estilo que tenia con la textura con ese estilo pero manten la forma".

| Falla | Causa | Arreglo |
|---|---|---|
| Raya recta en el costado y atras, con una franja de brillo debajo | entre y 1.77 y 1.78 el pelo pasaba de golpe de caer (punta 10 mm mas abajo que la raiz) a salir hacia arriba | `groom36.py` (`UNE` 0.9, `UNE_R` 10 mm): cada hebra de esa altura gira hacia la direccion media de sus vecinas, dos pasadas, con desorden por mechon. La frente no se toca. Hebras nuevas: `strands_v36c.npz` |
| Cejas algo livianas | al sacar la barra oscura quedo solo piel debajo de los pelos | `nuca_tex36.py` (`CEJA_BASE` 0.45): base marron que sale de la densidad de los pelos, con la cola que se pierde. `CEJA_SA` 0.62 -> 0.75 |

Hay que rehacer hebras, fisica y textura. Valores de movimiento: los mismos de v36b.

Medido (festejo 4 s, p95 mm): frente 14.3, arriba adelante 11.1, al medio 12.4, coronilla 9.2, costados 2.1, borde 7.5 (igual que v36b). La raya no vuelve en movimiento (cuadro 87). Sin probar: la placa, video entero, viento y otros clips con estas hebras.

## v36d (22/12): la ceja con la forma de la textura original
Agustin 23:20-23:23 local: "no me gusta la forma de la ceja ... le falta ser mas anchas ... y la reaccion con la luz", "compara con la textura original".
- **Causa:** los pelos de ceja del relleno eran una franja recta, hasta 3 mm mas abajo que la ceja pintada y sin su arco. Ninguna version anterior lo corregia.
- **`ceja_forma36.py` (nuevo):** lleva la textura original (`face_bsm_alp.png`) a la vista de frente, saca donde hay pelo y hacia donde va cada trazo, y siembra 3500 pelos siguiendolo, apoyados en la piel. Solo cambia las cejas.
  Orden: `cejas36.py fill_v25c.npz fill_v36.npz` -> `ceja_forma36.py fill_v36.npz face_bsm_alp.png fill_v36d.npz` -> `FILL=fill_v36d.npz` en `nuca_tex36.py` (rehacer la textura) y en el dibujo.
- **Color y luz (`fisica35_video.py`):** `CEJA_SA` 0.62, `CEJA_COLOR` 0.88,1.12,1.22, `CEJA_SPEC` 0.8 (mas claro y rojo se ponia naranja con el sol bajo). `nuca_tex36.py`: `CEJA_BASE` 0.38.
- Con el relleno viejo `fisica35_video.py` ensancha las cejas con copias (`CEJA_MAS`, `CEJA_ANCHO`); con `fill_v36d.npz` eso se apaga solo.
- **No cambian** las hebras de la cabeza (`strands_v36c.npz`) ni la fisica: lo ya simulado sirve.
- **Posibles errores:** al levantar mucho las cejas los pelos usan los pesos de cara del pelo viejo mas cercano (sin probar con gesto fuerte); la punta de adentro puede verse algo cortada; mirar que no quede la textura vieja (la base pintada iria 2-3 mm mas abajo).

## v36e (22/12): barba y pelo menos negros, y otra vez con reaccion a la luz
Agustin 21/12 23:49 a 22/12 00:06 local: "la barba esta muy negra ... proba con el gesto fuerte", "siento que el pelo perdio reactividad con la luz. efecto de translucides brillo de borde", "compara con ... fotos", "el pelo de messi no muy oscuro", "siii mejor" (al ver el pelo con estos valores).

| Falla | Causa | Arreglo |
|---|---|---|
| Pelo oscuro y apagado | el peinado v36c dejo el costado con la mitad de la luz (0.07 -> 0.04 de la piel) y en v36 se habian bajado los brillos | `pelo_luz_mov.LUZ`: KTT 0.46, KABS 2.7, KCE 1.15, HTRT 0.6, HRK 1.4; `AMBH` 2.4, `AMBNEU` 0.95 |
| Barba negra | poca luz de cielo y piel en cada pelo, mas que el pigmento | `BARBA_AMB` 1.8, `BARBA_NEU` 0.9, `BARBA_SA` 1.3, `BARBA_COLOR` 0.74,1.15,1.45, `BARBA_SPEC` 0.6; cejas `CEJA_AMB` 1.3, `CEJA_SPEC` 0.9 |
| Barba como palitos sueltos, con hueco delante de la oreja | en las fotos es una mancha marron continua | `nuca_tex36.py` `BARBA_BASE` 0.28 (base segun la densidad), `BARBA_HW` 0.80, `BARBA_LARGO` 0.88 y `barba_forma36.py` (nuevo: 1125 pelos delante de la oreja, 988 bajo la mandibula) |
| Ceja separada hasta 2 mm de la piel con el gesto fuerte | cada pelo copiaba los pesos de cara del pelo viejo mas cercano | `ceja_forma36.py`: cada nodo lleva los pesos de la piel de abajo |

**Orden:** `cejas36.py` (fill_v25c -> fill_v36) -> `ceja_forma36.py` (-> fill_v36d) -> `barba_forma36.py` (-> fill_v36e) -> `nuca_tex36.py` con `FILL=fill_v36e.npz` (REHACER LA TEXTURA) -> dibujar con `FILL=fill_v36e.npz`.
Las hebras (`strands_v36c.npz`) y la fisica NO cambian. Los valores de luz del pelo se imponen en `valores_aprobados()`; si el lanzador manda `AMBH` o `AMBNEU`, sacarlos.
Prueba de gesto: `GESTO_FIJO=clip.gani luces36.py ...` (cara quieta con el gesto al 100 %).

Pelo / piel, medido: costado en sombra 0.09 -> 0.14 (fotos 0.10 a 0.14); arriba al sol 0.09 -> 0.14 (fotos 0.17 a 0.19). Los valores se eligieron a ojo y con esas medidas, no salen de una formula.
**Posibles errores:** a contraluz la parte de arriba tira a dorado (no hay foto suya a contraluz para medir); el cuello con mucho giro puede mostrar los pelos nuevos de la mandibula; sin probar en la placa, en video ni mojado.
