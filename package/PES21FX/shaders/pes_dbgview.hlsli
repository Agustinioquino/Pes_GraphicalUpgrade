// PES21FX - vistas de diagnostico v3 (14/12 tc7k1c)
// Agustin: "haz que las vistas de rebote de luz y sol y grosor, sombras, cascadas, angulos de sol, resolucion de sombras sean mas precisas",
// "incluye mas vistas", "las vistas debug deberian ser extensas, informativas con texto, mostrar bien lo que deberia mostrar".
//
// Como estaban: cada pasada del sol pintaba el color de la vista en el buffer de LUZ, y la composicion (619b / f807) lo multiplicaba por el
// albedo, la oclusion y el SSS: "solo la sombra del sol" se veia como la imagen normal y las cascadas salian tenidas por la textura. Ademas
// w12 = 4 lo pisaba la composicion con la luz volumetrica (por eso "sombras de contacto" era una silueta oscura).
//
// Como quedan: la pasada del sol escribe el color de la vista x PES_DBG_K (16) y la composicion, con una de estas vistas prendida, muestra
// ese buffer / 16 tal cual, sin albedo ni oclusion (la luz de ambiente que se suma en el mismo buffer queda en 1/16: no se nota). Todo lo que
// no es dato va en "arcilla": gris segun la luz que recibe, para que se lea la forma. El texto de cada vista (que es cada color y los
// numeros del cuadro) lo dibuja la DLL (src/debugvista.cpp).
//
// Valores de w12: 2 rebote (composicion), 3 sol y grosor de piel, 4 sombras de contacto, 5 nubes (cielo), 6 cascadas, 7 sombra del sol con
// penumbra, 8 angulo del sol, 9 luz que cruza la piel, 10 luz del sol sin texturas, 11 luz volumetrica (composicion), -3 tamano del texel
// del mapa de sombras, 12 cobertura de sombras, 13 cobertura de piel, 14 rayos contra el mapa (22/12).
#ifndef PES_DBGVIEW_HLSLI
#define PES_DBGVIEW_HLSLI
#define PES_DBG_K 16.0
#ifndef PES_RT_DBG
#define PES_RT_DBG
static float2 g_pesRtDbg = float2(1.0, -1.0);   // (22/12 tc7k1c) lo escribe pes_rtshadow.hlsli: x sombra del mapa del juego, y la de los rayos (-1 = no hubo)
#endif

// vistas que pinta la pasada del sol y la composicion muestra sin albedo
bool PesDbgLightView(float w) { return (w > 2.5 && w < 4.5) || (w > 5.5 && w < 10.5) || (w > 11.5 && w < 14.5) || w < -0.5; }
bool PesDbgIs(float w, float v) { return abs(w - v) < 0.5; }

// arcilla: gris segun la irradiancia (comprimida para que el sol directo no queme)
float3 PesDbgClay(float3 irr) { float l = max(dot(irr, float3(0.2126, 0.7152, 0.0722)), 0.0); return (0.06 + 0.74 * l / (l + 1.5)).xxx; }

// escala de calor de 5 pasos: 0 azul, 0.25 celeste, 0.5 verde, 0.75 amarillo, 1 rojo
float3 PesDbgHeat(float t) {
  t = saturate(t) * 4.0;
  float3 c0 = float3(0.10, 0.20, 0.95), c1 = float3(0.10, 0.85, 0.95), c2 = float3(0.15, 0.90, 0.20), c3 = float3(1.00, 0.92, 0.15), c4 = float3(0.95, 0.12, 0.10);
  return t < 1.0 ? lerp(c0, c1, t) : (t < 2.0 ? lerp(c1, c2, t - 1.0) : (t < 3.0 ? lerp(c2, c3, t - 2.0) : lerp(c3, c4, t - 3.0)));
}
// lineas de nivel: 1 sobre la linea cada "step" unidades de v (ancho en pixeles constante)
float PesDbgIso(float v, float stepV) { float q = v / stepV; float w = max(fwidth(q), 1e-5); return (1.0 - saturate(abs(frac(q + 0.5) - 0.5) / w - 0.6)) * saturate(2.0 - 5.0 * w); }   // (15/12) donde el valor cambia mas de un escalon cada 2.5 px las lineas se apagan (eran rayas apretadas / moire: parecian un error del grosor)

// 3: grosor de la piel medido, en metros: 0 mm azul -> 2 cm celeste -> 4 cm verde -> 6 cm amarillo -> 8 cm o mas rojo; linea negra cada 1 cm
float3 PesDbgThick(float thickM) { return PesDbgHeat(thickM / 0.08) * (1.0 - 0.75 * PesDbgIso(thickM, 0.01)); }

// 6: color de la cascada (rojo cerca, verde media, azul lejos, gris fuera del mapa)
float3 PesDbgCascade(float cas) { return cas < -0.5 ? float3(0.30, 0.30, 0.30) : (cas < 0.5 ? float3(1.0, 0.15, 0.15) : (cas < 1.5 ? float3(0.15, 1.0, 0.15) : float3(0.20, 0.40, 1.0))); }

// 7: sombra del sol con la penumbra marcada: blanco = al sol, azul oscuro = sombra entera, naranja -> amarillo = penumbra
float3 PesDbgShadow(float s) { s = saturate(s); return s > 0.98 ? float3(1.0, 1.0, 1.0) : (s < 0.02 ? float3(0.03, 0.05, 0.22) : lerp(float3(1.0, 0.25, 0.0), float3(1.0, 0.95, 0.25), s)); }

// 8: angulo del sol sobre la superficie (N.L): de frente al sol blanco -> amarillo -> naranja (rasante) ; linea negra = terminador (N.L = 0);
// de espaldas: violeta -> azul oscuro. Lineas finas cada 15 grados.
float3 PesDbgSunAngle(float ndl) {
  float a = degrees(acos(clamp(ndl, -1.0, 1.0)));   // 0 = de frente, 90 = rasante, 180 = de espaldas
  float3 c = a < 90.0 ? lerp(float3(1.0, 1.0, 0.92), float3(1.0, 0.45, 0.05), pow(a / 90.0, 1.5)) : lerp(float3(0.55, 0.20, 0.75), float3(0.04, 0.05, 0.30), (a - 90.0) / 90.0);
  c *= 1.0 - 0.45 * PesDbgIso(a, 15.0);
  float wT = max(fwidth(a), 1e-4);
  return lerp(c, float3(0.02, 0.02, 0.02), 1.0 - saturate(abs(a - 90.0) / wT - 1.2));
}

// -3: cuantos pixeles de pantalla mide cada texel del mapa de sombras: verde = 1 px o menos (borde nitido), amarillo = 2 px,
// naranja = 4 px, rojo = 8 px o mas (serrucho a la vista). Gris = fuera del mapa.
float3 PesDbgTexel(float pxPerTexel, float cas) {
  float t = saturate(log2(max(pxPerTexel, 1.0)) / 3.0);
  float3 c = t < 0.34 ? lerp(float3(0.15, 0.85, 0.20), float3(1.0, 0.92, 0.15), t / 0.34) : (t < 0.67 ? lerp(float3(1.0, 0.92, 0.15), float3(1.0, 0.50, 0.05), (t - 0.34) / 0.33) : lerp(float3(1.0, 0.50, 0.05), float3(0.90, 0.08, 0.08), (t - 0.67) / 0.33));
  return cas < -0.5 ? float3(0.30, 0.30, 0.30) : c;
}

// 9: luz que cruza la piel (transmision sola), sobre arcilla oscura
float3 PesDbgTrans(float3 tr, float3 clay) { float3 t = 1.0 - exp(-max(tr, 0.0) * 3.0); return clay * 0.30 + t; }

// El color de la vista para una pasada del sol. Todo con selecciones (sin if): las derivadas de pantalla (rejilla de texeles, lineas de
// nivel) tienen que quedar fuera del control de flujo. thickM < -0.5 = esta variante de la pasada no tiene mapa de sombras.
float3 PesDbgSunPass(float w, float3 irr, bool skinPx, bool sssSkin, bool tookSM, float thickM, float3 tr, float cs, float cas, float shadow, float ndl, float2 shUV, float2 halfTx) {
  float3 clay = PesDbgClay(irr);
  float sh = saturate(shadow);
  // rejilla del mapa de sombras: una linea en el borde de cada texel cuando el texel mide 3 px o mas en pantalla
  float2 txC = shUV / max(2.0 * halfTx, 1e-6); float2 txW = fwidth(txC);
  float txPx = 1.0 / max(max(txW.x, txW.y), 1e-4);
  float2 txF = abs(frac(txC + 0.5) - 0.5) / max(txW, 1e-5);
  float txLine = (cas > -0.5 && txPx >= 3.0) ? 1.0 - saturate(min(txF.x, txF.y) - 0.5) : 0.0;
  float3 cNoThk = sssSkin ? (thickM < -0.5 ? float3(1.0, 0.50, 0.0) : float3(1.0, 0.0, 1.0)) : float3(0.0, 1.0, 1.0);
  float3 c3 = skinPx ? (tookSM ? PesDbgThick(max(thickM, 0.0)) : cNoThk) : clay * 0.55;
  float3 c4 = lerp(clay, float3(1.0, 0.04, 0.04), saturate((1.0 - cs) * 3.0));
  float3 c6 = lerp(PesDbgCascade(cas) * (0.30 + 0.70 * sh), float3(1.0, 1.0, 1.0), 0.6 * txLine);
  float3 c7 = lerp(PesDbgShadow(sh), float3(0.0, 0.9, 1.0), 0.5 * txLine);
  float3 c8 = PesDbgSunAngle(ndl) * (0.60 + 0.40 * sh);
  float3 c9 = skinPx ? PesDbgTrans(tr, clay) : clay * 0.30;
  float3 c10 = 1.0 - exp(-max(irr, 0.0) * 0.6);
  float3 cN = lerp(PesDbgTexel(txPx, cas) * (0.45 + 0.55 * sh), float3(0.0, 0.0, 0.0), 0.7 * txLine);
  // 12 COBERTURA DE SOMBRAS (colores planos, para contar que parte de la pantalla ocupa cada cosa): rojo = sombra de contacto, violeta = de
  // espaldas al sol, gris = fuera del mapa de sombras, blanco = al sol, azul = sombra entera, amarillo = penumbra
  float3 c12 = cs < 0.85 ? float3(0.95, 0.08, 0.08) : (ndl <= 0.0 ? float3(0.55, 0.20, 0.80) : (cas < -0.5 ? float3(0.32, 0.32, 0.32) : (sh > 0.98 ? float3(0.92, 0.92, 0.92) : (sh < 0.02 ? float3(0.05, 0.12, 0.60) : float3(1.0, 0.88, 0.10)))));
  // 13 COBERTURA DE PIEL: gris = no es piel, verde = piel con el grosor medido, naranja = ademas la cruza luz del sol, magenta = piel sin
  // medir, cian = marcada como piel pero con el SSS apagado
  float3 c13 = !skinPx ? float3(0.22, 0.22, 0.22) : (!sssSkin ? float3(0.0, 0.90, 0.95) : (tookSM ? (dot(tr, float3(0.3333, 0.3333, 0.3333)) > 0.02 ? float3(1.0, 0.50, 0.0) : float3(0.15, 0.85, 0.20)) : float3(0.95, 0.0, 0.95)));
  // 14 RAYOS CONTRA EL MAPA (22/12 tc7k1c): rojo = solo los rayos oscurecen (lo que suman), azul = solo el mapa del juego (y la sombra por
  // personaje), casi negro = los dos, gris = al sol en los dos, violeta = los rayos no llegaron a esta pasada
  float dMap = 1.0 - saturate(g_pesRtDbg.x), dRay = 1.0 - saturate(g_pesRtDbg.y);
  float3 c14 = ndl <= 0.0 ? clay * 0.35 : (g_pesRtDbg.y < -0.5 ? float3(0.45, 0.15, 0.55) * (0.4 + 0.6 * (1.0 - dMap)) :
    lerp(lerp(clay, float3(0.10, 0.25, 1.0), dMap), lerp(float3(1.0, 0.08, 0.05), float3(0.03, 0.03, 0.03), dMap), dRay));
  return w < -0.5 ? cN : (w < 3.5 ? c3 : (w < 4.5 ? c4 : (w < 6.5 ? c6 : (w < 7.5 ? c7 : (w < 8.5 ? c8 : (w < 9.5 ? c9 : (w < 10.5 ? c10 : (w < 12.5 ? c12 : (w < 13.5 ? c13 : c14)))))))));
}
#endif
