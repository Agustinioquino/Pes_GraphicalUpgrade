// (16/12, pelo v11) el lugar a lo largo de la hebra (raiz 0 .. punta 1) viene en col.w (antes col.x).
// (15/12 q6o44g) HEBRAS FINAS A UN PIXEL CON TRANSPARENCIA (Agustin 12:2x: "me gusta lo q me propusiste" = primero el ensanche a un
// pixel). Solo para el pelo con hebras dentro del modelo (color de vertice B = numero de hebra 1..60, build3.py); las tarjetas del juego
// (B = 0.5) y cualquier otro pelo no cambian.
// Por que: una hebra real mide 0.3-0.4 mm de ancho; a mas de ~70 cm de la camara es mas fina que un pixel y la rasterizacion la dibuja a
// saltos (aparece y desaparece entre cuadros = titila, se ve "borrosa" o rota). Como en el pelo de hebras de Frostbite (2019): cada cinta
// se abre en pantalla hasta un pixel de ancho y la diferencia se paga con transparencia (la trama de alfa que el pelo ya usa: o1.w),
// asi cada hebra cubre en promedio lo que cubriria de verdad y el TAA la junta sin titilar.
// De paso, de cerca la cinta vista de canto (que hoy casi desaparece) se abre al ancho real de un pelo redondo.
// Fila 646: z = 1 apaga (todo como antes), w = ancho minimo en pixeles (0 = 1). Fila 721 z = 1: trama en toda la hebra (0 = solo puntas).
// Lado de cada vertice: build3 / strands3 / fill ponen el vertice izquierdo en -T con la normal inclinada a -T: lado = signo(N . T).
// Necesita: g_vsScene (b2, m_projection y m_viewportSize), g_vsObject (b5) e IniParams (t120) declarados antes del include.
// (15/12) MODO MAPA DE OPACIDAD (m_viewportSize.z = -1, lo pone la DLL en el b2 de la caja de cada cabeza: hooks.cpp HairDomReplay): la
// proyeccion es la ortografica de la caja (mundo -> atlas) y los ejes de la hebra vienen en la vista de la camara (b5 m_viewWorld): se
// pasan al mundo con m_world y la inversa de m_viewWorld; cada hebra se abre a un texel del mapa con su cobertura (sin depender de z646).

float2 PesHpxD(float3 d, float4 cp, float2 hv)   // pixeles por metro que se mueve el punto en pantalla si se corre d (vista) un metro
{
  float4x4 P = g_vsScene.m_projection;
  float2 dc = float2(dot(d, P._m00_m10_m20), dot(d, P._m01_m11_m21));
  float dw = dot(d, P._m03_m13_m23);
  return (dc - cp.xy / cp.w * dw) / cp.w * hv;
}

float3x3 PesHpxInv3(float3x3 m) { float3 r0 = cross(m[1], m[2]), r1 = cross(m[2], m[0]), r2 = cross(m[0], m[1]); float d = dot(m[0], r0); return transpose(float3x3(r0, r1, r2)) / (abs(d) > 1e-12 ? d : 1e-12); }
float3 PesHpxViewToWorld(float3 dV)   // direccion en la vista de la camara -> mundo (convencion fila: v' = v M)
{
  float4x4 VW = g_vsObject.m_viewWorld, W = g_vsObject.m_world;
  float3x3 Mvw = float3x3(VW._m00, VW._m01, VW._m02, VW._m10, VW._m11, VW._m12, VW._m20, VW._m21, VW._m22);
  float3x3 Mw = float3x3(W._m00, W._m01, W._m02, W._m10, W._m11, W._m12, W._m20, W._m21, W._m22);
  return normalize(mul(mul(dV, PesHpxInv3(Mvw)), Mw));
}

// (20/12 q6o44g) marca de la pasada propia del pelo por dibujo (la enlaza hooks.cpp solo en el dibujo guardado; sin enlazar vale 0)
cbuffer PESHairOwnMark : register(b12) { float4 g_pesHoMark; }
// cp = posicion de recorte (x, y, z, w); tV = costado de la cinta (vista), bV = largo de la hebra (vista); devuelve el factor de cobertura
// uA = U del alfa: en el modelo de juego41.py dice la TANDA del pelo (0..4; 5 = siempre). (22/12, Agustin: "no son muchos triangulos?") De lejos
// la DLL dibuja solo una parte de los pelos (g_pesHoMark.y, hairown.cpp LodIdx): los que quedan se ensanchan para tapar lo mismo y la tanda del
// limite se afina hasta desaparecer (sin salto).
float PesHairPxWiden(inout float4 cp, float3 tV, float3 bV, float3 nObj, float4 tObj, float4 col, float uA)
{
  if (!(col.z > 0.002 && col.z < 0.25)) return 1.0;
  float4 P646 = IniParams.Load(int2(646, 0));
  bool dom = g_vsScene.m_viewportSize.z < -0.5;
  if ((P646.z > 0.5 && !dom) || cp.w < 0.02) return 1.0;
  float2 vp = g_vsScene.m_viewportSize.xy;
  if (vp.x < 16.0 || vp.y < 16.0) vp = float2(1920.0, 1080.0);
  float2 hv = 0.5 * vp;
  float ppm = abs(g_vsScene.m_projection._m11) * hv.y / cp.w;   // pixeles por metro a esta distancia
  if (dom) {
    tV = PesHpxViewToWorld(tV); bV = PesHpxViewToWorld(bV);
    float4x4 Pd = g_vsScene.m_projection;
    ppm = length(float3(Pd._m00, Pd._m10, Pd._m20)) * hv.x;   // texeles por metro de la caja (ortografica)
  }
  // medio ancho real estimado: ~0.17 mm (0.38 arriba / 0.29 costados, raiz6 PES_ANCHO 0.72) y la punta afinada (R = raiz a punta)
  // (21/12) PELUSA de la cara (B = 61..63): la cinta del modelo mide 0.040-0.054 mm (= 2 pelitos reales), no 0.34 mm como el pelo: con el
  // ancho del pelo se le daba ~7 veces mas cobertura de la que tiene.
  bool pelV = col.z > 60.5 / 255.0;
  // (22/12 q6o44g) ANCHO DE CADA PELO: el modelo de juego41.py lo trae en cuanto se inclina la normal hacia el costado, |N . T| = 0.10 + 0.35 x
  // (medio ancho / 180 micras), por nodo (la punta ya viene afinada). Los modelos de antes tienen 0.48 fijo: siguen con el ancho estimado.
  float dNT = abs(dot(nObj, tObj.xyz)) * rsqrt(max(dot(nObj, nObj) * dot(tObj.xyz, tObj.xyz), 1e-12));
  float hw = dNT < 0.465 ? max((dNT - 0.10) / 0.35, 0.015) * 0.18e-3
           : (pelV ? 0.0235e-3 : 0.17e-3 * lerp(1.0, 0.3, smoothstep(0.7, 1.0, saturate(col.w))));
  float lodF = g_pesHoMark.y;
  if (dNT < 0.465 && lodF > 0.01 && lodF < 0.999 && !pelV) {
    int tn = (int)round(uA * 1024.0) - 246;                  // punto opaco del alfa: u 496/2048, 2 texeles por tanda
    float wL = tn <= 0 ? 1.0 : tn == 1 ? saturate(lodF * 8.0 - 1.0) : tn == 2 ? saturate(lodF * 4.0 - 1.0) : tn == 3 ? saturate(lodF * 2.0 - 1.0) : 1.0;
    if (tn >= 0 && tn <= 3) hw *= wL / lodF;
  }
  float2 sB = PesHpxD(bV, cp, hv);
  float lB = length(sB);
  if (lB < 0.05 * ppm) return dom ? saturate(hw * ppm / 0.5) : 1.0;   // hebra que apunta a la camara (o al sol): no hay costado claro
  float2 perp = float2(-sB.y, sB.x) / lB;
  float along = dot(PesHpxD(tV, cp, hv), perp);
  float trueH = hw * ppm;                                   // medio ancho de un pelo redondo en pantalla
  // (21/12, Agustin: "la pelusa no deberia renderizarse todo el tiempo") de lejos (mas de 0.75 mm por pixel: cualquier camara de partido)
  // la cinta de la pelusa se cierra a ancho 0 (los dos costados sobre la linea de la hebra): no da pixeles ni costo. Solo existe de cerca.
  if (pelV && !dom && ppm < 1000.0 / 0.75) {
    float sideP = dot(nObj, tObj.xyz) >= 0.0 ? 1.0 : -1.0;
    cp.xy -= perp * (sideP * hw * along) / hv * cp.w;
    return -1.0;
  }
  float tgtH = dom ? 0.5 : 0.5 * (P646.w > 0.0 ? clamp(P646.w, 0.5, 3.0) : 1.0);
  if (!dom && IniParams.Load(int2(721, 0)).z > 1.5) tgtH = max(tgtH, 0.5);
  // (22/12) en la pasada propia la cinta nunca es mas angosta que un pixel: con w646 = 0.29 cubria medio pixel y el pelo quedaba a la mitad
  if (!dom && g_pesHoMark.x > 0.5) tgtH = max(tgtH, 0.5);
  float want = max(trueH, tgtH);
  float push = clamp(want - hw * abs(along), 0.0, 2.0);
  float side = dot(nObj, tObj.xyz) >= 0.0 ? 1.0 : -1.0;
  float sgn = side * (along >= 0.0 ? 1.0 : -1.0);
  cp.xy += perp * (push * sgn) / hv * cp.w;
  if (dom) return saturate(trueH / want);   // en el mapa sin piso: es la cobertura que se suma
  // (20/12 q6o44g) PASADA PROPIA DEL PELO (fila 802): la cobertura real sin piso ni trama. El G-buffer (02f1 / c75f) se queda solo con lo
  // que cubre medio pixel o mas; el resto de la hebra lo dibuja la pasada propia con transparencia. Solo en los dibujos que la DLL guardo
  // para repetir (marca b12 = 1, hairown.cpp HairOwnArm): los demas siguen con la trama de siempre y nunca les falta nada.
  if (g_pesHoMark.x > 0.5) return saturate(trueH / max(want, 0.5));
  float cov = max(saturate(trueH / want), 0.35);   // piso 0.35 (antes 0.1: trama visible sin TAA)
  // (15/12 q6o44g, Agustin 22:54: "el antialiasing con el pelo de hebras de messi hace que se pierda calidad de lejos y de media
  // distancia") la trama de cobertura cambia de lugar en cada cuadro y el TAA del juego recorta la historia con el vecindario: en vez de
  // promediarla la borra a medias, y el pelo de lejos queda ralo, ruidoso y borroso. Ahora el cuerpo del peinado (de la raiz hasta el 60 %
  // de cada hebra, R = raiz a punta) va lleno, sin trama; la trama solo queda en las puntas para que el borde no sea duro.
  // z721 = 1: trama en toda la hebra (como antes).
  float m721 = IniParams.Load(int2(721, 0)).z;
  if (m721 < 0.5) cov = lerp(1.0, cov, smoothstep(0.6, 0.95, saturate(col.w)));
  // (19/12 q6o44g, Agustin: "un resultado mas realista, que llegue hasta mas lejos"; "como se renderiza en el juego") z721 = 2: MENOS HEBRAS
  // DE LEJOS, como el pelo de hebras de Unreal / Frostbite. Cuando la hebra es mas fina que un pixel no se usa trama (ruido que el
  // antialiasing borra) ni se dibujan todas llenas (peinado pesado, casco): se dibuja solo la parte de las hebras que hace falta para
  // cubrir lo mismo, cada una llena y de un pixel. Que hebras quedan lo decide su numero (B 1..60, al azar por hebra): siempre las mismas,
  // nada cambia de un cuadro a otro. Las puntas (mas finas) se cortan antes en mas hebras: el borde se afina solo. Piso: 1 de cada 12.
  if (m721 > 1.5) {
    float tg = max(tgtH, 0.5);                                   // en este modo el ancho minimo es 1 px (w646 mas chico se ignora)
    float keep = clamp(trueH / tg, 1.0 / 12.0, 1.0);
    float hN = (round(col.z * 255.0) - 0.5) / 60.0;              // numero de la hebra en 0..1
    float k = saturate((keep - hN) * 60.0 + 0.5);                // la hebra del limite entra de a poco (trama solo en esa)
    cov = k > 0.001 ? k : -1.0;                                  // -1: el PS la descarta entera
  }
  return cov;
}
