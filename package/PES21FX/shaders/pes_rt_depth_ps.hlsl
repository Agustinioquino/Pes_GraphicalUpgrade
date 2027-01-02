// PES21 FX (19/12 kwjiz1) - PUENTE DX12, prueba 1 (sombra del sol con trazado de rayos, rtshadow.cpp): copia la profundidad del juego
// (D32S8, t0) tal cual a una R32F propia, que despues se copia al recurso compartido con el dispositivo D3D12. Sin cuentas: la
// reconstruccion al mundo la hace el shader de rayos con la inversa de m_projectionView.
Texture2D<float4> inDepth : register(t0);
float main(float4 pos : SV_Position) : SV_Target0 {
  return inDepth.Load(int3((int2)pos.xy, 0)).x;
}
