// PES21 FX (26/10, v12.7) - musculos con textura (incluido en el VS de la piel del cuerpo 1c02a92a, despues de pes_hands.hlsli)
// Cuando el musculo trabaja, la piel lo muestra: mas relieve muscular (el relieve grande del normal map, como la definicion x172
// pero solo ahi) y venas en brazos y manos (textures\pes_veins_arm.dds, en t29 del PS).
//   - Brazos y piernas de TorsoBody v12.6: la DLL (manos.cpp) enlaza en t126 los datos de cada malla (textures\pes_limb_*.dds,
//     2 filas): fila 0 = cabecera (t0 tipo 1 brazo / 2 pierna / 3 pierna sin sk_leg; t1 / t2 izquierda / derecha: hueso de
//     arriba, hueso de abajo, 1 / rango de doblez, angulo de reposo; t3..t6 ejes X de reposo; t7 angulo de reposo del brazo con
//     la vertical), fila 1 = por vertice (brazos: biceps, antebrazo, deltoides, venas; piernas: isquios, pantorrilla,
//     cuadriceps, 0). La pose se mide como en musculo.cpp (musculos vivos): codo doblado (~100 grados sobre el reposo = todo),
//     rodilla doblada (1.7 rad), brazo levantado (alejado de la vertical, 1.4 rad).
//   - Manos (datos de pes_hands): las venas del dorso se marcan con el puno apretado (cierre medio de los cuatro dedos).
// Salida: o1.xyz = (definicion, venas, 7) en esos dibujos (el PS de la piel no usa el color del vertice; 7 = marca); en el resto
// del cuerpo o1 queda como el juego. Fila 305: x prendido, y definicion, z venas de los brazos, w venas de las manos.
#ifndef PES_LIMBS_HLSLI
#define PES_LIMBS_HLSLI

float PesLimbFlex(float4 S, float3 Xu, float3 Xl) {
    float3 xu = normalize(mul(PesBoneR(g_vsBone.m_boneMatrices[(int)round(S.x)]), Xu));
    float3 xl = normalize(mul(PesBoneR(g_vsBone.m_boneMatrices[(int)round(S.y)]), Xl));
    return saturate((acos(clamp(dot(xu, xl), -1.0, 1.0)) - S.w) * S.z);
}

// handDone: el dibujo es una mano de TorsoBody (pes_hands); vid / rest: vertice y su posicion de reposo
// (02/11) esfuerzo de ESTE jugador (agitacion de la DLL, musculo.cpp): tabla en t123 con la posicion de cada personaje; se toma
// el mas cercano en el piso (a menos de 1.4 m). -1 = sin tabla (DLL vieja o musculatura viva apagada).
StructuredBuffer<float4> g_effort : register(t123);
float PesLimbEffort() {
    uint ne = 0, st = 0; g_effort.GetDimensions(ne, st);
    if (ne < 2) return -1.0;
    float4 H = g_effort[0];
    if (H.y < 0.5) return -1.0;
    bool skE = g_vsObject.m_useWeightCount.x != 0;
    float3 b0 = float3(g_vsBone.m_boneMatrices[0]._m30, g_vsBone.m_boneMatrices[0]._m31, g_vsBone.m_boneMatrices[0]._m32);
    float3 b0b = float3(g_vsPrevBone.m_boneMatrices[0]._m30, g_vsPrevBone.m_boneMatrices[0]._m31, g_vsPrevBone.m_boneMatrices[0]._m32);
    float3 wp = PesSkinPoint(g_vsObject.m_world, g_vsObject.m_viewWorld, g_vsScene.m_view, b0, b0b, skE);
    int n = min((int)(H.x + 0.5), (int)ne - 1);
    float bd = 1.96, ex = -1.0;
    [loop] for (int i = 0; i < n; i++) {
        float4 E = g_effort[1 + i];
        float2 dd = wp.xz - E.xz;
        float d2 = dot(dd, dd);
        if (d2 < bd) { bd = d2; ex = E.w; }
    }
    return ex;
}
// (08/11) tension de la pierna que reconoce la DLL (musculo.cpp LegMoments: apoyo, empuje, vuelo, frenada, arranque, patada, salto,
// caida) para el personaje mas cercano: fila 1 + 64 + 2 n + lado de t123 (lado 0 = izquierda = +X). Sin la tabla (DLL vieja) -> la del
// shader sola (PesLegAct). Con la tabla: la de la DLL manda y la del shader (velocidad de la rodilla cuadro a cuadro) solo la completa.
float3 PesLegActMix(bool left, float3 shAct) {
    uint ne = 0, st = 0; g_effort.GetDimensions(ne, st);
    if (ne < 2) return shAct;
    float4 H = g_effort[0];
    if (H.y < 0.5 || H.z < 0.5 || ne < 1 + 3 * 64) return shAct;
    bool skE = g_vsObject.m_useWeightCount.x != 0;
    float3 b0 = float3(g_vsBone.m_boneMatrices[0]._m30, g_vsBone.m_boneMatrices[0]._m31, g_vsBone.m_boneMatrices[0]._m32);
    float3 b0b = float3(g_vsPrevBone.m_boneMatrices[0]._m30, g_vsPrevBone.m_boneMatrices[0]._m31, g_vsPrevBone.m_boneMatrices[0]._m32);
    float3 wp = PesSkinPoint(g_vsObject.m_world, g_vsObject.m_viewWorld, g_vsScene.m_view, b0, b0b, skE);
    int n = min((int)(H.x + 0.5), 64);
    float bd = 1.96; int bi = -1;
    [loop] for (int i = 0; i < n; i++) {
        float2 dd = wp.xz - g_effort[1 + i].xz;
        float d2 = dot(dd, dd);
        if (d2 < bd) { bd = d2; bi = i; }
    }
    if (bi < 0) return shAct;
    float3 da = saturate(g_effort[1 + 64 + 2 * bi + (left ? 0 : 1)].xyz);
    return saturate(max(da, 0.5 * shAct));
}
// (08/11 b) tension del brazo de la DLL (musculo.cpp ArmMoments: balanceo, empuje, arriba, lanzamiento, puno, caida, arranque):
// fila 1 + 192 + 2 n + lado de t123 = (biceps, triceps, deltoides, antebrazo). Sin la tabla (DLL vieja) -> -1 (PesArmBulge usa la pose).
float4 PesArmActDll(bool left) {
    uint ne = 0, st = 0; g_effort.GetDimensions(ne, st);
    if (ne < 1 + 5 * 64) return -1.0;
    float4 H = g_effort[0];
    if (H.y < 0.5 || H.w < 0.5) return -1.0;
    bool skE = g_vsObject.m_useWeightCount.x != 0;
    float3 b0 = float3(g_vsBone.m_boneMatrices[0]._m30, g_vsBone.m_boneMatrices[0]._m31, g_vsBone.m_boneMatrices[0]._m32);
    float3 b0b = float3(g_vsPrevBone.m_boneMatrices[0]._m30, g_vsPrevBone.m_boneMatrices[0]._m31, g_vsPrevBone.m_boneMatrices[0]._m32);
    float3 wp = PesSkinPoint(g_vsObject.m_world, g_vsObject.m_viewWorld, g_vsScene.m_view, b0, b0b, skE);
    int n = min((int)(H.x + 0.5), 64);
    float bd = 1.96; int bi = -1;
    [loop] for (int i = 0; i < n; i++) {
        float2 dd = wp.xz - g_effort[1 + i].xz;
        float d2 = dot(dd, dd);
        if (d2 < bd) { bd = d2; bi = i; }
    }
    if (bi < 0) return -1.0;
    return saturate(g_effort[1 + 192 + 2 * bi + (left ? 0 : 1)]);
}
// (02/11 b) muneca fina con la palma hacia adelante (Agustin, captura muneca_fina_20261102_1433). La v1 (cuaterniones duales en
// los huesos de giro) rompio los brazos: dsk_forearm* / dsk_wrist tienen ESCALA. Esta v2 deja el skinning del juego tal cual y
// solo empuja la piel hacia afuera lo que el lineal pierde al mezclar rotaciones distintas: con los cuaterniones de esos huesos
// (sin escala: columnas normalizadas) mezclados con los mismos pesos, |suma| / suma de pesos = cuanto se achica el radio
// (1 sin giro: no cambia nada). Empuje = radio del antebrazo (~3 cm) * (1 / s - 1), con tope de 6 mm. Solo dibujos del brazo
// (datos de pes_limb, tipo 1) y solo los pesos de la mano (paleta 2 / 5) y del giro del antebrazo y la muneca (10..15).
// Devuelve el empuje en metros (a lo largo de la normal ya deformada). x305 musculos con textura, y300 cantidad (0 = apagado).
float PesArmTwistPush(uint vid, uint4 bi, float4 bw, bool cur) {
    float4 L5 = IniParams.Load(int2(305, 0)), P0 = IniParams.Load(int2(300, 0));
    if (L5.x < 0.5 || P0.y <= 0.0) return 0.0;
    uint w = 0, h = 0; g_handData.GetDimensions(w, h);
    if ((h != 2 && h != 7) || vid >= w) return 0.0;
    if ((int)round(g_handData.Load(int3(0, 0, 0)).x) != 1) return 0.0;
    float4 Q = 0, q0 = 0; float ws = 0.0; int nb = 0;
    [unroll] for (int k = 0; k < 4; k++) {
        uint b = bi[k]; float wk = bw[k];
        if (wk <= 0.001 || !((b >= 10 && b <= 15) || b == 2 || b == 5)) continue;
        // rotacion sin escala: filas de la matriz del hueso (ejes del hueso, escalados) ortonormalizadas; la norma de la mezcla
        // es la misma con la rotacion o con su transpuesta, asi que da igual la convencion
        float4x3 M = PesBone(cur, b);
        float3 ax = normalize(float3(M._m00, M._m01, M._m02)), ay = float3(M._m10, M._m11, M._m12);
        ay = normalize(ay - dot(ay, ax) * ax);
        float3 az = cross(ax, ay);
        float4 q = PesQuatFromR(float3x3(ax, ay, az)); q /= max(length(q), 1e-6);
        if (nb == 0) q0 = q;
        if (dot(q, q0) < 0) q = -q;
        Q += wk * q; ws += wk; nb++;
    }
    if (nb < 2 || ws < 0.05) return 0.0;
    float sh = clamp(length(Q) / ws, 0.5, 1.0);
    return min(0.03 * (1.0 / sh - 1.0) * saturate(P0.y), 0.006);
}

// (08/12 azl302) Agustin (capturas): linea negra en la union de la mano con el brazo. La mano (PesHandSkin) nunca recibe el empuje
// del giro del antebrazo y el borde del brazo si (0.1 a 0.7 mm con la muneca doblada / girada): quedaba un escalon abierto. El
// empuje llega a 0 antes del borde (borde del brazo: 10 a 19 mm antes de la muneca en el eje de la mano, medido en cuerpo_u).
float PesWristRimKeep(float3 rest) {
    float3 rp = float3(abs(rest.x), rest.y, rest.z);
    float s = dot(rp - float3(0.5958, 1.0782, 0.0630), float3(0.6661, -0.7404, 0.0902));
    return 1.0 - smoothstep(-0.050, -0.022, s);
}

// (02/11 c) Agustin: "que los brazos se deformen un poco al doblarse por los musculos, como en la vida real". La musculatura viva
// (musculo.cpp, x263) ya engorda parejo los huesos del brazo con el codo; esto agrega la FORMA: el vientre del musculo que trabaja
// se levanta en un bulto localizado (no todo el brazo): biceps con el codo doblado (pico), braquiorradial arriba del antebrazo
// con el codo doblado, flexores del antebrazo con el esfuerzo, triceps con el brazo estirado y esfuerzo, deltoides con el brazo
// levantado. Centros medidos en arm.fmdl de TorsoBody en reposo (brazo izquierdo; el derecho se espeja en x), campana alargada
// a lo largo del brazo. Empuja por la normal ya deformada (no toca el skinning). Tope 7 mm por unidad de x263 contraccion (0 = apagado).
#include "pes_arm_musc.hlsli"
float PesBulge(float3 r, float3 c, float3 ax, float sa, float sp) {
    float3 d = r - c; float al = dot(d, ax); float3 pp = d - al * ax;
    return exp(-(al * al) / (sa * sa) - dot(pp, pp) / (sp * sp));
}
float PesArmBulge(uint vid, float3 rest) {
    float4 L5 = IniParams.Load(int2(305, 0)), M3 = IniParams.Load(int2(263, 0));
    float kc = clamp(M3.x, 0.0, 2.0);
    if (L5.x < 0.5) return 0.0;
    uint w = 0, h = 0; g_handData.GetDimensions(w, h);
    if ((h != 2 && h != 7) || vid >= w) return 0.0;
    float4 H0 = g_handData.Load(int3(0, 0, 0));
    if ((int)round(H0.x) != 1) return 0.0;
    // (02/11 g) Agustin: "el slider de codo modifica mucha area y no la punta del codo exactamente". El slider "Codos" (w166) ya no
    // escala el hueso dsk_elbow (musculo.cpp, con x305): aca agranda (o achica) solo la punta, el olecranon, siempre (sin x263)
    float kE = clamp(IniParams.Load(int2(166, 0)).w, 0.7, 1.5);
    float3 rpE = float3(abs(rest.x), rest.y, rest.z);
    const float3 axE = float3(0.7772, -0.6253, 0.0699);
    float bS = 0.0100 * (kE - 1.0) * PesBulge(rpE, float3(0.3982, 1.2654, -0.0085), axE, 0.017, 0.014);
    if (kc <= 0.0) return bS;
    bool left = rest.x > 0.0;
    float4 S = g_handData.Load(int3(left ? 1 : 2, 0, 0));
    float3 Xu = g_handData.Load(int3(left ? 3 : 5, 0, 0)).xyz, Xl = g_handData.Load(int3(left ? 4 : 6, 0, 0)).xyz;
    float flex = PesLimbFlex(S, Xu, Xl);
    float3 xu = normalize(mul(PesBoneR(g_vsBone.m_boneMatrices[(int)round(S.x)]), Xu));
    float4 H7 = g_handData.Load(int3(7, 0, 0));
    float up = saturate((acos(clamp(-xu.y, -1.0, 1.0)) - (left ? H7.x : H7.y)) / 1.4);
    float eff = saturate(PesLimbEffort());
    float4 Wv = g_handData.Load(int3(vid, 1, 0));
    float3 rp = float3(abs(rest.x), rest.y, rest.z);
    const float3 ax = float3(0.7772, -0.6253, 0.0699);
    float fl = smoothstep(0.15, 0.9, flex);
    // (02/11 d, Agustin: "al doblarse un poco mas anchos en los biceps y el antebrazo, y los hombros marcarse al apretar con furia")
    // furia = esfuerzo alto (agitacion del jugador) con el brazo trabajando: el puno no llega al dibujo del brazo (la paleta del
    // brazo no tiene los dedos), asi que se mide por el esfuerzo y la pose
    float fury = smoothstep(0.25, 0.8, eff) * saturate(0.4 + 0.6 * max(fl, up));
    // (08/11 b) con la DLL nueva la tension de cada grupo sale de los momentos (PesArmActDll); sin ella, como antes (pose + esfuerzo)
    float4 da = PesArmActDll(left); bool dOk = da.x >= 0.0;
    float kBi = dOk ? saturate(0.5 * fl + 0.7 * da.x) : fl * (0.75 + 0.25 * eff);
    float kFx = dOk ? da.w : max(eff, fury);
    float kTr = dOk ? da.y : max((1.0 - fl) * eff, 0.6 * fury);
    float kDe = dOk ? max(0.6 * up, da.z) : max(up, fury);
    // (06/12, Agustin: "el sistema de musculos deformes del shader ... es poco preciso ... y con baja calidad") biceps, triceps y
    // antebrazo ya no son un bulto redondo por zona: campo por musculo de pes_arm_musc.hlsli (el vientre del biceps sube y se junta
    // al acortarse, herradura del triceps, braquiorradial / flexores / extensores). El triceps tambien acompana al apretar con el
    // codo doblado (co-contraccion). Deltoides, punta del codo y pliegue quedan como estaban.
    float tB = kBi, tT = saturate(max(kTr, 0.5 * kBi * kFx)), tF = saturate(max(kFx, 0.6 * fl));
    float b = PesArmMusc(rp, tB, tT, tF, 0.0);
    b += 0.0030 * kDe * PesBulge(rp, float3(0.3168, 1.3769, 0.0157), ax, 0.032, 0.032);                                     // deltoides (brazo arriba o furia)
    // (02/11 f, Agustin: "al doblarse el antebrazo hacia el biceps el codo deberia notarse mas") el olecranon (la punta del codo)
    // sobresale con la flexion (la piel se estira sobre el hueso) y el pliegue de adentro del codo se hunde un poco
    // slider "Codos" (kE, arriba): tambien cuanto crece al doblar
    b += 0.0084 * fl * kE * kE * PesBulge(rp, float3(0.3982, 1.2654, -0.0085), ax, 0.020, 0.016);   // punta del codo: crece hacia atras (02/11 g: x1.4, Agustin)
    b -= 0.0015 * fl * PesBulge(rp, float3(0.3857, 1.2718, 0.0567), ax, 0.014, 0.012);    // pliegue del codo
    // (08/11 j, Agustin: "se ven costuras en la union de las munecas") nada del empuje llega al borde con la mano: la mano es otra malla
    // y no lo recibe, asi que cualquier milimetro en el borde del antebrazo abria la union. Se apaga de 4.5 a 1.2 cm de la muneca.
    float fW = smoothstep(0.012, 0.045, -dot(rp - float3(0.5958, 1.0782, 0.063), ax));
    return (min(b, 0.0095) * kc + bS) * fW;   // tope 9.5 mm con x263 = 1 (el doble con 2; era 7, sino el codo x1.4 no entraba)
}

// (02/11 e) Agustin: "que la deformacion tenga un poco de inercia". La carne del brazo (vientres del biceps, triceps y antebrazo)
// se queda un poco atras cuando el brazo se mueve rapido: corrimiento contra el movimiento del vertice en este cuadro (posicion
// actual - la del cuadro anterior, menos lo que se movio el hombro: solo el brazo, no el jugador que corre o gira),
// tope 3 mm, mas en el centro del musculo y nada en codo / hombro / muneca. El rebote despues de frenar necesitaria estado entre
// cuadros (DLL); esto es solo el arrastre. x263 contraccion (0 = apagado), y la misma cantidad.
float3 PesArmInertia(uint vid, float3 rest, float3 dpos) {
    float4 L5 = IniParams.Load(int2(305, 0)), M3 = IniParams.Load(int2(263, 0));
    float kc = clamp(M3.x, 0.0, 2.0);
    if (L5.x < 0.5 || kc <= 0.0) return 0.0;
    uint w = 0, h = 0; g_handData.GetDimensions(w, h);
    if ((h != 2 && h != 7) || vid >= w) return 0.0;
    if ((int)round(g_handData.Load(int3(0, 0, 0)).x) != 1) return 0.0;
    float4 Wv = g_handData.Load(int3(vid, 1, 0));
    float3 rp = float3(abs(rest.x), rest.y, rest.z);
    const float3 ax = float3(0.7772, -0.6253, 0.0699);
    float m = saturate(2.0 * Wv.x) * PesBulge(rp, float3(0.3305, 1.3058, 0.0668), ax, 0.045, 0.040)
            + 0.8 * PesBulge(rp, float3(0.3295, 1.3274, -0.0145), ax, 0.045, 0.035)
            + 0.6 * saturate(2.0 * Wv.y) * PesBulge(rp, float3(0.4300, 1.2350, 0.0600), ax, 0.050, 0.040);
    m = saturate(m);
    // sin el movimiento del hombro (el jugador que corre / gira): solo el brazo respecto del hombro
    int ib = rest.x > 0.0 ? 0 : 3;   // sk_upperarm_l / _r en la paleta del brazo de TorsoBody
    dpos -= PesBoneT(PesBone(true, ib)) - PesBoneT(PesBone(false, ib));
    float dl = length(dpos);
    if (dl < 1e-5 || m < 0.01) return 0.0;
    return -(dpos / dl) * min(0.06 * dl, 0.003) * m * kc;
}

// (08/11, Agustin: "sigue mejorando el aspecto visual de el cuerpo ... con mas detalles") VOLUMEN MUSCULAR DE LA PIERNA. El brazo
// ya se infla de verdad al trabajar (PesArmBulge); la pierna solo cambiaba el sombreado. Con la rodilla doblada y el esfuerzo del
// jugador (misma medida que el brazo: PesLimbFlex con los huesos de t126 y la agitacion de musculo.cpp) se levantan el cuadriceps
// (vasto interno sobre la rodilla, vasto externo y recto anterior), los isquios, el gemelo y el tendon de la rodilla, y se hunde
// un poco el hueco de atras de la rodilla. Pesos por vertice de t126 fila 1 (x isquios, y pantorrilla, z cuadriceps), asi que
// nada se mueve donde el hueso manda (rotula, tobillo, costuras con el short y el botin). Eje de la pierna izquierda en reposo
// medido en thigh_short.fmdl (muslo arriba, rodilla, canilla); la derecha es el espejo. x263 contraccion (0 = apagado), tope 7 mm.
static const float3 PLB_A = float3(0.110, 0.850, 0.062);    // muslo arriba
static const float3 PLB_K = float3(0.1525, 0.544, 0.056);   // rodilla
static const float3 PLB_C = float3(0.178, 0.330, 0.040);    // canilla
// (s, th) de la pierna: s + hacia el muslo / - hacia la canilla (m desde la rodilla), th 0 adelante, +90 afuera
void PesLegST(float3 p, out float s, out float th) {
    float3 au = normalize(PLB_A - PLB_K), ad = normalize(PLB_K - PLB_C);
    float3 q = p - PLB_K;
    float3 ax = dot(q, au) > 0.0 ? au : ad;
    s = dot(q, ax);
    float3 r = q - s * ax;
    float3 fw = normalize(float3(0, 0, 1) - ax.z * ax), lt = normalize(cross(ax, fw));
    if (lt.x < 0.0) lt = -lt;
    th = degrees(atan2(dot(r, lt), dot(r, fw)));
}
float PesLegGauss(float s, float th, float s0, float th0, float ss_, float sth) {
    float dth = fmod(th - th0 + 540.0, 360.0) - 180.0;
    float a = (s - s0) / ss_, b = dth / sth;
    return exp(-a * a - b * b);
}
// (08/11, Agustin: "mejora el metodo de plasmar los musculos tensados en las piernas al correr o realizar acciones") TENSION DE CADA
// GRUPO de la pierna 0..1: x cuadriceps, y isquios, z gemelo. Antes solo pesaba el angulo de la rodilla y el esfuerzo sostenido; ahora
// tambien la VELOCIDAD de la rodilla (cuadro actual contra el anterior, g_vsPrevBone): en la carrera el cuadriceps trabaja al apoyar y
// estirar la rodilla con carga, los isquios frenan la pierna al final del vuelo (rodilla que se estira rapido estando doblada) y la
// doblan, y el gemelo empuja al despegar (rodilla que se estira con esfuerzo). Parado, sin esfuerzo, todo queda en su tono base.
float PesLimbFlexB(bool cur, float4 S, float3 Xu, float3 Xl) {
    float3 xu = normalize(mul(PesBoneR(PesBone(cur, (int)round(S.x))), Xu));
    float3 xl = normalize(mul(PesBoneR(PesBone(cur, (int)round(S.y))), Xl));
    return saturate((acos(clamp(dot(xu, xl), -1.0, 1.0)) - S.w) * S.z);
}
float3 PesLegAct(float flex, float flexPrev, float eff) {
    float sp = (flex - flexPrev) / 0.08;              // + doblando, - estirando (~0.08 por cuadro en la carrera)
    float ext = saturate(-sp), bend = saturate(sp);
    float fl = smoothstep(0.12, 0.9, flex);
    float stz = (flex - 0.22) / 0.16;
    float stance = exp(-stz * stz);   // apoyo: rodilla un poco doblada (15..40 grados)
    float qa = saturate(0.20 * eff + eff * (0.45 * stance + 0.45 * ext * (0.4 + 0.6 * fl)) + 0.15 * fl);
    float ha = saturate(0.15 * eff + eff * (0.55 * ext * fl + 0.35 * bend) + 0.35 * fl * (0.4 + 0.6 * eff));
    float ca = saturate(0.30 * eff + eff * 0.60 * ext * (1.0 - 0.5 * fl) + 0.20 * eff * stance);
    return float3(qa, ha, ca);
}
// (19/12 noche vcc50i, Agustin: "la tension deberia tensar mas partes y de una manera mas creible", "por grupo musculares") CUARTO
// GRUPO en el canal w de la fila 1 de t126 (pierna nueva, pesos hechos sobre la malla: tools/fox/piernas/pesos_musculo.py): por
// debajo de la rodilla (reposo y < 0.52) la CANILLA (tibial anterior, extensores, peroneos) y por arriba los ADUCTORES (cara de
// adentro del muslo). Su tension no viene en la tabla de la DLL: la canilla trabaja cuando el pie se levanta (pierna en vuelo,
// rodilla doblandose o doblada) y es antagonista del gemelo; los aductores acompanan al cuadriceps y a los isquios (apoyo, pase).
float PesLegAct4(bool shin, float3 act, float flex, float flexPrev, float eff) {
    float bend = saturate((flex - flexPrev) / 0.08);
    float fl = smoothstep(0.12, 0.9, flex);
    if (shin) return saturate(0.18 * eff + eff * (0.55 * bend + 0.30 * fl) + 0.25 * eff * (1.0 - act.z));
    return saturate(0.12 * eff + 0.55 * max(act.x, act.y));
}
// (19/12 20:30, Agustin: "que los grupos musculares se acompañen con movimientos de otros musculos y de tendones") ningun musculo
// trabaja solo: al tensar uno, los que cruzan la misma articulacion lo acompañan a un tercio (cuadriceps <-> isquios frenando la
// rodilla, gemelos <-> isquios que cruzan la rodilla por atras). act = cuadriceps, isquios, gemelo.
float3 PesLegSyn(float3 a) {
    return saturate(float3(max(a.x, 0.30 * a.y + 0.15 * a.z), max(a.y, 0.30 * a.x + 0.30 * a.z), max(a.z, 0.25 * a.y + 0.15 * a.x)));
}
// fila 759: cuanto se tensa cada grupo (x cuadriceps, y isquios, z gemelos, w canilla y aductores; 0 = 1, hasta 2)
float4 PesLegGain() {
    float4 g = IniParams.Load(int2(759, 0));
    return float4(g.x > 0.0 ? min(g.x, 2.0) : 1.0, g.y > 0.0 ? min(g.y, 2.0) : 1.0, g.z > 0.0 ? min(g.z, 2.0) : 1.0, g.w > 0.0 ? min(g.w, 2.0) : 1.0);
}
// (21/12 tc7k1c, Agustin: "podes revisar lo de la pierna atravesando las medias") DEBAJO DE LA MEDIA la pierna no sale hacia afuera:
// la media se armo 1.6 mm por encima de la forma mas gruesa de la pierna (medias.py) y no sigue al bulto, el rebote, el contacto ni el
// relieve de la teselacion (este ultimo ~2.4 mm en toda la pierna). La cabecera de t126 trae en w el borde de la media de ESE largo
// (0.350 corta, 0.512 normal, 0.588 larga: exportar.py SOCK_TOP); 1 = debajo, con la misma rampa de 3 cm que los pesos (datos_piernas.py).
// (24/12 vcc50i, Agustin: "hay que acomodar ... los calentadores con las piernas nuevas") PRENDA SOBRE LA PIERNA (calentadores: tights_*,
// spats). Sus datos de t126 (tools/fox/piernas/datos_calentadores.py) son los de una pierna (tipo 4 / 5, 7 filas, los mismos 16 empujes
// calculados en los vertices de la prenda) y por eso PesLegBulge / PesLegInertia la mueven igual que a la piel de abajo. La DLL los enlaza
// por la cantidad de indices del dibujo, y en el VS de medias / calentadores hay muchas mallas: para que otra malla con la misma cantidad
// no se mueva, la cabecera trae en el texel 9 la caja de la prenda (xyz minimo, w = 1: "comprobar") y en el 10 el maximo, y la fila 6
// trae en w la suma x + 3 y + 7 z del reposo de ese vertice. La piel (w = 0 en el texel 9) no se comprueba.
bool PesLimbRestOk(uint vid, float3 rest) {
    float4 B0 = g_handData.Load(int3(9, 0, 0));
    if (B0.w < 0.5) return true;
    float3 B1 = g_handData.Load(int3(10, 0, 0)).xyz;
    if (any(rest < B0.xyz - 0.002) || any(rest > B1 + 0.002)) return false;
    return abs(dot(rest, float3(1.0, 3.0, 7.0)) - g_handData.Load(int3(vid, 6, 0)).w) < 0.0008;
}
// este dibujo trae datos de pierna nueva (piel o prenda): para saber si hace falta la posicion del cuadro anterior (VS de sombras)
bool PesLegDataDraw(uint vid) {
    if (IniParams.Load(int2(305, 0)).x < 0.5) return false;
    uint w = 0, h = 0; g_handData.GetDimensions(w, h);
    if ((h != 2 && h != 7) || vid >= w) return false;
    int typ = (int)round(g_handData.Load(int3(0, 0, 0)).x);
    return typ == 4 || typ == 5;
}
// es una prenda (calentador) con sus datos puestos: el VS de medias no le suma la inercia de tejido (seguiria otro camino que la piel)
bool PesLegClothDraw(uint vid, float3 rest) {
    if (!PesLegDataDraw(vid)) return false;
    return g_handData.Load(int3(9, 0, 0)).w > 0.5 && PesLimbRestOk(vid, rest);
}
float PesLegUnderSock(float3 rest) {
    float top = g_handData.Load(int3(0, 0, 0)).w;
    return top > 0.05 ? 1.0 - smoothstep(top - 0.035, top - 0.005, rest.y) : 0.0;
}
// (23/12 vcc50i, paquete B; Agustin: "deberia considerar por pierna como hace el visor", "tenemos que usar el mod con los musculos de
// ahora") LOS 16 MUSCULOS DEL VISOR POR VERTICE. La DLL (musculo.cpp LegDin, fila 878) deja por pierna, detras de la tabla vieja de
// t123: filas 0..3 empuje de los 16 musculos, 4..7 corrimiento del vientre, 8..10 capa profunda (11) y en la w de la 10 el peso con
// que entra / sale el personaje, 12.w = vale, 13..28 carne de cada musculo (xyz en el reposo de su hueso, w a lo largo del hueso).
// Los datos por vertice van en t126 cuando trae 7 filas (tools/fox/piernas/datos_musculos16.py): filas 2..5 = empuje de cada musculo
// a tension 1 (m, sobre la normal), fila 6 = carne blanda (bajo la rodilla, muslo adelante, muslo atras). Es la cuenta del VS del
// visor (index.html, uSG): empuje + vientre que se corre + carne que se amontona al pisar + capa profunda + rodilla que rueda.
// w879: 0 = el shader de antes (bultos dibujados), 1 = los 16 musculos, 2 = lo mismo x3 para verlo. Sin datos o sin tabla = el de antes.
static const int PL16_OLD = 1 + 29 * 64;   // musculo.cpp kEffOld
static const float PL16_Y[16] = { 0.6431, 0.6994, 0.7344, 0.6873, 0.6731, 0.6723, 0.4432, 0.4732, 0.3437, 0.3581, 0.3608, 0.7857, 0.5747, 0.2801, 0.1776, 0.6877 };   // altura del vientre (musculos.json)
static const float4 PL16_PA[11] = { float4(0.62, 0.90, 10.0, 0.06), float4(0.64, 0.93, -125.0, 0.06), float4(0.57, 0.80, -160.0, 0.05), float4(0.57, 0.76, 140.0, 0.05),
    float4(0.465, 0.545, -172.0, 0.025), float4(0.19, 0.45, -150.0, 0.05), float4(0.17, 0.37, 30.0, 0.04), float4(0.83, 0.96, 55.0, 0.04), float4(0.76, 0.96, -62.0, 0.05),
    float4(0.84, 0.97, 168.0, 0.04), float4(0.14, 0.31, 102.0, 0.04) };   // capa profunda: y desde, y hasta, angulo, borde
static const float2 PL16_PB[11] = { float2(55.0, 0.0026), float2(45.0, 0.0024), float2(35.0, 0.0022), float2(30.0, 0.0018), float2(40.0, 0.0012), float2(60.0, 0.0020),
    float2(25.0, 0.0010), float2(24.0, 0.0020), float2(30.0, 0.0020), float2(50.0, 0.0026), float2(22.0, 0.0010) };   // ancho en grados, empuje en m
// fila base de ESTA pierna en t123 (-1 = no hay: se usa el shader de antes); wP = peso 0..1 con que el personaje entra / sale
int PesLeg16Row(bool left, out float wP) {
    wP = 0.0;
    if (IniParams.Load(int2(879, 0)).w < 0.5) return -1;
    uint ne = 0, st = 0; g_effort.GetDimensions(ne, st);
    if (ne < PL16_OLD + 1 + 58 * 64) return -1;
    float4 H = g_effort[0], H2 = g_effort[PL16_OLD];
    if (H.y < 0.5 || H2.x < 15.5 || H2.x > 16.5 || H2.y < 28.5 || H2.y > 29.5 || H2.z < 0.5) return -1;
    bool skE = g_vsObject.m_useWeightCount.x != 0;
    float3 b0 = float3(g_vsBone.m_boneMatrices[0]._m30, g_vsBone.m_boneMatrices[0]._m31, g_vsBone.m_boneMatrices[0]._m32);
    float3 b0b = float3(g_vsPrevBone.m_boneMatrices[0]._m30, g_vsPrevBone.m_boneMatrices[0]._m31, g_vsPrevBone.m_boneMatrices[0]._m32);
    float3 wp = PesSkinPoint(g_vsObject.m_world, g_vsObject.m_viewWorld, g_vsScene.m_view, b0, b0b, skE);
    int n = min((int)(H.x + 0.5), 64);
    float bd = 1.96; int bi = -1;
    [loop] for (int i = 0; i < n; i++) {
        float2 dd = wp.xz - g_effort[1 + i].xz;
        float d2 = dot(dd, dd);
        if (d2 < bd) { bd = d2; bi = i; }
    }
    if (bi < 0) return -1;
    int rb = PL16_OLD + 1 + 58 * bi + (left ? 0 : 29);
    if (g_effort[rb + 12].w < 0.5) return -1;
    wP = saturate(g_effort[rb + 10].w);
    return wP > 0.0 ? rb : -1;
}
// empuje sobre la normal (m) de los 16 musculos en este vertice; rest con x positiva (lado izquierdo)
float PesLeg16Push(uint vid, float3 ap, int rb, float flex) {
    float y = ap.y, fm = 1.0 - smoothstep(0.925, 0.962, y);   // se apaga en la ingle, donde la pierna se une al torso
    float3 jm = g_handData.Load(int3(vid, 6, 0)).xyz * fm; float jt = max(jm.x, max(jm.y, jm.z));
    float b = 0.0, sl = 0.0, am = 0.0;
    [unroll] for (int r = 0; r < 4; r++) {
        float4 E = g_handData.Load(int3(vid, 2 + r, 0)), Mu = g_effort[rb + r], Gr = g_effort[rb + 4 + r];
        [unroll] for (int c = 0; c < 4; c++) {
            int k = 4 * r + c; float e = E[c], l = abs(e), dy = y - PL16_Y[k]; sl += l;
            // el vientre se corre con el largo del musculo: acortado se junta hacia su origen, estirado se aplana y baja
            b += Mu[c] * fm * (1.0 + clamp(Gr[c] * dy / 0.085, -0.55, 0.55)) * e;
            am -= l * g_effort[rb + 13 + k].w * clamp(dy / 0.075, -1.0, 1.0);
        }
    }
    // al pisar la carne baja y se amontona del lado de abajo del vientre (y del de arriba cuando vuelve)
    b += clamp(am / (sl + 0.0006) * 0.42, -0.0045, 0.0055) * jt * fm * smoothstep(0.13, 0.20, y);
    // capa profunda: musculos que no tocan la piel pero empujan a los de arriba (anchos, por altura y angulo alrededor del hueso)
    float3 e0 = y < 0.543 ? float3(0.194, 0.107, 0.041) : float3(0.141, 0.543, 0.088), e1 = y < 0.543 ? float3(0.141, 0.543, 0.088) : float3(0.09, 0.96, 0.053);
    float3 axp = lerp(e0, e1, saturate(dot(ap - e0, e1 - e0) / dot(e1 - e0, e1 - e0)));
    float ph = degrees(atan2(ap.x - axp.x, ap.z - axp.z));
    float4 Q0 = g_effort[rb + 8], Q1 = g_effort[rb + 9], Q2 = g_effort[rb + 10];
    float pro[11] = { Q0.x, Q0.y, Q0.z, Q0.w, Q1.x, Q1.y, Q1.z, Q1.w, Q2.x, Q2.y, Q2.z };
    [unroll] for (int j = 0; j < 11; j++) {
        float4 q = PL16_PA[j]; float2 wq = PL16_PB[j];
        float dp = abs(ph - q.z); dp = min(dp, 360.0 - dp); dp /= wq.x;
        b += max(pro[j], 0.0) * fm * wq.y * smoothstep(q.x, q.x + q.w, y) * (1.0 - smoothstep(q.y - q.w, q.y, y)) * exp(-dp * dp);
    }
    // la rodilla de verdad rueda y se desliza (ligamentos cruzados): de frente no se aplasta y la corva se hunde un poco mas arriba
    float sk = smoothstep(0.12, 0.85, flex);
    if (sk > 0.0 && y > 0.36 && y < 0.66) {
        float phk = atan2(ap.x - 0.1525, ap.z - 0.056), q1 = phk / 1.05, q2 = (abs(phk) - 3.14159265) / 0.8;
        b += 0.0050 * sk * exp(-q1 * q1) * smoothstep(0.485, 0.525, y) * (1.0 - smoothstep(0.585, 0.63, y));
        b -= 0.0030 * sk * exp(-q2 * q2) * smoothstep(0.50, 0.535, y) * (1.0 - smoothstep(0.56, 0.60, y));
    }
    return clamp(b, -0.0060, 0.0120);
}
// rebote de la carne (m, ya girado con los huesos de este cuadro): cada vertice toma el de los musculos que tiene debajo, en
// proporcion a cuanto lo empuja cada uno; donde no hay ninguno marcado sigue al promedio de su grupo. Ya viene con el peso del personaje.
float3 PesLeg16Jig(uint vid, float3 ap, int rb, float4 S) {
    float fm = 1.0 - smoothstep(0.925, 0.962, ap.y);
    float3 jm = g_handData.Load(int3(vid, 6, 0)).xyz * fm; float jt = max(jm.x, max(jm.y, jm.z));
    if (jt <= 0.0) return 0.0;
    float sl = 0.0; float3 vt = 0.0, vs = 0.0, gG = 0.0, gQ = 0.0, gH = 0.0;
    [unroll] for (int r = 0; r < 4; r++) {
        float4 E = g_handData.Load(int3(vid, 2 + r, 0));
        [unroll] for (int c = 0; c < 4; c++) {
            int k = 4 * r + c; float l = abs(E[c]); sl += l;
            float3 jk = g_effort[rb + 13 + k].xyz;
            if ((k >= 6 && k <= 10) || k == 13 || k == 14) vs += l * jk; else vt += l * jk;   // masas de la pierna (S.y) / del muslo (S.x)
            if (k >= 6 && k <= 8) gG += jk / 3.0;
            if (k <= 2) gQ += jk / 3.0;
            if (k == 4 || k == 5 || k == 11) gH += jk / 3.0;
        }
    }
    float den = sl + 0.0006;
    float3x3 Rt = PesBoneR(PesBone(true, (int)round(S.x))), Rs = PesBoneR(PesBone(true, (int)round(S.y)));
    float3 o = jt * (mul(Rt, vt) + mul(Rs, vs)) / den
             + (0.0006 / den) * jt * (jm.x * mul(Rs, gG) + mul(Rt, jm.y * gQ + jm.z * gH)) / max(jm.x + jm.y + jm.z, 0.0001);
    float ol = length(o);
    return ol > 0.015 ? o * (0.015 / ol) : o;
}
// (24/12 vcc50i) MUSLO BAJO EL SHORT. Video de Agustin (repeticion a 8-15 cuadros por segundo): la piel del muslo atraviesa el short con fisica a
// parches. La tela choca con la pierna de reposo (cloth-mod sigue los vertices del modelo, no lo que empuja este shader) y va un paso atras: la
// mitad del short esta a menos de 23 mm de la piel y un decimo a menos de 10 (cloth.log). Bajo el short no se ve la forma del musculo: ahi no hay
// empuje, ni contacto, ni rebote, y la piel se mete z880 mm. Entra de a poco desde 1 cm arriba del ruedo (w880, altura de reposo en m) hasta 9 cm:
// lo que asoma por el ruedo queda igual. Vale tambien para la sombra y las calzas (las mismas funciones). z880 = 0: como antes
float PesLegUnderShort(float3 rest) {
    float4 K = IniParams.Load(int2(880, 0));
    if (K.z <= 0.0) return 0.0;
    float hem = K.w > 0.3 ? K.w : 0.61;
    return smoothstep(hem + 0.01, hem + 0.09, rest.y);
}
float PesLegBulge(uint vid, float3 rest, bool chk = true) {   // (31/12) chk = false: vecino de PesLegTilt (su reposo llega aproximado)
    float4 L5 = IniParams.Load(int2(305, 0)), M3 = IniParams.Load(int2(263, 0));
    float kc = clamp(M3.x, 0.0, 2.0);
    if (L5.x < 0.5 || kc <= 0.0) return 0.0;
    uint w = 0, h = 0; g_handData.GetDimensions(w, h);
    if ((h != 2 && h != 7) || vid >= w) return 0.0;
    float4 H0 = g_handData.Load(int3(0, 0, 0));
    int typ = (int)round(H0.x);
    if (typ < 2 || typ > 5) return 0.0;   // 2 / 3 = pierna (1 = brazo: PesArmBulge); 4 / 5 = pierna nueva (15/12 vcc50i)
    if (typ >= 4 && chk && !PesLimbRestOk(vid, rest)) return 0.0;   // (24/12) prenda sobre la pierna: solo si es de verdad esa malla
    bool left = rest.x > 0.0;
    float4 S = g_handData.Load(int3(left ? 1 : 2, 0, 0));
    float3 Xu = g_handData.Load(int3(left ? 3 : 5, 0, 0)).xyz, Xl = g_handData.Load(int3(left ? 4 : 6, 0, 0)).xyz;
    float flex = PesLimbFlex(S, Xu, Xl);          // rodilla doblada 0..1
    float eff = saturate(PesLimbEffort());        // esfuerzo del jugador (-1 sin tabla -> 0)
    float4 Wv = g_handData.Load(int3(vid, 1, 0)); // x isquios, y pantorrilla, z cuadriceps
    float s, th; PesLegST(float3(abs(rest.x), rest.y, rest.z), s, th);
    float fl = smoothstep(0.12, 0.9, flex);
    float flexP = PesLimbFlexB(false, S, Xu, Xl);
    float3 act = PesLegActMix(left, PesLegAct(flex, flexP, eff));   // (08/11) tension por grupo (momentos de la DLL + velocidad de la rodilla)
    float a4 = 0.0;
    if (typ >= 4) { float4 G = PesLegGain(); a4 = saturate(PesLegAct4(rest.y < 0.52, act, flex, flexP, eff) * G.w); act = PesLegSyn(saturate(act * G.xyz)); }
    float qa = act.x;
    float b = 0.0;
    b += (0.0042 * qa + 0.0010 * fl) * saturate(2.0 * Wv.z) * PesLegGauss(s, th, 0.075, -55.0, 0.030, 26.0);   // vasto interno (la gota)
    b += (0.0030 * qa + 0.0008 * fl) * saturate(2.0 * Wv.z) * PesLegGauss(s, th, 0.160, 70.0, 0.055, 30.0);    // vasto externo
    b += 0.0026 * qa * saturate(2.0 * Wv.z) * PesLegGauss(s, th, 0.200, 0.0, 0.065, 20.0);                     // recto anterior
    b += (0.0030 * act.y + 0.0012 * fl) * saturate(2.0 * Wv.x) * PesLegGauss(s, th, 0.150, 180.0, 0.060, 40.0);   // isquios
    b += 0.0040 * act.z * saturate(2.0 * Wv.y) * PesLegGauss(s, th, -0.125, -150.0, 0.045, 26.0);   // gemelo interno
    b += 0.0028 * act.z * saturate(2.0 * Wv.y) * PesLegGauss(s, th, -0.100, 148.0, 0.040, 22.0);               // gemelo externo
    if (typ >= 4) {   // (19/12 noche) canal w: canilla y aductores
        float w4 = saturate(2.0 * Wv.w);
        b += 0.0026 * a4 * w4 * PesLegGauss(s, th, -0.140, 24.0, 0.060, 18.0);     // tibial anterior
        b += 0.0018 * a4 * w4 * PesLegGauss(s, th, -0.150, 92.0, 0.060, 20.0);     // peroneos
        b += 0.0022 * a4 * w4 * PesLegGauss(s, th, 0.170, -100.0, 0.060, 24.0);    // aductores
        b += 0.0020 * act.z * saturate(2.0 * Wv.y) * PesLegGauss(s, th, -0.250, 180.0, 0.060, 60.0);   // soleo (la pierna nueva llega al tobillo)
        // tendones que saltan con su musculo (lomo angosto; con el peso del grupo: bajo la media no empujan)
        b += 0.0014 * act.z * saturate(2.0 * Wv.y) * PesLegGauss(s, th, -0.300, 180.0, 0.050, 8.0);                // Aquiles
        b += 0.0013 * max(act.y, 0.7 * fl) * saturate(2.0 * Wv.x) * (PesLegGauss(s, th, 0.030, 140.0, 0.035, 9.0) + PesLegGauss(s, th, 0.030, -142.0, 0.035, 9.0));   // corva
        b += 0.0010 * qa * saturate(2.0 * Wv.z) * PesLegGauss(s, th, -0.045, 0.0, 0.020, 11.0);                    // rotuliano
        b += 0.0009 * a4 * w4 * PesLegGauss(s, th, -0.330, 12.0, 0.050, 7.0);                                      // tibial anterior en el tobillo
    }
    b += 0.0016 * fl * PesLegGauss(s, th, -0.030, 0.0, 0.016, 12.0);                                           // tendon de la rodilla al doblar
    b -= 0.0020 * fl * PesLegGauss(s, th, 0.010, 180.0, 0.022, 30.0);                                          // hueco de atras: se cierra
    // (08/11 j) igual en los bordes de la pierna (tobillo con la media / el botin, arriba con el short): se apaga a 1.5..5 cm del borde
    // (19/12 noche) pierna nueva: llega al tobillo, el borde de abajo se apaga recien ahi (bajo la media ya no hay peso de musculo)
    float fE = (typ >= 4 ? smoothstep(-0.400, -0.365, s) : smoothstep(-0.201, -0.166, s)) * (1.0 - smoothstep(0.259, 0.294, s));
    // (15/12 vcc50i) pierna nueva (tipo 4 / 5): la tension ya la pone la forma C entera (PesLegMorphT); aca queda la mitad
    // (20/12 vcc50i, Agustin: "faltan deformaciones por contacto", "lleva todo al juego") CONTACTO, igual que el visor (uCont 1): con
    // la rodilla muy doblada (cuclillas, barrida, caida, arquero) la pantorrilla y la parte de atras del muslo se aprietan una contra
    // otra: se aplastan hasta 9 mm atras y la carne sale 4 mm hacia los costados. No depende de la tension (es el hueso doblado).
    float cont = 0.0;
    if (typ >= 4 && rest.y > 0.34 && rest.y < 0.74) {
        float c = smoothstep(0.60, 1.0, flex);
        if (c > 0.0) {
            float ph = abs(atan2(abs(rest.x) - 0.1525, rest.z - 0.056)), d1 = (ph - 3.14159265) / 0.95, d2 = (ph - 1.95) / 0.42;
            float pr = rest.y < 0.545 ? smoothstep(0.34, 0.44, rest.y) * (1.0 - smoothstep(0.50, 0.545, rest.y))
                                      : smoothstep(0.545, 0.59, rest.y) * (1.0 - smoothstep(0.64, 0.74, rest.y));
            cont = c * pr * (-0.009 * exp(-d1 * d1) + 0.004 * exp(-d2 * d2));
        }
    }
    float bOld = clamp(b, -0.0030, 0.0070) * kc * fE * (typ >= 4 ? 1.6 : 1.0);
    // (23/12 paquete B) los 16 musculos del visor en lugar de los bultos dibujados; el contacto queda igual. Mismo borde fE que antes:
    // arriba de ~0.80 m la piel va bajo el short, que en el juego no sigue al musculo (en el visor llega hasta la ingle)
    if (typ >= 4 && h == 7) {
        float w16 = 0.0; int rb = PesLeg16Row(left, w16);
        if (rb >= 0) bOld = lerp(bOld, PesLeg16Push(vid, float3(abs(rest.x), rest.y, rest.z), rb, flex) * kc * fE * (IniParams.Load(int2(879, 0)).w > 1.5 ? 3.0 : 1.0), w16);
    }
    float us = typ >= 4 ? PesLegUnderShort(rest) : 0.0;
    if (us > 0.0) return (1.0 - us) * (bOld + cont) - us * min(IniParams.Load(int2(880, 0)).z, 25.0) * 0.001;   // el ruedo queda lejos de la media
    return (1.0 - PesLegUnderSock(rest)) * (bOld + cont);   // (21/12) nada debajo de la media   // (23:4x) 0.5 -> 1.6: "que se agranden ciertos grupos musculares dependiendo del esfuerzo" (hasta ~11 mm con la forma C)
}
// (31/12 vcc50i, Agustin: "a las venas en tension le falta algo ademas de venas") LA LUZ SIGUE AL MUSCULO. PesLegBulge mueve el vertice por
// su normal pero la normal quedaba la de la pierna relajada: el bulto cambiaba la silueta y no la luz. MEDIDO en thigh_short con los 16
// musculos a tope (tools/fox/piernas/datos_luz_musculo.py): la normal deberia girar 2.2 grados de mediana y 6 a 11 en los bordes de los
// vientres; giraba 0. Aca se saca la PENDIENTE del empuje sobre la piel con dos vecinos por vertice (fila 0 de t126 desde la columna 16:
// x vecino A, y vecino B, z / w = distancia con signo sobre e1 / e2; 0 = sin vecino) y la normal de reposo se inclina normal - pendiente,
// ANTES del skinning. Con eso queda a 0.9 / 2.4 grados de la normal de verdad (mediana / 10 % peor). Vale para todo lo que empuja (16
// musculos, capa profunda, rodilla, contacto). Sin los datos nuevos (marca en la columna 11) o con x765 = 0 no hace nada.
// Fila 765: x = cuanto (0 apagado, 1 = la pendiente real, hasta 3 para verlo), y = tope de la pendiente (0 = 0.6, unos 30 grados).
static const float3 PLT_A = float3(0.26261287, 0.87537631, 0.17507524);   // normalizar(0.3, 1, 0.2): igual que datos_luz_musculo.py
bool PesLegTiltData(uint vid, out float4 D) {
    D = 0.0;
    uint w = 0, h = 0; g_handData.GetDimensions(w, h);
    if (h != 7 || vid + 16 >= w) return false;
    int typ = (int)round(g_handData.Load(int3(0, 0, 0)).x);
    if (typ < 4 || typ > 5) return false;
    float4 M = g_handData.Load(int3(11, 0, 0));
    if (abs(M.x - 16.0) > 0.5 || M.y < 0.5) return false;
    D = g_handData.Load(int3(vid + 16, 0, 0));
    return true;
}
// pendiente del empuje (sin unidad: m de empuje por m sobre la piel) en la base e1 / e2
float2 PesLegTiltG(uint vid, float3 rest, float4 D, float3 e1, float3 e2) {
    float b0 = PesLegBulge(vid, rest);
    float2 g = 0.0;
    if (abs(D.z) > 1e-4) g.x = (PesLegBulge((uint)round(D.x), rest + D.z * e1, false) - b0) / D.z;
    if (abs(D.w) > 1e-4) g.y = (PesLegBulge((uint)round(D.y), rest + D.w * e2, false) - b0) / D.w;
    return g;
}
void PesLegTilt(uint vid, float3 rest, float3 n0, inout float3 mN) {
    float4 K = IniParams.Load(int2(765, 0));
    [branch] if (K.x <= 0.0 || IniParams.Load(int2(305, 0)).x < 0.5) return;
    float4 D;
    [branch] if (!PesLegTiltData(vid, D) || !PesLimbRestOk(vid, rest)) return;
    float3 n = normalize(n0), e1 = normalize(cross(n, PLT_A)), e2 = cross(n, e1);
    float2 g = PesLegTiltG(vid, rest, D, e1, e2) * min(K.x, 3.0);
    float gl = length(g), top = K.y > 0.0 ? K.y : 0.6;
    if (gl > top) g *= top / gl;
    float l = max(length(mN), 1e-6);
    mN = normalize(mN / l - g.x * e1 - g.y * e2) * l;
}
// (20/12 vcc50i, Agustin: "le falta cierta inercia a los grupos musculares", "el rebote no entiende de movimiento: la pierna movida a la
// derecha no rebota para abajo sino para el costado", "lleva todo al juego") INERCIA DE LA PIERNA, como PesArmInertia: la carne
// (pantorrilla, cuadriceps, isquios; menos canilla y aductores) se queda atras del movimiento de la pierna en este cuadro, en la
// direccion en que se movio (al costado si la pierna va al costado). Se resta lo que se movio la cadera (hueso del muslo de la
// cabecera de t126: el jugador que corre no cuenta, solo la pierna que se balancea). Tope 4 mm, nada en rodilla / tobillo / bordes.
// El rebote de vuelta (resorte que oscila despues de frenar) necesita estado entre cuadros: lo hace la DLL (musculo.cpp LegSprings).
// (20/12 b) REBOTE de la DLL, como el visor (index.html: 12 masas, una por musculo; Agustin: "el funcionamiento tiene que ser muy similar
// al visor"): t123 [1 + 5*64 + 24 n + 12 lado + k] = corrimiento de la masa k en el espacio de reposo de su hueso (musculo.cpp kMasas:
// 0-5 y 11 en el muslo S.x, 6-10 en la pierna S.y). El vertice toma el rebote de los musculos que tiene debajo, en proporcion a cuanto lo
// empuja cada uno (vientres de pesos_musculo.py musculos() x mm, aca con la altura y el angulo de reposo); donde no hay ninguno marcado
// sigue al promedio de su grupo (gemelo / cuadriceps / isquios con los pesos de t126), igual que el VS del visor.
static const float2 PLS_RC[12] = { float2(0.1993, 0.0401), float2(0.1971, 0.0340), float2(0.1913, 0.0333), float2(0.1828, 0.0365), float2(0.1721, 0.0424),
    float2(0.1599, 0.0494), float2(0.1470, 0.0562), float2(0.1342, 0.0615), float2(0.1220, 0.0639), float2(0.1115, 0.0620), float2(0.1111, 0.0618), float2(0.1111, 0.0618) };   // centro de los anillos (x, z) en y 0.12 .. 0.95
float PesLsSS(float a, float b, float x) { float t = saturate((x - a) / (b - a)); return t * t * (3.0 - 2.0 * t); }
float PesLsBanda(float y, float y0, float y1, float e0, float e1) { return PesLsSS(y0, y0 + e0, y) * (1.0 - PesLsSS(y1 - e1, y1, y)); }
float PesLsAng(float phi, float a, float sw, float pw) { float d = phi - a + 180.0; d = d - 360.0 * floor(d / 360.0) - 180.0; return exp(-pow(abs(d / sw), pw)); }
float PesLsV(float y, float y0, float y1, float yc, float ys) { float q = (y - yc) / ys; return PesLsBanda(y, y0, y1, 0.04, 0.04) * exp(-q * q); }
float3 PesLegSpring(bool left, float3 rp, float4 Wv, float4 S) {
    uint ne = 0, st = 0; g_effort.GetDimensions(ne, st);
    if (ne < 1 + 29 * 64) return 0.0;
    float4 H = g_effort[0];
    if (H.y < 0.5 || H.z < 0.5) return 0.0;
    bool skE = g_vsObject.m_useWeightCount.x != 0;
    float3 b0 = float3(g_vsBone.m_boneMatrices[0]._m30, g_vsBone.m_boneMatrices[0]._m31, g_vsBone.m_boneMatrices[0]._m32);
    float3 b0b = float3(g_vsPrevBone.m_boneMatrices[0]._m30, g_vsPrevBone.m_boneMatrices[0]._m31, g_vsPrevBone.m_boneMatrices[0]._m32);
    float3 wp = PesSkinPoint(g_vsObject.m_world, g_vsObject.m_viewWorld, g_vsScene.m_view, b0, b0b, skE);
    int n = min((int)(H.x + 0.5), 64);
    float bd = 1.96; int bi = -1;
    [loop] for (int i = 0; i < n; i++) {
        float2 dd = wp.xz - g_effort[1 + i].xz;
        float d2 = dot(dd, dd);
        if (d2 < bd) { bd = d2; bi = i; }
    }
    if (bi < 0) return 0.0;
    // altura y angulo alrededor del centro del anillo (0 adelante, +90 afuera; rp ya es el lado izquierdo: x positiva)
    float y = rp.y, fy = saturate((y - 0.12) / 0.83) * 11.0; int i0 = min((int)fy, 10);
    float2 c = lerp(PLS_RC[i0], PLS_RC[i0 + 1], fy - (float)i0);
    float phi = degrees(atan2(rp.x - c.x, rp.z - c.y));
    float sc = 25.0 + (0.90 - y) / (0.90 - 0.56) * (-145.0);
    float mk[12];   // vientre x mm de cada musculo (pesos_musculo.py MUSCULOS)
    mk[0] = 3.6 * PesLsV(y, 0.570, 0.80, 0.640, 0.060) * PesLsAng(phi, -48.0, 26.0, 3.0);
    mk[1] = 3.0 * PesLsV(y, 0.580, 0.92, 0.720, 0.110) * PesLsAng(phi, 62.0, 28.0, 3.0);
    mk[2] = 2.6 * PesLsV(y, 0.600, 0.94, 0.760, 0.120) * PesLsAng(phi, 4.0, 22.0, 3.0);
    mk[3] = 1.6 * PesLsBanda(y, 0.555, 0.90, 0.03, 0.04) * PesLsAng(phi, sc, 11.0, 2.0);
    mk[4] = 2.8 * PesLsV(y, 0.570, 0.93, 0.740, 0.110) * PesLsAng(phi, 148.0, 24.0, 3.0);
    mk[5] = 2.6 * PesLsV(y, 0.560, 0.93, 0.730, 0.110) * PesLsAng(phi, -152.0, 26.0, 3.0);
    mk[6] = 4.0 * PesLsV(y, 0.300, 0.535, 0.420, 0.065) * PesLsAng(phi, -148.0, 30.0, 3.0);
    mk[7] = 3.0 * PesLsV(y, 0.330, 0.535, 0.440, 0.055) * PesLsAng(phi, 146.0, 26.0, 3.0);
    mk[8] = 2.0 * saturate(PesLsV(y, 0.180, 0.400, 0.300, 0.070) * (PesLsAng(phi, 120.0, 26.0, 3.0) + PesLsAng(phi, -118.0, 26.0, 3.0)) * 0.9);
    mk[9] = 2.2 * PesLsV(y, 0.220, 0.495, 0.380, 0.080) * PesLsAng(phi, 26.0, 18.0, 3.0);
    mk[10] = 1.6 * PesLsV(y, 0.240, 0.490, 0.370, 0.080) * PesLsAng(phi, 92.0, 18.0, 3.0);
    mk[11] = 2.4 * PesLsV(y, 0.640, 0.94, 0.790, 0.090) * PesLsAng(phi, -100.0, 24.0, 3.0);
    int r0 = 1 + 5 * 64 + 24 * bi + (left ? 0 : 12);
    float sl = 0.0; float3 vt = 0.0, vs = 0.0, gG = 0.0, gQ = 0.0, gH = 0.0;
    [unroll] for (int k = 0; k < 12; k++) {
        float4 J = g_effort[r0 + k]; float3 jk = J.w > 0.5 ? J.xyz : 0.0;
        float lk = mk[k] * 0.001; sl += lk;
        if (k >= 6 && k <= 10) vs += lk * jk; else vt += lk * jk;
        if (k >= 6 && k <= 8) gG += jk / 3.0;
        if (k <= 2) gQ += jk / 3.0;
        if (k == 4 || k == 5 || k == 11) gH += jk / 3.0;
    }
    float3 jm = saturate(float3(1.6 * Wv.y, 1.4 * Wv.z, 1.4 * Wv.x));     // gemelo, cuadriceps, isquios (como SG[24] del visor)
    float jt = max(jm.x, max(jm.y, jm.z)), den = sl + 0.0006, gw = 0.0006 / den;
    float3x3 Rt = PesBoneR(PesBone(true, (int)round(S.x))), Rs = PesBoneR(PesBone(true, (int)round(S.y)));
    float3 o = jt * (mul(Rt, vt) + mul(Rs, vs)) / den + gw * (jm.x * mul(Rs, gG) + mul(Rt, jm.y * gQ + jm.z * gH));
    float ol = length(o);
    return ol > 0.012 ? o * (0.012 / ol) : o;
}
float3 PesLegInertia(uint vid, float3 rest, float3 dpos) {
    float4 L5 = IniParams.Load(int2(305, 0)), M3 = IniParams.Load(int2(263, 0));
    float kc = clamp(M3.x, 0.0, 2.0);
    if (L5.x < 0.5 || kc <= 0.0) return 0.0;
    uint w = 0, h = 0; g_handData.GetDimensions(w, h);
    if ((h != 2 && h != 7) || vid >= w) return 0.0;
    int typ = (int)round(g_handData.Load(int3(0, 0, 0)).x);
    if (typ < 4 || typ > 5) return 0.0;
    if (!PesLimbRestOk(vid, rest)) return 0.0;   // (24/12) prenda sobre la pierna: solo si es de verdad esa malla
    bool left = rest.x > 0.0;
    float4 S = g_handData.Load(int3(left ? 1 : 2, 0, 0));
    float4 Wv = g_handData.Load(int3(vid, 1, 0));
    float m = saturate(2.0 * (0.8 * Wv.y + 0.6 * Wv.z + 0.6 * Wv.x + 0.3 * Wv.w));
    float s, th; PesLegST(float3(abs(rest.x), rest.y, rest.z), s, th);
    float fE = smoothstep(-0.400, -0.365, s) * (1.0 - smoothstep(0.259, 0.294, s));
    m *= fE * (1.0 - 0.8 * exp(-s * s / (0.03 * 0.03)));             // la rodilla es hueso
    if (fE < 0.001) return 0.0;
    int ib = (int)round(S.x);
    dpos -= PesBoneT(PesBone(true, ib)) - PesBoneT(PesBone(false, ib));
    float dl = length(dpos);
    float4 g = IniParams.Load(int2(761, 0));                          // x761: cuanto (0 = 1, hasta 2; negativo apaga)
    float gk = g.x < 0.0 ? 0.0 : (g.x > 0.0 ? min(g.x, 2.0) : 1.0);
    float3 drag = dl < 1e-5 ? 0.0 : -(dpos / dl) * min(0.05 * dl, 0.004) * m;
    // rebote de la DLL: con los vientres de los 12 musculos y el mismo borde (fE)
    // (23/12 paquete B) con los 16 musculos: la carne de la DLL (vaiven + golpe de la pisada) reemplaza al arrastre y al rebote de antes
    float w16 = 0.0; int rb16 = -1; float3 s16 = 0.0;
    if (h == 7) rb16 = PesLeg16Row(left, w16);   // (con if: el "?:" de HLSL llama a los dos lados y dejaria el peso puesto sin datos)
    if (rb16 >= 0) s16 = PesLeg16Jig(vid, float3(abs(rest.x), rest.y, rest.z), rb16, S) * fE * (IniParams.Load(int2(879, 0)).w > 1.5 ? 3.0 : 1.0);
    else w16 = 0.0;
    float3 spr = 0.0;
    if (w16 < 0.999) spr = PesLegSpring(left, float3(abs(rest.x), rest.y, rest.z), Wv, S) * fE;   // (20/12 b) como el visor: sin hueco en la rodilla (ahi no hay vientres)
    return ((drag * kc + spr) * (1.0 - w16) + s16) * gk * (1.0 - PesLegUnderSock(rest)) * (1.0 - PesLegUnderShort(rest));   // (21/12) nada debajo de la media   // el rebote no se achica con la contraccion (en el visor tampoco)
}
// (15/12 vcc50i, Agustin: B atletica de base, "uno mas marcado para momentos de tension", el escaneo real "para jugadores que no
// tienen las piernas tan marcadas") PIERNA NUEVA (thigh_* rehechos, tipo 4 / 5 en la cabecera de t126): sus datos de variantes en
// t127 (pes_var_thigh2_*) traen A = escaneo real en el lugar del robusto y C = tension en el del atletico. El valor del jugador
// (slider "Torso y brazos", -1 .. +1) elige su pierna de reposo (A .. B .. C) y la tension de la pierna (la mayor de cuadriceps,
// isquios y gemelo, PesLegAct: apoyo, empuje, frenada, patada, salto) la lleva hacia C. x263 = contraccion (0 apaga la tension).
// Devuelve el valor para PesVariantMorph o tvPlayer si el dibujo no es una pierna nueva.
float PesLegMorphT(uint vid, float3 rest, float tvPlayer) {
    float4 L5 = IniParams.Load(int2(305, 0)), M3 = IniParams.Load(int2(263, 0));
    if (L5.x < 0.5) return tvPlayer;
    uint w = 0, h = 0; g_handData.GetDimensions(w, h);
    if ((h != 2 && h != 7) || vid >= w) return tvPlayer;
    int typ = (int)round(g_handData.Load(int3(0, 0, 0)).x);
    if (typ < 4 || typ > 5) return tvPlayer;
    float kc = clamp(M3.x, 0.0, 2.0);
    if (kc <= 0.0) return tvPlayer;
    bool left = rest.x > 0.0;
    float4 S = g_handData.Load(int3(left ? 1 : 2, 0, 0));
    float3 Xu = g_handData.Load(int3(left ? 3 : 5, 0, 0)).xyz, Xl = g_handData.Load(int3(left ? 4 : 6, 0, 0)).xyz;
    float flex = PesLimbFlex(S, Xu, Xl);
    float eff = saturate(PesLimbEffort());
    float flexP = PesLimbFlexB(false, S, Xu, Xl);
    float3 act = PesLegActMix(left, PesLegAct(flex, flexP, eff));
    float4 G = PesLegGain();
    float a4 = saturate(PesLegAct4(rest.y < 0.52, act, flex, flexP, eff) * G.w); act = PesLegSyn(saturate(act * G.xyz));   // (19/12 noche) cuarto grupo y ganancia por grupo (fila 759)
    // (15/12 23:39 Agustin: "que se agranden ciertos grupos musculares dependiendo del esfuerzo") POR MUSCULO: cada vertice va hacia
    // C segun la tension de SU grupo (fila 1 de t126: x isquios, y pantorrilla, z cuadriceps; act = cuadriceps, isquios, gemelo).
    // Lo que no es musculo (rodilla, tibia, tobillo) sigue al promedio de los tres a un tercio. Los pesos son suaves por vertice:
    // no hay cortes entre grupos.
    float4 Wv = g_handData.Load(int3(vid, 1, 0));
    float3 wm = saturate(2.0 * float3(Wv.z, Wv.x, Wv.y));
    float w4 = saturate(2.0 * Wv.w);
    float sw = wm.x + wm.y + wm.z + w4;
    float own = (dot(wm, act) + w4 * a4) / max(sw, 1e-3);
    float rest3 = 0.33 * (act.x + act.y + act.z) / 3.0;
    float ten = saturate(lerp(rest3, own, saturate(sw)) * kc);
    return lerp(tvPlayer, 1.0, ten);
}

// (31/12 vcc50i, Agustin: "necesitamos una vista de debug de los musculos de la pierna y todas sus funciones") VISTA DE DEBUG DE LA PIERNA NUEVA.
// w884 = que mirar (0 = nada), w758 = musculo elegido (1..16, orden de musculo.cpp kM16). Devuelve UN numero 0..1 por vertice, que viaja al PS en el
// lugar de la "definicion" (o1.x; aa7d lo pinta con PesDbgMusculo de pes_debug_cuerpo.hlsli). La forma de la pierna NO cambia con la vista prendida:
// empuje, rebote e inercia se calculan igual; solo el relieve fino de la textura (menos de 1 mm) usa ese numero mientras se mira.
//   1 = musculo elegido: donde esta (cuanto empuja este vertice a tension 1) por su tension de ahora
//   2 = mapa de los 16: cual es el musculo que mas empuja en cada vertice (un color por musculo)
//   3 = empuje total de los 16 + capa profunda + rodilla (0.5 = nada, 0.25 = hundido 6 mm, 1 = salido 12 mm)
//   4 = rebote de la carne (0 a 15 mm)        5 = carne blanda (lo que puede rebotar)
//   6 = zona bajo el short (ahi no hay empuje ni rebote)     7 = datos de ESTE jugador (0 = sin los 16 musculos, usa el shader viejo; si no, su peso)
//   8 = (31/12) luz del musculo: cuanto se inclina la normal por el empuje (PesLegTilt; 0 a 14 grados). Negro = sin los datos nuevos
float PesLegDbg(uint vid, float3 rest, bool left, float4 S, float flex, int mode, int sel) {
    float3 ap = float3(abs(rest.x), rest.y, rest.z);
    uint w = 0, h = 0; g_handData.GetDimensions(w, h);
    float w16 = 0.0; int rb = -1;
    if (h == 7) rb = PesLeg16Row(left, w16);
    if (mode == 7) return rb >= 0 ? 0.15 + 0.85 * saturate(w16) : 0.0;
    if (mode == 6) return PesLegUnderShort(rest);
    if (mode == 8) {   // la base sale de la posicion (hacia afuera del hueso): para el tamano de la pendiente alcanza
        float4 D; if (!PesLegTiltData(vid, D)) return 0.0;
        float3 ex = ap.y < 0.543 ? lerp(float3(0.194, 0.107, 0.041), float3(0.141, 0.543, 0.088), saturate((ap.y - 0.107) / 0.436)) : lerp(float3(0.141, 0.543, 0.088), float3(0.09, 0.96, 0.053), saturate((ap.y - 0.543) / 0.417));
        float3 nn = normalize(float3((ap.x - ex.x) * (left ? 1.0 : -1.0), 0.0, ap.z - ex.z) + float3(0.0, 1e-4, 0.0)), e1 = normalize(cross(nn, PLT_A)), e2 = cross(nn, e1);
        return saturate(length(PesLegTiltG(vid, rest, D, e1, e2)) / 0.25);
    }
    if (h != 7) return 0.0;
    float3 jm = g_handData.Load(int3(vid, 6, 0)).xyz;
    if (mode == 5) return saturate(max(jm.x, max(jm.y, jm.z)));
    if (rb < 0) return 0.0;
    if (mode == 3) return saturate(0.5 + PesLeg16Push(vid, ap, rb, flex) / 0.024);
    if (mode == 4) return saturate(length(PesLeg16Jig(vid, ap, rb, S)) / 0.015);
    float best = 0.0, lsel = 0.0; int bk = 0;
    [unroll] for (int r = 0; r < 4; r++) {
        float4 E = g_handData.Load(int3(vid, 2 + r, 0));
        [unroll] for (int c = 0; c < 4; c++) { int k = 4 * r + c; float l = abs(E[c]); if (l > best) { best = l; bk = k; } if (k == sel) lsel = l; }
    }
    if (mode == 2) return best > 0.0002 ? (bk + 0.5) / 16.0 : 0.0;
    float4 Mu = g_effort[rb + (sel >> 2)];
    return saturate(lsel / 0.006) * (0.30 + 0.70 * saturate(Mu[sel & 3]));
}
// (02/11) actCode: lo que hace el brazo para los grupos musculares del PS (doblez del codo, brazo arriba, esfuerzo; 0..7 cada uno),
// empaquetado en un entero 0..511 (igual en todos los vertices de ese brazo: el interpolado no lo cambia)
bool PesLimbOut(bool handDone, uint vid, float3 rest, out float defB, out float veinB, out float actCode) {
    defB = 0.0; veinB = 0.0; actCode = 0.0;
    float4 L5 = IniParams.Load(int2(305, 0));
    if (L5.x < 0.5) return false;
    uint w = 0, h = 0; g_handData.GetDimensions(w, h);
    if (w == 0) return false;
    if (handDone) {   // puno apretado: las venas del dorso
        float cv = 0.25 * (PesFingerCurl(1) + PesFingerCurl(2) + PesFingerCurl(3) + PesFingerCurl(4));
        veinB = smoothstep(0.55, 0.95, cv) * max(L5.w, 0.0);
        actCode = 520.0 + round(saturate(cv) * 7.0);   // (02/11 g) mano: 520 + cierre medio de los 4 dedos (0..7); el brazo usa 0..511
        // (06/12) x = cierre del dedo de ESTE vertice (fila 0 z de la tabla de la mano: 0 pulgar .. 4 menique; la palma trae el mas
        // cercano): el PS gradua con eso las arrugas del escaneo dedo por dedo (antes x = 0 en la mano)
        if (h >= 8 && vid < w) { float4 h0 = g_handData.Load(int3(vid, 0, 0)); if (h0.x > 0.5) defB = PesFingerCurl((int)round(h0.z)); }
        return true;
    }
    if ((h != 2 && h != 7) || vid >= w) return false;
    float4 H0 = g_handData.Load(int3(0, 0, 0));
    int typ = (int)round(H0.x);
    if (typ < 1 || typ > 5) return false;   // (15/12 vcc50i) 4 / 5 = pierna nueva
    bool left = rest.x > 0.0;
    float4 S = g_handData.Load(int3(left ? 1 : 2, 0, 0));
    float3 Xu = g_handData.Load(int3(left ? 3 : 5, 0, 0)).xyz, Xl = g_handData.Load(int3(left ? 4 : 6, 0, 0)).xyz;
    float flex = PesLimbFlex(S, Xu, Xl);
    float4 Wv = g_handData.Load(int3(vid, 1, 0));
    if (typ == 1) {   // brazo: biceps y antebrazo con el codo, deltoides con el brazo levantado
        float3 xu = normalize(mul(PesBoneR(g_vsBone.m_boneMatrices[(int)round(S.x)]), Xu));
        float4 H7 = g_handData.Load(int3(7, 0, 0));
        float up = saturate((acos(clamp(-xu.y, -1.0, 1.0)) - (left ? H7.x : H7.y)) / 1.4);
        defB = saturate(Wv.x * flex + Wv.y * flex * 0.7 + Wv.z * up);
        // (02/11) la vena sigue el ESFUERZO, no el angulo: al correr el codo va a ~90 grados todo el partido y la vena quedaba
        // siempre marcada. Ahora: agitacion del jugador (velocidad sostenida, se calma en ~14 s) y la pose solo la refuerza.
        // Sin la tabla (DLL vieja), como antes pero a la mitad.
        float pose = saturate(max(flex, 0.6 * up));
        float eff = PesLimbEffort();
        veinB = Wv.w * (eff < 0.0 ? 0.5 * pose : smoothstep(0.2, 0.85, eff) * (0.55 + 0.45 * pose));
        actCode = round(saturate(flex) * 7.0) + 8.0 * round(up * 7.0) + 64.0 * round(saturate(max(eff, 0.0)) * 7.0);
    } else {          // pierna: isquios, pantorrilla y (menos) cuadriceps con la rodilla
        // (08/11) relieve 3D de la pierna en el PS / DS (pes_limb_relief.hlsli): 528 + rodilla (0..7) + 8 x esfuerzo (0..7) en z;
        // la tension de cada grupo (PesLegAct) en y = 2 + (cuadriceps + 8 isquios + 64 gemelo) / 1024 (0..7 cada uno; el PS no le
        // aplica venas a la pierna). La definicion general del musculo (x) sigue a la tension de su grupo.
        float effL = saturate(PesLimbEffort());
        float3 act = PesLegActMix(left, PesLegAct(flex, PesLimbFlexB(false, S, Xu, Xl), effL));
        float a4o = typ >= 4 ? PesLegAct4(rest.y < 0.52, act, flex, PesLimbFlexB(false, S, Xu, Xl), effL) : 0.0;   // (19/12 noche) canilla / aductores
        defB = saturate(Wv.x * max(act.y, 0.6 * flex) + Wv.y * max(act.z, 0.6 * flex) + Wv.z * max(act.x, 0.4 * flex) + Wv.w * a4o) * max(L5.y, 0.0);
        // (20/12 b) la rodilla SIN escalones para las arrugas v2: entero = escalon (0..6) y una parte fina 0..0.45 (el PS hace round(): el
        // entero no cambia; aa7d la suma para la rodilla de las arrugas). Antes 8 escalones: el pliegue saltaba al doblar.
        float f7 = saturate(flex) * 7.0, fc7 = min(floor(f7), 6.0);
        actCode = 528.0 + fc7 + 8.0 * round(effL * 7.0) + 0.45 * (f7 - fc7);
        veinB = 2.0 + (round(act.x * 7.0) + 8.0 * round(act.y * 7.0) + 64.0 * round(act.z * 7.0)) / 1024.0;
        if (typ >= 4) defB -= 3.0 * PesLegUnderSock(rest);   // (21/12) debajo de la media: x negativa (el PS la deja en 0; el DS no empuja hacia afuera)
        { float dbgW = IniParams.Load(int2(884, 0)).w;   // (31/12 vcc50i) vista de debug de los musculos de la pierna (PesLegDbg)
          [branch] if (dbgW > 0.5 && typ >= 4) { float us = PesLegUnderSock(rest);
            defB = PesLegDbg(vid, rest, left, S, flex, (int)round(dbgW), clamp((int)round(IniParams.Load(int2(758, 0)).w) - 1, 0, 15)) * (1.0 - us) - 3.0 * us; } }
        return true;
    }
    defB *= max(L5.y, 0.0); veinB *= max(L5.z, 0.0);
    return true;
}
// (06/12, Agustin: "perfecto pasemoslo al juego") musculos de la MANO: la eminencia tenar (base del pulgar) abulta cuando el pulgar
// cierra o se aprieta el puno, la hipotenar (canto del menique) con el puno, y el primer interoseo dorsal (entre pulgar e indice)
// cuando el pulgar aprieta. Bultos sobre la posicion de reposo (mano izquierda; la derecha es el espejo), solo del lado que
// corresponde (palma / dorso por la normal de reposo), nada en la muneca (la union con el brazo no se mueve). x263 lo gradua.
float PesHandBulge(float3 rest, float3 nrest) {
    float4 L5 = IniParams.Load(int2(305, 0));
    float kc = clamp(IniParams.Load(int2(263, 0)).x, 0.0, 2.0);
    if (L5.x < 0.5 || kc <= 0.0) return 0.0;
    float3 p = float3(abs(rest.x), rest.y, rest.z), n = float3(rest.x < 0.0 ? -nrest.x : nrest.x, nrest.y, nrest.z);
    const float3 PALM = float3(-0.7590, -0.6381, 0.1295), UPH = float3(0.6494, -0.7564, 0.0786), WR = float3(0.5869, 1.0879, 0.0567);
    float nP = dot(normalize(n), PALM);
    float palmar = saturate((nP + 0.2) / 0.6), dorsal = saturate((0.1 - nP) / 0.6);
    float fist = 0.25 * (PesFingerCurl(1) + PesFingerCurl(2) + PesFingerCurl(3) + PesFingerCurl(4)), thf = PesFingerCurl(0);
    float3 d;
    d = p - float3(0.6139, 1.0342, 0.1169); float ten = exp(-0.5 * dot(d, d) / (0.013 * 0.013));
    d = p - float3(0.6148, 1.0443, 0.0438); float hip = exp(-0.5 * dot(d, d) / (0.013 * 0.013));
    d = p - float3(0.6472, 1.0167, 0.1150); float ito = exp(-0.5 * dot(d, d) / (0.010 * 0.010));
    float b = 0.0030 * ten * palmar * max(thf, 0.6 * fist) + 0.0022 * hip * palmar * fist + 0.0022 * ito * dorsal * thf;
    return b * kc * smoothstep(0.012, 0.030, dot(p - WR, UPH));
}
#endif
