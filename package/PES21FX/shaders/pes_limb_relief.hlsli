#include "pes_arm_musc.hlsli"   // (06/12) campo de musculos del brazo (kind 3 de PesLimbRelief)
// PES21 FX (08/11) - RELIEVE DE MANOS Y PIERNAS (incluido en el PS de la piel del cuerpo aa7d1833)
// Agustin (08/11): "la idea es que las manos se vean mejor, los brazos y sus uniones, los musculos" y "mejora las manos mas que
// nada y los brazos, asi como los muslos". Los brazos ya tienen grupos musculares, venas y pliegues del codo por textura
// (pes_arm_anat_*, pes_veins_arm); las manos solo venas y pliegues; las piernas nada. Esto agrega, SIN texturas nuevas ni DLL:
//   - mano: tendones extensores del dorso (se marcan con los dedos estirados), cabezas de los nudillos y de la articulacion del
//     medio (mas con el puno cerrado: la piel se estira sobre el hueso), la punta del cubito en la muneca (lado del menique) y los
//     dos pliegues de la muneca en la palma.
//   - pierna: cuadriceps (la gota del vasto interno sobre la rodilla, vasto externo, recto anterior y sus surcos), la banda de
//     afuera del muslo, la separacion de los isquios y sus tendones detras de la rodilla; rotula con su borde, tendon rotuliano,
//     almohadillas de grasa a los costados y la tuberosidad de la tibia; arista de la tibia, tibial anterior y las dos cabezas del
//     gemelo. Pliegues de la rodilla segun la pose: atras se hunden al doblar, adelante (arriba de la rotula) la piel floja de la
//     pierna estirada que se va al doblar. Cada grupo se marca mas con lo que hace la pierna (esfuerzo del jugador, rodilla).
// Todo se calcula en 3D sobre la posicion de REPOSO del vertice (pR, TEXCOORD10; TorsoBody: brazo izquierdo en +x, la derecha es
// el espejo exacto, medido en hand_l / hand_r y thigh_*.fmdl de common_package): no depende de las uv (las 6 mallas del muslo
// tienen uv distintas) y no deja costuras. La pendiente se mide con 4 evaluaciones a lo largo de las direcciones de u y v en
// reposo (sacadas de las derivadas de pantalla de pR y de las uv) y entra en el normal map con la convencion del PS (+x con +u,
// +y con -v), igual que los pliegues de joint_skin.py. Se apaga solo cuando un pixel cubre mas de ~3 mm (de lejos no se ve).
// Fuerza: y305 ("definicion" de musculos con textura, 0.7 = 1) por la definicion general x172. x305 = 0 apaga todo.
#ifndef PES_LIMB_RELIEF_HLSLI
#define PES_LIMB_RELIEF_HLSLI

float PesLrG(float x) { return exp(-x * x); }
float PesLrWin(float s, float a, float b) { return smoothstep(a, a + 0.02, s) * (1.0 - smoothstep(b - 0.02, b, s)); }
float PesLrDth(float th, float c) { return fmod(th - c + 540.0, 360.0) - 180.0; }   // diferencia de angulos en grados, -180..180

// ------------------------------------------------------------------------------------------------------------------ mano
// marco de la mano izquierda en reposo (hand_veins.py frame): W muneca, A muneca -> nudillo del medio, C hacia el pulgar, D dorso
static const float3 PLR_W = float3(0.5958, 1.0782, 0.0630);
static const float3 PLR_A = float3(0.6661, -0.7404, 0.0902);
static const float3 PLR_C = float3(0.0312, 0.1485, 0.9884);
static const float3 PLR_D = float3(0.7452, 0.6556, -0.1220);
static const float  PLR_HW = 0.0365;
// articulaciones (joint_skin.py hand_joints): nudillo (mcp) y la del medio (pip) de indice, medio, anular y menique
static const float3 PLR_MCP[4] = { float3(0.6604, 1.0065, 0.1034), float3(0.6647, 1.0016, 0.0723), float3(0.6574, 1.0008, 0.0540), float3(0.6492, 1.0055, 0.0300) };
static const float3 PLR_PIP[4] = { float3(0.6868, 0.9752, 0.1113), float3(0.6966, 0.9706, 0.0772), float3(0.6863, 0.9731, 0.0452), float3(0.6702, 0.9826, 0.0226) };
static const float  PLR_CK[4] = { 0.858, 0.0, -0.505, -1.142 };   // posicion de cada nudillo a lo ancho (en Hw)
static const float3 PLR_ULNA = float3(0.6126, 1.0870, 0.0387);    // punta del cubito (vertice dorsal mas saliente del lado del menique)

// (08/11 l) cuanto del relieve de la mano llega a este punto (el mismo apagado hacia la muneca que PesHandH): para la base del DS
float PesHandFade(float3 p) { return smoothstep(0.002, 0.014, dot(p - PLR_W, PLR_A)); }

float PesHandH(float3 p, float curl, out float crease) {
    crease = 0.0;
    // (06/12, Agustin con capturas: "problemas de costuras y con las manos deformes") la mano nueva (Konami + escaneo Artec) ya trae en
    // su normal los tendones, los nudillos y los pliegues reales de la muneca: este relieve dibujado (hecho para la mano de TorsoBody)
    // se sumaba encima y salian lineas oscuras por el dorso y una banda en la muneca. Apagado (PS y teselacion).
    return 0.0;
    float3 q = p - PLR_W;
    float sm = dot(q, PLR_A), cm = dot(q, PLR_C), d = dot(q, PLR_D);   // m
    float dors = smoothstep(0.004, 0.012, d);       // dorso: d +0.013..+0.020; palma: -0.010..-0.031
    float palm = 1.0 - smoothstep(-0.016, -0.008, d);
    float h = 0.0;
    float ext = 1.0 - 0.7 * curl;                   // tendones: dedos estirados
    float knk = 0.6 + 0.6 * curl;                   // nudillos: puno cerrado
    [unroll] for (int f = 0; f < 4; f++) {
        // tendon extensor: del centro del dorso de la muneca (a lo ancho, juntos) hasta su nudillo
        float2 a = float2(0.012, 0.30 * PLR_CK[f] * PLR_HW), b = float2(dot(PLR_MCP[f] - PLR_W, PLR_A) - 0.004, PLR_CK[f] * PLR_HW);
        float2 x = float2(sm, cm) - a, ab = b - a;
        float u = saturate(dot(x, ab) / dot(ab, ab));
        float dl = length(x - u * ab);
        h += 0.00042 * ext * PesLrG(dl / 0.0013) * smoothstep(0.0, 0.25, u) * (1.0 - smoothstep(0.85, 1.0, u)) * dors;
        // cabeza del nudillo y de la articulacion del medio (solo del lado del dorso del dedo)
        float3 k = p - PLR_MCP[f]; float kd = dot(k, PLR_D);
        h += 0.00080 * knk * PesLrG(length(k - kd * PLR_D) / 0.0055) * smoothstep(0.0, 0.006, kd);
        float3 j = p - PLR_PIP[f]; float jd = dot(j, PLR_D);
        h += 0.00035 * knk * PesLrG(length(j - jd * PLR_D) / 0.0035) * smoothstep(0.0, 0.004, jd);
    }
    // surcos entre los metacarpianos (entre tendones), mas hondos con los dedos estirados
    float cw = cm / PLR_HW;
    // (08/11 n, Agustin: "el normal de la mano marca mucho esta parte", captura: lineas oscuras finas entre los tendones del dorso)
    // mas anchos y menos hondos: un valle suave entre los huesos, no un corte
    float between = PesLrG((cw - 0.43) / 0.24) + PesLrG((cw + 0.25) / 0.24) + PesLrG((cw + 0.82) / 0.24);
    h -= 0.00011 * ext * between * PesLrWin(sm, 0.035, 0.095) * dors;
    // punta del cubito
    h += 0.00110 * PesLrG(length(p - PLR_ULNA) / 0.0065);
    // pliegues de la muneca en la palma (dos lineas a lo ancho), un poco mas hondos con la mano cerrada
    float wl = PesLrG((sm + 0.004) / 0.0006) + 0.8 * PesLrG((sm - 0.006) / 0.0006);
    float cr = 0.00030 * (0.6 + 0.4 * curl) * wl * palm * PesLrG(cw / 1.2);
    // (08/11 j, Agustin: "se ven costuras en la union de las munecas") la punta del cubito (sm ~ +2.5 mm) y los pliegues de la muneca
    // (sm -4 / +6 mm) caian justo en el borde de la malla de la mano: del lado del antebrazo (otra malla) no hay nada, y el bulto o el
    // surco cortado en seco se veia como una costura (luz en el PS, desplazamiento en el DS). Todo el relieve de la mano se apaga hacia
    // la muneca: nada antes de 2 mm, completo desde 1.4 cm.
    float fH = smoothstep(0.002, 0.014, sm);
    crease = cr * fH;
    return (h - cr) * fH;
}

// ------------------------------------------------------------------------------------------------------------------ pierna
// eje de la pierna izquierda en reposo (thigh_short.fmdl): centro del muslo arriba, rodilla (entre dsk_knee adelante y
// dsk_kneeback atras) y la canilla abajo; 0 grados = adelante (+z), +90 = afuera (+x), -90 = adentro
static const float3 PLR_LA = float3(0.110, 0.850, 0.062);
static const float3 PLR_LK = float3(0.1525, 0.544, 0.056);
static const float3 PLR_LC = float3(0.178, 0.330, 0.040);

void PesLegFrame(float3 p, out float s, out float th) {
    float3 au = normalize(PLR_LA - PLR_LK), ad = normalize(PLR_LK - PLR_LC);
    float3 q = p - PLR_LK;
    float su = dot(q, au);
    float3 ax = su > 0.0 ? au : ad;
    s = dot(q, ax);                                  // + muslo, - canilla (m desde la rodilla)
    float3 r = q - s * ax;
    float3 fw = normalize(float3(0, 0, 1) - ax.z * ax), lt = normalize(cross(ax, fw));
    if (dot(lt, float3(1, 0, 0)) < 0.0) lt = -lt;
    th = degrees(atan2(dot(r, lt), dot(r, fw)));
}

// (20/12 vcc50i, Agustin: "lleva todo al juego") LIGAMENTOS Y TENDONES de la pierna nueva, los mismos del visor (tools/fox/piernas/
// visor_web/index.html lig() / tend(), aprobados en el visor 19/12): rotuliano con sus hoyuelos, colaterales, cabeza del perone, pata de
// ganso; Aquiles y sus huecos, maleolos, peroneos, tibial anterior, extensores, cresta de la tibia, tendones de la corva, tendon del
// cuadriceps y surco de la cintilla. Coordenadas: pR de reposo de la pierna izquierda (abs x), grados alrededor de la pierna en mm
// aproximados. fl = rodilla doblada 0..1, tb = tobillo / gemelo trabajando 0..1 (el PS no tiene el tobillo: usa la tension del gemelo).
// Solo la pierna nueva llega abajo de y 0.33 (la vieja de Konami terminaba ahi): arriba de eso tambien vale para la vieja.
float PesLrSq(float x) { return x * x; }
float PesLrCord(float2 p, float2 a, float2 b, float w) {
    a.y *= 1000.0; b.y *= 1000.0; a.x *= 0.96; b.x *= 0.96;
    float2 pa = p - a, ba = b - a; float t = saturate(dot(pa, ba) / dot(ba, ba)); float d = length(pa - ba * t);
    return exp(-PesLrSq(d / w)) * sqrt(max(sin(3.14159265 * t), 0.0));
}
float PesLrBump(float2 p, float2 c, float w) { c.y *= 1000.0; c.x *= 0.96; float2 d = (p - c) / w; return exp(-dot(d, d)); }
// (23/12 vcc50i, Agustin en el juego: "veo un bulto raro en las piernas", "es como que esta mal planteado en el juego y en el visor
// esta bien") lo que habia aca era la version del 20/12: posiciones de la pierna vieja (tendon rotuliano y 0.466-0.506, tendon del
// biceps a +142 grados) y sin la rodilla por presion. Ahora es la cuenta del visor aprobado (index.html lig() / tend() del 21/12):
// posiciones re-medidas sobre la pierna nueva y cada cosa segun la tension de su grupo. te = tension (cuadriceps, isquios,
// pantorrilla, canilla). La fuerza la pone x880 en PesLegH (la luz de la pierna va x3 con el relieve en la teselacion: 0.35 = visor).
float PesLegLig(float3 r, float fl, float4 te) {
    if (r.y < 0.44 || r.y > 0.62) return 0.0;
    float x = r.x - 0.1525, z = r.z - 0.056; float ph = degrees(atan2(x, z)); float2 p = float2(ph * 0.96, r.y * 1000.0);
    float dob = smoothstep(0.10, 0.70, fl), est = 1.0 - smoothstep(0.05, 0.45, fl), cu = saturate(te.x);
    // la rotula va atada a la tibia: al doblar baja por el surco del femur; con el cuadriceps tenso y la pierna recta sube 8 mm
    float ry = 0.556 + 0.008 * cu * est - 0.020 * dob;
    float h = 0.00050 * (0.20 + 0.75 * dob + 0.75 * cu) * PesLrCord(p, float2(0.0, ry - 0.014), float2(0.0, 0.498), 5.5);       // rotuliano
    float2 dr = (p - float2(0.0, ry * 1000.0)) / float2(17.0, 19.0); float rr = dot(dr, dr);
    h += (0.00040 * cu * est + 0.00050 * dob) * exp(-rr * rr);                                                                    // rotula: placa de borde definido
    h += 0.00060 * dob * (PesLrBump(p, float2(-33.0, 0.560), 10.0) + 0.9 * PesLrBump(p, float2(34.0, 0.558), 10.0));              // condilos del femur
    h += 0.00055 * (0.25 + 0.75 * dob) * PesLrBump(p, float2(2.0, 0.496), 7.5);                                                   // tuberosidad de la tibia
    h -= 0.00045 * dob * PesLrBump(p, float2(0.0, 0.590), 12.0);                                                                  // hueco sobre la rotula al doblar
    h += 0.00042 * est * (1.0 - 0.8 * cu) * (PesLrBump(p, float2(-21.0, 0.526), 8.0) + PesLrBump(p, float2(21.0, 0.526), 8.0));   // almohadillas de grasa (flojo)
    h -= 0.00030 * cu * (PesLrBump(p, float2(-19.0, 0.522), 6.0) + PesLrBump(p, float2(19.0, 0.522), 6.0));                       // con el tendon tenso quedan dos hoyuelos
    h += 0.00055 * cu * est * PesLrBump(p, float2(-30.0, 0.590), 13.0);                                                           // gota del vasto interno sobre la rodilla
    h += 0.00045 * (0.35 + 0.9 * dob) * PesLrCord(p, float2(92.0, 0.568), float2(80.0, 0.482), 2.8);                              // colateral externo
    h += 0.00055 * PesLrBump(p, float2(100.0, 0.476), 7.0);                                                                       // cabeza del perone
    h += 0.00028 * (0.6 + 0.4 * dob) * PesLrCord(p, float2(-92.0, 0.588), float2(-98.0, 0.466), 8.0);                             // colateral interno
    h += 0.00030 * PesLrCord(p, float2(-120.0, 0.506), float2(-150.0, 0.460), 5.0);                                               // pata de ganso
    return h;
}
float PesLegTend(float3 r, float fl, float tb, float4 te) {
    if (r.y > 0.84 || r.y < 0.09) return 0.0;
    float t = saturate((r.y - 0.11) / 0.43);
    float cxp = r.y < 0.54 ? lerp(0.192, 0.1525, t) : lerp(0.1525, 0.105, saturate((r.y - 0.54) / 0.32));
    float czp = r.y < 0.54 ? lerp(0.036, 0.056, t) : 0.056;
    float x = r.x - cxp, z = r.z - czp; float ph = degrees(atan2(x, z)), pa = abs(ph);
    float rad = r.y < 0.30 ? lerp(0.55, 0.85, saturate((r.y - 0.11) / 0.19)) : (r.y < 0.54 ? 0.95 : 1.25);
    float py = r.y * 1000.0, pxx = ph * rad, pbx = (pa - 180.0) * rad;
    float dob = smoothstep(0.10, 0.70, fl), est = 1.0 - smoothstep(0.05, 0.45, fl), tbk = saturate(tb);
    te = saturate(te);
    float h = 0.0;
    if (py < 500.0) {   // tobillo, canilla y pantorrilla
        float aq = exp(-PesLrSq(pbx / 7.0)) * smoothstep(105.0, 135.0, py) * (1.0 - smoothstep(215.0, 290.0, py));
        h += 0.00050 * (0.30 + 0.35 * tbk + 0.85 * te.z) * aq;                                                                              // Aquiles
        h -= 0.00042 * (0.35 + 0.3 * tbk + 0.6 * te.z) * exp(-PesLrSq((abs(pbx) - 15.0) / 6.5)) * smoothstep(110.0, 130.0, py) * (1.0 - smoothstep(170.0, 215.0, py));   // huecos a los lados
        h += 0.00045 * exp(-PesLrSq((ph - 95.0) * rad / 11.0) - PesLrSq((py - 112.0) / 13.0));                                             // maleolo de afuera
        h += 0.00040 * exp(-PesLrSq((ph + 92.0) * rad / 12.0) - PesLrSq((py - 122.0) / 14.0));                                             // maleolo de adentro
        h += 0.00032 * (0.2 + 0.4 * tbk + 0.7 * te.z) * exp(-PesLrSq((ph - 128.0) * rad / 3.5)) * smoothstep(108.0, 122.0, py) * (1.0 - smoothstep(160.0, 200.0, py));   // peroneos
        h += 0.00038 * (0.15 + 0.4 * tbk + 0.9 * te.w) * exp(-PesLrSq((ph + 14.0) * rad / 4.0)) * smoothstep(108.0, 125.0, py) * (1.0 - smoothstep(175.0, 235.0, py));  // tibial anterior
        h += 0.00022 * (0.15 + 0.35 * tbk + 0.9 * te.w) * exp(-PesLrSq((ph - 12.0) * rad / 3.0)) * smoothstep(108.0, 120.0, py) * (1.0 - smoothstep(150.0, 190.0, py)); // extensor de los dedos
        h += 0.00028 * exp(-PesLrSq((ph + 10.0) * rad / 5.0)) * smoothstep(200.0, 250.0, py) * (1.0 - smoothstep(420.0, 465.0, py));       // cresta de la tibia
        h += 0.00020 * (0.15 + 0.35 * tbk + 0.9 * te.w) * exp(-PesLrSq((ph + 1.0) * rad / 2.6)) * smoothstep(108.0, 120.0, py) * (1.0 - smoothstep(145.0, 185.0, py));  // extensor del dedo gordo
        h += 0.00026 * (0.20 + 0.8 * te.z) * exp(-PesLrSq((ph + 126.0) * rad / 3.6)) * smoothstep(112.0, 126.0, py) * (1.0 - smoothstep(165.0, 215.0, py));             // tibial posterior y flexores
        h += 0.00012 * (0.25 + 0.75 * te.z) * exp(-PesLrSq((ph - 62.0 - (py - 150.0) * 0.10) * rad / 1.8)) * smoothstep(140.0, 160.0, py) * (1.0 - smoothstep(235.0, 275.0, py));   // nervio peroneo superficial
        h -= 0.00030 * (0.15 + 0.85 * te.z) * exp(-PesLrSq(pbx / 5.0)) * smoothstep(335.0, 370.0, py) * (1.0 - smoothstep(455.0, 490.0, py));                           // surco entre los dos gemelos
        h -= 0.00022 * (0.2 + 0.8 * te.w) * exp(-PesLrSq((ph - 48.0) * rad / 4.0)) * smoothstep(215.0, 250.0, py) * (1.0 - smoothstep(410.0, 450.0, py));               // tabique tibial / peroneos
        h -= 0.00022 * (0.2 + 0.8 * te.z) * exp(-PesLrSq((ph - 122.0) * rad / 4.0)) * smoothstep(200.0, 240.0, py) * (1.0 - smoothstep(380.0, 430.0, py));              // surco peroneos / soleo
    }
    if (py > 500.0) {   // rodilla y muslo
        float cv = smoothstep(520.0, 548.0, py) * (1.0 - smoothstep(600.0, 650.0, py));
        h += 0.00060 * (0.12 + 0.50 * dob + 0.85 * te.y) * exp(-PesLrSq((ph - 120.0) * rad / 6.0)) * cv;                                   // tendon del biceps (afuera)
        h += 0.00050 * (0.12 + 0.50 * dob + 0.85 * te.y) * exp(-PesLrSq((ph + 128.0) * rad / 5.0)) * cv;                                   // semitendinoso (adentro)
        h -= 0.00035 * max(dob, te.y) * exp(-PesLrSq(pbx / 16.0)) * cv;                                                                    // hueco popliteo entre los dos
        h += 0.00040 * (0.15 + 0.30 * est + 0.9 * te.x) * exp(-PesLrSq(pxx / 13.0)) * smoothstep(566.0, 580.0, py) * (1.0 - smoothstep(600.0, 640.0, py));   // tendon del cuadriceps
        h -= 0.00022 * (0.3 + 0.3 * est + 0.5 * te.x) * exp(-PesLrSq((ph - 88.0) * rad / 7.0)) * smoothstep(585.0, 630.0, py) * (1.0 - smoothstep(760.0, 820.0, py));   // surco de la cintilla
        h += 0.00040 * (0.10 + 0.45 * dob + 0.8 * te.y) * exp(-PesLrSq((ph + 150.0) * rad / 7.0)) * cv;                                    // semimembranoso
        h += 0.00034 * (0.10 + 0.40 * dob + 0.7 * te.y) * exp(-PesLrSq((ph + 108.0) * rad / 3.5)) * smoothstep(505.0, 530.0, py) * (1.0 - smoothstep(590.0, 640.0, py));   // gracil
        h += 0.00038 * (0.15 + 0.85 * te.x) * est * exp(-PesLrSq((ph - 82.0) * rad / 6.5)) * smoothstep(515.0, 540.0, py) * (1.0 - smoothstep(600.0, 650.0, py));       // cintilla tensa
    }
    return h;
}

// flex 0..1 rodilla doblada, act = tension de cada grupo (pes_limbs.hlsli PesLegAct: x cuadriceps, y isquios, z gemelo);
// crease = pliegues de la pose (para oscurecer el fondo)
// (08/11 l) el apagado del relieve de la pierna en los bordes de la malla (igual que en PesLegH)
float PesLegFade(float3 p) { float s, th; PesLegFrame(p, s, th); return smoothstep(-0.400, -0.365, s) * (1.0 - smoothstep(0.259, 0.294, s)); }   // (20/12) pierna nueva hasta el tobillo

// (20/12 b tc7k1c, Agustin: "las arrugas tiene que ser un sistema nuevo al igual que todo") ARRUGAS DE LA RODILLA v2: las del visor de
// piernas (tools/fox/piernas/visor_web/index.html arruga(), parte 1) en lugar de las dos lineas rectas del 08/11. Atras (corva): un
// pliegue principal y uno secundario IRREGULARES (ondulan y cambian de ancho alrededor de la pierna) y la piel que se junta entre los dos,
// todo con la rodilla doblada; el fondo de cada pliegue y la corva entera con la rodilla muy doblada no reciben luz de ambiente (oc).
// Adelante: con la pierna estirada se realza el relieve propio de la piel de la rodilla (g multiplica el normal map ahi; atras al doblar).
// La forma depende SOLO del lugar (ruido fijo en el espacio, sin tiempo ni azar por pixel: no vibra) y de la rodilla, que ahora llega sin
// escalones (pes_limbs.hlsli PesLimbOut: parte fina de la flexion). Alturas al 60 % de las del visor (Agustin: "no tan exagerado pero presente").
// r = posicion de reposo con x positiva (pierna izquierda; la derecha es el espejo), fl = flexion de la rodilla 0..1.
float PesLwHs(float x) { return frac(sin(x * 127.1) * 43758.5453); }
float PesLwN2(float2 p) { float2 i = floor(p), f = frac(p); f = f * f * (3.0 - 2.0 * f);
    float a = PesLwHs(i.x + i.y * 57.0), b = PesLwHs(i.x + 1.0 + i.y * 57.0), c = PesLwHs(i.x + (i.y + 1.0) * 57.0), d = PesLwHs(i.x + 1.0 + (i.y + 1.0) * 57.0);
    return lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y); }
float PesLwSq(float x) { return x * x; }
float PesLegWrinkle(float3 r, float fl, out float oc, out float g) {
    oc = 0.0; g = 1.0;
    if (r.y < 0.47 || r.y > 0.64) return 0.0;
    float x = r.x - 0.1525, z = r.z - 0.056, y = r.y; float ph = degrees(atan2(x, z));
    float fr = exp(-PesLwSq(ph / 50.0)), bk = exp(-PesLwSq((abs(ph) - 180.0) / 60.0));
    float zr = smoothstep(0.49, 0.52, y) * (1.0 - smoothstep(0.585, 0.615, y));
    float doblada = smoothstep(0.10, 0.70, fl), estirada = 1.0 - smoothstep(0.05, 0.45, fl);
    g = 1.0 + zr * (bk * 2.2 * doblada + fr * 1.3 * estirada);
    float w1 = 0.0028 * (PesLwN2(float2(ph * 0.045, 1.0)) - 0.5), w2 = 0.0035 * (PesLwN2(float2(ph * 0.03, 7.0)) - 0.5);
    float c1 = exp(-PesLwSq((y - 0.534 - w1) / (0.0022 + 0.0012 * PesLwN2(float2(ph * 0.05, 3.0)))));
    float c2 = exp(-PesLwSq((y - 0.551 - w2) / 0.0018)) * (0.35 + 0.5 * PesLwN2(float2(ph * 0.04, 11.0)));
    float roll = exp(-PesLwSq((y - 0.543 - 0.5 * (w1 + w2)) / 0.0045));
    float h = (-0.0016 * c1 - 0.0009 * c2 + 0.0007 * roll) * bk * doblada * smoothstep(0.0, 0.25, bk);
    oc = saturate((0.75 * c1 + 0.50 * c2) * bk * doblada + 0.40 * bk * zr * smoothstep(0.35, 0.95, fl) * exp(-PesLwSq((y - 0.545) / 0.03)));
    return 0.6 * h;
}

float PesLegH(float3 p, float flex, float3 act, out float crease) {
    crease = 0.0;
    float s, th; PesLegFrame(p, s, th);
    // (20/12 c tc7k1c, Agustin: "creo que quedaron unas arrugas viejas de las piernas que hicimos mucho antes que nunca me cerraron")
    // FUERA el relieve dibujado del 08/11 (cuadriceps con la gota y sus surcos, banda de afuera, separacion de los isquios, rotula con su
    // borde y hoyuelo, grasa, tuberosidad, hueco de la corva, arista de la tibia, tibial, gemelos con sus surcos): se sumaba a la pierna
    // nueva, que ya trae esa anatomia en la malla y en thigh_nrm, y con x3 en la luz y x4 en la teselacion salian surcos y cratera
    // falsos. Queda solo lo del visor aprobado: ligamentos, tendones y arrugas v2 de la rodilla.
    float h = 0.0;
    // pliegues de la pose: (20/12 b) arrugas v2 (PesLegWrinkle, las del visor); las dos lineas rectas del 08/11 quedan fuera
    float lwOc, lwG; float hw = PesLegWrinkle(p, flex, lwOc, lwG);
    // (08/11 j) en los bordes de la malla (tobillo con la media / el botin, arriba con el short) se apaga: un surco cortado en seco se ve
    // como costura
    // (20/12) ligamentos y tendones del visor; la pierna nueva llega al tobillo: abajo se apaga recien bajo la media (s -0.40)
    float kL = clamp(IniParams.Load(int2(880, 0)).x, 0.0, 2.0);   // (23/12) fuerza de ligamentos y tendones: 0 = apagado, 0.35 = como el visor
    float4 te = float4(act, 0.5 * act.z);                          // la canilla no llega al PS: la mitad de la pantorrilla
    if (kL > 0.0) h += kL * (PesLegLig(p, flex, te) + PesLegTend(p, flex, act.z, te));
    float fE = smoothstep(-0.400, -0.365, s) * (1.0 - smoothstep(0.259, 0.294, s));
    crease = 0.0004 * lwOc * fE;   // (20/12 b) PesLimbRelief lo pasa a 0..1 (/ 0.0004): fondo de los pliegues sin luz de ambiente
    return (h + hw) * fE;
}

// (08/11) cuanto del musculo TENSO hay en este punto (0..1): la piel sobre el musculo que trabaja queda tirante: algo mas de brillo,
// menos rugosa y menos translucida (el PS lo aplica a srm / trm)
float PesLegTense(float3 p, float3 act) {
    float s, th; PesLegFrame(p, s, th);
    float mq = PesLrWin(s, 0.02, 0.32) * PesLrG(PesLrDth(th, 5.0) / 75.0);
    float mh = PesLrWin(s, 0.03, 0.30) * PesLrG(PesLrDth(th, 180.0) / 55.0);
    float mc = PesLrWin(s, -0.30, -0.03) * PesLrG(PesLrDth(th, 180.0) / 65.0);   // (20/12) con el soleo de la pierna nueva
    return saturate(act.x * mq + act.y * mh + act.z * mc);
}

// kind 1 mano, 2 pierna, 3 brazo (act = tension de biceps, triceps, antebrazo); a, b = (cierre del puno, 0) o (rodilla, esfuerzo). Suma la pendiente a nxy y devuelve (cavidad, pliegue)
float2 PesLimbRelief(int kind, float3 pr, float a, float3 act, float3 dPx, float3 dPy, float2 dUx, float2 dUy, float gain, inout float2 nxy, float2 ts = float2(1.0, -1.0)) {
    float pix = max(length(dPx), length(dPy));
    float fade = kind == 3 ? 1.0 - smoothstep(0.004, 0.010, pix) : 1.0 - smoothstep(0.0012, 0.0030, pix);
    if (fade <= 0.0 || gain <= 0.0) return 0;
    float det = dUx.x * dUy.y - dUx.y * dUy.x;
    if (abs(det) < 1e-12) return 0;
    float3 Pu = (dUy.y * dPx - dUx.y * dPy) / det, Pv = (dUx.x * dPy - dUy.x * dPx) / det;
    float lu = length(Pu), lv = length(Pv);
    if (lu < 1e-6 || lv < 1e-6) return 0;
    float3 eu = Pu / lu, ev = Pv / lv;
    float3 p = float3(abs(pr.x), pr.y, pr.z);
    // el espejo de x cambia el sentido de u / v en la derecha: las direcciones tambien se espejan
    if (pr.x < 0.0) { eu.x = -eu.x; ev.x = -ev.x; }
    float e = clamp(pix, 0.0002, 0.0012);   // diferencia del tamano del pixel: filtra lo que no entra en un pixel (sin parpadeo)
    float c0, c1, c2, c3, c4, h0, hu, hv;
    if (kind == 3) {
        // (06/12) brazo: normal de TENSION = pendiente del campo de musculos (pes_arm_musc.hlsli, con los surcos finos) segun la tension
        // de cada grupo (act = biceps, triceps, antebrazo). Son formas de centimetros: se ven desde mas lejos que los surcos de la mano.
        e = clamp(pix, 0.0004, 0.004);
        h0 = PesArmMusc(p, act.x, act.y, act.z, 1.0);
        hu = (PesArmMusc(p + e * eu, act.x, act.y, act.z, 1.0) - PesArmMusc(p - e * eu, act.x, act.y, act.z, 1.0)) / (2.0 * e);
        hv = (PesArmMusc(p + e * ev, act.x, act.y, act.z, 1.0) - PesArmMusc(p - e * ev, act.x, act.y, act.z, 1.0)) / (2.0 * e);
        float ka = 0.5 * gain * fade;   // 0.5 = lo aprobado en la vista (arm_musc_2k x 0.5)
        nxy += clamp(float2(-hu * ts.x, -hv * ts.y) * ka, -0.45, 0.45);
        float la2 = dot(nxy, nxy); if (la2 > 0.94) nxy *= rsqrt(la2 / 0.94);
        return float2(saturate(-h0 / 0.0020) * saturate(gain) * fade, 0.0);
    } else if (kind == 1) {
        h0 = PesHandH(p, a, c0);
        hu = (PesHandH(p + e * eu, a, c1) - PesHandH(p - e * eu, a, c2)) / (2.0 * e);
        hv = (PesHandH(p + e * ev, a, c3) - PesHandH(p - e * ev, a, c4)) / (2.0 * e);
    } else {
        { float lo, lg; PesLegWrinkle(p, a, lo, lg); nxy *= 1.0 + 0.5 * (lg - 1.0) * fade * saturate(gain); }   // (20/12 b) relieve de la piel de la rodilla realzado donde se junta (arrugas v2)
        h0 = PesLegH(p, a, act, c0);
        hu = (PesLegH(p + e * eu, a, act, c1) - PesLegH(p - e * eu, a, act, c2)) / (2.0 * e);
        hv = (PesLegH(p + e * ev, a, act, c3) - PesLegH(p - e * ev, a, act, c4)) / (2.0 * e);
    }
    float k = 2.2 * gain * fade;
    // (10/11, Agustin: "las rodillas se marcan en el lado incorrecto") la pendiente esta en u / v: al marco tangente del modelo con sus
    // signos reales (ts = PesTanSigns, como los poros); antes se suponia T = +u, B = -v y donde el modelo trae otro signo el pliegue
    // se iluminaba del lado contrario
    nxy += clamp(float2(-hu * ts.x, -hv * ts.y) * k, -0.45, 0.45);
    float l2 = dot(nxy, nxy); if (l2 > 0.94) nxy *= rsqrt(l2 / 0.94);
    return float2(saturate(-h0 / 0.0012) * gain * fade, saturate(c0 / 0.0004) * gain * fade);
}

// ------------------------------------------------------------------------------------------------------------------ brazo
// (08/11) la misma altura que hornea tools/fox/torso/arm_anatomy.py height() en pes_arm_anat_c.dds, pero en 3D: el DS del cuerpo la
// usa para desplazar de verdad la superficie teselada (el PS sigue usando la textura de 2048). Marco del brazo = torso_variants.py
// arm_frame (brazo izquierdo; la derecha es el espejo): t a lo largo del brazo desde el hombro, th alrededor, con el centro corrido
// por _ARM_O1 / _ARM_O2 cada 2 cm. g(u) = exp(-u^2 / 2) como en python.
static const float3 PLR_AS = float3(0.2631, 1.3704, 0.0195);
static const float3 PLR_AW = float3(0.5956, 1.1029, 0.0494);
static const float PLR_O1[23] = { 31, 31, 29, 19, 9, 19, 10, 13, 11, 13, 14, 19, 34, 46, 51, 77, 93, 116, 133, 154, 160, 153, 153 };
static const float PLR_O2[23] = { 3, 3, 1, -10, -22, 18, 13, 37, 54, 52, 37, 17, 7, 0, -3, -11, -15, -25, -23, -32, -57, -74, -74 };
// surcos: (prof mm, t a, th a, t b) + (th b, ancho m)
static const float4 PLR_GA[15] = {
    float4(0.55, 0.000, -150, 0.075), float4(0.55, 0.000, 150, 0.075), float4(0.45, 0.070, -128, 0.095), float4(0.45, 0.070, 128, 0.095),
    float4(0.35, 0.050, -85, 0.135),  float4(0.50, 0.040, -130, 0.160), float4(0.50, 0.030, -45, 0.150),  float4(0.45, 0.020, 112, 0.110),
    float4(0.40, 0.110, 140, 0.150),  float4(0.40, 0.110, 60, 0.150),   float4(0.45, 0.195, -125, 0.330), float4(0.40, 0.200, -70, 0.330),
    float4(0.35, 0.210, -15, 0.340),  float4(0.40, 0.210, 160, 0.340),  float4(0.35, 0.220, 110, 0.350) };
static const float2 PLR_GB[15] = {
    float2(-128, 0.0035), float2(128, 0.0035), float2(175, 0.0040), float2(175, 0.0040), float2(-88, 0.0030), float2(-118, 0.0045),
    float2(-40, 0.0045), float2(100, 0.0040), float2(90, 0.0045), float2(90, 0.0045), float2(-105, 0.0045), float2(-60, 0.0050),
    float2(-25, 0.0050), float2(140, 0.0045), float2(100, 0.0050) };
static const float3 PLR_TD[5] = { float3(0.30, -55, 0.0022), float3(0.35, -35, 0.0020), float3(0.22, -18, 0.0018), float3(0.20, 130, 0.0024), float3(0.18, 150, 0.0022) };

float PesArG(float u) { return exp(-0.5 * u * u); }
float PesArSS(float a, float b, float x) { float t = saturate((x - a) / (b - a)); return t * t * (3.0 - 2.0 * t); }
void PesArmFrame(float3 p, out float t, out float th) {
    float3 a = normalize(PLR_AW - PLR_AS);
    float3 e1 = normalize(cross(a, float3(0, 0, 1))), e2 = cross(a, e1);
    t = dot(p - PLR_AS, a);
    float fi = clamp(t / 0.02, 0.0, 22.0); int i0 = (int)floor(fi); int i1 = min(i0 + 1, 22); float fr = fi - i0;
    float o1 = lerp(PLR_O1[i0], PLR_O1[i1], fr) * 1e-4, o2 = lerp(PLR_O2[i0], PLR_O2[i1], fr) * 1e-4;
    float3 d = p - PLR_AS - t * a - o1 * e1 - o2 * e2;
    th = degrees(atan2(dot(d, e2), dot(d, e1)));
}
// distancia (m) a un segmento en el desarrollo del brazo (radio ~4.5 cm): (k = g(d / w), u = posicion 0..1)
float2 PesArLine(float t, float th, float ta, float tha, float tb, float thb, float w) {
    const float rr = 45.0e-3 * 3.14159265 / 180.0;
    float x = t, y = PesLrDth(th, tha) * rr;
    float bx = tb - ta, by = PesLrDth(thb, tha) * rr;
    float u = saturate(((x - ta) * bx + y * by) / (bx * bx + by * by));
    float d = length(float2(x - (ta + u * bx), y - u * by));
    return float2(PesArG(d / w), u);
}
float PesArB(float t, float th, float t0, float th0, float st, float sth) { return PesArG((t - t0) / st) * PesArG(PesLrDth(th, th0) / sth); }
// altura (m) del detalle muscular del brazo, + = bulto (sin pose: las separaciones de base)
// (08/11 l) el apagado del relieve del brazo en el hombro y la muneca (igual que en PesArmH)
// (06/12 b, Agustin: "si viene de lo de hoy" la linea fina de la muneca) el brazo nuevo termina en t 0.422..0.436 (el de TorsoBody
// en 0.43+): la rampa 0.41..0.43 dejaba la base del relieve teselado (0.8 mm x4) en 0.13..0.37 junto al borde, que esta fijo -> labio en la
// union con la mano. Ahora llega a 0 en t 0.415, antes del borde.
float PesArmReliefKeep(float3 p) { float t, th; PesArmFrame(p, t, th); return PesArSS(-0.005, 0.02, t) * (1.0 - PesArSS(0.385, 0.415, t)); }

float PesArmH(float3 p) {
    float t, th; PesArmFrame(p, t, th);
    float keep = PesArSS(-0.005, 0.02, t) * (1.0 - PesArSS(0.385, 0.415, t));   // nada en la costura del hombro ni en la mano
    if (keep <= 0.0) return 0.0;
    float h = 0.0;
    [unroll] for (int i = 0; i < 15; i++) {
        float4 A = PLR_GA[i]; float2 B = PLR_GB[i];
        float2 ku = PesArLine(t, th, A.y, A.z, A.w, B.x, 2.4 * B.y);
        h -= 1e-3 * 1.4 * A.x * ku.x * PesArSS(0.0, 0.2, ku.y) * (1.0 - PesArSS(0.8, 1.0, ku.y));
    }
    [unroll] for (int j = 0; j < 5; j++) {
        float3 T = PLR_TD[j];
        h += 1e-3 * T.x * PesArLine(t, th, 0.330, T.y, 0.425, T.y, T.z).x * PesArSS(0.33, 0.37, t);
    }
    h += 1e-3 * 0.35 * PesArB(t, th, 0.092, -100, 0.022, 14) + 1e-3 * 0.35 * PesArB(t, th, 0.088, -70, 0.022, 14);    // 2 cabezas del biceps
    h += 1e-3 * 0.30 * (PesArB(t, th, 0.035, -160, 0.022, 14) + PesArB(t, th, 0.035, 175, 0.022, 14) + PesArB(t, th, 0.035, 140, 0.022, 14));   // deltoides
    h += 1e-3 * 0.30 * PesArB(t, th, 0.240, -138, 0.035, 12);                                                            // braquiorradial
    return h * keep;
}
#endif
