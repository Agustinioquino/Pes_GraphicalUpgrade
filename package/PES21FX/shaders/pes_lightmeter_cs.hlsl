// PES21 FX - medidor de luz (20/10). Corre (cada pocos cuadros) justo despues de la composicion diferida, con las mismas
// texturas que ella: por cada pixel de la muestra calcula la luz que recibe la superficie (color final / albedo) y la
// acumula por categoria y por sol / sombra (mascara de sombra del sol):
//   0 = pasto horizontal, 1 = piel, 2 = camisetas
// Con eso la DLL sabe la relacion real sol / sombra que ve el jugador y el color de la sombra, y puede calibrar la luz
// ambiente contra la de un cielo despejado (lightmeter.cpp). Salida: 3 x 2 x 5 uint (cuenta, lum, r, g, b) x 128.
// (21/10) + 5 uint para el rebote del pasto (cancha hasta 150 m): cuenta, albedo r g b x 1024, sol recibido x 1024.
cbuffer cPSScene : register(b2) {
  float4x4 m_projectionView; float4x4 m_projection; float4x4 m_view; float4x4 m_shadowProjection; float4x4 m_shadowProjection2;
  float4 m_eyepos; float4 m_projectionParam; float4 m_viewportSize; float4 m_exposure; float4 m_fogParam[3]; float4 m_fogColor;
  float4 m_cameraCenterOffset; float4 m_shadowMapResolutions;
};
cbuffer MeterCB : register(b0) { uint2 gSize; uint gStride; uint gPad; };
Texture2D<float4> tNormal : register(t0);
Texture2D<float4> tMat    : register(t1);
Texture2D<float4> tAlbedo : register(t2);
Texture2D<float4> tColor  : register(t3);   // salida de la composicion (HDR, antes del tonemap)
Texture2D<float4> tDepth  : register(t4);
Texture2D<float4> tShadow : register(t5);
RWByteAddressBuffer uOut : register(u0);
// (21/10) sombras de nubes: el pasto "al sol" que esta bajo una nube no cuenta (si no, el medidor creeria que la relacion
// sol / sombra bajo y oscureceria la luz ambiente cada vez que pasa una nube)
cbuffer cPSSystem : register(b1) { float4 m_param; float4 m_renderInfo; float4 m_renderBuffer; float4 m_dominantLightDir; float4 m_timeParam; };
Texture1D<float4> IniParams : register(t120);
#include "pes_common.hlsli"
#include "pes_luzeje.hlsli"

groupshared uint gs[40];   // 30..34: (21/10) cancha para el rebote del pasto (cuenta, albedo r g b, sol recibido); 35: (12/12) N.L de la piel al sol x1024; 36..39: (26/12) tribunas (cuenta, albedo r g b x1024)

float3 DecN(float4 nb) {
  uint3 q = (uint3)(float3(1023, 1023, 3) * nb.xyw);
  float2 e = float2((q.x << 1) | (q.z >> 1), (q.y << 1) | (q.z & 1)) * 0.00097703957 - 1;
  float3 n = float3(e.xy, 1 - abs(e.x) - abs(e.y));
  if (n.z < 0) n.xy = (1 - abs(e.yx)) * (e.xy >= 0 ? 1 : -1);
  return normalize(n);
}

[numthreads(16, 16, 1)]
void main(uint3 tid : SV_DispatchThreadID, uint gi : SV_GroupIndex)
{
  if (gi < 40) gs[gi] = 0;
  GroupMemoryBarrierWithGroupSync();
  uint2 p = tid.xy * gStride + (gStride >> 1);
  if (p.x < gSize.x && p.y < gSize.y) {
    float d = tDepth.Load(int3(p, 0)).x;
    if (d > 1e-6) {
      float z = m_projectionParam.z / (d - m_projectionParam.w);
      // (26/12 tc7k1c) COLOR DE LAS TRIBUNAS (906 z, 907): 1 de cada 4 muestras de estadio y publico que estan fuera de la cancha y a mas de 2 m del piso
      // (sin carteles, bancos ni arcos), hasta 250 m. Es el color propio (albedo), no la luz: no depende de la sombra ni de la exposicion
      if (IniParams.Load(int2(906, 0)).z > 0.0 && z > 0.3 && z < 250.0 && ((tid.x | tid.y) & 1) == 0
          && ((uint)(tNormal.Load(int3(p, 0)).z * 1023 + 0.5) & 15) <= 2 && tMat.Load(int3(p, 0)).z > 0.998) {   // estadio y publico = tipos 0 y 1 sin marca de material (el 2 son calcomanias del pasto)
        float2 sCt = (float2(p) + 0.5) / float2(gSize) * float2(2, -2) + float2(-1, 1);
        float3 Pvt = float3((sCt - m_cameraCenterOffset.xy) * m_projectionParam.xy * z, z);
        float3 pWt = m_eyepos.xyz + float3(dot(Pvt, PesLuzEje(m_view, 0)), dot(Pvt, PesLuzEje(m_view, 1)), dot(Pvt, PesLuzEje(m_view, 2)));
        if (pWt.y > 2.0 && (abs(pWt.x) > 57.0 || abs(pWt.z) > 39.0)) {
          float3 at = saturate(tAlbedo.Load(int3(p, 0)).xyz);
          InterlockedAdd(gs[36], 1);
          InterlockedAdd(gs[37], (uint)(at.r * 1024.0)); InterlockedAdd(gs[38], (uint)(at.g * 1024.0)); InterlockedAdd(gs[39], (uint)(at.b * 1024.0));
        }
      }
      if (z > 0.3 && z < 150.0) {
        bool nearM = z < 45.0;                         // calibracion: cerca, sin niebla que aplane la medida
        float4 nb = tNormal.Load(int3(p, 0));
        int ty = (int)((uint)(nb.z * 1023 + 0.5) & 15);
        float mz = tMat.Load(int3(p, 0)).z;
        int cat = -1;
        // (20/10) pasto: cualquier normal. Cerca de la camara casi todo el cesped son hojas 3D con la normal de costado
        // (antes se exigia normal hacia arriba y no entraba ninguna muestra); lo que importa es el contraste que se ve
        if (ty == 3) cat = 0;
        else if (ty == 0 && abs(mz - 0.98039) < 0.003) cat = 1;
        else if (ty == 0 && abs(mz - 0.9607843) < 0.002) cat = 2;
        // (21/10) rebote del pasto: estadistica de la cancha hasta 150 m en 1 de cada 4 muestras (sobra para un promedio)
        bool turfS = cat == 0 && ((tid.x | tid.y) & 1) == 0;
        if (cat >= 0 && (nearM || turfS)) {
          float sh = saturate(tShadow.Load(int3(p, 0)).x);
          int side = !nearM ? -1 : (sh > 0.9 ? 0 : (sh < 0.1 ? 1 : -1));
          // (12/12 tc7k1c) PIEL: el lado del sol y el lado de atras se separan por la normal, no por la mascara de sombra (el lado
          // de la cara que no mira al sol no es "sombra" en la mascara: antes la piel nunca tenia muestras). Al sol = sin sombra y
          // mirando al sol (N.L > 0.6); atras = de espaldas al sol (N.L < -0.2): solo recibe cielo, rebote y ambiente.
          float ndlSk = 0.0;
          if (cat == 1 && nearM) {
            float4 SWk = IniParams.Load(int2(111, 0));
            bool skyK = false; { float4 SRk = IniParams.Load(int2(629, 0)); if (IniParams.Load(int2(628, 0)).x < 0.5 && dot(SRk.xyz, SRk.xyz) > 0.5) { SWk.xyz = SRk.xyz; skyK = true; } }   // (13/12 e) sol en el mundo real
            { float4 SSk = IniParams.Load(int2(312, 0)); if (SSk.w > 0.5 && SSk.y > 0.0) { SWk.xyz = SSk.xyz; skyK = true; } }
            float3 nV = DecN(nb); nV.z = -nV.z;   // convencion de la posicion en vista (z hacia adelante)
            // (13/12 tc7k1c) vista -> mundo: con las COLUMNAS de m_view. El log del 13/12 ("cielo:") lo midio: con esta cuenta la luz del cuadro da el sol
            // del archivo del cielo con 0.0 grados de diferencia en todo el partido; con las filas (lo de antes) 3 a 22 grados segun la camara,
            // y esta normal se compara con el sol del cielo (312): el lado del sol de la piel cambiaba con la toma.
            float3 nWc = float3(dot(nV, float3(m_view._m00, m_view._m10, m_view._m20)), dot(nV, float3(m_view._m01, m_view._m11, m_view._m21)), dot(nV, float3(m_view._m02, m_view._m12, m_view._m22)));
            float3 nWr = float3(dot(nV, float3(m_view._m00, m_view._m01, m_view._m02)), dot(nV, float3(m_view._m10, m_view._m11, m_view._m12)), dot(nV, float3(m_view._m20, m_view._m21, m_view._m22)));
            float3 nW = normalize(skyK ? nWc : nWr);   // sin cielo el sol es la fila 111 (hecha con las filas): la misma cuenta, como antes
            ndlSk = dot(nW, normalize(SWk.xyz + 1e-6));
            side = (sh > 0.9 && ndlSk > 0.6) ? 0 : (ndlSk < -0.2 ? 1 : -1);
            if (dot(SWk.xyz, SWk.xyz) < 0.25) side = -1;
          }
          float cT = 1.0;                                // luz del sol que dejan pasar las nubes en este punto
          if (side == 0 || (turfS && sh > 0.02)) {
            PESCloudParams CPm = PESCloudLoad(m_timeParam.z);
            float4 SWm = IniParams.Load(int2(111, 0));
            { float4 SSm = IniParams.Load(int2(312, 0)); if (SSm.w > 0.5 && SSm.y > 0.0) SWm.xyz = SSm.xyz; }   // (26/10) sol estable (nubes)
            if (CPm.sh > 0.5 && CPm.shK > 0.001 && SWm.y > 0.03) {
              float2 uvm = (float2(p) + 0.5) / float2(gSize);
              float2 sCm = uvm * float2(2, -2) + float2(-1, 1);
              float3 Pvm = float3((sCm - m_cameraCenterOffset.xy) * m_projectionParam.xy * z, z);
              float3 pWm = m_eyepos.xyz + float3(dot(Pvm, PesLuzEje(m_view, 0)), dot(Pvm, PesLuzEje(m_view, 1)), dot(Pvm, PesLuzEje(m_view, 2)));
              float cRaw = PESCloudShadow(pWm, normalize(SWm.xyz), CPm);
              if (side == 0 && cRaw < 0.85) side = -1;   // el pasto "al sol" bajo una nube no cuenta para la calibracion
              cT = lerp(1.0, cRaw, saturate(CPm.shK));
            }
          }
          float3 alb = tAlbedo.Load(int3(p, 0)).xyz;
          if (turfS) {
            // 30 cuenta, 31..33 albedo (x1024), 34 cuanto sol le llega (sombra del estadio x nubes, x1024)
            InterlockedAdd(gs[30], 1);
            InterlockedAdd(gs[31], (uint)(saturate(alb.r) * 1024.0));
            InterlockedAdd(gs[32], (uint)(saturate(alb.g) * 1024.0));
            InterlockedAdd(gs[33], (uint)(saturate(alb.b) * 1024.0));
            InterlockedAdd(gs[34], (uint)(sh * cT * 1024.0));
          }
          if (side >= 0) {
            float3 col = tColor.Load(int3(p, 0)).xyz;
            float3 E = min(col / max(alb, 0.03), 32.0);   // luz recibida (irradiancia en las unidades del juego)
            float lum = dot(E, float3(0.2126, 0.7152, 0.0722));
            uint b = (uint)(cat * 2 + side) * 5;
            InterlockedAdd(gs[b + 0], 1);
            InterlockedAdd(gs[b + 1], (uint)(lum * 128.0));
            InterlockedAdd(gs[b + 2], (uint)(E.r * 128.0));
            InterlockedAdd(gs[b + 3], (uint)(E.g * 128.0));
            InterlockedAdd(gs[b + 4], (uint)(E.b * 128.0));
            if (cat == 1 && side == 0) InterlockedAdd(gs[35], (uint)(saturate(ndlSk) * 1024.0));
          }
        }
      }
    }
  }
  GroupMemoryBarrierWithGroupSync();
  if (gi < 40 && gs[gi] != 0) uOut.InterlockedAdd(gi * 4, gs[gi]);
}
