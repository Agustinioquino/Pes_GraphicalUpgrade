// PES21 (08/11) normal map propio de los estampados del kit: numero, nombre, escudo, sponsor y marca.
//
// Como arma el juego las calcomanias (PS 7e64 / a41e / c7ae, el G-buffer de la camiseta):
//  - numero y nombre NO estan en la textura del kit: salen del atlas g_tex_marking (t6) con 4 lecturas
//    (m_materials[3..7] = donde cae cada una en la UV del kit) y se mezclan encima del diffuse.
//    a41e (camiseta sin dorsal) lee en t6 el atlas g_tex_badge (parches de liga / competicion, 2 lecturas).
//  - escudo, sponsor y marca SI estan pintados en la textura del kit; su alfa (g_tex_diffuse.a) es la mascara
//    con la que Konami les saca la trama de tela (pattern 0.85) y les cambia el srm.
//  - la normal de la tela sale solo de g_tex_normal_array (la trama), igual para todo el kit: por eso hoy los
//    estampados se ven pintados sobre la tela, sin canto ni volumen.
//
// Aca se arma un mapa de alturas por estampado, en el espacio de la textura (no de la pantalla: el canto tiene el
// mismo ancho en texeles a cualquier distancia) y se convierte en normal:
//  - vinilo (numero, nombre): meseta lisa con canto redondeado de ~2 texeles, aplana casi toda la trama; si tiene
//    filete de otro color (dos capas de vinilo) el filete marca su propio escalon.
//  - bordado / parche (escudo, marca, parches de liga): canto mas suave, cada zona de color con su propio relieve
//    (las capas del bordado) y, muy de cerca, el hilo en diagonal (puntada satinada). Si el alfa del diffuse cubre
//    una zona grande (sponsor grande, o un kit hecho por la comunidad con alfa en todo) el relieve interior baja
//    solo y queda como estampado plano con canto: nunca se bordea la camiseta entera.
//  - (08/11 b) no todos los escudos son bordados: cada logo se mide en su textura (detalle fino de hilo en todo el
//    logo = bordado: almohadilla, capas, puntadas y sombra al pie; plano por zonas = impreso / termoaplicado: canto
//    fino). El tejido del kit lo empuja (algodon pesado y jacquard -> cosido; poliester liso -> impreso) y en los kits
//    de algodon pesado (retro) numero y nombre son fieltro cosido en vez de vinilo.
// Parametros (fila 38): x38 altura del canto, y38 bordado (relieve interior + hilo), z38 cuanto aplana la trama,
// w38 on/off [Alt+Shift+5]. Apagado lejos (kit chico en pantalla); sin luz del sol (editor) va todo menos el hilo fino.
// Las lecturas van con SampleGrad (gradientes calculados afuera del if) para poder ir dentro del if de w38.

float PesPrLum(float3 c) { return dot(c, float3(0.299, 0.587, 0.114)); }

// (13/12 359zia) texturas propias por kit que carga la DLL (kits_hd.cpp; PES21FX\kits_hd\). Sin archivo el slot llega vacio (0 x 0) y
// todo queda como antes. Normales: RG = normal de tangente (0.5 = plano, +u / +v del kit), B altura (14/12, fila 644), A = cobertura (cuanto tapa la trama).
// Material: R = factor del valor 1 del G-buffer (o2.x), G = factor del valor 2 (o2.y): 0.5 = igual que el juego, 0 = nada, 1 = doble;
// B TIPO DE TELA del estampado (15/12): 0 tela, 0.2 vinilo liso (dorsal), 0.5 parche metalico (parche de campeon: relieve del dibujo
// + brillo), 0.66 termoaplicado con relieve del dibujo (logo de la marca; = el valor que ya traian los detalles del 14/12), 1 bordado
// (escudo: hilos en satin; = el valor del 14/12). A = cuanto se aplica.
Texture2D<float4> pesKitEscudo  : register(t40);   // normal del escudo (UV del kit)
Texture2D<float4> pesKitDetalle : register(t41);   // normal de sponsor, marca, costuras y ribetes (UV del kit)
Texture2D<float4> pesKitMat     : register(t42);   // material del kit (UV del kit)
Texture2D<float4> pesDorsalNrm  : register(t43);   // normal del dorsal (UV del atlas de numeros / nombre, o de parches en a41e)
Texture2D<float4> pesDorsalMat  : register(t44);   // material del dorsal (UV del atlas)
#include "pes_kithd.hlsli"   // (13/12) kit en 4K solo cerca (t45 / t46, fila 634) y pesKitNear
static bool pesHdKitN = false, pesHdAtlN = false;   // hay normal propia: el relieve calculado no arma esa parte
bool PesHdHas(Texture2D<float4> t) { float w, h; t.GetDimensions(w, h); return w > 1.5; }

#if defined(PES_PRINT_MARKING)
// atlas de numero / nombre (7e64, c7ae): mismas 4 lecturas que el original; devuelve (luminancia del color, alfa)
float2 PesPrAtlas(float2 uv, float2 dx, float2 dy)
{
  float4 M3 = g_psMaterial.m_materials[3], M4 = g_psMaterial.m_materials[4], M5 = g_psMaterial.m_materials[5];
  float4 M6 = g_psMaterial.m_materials[6], M7 = g_psMaterial.m_materials[7];
  dx *= 0.5; dy *= 0.5;   // el original lee con SampleBias -1
  // 1) numero
  float2 a1 = float2(uv.x * M4.x + (0.5 - 0.5 * M4.x), 0.627451003 * M4.y * uv.y + M4.z);
  float  k1 = all(a1 >= 0.0) && all(a1 <= 1.0) ? 1.0 : 0.0;
  float2 j1 = float2(0.24 * M4.x, 0.627451003 * M4.y);
  float4 s1 = g_tex_marking.SampleGrad(g_sampler_number_s, saturate(a1) * float2(0.24, 1) + float2(0.64, 0), dx * j1, dy * j1);
  // 2) nombre
  float2 a2 = float2(uv.x * M5.x + (0.5 - 0.5 * M5.x), uv.y * M5.y + M5.z);
  float  k2 = all(a2 >= 0.0) && all(a2 <= 1.0) ? 1.0 : 0.0;
  float2 j2 = float2(0.64 * M5.x, M5.y);
  float4 s2 = g_tex_marking.SampleGrad(g_sampler_number_s, saturate(a2) * float2(0.64, 1), dx * j2, dy * j2);
  // 3) y 4) numero chico / frente
  float3 u1 = float3(uv, 1);
  float2 a3 = saturate(float2(dot(M6.xyz, u1), dot(M7.xyz, u1)));
  float2 g3x = float2(dot(M6.xy, dx), dot(M7.xy, dx)) * float2(0.08, 0.5), g3y = float2(dot(M6.xy, dy), dot(M7.xy, dy)) * float2(0.08, 0.5);
  float4 s3 = g_tex_marking.SampleGrad(g_sampler_number_s, a3 * float2(0.08, 0.5) + float2(0.88, 0.5), g3x, g3y);
  float2 a4 = saturate(uv * M3.xy + M3.zw);
  float2 j4 = M3.xy * float2(0.12, 0.5);
  float4 s4 = g_tex_marking.SampleGrad(g_sampler_number_s, a4 * float2(0.12, 0.5) + float2(0.88, 0), dx * j4, dy * j4);
  float w1 = s1.w * k1, w2 = s2.w * k2, w3 = s3.w, w4 = s4.w;
  float a = max(max(w1, w2), max(w3, w4));
  float l = (PesPrLum(s1.rgb) * w1 + PesPrLum(s2.rgb) * w2 + PesPrLum(s3.rgb) * w3 + PesPrLum(s4.rgb) * w4) / max(w1 + w2 + w3 + w4, 1e-3);
  return float2(l, a);
}
#elif defined(PES_PRINT_BADGE)
// parches de liga (a41e): mismas 2 lecturas del atlas g_tex_badge que el original
float2 PesPrAtlas(float2 uv, float2 dx, float2 dy)
{
  float4 M3 = g_psMaterial.m_materials[3], M4 = g_psMaterial.m_materials[4];
  float4 M5 = g_psMaterial.m_materials[5], M6 = g_psMaterial.m_materials[6];
  float3 u1 = float3(uv, 1);
  float2 a1 = float2(dot(M5.xyz, u1), dot(M6.xyz, u1));
  float  k1 = all(a1 >= 0.0) && all(a1 <= 1.0) ? 1.0 : 0.0;
  float2 g1x = float2(dot(M5.xy, dx), dot(M6.xy, dx)) * float2(0.5, 1), g1y = float2(dot(M5.xy, dy), dot(M6.xy, dy)) * float2(0.5, 1);
  float4 s1 = g_tex_badge.SampleGrad(g_sampler_badge_s, saturate(a1) * float2(0.5, 1) + float2(0.5, 0), g1x, g1y);
  float2 a2 = float2(dot(M3.xyz, u1), dot(M4.xyz, u1));
  float  k2 = all(a2 >= 0.0) && all(a2 <= 1.0) ? 1.0 : 0.0;
  float2 g2x = float2(dot(M3.xy, dx), dot(M4.xy, dx)) * float2(0.5, 1), g2y = float2(dot(M3.xy, dy), dot(M4.xy, dy)) * float2(0.5, 1);
  float4 s2 = g_tex_badge.SampleGrad(g_sampler_badge_s, saturate(a2) * float2(0.5, 1), g2x, g2y);
  float w1 = s1.w * k1, w2 = s2.w * k2;
  float a = max(w1, w2);
  float l = (PesPrLum(s1.rgb) * w1 + PesPrLum(s2.rgb) * w2) / max(w1 + w2, 1e-3);
  return float2(l, a);
}
#endif

// (13/12) misma ubicacion que PesPrAtlas pero leyendo otra textura con la disposicion del atlas (normal / material del dorsal):
// devuelve el promedio pesado por el alfa del atlas del juego (donde hay numero o nombre) y en .w ese alfa
float4 PesPrAtlasOther(Texture2D<float4> T, float2 uv, float2 dx, float2 dy, out float aw)
{
#if defined(PES_PRINT_MARKING)
  float4 M3 = g_psMaterial.m_materials[3], M4 = g_psMaterial.m_materials[4], M5 = g_psMaterial.m_materials[5];
  float4 M6 = g_psMaterial.m_materials[6], M7 = g_psMaterial.m_materials[7];
  dx *= 0.5; dy *= 0.5;
  float2 a1 = float2(uv.x * M4.x + (0.5 - 0.5 * M4.x), 0.627451003 * M4.y * uv.y + M4.z);
  float  k1 = all(a1 >= 0.0) && all(a1 <= 1.0) ? 1.0 : 0.0;
  float2 j1 = float2(0.24 * M4.x, 0.627451003 * M4.y);
  float2 u1 = saturate(a1) * float2(0.24, 1) + float2(0.64, 0);
  float2 a2 = float2(uv.x * M5.x + (0.5 - 0.5 * M5.x), uv.y * M5.y + M5.z);
  float  k2 = all(a2 >= 0.0) && all(a2 <= 1.0) ? 1.0 : 0.0;
  float2 j2 = float2(0.64 * M5.x, M5.y);
  float2 u2 = saturate(a2) * float2(0.64, 1);
  float3 uu = float3(uv, 1);
  float2 a3 = saturate(float2(dot(M6.xyz, uu), dot(M7.xyz, uu)));
  float2 g3x = float2(dot(M6.xy, dx), dot(M7.xy, dx)) * float2(0.08, 0.5), g3y = float2(dot(M6.xy, dy), dot(M7.xy, dy)) * float2(0.08, 0.5);
  float2 u3 = a3 * float2(0.08, 0.5) + float2(0.88, 0.5);
  float2 a4 = saturate(uv * M3.xy + M3.zw);
  float2 j4 = M3.xy * float2(0.12, 0.5);
  float2 u4 = a4 * float2(0.12, 0.5) + float2(0.88, 0);
  float w1 = g_tex_marking.SampleGrad(g_sampler_number_s, u1, dx * j1, dy * j1).w * k1;
  float w2 = g_tex_marking.SampleGrad(g_sampler_number_s, u2, dx * j2, dy * j2).w * k2;
  float w3 = g_tex_marking.SampleGrad(g_sampler_number_s, u3, g3x, g3y).w;
  float w4 = g_tex_marking.SampleGrad(g_sampler_number_s, u4, dx * j4, dy * j4).w;
  float4 r = T.SampleGrad(g_sampler_number_s, u1, dx * j1, dy * j1) * w1 + T.SampleGrad(g_sampler_number_s, u2, dx * j2, dy * j2) * w2
           + T.SampleGrad(g_sampler_number_s, u3, g3x, g3y) * w3 + T.SampleGrad(g_sampler_number_s, u4, dx * j4, dy * j4) * w4;
  float ws = w1 + w2 + w3 + w4;
  aw = saturate(max(max(w1, w2), max(w3, w4)));
  return ws > 1e-3 ? r / ws : float4(0.5, 0.5, 0, 0);
#elif defined(PES_PRINT_BADGE)
  float4 M3 = g_psMaterial.m_materials[3], M4 = g_psMaterial.m_materials[4];
  float4 M5 = g_psMaterial.m_materials[5], M6 = g_psMaterial.m_materials[6];
  float3 uu = float3(uv, 1);
  float2 a1 = float2(dot(M5.xyz, uu), dot(M6.xyz, uu));
  float  k1 = all(a1 >= 0.0) && all(a1 <= 1.0) ? 1.0 : 0.0;
  float2 g1x = float2(dot(M5.xy, dx), dot(M6.xy, dx)) * float2(0.5, 1), g1y = float2(dot(M5.xy, dy), dot(M6.xy, dy)) * float2(0.5, 1);
  float2 u1 = saturate(a1) * float2(0.5, 1) + float2(0.5, 0);
  float2 a2 = float2(dot(M3.xyz, uu), dot(M4.xyz, uu));
  float  k2 = all(a2 >= 0.0) && all(a2 <= 1.0) ? 1.0 : 0.0;
  float2 g2x = float2(dot(M3.xy, dx), dot(M4.xy, dx)) * float2(0.5, 1), g2y = float2(dot(M3.xy, dy), dot(M4.xy, dy)) * float2(0.5, 1);
  float2 u2 = saturate(a2) * float2(0.5, 1);
  float w1 = g_tex_badge.SampleGrad(g_sampler_badge_s, u1, g1x, g1y).w * k1;
  float w2 = g_tex_badge.SampleGrad(g_sampler_badge_s, u2, g2x, g2y).w * k2;
  float4 r = T.SampleGrad(g_sampler_badge_s, u1, g1x, g1y) * w1 + T.SampleGrad(g_sampler_badge_s, u2, g2x, g2y) * w2;
  float ws = w1 + w2;
  aw = saturate(max(w1, w2));
  return ws > 1e-3 ? r / ws : float4(0.5, 0.5, 0, 0);
#else
  aw = 0; return float4(0.5, 0.5, 0, 0);
#endif
}

// (13/12) normales propias del dorsal, escudo y detalles (archivos de kits_hd): se suman a la normal de la tela; su alfa tapa la trama
// (vinilo / bordado liso) y marca la sombra al pie. k = fuerza (x38 escala igual que el relieve calculado). Antes de PesPrintRelief.
// (14/12) FILA 644 (Agustin: "mapas de desplazamiento a los detalles del kit nuevos" + "cambiar la intensidad de estas partes"):
//   x = fuerza del ESCUDO, y = DETALLES (sponsor, marca, parches, ribetes), z = DORSAL (numero y nombre): multiplican su normal propia
//       y su altura (1 = como venia, 0 = esa parte sin relieve propio: tela del juego, 2 = doble)
//   w = profundidad del DESPLAZAMIENTO en mm (altura del estampado mas alto con fuerza 1; 0 = sin desplazamiento)
//   fila entera en 0 (ini sin la fila) = 1, 1, 1, 1.5 mm
// La altura va en el canal B de las normales de kits_hd (tools/kits_hd_altura.py; 0 = tela, 1 = lo mas alto). El desplazamiento es
// parallax occlusion mapping (el mismo que usan los motores para relieve sin subdividir): corre la UV de TODO el kit en ese pixel
// (color, atlas, normal, brillo) como si el estampado estuviera levantado; la malla de la camiseta no cambia (sin teselado).
static float4 pesKitPart = float4(1, 1, 1, 1.5);
static float2 pesUvDx = 0, pesUvDy = 0;   // derivadas de la UV SIN desplazar (las del desplazado saltan en el borde del estampado)
// (31/12 vcc50i) FILA 762, tela del kit sacada de su dibujo: x = fuerza del relieve de la tela, y = fuerza del material de la tela (brillo y rugosidad por zona).
// En las dos: 1 = como sale del archivo, 0 = apagado, hasta 3. w = 1 marca que la fila esta puesta: con la fila entera en 0 (ini sin la fila) vale 1, 1,
// asi las costuras de los kits que ya tenian _detalle no desaparecen.
float2 PesKitTela() { float4 R = IniParams.Load(int2(762, 0)); return any(R != 0) ? clamp(R.xy, 0.0, 3.0) : float2(1.0, 1.0); }
void PesKitPartLoad() { float4 R = IniParams.Load(int2(644, 0)); if (any(R != 0)) pesKitPart = float4(max(R.xyz, 0), max(R.w, 0)); }
float PesKitHdH(float2 uv, float2 dxu, float2 dyu, bool hE, bool hD, bool hA)
{
  float h = 0;
  if (hE) h = max(h, pesKitEscudo.SampleGrad(g_sampler_diffuse_s, uv, dxu, dyu).z * pesKitPart.x);
  if (hD) h = max(h, pesKitDetalle.SampleGrad(g_sampler_diffuse_s, uv, dxu, dyu).z * pesKitPart.y);
  if (hA) { float aw; float4 a = PesPrAtlasOther(pesDorsalNrm, uv, dxu, dyu, aw); h = max(h, a.z * aw * pesKitPart.z); }
  return h;
}
// uv = v2.xy del kit, toEye = v3.xyz (vista). Llamar al principio de main, fuera de ramas (usa ddx / ddy). Devuelve la UV corrida.
float2 PesKitHdParallax(float2 uv, float3 toEye)
{
  PesKitPartLoad();
  float2 dxu = ddx(uv), dyu = ddy(uv); pesUvDx = dxu; pesUvDy = dyu;
  float3 pvx = -ddx(toEye), pvy = -ddy(toEye);
  float dt = dxu.x * dyu.y - dxu.y * dyu.x;
  float hm = max(max(pesKitPart.x, pesKitPart.y), pesKitPart.z);
  float depth = pesKitPart.w * 0.001 * hm * pesKitNear;   // m del estampado mas alto
  bool hE = PesHdHas(pesKitEscudo), hD = PesHdHas(pesKitDetalle), hA = PesHdHas(pesDorsalNrm);
  [branch] if (depth < 1e-6 || abs(dt) < 1e-14 || !(hE || hD || hA)) return uv;
  float3 dPdu = (pvx * dyu.y - pvy * dxu.y) / dt, dPdv = (pvy * dxu.x - pvx * dyu.x) / dt;   // m por unidad de UV
  float3 V = normalize(toEye), N = normalize(cross(dPdu, dPdv));
  float vn = dot(N, V); if (vn < 0) { N = -N; vn = -vn; }
  float3 Vt = V - N * vn;
  float a = dot(dPdu, dPdu), b = dot(dPdu, dPdv), c = dot(dPdv, dPdv), g = a * c - b * b;
  [branch] if (g < 1e-20) return uv;
  float2 S = float2(c * dot(dPdu, Vt) - b * dot(dPdv, Vt), a * dot(dPdv, Vt) - b * dot(dPdu, Vt)) / g * (depth / max(vn, 0.3));
  float sl = length(S); if (sl > 0.02) S *= 0.02 / sl;   // tope (rasante)
  // marcha desde la altura maxima (uv + S) hasta la tela (uv): primer punto donde el estampado tapa el rayo
  float rayPrev = 1, hPrev = PesKitHdH(uv + S, dxu, dyu, hE, hD, hA) / hm;
  [branch] if (hPrev >= 1) return uv + S;
  float2 uvPrev = uv + S, hit = uv;
  [loop] for (int i = 1; i <= 8; i++) {
    float t = 1.0 - i / 8.0; float2 p = uv + S * t;
    float h = PesKitHdH(p, dxu, dyu, hE, hD, hA) / hm;
    if (h >= t) { float da = rayPrev - hPrev, db = h - t; hit = lerp(uvPrev, p, saturate(da / max(da + db, 1e-5))); break; }
    rayPrev = t; hPrev = h; uvPrev = p;
  }
  return hit;
}

void PesKitHdNormals(float2 uv, float2 dxu, float2 dyu, float su, float sv, float k, inout float3 n, inout float cav)
{
  PesKitPartLoad();
  float2 tilt = 0; float cover = 0;
  if (pesHdKitN) {
    float4 e = PesHdHas(pesKitEscudo)  ? pesKitEscudo.SampleGrad(g_sampler_diffuse_s, uv, dxu, dyu)  : float4(0.5, 0.5, 0, 0);
    float4 d = PesHdHas(pesKitDetalle) ? pesKitDetalle.SampleGrad(g_sampler_diffuse_s, uv, dxu, dyu) : float4(0.5, 0.5, 0, 0);
    // (31/12 vcc50i, Agustin: "pq el brand esta en el relieve y no aparte?") el mapa de detalles trae dos cosas: la marca / sponsor (con cobertura o altura:
    // A o B > 0) y, desde hoy, el relieve de la TELA sacado del dibujo del kit (tools/kits_hd_tela.py: A = B = 0). Cada una con su fuerza: y644 la marca, x762 la tela
    tilt += (e.xy * 2.0 - 1.0) * pesKitPart.x + (d.xy * 2.0 - 1.0) * lerp(PesKitTela().x, pesKitPart.y, saturate(max(d.w, d.z) * 8.0));   // (14/12) fuerza por parte (fila 644)
    cover = max(e.w * saturate(pesKitPart.x), d.w * saturate(pesKitPart.y));
  }
  if (pesHdAtlN) {
    float aw; float4 a = PesPrAtlasOther(pesDorsalNrm, uv, dxu, dyu, aw);
    tilt += (a.xy * 2.0 - 1.0) * aw * pesKitPart.z;
    cover = max(cover, a.w * aw * saturate(pesKitPart.z));
  }
  // (15/12) tipo de tela de cada estampado (B del material): relieve propio a la escala real del hilo / del dibujo en 4K
  if (PesHdHas(pesKitMat)) {
    float4 mt = pesKitMat.SampleGrad(g_sampler_diffuse_s, uv, dxu, dyu);
    float typ = mt.z, wt = mt.w;
    if (typ > 0.3) cover = max(cover, wt * 0.9);                     // termo, parche y bordado tapan la trama de la tela
    float fp = max(length(dxu), length(dyu));                       // UV por pixel de pantalla
    if (wt > 0.02 && typ > 0.3 && typ < 0.85 && PesKitHdTex(pesKitBsm4k)) {
      // parche metalico (0.5) / termoaplicado (0.66): el dibujo en alta hace de altura (dorado claro = alto)
      float tx = 1.0 / 4096.0, fade = saturate(1.6 - fp * 4096.0 * 0.6);
      if (fade > 0.0) {
        float l0 = PesPrLum(pesKitBsm4k.SampleGrad(g_sampler_diffuse_s, uv, dxu, dyu).rgb);
        float lu = PesPrLum(pesKitBsm4k.SampleGrad(g_sampler_diffuse_s, uv + float2(tx, 0), dxu, dyu).rgb);
        float lv = PesPrLum(pesKitBsm4k.SampleGrad(g_sampler_diffuse_s, uv + float2(0, tx), dxu, dyu).rgb);
        float st = typ < 0.58 ? 2.2 : 1.4;
        tilt += float2(l0 - lu, l0 - lv) * st * wt * fade;
      }
    }
    if (wt > 0.02 && typ > 0.85) {
      // bordado: puntada satin en diagonal, ~0.45 mm entre hilos (kit de 2048 = ~0.35 mm por texel); se apaga antes de titilar
      const float fq = 2048.0 * 0.78 * 6.2831853;
      float cyc = fq / 6.2831853 * fp, fade = saturate(1.4 - cyc * 2.0);
      if (fade > 0.0) {
        float2 dir = float2(0.7071, 0.7071);
        float ph = dot(uv, dir) * fq;
        tilt += dir * (-sin(ph)) * 0.30 * wt * fade;
        cav *= 1.0 - 0.10 * wt * fade * saturate(0.5 - 0.5 * cos(ph));   // valle entre hilos
      }
    }
  }
  tilt *= float2(su, sv) * k; cover *= saturate(k);   // k = pesKitNear: lejos no hay normal propia
  n = normalize(float3(n.xy * (1.0 - 0.9 * cover) + tilt, max(n.z, 0.001)));
  cav *= 1.0 - 0.35 * saturate(length(tilt)) * (1.0 - cover);   // sombra al pie del canto
}

// (13/12) material propio del kit y del dorsal: rough / spec son los valores que el juego escribe en RT2 (o2.x / o2.y); el archivo
// los multiplica (0.5 = igual) segun su alfa: la luz del motor (sol, focos, reflejos) reacciona sola.
void PesKitHdMaterial(float2 uv, float2 dxu, float2 dyu, inout float rough, inout float spec)
{
  if (PesHdHas(pesKitMat)) { float4 m = pesKitMat.SampleGrad(g_sampler_diffuse_s, uv, dxu, dyu); m.w *= pesKitNear;
    if (m.z < 0.1) m.xy = 0.5 + (m.xy - 0.5) * PesKitTela().y;   // (31/12) tipo tela: surcos mas opacos, hilo y franjas lisas con mas brillo (y762)
    rough = lerp(rough, saturate(rough * m.x * 2.0), m.w); spec = lerp(spec, saturate(spec * m.y * 2.0), m.w); }
  if (PesHdHas(pesDorsalMat)) { float aw; float4 m = PesPrAtlasOther(pesDorsalMat, uv, dxu, dyu, aw); aw *= pesKitNear;
    rough = lerp(rough, saturate(rough * m.x * 2.0), m.w * aw); spec = lerp(spec, saturate(spec * m.y * 2.0), m.w * aw); }
}

// altura del estampado en uv. am = alfa del atlas (vinilo en 7e64/c7ae, parche en a41e), ad = alfa del diffuse
// (escudo / sponsor / marca). guard baja el relieve interior del diffuse cuando la zona pintada es grande.
// e = cuanto de bordado tiene este logo (0 impreso / termoaplicado, 1 bordado), fe = numeros de fieltro cosido (kits retro).
float PesPrHeight(float2 uv, float2 dx, float2 dy, float emb, float guard, float e, float fe, out float am, out float ad)
{
  float4 d = g_tex_diffuse.SampleGrad(g_sampler_diffuse_s, uv, dx, dy);
  float  adB = g_tex_diffuse.SampleGrad(g_sampler_diffuse_s, uv, dx * 4.0, dy * 4.0).w;   // alfa borroso (2 mips mas)
  float2 m = PesPrAtlas(uv, dx, dy);
  // (13/12) los atlas de numeros y muchos kits traen un alfa muy bajo (placa de 2-8 %) alrededor de cada digito o de la
  // zona del dorsal: su borde armaba un "marco" redondeado visible alrededor del 10 (prueba tema_kits 13/12, solo con
  // w38 prendido). Por debajo del 12 % no hay estampado: se corta antes de armar alturas, cantos y aplanado.
  am = saturate((m.y - 0.12) / 0.88); ad = saturate((d.w - 0.12) / 0.88);
  if (pesHdAtlN) am = 0; if (pesHdKitN) ad = 0;   // (13/12) con normal propia esa parte la pone el archivo
  adB = saturate((adB - 0.12) / 0.88);
#if defined(PES_PRINT_BADGE)
  float innerM = 0.6;    // parche bordado
#else
  float innerM = 0.25;   // vinilo: solo el escalon del filete
#endif
  float hv = smoothstep(0.0, 1.0, am);              // meseta con canto redondeado
  // impreso: canto fino y bajo; bordado: el relleno de hilo levanta mas y redondea el borde (almohadilla)
  float hd = lerp(0.6 * smoothstep(0.0, 1.0, ad), 1.1 * smoothstep(0.0, 1.0, adB) * ad, e);
  // relieve interior: impreso apenas marca cada color; bordado sigue cada capa y el hilo que trae pintado la textura
  float inner = innerM * am * m.x * (1.0 + fe) + ad * guard * PesPrLum(d.rgb) * lerp(0.35, 1.3, e);
  return max(hv * (1.0 - 0.3 * fe), hd) + emb * inner * 0.6;
}

// cuanto bordado tiene el logo en este punto: un bordado pintado en la textura tiene detalle fino de hilo en todo el
// logo (la luminancia cambia texel a texel), un estampado impreso es plano por zonas y solo cambia en los bordes de
// color. Se mide con 4 sondas a 2 texeles. kType del kit (tejido que pide el material) lo empuja: algodon pesado
// (retro) y jacquard suelen llevar escudo cosido, poliester liso casi nunca.
float PesPrEmbroidery(float2 uv, float2 dx, float2 dy, float res, float kType)
{
  float s = 2.0 / res;
  float4 c = g_tex_diffuse.SampleGrad(g_sampler_diffuse_s, uv, dx, dy);
  float l0 = PesPrLum(c.rgb);
  float l1 = PesPrLum(g_tex_diffuse.SampleGrad(g_sampler_diffuse_s, uv + float2( s,  s), dx, dy).rgb);
  float l2 = PesPrLum(g_tex_diffuse.SampleGrad(g_sampler_diffuse_s, uv + float2(-s,  s), dx, dy).rgb);
  float l3 = PesPrLum(g_tex_diffuse.SampleGrad(g_sampler_diffuse_s, uv + float2( s, -s), dx, dy).rgb);
  float l4 = PesPrLum(g_tex_diffuse.SampleGrad(g_sampler_diffuse_s, uv + float2(-s, -s), dx, dy).rgb);
  float mean = (l0 + l1 + l2 + l3 + l4) * 0.2;
  float dev = (abs(l0 - mean) + abs(l1 - mean) + abs(l2 - mean) + abs(l3 - mean) + abs(l4 - mean)) * 0.2;
  // un borde de color da desvio en 1-2 sondas; el hilo en todas: pedir desvio parejo (el minimo de los pares)
  float pairs = min(abs(l1 - l4), abs(l2 - l3));
  float e = smoothstep(0.02, 0.07, dev) * smoothstep(0.015, 0.05, pairs + dev * 0.5);
  // (08/11 c) sin dato del equipo: en el juego el jugador usa la version de PARTIDO del kit, y en los kits modernos esa version
  // lleva escudo y marca termoaplicados / de silicona; el bordado queda para algodon pesado y jacquard (retro). Tejido
  // moderno: solo cuenta como bordado un hilo muy claro en la textura; retro: bordado salvo logo claramente plano.
  bool retro = (kType > 4.5 && kType < 6.5);   // 5 algodon pesado, 6 jacquard
  return (retro ? saturate(0.75 + e) : saturate((e - 0.6) * 2.5)) * c.w;
}

// (08/11 d) escudo del equipo segun la lista (PES21FX_escudos.txt -> Sider -> DLL, filas 398..401): de cual de los dos
// equipos es este kit se decide por el color del cuerpo de la camiseta (pecho y espalda, mip grueso) contra el color 1 / 2
// del kit elegido de cada uno. Devuelve 0 sin dato (o DLL vieja), 1 impreso, 2 bordado.
float PesPrTeamCrest(float res)
{
  float4 H1 = IniParams.Load(int2(398, 0)), A1 = IniParams.Load(int2(399, 0));
  float4 H2 = IniParams.Load(int2(400, 0)), A2 = IniParams.Load(int2(401, 0));
  if (H1.w < 0.5 && A1.w < 0.5) return 0;
  if (abs(H1.w - A1.w) < 0.5) return H1.w;           // los dos iguales: no hace falta saber cual es
  if (H1.x < 0 || A1.x < 0) return 0;                // sin colores no se puede elegir
  float lod = max(log2(res) - 4.0, 0.0);             // ~16 x 16 texeles por muestra
  float3 s1 = g_tex_diffuse.SampleLevel(g_sampler_diffuse_s, float2(0.25, 0.30), lod).rgb;
  float3 s2 = g_tex_diffuse.SampleLevel(g_sampler_diffuse_s, float2(0.75, 0.30), lod).rgb;
  float3 h2 = H2.x >= 0 ? H2.xyz : H1.xyz, a2 = A2.x >= 0 ? A2.xyz : A1.xyz;
  float dh = min(min(length(s1 - H1.xyz), length(s1 - h2)), min(length(s2 - H1.xyz), length(s2 - h2)));
  float da = min(min(length(s1 - A1.xyz), length(s1 - a2)), min(length(s2 - A1.xyz), length(s2 - a2)));
  return dh <= da ? H1.w : A1.w;
}

// n = normal de tangente (xy perturbacion, z), cav = oclusion del kit. su / sv = signo de la tangente / binormal
// respecto de +u / +v (medido afuera del if). pesPrint = mascara del original (max de los dos alfas).
void PesPrintRelief(float2 uv, float2 dxu, float2 dyu, float su, float sv, float4 PR, float pesPrint, bool fine,
                    inout float3 n, inout float cav)
{
  float W, H;
  g_tex_diffuse.GetDimensions(W, H);
  float res = max(W, H);
  float fp = max(length(dxu), length(dyu)) * res;          // texeles del kit por pixel
  float farFade = saturate((16.0 - fp) / 8.0);             // kit diminuto: nada
  if (farFade <= 0.0) return;
  float emb = saturate(PR.y);
  float kType = clamp(round(g_psMaterial.m_materials[1].z), 0.0, 7.0);
  float fe = (kType > 4.5 && kType < 5.5) ? 1.0 : 0.0;    // algodon pesado (retro): numeros de fieltro cosido, no vinilo
  // zona grande pintada con alfa (sponsor grande o kit con alfa en todo): 4 sondas a 24 texeles
  float s = 24.0 / res;
  float g4 = g_tex_diffuse.SampleGrad(g_sampler_diffuse_s, uv + float2(s, 0), dxu, dyu).w;
  g4 = min(g4, g_tex_diffuse.SampleGrad(g_sampler_diffuse_s, uv - float2(s, 0), dxu, dyu).w);
  g4 = min(g4, g_tex_diffuse.SampleGrad(g_sampler_diffuse_s, uv + float2(0, s), dxu, dyu).w);
  g4 = min(g4, g_tex_diffuse.SampleGrad(g_sampler_diffuse_s, uv - float2(0, s), dxu, dyu).w);
  float guard = 1.0 - 0.8 * smoothstep(0.9, 0.99, g4);
  float e = PesPrEmbroidery(uv, dxu, dyu, res, kType);
  float tc = PesPrTeamCrest(res);                           // lista por equipo: manda sobre la estimacion
  if (tc > 1.5) e = max(e, 0.85) * g_tex_diffuse.SampleGrad(g_sampler_diffuse_s, uv, dxu, dyu).w;
  else if (tc > 0.5) e = 0.0;
  e *= guard * emb;
  // alturas en el centro y a un paso de 1.25 texeles en u y en v (diferencias hacia adelante)
  float st = 1.25 / res;
  float am, ad, am1, ad1, am2, ad2;
  float h0 = PesPrHeight(uv, dxu, dyu, emb, guard, e, fe, am, ad);
  float hu = PesPrHeight(uv + float2(st, 0), dxu, dyu, emb, guard, e, fe, am1, ad1);
  float hw = PesPrHeight(uv + float2(0, st), dxu, dyu, emb, guard, e, fe, am2, ad2);
  float2 g = float2(hu - h0, hw - h0);                      // altura por paso (0..1 en el canto)
  float k = saturate(PR.x / 1.5) * 1.5 * 0.9 * farFade;     // x38 = 1 -> canto de ~30 grados
  float2 tilt = -g * float2(su, sv) * k;
  // puntadas: solo en lo bordado (y los parches), lineas de 1 texel en diagonal, de cerca (sin aliasing)
  float nearS = fine ? saturate((0.6 - fp) / 0.3) : 0.0;   // sin sol (editor) el hilo fino se vuelve ruido: solo con sol
#if defined(PES_PRINT_BADGE)
  float embMask = max(am * emb, ad * e);
#else
  float embMask = max(ad * e, am * fe * emb);
#endif
  if (nearS > 0.0 && embMask > 0.0) {
    float ph = (uv.x + uv.y) * res * 6.2831853;
    float2 t = float2(su, sv) * 0.7071 * cos(ph);
    tilt += t * 0.22 * nearS * embMask;
  }
  // el vinilo es liso (tapa casi toda la trama); la tinta deja ver la trama; el bordado la tapa con hilo
  float flatK = 1.0 - saturate(PR.z) * saturate(0.95 * am * (1.0 - 0.5 * fe) + lerp(0.45, 0.9, e) * ad);
  n = normalize(float3(n.xy * flatK + tilt, max(n.z, 0.001)));
  // sombra al pie del canto (mas marcada en el bordado, que levanta mas); arriba no se oscurece con la trama
  float m = max(am, ad);
  cav *= 1.0 - (0.3 + 0.15 * e) * saturate(length(g) * 2.0) * (1.0 - m) * saturate(PR.x) * farFade;
  cav = lerp(cav, 1.0, saturate(pesPrint) * 0.7);
}
