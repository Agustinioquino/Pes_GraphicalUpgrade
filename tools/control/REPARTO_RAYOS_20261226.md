# Reparto de los rayos (26/12, 08:10 local)

Para que dos manos no toquen el mismo archivo. Partir SIEMPRE de `claude/project-thread-tc7k1c` 5aee554b o posterior (`git pull` antes de empezar).

## Ya hecho y subido (sin instalar): no rehacer
- af2c5338: saltos de toma sin aviso (y161) y acumulacion de los rayos por tiempo en vez de por cuadro; ropa en la sombra propia de la cabeza.
- 5aee554b: `src/rt/pes_rt_inc.hlsli`, `pes_rt_sun.hlsli`, `pes_rtamb_cs.hlsl` y la linea 503 de `src/rtshadow.cpp`. El corte de cerca de los rayos sale del tamano del triangulo
  (dedos, orejas, labios guardan su sombra de contacto) y el rebote de ambiente no entra en huecos cerrados. w857 = 1 compara con lo de antes.
- d419590c: contacto v5. f58519c1: camara automatica w129. No tocar filmtone, lightmeter ni 5f32caac.

## En la PC (con el juego y el log a mano)
Archivos: `src/rtestadio.cpp`, la parte `Estadio*` de `src/hooks.cpp`, y el armado de mallas (BLAS) de `src/rtshadow.cpp`.
1. Estadio en los rayos. Dos causas vistas:
   - 05:42 "no sirve: matriz rara en 130": se descarta por el tamano de la matriz. Reconocer la pasada por la funcion del juego que la dibuja.
   - `EstSkip(cs.ps)` descarta TODO dibujo cuyo PS tenga `discard`, y los del estadio (VS 4ee98934df1d2b2c, ~416 por cuadro) lo tienen aunque la textura sea opaca.
     Idea: aceptarlos guardando la textura de alfa (t0..) y, antes de leer los triangulos, promediar el alfa en un mip chico (<= 32 x 32) con un compute;
     tirar solo los de alfa medio < 0.6 (redes, rejas, publico en tarjetas).
   - Desde las 07:28 queda en "esperando la pasada del estadio; 0 triangulos": probar con una carga nueva de partido.
   - Prueba: `tools/pruebas/estadio` (est_test) y despues el log con el juego.
2. Mas liviano: actualizar las mallas de los jugadores en vez de rearmarlas; no trazar puntos de espaldas al sol.

## En la rama (sin la PC)
Archivos: `src/rt/*.hlsl(i)` y `619b86cb5691cdce-ps_replace.txt`.
3. Boca: solo oclusion de rayos dentro de la mascara, sin tocar modelo ni texturas ni el PS de la boca (z857).
4. Dedos: alcance corto y que no se apague tan pronto al alejarse.
5. Rebote con el color del estadio y del pasto (usa lo del punto 1), y sombra de la ropa mas azulada.

Filas: 903 sol por estadio, 904 pasto, 905 libre. Nada se instala sin el OK escrito de Agustin y con el juego cerrado.
