// (06/12, Agustin: "el sistema de musculos deformes del shader sirve como base pero es poco preciso ... deforma todo de manera poco
// precisa, y con baja calidad" -> reemplazo del brazo, solo shaders) Campo de musculos del brazo: altura (m, + = bulto) de cada
// musculo POR SEPARADO sobre la posicion de reposo, en coordenadas del humero (s 0..1 hombro -> codo, th grados alrededor: 0 adelante,
// + hacia afuera) y del antebrazo (codo -> muneca). Lo usan el VS (pes_limbs.hlsli PesArmBulge: volumen) y el PS (pes_limb_relief.hlsli:
// normal de tension con los surcos finos). Es el mismo campo de la vista aprobada (tools/fox/manos/prev_biceps_tension.py musc(), KM 1.7).
// p = reposo con x = |x| (brazo izquierdo; el derecho es el espejo). tB biceps, tT triceps, tF antebrazo (0..1). fino = 1 agrega los
// surcos finos entre cabezas (solo para el normal: la malla no los puede dar).
#ifndef PES_ARM_MUSC_HLSLI
#define PES_ARM_MUSC_HLSLI
static const float3 PAM_S = float3(0.26327, 1.37090, 0.01909), PAM_A = float3(0.76292, -0.64582, -0.02958);    // hombro, eje del humero
static const float3 PAM_E = float3(0.39487, 1.25950, 0.01399), PAM_A2 = float3(0.75257, -0.64850, 0.11441);    // codo, eje del antebrazo
static const float PAM_LH = 0.17249, PAM_LF = 0.25930;
static const float3 PAM_AN1 = float3(0.02258, -0.01911, 0.99956), PAM_LA1 = float3(0.64610, 0.76325, 0.0);
static const float3 PAM_AN2 = float3(-0.08650, 0.07489, 0.99343), PAM_LA2 = float3(0.65281, 0.75752, -0.00026);
float PamG(float u) { return exp(-0.5 * u * u); }
float PamSS(float x) { x = saturate(x); return x * x * (3.0 - 2.0 * x); }
float PamAng(float th, float c, float w) { float d = th - c; d -= 360.0 * floor((d + 180.0) / 360.0); return PamG(d / w); }
float PesArmMusc(float3 p, float tB, float tT, float tF, float fino) {
    float h = 0.0;
    // ---- brazo (humero)
    float3 d = p - PAM_S; float al = dot(d, PAM_A); float3 r = d - al * PAM_A;
    float s = al / PAM_LH, th = degrees(atan2(dot(r, PAM_LA1), dot(r, PAM_AN1)));
    float up = PamSS((s - 0.10) / 0.12) * (1.0 - PamSS((s - 0.98) / 0.06));
    if (up > 0.0) {
        // biceps: al acortarse el vientre sube hacia el hombro y se junta; abajo se afina hacia el tendon, que se marca
        float cb = 0.57 - 0.07 * tB, wb = 0.17 - 0.03 * tB;
        float hb = 4.2 * PamG((s - cb) / wb) * PamAng(th, -6.0, 26.0) - 1.6 * PamG((s - 0.86) / 0.08) * PamAng(th, -6.0, 22.0)
                 + 1.1 * PamG((s - 0.94) / 0.05) * PamAng(th, -8.0, 7.0)
                 - 1.5 * PamG((s - 0.60) / 0.20) * (PamAng(th, -70.0, 8.0) + PamAng(th, 68.0, 8.0));          // surcos biceps / triceps
        hb += fino * (-0.45 * PamG((s - 0.52) / 0.15) * PamAng(th, -6.0, 3.5) - 0.6 * PamG((s - 0.60) / 0.2) * (PamAng(th, -70.0, 3.5) + PamAng(th, 68.0, 3.5)));
        // triceps: cabeza lateral y larga (herradura), el tendon plano abajo
        float ht = 2.2 * PamG((s - 0.38) / 0.14) * PamAng(th, 135.0, 18.0) + 2.0 * PamG((s - 0.45) / 0.17) * PamAng(th, -150.0, 22.0)
                 - 1.3 * PamG((s - 0.72) / 0.12) * PamAng(th, 180.0, 22.0) - 0.8 * PamG((s - 0.40) / 0.05) * PamAng(th, 85.0, 10.0);
        ht += fino * (-0.5 * PamG((s - 0.42) / 0.16) * PamAng(th, 172.0, 4.0));
        h += (tB * hb + tT * ht) * up;
    }
    // ---- antebrazo: braquiorradial, flexores, extensores, tendones de la muneca
    d = p - PAM_E; al = dot(d, PAM_A2); r = d - al * PAM_A2;
    s = al / PAM_LF; th = degrees(atan2(dot(r, PAM_LA2), dot(r, PAM_AN2)));
    float lo = PamSS((s - 0.02) / 0.08) * (1.0 - PamSS((s - 0.80) / 0.12));   // (06/12) se apaga antes de la muneca: la mano no recibe el campo y quedaba un escalon
    if (lo > 0.0) {
        float hf = 2.2 * PamG((s - 0.18) / 0.14) * PamAng(th, 55.0, 22.0) + 2.0 * PamG((s - 0.25) / 0.16) * PamAng(th, -55.0, 26.0)
                 - 0.9 * PamG((s - 0.25) / 0.18) * PamAng(th, 0.0, 8.0) + 1.4 * PamG((s - 0.25) / 0.15) * PamAng(th, 140.0, 25.0)
                 - 0.7 * PamG((s - 0.40) / 0.25) * PamAng(th, -150.0, 8.0)
                 ;
        hf += fino * (-0.4 * PamG((s - 0.3) / 0.2) * (PamAng(th, 28.0, 3.5) + PamAng(th, -25.0, 3.5) + PamAng(th, 100.0, 3.5)));
        h += tF * hf * lo;
    }
    return 1.7e-3 * h;
}
#endif
