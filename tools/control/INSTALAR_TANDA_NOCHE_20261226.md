# Instalar la tanda de la noche del 26/12 (piel + pasto, juntas)

OK escrito de Agustin, 26/12 21:51: "juego cerrado instala los dos hilos, y cierralos hasta mañana".
G = `D:\SteamLibrary\steamapps\common\eFootball PES 2021`. Commit fijo: `4754fcaa0ea46ffcc2118cb98625199f09e83b11` (ya trae el pasto eae2e2ef). DLL instalada: `0E9176CB` (3ae6db7b).

1. Confirmar que PES2021.exe está cerrado. Si está abierto, parar.
2. Compilar ese commit con `B:\VisualPes21\compilar\compilar.ps1 -Commit 4754fcaa0ea46ffcc2118cb98625199f09e83b11`. Los cambios locales sin subir (sudor por jugador, y905, z905, registro de la matriz del estadio) NO entran en esta instalación: guardarlos en una rama `claude/pc-*`, sin instalarlos.
3. Precompilar shaders (`tools\instalar\precompilar.py`, desde `dac0e514`). Tiene que dar `con errores: 0`.
4. `python tools\instalar\instalar_rama.py <repo> <git.exe> dac0e514 4754fcaa0ea46ffcc2118cb98625199f09e83b11 <G> <repo>\build\Release <carpeta del 3> --viva 0E9176CB --estadios package\PES21FX\estadios_sol.txt --probar`.
   Si dice PRUEBA BIEN, lo mismo sin `--probar`. Si dice ALTO, no forzar y avisar con el motivo.
5. Comprobar: CRC de la DLL, el .map y cada archivo; 18afff, 498b30 y pes_grass.hlsli son del mismo commit; la boca intacta (mouth.fmdl, pes_oral_*.dds y su shader).
6. Comprobar el ini: `tecla_original = VK_END`; w129 1, x526 2.25, z22 1, w537 1, w315 1, z539 1; y81 1, z45 0.6, w45 1, z81 2, x805 1, x806 1, y806 1, w890 1, z857 1; w899 0 y w52 0; 904 y 906 en 0. Los renglones de atajos con `w52 = 0` repetidos no se tocan.
7. Informar: CRC, archivos escritos, carpeta de la copia y cualquier cosa rara. No abrir el juego.
