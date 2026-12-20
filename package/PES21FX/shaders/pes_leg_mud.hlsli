// PES21 FX (20/12 vcc50i) - BARRO EN LA PIERNA (incluido en el PS de la piel del cuerpo aa7d1833, despues de pes_limb_relief.hlsli)
// Agustin (19/12): "como se veria el barro o suciedad, progresivamente"; "el barro es pobre, la transicion es mala"; "al barro podes
// agregarle relieve? y mas detalle? 3d?"; "que el barro le afecte el sss y el sudor"; (20/12) "lleva todo al juego".
// El juego ya ensucia la pierna en el partido: g_tex_Dirty por las uv, con el peso de cada zona en g_psMaterial.m_materials[1].yzw
// (lo sube el juego con el partido; Konami solo oscurece el color hasta x0.73 y baja el brillo). Esto usa ESA cantidad (dirt 0..1)
// para dibujar barro de verdad, igual que el visor (tools/fox/piernas/visor_web/index.html suciedad()), en version liviana:
//   1) polvo fino que se junta en los poros (relieve fino de la textura: hf) y mas abajo que arriba,
//   2) barro pegado que AVANZA con dirt desde el tobillo, la pantorrilla de atras y la rodilla: el borde no es una linea (agua sucia
//      + motas sueltas) y adentro engrosa; fino = seco, claro y mate; grueso = oscuro y con brillo si esta mojado (lluvia / sudor),
//   3) salpicado: gotas estiradas hacia arriba (saltan del piso), una sola capa de celdas,
//   4) relieve: el barro tiene alto (hasta 0.6 mm) y entra en el normal como el relieve de la pierna (PesLimbRelief),
//   5) tapa la translucidez (SSS) donde es grueso.
// Todo sobre la posicion de REPOSO (pR, como pes_limb_relief): el barro queda pegado a la piel y no depende de las uv. Solo pierna
// (TorsoBody, 528.. en v1.z) y solo de cerca (pixel < 4 mm); de lejos queda lo de Konami. x760 = cuanto (0 = 1, hasta 2; < 0 apaga).
#ifndef PES_LEG_MUD_HLSLI
#define PES_LEG_MUD_HLSLI

float PesMudHash(float2 c, float k) {
    uint2 q = (uint2)(int2(c) + 4096) * uint2(1597334677u, 3812015801u);
    uint h = (q.x ^ q.y ^ (uint)(k * 7919.0)) * 1597334677u; h ^= h >> 16; h *= 2246822519u; h ^= h >> 13;
    return (float)(h & 0xFFFFFFu) / 16777216.0;
}
float PesMudNoise(float2 p) {
    float2 i = floor(p), f = frac(p); f = f * f * (3.0 - 2.0 * f);
    return lerp(lerp(PesMudHash(i, 3.0), PesMudHash(i + float2(1, 0), 3.0), f.x), lerp(PesMudHash(i + float2(0, 1), 3.0), PesMudHash(i + float2(1, 1), 3.0), f.x), f.y);
}
float PesMudFbm(float2 p) { return 0.55 * PesMudNoise(p) + 0.28 * PesMudNoise(p * 2.07 + 5.3) + 0.17 * PesMudNoise(p * 4.3 + 9.1); }
// gotas del salpicado (q en cm, n celdas por cm); 0..1
float PesMudSplat(float2 q, float n, float dens, float sd) {
    float2 g = q * n, c = floor(g), f = frac(g); float s = 0.0;
    [loop] for (int j = -1; j <= 1; j++) [loop] for (int i = -1; i <= 1; i++) {
        float2 cc = c + float2(i, j);
        if (PesMudHash(cc, sd) > dens) continue;
        float R = 0.09 + 0.33 * PesMudHash(cc, sd + 3.0) * PesMudHash(cc, sd + 3.0);
        float2 d = float2(i, j) + float2(PesMudHash(cc, sd + 1.0), PesMudHash(cc, sd + 2.0)) - f;
        d.x += 0.35 * (PesMudHash(cc, sd + 5.0) - 0.5) * d.y; d.y *= 0.5 + 0.5 * PesMudHash(cc, sd + 4.0);
        float dd = length(d) / R + 0.34 * (PesMudNoise((d + cc) * 6.0) - 0.5);
        s = max(s, 1.0 - smoothstep(0.5, 1.0, dd));
    }
    return s;
}
// coordenada de la pierna en cm: alrededor (con el radio de la pierna) y a lo largo; zonas donde arranca el barro
void PesMudFrame(float3 p, out float2 q, out float zone, out float low) {
    float s, th; PesLegFrame(p, s, th);
    float rad = lerp(4.2, 6.5, saturate((s + 0.35) / 0.55));               // radio aproximado de la pierna (cm) segun la altura
    q = float2(radians(abs(th)) * rad, s * 100.0);                        // abs: atras no se corta en +-180
    float back = exp(-PesLrSq(PesLrDth(th, 180.0) / 70.0)), front = exp(-PesLrSq(th / 55.0));
    zone = 1.00 * (1.0 - smoothstep(-0.36, -0.22, s))                    // tobillo / arriba de la media
         + 0.75 * back * (1.0 - smoothstep(-0.20, -0.05, s))             // pantorrilla de atras
         + 0.80 * front * exp(-PesLrSq((s + 0.01) / 0.07))               // rodilla (se apoya)
         + 0.45 * exp(-PesLrSq(PesLrDth(th, 95.0) / 45.0)) * smoothstep(0.0, 0.10, s);   // costado del muslo (barridas)
    low = 1.0 - smoothstep(-0.35, 0.25, s);                                // mas polvo abajo
}
struct PesMud { float cover; float height; float wetDark; float dry; float splat; };
// dirt = cantidad del juego (0..1), wet = mojado (lluvia / sudor 0..1), hf = relieve fino de la piel (poros) 0..1
PesMud PesLegMud(float3 pr, float dirt, float wet, float hf) {
    PesMud m; m.cover = 0.0; m.height = 0.0; m.wetDark = 0.0; m.dry = 0.0; m.splat = 0.0;
    float k = saturate(dirt);
    if (k <= 0.001) return m;
    float3 p = float3(abs(pr.x), pr.y, pr.z);
    float2 q; float zone, low; PesMudFrame(p, q, zone, low);
    if (zone + low <= 0.01) return m;
    // barro pegado que avanza: umbral del ruido que baja con la cantidad y la zona
    float n = PesMudFbm(q * 0.55) * 0.75 + 0.25 * PesMudFbm(q * 2.3 + 17.0);
    float front = 1.05 - 0.95 * k * saturate(zone);                        // donde va el borde
    float body = smoothstep(front, front - 0.10, 1.0 - n);                 // adentro
    float halo = smoothstep(front + 0.10, front, 1.0 - n) - body;          // agua sucia del borde
    float motes = step(0.86 - 0.20 * k, PesMudHash(floor(q * 3.0), 11.0)) * smoothstep(front + 0.22, front + 0.02, 1.0 - n) * (1.0 - body);
    float sp = PesMudSplat(q, 0.9, 0.18 + 0.45 * k, 21.0) * saturate(1.6 * k) * saturate(0.4 + zone + low);
    float dust = k * (0.25 + 0.75 * low) * (0.35 + 0.65 * hf);             // polvo en los poros
    float thick = body * (0.35 + 0.65 * smoothstep(0.0, 0.25, (1.0 - n) - front + 0.10)) ;   // engrosa hacia adentro
    m.cover = saturate(max(max(thick, 0.55 * halo), max(sp, 0.7 * motes)) + 0.30 * dust);
    m.height = 0.00060 * thick * (0.6 + 0.4 * PesMudFbm(q * 6.0)) + 0.00022 * sp + 0.00012 * motes;
    float thin = saturate(1.0 - thick * 1.6);                              // fino: se seca primero
    m.dry = saturate(thin * (1.0 - wet) + 0.25 * (1.0 - wet));
    m.wetDark = saturate(thick * (0.5 + 0.5 * wet));
    m.splat = sp;
    return m;
}
// solo el alto del barro pegado (para el normal: 4 evaluaciones por pixel; el salpicado es fino y queda en el color)
float PesLegMudH(float3 p, float dirt) {
    float k = saturate(dirt);
    float2 q; float zone, low; PesMudFrame(p, q, zone, low);
    if (zone <= 0.01) return 0.0;
    float n = PesMudFbm(q * 0.55) * 0.75 + 0.25 * PesMudFbm(q * 2.3 + 17.0);
    float front = 1.05 - 0.95 * k * saturate(zone);
    float body = smoothstep(front, front - 0.10, 1.0 - n);
    float thick = body * (0.35 + 0.65 * smoothstep(0.0, 0.25, (1.0 - n) - front + 0.10));
    return 0.00060 * thick * (0.6 + 0.4 * PesMudFbm(q * 6.0));
}
// x760: cuanto (0 = 1, hasta 2; negativo apaga)
float PesMudGain() { float g = IniParams.Load(int2(760, 0)).x; return g < 0.0 ? 0.0 : (g > 0.0 ? min(g, 2.0) : 1.0); }
// color: barro mojado oscuro, seco claro y polvoriento; devuelve el albedo nuevo
float3 PesMudAlbedo(float3 alb, PesMud m) {
    float3 wetC = float3(0.115, 0.085, 0.060), dryC = float3(0.330, 0.270, 0.205);
    float3 c = lerp(wetC, dryC, m.dry);
    return lerp(alb, c, saturate(m.cover));
}
// pendiente del alto del barro en el normal (igual que PesLimbRelief: derivadas en reposo con las de pantalla)
void PesMudNormal(float3 pr, float dirt, float wet, float hf, float3 dPx, float3 dPy, float2 dUx, float2 dUy, float2 ts, inout float2 nxy) {
    float pix = max(length(dPx), length(dPy));
    float fade = 1.0 - smoothstep(0.0015, 0.0040, pix);
    if (fade <= 0.0 || dirt <= 0.001) return;
    float det = dUx.x * dUy.y - dUx.y * dUy.x;
    if (abs(det) < 1e-12) return;
    float3 Pu = (dUy.y * dPx - dUx.y * dPy) / det, Pv = (dUx.x * dPy - dUy.x * dPx) / det;
    float lu = length(Pu), lv = length(Pv);
    if (lu < 1e-6 || lv < 1e-6) return;
    float3 eu = Pu / lu, ev = Pv / lv;
    if (pr.x < 0.0) { eu.x = -eu.x; ev.x = -ev.x; }
    float3 p = float3(abs(pr.x), pr.y, pr.z);
    float e = clamp(pix, 0.0003, 0.0012);
    float hu = (PesLegMudH(p + e * eu, dirt) - PesLegMudH(p - e * eu, dirt)) / (2.0 * e);
    float hv = (PesLegMudH(p + e * ev, dirt) - PesLegMudH(p - e * ev, dirt)) / (2.0 * e);
    nxy += clamp(float2(-hu * ts.x, -hv * ts.y) * 2.2 * fade, -0.45, 0.45);
    float l2 = dot(nxy, nxy); if (l2 > 0.94) nxy *= rsqrt(l2 / 0.94);
}
#endif
