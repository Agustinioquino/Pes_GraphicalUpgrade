// PES21 FX (23/12 tc7k1c) - PRUEBA EN MOVIMIENTO. Se incluye desde pruebacompleta.cpp (usa sus camaras, SetVal / Undo y las fotos).
// Agustin 23/12: "no hay prueba de diagnostico de sombras en movimiento, de rayos, de antialiasing en movimiento?", "mover la camara del juego
// con las flechas, mover la luz", "revisa que mueva correctamente la camara", "prueba de movimiento rapido", "grabaciones, lectura de datos,
// cosas raras, saltos", "archivos de texto con el juego en movimiento con cambios de codigos, de shader, de luces, sol, sombras".
// Las pruebas viejas comparaban fotos de momentos distintos: no decian si algo se rompe AL MOVER. Aca se mide:
//  1) TECLAS: aprieta flechas y analogico y mide cuanto se movio de verdad la camara del juego (metros y grados) y por donde leyo el juego.
//  2) MISMO CAMINO: con el reloj en pausa la camara del mod pasa por 3 puntos, quieta (la referencia) y en movimiento (lento, medio, rapido y
//     de costado), siempre el mismo camino cuadro a cuadro. ERROR AL MOVER = cuanto difiere la imagen que pasa por el punto de la misma imagen
//     quieta. Se repite cambiando UNA cosa por vez (opcion, shader, sol): lo que baja el error arregla; lo que lo sube, rompe.
//  3) JUEGO CORRIENDO: la camara sigue al jugador quieta, lenta y rapida; secuencia de fotos y saltos de imagen.
// Salida en diagnostico\movimiento_FECHA\: RESUMEN.txt, paso_NN.txt (uno por paso), sonda.csv (un renglon por cuadro), rarezas.txt, fotos\.
void KeyInjectReads(unsigned out[4]); void KeyInjectRescan();   // keyblock.cpp

struct MovSet { int i, c; float v; };
struct MovSeg { int cam, kind, view; const char* name; const char* what; MovSet set[5]; int nSet; uint64_t off; };   // kind 0 camino, 1 sol que gira, 2 reloj corriendo
static const MovSeg kMov[] = {
    { kCFrente, 0, 0,  "cuerpo: todo como esta", "nada", {}, 0, 0 },
    { kCFrente, 0, 10, "sombra: como esta", "nada (vista de la sombra del sol que llega)", {}, 0, 0 },
    { kCFrente, 0, 10, "sombra: sin corregir la camara", "la sombra fina de cada jugador sin la correccion nueva", { { 857, 0, 1 } }, 1, 0 },
    { kCFrente, 0, 10, "sombra: rayos sin refuerzo", "los rayos sin el refuerzo al girar", { { 857, 1, 1 } }, 1, 0 },
    { kCFrente, 0, 10, "sombra: sin rayos", "sombra con rayos apagada", { { 800, 0, 0 } }, 1, 0 },
    { kCFrente, 0, 10, "sombra: sin la fina por personaje", "sombra fina por personaje apagada", { { 309, 0, 0 } }, 1, 0 },
    { kCFrente, 0, 0,  "luz: sin Lumen", "luz de ambiente con rayos apagada", { { 808, 0, 0 } }, 1, 0 },
    { kCFrente, 0, 0,  "bordes: antialiasing original del juego", "antialiasing del mod apagado", { { 332, 3, 0 } }, 1, 0 },
    { kCFrente, 0, 0,  "shader: composicion original del juego", "shader 619b86cb5691cdce del mod apagado (el juego usa el suyo)", {}, 0, 0x619b86cb5691cdceull },
    { kCFrente, 0, 0,  "cuerpo: sin SSS de brazos y piernas", "SSS en textura del cuerpo apagado", { { 722, 0, 1 } }, 1, 0 },
    { kCFrente, 0, 10, "sol en otro lugar", "sol libre a 35 grados de altura, del lado 120", { { 101, 0, 1 }, { 450, 0, 1 }, { 450, 1, 0 }, { 101, 1, 120 }, { 101, 2, 35 } }, 5, 0 },
    { kCFrente, 1, 10, "sol girando, camara quieta", "sol libre que gira", { { 101, 0, 1 }, { 450, 0, 1 }, { 450, 1, 0 }, { 101, 1, 100 }, { 101, 2, 35 } }, 5, 0 },
    { kCCara, 0, 0,    "cara: todo como esta", "nada", {}, 0, 0 },
    { kCCara, 0, 16,   "cara: alcance del SSS", "nada (vista del alcance del SSS)", {}, 0, 0 },
    { kCCara, 0, 0,    "cara: sin SSS en textura", "SSS en textura de la cara apagado (queda el de pantalla)", { { 626, 0, 1 } }, 1, 0 },
    { kCCara, 0, 0,    "cara: antialiasing original del juego", "antialiasing del mod apagado", { { 332, 3, 0 } }, 1, 0 },
    { kCCara, 1, 0,    "cara: sol girando, camara quieta", "sol libre que gira", { { 101, 0, 1 }, { 450, 0, 1 }, { 450, 1, 0 }, { 101, 1, 100 }, { 101, 2, 35 } }, 5, 0 },
    { kCJuego, 0, 0,   "camara del juego: todo como esta", "nada", {}, 0, 0 },
    { kCJuego, 0, 10,  "camara del juego: sombra como esta", "nada (vista de la sombra del sol que llega)", {}, 0, 0 },
    { kCJuego, 0, 10,  "camara del juego: sombra sin corregir la camara", "la sombra fina de cada jugador sin la correccion nueva", { { 857, 0, 1 } }, 1, 0 },
    { kCFrente, 2, 0,  "juego corriendo: camara quieta", "reloj del juego normal", {}, 0, 0 },
    { kCFrente, 2, 1,  "juego corriendo: camara lenta de lado a lado", "reloj del juego normal", {}, 0, 0 },
    { kCFrente, 2, 2,  "juego corriendo: camara rapida de lado a lado", "reloj del juego normal", {}, 0, 0 } };
constexpr int kMovN = (int)(sizeof kMov / sizeof kMov[0]);
static const char* const kMovSp[4] = { "lento (0.3 grados por cuadro)", "medio (1.5)", "rapido (4)", "de costado" };
static const struct { const char* n; int dirs; float lx, ly; } kMovKey[] = { { "sin teclas (cuanto se mueve sola)", 0, 0, 0 }, { "flecha izquierda", 4, 0, 0 }, { "flecha derecha", 8, 0, 0 }, { "flecha arriba", 1, 0, 0 },
    { "flecha abajo", 2, 0, 0 }, { "analogico izquierdo a la izquierda", 0, -0.7f, 0 }, { "analogico izquierdo a la derecha", 0, 0.7f, 0 } };
constexpr int kMovKeyN = (int)(sizeof kMovKey / sizeof kMovKey[0]);

struct MovF { float yaw = 0, pan = 0, sun = 0; char type = 0; int sp = 0, cp = 0, k = 0; };   // type R referencia quieta, M en movimiento, 0 nada
struct MovRes { bool done = false, skip = false; std::string why; float noise = 0, err[4] = { -1, -1, -1, -1 }; int lat[4] = {}; int frames = 0, rays = 0, raysMiss = 0; unsigned loss = 0; double dt = 0, dtMax = 0; float turnAsk = 0, turnGot = 0, jump = 0; int jumps = 0; };
struct MovState {
    bool on = false; int part = 0, i = 0, f = 0, tries = 0; std::wstring dir; std::vector<PcTouch> t; double t0 = 0, last = 0;
    float save344[4] = {}, save346 = 0; bool fcWas = false; float base[5] = {}, tgt[3] = {}, dist = 4, scale = 1; int cam = -1; bool camOk = false;
    std::vector<MovF> plan; std::vector<float> ref[3], ref2, prev; float errC[4][3] = {}; int latC[4][3] = {};
    RtStatus rt; unsigned dc0[kDcN] = {}, rd0[4] = {}; float eye0[3] = {}, move = 0, turn = 0; int grabbed = 100; std::vector<float> recent;
    MovRes res[kMovN]; std::string csv, rare, keyTxt; int nRare = 0, nRarePh = 0, rareF = -1000; bool keyMoved = false; long long logOff = 0; int seq = 0;
};
static MovState s_mv;

static std::string MovFmt(const char* f, ...) { char b[1500]; va_list ap; va_start(ap, f); vsnprintf(b, sizeof b, f, ap); va_end(ap); return b; }
static void MovPhoto(ID3D11Texture2D* frame, const std::string& n) { if (!frame) return; EnsureComInit(); AsyncShot(frame, s_mv.dir + L"fotos\\" + Slug(n, 90) + L".jpg"); }
static void MovRare(ID3D11Texture2D* frame, const std::string& what) {   // con tope, y una por asunto cada 30 cuadros
    if (s_mv.nRare >= 200 || PresentNo() - s_mv.rareF < 30) return; s_mv.rareF = PresentNo(); s_mv.nRare++;
    std::string ph; if (s_mv.nRarePh < 24 && frame) { ph = MovFmt("rareza_%02d", ++s_mv.nRarePh); MovPhoto(frame, ph); ph = " | foto fotos\\" + ph + ".jpg"; }
    const char* step = s_mv.part == 1 && s_mv.i < kMovKeyN ? kMovKey[s_mv.i].n : s_mv.part == 3 && s_mv.i < kMovN ? kMov[s_mv.i].name : "preparando";
    s_mv.rare += MovFmt("[%.2f s] paso \"%s\", cuadro %d: ", Now() - s_mv.t0, step, s_mv.f) + what + ph + "\r\n";
}
static void MovStart() {
    if (s_mv.on) return; s_mv = MovState(); s_sub = PcSubject(); s_subCenter = true; s_subChanges = 0;
    SYSTEMTIME st; GetLocalTime(&st); wchar_t n[64]; swprintf(n, 64, L"movimiento_%04d%02d%02d_%02d%02d%02d\\", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    CreateDirectoryW((g_cfg.baseDir + L"diagnostico").c_str(), nullptr); s_mv.dir = g_cfg.baseDir + L"diagnostico\\" + n;
    CreateDirectoryW(s_mv.dir.c_str(), nullptr); CreateDirectoryW((s_mv.dir + L"fotos").c_str(), nullptr);
    WriteFile(s_mv.dir + L"sonda.csv", "seg,paso,cuadro,cuadro_ms,camara_giro_medido,camara_x,camara_y,camara_z,giro_pedido,costado_pedido,sol_pedido,rayos_corrieron,rayos_jugadores_perdidos,rayos_ms,sombras_por_personaje,caras_dibujadas,caras_con_sss_textura,cuerpo_dibujado,cuerpo_con_sss_textura,sol_altura,sol_rumbo,diferencia_imagen\r\n");
    s_mv.t0 = Now(); s_mv.logOff = FileSize(g_cfg.baseDir + L"PES21FX.log");
    memcpy(s_mv.save344, g_cfg.live[344], 16); s_mv.save346 = g_cfg.live[346][0]; s_mv.fcWas = FreeCamActive();
    s_mv.part = s_mv.fcWas ? 2 : 1;   // con la camara libre ya puesta no se prueban las teclas (el juego no las ve)
    if (s_mv.fcWas) s_mv.keyTxt = "  no se probo: la camara libre ya estaba prendida\r\n";
    KeyInjectRescan(); RtShadowGetStatus(s_mv.rt); s_mv.on = true; AsyncShotQuality(0.95f);
    s_p.status = "Prueba en movimiento: no toques nada; Esc corta"; Log("prueba en movimiento: inicio (diagnostico\\%ls)", n);
}
static std::string MovRowLine(const char* what, const MovRes& r) {
    std::string o = MovFmt("  %-52s", what); if (!r.done) return o + (r.skip ? "saltado: " + r.why : std::string("no se llego")) + "\r\n";
    for (int k = 0; k < 4; k++) o += r.err[k] < 0 ? std::string("       -") : MovFmt(" %7.4f", r.err[k]);
    return o + MovFmt(" | quieta %.4f | rayos %d de %d cuadros, %u jugadores perdidos | %.1f ms\r\n", r.noise, r.rays, r.frames, r.loss, r.dt);
}
static std::string MovVerdict(const char* t, int a, int b) {   // a = como esta, b = sin el arreglo
    const MovRes &A = s_mv.res[a], &B = s_mv.res[b]; if (!A.done || !B.done) return MovFmt("  %s: sin medir\r\n", t);
    float x = 0, y = 0; int n = 0; for (int k = 0; k < 4; k++) if (A.err[k] >= 0 && B.err[k] >= 0) { x += A.err[k]; y += B.err[k]; n++; } if (!n) return MovFmt("  %s: sin medir\r\n", t);
    x /= n; y /= n; const float tol = std::max(0.0008f, 1.5f * std::max(A.noise, B.noise));
    return MovFmt("  %s: error al mover %.4f; sin eso %.4f -> %s\r\n", t, x, y, y - x > tol ? "SIRVE (menos error al mover)" : x - y > tol ? "EMPEORA al mover" : "no se nota la diferencia en esta escena");
}
static void MovFinish(bool cut) {
    KeyInjectOff(); Undo(s_mv.t); g_shaderOff = 0; FreeCamPhotoPause(false); FreeCamClockOverride(-1.0f); FreeCamTestLens(-1.0f, -1.0f);
    memcpy(g_cfg.live[344], s_mv.save344, 16); g_cfg.live[346][0] = s_mv.save346; AsyncShotQuality(0.9f); s_mv.on = false; EndSound(cut);
    std::string o = MovFmt("PRUEBA EN MOVIMIENTO%s, duro %.0f s, version %s\r\n\r\n", cut ? " (CORTADA)" : "", Now() - s_mv.t0, __DATE__ " " __TIME__);
    o += "1) LAS TECLAS MUEVEN LA CAMARA DEL JUEGO?\r\n" + s_mv.keyTxt;
    o += "\r\n2) QUE ARREGLA Y QUE ROMPE AL MOVER (mismo camino, una cosa por vez)\r\n";
    o += MovVerdict("sombra fina corregida con la camara", 1, 2) + MovVerdict("rayos con refuerzo al girar", 1, 3) + MovVerdict("sombra con rayos", 1, 4) + MovVerdict("sombra fina por personaje", 1, 5)
       + MovVerdict("Lumen", 0, 6) + MovVerdict("antialiasing del mod, cuerpo", 0, 7) + MovVerdict("antialiasing del mod, cara", 12, 15) + MovVerdict("composicion del mod", 0, 8) + MovVerdict("SSS del cuerpo", 0, 9)
       + MovVerdict("SSS de la cara en textura", 12, 14) + MovVerdict("sombra corregida, camara del juego", 18, 19);
    o += "\r\n3) ERROR AL MOVER DE CADA PASO (0 = igual que quieta). Columnas: lento, medio, rapido, de costado\r\n   En los pasos del sol las dos primeras son el sol girando despacio y rapido\r\n";
    for (int k = 0; k < kMovN; k++) if (kMov[k].kind != 2) o += MovRowLine(kMov[k].name, s_mv.res[k]);
    o += "\r\n4) JUEGO CORRIENDO\r\n";
    for (int k = 0; k < kMovN; k++) if (kMov[k].kind == 2) { const MovRes& r = s_mv.res[k]; if (!r.done) o += MovFmt("  %s: no se llego\r\n", kMov[k].name);
        else o += MovFmt("  %s: %d cuadros, %.1f ms (peor %.1f), saltos de imagen %d, rayos en %d, jugadores perdidos %u\r\n", kMov[k].name, r.frames, r.dt, r.dtMax, r.jumps, r.rays, r.loss); }
    o += MovFmt("\r\n5) COSAS RARAS: %d (rarezas.txt)\r\n", s_mv.nRare);
    s_p.logOff = s_mv.logOff; const std::string lg = LogTail(4000); std::string bad; int nb = 0; size_t a = 0;
    while (a < lg.size()) { size_t e = lg.find('\n', a); if (e == std::string::npos) e = lg.size(); if (lg.compare(a, 5, "  >>>") == 0 && nb++ < 60) bad += lg.substr(a, e - a + 1); a = e + 1; }
    WriteFile(s_mv.dir + L"rarezas.txt", (s_mv.rare.empty() ? std::string("ninguna\r\n") : s_mv.rare) + "\r\nLINEAS DEL LOG QUE HABLAN DE UN ERROR DURANTE LA PRUEBA: " + std::to_string(nb) + "\r\n" + bad);
    WriteFile(s_mv.dir + L"RESUMEN.txt", o); WriteFile(s_mv.dir + L"filas.txt", RowsText()); if (!s_mv.csv.empty()) AppendFile(s_mv.dir + L"sonda.csv", s_mv.csv);
    size_t p = 0; int ln = 0; while (p < o.size() && ln++ < 40) { size_t e = o.find("\r\n", p); if (e == std::string::npos) break; if (e > p) Log("prueba en movimiento: %s", o.substr(p, e - p).c_str()); p = e + 2; }
    s_p.status = cut ? "Prueba en movimiento cortada. Todo quedo como estaba." : "Prueba en movimiento lista: diagnostico, carpeta movimiento, RESUMEN.txt";
}
// plan de cuadros de un paso: quieta en cada punto y despues cada velocidad por los mismos puntos
static void MovPlan(const MovSeg& g) {
    s_mv.plan.clear(); auto& P = s_mv.plan; const float sc = s_mv.scale; const bool sun = g.kind == 1;
    static const float kSpeed[4] = { 0.3f, 1.5f, 4.0f, 0.0f };
    auto pt = [&](int c) { MovF m; if (sun) m.sun = 20.0f * c; else m.yaw = 4.0f * sc * (c - 1); m.cp = c; return m; };
    for (int c = 0; c < 3; c++) for (int k = 0; k < (c == 0 ? 50 : 30); k++) { MovF m = pt(c); m.type = 'R'; m.k = k - (c == 0 ? 20 : 0); P.push_back(m); }
    for (int s = 0; s < (sun ? 2 : 4); s++) for (int c = 0; c < 3; c++) {
        const int cc = s == 3 ? 1 : c; const float sg = (c & 1) ? -1.0f : 1.0f;
        for (int k = -18; k <= 16; k++) { MovF m = pt(cc); m.cp = c; const float d = (float)(std::max(k, -12)) * sg;   // 6 cuadros quieta al salir, 12 de carrera, el punto y 4 mas
            if (sun) m.sun += d * (s == 0 ? 0.5f : 2.0f); else if (s == 3) m.pan = d * 0.011f * s_mv.dist * (sc < 1.0f ? sc : 1.0f); else m.yaw += d * kSpeed[s] * sc;
            m.type = 'M'; m.sp = s; m.k = k; P.push_back(m); } }
}
static void MovStepText(int i) {
    const MovSeg& g = kMov[i]; const MovRes& r = s_mv.res[i]; const SunProbe su = g_sunProbe;
    std::string o = MovFmt("PASO %d: %s\r\nCAMARA: %s, a %.1f m de lo que mira\r\nQUE SE CAMBIO: %s\r\n", i + 1, g.name, kCamName[g.cam], s_mv.dist, g.what);
    for (int k = 0; k < g.nSet; k++) { float was = 0; for (auto& x : s_mv.t) if (x.idx == g.set[k].i && x.comp == g.set[k].c) was = x.orig; o += MovFmt("  %c%d: %g -> %g\r\n", "xyzw"[g.set[k].c], g.set[k].i, was, g.set[k].v); }
    if (g.off) o += MovFmt("  shader %016llx del mod: prendido -> apagado\r\n", (unsigned long long)g.off);
    if (g.view > 2) o += MovFmt("  vista prendida: x615 = %d\r\n", g.view);
    o += MovFmt("\r\nCUADROS %d, %.2f ms cada uno (peor %.2f) | GIRO pedido %.0f grados, medido %.0f\r\n", r.frames, r.dt, r.dtMax, r.turnAsk, r.turnGot);
    if (g.kind != 2) { o += MovFmt("RUIDO CON LA CAMARA QUIETA: %.4f\r\nERROR AL MOVER (3 puntos; entre parentesis, cuantos cuadros tarda la imagen en llegar)\r\n", r.noise);
        for (int s = 0; s < 4; s++) if (r.err[s] >= 0) o += MovFmt("  %-32s %.4f  (%.4f, %.4f, %.4f) (%d)\r\n", g.kind == 1 ? (s ? "sol rapido (2 grados por cuadro)" : "sol lento (0.5)") : kMovSp[s], r.err[s], s_mv.errC[s][0], s_mv.errC[s][1], s_mv.errC[s][2], r.lat[s]); }
    else o += MovFmt("SALTOS DE IMAGEN: %d (el mayor %.4f)\r\n", r.jumps, r.jump);
    o += MovFmt("\r\nRAYOS: corrieron en %d de %d cuadros, jugadores perdidos %u, %.2f ms\r\n", r.rays, r.frames, r.loss, s_mv.rt.ms) + RtShadowProbeText() + "\r\n\r\nSOMBRA POR PERSONAJE\r\n" + HeadShadowProbeText()
       + "\r\n\r\nSSS\r\n  cara en textura: " + SkinTexProbeText() + "\r\n  distancias: " + FaceDistProbeText() + "\r\n  cuerpo en textura: " + BodyTexProbeText() + "\r\n";
    if (su.ok) o += MovFmt("\r\nSOL: altura %.1f, rumbo %.0f, cielo a %.1f / %.0f (diferencia %.1f), color (%.2f, %.2f, %.2f) x %.2f, exposicion %.3f\r\n", su.alt, su.az, su.skyAlt, su.skyAz, su.dev, su.col[0], su.col[1], su.col[2], su.col[3], su.ex[0]);
    o += "\r\nFILAS\r\n"; for (int k : { 101, 309, 332, 450, 615, 626, 722, 800, 808, 857 }) if (k < kParamCount) o += RowText(k);
    wchar_t fn[24]; swprintf(fn, 24, L"paso_%02d.txt", i + 1); WriteFile(s_mv.dir + fn, o);
}
static void MovSegEnd() {
    MovRes& r = s_mv.res[s_mv.i]; const MovSeg& g = kMov[s_mv.i];
    if (g.kind != 2) for (int s = 0; s < 4; s++) { float e = 0; int n = 0; for (int c = 0; c < 3; c++) if (s_mv.errC[s][c] < 9.0f) { e += s_mv.errC[s][c]; n++; } if (n) { r.err[s] = e / n; r.lat[s] = s_mv.latC[s][1]; } }
    if (r.frames) r.dt /= r.frames; r.done = true;
    if (r.turnAsk > 20.0f && r.turnGot < 0.4f * r.turnAsk) MovRare(nullptr, MovFmt("la camara giro %.0f grados y se le pidieron %.0f: las medidas de este paso no valen", r.turnGot, r.turnAsk));
    MovStepText(s_mv.i); AppendFile(s_mv.dir + L"sonda.csv", s_mv.csv); s_mv.csv.clear();
    Undo(s_mv.t); g_shaderOff = 0; if (g.kind == 2) FreeCamPhotoPause(true);
    s_mv.i++; s_mv.f = 0;
}
// contadores de este cuadro, un renglon de sonda.csv y lo raro
static void MovMeter(ID3D11Texture2D* frame, const char* step, const MovF& m, float diff, MovRes* r, int cam) {
    const double now = Now(), dt = s_mv.last > 0 ? (now - s_mv.last) * 1000.0 : 0; s_mv.last = now; const float turn = HeadShadowCamTurn(); s_mv.turn += turn; s_mv.grabbed++;
    { float d[3]; for (int k = 0; k < 3; k++) d[k] = g_eyePos[k] - s_mv.eye0[k]; s_mv.move = std::max(s_mv.move, Len3(d)); }
    RtStatus rt; RtShadowGetStatus(rt); const unsigned runs = rt.runs - s_mv.rt.runs, loss = rt.loss - s_mv.rt.loss; s_mv.rt = rt;
    unsigned c[kDcN]; for (int k = 0; k < kDcN; k++) { const unsigned v = g_dbgCnt[k].load(); c[k] = v - s_mv.dc0[k]; s_mv.dc0[k] = v; }
    const SunProbe su = g_sunProbe; const int hs = HeadShadowSlots();
    s_mv.csv += MovFmt("%.3f,%s,%d,%.2f,%.3f,%.3f,%.3f,%.3f,%.2f,%.3f,%.1f,%u,%u,%.2f,%d,%u,%u,%u,%u,%.1f,%.0f,", now - s_mv.t0, Csv(step).c_str(), s_mv.f, dt, turn, g_eyePos[0], g_eyePos[1], g_eyePos[2], m.yaw, m.pan, m.sun, runs, loss, rt.ms, hs,
        c[kDcFaceDraw], c[kDcFaceDrawTex], c[kDcBodyDraw], c[kDcBodyDrawTex], su.alt, su.az) + (diff >= 0 ? MovFmt("%.5f\r\n", diff) : std::string("\r\n"));
    if (!r) return;
    const bool raysOn = g_cfg.live[800][0] > 0.5f || g_cfg.live[808][0] > 0.5f, calm = s_mv.f > 25 && s_mv.grabbed > 3;
    if (calm && r->frames > 20 && dt > 2.5 * r->dt / r->frames && dt > 12.0) MovRare(frame, MovFmt("tiron: el cuadro tardo %.1f ms (lo normal %.1f)", dt, r->dt / r->frames));
    r->frames++; r->dt += dt; if (calm) r->dtMax = std::max(r->dtMax, dt); if (runs) r->rays++; r->loss += loss; r->turnGot += turn;
    if (s_mv.f <= 25) return;
    if (raysOn && !runs) { r->raysMiss++; MovRare(frame, MovFmt("los rayos no corrieron en este cuadro (%s)", rt.fail.empty() ? "sin motivo anotado" : rt.fail.c_str())); }
    if (g_cfg.live[309][0] > 0.5f && hs == 0) MovRare(frame, "ningun jugador con sombra fina por personaje");
    if (cam == kCCara && g_cfg.live[626][0] < 0.5f && c[kDcFaceDraw] > 0 && c[kDcFaceDrawTex] == 0) MovRare(frame, "la cara perdio el SSS en textura");
}
static void MovPresent(IDXGISwapChain* sc, ID3D11Texture2D* frame) {
    if (GetAsyncKeyState(VK_ESCAPE) & 0x8000) { MovFinish(true); return; }
    if (s_mv.part == 1) {   // 1) teclas: 20 cuadros sueltas y 1.2 s apretadas
        if (s_mv.i >= kMovKeyN) { s_mv.part = 2; s_mv.f = 0; s_mv.i = 0; return; }
        const auto& k = kMovKey[s_mv.i]; s_p.status = MovFmt("Prueba en movimiento, teclas %d/%d: %s (Esc corta)", s_mv.i + 1, kMovKeyN, k.n);
        static double t = 0; static float baseMove = 0, baseTurn = 0;
        if (s_mv.f < 20) { KeyInjectOff(); memcpy(s_mv.eye0, g_eyePos, 12); s_mv.move = s_mv.turn = 0; t = Now(); KeyInjectReads(s_mv.rd0); }
        else KeyInjectSet(k.lx, k.ly, 0, 0, k.dirs, 0);
        MovMeter(frame, k.n, MovF(), -1.0f, nullptr, -1); s_mv.f++;
        if (Now() - t < 1.2) return;
        KeyInjectOff(); unsigned rd[4]; KeyInjectReads(rd); if (s_mv.i == 0) { baseMove = s_mv.move; baseTurn = s_mv.turn; }
        const bool mv = s_mv.i > 0 && (s_mv.move > baseMove + 0.10f || s_mv.turn > baseTurn + 1.0f); if (mv) s_mv.keyMoved = true;
        s_mv.keyTxt += MovFmt("  %-36s %.2f m, %.1f grados%s | el juego leyo: teclado de Windows %u, DirectInput %u (buffer %u), mando %u\r\n", k.n, s_mv.move, s_mv.turn, s_mv.i == 0 ? "" : mv ? " -> SE MOVIO" : " -> NO SE MOVIO",
            rd[0] - s_mv.rd0[0], rd[1] - s_mv.rd0[1], rd[2] - s_mv.rd0[2], rd[3] - s_mv.rd0[3]);
        s_mv.i++; s_mv.f = 0; return;
    }
    if (s_mv.part == 2) {   // 2) camara del mod desde la del juego
        s_p.status = "Prueba en movimiento: preparando la camara (Esc corta)"; s_mv.f++;
        if (s_mv.f == 1) { g_cfg.live[346][0] = 0.0f; g_cfg.live[344][2] = 1.0f; if (!s_mv.fcWas) g_cfg.live[344][0] = 1.0f; return; }
        float hp[3], hy = 0, hpt = 0;
        if (!s_sub.home) {
            if (s_mv.f < 30) return;
            if (!FreeCamActive() || !FreeCamGetPose(hp, &hy, &hpt)) { if (s_mv.f > 500) { MovFinish(true); s_p.status = "Prueba en movimiento: la camara libre no arranco (hace falta un partido o una repeticion en pantalla)"; } return; }
            memcpy(s_sub.hp, hp, 12); s_sub.hyaw = hy; s_sub.hpitch = hpt; s_sub.home = true; }
        if (s_mv.f % 15 == 0 && !s_sub.face) { SubjectRefresh(); s_mv.tries++; }
        if (!s_sub.face && s_mv.tries < 20) return;
        FreeCamPhotoPause(true); s_mv.part = 3; s_mv.i = 0; s_mv.f = 0; s_mv.cam = -1; return;
    }
    if (s_mv.i >= kMovN) { MovFinish(false); return; }
    const MovSeg& g = kMov[s_mv.i]; MovRes& r = s_mv.res[s_mv.i];
    if (s_mv.f == 0) {
        SubjectRefresh(); const char* why = ""; if (g.cam != s_mv.cam) { s_mv.camOk = CamApply(g.cam, &why); s_mv.cam = g.cam; memcpy(s_mv.base, s_camSet, 20); memcpy(s_mv.tgt, s_camTgt, 12); }
        if (!s_mv.camOk) { r.skip = true; r.why = *why ? why : "sin esa camara"; s_mv.i++; return; }
        { float d[3]; for (int k = 0; k < 3; k++) d[k] = s_mv.tgt[k] - s_mv.base[k]; s_mv.dist = std::clamp(Len3(d), 0.5f, 80.0f); }
        s_mv.scale = std::clamp((g.cam == kCJuego ? FovNow() : s_lens) / kTestFov, 0.05f, 1.5f);
        for (int k = 0; k < g.nSet; k++) SetVal(s_mv.t, g.set[k].i, g.set[k].c, g.set[k].v);
        SetVal(s_mv.t, 615, 0, g.kind == 2 ? 0.0f : (float)g.view); g_shaderOff = g.off; if (g.kind == 2) FreeCamPhotoPause(false);
        for (auto& e : s_mv.errC) for (float& v : e) v = 9.0f; for (auto& v : s_mv.ref) v.clear(); s_mv.prev.clear(); s_mv.recent.clear(); s_mv.seq = 0; s_mv.last = 0;
        if (g.kind != 2) MovPlan(g); s_p.status = MovFmt("Prueba en movimiento %d/%d: %s (Esc corta)", s_mv.i + 1, kMovN, g.name);
    }
    MovF m; float diff = -1.0f; const float yaw0 = s_mv.base[3];
    if (g.kind == 2) {   // reloj corriendo: la camara sigue al jugador
        const int nf = 150; if (s_mv.f >= nf) { MovSegEnd(); return; }
        if (s_mv.f % 3 == 0) { SubjectRefresh(); const char* why = ""; if (s_sub.face && CamApply(g.cam, &why)) memcpy(s_mv.base, s_camSet, 20); }
        const float A = g.view == 0 ? 0.0f : g.view == 1 ? 10.0f : 30.0f, w = g.view == 1 ? 0.03f : 0.13f; m.yaw = A * sinf(w * (float)s_mv.f);
        SetPoseLog(s_mv.base, s_mv.base[3] + m.yaw * 0.0174533f, s_mv.base[4]);
        if (s_mv.f > 20 && s_mv.f % 3 == 1) { std::vector<float> cap; MenuTestGrab(sc, cap); s_mv.grabbed = 0;
            for (float v : cap) if (!std::isfinite(v)) { MovRare(frame, "numeros rotos (NaN) en la imagen"); break; }
            if (cap.size() == s_mv.prev.size() && !cap.empty()) { diff = MenuTestDiff(s_mv.prev, cap); auto rc = s_mv.recent; std::sort(rc.begin(), rc.end());
                if (rc.size() >= 6 && diff > 0.02f && diff > 4.0f * rc[rc.size() / 2]) { r.jumps++; r.jump = std::max(r.jump, diff); MovRare(frame, MovFmt("salto de imagen %.4f (lo normal %.4f)", diff, rc[rc.size() / 2])); }
                s_mv.recent.push_back(diff); if (s_mv.recent.size() > 9) s_mv.recent.erase(s_mv.recent.begin()); }
            s_mv.prev.swap(cap); }
        if (s_mv.f > 20 && s_mv.f % 10 == 0 && s_mv.seq < 12) MovPhoto(frame, MovFmt("p%02d_secuencia_%02d", s_mv.i + 1, ++s_mv.seq));
    } else {
        if (s_mv.f >= (int)s_mv.plan.size()) { MovSegEnd(); return; }
        // la imagen que esta por salir es de una pose de hace 1 a 3 cuadros: se compara al pasar por el punto y en los 4 cuadros que siguen, y vale la que mas se parece
        m = s_mv.plan[s_mv.f]; float p[3] = { s_mv.base[0] + cosf(yaw0) * m.pan, s_mv.base[1], s_mv.base[2] - sinf(yaw0) * m.pan };
        if (s_mv.f > 0) { const MovF& q = s_mv.plan[s_mv.f - 1]; if (m.type == 'M' && q.type == 'M' && q.k < m.k) r.turnAsk += fabsf(m.yaw - q.yaw); }
        if (g.kind == 1) { float az = g.set[3].v + m.sun; g_cfg.live[101][1] = az; }
        const bool still = m.type == 'R' && (m.k == 25 || m.k == 29), move = m.type == 'M' && m.k >= 0 && m.k <= 4 && !s_mv.ref[m.sp == 3 ? 1 : m.cp].empty();
        if (still || move) { std::vector<float> cap; MenuTestGrab(sc, cap); s_mv.grabbed = 0;
            for (float v : cap) if (!std::isfinite(v)) { MovRare(frame, "numeros rotos (NaN) en la imagen"); break; }
            if (still) { if (m.k == 25) s_mv.ref2 = cap; else { r.noise = std::max(r.noise, MenuTestDiff(s_mv.ref2, cap)); s_mv.ref[m.cp] = cap; if (m.cp == 1) MovPhoto(frame, MovFmt("p%02d_quieta", s_mv.i + 1)); } }
            else { diff = MenuTestDiff(s_mv.ref[m.sp == 3 ? 1 : m.cp], cap); if (diff < s_mv.errC[m.sp][m.cp]) { s_mv.errC[m.sp][m.cp] = diff; s_mv.latC[m.sp][m.cp] = m.k; } } }
        if (m.type == 'M' && m.cp == 1 && m.k == 2 && m.sp >= 1) MovPhoto(frame, MovFmt("p%02d_%s", s_mv.i + 1, m.sp == 1 ? (g.kind == 1 ? "sol_rapido" : "medio") : m.sp == 2 ? "rapido" : "costado"));
        SetPoseLog(p, yaw0 + m.yaw * 0.0174533f, s_mv.base[4]);
    }
    MovMeter(frame, g.name, m, diff, &r, g.cam); s_mv.f++;
}
