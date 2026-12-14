// PES21 FX (06/12 55gg2s) pestanas con hebras 3D (w562 = 2): la tira plana del juego se sigue dibujando (el GS de las hebras sale de
// ese mismo dibujo, repetido despues) pero con este PS no deja nada: ni color ni profundidad. Las hebras la reemplazan.
float4 main() : SV_Target0
{
  discard;
  return 0;
}
