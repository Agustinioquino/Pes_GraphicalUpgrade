// PES21 FX (14/12 q6o44g) PELO: HEBRAS REALES A PARTIR DE LAS TARJETAS (fila 640). Agustin: "se podria hacer algo para convertir esos
// pelos en hebras reales respetando las formas tamanos angulos colores, y formas sin consumir toda mi pc" + "centremonos por ahora en
// una sola cabeza por ejemplo la de messi probando en modo editar primero para ver rendimiento".
// El dibujo de las tarjetas de pelo (PS 02f1, VS 2f1af485) se REPITE con este GS (hairtan.cpp): cada triangulo de tarjeta suelta
// pelos de verdad (cintas finas de 2 triangulos que miran a la camara) que:
//  - corren a lo largo de las hebras PINTADAS en la tarjeta (el eje se mide en la textura; z640 lo fuerza) y siguen de un
//    triangulo al siguiente (cada pelo es un numero de carril en la textura: el mismo desde cualquier triangulo)
//  - toman forma, largo y angulo de la tarjeta, y color + recorte de la textura en su linea central (donde no hay pelo pintado
//    no sale ninguno): el PS es el MISMO del juego, asi que material, G-buffer, tramado y velocidad quedan iguales
//  - flotan entre 0.3 y 2 mm sobre la tarjeta, con onda propia: paralaje real, pelos sueltos en el borde y sombra entre ellos
// La tarjeta sigue dibujada debajo (relleno del peinado). COSTO ACOTADO: solo sale con la cabeza cerca (menos de 0.9 mm por pixel),
// la cantidad baja sola al alejarse (un pelo nunca mide menos de 1.6 px de separacion) y hay un tope de 48 pelos por triangulo.
// (14/12 18:5x UTC, Agustin: "lo tengo prendido ahora y no cambia nada") v2: el log decia que el GS corria; las cintas tomaban el MISMO
// color de la tarjeta en el MISMO lugar, a 1 px y a 0.3-2 mm: no se distinguian. Ahora: cada pelo lee la textura corrido a traves
// (toma el tono de un vecino: pelos claros y oscuros sobre la tarjeta), flota 1-4 mm con las puntas paradas (pelos sueltos que rompen
// el borde), normal propia mas distinta (brillo propio) y sale hasta 2.5 mm por pixel (antes 0.9: en Editar quedaba afuera).
// x640 = 2 = PRUEBA EXAGERADA: pelos 3 veces mas anchos y 4 veces mas altos, sin limite de distancia (para ver que salen).
// (14/12 19:0x UTC, Agustin: "asegurate de que el pelo se renderice y respete la luz como suele hacerlo las cejas") v3: los pelos ya
// NO usan el PS del juego (salian con el color y el lugar de la tarjeta: invisibles) sino el MISMO PS de las cejas con hebras
// (pes_brow_ps.hlsl, como las pestanas v3): color propio por pelo (raiz mas oscura, punta mas clara), normal de tubo, brillo en banda
// propio, translucidez y marca de pelo para la luz del sol. El color sale de la textura de la tarjeta con el tinte del material del
// juego (m_materials[3..5], el color de pelo elegido en Editar). La DLL pone profundidad "menor o igual" escribiendo (las tarjetas
// pueden ir con "igual" de una pre-pasada: eso descartaba todos los pelos levantados).
// (14/12 20:1x UTC, video de Agustin con Messi en Editar, "PROBLEMA EN EL PELO": palitos NEGROS rectos sueltos sobre la barba, la
// patilla, las cejas y la mejilla) v4: el pelo cruzaba la tarjeta entera aunque la textura alli fuera transparente (y negra en RGB).
// Ahora cada pelo va en 4 tramos y cada nodo mira el alfa de la textura: solo se dibuja donde hay pelo pintado (alfa >= 0.5), con el
// color de ESE punto (sin corrimiento a un vecino), y se corta donde la textura se vuelve transparente.
// Fila 640: x = 1 prende (fila vacia = apagado), y cantidad (0 = 1), z eje (0 = medir, 1 = a lo largo de v, 2 = a lo largo de u),
// w altura sobre la tarjeta (0 = 1).
cbuffer cVSScene : register(b2)
{
  float4 m_projectionView[4];
  float4 m_projection[4];
  float4 m_view[4];
  float4 m_shadowProjection[4];
  float4 m_shadowProjection2[4];
  float4 m_eyepos;
  float4 m_projectionParam;
  float4 m_viewportSize;
  float4 m_exposure;
  float4 m_fogParam[3];
  float4 m_fogColor;
  float4 m_cameraCenterOffset;
  float4 m_shadowMapResolutions;
}
cbuffer cPSMaterial : register(b4)   // el del PS del pelo del juego (la DLL lo pasa al GS): tinte del color de pelo
{
  float4 m_materials[8];
}
Texture1D<float4> IniParams : register(t120);
Texture2D<float4> g_tex_diffuse : register(t0);
SamplerState g_smp : register(s0);

struct HairV {   // salida del VS 2f1af4854fb6f6ff (en este orden) = entrada del PS 02f1
  float4 pos : SV_Position0;
  float4 col : COLOR0;
  float2 uv : TEXCOORD0;
  float2 ww : TEXCOORD6;
  float4 eye : TEXCOORD1;
  float4 tng : TEXCOORD2;
  float4 btg : TEXCOORD3;
  float4 nrm : TEXCOORD4;
  float4 vel : TEXCOORD5;
};

struct GSOut {   // igual que la entrada de pes_brow_ps.hlsl
  float4 pos : SV_Position;
  float3 nrmV : TEXCOORD0;
  float3 col : TEXCOORD1;
  float3 tw : TEXCOORD2;
  float2 motion : TEXCOORD3;
  float3 viewV : TEXCOORD4;
  float3 col2 : TEXCOORD5;
  float3 tanV : TEXCOORD6;
};
// color del pelo como lo arma el PS 02f1 del juego: textura + tinte del material (superposicion con m_materials[3], x m_materials[5])
float3 HairTint(float3 c) {
  if (m_materials[3].w != 0.0) return c;
  float3 r4 = m_materials[4].xyz + c - c * m_materials[4].xyz;
  float3 k = m_materials[3].xyz;
  float3 o = r4 < 0.5 ? 2.0 * r4 * k : 1.0 - 2.0 * (1.0 - r4) * (1.0 - k);
  return m_materials[5].xyz * o;
}
float4 ProjV(float3 p) {
  float4 h = float4(p, 1);
  return float4(dot(h, m_projection[0]), dot(h, m_projection[1]), dot(h, m_projection[2]), dot(h, m_projection[3]));
}
float3 UnprojV(float4 c) {
  float3 r0 = m_projection[0].xyz, r1 = m_projection[1].xyz, r3 = m_projection[3].xyz;
  float3 b = float3(c.x - m_projection[0].w, c.y - m_projection[1].w, c.w - m_projection[3].w);
  float3 c0 = cross(r1, r3), c1 = cross(r3, r0), c2 = cross(r0, r1);
  float det = dot(r0, c0);
  if (abs(det) < 1e-12) return float3(0, 0, 0);
  return (c0 * b.x + c1 * b.y + c2 * b.z) / det;
}
float Hash1(float n) { return frac(sin(n * 12.9898 + 4.1414) * 43758.5453); }
float AlphaAt(float2 uv, float lod) { return g_tex_diffuse.SampleLevel(g_smp, uv, lod).w; }

HairV Mix(HairV v[3], float3 b)
{
  HairV o;
  o.pos = v[0].pos * b.x + v[1].pos * b.y + v[2].pos * b.z;
  o.col = v[0].col * b.x + v[1].col * b.y + v[2].col * b.z;
  o.uv  = v[0].uv  * b.x + v[1].uv  * b.y + v[2].uv  * b.z;
  o.ww  = v[0].ww  * b.x + v[1].ww  * b.y + v[2].ww  * b.z;
  o.eye = v[0].eye * b.x + v[1].eye * b.y + v[2].eye * b.z;
  o.tng = v[0].tng * b.x + v[1].tng * b.y + v[2].tng * b.z;
  o.btg = v[0].btg * b.x + v[1].btg * b.y + v[2].btg * b.z;
  o.nrm = v[0].nrm * b.x + v[1].nrm * b.y + v[2].nrm * b.z;
  o.vel = v[0].vel * b.x + v[1].vel * b.y + v[2].vel * b.z;
  return o;
}

#define PES_HS_PER 4      // pelos por pasada del GS (hasta 10 vertices cada uno, 24 escalares: 960 de 1024)
#define PES_HS_INST 12    // pasadas por triangulo (48 pelos como mucho)
#define PES_HS_SEG 4      // tramos por pelo: cada nodo mira el alfa y el color de la textura

[instance(PES_HS_INST)]
[maxvertexcount(PES_HS_PER * (PES_HS_SEG + 1) * 2)]
void main(triangle HairV v[3], uint gi : SV_GSInstanceID, inout TriangleStream<GSOut> outS)
{
  float4 P = IniParams.Load(int2(640, 0));
  if (P.x < 0.5) return;
  if (v[0].pos.w < 0.02 || v[1].pos.w < 0.02 || v[2].pos.w < 0.02) return;
  float2 vp = m_viewportSize.x > 16.0 ? m_viewportSize.xy : float2(1920.0, 1080.0);
  float3 Q0 = UnprojV(v[0].pos), Q1 = UnprojV(v[1].pos), Q2 = UnprojV(v[2].pos);
  float3 Qc = (Q0 + Q1 + Q2) / 3.0;
  // milimetros que mide un pixel a la distancia de este triangulo
  float wc = (v[0].pos.w + v[1].pos.w + v[2].pos.w) / 3.0;
  float pxMM = wc * 2.0 / max(abs(m_projection[1].y) * vp.y, 1e-3) * 1000.0;
  const bool dbg = P.x > 1.5;
  if (pxMM > 2.5 && !dbg) return;                            // lejos: quedan solo las tarjetas

  uint tw, th; g_tex_diffuse.GetDimensions(tw, th);
  float2 ts = float2(max(tw, 1u), max(th, 1u));
  float2 uc = (v[0].uv + v[1].uv + v[2].uv) / 3.0;
  // --- eje de las hebras pintadas: el alfa cambia A TRAVES de las hebras ---
  bool alongV;
  if (P.z > 1.5) alongV = false;
  else if (P.z > 0.5) alongV = true;
  else {
    float2 o = 3.0 / ts; float lu = 0.0, lv = 0.0;
    float2 q[4] = { uc, (v[0].uv + uc) * 0.5, (v[1].uv + uc) * 0.5, (v[2].uv + uc) * 0.5 };
    for (int s = 0; s < 4; s++) {
      lu += abs(AlphaAt(q[s] + float2(o.x, 0), 1.0) - AlphaAt(q[s] - float2(o.x, 0), 1.0));
      lv += abs(AlphaAt(q[s] + float2(0, o.y), 1.0) - AlphaAt(q[s] - float2(0, o.y), 1.0));
    }
    alongV = lu >= lv;
  }
  // a = coordenada a traves de las hebras, l = a lo largo (texeles)
  float3 a3 = alongV ? float3(v[0].uv.x, v[1].uv.x, v[2].uv.x) * ts.x : float3(v[0].uv.y, v[1].uv.y, v[2].uv.y) * ts.y;
  float3 l3 = alongV ? float3(v[0].uv.y, v[1].uv.y, v[2].uv.y) * ts.y : float3(v[0].uv.x, v[1].uv.x, v[2].uv.x) * ts.x;
  float D = (a3.y - a3.x) * (l3.z - l3.x) - (a3.z - a3.x) * (l3.y - l3.x);
  if (abs(D) < 1e-6) return;
  float3 dPda = ((Q1 - Q0) * (l3.z - l3.x) - (Q2 - Q0) * (l3.y - l3.x)) / D;      // metros por texel a traves
  float3 dPdl = ((Q2 - Q0) * (a3.y - a3.x) - (Q1 - Q0) * (a3.z - a3.x)) / D;      // metros por texel a lo largo
  float mmA = length(dPda) * 1000.0, mmL = length(dPdl) * 1000.0;
  if (mmA < 1e-5 || mmL < 1e-5) return;

  float dens = P.y > 0.0 ? P.y : 1.0;
  float spMM = max(0.35 / dens, 1.6 * pxMM);                 // separacion entre pelos
  float sp = spMM / mmA;                                     // en texeles
  float aMin = min(a3.x, min(a3.y, a3.z)), aMax = max(a3.x, max(a3.y, a3.z));
  float nAll = (aMax - aMin) / sp;
  const float kMaxN = PES_HS_PER * PES_HS_INST;
  if (nAll > kMaxN) sp *= nAll / kMaxN;
  float k0 = ceil(aMin / sp);
  float widMM = max(0.09, 1.15 * pxMM) * (dbg ? 3.0 : 1.0);
  float liftK = (P.w > 0.0 ? P.w : 1.0) * (dbg ? 4.0 : 1.0);

  // normal de la tarjeta hacia la camara y marco real de la textura sobre la tarjeta (dP/du, dP/dv)
  float3 Ng = normalize(cross(Q1 - Q0, Q2 - Q0));
  if (dot(Ng, Qc) > 0.0) Ng = -Ng;                           // la camara esta en el origen de la vista
  float3 Tu = normalize(alongV ? dPda : dPdl), Bv = normalize(alongV ? dPdl : dPda);
  // movimiento de pantalla (igual que el PS del juego: TEXCOORD5 / TEXCOORD6)
  float2 motion;
  { float4 cp = (v[0].vel + v[1].vel + v[2].vel) / 3.0; float2 ww = (v[0].ww + v[1].ww + v[2].ww) / 3.0;
    float4 q = cp / ww.xxyy; q = q * 0.5 + 0.5; q = q.zwxy * float4(1, -1, 1, -1) + float4(0, 1, 0, 1); motion = q.zw - q.xy; }

  for (int j = 0; j < PES_HS_PER; j++) {
    float k = k0 + (float)(gi * PES_HS_PER + j);
    float hk = Hash1(k), hk2 = Hash1(k + 17.3), hk3 = Hash1(k * 1.37 + 5.1);
    float a = (k + (hk - 0.5) * 0.7) * sp;
    if (a <= aMin || a >= aMax) { if (k * sp > aMax + sp) break; continue; }
    // la linea a = constante corta dos lados del triangulo
    float3 bA = 0, bB = 0; int found = 0;
    {
      float d01 = a3.y - a3.x, d12 = a3.z - a3.y, d20 = a3.x - a3.z;
      if (abs(d01) > 1e-7) { float t = (a - a3.x) / d01; if (t >= 0.0 && t <= 1.0) { bA = float3(1.0 - t, t, 0.0); found = 1; } }
      if (abs(d12) > 1e-7) { float t = (a - a3.y) / d12; if (t >= 0.0 && t <= 1.0) { float3 b = float3(0.0, 1.0 - t, t); if (found == 0) { bA = b; found = 1; } else if (found == 1) { bB = b; found = 2; } } }
      if (found < 2 && abs(d20) > 1e-7) { float t = (a - a3.z) / d20; if (t >= 0.0 && t <= 1.0) { float3 b = float3(t, 0.0, 1.0 - t); if (found == 1) { bB = b; found = 2; } } }
    }
    if (found < 2) continue;
    float lA = dot(l3, bA), lB = dot(l3, bB);
    if (abs(lB - lA) * mmL < 0.05) continue;
    // hay pelo pintado en este carril?
    float2 uvA = v[0].uv * bA.x + v[1].uv * bA.y + v[2].uv * bA.z, uvB = v[0].uv * bB.x + v[1].uv * bB.y + v[2].uv * bB.z;
    if (max(AlphaAt((uvA + uvB) * 0.5, 1.0), max(AlphaAt(uvA, 1.0), AlphaAt(uvB, 1.0))) < 0.3) continue;

    float tone = floor(hk3 * 7.99);
    float vary = 0.82 + 0.36 * hk2;                                  // pelos mas claros y mas oscuros
    float res = saturate((widMM / pxMM) / 1.5);
    float twz = min(res, 0.98) + 2.0 * (tone + 8.0 * 3.0);          // capa 3 (arriba), tono propio
    // nodos a lo largo del pelo: posicion levantada, alfa y color de la textura en ese punto
    float3 pN[PES_HS_SEG + 1]; float aN[PES_HS_SEG + 1]; float3 cN[PES_HS_SEG + 1]; float3 nN[PES_HS_SEG + 1]; float4 hN[PES_HS_SEG + 1];
    [unroll] for (int n = 0; n <= PES_HS_SEG; n++) {
      float f = (float)n / PES_HS_SEG;
      float3 b = lerp(bA, bB, f);
      HairV e = Mix(v, b);
      float4 tx = g_tex_diffuse.SampleLevel(g_smp, e.uv, 0.5);
      aN[n] = tx.w;
      cN[n] = HairTint(tx.xyz) * vary;
      float3 q = Q0 * b.x + Q1 * b.y + Q2 * b.z;
      float ph = lerp(lA, lB, f) * mmL;                         // milimetros a lo largo de la hebra
      float wave = 0.55 + 0.45 * sin(ph * (0.25 + 0.35 * hk2) + hk3 * 6.2832);
      float edge = 1.0 - saturate(AlphaAt(e.uv, 1.5) * 1.6);   // borde del mechon pintado: la punta se para (pelo suelto)
      float lift = (1.0 + 3.0 * hk * hk * wave + 3.0 * edge * hk2) * liftK * 0.001;
      float side = sin(ph * (0.18 + 0.2 * hk3) + hk2 * 6.2832) * 0.25 * spMM * 0.001;
      pN[n] = q + Ng * lift + normalize(dPda) * side;
      nN[n] = normalize(e.nrm.xyz + normalize(dPda) * (hk2 - 0.5) * 1.1 + Ng * edge * 0.4);   // cada pelo mira un poco distinto
      hN[n] = ProjV(pN[n]);
    }
    // raiz = el extremo con mas alfa (t = 0), punta = el otro
    bool aRoot = (aN[0] + aN[1]) >= (aN[PES_HS_SEG] + aN[PES_HS_SEG - 1]);
    GSOut o;
    o.motion = motion;
    [unroll] for (int m = 0; m <= PES_HS_SEG; m++) {
      // un nodo entra si el o un vecino tienen pelo pintado y el tramo hacia el siguiente / anterior tambien (corta en lo transparente)
      bool inN = aN[m] >= 0.5;
      bool nxt = m < PES_HS_SEG && aN[min(m + 1, PES_HS_SEG)] >= 0.5;
      bool prv = m > 0 && aN[max(m - 1, 0)] >= 0.5;
      int m2 = m < PES_HS_SEG ? m + 1 : m - 1;
      int mA = min(m, m2), mB = max(m, m2);
      float2 d = (hN[mB].xy / max(hN[mB].w, 0.02) - hN[mA].xy / max(hN[mA].w, 0.02)) * vp;
      float dl = length(d);
      bool ok = inN && (nxt || prv) && hN[m].w >= 0.02 && dl >= 0.25;
      // (v4b) sin continue ni if anidados alrededor de Append / RestartStrip: fxc daba "flattened side effect"
      [branch] if (ok) {
        float2 perp = float2(-d.y, d.x) / max(dl, 0.25) * (widMM / pxMM) / vp;   // medio ancho en NDC
        float tt = aRoot ? (float)m / PES_HS_SEG : 1.0 - (float)m / PES_HS_SEG;
        float3 cc = cN[m] * lerp(0.9, 1.08, tt);
        o.col = cc; o.col2 = cc;
        o.tanV = normalize(pN[mB] - pN[mA]);
        o.nrmV = dot(nN[m], -pN[m]) < 0.0 ? -nN[m] : nN[m];      // del lado de la camara
        o.viewV = normalize(-pN[m]);
        o.pos = hN[m] + float4(perp * hN[m].w, 0, 0); o.tw = float3(tt, 1.0, twz); outS.Append(o);
        o.pos = hN[m] - float4(perp * hN[m].w, 0, 0); o.tw = float3(tt, -1.0, twz); outS.Append(o);
      } else {
        outS.RestartStrip();
      }
    }
    outS.RestartStrip();
  }
}
