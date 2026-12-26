// PES21 FX (22/12, hilo "Mejorar el pelo real de las caras") - MOVIMIENTO DEL PELO EN VIVO: cada hebra es una cadena de tramos que giran.
// Agustin: "el movimiento funciona con poses guardadas y para las poses que no probamos o animaciones nuevas, no es calcula en tiempo real?".
// Se calcula en cada cuadro con lo que hace la cabeza en ese momento; no hay ninguna pose guardada. Son las cuentas de fisica35.py (la vista
// previa aprobada): peso contra el peinado, tiron de la cabeza, aire, rigidez de viga por hebra, mechones que van juntos, eje propio, piel que no
// cede y peinado que vuelve solo. ESTE MISMO ARCHIVO se compila en C++ (tools/pelo/medir/fisica_vivo) y se compara con la vista previa.
// Sin rejilla de contacto entre pelos: comparado en el festejo, la punta cambia 0.2 mm (mediana) y 1.1 mm (p95), y costaba 40 MB.
#ifndef PES_HAIRSIM_HLSLI
#define PES_HAIRSIM_HLSLI
#define HS_M 14
#define HS_J 13
#ifndef HS_LOOP
#define HS_LOOP [loop]
#endif
#include "pes_hairsim_head.hlsli"

static const float3 kHsPiv = float3(0.0, 1.62, 0.0);
static const float3 kHsG0 = float3(0.0, -9.81, 0.0);     // gravedad en el peinado de reposo (cabeza derecha)
float3 HsRot(HsHead h, float3 a) { return float3(dot(h.r0, a), dot(h.r1, a), dot(h.r2, a)); }
float3 HsRotT(HsHead h, float3 a) { return h.r0 * a.x + h.r1 * a.y + h.r2 * a.z; }
float3 HsToW(HsHead h, float3 a) { return HsRot(h, a - kHsPiv) + kHsPiv + h.p; }
#include "pes_hairsim_rod.hlsli"
float3 HsPerp(float3 v, float3 e) { return v - e * dot(v, e); }
// aire en un punto del mundo: viento parejo + rafaga que entra por un lado + remolino por mechon + aleteo de las puntas con viento fuerte
float3 HsWind(HsEnv E, float3 Xw, float3 phc, float phz, float flf) {
  const float P2 = 6.2831853; float3 d = E.wdir; float t = E.t, tf = E.wturb;
  float g = saturate(0.5 + 0.5 * sin(P2 * 0.23 * t - dot(Xw, d) * 0.8) * sin(P2 * 0.11 * t + 1.3)); g *= g;
  float turb = 0.25 * sin(P2 * 1.9 * tf * t + phc.x) + 0.15 * sin(P2 * 3.7 * tf * t + phc.y);
  float sp = (E.wbase + E.wgust * g) * (1.0 + turb); float3 side = cross(d, float3(0.0, 1.0, 0.0)), up = float3(0.0, 1.0, 0.0);
  float fl = clamp((sp - 4.0) / 8.0, 0.0, 1.5) * 0.16 * sin(P2 * flf * t + (phz * 3.1 + (phc.z - phz)));
  return d * sp + side * (sp * (0.35 * sin(P2 * 1.3 * tf * t + phc.z) + fl)) + up * (sp * (0.25 * sin(P2 * 0.9 * tf * t + phc.y) + 0.6 * fl));
}
// cuanto se mueve la cabeza (g) mas el viento: con la cabeza tranquila el peinado vuelve solo
float HsActivity(HsEnv E) {
  float3 q = float3(0.0, 1.80, 0.03); float3 a = (HsToW(E.h2, q) - HsToW(E.h1, q) * 2.0 + HsToW(E.h0, q)) * (1.0 / (E.dt * E.dt));
  return length(a) / 9.81 + length(HsWind(E, HsToW(E.h1, q), float3(0.0, 0.0, 0.0), 0.0, 8.0)) / 10.0;
}

#ifndef HS_NODE                // entradas: HS_NODE(i) = xyz en reposo + w expuesto al aire, HS_STATE(i) = estado, HS_MEAN(c, j) = giro medio del mechon
#error definir HS_NODE, HS_STATE y HS_MEAN
#endif
void HsStep(HsStrand S, HsEnv E, bool reset) {
  float3 x0[HS_M], X[HS_M], FN[HS_M], e0[HS_M], ec[HS_M], th[HS_M]; float L[HS_M], ss[HS_M], ms[HS_M], ex[HS_M], expo[HS_M];
  float fl = E.flip > 0.5 ? -1.0 : 1.0, sr = E.rev > 0.5 ? -1.0 : 1.0; int n = (int)S.n, J = n - 1, j, k; float idt = 1.0 / E.dt, idt2 = idt * idt;
  HS_LOOP for (k = 0; k < n; k++) { float4 q = HS_NODE(S.first + k); x0[k] = q.xyz; expo[k] = q.w; ms[k] = 0.0; }
  float cum = 0.0; ss[0] = 0.0;
  HS_LOOP for (j = 0; j < J; j++) { float3 d = x0[j + 1] - x0[j]; float l = max(length(d), 1e-6); L[j] = l; e0[j] = d * (1.0 / l); cum += l; ss[j + 1] = cum / S.Lt; ms[j] += 0.5 * l; ms[j + 1] += 0.5 * l; }
  ms[0] = 0.0;
  float3 c = float3(0.0, 0.0, 0.0); X[0] = x0[0];
  HS_LOOP for (j = 0; j < J; j++) {
    HsState q = HS_STATE(S.first + j); if (reset) { q.th = float3(0.0, 0.0, 0.0); q.om = q.th; q.to = q.th; q.ex = 0.0; q.vx = 0.0; HS_STATE(S.first + j) = q; }
    th[j] = q.th; ex[j] = q.ex; c = c + th[j]; ec[j] = HsRod(c, e0[j]); X[j + 1] = X[j] + ec[j] * (L[j] * (1.0 + ex[j])); }
  float3 gL = HsRotT(E.h1, kHsG0);
  HS_LOOP for (k = 0; k < n; k++) {
    HsState q = HS_STATE(S.first + k); float3 Vr = reset ? float3(0.0, 0.0, 0.0) : (X[k] - q.xp) * (idt * fl); q.xp = X[k]; HS_STATE(S.first + k) = q;
    float3 wm = HsToW(E.h0, x0[k]), wc = HsToW(E.h1, x0[k]), wp = HsToW(E.h2, x0[k]);
    float3 aL = HsRotT(E.h1, (wp - wc * 2.0 + wm) * idt2), vL = HsRotT(E.h1, (wp - wm) * (0.5 * idt));
    float3 air = (HsRotT(E.h1, HsWind(E, wc, S.phc, S.phz, S.flf)) - vL * sr - Vr) * expo[k]; float3 T = ec[min(k, J - 1)]; air = air - T * (0.75 * dot(air, T));   // solo el aire de costado
    FN[k] = (gL - aL + air * (S.kws * (0.6 + 0.25 * length(air)) * ss[k])) * ms[k]; }
  // cuanto se hundio o se alejo la punta del peinado
  float3 dt3 = X[J] - x0[J]; float3 n0 = normalize(x0[0] - float3(0.0, 1.72, 0.06)); float u = dot(dt3, S.nt);
  float kin = 1.0 + 2.0 * saturate(-u / 0.0015) * S.near + 2.0 * saturate(-dot(dt3, n0) / 0.003) * S.pa;
  float dn = length(dt3) / max(0.35 * S.Lt, 1e-3); float kfac = 5.0 * clamp((-u - 0.0015) / 0.002, 0.0, 4.0) * S.near + min(dn * dn, 9.0);
  float3 A = float3(0.0, 0.0, 0.0), B = A, A0 = A; float mc = 0.0;
  HS_LOOP for (j = J - 1; j >= 0; j--) {        // de la punta a la raiz: momento de todo lo que cuelga, menos el que el peinado ya aguanta
    A = A + cross(X[j + 1], FN[j + 1]); B = B + FN[j + 1]; A0 = A0 + cross(x0[j + 1], kHsG0) * ms[j + 1]; mc += ms[j + 1];
    float3 M = HsPerp(A - cross(X[j], B) - (A0 - cross(x0[j], kHsG0 * mc)), e0[j]); float sj = ss[j];
    HsState q = HS_STATE(S.first + j); q.om = q.om * fl; q.vx = q.vx * fl;                    // al cambiar de sentido el pelo desanda lo que hizo
    // estiramiento de la onda (hasta 4 %)
    float cj = 0.04 * ss[j + 1] * ss[j + 1] * S.lenF + 1e-4, wa2 = 9.81 / (cj * max(L[j], 1e-4));
    q.vx = (q.vx + E.dt * (dot(B - kHsG0 * mc, ec[j]) / max(mc, 1e-9) / max(L[j], 1e-4) - wa2 * q.ex)) / (1.0 + 2.0 * sqrt(wa2) * E.dt + wa2 * E.dt * E.dt); q.ex = clamp(q.ex + E.dt * q.vx, -0.02, 0.04);
    // rigidez de viga de esta articulacion y su ritmo
    float ell = max(0.5 * (L[j] + (j + 1 < J ? L[j + 1] : 0.0)), 1e-4), tp = 1.0 - 0.35 * saturate((sj - 0.5) / 0.5), tp2 = tp * tp;
    float kb = S.ei / ell * (1.0 + 1.5 * (1.0 - sj) * (1.0 - sj)) * tp2 * tp2, wj = max(S.w1 * (1.0 - 0.25 * sj), 1.0), W2 = wj * wj;
    float kpi = W2 * kfac, w2 = W2 * kin / 1.5 + kpi, w = sqrt(w2), z = max(S.zw / w, 0.1) * E.zk, wa = w2 * 2.25;
    float3 ax = normalize(HsPerp(S.axis, e0[j]) + float3(1e-7, 0.0, 0.0));
    float3 rh = q.om + (M * (W2 / kb) - (th[j] - HS_MEAN(S.cid, j)) * (W2 * S.kc * pow(max(1.0 - sj, 0.0), 1.5)) - th[j] * w2 + q.to * (w2 - kpi)) * E.dt;
    float ra = dot(rh, ax) - E.dt * (wa - w2) * dot(th[j] - q.to, ax), d1 = 1.0 + 2.0 * z * w * E.dt + w2 * E.dt * E.dt, d2 = 1.0 + 2.0 * z * w * E.dt + wa * E.dt * E.dt;
    q.om = rh * (1.0 / d1) + ax * (ra / d2 - dot(rh, ax) / d1); q.th = HsPerp(th[j] + q.om * E.dt, e0[j]); q.om = HsPerp(q.om, e0[j]);
    if (E.mem > 0.5) {                          // el peinado se corre un poco si lo empujan mucho y vuelve solo con la cabeza tranquila
      float ov = saturate(length(q.th - q.to) / S.ydeg - 1.0); q.to = q.to + (q.th - q.to) * (ov * min(2.0 * E.dt, 1.0));
      float rate = E.calm / ((1.0 + 0.8 * sj) * S.rndr) + (1.0 - E.calm) / S.trec; q.to = q.to * (1.0 - min(E.dt * rate, 1.0)); }
    HS_STATE(S.first + j) = q; }
}
#endif
