// PES21 FX (23/12 vcc50i, Agustin: "el calculo de esfuerzo ... deberia considerar por pierna como hace el visor", "tenemos que usar el
// mod con los musculos de ahora") ESFUERZO POR PIERNA Y POR MUSCULO, EN TIEMPO REAL. Es dinamica() del visor
// (tools/fox/piernas/visor_web/index.html) hecha causal: el visor la calcula una vez por animacion mirando para adelante y para atras;
// en el partido solo se conoce lo que ya paso.
//   - carga de cada articulacion: el peso del cuerpo (75 kg, con lo que la cadera frena o acelera) entra por el pie apoyado que esta
//     debajo del cuerpo, mas el peso propio de muslo, pierna y pie al moverse -> momento en cadera, rodilla y tobillo de CADA pierna
//   - cada uno de los 16 musculos toma la parte que le toca (los que cruzan dos articulaciones, de las dos) + lo que hacen con la
//     pierna en el aire (tibial que sostiene la punta, isquios que frenan la canilla, vastos que se preparan antes de pisar)
//   - largo de cada musculo (acortado / estirado) por los angulos de cadera, rodilla y tobillo
//   - carne: 16 masas con resorte (mas duro y con menos recorrido con el musculo tenso) + el golpe de cada pisada
//   - reposo: esfuerzo promedio de ~0.6 s bajo
// El primer cuadro no tiene aceleraciones: sale la carga estatica de la pose (parado, apoyado en una pierna), asi que un jugador que
// entra en pantalla tiene su esfuerzo en el acto, sin esperar ("tienen que funcionar bien con la descarga y carga y ser rapida").
// Lo que el juego no da (solo se miden sk_thigh y sk_leg): el pie va rigido con la pierna y su apoyo sale de la altura del tobillo
// (0.107 m parado; en punta el tobillo sube hasta 6 cm con la bola del pie en el piso); la pelvis se toma derecha.
// Sin Windows ni D3D: lo prueba tools/pruebas/esfuerzo contra el visor con los mismos clips.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstring>

namespace fx { namespace pdin {

constexpr int NM = 16;          // musculos: el orden de tools/fox/piernas/pesos_musculo.py MUSCULOS
constexpr int NPRO = 11;        // capa profunda (index.html proL / proR)
constexpr float G = 9.81f;

// masas del rebote: hueso (0 muslo, 1 pierna), lugar a lo largo 0..1, corrimiento afuera y adelante (m; centros medidos sobre la
// pierna nueva, musculos.json de armar_datos.py), frecuencia propia (Hz), freno, vecinos (index.html MASAS / VECINOS)
struct Masa { int hu; float t, dx, dz, hz, z; int vec[3]; int nv; };
static const Masa kMasa[NM] = {
    { 0, 0.760f, -0.0244f,  0.0049f,  7.6f, 0.30f, { 2, 3, 11 }, 3 },   // 0 vasto interno
    { 0, 0.625f,  0.0407f,  0.0037f,  7.4f, 0.30f, { 2, 4, 15 }, 3 },   // 1 vasto externo
    { 0, 0.541f,  0.0040f,  0.0340f,  7.0f, 0.28f, { 0, 1, 3 }, 3 },    // 2 recto anterior
    { 0, 0.654f, -0.0239f, -0.0037f,  7.4f, 0.30f, { 0, 2, 11 }, 3 },   // 3 sartorio
    { 0, 0.688f,  0.0295f, -0.0455f,  5.6f, 0.23f, { 1, 5, 0 }, 2 },    // 4 biceps femoral
    { 0, 0.690f, -0.0167f, -0.0511f,  5.4f, 0.23f, { 4, 11, 12 }, 3 },  // 5 semitendinoso
    { 1, 0.229f, -0.0046f, -0.0601f,  7.0f, 0.24f, { 7, 8, 0 }, 2 },    // 6 gemelo interno
    { 1, 0.160f,  0.0298f, -0.0632f,  7.4f, 0.25f, { 6, 8, 10 }, 3 },   // 7 gemelo externo
    { 1, 0.457f,  0.0164f, -0.0412f,  9.0f, 0.31f, { 6, 7, 14 }, 3 },   // 8 soleo
    { 1, 0.424f,  0.0263f, -0.0029f, 11.0f, 0.36f, { 10, 13, 0 }, 2 },  // 9 tibial anterior
    { 1, 0.418f,  0.0427f, -0.0278f, 10.5f, 0.36f, { 7, 9, 0 }, 2 },    // 10 peroneos
    { 0, 0.418f, -0.0438f, -0.0153f,  5.0f, 0.22f, { 0, 3, 5 }, 3 },    // 11 aductores
    { 0, 0.924f, -0.0230f, -0.0373f,  7.0f, 0.30f, { 5, 11, 0 }, 2 },   // 12 gracil
    { 1, 0.603f,  0.0308f, -0.0067f, 11.5f, 0.38f, { 9, 10, 0 }, 2 },   // 13 extensor de los dedos
    { 1, 0.838f, -0.0032f, -0.0150f, 11.0f, 0.36f, { 8, 6, 0 }, 2 },    // 14 flexores de los dedos
    { 0, 0.653f,  0.0420f, -0.0199f, 12.0f, 0.40f, { 1, 4, 0 }, 2 } };  // 15 cintilla iliotibial
// cuanto se sacude cada zona (index.html BLANDO) y grupo de la fila 759 (0 cuadriceps, 1 isquios, 2 gemelos, 3 canilla y aductores)
static const float kBlando[NM] = { 1.0f, 0.9f, 0.95f, 0.9f, 1.25f, 1.3f, 1.15f, 1.1f, 0.8f, 0.45f, 0.5f, 1.45f, 1.2f, 0.4f, 0.5f, 0.35f };
static const int kGrupo[NM] = { 0, 0, 0, 3, 1, 1, 2, 2, 2, 3, 3, 3, 3, 3, 2, 0 };
// articulaciones en reposo, lado izquierdo (body.skl; index.html BIND); el derecho con x negativa
static const float kCad[3] = { 0.09f, 0.96f, 0.053f }, kRod[3] = { 0.141f, 0.543f, 0.088f }, kTob[3] = { 0.194f, 0.107f, 0.041f };

// transformacion de la piel de un hueso: p_ahora = R p_reposo + T, por filas (m[0..2] m[3]; m[4..6] m[7]; m[8..10] m[11])
struct M34 { float m[12]; };
inline void Pt3(const M34& M, const float* p, float* o) { for (int r = 0; r < 3; r++) o[r] = M.m[4 * r] * p[0] + M.m[4 * r + 1] * p[1] + M.m[4 * r + 2] * p[2] + M.m[4 * r + 3]; }
inline void Col(const M34& M, int c, float* o) { o[0] = M.m[c]; o[1] = M.m[4 + c]; o[2] = M.m[8 + c]; }
inline float Dot(const float* a, const float* b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
inline void Cross(const float* a, const float* b, float* o) { o[0] = a[1] * b[2] - a[2] * b[1]; o[1] = a[2] * b[0] - a[0] * b[2]; o[2] = a[0] * b[1] - a[1] * b[0]; }
inline float Len(const float* a) { return sqrtf(Dot(a, a)); }
inline float C01(float x) { return x < 0.0f ? 0.0f : x > 1.0f ? 1.0f : x; }
inline float SS(float a, float b, float x) { const float t = C01((x - a) / (b - a)); return t * t * (3.0f - 2.0f * t); }
inline float Ang(const float* a, const float* b) { const float la = Len(a), lb = Len(b); if (la < 1e-9f || lb < 1e-9f) return 0.0f; return acosf(std::clamp(Dot(a, b) / (la * lb), -1.0f, 1.0f)); }
inline float Kf(float h, float tau) { return 1.0f - expf(-h / tau); }
// tiempos de los filtros (s). El visor mira la animacion entera (suaviza 40 ms y adelanta 25); aca solo se conoce el pasado, asi que
// cada filtro es atraso: se dejan en lo minimo que no mete golpes falsos con poses a 60 por segundo. Medido contra el visor con
// tools/pruebas/esfuerzo (55 clips): la tension llega ~60 ms despues que en el visor (que la adelanta 25 ms) y con ese corrimiento
// coincide 0.74 en promedio (0.8 a 0.9 caminando / corriendo); adelantarla con su pendiente lo empeora (probado), no se hace.
#ifndef PDIN_TAU_PT
#define PDIN_TAU_PT 0.014f
#define PDIN_TAU_CAD 0.030f
#define PDIN_TAU_VEL 0.020f
#define PDIN_TAU_ACT 0.015f
#endif
static const float kTauPt = PDIN_TAU_PT, kTauCad = PDIN_TAU_CAD, kTauVel = PDIN_TAU_VEL, kTauAct = PDIN_TAU_ACT;

// punto seguido: lugar, velocidad y aceleracion (dos filtros seguidos: las poses del juego llegan con el escalon de los cuadros de la
// animacion y la segunda diferencia sola da golpes falsos; el visor pasa una campana de 25 ms por los cuadros)
struct Pt { float p[3], v[3], a1[3], a[3]; unsigned char n; };
inline void PtReset(Pt& q) { memset(&q, 0, sizeof q); }
inline void PtStep(Pt& q, const float* y, float h, float tau, bool quiet) {
    if (q.n == 0 || quiet) { memcpy(q.p, y, 12); memset(q.v, 0, 12); if (q.n == 0) { memset(q.a1, 0, 12); memset(q.a, 0, 12); } q.n = 1; return; }
    const float k = Kf(h, tau);
    for (int c = 0; c < 3; c++) {
        const float v = (y[c] - q.p[c]) / h;
        if (q.n >= 2) { const float raw = std::clamp((v - q.v[c]) / h, -150.0f, 150.0f); q.a1[c] += (raw - q.a1[c]) * k; q.a[c] += (q.a1[c] - q.a[c]) * k; }
        q.v[c] = v; q.p[c] = y[c];
    }
    if (q.n < 2) q.n = 2;
}

struct Golpe { float edad, n, dv[3]; int zonaHu; float zonaY; unsigned mask; bool pie, vivo; };
struct Leg {
    Pt seg[5], mp[NM], zo[3];           // peso propio (muslo x2, pierna x2, pie), masas del rebote, zonas que pueden pegar contra el piso
    float cont; bool contOk;            // contacto del pie 0..1 (suavizado)
    float act[NM]; bool actOk;          // activacion de cada musculo
    float aRod, aCad, ap, wR, wC, dA; bool angOk;
    float em; bool emOk;                // esfuerzo promedio (reposo)
    float x[NM][3], xv[NM][3];          // carne: corrimiento y velocidad (espacio del modelo)
    float gx[NM][3], gv[NM][3];         // golpe de la pisada
    float alto[4], altoT[4];            // altura anterior de planta / zonas sobre el piso y tiempo desde su ultimo golpe
    Golpe gol[4];
    bool ok;
};
struct St { Leg leg[2]; Pt cad; float piso; bool pisoOk; float hm, fr[2][NM]; };   // hm = tiempo de juego entre imagenes (suavizado; 0 = recien empieza), fr = freno del rebote
inline void Reset(St& s) { memset(&s, 0, sizeof s); }

struct In {
    bool ok[2];              // pierna medida (muslo y pierna) : 0 izquierda (+X), 1 derecha
    M34 th[2], sh[2];        // piel del muslo (sk_thigh) y de la pierna (sk_leg), espacio del modelo
    float nodeY;             // altura del personaje en el mundo (m): el piso se busca en el mundo
    float aChar[3], vChar[3];// aceleracion y velocidad del personaje llevadas al espacio del modelo (m/s2, m/s)
    float grasa;             // -1 .. +1 (0 = el futbolista de siempre)
    bool sinFreno;           // true = rebote entero tambien con el juego lento (para comparar)
};
struct Out {
    float act[2][NM];        // activacion 0..~1.15 de cada musculo
    float lar[2][NM];        // largo: -1 acortado .. +1 estirado (0 = parado)
    float jig[2][NM][3];     // vaiven de la carne (m, espacio del modelo)
    float jgo[2][NM][3];     // golpe de la pisada (m, espacio del modelo)
    float eje[2][NM][3];     // eje del hueso de cada masa (a lo largo), espacio del modelo
    float ef[2], reposo[2], ap[2];   // esfuerzo de la pierna 0..1, reposo 0..1, parte del peso del cuerpo que carga
    float fr[2];             // freno del rebote por juego lento, promedio de los 16 (1 = entero, 0 = quieto)
    float cad[2], rod[2], tob[2];    // momentos (Nm): + extender cadera, + extender rodilla, + empujar con la punta
};

// zonas que golpean el piso en caidas y barridas (index.html ZON, tres de las ocho): hueso (0 muslo, 1 pierna), punto en reposo
static const struct { int hu; float p[3]; } kZona[3] = { { 1, { 0.141f, 0.515f, 0.140f } }, { 0, { 0.195f, 0.755f, 0.055f } }, { 0, { 0.105f, 0.860f, -0.075f } } };

// Un paso. h = tiempo desde la medida anterior del esqueleto (s). rev = repeticion para atras o cuadro a mano: se toma la pose sin
// aceleraciones ni golpes y la carne se apaga suave (la animacion al reves no es fisica).
inline void Step(St& s, const In& in, float h, bool rev, Out& o) {
    memset(&o, 0, sizeof o);
    h = std::clamp(h, 1.0f / 480.0f, 0.25f);   // (24/12) antes 0.1: con menos de 10 imagenes por segundo se perdia tiempo y la velocidad salia mas alta que la real
    // (24/12, Agustin: "veo que las piernas se mueven pero a saltos") la carne oscila de 5 a 20 veces por segundo; con 6 a 15 imagenes por segundo
    // entre una y otra pasa medio ciclo o mas y el rebote se ve como un salto. Segun cuantos ciclos de CADA musculo entran en una imagen: entero
    // hasta 0.20, nada desde 0.45. h es tiempo del juego: en camara lenta entra poco tiempo por imagen y el rebote queda entero
    const bool fr0 = s.hm <= 0.0f; const float kfr = fr0 ? 1.0f : Kf(h, 0.3f); s.hm += (h - s.hm) * kfr;
    const float gr = std::clamp(in.grasa, -1.0f, 1.0f);
    float jC[2][3], jR[2][3], jT[2][3], fw[2][3], eM[2][3], eP[2][3], vM[2][3], vP[2][3];
    // corte de animacion: una articulacion a mas de 15 m/s
    for (int sd = 0; sd < 2; sd++) {
        Leg& L = s.leg[sd];
        if (!in.ok[sd]) { if (L.ok) memset(&L, 0, sizeof L); continue; }
        const float x_ = sd == 0 ? 1.0f : -1.0f;
        const float pc[3] = { x_ * kCad[0], kCad[1], kCad[2] }, pr[3] = { x_ * kRod[0], kRod[1], kRod[2] }, pt[3] = { x_ * kTob[0], kTob[1], kTob[2] };
        Pt3(in.th[sd], pc, jC[sd]); Pt3(in.th[sd], pr, jR[sd]); Pt3(in.sh[sd], pt, jT[sd]);
        Col(in.th[sd], 0, eM[sd]); Col(in.sh[sd], 0, eP[sd]); Col(in.th[sd], 1, vM[sd]); Col(in.sh[sd], 1, vP[sd]);
        Col(in.sh[sd], 2, fw[sd]); fw[sd][1] = 0.0f; { const float n = Len(fw[sd]); if (n > 0.2f) { fw[sd][0] /= n; fw[sd][2] /= n; } else { fw[sd][0] = 0.0f; fw[sd][2] = 1.0f; } }
        bool cut = false;
        if (L.ok && L.mp[0].n) { float y[3]; const Masa& m = kMasa[8]; const float q[3] = { x_ * (kRod[0] + m.t * (kTob[0] - kRod[0]) + m.dx), kRod[1] + m.t * (kTob[1] - kRod[1]), kRod[2] + m.t * (kTob[2] - kRod[2]) + m.dz };
            Pt3(in.sh[sd], q, y); float d2 = 0.0f; for (int c = 0; c < 3; c++) d2 += (y[c] - L.mp[8].p[c]) * (y[c] - L.mp[8].p[c]); cut = d2 > (15.0f * h) * (15.0f * h); }
        if (cut) { const bool aOk = L.actOk; float a[NM]; memcpy(a, L.act, sizeof a); memset(&L, 0, sizeof L); L.actOk = aOk; memcpy(L.act, a, sizeof a); }
        const bool quiet = rev;
        // puntos seguidos
        const float w5[5][2] = { { 0.0f, 0.20f }, { 0.0f, 0.68f }, { 1.0f, 0.18f }, { 1.0f, 0.70f }, { 2.0f, 0.0f } };
        for (int i = 0; i < 5; i++) { float q[3], y[3];
            if (i < 4) { const float* a = w5[i][0] > 0.5f ? kRod : kCad; const float* b = w5[i][0] > 0.5f ? kTob : kRod; const float t = w5[i][1];
                q[0] = x_ * (a[0] + t * (b[0] - a[0])); q[1] = a[1] + t * (b[1] - a[1]); q[2] = a[2] + t * (b[2] - a[2]); Pt3(w5[i][0] > 0.5f ? in.sh[sd] : in.th[sd], q, y); }
            else { q[0] = x_ * 0.20f; q[1] = 0.05f; q[2] = 0.08f; Pt3(in.sh[sd], q, y); }   // el pie va con la pierna
            PtStep(L.seg[i], y, h, kTauPt, quiet); }
        for (int k = 0; k < NM; k++) { const Masa& m = kMasa[k]; const float* a = m.hu ? kRod : kCad; const float* b = m.hu ? kTob : kRod;
            const float q[3] = { x_ * (a[0] + m.t * (b[0] - a[0]) + m.dx), a[1] + m.t * (b[1] - a[1]), a[2] + m.t * (b[2] - a[2]) + m.dz }; float y[3];
            Pt3(m.hu ? in.sh[sd] : in.th[sd], q, y); PtStep(L.mp[k], y, h, kTauPt, quiet); }
        for (int z = 0; z < 3; z++) { const float q[3] = { x_ * kZona[z].p[0], kZona[z].p[1], kZona[z].p[2] }; float y[3]; Pt3(kZona[z].hu ? in.sh[sd] : in.th[sd], q, y); PtStep(L.zo[z], y, h, kTauPt, quiet); }
        L.ok = true;
    }
    if (!in.ok[0] && !in.ok[1]) { s.pisoOk = false; PtReset(s.cad); return; }
    // cadera (medio de las dos; con una sola pierna, la suya llevada al medio)
    float cad[3];
    if (in.ok[0] && in.ok[1]) for (int c = 0; c < 3; c++) cad[c] = 0.5f * (jC[0][c] + jC[1][c]);
    else { const int sd = in.ok[0] ? 0 : 1; memcpy(cad, jC[sd], 12); cad[0] -= (sd == 0 ? 1.0f : -1.0f) * kCad[0]; }
    PtStep(s.cad, cad, h, kTauCad, rev);
    float cA[3]; for (int c = 0; c < 3; c++) cA[c] = s.cad.a[c] + in.aChar[c];
    // piso (en el mundo): la planta mas baja; sube despacio (saltos) y baja enseguida
    float lo = 1e9f; for (int sd = 0; sd < 2; sd++) if (in.ok[sd]) lo = (std::min)(lo, in.nodeY + jT[sd][1] - kTob[1]);
    s.piso = s.pisoOk ? (std::min)(lo, s.piso + 0.05f * h) : lo; s.pisoOk = true;
    // contacto de cada pie: altura de la planta; con el tobillo atras de la cadera el pie esta en punta (la bola sigue en el piso)
    float planta[2] = { 1.0f, 1.0f }, punta[2] = { 0.0f, 0.0f }, craw[2] = { 0.0f, 0.0f }, dh[2] = { 1.0f, 1.0f };
    for (int sd = 0; sd < 2; sd++) { if (!in.ok[sd]) continue; Leg& L = s.leg[sd];
        const float alt = in.nodeY + jT[sd][1] - kTob[1] - s.piso;
        const float atras = SS(0.0f, 0.22f, -((jT[sd][0] - cad[0]) * fw[sd][0] + (jT[sd][2] - cad[2]) * fw[sd][2]));
        punta[sd] = atras * SS(0.0f, 0.05f, alt);
        planta[sd] = (std::max)(0.0f, alt - 0.062f * atras);
        craw[sd] = 1.0f - SS(0.015f, 0.055f, planta[sd]);
        if (!L.contOk || rev) { L.cont = craw[sd]; L.contOk = true; } else L.cont += (craw[sd] - L.cont) * Kf(h, 0.021f);
        const float fx = jT[sd][0] + 0.034f * fw[sd][0] - cad[0], fz = jT[sd][2] + 0.034f * fw[sd][2] - cad[2]; dh[sd] = sqrtf(fx * fx + fz * fz); }
    for (int sd = 0; sd < 2; sd++) {
        if (!in.ok[sd]) continue;
        Leg& L = s.leg[sd]; const int ot = 1 - sd; const float x_ = sd == 0 ? 1.0f : -1.0f;
        const float cS = L.cont, cO = in.ok[ot] ? s.leg[ot].cont : 0.0f;
        const float ws = cS / (0.03f + dh[sd]), wo = in.ok[ot] ? cO / (0.03f + dh[ot]) : 0.0f, ct = (std::min)(1.0f, (cS + cO) / 0.6f);
        const float cs = ws + wo > 1e-6f ? ct * ws / (ws + wo) : 0.0f;
        const float alto = 0.35f + 0.65f * SS(0.40f, 0.70f, in.nodeY + jC[sd][1] - s.piso);   // caido: el piso sostiene el cuerpo, no la pierna
        const float Fy = 75.0f * std::clamp(G + cA[1], 0.0f, 3.2f * G) * cs * alto;
        const float F[3] = { std::clamp(75.0f * cA[0] * cs, -0.6f * Fy, 0.6f * Fy), Fy, std::clamp(75.0f * cA[2] * cs, -0.6f * Fy, 0.6f * Fy) };
        const float kp = 0.50f + 0.45f * punta[sd];
        const float cop[3] = { jT[sd][0] + (-0.056f + kp * 0.180f) * fw[sd][0], jT[sd][1] - 0.092f, jT[sd][2] + (-0.056f + kp * 0.180f) * fw[sd][2] };
        const float ap = Fy / (75.0f * G);
        static const float kM[5] = { 3.75f, 3.75f, 1.7f, 1.7f, 1.1f }; static const int kSeg[5] = { 0, 0, 1, 1, 2 };
        auto mom = [&](const float* j, int seg, const float* e, float* Mo) {
            float M[3] = { 0, 0, 0 };
            for (int i = 0; i < 5; i++) { if (kSeg[i] < seg) continue; const Pt& w = L.seg[i];
                const float r[3] = { w.p[0] - j[0], w.p[1] - j[1], w.p[2] - j[2] }, f[3] = { kM[i] * (w.a[0] + in.aChar[0]), kM[i] * (w.a[1] + in.aChar[1] + G), kM[i] * (w.a[2] + in.aChar[2]) };
                float k[3]; Cross(r, f, k); for (int c = 0; c < 3; c++) M[c] += k[c]; }
            { const float r[3] = { cop[0] - j[0], cop[1] - j[1], cop[2] - j[2] }; float k[3]; Cross(r, F, k); for (int c = 0; c < 3; c++) M[c] -= k[c]; }
            if (Mo) memcpy(Mo, M, 12);
            const float n = Len(e); return n > 1e-6f ? Dot(M, e) / n : 0.0f; };
        float MC[3];
        const float mcad = mom(jC[sd], 0, eM[sd], MC), mrod = -mom(jR[sd], 1, eP[sd], nullptr), mtob = mom(jT[sd], 2, eP[sd], nullptr), aduc = -x_ * MC[2];
        // angulos
        const float u[3] = { jR[sd][0] - jC[sd][0], jR[sd][1] - jC[sd][1], jR[sd][2] - jC[sd][2] }, v[3] = { jT[sd][0] - jR[sd][0], jT[sd][1] - jR[sd][1], jT[sd][2] - jR[sd][2] };
        const float u0[3] = { kRod[0] - kCad[0], kRod[1] - kCad[1], kRod[2] - kCad[2] }, v0[3] = { kTob[0] - kRod[0], kTob[1] - kRod[1], kTob[2] - kRod[2] };
        const float th0 = atan2f(u0[2], -u0[1]), tk0 = Ang(u0, v0);
        const float uv = Ang(u, v), dob = (std::min)(1.0f, uv / (3.14159265f * 0.66f));
        const float ul = (std::max)(Len(u), 1e-6f), aCad = atan2f(u[2] / ul, -u[1] / ul) - th0, aRod = (std::max)(0.0f, uv - tk0), aTob = -0.5f * punta[sd] * L.cont;
        if (!L.angOk || rev) { L.aRod = aRod; L.aCad = aCad; L.ap = ap; L.wR = L.wC = L.dA = 0.0f; L.angOk = true; }
        else { const float k = Kf(h, kTauVel);
            L.wR += ((aRod - L.aRod) / h - L.wR) * k; L.wC += ((aCad - L.aCad) / h - L.wC) * k; L.dA += ((ap - L.ap) / h - L.dA) * k; L.aRod = aRod; L.aCad = aCad; L.ap = ap; }
        // reparto por musculo (parte del maximo de un futbolista: rodilla 230 Nm, doblarla 120, cadera 220 / 170, tobillo 110 / 40)
        auto p = [](float x) { return (std::max)(0.0f, x); };
        const float kE = p(mrod) / 230.0f, kF = p(-mrod) / 120.0f, hE = (std::min)(1.6f, p(mcad) / 220.0f), hF = (std::min)(1.6f, p(-mcad) / 170.0f), pf = p(mtob) / 110.0f, df = p(-mtob) / 40.0f,
            ad = p(aduc) / 130.0f, d = dob, a = ap, a1 = (std::min)(1.0f, a), tono = 0.05f * a1;
        float q[NM] = { kE * (1.0f + 0.25f * (1.0f - d)), kE * 0.95f, 0.62f * kE + 0.65f * hF, 0.45f * hF + 0.35f * kF + 0.10f * kE, 0.75f * kF + 0.55f * hE + 0.12f * kE, 0.80f * kF + 0.45f * hE + 0.10f * kE,
            pf * (1.10f - 0.45f * d) + 0.22f * kF, pf * (0.90f - 0.35f * d) + 0.18f * kF, pf * (0.75f + 0.40f * d), 0.9f * df + 0.10f * (1.0f - a1) + 0.05f * kE, 0.65f * pf + 0.18f * a1 - 0.1f * (1.0f - d), 0.8f * ad + 0.35f * hF + 0.25f * hE,
            0.70f * ad + 0.35f * kF + 0.15f * hF, 0.75f * df + 0.12f * (1.0f - a1), 0.55f * pf + 0.10f * a1, 0.45f * kE + 0.6f * p(-aduc) / 130.0f + 0.15f * a1 };
        // lo que los musculos hacen con la pierna en el aire (index.html, comparado con la marcha y la carrera reales)
        { const float sw = 1.0f - C01(a / 0.15f), extK = C01(-L.wR / 9.0f), cerca = C01((1.05f - aRod) / 0.7f), freno = sw * extK * cerca, carga = C01(L.dA * 0.10f) * (a < 0.9f ? 1.0f : 0.0f), fxC = sw * C01(L.wC / 7.0f);
          q[9] += 0.18f * sw + 0.45f * carga; q[13] += 0.16f * sw + 0.28f * carga; q[4] += 0.70f * freno; q[5] += 0.70f * freno; q[12] += 0.20f * freno;
          q[0] += 0.22f * freno + 0.42f * carga; q[1] += 0.22f * freno + 0.42f * carga; q[6] += 0.25f * freno; q[7] += 0.25f * freno; q[15] += 0.35f * carga;
          q[2] += 0.42f * fxC; q[3] += 0.30f * fxC; q[11] += 0.22f * fxC; }
        const float ka = Kf(h, kTauAct);
        for (int k = 0; k < NM; k++) { const float uu = p(q[k]) + tono, vv = uu * uu / (uu + 0.25f), r = 1.15f * (1.0f - expf(-1.5f * vv));
            if (!L.actOk) L.act[k] = r; else L.act[k] += (r - L.act[k]) * ka; o.act[sd][k] = L.act[k]; }
        L.actOk = true;
        { const float k = aRod, hh = aCad, dd = std::clamp(aTob, -0.7f, 0.6f);
          const float e[NM] = { k / 2.2f, k / 2.2f, (0.040f * k - 0.035f * hh) / 0.075f, (-0.040f * hh - 0.020f * k) / 0.06f, (0.060f * hh - 0.035f * k) / 0.065f, (0.062f * hh - 0.038f * k) / 0.065f, (0.045f * dd - 0.020f * k) / 0.030f, (0.045f * dd - 0.020f * k) / 0.030f,
              dd / 0.45f, -dd / 0.45f, dd / 0.6f, -0.25f * hh, -k / 2.4f, -dd / 0.45f, dd / 0.5f, 0.0f };
          for (int m = 0; m < NM; m++) o.lar[sd][m] = std::clamp(e[m], -1.0f, 1.0f); }
        // esfuerzo de la pierna (los 4 musculos que mas trabajan) y reposo
        { float t[NM]; memcpy(t, L.act, sizeof t); std::partial_sort(t, t + 4, t + NM, [](float x, float y) { return x > y; });
          const float ef = (std::min)(1.0f, (t[0] + t[1] + t[2] + t[3]) / 4.0f);
          if (!L.emOk) { L.em = ef; L.emOk = true; } else L.em += (ef - L.em) * Kf(h, 0.6f);
          o.ef[sd] = ef; o.reposo[sd] = 1.0f - C01((L.em - 0.12f) / 0.20f); }
        o.ap[sd] = ap; o.cad[sd] = mcad; o.rod[sd] = mrod; o.tob[sd] = mtob;
        // golpes contra el piso: la planta (o una zona en las caidas) cruza los 3 cm bajando y pierde velocidad hacia abajo
        for (int z = 0; z < 4; z++) {
            const float al = z == 0 ? planta[sd] : in.nodeY + L.zo[z - 1].p[1] - s.piso - 0.03f;
            const Pt& q_ = z == 0 ? L.seg[4] : L.zo[z - 1];
            L.altoT[z] += h;
            if (!rev && q_.n >= 2 && L.alto[z] > 0.030f && al <= 0.030f && L.altoT[z] > 0.14f) {
                float dv[3] = { 0.5f * (q_.v[0] + in.vChar[0]), q_.v[1] + in.vChar[1], 0.5f * (q_.v[2] + in.vChar[2]) };
                if (dv[1] <= -0.20f) { const float n = Len(dv), kk = (std::min)(1.0f, 3.5f / n);
                    int at = 0; for (int i = 1; i < 4; i++) if (!L.gol[i].vivo || (L.gol[at].vivo && L.gol[i].edad > L.gol[at].edad)) at = i;
                    if (!L.gol[0].vivo) at = 0;
                    Golpe& g = L.gol[at]; g.vivo = true; g.edad = 0.0f; g.n = n * kk; for (int c = 0; c < 3; c++) g.dv[c] = dv[c] * kk; g.pie = z == 0; g.mask = 0;
                    if (z) { g.zonaHu = kZona[z - 1].hu; g.zonaY = kZona[z - 1].p[1]; }
                    L.altoT[z] = 0.0f; } }
            L.alto[z] = al; }
        // carne: 16 masas con resorte (pasos de 1/480 s como el visor) + el resorte del golpe
        const int n = (std::min)(120, (std::max)(1, (int)ceilf(h * 480.0f))); const float hs = h / (float)n;
        if (rev) { const float kd = expf(-h / 0.12f); for (int k = 0; k < NM; k++) for (int c = 0; c < 3; c++) { L.x[k][c] *= kd; L.xv[k][c] *= kd; L.gx[k][c] *= kd; L.gv[k][c] *= kd; } for (auto& g : L.gol) g.vivo = false; }
        else {
            float W[NM], zt[NM], A[NM][3], fg[NM][3];
            for (int k = 0; k < NM; k++) { const Masa& m = kMasa[k]; const float* ax = m.hu ? vP[sd] : vM[sd];
                W[k] = 6.2831853f * m.hz * (1.0f - 0.25f * gr) * (1.0f + 0.8f * (std::min)(1.0f, L.act[k]) + 0.35f * (std::max)(0.0f, o.lar[sd][k])); zt[k] = m.z * 0.78f * (1.0f - 0.2f * gr);
                for (int c = 0; c < 3; c++) { A[k][c] = std::clamp(L.mp[k].a[c] + in.aChar[c], -160.0f, 160.0f); fg[k][c] = 0.5f * ((c == 1 ? -G : 0.0f) + G * ax[c]); } }
            for (int it = 0; it < n; it++) {
                float xa[NM][3]; memcpy(xa, L.x, sizeof xa);
                for (int k = 0; k < NM; k++) { const Masa& m = kMasa[k];
                    for (int c = 0; c < 3; c++) { float cp = 0.0f; for (int j = 0; j < m.nv; j++) cp += xa[m.vec[j]][c] - xa[k][c];
                        L.xv[k][c] += hs * (-W[k] * W[k] * L.x[k][c] - 2.0f * zt[k] * W[k] * L.xv[k][c] - A[k][c] + fg[k][c] + 0.30f * W[k] * W[k] * cp / (float)m.nv); L.x[k][c] += hs * L.xv[k][c]; } }
            }
            // golpes: cada masa arranca con la velocidad que perdio el hueso, con su retraso (6 ms al tobillo, 30 a 45 ms al muslo)
            for (auto& g : L.gol) { if (!g.vivo) continue; g.edad += h; bool falta = false;
                for (int k = 0; k < NM; k++) { if (g.mask & (1u << k)) continue; const Masa& m = kMasa[k]; const float* a_ = m.hu ? kRod : kCad; const float* b_ = m.hu ? kTob : kRod; const float my = a_[1] + m.t * (b_[1] - a_[1]);
                    float w, ret; if (g.pie) { w = m.hu ? 1.0f : 0.72f; ret = 0.006f + 0.050f * (std::max)(0.0f, my - 0.10f); } else { const float dd = fabsf(my - g.zonaY); w = (m.hu == g.zonaHu ? 1.0f : 0.55f) * expf(-(dd / 0.20f) * (dd / 0.20f)); ret = 0.05f * dd; }
                    if (g.edad < ret) { falta = true; continue; }
                    g.mask |= 1u << k;
                    const float uu[3] = { g.dv[0], g.dv[1] * 1.6f, g.dv[2] }, nn = (std::max)(Len(uu), 1e-6f), f = w * 1.10f * tanhf(g.n / 1.5f);
                    if (f >= 0.03f) for (int c = 0; c < 3; c++) L.gv[k][c] += f * uu[c] / nn; }
                if (!falta) g.vivo = false; }
            for (int k = 0; k < NM; k++) { const float Wg = 6.2831853f * kMasa[k].hz * 0.92f;
                for (int it = 0; it < n; it++) for (int c = 0; c < 3; c++) { L.gv[k][c] += hs * (-Wg * Wg * L.gx[k][c] - 2.0f * 0.15f * Wg * L.gv[k][c]); L.gx[k][c] += hs * L.gv[k][c]; } }
        }
        o.fr[sd] = 0.0f;
        for (int k = 0; k < NM; k++) { const float* ax = kMasa[k].hu ? vP[sd] : vM[sd]; const float a_ = (std::min)(1.0f, L.act[k]), e_ = o.lar[sd][k];
            const float hz = kMasa[k].hz * (1.0f - 0.25f * gr) * (1.0f + 0.8f * a_ + 0.35f * (std::max)(0.0f, e_));   // la misma W del resorte
            s.fr[sd][k] += (1.0f - SS(0.20f, 0.45f, hz * s.hm) - s.fr[sd][k]) * kfr;
            const float fr = in.sinFreno ? 1.0f : s.fr[sd][k]; o.fr[sd] += fr / (float)NM;
            const float al = Dot(L.x[k], ax) * 0.75f, te = (1.0f - 0.50f * a_) * (1.0f + 0.30f * (std::max)(0.0f, -e_) * (1.0f - a_)) * (1.0f - 0.30f * (std::max)(0.0f, e_));
            const float ag = Dot(L.gx[k], ax) * 0.35f, kg = (1.0f - 0.28f * a_) * (0.55f + 0.45f * kBlando[k]) * (std::max)(0.5f, 1.0f + 0.5f * gr);
            for (int c = 0; c < 3; c++) { o.jig[sd][k][c] = (L.x[k][c] - al * ax[c]) * te * kBlando[k] * (std::max)(0.35f, 1.0f + 0.9f * gr) * fr; o.jgo[sd][k][c] = (L.gx[k][c] - ag * ax[c]) * kg * fr; o.eje[sd][k][c] = ax[c]; } }
    }
}

// Lo que el visor hace con la activacion antes de mandarla a la piel (index.html, despues de leerDin): los musculos se acompanan por
// NERVIO, el contrario afloja, la respuesta sube con curva, y el largo del musculo cambia cuanto se marca y donde queda el vientre.
// gan = fila 759 (cuadriceps, isquios, gemelos, canilla y aductores; 1 = como esta). Salidas por pierna:
//   mus[16] empuje de cada musculo, gra[16] corrimiento del vientre, pro[11] capa profunda, grp[5] promedio de cada grupo
//   (cuadriceps, isquios, gemelos, canilla, aductores) y ten[4] tension de los tendones de cada grupo
struct Post { float mus[NM], gra[NM], pro[NPRO], grp[5], ten[4]; };
inline void PostProc(const float* act, const float* lar, const float* gan, float proK, Post& P) {
    float m[NM]; memcpy(m, act, sizeof m);
    auto mx = [&](std::initializer_list<int> g) { float v = -1e9f; for (int j : g) v = (std::max)(v, m[j]); return v; };
    auto piso = [&](std::initializer_list<int> g, float v) { for (int j : g) m[j] = (std::max)(m[j], v); };
    { const float q = mx({ 0, 1, 2 }), h = mx({ 4, 5 }), c = mx({ 6, 7, 8 }), t = mx({ 9, 13 });
      for (int j : { 0, 1, 2 }) m[j] *= 1.0f - 0.25f * (std::min)(1.0f, h); for (int j : { 4, 5 }) m[j] *= 1.0f - 0.25f * (std::min)(1.0f, q);
      for (int j : { 6, 7, 8 }) m[j] *= 1.0f - 0.25f * (std::min)(1.0f, t); for (int j : { 9, 13 }) m[j] *= 1.0f - 0.25f * (std::min)(1.0f, c); }
    piso({ 0, 1, 2 }, 0.5f * mx({ 0, 1, 2 })); piso({ 11, 12 }, 0.5f * mx({ 11, 12 })); piso({ 4, 5 }, 0.5f * mx({ 4, 5 })); piso({ 6, 7, 8, 14 }, 0.5f * mx({ 6, 7, 8, 14 })); piso({ 9, 13 }, 0.5f * mx({ 9, 13 }));
    piso({ 3 }, 0.35f * mx({ 0, 1, 2 })); piso({ 15 }, 0.40f * (std::max)(mx({ 0, 1, 2 }), mx({ 4, 5 })));
    { piso({ 0, 1, 2, 3, 11, 12 }, (std::max)(0.0f, mx({ 0, 1, 2, 3, 11, 12 }) - 0.45f) * 0.30f); const float cs = (std::max)(0.0f, mx({ 4, 5, 6, 7, 8, 14 }) - 0.45f) * 0.30f; piso({ 4, 5, 6, 7, 8, 14, 10 }, cs); }
    for (int k = 0; k < NM; k++) m[k] = 1.45f * powf((std::max)(0.0f, m[k]), 0.8f);
    float act0[NM], pas[NM]; memcpy(act0, m, sizeof m);
    for (int k = 0; k < NM; k++) { const float e = lar[k], a = (std::min)(1.0f, m[k]);
        m[k] = m[k] * (1.0f - 0.40f * e) + (e < 0.0f ? 0.14f * -e : -0.22f * e) * (1.0f - a); P.gra[k] = -0.55f * e; pas[k] = 0.9f * C01((e - 0.30f) / 0.70f); }
    for (int k = 0; k < NM; k++) { const float g = gan[kGrupo[k]]; m[k] = m[k] * g + 0.35f * (g - 1.0f) * (g > 1.0f ? 1.0f : C01((std::max)(0.0f, m[k]) * 4.0f)); }
    { auto c1 = [&](float v) { return std::clamp(v, 0.0f, 1.6f) * proK; }; auto X = [](float a, float b) { return (std::max)(a, b); };
      const float pr[NPRO] = { c1((m[0] + m[1]) / 2.0f), c1(X(m[11], 0.6f * X(m[4], m[5]))), c1(m[5]), c1(0.8f * m[4]), c1(0.6f * X(m[4], m[5])), c1(X(m[8], m[14])), c1(0.8f * X(m[9], m[13])),
          c1(X(m[15], 0.5f * m[2])), c1(X(m[11], 0.6f * m[3])), c1(X(0.8f * X(m[4], m[5]), 0.5f * m[15])), c1(m[10]) };
      memcpy(P.pro, pr, sizeof pr); }
    memcpy(P.mus, m, sizeof m);
    P.grp[0] = (m[0] + m[1] + m[2]) / 3.0f; P.grp[1] = (m[4] + m[5]) / 2.0f; P.grp[2] = (m[6] + m[7] + m[8]) / 3.0f; P.grp[3] = (m[9] + m[10] + m[13]) / 3.0f; P.grp[4] = (m[11] + m[12]) / 2.0f;
    auto tx = [&](std::initializer_list<int> g) { float v = -1e9f; for (int j : g) v = (std::max)(v, (act0[j] + pas[j]) * gan[kGrupo[j]]); return v; };
    P.ten[0] = tx({ 0, 1, 2 }); P.ten[1] = tx({ 4, 5 }); P.ten[2] = tx({ 6, 7, 8 }); P.ten[3] = tx({ 9, 10, 13 });
}

// Vaiven + golpe juntos, con tope blando (index.html rebote()): rebote / golpe = sliders (1 = como el visor). o[3] = corrimiento a lo
// largo del hueso (el shader junta el bulto de ese lado)
inline void Carne(const float* jig, const float* jgo, const float* eje, float rebote, float golpe, float* o) {
    auto tope = [](const float* w, float T, float* r) { const float n = Len(w); if (n < 1e-7f) { r[0] = r[1] = r[2] = 0.0f; return; } const float k = T * tanhf(n / T) / n; for (int c = 0; c < 3; c++) r[c] = w[c] * k; };
    const float g = 0.66f * rebote; float w0[3] = { jig[0] * g, jig[1] * g, jig[2] * g }, w[3], hh[3] = { jgo[0] * golpe, jgo[1] * golpe, jgo[2] * golpe };
    tope(w0, 0.017f, w); const float k = 1.0f - 0.30f * (std::min)(1.0f, Len(hh) / 0.008f);
    float s[3] = { w[0] * k + hh[0], w[1] * k + hh[1], w[2] * k + hh[2] }; tope(s, 0.022f, o); o[3] = Dot(o, eje);
}

} }   // namespace fx::pdin
