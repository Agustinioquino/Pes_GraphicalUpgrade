// PES21 FX - GTAO (20/10): oclusion ambiental por horizontes (Jimenez et al. 2016, "Practical Realtime Strategies for
// Accurate Indirect Occlusion"), el HBAO de los motores actuales. Para cada pixel se buscan, en varias direcciones de
// pantalla, los horizontes que tapan el hemisferio alrededor de la normal y se integra la visibilidad pesada por coseno:
// da una oclusion fisicamente correcta (ground truth del hemisferio) y mas fina que el SSAO del juego (480x270 y 8 bits):
// sombra de contacto bajo los pies, entre las piernas, en las axilas y en los pliegues del kit, sin halos.
//   t0 profundidad, t1 normal del G-buffer, t120 parametros; b2 escena. Salida R8: 1 = sin oclusion.
//   132: x on | y mezcla con el SSAO del juego (0 = solo el juego .. 1 = solo GTAO) | z radio (m) | w fuerza (potencia)
cbuffer cPSScene : register(b2) {
  float4x4 m_projectionView; float4x4 m_projection; float4x4 m_view; float4x4 m_shadowProjection; float4x4 m_shadowProjection2;
  float4 m_eyepos; float4 m_projectionParam; float4 m_viewportSize; float4 m_exposure; float4 m_fogParam[3]; float4 m_fogColor;
  float4 m_cameraCenterOffset; float4 m_shadowMapResolutions;
};
cbuffer cPSSystem : register(b0) { float4 m_param; float4 m_renderInfo; float4 m_renderBuffer; float4 m_dominantLightDir; float4 m_timeParam; };
Texture2D<float4> inDepth : register(t0);
Texture2D<float4> inNrm   : register(t1);
#include "pes_vista.hlsli"
Texture1D<float4> IniParams : register(t120);
SamplerState sPoint : register(s0);
SamplerState sLinear : register(s1);

#ifdef GTAO_LZ
// (07/12 mlg551, rendimiento) profundidad lineal y marca de pasto calculadas UNA vez por pixel en pes_gtao_lz_ps (R32F + R8):
// cada muestra lee 4 bytes ya divididos en vez de la profundidad D32S8 (8 bytes) + la division, y la marca de pasto de 1 byte
// en vez del G-buffer de normales. Mismos numeros: la division es la misma instruccion y el R32F guarda el float tal cual
Texture2D<float> inLZ   : register(t2);
Texture2D<float> inTurf : register(t3);
Texture2D<float2> inNg  : register(t4);   // (31/12 tc7k1c) normal geometrica en octaedro, ya calculada (0, 0 = sin vecinos validos)
float LinZ(float2 uv) { return inLZ.SampleLevel(sPoint, uv, 0); }
bool TurfAt(float2 uv) { return inTurf.SampleLevel(sPoint, uv, 0) > 0.5; }
#else
float LinZ(float2 uv) { return m_projectionParam.z / (inDepth.SampleLevel(sPoint, uv, 0).x - m_projectionParam.w); }
bool TurfAt(float2 uv) { return (((uint)(inNrm.SampleLevel(sPoint, uv, 0).z * 1023.0 + 0.5)) & 15u) == 3u; }
#endif
float3 PosV(float2 uv, float z) {
  float2 sC = PesUvAPant(uv);
  return float3((sC - m_cameraCenterOffset.xy) * m_projectionParam.xy * z, z);
}
float3 DecN(float2 uv) {
  float4 nb = inNrm.SampleLevel(sPoint, uv, 0);
  uint3 q = (uint3)(float3(1023, 1023, 3) * nb.xyw);
  float2 e = float2((q.x << 1) | (q.z >> 1), (q.y << 1) | (q.z & 1)) * 0.00097703957 - 1;
  float3 n = float3(e.xy, 1 - abs(e.x) - abs(e.y));
  if (n.z < 0) n.xy = (1 - abs(e.yx)) * (e.xy >= 0 ? 1 : -1);
  n = normalize(n); n.z = -n.z;   // a la convencion de PosV (z hacia adelante)
  return n;
}

// normal geometrica reconstruida de la profundidad en uv (z = LinZ(uv)): de cada lado el vecino mas parecido en profundidad.
// ok = false si no hay vecinos validos (borde)
float3 NgAt(float2 uv, float z0, float3 V, out bool ok) {
#ifdef GTAO_LZ
  float2 eN = inNg.SampleLevel(sPoint, uv, 0);
  ok = any(eN != 0.0);
  if (!ok) return float3(0, 0, -1);
  float3 nN = float3(eN, 1 - abs(eN.x) - abs(eN.y));
  if (nN.z < 0) nN.xy = (1 - abs(eN.yx)) * (eN.xy >= 0 ? 1 : -1);
  nN = normalize(nN); return dot(nN, V) < 0 ? -nN : nN;
#else
  float2 pxn = m_renderBuffer.zw;
  float3 Pc = PosV(uv, z0);
  float zL = LinZ(uv - float2(pxn.x, 0)), zR = LinZ(uv + float2(pxn.x, 0)), zU = LinZ(uv - float2(0, pxn.y)), zD = LinZ(uv + float2(0, pxn.y));
  float3 dx = abs(zR - z0) < abs(z0 - zL) ? PosV(uv + float2(pxn.x, 0), zR) - Pc : Pc - PosV(uv - float2(pxn.x, 0), zL);
  float3 dy = abs(zD - z0) < abs(z0 - zU) ? PosV(uv + float2(0, pxn.y), zD) - Pc : Pc - PosV(uv - float2(0, pxn.y), zU);
  float3 Ng = cross(dx, dy);
  float tolN = 0.05 * z0;
  ok = dot(Ng, Ng) > 1e-14 && min(abs(zR - z0), abs(z0 - zL)) < tolN && min(abs(zD - z0), abs(z0 - zU)) < tolN;
  if (!ok) return float3(0, 0, -1);
  Ng = normalize(Ng); if (dot(Ng, V) < 0) Ng = -Ng;
  return Ng;
#endif
}

float4 main(float4 pos : SV_Position, float2 uv : TEXCOORD0) : SV_Target0 {
  float4 P = IniParams.Load(int2(132, 0));
  float d0 = inDepth.SampleLevel(sPoint, uv, 0).x;
  if (d0 < 1e-6) return 1.0;
  float z0 = LinZ(uv);
  if (z0 < 0.05 || z0 > 300.0) return 1.0;
  float3 Pc = PosV(uv, z0);
  float3 V = -normalize(Pc);
  // (11/11 g, Agustin: "a veces la pelota se ve a traves" del pasto) una hoja de pasto es FINA: el horizonte la tomaba como un muro
  // infinito y las hojas que estan DELANTE de la pelota / botines (mas cerca de la camara) le dejaban franjas oscuras con su forma.
  // En lo que no es pasto, una muestra de pasto que esta mas de thinT delante no tapa (hoja pegada si). El pasto entre si, igual que antes
  bool rcvTurf = TurfAt(uv);
  float thinT = 0.035 + 0.002 * z0;
  // (21/10 c) normal GEOMETRICA reconstruida de la profundidad (32 bits float: limpia), no la del G-buffer: la del G-buffer
  // trae los mapas de normales (poros, arrugas, trama y estampados de la tela) y el GTAO, que compara esa normal con la
  // superficie real de la profundidad, sombreaba esos dibujos (curvas oscuras en el cuello, la oreja y la camiseta).
  // De cada lado se toma el vecino mas parecido en profundidad (no cruza bordes). Si no hay vecinos validos, la del G-buffer.
  float3 N = DecN(uv);
  { bool okC; float3 NgC = NgAt(uv, z0, V, okC);
    if (okC) {
      N = NgC;
      // (15/12 tc7k1c, Agustin: "que las sombras en la tela no se muestren cuadrados") la normal reconstruida es PLANA por
      // triangulo: en la camiseta y el cuello el GTAO marcaba las caras de la malla (triangulos de 2-4 cm). Se promedia con la
      // normal geometrica de 16 vecinos en dos anillos de ~1.75 y 3.5 cm (en pixeles segun la distancia) que esten sobre el
      // mismo plano (no cruza bordes) y que no doblen mas de ~50 grados (no borra pliegues de verdad).
      {
        float2 pxn = m_renderBuffer.zw;
        float pxmN = 1.0 / max(2.0 * abs(m_projectionParam.x) * z0 * pxn.x / PesVistaK().x, 1e-5);
        float rN = clamp(0.035 * pxmN, 1.5, 40.0);
        float tolP = 0.012 + 0.002 * z0;
        float3 acc = NgC;
        [unroll] for (int k = 0; k < 16; k++) {
          float a = (float)k * 0.7853982 + (k >= 8 ? 0.3926991 : 0.0);
          float2 uvk = uv + float2(cos(a), sin(a)) * (k >= 8 ? rN : 0.5 * rN) * pxn;
          float zk = LinZ(uvk);
          if (zk < 0.05 || abs(dot(PosV(uvk, zk) - Pc, NgC)) > tolP) continue;
          bool okk; float3 nk = NgAt(uvk, zk, V, okk);
          if (okk && dot(nk, NgC) > 0.64) acc += nk;
        }
        N = normalize(acc);
      }
    } }
  // radio en pantalla: metros -> pixeles a esta profundidad
  float radiusM = P.z > 0.02 ? P.z : 0.6;
  float pxm = 1.0 / max(2.0 * abs(m_projectionParam.x) * z0 * m_renderBuffer.z / PesVistaK().x, 1e-5);   // pixeles por metro
  float rPx = clamp(radiusM * pxm, 2.0, 160.0);
  float2 px = m_renderBuffer.zw;
  float4 G156 = IniParams.Load(int2(156, 0));
  // tolerancia: la posicion de cada muestra puede estar corrida hasta un escalon de profundidad (y la del centro tambien)
  // escalon de la profundidad segun el formato real del buffer (156.x, lo mide la DLL: 1/65535 en 16 bits, 1/16777215 en
  // 24 bits, 0 si es float) mas la precision del float: dz = z^2 / pp.z x escalon. Se tolera 2.5 escalones + un piso
  float qD = max(G156.x, 0.0) + d0 * 1.2e-7;
  float depthEps = max(0.0008, 2.5 * z0 * z0 / max(abs(m_projectionParam.z), 1e-4) * qD + z0 * 1e-4);
  // ruido por pixel (4x4 interleaved) + rotacion por cuadro: el TAA del juego promedia
  float2 ip = pos.xy;
  // (21/10) con la acumulacion temporal de la DLL (156.y = 1) el patron gira cada cuadro (155.y = contador de cuadros)
  float frT = G156.y > 0.5 ? IniParams.Load(int2(155, 0)).y : 0.0;
  float noiseDir = frac(52.9829189 * frac(dot(ip, float2(0.06711056, 0.00583715))) + frT * 0.618034);
  float noiseOff = frac(dot(ip, float2(0.25, 0.5)) + frT * 0.381966);
  const int kSteps = 6;
  // (02/12 sg9jj5, Agustin: "las sombras de oclusion mejoralas ... del rostro, de los ojos y las manos") 556: de cerca (menos de 6 m: caras,
  // manos y ropa en primeros planos) 4 rebanadas en vez de 3: horizontes en 8 direcciones de pantalla en vez de 6, menos grano en los
  // pliegues chicos (parpado, aletas de la nariz, entre los dedos). Lejos igual que antes. Fila vacia = prendido, w556 = 0 como antes
  float4 P556 = IniParams.Load(int2(556, 0));
  int kSlices = ((all(P556 == 0.0) || P556.w > 0.5) && z0 < 6.0) ? 4 : 3;
  // (08/11) OCLUSION DE CORTO ALCANCE (fila 387). El barrido de arriba usa un radio de 60 cm y 6 pasos con t^2: a un
  // centimetro de la superficie quedan una o dos muestras, asi que los huecos chicos (la rendija de los labios y la cavidad
  // de la boca, los huecos entre dientes del modelo 3D, las fosas nasales, el pliegue del parpado, donde el pelo nace, el
  // borde de la oreja, las costuras del kit) casi no tapaban nada: la cara quedaba plana en los primeros planos. Ahora, en
  // la misma rebanada y el mismo lado, se agregan 4 muestras repartidas dentro de y387 centimetros: entran al mismo
  // horizonte (la matematica no cambia) y ademas suman un termino de oclusion cercana propio, con su fuerza (z387), que
  // se multiplica al final. Son 24 lecturas mas de profundidad por pixel (el barrido ancho son 36): se apaga con x387 = 0
  float4 PN = IniParams.Load(int2(387, 0));
  bool nearOn = PN.x > 0.5;
  float rNear = clamp((PN.y > 0.0 ? PN.y : 3.0) * 0.01, 0.004, 0.25);
  float nearSum = 0.0, nearCnt = 0.0;
  float vis = 0.0;
  // (10/12 wn91iz, Agustin: "rehace la oclusion de ambiente para que sea mas realista", "un SSAO real y un sistema de oclusion mejor")
  // FILA 619 OCLUSION CON GROSOR (mascara de visibilidad, Therrien, Guertin y Hebert 2023; la de los motores de 2024-2025). El GTAO de
  // arriba toma cada cosa que asoma como un MURO INFINITO hacia atras: el brazo delante del torso, la pierna delante de la otra, la
  // pelota, el palo del arco o una baranda tapaban todo el cielo de atras y dejaban un halo oscuro con su forma en lo que esta detras
  // (la luz real pasa por los costados y por detras de un brazo). Aca cada muestra tapa solo el tramo de angulos entre su cara de adelante
  // y su cara de atras (la de adelante corrida hacia atras el grosor de un cuerpo: x619 m, 0 = 0.18 m + 0.4 cm por metro de distancia),
  // marcado en 32 sectores de la rebanada repartidos segun el coseno (iguales en sen). Lo que queda libre de los 32 es la luz que entra,
  // aunque este de los dos lados de un objeto fino. Mismo radio, pasos, ruido y fuerza (fila 132) y la oclusion de cerca (387) igual.
  // w619 = 0: el GTAO de antes (horizonte unico). Fila vacia = prendida
  float4 P619 = IniParams.Load(int2(619, 0));
  bool vbOn = all(P619 == 0.0) || P619.w > 0.5;
  float vbThick = P619.x > 0.0 ? clamp(P619.x, 0.02, 2.0) : 0.18 + 0.004 * z0;
  [loop] for (int s = 0; s < kSlices; s++) {
    float phi = (s + noiseDir) * (3.14159265 / kSlices);
    float2 dir = float2(cos(phi), sin(phi));
    // (21/10) direccion de la rebanada en espacio de vista: un paso en pantalla mueve la posicion en (du * 2 pp.x, -dv * 2 pp.y)
    // (el eje x de la vista del juego va hacia la izquierda de la pantalla: pp.x < 0). Antes se usaba (dir, 0) tal cual: la
    // rebanada quedaba girada 180 grados y los horizontes de cada lado se asignaban al reves -> en superficies inclinadas
    // (y con el relieve del mapa de normales) la oclusion salia con manchas oscuras en forma de curvas de nivel
    float3 dirV = normalize(float3(dir.x * m_projectionParam.x, -dir.y * m_projectionParam.y, 0));
    // plano de la rebanada: proyeccion de la normal (Jimenez 2016, sec. 3.3)
    float3 orthoDir = dirV - dot(dirV, V) * V;
    float3 axis = normalize(cross(orthoDir, V));
    float3 projN = N - axis * dot(N, axis);
    float projLen = length(projN);
    float cosN = clamp(dot(projN, V) / max(projLen, 1e-4), -1, 1);
    float n = sign(dot(orthoDir, projN)) * acos(cosN);   // XeGTAO
    float2 h = float2(-1, -1);   // cos de los horizontes a ambos lados
    uint vbMask = 0u;   // (10/12) fila 619: sectores tapados de esta rebanada
    [unroll] for (int side = 0; side < 2; side++) {
      float sgn = side == 0 ? 1.0 : -1.0;
      float cosH = -1.0;
      [unroll] for (int st = 0; st < kSteps; st++) {
        float t = (st + 0.3 + noiseOff * 0.7) / kSteps; t = t * t;      // mas muestras cerca
        float2 uvS = uv + sgn * dir * (t * rPx) * px;
        if (any(uvS < 0.0) || any(uvS > 1.0)) break;
        float zS = LinZ(uvS);
        // (11/11 l) el && de HLSL no corta: la lectura del G-buffer se hacia en CADA muestra (GTAO 2.4-4.6 -> 12.7 ms en el log de Agustin).
        // Ahora solo se lee con una muestra delante de verdad, en una rama real
        [branch] if (!rcvTurf && z0 - zS > thinT) { if (TurfAt(uvS)) continue; }   // (11/11 g) hoja delante
        float3 Ps = PosV(uvS, zS);
        float3 dS = Ps - Pc; float lenS = length(dS);
        if (lenS < 1e-4) continue;
        float cosS = dot(dS, V) / lenS;
        // (21/10 b) la profundidad que llega tiene escalones de ~1 cm a 30 m (camara de TV con tele: un pixel son <1 mm):
        // en una superficie curva lisa esos escalones parecian bordes y salian curvas de nivel oscuras. Lo que sobresale
        // del plano tangente menos que el escalon de profundidad no tapa nada
        if (dot(dS, N) < depthEps) cosS = -1.0;
        // atenuacion con la distancia (falloff): lo muy lejano en profundidad no tapa
        float w = saturate(1.0 - (lenS / (radiusM * 1.5)) * (lenS / (radiusM * 1.5)));
        // (10/12) fila 619: tramo de la rebanada que tapa esta muestra, de su cara de adelante a la de atras (grosor), en 32 sectores
        // iguales en sen(angulo - n) (reparto por coseno); lo que esta fuera del radio (w = 0) o bajo el plano tangente no tapa
        if (vbOn && cosS > -1.0 && w > 0.0) {
          float3 dB = dS + normalize(Ps) * (vbThick * w);   // cara de atras: el punto corrido hacia el fondo (con w, lo lejano adelgaza)
          float aF = sgn * acos(clamp(cosS, -1.0, 1.0)) - n;
          float aB = sgn * acos(clamp(dot(dB, V) / max(length(dB), 1e-5), -1.0, 1.0)) - n;
          float uF = 0.5 + 0.5 * sin(clamp(aF, -1.5707963, 1.5707963));
          float uB = 0.5 + 0.5 * sin(clamp(aB, -1.5707963, 1.5707963));
          uint b0 = (uint)(saturate(min(uF, uB)) * 32.0);
          uint nb = (uint)ceil(saturate(abs(uF - uB)) * 32.0);
          b0 = min(b0, 31u); nb = min(nb, 32u - b0);
          if (nb > 0u) vbMask |= (nb >= 32u ? 0xffffffffu : ((1u << nb) - 1u)) << b0;
        }
        cosS = lerp(-1.0, cosS, w);
        cosH = max(cosH, cosS);
      }
      // (08/11) muestras de corto alcance: 4 pasos repartidos dentro de rNear (en metros -> pixeles, al menos un pixel)
      if (nearOn) {
        float rnPx = max(rNear * pxm, 1.0);
        [unroll] for (int sn = 0; sn < 4; sn++) {
          float tn = (sn + 0.5 + noiseOff * 0.5) / 4.0;
          float2 uvS = uv + sgn * dir * (tn * rnPx) * px;
          if (any(uvS < 0.0) || any(uvS > 1.0)) break;
          float zS = LinZ(uvS);
          if (zS < 0.05 || zS > 300.0) continue;
          [branch] if (!rcvTurf && z0 - zS > thinT) { if (TurfAt(uvS)) continue; }   // (11/11 g, l)
          float3 dS = PosV(uvS, zS) - Pc; float lenS = length(dS);
          if (lenS < 1e-5) continue;
          float hN = dot(dS, N);
          nearCnt += 1.0;
          if (hN > depthEps && lenS < rNear) {
            // cuanto tapa: el seno del angulo sobre el plano tangente, atenuado con la distancia (lo pegado tapa mas)
            float o = saturate(hN / lenS) * saturate(1.0 - (lenS / rNear) * (lenS / rNear));
            nearSum += o;
            cosH = max(cosH, dot(dS, V) / lenS);
            if (vbOn) {   // (10/12) fila 619: lo pegado tapa su tramo (grosor = el alcance cercano)
              float3 dB = dS + normalize(PosV(uvS, zS)) * rNear;
              float aF = sgn * acos(clamp(dot(dS, V) / lenS, -1.0, 1.0)) - n;
              float aB = sgn * acos(clamp(dot(dB, V) / max(length(dB), 1e-5), -1.0, 1.0)) - n;
              float uF = 0.5 + 0.5 * sin(clamp(aF, -1.5707963, 1.5707963));
              float uB = 0.5 + 0.5 * sin(clamp(aB, -1.5707963, 1.5707963));
              uint b0 = min((uint)(saturate(min(uF, uB)) * 32.0), 31u);
              uint nb = min((uint)ceil(saturate(abs(uF - uB)) * 32.0), 32u - b0);
              if (nb > 0u) vbMask |= (nb >= 32u ? 0xffffffffu : ((1u << nb) - 1u)) << b0;
            }
          }
        }
      }
      h[side] = cosH;
    }
    float h0 = -acos(h.y), h1 = acos(h.x);   // h.x = horizonte hacia +dir, h.y = hacia -dir (XeGTAO: h1 = +dir)
    h0 = n + max(h0 - n, -1.5707963); h1 = n + min(h1 - n, 1.5707963);
    // integral analitica de la visibilidad pesada por coseno
    float a = 0.25 * (-cos(2.0 * h0 - n) + cos(n) + 2.0 * h0 * sin(n)) + 0.25 * (-cos(2.0 * h1 - n) + cos(n) + 2.0 * h1 * sin(n));
    if (vbOn) a = 1.0 - (float)countbits(vbMask) / 32.0;   // (10/12) fila 619: lo que queda libre de la rebanada (abierta = 1, como a)
    vis += projLen * a;
  }
  vis = saturate(vis / (float)kSlices);
  float strength = P.w > 0.05 ? P.w : 1.0;
  float ao = pow(vis, strength);
  // (08/11) oclusion de corto alcance: promedio de lo que tapan los vecinos cercanos, con su fuerza (z387)
  if (nearOn && nearCnt > 0.5) {
    float nearAO = saturate(1.0 - (PN.z > 0.0 ? PN.z : 1.0) * (nearSum / nearCnt));
    ao = min(ao, nearAO);
  }
  return ao;
}
