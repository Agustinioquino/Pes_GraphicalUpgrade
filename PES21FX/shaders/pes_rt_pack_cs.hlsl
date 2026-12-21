// PES21 FX (19/12 kwjiz1) - PUENTE DX12, prueba 1 (rtshadow.cpp): el D3D11 del juego no abre BUFFERS creados en D3D12 (log de Agustin
// 19/12 11:29: OpenSharedResource1 0x80070057), asi que la geometria cruza como TEXTURA RGBA32F de 4096 de ancho: texel i = float4 i del
// buffer de rayos (0..31 = b2 de la pasada del sol, 32.. = vertices en el mundo de la salida de vertices). El D3D12 la copia a su buffer.
cbuffer cPSScene : register(b2) { float4 g_scene[32]; };   // el b2 que tiene puesto la pasada del sol (m_projectionView en 0..3)
cbuffer RtPack : register(b0) { uint g_verts; uint3 g_pad; };
Buffer<float4> g_so : register(t0);
RWTexture2D<float4> g_out : register(u0);
[numthreads(256, 1, 1)]
void main(uint3 id : SV_DispatchThreadID) {
  uint i = id.x;
  if (i >= 32u + g_verts) return;
  g_out[uint2(i & 4095u, i >> 12)] = i < 32u ? g_scene[i] : g_so[i - 32u];
}
