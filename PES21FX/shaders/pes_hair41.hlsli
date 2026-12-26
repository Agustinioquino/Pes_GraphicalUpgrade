#ifndef PES_HAIR41_HLSLI
#define PES_HAIR41_HLSLI
// PES21 FX (22/12 q6o44g, Agustin 04:58 local: "ok ahora tratemos pasar todo al juego") LUZ DEL PELO DE LA VISTA PREVIA APROBADA (v36e / v41),
// la misma cuenta que tools/pelo/hebras_modelo/pelo_luz_mov.py (_luz3 y _amb) con sus valores finales, para la pasada propia del pelo (802.x = 2).
// Va junto con el modelo de juego41.py (hair_high con los mismos pelos que se ven en la vista previa):
//   - G del color de vertice = clase del pelo y cuanto cielo le llega entre los demas (0..1, media de 6 direcciones);
//   - UV2 = un punto de hair_parts_bsm con la luminancia que da la melanina de ese pelo;
//   - B = lugar del reflejo de cada pelo (1..60); de el sale tambien cuanto brilla;
//   - |N . T| = ancho real del pelo (pes_hairpx.hlsli).
// Solo funciones, sin texturas ni filas: se prueba suelto contra la vista previa (tools/pelo/medir/probar_hair41.py).

static const float PES_H41_PI = 3.14159265;

// clase: 0 cabeza, 1 nuca y patilla, 2 cejas, 3 pestanas, 4 barba; cielo 0..1
void PesHairClase(float g01, out int cls, out float cielo)
{
  float g = g01 * 255.0;
  if (g > 127.5) { cls = 4; cielo = saturate((g - 140.0) / 115.0); }
  else if (g < 79.5) { cls = 0; cielo = saturate(g / 79.0); }
  else if (g < 111.5) { cls = 1; cielo = saturate((g - 80.0) / 31.0); }
  else if (g < 119.5) { cls = 2; cielo = saturate((g - 112.0) / 7.0); }
  else { cls = 3; cielo = saturate((g - 120.0) / 6.0); }
}

// absorcion de la melanina por radio de fibra, del color guardado (lineal). Los tonos por clase son los de la vista previa (cabeza castano apagado de
// las fotos 2026, barba cobriza, cejas algo mas marrones); k = juego41.py KSA
float3 PesHairSigma41(float3 alb, int cls)
{
  float Y = clamp(2.2 * dot(alb, float3(0.2126, 0.7152, 0.0722)), 1e-4, 0.98);
  float s = log(Y) / 5.88841475; s *= s;
  if (cls == 4) return 4.7 * s * float3(0.365, 1.011, 2.759);
  if (cls == 2) return 2.05 * s * float3(0.599, 1.064, 1.551);
  if (cls == 3) return 1.7 * s * float3(0.610, 1.015, 1.996);
  return 1.9 * s * float3(0.743, 1.037, 1.388);
}

// cuanto brilla cada pelo (en la vista previa, al azar con forma lognormal); sale del numero de hebra, siempre el mismo
float PesHairBrillo41(float nHebra, int cls)
{
  float u = clamp(frac(nHebra * 0.61803399 + 0.37), 0.01, 0.99);
  float z = 4.91 * (pow(u, 0.14) - pow(1.0 - u, 0.14));                  // normal inversa (Tukey)
  if (cls == 0) return 0.8825 * exp(0.5 * z);
  return (cls == 4 ? 0.6 : (cls == 2 ? 0.9 : 1.0)) * exp(0.4 * z);
}

float PesH41G(float B, float th) { return exp(-0.5 * th * th / (B * B)) / (2.5066283 * B); }
float3 PesH41G3(float3 B, float3 th) { return exp(-0.5 * th * th / (B * B)) / (2.5066283 * B); }
float PesH41F(float c) { float m = 1.0 - saturate(c); float m2 = m * m; return 0.04652 + (1.0 - 0.04652) * m2 * m2 * m; }

// luz del sol en un pelo, relativa al color del sol y en las mismas unidades que la piel (difusa = color x sol x coseno).
// n = pelos cruzados hacia el sol (cobertura sumada), vis = sol sin la sombra del propio pelo
float3 PesHairSol41(float3 T, float3 V, float3 L, float3 sa, float jit, float rough, float kspec, float vis, float n)
{
  const float HRK = 1.4, HTRT = 0.6, KTT = 0.46, KABS = 2.7, DB = 0.7;     // v36e, aprobados el 22/12 00:43
  float sL = clamp(dot(T, L), -1.0, 1.0), sV = clamp(dot(T, V), -1.0, 1.0), VoL = dot(V, L);
  float cD = max(cos(0.5 * abs(asin(sV) - asin(sL))), 0.05);
  float cTt = sqrt(clamp(1.0 - (sV / 1.55) * (sV / 1.55), 0.05, 1.0));
  float3 Lp = L - sL * T, Vp = V - sV * T;
  float cPhi = clamp(dot(Lp, Vp) / sqrt(dot(Lp, Lp) * dot(Vp, Vp) + 1e-8), -1.0, 1.0);
  float cH = sqrt(saturate(0.5 + 0.5 * cPhi));
  float r = rough + (jit - 0.5) * 0.05, shf = 0.07 + (jit - 0.5) * 0.02;
  float BR = r * r, BT = 0.5 * r * r, BTR = 2.0 * r * r;
  float ia = 1.0 / (1.19 / cD + 0.36 * cD);
  float hh = saturate(cH * (1.0 + ia * (0.6 - 0.8 * cPhi)));
  float cGt = sqrt(saturate(1.0 - (hh * ia) * (hh * ia))), cGt2 = sqrt(1.0 - 0.25 * ia * ia);
  n = max(n, 0.0);
  float e0 = exp(-n), kAz = 1.0 - e0;
  float fT = PesH41F(cD * sqrt(saturate(1.0 - hh * hh))), fTR = PesH41F(cD * 0.5), fR = PesH41F(sqrt(saturate(0.5 + 0.5 * VoL)));
  float NR = 0.25 * cH, NT = exp(-3.65 * cPhi - 3.98), NTR = exp(17.0 * cPhi - 16.78), xs = sL + sV, cd2 = cD * cD;
  // una fibra entera (tabla de doble_disp.py, ajustes con error < 0.004)
  float3 af = 0.044 + 0.835 * exp(-2.066 * sa), ab = 0.0376 + 0.062 * exp(-3.75 * sa);
  float3 alf = -0.134 + 0.19 * exp(-0.286 * pow(sa, 2.23)), alb = -0.127 + 0.228 * exp(-2.88 * pow(sa, 1.25));
  float3 btb = 0.108 + 0.121 * exp(-1.87 * pow(sa, 1.94));
  float3 bq = (sa - 1.4472) / 1.2454; float3 btf = 0.0521 + 0.0578 * exp(-bq * bq) - 0.0052 * exp(-sa);
  float sf2 = n * dot(btf * btf, 1.0 / 3.0);
  // lo que llega por los huecos (0) y lo que ya cruzo pelos, mas abierto (1)
  float wR = BR * 1.41421356 * max(cH, 0.05);
  float R0 = PesH41G(wR, xs + 2.0 * shf) * NR * fR, R1 = PesH41G(sqrt(wR * wR + sf2), xs + 2.0 * shf) * (NR * (1.0 - kAz) + 0.159 * kAz) * fR;
  float qT = (1.0 - fT) * (1.0 - fT) * KTT, qU = (1.0 - fTR) * (1.0 - fTR) * fTR;
  float T0 = PesH41G(BT, xs - shf) * NT * qT, T1 = PesH41G(sqrt(BT * BT + sf2), xs - shf) * (NT * (1.0 - kAz) + 0.131 * kAz) * qT;
  float U0 = PesH41G(BTR, xs - 4.0 * shf) * NTR * qU, U1 = PesH41G(sqrt(BTR * BTR + sf2), xs - 4.0 * shf) * (NTR * (1.0 - kAz) + 0.120 * kAz) * qU;
  float3 aT = exp(-KABS * sa * (2.0 * cGt / cTt)), aU = exp(-sa * (4.0 * cGt2 / cTt)) * (kspec * HTRT);
  float3 l0 = R0 * kspec * HRK + T0 * aT + U0 * aU;
  float3 l1 = R1 * kspec * HRK + T1 * aT + U1 * aU;
  // lo que vuelve despues de rebotar entre pelos (Zinke 2008): el color del peinado
  float3 af2 = af * af, q1 = max(1.0 - af2, 1e-3), ab3 = ab * ab * ab, q13 = q1 * q1 * q1;
  float3 Ab = ab * af2 / q1 + ab3 * af2 / q13;
  float3 Db = alb * (1.0 - 2.0 * ab * ab / (q1 * q1)) + alf * (2.0 * q1 * q1 + 4.0 * af2 * ab * ab) / q13;
  float3 b2 = btf * btf, bb2 = btb * btb;
  float3 Sb = (1.0 + DB * af2) * (ab * sqrt(2.0 * b2 + bb2) + ab3 * sqrt(2.0 * b2 + 3.0 * bb2)) / (ab + ab3 * (2.0 * btf + 3.0 * btb));
  float3 fb = 2.0 * Ab * PesH41G3(Sb, xs - Db) / (PES_H41_PI * cd2);
  float3 fbs = 2.0 * Ab * PesH41G3(sqrt(Sb * Sb + sf2), xs - Db) / (PES_H41_PI * cd2);
  float Tg = e0 * vis;
  float3 Ts = KTT * max(exp(-n * (1.0 - af)) - e0, 0.0) * vis * exp(-(KABS - 1.0) * 2.0 * sa);
  return PES_H41_PI * (Tg * (l0 + DB * fb) + Ts * (l1 + PES_H41_PI * DB * fbs));
}

// luz de alrededor (cielo, pasto, piel): cuanto devuelve el pelo de la luz de ambiente que recibe la piel de al lado
float3 PesHairCielo41(float3 sa, int cls, float cielo)
{
  float3 af = 0.044 + 0.835 * exp(-2.066 * sa);
  float q = max(cielo, 1e-3);
  float3 s = pow(q, 2.274 - 1.82 * af);                                    // lo que llega cruzando pelos, con su color
  float3 tapa = cls == 0 ? saturate(((float3(-1.756, -1.847, -2.075) * q + float3(2.893, 3.139, 3.555)) * q + float3(-0.209, -0.349, -0.521)) * q + float3(0.033, 0.029, 0.034)) : 1.0;
  float k = cls == 0 ? 1.536 : (cls == 4 ? 1.152 : (cls == 2 ? 0.832 : 0.64));   // 1.6 x AMBH / 2.5 (la piel de la vista previa recibe 2.5)
  return (exp(-5.88841475 * sqrt(sa)) + 0.139) * tapa * s * k;             // color de la dispersion entre pelos + reflejo blanco de la cuticula
}
#endif
