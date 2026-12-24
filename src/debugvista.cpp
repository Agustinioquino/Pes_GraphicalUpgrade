// PES21 FX (14/12, hilo tc7k1c) - VISTAS DE DIAGNOSTICO CON TEXTO.
//
// Pedido de Agustin (14/12 08:58): "las vistas debug deberian ser extensas, informativas con texto, mostrar bien lo que deberia mostrar";
// (09:04) "para cada vista de categoria deberias incluir una vista extra por categoria mostrando el porcentaje de uso de cada efecto en
// pantalla"; (08:59) "las expresiones en debug deberian probar cada expresion, los huesos, los movimientos, los limites, parpados, etc" /
// "con textos".
//
// Que hace (solo dibuja en la capa de ImGui y lee una copia del cuadro; no toca shaders, modelos ni texturas):
//  * Con cualquier vista de depuracion prendida (kDebugParams de config.cpp) dibuja un cartel con: el nombre de la vista, que muestra, la
//    LEYENDA (un cuadrito del color y que significa) y los NUMEROS DEL CUADRO que le tocan (sol, mapa de sombras y cascadas, por que no se
//    mide el grosor de la piel, fuerza del rebote...).
//  * PORCENTAJES: cada ~20 cuadros copia la imagen del juego (la de antes del menu) a una textura de lectura, toma una grilla de 192 x 108
//    puntos y cuenta cuantos caen en cada color de la leyenda (por tono, saturacion y brillo: la curva de color del post cambia un poco los
//    colores, por eso es aproximado). Al lado de cada renglon de la leyenda sale el % de la pantalla.
//  * EXPRESIONES (z641 = 1, o la prueba "Debug: expresiones" corriendo): tabla de los huesos de la cara del personaje mas cercano a la
//    camara: cuanto lo mueve EL JUEGO respecto del reposo (mm y grados, en el espacio de la cabeza), cuanto le SUMA EL MOD, el tope que
//    aplica el mod (filas 421 / 422 con "control total"; 40 grados y 2 cm con el blindaje) y cuales estan AL TOPE. La misma cuenta va a
//    sonda.csv en la prueba (DebugVistaExprHeader / DebugVistaExprRow).
#include "core.h"
#include <imgui.h>
#include <cmath>
#include <cstring>
#include <cstdio>
#include <cstdarg>
#include <algorithm>
#include <string>
#include <vector>
#include <initializer_list>

// (espacio global, fuera de fx: config.cpp)
extern std::atomic<unsigned> g_camSeq; extern std::atomic<float> g_camPV[16]; extern std::atomic<double> g_camT;   // config.cpp CamaraFrame
namespace fx {

const char* ExprBoneName(int d);   // exprbones.cpp
bool PruebaProbeIsExpr(); const void* PruebaSubjectNode();          // pruebacompleta.cpp
bool PitchBallPosFresh(float out[3], double maxGameAge);   // pitchwear.cpp
void GpuMeterTotals(double& frameMs, int& frames, double* zoneMs);   // gpumeter.cpp

namespace {
// ---------------------------------------------------------------- tablas de las vistas
// color = 0xRRGGBB tal como lo escribe el shader (lineal); -1 = renglon solo de texto; kGrayAny = cualquier gris (la "arcilla")
constexpr int kGrayAny = -2;
struct Key { int col; const char* txt; };
// (15/12 tc7k1c, Agustin: "las vistas debugs te tienen que servir a vs con texto en pantalla informacion lo que te sirva por completo", "las
// texturas que se cargan", "las partes del codigo", "el shadder") src = que shader pinta la vista, que bloque del codigo y que texturas lee.
// Las que no lo traen toman el de su fila (SrcFor)
struct View { int idx, comp, val; const char* title; const char* what; Key k[10]; const char* src; };
constexpr int C(int r, int g, int b) { return (r << 16) | (g << 8) | b; }
static const View kViews[] = {
    { 12, 3, 2, "Solo el rebote de luz (SSGI)", "La luz que rebota de una superficie a otra, sola y multiplicada por 10. El color es el de la luz rebotada (pasto = verdoso, camiseta = su color).",
        { { C(13, 13, 13), "gris oscuro parejo = sin rebote (fuera de alcance, cielo o rebote apagado)" }, { -1, "mas claro = mas luz rebotada" } } },
    { 12, 3, 3, "Sol y grosor de la piel", "Sobre la piel, el grosor que el mod midio para la luz que la atraviesa. El resto, en gris segun la luz. Arriba, la brujula del sol.",
        { { C(26, 51, 242), "azul = 0 a 1 cm (muy fina: oreja, aleta de la nariz)" }, { C(26, 217, 242), "celeste = 2 cm" }, { C(38, 230, 51), "verde = 4 cm" }, { C(255, 235, 38), "amarillo = 6 cm" },
          { C(242, 31, 26), "rojo = 8 cm o mas (gruesa: no pasa luz)" }, { C(255, 0, 255), "magenta = piel SIN medir (motivo abajo)" }, { C(255, 128, 0), "naranja = piel iluminada por una pasada sin mapa de sombras" },
          { C(0, 255, 255), "cian = marcada como piel pero con el SSS apagado" }, { kGrayAny, "gris = no es piel" }, { -1, "linea oscura = cada 1 cm de grosor" } } },
    { 12, 3, 4, "Sombras de contacto", "Donde el mod agrega sombra de contacto (rendijas, cuello de la camiseta, dedos, botin contra el pasto).",
        { { C(255, 10, 10), "rojo = sombra de contacto (mas rojo = mas oscura)" }, { kGrayAny, "gris = sin sombra de contacto (el brillo es la luz que recibe)" } } },
    // (15/12 tc7k1c) las 5 vistas de la sombra de contacto v4 (x526 = 3..7, pes_contact3.hlsli PESContactDbgColor); antes no se veian en la imagen final
    { 526, 0, 3, "Contacto: cuanto oscurece", "La sombra de contacto de los personajes (v4): cuanto oscurece cada punto.",
        { { C(255, 0, 0), "rojo = sombra de contacto (mas rojo = mas oscura)" }, { kGrayAny, "gris = sin sombra de contacto (el brillo es la luz que recibe)" } } },
    { 526, 0, 4, "Contacto: que la proyecta", "Que material tapa la luz en cada punto con sombra de contacto.",
        { { C(255, 115, 153), "rosa = piel" }, { C(255, 230, 26), "amarillo = pelo" }, { C(38, 89, 255), "azul = tela" }, { C(51, 255, 51), "verde = otro (pelota, botin)" }, { kGrayAny, "oscuro = sin sombra de contacto" } } },
    { 526, 0, 5, "Contacto: distancia al que la proyecta", "A que distancia esta lo que tapa la luz.",
        { { C(0, 51, 255), "azul = pegado (0 cm)" }, { C(0, 255, 0), "verde = 10 cm" }, { C(255, 255, 0), "amarillo = 20 cm" }, { C(255, 0, 0), "rojo = 30 cm o mas" }, { kGrayAny, "oscuro = sin sombra de contacto" } } },
    { 526, 0, 6, "Contacto: regla de cada punto", "Que regla usa cada punto que recibe la sombra.",
        { { C(255, 115, 153), "rosa = piel" }, { C(38, 89, 255), "azul = tela" }, { C(128, 128, 128), "gris = otra parte del personaje" }, { C(51, 255, 51), "verde = pasto / resto (v3)" },
          { C(255, 0, 255), "magenta = el rayo mide menos de 1 px (lejos: no hace nada)" }, { C(0, 0, 0), "negro = no corrio (a la sombra o sin sol)" } } },
    { 526, 0, 7, "Contacto: largo del rayo en pantalla", "Cuantos pixeles de pantalla mide el rayo de la sombra de contacto (cuanto detalle puede ver).", { { -1, "negro = 0 px, blanco = 128 px o mas" } } },
    { 12, 3, 5, "Nubes (ejes y opacidad)", "Los ejes del cielo y cuanta nube hay en cada direccion.", { { -1, "se ve sobre el cielo" } } },
    { 12, 3, 6, "Cascadas del sol", "Que cascada del mapa de sombras usa cada pixel. Cada cascada cubre mas metros con menos detalle.",
        { { C(255, 38, 38), "rojo = cascada 1 (cerca, la mas fina)" }, { C(38, 255, 38), "verde = cascada 2 (media)" }, { C(51, 102, 255), "azul = cascada 3 (lejos)" }, { C(77, 77, 77), "gris = fuera del mapa de sombras" },
          { -1, "mas oscuro = en sombra" }, { -1, "rejilla blanca = borde de cada texel (sale cuando un texel mide 3 px o mas)" } } },
    { 12, 3, 7, "Solo la sombra del sol (con penumbra)", "La sombra del sol ya filtrada, sin texturas. El ancho de la franja naranja / amarilla es el borde real de la sombra.",
        { { C(255, 255, 255), "blanco = al sol" }, { C(8, 13, 56), "azul oscuro = sombra entera" }, { C(255, 64, 0), "naranja = penumbra, casi sombra" }, { C(255, 242, 64), "amarillo = penumbra, casi sol" },
          { -1, "rejilla celeste = texeles del mapa (si se ve, el borde sale en escalones)" } } },
    { 12, 3, 8, "Angulo del sol sobre cada superficie", "Cuanto mira cada superficie al sol. Sirve para ver si la luz viene de donde tiene que venir.",
        { { C(255, 255, 235), "blanco = de frente al sol (0 grados)" }, { C(255, 115, 13), "naranja = rasante (90 grados)" }, { C(140, 51, 191), "violeta = apenas de espaldas" }, { C(10, 13, 77), "azul oscuro = de espaldas al sol" },
          { -1, "linea negra = terminador (donde empieza la sombra propia)" }, { -1, "lineas finas = cada 15 grados; mas oscuro = sombra proyectada" } } },
    { 12, 3, 9, "Luz que cruza la piel", "Solo la luz del sol que atraviesa la piel (orejas, nariz, dedos a contraluz). El resto, gris oscuro.",
        { { C(255, 140, 60), "claro / anaranjado = luz que cruza" }, { kGrayAny, "gris oscuro = sin luz que cruce" } } },
    { 12, 3, 10, "Luz del sol sin texturas", "La luz directa del sol tal como llega a cada pixel (con su color, la sombra y el SSS), sin albedo ni oclusion.", { { -1, "mas claro = mas luz" } } },
    { 12, 3, 11, "Solo la luz volumetrica", "Los rayos y la bruma iluminada por el sol, solos.", { { -1, "negro = sin luz volumetrica" } } },
    { 12, 3, 12, "COBERTURA: sombras", "Colores planos para contar que parte de la pantalla ocupa cada tipo de sombra.",
        { { C(242, 20, 20), "rojo = sombra de contacto" }, { C(140, 51, 204), "violeta = de espaldas al sol (sombra propia)" }, { C(13, 31, 153), "azul = sombra proyectada entera" },
          { C(255, 224, 26), "amarillo = penumbra" }, { C(235, 235, 235), "blanco = al sol" }, { C(82, 82, 82), "gris = fuera del mapa de sombras" } } },
    { 12, 3, 13, "COBERTURA: piel", "Colores planos para contar que parte de la pantalla es piel y como la trata el SSS.",
        { { C(38, 217, 51), "verde = piel con el grosor medido" }, { C(255, 128, 0), "naranja = piel medida que ademas cruza luz del sol" }, { C(242, 0, 242), "magenta = piel sin medir" },
          { C(0, 230, 242), "cian = piel con el SSS apagado" }, { C(56, 56, 56), "gris = no es piel" } } },
    { 12, 3, 14, "Rayos RTX contra el mapa del juego", "Quien hace cada sombra del sol: los rayos o el mapa de sombras del juego (con la sombra por personaje ya sumada). Sirve para ver si los rayos agregan algo y si las dos sombras caen en el mismo lugar.",
        { { C(255, 20, 13), "rojo = solo los rayos (lo que agregan)" }, { C(26, 64, 255), "azul = solo el mapa del juego" }, { C(8, 8, 8), "casi negro = los dos coinciden" }, { C(115, 38, 140), "violeta = los rayos no llegaron a esta imagen (apagados o sin mascara)" },
          { kGrayAny, "gris = al sol, o de espaldas al sol (mas oscuro)" }, { -1, "un borde rojo de un lado y azul del otro = las dos sombras estan corridas" }, { -1, "todo azul y nada negro = los rayos no estan trazando" } } },
    { 12, 3, 15, "Luz de ambiente con rayos", "Lo que suman los rayos a la luz de ambiente (x808): cuanto tapan los cuerpos cercanos y que luz del sol rebota en ellos. La luz del cielo y del estadio no esta aca.",
        { { kGrayAny, "gris = nada lo tapa" }, { C(8, 26, 153), "azul = lo tapa un cuerpo (mas azul = mas tapado)" }, { -1, "naranja o verde = sol que rebota en la ropa, la piel o el pasto de al lado (3 veces mas fuerte que en la imagen)" }, { C(77, 26, 97), "violeta = los rayos no corrieron (apagados, camara abierta o interior de la boca)" },
          { -1, "manchas que se mueven solas = error; tiene que quedar quieto con la camara quieta" } } },
    { 802, 3, 1, "Pelo: que dibuja la pasada propia", "En magenta las hebras que dibuja la pasada propia del pelo (x802).", { { C(255, 0, 255), "magenta = lo dibuja la pasada propia" }, { -1, "pelo sin magenta = lo dibuja el juego" } } },
    { 802, 3, 2, "Pelo: luz del juego", "La luz difusa que el juego dejo en cada pixel del pelo, sin el color.", { { -1, "si tiene un color raro (celeste, verde), esa luz no sirve para el pelo" } } },
    { 802, 3, 3, "Pelo: brillo del juego", "El brillo que el juego dejo en cada pixel del pelo.", { { -1, "mas claro = mas brillo" } } },
    { 802, 3, 4, "Pelo: color de la hebra", "El color del pelo sin luz.", { { -1, "tiene que ser el castano del jugador, sin gris ni blanco" } } },
    { 802, 3, 5, "Pelo: color por la luz del juego", "El color de la hebra con la luz difusa del juego.", { { -1, "comparar con la imagen con la pasada apagada (x802 = 0)" } } },
    { 802, 3, 6, "Pelo: luz propia sola", "Lo que calcula la pasada propia, antes de la bruma del estadio.", { { -1, "gris o blanco aca = la cuenta propia da luz de mas" } } },
    { 800, 2, 1, "Rayos RTX: solo su sombra", "La imagen normal con la sombra del sol de los rayos y sin el mapa de sombras del juego: el estadio y los jugadores lejanos quedan sin sombra, los jugadores cercanos la tienen que tener completa.",
        { { -1, "un jugador cercano sin sombra = no entro en los rayos (mirar abajo cuantos entran)" } } },
    { 12, 3, -3, "Resolucion de sombras: pixeles por texel", "Cuantos pixeles de pantalla ocupa cada texel del mapa de sombras. Mas de 3 px = el borde de la sombra sale en escalones.",
        { { C(38, 217, 51), "verde = 1 px o menos (nitido)" }, { C(255, 235, 38), "amarillo = 2 px" }, { C(255, 128, 13), "naranja = 4 px" }, { C(230, 20, 20), "rojo = 8 px o mas (serrucho)" },
          { C(77, 77, 77), "gris = fuera del mapa" }, { -1, "rejilla negra = borde de cada texel; mas oscuro = en sombra" } } },
    { 615, 0, 1, "Luz real: oclusion final", "Lo que multiplica la luz difusa de cada pixel en la composicion.", { { -1, "blanco = sin oclusion, negro = tapado del todo" } } },
    { 615, 0, 2, "Luz real: ambiente o sol", "Que parte de la luz del pixel es de ambiente.", { { -1, "blanco = todo ambiente, negro = todo sol" } } },
    { 615, 0, 3, "Luz real: oclusion de entrada", "GTAO x oclusion del motor x capsulas, antes de los retoques.", { { -1, "blanco = sin oclusion" } } },
    { 615, 0, 4, "Luz real: oclusion del juego", "El pase de oclusion del motor, solo.", { { -1, "blanco = sin oclusion" } } },
    { 615, 0, 5, "Luz real: GTAO sola", "La oclusion del mod (GTAO), sola.", { { -1, "blanco = sin oclusion" } } },
    { 615, 0, 6, "Luz real: capsulas de los jugadores", "La sombra blanda de cada jugador sobre lo que tiene cerca.", { { -1, "blanco = sin sombra de capsulas" } } },
    { 615, 0, 7, "Luz real: micro sombras", "La sombra del relieve fino (poros, pliegues, costuras).", { { -1, "blanco = sin micro sombra; gris = oscurece" } } },
    { 615, 0, 8, "Luz real: oclusion del brillo", "Lo que multiplica el brillo especular.", { { -1, "blanco = sin oclusion" } } },
    { 615, 0, 9, "COBERTURA: materiales", "Que material es cada pixel (colores planos, con algo de forma).",
        { { C(242, 153, 128), "rosa = piel" }, { C(217, 13, 13), "rojo = boca" }, { C(255, 255, 255), "blanco = ojo" }, { C(115, 71, 31), "marron = pelo" }, { C(89, 102, 140), "gris azulado = tela y resto del jugador" },
          { C(38, 153, 38), "verde = pasto" }, { C(230, 204, 51), "amarillo = material tipo 1" }, { C(51, 191, 230), "celeste = material tipo 2" }, { C(179, 51, 204), "violeta = otros" } } },
    { 615, 0, 10, "Luz real: sombra del sol que llega", "La mascara de sombra del juego que recibe la composicion.", { { -1, "blanco = al sol, negro = sombra" } } },
    { 615, 0, 11, "Luz real: luz difusa sin texturas", "Toda la luz difusa (sol + ambiente + rebote) por la oclusion, sin albedo.", { { -1, "mas claro = mas luz" } } },
    { 615, 0, 12, "Luz real: brillo solo", "Solo el brillo especular.", { { -1, "negro = sin brillo" } } },
    { 615, 0, 13, "Sombra del juego contra la del mapa", "Compara la mascara de sombra del juego con el mapa de sombras del sol. Donde no coinciden, una sombra queda corrida.",
        { { C(242, 26, 26), "rojo = el juego da sombra y el mapa dice sol" }, { C(26, 77, 242), "azul = el mapa da sombra y el juego dice sol" }, { kGrayAny, "gris = coinciden (claro al sol, oscuro en sombra)" } } },
    { 614, 0, 1, "Sombra por personaje", "Que camino toma cada pixel para la sombra por personaje.",
        { { -1, "damero chico = usa el atlas (rayas diagonales: manda el oclusor lejano)" }, { -1, "rayas verticales = esta en una caja pero no entra en el atlas" }, { -1, "rayas horizontales = el cuadro del atlas esta vacio" },
          { -1, "franjas de 25 cm = fuera de todas las cajas" } } },
    { 641, 0, 1, "Ojos: pupila e iris", "Sobre el ojo: donde quedan la pupila (la reactiva de verdad) y el iris.",
        { { C(255, 0, 0), "rojo = la pupila que se ve" }, { C(0, 255, 0), "verde = iris (aros cada cuarto del radio)" }, { C(0, 0, 255), "azul = blanco del ojo" }, { -1, "linea blanca = borde del iris" },
          { -1, "si la pupila no cambia entre sol y sombra, mirar la vista 'luz de cada ojo'" } } },
    { 641, 0, 2, "Ojos: luz de cada ojo", "Sobre el ojo, tres datos en los tres canales del color.",
        { { -1, "rojo = luz de la escena que la DLL le pasa al ojo (x93)" }, { -1, "verde = cuanto se marca el detalle del iris" }, { -1, "azul = cuanto mira ese ojo hacia la luz" } } },
    { 641, 0, 3, "Ojos: sombra del parpado de arriba", "La sombra que el parpado de arriba echa sobre el ojo, multiplicada por 4.",
        { { C(255, 255, 255), "blanco = sin sombra" }, { C(255, 0, 0), "rojo = sombra del parpado" }, { -1, "con 'Ojos realistas' (w90) apagado queda todo blanco: ese bloque no corre" } } },
    { 641, 1, 1, "Pelo con hebras: direccion de cada hebra", "El color es la direccion de la hebra en pantalla.", { { -1, "sin color = pelo sin hebras medidas" } } },
    { 641, 1, 2, "Pelo con hebras: pigmento y hebra", "Rojo = pigmento, verde = numero de hebra.", { { -1, "negro = pelo sin hebras medidas" } } },
    { 641, 1, 3, "Pelo con hebras: solo la luz de fibras", "Solo la luz que agrega el modelo de fibras.", { { -1, "negro = sin luz de fibras" } } },
    // (15/12 tc7k1c) pasto: la sombra entre hojas y la luz en las puntas (fila 647), tal como las usa la composicion
    { 615, 0, 14, "Pasto: sombra entre las hojas", "La sombra de contacto que una hoja le hace a la de al lado, siguiendo al sol (w647 / y513). Solo sobre el pasto y de dia.",
        { { C(255, 255, 255), "blanco = la hoja ve el sol" }, { C(230, 26, 26), "rojo = tapada por otra hoja (sombra entre hojas)" }, { C(64, 64, 64), "gris = no es pasto al sol (o efecto apagado)" }, { -1, "mas apagado = el efecto pesa menos (lejos de la camara)" } },
        "Shader 619b86cb5691cdce (composicion), bloque 'sombra de contacto entre hojas' (PESGrassContact, 6 pasos hacia el sol). Lee: t11 profundidad, t0 normal, t14 sombra del sol. Filas 647, 513, 111." },
    { 615, 0, 15, "Pasto: luz en las puntas", "Cuanta luz gana la punta de cada hoja y cuanta pierde el fondo (fila 647).",
        { { C(255, 60, 30), "rojo / amarillo = punta que gana luz" }, { C(30, 60, 255), "azul = fondo de la mata que pierde luz" }, { C(30, 128, 30), "verde = sin cambio" }, { C(64, 64, 64), "gris = no es pasto al sol" } },
        "Shader 619b86cb5691cdce (composicion), bloque 'Luz en las puntas' (fila 647: x apaga, y fuerza, z dorado). Lee: t0 normal y translucidez de la hoja, t9 luz difusa. Filas 647, 114, 111." },
    // (15/12 tc7k1c, Agustin: "para el sss tambien mas informacion debug real") estas tres las escribe la pasada del SSS con SUS valores
    { 615, 0, 16, "SSS: alcance por zona", "Sobre la piel, cuanto mas ancho o mas angosto difunde la luz cada zona respecto del ancho base (x95). Sale del grosor y la curvatura horneados de la cara.",
        { { C(26, 51, 242), "azul = difunde menos (0.78: hueso cerca, queda nitido)" }, { C(38, 217, 51), "verde = como la base (1.0)" }, { C(255, 235, 38), "amarillo = algo mas (1.15)" }, { C(242, 31, 26), "rojo = difunde mas (1.35: cartilago fino, oreja, aleta de la nariz)" },
          { C(0, 230, 242), "cian = marcada como piel pero con peso de SSS 0" }, { C(140, 51, 204), "violeta = lejos: el perfil no llega a un pixel (piel pre-integrada)" }, { kGrayAny, "gris = no es piel" }, { -1, "rayado = sin mapa horneado en ese pixel (usa el grosor del G-buffer, y100)" } },
        "Shader pes_ssss_v_ps (pes_sss_real.hlsli, pasada 2 del SSS), variable wS. Lee: t0 luz difusa, t1 profundidad, t2 material, t3 normal, t4 albedo, t7 mascara de la boca, t62 grosor / curvatura horneados. La muestra 619b." },
    { 615, 0, 17, "SSS contra luz directa", "Cuanto cambia la luz de cada pixel de piel al difundirla. Si todo sale gris, el SSS no esta moviendo luz (camara lejos, luz pareja o SSS apagado).",
        { { C(242, 31, 26), "rojo = gana luz de los vecinos (borde de sombra que se ablanda; 20 % = rojo pleno)" }, { C(26, 64, 242), "azul = pierde luz hacia los vecinos" }, { C(56, 56, 56), "gris oscuro = igual que sin SSS" },
          { C(0, 230, 242), "cian = marcada como piel pero con peso de SSS 0" }, { C(140, 51, 204), "violeta = lejos: el perfil no llega a un pixel" } },
        "Shader pes_ssss_v_ps (pes_sss_real.hlsli), compara la luz de entrada (c0) con la salida (o). Mismas texturas que la vista de alcance. La muestra 619b." },
    { 615, 0, 18, "SSS: capas del perfil que se resuelven", "De las 5 capas del perfil de la piel (0.22 a 2.7 mm), cuantas ocupan al menos medio pixel a esta distancia. Menos capas = SSS mas debil.",
        { { C(242, 31, 26), "rojo = las 5 (primer plano)" }, { C(255, 235, 38), "amarillo = 4" }, { C(38, 217, 51), "verde = 3" }, { C(0, 230, 242), "cian = 2 (o piel con peso de SSS 0)" }, { C(26, 51, 242), "azul = 1" },
          { C(140, 51, 204), "violeta = ninguna: lejos, lo resuelve la piel pre-integrada" }, { C(255, 255, 255), "blanco = tan cerca que el perfil se encoge (tope de 110 px)" } },
        "Shader pes_ssss_v_ps (pes_sss_real.hlsli), variables fG[1..5] y capS. La muestra 619b." },
    { 615, 0, 19, "Mapa de la cara: grosor", "El grosor de la piel de la cara tal como lo lee el juego (mapa horneado por cara, o el propio del jugador si tiene).",
        { { C(26, 51, 242), "azul = 3 mm o menos (oreja, aleta de la nariz)" }, { C(0, 230, 242), "celeste = 6 mm" }, { C(38, 217, 51), "verde = 10 mm (labios)" }, { C(255, 235, 38), "amarillo = 18 mm" }, { C(242, 31, 26), "rojo = 28 mm o mas (mejilla, frente)" },
          { C(255, 0, 255), "magenta = piel SIN dato horneado (brazos, piernas, o cara que la DLL no repitio)" }, { kGrayAny, "gris = no es piel" } },
        "Shader 619b86cb5691cdce (composicion), PesThkLoad de pes_skinthk.hlsli. Lee: t62 (lo dibuja la DLL, skinthk.cpp, con el mapa horneado de skinbake.cpp o el propio de PES21FX\\mapas_piel). Fila 642." },
    { 615, 0, 20, "Mapa de la cara: curvatura", "La curvatura horneada de la cara (canal G del mismo mapa). La usan el alcance por zona y la piel pre-integrada.",
        { { C(242, 31, 26), "rojo = convexo (hueso cerca: tabique, ceja, menton; 80 1/m = rojo pleno)" }, { C(26, 64, 242), "azul = concavo (cuenca del ojo, pliegues)" }, { C(77, 77, 77), "gris = plano" }, { C(255, 0, 255), "magenta = piel sin dato horneado" } },
        "Shader 619b86cb5691cdce (composicion), PesThkLoad de pes_skinthk.hlsli, canal G de t62. Fila 642 (z = curvatura horneada en vez de la de pantalla)." },
    { 615, 0, 21, "Mapa de la cara: oclusion propia", "La oclusion horneada del mapa propio del jugador sobre la luz de ambiente de la piel (fila 645). Solo caras con mapa propio.",
        { { C(255, 255, 255), "blanco = sin oclusion" }, { C(242, 31, 26), "rojo = tapado (aletas y base de la nariz, cuenca del ojo, comisuras)" }, { C(26, 64, 242), "azul = cara con mapa generico: no tiene oclusion horneada" }, { C(255, 0, 255), "magenta = piel sin dato horneado" } },
        "Shader 619b86cb5691cdce (composicion), PesThkOccAmb de pes_skinthk.hlsli, canal B de t62 (solo con mapa propio: PES21FX\\mapas_piel\\<id>.dds, skinown.cpp). Fila 645." },
    // (15/12 tc7k1c, Agustin: "para los materiales tambien") el material como llega en el G-buffer
    { 615, 0, 22, "Material: aspereza", "La aspereza de cada pixel como llega a la composicion (sale de la textura de brillo / aspereza del modelo y de lo que le suma el mod).", { { -1, "blanco = aspero (mate), negro = liso (espejo)" } },
        "Shader 619b86cb5691cdce (composicion). Lee: t1 G-buffer de material, canal X (la cara lo escribe desde face_srm canal G; los kits desde su srm)." },
    { 615, 0, 23, "Material: fuerza del brillo", "Cuanto brillo especular tiene cada pixel como llega a la composicion.", { { -1, "blanco = mucho brillo, negro = nada (0.4 % o menos: sin reflejos)" } },
        "Shader 619b86cb5691cdce (composicion). Lee: t1 G-buffer de material, canal Y (la cara lo escribe desde face_srm canal R)." },
    { 615, 0, 24, "Material: translucidez", "El canal de translucidez del material (6 bits). En la piel es el peso del SSS y lo fino; en el pasto, el grosor de la hoja.", { { -1, "blanco = muy translucido / fino, negro = opaco (en piel: negro = sin SSS)" } },
        "Shader 619b86cb5691cdce (composicion). Lee: t0 G-buffer de normal, bits altos del canal Z (la cara lo escribe desde face_trm)." },
    { 615, 0, 25, "Material: canal W", "El cuarto canal del G-buffer de material tal como llega (marca la pelota y otros materiales especiales).", { { -1, "blanco = 1, negro = 0" } },
        "Shader 619b86cb5691cdce (composicion). Lee: t1 G-buffer de material, canal W." },
    // (15/12 tc7k1c) LUZ DE AMBIENTE POR JUGADOR (655): sondas de luz por jugador (config.cpp UpdatePlayerSkySH)
    { 615, 0, 26, "Ambiente por jugador: reparto", "Sobre cada jugador, cuanto y de que color le toca a la luz de ambiente segun hacia donde mira cada pixel: cielo arriba, pasto al sol abajo, tribunas a los costados (fila 655).",
        { { C(115, 115, 115), "gris medio = igual que el juego" }, { C(150, 190, 240), "claro / celeste = mira al cielo" }, { C(90, 150, 60), "verde = mira al pasto al sol" }, { C(40, 40, 40), "oscuro = tribuna o pasto a la sombra" },
          { C(217, 26, 217), "magenta = jugador SIN sonda (lejos, fuera de las 8 mas cercanas o 655 apagada)" }, { C(255, 128, 0), "naranja = tiene sonda pero no se reparte (613 apagada)" }, { kGrayAny, "gris oscuro = no es jugador" } },
        "Shader 619b86cb5691cdce (composicion), bloque 613 (mP655). Lee: filas 656..720 que escribe la DLL (config.cpp UpdatePlayerSkySH) y t29 mapa de sombras para el pasto al sol." },
    { 615, 0, 27, "Ambiente por jugador: que sonda", "Que sonda de luz toma cada jugador (un color por jugador) y cuanto pasto al sol tiene a sus pies (mas oscuro = pasto a la sombra).",
        { { C(242, 64, 51), "rojo = sonda 1 (la mas cerca de la camara)" }, { C(51, 191, 242), "celeste = sonda 2" }, { C(242, 217, 38), "amarillo = sonda 3" }, { C(77, 230, 89), "verde = sonda 4" },
          { C(191, 102, 242), "violeta = 5, naranja = 6, azul = 7, blanco = 8" }, { C(217, 26, 217), "magenta = jugador sin sonda" }, { kGrayAny, "gris = no es jugador" } },
        "Shader 619b86cb5691cdce (composicion), PESProbeFind / PESProbeGround. Lee: filas 664 + 8 i (centro y radio de la sonda i) y t29 mapa de sombras." },
    // (15/12 tc7k1c, Agustin: "una prueba de antialiasing con vistas debugs reales") el resolve del TAA con sus valores de este cuadro
    { 641, 3, 1, "Antialiasing: bordes que suaviza", "Los pixeles donde el antialiasing por bordes (y331) promedia a lo largo del borde antes de mezclar con la historia.",
        { { C(242, 31, 26), "rojo = borde suavizado a pleno" }, { C(255, 235, 38), "amarillo = borde suavizado a medias" }, { kGrayAny, "gris = sin borde (o textura fina: hojas, red, costuras, que no se tocan)" } },
        "Shader 1a7534929602c747 (resolve del TAA del juego), funcion PesEdgeAA, variable pesEdgeW. Lee: t0 cuadro actual. Fila 331 (y fuerza, z contraste minimo)." },
    { 641, 3, 2, "Antialiasing: movimiento de cada pixel", "Cuanto se movio cada pixel desde el cuadro anterior (la velocidad del juego con la que se busca la historia).",
        { { kGrayAny, "gris = quieto (menos de 0.05 px)" }, { C(26, 51, 242), "azul = hasta 0.5 px por cuadro" }, { C(38, 217, 51), "verde = hasta 2 px" }, { C(255, 235, 38), "amarillo = hasta 8 px" }, { C(242, 31, 26), "rojo = mas de 8 px (ahi el TAA casi no acumula)" },
          { -1, "con el juego en pausa o la camara quieta sale casi todo gris" } },
        "Shader 1a7534929602c747 (resolve del TAA), variable pesVelPx. Lee: t2 velocidad (dilatada con t3 profundidad)." },
    { 641, 3, 3, "Antialiasing: mezcla con el cuadro anterior", "Cuanto pesa el cuadro actual en cada pixel. Poco = mucha historia (suave, puede borronear); mucho = casi sin antialiasing (dientes de sierra, titileo).",
        { { C(26, 51, 242), "azul = menos de 5 % actual (20 cuadros o mas de historia)" }, { C(0, 230, 242), "celeste = 5 a 12 %" }, { C(38, 217, 51), "verde = 12 a 25 %" }, { C(255, 235, 38), "amarillo = 25 a 50 %" },
          { C(242, 31, 26), "rojo = mas de 50 % actual (casi sin historia)" }, { C(255, 255, 255), "blanco = sin historia valida (pixel recien destapado)" }, { C(255, 0, 255), "magenta = sin dato" },
          { -1, "con la vista prendida la historia guarda estos colores: el valor es el de este cuadro" } },
        "Shader 1a7534929602c747 (resolve del TAA), alfa r0.x antes de la mezcla. Lee: t0 actual, t1 historia, t2 velocidad, t3 profundidad. Filas 332, 440, 454, 497." },
    // (15/12 tc7k1c) vistas del pasto (w107): las pinta el shader de las hojas
    { 107, 3, 1, "Pasto: UV del atlas", "Las coordenadas de textura de cada hoja.", { { -1, "rojo = U, verde = V" } }, "Shader 18afff0f79d9aaa5 (hojas del pasto, PS). Dato del VS 498b30bad256e8ed." },
    { 107, 3, 2, "Pasto: desgaste y oclusion de la mata", "Donde la cancha esta gastada y cuanto tapa la mata a cada hoja.", { { -1, "rojo = pasto seco / gastado" }, { -1, "verde = oclusion de la mata (mas verde = mas abierta)" } },
        "Shader 18afff0f79d9aaa5 (hojas, PS), dato v8 del VS 498b30bad256e8ed. Lee: mapa de desgaste de la DLL (pitchwear.cpp). Fila 107." },
    { 107, 3, 3, "Pasto: normal de la hoja", "La normal con la que se ilumina cada hoja.", { { -1, "el color es la direccion de la normal (x, y, z)" } }, "Shader 18afff0f79d9aaa5 (hojas, PS), variable pesN." },
    { 107, 3, 4, "Pasto: lejos o cerca", "Donde las hojas toman el color del suelo (lejos) y donde el propio (cerca).",
        { { C(255, 0, 0), "rojo = lejos (color del suelo)" }, { C(0, 255, 0), "verde = cerca (color propio)" }, { -1, "con azul = la hoja copia el suelo (mezcla activa)" } }, "Shader 18afff0f79d9aaa5 (hojas, PS), variables pesCf y pesFB." },
    { 107, 3, 5, "Pasto: sombra real que leen las hojas", "La sombra del sol que cada hoja lee del cuadro anterior (w447).", { { -1, "blanco = al sol, negro = sombra" } },
        "Shader 18afff0f79d9aaa5 (hojas, PS), variable pesSunV. Lee: la sombra del cuadro anterior que guarda la DLL. Fila 447." },
    { 107, 3, 6, "Pasto: reaccion a la pelota y los botines", "Cuanto se aplasta y se inclina cada hoja.", { { -1, "rojo = aplastada (pelota, rastro, pisadas)" }, { -1, "verde = inclinada" } },
        "Shader 498b30bad256e8ed (VS de las hojas) arma el dato (pesSinkF, pesBend); lo pinta 18afff0f79d9aaa5." },
    { 107, 3, 7, "Pasto: suelo que copia cada hoja", "El color del suelo que copia cada hoja (lineas, franjas, desgaste).", { { C(255, 0, 255), "magenta = sin copia del suelo: esa hoja no recibe lineas, franjas ni desgaste" }, { -1, "resto = el color del suelo copiado" } },
        "Shader 18afff0f79d9aaa5 (hojas, PS), variable pesGnd. Lee: la copia del suelo que guarda la DLL (grass.cpp)." },
    { 107, 3, 8, "Pasto: hojas pintadas de cal", "Que hojas quedan pintadas por las lineas de la cancha.", { { -1, "rojo = hoja pintada de cal" }, { -1, "azul = lejos" } }, "Shader 18afff0f79d9aaa5 (hojas, PS), dato v5.w del VS 498b30bad256e8ed." },
    // (23/12 noche) 9..12: colores planos, sin luz encima (los muestra 619b tal cual): sirven con la camara en movimiento
    { 107, 3, 9, "Pasto: quien dibuja cada pixel", "Que sistema puso la hoja que se ve en cada punto. El % es la parte de la pantalla, en vivo.",
        { { C(0, 217, 242), "celeste = hoja 3D angosta (la mas cercana)" }, { C(26, 217, 38), "verde = hoja 3D comun" }, { C(255, 230, 26), "amarillo = tarjetas de cerca (nivel 0)" }, { C(255, 128, 13), "naranja = tarjetas de media distancia" },
          { C(217, 217, 217), "blanco = tarjetas de lejos" }, { C(242, 13, 217), "magenta = pasto propio del juego" }, { C(41, 23, 13), "marron = suelo pelado: ninguna hoja encima" } },
        "Shaders 18afff0f79d9aaa5 (hojas) y 5e92f2343848915a / c9564b9b155f0a49 (base); los muestra 619b86cb5691cdce. Filas 294, 410, 432, 885." },
    { 107, 3, 10, "Pasto: alto de la hoja en pantalla", "Cuantos pixeles mide de alto una hoja a esa distancia. Con menos de 2 o 3 no se ve como pasto.",
        { { C(242, 20, 20), "rojo = menos de 1.5 px (no se ve)" }, { C(255, 128, 13), "naranja = 1.5 a 3 px" }, { C(255, 230, 26), "amarillo = 3 a 8 px" }, { C(26, 217, 38), "verde = 8 a 25 px" }, { C(0, 217, 242), "celeste = mas de 25 px" }, { C(41, 23, 13), "marron = suelo sin hojas" } },
        "Shader 18afff0f79d9aaa5 (hojas): px por metro x alto (w296, y104) x y885. Lo muestra 619b86cb5691cdce." },
    { 107, 3, 11, "Pasto: de donde sale el rojo", "Marca los puntos del pasto donde el rojo le gana al verde y quien lo provoca.",
        { { C(242, 20, 20), "rojo = el color propio de la hoja o del suelo (seco, tierra)" }, { C(255, 0, 255), "magenta = la luz (sol, rebote, brillo)" }, { C(255, 230, 26), "amarillo = la bruma o la luz volumetrica" }, { C(5, 56, 10), "verde oscuro = pasto sin rojo" }, { kGrayAny, "gris = cal o no es pasto" } },
        "Shader 619b86cb5691cdce: albedo, luz antes del limite y512 y color final despues de la bruma. Filas 512, 11, 54, 335." },
    { 107, 3, 12, "Pasto: luz que entra en la mata", "Cuanto oscurece la sombra entre hojas a cada punto (sin contar el sol ni la sombra del estadio).",
        { { C(26, 38, 242), "azul = queda menos del 30 % de la luz" }, { C(0, 217, 242), "celeste = 30 a 50 %" }, { C(26, 217, 38), "verde = 50 a 70 %" }, { C(255, 230, 26), "amarillo = 70 a 90 %" }, { C(242, 242, 242), "blanco = 90 % o mas (sin sombra entre hojas)" }, { C(41, 23, 13), "marron = suelo sin hojas" } },
        "Shader 18afff0f79d9aaa5 (hojas): todas las oclusiones de la mata juntas. Filas 10, 106, 413, 496, 513, 886." },
};
constexpr int kViewN = (int)(sizeof kViews / sizeof kViews[0]);
// que shader pinta la vista y que lee, para las que no lo traen escrito
static const char* SrcFor(const View& v) {
    if (v.src) return v.src;
    if (v.idx == 12 && (v.val == 2 || v.val == 11)) return "Shader 619b86cb5691cdce (composicion). Lee: t26 rebote (SSGI de la DLL), t12 niebla y volumetrica, t9 luz difusa.";
    if (v.idx == 12) return "Las pintan las pasadas del sol (a748f426e9b978cc y las otras 4) con pes_dbgview.hlsli en la luz difusa; 619b86cb5691cdce las muestra tal cual. Leen: t29 mapa de sombras, t11 profundidad, t0 normal, t62 grosor horneado.";
    if (v.idx == 615) return "Shader 619b86cb5691cdce (composicion). Lee: t0 normal, t1 material, t8 albedo, t9 luz difusa, t10 brillo, t11 profundidad, t13 oclusion del motor, t14 sombra del sol, t27 GTAO, t26 rebote, t29 mapa de sombras.";
    if (v.idx == 614) return "Shader 619b86cb5691cdce con pes_headshadow.hlsli. Lee: el atlas de la sombra por personaje y las cajas de cada jugador (DLL, headshadow.cpp / motorlink.cpp).";
    if (v.idx == 641 && v.comp == 0) return "Shader fccd955f (ojo, hilo de ojos). Lee: texturas del ojo del modelo y x93 (luz de la escena que mide la DLL).";
    if (v.idx == 641 && v.comp == 1) return "Las pasadas del sol con pes_hair_bsdf.hlsli. Leen: el buffer de direccion de hebras de la DLL (hairtan.cpp).";
    return nullptr;
}
static int KeyCount(const View& v) { int n = 0; while (n < 10 && v.k[n].txt) n++; return n; }

// ---------------------------------------------------------------- lectura del cuadro y porcentajes
static ID3D11Texture2D* s_st = nullptr; static UINT s_stW = 0, s_stH = 0; static DXGI_FORMAT s_stF = DXGI_FORMAT_UNKNOWN;
static int s_pending = 0, s_tick = 0; static const View* s_pendView = nullptr;
static const View* s_shareView = nullptr; static float s_share[11] = {}; static bool s_shareOk = false; static double s_shareT = 0;
static const View* s_active = nullptr;   // la vista con leyenda de este cuadro (la elige Present)

static void Hsv(float r, float g, float b, float& h, float& s, float& v) {
    const float mx = (std::max)(r, (std::max)(g, b)), mn = (std::min)(r, (std::min)(g, b)), d = mx - mn;
    v = mx; s = mx > 1e-5f ? d / mx : 0.0f; h = 0.0f;
    if (d > 1e-5f) { if (mx == r) h = 60.0f * fmodf((g - b) / d, 6.0f); else if (mx == g) h = 60.0f * ((b - r) / d + 2.0f); else h = 60.0f * ((r - g) / d + 4.0f); if (h < 0) h += 360.0f; }
}
static float Enc(int c8) { return powf(c8 / 255.0f, 1.0f / 2.2f); }   // lineal del shader -> lo que se ve (aprox.)
static inline float HalfF(uint16_t h) { const uint32_t s = (h >> 15) & 1, e = (h >> 10) & 31, m = h & 1023; const float v = e == 0 ? ldexpf((float)m, -24) : e == 31 ? 1.0f : ldexpf((float)(m | 1024), (int)e - 25); return s ? -v : v; }

// a que renglon de la leyenda pertenece un pixel (-1 = ninguno)
static int Classify(const View& vw, int nk, const float* kh, const float* ks, const float* kv, float r, float g, float b) {
    float h, s, v; Hsv(r, g, b, h, s, v);
    int best = -1; float bd = 1e9f; int anyGray = -1;
    for (int i = 0; i < nk; i++) { if (vw.k[i].col == kGrayAny) { anyGray = i; continue; } if (vw.k[i].col < 0) continue;
        const bool kGray = ks[i] < 0.20f, pGray = s < 0.20f;
        if (kGray != pGray) continue;
        float d;
        if (kGray) d = fabsf(v - kv[i]) * 3.0f;                               // grises: por brillo
        else { float dh = fabsf(h - kh[i]); if (dh > 180.0f) dh = 360.0f - dh; if (dh > 35.0f) continue; d = dh / 35.0f + 0.5f * fabsf(v - kv[i]) + 0.3f * fabsf(s - ks[i]); }
        if (d < bd) { bd = d; best = i; } }
    if (s < 0.20f) { if (best >= 0 && bd < 0.45f) return best; return anyGray; }
    return best;
}
static void ReadShare(const View& vw, const D3D11_MAPPED_SUBRESOURCE& m) {
    const int nk = KeyCount(vw); float kh[10], ks[10], kv[10];
    for (int i = 0; i < nk; i++) { const int c = vw.k[i].col; if (c < 0) { kh[i] = ks[i] = kv[i] = 0; continue; } Hsv(Enc((c >> 16) & 255), Enc((c >> 8) & 255), Enc(c & 255), kh[i], ks[i], kv[i]); }
    int cnt[11] = {}; int tot = 0;
    const int GW = 192, GH = 108;
    for (int gy = 0; gy < GH; gy++) { const UINT y = (UINT)((gy + 0.5f) * s_stH / GH); const unsigned char* row = (const unsigned char*)m.pData + (size_t)y * m.RowPitch;
        for (int gx = 0; gx < GW; gx++) { const UINT x = (UINT)((gx + 0.5f) * s_stW / GW); float r, g, b;
            switch (s_stF) {
            case DXGI_FORMAT_B8G8R8A8_UNORM: case DXGI_FORMAT_B8G8R8A8_UNORM_SRGB: case DXGI_FORMAT_B8G8R8A8_TYPELESS: case DXGI_FORMAT_B8G8R8X8_UNORM:
                b = row[x * 4] / 255.0f; g = row[x * 4 + 1] / 255.0f; r = row[x * 4 + 2] / 255.0f; break;
            case DXGI_FORMAT_R10G10B10A2_UNORM: case DXGI_FORMAT_R10G10B10A2_TYPELESS: { const uint32_t p = ((const uint32_t*)row)[x]; r = (p & 1023) / 1023.0f; g = ((p >> 10) & 1023) / 1023.0f; b = ((p >> 20) & 1023) / 1023.0f; break; }
            case DXGI_FORMAT_R16G16B16A16_FLOAT: case DXGI_FORMAT_R16G16B16A16_TYPELESS: { const uint16_t* q = (const uint16_t*)row + x * 4; r = std::clamp(HalfF(q[0]), 0.0f, 1.0f); g = std::clamp(HalfF(q[1]), 0.0f, 1.0f); b = std::clamp(HalfF(q[2]), 0.0f, 1.0f); break; }
            default: r = row[x * 4] / 255.0f; g = row[x * 4 + 1] / 255.0f; b = row[x * 4 + 2] / 255.0f; break;
            }
            const int k = Classify(vw, nk, kh, ks, kv, r, g, b); cnt[k < 0 ? 10 : k]++; tot++; } }
    if (tot <= 0) return;
    const bool fresh = s_shareView != &vw || !s_shareOk;
    for (int i = 0; i < 11; i++) { const float p = 100.0f * cnt[i] / tot; s_share[i] = fresh ? p : s_share[i] + (p - s_share[i]) * 0.5f; }
    s_shareView = &vw; s_shareOk = true; s_shareT = Now();
}

// la vista con leyenda que esta prendida (la primera de la tabla; 12 antes que 615)
static const View* ActiveView() {
    for (int i = 0; i < kViewN; i++) { const View& v = kViews[i]; if (v.idx >= kParamCount) continue; if ((int)lroundf(g_cfg.live[v.idx][v.comp]) == v.val && v.val != 0) return &v; }
    return nullptr;
}
static bool ExprWanted() { return g_cfg.live[641][2] > 0.5f || PruebaProbeIsExpr(); }

// ---------------------------------------------------------------- numeros del cuadro
// (24/12 tc7k1c, Agustin: "mantener los menus quietos mucho texto vibra") TEXTO QUIETO: los numeros cambiaban en cada cuadro y con ellos el largo de
// los renglones y el tamano del cartel. Mientras hay un Hold puesto, los renglones se arman cada 0.5 s (o al cambiar de paso) y los cuadros de
// en medio repiten los mismos, uno por uno y en el mismo orden
struct Hold { double t = 0; uint64_t key = 0; bool fresh = true; size_t i = 0; std::vector<std::pair<std::string, ImVec4>> v; float minH = 0; };
static Hold* s_hold = nullptr;
static void HeldLine(ImVec4 c, const char* s) {
    if (s_hold) { Hold& h = *s_hold;
        if (h.fresh) h.v.push_back({ s, c });
        else { if (h.i >= h.v.size()) return; c = h.v[h.i].second; s = h.v[h.i].first.c_str(); h.i++; } }
    ImGui::PushStyleColor(ImGuiCol_Text, c); ImGui::TextWrapped("%s", s); ImGui::PopStyleColor();
}
static void HoldBegin(Hold& h, uint64_t key) {
    const double n = Now(); if (n - h.t > 3.0) h.minH = 0;   // estuvo cerrado: el alto se vuelve a medir
    h.fresh = key != h.key || n - h.t > 0.5; if (h.fresh) { h.t = n; h.key = key; h.v.clear(); } h.i = 0; s_hold = &h;
}
static void HoldEnd() {   // renglones que este cuadro no llego a pedir: se dibujan igual (si no, el cartel saltaba de alto)
    Hold* h = s_hold; s_hold = nullptr; if (!h || h->fresh) return;
    for (; h->i < h->v.size(); h->i++) { ImGui::PushStyleColor(ImGuiCol_Text, h->v[h->i].second); ImGui::TextWrapped("%s", h->v[h->i].first.c_str()); ImGui::PopStyleColor(); }
}
static void Line(const char* fmt, ...) { char b[400]; va_list a; va_start(a, fmt); vsnprintf(b, sizeof b, fmt, a); va_end(a); HeldLine(ImGui::GetStyleColorVec4(ImGuiCol_Text), b); }
static void LineC(ImVec4 c, const char* fmt, ...) { char b[400]; va_list a; va_start(a, fmt); vsnprintf(b, sizeof b, fmt, a); va_end(a); HeldLine(c, b); }
static const ImVec4 kOk(0.50f, 0.92f, 0.58f, 1.0f), kBad(1.0f, 0.45f, 0.40f, 1.0f), kDim(0.72f, 0.74f, 0.78f, 1.0f), kHead(1.0f, 0.86f, 0.45f, 1.0f);

static void SunLines() {
    const SunProbe sp = g_sunProbe;
    if (sp.ok && Now() - sp.t < 5.0) {
        Line(TRS("Sol (luz del juego): altura %.1f grados, rumbo %.0f grados"), sp.alt, sp.az);
        Line(TRS("Sol del cielo: altura %.1f, rumbo %.0f  |  diferencia entre los dos: %.1f grados"), sp.skyAlt, sp.skyAz, sp.dev);
        if (sp.dev > 8.0f) LineC(kBad, "%s", TRS("  la luz y el sol del cielo NO apuntan igual: sombras que no siguen al sol"));
    } else LineC(kDim, "%s", TRS("Sol: sin medida en este cuadro (de noche, menu o sin pasada del sol)"));
    const bool free = g_cfg.live[101][0] > 0.5f; const float w452 = g_cfg.live[452][3];
    if (free) LineC(w452 > 1.5f ? kOk : kBad, TRS("Sol libre PRENDIDO: %s"), TRS(w452 > 1.5f ? "el sol del motor se movio (las sombras lo siguen)" : "solo gira la luz en el shader (las sombras siguen siendo las del sol real)"));
    else Line("%s", TRS("Sol libre: apagado (sol del partido)"));
}
static void ShadowLines() {
    std::vector<float> S; if (!NamedCBRead("SceneCB", S) || S.size() < 120) { LineC(kDim, "%s", TRS("Mapa de sombras: sin datos de la escena")); return; }
    const float res = S[116]; const float len0 = sqrtf(S[48] * S[48] + S[49] * S[49] + S[50] * S[50]);
    if (res < 2.0f || len0 < 1e-6f) { LineC(kBad, TRS("Mapa de sombras: no hay (resolucion %.0f)"), res); return; }
    Line(TRS("Mapa de sombras del sol: %.0f x %.0f px por cascada"), res, res);
    const float cs[3] = { 1.0f, S[76], S[77] }; static const char* const kN[3] = { "Cascada 1 (cerca)", "Cascada 2 (media)", "Cascada 3 (lejos)" };
    for (int i = 0; i < 3; i++) { const float k = len0 * fabsf(cs[i]); if (k < 1e-6f) continue; const float wM = 2.0f / k;
        Line(TRS("  %s: cubre %.1f m de ancho, %.1f cm por texel"), TRS(kN[i]), wM, wM / res * 100.0f); }
    Line(TRS("Filtro: borde sobre la cara x34 = %.2f  |  definicion y20 = %.0f"), g_cfg.live[34][0], g_cfg.live[20][1]);
}
static void ThickLines() {
    ImGui::Spacing(); LineC(kHead, "%s", TRS("Para medir el grosor hacen falta TODAS estas:"));
    std::vector<float> S; const bool sOk = NamedCBRead("SceneCB", S) && S.size() >= 120; const float res = sOk ? S[116] : 0.0f;
    const float* P64 = g_cfg.live[64]; const bool freeSh = g_cfg.live[101][0] > 0.5f && g_cfg.live[452][3] < 1.5f; const bool mis = g_cfg.live[258][0] > 0.5f || g_cfg.live[258][1] > 0.5f;
    auto it = [](bool ok, const char* fmt, ...) { char b[300]; va_list a; va_start(a, fmt); vsnprintf(b, sizeof b, fmt, a); va_end(a); LineC(ok ? kOk : kBad, "  %s %s", ok ? "[si]" : "[NO]", b); };
    it(P64[2] > 0.0f, TRS("luz que atraviesa la piel prendida (z64 = %.2f)"), P64[2]);
    it(res > 1.0f, TRS("mapa de sombras del juego (%.0f px)"), res);
    it(!freeSh, "%s", TRS(freeSh ? "sol libre girando solo la luz: el mapa es del sol real, no sirve" : "el mapa de sombras es del mismo sol que la luz"));
    it(!mis, TRS("sin parche del sol que desalinee el mapa (x258 = %.0f, y258 = %.0f)"), g_cfg.live[258][0], g_cfg.live[258][1]);
    LineC(kDim, "%s", TRS("  y que el pixel caiga en una cascada (vista Cascadas: gris = fuera) o en el atlas de la cabeza"));
    Line(TRS("Sombra propia de la cabeza x309 = %.0f  |  SSS de pantalla w95 = %.0f  |  densidad w64 = %.0f"), g_cfg.live[309][0], g_cfg.live[95][3], P64[3]);
}
static void BounceLines() {
    const float w9 = g_cfg.live[9][3], w10 = g_cfg.live[10][3];
    if (w9 < 0.0f) LineC(kBad, "%s", TRS("Rebote APAGADO (w9 negativo)"));
    else Line(TRS("Rebote: fuerza %.2f (w9), alcance %.1f m (w10)"), w9 > 0.0f ? w9 : 1.0f, w10 > 0.0f ? w10 : 1.6f);
    Line(TRS("Rebote en la piel x337 = %.2f  |  saturacion w336 = %.2f"), g_cfg.live[337][0], g_cfg.live[336][3]);
    LineC(kDim, "%s", TRS("Solo junta luz de lo que esta en pantalla y a menos de ese alcance."));
}
// (20/12 tc7k1c, Agustin: "mejora las vistas de debugs que creamos el otro dia con colores, llevalas mas lejos, con mas datos que te hagan falta",
// "que se recalcula por segundo ... resolucion de la sombra, que proyecta sombra que la recibe, que recibe sss", "texturas cargadas") DATOS EN VIVO en
// el cartel de CUALQUIER vista: tiempo de cuadro y ms de la placa por efecto, lo que se recalcula por segundo (ventana de 1 s) y, segun el tema de
// la vista, sombras (resolucion, cajas, quien proyecta), SSS (quien lo recibe y por que no) o las texturas que tiene puestas la piel
static const char* const kLvZone[kGpuZoneN] = { "SSS de pantalla", "GTAO", "SSGI", "medidor de luz", "ropa contra el cuerpo", "desgaste de la cancha", "pasto", "caras generadas", "caras HD", "aro del musculo", "copia del cuadro", "menu del mod", "vidrio de los menus", "pelo, pasada propia", "pelo, movimiento", "rayos, preparar", "rayos, trazar y esperar" };
static const char* const kLvCnt[kDcN] = { "SSS de pantalla", "GTAO", "SSGI", "sol medido", "shadow map armado", "dibujos que proyectan sombra", "sombra por personaje (dibujos)", "SSS textura cara (atlas)", "SSS textura cuerpo (atlas)",
    "medidas de distancia del cuerpo", "caras dibujadas", "caras con SSS en textura", "partes del cuerpo dibujadas", "partes del cuerpo con SSS en textura", "cuerpo y ropa en la sombra por personaje", "composiciones" };
static struct { double t0 = 0, lastT = 0, g0 = 0, z0[kGpuZoneN] = {}; int g0N = 0, frames = 0; unsigned c0[kDcN] = {}; double dtMax = 0;
    double secs = 0, fps = 0, worst = 0, gpu = 0, zone[kGpuZoneN] = {}, rate[kDcN] = {}, perFrame[kDcN] = {}; bool ok = false; } s_lv;
static void LiveTick() {   // una vez por cuadro (DebugVistaDraw): cierra la ventana cada segundo
    const double nw = Now(); if (s_lv.lastT > 0) s_lv.dtMax = (std::max)(s_lv.dtMax, (nw - s_lv.lastT) * 1000.0); s_lv.lastT = nw; s_lv.frames++;
    if (s_lv.t0 <= 0 || nw - s_lv.t0 > 5.0) { s_lv.t0 = nw; s_lv.frames = 0; s_lv.dtMax = 0; GpuMeterTotals(s_lv.g0, s_lv.g0N, s_lv.z0); for (int k = 0; k < kDcN; k++) s_lv.c0[k] = g_dbgCnt[k].load(); return; }
    if (nw - s_lv.t0 < 1.0 || s_lv.frames < 2) return;
    double g = 0, z[kGpuZoneN] = {}; int gn = 0; GpuMeterTotals(g, gn, z);
    s_lv.secs = nw - s_lv.t0; s_lv.fps = s_lv.frames / s_lv.secs; s_lv.worst = s_lv.dtMax; s_lv.gpu = gn > s_lv.g0N ? (g - s_lv.g0) / (gn - s_lv.g0N) : 0.0;
    for (int k = 0; k < kGpuZoneN; k++) s_lv.zone[k] = (z[k] - s_lv.z0[k]) / s_lv.frames;
    for (int k = 0; k < kDcN; k++) { const unsigned c = g_dbgCnt[k].load(), d = c - s_lv.c0[k]; s_lv.rate[k] = d / s_lv.secs; s_lv.perFrame[k] = (double)d / s_lv.frames; s_lv.c0[k] = c; }
    s_lv.ok = true; s_lv.t0 = nw; s_lv.frames = 0; s_lv.dtMax = 0; s_lv.g0 = g; s_lv.g0N = gn; for (int k = 0; k < kGpuZoneN; k++) s_lv.z0[k] = z[k];
    g_dbgTexReq.store(3);   // las texturas de la piel, frescas cada segundo
}
static void Wrapped(const std::string& t, ImVec4 col) {   // texto de varias lineas (\r\n) de los informes de estado
    size_t a = 0; while (a < t.size()) { size_t e = t.find('\n', a); if (e == std::string::npos) e = t.size(); std::string l = t.substr(a, e - a); while (!l.empty() && (l.back() == '\r' || l.back() == ' ')) l.pop_back();
        if (!l.empty()) HeldLine(col, l.c_str()); a = e + 1; }
}
enum { kTpShadow = 1, kTpSss = 2, kTpMat = 4 };
static int TopicOf(const View& v) {
    if (v.idx == 12) return (v.val == 6 || v.val == 7 || v.val == 8 || v.val == 12 || v.val == 14 || v.val == 15 || v.val == 4 || v.val == -3) ? kTpShadow : (v.val == 3 || v.val == 9) ? kTpSss : 0;
    if (v.idx == 615) return (v.val == 10 || v.val == 13 || v.val == 6 || v.val == 7) ? kTpShadow : (v.val >= 16 && v.val <= 21) ? kTpSss : (v.val == 9 || (v.val >= 22 && v.val <= 25)) ? kTpMat : 0;
    if (v.idx == 614 || v.idx == 526 || v.idx == 800) return kTpShadow;
    if (v.idx == 429) return (v.val == 8) ? kTpShadow : (v.val == 5 || v.val == 3 || v.val == 4 || v.val == 10) ? kTpMat : 0;
    return 0;
}
static void LiveLines(const View& v) {
    ImGui::Spacing(); ImGui::Separator(); ImGui::Spacing(); LineC(kHead, "%s", TRS("DATOS EN VIVO (ultimo segundo)"));
    if (!s_lv.ok) { LineC(kDim, "%s", TRS("midiendo...")); return; }
    LineC(s_lv.worst > 2.5 * 1000.0 / (std::max)(1.0, s_lv.fps) ? kBad : kOk, TRS("%.1f cuadros por segundo (%.1f ms), peor cuadro %.1f ms"), s_lv.fps, 1000.0 / (std::max)(1.0, s_lv.fps), s_lv.worst);
    { int ord[kGpuZoneN]; for (int k = 0; k < kGpuZoneN; k++) ord[k] = k; std::sort(ord, ord + kGpuZoneN, [](int a, int b) { return s_lv.zone[a] > s_lv.zone[b]; });
      char l[300]; int n = snprintf(l, sizeof l, TRS("Placa: %.1f ms por cuadro"), s_lv.gpu); for (int i = 0; i < 4 && s_lv.zone[ord[i]] > 0.05 && n < 260; i++) n += snprintf(l + n, sizeof l - n, " | %s %.1f", TRS(kLvZone[ord[i]]), s_lv.zone[ord[i]]);
      Line("%s", l); }
    {   // (22/12 tc7k1c) lo que esta prendido y no corre, en TODAS las vistas (revision.cpp)
        std::vector<RevItem> rv; RevisionItems(rv); for (auto& x : rv) if (x.level == 2) Wrapped(x.text, kBad); }
    const int tp = TopicOf(v);
    LineC(kDim, "%s", TRS("Se recalcula (por segundo / por cuadro):"));
    for (int k = 0; k < kDcN; k++) { const bool mine = (tp & kTpShadow) ? (k >= kDcSunMeas && k <= kDcHsReplay) : (tp & kTpSss) ? (k == kDcSsss || k >= kDcFaceAtlas) : (k <= kDcSsgi || k == kDcSmDraw || k == kDcFaceDraw || k == kDcBodyDraw);
        if (!mine) continue; LineC(s_lv.rate[k] > 0 ? kOk : kBad, "  %-34s %7.0f / %6.2f%s", TRS(kLvCnt[k]), s_lv.rate[k], s_lv.perFrame[k], s_lv.rate[k] > 0 ? "" : TRS("   NO CORRE")); }
    if (tp & kTpShadow) { ImGui::Spacing(); LineC(kHead, "%s", TRS("Sombras: resolucion y quien proyecta")); Wrapped(HeadShadowProbeText(), ImVec4(0.9f, 0.9f, 0.9f, 1.0f)); Wrapped(RtShadowProbeText(), ImVec4(0.9f, 0.9f, 0.9f, 1.0f)); Wrapped(EstadioText(), ImVec4(0.9f, 0.9f, 0.9f, 1.0f)); }
    if (tp & kTpSss) { ImGui::Spacing(); LineC(kHead, "%s", TRS("SSS: quien lo recibe"));
        LineC(g_eyeValid ? kOk : kBad, TRS("Camara %s  |  caras con SSS en textura %.0f de %.1f dibujadas  |  cuerpos %.0f"), TRS(g_eyeValid ? "valida" : "SIN DATOS (no puede medir distancias)"), g_cfg.live[626][2], s_lv.perFrame[kDcFaceDraw], g_cfg.live[722][2]);
        Wrapped("Cara: " + SkinTexProbeText(), kDim); Wrapped("Distancia: " + FaceDistProbeText(), kDim); Wrapped("Cuerpo: " + BodyTexProbeText(), kDim); }
    if (tp & kTpMat) { ImGui::Spacing(); LineC(kHead, "%s", TRS("Texturas puestas en la piel (ultimo dibujo)")); Wrapped(DbgTexText(), kDim); }
}
static void ViewLines(const View& v) {
    const bool w12 = v.idx == 12;
    if (w12 && v.val == 2) BounceLines();
    if ((w12 && (v.val == 3 || v.val == 6 || v.val == 7 || v.val == 8 || v.val == 10 || v.val == 12 || v.val == 13 || v.val == -3)) || (v.idx == 615 && (v.val == 10 || v.val == 13))) SunLines();
    if ((w12 && (v.val == 6 || v.val == 7 || v.val == 12 || v.val == -3)) || (v.idx == 615 && v.val == 13)) ShadowLines();
    if (w12 && (v.val == 3 || v.val == 9 || v.val == 13)) ThickLines();
    if (v.idx == 641 && v.comp == 0) Line(TRS("Luz de la escena para la pupila x93 = %.2f  |  pupila reactiva w93 = %.0f, cuanto z93 = %.2f  |  ojos realistas w90 = %.0f"), g_cfg.live[93][0], g_cfg.live[93][3], g_cfg.live[93][2], g_cfg.live[90][3]);
    if (w12 && v.val == 4) Line(TRS("Sombras de contacto: version x526 = %.0f, fuerza y526 = %.2f"), g_cfg.live[526][0], g_cfg.live[526][1]);
    if (v.idx == 615 && (v.val == 14 || v.val == 15)) {   // (15/12 tc7k1c) pasto
        const float* P = g_cfg.live[647]; const SunProbe sp = g_sunProbe;
        if (sp.ok && Now() - sp.t < 5.0) Line(TRS("Sol: altura %.1f grados, rumbo %.0f grados"), sp.alt, sp.az); else LineC(kBad, "%s", TRS("Sin sol en este cuadro (de noche o nublado): estas dos vistas quedan en gris"));
        LineC(P[0] > 0.5f ? kBad : kOk, TRS("Luz en las puntas x647 = %.0f (1 = apagado)  |  fuerza y647 = %.2f  |  dorado z647 = %.2f"), P[0], P[1], P[2]);
        Line(TRS("Sombra entre las hojas con el sol w647 = %.2f  |  sombra de contacto del pasto y513 = %.2f"), P[3], g_cfg.live[513][1]);
        if (g_cfg.live[513][1] <= 0.001f) LineC(kBad, "%s", TRS("  y513 = 0: la sombra entre hojas esta apagada")); }
    if (v.idx == 615 && v.val >= 16 && v.val <= 21) {   // (15/12 tc7k1c) SSS y mapa de la cara
        static int s_n0 = 0; static double s_t0 = 0; static float s_rate = -1.0f; const double t = Now(); const int n = g_ssssDraws.load();
        if (t - s_t0 >= 1.0) { s_rate = s_t0 > 0 ? (float)((n - s_n0) / (t - s_t0)) : -1.0f; s_n0 = n; s_t0 = t; }
        const float* P95 = g_cfg.live[95]; const float* P643 = g_cfg.live[643]; const float* P642 = g_cfg.live[642]; const float* P645 = g_cfg.live[645];
        LineC(P95[3] > 0.5f ? kOk : kBad, TRS("SSS de pantalla w95 = %.0f  |  ancho x95 = %.2f  |  luz en poros y95 = %.2f"), P95[3], P95[0], P95[1]);
        if (s_rate >= 0.0f) LineC(s_rate > 0.5f ? kOk : kBad, TRS("La pasada del SSS corrio %.0f veces en el ultimo segundo%s"), s_rate, s_rate > 0.5f ? "" : TRS(" (NO esta corriendo: las vistas 16 a 18 no valen)"));
        Line(TRS("Textura antes y despues x643 = %.0f (1 = apagado), mezcla y643 = %.2f  |  alcance por zona w643 = %.0f (1 = apagado), fuerza z643 = %.2f"), P643[0], P643[1], P643[3], P643[2]);
        { ID3D11ShaderResourceView* tk = SkinThkSRV(); unsigned w = 0, h = 0;
          if (tk) { ID3D11Resource* r = nullptr; tk->GetResource(&r); if (r) { D3D11_TEXTURE2D_DESC d; ((ID3D11Texture2D*)r)->GetDesc(&d); w = d.Width; h = d.Height; r->Release(); } }
          if (tk && P642[0] < 0.5f) LineC(kOk, TRS("Textura t62 (grosor, curvatura, oclusion horneados): cargada, %u x %u"), w, h);
          else LineC(kBad, "%s", TRS(P642[0] > 0.5f ? "Mapa horneado APAGADO (x642 = 1): el alcance usa el grosor del G-buffer" : "Textura t62 (mapa horneado): NO esta cargada en este cuadro")); }
        Line(TRS("Mapa horneado: mezcla con la medida del sol y642 = %.2f, curvatura z642 = %.2f, solo plantilla w642 = %.0f"), P642[1], P642[2], P642[3]);
        LineC(SkinOwnOn() ? kOk : kDim, TRS("Mapas propios por jugador (mapas_piel): %s  |  oclusion propia x645 = %.0f (1 = apagada), fuerza y645 = %.2f"), TRS(SkinOwnOn() ? "prendidos" : "apagados"), P645[0], P645[1]);
        LineC(kDim, "%s", TRS("El SSS de pantalla solo actua de cerca; de lejos la piel usa la pre-integrada de las pasadas del sol.")); }
    if (v.idx == 615 && (v.val == 26 || v.val == 27)) {   // (15/12 tc7k1c) luz de ambiente por jugador
        const float* P = g_cfg.live[655]; const float* I = g_cfg.live[656];
        LineC(P[3] > 0.5f ? kBad : kOk, TRS("Ambiente por jugador w655 = %.0f%s  |  reparto x655 = %.2f (0 = 1)  |  tribuna y655 = %.2f  |  deja cielo 47 / pasto 42 / piel 259: z655 = %.0f"), P[3], P[3] > 0.5f ? TRS(" (APAGADO)") : "", P[0], P[1], P[2]);
        if (I[3] > 0.5f) LineC(kOk, TRS("Sondas en este cuadro: %.0f  |  luz que llega al pasto Eg = %.2f  |  cielo / sol = %.2f"), I[0], I[1], I[2]);
        else LineC(kBad, "%s", TRS("Sin sondas en este cuadro: hace falta sol (cielo fisico 525 prendido), de dia y en partido / repeticion"));
        LineC(kDim, "%s", TRS("La sonda reparte la luz de ambiente que ya pone el juego (no la suma): cielo arriba, pasto al sol abajo, tribunas a los costados.")); }
    if (v.idx == 615 && v.val >= 22 && v.val <= 25) LineC(kDim, "%s", TRS("Valor crudo del G-buffer del juego en este cuadro (despues de lo que escriben los shaders del mod en cada material)."));
    if (v.idx == 641 && v.comp == 3) {   // (15/12 tc7k1c) antialiasing
        const float* P = g_cfg.live[332]; const float* P331 = g_cfg.live[331]; const float* P440 = g_cfg.live[440]; const float* P454 = g_cfg.live[454]; const float* P497 = g_cfg.live[497];
        LineC(P[3] > 0.5f ? kOk : kBad, TRS("Antialiasing temporal del mod w332 = %.0f%s"), P[3], P[3] > 0.5f ? "" : TRS(" (APAGADO: corre el del juego tal cual; la vista de bordes queda en gris)"));
        Line(TRS("Alfa minimo x332 = %.2f  |  caja y332 = %.2f  |  alfa por contraste z332 = %.2f"), P[0], P[1], P[2]);
        LineC(P331[1] > 0.0f ? kOk : kBad, TRS("Antialiasing por bordes y331 = %.2f  |  contraste minimo z331 = %.2f"), P331[1], P331[2]);
        Line(TRS("Definicion y440 = %.2f  |  nitidez en movimiento w440 = %.2f  |  detalle en movimiento x454 = %.2f  |  menos titileo y454 = %.2f"), P440[1], P440[3], P454[0], P454[1]);
        Line(TRS("Caja pareja quieta z454 = %.2f  |  sin fantasmas entre hojas x497 = %.2f  |  puntas finas y497 = %.2f  |  nitidez CAS w39 = %.0f, fuerza x39 = %.2f"), P454[2], P497[0], P497[1], g_cfg.live[39][3], g_cfg.live[39][0]); }
    if (v.idx == 107) {
        Line(TRS("Desgaste x107 = %.2f  |  amarillo seco y107 = %.2f  |  pelado z107 = %.2f  |  sombra real en las hojas w447 = %.2f"), g_cfg.live[107][0], g_cfg.live[107][1], g_cfg.live[107][2], g_cfg.live[447][3]);
        {   // (15/12 tc7k1c) hasta donde llegan de verdad las hojas 3D (CS -> DLL, fila 648): mas alla las tarjetas del relleno (y403) ya no bajan
            const float e = g_cfg.live[648][0], t = g_cfg.live[648][1];
            if (t > 1.0f && e > -50.0f && e < 50.0f) Line(TRS("Hojas 3D hasta %.0f px/m (tope lleno: mas lejos solo tarjetas, a su alto entero)  |  umbral w410 = %.0f px/m  |  pasto del juego desde x294 = %.0f px/m"), t * exp2f(e * 0.25f - 4.0f), t, g_cfg.live[294][0]);
            else Line(TRS("Hojas 3D: %s  |  pasto del juego desde x294 = %.0f px/m"), t <= 1.0f ? TRS("sin dato (CS viejo o pasto del mod apagado)") : (e <= -50.0f ? TRS("todas entran en el tope") : TRS("ninguna en pantalla")), g_cfg.live[294][0]); }
        {   // (23/12 noche) quien pone el pasto pegado a la camara y las filas 885..887
            const float* Q = g_cfg.live[885]; const float* R = g_cfg.live[886]; const float* S = g_cfg.live[887];
            const int last = PresentNo() - g_grassSeenFrame.load(std::memory_order_relaxed); const bool own = last > 4;
            LineC(own && Q[3] < 0.5f && g_cfg.live[178][0] < 0.5f ? kBad : kOk, TRS("Pasto propio del juego: %s  |  el del mod llega hasta la camara: %s (w885 = %.0f, x178 = %.0f)"),
                own ? TRS("NO lo dibuja en esta camara") : TRS("si lo dibuja"), g_cfg.live[63][1] > 5000.0f ? TRS("si") : TRS("no"), Q[3], g_cfg.live[178][0]);
            Line(TRS("Alto real en la cuenta x885 = %.0f  |  alto minimo y885 = %.1f px (hasta x%.1f)  |  relieve de lejos x886 = %.2f  |  luz en la mata y886 = %.2f  |  translucidez z886 = %.2f"), Q[0], Q[1], Q[2], R[0], R[1], R[2]);
            Line(TRS("Capas lejos x887 = %.1f  |  a media distancia y887 = %.1f  |  tarjetas bajo las hojas 3D z887 = %.2f  |  capas de cerca w887 = %.1f"), S[0], S[1], S[2], S[3]);
            const float* U = g_cfg.live[889]; float fms = -1.0f; const float fk = GrassFarBudget(&fms);   // (24/12) camara de juego
            Line(TRS("Camara de juego: pasto desde el saque x889 = %.0f  |  ancho minimo y889 = %.1f px  |  costo %.1f de %.1f ms (z889)  |  capas de lejos al %.0f %%"), U[0], U[1], (std::max)(fms, 0.0f), U[2], fk * 100.0f); }
        LineC(kDim, "%s", TRS("Colores planos sobre el pasto; el resto de la pantalla queda en gris oscuro. Se pueden usar con la camara en movimiento.")); }
    if (v.idx == 615 && (v.val == 1 || v.val == 3 || v.val == 5 || v.val == 7)) {
        Line(TRS("Oclusion ambiental mejorada w48 = %.0f  |  micro sombras y88 = %.0f, fuerza x88 = %.2f"), g_cfg.live[48][3], g_cfg.live[88][1], g_cfg.live[88][0]);
        if (g_cfg.live[48][3] < 0.5f) LineC(kDim, "%s", TRS("  con w48 apagada la oclusion es la del juego; las micro sombras siguen si y88 = 1")); }
}

// ---------------------------------------------------------------- expresiones: huesos de la cara
struct BoneRow { bool has = false; float gMm = 0, gDeg = 0, mMm = 0, mDeg = 0; bool capR = false, capT = false; };
static void QConj(const float* q, float* o) { o[0] = -q[0]; o[1] = -q[1]; o[2] = -q[2]; o[3] = q[3]; }
static void QMul(const float* a, const float* b, float* o) {
    const float x = a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], y = a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0];
    const float z = a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], w = a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2];
    o[0] = x; o[1] = y; o[2] = z; o[3] = w; }
static void QRot(const float* q, const float* v, float* o) { float p[4] = { v[0], v[1], v[2], 0 }, c[4], t[4], r[4]; QConj(q, c); QMul(q, p, t); QMul(t, c, r); o[0] = r[0]; o[1] = r[1]; o[2] = r[2]; }
static float QAng(const float* a, const float* b) { const float d = fabsf(a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]); return 2.0f * acosf((std::min)(1.0f, d)) * 57.29578f; }
static bool QOk(const float* q) { const float n = q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]; return n > 0.5f && n < 2.0f; }
static void ExprCaps(float& capDeg, float& capMm, const char*& capWhy) {
    if (g_cfg.live[350][0] > 2.5f) { capDeg = std::clamp(g_cfg.live[422][2], 5.0f, 90.0f); capMm = std::clamp(g_cfg.live[422][3], 1.0f, 50.0f); capWhy = "control total: z422 / w422"; }
    else if (g_cfg.optExprBlindaje) { capDeg = 40.1f; capMm = 20.0f; capWhy = "blindaje de la paleta"; }
    else { capDeg = 0.0f; capMm = 0.0f; capWhy = "sin tope (ni control total ni blindaje)"; }
}
// el personaje con la cabeza mas cerca de la camara; n = cuantos personajes publicados
static bool ExprNearest(ExprCharPose& out, int& n, float& distM) {
    static ExprCharPose P[24]; n = ExprBonesPoses(P, 24); if (n <= 0) return false;
    std::vector<float> S; const bool sOk = NamedCBRead("SceneCB", S) && S.size() >= 84;
    int best = 0; float bd = 1e18f;
    for (int i = 0; i < n; i++) { if (!P[i].worldOk || !sOk) continue; float w[3];
        for (int k = 0; k < 3; k++) w[k] = P[i].W[k * 4 + 0] * P[i].headT[0] + P[i].W[k * 4 + 1] * P[i].headT[1] + P[i].W[k * 4 + 2] * P[i].headT[2] + P[i].W[k * 4 + 3];
        const float d = (w[0] - S[80]) * (w[0] - S[80]) + (w[1] - S[81]) * (w[1] - S[81]) + (w[2] - S[82]) * (w[2] - S[82]); if (d < bd) { bd = d; best = i; } }
    out = P[best]; distM = bd < 1e17f ? sqrtf(bd) : -1.0f; return true;
}
static void ExprRows(const ExprCharPose& P, BoneRow* R, float capDeg, float capMm) {
    const bool hOk = QOk(P.headQ) && QOk(P.headRestQ); float hc[4], hrc[4]; QConj(P.headQ, hc); QConj(P.headRestQ, hrc);
    for (int d = 0; d < kExprBones; d++) { const ExprCharPose::Bone& b = P.b[d]; BoneRow& r = R[d]; r = BoneRow(); if (!b.has || !hOk || !QOk(b.bq) || !QOk(b.rq)) continue;
        r.has = true;
        float v[3], pg[3], pr[3], pm[3], qg[4], qr[4];
        for (int k = 0; k < 3; k++) v[k] = b.bt[k] - P.headT[k]; QRot(hc, v, pg);
        for (int k = 0; k < 3; k++) v[k] = b.rt[k] - P.headRestT[k]; QRot(hrc, v, pr);
        r.gMm = 1000.0f * sqrtf((pg[0] - pr[0]) * (pg[0] - pr[0]) + (pg[1] - pr[1]) * (pg[1] - pr[1]) + (pg[2] - pr[2]) * (pg[2] - pr[2]));
        QMul(hc, b.bq, qg); QMul(hrc, b.rq, qr); r.gDeg = QAng(qg, qr);
        if (b.moved && QOk(b.nq)) {
            for (int k = 0; k < 3; k++) v[k] = b.nt[k] - P.headT[k]; QRot(hc, v, pm);
            r.mMm = 1000.0f * sqrtf((pm[0] - pg[0]) * (pm[0] - pg[0]) + (pm[1] - pg[1]) * (pm[1] - pg[1]) + (pm[2] - pg[2]) * (pm[2] - pg[2]));
            r.mDeg = QAng(b.nq, b.bq);
            if (capDeg > 0.0f) { r.capR = r.mDeg >= capDeg * 0.97f; r.capT = r.mMm >= (capMm + 120.0f * (std::min)(r.mDeg, capDeg) / 57.29578f) * 0.97f; }
        } }
}
static const char* BoneEs(const char* n, char* out, size_t sz) {
    static const struct { const char* k; const char* es; } kT[] = { { "skf_jaw", "mandibula" }, { "skf_lip_b", "labio de abajo" }, { "skf_lip_t", "labio de arriba" }, { "skf_lip_s", "comisura" },
        { "skf_lip_volume", "volumen del labio" }, { "skf_cheek_s", "mejilla baja" }, { "skf_cheek", "pomulo" }, { "skf_doublechin", "papada" }, { "skf_nosewing", "ala de la nariz" },
        { "skf_nose", "nariz" }, { "skf_nasolabialfold", "surco nasolabial" }, { "skf_orbicularisoculi", "ojera" }, { "skf_eyelid_t", "parpado de arriba" }, { "skf_eyelid_b", "parpado de abajo" },
        { "skf_brow_i", "ceja (adentro)" }, { "skf_brow_o", "ceja (afuera)" }, { "skf_glabella", "entrecejo" }, { "skf_eye", "globo del ojo" } };
    const char* es = n; size_t bl = 0;
    for (auto& t : kT) { const size_t l = strlen(t.k); if (!strncmp(n, t.k, l) && l > bl) { es = t.es; bl = l; } }
    const size_t L = strlen(n); const char* side = (L > 2 && n[L - 2] == '_') ? (n[L - 1] == 'l' ? " izq." : n[L - 1] == 'r' ? " der." : n[L - 1] == 'c' ? " centro" : "") : "";
    snprintf(out, sz, "%s%s", TRS(es), TRS(side)); return out;
}
static const struct { int idx, comp; const char* name; } kGest[] = {
    { 355, 0, "enojo" }, { 355, 1, "sonrisa" }, { 355, 2, "asombro" }, { 355, 3, "hablar" }, { 356, 0, "grito" }, { 356, 1, "puchero" }, { 361, 0, "cejas" }, { 361, 1, "mordida" },
    { 361, 2, "mandibula de costado" }, { 361, 3, "media sonrisa" }, { 362, 0, "cachetes" }, { 362, 1, "beso" }, { 362, 2, "desprecio" }, { 362, 3, "una ceja" }, { 347, 0, "abrir la boca" },
    { 391, 0, "ojos cerrar / abrir" }, { 350, 2, "lengua afuera" } };

static void ExprPanel() {
    ExprCharPose P; int n = 0; float dist = -1.0f;
    LineC(kHead, "%s", TRS("EXPRESIONES: huesos de la cara"));
    static const char* const kHow[] = { "por shader", "por huesos", "por huesos + parpados", "por huesos: control total" };
    Line(TRS("Gestos mas marcados x340 = %.0f (ganancia y340 = %.2f)  |  modo x350 = %s"), g_cfg.live[340][0], g_cfg.live[340][1], TRS(kHow[std::clamp((int)lroundf(g_cfg.live[350][0]), 0, 3)]));
    if (g_cfg.live[340][0] < 0.5f || g_cfg.live[350][0] < 0.5f) LineC(kBad, "%s", TRS("  los gestos por huesos del mod estan APAGADOS (hace falta x340 = Si y x350 = Por huesos)"));
    { std::string g; char b[64]; for (auto& k : kGest) { const float v = g_cfg.live[k.idx][k.comp]; if (fabsf(v) < 0.005f) continue; snprintf(b, sizeof b, "%s%s %.2f", g.empty() ? "" : ", ", TRS(k.name), v); g += b; }
      Line(TRS("Gestos del mod puestos: %s"), g.empty() ? TRS("ninguno (solo lo que hace el juego)") : g.c_str()); }
    if (!ExprNearest(P, n, dist)) { LineC(kBad, "%s", TRS("No hay ningun personaje con la cara publicada (acercar la camara a un jugador)")); return; }
    float capDeg, capMm; const char* why; ExprCaps(capDeg, capMm, why);
    if (dist >= 0.0f) Line(TRS("Personajes con cara: %d  |  se muestra el mas cercano (a %.1f m, jugador %u)"), n, dist, P.pid); else Line(TRS("Personajes con cara: %d"), n);
    if (capDeg > 0.0f) Line(TRS("Tope del mod por hueso: %.0f grados y %.0f mm (%s)"), capDeg, capMm, TRS(why)); else LineC(kDim, TRS("Tope del mod por hueso: %s"), TRS(why));
    BoneRow R[kExprBones]; ExprRows(P, R, capDeg, capMm);
    int atCap = 0, moved = 0; for (auto& r : R) { if (r.capR || r.capT) atCap++; if (r.has && (r.mMm > 0.05f || r.mDeg > 0.05f)) moved++; }
    LineC(atCap ? kBad : kOk, TRS("Huesos que mueve el mod: %d  |  al tope: %d"), moved, atCap);
    if (ImGui::BeginTable("##dvexpr", 6, ImGuiTableFlags_SizingFixedFit | ImGuiTableFlags_RowBg)) {
        ImGui::TableSetupColumn(TRS("hueso")); ImGui::TableSetupColumn(TRS("juego mm")); ImGui::TableSetupColumn(TRS("juego grados")); ImGui::TableSetupColumn(TRS("mod mm")); ImGui::TableSetupColumn(TRS("mod grados")); ImGui::TableSetupColumn(TRS("limite"));
        ImGui::TableHeadersRow();
        for (int d = 0; d < kExprBones; d++) { const BoneRow& r = R[d]; if (!r.has) continue; char nb[64];
            const bool cap = r.capR || r.capT, act = r.gMm > 0.3f || r.gDeg > 0.5f || r.mMm > 0.05f || r.mDeg > 0.05f;
            ImGui::TableNextRow(); const ImVec4 c = cap ? kBad : (act ? ImVec4(1, 1, 1, 1) : kDim);
            ImGui::TableNextColumn(); ImGui::TextColored(c, "%s", BoneEs(ExprBoneName(d), nb, sizeof nb));
            ImGui::TableNextColumn(); ImGui::TextColored(c, "%5.1f", r.gMm); ImGui::TableNextColumn(); ImGui::TextColored(c, "%5.1f", r.gDeg);
            ImGui::TableNextColumn(); ImGui::TextColored(c, "%5.1f", r.mMm); ImGui::TableNextColumn(); ImGui::TextColored(c, "%5.1f", r.mDeg);
            ImGui::TableNextColumn(); ImGui::TextColored(c, "%s", cap ? TRS(r.capR && r.capT ? "TOPE giro y corrimiento" : r.capR ? "TOPE de giro" : "TOPE de corrimiento") : ""); }
        ImGui::EndTable(); }
    LineC(kDim, "%s", TRS("juego = lo que mueve la animacion del juego respecto del reposo; mod = lo que suma el mod encima"));
    LineC(kDim, "%s", TRS("parpados: giro del parpado de arriba = cuanto cierra el ojo; mandibula: giro = cuanto abre la boca"));
}
} // namespace

// ---------------------------------------------------------------- API

// ---------------------------------------------------------------- (20/12) VISTA DEBUG REAL
// Agustin: "no solo colores en pantalla vista debug real", "mas texto en pantalla", "ahorrame el trabajo de probar vistas y mover camaras",
// "nombre, valores de velocidad, ... de la pelota, valores cargados por el estadio", "limites de memoria". Mientras corre la prueba Debug de
// recorrido (PruebaProbeDeep) se dibuja SOBRE la escena: una etiqueta pegada a cada jugador (nombre, distancia, velocidad, si tiene caja de
// sombra propia y en que cascada, si su cara tiene SSS en textura), la pelota con su velocidad, la flecha del sol y el largo de la sombra, y
// un tablero con el grafico de tiempo de cuadro, ms de la placa por efecto, memoria, lo que se recalcula por segundo, sol, sombras y SSS
static bool HudPV(float M[16]) {
    for (int tries = 0; tries < 3; tries++) { const unsigned a = g_camSeq.load(std::memory_order_acquire); if (a & 1u) continue;
        for (int i = 0; i < 16; i++) M[i] = g_camPV[i].load(std::memory_order_relaxed);
        if (g_camSeq.load(std::memory_order_acquire) == a) return a != 0 && Now() - g_camT.load(std::memory_order_relaxed) < 0.5; }
    return false;
}
static bool HudProj(const float* M, const float* w, ImVec2& out, float* depth = nullptr) {
    const float cx = M[0] * w[0] + M[1] * w[1] + M[2] * w[2] + M[3], cy = M[4] * w[0] + M[5] * w[1] + M[6] * w[2] + M[7], cw = M[12] * w[0] + M[13] * w[1] + M[14] * w[2] + M[15];
    if (!(cw > 0.05f)) return false; const float x = cx / cw, y = cy / cw; if (fabsf(x) > 1.1f || fabsf(y) > 1.1f) return false;
    const ImGuiViewport* vp = ImGui::GetMainViewport(); out = ImVec2(vp->Pos.x + (0.5f + 0.5f * x) * vp->Size.x, vp->Pos.y + (0.5f - 0.5f * y) * vp->Size.y); if (depth) *depth = cw; return true;
}
// (24/12 tc7k1c, Agustin: "al marcar donde estan los jugadores con su nombre la pelota ... mucho texto vibra") cada etiqueta recuerda su lugar, su
// ancho y su texto. La matriz de la camara trae el corrimiento del antialiasing del juego (cambia en cada cuadro) y el cartel se centraba con el
// ancho del texto: temblaba aunque el jugador estuviera quieto. Ahora menos de 1.5 px no la mueve, lo demas se sigue suave, siempre en pixeles
// enteros; los numeros se refrescan 3 veces por segundo y el ancho solo crece (se achica al segundo y medio)
struct HudTag { ImVec2 p = ImVec2(0, 0); float w = 0; double seen = 0, tTxt = 0, tW = 0; const void* who = nullptr; int n = 0; char l[3][96] = {}; ImU32 c[3] = {}; };
static HudTag s_tag[kCharSlots + 1];   // la ultima es la pelota
static void HudLabel(ImDrawList* dl, HudTag& g, const void* who, ImVec2 at, const char* const* lines, const ImU32* cols, int n) {
    const double nw = Now(); const bool nuevo = g.who != who || nw - g.seen > 0.3; g.who = who; g.seen = nw;
    if (nuevo || n != g.n || nw - g.tTxt > 0.33) { g.tTxt = nw; g.n = n; for (int i = 0; i < n; i++) { snprintf(g.l[i], sizeof g.l[i], "%s", lines[i]); g.c[i] = cols[i]; } }
    const float dx = at.x - g.p.x, dy = at.y - g.p.y, d = sqrtf(dx * dx + dy * dy);
    if (nuevo || d > 120.0f) g.p = at;
    else if (d > 1.5f) { const float s = (std::min)(1.0f, 0.25f + d / 24.0f); g.p.x += dx * s; g.p.y += dy * s; }
    const float lh = ImGui::GetTextLineHeight(); float w = 0; for (int i = 0; i < n; i++) w = (std::max)(w, ImGui::CalcTextSize(g.l[i]).x);
    if (nuevo || w >= g.w || nw - g.tW > 1.5) { g.w = w; g.tW = nw; }
    const float px = floorf(g.p.x + 0.5f), py = floorf(g.p.y + 0.5f), hw = floorf(g.w * 0.5f + 0.5f);
    const ImVec2 a(px - hw - 4.0f, py - floorf(lh * n + 6.5f)), e(px + hw + 4.0f, py - 2.0f);
    dl->AddRectFilled(a, e, IM_COL32(0, 0, 0, 170), 3.0f); dl->AddLine(ImVec2(px, py - 2.0f), ImVec2(px, py + 10.0f), IM_COL32(255, 255, 255, 160));
    for (int i = 0; i < n; i++) dl->AddText(ImVec2(a.x + 4.0f, a.y + 2.0f + floorf(lh * i)), g.c[i], g.l[i]);
}
static struct { void* node = nullptr; float pos[3] = {}; double t = 0; float speed = 0; } s_hudSp[kCharSlots];
static struct { float pos[3] = {}; double t = 0; float speed = 0; bool ok = false; } s_hudBall;
static float s_hudFt[120] = {}; static int s_hudFtN = 0; static double s_hudLast = 0;
static void HudDraw(bool menuOpen) {
    const double nw = Now(); if (s_hudLast > 0) { s_hudFt[s_hudFtN % 120] = (float)((nw - s_hudLast) * 1000.0); s_hudFtN++; } s_hudLast = nw;
    const ImGuiViewport* vp = ImGui::GetMainViewport(); const float k = (std::max)(0.6f, vp->Size.y / 1080.0f);
    ImDrawList* dl = ImGui::GetBackgroundDrawList(); float M[16]; const bool pv = HudPV(M);
    const ImU32 cW = IM_COL32(255, 255, 255, 255), cOk = IM_COL32(128, 235, 150, 255), cBad = IM_COL32(255, 115, 100, 255), cDim = IM_COL32(190, 195, 205, 255), cHead = IM_COL32(255, 220, 115, 255);
    const SunProbe su = g_sunProbe; const bool sunOk = su.ok && nw - su.t < 5.0;
    if (pv) {
        // jugadores
        static CharInfo ci[kCharSlots]; static bool alive[kCharSlots]; CharSnapshot(ci, alive);
        static FaceHud fh[32]; const int nf = FaceDistHud(fh, 32);
        const void* subj = PruebaSubjectNode();   // (20/12, Agustin: "que se centre en un solo jugador") datos completos solo del jugador seguido
        struct R { float d; int sl; float pos[3]; }; std::vector<R> rs;
        for (int sl = 0; sl < kCharSlots; sl++) { if (!alive[sl] || !ci[sl].node) { s_hudSp[sl].node = nullptr; continue; } R r; r.sl = sl; if (!CharNodeWorldPos(ci[sl].node, r.pos)) continue;
            auto& sp = s_hudSp[sl]; if (sp.node != ci[sl].node) { sp.node = ci[sl].node; sp.t = nw; sp.speed = 0; for (int i = 0; i < 3; i++) sp.pos[i] = r.pos[i]; }
            else if (nw - sp.t > 0.25) { const float dx = r.pos[0] - sp.pos[0], dz = r.pos[2] - sp.pos[2]; sp.speed = sqrtf(dx * dx + dz * dz) / (float)(nw - sp.t); sp.t = nw; for (int i = 0; i < 3; i++) sp.pos[i] = r.pos[i]; }
            const float d[3] = { r.pos[0] - g_eyePos[0], r.pos[1] + 0.9f - g_eyePos[1], r.pos[2] - g_eyePos[2] }; r.d = sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]); if (r.d < 45.0f || ci[sl].node == subj) rs.push_back(r); }
        { const double tn = nw; auto dk = [tn](const R& x) { return x.d - (tn - s_tag[x.sl].seen < 0.3 ? 1.5f : 0.0f); };   // la que ya se ve tiene 1.5 m de ventaja: no entran y salen en el limite de las 12
          std::sort(rs.begin(), rs.end(), [&](const R& a, const R& b) { return dk(a) < dk(b); }); }
        int shown = 0; const float* nearPos = nullptr;   // (20/12, Agustin: "que se centre en un solo jugador") datos completos solo del jugador seguido
        for (auto& r : rs) { if (shown >= 12 && !(subj && ci[r.sl].node == subj)) continue; const float top[3] = { r.pos[0], r.pos[1] + 1.95f, r.pos[2] }; ImVec2 at; if (!HudProj(M, top, at)) continue;
            const bool isSub = subj && ci[r.sl].node == subj; if (isSub || (!subj && !nearPos)) nearPos = r.pos;
            char l0[96], l1[96], l2[96]; int cas = -1; const int hs = HeadShadowSlotOfNode(ci[r.sl].node, &cas);
            snprintf(l0, sizeof l0, "%s%s  %.1f m  %.1f m/s", isSub ? TRS("SEGUIDO: ") : "", ci[r.sl].name[0] ? ci[r.sl].name : TRS("(sin nombre)"), r.d, s_hudSp[r.sl].speed);
            if (hs >= 0) snprintf(l1, sizeof l1, TRS("sombra: caja %d, cascada %d"), hs + 1, cas + 1); else snprintf(l1, sizeof l1, "%s", TRS("sombra: solo mapa del estadio"));
            int fb = -1; float fbD = 0.7f; for (int i = 0; i < nf; i++) { const float dx = fh[i].p[0] - r.pos[0], dz = fh[i].p[2] - r.pos[2]; const float dd = sqrtf(dx * dx + dz * dz); if (dd < fbD) { fbD = dd; fb = i; } }
            float wgt = 0; const int ss = fb >= 0 ? SkinTexHudSlot(fh[fb].id, &wgt) : -1;
            if (fb < 0) snprintf(l2, sizeof l2, "%s", TRS("cara: sin distancia medida"));
            else if (ss >= 0) snprintf(l2, sizeof l2, TRS("SSS cara: textura, cuadro %d (peso %.2f)"), ss + 1, wgt); else snprintf(l2, sizeof l2, TRS("SSS cara: solo pantalla (%.1f m)"), fh[fb].d);
            const char* ls[3] = { l0, l1, l2 }; const ImU32 cs[3] = { isSub ? cHead : cW, hs >= 0 ? cOk : cDim, ss >= 0 ? cOk : (fb < 0 ? cBad : cDim) }; HudLabel(dl, s_tag[r.sl], ci[r.sl].node, at, ls, cs, isSub ? 3 : subj ? 1 : (r.d < (s_tag[r.sl].n == 3 ? 27.0f : 25.0f) ? 3 : 1)); shown++; }
        // pelota
        float bp[3]; if (PitchBallPosFresh(bp, 1.0)) {
            if (!s_hudBall.ok) { s_hudBall.ok = true; s_hudBall.t = nw; s_hudBall.speed = 0; for (int i = 0; i < 3; i++) s_hudBall.pos[i] = bp[i]; }
            else if (nw - s_hudBall.t > 0.2) { float q = 0; for (int i = 0; i < 3; i++) { const float dd = bp[i] - s_hudBall.pos[i]; q += dd * dd; s_hudBall.pos[i] = bp[i]; } s_hudBall.speed = sqrtf(q) / (float)(nw - s_hudBall.t); s_hudBall.t = nw; }
            const float bt[3] = { bp[0], bp[1] + 0.35f, bp[2] }; ImVec2 at; if (HudProj(M, bt, at)) { char l0[64]; snprintf(l0, sizeof l0, TRS("pelota  %.1f m/s  alto %.2f m"), s_hudBall.speed, bp[1]); const char* ls[1] = { l0 }; const ImU32 cs[1] = { cHead }; HudLabel(dl, s_tag[kCharSlots], &s_hudBall, at, ls, cs, 1); } }
        else s_hudBall.ok = false;
        // sol: desde el jugador mas cercano, la flecha hacia el sol y su sombra en el piso
        if (sunOk && nearPos) { const float base[3] = { nearPos[0], nearPos[1] + 0.02f, nearPos[2] }, head[3] = { nearPos[0], nearPos[1] + 1.8f, nearPos[2] };
            const float toSun[3] = { head[0] + su.w[0] * 1.5f, head[1] + su.w[1] * 1.5f, head[2] + su.w[2] * 1.5f };
            const float len = su.w[1] > 0.03f ? 1.8f / su.w[1] : 40.0f; const float tip[3] = { head[0] - su.w[0] * len, base[1], head[2] - su.w[2] * len };
            ImVec2 a, b, c, e; const bool pa = HudProj(M, head, a), pb = HudProj(M, toSun, b), pc = HudProj(M, base, c), pe = HudProj(M, tip, e);
            if (pa && pb) { dl->AddLine(a, b, IM_COL32(255, 210, 60, 255), 2.5f * k); dl->AddCircleFilled(b, 6.0f * k, IM_COL32(255, 210, 60, 255)); dl->AddText(ImVec2(b.x + 8.0f * k, b.y - 8.0f * k), IM_COL32(255, 220, 115, 255), TRS("hacia el sol")); }
            if (pc && pe) { dl->AddLine(c, e, IM_COL32(90, 170, 255, 255), 2.5f * k); char t[64]; snprintf(t, sizeof t, TRS("sombra esperada %.1f m"), sqrtf((tip[0] - base[0]) * (tip[0] - base[0]) + (tip[2] - base[2]) * (tip[2] - base[2]))); dl->AddText(ImVec2(e.x + 6.0f * k, e.y), IM_COL32(150, 200, 255, 255), t); } }
    }
    // tablero
    ImGui::SetNextWindowPos(ImVec2(menuOpen ? vp->Pos.x + 14.0f * k : vp->Pos.x + vp->Size.x - 14.0f * k, vp->Pos.y + 14.0f * k), ImGuiCond_Always, ImVec2(menuOpen ? 0.0f : 1.0f, 0.0f));
    static Hold s_hh; const char* st0 = PruebaStepLabel(); uint64_t kh = 1469598103934665603ull; for (const char* q = st0 ? st0 : ""; *q; q++) kh = (kh ^ (unsigned char)*q) * 1099511628211ull;
    const float maxH = vp->Size.y - 28.0f * k; ImGui::SetNextWindowSizeConstraints(ImVec2(560.0f * k, (std::min)(s_hh.minH, maxH)), ImVec2(560.0f * k, maxH)); ImGui::SetNextWindowBgAlpha(0.72f);
    if (ImGui::Begin("##pes21fx_debughud", nullptr, ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoInputs | ImGuiWindowFlags_NoNav | ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoFocusOnAppearing |
            ImGuiWindowFlags_NoBringToFrontOnFocus | ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoMove)) {
        ImGui::SetWindowFontScale(0.88f); ImGui::PushTextWrapPos(540.0f * k); HoldBegin(s_hh, kh);
        LineC(kHead, "%s", TRS("VISTA DEBUG COMPLETA")); { const char* st = PruebaStepLabel(); const float y0 = ImGui::GetCursorPosY(); if (st && *st) ImGui::TextWrapped("%s: %s", TRS("Paso"), st);
          const float fin = y0 + 3.0f * ImGui::GetTextLineHeightWithSpacing(); if (ImGui::GetCursorPosY() < fin) ImGui::SetCursorPosY(fin); }   // siempre 3 renglones: lo de abajo no sube ni baja con cada paso
        if (!pv) LineC(kBad, "%s", TRS("sin matriz de camara de la escena: no hay etiquetas sobre los jugadores"));
        { float ord[120]; const int n = (std::min)(s_hudFtN, 120); float mx = 1.0f; for (int i = 0; i < n; i++) { ord[i] = s_hudFt[(s_hudFtN - n + i) % 120]; mx = (std::max)(mx, ord[i]); }
          char ov[64]; snprintf(ov, sizeof ov, TRS("cuadro: hasta %.0f ms"), mx); ImGui::PlotLines("##ft", ord, n, 0, ov, 0.0f, (std::max)(33.0f, mx), ImVec2(360.0f * k, 46.0f * k)); }
        if (s_lv.ok) {
            LineC(s_lv.worst > 2.5 * 1000.0 / (std::max)(1.0, s_lv.fps) ? kBad : kOk, TRS("%.1f cuadros por segundo (%.1f ms), peor cuadro %.1f ms"), s_lv.fps, 1000.0 / (std::max)(1.0, s_lv.fps), s_lv.worst);
            Line(TRS("Placa: %.1f ms por cuadro"), s_lv.gpu);
            static bool zoneOn[kGpuZoneN] = {}; for (int z = 0; z < kGpuZoneN; z++) if (zoneOn[z] = zoneOn[z] || s_lv.zone[z] > 0.05) {   /* la que aparecio una vez se queda */ char ov[80]; snprintf(ov, sizeof ov, "%s %.2f ms", TRS(kLvZone[z]), s_lv.zone[z]); ImGui::ProgressBar((float)(std::min)(1.0, s_lv.zone[z] / 8.0), ImVec2(360.0f * k, ImGui::GetTextLineHeight() + 2.0f), ov); }
        }
        { double use = 0, bud = 0, peak = 0; GpuMeterMem(use, bud, peak); if (bud > 1) { char ov[96]; snprintf(ov, sizeof ov, TRS("memoria de la placa %.0f de %.0f MB (pico %.0f)"), use, bud, peak);
            ImGui::PushStyleColor(ImGuiCol_PlotHistogram, use > 0.9 * bud ? ImVec4(0.9f, 0.3f, 0.25f, 1.0f) : ImVec4(0.3f, 0.65f, 0.4f, 1.0f)); ImGui::ProgressBar((float)(use / bud), ImVec2(360.0f * k, ImGui::GetTextLineHeight() + 2.0f), ov); ImGui::PopStyleColor(); } }
        if (s_lv.ok) { ImGui::Spacing(); LineC(kHead, "%s", TRS("Se recalcula (por segundo / por cuadro)"));
            for (int c = 0; c < kDcN; c++) LineC(s_lv.rate[c] > 0 ? kOk : kBad, "  %s: %.0f / %.2f%s", TRS(kLvCnt[c]), s_lv.rate[c], s_lv.perFrame[c], s_lv.rate[c] > 0 ? "" : TRS("   NO CORRE")); }
        ImGui::Spacing(); LineC(kHead, "%s", TRS("Sol y sombras")); SunLines();
        if (sunOk) Line(TRS("La luz llega a %.0f grados de donde mira la camara (180 = contraluz)  |  color %.2f %.2f %.2f x %.2f"), fabsf(remainderf(su.az - su.cam, 360.0f)), su.col[0], su.col[1], su.col[2], su.col[3]);
        Wrapped(HeadShadowProbeText(), ImVec4(0.9f, 0.9f, 0.9f, 1.0f));
        ImGui::Spacing(); LineC(kHead, "%s", TRS("SSS de la piel"));
        LineC(g_eyeValid ? kOk : kBad, TRS("Camara %s  |  caras con SSS en textura %.0f  |  cuerpos %.0f"), TRS(g_eyeValid ? "valida" : "SIN DATOS (no puede medir distancias)"), g_cfg.live[626][2], g_cfg.live[722][2]);
        Wrapped("Cara: " + SkinTexProbeText(), kDim); Wrapped("Distancia: " + FaceDistProbeText(), kDim); Wrapped("Cuerpo: " + BodyTexProbeText(), kDim);
        { const MatchInfo& mi = g_cfg.match; ImGui::Spacing(); LineC(kHead, "%s", TRS("Escena")); Line(TRS("Estadio %d, %s, %s  |  viento %.1f m/s"), mi.stadium, TRS(mi.timeofday == 1 ? "noche" : mi.timeofday == 0 ? "dia" : "hora ?"),
            TRS(mi.weather == 1 ? "lluvia" : mi.weather == 2 ? "nieve" : mi.weather == 0 ? "despejado" : "clima ?"), g_windNow.speed); }
        HoldEnd(); ImGui::PopTextWrapPos(); s_hh.minH = (std::max)(s_hh.minH, ImGui::GetWindowSize().y);
    }
    ImGui::End();
}

bool DebugVistaWanted() { return DebugActiveCount() > 0 || ExprWanted() || PruebaProbeDeep(); }

// hooks.cpp (Present, con la copia del cuadro de antes del menu): lectura para los porcentajes
void DebugVistaPresent(ID3D11Texture2D* frame) {
    s_active = ActiveView();
    if (!g_dev.dev || !g_dev.imm) return;
    if (s_pending > 0) {   // la copia de hace unos cuadros: se lee sin esperar a la placa
        if (++s_pending < 3) return;
        D3D11_MAPPED_SUBRESOURCE m;
        if (s_st && SUCCEEDED(g_dev.imm->Map(s_st, 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m))) { if (s_pendView && s_pendView == s_active) ReadShare(*s_pendView, m); g_dev.imm->Unmap(s_st, 0); s_pending = 0; }
        else if (s_pending > 40) s_pending = 0;
        return;
    }
    if (!s_active || !frame) { s_shareOk = false; return; }
    bool anyCol = false; for (int i = 0; i < KeyCount(*s_active); i++) if (s_active->k[i].col >= 0) anyCol = true;
    if (!anyCol || ++s_tick % 10) return;
    D3D11_TEXTURE2D_DESC d; frame->GetDesc(&d);
    if (!s_st || s_stW != d.Width || s_stH != d.Height || s_stF != d.Format) {
        if (s_st) { s_st->Release(); s_st = nullptr; }
        D3D11_TEXTURE2D_DESC sd = d; sd.Usage = D3D11_USAGE_STAGING; sd.BindFlags = 0; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ; sd.MiscFlags = 0; sd.MipLevels = 1; sd.ArraySize = 1; sd.SampleDesc.Count = 1; sd.SampleDesc.Quality = 0;
        if (d.MipLevels != 1 || d.SampleDesc.Count != 1 || FAILED(g_dev.dev->CreateTexture2D(&sd, nullptr, &s_st))) { s_st = nullptr; return; }
        s_stW = d.Width; s_stH = d.Height; s_stF = d.Format;
    }
    g_dev.imm->CopyResource(s_st, frame); s_pending = 1; s_pendView = s_active;
}

// overlay.cpp (dentro del cuadro de ImGui): el cartel
void DebugVistaDraw(bool menuOpen) {
    const View* v = ActiveView(); const bool expr = ExprWanted();
    const bool hud = PruebaProbeDeep();
    if (v || hud) LiveTick();
    if (hud) HudDraw(menuOpen);   // (20/12) vista debug real: etiquetas sobre la escena + tablero
    // vistas sin leyenda propia: al menos el nombre
    std::vector<const DebugParam*> other;
    for (int i = 0; i < DebugParamCount(); i++) { const DebugParam& d = DebugParamAt(i); if (!DebugIsOn(d, g_cfg.live[d.idx][d.comp])) continue;
        if (v && d.idx == v->idx && d.comp == v->comp) continue; if (d.idx == 641 && d.comp == 2) continue; other.push_back(&d); }
    if (!v && !expr && other.empty()) return;
    const ImGuiViewport* vp = ImGui::GetMainViewport(); const float k = (std::max)(0.6f, vp->Size.y / 1080.0f);
    ImGui::SetNextWindowPos(ImVec2(menuOpen ? vp->Pos.x + vp->Size.x - 14.0f * k : vp->Pos.x + 14.0f * k, vp->Pos.y + 14.0f * k), ImGuiCond_Always, ImVec2(menuOpen ? 1.0f : 0.0f, 0.0f));
    static Hold s_hv; const float maxH = vp->Size.y - 28.0f * k; const uint64_t kv = v ? (uint64_t)(v - kViews) + 1 : 0; if (kv != s_hv.key) s_hv.minH = 0;
    ImGui::SetNextWindowSizeConstraints(ImVec2(640.0f * k, (std::min)(s_hv.minH, maxH)), ImVec2(640.0f * k, maxH));
    ImGui::SetNextWindowBgAlpha(0.74f);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowRounding, 6.0f * k); ImGui::PushStyleVar(ImGuiStyleVar_ItemSpacing, ImVec2(6.0f * k, 3.0f * k));
    if (ImGui::Begin("##pes21fx_debugvista", nullptr, ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoInputs | ImGuiWindowFlags_NoNav | ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoFocusOnAppearing |
            ImGuiWindowFlags_NoBringToFrontOnFocus | ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoMove)) {
        ImGui::SetWindowFontScale(0.92f);
        ImGui::PushTextWrapPos(620.0f * k); HoldBegin(s_hv, kv);
        if (v) {
            ImGui::SetWindowFontScale(1.15f); LineC(kHead, "%s", TRS(v->title)); ImGui::SetWindowFontScale(0.92f);
            ImGui::TextWrapped("%s", TRS(v->what));
            ImGui::Spacing();
            const int nk = KeyCount(*v); const bool pct = s_shareOk && s_shareView == v && Now() - s_shareT < 3.0; bool anyCol = false;
            const float sw = ImGui::GetTextLineHeight();
            for (int i = 0; i < nk; i++) { const Key& ky = v->k[i];
                if (ky.col == -1) { LineC(kDim, "     %s", TRS(ky.txt)); continue; }
                anyCol = true;
                const ImVec2 p = ImGui::GetCursorScreenPos(); ImDrawList* dl = ImGui::GetWindowDrawList();
                if (ky.col == kGrayAny) { dl->AddRectFilledMultiColor(p, ImVec2(p.x + sw, p.y + sw), IM_COL32(40, 40, 40, 255), IM_COL32(200, 200, 200, 255), IM_COL32(200, 200, 200, 255), IM_COL32(40, 40, 40, 255)); }
                else dl->AddRectFilled(p, ImVec2(p.x + sw, p.y + sw), IM_COL32((int)(Enc((ky.col >> 16) & 255) * 255), (int)(Enc((ky.col >> 8) & 255) * 255), (int)(Enc(ky.col & 255) * 255), 255));
                dl->AddRect(p, ImVec2(p.x + sw, p.y + sw), IM_COL32(255, 255, 255, 110));
                ImGui::Dummy(ImVec2(sw, sw)); ImGui::SameLine();
                if (pct) { ImGui::Text("%4.1f %%", s_share[i]); ImGui::SameLine(); }
                ImGui::TextUnformatted(TRS(ky.txt)); }
            if (anyCol && pct && s_share[10] > 0.5f) LineC(kDim, TRS("     %4.1f %%  otros colores (mezclas, bordes, cielo)"), s_share[10]);
            if (anyCol) LineC(kDim, "%s", TRS(pct ? "% = parte de la pantalla con ese color (aproximado)" : "midiendo que parte de la pantalla ocupa cada color..."));
            ImGui::Spacing(); ImGui::Separator(); ImGui::Spacing();
            ViewLines(*v);
            LiveLines(*v);
            if (const char* sr = SrcFor(*v)) { ImGui::Spacing(); ImGui::PushStyleColor(ImGuiCol_Text, kDim); ImGui::TextWrapped("%s", TRS(sr)); ImGui::PopStyleColor(); }
        }
        if (!other.empty()) { if (v) { ImGui::Spacing(); ImGui::Separator(); }
            for (auto* d : other) LineC(kHead, TRS("Vista prendida: %s (%c%d = %g)"), TRS(d->name), "xyzw"[d->comp], d->idx, g_cfg.live[d->idx][d->comp]); }
        if (expr) { if (v || !other.empty()) { ImGui::Spacing(); ImGui::Separator(); ImGui::Spacing(); } ExprPanel(); }
        HoldEnd(); ImGui::PopTextWrapPos(); s_hv.minH = (std::max)(s_hv.minH, ImGui::GetWindowSize().y);
    }
    ImGui::End(); ImGui::PopStyleVar(2);
}

// la leyenda con los porcentajes en texto (pruebacompleta.cpp la guarda con los datos de cada foto de una vista)
std::string DebugVistaText() {
    const View* v = s_active ? s_active : ActiveView(); if (!v) return std::string();
    std::string o = std::string(v->title) + ": "; char b[200]; const bool pct = s_shareOk && s_shareView == v && Now() - s_shareT < 3.0; const int nk = KeyCount(*v);
    for (int i = 0; i < nk; i++) { if (v->k[i].col == -1) continue; if (pct) snprintf(b, sizeof b, "%.1f %% %s; ", s_share[i], v->k[i].txt); else snprintf(b, sizeof b, "%s; ", v->k[i].txt); o += b; }
    if (pct) { snprintf(b, sizeof b, "%.1f %% otros", s_share[10]); o += b; }
    return o;
}

// sonda.csv de la prueba "Debug: expresiones": por hueso, juego mm / juego grados / mod mm / mod grados
std::string DebugVistaExprHeader() {
    std::string o = "personajes,distancia_m,jugador,x340,x350,tope_giro_grados,tope_corrimiento_mm,huesos_que_mueve_el_mod,huesos_al_tope,lista_al_tope";
    for (int d = 0; d < kExprBones; d++) { const char* n = ExprBoneName(d); for (const char* s : { "_juego_mm", "_juego_grados", "_mod_mm", "_mod_grados" }) { o += ","; o += n; o += s; } }
    return o;
}
std::string DebugVistaExprRow() {
    ExprCharPose P; int n = 0; float dist = -1.0f; char b[160]; std::string o;
    float capDeg, capMm; const char* why; ExprCaps(capDeg, capMm, why);
    if (!ExprNearest(P, n, dist)) { snprintf(b, sizeof b, "0,,,%.0f,%.0f,%.0f,%.0f,,,", g_cfg.live[340][0], g_cfg.live[350][0], capDeg, capMm); return b; }
    BoneRow R[kExprBones]; ExprRows(P, R, capDeg, capMm);
    int atCap = 0, moved = 0; std::string caps;
    for (int d = 0; d < kExprBones; d++) { const BoneRow& r = R[d]; if (r.capR || r.capT) { atCap++; if (!caps.empty()) caps += " "; caps += ExprBoneName(d); } if (r.has && (r.mMm > 0.05f || r.mDeg > 0.05f)) moved++; }
    snprintf(b, sizeof b, "%d,%.2f,%u,%.0f,%.0f,%.0f,%.0f,%d,%d,", n, dist, P.pid, g_cfg.live[340][0], g_cfg.live[350][0], capDeg, capMm, moved, atCap); o = b; o += caps;
    for (int d = 0; d < kExprBones; d++) { const BoneRow& r = R[d]; if (!r.has) { o += ",,,,"; continue; } snprintf(b, sizeof b, ",%.2f,%.2f,%.2f,%.2f", r.gMm, r.gDeg, r.mMm, r.mDeg); o += b; }
    return o;
}

} // namespace fx
