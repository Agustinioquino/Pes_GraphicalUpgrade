// PES21 FX - mod grafico para PES 2021 (DX11). Lo carga Sider (PES21FX.lua) y reemplaza a 3DMigoto.
#pragma once
#include <windows.h>
#include <intrin.h>
#include <d3d11.h>
#include <dxgi.h>
#include <atomic>
#include <memory>
#include <cstdint>
#include <cstdio>
#include <map>
#include <mutex>
#include <shared_mutex>
#include <string>
#include <unordered_map>
#include <vector>

struct ImFont;   // (26/10 c) imgui.h

namespace fx {

// ---------------------------------------------------------------- log
void Log(const char* fmt, ...);
void SunLog(const char* fmt, ...);   // (27/10) solo al registro del sol (PES21FX\registro_sol)
std::string ModOff(void* p);   // "modulo.dll+0x1234" (diagnostico)
void ScanRefsInto(uintptr_t base, uintptr_t end, const char* dllName);   // quien apunta todavia a una DLL que se descarga
extern void* g_overlayOldProc;

// ---------------------------------------------------------------- parametros (lo que en 3DMigoto era IniParams)
constexpr int kParamCount = 918;   // (01/01 u0pb22) 917 = PASTO PARA JUGAR (grass.cpp JugarTick / kJugar: x 1 = valores livianos solo en el partido en vivo, 2 = siempre, para medir)
// antes: constexpr int kParamCount = 917;   // (01/01 tc7k1c) 916 = MUSCULO SEGUN EL TAMANO EN PANTALLA (musculo.cpp EffLod, pes_limbs.hlsli; w en pes_face_tess.hlsli)
// antes: constexpr int kParamCount = 916;   // (31/12 u0pb22) 915 = COSTO DEL PASTO (grass.cpp: x 1 = hojas tapadas descartadas antes del shader, variantes _ez)
// antes: constexpr int kParamCount = 915;   // (31/12 tc7k1c) 914 = TRAMOS DE LA SOMBRA DEL SOL DEL MOTOR (exepatch.cpp: x primer tramo, y alcance, z sesgo, w la DLL)
// antes: constexpr int kParamCount = 914;   // (31/12 tc7k1c) 913 = SOMBRA DEL ESTADIO DEL MOTOR (sombramotor.cpp: x pasadas, y desenfoque, z rehacer cada N cuadros, w la DLL)
// antes: constexpr int kParamCount = 913;   // (31/12 tc7k1c) 912 = SOMBRA PROPIA CON RAYOS (pes_headshadow.hlsli: x 1 = el atlas por personaje no se aplica donde hubo trazado)
// antes: constexpr int kParamCount = 912;   // (30/12 tc7k1c) 911 = CUELLO DE LA CAMISETA sin la trama del mod (7e64 / c7ae / a41e: x 1 = prueba, 0 = como antes, y cuanto queda)
// antes: constexpr int kParamCount = 911;   // (27/12 tc7k1c) 910 = PERSONAS PEGADAS A LA CAMARA (personacerca.cpp: x metros de margen para volver a verse, 0 = como el juego)
// antes: constexpr int kParamCount = 910;   // (27/12 tc7k1c) 909 = REBOTE CON RAYOS (rtestadio.cpp: x segundo rebote, y no cortarse con el sol en movimiento, z la DLL); 908 = REBOTE DEL ESTADIO DEL MOTOR (rebotemotor.cpp: x fuerza, 0 = la del juego, negativo = sin rebote)
// antes: constexpr int kParamCount = 908;   // (26/12 tc7k1c) 907 = color medido de las tribunas (lo escribe lightmeter.cpp, no va al ini: rgb, w cuanto vale); 906 = z las tribunas devuelven sol con ese color (0 = gris como antes); SOMBRA SIN ROJO DE MAS: x saca los tintes rojizos de la piel tapada (619b PesSomN, 0 = como antes), y tono conservado en lo oscuro (filmtone.cpp, 0 = como antes)
// antes: constexpr int kParamCount = 906;   // (26/12 tc7k1c) 905 = MALLA DE LOS RAYOS ACTUALIZADA (rtshadow.cpp: x 1 = refit cuando entran los mismos triangulos, rearmada cada 8 cuadros); 904 pasto (u0pb22)
// antes: constexpr int kParamCount = 904;   // (26/12 tc7k1c) 903 = SOL REAL POR ESTADIO (solestadio.cpp + estadios_sol.txt): x 1 = prendido, y 1 = fecha del partido, z grados que se suman al rumbo, w estadio en los rayos: cobertura minima de los dibujos con agujeros (0 = 0.6, -1 = no entran); 904 reservada para el pasto (u0pb22)
// antes: constexpr int kParamCount = 903;   // (25/12 tc7k1c) 902 = TRIBUNA A LA SOMBRA (solo shader 619b: x 1 = prendida / 2 = + vista de prueba (fila vacia = apagada), y luz que queda a la sombra 0 = 0.56, z cuanto va al color del cielo 0 = 0.6)
// antes: constexpr int kParamCount = 902;   // (25/12 tc7k1c) 901 = LUZ DE LA SOMBRA CON LA CUENTA FISICA (solo shader 619b: x 1 = prendida (fila vacia = apagada), y fuerza 0 = 1, z tope en partes del sol 0 = 0.35, w tintes rojizos de la piel tapada: 0 = a gris, 1 = quedan)
// antes: constexpr int kParamCount = 901;   // (24/12 q6o44g) 900 = MENOS HEBRAS DE LEJOS (hairown.cpp, ya no depende de 802): x 1 = siempre todas, y mm por pixel hasta donde van todas (0 = 0.45). (24/12 q6o44g) 899 = LUZ DE AMBIENTE DEL PELO con hebras (fda6 + t61): x fuerza (0 = como antes), y alivio de la oclusion de pantalla, z tope (0 = 6), w luz que atraviesa las hebras (pes_hair41 en las 5 pasadas del sol, 0 = la de siempre). (24/12 q6o44g) 898 = HEBRAS NITIDAS en la pasada final (0f5c2b99, solo donde hay pelo: t61): x fuerza a traves de la hebra (0 = como antes), y promedio a lo largo, z 1 = vista. (24/12 q6o44g) 897 = MAPAS DE PIEL PROPIOS DE UNA CARA, los cuatro nuevos (skinown.cpp SkinOwnZonas, mapas_piel\\<id>_sss / _zonas / _poros / _poros2.dds en t22 / t25 / t28 / t42): x 1 = los comunes, como antes. (24/12 tc7k1c) 896 = COLOR NUEVO (filmtone.cpp + colornuevo.h + 5f32caac): x 1 = como antes, y tono conservado (0 = 0.6), z caracter del estadio (0 = 1, < 0 nada), w tono calido / frio que queda (0 = 0.4, < 0 nada). (24/12 tc7k1c) 895 = CARAS CONVERTIDAS CON EL SHADER DE PIEL (carapiel.cpp): x 1 = no (como antes). (24/12 tc7k1c) 894 = PENUMBRA REAL en las tres sombras del jugador y en la del estadio: x tamano del sol (0 = 1 = el real), w 1 = como antes. (24/12 tc7k1c) 890 a 893 = EL ESTADIO EN LOS RAYOS (rtestadio.cpp, pes_estadio.hlsli). (24/12 u0pb22) 889 = PASTO EN LA CAMARA DE JUEGO (grass.cpp, 498b30, pes_grass_cull_cs): x pasto desde el saque, y ancho minimo px. Antes: kParamCount = 889
// (24/12 vcc50i) 882 = ROPA CON FISICA EN LA SOMBRA (headshadow.cpp HeadShadowKit*, hooks.cpp KitAtlas, pes_headshadow.hlsli: x prende, y margen mm, z corrimiento de la quieta cm, w vista), 883 (DLL) = su estado. 884 = camisetas por personaje (cuerpo.cpp ShAssign): x 1 = como antes, por lugar. (24/12 q6o44g) 888 (DLL) = sol del cuadro con la cuenta vieja (M^T), solo para las cejas y la brujula; 628.y = 1 = la 111 y la 435 como antes. 880..884 vcc50i, 885..887 u0pb22 (pasto)
// antes: constexpr int kParamCount = 888;   // (23/12 noche) PASTO DE CERCA Y EN GAMEPLAY (hilo del pasto de cerca): 885 = x 1 contar las tarjetas con el alto real, y alto minimo en pantalla px, z cuanto puede crecer, w pasto del mod hasta la camara (0 no / 1 si el juego no dibuja el suyo / 2 siempre); 886 = x relieve de lejos, y luz dentro de la mata, z translucidez de cerca; 887 = x capas lejos, y capas a media distancia, z tarjetas bajo las hojas 3D
// antes: constexpr int kParamCount = 882;   // (24/12 tc7k1c) 881 = MALLAS LIVIANAS EN LOS RAYOS (rtshadow.cpp + pes_rt_gs.hlsli: x 1 = como antes (mallas enteras, entran 2 o 3 jugadores), y detalle 0 = 1, 0.25..1, z miles de triangulos que mira la placa por cuadro 0 = 1600); 880 la usa vcc50i (piernas), 885..888 u0pb22 / q6o44g
// antes: constexpr int kParamCount = 881;   // (23/12 vcc50i) 880 = LIGAMENTOS Y TENDONES DE LA PIERNA (pes_limb_relief.hlsli PesLegH: x fuerza, 0 = apagado, 0.35 = como el visor; solo shader)
// antes: constexpr int kParamCount = 880;   // (23/12 vcc50i) 879 = BRAZO BAJO LA MANGA LARGA (cuerpo.cpp KitClsPresent + pes_skintone.hlsli PesArmSleeveHide: x 1 = el brazo del cuerpo propio no se dibuja en los jugadores de manga larga, camiseta interior o manga de arquero; y 1 = prueba, se lo saca a todos)
// antes: constexpr int kParamCount = 879;   // (23/12 vcc50i) 878 = ESFUERZO POR PIERNA COMO EL VISOR (musculo.cpp LegDin: x 1 = si, y 1 = solo jugadores en pantalla, z alto minimo en px, w tope de jugadores); 861..877 las usa el hilo de los parpados (PR 138)
// antes: constexpr int kParamCount = 878;   // (23/12 mhop1p) 861..877 (DLL) = semilla de la mirada viva por jugador (skintone.cpp GazeSeedPresent); 650 y = claridad del iris contraria a la luz, z = mirada viva cortada como antes, w = 1 pupila corrida en el ojo derecho como antes
// antes: constexpr int kParamCount = 861;   // (23/12) 860 = CARAS CONVERTIDAS, ARREGLO AUTOMATICO (caras_hd.cpp + caranormal.h: x 0 no / 1 solo el Dibu / 2 todas, y cuanto baja el grano del relieve 0..1.5, z 1 = completar mipmaps)
// antes: constexpr int kParamCount = 860;   // (23/12) 859 = CAMARA LIBRE CON LOS EFECTOS DE LA BAJA (x 1 = si, y numero f, z desenfoque de movimiento, w metros nitidos adelante y atras; 0 = 5.6 / 0.3 / 1; freecam.cpp)
// antes: constexpr int kParamCount = 859;   // (23/12) 858 = SOL REAL del sol libre (x = 1: la atmosfera del motor pone color, cielo y ambiente segun la altura; solibre.cpp)
// antes: constexpr int kParamCount = 858;   // (23/12 tc7k1c) 854..856 (DLL) = vista con la que se escribieron las cajas de la sombra por personaje (pes_hsview.hlsli); 857 = CAMARA EN MOVIMIENTO (para comparar: x = 1 la sombra fina como antes, y = 1 los rayos sin el refuerzo al girar)
// antes: constexpr int kParamCount = 854;   // (23/12 tc7k1c) 853 = PIEL Y PELO EN LOS RAYOS (619b, va con 808: x piel, lo tapado se tine de rojo como la luz que viaja por adentro; y pelo, deja pasar luz con su color; z color del jugador que rebota en el pasto; w pasto: lo tapado pesa mas en la base de la hoja y menos en la punta; 0 = 1, negativo = nada)
// antes: constexpr int kParamCount = 853;   // (22/12 tc7k1c) 811 / 812 = centro de las cajas 2 y 3 de la sombra por personaje (antes 318 / 319: pisaban los ojos y la luz de prueba), 813..852 = capsulas (antes 570..609: pisaban la distancia del detalle). Las escribe la DLL (headshadow.cpp), no van al ini
// antes: constexpr int kParamCount = 811;   // (22/12 tc7k1c) 810 = SOMBRA CON RAYOS EN EL PASTO (pes_rtshadow.hlsli: x cuanto reemplaza a la borrosa del juego, 0 = entero, negativo = nada, solo suma; y (23/12) sombra propia en el rebote del pasto, 0 = entera, negativo = nada; z (23/12) luz del cielo y del pasto segun hacia donde mira, 0 = 1, hasta 2, negativo = nada; w (23/12) contacto en el pasto junto al botin, 0 = 1, negativo = nada)
// antes: constexpr int kParamCount = 810;   // (22/12 tc7k1c) 808 = LUZ DE AMBIENTE CON RAYOS (rtshadow.cpp + pes_rtamb.hlsli: x = 1 prende, y oclusion 0 = 1, z rebote 0 = 1, w rayos por punto 0 = 4); 809 la escribe la DLL (x fuerza, y alcance m, z ms, w = 1 con albedo)
// antes: constexpr int kParamCount = 808;   // (22/12 tc7k1c) 807 = REVISION Y TEXTURAS (revision.cpp: x = 1 avisos en pantalla de los sistemas prendidos que no hacen nada, y = textura de trabajo a la vista: nunca se guarda; z / w libres)
// antes: constexpr int kParamCount = 807;   // (22/12 q6o44g) 805 = PIEL DE LA VISTA PREVIA v41 (x = 1 perfil nuevo del SSS, pes_sss_real.hlsli y skintex.cpp; y freno de naranja y rosado; z poros propios en face_nrm; w reservada: ojos; fila vacia = como antes); 806 = x color de la sombra del pelo en la piel, y caminos del sudor (pes_sweat_paths.dds), z movimiento del pelo en vivo, w = 1 sombra por personaje sin ubicar el cuerpo y la ropa (como antes del 22/12, para comparar)
// antes: constexpr int kParamCount = 805;   // (21/12 tc7k1c) 804 = FRANJA DE LAS CASCADAS DEL SOL (exepatch.cpp hk_ShadowExec: x largo maximo de la franja en m desde el jugador mas cercano 0 = como el juego, y margen despues del mas lejano 0 = 10 m del juego)
// antes: constexpr int kParamCount = 804;   // (20/12 q6o44g) 802 = PASADA PROPIA DEL PELO CON HEBRAS (hairown.cpp + pes_hairown*: x = 1 prende (fila vacia = apagado), y fuerza del ambiente de la sonda del jugador 0 = 1, z fuerza de la cobertura 0 = 1, w = 1 vista de prueba magenta); 803 la escribe la DLL (x = 1 la pasada dibujo hace < 0.5 s, y = 1 marca suspendida por listas perdidas)
// antes: constexpr int kParamCount = 802;   // (19/12 kwjiz1, filas 758..799 reservadas para el body mod vcc50i) 800 = PUENTE DX12, SOMBRA DEL SOL CON TRAZADO DE RAYOS (rtshadow.cpp + pes_rtshadow.hlsli, t64 de las 5 pasadas del sol: x = 1 prende (fila vacia = apagado), y fuerza 0 = 1, z = 1 vista de prueba (solo los rayos), w rayos por pixel 0 = 1, max 4); 801 la escribe la DLL (x mascara valida, y modo 1 mismo cuadro / 2 cuadro anterior, z ms de GPU, w miles de triangulos)
// antes: constexpr int kParamCount = 758;   // (15/12 wa64mk) 757 = FOTO EN 2K (supershot.cpp, Ctrl + Alt + K: x = 1 empezar (la DLL lo vuelve a 0), y cuadros 0 = 12, z cuadros de espera 0 = 30, w enfoque 0 = 0.3 / negativo = sin enfoque)
// antes: constexpr int kParamCount = 757;   // (15/12 vsm0dc) 723 = PLIEGUES DE LA REMERA SEGUN LA POSE (musculo.cpp ShirtPoseFrame + pes_shirtpose.hlsli, t47 pes_pliegues_remera.dds: x = 1 apaga, y fuerza 0 = 1, z = 1 todas las camisetas (0 = solo tela 2 = Argentina), w prueba 1..5); 724..756 las escribe la DLL (724 cabecera, 725 + i jugador i)
// antes: constexpr int kParamCount = 723;   // (15/12 tc7k1c) 722 = SSS EN LA TEXTURA DEL CUERPO (skintex.cpp + pes_bodytex_*, aa7d t48 / t49 / b8: x = 1 apaga, y cuanto 0 = 1, z cuerpos con cuadro valido (lo escribe la DLL), w reservado)
// antes: constexpr int kParamCount = 722;   // (15/12 q6o44g) 721 = MAPA DE OPACIDAD DE 4 CAPAS DEL PELO CON HEBRAS (headshadow.cpp + hooks.cpp HairDomReplay + pes_hairdom.hlsli, t63: x fuerza 0 = 1, y fondo de la ultima capa en mm 0 = 40, w = 1 apaga)
// antes: constexpr int kParamCount = 721;   // (15/12 tc7k1c) 655 = LUZ DE AMBIENTE POR JUGADOR (config.cpp UpdatePlayerSkySH + 619b: x fuerza del reparto 0 = 1, y lado de la tribuna 0 = 1, z 1 = deja tambien cielo 47 / pasto 42 / piel 259, w = 1 apaga; fila vacia = prendido); 656..720 = las escribe la DLL (656 info, 657 + 8 i: sonda i = 27 coeficientes + centro)
// antes: constexpr int kParamCount = 655;   // (15/12 tc7k1c) 654 = PIEL ROJEZ EN REPOSO Y SEBO EN MANCHAS (5ce3: x rojez 0 = 0.35, y manchas de brillo 0 = 1, z corte del brillo en el poro 0 = 1, w = 1 apaga)
// antes: constexpr int kParamCount = 654;   // (15/12 tc7k1c) 653 = HEBRAS DE LA BARBA SOLO DE CERCA (02f1 / c75f, color de vertice G de hair_high v8 de Messi: x mm por pixel donde empiezan a apagarse 0 = 0.25, y donde terminan 0 = 0.5, w = 1 siempre)
// antes: constexpr int kParamCount = 653;   // (15/12 tc7k1c) 652 = PELUSA CON PELOS DE VERDAD, pegados a la piel, solo caras con mapa propio (pes_skinthk_ps -> t62.a -> 619b: x pelos por mm2 0 = 4, y largo mm 0 = 1.5, z grueso micras 0 = 30, w = 1 apaga)
// antes: constexpr int kParamCount = 652;   // (15/12 tc7k1c) 651 = EXPOSICION DE LA CARA EN PRIMER PLANO (filmtone.cpp: x = 1 apaga, y EV maximo 0 = 0.4, z contraste desde el que actua 0 = 3, w codo de las luces 0 = 1); 649 / 650 reservadas para el hilo de los ojos; 648.z / w los escribe la DLL (EV de la cara aplicado, codo aplicado)
// antes: constexpr int kParamCount = 651;   // (15/12 68b8mw) 650 = PARPADOS QUE SIGUEN AL OJO con las expresiones apagadas (exprbones.cpp): x = 1 apaga
// antes: constexpr int kParamCount = 650;   // (15/12 68b8mw) 649 = AJUSTE DEL OJO AL HUECO (VS 69758ab9): x tamano del globo (0 = 1.06), y adelante mm (0 = 0.5), z arriba mm, w = 1 apaga
// antes: constexpr int kParamCount = 649;   // (15/12 tc7k1c) 648 = la escribe la DLL (grass.cpp, no va al ini): x borde real de las hojas 3D (franjas de 1/4 de octava de px/m, como el CS), y umbral con que se conto (0 = sin dato)
// antes: constexpr int kParamCount = 648;   // (15/12 tc7k1c) 647 = LUZ EN LAS PUNTAS DEL CESPED (619b): x = 1 apaga, y fuerza (0 = 1), z dorado de la punta (0 = 1)
// antes: constexpr int kParamCount = 647;   // (15/12 q6o44g) 646 = CAMINOS Y ZONAS MOJADAS DEL SUDOR (pes_sweat2.hlsli PesSwPaths): x = 1 apaga, y cantidad (0 = 1)
// antes: constexpr int kParamCount = 646;   // (14/12 q6o44g) 645 = MAPAS DE PIEL PROPIOS DE UNA CARA (skinown.cpp, PES21FX\\mapas_piel\\<id>.dds): x = 1 apaga, y fuerza de la oclusion (0 = 0.55; negativo = sin)
// antes: constexpr int kParamCount = 645;   // (14/12 tc7k1c) 644 = KITS HD POR PARTE (pes_prints.hlsli): x escudo, y detalles, z dorsal (fuerza de su normal y altura, 1 = como venia), w desplazamiento en mm (parallax; fila en 0 = 1, 1, 1, 1.5)
// antes: constexpr int kParamCount = 644;   // (14/12 tc7k1c) 643 = SSS DE PANTALLA (pes_sss_real.hlsli): x = 1 apaga la textura antes y despues de difundir, y mezcla 0 = 0.5; w = 1 apaga el alcance por zona (grosor y curvatura horneados), z fuerza 0 = 1
// antes: constexpr int kParamCount = 643;   // (14/12 tc7k1c) 642 = GROSOR Y CURVATURA HORNEADOS DE LA PIEL (skinthk.cpp + pes_skinthk.hlsli: x = 1 apaga, y mezcla con la medida del sol 0 = 0.5 / negativo = solo la medida, z curvatura horneada 0 = 1 / negativo = la de pantalla)
// antes: constexpr int kParamCount = 642;   // (14/12 tc7k1c) 641 = VISTAS DE DIAGNOSTICO (nunca se guarda): x ojos (1 iris y pupila, 2 luz de cada ojo, 3 sombra del parpado; fccd955f), y pelo con hebras (1 direccion, 2 pigmento, 3 luz por hebra; pasadas del sol); 640 = pelo hebras desde tarjetas (q6o44g)
// antes: constexpr int kParamCount = 641;   // (14/12 q6o44g) 640 = PELO, HEBRAS REALES DESDE LAS TARJETAS (x = 1 prende; y cantidad 0 = 1; z eje 0 medir / 1 a lo largo de v / 2 de u; w altura 0 = 1; fila vacia = apagado); 638 = PELO CON HEBRAS REALES (x = 1 apaga: pelo como antes; y brillo 0 = 1; z luz que atraviesa 0 = 1; w detalle de hebras 0 = 1; fila vacia = prendido); 639 = la escribe la DLL (hairtan.cpp, no va al ini): x = 1 el buffer de hebras esta vivo
// antes: constexpr int kParamCount = 640;   // (14/12 q6o44g) 638 = PELO CON HEBRAS REALES (x = 1 apaga: pelo como antes; y brillo 0 = 1; z luz que atraviesa 0 = 1; w detalle de hebras 0 = 1; fila vacia = prendido); 639 = la escribe la DLL (hairtan.cpp, no va al ini): x = 1 el buffer de hebras esta vivo
// antes: constexpr int kParamCount = 638;   // (14/12 tc7k1c) 637 = SSS EN TEXTURA CON DISPERSION REAL (5ce3: x = 1 vuelve a solo sumar la luz de la penumbra)
// antes: constexpr int kParamCount = 637;   // (14/12 68b8mw, filas dadas por el hilo padre tc7k1c) 635 = PESTANAS v3: y = 1 apaga el perfil de la textura original que arma la DLL (lash3d.cpp; era 629 en la rama 68b8mw); 636 = OJOS v2 (solo shader fccd955f: x = 1 apaga, y sombra del parpado 0 = 1, z claridad del iris 0 = 1; fila vacia = prendido; era 630)
// antes: constexpr int kParamCount = 635;   // (14/12 juntado en tc7k1c) 634 = KIT EN 4K SOLO CERCA (359zia, era 628; la escribe kits_hd.cpp, no va al ini)
// antes: constexpr int kParamCount = 634;   // (13/12 juntado en tc7k1c) 632 = LENTE DEL MOTOR para el bokeh (hpl6ke, era 630; la escribe la DLL, dof.cpp); 633 = COLOR SEGUN EL CLIMA Y LA LUT DEL ESTADIO (hpl6ke, era 631: x fuerza del clima, y color de la LUT 0.35, w on)
// antes: constexpr int kParamCount = 632;   // (13/12 tc7k1c f) 631 = rebote del pasto con forma (x = 1 como antes: caida lineal y verde entero; 619b)
// antes: constexpr int kParamCount = 631;   // (13/12 hilo cejas) 630 = MAPA (era 628 en su rama; renumerada al juntar con la camara real 628 / sol 629) DE OPACIDAD DE LAS CEJAS CON HEBRAS (headshadow.cpp: x = 1 vuelve a las hebras en la profundidad del atlas; fila vacia = mapa de opacidad)
// rama hpl6ke: constexpr int kParamCount = 632;   // (13/12 hpl6ke) 631 = COLOR SEGUN EL CLIMA Y LA LUT DEL ESTADIO (filmtone.cpp + 5f32caac: x fuerza del clima 0 = 1, y color de la LUT del estadio 0..1 (fila vacia = 0.35), w on; fila vacia = prendido)
// rama hpl6ke: // antes: constexpr int kParamCount = 631;   // (13/12 hpl6ke) 630 = LENTE (628 / 629 quedan para tc7k1c: camara real y sol en el mundo) DEL MOTOR para el bokeh (dof.cpp, la escribe la DLL, no va al ini: x K = f / (N (fd - f)), y enfoque m, z numero f, w 1 = dato fresco)
// antes: constexpr int kParamCount = 630;   // (13/12 tc7k1c e) 628 = CAMARA REAL en la composicion (x = 1 vuelve a la cuenta de antes; 619b y medidor de luz: vista -> mundo con las columnas de m_view, medido en el log "cielo:"); 629 = sol en el MUNDO real (la escribe la DLL: xyz, w altura en grados; la 111 queda como estaba para las cejas)
// rama 359zia: constexpr int kParamCount = 629;   // (13/12 359zia) 628 = KIT EN 4K SOLO CERCA (kits_hd.cpp la escribe cada cuadro, no va al ini: x distancia real m hasta donde se usa la 4K y las partes propias, y paso suave m, z jugadores que entran, w = 1 limite activo; pes_kithd.hlsli)
// antes: constexpr int kParamCount = 628;   // (13/12 tc7k1c d) 627 = EXPOSICION ESTABLE AL ACERCAR / ALEJAR LA CAMARA (filmtone.cpp: x = 1 apaga, y margen EV alrededor de la exposicion de la toma abierta 0 = 0.3, z segundos de memoria 0 = 20; w la escribe la DLL: 1 = limite puesto, 0 = libre)
// antes: constexpr int kParamCount = 627;   // (13/12 tc7k1c c) 625 = sol de calidad / penumbra / TRM / grosor por modelo (solo shaders: x ancho de la penumbra, y grosor por modelo, z correccion del TRM, w on); 626 = SSS EN LA TEXTURA (skintex.cpp: x = 1 apaga, y cuanto, z cuadros en uso lo escribe la DLL)
// antes: constexpr int kParamCount = 625;   // (12/12 tc7k1c b) 623 = ganancia del ambiente SOLO de la piel (la escribe lightmeter.cpp: x ganancia, y relacion al sol / de espaldas medida, z objetivo, w N.L; fda6 y 619b); 624.x = 1 apaga esa calibracion (0 / fila vacia = calibrada)
// antes: constexpr int kParamCount = 623;   // (12/12 tc7k1c) 622 = relieve fino fuera de la luz difusa de la piel (x fuerza 0 = 1, y radio mm 0 = 2, w on; fila vacia = prendido; pes_skindiffn.hlsli en las 5 pasadas del sol)
// antes: constexpr int kParamCount = 622;   // (10/12 wn91iz) 620 = tabla de color con la curva filmica y el balance de blancos DEL MOTOR (x cuanto queda del look viejo, y blanco K 0 = 7000, z EV, w on; fila vacia = prendido; filmtone.cpp, 5f32caac t40); 621 = pie / hombro / pendiente / recorte de blancos (0 = los del motor para ese estadio y hora)
// antes: constexpr int kParamCount = 620;   // (10/12 wn91iz) 619 = oclusion con grosor (mascara de visibilidad en pes_gtao_ps: x grosor m 0 = 0.18 + 0.4 cm/m, w on; fila vacia = prendido)
// antes: constexpr int kParamCount = 619;   // (09/12 wn91iz b) 618 = la misma piel en todo el cuerpo (x piso del ancho de la pre-integrada 0 = 0.30, y perfil por melanina de cerca 0 = 1, w on; fila vacia = prendido; pes_skin5 PesSkScatT / PesSk618On, pes_sss_real)
// antes: constexpr int kParamCount = 618;   // (09/12 wn91iz) 617 = sombra del pasto en el mundo (w447 v2: x radio del filtro en texeles 0 = 1.5, y altura del pie cm 0 = 1, w on; fila vacia = prendido; grass.cpp SunWorld*, pes_grass.hlsli PESSunVisWorld)
// antes: constexpr int kParamCount = 617;   // (03/12 08uxdh) 616 = piel v5 (x on, y peso del lobulo ancho del brillo 0.85, z diagnostico verde = SSS en pantalla / rojo = pre-integrada; pes_skin5.hlsli; fila vacia = prendido); (03/12 55gg2s) 562 = pestanas 3D (x capas extra 0..3, y curva, z sombra en el atlas, w on; lash3d.cpp, VS 66917213, pes_lashat_*; fila vacia = apagado; 559..561 = sg9jj5); (03/12 sg9jj5 pasos 2 y 3) 562 = pestanas 3D (hilo de pestanas); 563..566 cabeza de cada caja de sombra (DLL); 567 / 570..609 capsulas de luz de ambiente (DLL), 568 sus controles (ini); 569 rebote del estadio (ini), 610 su estado (DLL); 611..615 libres
// antes: constexpr int kParamCount = 562;   // (03/12 sg9jj5) 559 = sombra por personaje (x on, y penumbra, z tope de dibujos repetidos por cuadro, w sombra fina en el piso; pes_headshadow.hlsli, headshadow.cpp; fila vacia = prendido); 560 / 561 = las escribe la DLL (frente / fondo / px de la caja; centro de la caja 4), no van al ini; (02/12 sg9jj5) 558 = manos y short (x piel fina de las manos / SSS, y el short choca con los muslos reales, w on; aa7d1833, cuerpo.cpp + cloth_sim; fila vacia = prendido); (02/12 sg9jj5) 557 = reflejos en pantalla v2 (x fuerza, y distancia m, z cancha mojada, w on; 619b PESSsrTrace; fila vacia = prendido); (29/11 cvyfex) 554 = cara, ideas de GTA 6 (x pelusa de la piel a contraluz, y aspereza, z linea de agua del ojo, w on; 619b; fila vacia = prendido); (02/12 sg9jj5) 556 = oclusion direccional de cerca (x normal doblada en el cielo, y brillo por conos, z alcance cm, w on; 619b PESLocalBent / PESConeSO, pes_gtao_ps 4 rebanadas de cerca; fila vacia = prendido); (01/12 sg9jj5) 555 = luz y sombra del dia en el pasto (x rayos del sol entre las tribunas en la volumetrica 619b, y recortes y polvo hacen sombra pes_contact3, w on; fila vacia = prendido); 553 = rebote de varios saltos (x cuanto, w on; pes_ssgi_ps lee la historia t5 y la camara anterior b3; fila vacia = prendido); (28/11 oct0yg) 551 = calima de verano (x on, y fuerza px, z desde m; 5f32caac); 552 = la escribe la DLL (x calor del aire 0..1); (28/11 yo8viw) 546 = pasto con los focos de noche (x luz que cruza las hojas, y brillo de la carpeta, z concentrado, w on; pes_grass_foco.hlsli); 547 = charcos con lluvia (x cantidad, y brillo, z tamano m, w on); 548 = riego antes del partido (x cantidad, y minutos hasta secarse, w on); 549 = dia despejado (x sombra con detalle, y sol sin lima, w on; 619b); 550 = lente de TV (x destellos en estrella, y largo, z aberracion cromatica, w on; 5f32caac); 544 / 545 = ru34vc   // (23/11 ru34vc k) 543 = piel a contraluz por grosor real en los focos (x on, y fuerza, z grosor maximo cm; pes_foco_noche, 9ce9 / d503); (23/11 ru34vc j) 542 = noche (x sombra de cada torre, y distancia minima de la luz m, z densidad de la bruma, w haz on; pes_foco_noche); (23/11 ru34vc i) 541 = LED en el rebote (x cuanto, w on; pes_ssgi_ps, ssgi.cpp t4); (23/11 ru34vc h) 540 = cielo dibujado (x color del cielo fisico, y degrade fisico, z dispersion multiple de las nubes, w on; 9adf); (23/11 ru34vc g) 539 = contacto v3 en la cara (x oscuridad maxima, y largo cm, w on; pes_contact3); (23/11 ru34vc f) 538 = sombra larga en el pasto (x on, y largo m, z px, w distancia; pes_contact3); (23/11 ru34vc e) 537 = grano del cuero de la pelota (x relieve, y celdas por uv, z surcos mates; aadffecf); (23/11 ru34vc d) 536 = sombra de los pies en el pasto (x on, y radio m, z fuerza; pes_skyvis_ps .a del pasto, 619b); (23/11 ru34vc c) 535 = laca de la pelota (x brillo del sol, y rugosidad, z cielo, w on; 619b); (23/11 ru34vc b) 534 = visibilidad del cielo de lejos (x on, y radio m, z cuanto en la luz de cielo y los reflejos, w cuanto en la luz ambiente del estadio; pes_skyvis_ps, gtao.cpp, t50); (23/11 ru34vc) 525 = cielo como luz (x on, y grados de horizonte que tapan las tribunas, z rebote de la cancha); 526 = sombras de contacto v3 (x on, y pasos, z largo en px, w grosor; pes_contact3.hlsli); 527..533 = armonicos del cielo (los escribe la DLL, no van al ini); (23/11 8z607v) 520 = LOD de los suplentes (x distancia del detalle; banca.cpp); (16/11 d9ybe2) 519 = vistas de diagnostico del cuerpo (x torso a traves, y cuanto, z costuras / textura; kDebugParams, pes_debug_cuerpo.hlsli); (17/11 8z607v) 518 = ropa y clips de los suplentes, paso 2e (x ropa 0 clima / 1 pechera / 2 campera, y pechera 0 del juego / 1 de cada equipo, z probar clips, w clips de la sala; banca.cpp); 517 = suplentes reales sentados, paso 2a (x on, y % con pechera, z altura del asiento cm, w adelante / atras cm; banca.cpp); 516 = banco de suplentes paso 1 (x on, y esconder el banco de Konami, z anotar cinematicas, w tope de suplentes por equipo; banca.cpp); (14/11 0kygek) 515 = variedad del publico por hincha (x on, y altura, z contextura y panza, w cabeza; pes_crowd_face.hlsli PesCrowdVariety); (14/11 sk9ema) 514 = banderin del corner con tela propia (x on, y cuanto viento le llega, z peso de la tela, w arrugas; banderin.cpp); (14/11 yo8viw) 512 = contraluz del pasto (x con el color de la hoja, y verde siempre verde, z menos paja mirando para abajo, w ancho del halo del sol); 513 = sombreado del pasto (x hondura dentro de la mata, y sombras de contacto entre hojas, z cielo verde azulado en la sombra, w cera segun el angulo); (14/11 sk9ema) 508 = viento por altura (x perfil, y minimo al ras del suelo, z tope arriba, w viento por debajo de la remera); 509 = la escribe la DLL (x pasto, y ropa con la altura, z borde, w = 1); 510 = probar el viento (x prueba, nunca se guarda; y m/s, z rumbo, w desde abajo a mano); 511 = la escribe la DLL (x viento vertical m/s); (13/11 pasto, build siguiente) 505 colision del botin (x fuerza, y distancia m, z pies a la vez, w s acostado; la DLL elige los pies en compute -> pes_feet en t10 del VS del pasto, pitchwear.cpp), 506 sol en las puntas / rayos, 507 x el pasto acompana a la pelota; (13/11 sk9ema etapa 2b, menu "Viento") 501 = x preajuste (0 segun el partido, 1 calmo, 2 brisa, 3 ventoso, 4 tormenta), y rumbo fijo, z rumbo grados, w cambio durante el partido; 502 = x rachas, y largo de las rachas, z turbulencia, w giro del rumbo; 503 = x reparo manual, y reparo, z viento en el pasto, w viento en la ropa; 504 = viento de dentro de 2 s (la escribe la DLL: x, y rumbo, z m/s, w racha); 499 = x viento en la red, y red mojada con lluvia, z menos cielo dentro del arco (199d37), w libre, 500 = x viento bajo techo (0 auto, 1 siempre afuera), y viento que queda bajo techo (z / w libres) (redes.cpp, wind.cpp; la fisica de la red va por Sider: PES21FX_redes.lua); (13/11 tanda 2 pasto) 496 luz de cerca (x un sol, y puntas, z profundidad), 497 TAA del pasto, 498 camara (la escribe la DLL, no va al ini); 446 pelota, y447 cielo en la sombra, z447 pisadas v2, 448 pisadas de lejos / repeticiones / pisadas lentas; (13/11 sk9ema) 494 / 495 = viento unico (wind.cpp; los escribe la DLL, no van al ini; z353 lo prende); (13/11 5iuz5z) 493 = x cuanto pesa la estamina del juego en el sudor (y..w los escribe la DLL); 457..459 = sudor 2 (457: x on, y cantidad, z gotas, w velocidad; 458: x secado, y lluvia en la piel, z gotas de lluvia, w camiseta; 459: x / y sudor / lluvia de prueba, z diagnostico, w peso del clima), 460..492 = tabla de sudor por jugador (la escribe la DLL, sudor.cpp; no va al ini); (12/11 yo8viw) 456 = color del pasto elegible (x tono, y cuanto, z / w tono y saturacion personalizados); (12/11 hefeaf) 455 = sol libre (x color segun la altura, y recorrido del dia grados/s, z nubes que pasan); (13/11 yo8viw) 454 = TAA (x detalle en movimiento, y menos titileo en paneos, z caja pareja quieta, w nitidez extra solo quieta); 449 = desenfoque de movimiento (x menos en camara lenta, y en paneos, z en zoom, w velocidad de desenfoque completo); 447 = x sombra con el mismo verde, w sombra real en las puntas; 450 = sol libre (x sombras que lo siguen, y azimut desde el sol del partido, z temperatura K, w giro grados/s), 451 = x copiar el sol del partido, 452 / 453 = direccion y tinte del sol libre (los escribe la DLL, no van al ini); (12/11 yo8viw) 445 = x sombras de las matas con el sol bajo, y borde de las sombras con hojas, z halo de contraluz, w polen y motas a contraluz; 444 = x brillo con el sol a la espalda (oposicion), y mezcla de variedades del pasto; 443 = x pasto delante de la pelota (pelota asentada), y delante de los botines, z lineas gastadas por el juego, w franjas que se borran donde se juega; 442 = el pasto reacciona a la pelota (x empuja y arrastra, y rastro peinado, z rebote de las hojas 3D, w onda al picar); 441 = x desgaste solo en la repeticion (para grabar), y pisadas en la posicion real del botin, z exagerar las pisadas; 439 = x hojas sueltas mas altas, y cuanto mas altas, z base menos saturada, w pelota asentada en el pasto; 440 = x sombra del estadio en las hojas (con x290 = 1), y definicion del TAA, z luz del cielo en la pelota y los botines; 438 = x reparto natural de las hojas (sin filas); 436 = x brillo estable al mover la camara, y color del cielo en el pasto, z el sol pinta las puntas, w pelota y botines dentro del pasto; 437 = x prueba del desgaste ya; (12/11 4wp0pj) 435 = arriba del mundo en espacio de vista (la escribe la DLL, no va al ini); (12/11 4wp0pj) 434 = botines sucios a prueba (x tierra, y pasto forzados en el momento; 0 = lo del partido); (12/11 yo8viw) 432 = hojas 3D angostas (x desde donde, y ancho, z cantidad) y w alto parejo; 433 = x brillo del natural, y / z translucidez y mojado a distancia, w viento nuevo; 431 = desgaste real (x on, y diferencia por accion); (11/11 4wp0pj) 430 = botines sucios por jugador (x cantidad, y relieve, z pasto pegado, w se desprende); (10/11 a31psl) 427 / 428 = arrugas por jugador; (11/11 3icxbh) 429 = vistas del Motor en tiempo real (x vista de G-buffer, y alambre, z corte de pantalla, w escala de profundidad; nunca se guarda)
// antes 427:           // float4 x 348 -> t120 en los shaders (IniParams.Load(int2(i,0))). (20/10: era 128 y los parametros 128+ se perdian; 25/10: 256 -> 320, la ropa contra el cuerpo usa 256 / 257; 27/10: 320 -> 336: la fila 320 (torso bajo la camiseta) quedaba fuera y el ini la descartaba; 31/10: 340 -> 344 (expresiones 340 / 341); 01/11: 344 -> 346: 343 camara lenta, 344 / 345 camara libre; 01/11 b: 346 -> 347: 346 seguir la cara; 347 -> 348: 347 abrir la boca / nariz; 348 -> 349: 348 musculos virtuales; 01/11 c: 349 -> 351: 349 torso, 350 boca por huesos; 351 torso bajo la camiseta ajustada; 352 mangas mas pegadas al brazo; 353 viento por partido; 03/11: 354 -> 355: 354 ojos en circulos (expresiones); 355 -> 356: 355 gestos enojo / sonrisa / asombro / hablar; 04/11: 356 -> 357: 356 grito, puchero, perfiles por cara; 04/11 b: 357 -> 359: 357 / 358 teselacion de la cara; 04/11 c: 359 -> 360: 359 relieve de la teselacion; 04/11 d: 360 -> 361: 360 prueba de la teselacion; 04/11 e: 361 / 362 sliders por hueso (expresiones); 363 -> 364: 363 caja de las piernas del atlas de sombras (grosor de la piel))   // (04/11 g) 364 = teselacion del cuerpo -> 365; (04/11 h) 365 = angulo de las cejas (expresiones), 366 = borde del ojo -> 367; (04/11 i) 367 = color de las cejas del jugador -> 368; 368 = pestanas con hebras -> 369; (04/11 l) 369 = color de ceja a contraluz, 370 = hebras extra por jugador -> 371   // (04/11 m) 371 / 372 = teselacion por jugador -> 373; (05/11) 373 cejas de todos, 374 mascara de la boca (kd63zh) -> 375; (kd63zh 07/11) 375 medidor GPU, 376 teselacion, 377..381 luz del editor -> 382; (ew7o8w 07/11) 382 ceja pintada -> 383; (07/11) 383 = clip .gani de la cara -> 384; (08/11) 384 = reservada (parches de sombras del motor, rama publica d5597d), 385 = luz volumetrica del editor, 386 = kelvin, relleno y recorte en Manual -> 387; (08/11 0dlnmc) 387 GTAO corto alcance + sombra de contacto, 388 sombra de los dientes -> 389; (08/11 pasto) 389 huellas / terrones, 390 reaccion / tamano / polvo / calidad -> 391; (08/11) 391 = abrir / cerrar los ojos (expresiones) -> 392; (08/11 c) 392 libre (reservada), 393 = pasto del mod en el editor (experimento) -> 394; (08/11 7nx0cr) 394 = gestos del publico (huesos de la cara por hincha) -> 395; (08/11 vamwp7) 395 / 396 = animaciones realistas (vida, respiracion, esfuerzo, asimetria, concentracion), 397 = suavizado de los gestos del juego + transicion de los clips .gani; (08/11 fnal0z) 398..401 = escudo bordado / impreso y color de la camiseta de local y visitante (los escribe la DLL desde match.ini, no van al ini) -> 402; (08/11 vl85zs) 402 barba, 403 grosor de cejas, 404..406 opciones de hebras; (08/11 y kd63zh) 407 = tipo de cesped, humedad, variedad de matas y rebote en la pelota, 408 = rachas y direccion del viento + tamano de matas, 409 = color y largo de las puntas al sol, 410 = FPS objetivo / densidad minima en vistas cercanas, (0qtsss) 411 = calidad maxima del editor (SSGI completo, AO), 412 = hojas anchas (segundo tipo de hoja), (08/11 aa) 413 = rebote tras la pisada / sombra entre hojas por tipo / transmision con el sol, (08/11 ab) 414 = el sol pinta el pasto (cuanto, saturacion, hoja encendida de costado; w414 fuerza del sol de hora pico, la escribe la DLL), (08/11 ac) 415 = reloj del sol de la DLL (x hora, y altura, z sube / baja, w sol bajo: amanecer / atardecer) -> 416; (08/11 ffer05 n) (416 = hebras v3 vl85zs) 417 manos, 418 dedos, 419 brazos, 420 piernas: teselacion del cuerpo por parte -> 421; (08/11 qk2yxa) 424 = fondo del visor del editor (x 0 original / 1 negro / 2 imagen de PES21FX\fondos\) -> 425   // (08/11 vamwp7) 421 / 422 = por huesos: control total; (ffer05) 417..420 teselacion por parte, 423 desplazamiento HD; (qk2yxa) 424 fondo del editor; (vl85zs) 416 hebras v3 -> 425; (08/11 z3 vl85zs) 425 = hebras modo mixto (borde semitransparente) -> 426; (09/11 6nmngk) 426 = vista del esqueleto en Diagnostico (x, nunca se guarda) -> 427
// (26/10) filas de t120 ocupadas por tablas que escribe la DLL en cada cuadro (no usarlas para el ini): 194..254 tonos de piel por
// jugador (skintone.cpp), 257 cuadro de la ropa contra el cuerpo (cuerpo.cpp). 300..304 son de las manos (manos.cpp + pes_hands.hlsli; 303 = manos relajadas, 304 = unas de los jugadores con textura propia, pes_nailfix.hlsli en el PS aa7d1833; v12.6).
// 260..263 son de la musculatura (musculo.cpp: grupos de la v7 y musculos vivos).
// 290..292 y 294 pasto tanda 6 (26/10 f: sombra del sol y color del suelo en las hojas del mod, hundimiento y desgaste), 295 tanda 7 (27/10 h: lineas pintadas en las hojas, contraste por hoja, puntas al sol), 296 sombra del cesped fria / honda en la composicion, 299 tanda 9a (27/10 l: hojas solo sobre la base dibujada, oclusion promediada y lineas nitidas a media distancia); config.cpp pone sus valores por defecto.
// 264..284 variantes robusto / atletico de TorsoBody (skintone.cpp las escribe en cada cuadro: 264 = (t general, tabla, prendido),
// 265 + i = t de la entrada i de la tabla de jugadores); 285 = (prendido, texturas, definicion) del ini (pes_variants.hlsli);
// 286.x = relieve de TorsoBody al derecho (el PS de la piel invierte el verde de sus normal maps de 4096); 287 = hombros del menu
// Fisico (x inclinacion, y tipo, z tamano; por jugador, musculo.cpp); 288.x = columna marcada (t19 del PS de la piel); 289.x = base
// esculpida (el relieve del normal map de TorsoBody en la malla: filas 7..9 de los datos de t127 + correccion de la textura en t20);
// 293 = piel real (x prendido, y brillo, z translucidez; zonas del torso en t21 / t24; w = union suave del brazo con el torso).
// 320 = torso bajo la camiseta ajustada (27/10, pes_skintone.hlsli PesTorsoInset: x mm, w on; y 0 = toda la piel bajo la camiseta con fundido, 1 = solo el torso, 2 = preciso: lo que mide 327.w en t124, x = si no hay mapa).
// 321 = brazos, manos y muslos de TorsoBody para las caras reales (27/10, brazos.cpp: x prendido, y muslos, z tono forzado, w log).
// 322 = cuello de las caras reales fundido con el torso (27/10, pes_collar.hlsli en 5ce3 / ce188: x prendido, y alto mm, z cuanto, w diagnostico).
// 323 = ocultar la camiseta interior (inner*, highneck de common_package.fpk) al mirar el cuerpo sin camiseta (27/10, hooks.cpp: x prendido, w log); (27/10 d) y hundir la base del cuello de la cara bajo el torso en mm (VS faab87ee / 455eb97b, pes_collar.hlsli), z alto del fundido mm.
// 312 = sol estable (la DLL lo escribe cada cuadro: config.cpp, PESSunStable). NO usarla para otra cosa.
// 326 = costura del hombro de la musculatura (27/10, aa7d1833: x prendido, y ancho m, z fuerza; antes 312, chocaba con el sol).
// 325 = nitidez de las hojas del mod (27/10, grass.cpp: x ancho minimo de la hoja en px, 0 = el de la calidad x61).
// 329 = cesped al sol, tanda 11 (27/10 n: x transpiracion = translucidez de la punta + rocio en 1 de 8 hojas (18af), y desgaste mas visible (PESWear), z duracion del rastro de la pelota en s (pitchwear.cpp, pes_flat.G; 0 = 30), w rastro visible en el color (VS 498b, 5e92, c956); w112 = verde natural, cromatica r/g 0.78 b/g 0.42).
// 330 = nitidez extra con la camara quieta (27/10 n, 0f5c CAS: x fuerza que se suma a x39 segun 160.z cuadros desde el reinicio del TAA).
// 331 = piel (x giro del disco SSSS, hilo de piel e376066).
// 332 = antialiasing temporal del juego (27/10 n, PS 1a7534929602c747 reemplazado: x alfa minimo hacia el cuadro actual, y ancho de la caja, z alfa extra por contraste, w on/off; con w = 0 identico al juego).
// 333 = densidad adaptativa del pasto por FPS (27/10 o, grass.cpp GrassPresent: x FPS objetivo (0 = apagado; Calidad x61 = 4 Ultra la ignora), y densidad minima 0.2..1; multiplica Densidad x58 en la emision).
// 334 = pasto de la camara mas cercana, tanda 12 (27/10 p, >= 250-600 px/m, hojas del mod y parcelas del juego pegadas a la camara: x rocio fino (18af), y cal mas densa / borde irregular (498b), z sombra por hoja (18af)).
// 335 = luz volumetrica (31/10, composicion 619b: x densidad del aire 0 = apagado, y distancia maxima m, z fase HG hacia el sol, w altura de la bruma m; w12 = 4 la muestra sola).
// 336 = SSGI calidad (31/10: x muestras cercanas 8..16, y limpieza 0..2 = filtro espacial que respeta bordes al subir de resolucion, z nitidez por normales 0..4, w saturacion del rebote 0..2).
// 337 = SSGI (31/10: x cuanto recibe la piel 0..2, y distancia maxima m (0 = 90), z resolucion completa (ssgi.cpp), w sombra del sol alineada por shader (PESShadowAlign en pes_common.hlsli: p' = R^T R^T p antes de m_shadowProjection; prueba sin DLL de sombra_parche 1)).
// 338 = traspaso de luz en los kits con el grosor real del shadow map (31/10, 5 PS del sol: x densidad 1/m, y grosor maximo cm, z resto del modo viejo, w on).
// 340 = expresiones faciales (31/10, expr.cpp + pes_expr.hlsli en los VS faab87ee / 455eb97b: x prendido, y ganancia general (1 = juego), z tope del agregado en cm, w cuanto se suma de los gestos grandes (mandibula abierta) 0..1).
// 342 = lengua de la boca 3D (01/11, pes_expr.hlsli PesTongue en faab87ee; expr.cpp marca la malla de la boca: x fuerza, y movimiento vivo, z velocidad; w parpadeo del mod 0..1, PesBlink con los parpados que expr.cpp encuentra por malla).
// 347 = abrir la boca (01/11, pes_expr.hlsli PesJawApply en faab87ee / 455eb97b): x apertura extra -0.25..1 (1 = boca abierta del todo, negativo = cierra un poco); y nariz con la boca 0..1; z labio de arriba (gesto extra 0..1.5); w mirada viva 0..2 (VS del ojo 69758ab9 gira el globo, PesGaze; el parpado acompana)
// 348 = musculos virtuales (01/11, pes_expr.hlsli PesMuscleApply): x mejilla que se infla al sonreir, y surco nasolabial, z ceno (entrecejo) 0..2; expr.cpp pasa comisuras y cejas internas en b12; w arrugas por compresion real (PS 5ce3ed87 / ce188ae1: jacobiano del gesto, TEXCOORD11 del VS) 0..2.
//       expr.cpp marca por malla los huesos de abajo (mandibula, labio de abajo, papada) y las comisuras (la mitad).
// 341 = expresiones por zona (31/10: x frente y cejas, y ojos y parpados, z mejillas y nariz, w boca y labios; 1 = la ganancia general sola).
// 339 = pelo a contraluz (31/10, 5 PS del sol; los PS del pelo 02f1d510 / c75f6047 marcan g_SpecularTexture.z = 252/255: x fuerza, y densidad 1/m, z grosor maximo cm, w on).
// 328 = matas y variedad de las hojas del mod (27/10 m, tanda 10: VS 498b / PS 18af: x matas, y variedad por hoja, z oclusion entre matas; grass.cpp: w capas por pixel cerca, 0 = 6).
// 324 = tono de piel del cuerpo por jugador (27/10, personajes.cpp: PES21FX\tonos_piel.txt; x prendido, y desplazamiento en HumanData, z bit, w volcado al log).
// 327 = cuerpo del tono de la cara (27/10 b, brazos.cpp + pes_tono_brazo_cs.hlsl: con x321, la textura de brazo de la cara real se mide contra arm_1..6 y torso / brazos / muslos van con torso_M / arm_M / thigh_M de ese tono; x prendido, y umbral de piel 0..1 (0 = 0.12); w (27/10 d) medicion camiseta contra torso al log cada 20 s, cuerpo.cpp + pes_body_measure_cs.hlsl).
// 297 / 298 = luz de prueba del editor (27/10 b, pes_ssss_inc.hlsli: sol de dia / tarde / noche donde no corre el sol del partido).
// 299 = pasto tanda 9a (hilo del pasto, rama kd63zh).
// 315 = rebote de luz acumulado v2 (27/10, pes_ssgi_ps.hlsl: x estimador fisico, y alcance lejano x R, z fuerza lejana).
// 331.x (ini) = giro del disco de la SSSS por cuadro (27/10 g, pes_ssss_inc.hlsli).
// 309 (ini) + 310, 316..319 (DLL) = sombra propia de la cabeza (27/10 c, headshadow.cpp + pes_headshadow.hlsli en los 7 shaders del sol).
// 305 musculos con textura (manos.cpp + pes_limbs.hlsli en el VS 1c02a92a + PS aa7d1833; x prendido, y definicion, z venas de los
// brazos, w venas de las manos con el puno apretado; v12.7).

struct Assign { int idx; int comp; std::vector<float> values; std::string var; };
struct KeyBind {
    std::string name, label;
    std::string labelEn;                   // (27/10) rotulo en ingles (PES21FX_menu_en.ini)
    int vk = 0;
    int ctrl = -1, alt = -1, shift = -1;   // -1 = no importa, 0 = no apretada, 1 = apretada
    enum Type { Activate, Toggle, Cycle, Hold } type = Activate;
    std::vector<Assign> assigns;
    std::string run;                       // comando especial (p.ej. reiniciar el reloj del sudor)
    bool active = false, wasDown = false;
    int cycleIdx = -1;
    double downT = -1.0;                  // (01/01 tc7k1c) atajo de una vista de diagnostico: desde cuando se mantiene (< 0 = no espera)
    std::vector<float> saved;
};

struct ParamInfo { std::string comment; bool defined = false; };

// grupo del menu ([Menu...] en PES21FX.ini): titulo, descripcion, interruptor y sliders de una mejora
struct MenuSlider {
    int idx, comp; std::string label; float lo, hi;
    std::string help, fmt = "%.2f";
    std::vector<std::string> options;      // si no esta vacio: selector (valor = indice de la opcion)
    std::vector<float> optVals;            // si no esta vacio: valor de cada opcion ("Etiqueta=valor")
    std::string ext;                       // "seccion.clave" de cloth-mod\cloth.ini (si no esta vacio no usa idx/comp)
    std::string labelEn, helpEn;           // (27/10) textos en ingles (PES21FX_menu_en.ini); vacios = se usa el espanol
    std::vector<std::string> optionsEn;
    float def = 0;                         // valor de fabrica si la clave no esta en cloth.ini
};
struct MenuButton { std::string action, label, help, labelEn, helpEn; };   // button = accion | etiqueta | ayuda  (acciones: hair_export, hair_reload)
struct MenuGroup {
    std::string title, desc, section;
    std::string id;                      // (27/10) nombre de la seccion del ini sin "Menu" (clave de PES21FX_menu_en.ini)
    std::string titleEn, descEn, sectionEn;   // (27/10) textos en ingles; vacios = se usa el espanol
    int tIdx = -1, tComp = 0;            // parametro del interruptor (w46, etc.); -1 = sin interruptor
    float tLast = 0;                     // (07/11) valor que tenia el interruptor al apagarlo (w313 = 1.7 'manto' se recupera al prenderlo)
    std::vector<MenuSlider> sliders;
    std::vector<MenuButton> buttons;
    std::string special;                 // (24/10) tarjeta dibujada por el codigo: "musculatura_jugador"
    std::string icon;                    // (14/11) icono dibujado al lado del titulo: "sol" / "viento" (menuvisual.cpp)
};

// ---------------------------------------------------------------- reglas por shader (lo que eran [ShaderOverride])
struct RuleAction {
    enum Kind { CopyCB, RefSRV, BindCB, BindSRV, SetParam, EventTurf, FaceGen, Expr, Beard } kind;   // FaceGen: slot = mapa A, idx = mapa B
    int slot = 0;
    std::string name;          // recurso con nombre, o "file:ruta.dds"
    int idx = 0, comp = 0;     // SetParam
    float value = 0; std::string var;
    UINT onlyIdx = 0, skipIdx = 0;   // (04/11) srv: solo / salvo el dibujo con esa cantidad de indices (boca propia de un jugador)
};
struct Rule { uint64_t hash = 0; uint64_t vsCond = 0; std::vector<RuleAction> actions; bool hasParamOverride = false; int paramSet = -1; };   // vsCond: [rule <ps> vs <vs>] (20/10)

// presets por estadio (presets\stadium_<id>.ini; el estadio lo informa Sider via match.ini)
struct PresetValue { int idx, comp; float value; };
// (01/01 tc7k1c) un preset puede cambiar cualquier opcion del mod: [Constants] siempre, [Jugando] solo con el partido en vivo, [Repeticion] solo en la
// repeticion, [Tarjetas] prender / apagar = Menu... (tarjetas enteras del menu) y [Opciones] aniso / mip_bias / sombra_resolucion / sombra_cascadas
// y [Ropa] lod.max_simulated / lod.sim_distance / sim.substep_hz (cloth-mod\cloth.ini; al sacar el preset vuelve lo que habia)
struct PresetFile { std::string file, name, author; int stadium = -1, timeofday = -1; std::vector<PresetValue> values, jugar, repeticion;
    std::vector<std::pair<std::string, bool>> tarjetas; std::map<std::string, float> ropa; float opc[4] = { -999.0f, -999.0f, -999.0f, -999.0f }; bool soloPausa = false; };
struct MatchInfo { bool known = false; int stadium = -1, timeofday = -1, weather = -1, season = -1, tournament = -1;
    // (26/12 tc7k1c) carpeta del stadium-server de Sider, en minusculas ("classic\estadio monumental"). Vacia = estadio propio del juego. Con
    // stadium-server el id es solo la ranura: decenas de estadios distintos salen con el mismo numero
    std::string stadiumPath;
    // (28/11 oct0yg) clima de Sider: 0 despejado, 1 lluvia, 2 NIEVE. Antes todo miraba weather == 1 y con nieve el mod hacia como si
    // estuviera despejado (viento, sudor, ropa mojada, suelo, sol del pasto). Precip() = cae algo del cielo; Snow() = nieve
    bool Precip() const { return known && (weather == 1 || weather == 2); }
    bool Snow() const { return known && weather == 2; }
    // (08/11) escudos por equipo (PES21FX_match.lua + modules\PES21FX\escudos.txt): -1 sin dato, 0 impreso, 1 bordado;
    // colores de la camiseta del kit elegido (ShirtColor1 / 2 del kitserver, 0..1 sRGB; < 0 = sin dato)
    int homeTeam = -1, awayTeam = -1, homeCrest = -1, awayCrest = -1;
    float homeC1[3] = { -1, -1, -1 }, homeC2[3] = { -1, -1, -1 }, awayC1[3] = { -1, -1, -1 }, awayC2[3] = { -1, -1, -1 }; };

// --- pelo en hebras (18/10): tipos de pelo (PES21FX_hair.ini) y asignacion por cara ---
struct HairType {
    std::string name = "corto";
    float largo = 3.5f, rizo = 0.1f, rigidez = 0.8f, peso = 0.5f, grosor = 0.08f, densidad = 1.0f, brillo = 0.6f, flequillo = 0.0f;
    float raiz[3] = { -1, -1, -1 }, punta[3] = { -1, -1, -1 };   // -1 = del propio bsm
    float cejaGrosor = 1.0f, cejaDens = 1.0f, cejaElev = 1.0f, cejaLargo = 1.0f;
};
struct HairCfg { std::vector<HairType> types; std::map<std::string, std::string> faces; std::string defType = "corto"; bool loaded = false;
    std::map<std::string, std::vector<float>> browFace; };   // (04/11 i) id = cantidad, largo, mezcla de color, r, g, b   // (04/11) [cejas_cara] id = cantidad, largo (multiplicadores por jugador)

struct Config {
    std::wstring baseDir;                      // carpeta del mod (termina en '\')
    float base[kParamCount][4] = {};           // valores del ini
    float live[kParamCount][4] = {};           // valores actuales (teclas / menu)
    ParamInfo info[kParamCount][4];
    std::vector<KeyBind> keys;
    std::vector<MenuGroup> groups;
    // cloth-mod\cloth.ini editado desde el menu (el mod de ropa lo relee solo ~1 s despues de guardarlo)
    std::wstring clothPath; bool clothFound = false;
    std::map<std::string, float> clothVals, clothLoaded;
    bool clothDirty = false; double clothChangeT = 0; std::string clothStatus;
    MatchInfo match;                           // partido actual (match.ini)
    PresetFile presetActive;                   // preset aplicado (file vacio = ninguno)
    bool presetManual = false;                 // el usuario aplico/quito un preset a mano: no pisar hasta el proximo partido
    std::map<uint64_t, Rule> rules;
    std::map<std::pair<uint64_t, uint64_t>, Rule> pairRules;   // (20/10) [rule <ps> vs <vs>]: acciones solo cuando ese PS se dibuja con ese VS
    std::map<std::string, float> vars;         // $pes_push, etc.
    HairCfg hair;                              // PES21FX_hair.ini
    int menuKey = VK_INSERT;
    bool bypass = false;                       // ver el juego original
    // [PES21FX] para aislar problemas: replace_shaders / rules / overlay = 0 apagan cada parte
    bool tutorials = true;                     // tarjetas de tutorial al abrir cada pestana ([PES21FX] tutorials)
    std::string favorites;                     // 19/10: titulos de grupos favoritos separados por '|' ([PES21FX] favoritos)
    std::string menuSection;                   // (04/11 n) ultima pagina del menu ([PES21FX] menu_seccion: sec:<seccion>, fav, chg, rec, presets, tools, settings)
    float uiScale = 1.0f;                      // 19/10: tamano del menu ([PES21FX] ui_scale)
    bool compact = false;                      // 19/10: grupos contraidos por defecto ([PES21FX] compacto)
    int menuHelp = 1; bool menuAdvanced = false, menuCols = true; int menuSize = 0; float menuAlpha = 0.85f; bool menuGlass = true, menuFont = true; int menuAutoSave = 0; bool menuVisual = true, menuPad = true, menuPadDraw = true; int menuPadStyle = 0; unsigned menuPadColor = 0;   /* (14/11 d) menu_mando_estilo 0 automatico (segun los iconos del juego) 1 PS5 2 PS4 3 Xbox; menu_mando_color RRGGBB (vacio = el de cada mando) */   /* (14/11) [PES21FX] menu_vistas (tarjetas con dibujos que se tocan + animaciones), menu_mando (leer el mando en el menu), menu_mando_dibujo (dibujo del mando al abrir el menu) */   // (08/11) menu_autoguardar 0 no, 1 al soltar (1 s), 2 cada 10 s; [PES21FX] menu_ayuda / menu_avanzado / menu_columnas / menu_tamano / menu_opacidad / menu_vidrio / menu_letra (overlay.cpp)
    int replayBar = 1; /* (14/11 l) ya no dibuja barra: clic sobre la del juego */                         // (14/11 9vcq5h) barra propia de la repeticion con el mouse (repeticion.cpp) ([PES21FX] repeticion_barra)
    int replayCut = 1;                         // (14/11 9vcq5h) desenfoque de movimiento corto en los cortes de la repeticion ([PES21FX] repeticion_corte)
    int camName = 1;                           // (15/12 eupfdr) nombre de la camara arriba a la izquierda en la repeticion ([PES21FX] camara_nombre, camnombre.cpp)
    int replayCutMs = 300;                     // (14/11 9vcq5h) cuanto dura ese desenfoque ([PES21FX] repeticion_corte_ms, 100..1000)
    int menuMouse = 1;                         // (11/11) mouse en los menus nativos del juego (menumouse.cpp): 0 apagado, 1 prendido ([PES21FX] mouse_menus)
    int menuMouseDelay = 2;                    // (11/11 v2) cuadros de retraso de la flecha, para que vaya junto con la fila marcada ([PES21FX] mouse_menus_retraso, 0..4)
    int menuMouseNear = 1;                     // (11/11 v2) en los huecos entre filas de un grupo vale la mas cercana ([PES21FX] mouse_menus_cerca; 14/11 ythnmm: 1 = solo a pocos pixeles, 2 = lejos como antes)
    int menuMouseWheelOpt = 1;                 // (14/11 ythnmm) rueda sobre un selector = cambiar la opcion ([PES21FX] mouse_rueda_opciones)
    int menuMouseDrawn = 1;                    // (14/11 e) probar tambien con lo que cada fila DIBUJA, para menus redibujados por parches ([PES21FX] mouse_menus_dibujo)
    int menuMouseTeamSel = 1;                  // (14/11 e) Elegir equipo: rueda y clic sobre la lista de ligas / equipos ([PES21FX] mouse_elegir_equipo)
    int menuMouseHideGuide = 1;                // (14/11 e) esconder la barra de botones del juego mientras se usa el mouse ([PES21FX] mouse_oculta_botones)
    int menuMousePadReset = 1;                 // (14/11 g) al usar el mando despues del mouse vuelve la seleccion que tenia el mando ([PES21FX] mouse_mando_reinicia)
    int menuMouseOwnPtr = 1;                   // (15/11) paginas con puntero propio (Plan de juego, myClub): el mouse mueve ese puntero ([PES21FX] mouse_puntero_propio)
    int menuViewCam = 1;                       // (15/11) camara del visor del Editar con el mouse fuera de las filas: arrastrar = girar, derecho arrastrado = mover, rueda = zoom ([PES21FX] mouse_camara_editar)
    int menuExitBtn = 1;                       // (15/11) boton "Salir del juego" sobre la pestana de la derecha del menu principal ([PES21FX] mouse_boton_salir)
    int mouseHint = 1;                         // (14/11 d) [PES21FX] ayuda_mouse: clic izq. / der. abajo a la derecha al usar el mouse en los menus del juego
    int camShareHold = 1;                      // (14/11 j) [PES21FX] camara_share: mantener SHARE / SELECT = camara libre en la repeticion
    int camNoDof = 1;                          // (14/11 h) [PES21FX] camara_sin_dof: con la camara libre prendida no hay desenfoque de profundidad (w41 = 2, x137 = 0)
    int camNoMblur = 1;                        // (15/11) [PES21FX] camara_sin_desenfoque_mov: con la camara libre no hay desenfoque de movimiento (x138 = 1, y138 = 0 en 24943e55 ni barrido en los cortes); L3 / M lo prenden o apagan
    float camVert = 1.0f;                      // (15/11) [PES21FX] camara_vertical: subir / bajar (Q / E, L2 / R2) va a la velocidad de vuelo x esto (0.1 .. 5)
    int replaySlow = 1;                        // (14/11 g) [PES21FX] repeticion_lenta: la repeticion normal va a la velocidad lenta del visor (SlowMoServer)
    int cursorKey = VK_F1;                     // (14/11 c) tecla que prende / apaga el cursor ([PES21FX] tecla_cursor = F1, 0 = ninguna)
    int origKey = VK_END;                      // (26/12 tc7k1c) tecla que muestra el juego SIN el mod y vuelve ([PES21FX] tecla_original, 0 = ninguna)
    int menuMouseKey = 0;                      // (11/11 v2) tecla que saca / pone el mouse en los menus (0 = ninguna, de fabrica: Agustin 22:23 no la necesita) ([PES21FX] tecla_mouse_menus = F8...)
    int keyHud = 4;                            // (11/11) cuadrito con la ultima tecla apretada: 0 apagado, 1..4 esquina ([PES21FX] ultima_tecla)
    int motorHelpBar = 0; int motorBg = 1, motorCam = 1, motorGizmo = 1, motorKeys = 1, motorOwnMenu = 1, motorGameUi = 0, motorGrid = 1, motorGridSize = 0, motorStartPlayer = 0, motorSound = 1, motorSoundVol = 55, motorFont = 1; std::string motorLoadTimes; float motorScale = 1.4f; float motorPanelLW = 250.0f, motorPanelRW = 320.0f; int motorPanelLOn = 1, motorPanelROn = 1; int motorDock[2] = { 0, 1 }, motorStackTop = 0, motorRes = 100; float motorSplit = 0.5f, motorFloat[2][4] = { { 80, 140, 250, 560 }, { 900, 140, 320, 620 } }; int motorGridAlpha = 100, motorGridMajor = 5, motorGridAxes = 1; float motorGridCell = 1.0f; float motorNear = 0.05f, motorFar = 1000.0f; int motorUndoSteps = 40, motorAutoSave = 0, motorAutoSaveMin = 5; float motorText = 1.0f, motorCamSpeed = 0.0f, motorCamSens = 0.0f; float motorPanelX = 0, motorPanelY = 0; int motorPage = 1; int motorScene = 1, motorJug = 1;   // (16/11) motorvista.cpp: jugador en la escena principal ([PES21FX] motor_escena)                         // (11/11) motorpage.cpp: el estudio del Motor con filas nativas del juego ([PES21FX] motor_pagina)
    int motorDress = 1;                        // (11/11) motorpage.cpp: vestir al jugador del estudio por la via nativa ([PES21FX] motor_vestir)
    int blockPad = 1; bool menuPadOpen = true; int menuCursor = 1; float cursorScale = 1.0f; int camPad = 1; int camHud = 1;   // (14/11 k: a la vista de fabrica otra vez) camara_hud: 0 escondido, 1 se apaga solo a los 3 s, 2 siempre completo; camara_mando: el mando mueve la camara libre (modo foto)
      // menu_cursor: 0 sin cursor, 1 cursor nuevo, 2 el clasico de ImGui   // (14/11) [PES21FX] bloquear_mando 0 nunca / 1 con el menu abierto; menu_mando_abrir: L3 + R3 abre y cierra el menu
    int blockKeys = 1;                         // (31/10) teclas del juego con el menu: 0 nunca se bloquean, 1 al escribir en un campo, 2 con el menu abierto ([PES21FX] bloquear_teclado)
    int langAuto = 1; int langGame[3] = { -1, -1, -1 };   // (15/11 3icxbh) idioma_auto (1 de fabrica; elegir un idioma a mano lo apaga): seguir el idioma de Steam / de textos del juego; idioma_juego_ids = numero del juego para es, en, pt
    int lang = 0;                              // (27/10) idioma del menu: 0 espanol, 1 ingles ([PES21FX] language = es / en)
    bool autoCap = false; float autoCapSec = 20.0f; int autoCapMax = 150; bool autoCapAB = false; bool exeDump = true; bool motorPatch = true; bool motorSunFix = true; int motorShadowFix = 1; int motorShadowRes = 0; float motorCascadeScale = 0.0f; bool motorStadiumShadow = false;   // [Motor]: parches en memoria (exepatch.cpp)   // exe_dump: volcado del exe desempaquetado (una vez por version)   // auto_captura_ab: pares A (todo) / B (un grupo del menu apagado 3 cuadros)
    int aniso = 16; float mipBias = 0.0f;   // 20/10: filtrado anisotropico forzado (1 = el del juego) y sesgo de mip global ([PES21FX] aniso, mip_bias)   // 19/10: captura automatica en partido ([PES21FX] auto_captura, auto_captura_seg, auto_captura_max)
    bool optReplace = true, optRules = true, optOverlay = true, optPin = false, optHooks = true, optDxgi = true, optPresent = true, optCtx = true, optExports = true, optOrphan = true, optDump = false;
    bool relWatch = true;   // (08/11 g) [PES21FX] vigia_estados: anillo de los Release que dejan un estado D3D11 en 0 (relwatch.cpp); 0 = no engancha
    bool coverOn = false; int coverDelay = 30;   // (08/11 h) [PES21FX] cobertura / cobertura_demora: medidor de que funciones del exe corren (cobertura.cpp)
    bool rastroOn = false; int rastroMaxMb = 2000, rastroFps = 2; bool rastroFalta = true;   // (08/11 j) rastro_faltas: vigia de escritura del registro de faltas (quien marca el offside)
      // (08/11 i) [PES21FX] rastro / rastro_max_mb / rastro_fotos: registro de depuracion del juego + fotos del partido (rastro.cpp)
    int borderless = 0;   // (15/11) [PES21FX] ventana_sin_bordes: 1 = la ventana del juego sale sin bordes y ocupa el monitor (borderless.cpp); vale al abrir el juego
    int optHangSec = 20;   // (08/11 c) [PES21FX] congelado_seg: segundos sin cuadros = congelamiento -> volcado (main.cpp vigia); 0 apagado
    int optCrashDump = 1;   // (08/11) [PES21FX] crash_dump: 0 sin volcado, 1 minidump con datos, 2 memoria completa (main.cpp)
    bool optExprPalette = true;
    int optExprInject = 2;   // (09/11 6nmngk) [PES21FX] expr_inyeccion: 0 = sin gancho en las matrices del rig (0x1419f8820), 1 = solo medir, 2 = ademas lo del mod queda ultimo (faceinject.cpp)
    float optExprPaletteErr = 0.20f;   // (08/11 h) [PES21FX] expr_paleta_error: error maximo de pose para que un lugar de la paleta tome un hueso (buenos 0.09..0.15, falsos 0.21..0.25)
    bool optExprBlindaje = false;   // (08/11 g) [PES21FX] expr_paleta_blindaje: 1 = reglas nuevas del emparejado (parpados solo en lugares de parpado, uno a uno, doble lectura, geometria, tope 40 grados / 2 cm); 0 = emparejado simple del mediodia (cbb4a21), el que Agustin vio bien   // (08/11) [PES21FX] expr_paleta: 1 = los gestos por huesos van a la paleta del VS (sin escribir el esqueleto); 0 = como antes
    int memFix = 1; bool memWatch = true;     // (26/10) [PES21FX] memoria_arreglo (0/1 = retener, 2 = liberar entero) / memoria_vigilar (memwatch.cpp)
    bool grassScan = true, grassNoCull = true, grassDumpDebugP = true;   // (26/10) [Motor] pasto_buscar / pasto_sin_recorte / volcar_debugp: distancia del pasto 3D del juego (grassdist.cpp)
    bool lightTrace = false;                  // (27/10) [PES21FX] luz_rastrear: pila de quien llena el cbuffer de la luz del sol (hooks.cpp)
    bool meterOn = true;                      // (07/11) [PES21FX] medidor: VRAM por dueno y ms de GPU por efecto (gpumeter.cpp)
    int panelPort = 21021;                    // (08/11) [PES21FX] panel_puerto: servidor local del panel en vivo (panel.cpp), 0 = apagado
    bool solEditorDll = true;                 // (10/11) [PES21FX] sol_editor_dll: sol real creado por la DLL en la escena del editor
    bool solEditorSombra = false;             // (10/11) [PES21FX] sol_editor_sombra: el sol de la DLL proyecta sombra (0 = no; los focos ya la dan)
    bool solEditorExpoAuto = true;            // (10/11) [PES21FX] sol_editor_expo_auto: exposicion automatica en la escena de estudio
    float solEditorExpoMin = -9.1f;           // (10/11) [PES21FX] sol_editor_expo_min / _max: limites (EV) de la adaptacion; el archivo
    float solEditorExpoMax = -5.1f;           //   trae fija -7.1 (min = max = 0 + compensacion -7.1); estadios -14..-7 / -13..-9 con sol 150000 lux
    int solEditorDirSigno = -1;               // (10/11) [PES21FX] sol_editor_dir_signo: -1 = la fuente recibe la direccion de viaje
    bool solEditorLog = true;                 // (09/11) [PES21FX] sol_editor_log: log del sol real del editor (soleditor.cpp)
    bool sunWatch = false;                    // (26/10) [PES21FX] sol_vigilar: quien escribe el sol de las repeticiones (sunwatch.cpp)
};
extern Config g_cfg;
extern std::mutex g_cfgMutex;
// (12/11) z437 version del pasto para comparar (0 = actual): el valor de live[r][c] con la version elegida aplicada (hooks.cpp)
float GrassLive(int r, int c);

bool LoadConfig();                              // PES21FX.ini + PES21FX_rules.ini
bool SaveConfigValues();
bool SaveOption(const std::string& key, const std::string& value);   // escribe/agrega clave en [PES21FX]
// (27/10) idioma del menu (lang.cpp): TRS devuelve la traduccion de un texto fijo del codigo (UTF-8) si el menu esta en ingles
// y existe; si no, el mismo puntero. LS elige entre el texto del ini y su version en ingles.
const char* TRS(const char* es);
inline const std::string& LS(const std::string& es, const std::string& en) { return (g_cfg.lang != 0 && !en.empty()) ? en : es; }
void LoadMenuLang();   // lee PES21FX_menu_en.ini sobre g_cfg.groups / g_cfg.keys (con g_cfgMutex tomado)
bool LoadCloth();
bool SaveCloth();                        // escribe los valores live en PES21FX.ini
void PollKeys(bool focused);
void KeyActionUnlocked(KeyBind& k, int action);    // menu: alternar / ciclar (con g_cfgMutex tomado)
void UpdateTimeParams();                        // reloj del partido, viento, etc.
void OnTurfDrawn();
void UpdateClothWet(double t);
void UpdateClothFit(double t);
double Now();
float LightMeterGrassFrac();                      // (13/12 tc7k1c) lightmeter.cpp: fraccion de pantalla con pasto (-1 = sin dato)
float LightMeterSkinSunFrac();                   // (14/12 68b8mw) lightmeter.cpp: fraccion de la piel visible al sol / luz principal (-1 = sin dato)
float LightMeterSkinContrast(float* skinPts);     // (15/12 tc7k1c) lightmeter.cpp: piel al sol / piel en sombra (-1 = sin dato); skinPts = puntos de piel medidos
// presets por estadio (presets.cpp)
bool ReadPreset(const std::wstring& path, PresetFile& out);
bool ApplyPresetFile(const std::string& file);
void ClearPreset();
void ScanPresets(std::vector<PresetFile>& out);
struct MatchWindOut { bool valid = false; float k = 1.0f, ang = 0.0f; };   // (13/11 sk9ema) fuerza y rumbo del partido de MatchWind (para wind.cpp)
extern MatchWindOut g_matchWind;
void MatchWind(const MatchInfo& m, unsigned long long seed);   // (02/11) viento por partido (fila 353) -> cloth.ini, con g_cfgMutex tomado
void PollMatch();                               // cada ~1 s: match.ini -> preset del estadio
bool SavePresetForMatch(const std::string& name, const std::string& author, bool onlyThisTime, std::string& outFile);
bool DeletePresetFile(const std::string& file);
// (01/01 tc7k1c) calidad.cpp: capas ini -> estadio -> calidad -> cambios del usuario encima, y deteccion de la PC. "Unlocked" = con g_cfgMutex tomado
void CapasPonerUnlocked(); void CapasTrasLeer(); bool PresetCubre(int idx, int comp); void CalidadAlGuardarUnlocked(); void CalidadTick();
bool CalidadElegir(const std::string& modo, bool guardar); void CalidadInicioPrueba(); void CalidadFinPrueba(); std::string CalidadJson(); bool CalidadDraw(); void CapasLeyendo(bool si); float CalidadValorGuardado(int idx, int comp);
float* TeclaGuarda(int idx, int comp);   // config.cpp: lo que una tecla de prender / apagar activa va a devolver en esa fila (nullptr = ninguna la tiene)
std::wstring PresetRuta(const std::string& file);

// ---------------------------------------------------------------- d3d
bool InstallHooks();
void OnDeviceCreated(ID3D11Device* d);
void NoteDeviceFlags(UINT flags, bool ok);   // (08/11 g) banderas con que el juego pidio el dispositivo (al log en el primer Present)
void ReloadShaders();   // (22/12 tc7k1c) pide la recarga: se compila en segundo plano y se aplica en un Present posterior
bool ShaderWarmStatus(int& done, int& total);   // true mientras se compilan shaders en segundo plano
void WatchShaderFolder();                      // recarga sola los shaders que cambian en disco
std::wstring ShaderPath(uint64_t hash, const char* type);   // shaders\<hash>-ps_replace.txt

// un shader creado por el juego (tabla en hooks.cpp)
struct Rule;
struct ShaderEntry {
    uint64_t hash = 0;
    char type = 0;                       // 'p' 'v' 'c'
    ID3D11DeviceChild* repl = nullptr;   // nuestro shader (o null)
    uint64_t srcKey = 0;                 // (22/12 tc7k1c) hash de su fuente con los includes: la recarga solo rehace los que cambiaron
    const Rule* rule = nullptr;
    const std::vector<const Rule*>* pairRules = nullptr;  // (20/10) reglas de este PS que solo valen con cierto VS (25/10 d: lista inmutable;
                                                          // al recargar se cambia el puntero y la vieja no se libera, porque un dibujo puede estar recorriendola)
    ID3D11Device* dev = nullptr;         // dispositivo que lo creo
    std::shared_ptr<std::vector<uint8_t>> code;   // bytecode original (para el catalogo: reflexion)
    bool clothSim = false;               // (25/10) simulador del mod de ropa (cloth_sim.hlsl): se le enlazan t120 / t121
    mutable int seen = 0;                // (30/11 sg9jj5) ultimo cuadro (PresentNo) en que el juego lo puso con nuestro reemplazo (prueba completa)
};
std::vector<const ShaderEntry*> AllShaders();

// catalogo de shaders (catalog.cpp)
extern std::atomic<bool> g_catalogActive, g_catalogHook;
extern std::string g_catalogStatus;
void CatalogStart();
bool CatalogStop(UINT bbW, UINT bbH, std::vector<const ShaderEntry*> all);
void CatalogDraw(ID3D11DeviceContext* c, const ShaderEntry* vs, const ShaderEntry* ps, UINT verts, int kind, UINT inst);
void CatalogCS(const ShaderEntry* cs);
void CatalogPresent();
void CatalogDumpCBs();
extern std::atomic<bool> g_grassProbeOn;
void CatalogProbeGrass();
extern std::atomic<bool> g_recordOn;
void CatalogRecord(bool on);                     // "Grabar partido": volcados periodicos numerados en catalog\rec                        // "Volcar pasto": mide las parcelas de pasto de un cuadro
// pasto extendido (grass.cpp)
void GrassOnDraw(ID3D11DeviceContext* c, const ShaderEntry* vs, const ShaderEntry* ps, UINT count, UINT start, INT base); bool GrassSkipGameDraw(); void GrassClearSkip();   // (2/11) x178: omitir el dibujo del pasto del juego
void GrassCaptureEarly(ID3D11DeviceContext* c, const ShaderEntry* vs, const ShaderEntry* ps);   // (13/11 tanda 2) D10: estado y pelota del pasto del juego ANTES de la emision pendiente de la base (hk_DrawIdx)
void GrassOnBaseDraw(ID3D11DeviceContext* c);
float GrassFarBudget(float* ms);   // (24/12) grass.cpp z889: parte de las capas de lejos que entra en el presupuesto de la camara de juego, y sus ms
void GrassEditorAfterFace(ID3D11DeviceContext* c);   // (08/11 c) x393: pasto del mod bajo el jugador en el editor, tras el dibujo de la cara    // (25/10) v3: al terminar la base de la cancha (PS 5e92 / c956)
void GrassDiagState(ID3D11DeviceContext* c, uint64_t psHash);   // (26/10 f) log del stencil de las pasadas del sol y de la base de la cancha
// (26/10 g) pasto del juego en el G-buffer con los estados de las hojas del mod (w290): se ponen antes del dibujo y se devuelven despues
struct GrassStScope { bool on = false, b12 = false, t44Set = false, t48Set = false; ID3D11DepthStencilState* dss = nullptr; UINT ref = 0; ID3D11BlendState* bs = nullptr; float bf[4] = {}; UINT bm = 0xffffffff; ID3D11Buffer* vsB12 = nullptr; ID3D11ShaderResourceView* t44 = nullptr; ID3D11ShaderResourceView* t48 = nullptr; bool t10Set = false; ID3D11ShaderResourceView* t10 = nullptr; bool swSet = false; ID3D11Buffer* b10 = nullptr; ID3D11ShaderResourceView* t37[3] = {}; };   // (11/11 j) t44 = copia de RT4 (y290 = 0); (12/11 23:45) t48 = sombra del sol del cuadro anterior (w447)
void GrassGameStates(ID3D11DeviceContext* c, GrassStScope& s);
void GrassGameStatesRestore(ID3D11DeviceContext* c, GrassStScope& s);
// (12/11 23:45) w447 sombra real en las puntas: copia del t14 de la composicion (RT2 de la pasada del sol, .w = visibilidad limpia del sol)
// despues del dibujo de 619b86cb; las hojas (18afff) y la base de la cancha (5e92 / c956) del cuadro siguiente la leen en t48
void GrassSunVisAfterComposition(ID3D11DeviceContext* c);
ID3D11ShaderResourceView* GrassSunVisSRV(ID3D11DeviceContext* c);   // para la base de la cancha (con referencia; null = como antes)
void GrassSunVisNoteSunPass(ID3D11DeviceContext* c, bool roof);                // BeforeDraw de las pasadas del sol: anota su RT2 y su mezcla (13/11: si no sirven no se copia)
// (09/12 wn91iz) w447 v2: sombra del sol en el MUNDO para la base de la cancha (b10 + t37..t39, con referencias; false = como antes)
bool GrassSunWorldGet(ID3D11Buffer** cb, ID3D11ShaderResourceView* srv[3]);
bool GrassSunWorldForBase(ID3D11DeviceContext* c, ID3D11Buffer** cb, ID3D11ShaderResourceView* srv[3]);
// (26/10 g) emision del pasto del mod despues del ULTIMO dibujo de la base de la cancha (w294): pendiente por contexto hasta el siguiente
// dibujo que no sea de la base, un cambio de targets, limpieza de la profundidad, ClearState o el fin / la ejecucion de la lista
extern std::atomic<int> g_grassPendN;
void GrassBaseFlush(ID3D11DeviceContext* c, int why, uint64_t psHash, UINT nRtv = 0, ID3D11RenderTargetView* const* rtv = nullptr, ID3D11DepthStencilView* dsv = nullptr);
void GrassPresent();                             // log (despues de UploadParams)
void GrassFrameBoundary(UINT presentFlags);      // (26/10 d) en hk_Present ANTES de UploadParams: reclamo del cuadro en la GPU, x63
void GrassOnFinishCL(ID3D11DeviceContext* c, ID3D11CommandList* l);    // (26/10 d) una emision por grabacion: el contexto arranca de cero
void GrassOnExecuteCL(ID3D11DeviceContext* c, ID3D11CommandList* l);   // (26/10 d) demora grabacion -> ejecucion (log); listas anidadas
// (25/10) shaders de un dibujo tal como los ve la DLL: entradas (para BeforeDraw) + objetos puestos (hooks.cpp)
struct ShaderBind { const ShaderEntry* vs = nullptr; ID3D11VertexShader* vsObj = nullptr; const ShaderEntry* ps = nullptr; ID3D11PixelShader* psObj = nullptr; };
ShaderBind BindShadersRaw(ID3D11DeviceContext* c, const ShaderBind& b);
// (24/12) caras convertidas con el shader de piel (carapiel.cpp): lo que habia puesto, para devolverlo despues del dibujo
struct CaraPielScope { bool on = false; ShaderBind old; ID3D11InputLayout* il = nullptr; ID3D11ShaderResourceView* srv[5] = {}; ID3D11SamplerState* smp[3] = {}; ID3D11Buffer* mat = nullptr; UINT matIni = 0, matN = 0; };
void CaraPielBegin(ID3D11DeviceContext* c, const ShaderEntry* ps, const ShaderEntry* vs, UINT n, UINT ini, INT base, CaraPielScope& s); void CaraPielEnd(ID3D11DeviceContext* c, CaraPielScope& s); void CaraPielPresent();
extern thread_local bool t_sparseGrass;
extern int g_grassPatchesLastFrame;
struct GrassDbg { int calls = 0, emits = 0, patches = 0, sparse = 0, sparseLast = 0, lost = 0; int ring[3] = {0, 0, 0}; UINT lod = 0, rtW = 0, cb2off = 0; bool cam = false; float ex = 0, ez = 0; const char* why = nullptr; };
extern GrassDbg g_grassDbg;
extern UINT g_bbW, g_bbH;                       // tamano del back buffer (lo fija Present)
void CatalogGrassDraw(ID3D11DeviceContext* c, const ShaderEntry* vs, UINT count, UINT start, INT base);                           // proximo cuadro: volcar los cbuffers de composicion y luz del sol

struct DeviceState {
    ID3D11Device* dev = nullptr;
    ID3D11DeviceContext* imm = nullptr;
    ID3D11Texture1D* paramTex = nullptr;
    ID3D11ShaderResourceView* paramSRV = nullptr;
    ID3D11Texture1D* grassTex = nullptr;       // parametros con la marca de parcela lejana (w60 = 1)
    ID3D11ShaderResourceView* grassSRV = nullptr;
    std::vector<ID3D11Texture1D*> altTex;      // conjuntos de parametros con cambios por shader (p.ej. w5 = $pes_push)
    std::vector<ID3D11ShaderResourceView*> altSRV;
};
extern DeviceState g_dev;

// ---------------------------------------------------------------- overlay
void OverlayPresent(IDXGISwapChain* sc);
// quinta textura de la cara generada en vivo (facegen.cpp)
struct FaceGenExtra { ID3D11ShaderResourceView* seedMap = nullptr; ID3D11ShaderResourceView* browMap = nullptr; ID3D11UnorderedAccessView* seedsUAV = nullptr; ID3D11ShaderResourceView* seedsSRV = nullptr; ID3D11Buffer* args = nullptr; ID3D11UnorderedAccessView* argsUAV = nullptr; ID3D11Buffer* hairCB = nullptr; int rtCount = 0;
    uint64_t browVS = 0; UINT browCount = 0, browStart = 0; INT browBase = 0;   // (04/11) hebras v2: VS del dibujo de la cara y sus argumentos (0 = sin hebras)
    ID3D11Resource* key = nullptr; ID3D11Resource* t0 = nullptr; std::string id; };   // (20/10) identidad de la cara para el LOD: textura clave (t1), t0 y hash (punteros sin retener)
extern std::atomic<int> g_depthClearZero, g_depthClearOne;
bool FaceGenLookup(ID3D11DeviceContext* c, ID3D11ShaderResourceView** outA, ID3D11ShaderResourceView** outB, FaceGenExtra* ex);
// (04/11) cejas con hebras v2: repetir el dibujo de la cara con el GS de hebras (facegen.cpp; el dibujo lo hace hooks.cpp)
// (03/12 55gg2s) pestanas 3D (lash3d.cpp, fila 562)
bool Lash3DHair(); bool Lash3DHairReady(); ID3D11GeometryShader* Lash3DHairGS(); ID3D11GeometryShader* Lash3DHairShGS(); ID3D11PixelShader* Lash3DHidePS(); void Lash3DHairNote(); bool Lash3DPassBegin(ID3D11DeviceContext* c); void Lash3DPassEnd(ID3D11DeviceContext* c);   // (06/12 55gg2s) w562 = 2 hebras 3D
bool Lash3DOn(); bool Lash3DIsLash(uint64_t vsHash, uint64_t psHash); bool Lash3DBefore(ID3D11DeviceContext* c); int Lash3DExtraLayers(); bool Lash3DLayersBegin(ID3D11DeviceContext* c);
bool Lash3DAtlasReady(); ID3D11GeometryShader* Lash3DAtlasGS(); ID3D11PixelShader* Lash3DAtlasPS(); ID3D11SamplerState* Lash3DAtlasSampler(); ID3D11Buffer* Lash3DCB(int i); void Lash3DAtlasNote(int heads); void Lash3DReload();
ID3D11ShaderResourceView* Lash3DProfileFor(ID3D11DeviceContext* c, ID3D11ShaderResourceView* tex); void Lash3DProfileClear();   // (13/12 68b8mw) perfil de las pestanas originales (t26 del GS v3)
ID3D11GeometryShader* BrowAtlasGS(uint64_t vsHash);   // (07/11 c) GS de las hebras para el atlas de sombra de las cabezas (nullptr = no compilo / pestanas)
bool BrowV3Roots(ID3D11DeviceContext* c, uint64_t vsHash); void BrowV3Strands(ID3D11DeviceContext* c); bool BrowSOOn(ID3D11DeviceContext* c); void BrowSOOff(ID3D11DeviceContext* c); void HairFwdAfterComposition(ID3D11DeviceContext* c); bool HairFwdActive(); bool HairCovThisFrame();   // (08/11 v) pasada propia del pelo
bool BrowWanted(ID3D11DeviceContext* c, const FaceGenExtra& ex, uint64_t vsHash); bool LashWanted(ID3D11DeviceContext* c, uint64_t vsHash, uint64_t psHash); bool BrowShadowOn(ID3D11DeviceContext* c); void BrowShadowOff(ID3D11DeviceContext* c); bool BrowStrandsBegin(ID3D11DeviceContext* c, const FaceGenExtra* ex, uint64_t vsHash); void BrowStrandsEnd(ID3D11DeviceContext* c);
void FaceGenPresent(); void FaceGenClear(); void FaceGenReloadShaders(); int FaceGenCount();
// (04/11) caras en alta desde PES21FX\caras_hd (caras_hd.cpp): volcado de originales, texturas grandes para t0..t3 de la piel
void CarasHdNewFace(ID3D11DeviceContext* c, const std::string& id, ID3D11ShaderResourceView* const in[4]);
bool CarasHdGet(const std::string& id, ID3D11ShaderResourceView* out[4]); void CarasHdPresent();
// (13/12 359zia) kits en alta y normales propios del dorsal, escudo y detalles (kits_hd.cpp)
int KitsHdDraw(ID3D11DeviceContext* c, uint64_t psHash, int slots[8], ID3D11ShaderResourceView* out[8]);
void KitsHdPresent(); void KitsHdClearKeys();
std::wstring MatchIniPath();   // presets.cpp
ID3D11ShaderResourceView* CarasHdHeight(const std::string& id);   // (08/11 o) altura de la piel (quinta textura hgt) para el DS de la teselacion
void CarasHdHair(ID3D11DeviceContext* c, uint64_t psHash, ID3D11ShaderResourceView* out[4]); void CarasHdClearKeys();   // (04/11) pelo y barba: texturas grandes por slot
std::string HashFaceTexture(ID3D11DeviceContext* c, ID3D11Resource* res);   // facegen.cpp: huella de una textura (mip <= 64 px)
// inspector visual (inspect.cpp)
extern std::atomic<bool> g_inspectOn; extern std::atomic<int> g_inspectSel;
extern std::atomic<bool> g_autoDumpAny; void InspectAutoDump(ID3D11DeviceContext* c, const ShaderEntry* ps);   // volcado automatico de texturas (clases con volcar = 1)
bool InspectBegin(ID3D11DeviceContext* c, const ShaderEntry* ps, const ShaderEntry* vs, int kind, UINT verts, UINT inst);
void InspectEnd(ID3D11DeviceContext* c); void InspectPresent(); void InspectDrawOverlay(); void InspectReload();
// (21/11 3icxbh) laboratorio de animaciones en el partido (motorlab.cpp): ventana F8, banca con jugadores del Motor
void MotorLabDraw(); void MotorLabToggle(); bool MotorLabWantsInput(); bool MotorLabShowing(); bool MotorLabOwnsPlayers(); void MotorLabGameTick(); void MotorLabMatchEnd();
// capas editables (ventana "Capas" del inspector; PES21FX_capas.ini): por hash de pixel shader, textura por slot y "oculta"
struct LayerOv { std::map<int, std::string> slot; bool hidden = false; bool highlight = false; };   // highlight: dibujar con PS magenta plano   // slot -> "file:ruta" | "none"
extern std::atomic<bool> g_layersAny;   // hay alguna capa definida (evita el costo cuando no se usa)
bool InspectLayerFor(uint64_t ps, LayerOv& out);
bool InspectShouldSkip(uint64_t ps, UINT verts);
uint64_t InspectFingerprint(ID3D11DeviceContext* c, const ShaderEntry* vs);
uint64_t InspectAliasFor(uint64_t fingerprint, uint64_t vsHash, UINT verts);
const ShaderEntry* FindShaderByHash(uint64_t h);
ID3D11PixelShader* InspectHighlightPS(uint64_t ps);   // PS magenta si la capa esta en "resaltar", si no null   // capa oculta o "solo esta" activo
extern std::atomic<int> g_layerSkips;   // true si hay capas definidas para ese shader (copia)
ID3D11ShaderResourceView* FileTextureAny(const std::string& rel);   // hooks.cpp: "file:..." dds o png (cache)
void EnsureComInit();
bool NamedCBRead(const std::string& name, std::vector<float>& out, int* frameOut = nullptr);   // frameOut: cuadro de la copia leida   // hooks.cpp (Present)
int NamedAge(const std::string& name);                                // hooks.cpp: cuadros desde la ultima copia (-1 = nunca)
// (13/11 tanda 2) D2: prueba de la fila 498 (camara) contra la velocidad del TAA del juego (1a753492, t2) en el centro de la pantalla (hooks.cpp)
void TaaVelProbeArm(float uvScale);                        // config.cpp cada 10 s: copiar el texel del centro en el proximo dibujo del TAA
bool TaaVelProbeRead(float v[2], float* hAct, int* fmt);   // Present: true una vez cuando esta (px por cuadro, alto del area usada, formato)
void TaaVelProbeCancel();                                   // config.cpp al rendirse (3 s sin dato, SceneCB vieja): nada pendiente ni copiado
const Rule* RuleForHash(uint64_t h);
extern std::atomic<int> g_drawOrder; extern std::atomic<int> g_aliasDraws;
std::string NamedOrigin(ID3D11ShaderResourceView* v);     // hooks.cpp: "archivo: textures\x.dds" o recurso con nombre
std::string FaceGenOrigin(ID3D11ShaderResourceView* v);   // facegen.cpp: "generada: quinta textura A" etc.
extern std::atomic<int> g_stFaceDraws, g_stFaceRule, g_stFaceT23, g_stFaceT26, g_stFaceCtxDef;
void FaceGenHairChanged();                     // PES21FX_hair.ini recargado: refrescar los cbuffers por cara
int FaceGenExportHair(std::string& status);
std::string BrowSaveCurrent();                 // (04/11) guarda cantidad / largo de cejas (z77 / w77) del jugador solo en pantalla en [cejas_cara]   // vuelca hair\\auto\\<id>.dds de cada cara generada (plantillas para editar)
bool LoadHairConfig();                         // PES21FX_hair.ini
const HairType* HairTypeFor(const std::string& id, std::string* outName);
ID3DBlob* CompileNamedShader(const wchar_t* file, const char* profile);
ID3DBlob* CompileSourceShader(const char* name, const char* src, const char* profile);   // (08/11) shader en el codigo (vidrio del menu)   // shaders\<file> con #include
void NamedSetSRV(const std::string& name, ID3D11ShaderResourceView* v);
std::string DescribeInputLayout(ID3D11InputLayout* il);   // elementos de un input layout anotado al crearse   // publica un SRV como recurso con nombre (srv = N nombre en las reglas)
extern std::atomic<int> g_matchGen;                                        // sube en cada partido nuevo (reloj del cesped)
extern std::atomic<int> g_simTick;                                         // (12/11) tick del partido (MatchInfo+0x1198) al final de cada tick; -1 = sin gancho / fuera del partido
extern std::atomic<unsigned long long> g_replayMs;                        // (12/11) GetTickCount64 de la ultima llamada del visor de repeticiones reproduciendo (0 = nunca)
extern std::atomic<int> g_replayHook, g_replayCalls, g_replayPlay;       // (12/11) gancho puesto / llamadas / llamadas reproduciendo (log del desgaste)
extern std::atomic<int> g_matchIniGen;                                     // (12/11) sube cada vez que Sider reescribe match.ini (partido nuevo)
void PublicoPresent(); ID3D11ShaderResourceView* PublicoSRVFor(uint64_t vsHash); void PublicoMatchTick(int tick, int phase, int type, int restart, int foul);   // (08/11 b) eventos del partido (rastro.cpp, final del tick)   // (08/11) gestos del publico: hilo de la CPU + buffer pes_crowdface (publico.cpp, fila 394)
void PitchWearNotePlayer(ID3D11DeviceContext* c); void PitchWearPresent(UINT flags); void PitchWearReloadShaders();   // desgaste de la cancha en vivo
void PitchClipsDraw(ID3D11DeviceContext* c, int frame);
void PitchBallNote(ID3D11DeviceContext* c, int frame); ID3D11Buffer* PitchBallDrawNote(ID3D11DeviceContext* c, UINT verts); ID3D11ShaderResourceView* PitchFeetSRV(bool* want); bool PitchClipDrawActive();   // (2/11) dibujo de los recortes en curso (atlas pes_debris en t8/t9)   // (2/11) dibujo de la pelota (aadffecf): b12 con las manchas o nullptr   // (20/10) capsula de la pelota del VS del pasto -> pasto aplastado   // recortes de pasto volando (desde el dibujo del pasto)
// (20/10) LOD de caras (lod.cpp): diagnostico (x118) y LOD0 forzado por sustitucion de geometria (y118)
struct LodIA {
    ID3D11Buffer* vb[4] = {}; UINT stride[4] = {}, offset[4] = {};
    ID3D11Buffer* ib = nullptr; DXGI_FORMAT ibFmt = DXGI_FORMAT_UNKNOWN; UINT ibOff = 0;
    ID3D11InputLayout* il = nullptr; D3D11_PRIMITIVE_TOPOLOGY topo = D3D11_PRIMITIVE_TOPOLOGY_UNDEFINED;
    ID3D11VertexShader* vs = nullptr; uint64_t vsHash = 0, psHash = 0;
    UINT count = 0, start = 0; INT base = 0; UINT cb[8] = {};
    void Release(); void AddRefAll() const;
};
extern std::atomic<bool> g_lodAny; extern std::atomic<int> g_lodSubs, g_lodFaces;
bool LodNoteFace(ID3D11DeviceContext* c, ID3D11Resource* key, ID3D11Resource* t0, const std::string& id, uint64_t vsHash, uint64_t psHash, UINT count, UINT start, INT base, LodIA* out);
bool LodNoteAnyDraw(ID3D11DeviceContext* c, uint64_t vsHash, uint64_t psHash, UINT count, UINT start, INT base, LodIA* out);
// (04/11) bocajug.cpp: boca propia por jugador (vertices del perfil de caras.ini en el dibujo de la boca de su cara)
bool BocaJugDraw(ID3D11DeviceContext* c, uint64_t face, UINT count, UINT start, LodIA& L, ID3D11ShaderResourceView** bsm); void BocaJugLog(); void BocaJugReset();
// (08/11 p) cara con mas poligonos (caramalla.cpp): volcado de la malla de la piel de la cara y dibujo con la malla subdividida
bool CaraMallaDraw(ID3D11DeviceContext* c, const std::string& id, UINT count, UINT start, INT base, LodIA* out, ID3D11ShaderResourceView** par);
bool CaraMallaAnyDraw(ID3D11DeviceContext* c, UINT count, UINT start, INT base, LodIA* out); void CaraMallaPresent(); extern std::atomic<bool> g_caraMallaAny;
void LodBind(ID3D11DeviceContext* c, const LodIA& L, LodIA& sv); void LodRestore(ID3D11DeviceContext* c, LodIA& sv, const LodIA& L); void LodPresent();
extern float g_eyePos[4]; extern bool g_eyeValid; extern float g_projY;
extern thread_local LodIA t_grassSub;   // (20/10) pasto v4: malla propia para el dibujo de pasto en curso (la llena GrassOnDraw, la consume hk_DrawIdx)
void GrassDenseReset();
void ExeDumpPresent();
void ExePatchInstall();
void ShadowCasterLogPresent();   // (02/11) hooks.cpp: b2 de la pasada de sombras (cascada cercana) al log
void ExePatchPresent();   // (20/10) LOD de modelos (x142) cada segundo
struct SolClock { bool valid = false; float hour = 0, alt = 0, rising = 0, lux = 0; };   // (08/11 ac) reloj del sol del motor (solreloj.cpp)
extern SolClock g_solClock;
void SolRelojPresent();   // (02/11) registro de hora del dia / sol / sunLux del motor, solo lectura (solreloj.cpp)
void GrassDistPresent();  // (26/10) busca el recorte de distancia del pasto 3D del juego ya descifrado (grassdist.cpp)
// (23/10) camara del motor (camhook.cpp): cortes de camara del juego (CameraSystem 0x14198d3b0) y reinicios del TAA del juego
int PresentNo();
void KeyBlockFocusLost();   // (26/12) keyblock.cpp: suelta el puntero al perder el foco con la ventana sin bordes
void BorderlessStart();   // (15/11) borderless.cpp
void BorderlessEnsure(HWND w, bool windowed, unsigned bw, unsigned bh);
void StartHangWatch();   // (08/11 c) vigia de congelamientos (main.cpp)
void OnDeviceLost(unsigned reason);   // (08/11 e) placa reiniciada (TDR): aviso y cierre ordenado (main.cpp)
// (08/11 e) liberar un recurso nuestro que pudo quedar grabado en una lista diferida del juego: se suelta a los 30 s (hooks.cpp)
void DeferRelease(IUnknown* p);
// (08/11) statecache.cpp: estados del mod por descripcion, prestados (no hacer Release), nunca se sueltan
ID3D11DepthStencilState* CachedDSS(const D3D11_DEPTH_STENCIL_DESC& d);
ID3D11BlendState* CachedBlend(const D3D11_BLEND_DESC& d);
ID3D11RasterizerState* CachedRS(const D3D11_RASTERIZER_DESC& d);
void StateCachePresent();
bool CharSceneViewport(float out[4]);             // (09/11) viewport del ultimo dibujo de cara/cuerpo (x, y, ancho, alto en pixeles del backbuffer)
void ExprBonesReapply(const void* rig);           // (10/11) vuelve a poner lo escrito por exprbones en este cuadro (desde el gancho de 0x1419f8820)
void FaceInjectPresent();                         // (09/11) gancho de las matrices del rig (0x1419f8820): diagnostico de donde se arma la cara
// (09/11) sol real del motor en el editor (soleditor.cpp): DirectionalLight "zfx_SolEditor" del EditFace.fox2
void SolEditorPresent();
// (12/11 hefeaf) sol libre v2 (solibre.cpp): mueve el sol del motor (x450) para que las sombras lo sigan
void SolLibreShadow(void* plugin);   // PluginShadow::vf7 despues del original
void SolLibreSun();                  // PluginSunlight::vf8 antes del original
void SolGizmoDraw(bool front);       // (06/12 rsuxni) solgizmo.cpp: colocar el sol con L desde la camara libre + icono tipo luz de Blender
void CamNombreDraw();              // (15/12 eupfdr) camnombre.cpp: nombre de la camara arriba a la izquierda en la repeticion
const char* CamNombreCorto();       // (15/12 eupfdr) camnombre.cpp: nombre corto de la camara de la repeticion (fotos automaticas) o nullptr
void BancaPresent();   // (16/11 8z607v) banco de suplentes paso 1 (banca.cpp, fila 516)
void BanderinPresent(); ID3D11ShaderResourceView* BanderinSRVFor(uint64_t vsHash);   // (14/11 sk9ema) banderin del corner: tela propia con el viento unico (banderin.cpp, fila 514; buffer pes_flag en t111 de los VS ca62006b9e91c070 / ad793f5286a2e699)
bool RedesNetPos(const float* ref, float out[3]);   // (30/11 sg9jj5) centro de la red simulada mas cerca de ref (la ultima vez que se simulo)
void RedesPresent();   // (13/11 sk9ema) redes de los arcos: viento en cada punto, despertar con viento, mas vida en el gol (redes.cpp, filas 499 / 500)
extern std::atomic<int> g_grassSeenFrame;   // (13/11 sk9ema) ultimo cuadro con el pasto de la cancha (grass.cpp; wind.cpp lo usa para bajo techo)
// (13/11 etapa 2b) el viento de este cuadro para el panel "Viento ahora" del menu (lo llena WindFrame)
struct WindNow { bool on = false; float speed = 0, dirDeg = 0, gust = 0, turb = 0, outside = 1, base = 0, shelter = 0.5f, soonSpeed = 0, soonDirDeg = 0, hour = -1;
                 int preset = 0, stadium = -1, season = -1, src = 0, test = 0; float up = 0, grassK = 1, clothK = 1; bool fixedDir = false, shelterManual = false, rain = false, fromCloth = false; };
extern WindNow g_windNow;
struct WindHeight { float prof = 0.5f, ground = 0.3f, top = 2.0f, ref = 1.8f; };   // (14/11 sk9ema) perfil por altura (fila 508); (15/11) ref = z500, altura del viento: a que altura (m) sopla con toda su fuerza
extern WindHeight g_windHeight;
float WindHeightK(const WindHeight& hp, float h);   // viento a la altura h (m) / viento a la altura del viento (hp.ref, de fabrica 1.8 m)
void WindFrame(float (*p)[4], double tReal);   // (13/11 sk9ema) viento unico: filas 494 / 495 (wind.cpp), despues de la fila 157
void SolLibreFrame(float (*p)[4], double t);
void SolEstadioFrame(float (*p)[4], double t);   // (26/12 tc7k1c) sol real por estadio (solestadio.cpp, fila 903), antes de SolLibreFrame
void SolEstadioGeo(float lonLat[2], int& gmt, unsigned short fecha[3]);
bool SolLibreRealSun(float& azDeg, float& elDeg);   // (14/11) sol del partido para el menu (con g_cfgMutex tomado)   // UpdateTimeParams
void ShirtPoseFrame(float (*p)[4], double t);   // (15/12 vsm0dc) pliegues de la remera segun la pose (musculo.cpp): filas 724..756; UpdateTimeParams
void SudorFrame(float (*p)[4], double t);      // (13/11) sudor 2 por jugador (sudor.cpp): filas 460..492; UpdateTimeParams
float SudorMedio();                            // sudor medio 0..1 de los personajes (tela mojada)
void SolEditorMotorScene(void* mainScene);   // (17/11 23:25) sol propio en la escena principal mientras el Motor la usa; nullptr = apagarlo
void* SolEditorBody();   // cuerpo validado por vtable; nullptr si no hay sol en el editor o se destruyo
bool SolEditorSet(const float dirHaciaSol[3], const float rgb[3], float kelvin, float lux, bool on);   // se aplica desde el hilo del motor
// (09/11 c) hora del motor y atmosfera (TimeOfDaySettings del EditFace con TppAtmosphere del estadio):
void SolEditorSetHora(float horas);   // 0..24 (minuto entero); pone overrideDateTime; la atmosfera mueve sol, luna y cielo
void SolEditorHoraLibre();            // vuelve a la hora del archivo
// (10/11) exposicion automatica de la escena de estudio (cualquier TimeOfDaySettings de estudio: Apariencia = Default, Editar
// jugador = EditFace): on = adaptacion del motor entre minEV y maxEV (compensacion comp, arranque initEV); off = la fija del archivo.
// Si SolEditorAtmo(true) esta activa manda la exposicion del estadio de la atmosfera.
void SolEditorExposicion(bool on, float comp, float minEV, float maxEV, float initEV);
bool SolEditorAtmo(bool on);          // on: sunLux 150000 / moonLux 1 / cielo 1 + exposicion del estadio -14..-7; off: luz 0 y
                                      // exposicion fija del archivo (-7.1, luz de estudio). false = no hay TimeOfDaySettings del editor
bool InEngineAA(); void NoteEngineAAPs(unsigned long long h);   // (13/12 hpl6ke) camhook.cpp: dentro del TAA del juego / anota su PS
void PersonaCercaPresent();                     // (27/12 tc7k1c) personacerca.cpp: quien queda pegado a la camara no entra y sale (fila 910)
void PasadasPresent(); std::string PasadasPedir(int cuadros); bool PasadasOff(const std::string& names);   // (31/12 tc7k1c) pasadas.cpp: lista, costo y apagado de prueba de las pasadas del motor
void SombraMotorPresent();                      // (31/12 tc7k1c) sombramotor.cpp: sombra horneada del estadio del motor (fila 913)
void ReboteMotorPresent();                      // (27/12 tc7k1c) rebotemotor.cpp: fuerza del rebote del estadio que calcula el motor (fila 908)
void DofPresent();                              // (13/12 hpl6ke) dof.cpp: lee la lente de PluginDepthOfField::vf8 y publica la fila 630 (bokeh con la lente del juego)
void FilmTonePresent();                           // (10/12 wn91iz) filmtone.cpp: lee el tonemap del motor (PluginTonemap::vf8) y arma la tabla 33^3 "pes_filmlut" (fila 620)
void CamHookPresent();                            // ganchos (primer Present), 160 = cuadros desde el corte / cortes / TAA / ok
// (31/10) camara libre (freecam.cpp): pisa el parametro de la camara del motor desde el gancho de camhook.cpp; 344 (ini) / 345 (DLL)
void FreeCamApply(unsigned char* param);
void FreeCamPresent();
// (08/11) guardia de los locks de la tabla de listas de comandos del juego (cmdlistguard.cpp): cuelgues del editor 07:54 / 09:08
void CmdListGuardPresent();
// (08/11 g) vigia de liberaciones de estados D3D11 (relwatch.cpp): cierres en LUCDeferDeletion con un estado ya liberado
void RelWatchPresent();
void FreeCamWheel(int delta);
bool FreeCamWantsHead();   // (1/11) camara libre prendida con "seguir la cara": hace falta la cabeza (expr.cpp)   // (1/11) rueda del mouse (WM_MOUSEWHEEL / raw input) -> zoom   // (1/11) gancho a la camara del visor del editor (primer Present) + log
bool FreeCamActive();
bool RepeticionWantsHook(); void RepeticionRplHook(void* line); bool RepeticionPresent(IDXGISwapChain* sc); void RepeticionDraw(bool cursorShown);
bool RepeticionLineOk(const void* line);   // (14/11 n) linea del visor de repeticiones de verdad   // (14/11 9vcq5h) repeticion.cpp
int CamPluginTipo(); unsigned ReplayViewerTicks();   // (01/01 u0pb22) camnombre.cpp: 1 camara del partido, 2 de pelota parada, 3 repeticion, 0 otra o ninguna; repeticion.cpp: cuadros del visor de repeticiones
bool ReplayViewerCalled();   // (14/11 l) el visor de repeticiones se esta usando (aunque este en pausa)
bool ReplayNow();                                 // (14/11) pitchwear.cpp: repeticion en curso (detector v2, y448)
bool FreeCamBlocksKeys();                         // x344 = 1: el juego no ve el teclado mientras la camara libre esta prendida
// (14/11) mando en la camara libre y modo foto (freecam.cpp): overlay.cpp le pasa el mando de cada cuadro
struct MvPad;
void FreeCamPadFeed(const MvPad& p);
bool FreeCamPadWanted();                          // camara libre prendida, camara_mando = 1, fuera del Motor y no en el modo 2
float FreeCamPhotoScale();                        // reloj del juego pedido por el modo foto (-1 = nada: queda el del menu)
const float* FreeCamPhotoSteps(int* n);           // pasos de velocidad del modo foto (0.02 .. 4)
struct FreeCamPadInfo { bool wanted = false, flying = false, paused = false, advancing = false, given = false; int step = -1; float scale = -1.0f; };
FreeCamPadInfo FreeCamPadState();
int FreeCamReplayDpad();
void FreeCamDofToggle(const char* how);
void FreeCamMblurToggle(const char* how);   // (15/11) desenfoque de movimiento con la camara libre si / no (camara_sin_desenfoque_mov)
void FreeCamTestLens(float fovRad, float nearM); float FreeCamGameNear();   // (03/12) prueba completa: campo de vision y plano cercano propios (< 0 = los del juego); plano cercano que pide el juego (-1 = sin dato)
void FreeCamClockOverride(float v);   // (30/11 sg9jj5) >= 0: reloj del juego fijo para la prueba completa; < 0: lo de siempre
void FreeCamPhotoPause(bool on);   // (14/11 i) R3 / B                          // (14/11 g) cruceta izq. / der. mantenida volando con el mando: -1 / 0 / 1
void FreeCamPadTake();                            // la tarjeta prendio el mando: si se lo habia devuelto al juego, lo vuelve a tomar
// (31/10) camara lenta (tiempo.cpp): gancho al reloj de juego del motor (0x14035dcb0), 343 (ini: x velocidad, y prendida; DLL: z, w)
void TiempoPresent();
bool TiempoHooked();
bool TiempoMatchToo();   // (14/11) la camara lenta tambien frena el partido ahora (z343 = 1, o 2 y hay repeticion)
float TiempoFactor();   // (1/11) velocidad pedida por el menu (1 = apagada) para el aviso en pantalla
// (09/11) sol real del motor en el editor: soleditor.cpp (hilo de descompilacion) encuentra / escribe la DirectionalLight
// zfx_SolEditor del EditFace; solluz.cpp decide el sol (w378 sol de partido, w392 ciclo de dia y noche) y escribe z393
void SolLuzPresent();
extern float g_solRealActivo;
extern float g_tlClock;   // w393: fase del ciclo de dia y noche x periodo
bool CamCutSince(int& seen);                      // true una vez por cada corte nuevo (cada consumidor guarda su 'seen'); x161 = 1
int CamLastCutFrame();
bool EngineCamera(float pos[3], float tgt[3], int* frame);   // ultima camara aplicada por el motor (sin atraso)
ID3D11ShaderResourceView* MuscleClothSRV();     // (25/10) zonas de la musculatura para la fisica de la ropa (t121 del simulador)
ID3D11ShaderResourceView* MuscleEffortSRV();    // (02/11) esfuerzo por jugador para las venas (t123 del VS de la piel)
// (25/10) la ropa choca con el cuerpo real (cuerpo.cpp): piel del cuerpo deformada por personaje para el simulador (t122..t124)
void BodyOnDraw(ID3D11DeviceContext* c, UINT count, UINT start, INT base, int kind = 0);   // en cada dibujo de la piel del cuerpo (VS 1c02a92a); kind 1 = camiseta (medicion, 327.w)
ID3D11ShaderResourceView* TorsoNeedSRV();   // (31/10) mapa "torso bajo la camiseta" preciso (t124 del VS de la piel y de su sombra)
bool KitDrawIsShirt(ID3D11DeviceContext* c, UINT count, INT base);   // (16/11) el dibujo de kit es una camiseta (no short ni medias)
void TorsoShirtNote(ID3D11DeviceContext* c, int kind);   // (31/10 b) dibujo de la camiseta: origen del personaje para "camiseta por jugador" (fila 320)
void BodyPresent();                                // registro de mallas nuevas, lote del cuadro (personajes + piel), log
void BodyClothSRVs(ID3D11ShaderResourceView* out[3]);   // tablas, vertices, listas (null si no esta listo)
void BodyOnFinish(ID3D11DeviceContext* c, ID3D11CommandList* l);    // (25/10 e) FinishCommandList: los dibujos del contexto pasan a la lista
void BodyShirtRefresh();   // (24/12 vcc50i) lista de camisetas con el lugar de cada personaje en este cuadro
void BodyOnExecute(ID3D11DeviceContext* c, ID3D11CommandList* l);   // (25/10 e) ExecuteCommandList: cuentan para el lote del cuadro
extern std::atomic<bool> g_bodyDiagArmed;                            // (25/10 e) diagnostico: copiar las instancias del simulador de la ropa
void BodyNoteClothDispatch(ID3D11DeviceContext* c, UINT groups);    // en el Dispatch del simulador (contexto con su CS puesto)
void BodySimSeen();                                // el simulador del mod de ropa se uso en este cuadro
void BodyReloadShaders();
struct InputElemInfo { std::string sem; UINT idx, fmt, slot, off; };
bool InputLayoutInfo(ID3D11InputLayout* il, std::vector<InputElemInfo>& out);
// (25/12 tc7k1c) grabador de dibujos para el entorno de pruebas (cuadro.cpp): todos los elementos del layout, tambien los de instancia
struct InputElemInfoFull { std::string sem; UINT idx, fmt, slot, off, cls, step; }; bool InputLayoutInfoFull(ID3D11InputLayout* il, std::vector<InputElemInfoFull>& out);
extern std::atomic<int> g_cuadroWant; void CuadroArgs(UINT start, INT base, UINT startInst); void* CuadroPre(ID3D11DeviceContext* c, const ShaderEntry* vs, const ShaderEntry* ps, int kind, UINT verts, UINT inst); void CuadroPost(ID3D11DeviceContext* c, void* p); void CuadroPresent();
bool CuadroPedir(uint64_t ps, uint64_t vs, UINT minCount, int saltar, const std::string& nombre, const std::string& nota); std::string CuadroEstado();
// (04/11 c) barba que sigue los huesos de la cara (regla "beard = <slot>" en el VS del pelo 2f1af485): cbuffer de la malla + paleta de las pieles (t116) + enlace por vertice (t117)
bool BeardForDraw(ID3D11DeviceContext* c, UINT count, UINT start, INT base, ID3D11Buffer** cb, ID3D11ShaderResourceView** pool, ID3D11ShaderResourceView** bind);
ID3D11Buffer* ExprBufferForDraw(ID3D11DeviceContext* c, UINT count, UINT start, INT base, const float** headCentroid = nullptr, int* headIdx = nullptr, ID3D11ShaderResourceView** shapeSrv = nullptr, ID3D11ShaderResourceView** shapeWr = nullptr, ID3D11ShaderResourceView** tessSeam = nullptr, bool body = false, ID3D11Buffer** wrCb = nullptr, bool skinPs = false);   // (08/11) wrCb: cbuffer b12 del PS con los pesos de arrugas del juego suavizados (solo si skinPs: PS 5ce3 / ce188)   // (04/11 g) body: piel del cuerpo (VS 1c02a92a), solo pesos de borde   // (04/11 b) tessSeam: pesos de borde de la malla (t119 del VS) solo si es piel de la cara teselable (facetess.cpp)
// (04/11 b) teselacion de la cara en primeros planos (facetess.cpp): HS + DS detras del VS de la cabeza / cara, por dibujo
struct FaceTessScope { bool on = false, relief = false, height = false; D3D11_PRIMITIVE_TOPOLOGY topo = D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST; int v = -1; UINT cnt = 0, start = 0; INT base = 0; int tm = -1; };   // (07/11) tm: medidor de GPU de este dibujo (-1 = sin medir)   // (04/11 piel) v / cnt / start / base: para repetir la cara teselada en el atlas de las cabezas
ID3D11DomainShader* FaceTessAtlasDS(int v);   // (04/11 piel) DS de la cara teselada para el atlas de las cabezas (v 0 cabeza, 1 cara animada)
bool HeadShadowClearedThisFrame(); ID3D11DepthStencilState* HeadShadowAtlasDSS(); ID3D11RasterizerState* HeadShadowAtlasRS(ID3D11RasterizerState* cur); void HeadShadowTessNote(int what);   // (04/11 piel) cara teselada en el atlas
bool FaceTessBegin(ID3D11DeviceContext* c, uint64_t vsHash, ID3D11ShaderResourceView* seam, ID3D11ShaderResourceView* params, FaceTessScope& s, const std::string& faceId = std::string(), ID3D11Buffer* wrCb = nullptr, ID3D11Buffer* wrPl = nullptr);   // (04/11 m) faceId = cara del dibujo (teselacion por jugador)
void FaceTessSetSaved(const std::map<std::string, std::vector<float>>& m);   // (04/11 m) [teselacion_cara] de PES21FX_hair.ini
void WrPlayerSetSaved(const std::map<std::string, std::vector<float>>& m); ID3D11Buffer* WrPlayerBuffer(const std::string& faceId); void WrPlayerPresent(); std::string WrPlayerSaveCurrent();   // (10/11) arrugas por jugador (arrugasjug.cpp)
std::string FaceTessSaveCurrent();   // (04/11 m) boton tess_save
void FaceTessEnd(ID3D11DeviceContext* c, FaceTessScope& s);
void FaceTessReloadShaders(); void FaceTessPresent(); void FaceTessNote(int why);   // why: 0 sin pesos de borde, 1 sin t120, 2 apagada   // shapeWr: arrugas de la sonrisa esculpidas (PS t31)   // (04/11) shapeSrv: formas esculpidas de la malla (VS t118)
void ExprCaptureHead(ID3D11DeviceContext* c, const float* hc, int head);   // (1/11) copia la matriz de sk_head del dibujo en curso (b6)
bool ExprHeadWorld(float out[3], double* age);                            // (1/11) ultima posicion de la cabeza en el mundo   // (31/10) expresiones: cbuffer de la malla de cara (cabeza en la paleta) para el VS
void ExprPresent();                                // (31/10) expresiones: lectura de las mallas de cara nuevas, log
void ExprBonesFrame(const void* skel);             // (01/11) exprbones.cpp: en el Eval del cuello (musculo.cpp), gira la mandibula del esqueleto (350)
void ExprBonesPresent();                           // (01/11) exprbones.cpp: estado para el shader (350.y) y resumen
// (07/11) gani.cpp: clips .gani de la cara (fila 375). Pose por hueso del rig face_anim_skel.ask (31 huesos): giro local (ejes del
// .ask: x arriba, y atras, z derecha) y posicion en cm; sin clip = false
struct GaniPose { bool has[31]; float q[31][4]; float p[31][3]; int frames; };
bool GaniSample(int clip, float t, bool loop, GaniPose& out, bool* done);
// (08/11) gestos propios por jugador (gani.cpp): PES21FX\anim\face\<id>\*.gani y todos\*.gani. dP / dZ = clip propio menos el del juego
// (cm en ejes del .ask / giro z en rad), rP / rZ = el del juego menos base_normal (para medir cuanto lo hace el juego); between = entre_*
struct GaniGest { char name[32]; int clip; int frames; bool between; int kind; bool hasRef;   // kind: 0 gesto, 1 entre_, 2 quieto_, 3 arranque_, 4 corriendo_
    float dP[31][3]; float dZ[31]; float rP[31][3]; float rZ[31]; };
bool GaniGestGet(uint32_t pid, unsigned& gen, std::vector<GaniGest>& out);   // copia si cambio (gen)
bool GaniGestSample(uint32_t pid, int clip, float t, float P[31][3], float Z[31]);
int GaniCount(); const char* GaniName(int clip); const char* GaniAskBone(int b); void GaniPresent();
// (08/11, Agustin: "todo sigue vibrando") GESTOS EN LA PALETA (exprbones.cpp -> expr.cpp -> pes_expr.hlsli). La DLL ya NO escribe los huesos
// de la cara en el esqueleto del juego (el juego los reescribia a veces despues del Eval del cuello y la paleta del dibujo alternaba
// entre lo del juego y lo del mod: eso era la vibracion). Por personaje y cuadro publica lo que el juego dejo en cada hueso (base), lo
// que el mod quiere (nuevo) y el reposo; expr.cpp sube la diferencia (en el mundo) al VS (t115) y el VS la aplica a cada influencia
// del skinning (PesBoneDeltaApply): el mismo resultado que escribir el hueso, pero sin pelear con el juego. [PES21FX] expr_paleta = 0
// vuelve a escribir el esqueleto como antes.
constexpr int kExprBones = 33;   // kDef[0..32] de exprbones.cpp (mandibula..ojos); dsk_* / sk_head / sk_neck siguen por el esqueleto
struct ExprCharPose {
    bool ok = false; unsigned frame = 0; uint32_t pid = 0; const void* skel = nullptr; double rpl = 0; bool rplOk = false;   // (22/12) cursor de la repeticion (cuadros) cuando se tomo esta pose
    bool worldOk = false; float W[12] = {};   // modelo -> mundo del nodo (CharNodeMatrix)
    float headT[3] = {}, headQ[4] = {}, headRestT[3] = {}, headRestQ[4] = {};   // sk_head actual y de reposo (espacio del modelo)
    struct Bone { bool has = false, moved = false, hasZ = false; float bq[4] = {}, bt[3] = {}, nq[4] = {}, nt[3] = {}, rq[4] = {}, rt[3] = {}, zq[4] = {}, zt[3] = {}; } b[kExprBones];   // base (juego) / nuevo (mod) / reposo / (08/11 g) cara neutra de este jugador llevada a la cabeza de ahora (hasZ)
};
int ExprBonesPoses(ExprCharPose* out, int max); extern std::atomic<int> g_hairStrandFrame; void HairSimFrame(ID3D11DeviceContext* imm, const ExprCharPose* ps, int np, double clk); void HairSimReload(); float MuscleClkRate(); bool ReplayCursor(double* pos); bool ReplayCursorRaw(double* crudo, int* largo);   // (22/12 q6o44g) movimiento del pelo en vivo (hairsim.cpp, fila 806 z)
const char* ExprBoneName(int d);   // (14/12 tc7k1c) exprbones.cpp
// (14/12 tc7k1c) debugvista.cpp: cartel con texto de las vistas de depuracion (leyenda, numeros del cuadro, % de pantalla de cada color) y tabla de los huesos de la cara
bool DebugVistaWanted(); void DebugVistaDraw(bool menuOpen); void DebugVistaPresent(ID3D11Texture2D* frame); std::string DebugVistaText(); std::string DebugVistaExprHeader(); std::string DebugVistaExprRow();
bool PruebaProbeIsExpr();   // pruebacompleta.cpp: la prueba "Debug: expresiones" esta corriendo   // copia de los personajes publicados en los ultimos cuadros (expr.cpp, Present)
int ExprZoneScale(int d, const float* bq, const float* bt, float* nq, float* nt);   // (08/11 e) ganancia por zona y tope por hueso (filas 421 / 422), expr.cpp
ID3D11ShaderResourceView* ExprBoneDeltaSrv();   // (08/11) t115: tabla de diferencias por personaje para el VS (nullptr = nada)
   // hooks.cpp: elementos anotados al crearse el layout
void MuscleHookPresent();                         // (23/10) musculatura (musculo.cpp): huesos de musculo del juego x 164..171 (v5: 32 clases)
void MuscleDrawPlayerPanel();                     // (24/10) tarjeta "Musculatura por jugador" (ImGui; la llama DrawGroup con g_cfgMutex tomado)
bool MusclePhysiqueActive();                      // (24/10) el menu Fisico del juego (Editar > Jugadores) esta en pantalla
double MusclePhysiqueAge();                       // (24/10) segundos desde el ultimo cuadro con el menu Fisico activo (1e9 = nunca)
double MusclePhysiqueSince();                     // segundos desde que se entro al menu Fisico
std::string MuscleLatestPlayerName();             // nombre del ultimo jugador armado ("" si no hay)
std::string MuscleLegDebugText(); std::string MuscleLegCsv();   // (20/12 b) musculo.cpp: reloj de los musculos y rodilla / tension / rebote de cada pierna (prueba Debug de piernas)
float MuscleProfileGet(uint32_t id, int idx, int comp);                          // (24/10) valor propio del jugador o el general
void MuscleProfileSet(uint32_t id, const char* name, int idx, int comp, float v); // crea el perfil si hace falta; se guarda solo
int MusclePresetCount(); const char* MusclePresetName(int k); const char* MusclePresetDesc(int k);   // (26/10) tipos de cuerpo
void MusclePresetApply(uint32_t id, const char* name, int k);   // id 0 = generales (con g_cfgMutex tomado)
int MusclePresetMatch(uint32_t id);                             // -1 = valores a mano
float MuscleDefinitionFor(uint32_t id);                         // (26/10 b) definicion propia del jugador (0 = la general)
void MuscleCompare(bool on); bool MuscleCompareOn();              // (26/10 c) "Ver: como el juego" (sin la musculatura mientras se edita)
void FisicoCapturePresent(ID3D11Texture2D* frame);              // (26/10 c) captura de las paginas del menu Fisico (fisico.cpp)
void FisicoHighlightRequest(int idx, int comp);                 // (26/10 c) la ventana del mod pide que lata un musculo en el modelo
void FisicoCfgDirty();                                          // (26/10 c) guardar PES21FX.ini en un rato (opciones cambiadas desde el Fisico)
const char* FisicoEditName();                                   // (26/10 c) nombre del jugador que se edita en el Fisico
void MuscleDrawFisicoWindow(::ImFont* bold, ::ImFont* big);     // (26/10 c) ventana del mod en el menu Fisico (musculo_ui.cpp; con g_cfgMutex tomado)
void FisicoInstall();                             // (24/10) filas de musculatura dentro del menu Fisico del juego (fisico.cpp)
bool FisicoEditing(uint32_t* id);                 // el menu Fisico del juego esta armado para un jugador (su id)
void FisicoHighlightPresent();                    // (24/10) resaltado del musculo de la fila elegida (x174..182 para los shaders)
extern std::atomic<bool> g_skinDiagArmed;         // (24/10) skintone.cpp: el proximo cuadro se anotan los dibujos de personajes
void SkinDiagDraw(ID3D11DeviceContext* c, uint64_t ps, uint64_t vs, UINT count);
void SkinDiagPresent();
extern std::atomic<bool> g_toneChkArmed;          // (24/10 c) skintone.cpp: comprobacion del punto de los dibujos de piel (cada 30 s)
void SkinToneCheckDraw(ID3D11DeviceContext* c, uint64_t ps, uint64_t vs);
constexpr int kSkinTones = 30;                    // (24/10) tonos de piel propios (skintone.cpp); los 6 del juego son 3, 8, ..., 28
bool SkinToneGain(int gameIdx, int tono, int matiz, float out[3]);   // ganancia lineal (tono elegido / color del juego)
void SkinToneSwatch(int tono, unsigned char rgb[3]);
struct SkinToneProf { int tono = 0, matiz = 0, luz = 0, sat = 0, juego = 0, igualar = 1, zona = 0; uint32_t rgb = 0, cuerpo = 0, cara = 0; };   // (24/10 e) perfil de piel de un jugador; (24/10 g) zona: 0 cara y cuerpo, 1 solo el cuerpo, 2 solo el torso
bool SkinToneGetProf(uint32_t id, SkinToneProf& out);   // true si tiene algo propio
void SkinToneSetProf(uint32_t id, const char* name, const SkinToneProf& q);
bool SkinToneGet(uint32_t id, int* tono, int* matiz, uint32_t* rgb = nullptr);   // rgb: color propio 0xRRGGBB (0 = ninguno)
void SkinToneSet(uint32_t id, const char* name, int tono, int matiz, uint32_t rgb = 0);
extern std::atomic<bool> g_skinMeasure;             // (24/10 e) medir el color del cuello del cuerpo y de la cara (menu Fisico)
void SkinMeasureReport(const uint32_t* body, const uint32_t* face, uint32_t yMinInv, uint32_t yMax, uint32_t faceN);
bool CharNodeWorldPos(void* node, float out[3]);   // (26/10) posicion en el mundo de un SceneCharacterNode (skintone.cpp)
bool CharNodeToWorld(void* node, const float p[3], float out[3], bool point);   // (02/11) modelo -> mundo con la matriz del nodo (skintone.cpp)
bool CharNodeMatrix(void* node, float out[12]);   // (08/11) la matriz entera modelo -> mundo del nodo, 3x4 fila mayor: mundo[r] = out[r*4+0..2] . p + out[r*4+3]
bool ExprFaceCycle(const float* camPos, const float* camFwd, const void** lock, int dir);   // (14/11 g) cambiar de cara seguida
bool ExprFaceAny(); float ExprFaceOnAxis(const float* camPos, const float* camFwd);   // (23/12) distancia al jugador que esta en el centro de la imagen, -1 = nadie
struct FaceItem { const void* node; float c[3]; char name[40]; unsigned id; float age; }; int ExprFaceList(FaceItem* out, int max, bool loose = false); std::string ExprFaceListText(); bool FaceItemIs(const FaceItem& f, const std::string& who); bool FreeCamFaceWho(const std::string& who, std::string& name, unsigned& id);   // (23/12) jugadores de pie en la cancha, para el recorrido de la prueba
bool PitchBallPosFresh(float out[3], double maxGameAge);
void FreeCamTestHold(bool on); bool FreeCamTestHolding(); bool CamReplayAngle(float* rad, float* zoom, bool write);
bool ReplayCamSet(int mode, int target); bool ReplayCamGet(int* mode, int* target); bool ReplayCamPos(int i, float out[3]); void ReplayCamWantPos();   // (23/12) camara real de la repeticion: cual y a quien mira (repeticion.cpp)
std::string CarasTexInfo(const std::string& id);   // (23/12) prueba con la camara real de la repeticion (freecam.cpp, camnombre.cpp)
bool ExprFaceFrame(const float* camPos, const float* camFwd, const void** lock, float c[3], float fw[3], float up[3], double* age);   // (02/11) cara en el mundo desde el esqueleto (exprbones.cpp)
bool ExprHeadNow(const void* node, float c[3], float fw[3], float up[3], double* age);   // (24/12) la cabeza de ESE personaje, con su antiguedad
void HeadVisorTick(); int HeadVisor(const void* node); const void* HeadOfVisor(int idx);   // (24/12) que numero (1..22) del visor de la repeticion es cada personaje: el mismo que usan las camaras del juego para su objetivo
bool ExprHeadOfNode(const void* node, float c[3], double maxAge); bool CapsWantsHead();   // (03/12 sg9jj5) cabeza de un personaje por su nodo; capsulas / sombra por personaje la piden
bool ExprFacePlayer(const float* pt, const void** lock, float c[3], float fw[3], float up[3], double maxAge);   // (03/12) prueba completa: jugador de la cancha mas cerca de pt
bool ExprFaceFrameAge(const float* camPos, const float* camFwd, const void** lock, float c[3], float fw[3], float up[3], double* age, double maxAge, bool onPitch = false);   // (30/11 17:0x) onPitch: prefiere caras dentro de la cancha   // (30/11) con antiguedad maxima
void SkinTonePresent();                           // guardado diferido + tabla de jugadores con tono propio (194..254)
bool SkinToneParams(int gameIdx, const SkinToneProf& q, float k, float out[3], float outBody[3]);   // (24/10 c) (kL, m0, m1) en Oklab para pes_skintone.hlsli
int SkinToneGame(uint32_t id);                    // color de piel del juego guardado para ese jugador (0 = no se sabe)
int FisicoSkinIndex();                            // color de piel del juego (1..6) del jugador del menu Fisico (0 = no se sabe)
void SunWatchFrame(const float* w, float devSky, int frame);
void SunWatchRequestArm(uintptr_t a);   // (27/10) vigilar escrituras en el origen del cbuffer de la luz (sunwatch.cpp)   // (26/10) sol de la luz en mundo por cuadro (sunwatch.cpp)
void CoverStart(); void CoverNextPhase(); void CoverFlush();
void RastroV4Start(); void RastroV4Flush(bool final);   // (10/11 d) rastro v4 (src-rastro/rastrodll.cpp)
void RastroPresent(); void RastroFlush(bool final); void RastroEventosPresent(); void RastroReplayHookEnsure();   // (08/11 i) rastro del motor (rastro.cpp)   // (08/11 h) medidor de cobertura del codigo del juego (cobertura.cpp)
void CodeWatchStart();                            // (24/10) vigila la seccion .text del exe: anota en el log lo que cambie (codewatch.cpp)
bool CodeWatchOrig(uintptr_t a, unsigned char* out, size_t n);   // bytes de la copia (registro de cierres)
void MemWatchStart();                             // (26/10) vigila el liberador de memoria del juego y VirtualProtect/VirtualFree (memwatch.cpp)
void MemCrashInfo(FILE* f, EXCEPTION_POINTERS* ep);   // (26/10) informe de memoria en un cierre (con el log tomado)
FILE* LogLock();                                  // (26/10) el archivo del log con el mutex tomado (soltar con LogUnlock)
void LogUnlock();
// (24/10) ganchos que se pueden apagar para buscar un cierre (x173 personajes, y173 menu Fisico, z173 vigilancia del codigo,
// w173 huesos de musculatura); se leen al arrancar
inline bool DiagOn(int comp) { return g_cfg.live[173][comp] > 0.5f; }
// (24/10) personajes del motor (personajes.cpp): que jugador es cada esqueleto (HumanList -> handle -> SceneCharacterNode)
constexpr int kCharSlots = 64;
struct CharInfo {
    bool known = false;                           // se sabe que jugador es (paso por HumanList)
    uint32_t id = 0, rawId = 0;                   // id del jugador (& 0x800bffff, el de face\real\<id>) y como viene en la clave
    uint64_t key = 0; int type = -1;              // clave de la base de datos del juego y tipo de personaje
    char name[64] = {};                           // nombre (UTF-8) o vacio
    void* node = nullptr; void* skel = nullptr;   // SceneCharacterNode y su esqueleto principal (+0x88 = restriccion + 0x10)
    uint64_t handle = 0; unsigned seq = 0; double t = 0;   // handle del nodo, orden de armado, hora
};
void CharTrackInstall(); void CharTrackPresent(); bool CharTrackOk();
int CharSlotForSkel(const void* skel);            // lugar del personaje de ese esqueleto (-1 = no se sabe); sin candado (Eval)
bool CharPlayerName(uint64_t key, char* out, size_t n);   // nombre del jugador de esa clave (base de datos del juego)
int CharPlayerAge(uint64_t key);                  // (09/11) edad del jugador (base de datos del juego; 0 = no se sabe)
bool CharGet(int slot, CharInfo& out);
int CharSnapshot(CharInfo out[kCharSlots], bool alive[kCharSlots]);   // copia de la tabla (devuelve cuantos vivos)
unsigned CharTableGen();                          // sube cada vez que cambia la tabla
bool CamCutPeek(int seen);                        // hay un corte nuevo para este consumidor (sin consumirlo)
void ZeroBuffer(ID3D11DeviceContext* c, ID3D11Buffer* b);   // pone en cero un buffer DEFAULT (cbuffer "anterior" -> sin historia)
extern std::atomic<int> g_cutUse[3];              // cortes usados: 0 SSGI, 1 GTAO, 2 medidor (exposicion)
bool AsyncShot(ID3D11Texture2D* frame, const std::wstring& path); void AsyncShotPresent(); float AsyncShotQuality(float q);
void SuperShotCam(unsigned char* camParam); void SuperShotPresent(ID3D11Texture2D* frame, bool focused); bool SuperShotBusy();   // (15/12 wa64mk) foto en 2K multicuadro con todos los efectos (supershot.cpp)   // (20/10) capturas JPEG sin frenar el juego (asyncshot.cpp)   // (20/10) volcado de las secciones del exe desempaquetado en memoria (exedump.cpp)
// (20/10) medidor de luz y luz ambiente calibrada (lightmeter.cpp): 125 = salida (x ganancia ambiente), 126 = controles
extern std::atomic<bool> g_meterHook;
ID3D11ShaderResourceView* GTAOBeforeComposition(ID3D11DeviceContext* c, int frame); ID3D11ShaderResourceView* GTAONeutralSRV(); void GTAOReloadShaders(); extern std::atomic<int> g_gtaoDraws; ID3D11ShaderResourceView* SkyVisSRV(int frame); ID3D11ShaderResourceView* SkyEnvSRV(); extern std::atomic<int> g_skyVisDraws;   // (20/10) GTAO (gtao.cpp) -> t27
ID3D11ShaderResourceView* SSGIBeforeComposition(ID3D11DeviceContext* c, int frame, bool editor = false); void SSGIReloadShaders(); void SSGIPresent(int presentNo);   // (21/10) SSGI temporal (ssgi.cpp) -> t26
void LightMeterAfterComposition(ID3D11DeviceContext* c); void LightMeterPresent(); void LightMeterReloadShaders(); std::string LightMeterSummary();   // posicion de la camara (m_eyepos del SceneCB, config.cpp, 2 cuadros de atraso)
void AutoCapturePresent(ID3D11Texture2D* frame);   // hooks.cpp
// (08/11) panel en vivo (panel.cpp): HTTP solo en 127.0.0.1 para la pagina tools\visor; camara libre y camara del juego para el panel
void PanelStart(int port); void PanelPresent(ID3D11Texture2D* frame); bool PanelTesting();   // (22/12 q6o44g) control remoto: hay valores de prueba puestos (no se guarda el ini)
// (23/12 vcc50i) archivojuego.cpp: leer una imagen de los simbolos del menu con el lector del propio juego (para el menu nuevo). 0 = bien, 1 = no existe, 2 = ruta no permitida, 3 = juego no listo, 4 = fallo
int GameFileExists(const std::string& ruta); int GameFileRead(const std::string& ruta, std::vector<unsigned char>& out); void GameFileStats(unsigned& ped, unsigned& ok, unsigned& noEsta, unsigned& fallo);
void FreeCamFaceView(float yaw, float pitch, float half, float lift); const char* GpuZoneName(int k); void GpuMeterTotals(double& frameMs, int& frames, double* zoneMs);
extern std::atomic<unsigned> g_hairOwnTotal, g_hairSimTotal;   // dibujos de la pasada propia del pelo y cuadros de la simulacion, desde el arranque
// (22/12 noche, Agustin: "haz que la depuracion sirva para arreglar lo demas y verificar el funcionamiento, pegado a la cabeza") estado del pelo para /api/datos
struct HairSimDbg { float head[3] = {}, alto = 0; unsigned frio = 0, tibio = 0, fuera = 0; int estado = 0; };   // estado: 0 apagado, 1 andando, 2 cabeza fuera de lugar (se apaga)
extern HairSimDbg g_hairSimDbg; extern std::mutex g_hairSimDbgMx;
extern std::atomic<unsigned long long> g_hairGeoPelos, g_hairGeoDibujos, g_hairGeoCeros;   // fila 640: pelos que solto el GS, dibujos medidos, dibujos con 0 pelos
void FreeCamSetPose(const float* pos, float yaw, float pitch); bool FreeCamGetPose(float* pos, float* yaw, float* pitch); bool FreeCamWrittenCam(float* pos, float* tgt, float* up, float* fov, float* asp);
void FreeCamGizmoOrbit(float dyaw, float dpitch); void FreeCamGizmoAxis(int a); void FreeCamGizmoHome(); void FreeCamOrthoSet(int on); bool FreeCamOrtho(); void FreeCamExtraSet(int on); bool FreeCamExtra(); void FreeCamExtraSwap(); void FreeCamExtraTick(); bool FreeCamExtraBFrame(); void FreeCamExtraOrbit(float dyaw, float dpitch); void FreeCamExtraZoom(float f); void FreeCamExtraPreset(int p); void MotorExtraPresent(IDXGISwapChain* sc); void* MotorExtraSRV(float* aspect);   /* (15/11 q) vista ortografica del Motor (Num 5) */   // (11/11) gizmo de camara del Motor
bool MotorGizmoPoll(); void MotorGizmoDraw(); void MotorPreCoverDraw(); void MotorGlitchCover(float a, float side); void MotorPreCoverPoll(); double MotorEditMenuSeenT(); void MotorCoverArrive(); void MotorCoverCancel(); void MotorGlitchSound(int which); void MotorCoverFlush(); ImFont* MotorFont(int i); void MenuFontsDirty(); bool MotorUiReady(); bool MotorGizmoOver(float px, float py);
void MotorGridPresent(); ID3D11ShaderResourceView* MotorGridSRV(ID3D11DeviceContext* ctx); void MotorDepthPlayerImage(void* res); void MotorDepthDiagRT(UINT n, ID3D11RenderTargetView* const* v, ID3D11DepthStencilView* d); void MotorDepthDiagClear(ID3D11DepthStencilView* d, float depth);   // (15/11) motorgrid.cpp: fondo con grilla del Motor
void FreeCamMotorTick(); float FreeCamFovNow();                                              // (15/11) freecam.cpp: camara del Motor sin modelo
// (15/11) menu propio del Motor (motorpage.cpp): estado y pedidos de la barra de iconos (motorgizmo.cpp)
// (15/11) motorscene.cpp: luces y conteo de objetos de la escena grafica del motor, para el editor del Motor
struct MotorLight { uintptr_t obj, data; int kind, scene; bool on, shadow, writable; float color[4], pos[3], range; char name[40]; };   // kind: 0 Luz, 1 Sol, 2 Local, 3 Punto, 4 Foco
struct MotorSceneInfo { int scenes, objects, models, lights; };
void MotorVistaPresent(); bool MotorVistaLive(); ID3D11ShaderResourceView* MotorGridOverlay(ID3D11DeviceContext* ctx); void MotorGridOverlayStore(ID3D11ShaderResourceView* v); ID3D11ShaderResourceView* MotorGridCompSRV(); bool MotorGridCompBound(); bool MotorGridProject(const float* w, float* u, float* v); bool MotorGridRay(float u, float v, float* o, float* dir);
// (17/11) motorjug.cpp: mover / girar al jugador del Motor y elegirle animacion (poses y festejos del juego)
struct MotorJugState { bool hooked, seen; float pos[3], yawDeg, scale; int kind, id; bool pause, mirror, fix; int animSt; float wpos[3], rootScale; bool movable; };   // movable: (17/11 05:15) solo los jugadores propios se mueven (iconos del piso, teclas)   // animSt: 0 nada pedido, 1 pedido, 2 puesto, 3 el juego no lo acepto
void MotorJugPresent(); void MotorJugGet(MotorJugState* s); void MotorJugSet(const float* p, float yawDeg, float scale); void MotorJugSetFix(bool on); void MotorJugAnim(int kind, int id, bool mirror); void MotorJugPause(bool on); void MotorJugReset();   // (16/11) motorvista.cpp: el jugador del Motor en la escena principal
// (17/11 3icxbh etapa 2) motorpj.cpp: jugadores propios del Motor (FixDemoHuman del juego). kind: 0 por id, 1 jugador base, 2 igual al del Editar;
// st: 0 libre, 1 pedido, 2 cargando, 3 listo, 4 fallo, 5 sacando
constexpr int kMotorPjMax = 32;   // (17/11 06:36) antes 8
struct MotorPjInfo { int sel; bool ticking, dead, hidden[kMotorPjMax]; int st[kMotorPjMax], kind[kMotorPjMax]; uint64_t id[kMotorPjMax]; char name[kMotorPjMax][48]; char msg[200];
    int clip[kMotorPjMax], face[kMotorPjMax]; float speed[kMotorPjMax], faceW[kMotorPjMax], curT[kMotorPjMax], lenT[kMotorPjMax]; bool paused[kMotorPjMax], blink[kMotorPjMax], clipOn[kMotorPjMax], clipBad[kMotorPjMax]; int mode[kMotorPjMax]; };
void MotorPjTick(bool on, uintptr_t impl); int MotorPjAdd(int kind, uint32_t id); void MotorPjRemove(int i); void MotorPjSelect(int i); void MotorPjShow(int i, bool on); int MotorPjSel();
bool MotorPjGet(int i, float* pos, float* yaw, float* scale); bool MotorPjWorld(int i, float* w); void MotorPjSet(int i, const float* pos, float yaw, float scale); void MotorPjInfoGet(MotorPjInfo* o);
// (17/11 06:36..06:38) duplicar, animacion y gesto por jugador (i = -1: a todos); clip -1 = parado; face -1 = cara neutra del juego
int MotorPjDup(int i); void MotorPjAnimSet(int i, int clip, float speed, bool paused); void MotorPjRestart(int i); void MotorPjSeek(int i, float t); void MotorPjModeSet(int i, int mode); void MotorPjPoseSet(int i, int bone, const float* e); bool MotorPjPoseGet(int i, int bone, float* e, int* nBones, int* nPosed, char* name, size_t nn, float* world); bool MotorClipIsProp(int c); void MotorLightSetReq(int which); int MotorLightSetGet(int* state); void MotorPjFaceSet(int i, int face, float w, bool blink);
// (17/11 23:08) EDITOR de animaciones (motorpj.cpp): huesos del jugador en el mundo, claves, agarrar mano / pie, archivo de trabajo
struct MotorEdInfo { int n; float pos[32][3]; int par[32]; int lab[32]; float ax[3][3]; float sc, curT, lenT; int nKeys; float keyT[96]; int interp; bool autoKey; int grab; };
const char* MotorBoneLabel(int lab); bool MotorEdInfoGet(int i, MotorEdInfo* o); bool MotorEdGet(int i, int bone, float* e); void MotorEdSet(int i, int bone, const float* e);
void MotorEdGrab(int i, int limb, const float* w); void MotorEdOpt(int interp, int autoKey); float MotorEdKey(int i, int op, int idx, float t);
bool MotorEdSave(int i, const wchar_t* path); bool MotorEdLoad(int i, const wchar_t* path, char* clipOut, size_t cn);
int MotorClipCount(); const char* MotorClipFile(int i); int MotorClipGroup(int i); int MotorClipGroupCount(); const char* MotorClipGroupKey(int g); int MotorClipIdle(); int MotorFaceCount(); const char* MotorFaceName(int i);
int MotorSceneLights(MotorLight* out, int max, MotorSceneInfo* info); bool MotorLightSetOn(const MotorLight& L, bool on); int MotorLightsRestore();
bool MotorLightSetColor(const MotorLight& L, const float* rgba); bool MotorLightSetShadow(const MotorLight& L, bool on); bool MotorLightSetRange(const MotorLight& L, float r); bool MotorLightSetPos(const MotorLight& L, const float* xyz); bool MotorLightCan(const MotorLight& L, int what);
int MotorCursorKind(); const char* MotorKeyLabel(double* t);   // (15/11 p) motorgizmo.cpp: cursor de redimensionar (3 <->, 4 vertical) y nombre del ultimo atajo del Motor (overlay.cpp)   // (15/11 o) motorscene.cpp: inspector editable (what 0 color, 1 sombra, 2 alcance, 3 posicion)
void MotorErr(const char* fmt, ...);   // (15/11 f) error del Motor: al registro y a un recuadro rojo en pantalla (motorgizmo.cpp)
bool MotorUiSkipGameDraw(ID3D11DeviceContext* c, uint64_t ps); int MotorViewCount(int row); const char* MotorViewName(int row, int op); int MotorViewGet(int row); void MotorViewSet(int row, int op);   // (15/11 b)
void* MenuLogoTex(float* aspect); int GameTextLang(); bool MotorUiWheel(int delta); bool MotorUiEscBusy(); bool MotorUiOn(); bool MotorUiPanel(); bool MotorUiPlayer(); void MotorUiTogglePanel(); void MotorUiTogglePlayer(); void MotorUiBack(); bool MotorUiTakeBack();                     // motorgizmo.cpp
bool CamHookLast(float* pos, float* tgt, int* id, int* frame);   // camhook.cpp: ultima camara aplicada por el CameraSystem
// (27/10 c) sombra propia de la cabeza (headshadow.cpp): atlas de sombras de alta resolucion de las cabezas mas cercanas
// (04/11 boca) mascara del interior de la boca (mouthmask.cpp): la luz de la piel no cambia la boca
bool MouthMaskOn(); ID3D11RenderTargetView* MouthMaskBegin(ID3D11RenderTargetView* rt0, ID3D11DepthStencilState* gameDSS, ID3D11PixelShader** ps, ID3D11DepthStencilState** dss);
ID3D11ShaderResourceView* MouthMaskSRV(); void MouthMaskPresent(); void MouthMaskReloadShaders();
// (14/12 q6o44g) buffer de hebras del pelo (hairtan.cpp): direccion real de cada hebra para la luz del sol (t61 de las pasadas del sol)
bool HairStrandOn(); ID3D11RenderTargetView* HairStrandBegin(ID3D11RenderTargetView* rt0, bool shell, ID3D11PixelShader** ps, ID3D11DepthStencilState** dss);
ID3D11ShaderResourceView* HairStrandSRV(); void HairStrandPresent(); void HairStrandReloadShaders(); ID3D11Buffer* HairStrandModelCB(ID3D11DeviceContext* c, UINT idxCount);   // (15/12 q6o44g) marca el pelo de un modelo con hebras reales (b13 del replay)
extern std::atomic<const char*> g_initStep; extern std::atomic<unsigned long long> g_initStepT;   // (14/12 tc7k1c) paso de enganche en curso (hooks.cpp), lo mira el vigia
bool SkinBakeOn(); void SkinBakeAddPiece(int id, const float* ps, UINT nv, const uint32_t* tri, size_t nIdx, UINT vmin, const float* uv0, const float* uv1, const float* nrm); void SkinBakeForget(int id); ID3D11ShaderResourceView* SkinBakeForDraw(int meshId, const void* tex, const void* ib, bool uv1); void SkinBakePresent(); int ExprLastMeshId();   // (14/12 tc7k1c) skinbake.cpp: grosor y curvatura horneados por cara en el juego
bool SkinOwnOn(); ID3D11ShaderResourceView* SkinOwnGet(const std::string& id); void SkinOwnReload(); bool SkinOwnZonas(const std::string& id, ID3D11ShaderResourceView* out[4]);   // (14/12 q6o44g) mapas de piel propios de una cara (fila 645)
bool SkinThkOn(); ID3D11RenderTargetView* SkinThkBegin(ID3D11RenderTargetView* rt0, int kind, ID3D11PixelShader** ps, ID3D11DepthStencilState** dss, ID3D11ShaderResourceView** map); ID3D11ShaderResourceView* SkinThkSRV(); void SkinThkPresent(); void SkinThkReload();   // (14/12 tc7k1c) skinthk.cpp
bool HairGeoOn(); bool HairGeoBegin(ID3D11DeviceContext* c); void HairGeoEnd(ID3D11DeviceContext* c); void HairGeoDrawn(ID3D11DeviceContext* c);   // (14/12 q6o44g) hebras reales desde las tarjetas (fila 640)
// (07/11) medidor de VRAM y de costo en la GPU (gpumeter.cpp)
enum { kGzSSSS, kGzGTAO, kGzSSGI, kGzLightMeter, kGzBody, kGzPitchWear, kGzGrass, kGzFaceGen, kGzCarasHd, kGzRing, kGzFrameCopy, kGzOverlay, kGzGlass, kGzHairOwn, kGzHairSim, kGzRtPrep, kGzRtTrace, kGpuZoneN };
void GpuMeterHookDevice(ID3D11Device* d); void GpuMeterPresent(); std::string GpuMeterSummary(); void GpuMeterCrashInfo(FILE* f, EXCEPTION_POINTERS* ep);
int GpuZoneBegin(ID3D11DeviceContext* c, int zone); void GpuZoneEnd(ID3D11DeviceContext* c, int idx);
// (13/11) perfil por shader (gpumeter.cpp); (13/11 v3) con cadena de marcas por contexto (listas diferidas incluidas)
struct SpCtx { int slot = -1, last = -1, gen = -1; uint64_t key = 0; };
void GpuShaderProfDraw(ID3D11DeviceContext* c, const ShaderEntry* ps, const ShaderEntry* vs, SpCtx& x); void GpuShaderProfExec(ID3D11DeviceContext* c, SpCtx& x);
void GpuShaderProfBack(ID3D11DeviceContext* c, const ShaderEntry* ps, const ShaderEntry* vs, SpCtx& x); void GpuShaderProfCS(ID3D11DeviceContext* c, const ShaderEntry* cs, SpCtx& x);
void GpuShaderProfFinish(ID3D11DeviceContext* c, SpCtx& x); void GpuShaderProfKick(); void GpuShaderProfHold(bool on); int GpuShaderProfRuns(); std::string GpuShaderProfReport();
// (13/11) rendimiento del cuadro y del equipo (perfrec.cpp): reparto del cuadro, CPU / hilos, placa en %, VRAM, RAM, disco, tirones
extern std::atomic<bool> g_perfOn; extern thread_local uint64_t t_perfCall; extern thread_local int t_perfDepth;
void PerfDrawDone(uint64_t t0, uint64_t c0, bool imm, bool draw); void PerfExecTicks(uint64_t ticks); void PerfFinishList();
struct TironTramo { const char* n; double t0; explicit TironTramo(const char* nombre); ~TironTramo(); }; void TironPresent(uint64_t entra, uint64_t antes, uint64_t despues); void MarcaInicio(); void MarcaPresent(const char* n); void MarcaSuma(const char* n, uint64_t ciclos); std::string MarcasTexto(int cuadros);   // (24/12 q6o44g) que paso en cada tiron (tiron.cpp)
void PerfPresent(IDXGISwapChain* sc, UINT sync, uint64_t tEntry, uint64_t tBefore, uint64_t tAfter);
struct PerfWin { int64_t f0 = 0, f1 = 0; double t0 = 0, t1 = 0; };
struct PerfTop { DWORD tid = 0; float pct = 0; char name[112] = {}; };
struct PerfRun {
    int frames = 0, samples = 0, stutters = 0, over50 = 0, over100 = 0, nThreads = 0; DWORD renderTid = 0;
    float frameMs = 0, fps = 0, p50 = 0, p90 = 0, p95 = 0, p99 = 0, maxMs = 0, low1Fps = 0, jitterMs = 0;
    float waitMs = 0, modPresMs = 0, modImmMs = 0, modDefMs = 0, hookImmMs = 0, hookDefMs = 0, drvImmMs = 0, drvDefMs = 0, execMs = 0, gameRtMs = 0, drawsImm = 0, drawsDef = 0, lists = 0;
    float procCpu = 0, sysCpu = 0, cores = 0, wsMB = 0, privMB = 0, sysRamPct = 0, sysRamUsedMB = 0, sysRamTotMB = 0, pfPerS = 0;
    float rdMBs = 0, rdOps = 0, wrMBs = 0, rdPeakMBs = 0, vramMB = 0, vramBudMB = 0, vramPeakMB = 0, sharedMB = 0, gpu3d = -1, gpuCopy = -1, gpu3dAll = 0;
    PerfTop top[5];
};
void PerfUse(bool on); PerfWin PerfBegin(); void PerfEnd(PerfWin& w); PerfRun PerfCompute(const PerfWin& w);
const char* PerfVerdict(const PerfRun& s, char* b, size_t n); std::string PerfHardwareText(); std::string PerfStatsText(const PerfRun& s, const char* title);
std::string PerfCsvHeader(); std::string PerfCsvRow(const char* date, const char* scene, const char* what, const PerfRun& s); void PerfAppendAll(const std::string& rows);
const char* PerfSceneName(int i); int PerfSceneCount(); bool PerfRecordActive(); const std::string& PerfRecordStatus(); void PerfRecordStart(int scene, double seconds); void PerfRecordStop();
extern std::atomic<int> g_grassLevelOff;   // (13/11) prueba automatica: bits 0..2 = no emitir el nivel 0 / 1 / 2 del pasto del mod, bit 3 = sin hojas 3D (grass.cpp)
struct GpuZoneScope { ID3D11DeviceContext* c; int i; GpuZoneScope(ID3D11DeviceContext* c_, int z) : c(c_), i(GpuZoneBegin(c_, z)) {} ~GpuZoneScope() { GpuZoneEnd(c, i); } };
// (13/11) CPU de cada gancho de dibujo (perfrec.cpp): total del gancho menos lo que tarda la llamada original (t_perfCall, la mide FX_DRAW).
// Solo cuenta el gancho de afuera: los dibujos que el mod manda desde adentro de otro gancho (pasto) quedan en el del dibujo del juego.
// draw = false: otros ganchos (SetShader, render targets, Dispatch...), sin separar el driver (cuesta casi nada)
struct PerfDrawScope { uint64_t t0 = 0, c0 = 0; bool imm = false, in = false, draw = true;
    explicit PerfDrawScope(ID3D11DeviceContext* c, bool isDraw = true) { if (g_perfOn.load(std::memory_order_relaxed)) { in = true; if (t_perfDepth++ == 0) { t0 = __rdtsc(); c0 = t_perfCall; imm = c == g_dev.imm; draw = isDraw; } } }
    ~PerfDrawScope() { if (in) { --t_perfDepth; if (t0) PerfDrawDone(t0, c0, imm, draw); } } };
void HeadStrandNote(ID3D11DeviceContext* c, UINT cnt, UINT start); bool HeadStrandKnown(ID3D11DeviceContext* c, UINT cnt, UINT start); int HeadStrandMask(); float HeadStrandMmPx(); int HairLodTanda(UINT cnt); bool HairLodSkip(ID3D11DeviceContext* c, UINT cnt, UINT start); bool HairLodSkipShadow(ID3D11DeviceContext* c, UINT cnt, UINT start);   // (22/12 q6o44g) pelo de hebras: en que cajas de sombra se repite (headshadow.cpp)
int HeadShadowCascadeProbe(ID3D11DeviceContext* c, ID3D11DepthStencilView* dsv, int kind); int HeadShadowCascadeMask(); int HeadShadowSlotCascade(int i); void HeadShadowCounts(int o[4]);   // (03/12) sombra por personaje: cascada de cada dibujo / de cada caja
// (13/12 tc7k1c) SSS en la textura de la piel (skintex.cpp)
int SkinTexPick(const std::string& id, ID3D11Buffer** cbOut, ID3D11ShaderResourceView** bOut, ID3D11ShaderResourceView** eOut); int BodyTexPick(ID3D11DeviceContext* c, UINT indexCount, ID3D11Buffer** cbOut, ID3D11ShaderResourceView** bOut, ID3D11ShaderResourceView** eOut, ID3D11ShaderResourceView** listOut); void BodyTexBones(ID3D11DeviceContext* c, bool ps); bool BodyTexBegin(ID3D11DeviceContext* c, int part); void BodyTexOnFinish(ID3D11DeviceContext* c, ID3D11CommandList* l); void BodyTexOnExecute(ID3D11DeviceContext* c, ID3D11CommandList* l); ID3D11Buffer* BodyTexNoneCB(); int BodyTexPartOf(UINT indexCount); bool SkinTexBegin(ID3D11DeviceContext* c, int slot, bool vsB); void SkinTexEnd(ID3D11DeviceContext* c); void SkinTexPresent(); void SkinTexReload();
bool FaceSelInfo(const std::string& id, float* d, float p[3], int maxAge = 20);
void FaceSelNote(ID3D11DeviceContext* c, const std::string& id);
float BodyTexMinDist(); float CharNearestZoomed(); std::string BodyTexProbeText(); std::string SkinTexProbeText(); std::string FaceDistProbeText(); std::string HeadShadowProbeText();
struct FaceHud { char id[48]; float d; float p[3]; }; int FaceDistHud(FaceHud* out, int max); int SkinTexHudSlot(const char* id, float* weight); float HeadShadowCamTurn(); int HeadShadowSlotOfNode(const void* node, int* cas);
void GpuMeterMem(double& useMB, double& budgetMB, double& peakMB); bool PruebaProbeDeep(); const char* PruebaStepLabel(); void PruebaAfterOverlay(IDXGISwapChain* sc);   // (20/12) vista Debug real
// (20/12, Agustin: "que se recalcula por segundo") contadores que solo suman (nunca se reinician): la prueba Debug los resta entre dos momentos
enum { kDcSsss, kDcGtao, kDcSsgi, kDcSunMeas, kDcSmBind, kDcSmDraw, kDcHsReplay, kDcFaceAtlas, kDcBodyAtlas, kDcBodyMeas, kDcFaceDraw, kDcFaceDrawTex, kDcBodyDraw, kDcBodyDrawTex, kDcHsBody, kDcComp, kDcN };   // (22/12 tc7k1c) kDcHsBody: repeticiones de cuerpo / ropa / botines en el atlas con sus coordenadas bien; kDcComp: composiciones
extern std::atomic<int> g_dbgTexReq; std::string DbgTexText(); extern std::atomic<int> g_dbgInvReq; std::string DbgInvText();   // (20/12) inventario de modelos de un cuadro (hooks.cpp)
   // bit 0: anotar las texturas del proximo dibujo de cara; bit 1: del cuerpo (hooks.cpp)
extern std::atomic<unsigned> g_dbgCnt[kDcN]; inline void DbgCnt(int k, unsigned n = 1) { g_dbgCnt[k].fetch_add(n, std::memory_order_relaxed); }   // (20/12) prueba Debug SSS y piel   // (19/12) anota la posicion de esta cara para medir su distancia (skintex / cejas)
int FaceHeadDists(float* out, int maxN);   // facegen.cpp: distancias "a zoom normal" de las cabezas medidas en los ultimos 20 cuadros (caras a menos de 15 cm = una), de menor a mayor; -1 = sin medidas   // facegen.cpp: ultima distancia medida (a zoom normal) y posicion de la cara
ID3D11Buffer* NamedCBGet(const std::string& name); ID3D11ShaderResourceView* NamedSRVGet(const std::string& name);   // hooks.cpp: con AddRef (nullptr si no hay)
// (19/12 kwjiz1) puente DX12, prueba 1: sombra del sol con trazado de rayos (rtshadow.cpp, filas 800 / 801)
bool RtShadowCaptureOn(); int RtShadowLayout(const void* vsCode, size_t n); struct RtTake { ID3D11GeometryShader* gs = nullptr; ID3D11GeometryShader* gsP = nullptr; ID3D11Buffer* so = nullptr; ID3D11Buffer* probe = nullptr; UINT off = 0; };
int RtShadowWant(ID3D11DeviceContext* c, uint64_t key, int cas, UINT verts, int layout, RtTake& t); void RtShadowNoteSkip(int why); void RtShadowNoteScene(ID3D11DeviceContext* c);
void RtShadowOnFinish(ID3D11DeviceContext* c, ID3D11CommandList* l); void RtShadowBeforeExec(ID3D11DeviceContext* c, ID3D11CommandList* l);   // (22/12 tc7k1c) lo capturado viaja con su lista
// (24/12 vcc50i) ropa con fisica en el atlas (filas 882 / 883)
bool HeadShadowKitWant(); bool HeadShadowKitRoom(int boxes); void HeadShadowKitOrder(int what); void HeadShadowKitNote(bool sim, int boxes); bool HeadShadowBuildScene(ID3D11DeviceContext* c); ID3D11Buffer* HeadShadowCBScene(int i);
bool HeadShadowKitKnown(ID3D11DeviceContext* c); void HeadShadowKitAdd(ID3D11DeviceContext* c); bool HeadShadowKitStill(ID3D11DeviceContext* c); void HeadShadowKitPush(D3D11_VIEWPORT& vp); void HeadShadowKitPresent();
void HeadShadowOrdRun(int bits); void HeadShadowOrdFinish(ID3D11CommandList* l, int bits); void HeadShadowOrdExec(ID3D11CommandList* l);
bool HeadShadowTwoStepVS(uint64_t h); bool HeadShadowBuildWorld(ID3D11DeviceContext* c, int cas); ID3D11Buffer* HeadShadowCBWorld(int i);
ID3D11ShaderResourceView* RtShadowBeforeSun(ID3D11DeviceContext* c); void RtShadowPresent();
// (22/12 tc7k1c) estado de los rayos para la revision y las vistas: totales que solo suman (se restan entre dos momentos)
struct RtStatus { bool on = false, tried = false, ready = false; std::string fail; unsigned frames = 0, runs = 0, empty = 0, full = 0, why[4] = {}; float ms = 0, nearPx = 0, minPx = 0, k = 0, farM = 0; int people = 0, meshes = 0; unsigned tris = 0, asked = 0, loss = 0; float got = 1, turn = 0; bool all = false, moving = false;
    bool amb = false, albedo = false; std::string ambFail; unsigned ambRuns = 0; float ambMs = 0; };   // luz de ambiente con rayos (x808)
void RtShadowGetStatus(RtStatus& s); std::string RtShadowProbeText(); ID3D11ShaderResourceView* RtShadowMaskSRV();
// (24/12 tc7k1c) el estadio en los rayos (rtestadio.cpp, filas 890 a 893)
struct EstTake { ID3D11GeometryShader* gs = nullptr; ID3D11Buffer* so = nullptr; UINT off = 0; };
bool EstadioOn(); int EstadioBind(UINT n, ID3D11RenderTargetView* const* rt, ID3D11DepthStencilView* d); void EstadioNoteSkip(int why, uint64_t vs); bool EstadioVsSkinned(const void* code, size_t n); bool EstadioPsDiscards(const void* code, size_t n);
bool EstadioWant(ID3D11DeviceContext* c, UINT verts, int layout, uint64_t vs, uint64_t ps, EstTake& t, bool holes, ID3D11ShaderResourceView* alpha); bool EstadioHolesOld(); void EstadioNoteSun(); void EstadioPresent(); std::string EstadioText(); void EstadioBindPS(ID3D11DeviceContext* c); ID3D11ShaderResourceView* EstadioSRV(int k);
float RtSunSize(); bool RtShadowSunWorld(float out[3]);   // rtshadow.cpp: hacia el sol en el mundo segun las cascadas del juego
bool StadiumShadowRedraw();            // exepatch.cpp: el motor vuelve a dibujar la sombra del estadio
ID3D11ShaderResourceView* RtShadowAmbForComp(ID3D11DeviceContext* c); ID3D11ShaderResourceView* RtShadowAmbSRV(); bool RtShadowAmbOn();
bool GrassAirRoofOn();   // (02/01) grass.cpp: la luz en el aire (335) pide la sombra del estadio de la pasada del sol
bool GrassSunPassGet(ID3D11Buffer** cb, ID3D11ShaderResourceView* srv[2]);   // grass.cpp: b10, t38 y t39 de pes_sunroof.hlsli (sombra del estadio de la pasada del sol)
// (22/12 tc7k1c) REVISION DE SISTEMAS y boton "Hace algo?" de cada tarjeta (revision.cpp)
struct RevItem { int level; std::string text; };   // 0 bien, 1 aviso, 2 prendido y no hace nada, 3 apagado
void RevisionPresent(ID3D11Texture2D* frame); void RevisionItems(std::vector<RevItem>& out); std::string RevisionText(); bool RevisionHudWanted(); void RevisionHudDraw(bool menuOpen);
ID3D11ShaderResourceView* GTAODbgSRV(); ID3D11ShaderResourceView* SSGIDbgSRV(); ID3D11ShaderResourceView* SkinTexDbgSRV(bool body);
void CardTestStart(const std::string& id, int idx = -1, int comp = 0);   // idx = -1: el interruptor de la tarjeta (o su primer ajuste); si no, ese ajuste solo
 bool CardTestActive(); bool CardTestInfo(const std::string& id, std::string& txt, int& level);
void ConfigTouch(int idx, int comp);   // config.cpp: un valor cambiado a mano que no tiene fila en el ini (se agrega al guardar)
void HeadShadowPresent(); int HeadShadowSlots(); bool HeadShadowBodyOn(); ID3D11ShaderResourceView* HeadShadowSRV(); ID3D11DepthStencilView* HeadShadowDSV();
ID3D11Buffer* HeadShadowCB(int i); void HeadShadowViewport(int i, D3D11_VIEWPORT& vp); bool HeadShadowIsGameShadow(ID3D11DepthStencilView* v); bool HeadShadowIsGameRes(ID3D11DepthStencilView* v);
bool HeadShadowIsNearCascade(ID3D11DeviceContext* c, ID3D11DepthStencilView* gameDSV, int kind); ID3D11DepthStencilView* HeadShadowBind(UINT n, ID3D11RenderTargetView* const* rt, ID3D11DepthStencilView* dsv); int HeadShadowOnClear(ID3D11DeviceContext* c, ID3D11DepthStencilView* v, float depth);
bool HeadDomActive(); ID3D11RenderTargetView* HeadDomRTV(); ID3D11BlendState* HeadDomBlend(); ID3D11ShaderResourceView* HeadDomSRV(); ID3D11ShaderResourceView* HeadShadowDepthSRV(); void HeadDomNoteDraw(); int HeadDomTakeDraws();   // (13/12) mapa de opacidad de las cejas
ID3D11GeometryShader* BrowDomGS(uint64_t vsHash); ID3D11PixelShader* BrowDomPS();   // (13/12) facegen.cpp
bool HeadHairDomActive(); ID3D11RenderTargetView* HeadHairDomRTV(); ID3D11BlendState* HeadHairDomBlend(); ID3D11Buffer* HeadHairDomCB(int i); ID3D11ShaderResourceView* HeadHairDomSRV(); void HeadHairDomNoteDraw(); int HeadHairDomTakeDraws();   // (15/12 q6o44g) mapa de opacidad de 4 capas del pelo (headshadow.cpp)
bool HairStrandIsModel(ID3D11DeviceContext* c, UINT idxCount); bool HairStrandOwnsMesh(ID3D11DeviceContext* c, UINT idxCount); ID3D11PixelShader* HairDomPS();   // (15/12 q6o44g) hairtan.cpp
bool HairOwnOn(); bool HairLodOn(); bool HairOwnArm(ID3D11DeviceContext* c, UINT cnt, UINT start, INT base, bool shell); ID3D11Buffer* HairOwnFlagCB(bool own); int HairOwnBegin(ID3D11DeviceContext* c, bool editor); bool HairOwnBind(ID3D11DeviceContext* c, int i, UINT& cnt, UINT& start, INT& base); void HairOwnEnd(ID3D11DeviceContext* c, int drawn); void HairOwnPresent();   // (20/12 q6o44g) pasada propia del pelo con hebras (hairown.cpp, fila 802)
void HeadShadowRelease(); extern std::atomic<int> g_headShadowReplays; ID3D11RasterizerState* HeadShadowNoCullRS(ID3D11RasterizerState* orig);
ID3D11Resource* NamedSRVResource(const std::string& name);   // hooks.cpp: recurso detras de un SRV guardado por regla (sin referencia)
ID3D11ShaderResourceView* SSSSBeforeComposition(ID3D11DeviceContext* c); ID3D11ShaderResourceView* SSSSSpecSRV(); void SSSSReloadShaders(); double SSSSEditorLightAge(); ID3D11ShaderResourceView* SSSSRefSRV(); ID3D11Buffer* VistaBind(ID3D11DeviceContext* c, const D3D11_VIEWPORT* vp, UINT W, UINT H); void VistaUnbind(ID3D11DeviceContext* c, ID3D11Buffer* old); void SSSSRenderSize(unsigned& w, unsigned& h); extern std::atomic<int> g_ssssDraws;   // ssss.cpp
// prueba automatica del menu (menutest.cpp)
void MenuTestPresent(IDXGISwapChain* sc, ID3D11Texture2D* frame);
void MenuTestStart(int scene = 0, bool withBypass = false); void MenuTestStop(); bool MenuTestActive(); void MenuHangStart(); bool MenuHangActive(); void MenuHangStartGroup(int tIdx, int tComp);   // (11/11) buscar el cuelgue (TDR)
int MenuTestCount(int what); float MenuTestNoise(); const std::string& MenuTestStatus();
size_t MenuTestResults(); bool MenuTestResult_(size_t i, std::string& group, std::string& section, float& diff, int& state, float& cpuMs, float& gpuMs);
float MenuTestProgress(); const std::wstring& MenuTestDir();
// (30/11 sg9jj5) PRUEBA COMPLETA (pruebacompleta.cpp): un boton recorre camaras (juego, cara, cuerpo frente / costado / espalda, lejos, pelota, pasto),
// categorias del menu apagadas / solas, vistas de depuracion y opciones del cuerpo; fotos en diagnostico\completa_<fecha>\capturas, datos en datos_para_claude
extern std::atomic<uint64_t> g_shaderOff, g_shaderHi; ID3D11PixelShader* PruebaHighlightPS();   // (30/11) prueba completa: apagar un shader del mod / pintarlo de blanco
bool PruebaWantsHead(); void PruebaPresent(IDXGISwapChain* sc, ID3D11Texture2D* frame); void PruebaStart(bool solo, unsigned camMask, bool all, int tema = -1); int PruebaTemaCount(); const char* PruebaTemaName(int i); int PruebaTemaCards(int i); void PruebaStop(); bool PruebaActive(); bool PruebaRunning();
void PruebaStopRequest();   // (08/12) cortar la prueba desde el menu (se corta en el proximo Present, sin g_cfgMutex)
void PruebaSetGameCam(bool on); bool PruebaGameCam(); void PruebaSetCamBtn(int b); int PruebaCamBtn(); const void* PruebaSubjectNode();   // (08/12) prueba por tema / Debug con la camara normal del juego
extern bool g_movTour, g_movTopic, g_movCmp;   // (23/12) partes de la prueba en movimiento
void EstudioPresent(); std::string EstudioPantalla(); std::string EstudioApretar(int botones, int ms, long long seq); void EstudioSoltarMando(); void EstudioCampo(int c); void EstudioGrabar(bool on); std::string EstudioAnotado(); bool EstudioOnline(); bool PanelPausaPedida(); double PanelUltimoPedido(); bool EstudioRplRate(float* rate); bool EstudioVueltaPend(); bool EstudioRplVuelta(bool playing, float nat, float* rate); void EstudioTiempoParar(); void EstudioTiempoFin(); std::string EstudioTiempoIr(const std::string& mover, const std::string& ir); std::string EstudioTiempo();   // (24/12) estudio.cpp: llevar el juego a una escena desde un programa aparte
std::string EstudioJuegoEstado();   // (01/01) estudio_juego.cpp
std::string EstudioEtapasEstado(); std::string EstudioEtapasFrenar(int etapa, int sub, bool pasoAPaso, double seg); std::string EstudioEtapasSeguir(); void EstudioEtapasSoltar(); std::string EstudioEtapasParte(const std::string& id, bool ver, double seg);   // (01/01) estudio_etapas.cpp
std::string EstudioEscenaEstado(); std::string EstudioEscenaArmar(unsigned local, unsigned visita, int mando, int lado, int imp, double seg, const int* dir); void EstudioEscenaSoltar(); std::string EstudioEscenaSaltar(const std::string& que); std::string EstudioEscenaEquipos(); void EstudioTelon(bool on, const std::string& texto, double seg); std::string EstudioTelonEstado(); bool EstudioTelonWanted(); void EstudioTelonDraw();   // (01/01) estudio_escena.cpp: partido directo sin menus y telon de carga
void PruebaMovRequest(int parts, const std::string& who, bool only); std::string PruebaMovState();   // (23/12) arrancarla desde el panel, sin tocar el menu (cualquier hilo)
int PruebaDebugCount(); const char* PruebaDebugName(int i); const char* PruebaDebugHelp(int i); void PruebaDebugStart(int i);   // (08/12 xkjcco) seccion Debug: cejas, sol, luz volumetrica, kit
std::string BrowProbeText(int* onOut, int* candOut, int* drawsOut, bool* measuredOut);   // facegen.cpp (08/12 xkjcco): estado de la eleccion de cejas con hebras del ultimo cuadro
struct SunProbe { bool ok = false; int frame = -1; double t = 0; float w[3] = {}, k[3] = {}, alt = 0, az = 0, skyAlt = 0, skyAz = 0, dev = 0, cam = 0, col[4] = {}, ex[4] = {}; uint32_t mask = 0; };
extern SunProbe g_sunProbe;   // hooks.cpp (08/12 xkjcco): el sol medido en el ultimo cuadro (lo mismo que el registro del sol, sin escribir archivo)
const std::string& PruebaStatus(); float PruebaProgress(); int PruebaCamCount(); const char* PruebaCamName(int i); void PruebaCamGo(int i);
void PruebaFotoNow(); void PruebaFotoPresent(ID3D11Texture2D* frame); const std::string& PruebaFotoMsg();
std::vector<std::string> PruebaCats(); void PruebaIsolate(const std::string& cat, int mode); int PruebaIsolateMode(); const std::string& PruebaIsolateName();
std::string DiagReportText();   // (08/11) la revision automatica del menu en texto (overlay.cpp; toma g_cfgMutex)
// (08/11) vistas de depuracion (config.cpp): nunca se guardan prendidas ni arrancan prendidas (como la camara libre);
// "Apagar todo el debug" las vuelve a su valor normal. views = valores que la prueba automatica fotografia uno por uno
struct DebugParam { int idx, comp; float minOn, safe; const char* name; const char* section; const float* views; int nViews; };
int DebugParamCount(); const DebugParam& DebugParamAt(int i); const DebugParam* FindDebugParam(int idx, int comp);
bool DebugIsOn(const DebugParam& d, float v); int DebugActiveCount(); void DebugAllOff();   // con g_cfgMutex tomado
// (11/11 3icxbh) Motor en tiempo real (motorlink.cpp): memoria compartida con el modulo de Sider + vista en alambre (y429)
extern std::atomic<bool> g_motorWire; void MotorLinkPresent(); bool MotorWireBegin(ID3D11DeviceContext* c, ID3D11RasterizerState** prev, uint64_t seed); extern std::atomic<bool> g_motorWireCol; void MotorWireEnd(ID3D11DeviceContext* c, ID3D11RasterizerState* prev);
LRESULT OverlayWndProc(HWND, UINT, WPARAM, LPARAM, bool& handled);
// (24/10) vidrio de los menus del juego, estilo Liquid Glass (glass.cpp): GS + PS propios para los dibujos del menu (55a003da),
// copia desenfocada del fondo antes de los paneles; 189..192 opciones. v2 (24/10 c): el GS decide por triangulo, sin buffer
struct GlassScope { bool on = false; ID3D11PixelShader* ps = nullptr; ID3D11ShaderResourceView* srv[2] = {}; ID3D11ShaderResourceView* t120 = nullptr; ID3D11SamplerState* samp = nullptr; ID3D11Buffer* cb = nullptr;
                    ID3D11ShaderResourceView* gsT8 = nullptr; ID3D11ShaderResourceView* gsT21 = nullptr; ID3D11ShaderResourceView* gsT120 = nullptr; ID3D11SamplerState* gsS0 = nullptr; };
bool GlassBeforeDraw(ID3D11DeviceContext* c, uint64_t ps, uint64_t vs, UINT verts, GlassScope& g);
void GlassAfterDraw(ID3D11DeviceContext* c, GlassScope& g);
bool UiHideShouldSkip(ID3D11DeviceContext* c, uint64_t ps);
void EditorBgNoteComposition(); void EditorBgPresent(); ID3D11ShaderResourceView* EditorBgFor(ID3D11DeviceContext* c, uint64_t ps, ID3D11PixelShader** edgePS);   // (08/11 qk2yxa) x424: fondo del visor del editor (glass.cpp)   // (08/11 e) x392: menus del juego ocultos (glass.cpp)
extern std::atomic<int> g_uiHidden;
void GlassPresent(); void GlassReloadShaders();
extern std::atomic<int> g_glassDraws, g_glassSnaps;
// (24/10 c) aro y punto blanco del musculo elegido como capa de interfaz (ring.cpp): variante de la piel que junta las marcas
// en u5 y un dibujo extra encima de la imagen del jugador del menu Fisico
struct RingScope { bool on = false, overlay = false, face = false; ID3D11UnorderedAccessView* uav = nullptr; ID3D11PixelShader* prevPS = nullptr; ID3D11PixelShader* oPS = nullptr; ID3D11BlendState* oBS = nullptr; float oBF[4] = {}; UINT oSM = 0;
                   ID3D11DepthStencilState* oDSS = nullptr; UINT oRef = 0; ID3D11ShaderResourceView* oT20 = nullptr; ID3D11ShaderResourceView* oT120 = nullptr; };
bool RingBeforeDraw(ID3D11DeviceContext* c, uint64_t ps, uint64_t vs, RingScope& r);
void RingAfterDraw(ID3D11DeviceContext* c, RingScope& r);
void RingFaceBind(ID3D11DeviceContext* c, RingScope& r);   // (24/10 e) u7 para la medicion de la cara, despues de las cejas
void RingOverlayBegin(ID3D11DeviceContext* c, RingScope& r);
void RingOverlayEnd(ID3D11DeviceContext* c, RingScope& r);
void RingReloadShaders();
void RingPresent(IDXGISwapChain* sc);               // (24/10 e) el aro sobre la imagen final, con las marcas de este cuadro
ID3D11ShaderResourceView* HandDataFor(uint64_t vsHash, UINT indexCount, UINT start, INT base);   // (25/10) manos.cpp: datos por vertice de la mano (t126 del VS)
ID3D11ShaderResourceView* LimbDataFor(uint64_t vsHash, UINT indexCount, UINT start, INT base, bool* isArm);   // (26/10, v12.7) manos.cpp: brazos y piernas (t126 del VS)
ID3D11ShaderResourceView* VeinTextureLeg();   // (19/12 vcc50i) manos.cpp: venas de la pierna nueva (t29 del PS, solo dibujos de pierna)
ID3D11ShaderResourceView* VeinTexture();   // (26/10, v12.7) manos.cpp: venas de brazos y manos (t29 del PS)
ID3D11ShaderResourceView* ArmAnatTexture(int which);   // (02/11) grupos musculares del brazo: 0 = pendientes (t26), 1 = cavidad (t30), 2 = grupo por texel (t36)
// (27/10) brazos.cpp: brazos, manos y muslos de TorsoBody para las caras reales (la cara trae arm_bsm / thigh_bsm de 2048):
// textura de TorsoBody del tono del jugador para t0 del PS en ese dibujo (nullptr = dejar la del juego); Present lee las huellas
ID3D11ShaderResourceView* ArmsTextureFor(ID3D11DeviceContext* c, uint64_t vsHash, UINT indexCount);
int ArmsModTextureKind(ID3D11ShaderResourceView* v);   // (03/11) 0 = no es del mod; 1 arm, 2 thigh, 3 torso, 4 referencia
void ArmsPresent();
int CharSkinToneFor(uint32_t id);   // (27/10) tono 1..6 de PES21FX\tonos_piel.txt (0 = no esta), fila 324
ID3D11ShaderResourceView* ArmsTorsoForArm();   // (16/11) torso_N para t46 del PS de la piel en los brazos de cara real (x327 = 2)
ID3D11ShaderResourceView* ArmsTorsoTextureForFace();   // (27/10) torso_N para t29 de los PS de la cara (cuello, pes_collar.hlsli, fila 322)
void ArmsStats(unsigned* swaps, unsigned* unknown);
ID3D11ShaderResourceView* VariantDataFor(uint64_t vsHash, UINT indexCount, bool* torso);   // (26/10) manos.cpp: variantes del torso / brazos (t127 del VS)
bool VariantTextures(ID3D11ShaderResourceView* out[3]);   // (26/10) manos.cpp: mapas del torso (t16 robusto, t17 atletico, t18 estrias del PS)
ID3D11ShaderResourceView* SpineTextureFor(uint64_t vsHash, UINT indexCount);   // (26/10) manos.cpp: columna marcada (t19 del PS de la piel, x288)
ID3D11ShaderResourceView* BaseTextureFor(uint64_t vsHash, UINT indexCount);    // (26/10 b) manos.cpp: base esculpida (t20 del PS de la piel, x289)
bool SkinTexturesFor(uint64_t vsHash, UINT indexCount, ID3D11ShaderResourceView* out[2]);   // (26/10 b) manos.cpp: piel real (t21 / t24, x293)
ID3D11ShaderResourceView* PelvisAlbedoFor(uint64_t vsHash, UINT indexCount);   // (26/10 c) manos.cpp: pelvis sin short (t23 del PS de la piel)
bool PelvisDetailFor(uint64_t vsHash, UINT indexCount, ID3D11ShaderResourceView* out[2]);   // (26/10 d) manos.cpp: detalle de piel de la pelvis (t34 / t35)
bool TiltTexturesFor(uint64_t vsHash, UINT indexCount, ID3D11ShaderResourceView* out[3]);   // (26/10 d) manos.cpp: tope del relieve (t31..t33, x307)
float MuscleVariantT(uint32_t id, bool* own);   // (26/10) musculo.cpp: variante del jugador (-1 robusto .. 1 atletico; propia o la general)
extern std::atomic<bool> g_menuOpen;
extern std::atomic<bool> g_blockGamePad;    // (14/11) keyblock.cpp: el juego no ve el mando (XInput / DirectInput) mientras esta prendido
extern std::atomic<bool> g_shareMask;       // (14/11 n) keyblock.cpp: en la repeticion el juego no ve SHARE mantenido (es de la camara libre); el toque corto le llega igual
extern std::atomic<bool> g_blockGameKeys;   // (31/10) keyblock.cpp: el juego no ve el teclado mientras esta prendido
void MotorVistaHideEditor(bool on); bool MotorVistaEditorHidden(); void* FreeCamLastCamPtr();      // (17/11 07:47) motorvista.cpp: el jugador del Editar fuera de la escena principal
bool MotorUiChar(unsigned c);      // (17/11) motorgizmo.cpp: letras para el buscador de clips del Motor (true = las tomo)
extern std::atomic<bool> g_menuTyping;      // (31/10) overlay.cpp: hay un campo de texto del menu activo (la camara libre no lee W A S D)
void KeyBlockInstall();
void KeyInjectSet(float lx, float ly, float rx, float ry, int dirs, int btn = 0);   // (20/12) keyblock.cpp: la prueba Debug mueve la camara del juego (analogicos -1..1, dirs 1 arriba 2 abajo 4 izq 8 der)
void KeyInjectOff();
// (11/11 3icxbh) mouse en los menus nativos del juego (menumouse.cpp): ganchos en el primer Present; la rueda llega por la ventana; cursor para overlay.cpp
void MotorPagePresent();   // (11/11) motorpage.cpp: filas nativas del Motor en el estudio 3D
void MotorPageSeen(void* win); bool MotorPageActive(); bool MotorPageIs(void* win); bool MotorPageDrag(void* win, float mx, float my, bool down, bool edge, float tx, float ty, float tw);   // el estudio del Motor esta abierto (lo confirma menumouse.cpp en cada cuadro)
void MenuMousePresent(); void MenuMouseWheel(int delta); bool MenuMouseCursor(float* x, float* y); bool MenuMouseOverRow(); bool MenuExitButton(float* x, float* y, float* w, float* h, int* state); bool MenuViewCamAdjust(unsigned char* cam, unsigned char* save); bool MenuViewCamMoving(); bool MenuViewCamLive(); bool MenuViewCamOrtho(); void MenuViewCamOrthoButton(float x0, float y0, float x1, float y1); void ZoomIconNote(int dir); bool ZoomIconGet(float* age, int* dir); bool MenuViewCamHint(); bool MenuViewCamPulse(float* x, float* y, float* age, int* kind); bool MenuViewCamCenter(float* x, float* y); bool MenuViewCamDragging(); bool MenuViewCamWantsHead(); void MenuViewCamTest(bool on, float yaw, float pitch, float zoom, int zone); HWND OverlayHwnd(); bool MotorPanelOpen();
extern std::atomic<int> g_replacedCount, g_failedCount;
extern std::vector<std::string> g_compileErrors;
extern std::mutex g_errMutex;

} // namespace fx
