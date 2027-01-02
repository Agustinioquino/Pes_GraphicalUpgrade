# Llevar la vista previa v39 de Messi (7511) al juego: anexo tecnico

Para el hilo que lo haga. El plan para Agustin: https://claude.ai/artifact/N8CGvhntD9x7e5V4GVWs6Z
Nada de esto esta hecho. Se instala SOLO con su OK escrito y por el hilo padre "Arreglar el SSS de la piel".
Base: tc7k1c (ultimo visto ee523075, kParamCount 805, proxima fila libre 805). Vivo en la PC al 21/12: DLL C6D41643, face.fpk v13 9F9B241D,
face_bsm_alp 072C4FDF, eye_color_sub_00 FAFE61A0. COMPARAR CRC antes de pisar.

## 0. Medir (sin cambiar nada)
- Prueba por tema "Pelo a la luz" (slug pelo_luz) y "Ojos y pestanas" con Messi en el Editar y en repeticion; fotos automaticas (capturas\luz.txt).
- Sacar del cuadro del juego: vista, proyeccion, direccion y color del sol, exposicion (m_exposure), curva de salida de 619b, pose de la cabeza.
- prev4.py con ESOS datos y la misma curva (la vista previa usa `aces`, el juego no: sin esto la comparacion no vale).
- Medir por zona (mascaras en la UV comun): mediana de luz lineal, R/G, R/B, pelo / piel; titileo = diferencia media entre dos fotos quietas.
- Si el juego y la vista previa difieren lo mismo en TODAS las zonas, es exposicion o curva: NO tocar piel ni pelo por eso.

- META (Agustin 21/12 22:46 local, textual: "quiero conseguir el resultado igual"): que no se distingan lado a lado. Por zona dL <= 3 y dab <= 4 (Lab), ~5 %; las 8 luces
  de clima39.LUCES despues de cada cambio; al final, prueba a ciegas con el (dos imagenes sin decir cual es el juego).

## 1. Texturas (sin DLL)
| Vista previa | Juego |
| --- | --- |
| sin_moreton() (MORETON), nuca_tex36.py, cejas36, delight25.py | face_bsm_alp.ftex de 7511, Dream Patch 21 Faces ...\sourceimages\#windx11 (conservar el alfa) |
| ZPORO / ZMICRO / RZONA / ZBRILLO (piel_detalle.py) | hornear G por zona en face_srm.ftex (el original es casi plano, 0.60 a 0.80) |
| CEJA_RELIEVE 0.18, nrm_cejas25.py | face_nrm.ftex nuevo (el de Dream Patch, no el de D:\copias; BC7, R = 1, G = y, A = x; signo x +dP/du, y -dP/dv) |
| IRISR 0.443, PUPILA 0.27, piso marron | eye_color_sub_00_darkbrown.ftex (CarasHD) es de TODOS los castano oscuro: probar textura propia en la carpeta de la cara |
Cabecera ftex: byte 0x13 = 1; 0x1C = 01 lineal, 03 sRGB, 09 normal.
Verificar decodificando el .ftex final con tools/ojos/ftexio.py (Pillow; etcpak.decompress da segfault).

## 2. Piel y ojos (shaders)
- Poros: PORO_TEX 4096 (pendiente u, v + hueco, UV comun) BC7 con mips, una para todas las caras. Buscar slot t libre en las 5 pasadas del sol.
- Micro sombra: PesThkMicro (pes_skinthk.hlsli, y88 / x88) usa la misma formula de Chan que en la vista previa dejaba los poros negros
  (ao minimo 0.4 -> con cavidad llena apaga el sol casi del todo). La cavidad viene del mapa de 1024, asi que deberia tocar pliegues y no poros: VER con la vista de
  prueba antes de cambiar. Al sumar los poros nuevos NO meter su hueco en esa formula (en la vista previa MICROK 0.3).
- No sumar color dos veces: PEN (penumbra con color) + SSS daba naranja en pliegues. En el juego: PESContactTint3 ya da gris con piel v5.
- cavidad_boca (SURCO 0.29, COMISURA 0.75), LABIOTAPA, PARPADO 0.68: mascara en la UV comun -> canal B / A de t62.
- Oreja: OREJAN 0.9, TRGROSOR, tinte (1, 0.68, 0.44) -> transmision de pes_skin5 (PesV5TransDens / ThinT). Meta G/R 0.36 a 0.45.
- Ojo: fccd955f v3 ya tiene oclusion de parpados y lagrima. Falta ESCLERA 0.60 / 0.525 / 0.49, ambiente OJOAMB 2.7 (ojo en sombra), reflejo chico casi blanco
  (OJOCIELO 9, OJOBORDE 0.34): un reflejo grande y celeste hace ver AZUL el ojo marron.

## 3. Modelo (face.fpk)
- strands_v36.npz: 36760 hebras, 675360 vertices, 601840 tri + relleno (fill v25c). build3.py con PES_SIN_CASQUETE=1 y PES_SIN_TIRA=1.
- REGLAS: < 65536 indices y vertices por malla (MAXI 65520); color R = 0 (peso de balanceo del VS del juego), A = raiz a punta, B 1..60 numero de hebra,
  G oclusion 0..115 (barba 140..255). hair_parts_bsm_alp con la mitad derecha opaca.
- groom36 gira hebras: rehornear oclusion (G), normal doblada (bent.py) y el lado N.T.
- En la vista previa barba, cejas, nuca y pelusa pasan por la clase Relleno de fisica35_video.py (FILAS 3 mm, 25 % menos cejas, puente patilla / barba):
  hay que ESCRIBIR esas hebras finales al npz, no usar fill_v25c tal cual.
- Referencia de peso: v25 = 1.28 M vertices, 68 MB, ~+90 MB de VRAM contra v13.

## 4. Luz y pelo fino (pasada propia, filas 802 / 803, hairown.cpp)
- Ya esta en la DLL viva, APAGADA y SIN PROBAR. Primero probar x802 = 1 y 2 con la v13 / v36 antes de sumar nada.
- Luz: copiar las constantes FINALES de pelo_luz_mov.LUZ (KTT 0.34, KABS 2.5, AMBNEU 0.9, KCE 1.5, HRK 1.2, HTRT 0.3; barba x2.0, cejas x0.93) a PesHairPhys.
  La luz del pelo la aprobo Agustin: igualar, no redisenar.
- 3 pelos por hebra: repetir el mismo dibujo con corrimiento por instancia (como pelo_hijos.py: ONDA 0.9 mm, LARGOV 0.30, JUNTA 0.4, tono / brillo / inclinacion
  propios) = 0 MB extra. Solo si la cabeza ocupa mas de ~500 px de alto.
- Bordes: hoy mezcla premultiplicada sin orden. Propuesta: destino propio 4x MSAA solo del rectangulo de la cabeza (~1024 x 1024 RGBA16F + D32 = ~48 MB), alfa a
  cobertura, resolver y componer. PROHIBIDO salida de flujo + DrawAuto (TDR del 06/12).
- Sombra sobre la frente: mapa de opacidad de 4 capas (w721, t63).

## 5. Fisica (DLL)
- 596 guias (una por mechon), ~10 nodos, paso fijo de 120 Hz, constantes de fisica35.py (PARADO 2.4, zonas 1 a 5). Matriz de la cabeza = la que ya lee la DLL.
- Buffer estructurado a VS de la pasada propia, de las sombras y del G-buffer: LOS TRES, si no la sombra se separa del pelo.
- Falta canal para el numero de guia (0..595): la UV del pelo es constante por hebra y solo sirve para leer alfa opaco -> candidata. R NO se puede usar.
- Corte de camara o teletransporte: si la cabeza salta mas de 30 cm o 40 grados en un cuadro, reiniciar en reposo. Pausa: congelar. Camara lenta: usar el tiempo del juego.
- Barba y cejas: formula sin memoria de Relleno.mover (FREF_BAR 6.1 Hz).
- Comparar: mismo .gani del festejo, recorrido de las puntas contra tray de la vista previa (p95 en mm).

## 6. Clima
- Agua: valor del sudor / lluvia del mod (pes_sweat2.hlsli). Seco = 0 tiene que dar la imagen IDENTICA (restar las dos fotos).
- Mechones mojados: MECHON_AGUA 6 mm, aplastado 0.45, en el VS (acercar la hebra a su guia).

## 7. Lo que la vista previa hace con rayos (para que quede IGUAL)
- Rebote: transporte precalculado (PRT). Con los mismos rayos de gpu_wp.gi hornear por texel de la cara (512, UV comun) 9 coeficientes SH de cielo / rebote ya con la
  sombra del pelo en reposo, + tinte; en el juego = producto con la SH de la sonda del jugador (fila 655). ~6 MB (3 texturas RGBA16F de 512). El sol directo NO entra ahi.
  Riesgo: sumar dos veces la oclusion (GTAO de 619b, t62) -> apagar esas en la piel que use el horneado.
- Sombra del pelo: mapa de opacidad 721 de 4 a 12 capas, caja ajustada a la cabeza, 1024 (3 RGBA16F = 24 MB). Lecturas fijas, sin azar por pixel.
- Modo foto: en pausa acumular N pasadas con corrimiento de subpixel y de luz (base: foto 2K, fila 757); reiniciar si cambia la camara o la luz.
  El azar aca SI vale porque la imagen esta quieta y converge.

## 8. LO QUE YA EXISTE (Agustin 21/12 22:58 local: "revisa las cosas que ya tenemos para no pisarlas si no mejorar") - leido en tc7k1c ee523075
| Tema | Existe (fila / archivo) | Choque a evitar |
| --- | --- | --- |
| Poros | 94, 622, pes_pores.hlsli PesTriPores5 (pes_skin_pores_round / _large, crepe, forehead, lips, neck), pes_face_zones.dds t25 | reemplazar SOLO round / large; crepe, lips, neck quedan |
| Brillo | 616 (v5), 522 (sebo), 654 (manchas), zonas t25, 313 / sudor | si face_srm trae la zona horneada, la grasa de zona T va a 0 en esa cara |
| Mapa por cara | 645, skinown.cpp, PES21FX\\mapas_piel\\<huella>.dds (R grosor, G curvatura, B oclusion, A 0.75) -> t62 | aca van la mascara de la boca (B) y, en un segundo dds, el PRT |
| Rebote / ambiente | 153 (ssgi.cpp), 655 (SH por jugador), 613 GTAO, 623 | con PRT: GTAO y SSGI de esa piel x (1 - PRT) |
| SSS | 626 (textura), 637, 642, 643, 95 | no tocar |
| Ojos | 19, 90..93, 635, 636, 649, 650, fccd955f | valores, no sistema nuevo |
| Sombra | 309 (atlas de 3 cabezas, 1.8 mm / texel), 721 (4 capas, t63), 800 (rayos), 88 (micro), 559 | 12 capas = mas texturas del MISMO mapa |
| Luz del pelo | 638, 645, 339 (contraluz), 641, 802 / 803 | con 802.x = 2, 339 apagado para h.model |
| Pelo de lejos | 646 (ancho 1 px), 721.z | mantener; elegir por tamano en pantalla |
| Movimiento | 49 (pes_hairphys, t113, expr.cpp HairPhysUpload: cabeza en el mundo, pausa y camara lenta resueltas), 24 / 23 viento | las guias leen la MISMA cabeza y viento; en hebras del modelo 49 no se suma |
| Cejas / pestanas / vello | 562, 611, 630, 635, 652, 554 | Messi: solo las del modelo |
| Sudor / lluvia | 457..492, 646, sudor.cpp | falta solo el pelo mojado (02f1 / c75f no tienen nada) |
| Foto | 757 supershot.cpp (12 cuadros, Halton, solo partido / repeticion: en el Editar no hay gancho de camara) | subir cuadros; para el Editar hace falta otra via |
Primero SIEMPRE: CRC de lo vivo contra el repo, interruptor propio por fila (proxima libre 805: pedirla al padre) y, apagado, diferencia CERO entre fotos.

## 9. SEIS PARTES QUE SE REEMPLAZAN (Agustin 21/12 23:04 local, textual: "el sss no se ve tan bien ni toma tantos parametros la pelusa no es igual y el sudor tampoco. los poros tampoco ke gusta como se toman. la sombra del pelo ni el mapa propio")
Leido como: lo del JUEGO no alcanza frente a la vista previa. MANDA sobre la seccion 8 en estas filas. Cada una con interruptor; apagada = identico a hoy.
| Parte | Juego hoy (ee523075) | Vista previa | Que se hace |
| --- | --- | --- | --- |
| SSS | pes_sss_real: 6 capas de d'Eon, 26 lecturas giradas por pixel y por cuadro (x331), ancho 0.78..1.35 por grosor / curvatura (643) | LAS MISMAS 6 capas y el mismo ancho por zona (SSSJ = 1); la diferencia es lo que entra y lo que se corrige despues: PEN 1.6,1.4,1.3; ROJOTOPE 1.18 / ROJOPISO 1.02 / AZULTOPE 0.95 con la misma luz; ROJOPL; trans por grosor (12..24 mm) con tinte (1, 0.68, 0.44); cavidad_boca antes de difundir; AMBK 2.5 / AMBTIN | mismo perfil; sumar esos datos y topes; de cerca mas lecturas y SIN giro por cuadro |
| Mapa propio | 1 dds 1024 (0.33 mm / texel): R grosor, G curvatura, B oclusion, A 0.75 (y por el buffer t62 la pelusa en A) | own 1024 + cavidad de la boca, zonas de brillo, aspereza y tono (piel35 / piel36 / piel_detalle) | 2 dds 2048 BC7 (5.6 MB cada uno). A: grosor, curvatura, oclusion, pliegue. B: tono / sangre, brillo, aspereza, propension al sudor. Necesita slot nuevo y otro destino en skinthk.cpp |
| Poros | 6 mosaicos de 20 mm triplanares (PesTriPores5) | poros_zonas.py: 4096 en la UV comun, un poro a la vez; los mosaicos solo para lineas finas (crepe, labios, cuello) | con el mapa puesto, round / large / forehead = 0; relieve, brillo y Toksvig salen del MISMO mapa |
| Pelusa | 652: campo de pelos en t62.a que reparte el brillo de contorno en 619b. No sale de la silueta | pelusa18.py: ~40 mil fibras (kind 4 / 5) | van en el modelo con B 61..63 (02f1 / c75f las descartan), solo pasada propia 802 y solo de cerca; 652 y 554 en 0 para esa cara |
| Sudor | pes_sweat2: celdas y columnas en la UV | sudor37.py + mojado_messi.npz: gota por gota (nace, crece, baja 2.2 / 9 mm/s, camino que se seca) | hornear umbral de nacimiento, altura, fase y tiempo del camino en 2 texturas 2048; sudor.cpp (460..493) sigue dando CUANTO; el tiempo, del reloj del juego (pausa) |
| Sombra del pelo | DOM 721: RGBA16F 2048 a media resolucion del atlas de 4 cuerpos (caja 2.4 m = 1.17 mm; DOM = 2.34 mm / texel), 4 capas; 32 MB | hair_dom: 0.35 mm / texel, caja 0.42 m | caja propia de la cabeza con hebras: 1024 px / 0.42 m = 0.41 mm, 12 capas (3 RGBA16F = 24 MB); el DOM viejo deja de crearse (-32 MB) si no hay otra cabeza con hebras |
Memoria: 192 + 22 (mapas propios y sudor) - 32 (DOM viejo) = ~182 MB. ESTIMADO.

## 10. LO NUEVO DE v40 (22/12, medido contra fotos reales; sin opinion de Agustin todavia)
Que lleva cada cambio al juego. Nada hecho: primero su OK de las vistas previas.
| Cambio | Vista previa | En el juego | Costo |
| --- | --- | --- | --- |
| Color de la piel, parpado, pecas | tono40.py sobre face_bsm (antes de nuca_tex36) | solo textura: exportar face_bsm_v39.png a ftex (etapa 1) | 0 |
| Sombra menos anaranjada | SOMROJO 0.10, SOMAZUL 1.14, SOMPISO 0.72, topes que cambian solo donde manda el cielo (wo_ = cielo / (cielo + sol), difuminado 2.5 mm) | misma cuenta despues del SSS, con la luz directa y la de ambiente que el sombreador ya tiene por separado. Reemplaza los topes fijos de la seccion 9 | ~10 instrucciones |
| Brillo del sol sin sombra del pelo | BRILLOPELO: spS x transmision del pelo | REVISAR SI EL JUEGO TIENE LA MISMA FALLA: el brillo de la piel tambien tiene que llevar la DOM (721), no solo el color | 0 |
| Brillo cortado en la frente | GRASA: lobulo de aspereza 0.25 con el relieve x4.5, por manchas (_seb) | canal de brillo del mapa propio B + segundo lobulo; de lejos se apaga (Toksvig) para que no titile | 1 lobulo |
| Ojos entrecerrados al sol | camara40.Entrecerrar: gesto segun sol y direccion de la cara + mapas de arrugas del mod | por DLL: sumar el gesto a los huesos de parpado y ceja (la inyeccion de huesos de cara que ya existe), con tope para no pisar el .gani | CPU minimo |
| Iris | IRISK 1.0, IRISPISO 0.018,0.0112,0.008 | textura de iris (si acepta una propia por cara) o constante del sombreador de ojos | 0 |
| Oreja a contraluz | OREJAK 1.8 con grosor supuesto 2.5 a 6 mm y rayo de 2 cm hacia el sol | hornear el grosor supuesto en R del mapa propio (hoy 21 a 30 mm, por eso no cruza luz) y usar 339 / 642 | 0 |
| Sol segun la altura y camara | SOLATM, CIELOK, FOTOMETRO, CONTRASTE, LENTE, GRANO | NO va en la cara: es luz y post de todo el partido. Coordinar con los hilos de luz / post; el juego ya tiene su exposicion | aparte |
| Tribuna desenfocada | TRIBUNA | ya la da el estadio + bokeh (632) | 0 |
Posibles errores: sombra verdosa si los topes se aplican donde hay sol; oreja demasiado roja; gesto de ojos que pise una animacion; brillo que titile de lejos.

## 11. PASE AL JUEGO DE LA v41 (22/12, Agustin 04:58 local: "ok ahora tratemos pasar todo al juego")
- Tanda 1 (instalada 09:1x UTC, sin probar): pelo, barba, cejas, pestanas y pelusa como hebras reales, texturas, relieve, iris. Paquete instalar/20261222_pelo_v41.
- Tanda 2 (instalar/20261222_piel_v41_tanda2): SSS, freno de color, poros, brillo por zonas, color de la sombra del pelo, sudor.
- Formato del pelo: ancho = |N.T|; UV2 = texel de hair_parts_bsm con la melanina; color B = numero de pelo, G = clase + cielo, A = raiz a punta; U del UV de alfa = tanda ((246 + t) / 1024).
- De lejos: tandas 1/8, 1/8, 1/4, 1/2 de los pelos; parte = 0.45 / mm por pixel, ancho x 1 / parte.
- Filas: 805 x perfil del SSS, y freno de naranja y rosado, z poros propios, w libre (ojos); 806 x color de la sombra del pelo, y caminos del sudor, z / w libres.
- TRAMPA: el SSS de la cara va por DOS caminos. La luz del sol de las 4 cabezas cercanas se difunde en su textura (skintex.cpp, x626 prendido por defecto) y el resto en pantalla
  (pes_sss_real.hlsli). Un perfil nuevo hay que ponerlo en los dos.
- Ojos: el sombreador del juego (fccd955f) ya tiene refraccion, pupila, limbo, sombra del parpado y menisco (filas 90..93, 318, 635, 636). Comparar con una captura antes de tocar.

### Movimiento en vivo (tanda 3)
- Se simula cada una de las 36 760 hebras madre (hasta 14 nodos, 337 680 en total) en la placa, a 120 Hz fijos, con las cuentas de fisica35.py. Nada de poses guardadas.
- Una vez por cuadro, antes de las sombras: simular, sumar la cabeza y guardar la posicion de cada pelo (hijos, barba y cejas incluidos). Todas las pasadas (sombras, G-buffer,
  mapa de opacidad, pasada propia) leen esa posicion: hoy cada una la recalcula.
- La luz NO se guarda: se calcula en cada cuadro con la posicion de ese cuadro.
- Corte de camara, repeticion o cabeza que salta mas de 30 cm o 40 grados: arrancar del peinado. Pausa: congelar. Camara lenta: tiempo del juego.
- Topes: largo fijo (estira 4 % como mucho), no entra en la piel mas que en reposo, y el resorte se endurece con la distancia al peinado.
- Prueba obligatoria: mismos movimientos de cabeza que la vista previa (festejo, rodillas, caida, correr, viento), punta de cada hebra contra frames.npy (nucleo.cpp / comparar.py).

#### Hecho (22/12, sin probar en el juego)
- DLL: src/hairsim.cpp (fila 806 z = 1), src/hairsim_pose.h (cabeza de cada cuadro -> pasos de 1/120 s; de lejos, mas de 1.5 mm por pixel, 1/60).
- Placa: pes_hairsim.hlsli (cuentas), pes_hairsim_passes.hlsli (5 etapas, pes_hairsim0..4_cs.hlsl), pes_hairsim_vs.hlsli (lo leen los 4 VS, t114). 47 MB.
- El pelo dibujado es la mezcla de 3 madres (pelo_hijos.py _mover). Se guarda por nodo: corrimiento actual, anterior y giro (16 bytes), y se suma en reposo, antes de los huesos.
- Modelo: el numero de nodo va en los indices de hueso con peso 0 (24 bits con 1 hueso; con 2 huesos, 16 bits + 4 en el color R). f1a25ecd no recibe la normal.
- Barba, cejas, pestanas y nuca siguen como antes (no se simulan). La rejilla de contacto entre pelos no va: cambia menos de lo que se ve y costaba 40 MB.
- Al arrancar hay que acomodar el pelo con la cabeza a su velocidad: sin eso habia un latigazo falso de 23 mm.
- Medicion: tools/pelo/medir/fisica_vivo (exportar.py, comparar_hlsl.py, comparar_hijos.py); numeros en el pruebas.txt del paquete.

## Puntos sin verificar
- Costo real en la RTX 4060 de todo lo anterior. - Si el juego acepta iris propio por cara. - Tira de pestanas con caras de area cero. - Slots t libres.
