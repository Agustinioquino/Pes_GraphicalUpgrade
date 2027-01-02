# Pasada por shader, 27/12, PC de Agustin

Camara Baja, repeticion en pausa, w331 = 1 (TAA e448 v3), x330 = 0. 83 shaders, uno escondido por vez (boca salteada). La pose cambio a las 22:43 a un plano cercano (pos 11.31 1.12 0.35): los primeros 28 se repitieron en esa pose (pose "B (repetido)"); 29 a 83 se midieron en pose B. Columnas: cambio = diferencia media 0-255 sin el shader, pct = puntos que cambian mas de 10, ms = lo que ahorra apagarlo, titila = puntos que titilan con el menos sin el. cambioA/msA = la medida vieja en pose A de los repetidos.


## Los 10 que mas cambian la imagen

- fda6da09 B: cambio 16.99 (cambio 16.99, ms 0.06) PES 2021 - LUZ GLOBAL del estadio (iluminacion indirecta pre
- b9d609bc B: cambio 15.76 (cambio 15.76, ms -0.24) PES 2021 - DOF: composicion final [hash b9d609bc416e6858] - 
- 37b31aa5 B (repetido): cambio 11.58 (cambio 11.58, ms -0.24) PES 2021 - vertex shader del PUBLICO (instancias: instanceBu
- 5ce3ed87 B: cambio 9.27 (cambio 9.27, ms 2.50) PES 2021 - Piel de cara (G-buffer) - version mejorada
- 5f32caac B: cambio 7.61 (cambio 7.61, ms 0.28) PES 2021 - Tonemap / gradacion final (bloom + LUT 3D del est
- 619b86cb B: cambio 7.03 (cambio 7.03, ms 27.37) PES 2021 - Composicion diferida (albedo x luz + especular, o
- e9c13241 B: cambio 4.99 (cambio 4.99, ms 9.03) PES 2021 - Luz diferida (direccional) con piel mejorada  [ha
- ec39a17a B: cambio 4.82 (cambio 4.82, ms -0.09) PES 2021 - vertex shader del PUBLICO (instancias: instanceBu
- 66917213 B: cambio 4.01 (cambio 4.01, ms 0.31) PES 2021 - vertex shader de las PESTANAS reales de la cara (
- 68d58aa8 B: cambio 3.98 (cambio 3.98, ms 0.22) PES 2021 - Luz diferida de FOCO / PUNTO (sin sombra, solo di

## Los 10 que mas cuestan (ms de placa)

- 619b86cb B: ms 27.37 (cambio 7.03, ms 27.37) PES 2021 - Composicion diferida (albedo x luz + especular, o
- e9c13241 B: ms 9.03 (cambio 4.99, ms 9.03) PES 2021 - Luz diferida (direccional) con piel mejorada  [ha
- c6ef0c75 B: ms 2.58 (cambio 1.63, ms 2.58) PES 2021 - vertex shader de SOMBRAS / profundidad de las mal
- 5ce3ed87 B: ms 2.50 (cambio 9.27, ms 2.50) PES 2021 - Piel de cara (G-buffer) - version mejorada
- aa7d1833 B: ms 2.30 (cambio 0.78, ms 2.30) PES 2021 - piel del cuerpo (brazos, piernas, cuello) [hash a
- 02f1d510 B (repetido): ms 2.24 (cambio 1.11, ms 2.24) PES 2021 - pelo (G-buffer) [hash 02f1d51037669342] - hebras 
- 1c02a92a B (repetido): ms 2.16 (cambio 0.83, ms 2.16) PES 2021 - vertex shader de la piel del cuerpo (brazos, pier
- c7ae89b6 B: ms 2.09 (cambio 2.04, ms 2.09) PES 2021 - G-buffer de los kits (camiseta) [hash c7ae89b63e8
- 1c9bde0e B (repetido): ms 1.76 (cambio 0.68, ms 1.76) PES21 FX (18/10): vertex shader de medias / calentadores / c
- 1fc2d922 B (repetido): ms 1.56 (cambio 0.77, ms 1.56) PES 2021 - partes de la cara con alfa (variante) [hash 1fc2d

## Cuestan y casi no cambian (ms > 0.4, cambio < 0.5)


## Los que mas titilan

- 69758ab9 B: titila 19.77 (cambio 3.95, ms -0.75) PES 2021 - vertex shader del GLOBO DEL OJO (eye.fmdl comun: 
- 66917213 B: titila 19.75 (cambio 4.01, ms 0.31) PES 2021 - vertex shader de las PESTANAS reales de la cara (
- 619b86cb B: titila 19.74 (cambio 7.03, ms 27.37) PES 2021 - Composicion diferida (albedo x luz + especular, o
- 68d58aa8 B: titila 19.40 (cambio 3.98, ms 0.22) PES 2021 - Luz diferida de FOCO / PUNTO (sin sombra, solo di
- fda6da09 B: titila 0.82 (cambio 16.99, ms 0.06) PES 2021 - LUZ GLOBAL del estadio (iluminacion indirecta pre
- a41e7343 B: titila 0.79 (cambio 1.01, ms 0.09) PES 2021 - G-buffer de los kits (camiseta) [hash a41e7343f87
- 55297925 B (repetido): titila 0.69 (cambio 1.31, ms 0.20) PES 2021 - G-buffer de los kits (short) [hash 55297925e0c660
- 551d79df B (repetido): titila 0.68 (cambio 1.27, ms 0.51) 3Dmigoto declarations

## Fallos
- Ninguno: el juego no se cayo, 0 shaders fallidos, todos los archivos volvieron (hash igual a hashes_antes.txt).
- No cambian nada en esta camara (no se dibujan aca): 0.

## Notas
- Pasto 3D (18afff0f): en la pose A (cuerpo entero, mucho pasto) cambia 17.76 y CUESTA 40.94 ms, lo mas caro de la escena; en el primer plano casi no se ve (0.70, 0.19 ms).
- 619b86cb composicion diferida: 27.4 ms en pose B, 22.3 ms en la prueba de 2 shaders.
- Los cuatro con titila ~19.7 seguidos (69758ab9, 66917213, 619b86cb, 68d58aa8) se midieron uno tras otro: puede ser un rato de movimiento de la escena, no de esos shaders. Repetir.
- Primera corrida con grano y sin w331 descartada (5 filas). Fotos de la PC con nombre unico (control.foto arreglado en la copia local).
- Los valores en vivo se devolvieron todos al terminar (405 diferencias contra la foto de valores del dia, la mayoria filas que escribe la DLL).
