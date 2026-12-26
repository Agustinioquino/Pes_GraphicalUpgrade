// PES21 FX (22/12 tc7k1c) - SOMBRA POR PERSONAJE: b2 para repetir en el atlas los dibujos de la pasada de sombras (headshadow.cpp).
// Los VS del cuerpo y la ropa en esa pasada (4ee98934, c6ef0c75, fc4ae056, ad793f52) hacen m_projection x m_viewWorld, y m_viewWorld ya
// trae la vista de la LUZ de la cascada: con m_projection = (mundo -> atlas) el jugador caia fuera de su caja y el atlas quedaba sin cuerpo
// ni ropa (03/12: la foto no cambiaba con x309 = 0). Aca m_projection = (mundo -> atlas) x inversa(vista de la luz), con la vista de esta
// misma lista (la caja se mueve con la cascada: leida en la CPU llegaria uno a tres cuadros tarde). m_view queda la del juego: los VS
// reemplazados la usan para saber que jugador es.
cbuffer cGame : register(b0) { float4 g_game[30]; };    // b2 del juego: 0..3 m_projectionView, 4..7 m_projection, 8..11 m_view, 12.. resto
cbuffer cBox : register(b1) { float4 g_box[32]; };      // el de la caja (HeadShadowPresent): 0..3 mundo -> atlas
RWBuffer<float4> g_out : register(u0);
[numthreads(1, 1, 1)]
void main() {
  const float4 R0 = g_game[8], R1 = g_game[9], R2 = g_game[10];   // filas de la vista (rotacion | traslacion)
  const bool ok = abs(dot(R0.xyz, R0.xyz) - 1.0) < 0.05 && abs(dot(R1.xyz, R1.xyz) - 1.0) < 0.05 && abs(dot(R2.xyz, R2.xyz) - 1.0) < 0.05;
  for (uint i = 0; i < 4; i++) {
    const float4 a = g_box[i];
    g_out[i] = a;
    const float3 r = float3(dot(a.xyz, R0.xyz), dot(a.xyz, R1.xyz), dot(a.xyz, R2.xyz));   // fila x inversa de una matriz rigida
    g_out[4 + i] = ok ? float4(r, a.w - dot(r, float3(R0.w, R1.w, R2.w))) : a;
  }
  for (uint k = 8; k < 30; k++) g_out[k] = g_game[k];
  g_out[30] = 0; g_out[31] = 0;
}
