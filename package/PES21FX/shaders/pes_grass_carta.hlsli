// PES21 FX - tarjetas de matas al jugar (fila 917): cuentas que comparten el compute (cuantas matas pide la celda) y el VS (cuales quedan)
#ifndef PES_GRASS_CARTA_HLSLI
#define PES_GRASS_CARTA_HLSLI
#define PES_CARTA_CELDA 2.0
#define PES_CARTA_MAX 480u   // matas guardadas por celda (120 por m2); igual en grass.cpp (kCartaMax)
#define PES_CARTA_CRECE 2.2
// matas por m2 a 'd' metros de la camara: 120 hasta 15 m, 30 desde 60 m. Solo metros: girar o hacer zoom no cambia la cantidad
float PESCartaDens(float d) { return clamp(1800.0 / max(d, 0.1), 30.0, 120.0); }
// 1 cerca, 0 en el limite D0 (m): las matas se hunden en los ultimos 8 m (la base entra con 1 - esto, PESCardRest de pes_grass.hlsli)
float PESCartaNear(float d, float D0) { return saturate((D0 - d) / min(8.0, 0.3 * D0)); }
#endif
