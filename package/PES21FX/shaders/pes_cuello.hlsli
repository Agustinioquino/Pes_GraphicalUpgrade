// pes_cuello.hlsli (31/12 vcc50i, Agustin: "los collar tienen la misma tela que las medias" + "que no se perciba el corte de la trama y
// de material distinto del cuello con la remera, para evitar problemas de sombras"). Lo incluyen 7e64, c7ae y a41e (camiseta y cuello).
//
// MEDIDO en los 148 cuellos de Konami + shirt_out (tools/fox/remera/cuello_medir.py, modelos, no el juego):
//   - la union cuello / remera ya esta soldada: 40 vertices compartidos, misma UV1, misma UV2, normales a 0.03 grados. Ahi no hay corte.
//   - el cuello tiene DOS zonas: el canesu (tela de la remera, UV1 v 0.44 a 0.59, UV2 a la misma escala que la remera: 1.53 / 3.29 contra
//     1.57 / 3.12 m por unidad) y la TIRA acanalada (UV1 v > 0.9126 en todos; la remera llega hasta 0.90625).
//   - en la tira la UV2 va 1.47 veces mas grande y radial: la trama fina del mod (que va por UV2) salia mas gruesa y cruzada sobre el
//     acanalado = se veia como la tela de las medias. El disco de la UV2 del 30/12 tambien agarraba el canesu y el 7 % de la remera:
//     por eso apagaba la trama "en toda la camiseta" en un primer plano del pecho.
// REGLA NUEVA: la tira se elige por la UV1 (v > 0.908). Canesu y remera quedan con la misma trama, sin corte. En la tira la trama fina se
// apaga (y911) y el relieve del acanalado sale del DIBUJO DEL PROPIO KIT (las rayitas que pinta cada kit en la tira), asi queda alineado
// con el color en cualquier kit y no hace moire. La oclusion de la trama ya va dividida por su promedio: el color medio no cambia en la
// tira, no hay salto de luz en la costura.
// FILA 911: x = 0 como antes (trama del mod tambien en la tira) / 1 = tira con acanalado; y = cuanto queda de la trama fina en la tira
// (0 = nada); z = fuerza del relieve del acanalado sacado del dibujo del kit (0 = solo el del juego); w = 1 vista de prueba (tira en
// naranja, resto con la trama en verde). El surco tambien cambia el material (mas opaco, menos brillo): PesCuMaterial.
#ifndef PES_CUELLO_HLSLI
#define PES_CUELLO_HLSLI
float PesCuBanda(float2 uv1) { return smoothstep(0.9080, 0.9110, uv1.y); }
float PesCuTrama(float4 C, float banda) { return C.x < 0.5 ? 1.0 : lerp(1.0, saturate(C.y), banda); }
// (02/01/2027 vcc50i, Agustin: "la diferencia del collar y la shirt sigue estando") con y911 = 0 la tira quedaba lisa al lado de la remera
// tejida, y con y911 = 1 la trama salia mas grande. MEDIDO en 10 cuellos de Konami: la UV2 de la tira ocupa 1.35 a 1.85 veces mas tela por
// unidad que la remera (mediana 1.6). FILA 771: x = por cuanto se achica la trama en la tira (1.6 = el tamano de la remera; 0 = 1 = como antes).
// El factor cambia de golpe en el borde de la tira (ahi esta la costura que pinta el kit); las derivadas se toman antes, asi no hay raya.
float PesCuEscala(float4 C, float4 E, float banda) { return (C.x > 0.5 && E.x > 0.0 && banda > 0.5) ? clamp(E.x, 0.25, 4.0) : 1.0; }
float PesCuLum(float3 c) { return dot(c, float3(0.299, 0.587, 0.114)); }
static float pesCuSurco = 0.0;   // 0..1: este pixel esta en un surco del acanalado (lo deja PesCuCanal para el material)
// uv = UV1 del kit, dxu / dyu = sus derivadas (calculadas fuera de ramas), su = signo de la tangente respecto de +u
void PesCuCanal(Texture2D<float4> g, SamplerState s, float2 uv, float2 dxu, float2 dyu, float su, float4 C, float banda, inout float3 n)
{
  float amt = C.x < 0.5 ? 0.0 : max(C.z, 0.0) * banda;
  [branch] if (amt > 0.001) {
    float w, h; g.GetDimensions(w, h);
    float tx = 1.0 / max(w, 1.0);
    float fp = max(length(dxu), length(dyu)) * w;          // texeles del kit por pixel de pantalla
    float fade = saturate(1.8 - fp);                        // de lejos se apaga antes de titilar
    [branch] if (fade > 0.0) {
      float lm = PesCuLum(g.SampleGrad(s, uv - float2(tx, 0), dxu, dyu).rgb);
      float lp = PesCuLum(g.SampleGrad(s, uv + float2(tx, 0), dxu, dyu).rgb);
      float l0 = PesCuLum(g.SampleGrad(s, uv, dxu, dyu).rgb);
      pesCuSurco = saturate((0.5 * (lm + lp) - l0) / (l0 + 0.30) * 4.0) * saturate(amt) * fade;   // mas oscuro que sus vecinos = fondo del surco
      // contraste semi relativo (que el azul oscuro no quede sin relieve ni el blanco de mas): la rayita oscura es el surco
      float d = clamp((lm - lp) / (lm + lp + 0.30) * amt * fade, -0.45, 0.45);
      n = normalize(float3(n.x + d * su, n.y, max(n.z, 0.001)));
    }
  }
}
// material de la tira: el fondo del surco es mas opaco y brilla menos que el lomo del punto (rough / spec = lo que el juego escribe en RT2)
void PesCuMaterial(inout float rough, inout float spec) { rough = saturate(rough * (1.0 + 0.25 * pesCuSurco)); spec *= 1.0 - 0.30 * pesCuSurco; }
float3 PesCuDbg(float4 C, float banda, float3 col)
{
  if (C.w < 0.5) return col;
  float l = PesCuLum(col);
  return lerp(float3(0.10, 0.75, 0.25), float3(1.00, 0.45, 0.05), banda) * (0.35 + 0.65 * saturate(l * 1.5));
}
#endif
