// PES21 FX (23/12 tc7k1c) - PRUEBA EN MOVIMIENTO. Se incluye desde pruebacompleta.cpp (usa sus camaras, SetVal / Undo y las fotos).
// Agustin 23/12: "no hay prueba de diagnostico de sombras en movimiento, de rayos, de antialiasing en movimiento?", "mover la camara del juego
// con las flechas, mover la luz", "revisa que mueva correctamente la camara", "prueba de movimiento rapido", "grabaciones, lectura de datos,
// cosas raras, saltos", "archivos de texto con el juego en movimiento con cambios de codigos, de shader, de luces, sol, sombras".
// Las pruebas viejas comparaban fotos de momentos distintos: no decian si algo se rompe AL MOVER. Aca se mide:
//  1) TECLAS: aprieta flechas y analogico y mide cuanto se movio de verdad la camara del juego (metros y grados) y por donde leyo el juego.
//  2) RECORRIDO (23/12, Agustin: "haga un recorrido targeteando a distintos jugadores, moviendo el sol", "varias pasadas por distintos
//     jugadores", "una pasada por la pelota, y usa las camaras reales", "para ver el cuerpo, la camara desde arriba"): por cada jugador una vuelta
//     completa con la camara REAL de la repeticion (Baja o Alta), la cara de cerca y el cuerpo desde arriba; el sol gira, baja y sube. Despues
//     la pelota, Caminando, Jugada y la Baja con la jugada andando. VUELTA = cuanto cambio la imagen al volver al mismo lugar (restos, saltos).
//  3) MISMO CAMINO: girando alrededor del jugador se pasa por 2 puntos, quieta (la referencia) y en movimiento, siempre igual cuadro a cuadro.
//     ERROR AL MOVER = cuanto difiere la imagen que pasa por el punto de la misma imagen quieta, en el centro (el jugador) y sin desenfoque de
//     movimiento (antes la tribuna borrosa tapaba el error de la sombra). Se repite cambiando UNA cosa por vez.
//  4) POR TEMA (23/12, Agustin: "a esta prueba agregale pruebas de otras cosas, como la piel, sss, pelo, sol ... parte de las demas debugs que
//     hicimos y pruebas por tema"): la camara quieta donde se ve cada tema; como esta, con todas las tarjetas del tema apagadas (si la imagen no
//     cambia, el tema NO HACE NADA y se dice), cada vista de depuracion con su leyenda medida, y al final otra vez como estaba (tiene que volver).
// Salida en diagnostico\movimiento_FECHA\: RESUMEN.txt, paso_NN.txt (uno por paso), sonda.csv (un renglon por cuadro), rarezas.txt, fotos\.
void KeyInjectReads(unsigned out[4]); void KeyInjectRescan();   // keyblock.cpp

struct MovSet { int i, c; float v; };
enum { kMvCmp, kMvReal, kMvFace, kMvTop, kMvTopic };   // que hace la camara: comparar, vuelta con la camara real, cara de cerca, desde arriba, quieta por tema
struct MovItem { char kind = 'V'; std::string n; std::vector<MovSet> set; int settle = 16; };   // B como esta, O algo apagado (se mide), S otro estado (sol), V vista de depuracion, E como estaba
bool g_movTour = true, g_movTopic = true, g_movCmp = true;   // que partes corre (casillas del menu, no se guardan)
struct MovSeg { int kind = kMvCmp, cam = kCFrente, view = 0; std::string name, what = "nada"; std::vector<MovSet> set; uint64_t off = 0; std::string key; int who = -1, rep = -1, sun = 0, nf = 90; bool run = false; std::vector<MovItem> it; };   // who -1 = la pelota; rep = camara real; sun 1 gira, 2 baja y sube; run = la jugada anda
struct MovWho { FaceItem f; int idx = -1; std::string face, tex; };
static const char* const kMovRep[4] = { "Baja (cuerpo)", "Alta (rostro o pelota, con zoom)", "Jugada", "Caminando" };
static const char* const kMovSp[3] = { "girando alrededor, como el stick a fondo (1.4 grados por cuadro)", "girando alrededor, rapido (4)", "girando en el lugar (1.4)" };
static const struct { const char* n; int dirs; float lx, ly; } kMovKey[] = { { "sin teclas (cuanto se mueve sola)", 0, 0, 0 }, { "flecha izquierda", 4, 0, 0 }, { "flecha derecha", 8, 0, 0 }, { "flecha arriba", 1, 0, 0 } };
constexpr int kMovKeyN = (int)(sizeof kMovKey / sizeof kMovKey[0]);

struct MovF { float yaw = 0, turn = 0, sun = 0; char type = 0; int sp = 0, cp = 0, k = 0; };   // yaw alrededor de lo que mira, turn en el lugar; type R quieta, M en movimiento, 0 nada
struct MovRes { bool done = false, skip = false; std::string why, aim; float noise = 0, err[3] = { -1, -1, -1 }, loop = -1; int lat[3] = {}; int frames = 0, rays = 0, raysMiss = 0, hsMin = 99; unsigned loss = 0, bd = 0, bt = 0, fd = 0, ft = 0; double dt = 0, dtMax = 0; float turnAsk = 0, turnGot = 0, jump = 0; int jumps = 0; std::string sunTxt, topic; };
struct MovState {
    bool on = false; int part = 0, i = 0, f = 0, tries = 0; std::wstring dir; std::vector<PcTouch> t; double t0 = 0, last = 0;
    float save344[4] = {}, save346 = 0; bool fcWas = false; float base[5] = {}, tgt[3] = {}, dist = 4, scale = 1; int cam = -1, view = 0; bool camOk = false;
    int mbSave = -1, rep0 = -1, repT0 = -1; bool replay = false; float ang0 = 0, zoom = 0; bool angOk = false;
    int itN = 0, itK = 0; double itT0 = 0, itMs = 0;
    std::vector<MovSeg> seg; std::vector<MovRes> res; std::vector<MovWho> who; int left = 0;
    std::vector<MovF> plan; std::vector<float> ref[2], ref2, prev; float errC[3][2] = {}; int latC[3][2] = {};
    RtStatus rt; unsigned dc0[kDcN] = {}, rd0[4] = {}; float eye0[3] = {}, move = 0, turn = 0; int grabbed = 100; std::vector<float> recent;
    std::string askWho; bool askOnly = false; int askWait = 0; int hold = 0; bool wide = false; int faceOwn = -1; float angV = 0, angW = 0; double pauseT = 0;   // jugador pedido desde el panel: parte del nombre o id de la cara
    std::string csv, rare, keyTxt; int nRare = 0, nRarePh = 0, rareF = -1000; bool keyMoved = false; long long logOff = 0;
};
static MovState s_mv;

static std::string MovFmt(const char* f, ...) { char b[1500]; va_list ap; va_start(ap, f); vsnprintf(b, sizeof b, f, ap); va_end(ap); return b; }
static void MovPhoto(ID3D11Texture2D* frame, const std::string& n) { if (!frame) return; EnsureComInit(); AsyncShot(frame, s_mv.dir + L"fotos\\" + Slug(n, 90) + L".jpg"); }
static void MovRare(ID3D11Texture2D* frame, const std::string& what) {   // con tope, y una por asunto cada 30 cuadros
    if (s_mv.nRare >= 200 || PresentNo() - s_mv.rareF < 30) return; s_mv.rareF = PresentNo(); s_mv.nRare++;
    std::string ph; if (s_mv.nRarePh < 24 && frame) { ph = MovFmt("rareza_%02d", ++s_mv.nRarePh); MovPhoto(frame, ph); ph = " | foto fotos\\" + ph + ".jpg"; }
    const char* step = s_mv.part == 1 && s_mv.i < kMovKeyN ? kMovKey[s_mv.i].n : s_mv.part == 3 && s_mv.i < (int)s_mv.seg.size() ? s_mv.seg[s_mv.i].name.c_str() : "preparando";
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
    s_mv.part = s_mv.fcWas || s_reqQuick ? 2 : 1;   // pedida desde el panel sin recorrido: tampoco; con la camara libre ya puesta no se prueban las teclas (el juego no las ve)
    if (s_mv.part == 2) s_mv.keyTxt = s_mv.fcWas ? "  no se probo: la camara libre ya estaba prendida\r\n" : "  no se probo: prueba corta de un jugador\r\n";
    KeyInjectRescan(); RtShadowGetStatus(s_mv.rt); s_mv.on = true; AsyncShotQuality(0.95f);
    s_p.status = "Prueba en movimiento: no toques nada; Esc corta"; Log("prueba en movimiento: inicio (diagnostico\\%ls)", n);
}
static int MovFind(const char* key) { for (int k = 0; k < (int)s_mv.seg.size(); k++) if (s_mv.seg[k].key == key) return k; return -1; }
static std::string MovRowLine(const std::string& what, const MovRes& r) {
    std::string o = MovFmt("  %-46s", what.c_str()); if (!r.done) return o + (r.skip ? "saltado: " + r.why : std::string("no se llego")) + "\r\n";
    for (int k = 0; k < 3; k++) o += r.err[k] < 0 ? std::string("       -") : MovFmt(" %7.4f", r.err[k]);
    return o + MovFmt(" | quieta %.4f | rayos %d de %d cuadros, %u jugadores perdidos | %.1f ms\r\n", r.noise, r.rays, r.frames, r.loss, r.dt);
}
static std::string MovPct(unsigned a, unsigned b) { return b ? MovFmt("%3.0f %%", 100.0 * std::min(a, b) / b) : std::string("  -  "); }
static std::string MovTourLine(const MovSeg& g, const MovRes& r) {
    std::string o = MovFmt("  %-58s", g.name.c_str()); if (!r.done) return o + (r.skip ? "saltado: " + r.why : std::string("no se llego")) + "\r\n";
    o += r.loop < 0 ? std::string("vuelta    -   ") : MovFmt("vuelta %.4f%s", r.loop, r.loop > std::max(0.012f, 3.0f * r.noise) ? " (!)" : "");
    o += MovFmt(" | saltos %d | SSS cuerpo %s, cara %s | sombras finas %s | rayos perdidos %u | %.1f ms (peor %.1f)", r.jumps, MovPct(r.bt, r.bd).c_str(), MovPct(r.ft, r.fd).c_str(), r.hsMin > 90 ? "-" : MovFmt("%d", r.hsMin).c_str(), r.loss, r.dt, r.dtMax);
    return o + (r.sunTxt.empty() ? "" : "\r\n      " + r.sunTxt) + "\r\n";
}
static std::string MovVerdict(const char* t, const char* ka, const char* kb) {   // ka = como esta, kb = sin eso
    const int a = MovFind(ka), b = MovFind(kb); if (a < 0 || b < 0 || !s_mv.res[a].done || !s_mv.res[b].done) return MovFmt("  %s: sin medir\r\n", t);
    const MovRes &A = s_mv.res[a], &B = s_mv.res[b]; float x = 0, y = 0; int n = 0; for (int k = 0; k < 3; k++) if (A.err[k] >= 0 && B.err[k] >= 0) { x += A.err[k]; y += B.err[k]; n++; } if (!n) return MovFmt("  %s: sin medir\r\n", t);
    x /= n; y /= n; const float nz = std::max(A.noise, B.noise), tol = std::max(0.0008f, nz);
    if (nz > 0.03f) return MovFmt("  %s: NO SE PUEDE DECIR, la imagen quieta ya cambia sola %.4f\r\n", t, nz);
    return MovFmt("  %s: error al mover %.4f; sin eso %.4f -> %s\r\n", t, x, y, y - x > tol ? "SIRVE (menos error al mover)" : x - y > tol ? "EMPEORA al mover" : "no se nota la diferencia en esta escena");
}
static void MovMblur(bool off) {   // comparar sin desenfoque de movimiento; no se guarda en el ini
    if (off && s_mv.mbSave < 0) { s_mv.mbSave = g_cfg.camNoMblur; g_cfg.camNoMblur = 1; } else if (!off && s_mv.mbSave >= 0) { g_cfg.camNoMblur = s_mv.mbSave; s_mv.mbSave = -1; } }
static void MovFinish(bool cut) {
    KeyInjectOff(); Undo(s_mv.t); g_shaderOff = 0; MovMblur(false); FreeCamPhotoPause(false); FreeCamClockOverride(-1.0f); FreeCamTestLens(-1.0f, -1.0f);
    if (s_mv.rep0 >= 0) ReplayCamSet(s_mv.rep0, s_mv.repT0); FreeCamTestHold(false);
    memcpy(g_cfg.live[344], s_mv.save344, 16); g_cfg.live[346][0] = s_mv.save346; AsyncShotQuality(0.9f); s_mv.on = false; EndSound(cut);
    std::string o = MovFmt("PRUEBA EN MOVIMIENTO%s, duro %.0f s, version %s\r\n\r\n", cut ? " (CORTADA)" : "", Now() - s_mv.t0, __DATE__ " " __TIME__);
    o += "1) LAS TECLAS MUEVEN LA CAMARA DEL JUEGO?\r\n" + s_mv.keyTxt;
    o += "\r\n2) RECORRIDO. VUELTA = cuanto cambio la imagen al volver al mismo lugar (0 = igual; (!) = quedo algo distinto)\r\n";
    for (int k = 0; k < (int)s_mv.seg.size(); k++) if (s_mv.seg[k].kind != kMvCmp && s_mv.seg[k].kind != kMvTopic) o += MovTourLine(s_mv.seg[k], s_mv.res[k]);
    o += "\r\n3) CARAS DEL RECORRIDO (una textura SIN MIPMAPS se ve aspera y titila de lejos)\r\n";
    for (auto& w : s_mv.who) o += MovFmt("  %u %s | cara %s | %s\r\n", w.f.id, w.f.name, w.face.empty() ? "?" : w.face.c_str(), w.tex.empty() ? "sin datos de texturas" : w.tex.c_str());
    o += "\r\n3b) POR TEMA. CAMBIA = cuanto cambia la imagen al apagarlo (0 = nada)\r\n";
    for (int k = 0; k < (int)s_mv.seg.size(); k++) if (s_mv.seg[k].kind == kMvTopic) o += "  " + s_mv.seg[k].name + "\r\n" + (s_mv.res[k].skip ? "    saltado: " + s_mv.res[k].why + "\r\n" : s_mv.res[k].topic.empty() ? std::string("    no se llego\r\n") : s_mv.res[k].topic);
    o += "\r\n4) QUE ARREGLA Y QUE ROMPE AL MOVER (mismo camino, una cosa por vez, solo el centro de la imagen)\r\n";
    o += MovVerdict("Lumen", "cuerpo", "lumen") + MovVerdict("antialiasing del mod", "cuerpo", "taa") + MovVerdict("SSS del cuerpo", "cuerpo", "ssscuerpo") + MovVerdict("SSS de la cara en textura", "cara", "ssscara");
    o += "\r\n5) ERROR AL MOVER DE CADA PASO (0 = igual que quieta). Columnas: alrededor normal, alrededor rapido, en el lugar\r\n";
    for (int k = 0; k < (int)s_mv.seg.size(); k++) if (s_mv.seg[k].kind == kMvCmp) o += MovRowLine(s_mv.seg[k].name, s_mv.res[k]);
    o += MovFmt("\r\n6) COSAS RARAS: %d (rarezas.txt)\r\n", s_mv.nRare);
    s_p.logOff = s_mv.logOff; const std::string lg = LogTail(4000); std::string bad; int nb = 0; size_t a = 0;
    while (a < lg.size()) { size_t e = lg.find('\n', a); if (e == std::string::npos) e = lg.size(); if (lg.compare(a, 5, "  >>>") == 0 && nb++ < 60) bad += lg.substr(a, e - a + 1); a = e + 1; }
    WriteFile(s_mv.dir + L"rarezas.txt", (s_mv.rare.empty() ? std::string("ninguna\r\n") : s_mv.rare) + "\r\nLINEAS DEL LOG QUE HABLAN DE UN ERROR DURANTE LA PRUEBA: " + std::to_string(nb) + "\r\n" + bad);
    WriteFile(s_mv.dir + L"RESUMEN.txt", o); WriteFile(s_mv.dir + L"filas.txt", RowsText()); if (!s_mv.csv.empty()) AppendFile(s_mv.dir + L"sonda.csv", s_mv.csv);
    size_t p = 0; int ln = 0; while (p < o.size() && ln++ < 160) { size_t e = o.find("\r\n", p); if (e == std::string::npos) break; if (e > p) Log("prueba en movimiento: %s", o.substr(p, e - p).c_str()); p = e + 2; }
    s_p.status = cut ? "Prueba en movimiento cortada. Todo quedo como estaba." : "Prueba en movimiento lista: diagnostico, carpeta movimiento, RESUMEN.txt";
}
// solo el centro de la imagen (donde esta el jugador): la tribuna no cuenta
static float MovDiff(const std::vector<float>& a, const std::vector<float>& b) {
    if (a.size() != 128 * 72 || b.size() != a.size()) return 9.0f; std::vector<float> x, y; x.reserve(48 * 66); y.reserve(48 * 66);
    for (int r = 3; r < 69; r++) for (int c = 40; c < 88; c++) { x.push_back(a[r * 128 + c]); y.push_back(b[r * 128 + c]); } return MenuTestDiff(x, y); }
// plan de cuadros de comparar: quieta en cada punto y despues cada velocidad por los mismos puntos
static void MovPlan(int lead) {
    s_mv.plan.clear(); auto& P = s_mv.plan; const float sc = s_mv.scale; static const float kSpeed[3] = { 1.4f, 4.0f, 1.4f };
    auto pt = [&](int c) { MovF m; m.yaw = c ? 12.0f : -12.0f; m.cp = c; return m; };
    for (int c = 0; c < 2; c++) for (int k = c ? 0 : -lead; k < 30; k++) { MovF m = pt(c); m.type = 'R'; m.k = k; P.push_back(m); }
    for (int s = 0; s < 3; s++) for (int c = 0; c < 2; c++) for (int k = -15; k <= 6; k++) {   // 3 cuadros quieta al salir, 12 de carrera, el punto y 6 mas
        MovF m = pt(c); const float d = (float)std::max(k, -12) * (c ? -1.0f : 1.0f) * kSpeed[s]; if (s == 2) m.turn = d * sc; else m.yaw += d; m.type = 'M'; m.sp = s; m.k = k; P.push_back(m); }
}
static int MovSegFrames(const MovSeg& g) { if (g.kind == kMvTopic) { int n = 0; for (auto& e : g.it) n += e.settle; return n; } return g.kind == kMvCmp ? 60 + 20 + 132 : 33 + g.nf; }
// ---- por tema: donde se mira, que tarjetas entran (las de la prueba por tema: kTemas) y que vistas
struct MovVw { int i, c; float v; const char* n; };
static void MovTopic(const char* name, const char* slug, int cam, int who, std::vector<MovItem> more, std::initializer_list<MovVw> views, std::vector<MovSet> hold = {}) {
    MovSeg g; g.kind = kMvTopic; g.cam = cam; g.who = who; g.name = name; g.what = "ver los renglones de abajo"; g.key = slug;
    auto item = [&](char k, const std::string& n, std::vector<MovSet> set, int settle) { MovItem m; m.kind = k; m.n = n; m.set = hold; m.set.insert(m.set.end(), set.begin(), set.end()); m.settle = settle; g.it.push_back(m); };
    item('B', "como esta", {}, hold.empty() ? 45 : 90);
    int tema = -1; for (int k = 0; k < kTemaN; k++) if (!strcmp(kTemas[k].slug, slug)) tema = k;
    if (tema >= 0) { std::vector<MovSet> off; int cards = 0;
        for (auto& gr : g_cfg.groups) { if (!TemaHasGroup(tema, gr)) continue; cards++; if (gr.tIdx < 0 || gr.tIdx >= kParamCount || gr.tIdx == 344 || gr.tIdx == 346 || g_cfg.live[gr.tIdx][gr.tComp] < 0.5f) continue; off.push_back({ gr.tIdx, gr.tComp, 0.0f }); }
        if (!off.empty()) item('O', MovFmt("sus %d tarjetas prendidas apagadas (de %d)", (int)off.size(), cards), off, 40); }
    for (auto& m : more) item(m.kind, m.n, m.set, m.settle);
    for (auto& v : views) item('V', v.n, { { v.i, v.c, v.v } }, v.i == 12 || v.i == 641 ? 26 : 16);
    item('E', "otra vez como estaba", {}, 40); s_mv.seg.push_back(g);
}
static MovItem MovOff(const char* n, std::vector<MovSet> s) { MovItem m; m.kind = 'O'; m.n = n; m.set = std::move(s); m.settle = 40; return m; }
static void MovTopics() {
    int w2 = -1; for (int i = 1; i < (int)s_mv.who.size() && w2 < 0; i++) if (s_mv.who[i].tex.find("SIN MIPMAPS") != std::string::npos) w2 = i;   // ademas del primero, una cara con texturas sin mipmaps
    if (w2 < 0 && s_mv.who.size() > 1) w2 = 1;
    for (int k = 0; k < 2; k++) { const int w = k ? w2 : 0; if (w < 0) continue; const std::string nm = s_mv.who[w].f.name[0] ? std::string(" (") + s_mv.who[w].f.name + ")" : std::string();
        MovTopic(("PIEL" + nm).c_str(), "piel", kCCara, w, { MovOff("sin el arreglo de caras convertidas", { { 860, 0, 0 } }) }, { { 615, 0, 22, "material: aspereza" }, { 615, 0, 12, "brillo solo" }, { 429, 0, 3, "normales" }, { 429, 0, 5, "color de la textura" }, { 615, 0, 7, "micro sombras" } });
        MovTopic(("SSS CARA" + nm).c_str(), "sss", kCCara, w, { MovOff("sin SSS en textura de la cara", { { 626, 0, 1 } }) }, { { 615, 0, 16, "SSS alcance por zona" }, { 615, 0, 17, "SSS contra luz directa" }, { 615, 0, 18, "SSS capas del perfil" }, { 615, 0, 19, "grosor de la cara" }, { 12, 3, 9, "luz que cruza la piel" } }); }
    MovTopic("SSS CUERPO", "torso", kCFrente, 0, { MovOff("sin SSS en textura del cuerpo", { { 722, 0, 1 } }) }, { { 615, 0, 16, "SSS alcance por zona" }, { 615, 0, 24, "translucidez del material" }, { 12, 3, 13, "que piel trata el SSS" } });
    MovTopic("PELO, CEJAS Y BARBA", "pelo", kCPelo, 0, { MovOff("sin la pasada propia del pelo", { { 802, 0, 0 } }) }, { { 802, 3, 1, "que dibuja la pasada propia" }, { 802, 3, 2, "luz del juego" }, { 802, 3, 4, "color de la hebra" }, { 802, 3, 6, "luz propia sola" }, { 641, 1, 1, "direccion de cada hebra" }, { 641, 1, 3, "luz por hebra" }, { 75, 2, 1, "cejas: hebras" } });
    MovTopic("OJOS Y PESTANAS", "ojos", kCOjos, 0, {}, { { 641, 0, 1, "pupila e iris" }, { 641, 0, 2, "luz que recibe cada ojo" } });
    MovTopic("BOCA (abierta a fondo)", "boca", kCCara, 0, {}, { { 18, 2, 1, "zonas de la boca" }, { 615, 0, 1, "oclusion final" } }, { { 347, 0, 1 } });
    MovTopic("KITS Y ROPA", "kits", kCTorso, 0, {}, { { 429, 0, 3, "normales" }, { 519, 0, 1, "traspaso: ropa contra el cuerpo" }, { 615, 0, 7, "micro sombras" } });
    MovTopic("PIERNAS Y BOTINES", "torso", kCPies, 0, {}, { { 429, 0, 3, "normales" }, { 526, 0, 4, "sombra de contacto: que la proyecta" }, { 615, 0, 6, "capsulas" } });
    MovTopic("SOMBRAS", "sombras", kCFrente, 0, {}, { { 615, 0, 10, "sombra del sol que llega" }, { 615, 0, 13, "sombra del juego contra la del mapa" }, { 614, 0, 1, "sombra por personaje" }, { 12, 3, 6, "cascadas" }, { 12, 3, -3, "resolucion de la sombra" }, { 615, 0, 1, "oclusion final" }, { 615, 0, 5, "GTAO sola" } });
    MovTopic("LUZ, LUMEN Y RAYOS", "luz", kCFrente, 0, { MovOff("sin rayos de sombra", { { 800, 0, 0 } }), MovOff("sin Lumen (luz de ambiente con rayos)", { { 808, 0, 0 } }) }, { { 12, 3, 14, "rayos contra el mapa del juego" }, { 12, 3, 15, "luz de ambiente con rayos" }, { 12, 3, 2, "rebote de luz" }, { 615, 0, 2, "ambiente o sol" }, { 615, 0, 11, "luz difusa sin texturas" } });
    {   // el sol en 6 lugares, y con y sin la cuenta del sol real (fila 858)
        std::vector<MovItem> v; auto sun = [&](float az, float el, bool real, const char* n) { MovItem m; m.kind = 'S'; m.n = n; m.settle = 40; m.set = { { 101, 0, 1 }, { 450, 0, 1 }, { 450, 1, 0 }, { 450, 3, 0 }, { 455, 1, 0 }, { 455, 2, 0 }, { 101, 1, az }, { 101, 2, el }, { 858, 0, real ? 1.0f : 0.0f } }; v.push_back(m); };
        sun(110, 60, true, "sol libre a 60 grados"); sun(110, 30, true, "sol libre a 30 grados"); sun(110, 8, true, "sol libre a 8 grados"); sun(110, 8, false, "a 8 grados sin la cuenta del sol real"); sun(290, 30, true, "sol del lado contrario, a 30 grados"); sun(200, 15, true, "sol de costado, a 15 grados"); sun(110, 60, false, "a 60 grados sin la cuenta del sol real");
        MovTopic("SOL", "", kCFrente, 0, v, { { 12, 3, 8, "angulo del sol" }, { 12, 3, 10, "luz del sol sin texturas" }, { 12, 3, 11, "luz volumetrica" } }); }
    MovTopic("PASTO Y CANCHA", "pasto", kCPasto, 0, {}, { { 107, 3, 3, "normal de la hoja" }, { 107, 3, 4, "lejos y cerca" }, { 107, 3, 5, "sombra real en las hojas" }, { 615, 0, 14, "sombra entre hojas" }, { 615, 0, 15, "luz en las puntas" } });
    MovTopic("REDES DE LOS ARCOS", "redes", kCRed, 0, {}, {});
    MovTopic("ANTIALIASING Y NITIDEZ", "antialiasing", kCFrente, 0, {}, { { 641, 3, 1, "bordes que suaviza" }, { 641, 3, 3, "mezcla con el cuadro anterior" } });
    MovTopic("COLOR Y POST", "post", kCJuego, 0, {}, {});
    MovTopic("ESTADIO Y PUBLICO", "estadio", kCLejos, 0, {}, { { 12, 3, 5, "nubes" } });
}
// a quien se visita (los mas cerca de la pelota; antes los que tienen texturas de cara sin mipmaps) y la lista de pasos
// (23/12) la textura de cara de un jugador: la mas cercana, y solo si ese jugador es tambien el mas cercano a ella. Antes se quedaba con la
// ultima a menos de 0.6 m: con dos jugadores pegados (Dibu y otro en el area) la prueba seguia al otro
static std::string MovFaceOf(const FaceItem* L, int n, const float* c) {
    FaceHud H[40]; const int nh = FaceDistHud(H, 40); int b = -1; float bd = 0.6f;
    for (int k = 0; k < nh; k++) { const float d = hypotf(H[k].p[0] - c[0], H[k].p[2] - c[2]); if (d < bd) { bd = d; b = k; } }
    if (b < 0) return "";
    for (int i = 0; i < n; i++) if (hypotf(H[b].p[0] - L[i].c[0], H[b].p[2] - L[i].c[2]) < bd - 0.01f) return "";
    return H[b].id;
}
// (24/12, Agustin: "veo que todavia tiene problemas para seguir caras") LA CABEZA GUARDADA PUEDE SER VIEJA: el juego no anima a los que no se ven, y el
// jugador siguio corriendo hasta la pausa; la camara iba a donde habia estado. El visor de la repeticion si sabe donde esta cada uno ahora (1..22).
// HeadVisorTick (exprbones.cpp) anota que numero del visor es cada personaje; MovAim da la cara solo si es de ahora, y si no el lugar
static float s_aimOff = -1.0f;   // a cuanto del jugador estaba la cabeza guardada (m), para el registro
static int MovAim(int who) {   // 1 la cara de ahora, 0 solo el lugar del jugador, -1 nada
    MovWho& w = s_mv.who[who]; if (const int ix = HeadVisor(w.f.node); ix > 0) w.idx = ix;
    float c[3], fw[3], up[3], tp[3]; double age = 1e9; const bool has = ExprHeadNow(w.f.node, c, fw, up, &age) && FinitePt(c) && Len3(fw) > 0.5f, at = w.idx > 0 && ReplayCamPos(w.idx, tp) && FinitePt(tp);
    s_aimOff = has && at ? hypotf(c[0] - tp[0], c[2] - tp[2]) : -1.0f; s_sub.lock = w.f.node; const bool now = has && (age < 0.3 || Now() - age >= s_mv.pauseT) && c[1] > 0.3f && c[1] < 2.4f;
    if (now && (!at || hypotf(c[0] - tp[0], c[2] - tp[2]) < 1.0f)) { memcpy(s_sub.c, c, 12); memcpy(s_sub.fw, fw, 12); memcpy(s_sub.up, up, 12); s_sub.face = true; return 1; }
    if (!at) return -1;
    s_sub.c[0] = tp[0]; s_sub.c[1] = 1.62f; s_sub.c[2] = tp[2]; if (has) { memcpy(s_sub.fw, fw, 12); memcpy(s_sub.up, up, 12); } else { s_sub.fw[0] = 1; s_sub.fw[1] = s_sub.fw[2] = 0; s_sub.up[0] = s_sub.up[2] = 0; s_sub.up[1] = 1; }
    s_sub.face = true; return 0; }
static void MovBuild() {
    s_mv.who.clear(); s_mv.seg.clear(); FaceItem L[64], A[64]; const int na = ExprFaceList(A, 64, true); int n = ExprFaceList(L, 64); float ref[3] = { 0, 0, 0 }; if (s_sub.face) memcpy(ref, s_sub.c, 12); else if (s_sub.ball) memcpy(ref, s_sub.b, 12);
    if (!s_mv.askWho.empty()) for (int k = 0; k < na && n < 64; k++) if (FaceItemIs(A[k], s_mv.askWho) || MovFaceOf(A, na, A[k].c) == s_mv.askWho) {   // el pedido vale aunque este agachado, en el piso o sin verse hace rato
        bool in = false; for (int i = 0; i < n; i++) in = in || L[i].node == A[k].node; if (!in) { L[n++] = A[k]; Log("prueba en movimiento: %u %s se agrega aunque no este de pie (cabeza a %.2f m, dato de hace %.0f s)", A[k].id, A[k].name, A[k].c[1], A[k].age); } }
    std::vector<std::pair<float, MovWho>> v; int bare = 0; bool found = false;
    for (int i = 0; i < n; i++) { MovWho w; w.f = L[i]; float d = hypotf(L[i].c[0] - ref[0], L[i].c[2] - ref[2]);
        w.face = MovFaceOf(A, na, L[i].c); if (!w.face.empty()) w.tex = CarasTexInfo(w.face);
        const bool asked = !s_mv.askWho.empty() && (w.face == s_mv.askWho || FaceItemIs(w.f, s_mv.askWho)); if (asked) { found = true; Log("prueba en movimiento: '%s' es %u %s, cara %s", s_mv.askWho.c_str(), w.f.id, w.f.name, w.face.empty() ? "sin dato" : w.face.c_str()); } else if (s_mv.askOnly) continue;
        if (asked) d = -2000.0f; else if (w.f.node == s_sub.lock) d = -1000.0f; else if (w.tex.find("SIN MIPMAPS") != std::string::npos && bare < 2) { bare++; d -= 100.0f; } v.push_back({ d, w }); }
    if (!s_mv.askWho.empty()) Log("prueba en movimiento: jugador pedido '%s' %s", s_mv.askWho.c_str(), found ? "encontrado" : ("NO ESTA en la cancha; con dato: " + ExprFaceListText()).c_str());
    std::sort(v.begin(), v.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
    int m0 = -1, t0 = -1; s_mv.replay = ReplayCamGet(&m0, &t0); if (s_mv.replay && m0 <= 3) { s_mv.rep0 = m0; s_mv.repT0 = t0; } else s_mv.replay = false;
    for (auto& x : v) { if (s_mv.who.size() >= 5) break; float p[3]; for (int i = 1; i < 23; i++) if (ReplayCamPos(i, p) && hypotf(p[0] - x.second.f.c[0], p[2] - x.second.f.c[2]) < 0.8f) x.second.idx = i; s_mv.who.push_back(x.second); }
    auto add = [&](int kind, int who, int rep, int sun, int nf, bool run, const std::string& name, const std::string& what) { MovSeg g; g.kind = kind; g.who = who; g.rep = rep; g.sun = sun; g.nf = nf; g.run = run; g.name = name; g.what = what;
        if (sun) g.set = { { 101, 0, 1 }, { 450, 0, 1 }, { 450, 1, 0 }, { 101, 1, 110 }, { 101, 2, sun == 2 ? 50.0f : 35.0f }, { 450, 3, 0 }, { 455, 1, 0 }, { 455, 2, 0 } }; s_mv.seg.push_back(g); };
    static const char* kSun[3] = { "", ", el sol da la vuelta", ", el sol baja y sube" };
    if (g_movTour) {
    for (int i = 0; i < (int)s_mv.who.size(); i++) { const FaceItem& f = s_mv.who[i].f; const std::string nm = f.name[0] ? f.name : MovFmt("jugador %u", f.id); const int su = i % 3;
        if (s_mv.replay) add(kMvReal, i, i & 1, su, 90, false, nm + ": camara " + kMovRep[i & 1] + " real, vuelta entera" + kSun[su], kSun[su]);
        add(kMvFace, i, -1, 0, 60, false, nm + ": cara de cerca", "nada"); add(kMvTop, i, -1, (i + 1) % 3, 72, false, nm + ": cuerpo desde arriba" + kSun[(i + 1) % 3], kSun[(i + 1) % 3]); }
    if (s_mv.replay) add(kMvReal, -1, 0, 0, 90, false, "la pelota: camara Baja (cuerpo) real, vuelta entera", "nada");
    { float b[3]; if (ReplayCamPos(0, b) || PitchBallPosFresh(b, 1.0)) add(kMvTop, -1, -1, 1, 72, false, "la pelota: desde arriba, el sol da la vuelta", "el sol da la vuelta"); }
    if (s_mv.replay && !s_mv.who.empty()) { add(kMvReal, 0, 3, 0, 60, false, "camara Caminando real, mira a los costados", "nada");
        add(kMvReal, 0, 0, 0, 90, true, "la jugada anda: camara Baja (cuerpo) real siguiendo al jugador", "reloj de la repeticion"); add(kMvReal, -1, 2, 0, 90, true, "la jugada anda: camara Jugada real", "reloj de la repeticion"); }
    }
    if (g_movTopic && !s_mv.who.empty()) MovTopics();
    if (g_movCmp) {
    auto cmp = [&](const char* key, int cam, int view, const char* name, const char* what, std::vector<MovSet> set, int rep) { MovSeg g; g.key = key; g.cam = cam; g.view = view; g.name = name; g.what = what; g.set = std::move(set); g.rep = rep; g.who = 0; s_mv.seg.push_back(g); };
    cmp("cuerpo", kCFrente, 0, "cuerpo: todo como esta", "nada", {}, -1);
    cmp("sombra", kCFrente, 10, "sombra: como esta", "nada (vista de la sombra del sol que llega)", {}, -1);
    cmp("lumen", kCFrente, 0, "luz: sin Lumen", "luz de ambiente con rayos apagada", { { 808, 0, 0 } }, -1);
    cmp("taa", kCFrente, 0, "bordes: antialiasing original del juego", "antialiasing del mod apagado", { { 332, 3, 0 } }, -1);
    cmp("ssscuerpo", kCFrente, 0, "cuerpo: sin SSS de brazos y piernas", "SSS en textura del cuerpo apagado", { { 722, 0, 1 } }, -1);
    cmp("cara", kCCara, 0, "cara: todo como esta", "nada", {}, -1);
    cmp("ssscara", kCCara, 0, "cara: sin SSS en textura", "SSS en textura de la cara apagado (queda el de pantalla)", { { 626, 0, 1 } }, -1);
    if (s_mv.replay && !s_mv.who.empty() && s_mv.who[0].idx > 0) { cmp("real", kCJuego, 0, "camara Baja (cuerpo) real: todo como esta", "nada", {}, 0); cmp("realsombra", kCJuego, 10, "camara Baja (cuerpo) real: sombra como esta", "nada (vista de la sombra)", {}, 0); }
    }
    s_mv.res.assign(s_mv.seg.size(), MovRes()); s_mv.left = 0; for (auto& g : s_mv.seg) s_mv.left += MovSegFrames(g);
    Log("prueba en movimiento: %d jugadores, %d pasos, %d cuadros; camara real de la repeticion %s", (int)s_mv.who.size(), (int)s_mv.seg.size(), s_mv.left, s_mv.replay ? "si" : "NO (solo se puede dentro de una repeticion)");
}
static void MovStepText(int i) {
    const MovSeg& g = s_mv.seg[i]; const MovRes& r = s_mv.res[i]; const SunProbe su = g_sunProbe;
    std::string o = MovFmt("PASO %d: %s\r\nCAMARA: %s, a %.1f m de lo que mira\r\nQUE SE CAMBIO: %s\r\n", i + 1, g.name.c_str(), g.rep >= 0 ? MovFmt("la %s real de la repeticion", kMovRep[g.rep]).c_str() : g.kind == kMvCmp ? kCamName[g.cam] : "la del mod", s_mv.dist, g.what.c_str());
    for (auto& e : g.set) { float was = 0; for (auto& x : s_mv.t) if (x.idx == e.i && x.comp == e.c) was = x.orig; o += MovFmt("  %c%d: %g -> %g\r\n", "xyzw"[e.c], e.i, was, e.v); }
    if (g.view > 2) o += MovFmt("  vista prendida: x615 = %d\r\n", g.view);
    o += MovFmt("\r\nCUADROS %d, %.2f ms cada uno (peor %.2f) | GIRO pedido %.0f grados, medido %.0f\r\n", r.frames, r.dt, r.dtMax, r.turnAsk, r.turnGot);
    if (g.kind == kMvCmp) { o += MovFmt("RUIDO CON LA CAMARA QUIETA: %.4f\r\nERROR AL MOVER (2 puntos; entre parentesis, cuantos cuadros tarda la imagen en llegar)\r\n", r.noise);
        for (int s = 0; s < 3; s++) if (r.err[s] >= 0) o += MovFmt("  %-66s %.4f  (%.4f, %.4f) (%d)\r\n", kMovSp[s], r.err[s], s_mv.errC[s][0], s_mv.errC[s][1], r.lat[s]); }
    else if (g.kind == kMvTopic) o += r.topic;
    else o += MovTourLine(g, r) + MovFmt("SALTOS DE IMAGEN: %d (el mayor %.4f)\r\n", r.jumps, r.jump);
    if (g.who >= 0 && g.who < (int)s_mv.who.size()) { const MovWho& w = s_mv.who[g.who]; o += MovFmt("\r\nJUGADOR: %u %s | cara %s | %s\r\n", w.f.id, w.f.name, w.face.empty() ? "?" : w.face.c_str(), w.tex.empty() ? "sin datos de texturas" : w.tex.c_str()); }
    if (!r.aim.empty()) o += "PUNTERIA: " + r.aim + "\r\n";
    o += MovFmt("\r\nRAYOS: corrieron en %d de %d cuadros, jugadores perdidos %u, %.2f ms\r\n", r.rays, r.frames, r.loss, s_mv.rt.ms) + RtShadowProbeText() + "\r\n\r\nSOMBRA POR PERSONAJE\r\n" + HeadShadowProbeText()
       + "\r\n\r\nSSS\r\n  cara en textura: " + SkinTexProbeText() + "\r\n  distancias: " + FaceDistProbeText() + "\r\n  cuerpo en textura: " + BodyTexProbeText() + "\r\n";
    if (su.ok) o += MovFmt("\r\nSOL: altura %.1f, rumbo %.0f, cielo a %.1f / %.0f (diferencia %.1f), color (%.2f, %.2f, %.2f) x %.2f, exposicion %.3f\r\n", su.alt, su.az, su.skyAlt, su.skyAz, su.dev, su.col[0], su.col[1], su.col[2], su.col[3], su.ex[0]);
    o += "\r\nFILAS\r\n"; for (int k : { 101, 309, 332, 450, 615, 626, 722, 800, 808, 857, 858, 859 }) if (k < kParamCount) o += RowText(k);
    if (g.kind == kMvFace && !g_dbgInvReq.load()) o += "\r\n" + DbgInvText() + "\r\n";
    wchar_t fn[24]; swprintf(fn, 24, L"paso_%02d.txt", i + 1); WriteFile(s_mv.dir + fn, o);
}
static void MovSkip(const std::string& why) { MovRes& r = s_mv.res[s_mv.i]; r.skip = true; r.why = why; Undo(s_mv.t); s_mv.left -= MovSegFrames(s_mv.seg[s_mv.i]); s_mv.i++; s_mv.f = 0; }
static void MovSegEnd() {
    MovRes& r = s_mv.res[s_mv.i]; const MovSeg& g = s_mv.seg[s_mv.i];
    if (g.kind == kMvCmp) for (int s = 0; s < 3; s++) { float e = 0; int n = 0; for (int c = 0; c < 2; c++) if (s_mv.errC[s][c] < 8.0f) { e += s_mv.errC[s][c]; n++; } if (n) { r.err[s] = e / n; r.lat[s] = s_mv.latC[s][1]; } }
    if (r.frames) r.dt /= r.frames; r.done = true;
    if (g.kind == kMvFace && g.who >= 0) { MovWho& w = s_mv.who[g.who]; FaceItem L[64]; const int n = ExprFaceList(L, 64, true); const std::string id = MovFaceOf(L, n, w.f.c); if (!id.empty()) { w.face = id; w.tex = CarasTexInfo(id); } }
    if (g.kind == kMvFace && !s_mv.wide && r.frames > 30 && r.fd * 2 < (unsigned)r.frames) MovRare(nullptr, MovFmt("la cara casi no paso por el shader de piel del mod: %u dibujos en %d cuadros (quien la dibuja: inventario de paso_%02d.txt)", r.fd, r.frames, s_mv.i + 1));
    if (r.turnAsk > 20.0f && r.turnGot < 0.4f * r.turnAsk) MovRare(nullptr, MovFmt("la camara giro %.0f grados y se le pidieron %.0f: las medidas de este paso no valen", r.turnGot, r.turnAsk));
    MovStepText(s_mv.i); AppendFile(s_mv.dir + L"sonda.csv", s_mv.csv); s_mv.csv.clear();
    Undo(s_mv.t); g_shaderOff = 0; MovMblur(false); if (g.run) { FreeCamPhotoPause(true); s_mv.pauseT = Now() + 0.1; }
    s_mv.left -= MovSegFrames(g); s_mv.i++; s_mv.f = 0;
}
// contadores de este cuadro, un renglon de sonda.csv y lo raro
static void MovMeter(ID3D11Texture2D* frame, const char* step, const MovF& m, float diff, MovRes* r, int cam) {
    const double now = Now(), dt = s_mv.last > 0 ? (now - s_mv.last) * 1000.0 : 0; s_mv.last = now; const float turn = HeadShadowCamTurn(); s_mv.turn += turn; s_mv.grabbed++;
    { float d[3]; for (int k = 0; k < 3; k++) d[k] = g_eyePos[k] - s_mv.eye0[k]; s_mv.move = std::max(s_mv.move, Len3(d)); }
    RtStatus rt; RtShadowGetStatus(rt); const unsigned runs = rt.runs - s_mv.rt.runs, loss = rt.loss - s_mv.rt.loss; s_mv.rt = rt;
    unsigned c[kDcN]; for (int k = 0; k < kDcN; k++) { const unsigned v = g_dbgCnt[k].load(); c[k] = v - s_mv.dc0[k]; s_mv.dc0[k] = v; }
    const SunProbe su = g_sunProbe; const int hs = HeadShadowSlots();
    s_mv.csv += MovFmt("%.3f,%s,%d,%.2f,%.3f,%.3f,%.3f,%.3f,%.2f,%.3f,%.1f,%u,%u,%.2f,%d,%u,%u,%u,%u,%.1f,%.0f,", now - s_mv.t0, Csv(step).c_str(), s_mv.f, dt, turn, g_eyePos[0], g_eyePos[1], g_eyePos[2], m.yaw, m.turn, m.sun, runs, loss, rt.ms, hs,
        c[kDcFaceDraw], c[kDcFaceDrawTex], c[kDcBodyDraw], c[kDcBodyDrawTex], su.alt, su.az) + (diff >= 0 ? MovFmt("%.5f\r\n", diff) : std::string("\r\n"));
    if (!r) return;
    const MovSeg* sg = s_mv.part == 3 && s_mv.i < (int)s_mv.seg.size() ? &s_mv.seg[s_mv.i] : nullptr; const bool topic = sg && sg->kind == kMvTopic;   // por tema se apagan cosas a proposito
    const bool raysOn = g_cfg.live[800][0] > 0.5f || g_cfg.live[808][0] > 0.5f, calm = s_mv.f > 25 && s_mv.grabbed > 3;
    if (!topic && calm && r->frames > 20 && dt > 2.5 * r->dt / r->frames && dt > 12.0) MovRare(frame, MovFmt("tiron: el cuadro tardo %.1f ms (lo normal %.1f)", dt, r->dt / r->frames));
    r->frames++; r->dt += dt; if (calm) r->dtMax = std::max(r->dtMax, dt); if (runs) r->rays++; r->loss += loss; r->turnGot += turn;
    if (s_mv.f <= 25 || topic) return;
    r->bd += c[kDcBodyDraw]; r->bt += c[kDcBodyDrawTex]; r->fd += c[kDcFaceDraw]; r->ft += c[kDcFaceDrawTex]; if (hs >= 0) r->hsMin = std::min(r->hsMin, hs);
    if (raysOn && !runs) { r->raysMiss++; MovRare(frame, MovFmt("los rayos no corrieron en este cuadro (%s)", rt.fail.empty() ? "sin motivo anotado" : rt.fail.c_str())); }
    const bool player = sg && sg->who >= 0 && sg->rep != 2 && sg->rep != 3;   // con la pelota, Jugada o Caminando puede no haber nadie cerca
    if (player && g_cfg.live[722][0] < 0.5f && c[kDcBodyDraw] > 0 && c[kDcBodyDrawTex] == 0) MovRare(frame, "ningun cuerpo con SSS en textura");
    if (player && g_cfg.live[309][0] > 0.5f && hs == 0) MovRare(frame, "ningun jugador con sombra fina por personaje");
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
        if (s_mv.f == 1) { FreeCamTestHold(true); g_cfg.live[346][0] = 0.0f; g_cfg.live[344][2] = 1.0f; if (!s_mv.fcWas) g_cfg.live[344][0] = 1.0f; return; }
        float hp[3], hy = 0, hpt = 0;
        if (!s_sub.home) {
            if (s_mv.f < 30) return;
            if (!FreeCamActive() || !FreeCamGetPose(hp, &hy, &hpt)) { if (s_mv.f > 500) { MovFinish(true); s_p.status = "Prueba en movimiento: la camara libre no arranco (hace falta un partido o una repeticion en pantalla)"; } return; }
            memcpy(s_sub.hp, hp, 12); s_sub.hyaw = hy; s_sub.hpitch = hpt; s_sub.home = true; }
        HeadVisorTick(); if (s_mv.f % 15 == 0 && !s_sub.face) { SubjectRefresh(); s_mv.tries++; }
        if (!s_sub.face && s_mv.tries < 20) return;
        FreeCamPhotoPause(true); if (s_mv.f < 90) return;   // el visor tarda unos cuadros en frenar
        if (!s_mv.askWho.empty() && s_mv.askWait < 5 * 50) {   // el pedido todavia no publico su cabeza: la repeticion avanza de a poco (hasta 5 veces) y se vuelve a frenar
            FaceItem A[64]; const int na = ExprFaceList(A, 64, true); bool in = false; for (int k = 0; k < na && !in; k++) in = FaceItemIs(A[k], s_mv.askWho) || MovFaceOf(A, na, A[k].c) == s_mv.askWho;
            if (!in || s_mv.askWait % 50) { FreeCamPhotoPause(s_mv.askWait++ % 50 >= 30); return; } }
        SubjectRefresh(); MovBuild(); s_mv.pauseT = Now() - 0.3; s_mv.part = 3; s_mv.i = 0; s_mv.f = 0; s_mv.cam = -1; return;
    }
    if (s_mv.i >= (int)s_mv.seg.size()) { MovFinish(false); return; }
    HeadVisorTick();
    // (24/12, Agustin: "pense que ibas a usar las funciones propias del juego para el target o una mezcla") el primer plano es la camara ALTA del juego: ella
    // sigue la cara, enfoca y pone sus efectos; el mod solo le pide el jugador y la gira para quedar de frente. La del mod queda si el juego no la da
    // y tambien los temas de cara (piel, SSS, boca); la libre queda para las vistas lejanas, los detalles y las de arriba
    auto closeUp = [](const MovSeg& q) { return q.kind == kMvFace || (q.kind == kMvTopic && q.cam == kCCara && q.who >= 0); };
    if (s_mv.f == 0 && s_mv.hold == 0 && closeUp(s_mv.seg[s_mv.i])) { MovSeg& q = s_mv.seg[s_mv.i]; q.rep = -1;
        if (s_mv.replay && s_mv.faceOwn != s_mv.i && q.who >= 0 && q.who < (int)s_mv.who.size()) { MovWho& w = s_mv.who[q.who]; if (const int ix = HeadVisor(w.f.node); ix > 0) w.idx = ix; float tp[3]; if (w.idx > 0 && ReplayCamPos(w.idx, tp)) q.rep = 1; } }
    const MovSeg& g = s_mv.seg[s_mv.i]; MovRes& r = s_mv.res[s_mv.i]; const bool real = g.rep >= 0;
    int aimWho = g.who >= 0 && g.who < (int)s_mv.who.size() ? g.who : g.kind == kMvCmp && !s_mv.who.empty() ? 0 : -1;
    if (s_mv.f == 0 && aimWho >= 0 && !real) {   // la cara de AHORA; si no hay, la camara va al lugar del jugador y espera a que el juego lo anime
        if (s_mv.hold == 0) { s_sub.lock = s_mv.who[aimWho].f.node; SubjectRefresh(); }   // la pelota de ahora
        int a = MovAim(aimWho); const std::string nm0 = s_mv.who[aimWho].f.name; bool other = false; const bool needFace = g.kind != kMvFace && g.kind != kMvTop && (g.cam == kCCara || g.cam == kCOjos || g.cam == kCPelo);
        if (needFace && a != 1 && (a < 0 || s_mv.hold >= 90)) for (int k = 0; k < (int)s_mv.who.size() && !other; k++) if (k != aimWho && MovAim(k) == 1) { other = true; a = 1; aimWho = k; }   // sin su cara, los temas de cara se miden en otro que si se ve
        const std::string nm = s_mv.who[aimWho].f.name;
        if (a < 0) { s_mv.hold = 0; MovSkip(nm + ": no se sabe donde esta ahora (el juego no lo anima y el visor no lo tiene)"); return; }
        if (a == 0 && s_mv.hold < 90) { g_cfg.live[346][0] = 0.0f; g_cfg.live[344][0] = 1.0f; g_cfg.live[344][2] = 1.0f; const float d = CloseDist(0.9f); FreeCamTestLens(s_lens, kTestNear);
            float f[3]; Flat(s_sub.fw, f); const float p[3] = { s_sub.c[0] + f[0] * d, 1.7f, s_sub.c[2] + f[2] * d }; LookAt(p, s_sub.c); s_mv.hold++; s_p.status = "Prueba en movimiento: buscando la cara de " + nm + " (Esc corta)"; return; }
        r.aim = other ? "SE MIDIO EN " + nm + " (no se vio la cara de " + nm0 + ")" : a == 1 ? s_mv.hold ? MovFmt("cara encontrada despues de esperar %d cuadros", s_mv.hold) : std::string("cara al dia") : std::string("SIN LA CARA: se apunto al lugar del jugador"); if (s_aimOff >= 0.0f && !other) r.aim += MovFmt(" (la cabeza guardada estaba a %.1f m de el)", s_aimOff); s_mv.wide = a == 0;
        s_mv.hold = 0; Log("prueba en movimiento: paso %d, %s (visor %d): %s, en (%.2f, %.2f, %.2f)", s_mv.i + 1, nm.c_str(), s_mv.who[aimWho].idx, r.aim.c_str(), s_sub.c[0], s_sub.c[1], s_sub.c[2]);
        if (a == 0 && needFace) { MovSkip(nm + ": no se vio su cara (el juego no la animo en 90 cuadros)"); return; }
    }
    if (s_mv.f == 20 && g.kind == kMvFace) g_dbgInvReq.store(1);   // que modelos y shaders dibujan este primer plano: queda en paso_NN.txt
    if (s_mv.f == 12 && aimWho >= 0 && !real && (g.kind == kMvFace || g.kind == kMvTop) && MovAim(aimWho) == 1) {   // ya en cuadro: se corrige antes de tomar la referencia
        float t[3]; memcpy(t, s_sub.c, 12); if (g.kind == kMvTop) t[1] = std::max(0.45f, t[1] * 0.56f); const float e[3] = { t[0] - s_mv.tgt[0], t[1] - s_mv.tgt[1], t[2] - s_mv.tgt[2] };
        if (Len3(e) > 0.02f) { r.aim += MovFmt(", corregida %.0f cm", Len3(e) * 100.0f); memcpy(s_mv.tgt, t, 12); s_mv.ang0 = atan2f(s_sub.fw[0], s_sub.fw[2]); } }
    if (s_mv.f == 0) {
        if (aimWho < 0 || real) { if (g.who >= 0 && g.who < (int)s_mv.who.size()) s_sub.lock = s_mv.who[g.who].f.node; SubjectRefresh(); } if (g.who >= 0 && !s_sub.face) { MovSkip("el jugador ya no esta"); return; }
        for (auto& e : g.set) SetVal(s_mv.t, e.i, e.c, e.v);
        SetVal(s_mv.t, 615, 0, (float)g.view); g_shaderOff = g.off; if (g.kind == kMvCmp) MovMblur(true); if (g.run) FreeCamPhotoPause(false);
        for (auto& e : s_mv.errC) for (float& v : e) v = 9.0f; for (auto& v : s_mv.ref) v.clear(); s_mv.prev.clear(); s_mv.recent.clear(); s_mv.last = 0; s_mv.angOk = false;
        if (real) {   // la camara del juego: la libre apagada, el visor en pausa igual
            const int idx = g.who >= 0 ? s_mv.who[g.who].idx : 0; if (g.who >= 0 && idx < 1) { MovSkip("el visor de la repeticion no tiene a ese jugador"); return; }
            g_cfg.live[344][0] = 0.0f; g_cfg.live[346][0] = 0.0f; FreeCamTestLens(-1.0f, -1.0f); if (!ReplayCamSet(g.rep, idx)) { MovSkip("se cerro la repeticion"); return; }
            s_mv.cam = -1; s_mv.dist = g.rep == 0 ? 4.0f : g.rep == 1 ? 12.0f : 0.0f; s_mv.zoom = g.rep == 0 ? 4.0f : 130.0f; s_mv.scale = 1.0f;
        } else {
            g_cfg.live[346][0] = 0.0f; g_cfg.live[344][0] = 1.0f; g_cfg.live[344][2] = 1.0f; const char* why = "";
            if (g.kind == kMvCmp || g.kind == kMvTopic) { if (g.cam != s_mv.cam || g.kind == kMvTopic) { s_mv.camOk = CamApply(g.cam, &why); s_mv.cam = g.kind == kMvTopic ? -1 : g.cam; memcpy(s_mv.base, s_camSet, 20); memcpy(s_mv.tgt, s_camTgt, 12); } if (!s_mv.camOk) { MovSkip(*why ? why : "sin esa camara"); return; } }
            else { s_mv.cam = -1; float ball[3]; if (g.who < 0) { if (!ReplayCamPos(0, ball) && !PitchBallPosFresh(ball, 1.0)) { MovSkip("sin la pelota"); return; } }
                const float half = g.kind == kMvFace ? s_mv.wide ? 0.6f : 0.21f : g.who < 0 ? 0.6f : 1.35f; const float d = CloseDist(half); FreeCamTestLens(s_lens, kTestNear); s_mv.dist = d;
                if (g.who < 0) memcpy(s_mv.tgt, ball, 12); else { memcpy(s_mv.tgt, s_sub.c, 12); if (g.kind == kMvTop) s_mv.tgt[1] = std::max(0.45f, s_sub.c[1] * 0.56f); }
                s_mv.ang0 = atan2f(s_sub.fw[0], s_sub.fw[2]); }
            float d[3]; if (g.kind == kMvCmp || g.kind == kMvTopic) { for (int k = 0; k < 3; k++) d[k] = s_mv.tgt[k] - s_mv.base[k]; s_mv.dist = std::clamp(Len3(d), 0.5f, 80.0f); }
            s_mv.scale = std::clamp(s_lens / kTestFov, 0.05f, 1.5f);
        }
        s_mv.itN = s_mv.itK = 0; s_mv.itMs = 0;
        if (g.kind == kMvCmp) MovPlan(g.view != s_mv.view || real ? 60 : 20); s_mv.view = g.view;
    }
    if (s_mv.f % 10 == 0) { int done = std::min(s_mv.f, MovSegFrames(g)); const double ms = r.frames > 5 ? r.dt / r.frames : 60.0; s_p.status = MovFmt("Prueba en movimiento %d/%d: %s | faltan %d s (Esc corta)", s_mv.i + 1, (int)s_mv.seg.size(), g.name.c_str(), (int)(std::max(0, s_mv.left - done) * ms * 0.001)); }
    if (real && !s_mv.angOk && g.rep != 2) {   // el juego arma la camara nueva en 1 o 2 cuadros
        int m = -1, t = -1; const bool there = ReplayCamGet(&m, &t) && m == g.rep; float z = 0; if (s_mv.f >= 6 && there && CamReplayAngle(&s_mv.ang0, &z, false)) { s_mv.angOk = true; s_mv.angV = s_mv.ang0; float tp[3]; s_mv.angW = g.who >= 0 && ReplayCamPos(s_mv.who[g.who].idx, tp) ? atan2f(g_eyePos[0] - tp[0], g_eyePos[2] - tp[2]) : 9.0f; }
        else if (s_mv.f > 40 && closeUp(g)) { s_mv.faceOwn = s_mv.i; s_mv.f = 0; Undo(s_mv.t); return; }   // con la del mod
        else if (s_mv.f > 40) { MovSkip("la camara real no aparecio"); return; } }
    if (real && closeUp(g) && s_mv.f == 14) {   // ya en cuadro y animado: de frente. El angulo de la Alta crece igual que el rumbo en el mundo (medido con 2 jugadores el 23/12)
        const int a = s_mv.angOk && s_mv.angW < 8.0f ? MovAim(aimWho) : -1; s_mv.wide = false;
        if (a == 1) { float e = atan2f(s_sub.fw[0], s_sub.fw[2]) - s_mv.angW; e = atan2f(sinf(e), cosf(e)); s_mv.ang0 = s_mv.angV + e; r.aim = MovFmt("camara Alta (rostro) del juego siguiendo su cara, girada %.0f grados para quedar de frente", e * 57.29578f); }
        else r.aim = "camara Alta (rostro) del juego siguiendo su cara, desde donde la puso el juego (sin dato de hacia donde mira)";
        Log("prueba en movimiento: paso %d, %s (visor %d): %s", s_mv.i + 1, s_mv.who[g.who].f.name, s_mv.who[g.who].idx, r.aim.c_str()); }
    // una pose alrededor de lo que se mira (grados) y un giro en el lugar
    auto pose = [&](float yaw, float turn) {
        const float a = yaw * 0.0174533f;
        if (real) { if (s_mv.angOk) { float v = s_mv.ang0 + a, z = s_mv.zoom; CamReplayAngle(&v, &z, true); } return; }
        float p[3];
        if (g.kind == kMvCmp || g.kind == kMvTopic) { const float dx = s_mv.base[0] - s_mv.tgt[0], dz = s_mv.base[2] - s_mv.tgt[2]; p[0] = s_mv.tgt[0] + dx * cosf(a) + dz * sinf(a); p[1] = s_mv.base[1]; p[2] = s_mv.tgt[2] - dx * sinf(a) + dz * cosf(a); SetPoseLog(p, s_mv.base[3] + a + turn * 0.0174533f, s_mv.base[4]); return; }
        const float el = g.kind == kMvTop ? 0.90f : 0.03f, y = s_mv.ang0 + a; p[0] = s_mv.tgt[0] + s_mv.dist * cosf(el) * sinf(y); p[1] = s_mv.tgt[1] + s_mv.dist * sinf(el); p[2] = s_mv.tgt[2] + s_mv.dist * cosf(el) * cosf(y);
        LookAt(p, s_mv.tgt); };
    auto nan = [&](const std::vector<float>& cap) { for (float v : cap) if (!std::isfinite(v)) { MovRare(frame, "numeros rotos (NaN) en la imagen"); break; } };
    MovF m; float diff = -1.0f;
    if (g.kind == kMvTopic) {   // camara quieta: cada renglon se pone, se deja asentar, se mide y se saca
        if (s_mv.itN >= (int)g.it.size()) { MovSegEnd(); return; }
        const MovItem& e = g.it[s_mv.itN]; const int k = s_mv.itK, S = e.settle; const bool wide = g.cam == kCLejos || g.cam == kCPasto || g.cam == kCRed || g.cam == kCJuego;
        if (k == 0) { Undo(s_mv.t); SetVal(s_mv.t, 615, 0, 0.0f); for (auto& x : e.set) SetVal(s_mv.t, x.i, x.c, x.v); }
        if (k == S / 2) s_mv.itT0 = Now();
        const bool noise = e.kind == 'B' && k == S - 5;
        if (noise) { std::vector<float> cap; MenuTestGrab(sc, cap); s_mv.ref2 = cap; }
        if (k == S - 6 && k > S / 2) s_mv.itMs = (Now() - s_mv.itT0) * 1000.0 / (double)(k - S / 2);
        if (k == S - 1) {
            std::vector<float> cap; if (e.kind != 'V') { MenuTestGrab(sc, cap); s_mv.grabbed = 0; nan(cap); }
            auto df = [&](const std::vector<float>& a, const std::vector<float>& b) { return wide ? (a.size() == b.size() && !a.empty() ? MenuTestDiff(a, b) : 9.0f) : MovDiff(a, b); };
            const std::string ph = MovFmt("t%02d_%02d_", s_mv.i + 1, s_mv.itN) + e.n; MovPhoto(frame, ph); std::string l = MovFmt("    %-46s", e.n.c_str());
            if (e.kind == 'B') { s_mv.ref[0] = cap; r.noise = df(s_mv.ref2, cap); r.loop = (float)s_mv.itMs; l += MovFmt("%.1f ms por cuadro, quieta cambia sola %.4f", s_mv.itMs, r.noise); }
            else if (e.kind == 'V') { std::string lg = DebugVistaText(); if (lg.size() > 420) lg.resize(420); l += lg.empty() ? "foto" : lg; }
            else { diff = df(s_mv.ref[0], cap); const float tol = std::max(0.0010f, 1.5f * r.noise);
                if (e.kind == 'O') { l += MovFmt("CAMBIA %.4f, %+.1f ms al apagarlo%s", diff, s_mv.itMs - r.loop, diff <= tol ? "  >>> NO SE NOTA: revisar si anda" : ""); if (diff <= tol) MovRare(nullptr, g.name + ": " + e.n + " no cambia la imagen"); }
                else if (e.kind == 'S') { const SunProbe su = g_sunProbe; l += MovFmt("cambia %.4f", diff); if (su.ok) l += MovFmt(" | altura %.1f, rumbo %.0f, cielo a %.1f / %.0f (diferencia %.1f), color (%.2f, %.2f, %.2f) x %.2f, exposicion %.3f", su.alt, su.az, su.skyAlt, su.skyAz, su.dev, su.col[0], su.col[1], su.col[2], su.col[3], su.ex[0]); }
                else { const bool bad = diff > std::max(0.012f, 3.0f * r.noise); l += MovFmt("queda a %.4f de como estaba%s", diff, bad ? "  >>> NO VOLVIO" : ""); if (bad) MovRare(frame, g.name + MovFmt(": al volver a prender todo la imagen no quedo igual (%.4f)", diff)); } }
            r.topic += l + "\r\n"; s_mv.itN++; s_mv.itK = 0; s_mv.itMs = 0;
        } else s_mv.itK++;
        pose(0.0f, 0.0f);
    } else if (g.kind != kMvCmp) {   // recorrido: 25 cuadros quieta (la referencia), la vuelta y 8 quieta para comparar
        const int S = 25, E = S + g.nf; if (s_mv.f >= E + 8) { MovSegEnd(); return; }
        const float u = std::clamp((float)(s_mv.f - S) / (float)g.nf, 0.0f, 1.0f), side = sinf(6.2831853f * u);
        if (g.run && !real && s_mv.f % 3 == 0) SubjectRefresh();
        if (g.sun) { const float az = 110.0f + (g.sun == 1 ? 360.0f * u : 0.0f), alt = g.sun == 2 ? 50.0f - 45.0f * sinf(3.1415927f * u) : 35.0f; g_cfg.live[101][1] = az >= 360.0f ? az - 360.0f : az; g_cfg.live[101][2] = alt; m.sun = g.sun == 1 ? az : alt;
            if (s_mv.f == S || s_mv.f == S + g.nf / 2 + 2) { const SunProbe su = g_sunProbe; if (su.ok) r.sunTxt += MovFmt("%ssol a %.0f grados: color (%.2f, %.2f, %.2f) x %.2f, exposicion %.3f", r.sunTxt.empty() ? "" : " | ", su.alt, su.col[0], su.col[1], su.col[2], su.col[3], su.ex[0]); } }
        m.yaw = g.kind == kMvFace ? 60.0f * side : g.rep == 3 ? 40.0f * side : g.rep == 2 || g.run ? 0.0f : 360.0f * u;
        if (g.rep != 3 && g.rep != 2 && !g.run && s_mv.f == E) r.turnAsk = g.kind == kMvFace ? 240.0f : g.kind == kMvTop ? 120.0f : 360.0f;
        pose(m.yaw, 0.0f);
        const bool r1 = s_mv.f == S - 5, r2 = s_mv.f == S - 1, last = s_mv.f >= E + 3 && !g.run, mid = s_mv.f > S + 3 && s_mv.f < E && s_mv.f % 3 == 1;
        if (r1 || r2 || last || mid) { std::vector<float> cap; MenuTestGrab(sc, cap); s_mv.grabbed = 0; nan(cap);
            if (r1) s_mv.ref2 = cap; else if (r2) { r.noise = MovDiff(s_mv.ref2, cap); s_mv.ref[0] = cap; } else if (last) { diff = MovDiff(s_mv.ref[0], cap); r.loop = r.loop < 0 ? diff : std::min(r.loop, diff); }
            else { if (cap.size() == s_mv.prev.size() && !cap.empty()) { diff = MenuTestDiff(s_mv.prev, cap); auto rc = s_mv.recent; std::sort(rc.begin(), rc.end());
                    if (rc.size() >= 6 && diff > 0.02f && diff > 3.0f * rc[rc.size() / 2]) { r.jumps++; r.jump = std::max(r.jump, diff); MovRare(frame, MovFmt("salto de imagen %.4f (lo normal %.4f)", diff, rc[rc.size() / 2])); }
                    s_mv.recent.push_back(diff); if (s_mv.recent.size() > 9) s_mv.recent.erase(s_mv.recent.begin()); }
                s_mv.prev.swap(cap); } }
        if (s_mv.f == S - 1) MovPhoto(frame, MovFmt("p%02d_a_quieta", s_mv.i + 1)); if (s_mv.f == S + g.nf / 4) MovPhoto(frame, MovFmt("p%02d_b_cuarto", s_mv.i + 1));
        if (s_mv.f == S + g.nf / 2 + 2) MovPhoto(frame, MovFmt("p%02d_c_mitad", s_mv.i + 1)); if (s_mv.f == S + 3 * g.nf / 4) MovPhoto(frame, MovFmt("p%02d_d_tres_cuartos", s_mv.i + 1)); if (s_mv.f == E + 7) MovPhoto(frame, MovFmt("p%02d_e_vuelta", s_mv.i + 1));
    } else {
        if (s_mv.f >= (int)s_mv.plan.size()) { MovSegEnd(); return; }
        // la imagen que esta por salir es de una pose de hace 1 a 3 cuadros: se compara al pasar por el punto y en los 4 cuadros que siguen, y vale la que mas se parece
        m = s_mv.plan[s_mv.f]; if (s_mv.f > 0) { const MovF& q = s_mv.plan[s_mv.f - 1]; if (m.type == 'M' && q.type == 'M' && q.k < m.k) r.turnAsk += fabsf(m.yaw - q.yaw) + fabsf(m.turn - q.turn); }
        const bool still = m.type == 'R' && (m.k == 25 || m.k == 29), move = m.type == 'M' && m.k >= 0 && m.k <= 4 && !s_mv.ref[m.cp].empty();
        if (still || move) { std::vector<float> cap; MenuTestGrab(sc, cap); s_mv.grabbed = 0; nan(cap);
            if (still) { if (m.k == 25) s_mv.ref2 = cap; else { r.noise = std::max(r.noise, MovDiff(s_mv.ref2, cap)); s_mv.ref[m.cp] = cap; if (m.cp == 1) MovPhoto(frame, MovFmt("p%02d_quieta", s_mv.i + 1)); } }
            else { diff = MovDiff(s_mv.ref[m.cp], cap); if (diff < s_mv.errC[m.sp][m.cp]) { s_mv.errC[m.sp][m.cp] = diff; s_mv.latC[m.sp][m.cp] = m.k; } } }
        if (m.type == 'M' && m.cp == 1 && m.k == 2) MovPhoto(frame, MovFmt("p%02d_%s", s_mv.i + 1, m.sp == 0 ? "alrededor" : m.sp == 1 ? "rapido" : "en_el_lugar"));
        pose(m.yaw, m.turn);
    }
    MovMeter(frame, g.name.c_str(), m, diff, &r, g.kind == kMvFace ? kCCara : g.cam); s_mv.f++;
}
