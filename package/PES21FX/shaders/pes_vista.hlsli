// PES21 FX (22/12 q6o44g, Agustin: "la piel nunca tomo el sss la luz") QUE PARTE DE LA TEXTURA OCUPA LA ESCENA.
// En el partido la escena llena la pantalla. En el visor del Editar el jugador se dibuja en una vista de 1238x1080: si las texturas son de
// 1920x1080, la escena ocupa solo esa esquina, y las pasadas de pantalla completa (luz de prueba, SSS, GTAO) reconstruian la posicion como si
// ocupara todo: la cara quedaba corrida y 1.55 veces mas angosta (sombra trazada torcida y SSS 1.55 veces mas ancho). La DLL deja en b5 el
// tamano de la vista de la composicion sobre el de la textura (vista.cpp); sin b5 (DLL vieja) = 1 = como antes.
#ifndef PES_VISTA_HLSLI
#define PES_VISTA_HLSLI
cbuffer PesVista : register(b5) { float4 g_pesVista; }   // xy = parte de la textura, zw = donde empieza (0..1)
float2 PesVistaK() { return g_pesVista.x > 0.05 && g_pesVista.y > 0.05 ? g_pesVista.xy : float2(1, 1); }
float2 PesUvAPant(float2 uv) { return (uv - g_pesVista.zw) / PesVistaK() * float2(2, -2) + float2(-1, 1); }      // uv de la textura -> -1..1 de la vista
float2 PesPantAUv(float2 s) { return (s * float2(0.5, -0.5) + 0.5) * PesVistaK() + g_pesVista.zw; }
#endif
