// PES 2021 - piel del cuerpo (brazos, piernas, cuello) [hash aa7d1833f6a11481] - piel v2 (w43)
// PES21 (24/10): con el VS 1c02a92a (reemplazo propio) aclara y hace latir el musculo elegido en el menu Fisico (x174).
// PES21 (26/10, v12.7): musculos con textura (x305): el VS manda en v1.xyz cuanto marcar el musculo que trabaja (mas relieve
// grande del normal map) y las venas (textura pesVeins en t29, solo brazos y manos; un poco mas oscuras y frias).
// PES21 (26/10 b): piel real (x293: brillo / rugosidad / translucidez por zona y poros; t21 / t24) y union del brazo (w293).
// PES21 (26/10 b): base esculpida (t20, x289: el relieve del normal map en la malla y la textura corregida).
// PES21 (26/10): columna marcada en todos los torsos (t19, x288).
// PES21 (26/10): relieve de TorsoBody al derecho (x286: el verde de sus normal maps estaba invertido para el juego).
// PES21 (26/10 d): tope del relieve (x307; inclinacion de la malla en t31..t33) y piel menos brillante (rugosidad 0.66, x306 mate).
// PES21 (26/10): variantes robusto / atletico de TorsoBody (pes_variants.hlsli): en el torso, mapas normales delta (t16 robusto,
// t17 atletico) y estrias del robusto un poco mas claras (t18); definicion del normal map: menos en el robusto, mas en el atletico
// (torso y brazos); en los brazos el atletico muestra un poco las venas y el robusto las tapa. Las texturas las enlaza la DLL solo
// en los dibujos del torso (manos.cpp); el jugador y cuanto de torso salen de o6.w (VS 1c02a92a).
// PES21 (24/10 c): tono de piel por jugador en Oklab (pes_skintone.hlsli; el VS dice el jugador en o6.w). El aro y el punto
// blanco del musculo ya no se pintan en la piel: la variante pes_skin_hl_ps.hlsl (PES_HL_ACC, solo en el menu Fisico) junta en
// u5 donde quedo cada marca y la DLL los dibuja encima como capa de interfaz.
// PES21 (20/10, x147): este shader tambien dibuja la CABEZA de las caras genericas (cuello, orejas, nuca; VS faab87ee). La DLL
// la reconoce (regla "aa7d1833 vs faab87ee" en PES21FX_rules.ini) y le enlaza los mapas de la cara en t22/t25/t27/t28: con eso
// recibe lo mismo que la cara (translucidez con el mapa de SSS, orejas finas, saturacion, sangre, rubor, pelicula de sudor,
// poros) y el borde con la mascara de la cara no se nota.
// ---- Created with 3Dmigoto v1.3.16 on Thu Oct 08 21:08:36 2026

cbuffer cPSMaterial : register(b4)
{

  struct
  {
    float4 m_materials[8];
  } g_psMaterial : packoffset(c0);

}

cbuffer cPSSystem : register(b0)
{

  struct
  {
    float4 m_param;
    float4 m_renderInfo;
    float4 m_renderBuffer;
    float4 m_dominantLightDir;
    float4 m_timeParam;
  } g_psSystem : packoffset(c0);

}

SamplerState g_sampler_Dirty_s : register(s4);
SamplerState g_samplerPoint_Wrap_s : register(s8);
SamplerState g_samplerLinear_Clamp_s : register(s11);
Texture2D<float4> g_tex_diffuse : register(t0);
Texture2D<float4> g_tex_normal : register(t1);
Texture2D<float4> g_tex_srm : register(t2);
Texture2D<float4> g_tex_translucent : register(t3);
Texture2D<float4> g_tex_Dirty : register(t4);
Texture2D<float4> g_tex_mesh : register(t15);
Texture2D<float4> pesSSSMap    : register(t22);   // (20/10) solo enlazados en la cabeza de las genericas (regla de la DLL)
Texture2D<float4> pesZones     : register(t25);
Texture2D<float4> pesSkinMicro : register(t27);   // (04/11 poros v4) poros redondos (pes_skin_pores_round.dds)
Texture2D<float4> pesSkinCrepe : register(t37);   // (04/11) arruguitas cruzadas
Texture2D<float4> pesSkinLips  : register(t38);   // (04/11) estrias de los labios
Texture2D<float4> pesSkinLarge : register(t39);   // (04/11 poros v5) poros grandes de nariz y menton
Texture2D<float4> pesSkinFhead : register(t40);   // (04/11 poros v5) frente y sobre las cejas
Texture2D<float4> pesSkinNeck  : register(t41);   // (04/11 poros v5) cuello
Texture2D<float4> pesFacePores2 : register(t42);  // (04/11 poros v5) guia 2: R frente, G sobre las cejas, B cuello
Texture2D<float4> pesFacePores : register(t28);
Texture2D<float4> pesArmAnatN  : register(t26);   // (02/11) separaciones de los grupos musculares del brazo (tools/fox/torso/arm_anatomy.py; la DLL la enlaza solo en los brazos)
Texture2D<float4> pesTorsoArm  : register(t46);   // (16/11) torso_N del jugador en los brazos de cara real (brazos.cpp, x327 = 2): franja de union
// (15/12 tc7k1c, Agustin: "que el sss se aplique a las partes del cuerpo") SSS EN LA TEXTURA DEL CUERPO (skintex.cpp, pes_bodytex_gs):
// b8 = lugar de esta parte en el atlas de los cuerpos (g_btDst), parte de la UV que entra (g_btSrc), x valido / y lado del atlas;
// t48 = luz del sol difundida en mm reales, t49 = la misma sin difundir (las dos del cuadro anterior)
cbuffer PESBodyTexPart : register(b8) { float4 g_btDst; float4 g_btSrc; float4 g_btInfo; }
#define PES_BT_LOOKUP
#include "pes_bodyslot.hlsli"   // (23/12) que cuadro es el de este cuerpo, por su lugar en la cancha (b10 huesos, t47 lista)
Texture2D<float4> pesBdTexB : register(t48);
Texture2D<float4> pesBdTexE : register(t49);
Texture2D<float4> pesArmAnatC  : register(t30);   // (02/11) cavidad de esos surcos (1 = nada)
Texture2D<float4> pesArmAnatG  : register(t36);   // (02/11) grupo de cada texel: x deltoides, y biceps + braquial, z triceps, w antebrazo
Texture2D<float4> pesLimbMicroD : register(t51);  // (06/12 azl302) microdetalle de brazos y manos (pes_limb_micro.hlsli): dorso
Texture2D<float4> pesLimbMicroV : register(t52);  //   palma (crestas). La DLL enlaza t51..t53 solo en los brazos y las manos
Texture2D<float4> pesLimbMicroM : register(t53);  //   mascara en el atlas de Konami: R dorso, G palma, B una
Texture2D<float4> pesVeins     : register(t29);   // (26/10, v12.7) venas de brazos y manos (la DLL la enlaza solo en esos dibujos)
Texture2D<float4> pesVarRob    : register(t16);   // (26/10) variantes del torso: normal delta del robusto (BC5 SNORM, v 0..0.5 del torso)
Texture2D<float4> pesVarAtl    : register(t17);   //         normal delta del atletico
Texture2D<float4> pesVarStr    : register(t18);   //         estrias del robusto (mascara de color, BC4)
Texture2D<float4> pesSpine     : register(t19);
Texture2D<float4> pesBaseFix   : register(t20);   // (26/10 b) base esculpida: correccion del normal map del torso (BC5 SNORM, v 0..0.5)
Texture2D<float4> pesTiltB     : register(t31);   // (26/10 d) inclinacion de la malla de la base esculpida respecto de la superficie original
Texture2D<float4> pesTiltA     : register(t32);   //           la del atletico, t33 la del robusto (BC5 SNORM; torso v 0..0.5, brazo todo el
Texture2D<float4> pesTiltR     : register(t33);   //           atlas; torso_tilt.py): para el tope del relieve (x307). Slots que el juego no usa
Texture2D<float4> pesPelDetN   : register(t34);   // (26/10 d) pelvis: detalle de piel real (poros y lineas finas del torso, BC5 SNORM,
Texture2D<float4> pesPelDetA   : register(t35);   //           mosaico de 22.5 cm) y su albedo (BC4: x 2); la DLL los enlaza solo en la pelvis
Texture2D<float4> pesPelvisAlb : register(t23);   // (26/10 c) pelvis sin short: albedo propio (x 2 v; la DLL la enlaza solo en ese dibujo)
Texture2D<float4> pesSkinA     : register(t21);   // (26/10 b) piel del torso por zona: brillo, rugosidad (BC5, v 0..0.5)
Texture2D<float4> pesSkinB     : register(t24);   //           translucidez, rubor   // (26/10) columna marcada de todos los torsos de TorsoBody (normal delta BC5 SNORM, v 0..0.5)


// 3Dmigoto declarations
#define cmp -
Texture1D<float4> IniParams : register(t120);
Texture2D<float4> StereoParams : register(t125);
#include "pes_skintone.hlsli"
#include "pes_pores.hlsli"
#include "pes_limb_micro.hlsli"   // (06/12 azl302) microdetalle de brazos y manos
#include "pes_skin5.hlsli"   // (03/12 08uxdh) piel v5 (fila 616)   // (27/10 c) poros triplanares sobre la posicion de reposo
#include "pes_variants.hlsli"   // (26/10) variantes robusto / atletico (valor del jugador)
#include "pes_nailfix.hlsli"   // (26/10, v12.6) unas de los jugadores con textura de brazo propia (x304)
#include "pes_limb_relief.hlsli"   // (08/11) relieve 3D de manos y piernas
#include "pes_leg_mud.hlsli"   // (20/12 vcc50i) barro de la pierna sobre la suciedad del juego (x760)
#include "pes_skin2.hlsli"   // (12/11) PIEL v2 (w124): misma sangre, cavidades y rugosidad que la cara
#include "pes_debug_cuerpo.hlsli"   // (16/11) vistas de diagnostico del cuerpo (fila 519): torso a traves, costuras, texturas
#include "pes_sweat2.hlsli"  // (13/11) SUDOR 2 (x457): sudor por jugador + lluvia aparte
#ifdef PES_HL_ACC
RWByteAddressBuffer gHlAcc : register(u5);   // por marca y lado: suma x, suma y, pixeles (4 x 16 bytes)
#endif


#ifdef PES_HL_ACC
[earlydepthstencil]   // solo pixeles visibles (en el menu Fisico el jugador no se desvanece)
#endif
void main(
  float4 v0 : SV_Position0,
  float4 v1 : COLOR0,
  float2 v2 : TEXCOORD0,
  float2 w2 : TEXCOORD9,
  float4 v3 : TEXCOORD4,
  float4 v4 : TEXCOORD5,
  float4 v5 : TEXCOORD6,
  float4 v6 : TEXCOORD7,
  float4 v7 : TEXCOORD8,
  float4 pR : TEXCOORD10,   // (27/10 j) posicion de reposo (x, y, z) del vertice; w = 1 cuerpo (1c02a92a), 11 cabeza (faab87ee / 455eb97b)
  out float4 o0 : SV_Target0,
  out float4 o1 : SV_Target1,
  out float4 o2 : SV_Target2,
  out float4 o3 : SV_Target3,
  out float4 o4 : SV_Target4)
{
  float4 r0,r1,r2,r3;
  uint4 bitmask, uiDest;
  float4 fDest;
  // ---- PES21 piel del cuerpo v2 (16/10): brazos, piernas y cuello reciben las mismas mejoras que la cara ----
  // w = mejoras de piel (Ctrl+Alt+F7), w43 = on/off solo cuerpo [Alt+Shift+B]; x32/y32 nitidez, x35 cavidades, z = especular
  float4 P0b = IniParams.Load(int2(0,0));
  bool pesV5b = PesSkinV5(); P0b.w = 0.0;   // "Mejoras de piel" borrada   // (03/12 08uxdh) piel v5: material de Konami sin retoques, la piel la pone la luz (marca abajo)
  float4 P32b = IniParams.Load(int2(32,0));
  float4 P35b = IniParams.Load(int2(35,0));
  float4 P43b = IniParams.Load(int2(43,0));
  bool bodyOn = (P0b.w > 0.5) && (P43b.w > 0.5);
  bool sk2 = (P0b.w > 0.5) && PesSk2On();   // (12/11) piel v2
  // (13/11) SUDOR 2: sudor, calor y lluvia de ESTE jugador (tabla de la DLL, pes_sweat2.hlsli)
  bool sw2 = (P0b.w > 0.5 || pesV5b) && PesSwOn();
  float4 sw2P = float4(0, 0, 0, 0);
  if (sw2) sw2P = PesSwPlayer(v0, v3.xyz);
  float sw2Fp = max(length(ddx(v2.xy)), length(ddy(v2.xy)));
  float sw2Up = 0.3; { float4 swUp = IniParams.Load(int2(435, 0)); if (swUp.w > 0.5) sw2Up = dot(normalize(v6.xyz), swUp.xyz); }
  float bBD = ((bodyOn || (pesV5b && P43b.w > 0.5)) && P32b.w > 0.5) ? P32b.x : 0.0;   // (04/12 08uxdh) piel v5: el detalle de textura sigue en el cuerpo
  float bBN = ((bodyOn || (pesV5b && P43b.w > 0.5)) && P32b.w > 0.5) ? P32b.y : 0.0;
  // cabeza de una cara generica: la DLL enlazo el mapa de SSS de la cara (1024x1024) en t22
  uint hpW = 0, hpH = 0; pesSSSMap.GetDimensions(hpW, hpH);
  bool headPiece = (P0b.w > 0.5) && IniParams.Load(int2(147,0)).x > 0.5 && hpW == 1024 && hpH == 1024;
  // (20/10 b) solo el cuello y las orejas reciben lo de la cara: el cuero cabelludo (pelo rapado pintado, o la piel que asoma
  // entre el pelo corto) quedaba brilloso y grisaceo con la pelicula de sudor y los poros de la cara. Peso hpK: cuello (v > 0.5
  // del plano de la cabeza) u orejas (zonas finas del mapa de SSS), y solo donde el mapa dice piel (la nuca/pelo queda afuera)
  float4 hpSM = headPiece ? pesSSSMap.SampleLevel(g_samplerLinear_Clamp_s, v2.xy, 0) : float4(0, 0, 0, 0);
  float hpK = headPiece ? saturate(max(smoothstep(0.50, 0.62, v2.y), saturate((hpSM.x - 0.25) * 3.0)) * hpSM.w) : 0.0;
  float bSpec = ((bodyOn || headPiece) && P0b.z > 0) ? P0b.z : 1.0;
  float bCav = 1.0;
  // poros de la cara (x94), igual que el shader de cara: derivadas fuera de las ramas
  float4 P94h = IniParams.Load(int2(94,0));
  // (27/10 c) poros triplanares sobre la posicion de reposo, la misma cuenta que la cara (pes_pores.hlsli): el VS de la cabeza
  // (27/10 j) los VS de la cabeza (faab87ee / 455eb97b) y del cuerpo (1c02a92a) dejan la posicion de reposo (x, y, z) en TEXCOORD10 (w = 11 cabeza, 1 cuerpo). Derivadas fuera de las ramas.
  bool hpHasR = pR.w > 9.0;
  float3 hpPM = pR.xyz;
  float3 hpDPx = ddx(hpPM), hpDPy = ddy(hpPM);
  float2 hpDUx = ddx(v2.xy), hpDUy = ddy(v2.xy);
  float hpPoreA = 0.0, hpPoreC = 0.0, hpMicroVar = 0.0, hpTZone = 0.0; float3 hpPoreOcc = 1.0;
  float2 nfDx = ddx(v2.xy), nfDy = ddy(v2.xy);   // (26/10) unas de los jugadores: derivadas fuera de las ramas
  float2 pdQ = (v2.xy - 0.5) * 11.1;              // (26/10 d) pelvis: mosaico del detalle de piel (0.40 uv por metro, 22.5 cm)
  float2 pdDx = ddx(pdQ), pdDy = ddy(pdQ);

  r0.xy = float2(-0.5,-0.5) + v0.xy;
  r0.xy = float2(0.125,0.125) * r0.xy;
  r0.yz = g_tex_mesh.Sample(g_samplerPoint_Wrap_s, r0.xy).xw;
  r0.x = g_psSystem.m_param.w * r0.z;
  r1.x = 1;
  r1.y = v1.w;
  r0.xy = r1.xy + -r0.xy;
  r0.xy = cmp(r0.xy < float2(0,0));
  r0.x = (int)r0.y | (int)r0.x;
  if (r0.x != 0) discard;
  r0.x = dot(v4.xyz, v4.xyz);
  r0.x = rsqrt(r0.x);
  r0.xyz = v4.xyz * r0.xxx;
  r0.w = dot(v5.xyz, v5.xyz);
  r0.w = rsqrt(r0.w);
  r1.xyz = v5.xyz * r0.www;
  r2.xyz = g_tex_normal.SampleBias(g_samplerLinear_Clamp_s, v2.xy, bBN).xyw;
  r2.x = r2.x * r2.z;
  r2.xy = r2.xy * float2(2,2) + float2(-1,-1);
  float2 nBase0 = r2.xy;   // (26/10 b) el normal map tal cual (poros para la piel real, union del brazo)
  // (26/10, v12.7) musculos con textura: el VS 1c02a92a (pes_limbs.hlsli) manda en v1.xyz = (definicion, venas, 7) cuanto marcar
  // el musculo que trabaja y las venas (brazos, piernas y manos de TorsoBody); en el resto del cuerpo v1.z no es 7 y no cambia nada
  float4 P305 = IniParams.Load(int2(305,0));
  bool lbOn = P305.x > 0.5 && v1.z > 6.5 && v1.z < 7.5;
  float lbDef = lbOn ? clamp(v1.x, 0.0, 2.0) : 0.0, lbVein = lbOn ? clamp(v1.y, 0.0, 2.0) : 0.0, lbVM = 0.0;
  // (07/12 azl302) mano: el VS manda 520 + cierre (0..7) en v1.z. En la mano R / G de pesVeins (t29) ya no son relieve de venas
  // (eran 128 planos): R = zona de piel que se estira sobre los nudillos con el puno cerrado (tools/fox/manos/zona_nudillo.py)
  bool hkHand = lbOn && abs(round((v1.z - 7.0) * 1200.0) - 521.5) < 6.0;
  { float lbQ = round((v1.z - 7.0) * 1200.0); if (lbQ > 527.5) { float4 H758 = IniParams.Load(int2(758, 0)); float k758 = H758.x > 0.0 ? H758.x : 1.0;
      // (30/12 vcc50i) v1.y = 2 + tension empaquetada: saturate() daba siempre 1 (venas a fondo en reposo). Ahora, el esfuerzo de la pierna
      lbVein = k758 * (H758.z > 0.5 ? 1.0 : lerp(0.15, 0.75, smoothstep(0.2, 0.85, floor((lbQ - 528.0) / 8.0) / 7.0)));
      float3 n758 = g_tex_normal.SampleBias(g_samplerLinear_Clamp_s, v2.xy, bBN + 2.0).xyw;   // grano de la piel: y758 0 = entero, 1 = suave
      r2.xy = lerp(r2.xy, float2(n758.x * n758.z, n758.y) * 2.0 - 1.0, saturate(H758.y)); } }   // (19/12 vcc50i) pierna: venas con la tension por grupo (v1.y), x758 cuanto (0 = 1); sin pes_veins_thigh.dds no cambia nada   // (08/11) pierna: v1.y = tension por grupo, no venas
  // (26/10) variante robusto / atletico del jugador: vrT (-1..1), cuanto de torso (VS) y de brazo (posicion de reposo en pR.xy (TEXCOORD10):
  // a mas de 20 cm del centro y arriba de la cadera; manos incluidas); x285 = (prendido, texturas, definicion)
  bool vrBody = v3.w > 1.999 && v3.w < 3.001;
  float4 P285 = IniParams.Load(int2(285,0));
  float vrT = (vrBody && P285.x > 0.5) ? PesVariantTCode(v6.w) : 0.0;
  float vrWa = max(vrT, 0.0), vrWr = max(-vrT, 0.0);
  float vrTm = vrBody ? PesSkinTorso(v6.w) : 0.0;
  float vrArm = vrBody ? saturate((abs(pR.x) - 0.20) / 0.05) * step(1.0, pR.y) * (1.0 - vrTm) : 0.0;
  float4 dbgC = PesDbgCuerpo();   // (16/11) x519: el torso se ve a traves (pes_debug_cuerpo.hlsli)
  if (vrTm > 0.5 && PesDbgSeeThrough(dbgC, v0.xy)) discard;
  float3 dbgAct = float3(-1.0, -1.0, -1.0); float dbgRel = -1.0;   // (20/12 tc7k1c) z519 = 4 / 5: tension por grupo y fuerza del relieve (vista Debug)
  if (vrBody && v5.w > 3.0) discard;   // (06/12 r6b39o) pecho / espalda tapados por la camiseta (VS: o5.w + 4 * PesTorsoHide)
  float vrDefK = P285.z > 0.0 ? P285.z : 1.0, vrTexK = P285.y > 0.0 ? P285.y : 1.0;
  // (26/10) los normal maps propios de TorsoBody (4096: torsob_nrm, arm_nrm, thigh_nrm) tienen el verde al reves para el juego:
  // la vista del juego es de mano izquierda y B = cross(N, T) * w queda invertida respecto de la textura (el relieve se veia
  // iluminado desde abajo: biceps y espalda "hacia adentro", sobre todo con la definicion alta). x286 = 1 lo corrige al final
  // (base, definicion, mapas de las variantes y venas estan todos en la convencion de la textura)
  uint tbW = 0, tbH = 0; g_tex_normal.GetDimensions(tbW, tbH);
  // (06/12 azl302) brazos y manos nuevos: sus texturas van a 2048 (Agustin: 4096 es mucho para su PC). Lo que se prendia solo con
  // el normal de 4096 de TorsoBody (piel real, costura del hombro, union, inclinacion) sigue igual en los brazos con el de 2048
  bool tbBig = tbW >= 4096 || (tbW >= 2048 && vrArm > 0.5);
  bool tbFlip = vrBody && tbBig && IniParams.Load(int2(286,0)).x > 0.5;
  // (26/10 c) pelvis "sin short" (SinCamiseta, tecla 4): la DLL enlaza t23 solo en ese dibujo; sus texturas (t20, t21, t23, t24)
  // cubren el cuadrante libre de abajo a la derecha de la textura del torso (u, v 0.5..1), reescalado a 0..1
  uint paW = 0, paH = 0; pesPelvisAlb.GetDimensions(paW, paH);
  bool pel = vrBody && paW > 0;
  float2 pelUV = saturate((v2.xy - 0.5) * 2.0);
  float4 P293 = IniParams.Load(int2(293,0));
  // (26/10 e) los pezones en la textura del torso de TorsoBody (u 0.2944 / 0.2056, v 0.233; ~1.5 cm = 0.011 en u): ahi la
  // definicion y los poros extra no entran (el pezon queda como lo dibujo TorsoBody; tools/fox/torso: nipple_mask)
  float nipM = 0.0;
  if (vrTm > 0.5 && !pel) {
    // (06/12 r6b39o) donde la textura viva de TorsoBody dibuja el pezon (torso_1..6_bsm y torsob_nrm 4096, medido: u 0.3218 / 0.1764,
    // v 0.1926 / 0.1915 = 3D (+-0.10, 1.36, 0.155)). Antes u 0.2944 / 0.2056, v 0.233 (6 cm mas abajo y 4 cm mas al centro, donde
    // la textura no tiene nada): sobre el pezon real se sumaban definicion, poros y zonas de piel (rosca)
    float2 q1 = (v2.xy - float2(0.3218, 0.1926)) / float2(0.0075, 0.0068), q2 = (v2.xy - float2(0.1764, 0.1915)) / float2(0.0075, 0.0068);
    nipM = max(exp(-0.5 * dot(q1, q1)), exp(-0.5 * dot(q2, q2)));
  }
  float shW = 0.0;   // (27/10) costura del hombro (x326; era 312, que el sol estable escribe cada cuadro): a los dos lados (torso y brazo) la misma funcion de la posicion de reposo
  {                  // -> el detalle propio de cada textura se va junto a la costura (normal y color fino): solo queda la malla
    float4 P312 = IniParams.Load(int2(326,0));
    if (P312.x > 0.5 && vrBody && tbBig && !pel && abs(pR.x) > 0.18 && pR.y > 1.15) {
      float sS = dot(float3(abs(pR.x), pR.y, 0.02) - float3(0.2631, 1.3704, 0.0195), float3(0.7611, -0.6432, -0.0839));
      shW = (1.0 - smoothstep(0.002, P312.y > 0.001 ? P312.y : 0.03, abs(sS))) * (P312.z > 0.001 ? saturate(P312.z) : 0.85);
    }
  }
  float armBand = 0.0;
  if (vrBody && tbBig && vrTm < 0.5 && P293.w > 0.5) {
    // (26/10 b) union del brazo con el torso (w293). (26/10 e) El relieve ya va cosido en las texturas (torso_seam.py: el mismo
    // micro relieve 3D a los dos lados del hombro, en pes_var_*_base_n). Lo que queda aca: el albedo de arm_bsm es un 4 % mas
    // claro en los 1 .. 6 cm junto a la costura (una franja clara en el hombro): se baja al tono del torso
    float sA = dot(float3(abs(pR.x), pR.y, 0.02) - float3(0.2631, 1.3704, 0.0195), float3(0.7611, -0.6432, -0.0839));
    if (abs(pR.x) > 0.20 && pR.y > 1.15) armBand = smoothstep(0.003, 0.012, sA) * (1.0 - smoothstep(0.045, 0.075, sA));
  }
  {   // (26/10 b) base esculpida (x289): el relieve que dibuja el normal map de TorsoBody ahora esta en la malla (filas 7..9 de los
      // datos del VS): esta textura le saca a la textura lo que la malla ya muestra (si no, se veria dos veces) y deja la espalda
      // suave (las lineas duras al 30 %). La DLL la enlaza solo en los torsos
    uint bfW = 0, bfH = 0; pesBaseFix.GetDimensions(bfW, bfH);
    bool bfArm = bfW > 0 && bfH == bfW;   // la del brazo cubre todo su atlas; la del torso, v 0..0.5 (2:1)
    if (vrBody && bfW > 0 && (pel || ((bfArm || v2.y < 0.5) && IniParams.Load(int2(289,0)).x > 0.5))) {
      // (06/12 r6b39o) torso del modelo unico (PesSkinVarMiss: el VS no le pudo poner la base esculpida porque los datos son de
      // TorsoBody): la textura le sacaba al normal map pectorales, abdominales y espalda que la malla no recibio (torso sin detalle).
      // Ahi solo queda junto al anillo del hombro (la costura de torso_seam.py: 4.5 cm, el mismo micro relieve que el brazo)
      float bfK = 1.0;
      if (!pel && !bfArm && PesSkinVarMiss(v6.w)) {
        const float3 bfC = float3(0.2631, 1.3704, 0.0195), bfN = float3(0.7611, -0.6432, -0.0839);
        float3 bfQ = float3(abs(pR.x), pR.y, pR.z) - bfC; float bfS = dot(bfQ, bfN), bfR = length(bfQ - bfS * bfN);
        bfK = (1.0 - smoothstep(0.045, 0.075, abs(bfS))) * (1.0 - smoothstep(0.11, 0.14, bfR));
      }
      r2.xy += bfK * pesBaseFix.SampleBias(g_samplerLinear_Clamp_s, pel ? pelUV : (bfArm ? v2.xy : float2(v2.x, v2.y * 2.0)), bBN).xy;
      float l2 = dot(r2.xy, r2.xy); if (l2 > 0.94) r2.xy *= rsqrt(l2 / 0.94);
    }
  }
  float pdAlb = 1.0;
  if (pel) {   // (26/10 d) pelvis: poros, lineas finas y manchitas de la piel del torso de TorsoBody (tools/fox/pelvis/skin_detail.py)
               // a la misma escala que en el torso; dos capas (la segunda girada 37 grados, su pendiente vuelta al marco de la uv),
               // mezcladas conservando la varianza: sin repeticion visible
    uint pdW = 0, pdH = 0; pesPelDetN.GetDimensions(pdW, pdH);
    if (pdW > 0) {
      const float2x2 pdR = float2x2(0.8, -0.6, 0.6, 0.8);
      float2 q2 = mul(pdR, pdQ) * 0.93 + float2(0.37, 0.61), d2x = mul(pdR, pdDx) * 0.93, d2y = mul(pdR, pdDy) * 0.93;
      float2 nA = pesPelDetN.SampleGrad(g_samplerLinear_Clamp_s, frac(pdQ), pdDx, pdDy).xy;
      float2 nB = mul(pesPelDetN.SampleGrad(g_samplerLinear_Clamp_s, frac(q2), d2x, d2y).xy, pdR);
      r2.xy += (nA + nB) * 0.7071;
      float aA = pesPelDetA.SampleGrad(g_samplerLinear_Clamp_s, frac(pdQ), pdDx, pdDy).x;
      float aB = pesPelDetA.SampleGrad(g_samplerLinear_Clamp_s, frac(q2), d2x, d2y).x;
      pdAlb = max(1.0 + ((2.0 * aA - 1.0) + (2.0 * aB - 1.0)) * 0.7071, 0.5);
    }
  }
  {   // (24/10) definicion muscular (x172, menu Musculatura): agranda o achica solo el relieve grande del normal map
      // (los musculos: el mismo mapa visto 11 veces mas chico), no los poros ni las lineas finas de la piel
    float defM = IniParams.Load(int2(172,0)).x; defM = defM > 0.01 ? clamp(defM, 0.0, 3.0) : 1.0;
    {   // (26/10 b) definicion propia del jugador: w de la fila de su posicion en la tabla de jugadores (skintone.cpp; 0 = la general)
      float4 stH = IniParams.Load(int2(194,0)); int stI = (int)round(v6.w) - 1000;
      if (stH.y > 0.5 && stI >= 0 && stI < min((int)(stH.x + 0.5), 20)) { float dP = IniParams.Load(int2(195 + 3 * stI, 0)).w; if (dP > 0.01) defM = clamp(dP, 0.0, 3.0); }
    }
    { float lbQ6 = round((v1.z - 7.0) * 1200.0); if (!(lbQ6 > 515.5 && lbQ6 < 527.5)) defM += lbDef; } dbgRel = defM;   // (26/10, v12.7) el musculo que trabaja: mas relieve solo ahi (06/12: en la mano x = cierre del dedo, no definicion)
    // (26/10) variantes: torso 1 - 0.75 robusto; brazos 1 + 0.10 atletico - 0.50 robusto (el atletico ya marca con la malla y los
    // mapas delta; con mas definicion las sombras del normal map se veian manchadas). (26/10 d) torso atletico +0.15 -> 0 y brazo
    // +0.20 -> +0.10: sumado a la malla y a la definicion del jugador llegaba a 80 grados en el esternon (manchas negras)
    defM *= 1.0 + vrDefK * (vrTm * (0.0 * vrWa - 0.75 * vrWr) + vrArm * (0.10 * vrWa - 0.50 * vrWr));
    if (abs(defM - 1.0) > 0.01) {
      float3 nM = g_tex_normal.SampleBias(g_samplerLinear_Clamp_s, v2.xy, bBN + 3.5).xyw;
      float2 mM = float2(nM.x * nM.z, nM.y) * 2.0 - 1.0;
      r2.xy += (defM - 1.0) * mM * (1.0 - nipM);   // (26/10 e) el pezon no se agranda (quedaba como una rosca)
      float l2 = dot(r2.xy, r2.xy); if (l2 > 0.94) r2.xy *= rsqrt(l2 / 0.94);
    }
  }
  if (abs(vrT) > 0.001) {   // (26/10) variantes del torso: el robusto un poco mas liso; mapas delta (pliegues, estrias / Adonis,
                            // serratos, trapecio...) en el espacio UV del torso (v 0..0.5 -> 0..1); venas de los brazos
    r2.xy *= 1.0 - 0.3 * vrWr * vrTm * vrDefK;
    uint vdW = 0, vdH = 0; pesVarRob.GetDimensions(vdW, vdH);
    if (vrTm > 0.001 && vdW > 0 && v2.y < 0.5) {
      float2 vuv = float2(v2.x, v2.y * 2.0);
      float2 vd = vrT < 0.0 ? pesVarRob.SampleBias(g_samplerLinear_Clamp_s, vuv, bBN).xy : pesVarAtl.SampleBias(g_samplerLinear_Clamp_s, vuv, bBN).xy;
      r2.xy += vd * abs(vrT) * vrTm * vrTexK;
      float l2 = dot(r2.xy, r2.xy); if (l2 > 0.94) r2.xy *= rsqrt(l2 / 0.94);
    }
    if (vrArm > 0.001 && P305.x > 0.5) lbVein = max(lbVein * (1.0 - 0.7 * vrWr * vrArm), 0.12 * vrWa * vrArm * max(P305.z, 0.0));   // (02/11) base del atletico a la mitad (se veia todo el partido)
  }
  {   // (26/10) columna marcada (todos los torsos de TorsoBody, con o sin variante): surco de la columna y erectores (x288 = fuerza;
      // la DLL enlaza t19 solo en los dibujos del torso). El robusto la tapa un poco y el atletico la marca un poco mas
    uint spW = 0, spH = 0; pesSpine.GetDimensions(spW, spH);
    float spK = IniParams.Load(int2(288,0)).x;
    if (vrBody && spW > 0 && spK > 0.001 && v2.y < 0.5) {
      float2 sd = pesSpine.SampleBias(g_samplerLinear_Clamp_s, float2(v2.x, v2.y * 2.0), bBN).xy;
      r2.xy += sd * min(spK, 3.0) * (1.0 - 0.5 * vrWr) * (1.0 - 0.5 * vrWa);   // (26/10 d) el atletico ya la esculpe en la malla
      float l2 = dot(r2.xy, r2.xy); if (l2 > 0.94) r2.xy *= rsqrt(l2 / 0.94);
    }
  }
  if (lbVein > 0.002) {   // (26/10, v12.7) venas: relieve de la textura de venas (mismo espacio tangente que arm_nrm) + mascara para el tono
    uint lvW = 0, lvH = 0; pesVeins.GetDimensions(lvW, lvH);
    if (lvW > 0) {
      float4 lv = pesVeins.SampleBias(g_samplerLinear_Clamp_s, v2.xy, bBN);
      if (hkHand) lv.xy = 0.5;   // (07/12) en la mano R = zona del nudillo, no relieve
      r2.xy += lbVein * (lv.xy * 2.0 - 1.0);
      float l2 = dot(r2.xy, r2.xy); if (l2 > 0.94) r2.xy *= rsqrt(l2 / 0.94);
      lbVM = saturate(lbVein * lv.z);
    }
  }
  float jsCav = 0.0, jsLift = 0.0;
  {   // (02/11 g) piel de las articulaciones segun la pose (Agustin: "el codo no se ve igual al doblarse que al estar estirado" y
      // "lo mismo con las manos"). tools/fox/torso/joint_skin.py deja en w de pesVeins (t29) la profundidad de los pliegues en
      // texeles: w > 0.5 atras / dorso (piel floja: se ven con la articulacion estirada y se van al doblar), w < 0.5 adelante / palma
      // (se hunden al doblar). La pendiente sale de 4 lecturas a un texel. El VS manda el doblez: codo en v1.z = 7 + acciones / 1200
      // (0..511, 0..7 el codo) y la mano 7 + (520 + cierre 0..7) / 1200. El codo sigue al slider "Codos" (w166).
    uint jvW = 0, jvH = 0; pesVeins.GetDimensions(jvW, jvH);
    if (lbOn && jvW > 0) {
      float jQ = round((v1.z - 7.0) * 1200.0);
      bool jHand = jQ > 515.5 && jQ < 527.5;   // (08/11) 528.. = piernas (pes_limb_relief.hlsli)
      float jB = jHand ? saturate((jQ - 520.0) / 7.0) : fmod(jQ, 8.0) / 7.0;
      if (jHand) {
        // (06/12, Agustin: "perfecto pasemoslo al juego") arrugas de flexion de la mano: w de pesVeins en la mano = ALTURA con signo de
        // las arrugas del escaneo por articulacion (tools/fox/manos/make_hand_wrinkle_w.py: (w - 0.5) x 6 = texeles, 1 texel ~0.35 mm).
        // Cada vertice trae el cierre de SU dedo en v1.x (pes_limbs.hlsli PesLimbOut). Palma: en reposo los pliegues quedan a 0.69 de lo
        // que trae el escaneo (Agustin 16:17: "el relajado deberia tener estas arrugas menos notorias") y al cerrar suben hasta x2;
        // dorso: la piel se estira sobre los nudillos y las arrugas se aplanan (x0.4 con el dedo cerrado).
        float jc = saturate(v1.x);
        float jPal = 0.0; { uint mW_ = 0, mH_ = 0; pesLimbMicroM.GetDimensions(mW_, mH_); if (mW_ > 0) { float4 mk_ = pesLimbMicroM.SampleLevel(g_samplerLinear_Clamp_s, v2.xy, 0); jPal = saturate(mk_.y / max(mk_.x + mk_.y, 1e-3)); } }
        // (06/12 b) solo del lado de la palma y los dedos por dentro (en el dorso el escaneo ya alcanza; con -0.6 se invertia), x0.7, y nada
        // en los ultimos 2.5 cm hacia la muneca (union con el brazo)
        float jWr = smoothstep(0.010, 0.025, dot(float3(abs(pR.x), pR.y, pR.z) - float3(0.5869, 1.0879, 0.0567), float3(0.6494, -0.7564, 0.0786)));
        // (08/12 azl302, Agustin: "creemos un normal detallado de relieve de tension de cada dedo, partes de la palma, y nudillos" /
        // "instalemos en el juego"; las arrugas de flexion aparte no gustaron y salieron) RELIEVE DE TENSION POR PARTES, como el visor:
        // en la mano pesVeins guarda dos alturas con signo en texeles ((c - 0.5) x 8; tools/fox/manos/tension_al_juego.py):
        //   w = partes de cada dedo (tendon sobre la falange, nudillos MCP / PIP / DIP, almohadillas, interoseo): con el cierre de SU
        //       dedo (v1.x);  y = palma (tenar, hipotenar, hueco), tendones extensores del dorso y del pulgar (tabaquera): con el cierre
        //       medio de la mano (jB). Base 0.15 en reposo. Cuanto: y305 "Definicion al trabajar" (0.7 = como el visor al 100 %).
        float tG = clamp(P305.y / 0.7, 0.0, 2.0) * jWr;
        float wF = (0.15 + 0.85 * jc) * tG, wP = (0.15 + 0.85 * jB) * tG;
        float2 jd = float2(1.0 / jvW, 1.0 / jvH);
        float4 tx0 = pesVeins.SampleLevel(g_samplerLinear_Clamp_s, v2.xy + float2(jd.x, 0.0), 0), tx1 = pesVeins.SampleLevel(g_samplerLinear_Clamp_s, v2.xy - float2(jd.x, 0.0), 0);
        float4 ty0 = pesVeins.SampleLevel(g_samplerLinear_Clamp_s, v2.xy + float2(0.0, jd.y), 0), ty1 = pesVeins.SampleLevel(g_samplerLinear_Clamp_s, v2.xy - float2(0.0, jd.y), 0);
        float4 jh = (float4(tx0.w, tx1.w, ty0.w, ty1.w) - 0.5) * (8.0 * wF) + (float4(tx0.y, tx1.y, ty0.y, ty1.y) - 0.5) * (8.0 * wP);   // altura en texeles
        float2 jTS = PesTanSigns(v4.xyz, v5.xyz, v3.xyz, hpDUx, hpDUy);
        float2 js = -float2((jh.x - jh.y) * jTS.x, (jh.z - jh.w) * jTS.y) * 0.5;
        r2.xy += clamp(js, -0.45, 0.45);
        float l2h = dot(r2.xy, r2.xy); if (l2h > 0.94) r2.xy *= rsqrt(l2h / 0.94);
        float4 tc = pesVeins.SampleLevel(g_samplerLinear_Clamp_s, v2.xy, 0);
        float jh0 = ((tc.w - 0.5) * wF + (tc.y - 0.5) * wP) * 8.0 * 0.345;   // mm
        jsCav = saturate(-jh0 / 0.6) * 0.35;   // hueco de la palma / tabaquera: apenas mas oscuro
        // puno cerrado: la piel tirante sobre los nudillos queda mas clara (la sangre se va), como el visor
        jsLift = (1.0 - jPal) * jc * saturate(jh0 / 0.30) * 0.35 * jWr;
      } else {
      float jK = jHand ? 1.0 : clamp(IniParams.Load(int2(166,0)).w, 0.7, 1.5);
      // (03/11) Agustin: "el brazo esta estirado no deberian verse arrugas, al doblarse si y el codo al doblarse tambien": en el codo
      // los dos lados aparecen con el doblez (estirado casi nada); la mano sigue como estaba (dorso con los dedos estirados)
      float kb = (jHand ? 1.0 - 0.85 * jB : 0.08 + 0.92 * jB) * jK, kf = (jHand ? 0.35 + 0.65 * jB : 0.08 + 0.92 * jB) * jK;
      float2 jd = float2(1.0 / jvW, 1.0 / jvH);
      float4 jw = float4(pesVeins.SampleBias(g_samplerLinear_Clamp_s, v2.xy + float2(jd.x, 0.0), bBN).w,
                         pesVeins.SampleBias(g_samplerLinear_Clamp_s, v2.xy - float2(jd.x, 0.0), bBN).w,
                         pesVeins.SampleBias(g_samplerLinear_Clamp_s, v2.xy + float2(0.0, jd.y), bBN).w,
                         pesVeins.SampleBias(g_samplerLinear_Clamp_s, v2.xy - float2(0.0, jd.y), bBN).w) - 0.5;
      float4 jh = (kb * max(jw, 0.0) + kf * max(-jw, 0.0)) * (2.0 * 2.0);   // profundidad (texeles, KQ = 2 en joint_skin.py) con la pose;
      // la pendiente del marco tangente: +x con +u, +y con -v (medido en el horneado)
      // (10/11) con los signos reales del marco tangente (PesTanSigns): antes fijo T = +u, B = -v (el pliegue del codo salia al reves donde no)
      float2 jTS = PesTanSigns(v4.xyz, v5.xyz, v3.xyz, hpDUx, hpDUy);
      float2 js = float2((jh.x - jh.y) * jTS.x, (jh.z - jh.w) * jTS.y) * (0.5 * 1.8);
      r2.xy += clamp(js, -0.45, 0.45);
      float l2 = dot(r2.xy, r2.xy); if (l2 > 0.94) r2.xy *= rsqrt(l2 / 0.94);
      jsCav = saturate(0.25 * dot(jh, float4(1, 1, 1, 1)) / (2.0 * 2.0) * 2.2);   // fondo del pliegue: mas oscuro
      float jl = pesVeins.SampleBias(g_samplerLinear_Clamp_s, v2.xy, bBN + 5.0).w - 0.5;
      jsLift = jHand ? saturate(jl * 14.0) * jB : 0.0;   // puno cerrado: la piel estirada sobre los nudillos mas clara (el codo ya no: arruga al doblar)
      }
    }
  }
  float lrCav = 0.0, lrCr = 0.0, lrTense = 0.0;
  float mudDirt = 0.0, mudWet = 0.0;   // (20/12 vcc50i) barro de la pierna (pes_leg_mud.hlsli)
  {   // (08/11, Agustin: "mejora las manos mas que nada y los brazos, asi como los muslos") relieve 3D de manos y piernas sobre la
      // posicion de reposo (pes_limb_relief.hlsli): tendones, nudillos, cubito y pliegues de la muneca; cuadriceps, rodilla, gemelos
      // y pliegues de la rodilla segun la pose. El VS manda la mano en 520 + cierre (0..7) y la pierna en 528 + rodilla (0..7) +
      // 8 x esfuerzo (0..7). Fuerza y305 (0.7 = 1) por la definicion general x172.
    float lrQ = round((v1.z - 7.0) * 1200.0);
    int lrK = !lbOn ? 0 : (lrQ > 515.5 && lrQ < 527.5) ? 1 : (lrQ > 527.5 && lrQ < 599.5) ? 2 : (lrQ > -0.5 && lrQ < 511.5) ? 3 : 0;   // (06/12) 3 = brazo
    if (lrK > 0) {
      float dGl = IniParams.Load(int2(172,0)).x; dGl = dGl > 0.01 ? clamp(dGl, 0.0, 3.0) : 1.0;
      // (08/11 m) con el relieve del cuerpo en la teselacion (w376, x4 de la altura real) la luz sigue a la forma: hasta x3
      // (08/11 n) en la mano solo x1.5 (con x3 los surcos del dorso salian como cortes oscuros) y por el relieve de la mano z417
      float lrW = saturate(IniParams.Load(int2(376,0)).w);
      float4 hO = IniParams.Load(int2(417,0)); float hRel = dot(abs(hO), float4(1,1,1,1)) < 1e-4 ? 1.0 : clamp(hO.z, 0.0, 3.0);
      float lrGain = clamp(P305.y / 0.7, 0.0, 2.0) * dGl * (lrK == 1 ? (1.0 + 0.5 * lrW) * hRel : lrK == 3 ? 1.0 : (1.0 + 2.0 * lrW));
      float la = lrK == 1 ? saturate((lrQ - 520.0) / 7.0) : (fmod(lrQ - 528.0, 8.0) + saturate(((v1.z - 7.0) * 1200.0 - lrQ) / 0.45)) / 7.0;   // (20/12 b) pierna: + la parte fina de la rodilla (arrugas v2 sin escalones)
      // (08/11) pierna: tension de cada grupo (pes_limbs.hlsli PesLegAct) en v1.y = 2 + (cuadriceps + 8 isquios + 64 gemelo) / 1024
      float na = round((v1.y - 2.0) * 1024.0);
      float3 lact = (lrK == 2 && v1.y > 1.99 && v1.y < 2.6) ? saturate(float3(fmod(na, 8.0), fmod(floor(na / 8.0), 8.0), floor(na / 64.0)) / 7.0) : float3(0.3, 0.3, 0.3);
      if (lrK == 3) {   // (06/12) brazo: normal de tension. El VS manda codo (0..7) + 8 x brazo arriba + 64 x esfuerzo; la tension de cada
        // grupo se arma igual que en el VS sin la tabla de la DLL (pes_limbs.hlsli PesArmBulge): biceps con el codo, antebrazo y
        // triceps con el esfuerzo. x263 (contraccion con el movimiento) la gradua, como al volumen.
        float aFl = smoothstep(0.15, 0.9, fmod(lrQ, 8.0) / 7.0), aUp = fmod(floor(lrQ / 8.0), 8.0) / 7.0, aEf = floor(lrQ / 64.0) / 7.0;
        float aFury = smoothstep(0.25, 0.8, aEf) * saturate(0.4 + 0.6 * max(aFl, aUp));
        float aB = aFl * (0.75 + 0.25 * aEf), aFx = max(aEf, aFury), aTr = max((1.0 - aFl) * aEf, 0.6 * aFury);
        lact = float3(aB, saturate(max(aTr, 0.5 * aB * aFx)), saturate(max(aFx, 0.6 * aFl)));
        lrGain *= clamp(IniParams.Load(int2(263,0)).x, 0.0, 2.0);
      }
      dbgAct = lact;
      float2 lc = PesLimbRelief(lrK, pR.xyz, la, lact, hpDPx, hpDPy, hpDUx, hpDUy, lrGain, r2.xy, PesTanSigns(v4.xyz, v5.xyz, v3.xyz, hpDUx, hpDUy));
      lrCav = lc.x * (lrK == 1 ? 0.5 : lrK == 3 ? 0.35 : 1.0); lrCr = lc.y;   // (08/11 n) la mano: fondo de los surcos la mitad de oscuro
      if (lrK == 2) lrTense = PesLegTense(float3(abs(pR.x), pR.y, pR.z), lact) * saturate(lrGain);
      if (lrK == 2) {   // (20/12 vcc50i) barro con relieve donde el juego ensucia la pierna (misma cantidad que Konami: Dirty x material 1)
        mudDirt = saturate(dot(g_psMaterial.m_materials[1].yzw, g_tex_Dirty.Sample(g_sampler_Dirty_s, v2.xy).xyz)) * PesMudGain();
        mudWet = sw2 ? saturate(max(sw2P.z, 0.6 * sw2P.x)) : 0.2;   // lluvia / sudor de este jugador
        if (mudDirt > 0.001) PesMudNormal(pR.xyz, mudDirt, mudWet, 0.5, hpDPx, hpDPy, hpDUx, hpDUy, PesTanSigns(v4.xyz, v5.xyz, v3.xyz, hpDUx, hpDUy), r2.xy);
      }
    }
  }
  float anatCav = 0.0;
  {   // (02/11) grupos musculares del brazo (Agustin: "mejor definicion del grupo de musculos"): las separaciones entre cabezas y
      // grupos (deltoides, biceps, herradura del triceps, braquiorradial, flexores / extensores, tendones de la muneca) que la malla
      // no tiene. Con la definicion general (x172) y la del jugador, mas en el musculo que trabaja (lbDef); el atletico mas, el
      // robusto menos. w305 >= 0 (la fila de las venas de las manos) no lo apaga: lo apaga x305 = 0 con todo lo demas.
    uint aaW = 0, aaH = 0; pesArmAnatN.GetDimensions(aaW, aaH);
    if (lbOn && aaW > 0) {
      float dG = IniParams.Load(int2(172,0)).x; dG = dG > 0.01 ? clamp(dG, 0.0, 3.0) : 1.0;
      // (02/11 b) cada grupo segun lo que hace el brazo (Agustin: "cada grupo de musculos se marque dependiendo la accion"): el VS
      // manda en v1.z = 7 + acciones / 1200 el codo (0..7), el brazo arriba (x8) y el esfuerzo (x64) de ESE brazo.
      //   biceps y braquial: el codo doblado (mas con esfuerzo); triceps: el brazo estirado con esfuerzo (empuja / braceo al correr);
      //   deltoides: el brazo arriba y el braceo; antebrazo: el esfuerzo (agarre, braceo) y algo el codo. Siempre queda un tono base.
      float acQ = round((v1.z - 7.0) * 1200.0);
      float acF = fmod(acQ, 8.0) / 7.0, acU = fmod(floor(acQ / 8.0), 8.0) / 7.0, acE = floor(acQ / 64.0) / 7.0;
      float4 gW = float4(0, 0, 0, 0);
      uint agW = 0, agH = 0; pesArmAnatG.GetDimensions(agW, agH);
      if (agW > 0) gW = pesArmAnatG.SampleLevel(g_samplerLinear_Clamp_s, v2.xy, 0);
      float4 gAct = float4(saturate(0.9 * acU + 0.5 * acE),            // deltoides
                           saturate(acF * (0.55 + 0.45 * acE) + 0.15 * acE),   // biceps
                           saturate((1.0 - acF) * acE * 0.9 + 0.25 * acE),     // triceps
                           saturate(0.75 * acE + 0.3 * acF));                 // antebrazo
      float gK = 0.45 + 1.1 * dot(gW, gAct) + 0.45 * (1.0 - saturate(dot(gW, float4(1, 1, 1, 1))));   // tono base 0.45 (codo y bordes: fijo)
      float aK = saturate(0.55 * dG) * gK * (1.0 + 0.5 * vrWa - 0.6 * vrWr) * (1.0 + 1.2 * saturate(IniParams.Load(int2(376,0)).w));   // (08/11 m) como el relieve teselado
      { float aT, aTh; PesArmFrame(float3(abs(pR.x), pR.y, pR.z), aT, aTh); aK *= 1.0 - PesArSS(0.385, 0.415, aT); }   // (06/12 b) el brazo nuevo es mas corto: los grupos horneados sobre TorsoBody llegaban al borde de la muneca (linea con la mano)
      r2.xy += aK * pesArmAnatN.SampleBias(g_samplerLinear_Clamp_s, v2.xy, bBN).xy;
      float l2 = dot(r2.xy, r2.xy); if (l2 > 0.94) r2.xy *= rsqrt(l2 / 0.94);
      anatCav = saturate(aK) * (1.0 - pesArmAnatC.SampleBias(g_samplerLinear_Clamp_s, v2.xy, bBN).x);
      lrTense = max(lrTense, saturate((gK - 0.45) / 1.1) * saturate(0.55 * dG));   // (08/11) brazo: el grupo que trabaja (srm / trm)
    }
  }
  if (hpK > 0.001 && P94h.w > 0.5) {   // (20/10) micro normal de poros, mismo mosaico en reposo que la cara: sigue sin costura
    float4 guide = pesFacePores.Sample(g_samplerLinear_Clamp_s, v2.xy);   // R densidad, G tamano, B zona T, A arruguitas
    float4 guide2 = pesFacePores2.Sample(g_samplerLinear_Clamp_s, v2.xy);  // R frente, G sobre las cejas, B cuello, A = 1 - labios (v6: los dos labios)
    float4 hpFZp = pesZones.Sample(g_samplerLinear_Clamp_s, v2.xy);       // G labios, A piel
    // (04/11 poros v5) seis relieves por zona a tamano real fijo, mezcla RNM y signo del marco verificado, como la cara (pes_pores.hlsli)
    PesPores pp = PesTriPores5(pesSkinMicro, pesSkinLarge, pesSkinFhead, pesSkinCrepe, pesSkinLips, pesSkinNeck, g_samplerLinear_Clamp_s,
                               hpPM, hpDPx, hpDPy, hpDUx, hpDUy, float4(guide.g, guide.a, 1.0 - guide2.a, guide2.b), guide2.rg, hpHasR);
    float near = pp.near;
    if (near > 0.001) {
      hpTZone = guide.b;
      float skinM = lerp(0.5, 1.0, hpFZp.a);
      float wPore = saturate(guide2.a - guide.a - guide2.b);
      float str = clamp(P94h.x, 0.0, 2.0) * near * 1.1 * skinM * lerp(0.8, 0.25 + 1.0 * guide.r, wPore) * hpK;
      float2 hpTS = PesTanSigns(v4.xyz, v5.xyz, v3.xyz, hpDUx, hpDUy);
      float3 hpNb = PesRNM(float3(r2.xy, sqrt(saturate(1.0 - dot(r2.xy, r2.xy)))), normalize(float3(pp.dT * hpTS * str, 1.0)));
      r2.xy = hpNb.xy;
      hpPoreA = pp.a * near * lerp(0.5, 0.3 + guide.r, wPore);
      hpPoreC = hpPoreA * pp.close;   // hueco del poro solo en primer plano real (ver pes_pores.hlsli)
      hpPoreOcc = 1.0 - hpPoreC * lerp(0.5, saturate(guide.r * (0.6 + 0.4 * guide.g)), wPore) * saturate(P94h.x) * 0.10;   // (04/11 v6) gris y suave: el poro se ve por la luz y el brillo, no pintado de color
      hpMicroVar = pp.var * saturate(P94h.x * 0.7) * skinM;
    }
  }
  float lmCav = 0.0, lmVar = 0.0, lmNail = 0.0, lmClose = 0.0;
  {   // (26/10 d) tope del relieve (x307 prendido, y307 inclinacion maxima en grados) en el cuerpo de TorsoBody: malla esculpida +
      // normal map + definicion se sumaban (atletico con definicion alta: hasta 80 grados en el esternon, el borde del pectoral, la
      // linea alba y el pliegue del codo, que en el juego se veian como manchas negras). Se suma la inclinacion de la malla
      // (t31 base, t32 atletico, t33 robusto, mezcladas como el VS: base -> variante con |t|) al normal map, el total se limita con
      // una curva suave desde el 60 % del tope y se le vuelve a restar la de la malla. Sin esos mapas (piernas, manos, pelvis)
      // se limita solo la textura
    float4 P307 = IniParams.Load(int2(307,0));
    if (vrBody && tbBig && P307.x > 0.5) {
      float Ls = sin(radians(clamp(P307.y > 1.0 ? P307.y : 49.0, 20.0, 85.0))), Ks = 0.6 * Ls;
      float2 mt = float2(0.0, 0.0);
      uint tlW = 0, tlH = 0; pesTiltB.GetDimensions(tlW, tlH);
      bool tlArm = tlW > 0 && tlW == tlH;
      if (tlW > 0 && (tlArm || v2.y < 0.5)) {
        float2 tuv = tlArm ? v2.xy : float2(v2.x, v2.y * 2.0);
        float2 mb = IniParams.Load(int2(289,0)).x > 0.5 ? pesTiltB.SampleLevel(g_samplerLinear_Clamp_s, tuv, 0).xy : float2(0.0, 0.0);
        float2 mv = mb;
        if (vrT > 0.001) mv = pesTiltA.SampleLevel(g_samplerLinear_Clamp_s, tuv, 0).xy;
        else if (vrT < -0.001) mv = pesTiltR.SampleLevel(g_samplerLinear_Clamp_s, tuv, 0).xy;
        mt = lerp(mb, mv, abs(vrT));
      }
      float2 tot = r2.xy + mt; float tl = length(tot);
      if (tl > Ks) { float f = Ks + (Ls - Ks) * tanh((tl - Ks) / (Ls - Ks)); r2.xy = tot * (f / tl) - mt; }
    }
  }
  if ((bodyOn || headPiece) && P35b.w > 0.5) {   // cavidades desde el normal map (codo, rodilla, nudillos, tendones)
    float bnz = sqrt(saturate(1.0 - dot(r2.xy, r2.xy)));
    bCav = 1.0 - saturate(P35b.x) * smoothstep(0.02, 0.35, 1.0 - bnz) * 0.55;
  }
  if (shW > 0.001) r2.xy *= 1.0 - shW;   // (27/10) costura del hombro: sin el relieve propio de cada lado
  if (tbFlip) r2.y = -r2.y;   // (26/10) TorsoBody: verde a la convencion del juego (x286)
  {   // (06/12 azl302) MICRODETALLE DE BRAZOS Y MANOS (Agustin: "mas texturas ... inspirarte en Unreal ... texturas agregadas ...
      // modificar como el normal afecta"): relieve fino de tamano real (dorso: surcos en rombos, foliculos y poros; palma: crestas
      // de las huellas) proyectado sobre la posicion de reposo como los poros de la cara, mezclado con RNM sobre el normal del atlas.
      // Lo que el pixel ya no resuelve pasa a rugosidad (Toksvig) y la cavidad baja el brillo (abajo, en o2.y / r0.x). La una (B de
      // la mascara) queda sin micro y con brillo liso. z558: 0 = completo, 1 = sin microdetalle (la fila es la de las manos)
    uint lmW = 0, lmH = 0; pesLimbMicroM.GetDimensions(lmW, lmH);
    float lmK = 1.0 - saturate(IniParams.Load(int2(558,0)).z);
    if (lmW > 0 && vrBody && vrArm > 0.5 && pR.w > 0.5 && pR.w < 1.5) {
      float4 lmM = pesLimbMicroM.SampleLevel(g_samplerLinear_Clamp_s, v2.xy, 0);
      lmNail = saturate(lmM.z);
      // (06/12 b, Agustin: "se marcan mucho las marcas de las falanges ... jugar con el sss, la luz, el ambient occlusion, el rebote de
      // luz"): el normal de la mano ahora sale de un escaneo real (pliegues suaves) y la oclusion de esos pliegues viene horneada en
      // el alfa de la mascara. Entra por bCav: con la piel v2 el fondo del pliegue no se oscurece a gris sino que toma el rebote
      // calido de la piel de enfrente y pierde brillo (oclusion especular); la cavidad sacada de la pendiente del normal baja a la
      // mitad en brazos y manos (era la que dejaba las falanges marcadas con lineas oscuras)
      bCav = lerp(1.0, bCav, 0.5) * lerp(1.0, saturate(lmM.w), 0.85);
      PesLimbMicro lm = PesTriLimb(pesLimbMicroD, pesLimbMicroV, g_samplerLinear_Clamp_s, hpPM, hpDPx, hpDPy, hpDUx, hpDUy,
                                   lmM.x * lmK, lmM.y * lmK * 0.6);   // las huellas de la palma, mas suaves (a 30 cm casi no se ven)
      if (lm.near > 0.001) {
        float2 lmTS = PesTanSigns(v4.xyz, v5.xyz, v3.xyz, hpDUx, hpDUy);
        float3 lmNb = PesRNM(float3(r2.xy, sqrt(saturate(1.0 - dot(r2.xy, r2.xy)))), normalize(float3(lm.dT * lmTS * lm.near, 1.0)));
        r2.xy = lmNb.xy;
        lmCav = lm.cav * lm.near; lmClose = lm.close; lmVar = lm.var;
        // (07/12 azl302, Agustin: nudillos con el puno cerrado "mejorar la calidad y el equilibrio de color", "no aplanes agrega detalle
        // de manera natural"): donde la piel se estira sobre los nudillos (R de pesVeins x cierre del dedo en v1.x) el relieve del atlas
        // y el micro quedan estirados; se suma una segunda capa del micro de dorso a 1.85 veces la frecuencia (corrida 7.4 mm), con su
        // cavidad en el brillo: la piel tirante conserva grano fino de tamano real en vez de verse corrida
        float hkSt = 0.0;
        [branch] if (hkHand) { uint hkW = 0, hkH = 0; pesVeins.GetDimensions(hkW, hkH);
          if (hkW > 0) hkSt = saturate((pesVeins.SampleLevel(g_samplerLinear_Clamp_s, v2.xy, 0).x - 0.5) * 2.0) * saturate(v1.x); }
        [branch] if (hkSt > 0.02 && lmM.x > 0.02) {
          PesLimbMicro lm2 = PesTriLimb(pesLimbMicroD, pesLimbMicroV, g_samplerLinear_Clamp_s, hpPM * 1.85 + 0.0074, hpDPx * 1.85, hpDPy * 1.85,
                                        hpDUx, hpDUy, lmM.x * lmK * hkSt * 0.8, 0.0);
          if (lm2.near > 0.001) {
            r2.xy = PesRNM(float3(r2.xy, sqrt(saturate(1.0 - dot(r2.xy, r2.xy)))), normalize(float3(lm2.dT * lmTS * lm2.near, 1.0))).xy;
            lmCav = saturate(lmCav + lm2.cav * lm2.near); lmVar += lm2.var;
          }
        }
      }
    }
  }
  r1.xyz = r2.yyy * r1.xyz;
  r0.xyz = r0.xyz * r2.xxx + r1.xyz;
  r0.w = dot(v6.xyz, v6.xyz);
  r0.w = rsqrt(r0.w);
  r1.xyz = v6.xyz * r0.www;
  r0.w = -r2.x * r2.x + 1;
  r0.w = -r2.y * r2.y + r0.w;
  r0.w = max(0, r0.w);
  r0.w = 9.99999975e-005 + r0.w;
  r1.w = rsqrt(r0.w);
  r0.w = r1.w * r0.w;
  r0.xyz = r1.xyz * r0.www + r0.xyz;
  r0.w = dot(r0.xyz, r0.xyz);
  r0.w = rsqrt(r0.w);
  r0.xyz = r0.xyz * r0.www;
  r0.w = dot(v3.xyz, v3.xyz);
  r0.w = rsqrt(r0.w);
  r1.xyz = v3.xyz * r0.www;
  r0.w = dot(r0.xyz, r1.xyz);
  float bNoV = saturate(r0.w);   // (12/11) piel v2: N.V para la oclusion especular de las cavidades
  r0.w = saturate(1 + -r0.w);
  r0.w = log2(r0.w);
  r0.w = g_psMaterial.m_materials[1].x * r0.w;
  r0.w = exp2(r0.w);
  r1.xy = g_tex_srm.SampleBias(g_samplerLinear_Clamp_s, v2.xy, bBD).xy;
  // (26/10 b) piel real (x293 prendido, y293 brillo, z293 translucidez) en el cuerpo de TorsoBody (torso, brazos, piernas):
  // srm / trm de TorsoBody son parejos (brillo 0.9 y rugosidad en el tope en todos lados, translucidez 0.14: piel de arcilla).
  // Ahora: piel satinada con los poros y las lineas finas del normal map cortando el brillo (mas rugosos, menos brillo) y, en el
  // torso, zonas (pes_var_torso_skin_a/b: esternon, entre los omoplatos, hombros y espalda baja mas grasos; costados mas mates;
  // translucidez mayor en la carne y menor sobre hueso; un poco de rubor). (26/10 c) Brazos: pes_var_arm_skin_a/b (codo, adentro
  // del brazo, muneca, antebrazo de afuera, hombro). Afuera del torso y los brazos: los valores del borde del torso
  float skTrans = -1.0, skRed = 0.0;
  if (vrBody && tbBig && P293.x > 0.5) {
    float4 skA = float4(0.80, 0.66, 0.30, 0.5);   // brillo, rugosidad, translucidez, rubor (= torso_skin.DEF). (26/10 d) rugosidad
                                                  // 0.45 -> 0.66 (la de TorsoBody es 0.70): con 0.45 el sol y los reflejos del
                                                  // cielo daban piel mojada en todo el cuerpo
    uint saW = 0, saH = 0; pesSkinA.GetDimensions(saW, saH);
    bool saArm = saW > 0 && saH == saW;   // (26/10 c) la de los brazos cubre todo su atlas; la del torso, v 0..0.5 (2:1)
    if (saW > 0 && (pel || saArm || v2.y < 0.5)) {
      float2 suv = pel ? pelUV : (saArm ? v2.xy : float2(v2.x, v2.y * 2.0));
      skA.xy = pesSkinA.SampleBias(g_samplerLinear_Clamp_s, suv, bBD).xy;
      skA.zw = pesSkinB.SampleBias(g_samplerLinear_Clamp_s, suv, bBD).xy;
    }
    // (06/12 azl302) manos nuevas con unas en la malla: brillo y rugosidad de la textura srm (piel 0.80 / 0.66 = el valor de arriba,
    // palma y yemas mas mates, unas brillantes y lisas). La mano se reconoce por el codigo que manda su VS (v1.z = 7 + (520 + cierre) / 1200)
    // (08/12 azl302, Agustin: "inspirate en el original, el brillo sirve para dar detalle") brazo y mano: el detalle fino del brillo es el
    // de arm_srm como en el original de Konami (R = 0.887 menos la cavidad del relieve; G = 0.698 con codo / nudillos / unas mas lisos),
    // sobre el nivel de la piel real (zonas del brazo; mano 0.80 / 0.66). Antes la mano tomaba el srm tal cual y el brazo no lo usaba.
    // (14/12 azl302, Agustin: "el brillo del torso es plano, el del brazo tiene poros") torso: torsob_srm nuevo con los poros reales
    // del brazo de Konami (mismo nivel 0.887 / 0.698): el torso toma el detalle igual que el brazo y la union del hombro no se corta
    { float hQs = round((v1.z - 7.0) * 1200.0); bool hSk = saW == 0 && hQs > 515.5 && hQs < 527.5;
      bool tSk = vrTm > 0.5 && !pel && !saArm && saW > 0 && v2.y < 0.5;
      if (hSk || (saArm && !pel) || tSk) { skA.x *= clamp(r1.x / 0.887, 0.2, 1.15); skA.y = saturate(skA.y + (r1.y - 0.698)); } }
    float3 nbS = g_tex_normal.SampleBias(g_samplerLinear_Clamp_s, v2.xy, bBN + 2.5).xyw;
    float hf = saturate(length(nBase0 - (float2(nbS.x * nbS.z, nbS.y) * 2.0 - 1.0)) / 0.12) * (1.0 - nipM);   // poros y lineas finas (26/10 e: no en el pezon)
    r1.x = saturate(skA.x * (1.0 - 0.35 * hf) * (P293.y > 0.0 ? P293.y : 1.0));
    r1.y = saturate(skA.y + 0.10 * hf + clamp(IniParams.Load(int2(306,0)).x, -0.3, 0.3));   // (26/10 d) x306: mas mate (+) / satinada (-)
    float trT = g_tex_translucent.Sample(g_samplerLinear_Clamp_s, v2.xy).y;   // relativo al 0.143 de TorsoBody (dedos, etc.)
    skTrans = saturate(skA.z * (trT / 0.143) * (P293.z > 0.0 ? P293.z : 1.0));
    skRed = skA.w - 0.5;
  }
  r1.z = g_psMaterial.m_materials[2].w * r1.x;
  r0.w = r1.z * r0.w;
  r2.xyz = g_tex_Dirty.Sample(g_sampler_Dirty_s, v2.xy).xyz;
  r1.z = saturate(dot(g_psMaterial.m_materials[1].yzw, r2.xyz));
  r2.xy = r1.yy * float2(255,255) + float2(-205,-170);
  r1.w = r2.x * -0.00800000038 + 0.930000007;
  r2.x = 0.0110000009 * r2.y;
  r2.x = saturate(r2.x);
  r2.x = min(0.660000026, r2.x);
  r2.x = r1.y * r2.x + -r1.y;
  r2.x = r1.z * r2.x + r1.y;
  r1.w = max(0.730000019, r1.w);
  r1.w = min(0.930000007, r1.w);
  r2.yzw = g_tex_diffuse.SampleBias(g_samplerLinear_Clamp_s, v2.xy, bBD).xyz;
  const float3 dbgTex = r2.yzw;   // (16/11) z519 = 2: la textura tal cual
  {   // (16/11, Agustin: franja clara arriba del brazo sin camiseta) el arm_bsm de las caras reales viene palido donde lo tapa la manga.
      // Sin cambiar la textura: en los primeros 5 cm desde la union (fundido hasta 12) el PROMEDIO del brazo se lleva al del torso del
      // mismo jugador (t46, lo enlaza la DLL solo en brazos de cara real con x327 = 2). La correccion nunca pasa de la que pide la franja
      // de union: donde el brazo ya tiene el tono del torso, o hay un tatuaje, queda como esta.
    uint abW = 0, abH = 0; pesTorsoArm.GetDimensions(abW, abH);
    if (abW > 16 && pR.w > 0.5 && pR.w < 9.0) {
      float3 abQ = float3(abs(pR.x), pR.y, pR.z) - float3(0.2631, 1.3704, 0.0195);
      float abS = dot(abQ, float3(0.7611, -0.6432, -0.0839));
      float abK = (abS > -0.01 && dot(abQ, abQ) < 0.18 * 0.18) ? 1.0 - smoothstep(0.05, 0.12, abS) : 0.0;
      if (abK > 0.001) {
        bool abR = pR.x > 0.0;
        float3 abT = 0.25 * (pesTorsoArm.SampleLevel(g_samplerLinear_Clamp_s, abR ? float2(0.504, 0.096) : float2(0.409, 0.096), 5.0).xyz
                           + pesTorsoArm.SampleLevel(g_samplerLinear_Clamp_s, abR ? float2(0.458, 0.132) : float2(0.046, 0.136), 5.0).xyz
                           + pesTorsoArm.SampleLevel(g_samplerLinear_Clamp_s, abR ? float2(0.507, 0.174) : float2(0.502, 0.188), 5.0).xyz
                           + pesTorsoArm.SampleLevel(g_samplerLinear_Clamp_s, abR ? float2(0.564, 0.136) : float2(0.938, 0.136), 5.0).xyz);
        uint abDW = 0, abDH = 0; g_tex_diffuse.GetDimensions(abDW, abDH);
        float abM = max(log2(max((float)abDW, 128.0)) - 7.0, 0.0);
        float abU0 = abR ? 0.600 : 0.400, abU1 = abR ? 0.675 : 0.325, abU2 = abR ? 0.732 : 0.268, abU3 = abR ? 0.663 : 0.337;
        float3 abB = 0.25 * (g_tex_diffuse.SampleLevel(g_samplerLinear_Clamp_s, float2(abU0, 0.973), abM).xyz + g_tex_diffuse.SampleLevel(g_samplerLinear_Clamp_s, float2(abU1, 0.978), abM).xyz
                           + g_tex_diffuse.SampleLevel(g_samplerLinear_Clamp_s, float2(abU2, 0.978), abM).xyz + g_tex_diffuse.SampleLevel(g_samplerLinear_Clamp_s, float2(abU3, 0.974), abM).xyz);
        float3 abRb = clamp(abT / max(abB, 0.002), 0.6, 1.6);                                              // lo que pide la franja de union
        float3 abRl = abT / max(g_tex_diffuse.SampleLevel(g_samplerLinear_Clamp_s, v2.xy, abM).xyz, 0.002);   // lo que pide este punto
        float3 abRr = clamp(abRl, min(abRb, 1.0), max(abRb, 1.0));
        r2.yzw *= lerp(float3(1.0, 1.0, 1.0), abRr, abK);
      }
    }
  }
  const float3 tAlb0 = r2.yzw;   // (27/10 d) color del torso tal cual la textura (como el juego: pedido de Agustin)
  const bool tOrig = vrTm > 0.5 && !pel;   // torso de TorsoBody: sin retoques de color del mod (definicion, costura, rubor, tono propio)
  if (shW > 0.001) r2.yzw = lerp(r2.yzw, g_tex_diffuse.SampleLevel(g_samplerLinear_Clamp_s, v2.xy, 6.0).xyz, shW);   // (27/10) solo el color medio
  {   // (26/10 j) definicion en el color (x311): y311 = la de cada tipo de cuerpo (pes_var_torso_rob_m.dds G = gordo, B = atletico:
      // la luz de arriba horneada como en el torso_1 propio, sobre el cambio de relieve de la variante; 0.5 = nada); z311 = el alfa
      // del bsm del torso (detalle fino del relieve; 0.5 = nada; se puede retocar a mano). factor = 1 + (v - 0.5) * 0.8
    float4 P311 = IniParams.Load(int2(311,0));
    if (P311.x > 0.5 && vrTm > 0.5 && !pel && v2.y < 0.5 && tbBig) {
      if (P311.z > 0.001) {
        float da = g_tex_diffuse.SampleBias(g_samplerLinear_Clamp_s, v2.xy, bBD).w;
        r2.yzw *= max(1.0 + (da - 0.5) * 0.8 * P311.z, 0.0);
      }
      uint dvW = 0, dvH = 0; pesVarStr.GetDimensions(dvW, dvH);
      if (P311.y > 0.001 && abs(vrT) > 0.001 && dvW > 0) {
        float3 dvm = pesVarStr.SampleBias(g_samplerLinear_Clamp_s, float2(v2.x, v2.y * 2.0), bBD).xyz;
        float dv = vrT < 0.0 ? dvm.y : dvm.z;
        r2.yzw *= max(1.0 + (dv - 0.5) * 0.8 * abs(vrT) * vrTm * P311.y, 0.0);
      }
    }
  }
  if (abs(skRed) > 0.001) r2.yzw *= 1.0 + skRed * float3(0.10, -0.03, -0.05);   // (26/10 b) rubor de la piel real
  // (26/10 i) sin la correccion de la franja clara del brazo: las texturas del torso y del brazo ya son continuas en 3D en el
  // hombro (tools/torsobody/seam_tex.py); oscurecer el brazo aca dejaba ahora el torso mas claro (la linea del hombro)
  // if (armBand > 0.001) r2.yzw *= 1.0 - 0.035 * armBand;
  if (pel) r2.yzw *= pesPelvisAlb.SampleBias(g_samplerLinear_Clamp_s, pelUV, bBD).x * 2.0 * pdAlb;   // (26/10 c) tono y manchas de la pelvis (d: y el detalle)
  {   // (26/10, v12.6) unas de los jugadores con textura de brazo propia (caras reales: arm_bsm.ftex de la cara, el atlas de
      // Konami a 2048 con las unas pintadas para la mano de Konami). Solo en la mano de TorsoBody (VS 1c02a92a: v3.w en [2, 3];
      // posicion de reposo en pR.xy (TEXCOORD10), las manos estan a mas de 55 cm del centro; uv de las manos) y solo si la textura no es la de
      // TorsoBody (4096): la una pintada se borra y la placa 3D toma el color de esa una (pes_nailfix.hlsli). x304 prendido,
      // y304 cuanto
    float4 P304 = IniParams.Load(int2(304,0));
    uint nfW = 0, nfH = 0; g_tex_diffuse.GetDimensions(nfW, nfH);
    bool nfHand = v3.w > 1.999 && v3.w < 3.001 && abs(pR.x) > 0.55 && pR.y < 1.15 && v2.y > 0.64;
    if (P304.x > 0.5 && P304.y > 0.001 && nfHand && nfW > 0 && nfW < 4096) {
      float nfB = exp2(bBD);
      r2.yzw = PesNailFix(g_tex_diffuse, g_samplerLinear_Clamp_s, v2.xy, nfDx * nfB, nfDy * nfB, r2.yzw, saturate(P304.y));
    }
  }
  if (lbVM > 0.001) r2.yzw *= lerp(float3(1.0, 1.0, 1.0), float3(0.86, 0.91, 0.99), lbVM * 0.6);
  if (jsCav > 0.001) r2.yzw *= lerp(float3(1.0, 1.0, 1.0), float3(0.84, 0.80, 0.80), jsCav * 0.6);   // (02/11 g) pliegue de la articulacion
  if (jsLift > 0.001) r2.yzw = lerp(r2.yzw, r2.yzw * float3(1.06, 1.04, 1.05), saturate(jsLift));    // (02/11 g) piel estirada sobre el hueso
  if (anatCav > 0.001) r2.yzw *= lerp(float3(1.0, 1.0, 1.0), float3(0.90, 0.86, 0.85), anatCav * 0.7);   // (02/11) surco entre musculos: un poco mas oscuro y calido   // (26/10, v12.7) la vena: un poco mas oscura y fria
  if (lrCav > 0.001) r2.yzw *= lerp(float3(1.0, 1.0, 1.0), float3(0.90, 0.86, 0.85), lrCav * 0.6);   // (08/11) surcos de manos y piernas
  if (lrCr > 0.001) r2.yzw *= lerp(float3(1.0, 1.0, 1.0), float3(0.84, 0.80, 0.80), lrCr * 0.5);    // (08/11) fondo de los pliegues de la muneca / rodilla
  if (vrWr > 0.001 && vrTm > 0.001 && v2.y < 0.5) {   // (26/10) estrias del robusto: un poco mas claras (blanquecinas)
    uint vsW = 0, vsH = 0; pesVarStr.GetDimensions(vsW, vsH);
    if (vsW > 0) {
      float vs = pesVarStr.SampleBias(g_samplerLinear_Clamp_s, float2(v2.x, v2.y * 2.0), bBD).x;
      r2.yzw = lerp(r2.yzw, r2.yzw * float3(1.07, 1.02, 1.03) + 0.008, saturate(vs * 0.6 * vrWr * vrTm * vrTexK));
    }
  }
  if (tOrig) r2.yzw = tAlb0;
  r3.xyz = r2.yzw * r1.www + -r2.yzw;
  r2.yzw = r1.zzz * r3.xyz + r2.yzw;
  // (20/10) cabeza de las genericas: el mismo color y la misma translucidez que el shader de cara (5ce3 / ce188)
  float hpTrans = g_tex_translucent.Sample(g_samplerLinear_Clamp_s, v2.xy).y;
  if (skTrans >= 0.0) hpTrans = skTrans;   // (26/10 b) piel real
  float hpFilm = 0.0;
  // (01/11) color base de la cara en TODA la cabeza generica (cuello, orejas, nuca, cuero cabelludo y patillas), con
  // "Mejoras de piel (cara)" prendida, aunque x147 este apagado: la cara (5ce3 / ce188) satura el albedo (y), calienta lo
  // fino (x2) y escala la translucidez (x); la cabeza quedaba con el color y la translucidez del juego y se veia el salto de
  // color en el borde de la mascara (zona del pelo). Lo propio de la cara (sudor, poros, sangre, zona T) sigue solo en hpK.
  bool hpBaseOn = (P0b.w > 0.5) && hpHasR;
  float3 hpBA0 = r2.yzw; float hpBT0 = hpTrans;
  float3 hpBA = hpBA0; float hpBT = hpBT0;
  if (hpBaseOn) {
    float bSat = P0b.y > 0 ? P0b.y : 1.0;
    float bLum = dot(hpBA0, float3(0.2126, 0.7152, 0.0722));
    hpBA = max(0, lerp(bLum.xxx, hpBA0, bSat));
    hpBA = sk2 ? saturate(PesSk2Blood(hpBA, 0.30 * saturate(hpBT0 * IniParams.Load(int2(2,0)).x)))   // (12/11) v2: como la cara
               : saturate(hpBA * lerp(float3(1,1,1), float3(1.04, 0.98, 0.96), saturate(hpBT0 * IniParams.Load(int2(2,0)).x)));
    hpBT = saturate(hpBT0 * (P0b.x > 0 ? P0b.x : 1.0));
  }
  if (hpK > 0.001) {
    float3 hpAlb0 = r2.yzw; float hpTr0 = hpTrans;
    float4 P2h = IniParams.Load(int2(2,0));
    float4 P62h = IniParams.Load(int2(62,0));
    float hpBlood = 0.0;
    if (P62h.x > 0.5) {   // mapa de SSS de la cara: orejas, nariz y labios finos; sangre
      float4 sm = pesSSSMap.Sample(g_samplerLinear_Clamp_s, v2.xy);
      float k = sm.w;
      hpTrans = lerp(hpTrans, max(hpTrans, sm.x * saturate(P62h.y)), k);
      hpTrans = saturate(hpTrans + 0.12 * sm.z * saturate(P62h.y) * k);
      hpBlood = sm.z * k * saturate(P62h.z);
    }
    float hpThin = hpTrans;
    float aSat = P0b.y > 0 ? P0b.y : 1.0;
    float lum = dot(r2.yzw, float3(0.2126, 0.7152, 0.0722));
    r2.yzw = max(0, lerp(lum.xxx, r2.yzw, aSat));
    if (!sk2) {
      r2.yzw *= lerp(float3(1,1,1), float3(1.04, 0.98, 0.96), saturate(hpThin * P2h.x));
      r2.yzw *= lerp(float3(1,1,1), float3(1.0, 0.95, 0.94), saturate(hpBlood));   // 21/10: mas sutil
    }
    r2.yzw = saturate(r2.yzw);
    float4 P9h = IniParams.Load(int2(9,0));
    float swP = saturate((IniParams.Load(int2(10,0)).x - P9h.x) / max(P9h.y - P9h.x, 0.1));
    if (sw2) swP = saturate(sw2P.y * 1.2 - 0.14);   // (13/11) el rubor sigue al calor del jugador
    float4 P12h = IniParams.Load(int2(12,0));
    float flushF = swP * P12h.x;
    if (P12h.y > 0.001) {   // (25/10) sangre por zona (y12), igual que la cara: mejillas, nariz y orejas; menos con mas melanina
      float4 smF = pesSSSMap.Sample(g_samplerLinear_Clamp_s, v2.xy);
      float bl = smF.w > 0.01 ? smF.z * smF.w : 0.5;
      float zoneB = saturate(0.30 + 1.10 * bl + 0.45 * saturate(hpThin));
      float lA = dot(r2.yzw, float3(0.2126, 0.7152, 0.0722));
      float melA = saturate(log2(0.47 / max(lA, 1e-3)) / 2.85);
      flushF *= lerp(1.0, 1.6 * zoneB * (1.0 - 0.7 * melA), saturate(P12h.y));
    }
    if (sk2) r2.yzw = PesSk2Blood(r2.yzw, 0.30 * saturate(hpThin * P2h.x) + 0.45 * saturate(hpBlood) + flushF);   // (12/11) v2: absorcion, como la cara
    else r2.yzw *= float3(1.0 + flushF, 1.0 - flushF * 0.35, 1.0 - flushF * 0.45);
    float4 P72h = IniParams.Load(int2(72,0)), P73h = IniParams.Load(int2(73,0));
    if (sw2) {   // (13/11) SUDOR 2: pelicula por zonas del jugador + lluvia (sin gotas en esta pieza)
      float zr = P72h.w > 0.5 ? saturate(pesZones.Sample(g_samplerLinear_Clamp_s, v2.xy).r * 1.25) : 0.6;
      hpFilm = PesSwSkin(sw2P, v2.xy, zr, sw2Up, sw2Fp, 1.0, 0.0, false).film;
    } else
    if (P72h.w > 0.5) {   // pelicula de sudor por zonas (mismo mapa que la cara)
      float4 FZ = pesZones.Sample(g_samplerLinear_Clamp_s, v2.xy);
      float zoneSw = lerp(1.0, saturate(FZ.r * 1.25), saturate(P72h.y));
      float swPZ = saturate(swP * lerp(1.0, 0.35 + 1.1 * saturate(FZ.r * 1.25), saturate(P73h.z)));
      hpFilm = saturate(swPZ * zoneSw) * saturate(P72h.x);
    }
    r2.yzw *= (1.0 - 0.06 * hpFilm) * hpPoreOcc;
    float sssB = P0b.x > 0 ? P0b.x : 1.0;
    hpTrans = saturate(hpTrans * sssB);
    r2.yzw = lerp(hpAlb0, r2.yzw, hpK);
    hpTrans = lerp(hpTr0, hpTrans, hpK);
  }
  if (hpBaseOn) {   // fuera de hpK: solo el color base (con hpK = 1 queda todo lo de la cara)
    r2.yzw += (hpBA - hpBA0) * (1.0 - hpK);
    hpTrans += (hpBT - hpBT0) * (1.0 - hpK);
  }
  float3 stVeil = g_psMaterial.m_materials[2].xyz;
  bool stBody = v3.w > 1.999 && v3.w < 3.001;   // (24/10 e) VS 1c02a92a = cuerpo (la cabeza generica viene con faab87ee)
  int stE = PesSkinEntry(v6.w);
  float4 stPB = stE >= 0 ? IniParams.Load(int2(197 + 3 * stE, 0)) : float4(1, 1, 0, 0);
  bool stTorso = stPB.w > 1.5;                                   // (24/10 g) "solo el torso"
  float stTm = stBody ? PesSkinTorso(v6.w) : 0.0;                // cuanto de torso es este pixel (VS)
#ifdef PES_HL_ACC
  // (24/10 e) medicion: color del cuerpo en la base del cuello (posicion de reposo: y 1.47..1.60, |x| < 0.07) -> lugar 4.
  // (24/10 g) con "solo el torso", en el pecho alto (y 1.36..1.46, |x| < 0.10, solo piel del torso): el cuello no es torso
  if (stBody && !stTorso && pR.y > 1.47 && pR.y < 1.60 && abs(pR.x) < 0.07) PesSkinAccum(gHlAcc, 4u, r2.yzw);
  if (stBody && stTorso && stTm > 0.5 && pR.y > 1.36 && pR.y < 1.46 && abs(pR.x) < 0.10) PesSkinAccum(gHlAcc, 4u, r2.yzw);
#endif
  {   // (24/10 c) tono de piel propio del jugador (skintone.cpp + pes_skintone.hlsli): Oklab, tambien el velo de borde;
      // (24/10 e) el cuerpo usa su fila (con la correccion "cuerpo como la cara"), la cabeza la de la cara; (24/10 g) con
      // "solo el torso" la fila del cuerpo va solo al torso (brazos, cuello y piernas quedan como el juego)
    if (stE >= 0) {
      float3 stP = stBody ? (stTorso ? lerp(float3(1, 1, 0), stPB.xyz, stTm) : stPB.xyz) : PesSkinParams(stE);
      if (stBody && stTm > 0.5) stP = float3(1, 1, 0);   // (27/10 d) el torso con el color original (sin tono propio)
      r2.yzw = PesSkinApply(r2.yzw, stP); stVeil = PesSkinApply(stVeil, stP);
    }
  }
  r3.xyz = stVeil + -r2.yzw;
  o0.xyz = r0.www * r3.xyz + r2.yzw;
  if (sk2) o0.xyz *= lerp(float3(1.0, 1.0, 1.0), float3(0.84, 0.79, 0.78), 1.0 - bCav);   // (12/11) v2: poco y calido en el color (el brillo, abajo)
  else o0.xyz *= bCav;
  PesMud mudM = (PesMud)0;
  if (mudDirt > 0.001) { mudM = PesLegMud(pR.xyz, mudDirt, mudWet, 0.5); o0.xyz = PesMudAlbedo(o0.xyz, mudM); }   // (20/12 vcc50i) barro: despues del tono de piel (no lo tine)
  {   // (24/10) resaltado del musculo elegido en el menu Fisico (como el brillo que late en los menus de la cara): el VS
      // 1c02a92a deja el peso del vertice en v3.w (+2; otros VS no lo escriben) y la DLL manda el pulso en x174.
      // (24/10 b) y como en la cara, un aro y un punto blanco brillante sobre el musculo: posicion de reposo en v4.w..v6.w,
      // marcas en 187 + k (punto, radio), latido y desvanecido en x186 / y186
    bool hlOk = v3.w > 1.999 && v3.w < 3.001;
    float4 HL = IniParams.Load(int2(174,0));
    float hlW = hlOk ? saturate(v3.w - 2.0) : 0.0;
    float hlK = hlW * saturate(HL.x);
    if (hlK > 0.001) o0.xyz = lerp(o0.xyz, float3(0.93, 0.97, 1.0), hlK * 0.6);
#ifdef PES_HL_ACC
    // (24/10 c) donde quedo cada marca en la pantalla: suma de las posiciones de los pixeles cerca de la marca (por lado)
    if (hlOk && HL.x > 0.001) {
      float w0 = abs(v4.w), w1 = v5.w > 1.5 ? 0.0 : abs(v5.w);   // (06/12) o5.w + 4 = pecho bajo la camiseta
      uint slot = 99;
      if (w0 > 0.5) slot = v4.w >= 0 ? 0 : 1;
      else if (w1 > 0.5) slot = v5.w >= 0 ? 2 : 3;
      if (slot < 4) {
        uint base = slot * 16, dmy;
        gHlAcc.InterlockedAdd(base + 0, (uint)v0.x, dmy);
        gHlAcc.InterlockedAdd(base + 4, (uint)v0.y, dmy);
        gHlAcc.InterlockedAdd(base + 8, 1u, dmy);
      }
    }
#endif
  }
  // (02/11) AA especular (Kaplanyan / Tokuyoshi): varianza de la normal final en pantalla -> rugosidad extra (abajo, al codificarla)
  float aaVb; { float3 aaN = normalize(r0.xyz); float3 aaX = ddx(aaN), aaY = ddy(aaN); aaVb = min(0.5 * (dot(aaX, aaX) + dot(aaY, aaY)), 0.18); }
  // (08/11 k) VISTA DE PRUEBA de la teselacion del cuerpo (x360 = 2, menu Teselacion de caras > Prueba): gris = esta pieza NO se tesela;
  // de azul (x1) a rojo (x16) = cuanto se parte cada triangulo (pR.w 2..2.9 lo pone el DS); amarillo = cuanto se movio la superficie
  // (redondeo + relieve, hasta 1.5 mm)
  if (IniParams.Load(int2(360, 0)).x > 1.5 && pR.w < 9.0) {
    float tw = pR.w - 2.0;
    if (tw < -0.5) o0.xyz = float3(0.18, 0.18, 0.18);
    else {
      float fN = saturate(floor(tw + 0.02) / 5.0), mv = saturate(frac(tw + 0.02) / 0.9);
      float3 heat = fN < 0.5 ? lerp(float3(0.05, 0.15, 0.9), float3(0.1, 0.85, 0.2), fN * 2.0) : lerp(float3(0.1, 0.85, 0.2), float3(0.95, 0.1, 0.05), fN * 2.0 - 1.0);
      o0.xyz = lerp(heat, float3(1.0, 0.95, 0.1), smoothstep(0.15, 0.8, mv));
    }
  }
  o0.xyz = PesDbgColor(dbgC, o0.xyz, dbgTex, v2.xy, vrTm > 0.5 ? 0 : (vrArm > 0.5 ? 1 : 2));   // (16/11) z519: cuadricula de costuras / solo la textura
  {   // (20/12 tc7k1c, Agustin: "valores de normales, relieve, tension") z519 = 3 normal final, 4 tension de cada grupo (rojo cuadriceps / biceps, verde isquios / triceps, azul gemelo / antebrazo; gris = sin dato), 5 relieve (rojo definicion / 3, verde venas, azul mascara de venas)
    int dbm = (int)(dbgC.z + 0.5);
    if (dbm == 3) o0.xyz = normalize(r0.xyz) * 0.5 + 0.5;
    else if (dbm == 4) o0.xyz = dbgAct.x < -0.5 ? float3(0.18, 0.18, 0.18) : dbgAct;
    else if (dbm == 5) o0.xyz = dbgRel < -0.5 ? float3(0.18, 0.18, 0.18) : float3(saturate(dbgRel / 3.0), saturate(lbVein), saturate(lbVM));
    else if (dbm == 6) { uint dW = 0, dH = 0; g_tex_diffuse.GetDimensions(dW, dH); o0.xyz = PesDbgUvDensity(v2.xy, hpDUx, hpDUy, hpDPx, hpDPy, (float)max(dW, 1u), pR.w > 0.5); }   // (20/12 b) densidad y estiramiento de la UV
    else if (dbm == 7) o0.xyz = float3(0.12, 0.12, 0.12);   // (20/12 b) UV2 del kit: la piel en gris
  }
  o0.w = 1;
  r0.w = abs(r0.x) + abs(r0.y);
  r0.w = r0.w + abs(r0.z);
  r0.xy = r0.xy / r0.ww;
  r0.z = cmp(0 < -r0.z);
  r1.zw = cmp(r0.xy >= float2(0,0));
  r1.zw = r1.zw ? float2(1,1) : float2(-1,-1);
  r2.yz = float2(1,1) + -abs(r0.yx);
  r1.zw = r2.yz * r1.zw;
  r0.xy = r0.zz ? r0.xy : r1.zw;
  r0.xy = r0.xy * float2(0.5,0.5) + float2(0.5,0.5);
  r0.xy = float2(2047,2047) * r0.xy;
  r0.xy = (uint2)r0.xy;
  bitmask.z = ((~(-1 << 1)) << 1) & 0xffffffff;  r0.z = (((uint)r0.x << 1) & bitmask.z) | ((uint)0 & ~bitmask.z);
  bitmask.z = ((~(-1 << 1)) << 0) & 0xffffffff;  r0.z = (((uint)r0.y << 0) & bitmask.z) | ((uint)r0.z & ~bitmask.z);
  r0.xy = (uint2)r0.xy >> int2(1,1);
  r0.xyw = (uint3)r0.xyz;
  o1.xyw = float3(0.000977517106,0.000977517106,0.333333343) * r0.xyw;
  { // (02/12 sg9jj5) x558 MANOS CON PIEL FINA (Agustin: "mejorar las manos ... su sombreado, el sss en las manos"). El mapa de
    // translucidez del juego casi no tiene nada en la mano de TorsoBody y los dedos salian opacos como el antebrazo: a contraluz
    // un dedo (1.5-2 cm) deja pasar luz roja como una oreja. Aca la mano (el VS manda 520 + cierre en v1.z) pide un piso de
    // translucidez; el grosor lo sigue dando la forma en las pasadas del sol (dedos finos, dorso y palma gruesos: casi nada) y el
    // atlas de grosor real donde lo hay. Con el puno cerrado menos (los dedos apretados se tapan entre si).
    float4 H558 = IniParams.Load(int2(558, 0));
    bool h558 = all(H558 == 0.0) || H558.w > 0.5;
    float kH558 = all(H558 == 0.0) ? 1.0 : saturate(H558.x);
    float jQh = round((v1.z - 7.0) * 1200.0);
    if (h558 && kH558 > 0.001 && jQh > 515.5 && jQh < 527.5) {
      float jBh = saturate((jQh - 520.0) / 7.0);
      // (06/12 b azl302) con las texturas nuevas el trm trae el grosor real de la mano (dedos ~14 mm, membranas 4 mm, palma 30 mm):
      // el piso deja de ser parejo: completo en dedos y membranas, menos de la mitad en la palma y el dorso (absorben mas)
      uint lmW8 = 0, lmH8 = 0; pesLimbMicroM.GetDimensions(lmW8, lmH8);
      float jThk = lmW8 > 0 ? saturate(g_tex_translucent.Sample(g_samplerLinear_Clamp_s, v2.xy).y / 0.27) : 1.0;
      hpTrans = lerp(hpTrans, max(hpTrans, lerp(0.55, 0.35, jBh) * jThk), kH558);
    }
  }
  r0.x = hpTrans * lerp(1.0, 0.78, lrTense);   // (08/11) sobre el musculo tenso pasa menos luz (trm)
  r0.x *= 1.0 - 0.85 * saturate(mudM.cover);   // (20/12 vcc50i) el barro grueso tapa la translucidez
  r0.x = r0.x * 63 + 0.5;
  r0.x = (uint)r0.x;
  r0.x = (uint)r0.x << 4;
  r0.x = (uint)r0.x;
  o1.z = 0.000977517106 * r0.x;
  r0.x = min(0.56078434, r1.y);
  o2.y = saturate(r1.x * bSpec * (sk2 ? 1.0 : lerp(1.0, bCav, 0.8)));
  r0.x = max(r0.x, r2.x);
  if (hpK > 0.001) {   // (20/10) brillo como la cara: pelicula de sudor, poros (Toksvig) y zona T
    float hpR0 = r0.x, hpS0 = o2.y;
    float gS = IniParams.Load(int2(2,0)).y; gS = gS > 0 ? gS : 1.0;
    r0.x = saturate(r0.x * gS);
    r0.x = lerp(r0.x, r0.x * 0.45, hpFilm);
    if (sk2) {   // (12/11) v2: Toksvig en alfa^2 + hueco del poro solo de cerca + piso de la piel (0.42, 0.33 zona T), como la cara
      float al = r0.x * r0.x; al = sqrt(saturate(al * al + 0.10 * hpMicroVar)); r0.x = saturate(sqrt(al) + 0.12 * hpPoreC);
      r0.x = lerp(r0.x, max(r0.x, lerp(0.42, 0.33, saturate(hpTZone * saturate(P94h.x)))), 1.0 - saturate(hpFilm * 1.5));
    } else {
      r0.x = saturate(r0.x + hpMicroVar * 0.30 + hpPoreA * 0.20);
      r0.x = saturate(r0.x * lerp(1.06, 0.86, hpTZone * saturate(P94h.x)));
    }
    o2.y = lerp(o2.y, max(o2.y, 0.5), hpFilm * 0.8);
    o2.y *= (1.0 - 0.45 * hpPoreC) * lerp(0.95, 1.12, hpTZone * saturate(P94h.x));   // (31/10) brillo del poro solo en primer plano
    r0.x = lerp(hpR0, r0.x, hpK); o2.y = lerp(hpS0, o2.y, hpK);
  }
  // (25/10) lluvia en la piel (z12): con lluvia en el partido (114.x = 1) brazos, piernas, cuello y cabeza de las genericas
  // quedan mojados: menos rugosidad y mas brillo, como la pelicula de sudor de la cara
  { float rv = IniParams.Load(int2(114,0)).x;
    float rK = (!sw2 && rv > 0.5 && rv < 1.5 && (bodyOn || headPiece)) ? saturate(IniParams.Load(int2(12,0)).z) * 0.85 : 0.0;
    if (sw2 && (bodyOn || headPiece || pesV5b)) {   // (13/11) SUDOR 2 en brazos, piernas y cuello: suda mas tarde que la frente; la lluvia moja parejo
      rK = PesSwSkin(sw2P, v2.xy, 0.45, sw2Up, sw2Fp, 1.0, 0.0, false).film * (1.0 - hpK);
      float swDbg = IniParams.Load(int2(459, 0)).z;
      if (swDbg > 0.5) o0.xyz = lerp(o0.xyz, float3(sw2P.y, 0.5 * sw2P.w, sw2P.x), 0.85);
    }
    r0.x = lerp(r0.x, r0.x * 0.45, rK);
    o2.y = lerp(o2.y, max(o2.y, 0.5), rK * 0.8); }
  if (lrTense > 0.001) {   // (08/11) musculo tenso (brazos / piernas): la piel queda tirante: menos rugosa y algo mas de brillo
    r0.x *= lerp(1.0, 0.84, lrTense);
    o2.y = saturate(o2.y * lerp(1.0, 1.15, lrTense));
  }
  if (mudM.cover > 0.001) {   // (20/12 vcc50i) barro: seco = mate y rugoso; grueso y mojado (lluvia / sudor) = liso y con brillo
    float mR = lerp(lerp(0.62, 0.92, mudM.dry), 0.35, mudM.wetDark * (1.0 - mudM.dry) * mudWet);
    r0.x = lerp(r0.x, mR, saturate(mudM.cover));
    o2.y = lerp(o2.y, o2.y * lerp(0.55, 1.10, mudWet * mudM.wetDark), saturate(mudM.cover));
  }
  if (lmNail > 0.001 || lmVar > 0.0 || lmCav > 0.0) {   // (06/12 azl302) microdetalle de brazos y manos (ver arriba)
    r0.x = lerp(r0.x, min(r0.x, 0.30), lmNail);           // una: placa de queratina lisa y brillante
    o2.y = lerp(o2.y, max(o2.y, 0.75), lmNail);
    float lmA = r0.x * r0.x; lmA = sqrt(saturate(lmA * lmA + 0.10 * lmVar)); r0.x = sqrt(lmA);   // Toksvig en alfa^2, como la cara
    // (08/12 azl302, Agustin sobre el rayado en rombos del mosaico en el brillo: "este tipo de brillo no") el surco del microdetalle
    // ya no toca el brillo ni la rugosidad: el detalle del brillo sale de arm_srm (arriba)
  }
  if (sk2) o2.y *= PesSk2SpecOcc(bNoV, bCav, r0.x);   // (12/11) v2: oclusion especular de las cavidades (codo, rodilla, nudillos, orejas)
  { float aaA = r0.x * r0.x; aaA = aaA * aaA; r0.x = sqrt(sqrt(saturate(aaA + aaVb))); }   // AA especular (02/11)
  r0.y = r0.x * 0.0361702144 + 0.0904255286;
  r0.y = r0.y * r0.x + 0.180851057;
  r0.y = r0.y * r0.x + 0.271276593;
  r0.y = r0.y * r0.x + 0.271276593;
  o2.x = r0.y * r0.x + 0.150000006;
  o2.z = (bodyOn || headPiece || (pesV5b && P43b.w > 0.5)) ? 0.98039 : 1;   // marca de piel: los shaders de luz le aplican SSS, transmision y brillo de piel
  o2.w = g_psMaterial.m_materials[0].x;
  r0.xyzw = v7.xyzw / w2.xxyy;   // arreglo del decompilador
  r0.xyzw = r0.xyzw * float4(0.5,0.5,0.5,0.5) + float4(0.5,0.5,0.5,0.5);
  r0.xyzw = r0.zwxy * float4(1,-1,1,-1) + float4(0,1,0,1);
  r0.xy = r0.zw + -r0.xy;
  o3.xy = g_psSystem.m_renderBuffer.xy * r0.xy;
  o3.zw = float2(0,0);
  o4.xyzw = float4(0,0,0,1);
  // (15/12 tc7k1c) SSS EN LA TEXTURA DEL CUERPO (como la cara en 5ce3): la luz del sol de brazos, manos, muslos y torso se guardo en su UV
  // y se difundio con los 6 perfiles de la piel en milimetros reales. Se escribe B - E con signo (la luz que entra en la sombra sale del
  // lado del sol; tope -45 % de E) como luz propia del material (RT4). Fila 722: x = 1 apaga (DLL), y cuanto (0 = 1); x637 = 1 solo suma
  float btWt = 0.0; int btSl = -1;
  if (pesV5b && g_btInfo.x > 0.5 && o2.z < 0.99) btSl = PesBtSlot((int)(g_btInfo.z + 0.5), btWt);
  if (btSl >= 0 && btWt > 0.0) {
    float2 btO = g_btDst.xy + PesBtCell(btSl);
    float2 qB = saturate((v2.xy - g_btSrc.xy) / g_btSrc.zw);
    float aS = g_btInfo.y > 0.5 ? g_btInfo.y : 2048.0;
    float2 btP = (btO + qB * g_btDst.zw) * aS - 0.5;
    int2 bt0 = int2(floor(btP)); float2 btF = btP - (float2)bt0;
    int2 btLo = int2(floor(btO * aS + 0.5)), btHi = btLo + int2(floor(g_btDst.zw * aS + 0.5)) - 1;
    float3 bB = 0.0, bE = 0.0; float bW = 0.0;
    [unroll] for (int btK = 0; btK < 4; btK++) {
      int2 so = int2(btK & 1, btK >> 1); int2 q = clamp(bt0 + so, btLo, btHi);
      float4 e = pesBdTexE.Load(int3(q, 0)); if (e.a <= 0.0) continue;
      float w = (so.x ? btF.x : 1.0 - btF.x) * (so.y ? btF.y : 1.0 - btF.y) + 1e-4;
      bB += w * pesBdTexB.Load(int3(q, 0)).rgb; bE += w * e.rgb; bW += w; }
    if (bW > 0.0) { float y722 = IniParams.Load(int2(722, 0)).y;
      float3 bD = (bB - bE) / bW;
      if (IniParams.Load(int2(637, 0)).x > 0.5) bD = max(bD, 0.0); else bD = max(bD, -0.45 * bE / bW);
      o4.xyz = bD * ((y722 > 0.0 ? y722 : 1.0) * btWt); } }
  return;
}