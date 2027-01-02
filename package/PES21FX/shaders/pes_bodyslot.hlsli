// PES21 FX (23/12 tc7k1c) SSS EN LA TEXTURA DEL CUERPO: QUE CUERPO ES ESTE DIBUJO.
// Antes la DLL lo reconocia por la direccion del buffer de huesos (b6). El juego usa unos pocos buffers que van rotando y los vuelve a
// llenar para cada jugador: varios jugadores tenian la misma direccion y el mismo jugador otra en el cuadro siguiente (partido del
// 22/12: 15 personajes, 3.4 direcciones por cuadro, el SSS valido la mitad de los cuadros). Ahora se reconoce por su LUGAR: los huesos
// traen la posicion de este cuadro y la del anterior, y la del anterior es exactamente la que quedo guardada en la lista de elegidos.
// La lista (pes_bodytex_sel_cs.hlsl, un pase por cuadro) tiene 4 lugares por parte del cuerpo: xyz = donde estaba el hueso 0 en el
// cuadro anterior, w = peso (-1 libre; sube de 0 a 1 en 0.3 s y baja igual al irse: nada aparece ni se corta de golpe).
#ifndef PES_BODYSLOT
#define PES_BODYSLOT
#define PES_BT_SLOTS 4

// distancia entre este dibujo (hueso 0 de ahora y del cuadro anterior) y un lugar de la lista; > 1 = no es ese cuerpo
float PesBtDiff(float3 now, float3 prev, float3 saved) {
  float dn = length(now - saved);
  if (dot(prev, prev) < 1e-8) return dn / 0.35;     // sin huesos del cuadro anterior
  return min(length(prev - saved), dn) / 0.04;      // en pausa el juego deja quieto "ahora" y no toca "anterior"
}

#ifdef PES_BT_LOOKUP   // GS del atlas y PS de la piel del cuerpo: b10 = los huesos (b6 del VS) de este mismo dibujo
cbuffer PESBtBones : register(b10) { float4 g_btBone[99]; }   // 0..2 hueso 0 (la traslacion va en .w); 96..98 el del cuadro anterior
StructuredBuffer<float4> pesBtList : register(t47);
int PesBtSlot(int part, out float weight) {
  float3 now = float3(g_btBone[0].w, g_btBone[1].w, g_btBone[2].w), prev = float3(g_btBone[96].w, g_btBone[97].w, g_btBone[98].w);
  int best = -1; float bd = 1.0; weight = 0.0;
  [unroll] for (int s = 0; s < PES_BT_SLOTS; s++) {
    float4 L = pesBtList[part * PES_BT_SLOTS + s];
    float d = PesBtDiff(now, prev, L.xyz);
    if (L.w >= 0.0 && d < bd) { bd = d; best = s; weight = L.w; }
  }
  return best;
}
float2 PesBtCell(int slot) { return float2(slot & 1, slot >> 1) * 0.5; }   // origen del cuadro en el atlas (2 x 2)
#endif
#endif
