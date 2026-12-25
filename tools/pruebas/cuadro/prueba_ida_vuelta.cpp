// Prueba del grabador sin el juego (25/12 tc7k1c): arma un dibujo chico con todo lo que usa el PES (malla con indices, constantes, textura
// con mips, tabla IniParams en t120, mezcla, profundidad), lo graba con cuadro_grab.h y sale. Despues redibujar.exe tiene que dar diferencia 0.
#include <windows.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <cstdio>
#include <vector>
#include "cuadro_grab.h"
static const char* VS = "cbuffer C:register(b0){float4 esc;} struct I{float3 p:POSITION; float2 uv:TEXCOORD0;}; void main(I i, out float4 p:SV_Position, out float2 uv:TEXCOORD0){ uv=i.uv; p=float4(i.p.xy*esc.xy+esc.zw,i.p.z,1);}";
static const char* PS = "Texture2D alb:register(t0); Texture1D<float4> IniParams:register(t120); SamplerState s:register(s0); cbuffer C:register(b1){float4 tinte;}"
                        "float4 main(float4 p:SV_Position, float2 uv:TEXCOORD0):SV_Target{ float k=IniParams.Load(int2(5,0)).x; float3 a=alb.Sample(s,uv*3).rgb; return float4(a*tinte.rgb*k, 0.75); }";
int main() {
    ID3D11Device* dev; ID3D11DeviceContext* ctx; D3D_FEATURE_LEVEL fl, want[] = { D3D_FEATURE_LEVEL_11_0 };
    if (FAILED(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, 0, want, 1, D3D11_SDK_VERSION, &dev, &fl, &ctx))) { printf("sin DirectX 11\n"); return 1; }
    ID3DBlob *vb = nullptr, *pb = nullptr; D3DCompile(VS, strlen(VS), "v", nullptr, nullptr, "main", "vs_5_0", 0, 0, &vb, nullptr); D3DCompile(PS, strlen(PS), "p", nullptr, nullptr, "main", "ps_5_0", 0, 0, &pb, nullptr);
    if (!vb || !pb) { printf("no compilo\n"); return 1; }
    ID3D11VertexShader* vs; dev->CreateVertexShader(vb->GetBufferPointer(), vb->GetBufferSize(), nullptr, &vs); ID3D11PixelShader* ps; dev->CreatePixelShader(pb->GetBufferPointer(), pb->GetBufferSize(), nullptr, &ps);
    D3D11_INPUT_ELEMENT_DESC el[] = { { "POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 0, D3D11_INPUT_PER_VERTEX_DATA, 0 }, { "TEXCOORD", 0, DXGI_FORMAT_R32G32_FLOAT, 0, 12, D3D11_INPUT_PER_VERTEX_DATA, 0 } };
    ID3D11InputLayout* il; dev->CreateInputLayout(el, 2, vb->GetBufferPointer(), vb->GetBufferSize(), &il);
    float verts[] = { -1, -1, 0.5f, 0, 1,  -1, 1, 0.5f, 0, 0,  1, 1, 0.2f, 1, 0,  1, -1, 0.9f, 1, 1 }; uint16_t idx[] = { 9, 9, 9, 0, 1, 2, 0, 2, 3 };
    D3D11_BUFFER_DESC bd{}; bd.ByteWidth = sizeof verts; bd.BindFlags = D3D11_BIND_VERTEX_BUFFER; D3D11_SUBRESOURCE_DATA sd{ verts }; ID3D11Buffer* vbuf; dev->CreateBuffer(&bd, &sd, &vbuf);
    bd.ByteWidth = sizeof idx; bd.BindFlags = D3D11_BIND_INDEX_BUFFER; sd.pSysMem = idx; ID3D11Buffer* ibuf; dev->CreateBuffer(&bd, &sd, &ibuf);
    float c0[4] = { 0.7f, 0.8f, 0.1f, -0.05f }, c1[4] = { 1.0f, 0.6f, 0.45f, 1 }; bd.ByteWidth = 16; bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER; sd.pSysMem = c0; ID3D11Buffer* cb0; dev->CreateBuffer(&bd, &sd, &cb0); sd.pSysMem = c1; ID3D11Buffer* cb1; dev->CreateBuffer(&bd, &sd, &cb1);
    // textura 64x64 con 3 mips (sRGB) y tabla de 901 filas
    std::vector<uint32_t> m0(64 * 64), m1(32 * 32), m2(16 * 16); for (int y = 0; y < 64; y++) for (int x = 0; x < 64; x++) m0[y * 64 + x] = 0xff000000u | ((x * 4) & 255) | (((y * 4) & 255) << 8) | ((((x ^ y) & 8) ? 200u : 60u) << 16);
    for (auto& v : m1) v = 0xff8040c0u; for (auto& v : m2) v = 0xff20a060u;
    D3D11_TEXTURE2D_DESC td{}; td.Width = td.Height = 64; td.MipLevels = 3; td.ArraySize = 1; td.Format = DXGI_FORMAT_R8G8B8A8_UNORM_SRGB; td.SampleDesc.Count = 1; td.BindFlags = D3D11_BIND_SHADER_RESOURCE;
    D3D11_SUBRESOURCE_DATA ms[3] = { { m0.data(), 256, 0 }, { m1.data(), 128, 0 }, { m2.data(), 64, 0 } }; ID3D11Texture2D* tex; dev->CreateTexture2D(&td, ms, &tex); ID3D11ShaderResourceView* srv; dev->CreateShaderResourceView(tex, nullptr, &srv);
    std::vector<float> ini(901 * 4, 0.0f); ini[5 * 4] = 1.25f; D3D11_TEXTURE1D_DESC t1{}; t1.Width = 901; t1.MipLevels = 1; t1.ArraySize = 1; t1.Format = DXGI_FORMAT_R32G32B32A32_FLOAT; t1.BindFlags = D3D11_BIND_SHADER_RESOURCE;
    D3D11_SUBRESOURCE_DATA is{ ini.data(), 901 * 16, 0 }; ID3D11Texture1D* tini; dev->CreateTexture1D(&t1, &is, &tini); ID3D11ShaderResourceView* sini; dev->CreateShaderResourceView(tini, nullptr, &sini);
    D3D11_SAMPLER_DESC smd{}; smd.Filter = D3D11_FILTER_MIN_MAG_MIP_LINEAR; smd.AddressU = smd.AddressV = smd.AddressW = D3D11_TEXTURE_ADDRESS_WRAP; smd.MaxLOD = D3D11_FLOAT32_MAX; ID3D11SamplerState* sm; dev->CreateSamplerState(&smd, &sm);
    const int W = 256, H = 144;
    td = {}; td.Width = W; td.Height = H; td.MipLevels = 1; td.ArraySize = 1; td.Format = DXGI_FORMAT_R16G16B16A16_FLOAT; td.SampleDesc.Count = 1; td.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
    ID3D11Texture2D* rt; dev->CreateTexture2D(&td, nullptr, &rt); ID3D11RenderTargetView* rtv; dev->CreateRenderTargetView(rt, nullptr, &rtv);
    td.Format = DXGI_FORMAT_R24G8_TYPELESS; td.BindFlags = D3D11_BIND_DEPTH_STENCIL | D3D11_BIND_SHADER_RESOURCE; ID3D11Texture2D* ds; dev->CreateTexture2D(&td, nullptr, &ds);
    D3D11_DEPTH_STENCIL_VIEW_DESC dvd{}; dvd.Format = DXGI_FORMAT_D24_UNORM_S8_UINT; dvd.ViewDimension = D3D11_DSV_DIMENSION_TEXTURE2D; ID3D11DepthStencilView* dsv; dev->CreateDepthStencilView(ds, &dvd, &dsv);
    FLOAT clr[4] = { 0.1f, 0.2f, 0.3f, 1 }; ctx->ClearRenderTargetView(rtv, clr); ctx->ClearDepthStencilView(dsv, D3D11_CLEAR_DEPTH | D3D11_CLEAR_STENCIL, 0.6f, 0);   // 0.6: la mitad de la malla queda tapada
    D3D11_BLEND_DESC bl{}; bl.RenderTarget[0].BlendEnable = TRUE; bl.RenderTarget[0].SrcBlend = D3D11_BLEND_SRC_ALPHA; bl.RenderTarget[0].DestBlend = D3D11_BLEND_INV_SRC_ALPHA; bl.RenderTarget[0].BlendOp = D3D11_BLEND_OP_ADD;
    bl.RenderTarget[0].SrcBlendAlpha = D3D11_BLEND_ONE; bl.RenderTarget[0].DestBlendAlpha = D3D11_BLEND_ZERO; bl.RenderTarget[0].BlendOpAlpha = D3D11_BLEND_OP_ADD; bl.RenderTarget[0].RenderTargetWriteMask = 15; ID3D11BlendState* bs; dev->CreateBlendState(&bl, &bs);
    D3D11_DEPTH_STENCIL_DESC dd{}; dd.DepthEnable = TRUE; dd.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ALL; dd.DepthFunc = D3D11_COMPARISON_LESS; ID3D11DepthStencilState* dss; dev->CreateDepthStencilState(&dd, &dss);
    D3D11_RASTERIZER_DESC rd{}; rd.FillMode = D3D11_FILL_SOLID; rd.CullMode = D3D11_CULL_NONE; rd.DepthClipEnable = TRUE; ID3D11RasterizerState* rs; dev->CreateRasterizerState(&rd, &rs);
    D3D11_VIEWPORT vp = { 0, 0, (float)W, (float)H, 0, 1 }; ctx->RSSetViewports(1, &vp); ctx->RSSetState(rs); FLOAT bf[4] = { 0, 0, 0, 0 }; ctx->OMSetBlendState(bs, bf, 0xffffffff); ctx->OMSetDepthStencilState(dss, 0); ctx->OMSetRenderTargets(1, &rtv, dsv);
    ctx->IASetInputLayout(il); UINT st = 20, of = 0; ctx->IASetVertexBuffers(0, 1, &vbuf, &st, &of); ctx->IASetIndexBuffer(ibuf, DXGI_FORMAT_R16_UINT, 0); ctx->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    ctx->VSSetShader(vs, nullptr, 0); ctx->PSSetShader(ps, nullptr, 0); ctx->VSSetConstantBuffers(0, 1, &cb0); ctx->PSSetConstantBuffers(1, 1, &cb1); ctx->PSSetShaderResources(0, 1, &srv); ctx->PSSetShaderResources(120, 1, &sini); ctx->PSSetSamplers(0, 1, &sm);
    cuadro::Lookup lk; lk.nota = "prueba=ida_y_vuelta";
    lk.shader = [&](ID3D11DeviceChild* s, int stage, cuadro::ShaderCode& o) { ID3DBlob* b = stage == 0 ? vb : pb; o.data = b->GetBufferPointer(); o.size = b->GetBufferSize(); o.hash = stage == 0 ? 0x1111 : 0x2222; return true; };
    lk.layout = [&](ID3D11InputLayout*, std::vector<cuadro::LayoutElem>& o) { for (auto& e : el) { cuadro::LayoutElem x{}; strncpy(x.sem, e.SemanticName, 31); x.idx = e.SemanticIndex; x.fmt = e.Format; x.slot = e.InputSlot; x.off = e.AlignedByteOffset; x.cls = e.InputSlotClass; x.step = e.InstanceDataStepRate; o.push_back(x); } return true; };
    cuadro::DrawArgs da; da.kind = 1; da.count = 6; da.start = 3; da.base = 0;
    cuadro::Pend* p = cuadro::Pre(dev, ctx, da, lk);
    ctx->DrawIndexed(6, 3, 0);
    cuadro::Post(ctx, p);
    uint64_t n = cuadro::Flush(ctx, p, L"prueba.pesdraw");
    printf("grabado prueba.pesdraw: %llu bytes\n", (unsigned long long)n); return n ? 0 : 1;
}
