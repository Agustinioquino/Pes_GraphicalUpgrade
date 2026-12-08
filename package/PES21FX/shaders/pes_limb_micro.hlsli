// PES21 FX (06/12 azl302) - MICRODETALLE DE BRAZOS Y MANOS. Agustin (06/12 13:48): "mejorar el resultado con mas texturas y
// remplazar el normal map por uno mejor, inspirarte en Unreal, usar texturas agregadas asi como modificar como el normal afecta".
// Como la piel de UE5 / MetaHuman: un relieve fino de tamano real fijo (mosaico de 20 mm, tools/make_limb_micro.py) proyectado desde
// los tres ejes de la posicion de reposo (TEXCOORD10 del VS 1c02a92a, metros) igual que los poros de la cara (pes_pores.hlsli),
// mezclado con RNM sobre el normal del atlas; lo que ya no entra en el pixel pasa a rugosidad (Toksvig) y la cavidad baja el brillo.
//   tD = dorso (red de surcos en rombos, foliculos, poros chicos): brazo, dorso de la mano y de los dedos
//   tV = palma (crestas papilares con poros, pliegues finos): palma y cara de adentro de los dedos
//   mascara (t53, atlas de Konami, tools: tex/scripts/mask_micro.py): R dorso, G palma, B una (sin micro, brillo liso)
#ifndef PES_LIMB_MICRO_HLSLI
#define PES_LIMB_MICRO_HLSLI
#include "pes_pores.hlsli"

struct PesLimbMicro { float2 dT; float cav; float var; float near; float close; };

PesLimbMicro PesTriLimb(Texture2D<float4> tD, Texture2D<float4> tV, SamplerState smp, float3 pM, float3 dPx, float3 dPy,
                        float2 dUx, float2 dUy, float wD, float wV) {
  PesLimbMicro o; o.dT = 0; o.cav = 0; o.var = 0; o.near = 0; o.close = 0;
  const float tileM = 0.020;
  float mmPx = sqrt(length(dPx) * length(dPy)) * 1000.0;   // mm de piel por pixel
  o.near = saturate((2.0 - mmPx) / 1.2);    // como los poros: con pixeles de mas de ~2 mm el relieve ya es solo rugosidad (srm)
  o.close = saturate((0.4 - mmPx) / 0.25);  // hueco oscuro solo con el surco de 2 o mas pixeles
  if (o.near <= 0.001 || wD + wV < 0.02) return o;
  float det = dUx.x * dUy.y - dUx.y * dUy.x; det = abs(det) < 1e-12 ? 1e-12 : det;
  float3 dpdu = (dPx * dUy.y - dPy * dUx.y) / det, dpdv = (dPy * dUx.x - dPx * dUy.x) / det;
  float3 nM = normalize(cross(dpdu, dpdv));
  float3 tM = normalize(dpdu), bM = normalize(dpdv - tM * dot(dpdv, tM));
  float3 wgt = pow(abs(nM), 4.0); wgt /= max(wgt.x + wgt.y + wgt.z, 1e-6);
  wgt = max(wgt - 0.03, 0.0); wgt /= max(wgt.x + wgt.y + wgt.z, 1e-6);
  float3 q = pM / tileM, qx = dPx / tileM, qy = dPy / tileM;
  float4 acc = 0; float var = 0;
  [branch] if (wD > 0.02) { acc += PesTriTapZ(tD, smp, q, qx, qy, wgt, 1.0, 0.0)  * wD; var += PesTriVarZ(tD, smp, q, qx, qy, wgt, 1.0) * wD; }
  [branch] if (wV > 0.02) { acc += PesTriTapZ(tV, smp, q, qx, qy, wgt, 1.0, 0.41) * wV; var += PesTriVarZ(tV, smp, q, qx, qy, wgt, 1.0) * wV; }
  float3 dNm = acc.xyz - nM * dot(acc.xyz, nM);
  o.dT = float2(dot(dNm, tM), dot(dNm, bM));
  o.cav = acc.w;
  o.var = var;
  return o;
}
#endif
