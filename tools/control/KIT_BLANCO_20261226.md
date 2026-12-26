# Tanda en vivo 26/12: kit blanco, sombra sin verde, contacto sin puntitos, desenfoque y arrugas

Reemplaza a DESENFOQUE_OCLUSION_ARRUGAS_20261226.md (la oclusion una por una ya esta medida; z524 / w80 no hacen nada con x613 = 0).
Juego ABIERTO, repeticion en pausa, camara del juego. **No guardar el ini, no instalar, no reiniciar, no compilar la DLL.** No mover la repeticion ni la camara.
No borrar lineas repetidas del ini (son atajos de teclado). Si la imagen se rompe, anotar la hora y las ultimas 40 lineas del log y esperar 60 s.

## 0. Antes
- Anotar las filas 10, 22, 31, 41, 45, 52, 54, 65, 81, 137, 808, 810, 889. Referencia: w54 = 1 y x65 = 1; si estan en 0 es resto de una prueba, ponerlos en 1. Una sola prueba a la vez: si el log muestra otra en marcha, esperar.
- INI: la linea `w52 = 0` repetida NO era un error: es la de `[KeyPESContactToggle]` (Ctrl+Shift+F4). Comparar el ini vivo contra `respaldo5` y anotar que linea falta. NO escribir el ini ahora (juego abierto): solo informar.
- Estado vivo al escribir esto: z45 = 0, y81 = 0, w52 = 0, z810 = -1. Antes de K0 poner z45 = 0.6 (el valor guardado).
- Copia de los archivos vivos de la tabla en `B:\VisualPes21\imagen_maxima\respaldo\tanda_kit_blanco\`.
- Comparar el CRC32 de cada vivo con "antes". Si alguno NO coincide, no copiarlo: informar y seguir con los demas.

| archivo | antes | nuevo |
|---|---|---|
| 7e647d9c43b453f9-ps_replace.txt | 28CB1433 | 15340909 |
| a41e7343f874154f-ps_replace.txt | 93D3B493 | 8BDDC5EA |
| c7ae89b63e889007-ps_replace.txt | D1C32F27 | C19C07C9 |
| 55297925e0c66085-ps_replace.txt | 2F4746CB | ADED2A9D |
| b9d609bc416e6858-ps_replace.txt | 111C76C6 | A188E817 |
| 993cea4b52808534-ps_replace.txt | 93CF124F | EAF89989 |
| pes_contact3.hlsli | 30FC4F25 | 00BB2A20 |
| 619b86cb5691cdce-ps_replace.txt | E9ADB375 | 78C0EDD3 |

(CRC del archivo de git tal cual, sin cambiar los finales de linea.)

## 1. Kit (rapido)
1. K0: foto con lo vivo.
2. Copiar los 4 shaders de tela, esperar "recarga: ... shaders cambiados" sin errores. K1: foto.
3. K2: z45 = 0. Tiene que dar casi lo mismo que K1 (el tejido ya no cambia el color). Volver z45 a su valor.
4. K3: z22 = 1 (arrugas a distancia media). Dejarlo en 1.
5. K4: y81 = 1 (medias y short con trama). El short ya no tiene que oscurecerse (antes quedaba a la mitad). Si se oscurece, volver a 0; si no, dejarlo en 1.
Medir en lineal, K1 / K0: camiseta al sol, camiseta a la sombra, short, media; y piel, pelota y cartel como control (tienen que dar 1.00). Esperado en el kit: cerca de 1.28.

## 2. Desenfoque
Copiar b9d609bc y 993cea4b, esperar la recarga. D1: w889 = 0. D2: w889 = 1 (el de antes). Recorte al 100 % del publico y del borde del jugador. Dejar w889 = 0.

## 3. Sombra sin verde y contacto (al final: tardan varios minutos en compilar)
Copiar pes_contact3.hlsli y el 619b UNA sola vez, juntos, y esperar las lineas de recarga (volver a copiar reinicia la cuenta).
1. S0: z810 = -1 (como esta ahora). S1: z810 = 1 (lo nuevo). S2: z810 = 0.5.
2. C0: w52 = 0. C1: w52 = 1. La diferencia C1 - C0 tiene que quedar solo en jugadores, pelota y pasto: nada de puntitos en publico y carteles. Al final dejar w52 = 0 (como esta) y decir si vale la pena prenderla (cuesta ~3 ms).
Medir en S0, S1, S2: camiseta a la sombra y piel a la sombra: brillo en lineal y R / G. Esperado en S1: el brillo no baja mas de 5 % contra S0 y la camiseta no queda verde (R / G 1.00 o mas).
Dejar z810 = 1 si cumple; si no, z810 = -1.

## 4. Al terminar
Devolver lo anotado en 0 menos lo que dice "dejar". Informar tabla con %, ms de placa de K0 y S1, rutas de fotos y cualquier error del log. No guardar.
