// PES21 FX (12/12 tc7k1c) - RELIEVE FINO FUERA DE LA LUZ DIFUSA DE LA PIEL (Agustin: "falla en el blur ... en los detalles";
// medido en su prueba tema_sss 12/12: la vista "luz difusa sin texturas" tiene rayas de 2-3 mm del micro normal de poros (fila 94):
// piel de lija gris; sin el mod la piel se ve mas blanda y calida).
// Por que pasa: la cara escribe UN normal en el G-buffer (forma + arrugas + poros) y la luz difusa del sol lo usa entero. En la piel
// real la luz que se ve difusa entra, viaja por dentro y sale a milimetros: el relieve de menos de ~2 mm casi no se ve en la luz
// difusa (se ve en el brillo). La pasada de dispersion en pantalla (pes_sss_real, perfil medido de d'Eon) borra ese relieve solo en el
// rojo: en verde y azul el perfil medido es de 0.1-0.4 mm y las rayas quedan grises.
// Metodo (Penner 2011, piel pre-integrada con normales difusas por canal; el mismo criterio que el perfil de Burley de UE5 en la
// difusa): aca la difusa usa un normal suavizado en pantalla a ~2 mm de piel (cruz de 4 vecinos del G-buffer, solo piel y sin saltos
// de profundidad), mezclado por canal: cuanto mas lejos viaja ese color por dentro, mas suave. El brillo sigue con el normal entero.
// Solo de cerca (donde el relieve se resuelve; de lejos el mip ya lo promedia). La forma de la cara y las arrugas grandes no cambian.
// Fila 622 (vacia = prendida): x fuerza (0 = 1), y radio en mm de piel (0 = 2), w on. Necesita g_NormalTexture (t0),
// g_SpecularTexture y g_DepthTexture (t2) declaradas antes de incluir.
#ifndef PES_SKINDIFFN_HLSLI
#define PES_SKINDIFFN_HLSLI

bool PesDiffNOn() { float4 Q = IniParams.Load(int2(622, 0)); return all(Q == 0.0) || Q.w > 0.5; }

// normal del G-buffer (octaedro 10+10+2 bits, el mismo decodificado que las pasadas del sol) en la convencion de la luz del sol:
// N.L = dot(normalize(pesLDir), PesGbNormal(uv)) (= pesNlEarly)
float3 PesGbNormal(float4 nb) {
  uint3 q = (uint3)(float3(1023, 1023, 3) * nb.xyw);
  uint ex = (q.x << 1) | (q.z >> 1);
  uint ey = (q.y << 1) | (q.z & 1);
  float2 e = float2(ex, ey) * 0.00097703957 - 1;
  float3 n = float3(e.xy, 1 - abs(e.x) - abs(e.y));
  if (n.z < 0) n.xy = (1 - abs(e.yx)) * (e.xy >= 0 ? 1 : -1);
  n = normalize(n); n.z = -n.z;
  return n;
}

// d = la difusa de la piel ya calculada con rawNdotL (por canal); devuelve la misma con el relieve fino quitado por canal.
// near = 0..1 cuanto se resuelve la dispersion en pantalla (pesSsssK); proj / vpW = g_psScene.m_projectionParam y ancho del viewport
// (metros de piel por pixel, la misma cuenta que la pasada del sol); w = ancho pre-integrado
float3 PesSkDiffDetail(float3 d, float2 uv, float rawNl, float3 w, float3 L, float near, float4 proj, float vpW, SamplerState smp) {
  float4 Q = IniParams.Load(int2(622, 0));
  float k = (Q.x > 0.0 ? clamp(Q.x, 0.0, 2.0) : 1.0) * saturate(near);
  if (k <= 0.001) return d;
  float rMM = Q.y > 0.0 ? clamp(Q.y, 0.5, 6.0) : 2.0;
  uint gW = 0, gH = 0; g_NormalTexture.GetDimensions(gW, gH);
  if (gW == 0) return d;
  float2 tx = 1.0 / float2(gW, gH);
  float3 n0 = PesGbNormal(g_NormalTexture.SampleLevel(smp, uv, 0));
  float z0 = g_DepthTexture.SampleLevel(smp, uv, 0).x;
  float zM = abs(proj.z / (z0 - proj.w));
  float mpp = max(zM * abs(proj.x) * 2.0 / max(vpW, 1.0), 1e-7);
  float rPx = clamp(rMM * 0.001 / mpp, 1.0, 24.0);
  float3 nS = n0; float cnt = 1.0;
  const float2 dir[4] = { float2(1, 0), float2(-1, 0), float2(0, 1), float2(0, -1) };
  [unroll] for (int i = 0; i < 4; i++) {
    float2 u = uv + dir[i] * rPx * tx;
    float tag = g_SpecularTexture.SampleLevel(smp, u, 0).z;
    float zi = g_DepthTexture.SampleLevel(smp, u, 0).x;
    // solo piel (marca 250/255) y la misma superficie (sin salto de profundidad de mas de 0.5 %: borde de la nariz, la oreja, el pelo)
    if (abs(tag - 0.98039) < 0.003 && abs(zi - z0) <= 0.005 * abs(z0) + 1e-6) { nS += PesGbNormal(g_NormalTexture.SampleLevel(smp, u, 0)); cnt += 1.0; }
  }
  if (cnt < 2.5) return d;   // casi sin vecinos de piel (borde): como antes
  nS = normalize(nS);
  float dNl = dot(L, nS) - dot(L, n0);   // lo que el relieve fino cambio en N.L
  // cuanto del relieve fino sale por canal: rojo lo borra tambien la pasada en pantalla (no se duplica), verde y azul viajan menos
  // que el rojo pero mas que el relieve de 2-3 mm que se veia (piel real: 1-3 mm verde, 0.5-1.5 mm azul; Jensen / Donner)
  float3 kc = saturate(k * float3(0.55, 0.75, 0.65));
  float3 nl = rawNl + kc * dNl;
  float3 dN = float3(PESSoftTerm(nl.x, w).x, PESSoftTerm(nl.y, w).y, PESSoftTerm(nl.z, w).z);
  return saturate(dN);
}
#endif
