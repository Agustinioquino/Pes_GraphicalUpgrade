// PES21 FX - SOMBRA PROPIA DE LA CABEZA (27/10 c): un shadow map de alta resolucion solo para las cabezas de los jugadores
// mas cercanos a la camara. El shadow map del estadio reparte 2048 px en decenas de metros (2 cm por texel): la nariz, las
// cejas, el menton y el pelo no proyectan una sombra legible sobre la cara. Aca se vuelven a dibujar los dibujos de la pasada
// de sombras del juego (la cascada mas cercana: cara, pelo, cuerpo, camiseta, manos, pelota, lo que sea que el motor mando a
// esa cascada) en un atlas propio de 2048 x 2048 (hasta 3 cabezas de 1024 x 1024: una caja de 1.8 m alrededor de la cabeza,
// 1.8 mm por texel) con una proyeccion ortografica propia: el VS de la pasada de sombras del juego proyecta con
// g_vsScene.m_projectionView (b2) sobre la posicion en el MUNDO (ver 81b5930d), asi que alcanza con darle un b2 propio.
// (22/12 tc7k1c) eso vale para el PELO (81b5930d). Los VS del cuerpo y la ropa pasan por la vista de la luz: HeadShadowBuildWorld.
// Los 7 shaders del sol leen el atlas (t30) con la misma caja (filas 310, 316..319 en espacio de vista) y multiplican la sombra.
//   309 (ini): x prendido, y fuerza, z suavidad (texels), w sesgo (texels)
//   310 (DLL): x cantidad de cabezas, yzw direccion hacia el sol en vista | 316: xyz eje "derecha" de la caja en vista, w medio lado
//   317, 811, 812, 561 (DLL): centro de cada caja en vista; w = 1 si la profundidad del juego es invertida (0 = cerca)
// (04/11 piel) cuarto cuadrante del atlas (libre: las cabezas usan como mucho 3) = PIERNAS del jugador mas cercano: caja de 1.2 m
// (centro pos + 0.55 m, medio lado 0.6: de los pies a la cadera, 1.17 mm por texel) con los mismos ejes que las cabezas. Solo la lee
// el grosor de la piel (pes_skinthick.hlsli: contraluz real en piernas y manos); la sombra de la cara no cambia.
//   363 (DLL): xyz centro de la caja de las piernas en vista, w medio lado (0 = sin caja este cuadro)
#include "core.h"
#include <d3d11_1.h>
#include <mutex>
#include <cmath>
#include <algorithm>
#include <vector>
#include <atomic>
#include <map>

namespace fx {

// (03/12 sombra por personaje, Agustin: "mejorar las sombras de jugador sobre los kits y sobre el estadio", "metodos de motor moderno
// como unreal") las cajas pasan de la cabeza (1.8 m, 1024 px) al CUERPO ENTERO (2.4 m, 2048 px: 1.17 mm por texel) de los 4 jugadores
// mas cercanos, como las sombras por objeto de Unreal: la manga sobre el brazo, el brazo sobre el torso, el short sobre el muslo y la
// sombra del jugador sobre el piso salen del mismo atlas. Cambios:
//   - profundidad de la caja asimetrica: kHsFront m hacia el sol y s_back m hacia atras (hasta donde la sombra toca el piso)
//   - sin recorte de profundidad: lo que esta mas cerca del sol que el frente de la caja (otro jugador, el arco) queda aplastado
//     en el frente y sigue dando sombra
//   - cada caja repite los dibujos de SU cascada (antes siempre la 0: con la camara de la repeticion la cascada 0 casi no tenia
//     dibujos, el atlas quedaba vacio y la caja borraba la sombra del mapa). La cascada se elige con la matriz real de cada
//     cascada (b2 del VS en la pasada de sombras, copiada una vez por cuadro)
//   559 (ini): x on (fila vacia = on), y penumbra (1 = fisica), z tope de dibujos repetidos por cuadro (0 = 320), w sombra fina en el piso
//   560 (DLL): x frente m, y fondo m, z px de cada caja, w 2 = cajas de cuerpo entero | 561 (DLL): centro de la caja 4 en vista
static const int kHsSlots = 4, kHsAtlas = 4096, kHsSlotPx = 2048;
static const int kHsRowUser = 309, kHsRowInfo = 310, kHsRowAxis = 316, kHsRowCenter = 317, kHsRowCenter2 = 811, kHsRowBody = 363, kHsRowV2 = 559, kHsRowGeo = 560, kHsRowCenter4 = 561;
//   563..566 (DLL): la CABEZA del jugador de cada caja en vista (w = 1 si hay dato): las reglas de la cara (penumbra ancha, deja pasar
//   luz, fuerza y309) valen solo cerca de la cabeza; la piel de brazos y piernas recibe la sombra del kit entera
// (03/12 paso 2) CAPSULAS DE LUZ DE AMBIENTE, como las sombras indirectas por capsulas de Unreal: cada personaje cercano es una capsula
// (de los pies a la cabeza) en el MUNDO; la composicion (619b, PESCapsOcc) calcula cuanto del cielo y del rebote le tapa a cada punto
// del piso y de los otros jugadores, exacto y sin ruido, tambien cuando el que tapa esta fuera de la pantalla.
//   567 (DLL): x cantidad de capsulas | 568 (ini): x on (fila vacia = on), y fuerza (0 = 1), z sol / ambiente (0 = 4), w radio cm (0 = 20)
//   813..852 (DLL; hasta el 22/12 eran 570..609 y pisaban la 570 del menu, distancia del detalle): 2 filas por capsula: xyz pie + radio, xyz cabeza
static const int kHsRowHead = 563, kCapRowInfo = 567, kCapRowUser = 568, kCapRow0 = 813, kCapMax = 20;
//   854..856 (DLL, 23/12): la vista (mundo -> vista) con la que se escribieron las filas de las cajas (pes_hsview.hlsli lleva cada punto de la camara
//   de su cuadro a esta) | 857 (ini): x = 1 sin esa correccion (para comparar), y = 1 los rayos sin el refuerzo al mover la camara (rtshadow.cpp)
static const int kHsRowView = 854, kHsRowSync = 857;
static const float kHsUp = 0.95f, kHsFront = 1.5f;   // centro de la caja sobre la posicion del jugador; metros de caja hacia el sol
static float s_back = 4.0f;                           // metros de caja hacia atras (segun la altura del sol)
static std::atomic<float> s_biasScale{1.0f};          // el sesgo fijo del juego estaba pensado para una caja de 1.8 m de fondo
// cascadas del juego: matriz mundo -> recorte de cada una (b2 del VS), dibujos por cuadro y cascada de cada caja
static ID3D11Buffer* s_casStage[3] = {}; static UINT s_casStageSize[3] = {}; static std::mutex s_casMx;
static std::atomic<int> s_casWant{7}, s_casCopied{0}, s_casMask{0};
static std::atomic<int> s_casDraws[3]; static int s_casDrawsLast[3] = {};
static float s_casPV[3][16] = {}; static bool s_casOk[3] = {}; static int s_casFrame[3] = { -100000, -100000, -100000 };
static int s_casSeen[3] = { -100000, -100000, -100000 }, s_casHist[3][4] = {}, s_casCost[3] = {};   // ultimo cuadro con dibujos, dibujos de los ultimos 4, maximo de esos 4
static std::atomic<int> s_slotCas[kHsSlots];
static int s_cNoCas = 0, s_cBudget = 0, s_cPart = 0; static void* s_hudNode[4] = {};
static ID3D11Texture2D* s_tex = nullptr; static ID3D11DepthStencilView* s_dsv = nullptr; static ID3D11ShaderResourceView* s_srv = nullptr;
// (13/12) mapa de opacidad de las cejas (ver EnsureDom)
static ID3D11Texture2D* s_domTex = nullptr; static ID3D11RenderTargetView* s_domRTV = nullptr; static ID3D11ShaderResourceView* s_domSRV = nullptr;
static ID3D11Buffer* s_cb[kHsSlots] = {};
// (15/12 q6o44g) MAPA DE OPACIDAD DE 4 CAPAS DEL PELO CON HEBRAS (ver EnsureHairDom): RGBA16F a media resolucion del atlas + un b2 por caja
// igual al de la caja pero con m_viewportSize = (texeles de la caja en el mapa, -1 en z = marca de "mapa de opacidad" para pes_hairpx.hlsli)
static ID3D11Texture2D* s_hdTex = nullptr; static ID3D11RenderTargetView* s_hdRTV = nullptr; static ID3D11ShaderResourceView* s_hdSRV = nullptr;
static ID3D11Buffer* s_hdCb[kHsSlots] = {};
// (22/12 q6o44g) cajas donde puede caer el pelo del modelo con hebras (1,1 millones de triangulos): las demas no lo repiten. 15 = todas
static std::atomic<int> s_strandMask{15};
static const int kStrandN = 2048;   // (22/12 tc7k1c) eran 256 de un solo lugar: Messi trae ~100 mallas de hebras y las que caian juntas se borraban entre si (pasaban por "cuerpo" en las cajas y en los rayos)
static std::atomic<uint64_t> s_strandKeys[kStrandN]; static std::atomic<int> s_strandF[kStrandN];   // dibujos de hebras vistos en el G-buffer (buffer de indices + comienzo + cantidad) y en que cuadro
static int s_count = 0;                    // cabezas con caja este cuadro
static bool s_body = false;                // (04/11 piel) caja de las piernas del mas cercano este cuadro
static bool s_reversed = false;            // el juego limpia su shadow map a 0 (profundidad invertida)
static std::atomic<bool> s_kitRev{false};  // (26/12) el juego dibuja la ropa ANTES que el shadow map: el atlas se limpia al ejecutar la primera lista del cuadro que lo usa
static int s_clearFrame = -1;              // cuadro en el que se limpio el atlas
static ID3D11Resource* s_shadowRes = nullptr;   // recurso del shadow map del juego (comparacion, sin referencia propia)
static int s_shadowResFrame = -1;
static std::atomic<ID3D11DepthStencilView*> s_cascadeDSV{nullptr};   // DSV de la primera cascada dibujada despues de la limpieza (la mas cercana)
static float s_half = 1.2f;   // (03/12) cuerpo entero: 2.4 m de lado
static std::atomic<int> s_tessDraws{0}, s_tessEarly{0}, s_tessNoDS{0};   // (04/11 piel) cara teselada en el atlas (registro cada 10 s)
std::atomic<int> g_headShadowReplays{0};
static int s_replayLast = 0; static double s_logT = 0;
// (27/10 d) diagnostico: la primera version no replico ningun dibujo (log de Agustin: "0 dibujos replicados") y casi nunca
// encontro cabezas. Se cuenta cada paso para ver donde se corta
static std::atomic<int> s_dBindAny{0}, s_dBindRT{0}, s_dBindOk{0}, s_dDraws[4], s_dVpOff{0}, s_dOtherDsv{0};
static std::atomic<int> s_dVpX{-1}, s_dVpY{-1}, s_dVpW{0}, s_dVpH{0}, s_dRtN{-1};
static int s_cAlive = 0, s_cNoPos = 0, s_cBehind = 0, s_cOff = 0, s_cFar = 0, s_cOk = 0;
static float s_vLen[3] = {}; static float s_vDet = 1.0f;
static float s_cNear[4] = {0, 0, 0, 0}, s_cEye[3] = {0, 0, 0}, s_cClip[4] = {}, s_cClip2[4] = {}, s_cPP[4] = {}, s_cSgn[3] = {};

static bool Ensure() {
    if (s_tex || !g_dev.dev) return s_tex != nullptr;
    D3D11_TEXTURE2D_DESC td{}; td.Width = kHsAtlas; td.Height = kHsAtlas; td.MipLevels = 1; td.ArraySize = 1; td.Format = DXGI_FORMAT_R32_TYPELESS;
    td.SampleDesc.Count = 1; td.Usage = D3D11_USAGE_DEFAULT; td.BindFlags = D3D11_BIND_DEPTH_STENCIL | D3D11_BIND_SHADER_RESOURCE;
    if (FAILED(g_dev.dev->CreateTexture2D(&td, nullptr, &s_tex))) { Log("sombra cabeza: no se pudo crear el atlas"); return false; }
    D3D11_DEPTH_STENCIL_VIEW_DESC dd{}; dd.Format = DXGI_FORMAT_D32_FLOAT; dd.ViewDimension = D3D11_DSV_DIMENSION_TEXTURE2D;
    D3D11_SHADER_RESOURCE_VIEW_DESC sd{}; sd.Format = DXGI_FORMAT_R32_FLOAT; sd.ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2D; sd.Texture2D.MipLevels = 1;
    if (FAILED(g_dev.dev->CreateDepthStencilView(s_tex, &dd, &s_dsv)) || FAILED(g_dev.dev->CreateShaderResourceView(s_tex, &sd, &s_srv))) { Log("sombra cabeza: no se pudieron crear las vistas"); return false; }
    D3D11_BUFFER_DESC bd{}; bd.ByteWidth = 512; bd.Usage = D3D11_USAGE_DEFAULT; bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
    for (int i = 0; i < kHsSlots; i++) if (FAILED(g_dev.dev->CreateBuffer(&bd, nullptr, &s_cb[i]))) { Log("sombra cabeza: no se pudo crear el cbuffer %d", i); return false; }
    for (int i = 0; i < kHsSlots; i++) if (FAILED(g_dev.dev->CreateBuffer(&bd, nullptr, &s_hdCb[i]))) s_hdCb[i] = nullptr;   // (15/12 q6o44g) mapa del pelo
    Log("sombra por personaje: atlas %dx%d, %d cajas de cuerpo entero de %d px", kHsAtlas, kHsAtlas, kHsSlots, kHsSlotPx);
    return true;
}

// (27/10 d) mundo -> vista. El log de a2417f4 mostro que la 4a columna de m_view (M[3], M[7], M[11]) es la posicion del OJO, no la
// traslacion de la vista: con "R w + M[.3]" la vista de un punto quedaba al lado del ojo y todos los jugadores salian "fuera de
// pantalla" o "detras". Ahora: v = R (w - ojo), con R las filas de m_view (ejes de la camara en el mundo, como en hooks.cpp) y el
// ojo de m_eyepos. Es la vista "de la proyeccion" (m_projection: w = z, z positiva hacia adelante).
static float Sgn(float x) { return x < 0.0f ? -1.0f : 1.0f; }
static void Cross(const float a[3], const float b[3], float o[3]) { o[0] = a[1] * b[2] - a[2] * b[1]; o[1] = a[2] * b[0] - a[0] * b[2]; o[2] = a[0] * b[1] - a[1] * b[0]; }
static float Dot(const float a[3], const float b[3]) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
static bool Norm(float a[3]) { float l = sqrtf(Dot(a, a)); if (l < 1e-6f) return false; a[0] /= l; a[1] /= l; a[2] /= l; return true; }

// (03/12) Present: lee las matrices de las cascadas copiadas en el cuadro (sin esperar a la placa: si la copia no termino se lee en
// el Present siguiente) y vuelve a pedir las que ya se leyeron
static void CascadeRead() {
    if (!g_dev.imm) return;
    int copied = s_casCopied.exchange(0), pend = 0;
    for (int cas = 0; cas < 3; cas++) {
        if (!(copied & (1 << cas))) continue;
        std::lock_guard<std::mutex> lk(s_casMx);
        if (!s_casStage[cas] || s_casStageSize[cas] < 64) continue;
        D3D11_MAPPED_SUBRESOURCE m{};
        if (SUCCEEDED(g_dev.imm->Map(s_casStage[cas], 0, D3D11_MAP_READ, D3D11_MAP_FLAG_DO_NOT_WAIT, &m)) && m.pData) {
            memcpy(s_casPV[cas], m.pData, 64); g_dev.imm->Unmap(s_casStage[cas], 0);
            bool fin = true; for (int k = 0; k < 16; k++) if (!(s_casPV[cas][k] == s_casPV[cas][k]) || fabsf(s_casPV[cas][k]) > 1e9f) fin = false;
            s_casOk[cas] = fin; if (fin) s_casFrame[cas] = PresentNo();
        } else pend |= 1 << cas;
    }
    if (pend) s_casCopied.fetch_or(pend);
    s_casWant.store(7 & ~s_casCopied.load());
    const int f = PresentNo();
    for (int cas = 0; cas < 3; cas++) {
        const int d = s_casDraws[cas].exchange(0); s_casDrawsLast[cas] = d; s_casHist[cas][f & 3] = d; if (d > 0) s_casSeen[cas] = f;
        s_casCost[cas] = (std::max)((std::max)(s_casHist[cas][0], s_casHist[cas][1]), (std::max)(s_casHist[cas][2], s_casHist[cas][3]));   // el juego graba las listas en otros hilos: un Present puede contar la mitad
    }
}
// que cascada repite cada caja: la mas chica que contiene la caja entera (-1 = ninguna). Sin ninguna matriz leida todavia: la 0, como antes
// (22/12 tc7k1c) CAMARA DE ZOOM: en un primer plano la camara de la repeticion abre 3 a 7 grados y las tres cascadas se achican a lo que se
// ve: ninguna contiene los 2.4 m del cuerpo y el jugador de la foto se quedaba sin caja (log 22/12 18:03 a 18:20: "0 cajas, sin cascada 1").
// Pero el juego dibuja mallas ENTERAS en cada cascada que tocan, asi que alcanza con la que tiene adentro lo que se ve de el: se miran cinco
// alturas del cuerpo, primero las que estan en pantalla. Y no vale una cascada sin dibujos: su caja quedaba vacia y borraba la sombra del mapa
static int CascadeOf(const float cw[3], float hf, const float* camPV) {
    const int f = PresentNo(); bool any = false, ok[3];
    for (int cas = 0; cas < 3; cas++) { ok[cas] = s_casOk[cas] && f - s_casFrame[cas] <= 90; any |= ok[cas]; }
    if (!any) return 0;
    if (f - (std::max)({ s_casSeen[0], s_casSeen[1], s_casSeen[2] }) <= 3) for (int cas = 0; cas < 3; cas++) ok[cas] = ok[cas] && f - s_casSeen[cas] <= 3;
    auto clipOf = [](const float* M, const float p[3], float o[3]) {
        const float w = M[12] * p[0] + M[13] * p[1] + M[14] * p[2] + M[15]; if (fabsf(w) < 1e-6f) return 0.0f;
        for (int j = 0; j < 3; j++) o[j] = (M[4 * j] * p[0] + M[4 * j + 1] * p[1] + M[4 * j + 2] * p[2] + M[4 * j + 3]) / w;
        return w;
    };
    for (int cas = 0; cas < 3; cas++) {
        if (!ok[cas]) continue;
        const float* M = s_casPV[cas]; float c[3]; const float w = clipOf(M, cw, c); if (w == 0.0f) continue;
        const float sx = sqrtf(M[0] * M[0] + M[1] * M[1] + M[2] * M[2]) / fabsf(w), sy = sqrtf(M[4] * M[4] + M[5] * M[5] + M[6] * M[6]) / fabsf(w);
        const float mg = hf * (std::max)(sx, sy);
        if (fabsf(c[0]) + mg <= 1.0f && fabsf(c[1]) + mg <= 1.0f) return cas;
    }
    static const float kY[5] = { 0.67f, 0.35f, 0.0f, -0.45f, -0.85f };   // cabeza, pecho, cadera, rodillas, pies (desde el centro de la caja)
    int best = -1; float bestS = 0.0f;
    for (int cas = 0; cas < 3; cas++) {
        if (!ok[cas]) continue;
        float sc = 0.0f;
        for (float dy : kY) {
            const float p[3] = { cw[0], cw[1] + dy, cw[2] }; float c[3], s[3];
            if (clipOf(s_casPV[cas], p, c) == 0.0f || fabsf(c[0]) > 1.0f || fabsf(c[1]) > 1.0f) continue;
            const bool seen = clipOf(camPV, p, s) > 0.05f && fabsf(s[0]) <= 1.1f && fabsf(s[1]) <= 1.1f, deep = c[2] >= 0.0f && c[2] <= 1.0f;
            sc += (seen ? 1.0f : 0.1f) * (deep ? 1.0f : 0.25f);          // fuera de la profundidad de la cascada: ese pedazo se ilumina con otra
        }
        if (sc > bestS + 1e-3f) { bestS = sc; best = cas; }              // empate: la mas chica
    }
    if (best >= 0) s_cPart++;
    return best;
}
// (03/12) cada dibujo de la pasada de sombras del juego: en que cascada cae (el juego apila las 3 en vertical dentro del mismo mapa),
// cuenta los dibujos por cascada y, una vez por cuadro y cascada, copia el b2 del VS (mundo -> recorte de esa cascada)
int HeadShadowCascadeProbe(ID3D11DeviceContext* c, ID3D11DepthStencilView* dsv, int kind) {
    if (kind >= 0 && kind < 4) { s_dDraws[kind].fetch_add(1, std::memory_order_relaxed); DbgCnt(kDcSmDraw); }
    D3D11_VIEWPORT vp; UINT n = 1; c->RSGetViewports(&n, &vp);
    if (n >= 1) { s_dVpX.store((int)vp.TopLeftX); s_dVpY.store((int)vp.TopLeftY); s_dVpW.store((int)vp.Width); s_dVpH.store((int)vp.Height); }
    if (n < 1 || vp.TopLeftX > 0.5f || vp.Height < 16.0f) { s_dVpOff.fetch_add(1, std::memory_order_relaxed); return -1; }
    const int cas = (int)(vp.TopLeftY / vp.Height + 0.5f);
    if (cas < 0 || cas > 2) { s_dVpOff.fetch_add(1, std::memory_order_relaxed); return -1; }
    if (dsv) { ID3D11DepthStencilView* exp = nullptr;   // si cada cascada tuviera su propia vista del recurso solo se usa la primera
        if (!s_cascadeDSV.compare_exchange_strong(exp, dsv) && exp != dsv) { s_dOtherDsv.fetch_add(1, std::memory_order_relaxed); return -1; } }
    s_casDraws[cas].fetch_add(1, std::memory_order_relaxed);
    const int bit = 1 << cas;
    if ((s_casWant.load(std::memory_order_relaxed) & bit) && g_dev.dev && (s_casWant.fetch_and(~bit) & bit)) {
        ID3D11Buffer* b = nullptr; c->VSGetConstantBuffers(2, 1, &b);
        if (b) {
            D3D11_BUFFER_DESC bd; b->GetDesc(&bd);
            std::lock_guard<std::mutex> lk(s_casMx);
            if (!s_casStage[cas] || s_casStageSize[cas] != bd.ByteWidth) {
                if (s_casStage[cas]) s_casStage[cas]->Release(); s_casStage[cas] = nullptr; s_casStageSize[cas] = 0;
                D3D11_BUFFER_DESC sd{}; sd.ByteWidth = bd.ByteWidth; sd.Usage = D3D11_USAGE_STAGING; sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
                if (SUCCEEDED(g_dev.dev->CreateBuffer(&sd, nullptr, &s_casStage[cas]))) s_casStageSize[cas] = bd.ByteWidth;
            }
            if (s_casStage[cas]) { c->CopyResource(s_casStage[cas], b); s_casCopied.fetch_or(bit); }
            b->Release();
        }
    }
    return cas;
}
int HeadShadowCascadeMask() { return s_casMask.load(std::memory_order_relaxed); }
// (22/12 q6o44g) AHORRO SIN CAMBIO VISUAL: el pelo de hebras solo se repite en las cajas (sombra fina y mapa de opacidad) que lo pueden tener
// adentro. En las pasadas de sombra no hay textura para reconocerlo: se recuerda cada dibujo cuando pasa por el G-buffer.
static uint64_t StrandKey(ID3D11DeviceContext* c, UINT cnt, UINT start) {
    ID3D11Buffer* ib = nullptr; DXGI_FORMAT f = DXGI_FORMAT_UNKNOWN; UINT o = 0; c->IAGetIndexBuffer(&ib, &f, &o); if (!ib) return 0;
    uint64_t h = (uint64_t)(uintptr_t)ib; ib->Release();
    h = (h ^ (h >> 29)) * 0x9E3779B97F4A7C15ull; h ^= ((uint64_t)cnt << 32) | (uint64_t)(start + o); h = (h ^ (h >> 31)) * 0xBF58476D1CE4E5B9ull; h ^= h >> 27;
    return h ? h : 1;
}
void HeadStrandNote(ID3D11DeviceContext* c, UINT cnt, UINT start) {
    const uint64_t k = StrandKey(c, cnt, start); const int now = PresentNo();
    if (k) { const int a = (int)(k & (kStrandN - 1)), b = (int)((k >> 20) & (kStrandN - 1)); const uint64_t ka = s_strandKeys[a].load(std::memory_order_relaxed), kb = s_strandKeys[b].load(std::memory_order_relaxed);
        const int i = ka == k ? a : kb == k ? b : s_strandF[a].load(std::memory_order_relaxed) <= s_strandF[b].load(std::memory_order_relaxed) ? a : b;   // dos lugares: se pisa el que hace mas que no se ve
        s_strandKeys[i].store(k, std::memory_order_relaxed); s_strandF[i].store(now, std::memory_order_relaxed); }
    g_hairStrandFrame.store(now, std::memory_order_relaxed);
}
bool HeadStrandKnown(ID3D11DeviceContext* c, UINT cnt, UINT start) {
    if (cnt < 3000) return false;   // ninguna malla de hebras es tan chica (la de pestanas, si lo es, va a todas: no pesa)
    const uint64_t k = StrandKey(c, cnt, start); return k && (s_strandKeys[k & (kStrandN - 1)].load(std::memory_order_relaxed) == k || s_strandKeys[(k >> 20) & (kStrandN - 1)].load(std::memory_order_relaxed) == k);
}
int HeadStrandMask() { return s_strandMask.load(std::memory_order_relaxed); }
static std::atomic<float> s_strandMm{-1.0f};   // milimetros por pixel en la cabeza con hebras mas cercana (-1 = no se sabe)
float HeadStrandMmPx() { return s_strandMm.load(std::memory_order_relaxed); }
static bool StrandChar(uint32_t id) { return id == 7511; }   // jugadores con modelo de hebras (cara 7511). Si no aparece en la tabla: todas las cajas
int HeadShadowSlotCascade(int i) { return (i >= 0 && i < kHsSlots) ? s_slotCas[i].load(std::memory_order_relaxed) : -1; }

// (03/12 paso 2) capsulas de luz de ambiente: los personajes mas cercanos a la camara, en el mundo (sin atraso de camara: la
// composicion lleva cada punto al mundo con la camara de SU cuadro). Vale de dia y de noche, con o sin sombra por personaje
static bool CapsOn() { const float* K = g_cfg.live[kCapRowUser]; return (K[0] == 0.0f && K[1] == 0.0f && K[2] == 0.0f && K[3] == 0.0f) || K[0] > 0.5f; }
bool CapsWantsHead() { return CapsOn() || g_cfg.live[kHsRowUser][0] > 0.5f; }
// (22/12 q6o44g) a que distancia se ve el pelo de hebras: decide cuantos pelos se dibujan (hairown.cpp). Vale con o sin sombras
static void StrandDistPresent() {
    float mm = -1.0f; std::vector<float> S; int sf = -1;
    if (NamedCBRead("SceneCB", S, &sf) && S.size() >= 88 && NamedAge("SceneCB") <= 3 && g_bbH > 0 && fabsf(S[21]) > 1e-3f) {
        static CharInfo ci[kCharSlots]; static bool alive[kCharSlots]; CharSnapshot(ci, alive); const float* eye = &S[80];
        for (int sl = 0; sl < kCharSlots; sl++) {
            if (!alive[sl] || !ci[sl].node || !StrandChar(ci[sl].id)) continue;
            float p[3], hw[3]; if (!CharNodeWorldPos(ci[sl].node, p)) { mm = -1.0f; break; }
            p[1] += 1.62f; float m = 1.2f;                           // sin esqueleto al dia: 1.2 m mas cerca, por las dudas
            if (ExprHeadOfNode(ci[sl].node, hw, 0.3)) { const float dx = hw[0] - p[0], dy = hw[1] - p[1], dz = hw[2] - p[2]; if (dx * dx + dy * dy + dz * dz < 2.4f * 2.4f) { p[0] = hw[0]; p[1] = hw[1]; p[2] = hw[2]; m = 0.12f; } }
            const float dx = p[0] - eye[0], dy = p[1] - eye[1], dz = p[2] - eye[2], d = (std::max)(sqrtf(dx * dx + dy * dy + dz * dz) - m, 0.05f);
            const float q = 2000.0f * d / (fabsf(S[21]) * (float)g_bbH); if (mm < 0.0f || q < mm) mm = q;
        }
    }
    s_strandMm.store(mm, std::memory_order_relaxed);
}
static int s_capN = 0, s_capHead = 0;
static void CapsulesPresent() {
    float* I = g_cfg.live[kCapRowInfo]; I[0] = I[1] = I[2] = I[3] = 0.0f; s_capN = 0; s_capHead = 0;
    if (!CapsOn()) return;
    std::vector<float> S; int sf = -1;
    if (!NamedCBRead("SceneCB", S, &sf) || S.size() < 88 || NamedAge("SceneCB") > 3) return;
    const float* eye = &S[80];
    static CharInfo ci[kCharSlots]; static bool alive[kCharSlots];
    CharSnapshot(ci, alive);
    struct Cap { float a[3], b[3], d; };
    std::vector<Cap> caps; caps.reserve(kCharSlots);
    const float rad = std::clamp(g_cfg.live[kCapRowUser][3] > 0.5f ? g_cfg.live[kCapRowUser][3] * 0.01f : 0.20f, 0.08f, 0.45f);
    int heads = 0;
    for (int sl = 0; sl < kCharSlots; sl++) {
        if (!alive[sl] || !ci[sl].node) continue;
        float pos[3]; if (!CharNodeWorldPos(ci[sl].node, pos)) continue;
        if (!(fabsf(pos[0]) < 400.0f && fabsf(pos[1]) < 60.0f && fabsf(pos[2]) < 400.0f)) continue;
        Cap c; c.a[0] = pos[0]; c.a[1] = pos[1] + rad; c.a[2] = pos[2];
        float hw[3]; bool ok = ExprHeadOfNode(ci[sl].node, hw, 0.3);
        if (ok) { const float dx = hw[0] - pos[0], dy = hw[1] - pos[1], dz = hw[2] - pos[2]; const float l2 = dx * dx + dy * dy + dz * dz; if (l2 > 2.4f * 2.4f || l2 < 0.2f * 0.2f) ok = false; }
        if (ok) { c.b[0] = hw[0]; c.b[1] = hw[1]; c.b[2] = hw[2]; heads++; } else { c.b[0] = pos[0]; c.b[1] = pos[1] + 1.62f; c.b[2] = pos[2]; }
        const float ex = c.a[0] - eye[0], ey = pos[1] + 0.9f - eye[1], ez = c.a[2] - eye[2];
        c.d = sqrtf(ex * ex + ey * ey + ez * ez);
        if (!(c.d < 110.0f)) continue;
        caps.push_back(c);
    }
    std::sort(caps.begin(), caps.end(), [](const Cap& x, const Cap& y) { return x.d < y.d; });
    const int n = (std::min)((int)caps.size(), kCapMax);
    for (int i = 0; i < n; i++) {
        float* A = g_cfg.live[kCapRow0 + 2 * i]; float* B = g_cfg.live[kCapRow0 + 2 * i + 1];
        A[0] = caps[i].a[0]; A[1] = caps[i].a[1]; A[2] = caps[i].a[2]; A[3] = rad;
        B[0] = caps[i].b[0]; B[1] = caps[i].b[1]; B[2] = caps[i].b[2]; B[3] = 0.0f;
    }
    I[0] = (float)n; s_capN = n; s_capHead = heads;
}

// Present (antes de subir t120): elige los jugadores, arma las matrices y publica las filas
// (23/12, Agustin: "las sombras dan problemas al mover la camara") EL SOL EN EL MUNDO NO GIRA CON LA CAMARA. Sale de la direccion en la vista
// (LightCB) y de la camara (SceneCB), que se copian en pasadas distintas: si un cuadro no tuvo pasada del sol, la direccion es de un cuadro y la
// camara de otro, y al girar el sol del mundo (y con el toda la caja) se torcia lo mismo que giro la camara. Se guarda la ultima buena y solo se
// cambia si la nueva esta cerca (el sol que baja), si la camara esta quieta, o si la nueva se queda fija un rato (sol movido desde el menu)
static float s_sunW[3] = {}, s_sunCand[3] = {}, s_sunFwd[3] = {}, s_camTurn = 0.0f; static int s_sunOkF = -100000, s_sunCandN = 0, s_sunHeld = 0, s_camStillN = 0;
static void SunWorldHold(float Lw[3], const float fwdRow[4], bool sameFrame) {
    const int now = PresentNo(); float fw[3] = { fwdRow[0], fwdRow[1], fwdRow[2] }; Norm(fw);
    s_camTurn = acosf(std::clamp(Dot(fw, s_sunFwd), -1.0f, 1.0f)) * 57.2958f; memcpy(s_sunFwd, fw, sizeof fw);
    s_camStillN = s_camTurn < 0.05f ? s_camStillN + 1 : 0;
    const float d = acosf(std::clamp(Dot(Lw, s_sunW), -1.0f, 1.0f)) * 57.2958f;
    const bool fresh = now - s_sunOkF < 120, still = s_camStillN >= 4;   // 4 cuadros sin girar: luz y camara dicen lo mismo aunque una venga atrasada
    s_sunCandN = Dot(Lw, s_sunCand) > 0.99985f ? s_sunCandN + 1 : 0; if (!s_sunCandN) memcpy(s_sunCand, Lw, sizeof s_sunCand);
    if (!fresh || still || (sameFrame && d < 0.25f) || s_sunCandN > 90) { memcpy(s_sunW, Lw, sizeof s_sunW); s_sunOkF = now; return; }
    s_sunOkF = now; s_sunHeld++; memcpy(Lw, s_sunW, sizeof s_sunW);
}
float HeadShadowCamTurn() { return s_camTurn; }   // grados que giro la camara entre los dos ultimos cuadros leidos

void HeadShadowPresent() {
    const float* U = g_cfg.live[kHsRowUser];
    float* I = g_cfg.live[kHsRowInfo];
    s_count = 0; I[0] = 0.0f; s_casMask.store(0); s_cOk = s_cNoCas = s_cBudget = 0;
    s_body = false; g_cfg.live[kHsRowBody][3] = 0.0f;
    g_cfg.live[kHsRowGeo][3] = 0.0f;
    for (int i = 0; i < kHsSlots; i++) g_cfg.live[kHsRowHead + i][3] = 0.0f;
    for (int i = 0; i < 3; i++) for (int k = 0; k < 4; k++) g_cfg.live[kHsRowView + i][k] = 0.0f;
    CascadeRead();
    CapsulesPresent();
    StrandDistPresent();
    { static int s_domLogF = 0; const int pf = PresentNo();   // (13/12) mapa de opacidad de las cejas: dibujos cada ~10 s
      if (pf - s_domLogF >= 600) { const int hd = HeadHairDomTakeDraws(); if (hd > 0) Log("pelo con hebras: mapa de opacidad de 4 capas: %d dibujos en %d cuadros, x721 %.2f", hd, pf - s_domLogF, g_cfg.live[721][0]); }
      if (pf - s_domLogF >= 600) { const int dn = HeadDomTakeDraws(); if (dn > 0 || s_domRTV) Log("cejas: mapa de opacidad: %d dibujos en %d cuadros (%.1f por cuadro), x630 %.0f", dn, pf - s_domLogF, s_domLogF ? (float)dn / (float)(pf - s_domLogF) : 0.0f, g_cfg.live[630][0]); s_domLogF = pf; } }
    if (g_cfg.bypass) return;   // (01/01 tc7k1c) "Ver original": los shaders del juego no leen estas cajas; repetir los dibujos solo gastaba placa
    if (U[0] < 0.5f || (g_cfg.live[101][0] > 0.5f && g_cfg.live[452][3] < 1.5f)) return;   // apagado, o "sol libre" solo en el shader (la luz no es la del LightCB); con w452 = 2 el motor ya tiene el sol libre
    if (!Ensure() || !g_dev.imm) return;
    std::vector<float> L, S; int lf = -1, sf = -1;
    if (!NamedCBRead("LightCB", L, &lf) || L.size() < 4 || !NamedCBRead("SceneCB", S, &sf) || S.size() < 88) return;
    if (NamedAge("LightCB") > 3) return;   // sin pasada del sol hace poco (menus, editor, noche)
    float Lv[3] = { L[0], L[1], L[2] }; if (!Norm(Lv)) return;
    const float* PV = &S[0];   // m_projectionView (mundo -> recorte)
    const float* eye = &S[80];  // m_eyepos
    const float* pp = &S[84];   // m_projectionParam
    // la vista de los shaders del sol (la de m_lightDir0 y la posicion rearmada con m_projectionParam) puede tener z negativa hacia
    // adelante (comentario 18/10 c de a748) y x / y con otro signo que la de la proyeccion: el signo de cada eje sale de projParam
    // (x_shader = ndc * pp.x * zC; x_proyeccion = ndc * |zC| / P00, P00 > 0). zC = pp.z / (prof - pp.w) con prof a mitad de rango
    const float zs = Sgn(pp[2] / ((fabsf(pp[3] - 0.5f) > 1e-4f) ? (0.5f - pp[3]) : 1e-4f));
    const float sx = Sgn(pp[0]) * zs * Sgn(S[16]), sy = Sgn(pp[1]) * zs * Sgn(S[21]);   // S[16] = P0, S[21] = P5
    Lv[0] *= sx; Lv[1] *= sy; Lv[2] *= zs;   // sol en la vista de la proyeccion
    // (27/10 e) la vista sale de m_projectionView y m_projection (V = P^-1 PV), no de m_view: el log de bc42ca3 mostro que R (w - ojo)
    // tampoco coincidia con lo que proyecta el juego (w del recorte 43 contra z de la vista -28). Con P de la forma
    // x' = P0 x + P2 z + P3, y' = P5 y + P6 z + P7, w' = z (verificado en el log: w = z exacto) cada fila de la vista es una
    // combinacion de filas de PV. VV[j][0..3]: fila j de la vista (mundo -> vista de la proyeccion)
    const float* P = &S[16];   // m_projection
    float VV[3][4];
    for (int i = 0; i < 4; i++) {
        VV[2][i] = PV[12 + i];
        VV[0][i] = (PV[i] - P[2] * PV[12 + i] - (i == 3 ? P[3] : 0.0f)) / (fabsf(P[0]) > 1e-6f ? P[0] : 1e-6f);
        VV[1][i] = (PV[4 + i] - P[6] * PV[12 + i] - (i == 3 ? P[7] : 0.0f)) / (fabsf(P[5]) > 1e-6f ? P[5] : 1e-6f);
    }
    s_vLen[0] = sqrtf(VV[0][0] * VV[0][0] + VV[0][1] * VV[0][1] + VV[0][2] * VV[0][2]);
    s_vLen[1] = sqrtf(VV[1][0] * VV[1][0] + VV[1][1] * VV[1][1] + VV[1][2] * VV[1][2]);
    s_vLen[2] = sqrtf(VV[2][0] * VV[2][0] + VV[2][1] * VV[2][1] + VV[2][2] * VV[2][2]);
    // (27/10 f) la vista sacada de PV puede ser un REFLEJO (determinante -1: P0 < 0 con x espejada): un producto cruz hecho en esa
    // vista sale con el signo cambiado respecto del mismo producto hecho en el mundo. El shader arma Up = cross(L, R) en vista:
    // se le avisa con el bit 8 de 317.w para que lo invierta (las manchas negras del partido de las 10:07 PC)
    const float det = VV[0][0] * (VV[1][1] * VV[2][2] - VV[1][2] * VV[2][1]) - VV[0][1] * (VV[1][0] * VV[2][2] - VV[1][2] * VV[2][0]) + VV[0][2] * (VV[1][0] * VV[2][1] - VV[1][1] * VV[2][0]);
    s_vDet = det;
    auto toV = [&](const float w[3], float v[3], bool point) { for (int j = 0; j < 3; j++) v[j] = VV[j][0] * w[0] + VV[j][1] * w[1] + VV[j][2] * w[2] + (point ? VV[j][3] : 0.0f); };
    // direccion hacia el sol en el mundo: la traspuesta de la rotacion de la vista
    float Lw[3]; for (int i = 0; i < 3; i++) Lw[i] = Lv[0] * VV[0][i] + Lv[1] * VV[1][i] + Lv[2] * VV[2][i];
    if (!Norm(Lw)) return;
    SunWorldHold(Lw, VV[2], lf == sf);
    for (int j = 0; j < 3; j++) Lv[j] = VV[j][0] * Lw[0] + VV[j][1] * Lw[1] + VV[j][2] * Lw[2];
    float up[3] = { 0, 1, 0 }; if (fabsf(Lw[1]) > 0.98f) { up[0] = 1; up[1] = 0; }
    float Rw[3]; Cross(up, Lw, Rw); if (!Norm(Rw)) return;
    float Uw[3]; Cross(Lw, Rw, Uw);
    // jugadores: los mas cercanos a la camara que caen en la pantalla
    static CharInfo ci[kCharSlots]; static bool alive[kCharSlots];
    CharSnapshot(ci, alive);
    struct Cand { float cw[3], cv[3], d; int cas; void* node; };
    std::vector<Cand> cand;
    int cAlive = 0, cNoPos = 0, cBehind = 0, cOff = 0, cFar = 0; float bestD = 1e9f;
    for (int sl = 0; sl < kCharSlots; sl++) {
        if (!alive[sl] || !ci[sl].node) continue;
        cAlive++;
        float pos[3]; if (!CharNodeWorldPos(ci[sl].node, pos)) { cNoPos++; continue; }
        Cand c; c.node = ci[sl].node; c.cw[0] = pos[0]; c.cw[1] = pos[1] + kHsUp; c.cw[2] = pos[2];   // (03/12) centro de la caja: la cadera de un jugador parado (cuerpo entero)
        toV(c.cw, c.cv, true);
        // en pantalla: con m_projectionView sobre la posicion en el mundo (no depende de como este armada m_view)
        float clip[4]; for (int j = 0; j < 4; j++) clip[j] = PV[4 * j] * c.cw[0] + PV[4 * j + 1] * c.cw[1] + PV[4 * j + 2] * c.cw[2] + PV[4 * j + 3];
        float clip2[4]; for (int j = 0; j < 4; j++) clip2[j] = P[4 * j] * c.cv[0] + P[4 * j + 1] * c.cv[1] + P[4 * j + 2] * c.cv[2] + P[4 * j + 3];
        c.d = sqrtf(Dot(c.cv, c.cv));
        if (c.d < bestD) { bestD = c.d; s_cNear[0] = c.cv[0]; s_cNear[1] = c.cv[1]; s_cNear[2] = c.cv[2]; s_cNear[3] = clip[3];
            for (int k = 0; k < 4; k++) { s_cClip[k] = clip[k]; s_cClip2[k] = clip2[k]; } }
        // (03/12) la caja es del cuerpo entero: alcanza con que la cadera O la cabeza esten en pantalla (en un primer plano de la
        // cara la cadera queda muy abajo del cuadro y antes eso descartaba al jugador)
        float hc[4]; const float hw[3] = { c.cw[0], c.cw[1] + 0.65f, c.cw[2] };
        for (int j = 0; j < 4; j++) hc[j] = PV[4 * j] * hw[0] + PV[4 * j + 1] * hw[1] + PV[4 * j + 2] * hw[2] + PV[4 * j + 3];
        const bool cFront = clip[3] > 0.05f, hFront = hc[3] > 0.05f;
        if (!cFront && !hFront) { cBehind++; continue; }
        const bool cOn = cFront && fabsf(clip[0] / clip[3]) <= 1.4f && fabsf(clip[1] / clip[3]) <= 1.4f;
        const bool hOn = hFront && fabsf(hc[0] / hc[3]) <= 1.4f && fabsf(hc[1] / hc[3]) <= 1.4f;
        if (!cOn && !hOn) { cOff++; continue; }
        if (c.d > 60.0f) { cFar++; continue; }
        // (14/11 0kygek) optimizacion: cabeza de menos de 32 px de alto en pantalla (camara del partido) = la sombra fina ocupa menos
        // de un pixel: se queda con la del estadio (como las de mas de 60 m) y no se repite la cascada para ella
        // (09/12 wn91iz, Agustin: "faltan sombras del kit sobre el cuerpo completo"; 09/12 06:3x: "las opciones de rendimiento quitalas,
        // todo se ve peor") ese corte dejaba la camara del partido SIEMPRE sin cajas (log 03/12: 0 cajas jugando): la manga no sombreaba
        // el brazo ni el short la rodilla, solo el mapa del estadio de 2-5 cm por texel. Ahora el corte es de 8 px (mas lejos que los 60 m)
        if (g_bbH && 0.25f * fabsf(P[5]) / (hFront ? hc[3] : clip[3]) * 0.5f * (float)g_bbH < 8.0f) { cFar++; continue; }
        cand.push_back(c);
    }
    s_cAlive = cAlive; s_cNoPos = cNoPos; s_cBehind = cBehind; s_cOff = cOff; s_cFar = cFar; s_cOk = (int)cand.size();
    s_cEye[0] = eye[0]; s_cEye[1] = eye[1]; s_cEye[2] = eye[2]; for (int k = 0; k < 4; k++) s_cPP[k] = pp[k]; s_cSgn[0] = sx; s_cSgn[1] = sy; s_cSgn[2] = zs;
    std::sort(cand.begin(), cand.end(), [](const Cand& a, const Cand& b) { return a.d < b.d; });
    const float half = s_half;
    // (03/12) fondo de la caja: hasta donde la sombra del punto mas alto toca el piso, en escalones (pocos estados de rasterizado)
    { const float need = (kHsUp + half * fabsf(Uw[1])) / (std::max)(Lw[1], 0.12f) + 0.3f;
      static const float kSteps[5] = { 2.5f, 4.0f, 6.0f, 9.0f, 13.0f };
      float bk = kSteps[4]; for (int k = 0; k < 5; k++) if (kSteps[k] >= need) { bk = kSteps[k]; break; }
      s_back = bk; s_biasScale.store(1.8f / (kHsFront + bk)); }
    const float zRange = kHsFront + s_back;
    // (03/12) cada jugador con la cascada del juego que lo contiene; tope de dibujos repetidos por cuadro (los de la cascada de
    // cada caja, contados en el cuadro anterior): el mas cercano entra siempre que no pase 3 veces el tope
    const float* V2 = g_cfg.live[kHsRowV2];
    const int budget = (std::max)(V2[2] > 0.5f ? (int)V2[2] : 0, 1000);   // (09/12 wn91iz) minimo 1000 (antes 320, el valor del ini de Agustin): con la camara del partido entran las 4 cajas (cada una repite su cascada); z559 solo lo sube
    int n = 0, used = 0, noCas = 0, overB = 0; Cand sel[kHsSlots]; s_cPart = 0;
    for (size_t ci2 = 0; ci2 < cand.size() && n < kHsSlots; ci2++) {
        Cand c = cand[ci2];
        c.cas = CascadeOf(c.cw, half, PV);
        if (c.cas < 0) { noCas++; continue; }
        const int cost = s_casCost[c.cas];
        if ((n > 0 && used + cost > budget) || (n == 0 && cost > 3 * budget)) { overB++; continue; }
        used += cost; sel[n++] = c;
    }
    s_cNoCas = noCas; s_cBudget = overB;
    int mask = 0;
    {   // (22/12 q6o44g) en que cajas entra la cabeza de los jugadores con hebras (con 30 cm de margen; sin esqueleto al dia, 1 m desde la cadera)
        int sm = 0; bool any = false;
        for (int sl = 0; sl < kCharSlots; sl++) {
            if (!alive[sl] || !ci[sl].node || !StrandChar(ci[sl].id)) continue;
            float p[3]; if (!CharNodeWorldPos(ci[sl].node, p)) { any = false; sm = 0; break; }
            any = true; p[1] += kHsUp; float m = 1.0f, hw[3];
            if (ExprHeadOfNode(ci[sl].node, hw, 0.3)) { const float dx = hw[0] - p[0], dy = hw[1] - p[1], dz = hw[2] - p[2]; if (dx * dx + dy * dy + dz * dz < 1.5f * 1.5f) { p[0] = hw[0]; p[1] = hw[1]; p[2] = hw[2]; m = 0.3f; } }
            for (int i = 0; i < n; i++) {
                const float d[3] = { p[0] - sel[i].cw[0], p[1] - sel[i].cw[1], p[2] - sel[i].cw[2] }; const float dl = Dot(d, Lw);
                if (fabsf(Dot(d, Rw)) < half + m && fabsf(Dot(d, Uw)) < half + m && dl < kHsFront + m && dl > -(s_back + m)) sm |= 1 << i;
            }
        }
        s_strandMask.store(any ? sm : 15, std::memory_order_relaxed);
    }
    for (int i = 0; i < kHsSlots; i++) s_slotCas[i].store(i < n ? sel[i].cas : -1);
    for (int i = 0; i < kHsSlots; i++) s_hudNode[i] = i < n ? sel[i].node : nullptr;   // (20/12) para las etiquetas de la vista Debug
    for (int i = 0; i < n; i++) {
        Cand c = sel[i]; mask |= 1 << c.cas;
        {   // (03/12) cabeza de este jugador: del esqueleto si esta al dia (y a una distancia creible de la cadera); si no, parado
            float hw[3], hv[3]; bool ok = ExprHeadOfNode(c.node, hw, 0.3);
            if (ok) { const float dx = hw[0] - c.cw[0], dy = hw[1] - c.cw[1], dz = hw[2] - c.cw[2]; if (dx * dx + dy * dy + dz * dz > 1.5f * 1.5f) ok = false; }
            if (!ok) { hw[0] = c.cw[0]; hw[1] = c.cw[1] + 0.67f; hw[2] = c.cw[2]; }
            toV(hw, hv, true);
            float* H = g_cfg.live[kHsRowHead + i]; H[0] = hv[0]; H[1] = hv[1]; H[2] = hv[2]; H[3] = 1.0f;
        }
        // (27/10 d) centro de la caja pegado a la grilla de texels del atlas (en el plano perpendicular al sol): la caja seguia
        // al jugador de a fracciones de texel y los bordes de la sombra (cuello de la camiseta sobre el cuello, menton) titilaban
        {
            const float tx = 2.0f * half / kHsSlotPx;
            float cr = Dot(c.cw, Rw), cu = Dot(c.cw, Uw), cl = Dot(c.cw, Lw);
            cr = floorf(cr / tx + 0.5f) * tx; cu = floorf(cu / tx + 0.5f) * tx;
            for (int k = 0; k < 3; k++) c.cw[k] = cr * Rw[k] + cu * Uw[k] + cl * Lw[k];
            toV(c.cw, c.cv, true);   // (merge 27/10) la vista sale de PV (piel 1702504), no de m_view
        }
        // m_projectionView propio: columna 0 = x, 1 = y, 2 = z, 3 = w (cada columna son 4 floats seguidos en memoria)
        // (03/12) z lineal = (dot(p - c, -L) + frente) / (frente + fondo): 0 = el frente de la caja (lo mas cerca del sol); invertida: 1 - eso
        float cb[128] = {};
        const float kz = s_reversed ? 1.0f : -1.0f;
        const float linC = (Dot(c.cw, Lw) + kHsFront) / zRange;
        cb[0] = Rw[0] / half; cb[1] = Rw[1] / half; cb[2] = Rw[2] / half; cb[3] = -Dot(c.cw, Rw) / half;
        cb[4] = Uw[0] / half; cb[5] = Uw[1] / half; cb[6] = Uw[2] / half; cb[7] = -Dot(c.cw, Uw) / half;
        cb[8] = kz * Lw[0] / zRange; cb[9] = kz * Lw[1] / zRange; cb[10] = kz * Lw[2] / zRange; cb[11] = s_reversed ? 1.0f - linC : linC;
        cb[15] = 1.0f;
        for (int k = 0; k < 16; k++) { cb[16 + k] = cb[k]; }   // m_projection igual (por si un VS proyecta en dos pasos con vista identidad)
        cb[32] = cb[37] = cb[42] = cb[47] = 1.0f;              // m_view = identidad
        g_dev.imm->UpdateSubresource(s_cb[i], 0, nullptr, cb, 0, 0);
        if (s_hdCb[i]) { cb[88] = cb[89] = (float)(kHsSlotPx / 2); cb[90] = -1.0f; cb[91] = 0.0f; g_dev.imm->UpdateSubresource(s_hdCb[i], 0, nullptr, cb, 0, 0); cb[88] = cb[89] = cb[90] = 0.0f; }   // (15/12 q6o44g)
        float* C = g_cfg.live[i == 0 ? kHsRowCenter : i == 3 ? kHsRowCenter4 : kHsRowCenter2 + i - 1]; C[0] = c.cv[0]; C[1] = c.cv[1]; C[2] = c.cv[2]; C[3] = (s_reversed ? 1.0f : 0.0f) + (S[16] < 0 ? 2.0f : 0.0f) + (S[21] < 0 ? 4.0f : 0.0f) + (s_vDet < 0 ? 8.0f : 0.0f);   // bit 0 z invertida, 1 / 2 signo de P0 / P5, 3 vista reflejada
    }
    s_casMask.store(mask);
    { float* G = g_cfg.live[kHsRowGeo]; G[0] = kHsFront; G[1] = s_back; G[2] = (float)kHsSlotPx; G[3] = 2.0f; }
    if (g_cfg.live[kHsRowSync][0] < 0.5f) for (int j = 0; j < 3; j++) for (int k = 0; k < 4; k++) g_cfg.live[kHsRowView + j][k] = VV[j][k];
    float Rv[3]; toV(Rw, Rv, false);
    I[0] = (float)n; I[1] = Lv[0]; I[2] = Lv[1]; I[3] = Lv[2];
    float* A = g_cfg.live[kHsRowAxis]; A[0] = Rv[0]; A[1] = Rv[1]; A[2] = Rv[2]; A[3] = half;
    s_count = n;
    double t = Now();
    if (t - s_logT > 10.0) { s_logT = t; int r = g_headShadowReplays.exchange(0);
        Log("sombra por personaje: %d cajas (cascadas %d %d %d %d), %d dibujos replicados en 10 s (z %s, fondo %.1f m); sin cascada %d, con la cascada que tiene lo que se ve %d, fuera del tope %d; dibujos por cascada en el ultimo cuadro %d / %d / %d; cara teselada en el atlas: %d dibujos, %d salteados, %d sin DS",
            n, s_slotCas[0].load(), s_slotCas[1].load(), s_slotCas[2].load(), s_slotCas[3].load(), r, s_reversed ? "invertida" : "normal", s_back, s_cNoCas, s_cPart, s_cBudget,
            s_casDrawsLast[0], s_casDrawsLast[1], s_casDrawsLast[2], s_tessDraws.exchange(0), s_tessEarly.exchange(0), s_tessNoDS.exchange(0));
        Log("sombra por personaje, camara en movimiento: %s; el sol del mundo se sostuvo %d cuadros de estos 10 s (la luz y la camara venian de cuadros distintos)",
            g_cfg.live[kHsRowSync][0] < 0.5f ? "cada punto va a la vista de sus cajas" : "SIN corregir (x857 = 1)", s_sunHeld); s_sunHeld = 0;
        Log("capsulas de luz de ambiente: %d (con la cabeza del esqueleto %d)", s_capN, s_capHead);
        Log("sombra cabeza (diag): personajes %d (sin posicion %d, detras %d, fuera de pantalla %d, lejos %d, validos %d); el mas cercano en vista (%.2f %.2f %.2f) w %.2f; ojo %.2f %.2f %.2f",
            s_cAlive, s_cNoPos, s_cBehind, s_cOff, s_cFar, s_cOk, s_cNear[0], s_cNear[1], s_cNear[2], s_cNear[3], s_cEye[0], s_cEye[1], s_cEye[2]);
        Log("sombra cabeza (diag): el mas cercano en recorte: con m_projectionView (%.2f %.2f %.2f %.2f), con m_projection x vista (%.2f %.2f %.2f %.2f); projParam (%.4f %.4f %.4f %.4f) -> signos de la vista del sol x %.0f y %.0f z %.0f; sol en vista %.3f %.3f %.3f",
            s_cClip[0], s_cClip[1], s_cClip[2], s_cClip[3], s_cClip2[0], s_cClip2[1], s_cClip2[2], s_cClip2[3], s_cPP[0], s_cPP[1], s_cPP[2], s_cPP[3], s_cSgn[0], s_cSgn[1], s_cSgn[2],
            g_cfg.live[kHsRowInfo][1], g_cfg.live[kHsRowInfo][2], g_cfg.live[kHsRowInfo][3]);
        Log("sombra cabeza (diag): largo de los ejes de la vista sacada de PV (deberian ser 1): %.3f %.3f %.3f; determinante %.2f", s_vLen[0], s_vLen[1], s_vLen[2], s_vDet);
        Log("sombra cabeza (diag): DSV del shadow map puesto %d veces (%d con targets de color, %d aceptadas); dibujos ahi: indexados %d, simples %d, instanciados %d, indexados instanciados %d; sin cascada reconocida %d, por otro DSV %d; vista vista (%d %d %dx%d), targets %d",
            s_dBindAny.exchange(0), s_dBindRT.exchange(0), s_dBindOk.exchange(0), s_dDraws[1].exchange(0), s_dDraws[0].exchange(0), s_dDraws[2].exchange(0), s_dDraws[3].exchange(0),
            s_dVpOff.exchange(0), s_dOtherDsv.exchange(0), s_dVpX.load(), s_dVpY.load(), s_dVpW.load(), s_dVpH.load(), s_dRtN.load()); }
}

int HeadShadowSlots() { return s_count; }
bool HeadShadowBodyOn() { return false; }   // (03/12) las piernas van dentro de la caja de cuerpo entero
// (27/10 f) estado de rasterizado para la repeticion: el del juego pero SIN descarte de caras. La caja propia puede tener la
// orientacion opuesta a la matriz de sombras del juego y entonces el descarte dejaba solo las caras de atras (sombra de la cara
// opuesta: manchas). Con las dos caras se queda la mas cercana al sol, como corresponde. Cache por estado original.
static std::mutex s_rsNoCullMx;   // (08/11 h) se llama desde los dibujos de cualquier contexto (hilos del juego): el mapa sin lock podia romper el heap
static std::atomic<ID3D11RasterizerState*> s_lastShadowRS{nullptr};   // (04/11 piel) el ultimo de la repeticion (pasada de sombras)
static ID3D11RasterizerState* NoCullRS(ID3D11RasterizerState* orig) {
    // (08/11) por descripcion (statecache.cpp), sin guardar punteros del juego: el mapa retenia cada estado del juego para siempre
    if (!g_dev.dev) return nullptr;
    D3D11_RASTERIZER_DESC rd{};
    if (orig) orig->GetDesc(&rd); else { rd.FillMode = D3D11_FILL_SOLID; rd.CullMode = D3D11_CULL_BACK; rd.DepthClipEnable = TRUE; }
    rd.CullMode = D3D11_CULL_NONE;
    // (03/12) sin recorte de profundidad: lo que esta delante del frente de la caja queda aplastado en el frente y da sombra igual.
    // El sesgo fijo del juego se pasa a la escala de la caja nueva (mas honda): en metros queda como estaba
    rd.DepthClipEnable = FALSE;
    rd.DepthBias = (INT)lroundf((float)rd.DepthBias * s_biasScale.load());
    return CachedRS(rd);
}
ID3D11RasterizerState* HeadShadowNoCullRS(ID3D11RasterizerState* orig) {
    ID3D11RasterizerState* r = NoCullRS(orig);
    if (r) s_lastShadowRS.store(r);   // (04/11 piel) lo usa tambien la cara teselada en el atlas
    return r;
}
// (04/11 piel) cara teselada en el atlas (hooks.cpp TessAtlas): mismo estado de rasterizado que la repeticion de la pasada de sombras
// (el del juego en esa pasada, con su sesgo de profundidad, sin descarte de caras) y profundidad "menor o igual" (o "mayor o igual"
// con la profundidad invertida del shadow map), escribiendo. El dibujo se hace solo si el atlas ya se limpio en este cuadro.
static ID3D11DepthStencilState* s_atlasDSS[2] = {};
// (13/12 hilo cejas, Agustin: "las cejas con hebras no tienen translucidez", "mejora con la dll", "mejora el rendimiento") MAPA DE OPACIDAD
// DE LAS CEJAS: R16F a media resolucion del atlas (2048 x 2048 = 8 MB; misma uv). BrowAtlas (hooks.cpp) dibuja ahi las hebras con
// pes_browdom_ps (mezcla aditiva: densidad optica) en lugar de meterlas en la profundidad del atlas a 4096; las pasadas del sol lo leen
// en t60 (pes_headshadow.hlsli). Se limpia con el atlas. x630 = 1 vuelve al metodo viejo (hebras en la profundidad)
static ID3D11BlendState* s_domBlend = nullptr; static bool s_domTried = false;
static std::atomic<int> s_domDraws{0};
static std::mutex s_domMx;   // se llama desde los dibujos de cualquier contexto (hilos del juego)
static std::atomic<bool> s_domReady{false};
static bool EnsureDom() {
    if (s_domReady.load(std::memory_order_acquire)) return true;
    std::lock_guard<std::mutex> lk(s_domMx);
    if (s_domTried) return s_domReady.load();
    s_domTried = true;
    if (!g_dev.dev) return false;
    D3D11_TEXTURE2D_DESC td{}; td.Width = kHsAtlas / 2; td.Height = kHsAtlas / 2; td.MipLevels = 1; td.ArraySize = 1; td.Format = DXGI_FORMAT_R16_FLOAT;
    td.SampleDesc.Count = 1; td.Usage = D3D11_USAGE_DEFAULT; td.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
    if (FAILED(g_dev.dev->CreateTexture2D(&td, nullptr, &s_domTex)) || FAILED(g_dev.dev->CreateRenderTargetView(s_domTex, nullptr, &s_domRTV)) ||
        FAILED(g_dev.dev->CreateShaderResourceView(s_domTex, nullptr, &s_domSRV))) {
        Log("cejas: no se pudo crear el mapa de opacidad");
        if (s_domSRV) s_domSRV->Release(); if (s_domRTV) s_domRTV->Release(); if (s_domTex) s_domTex->Release(); s_domSRV = nullptr; s_domRTV = nullptr; s_domTex = nullptr;
        return false;
    }
    D3D11_BLEND_DESC bd{}; bd.RenderTarget[0].BlendEnable = TRUE;
    bd.RenderTarget[0].SrcBlend = D3D11_BLEND_ONE; bd.RenderTarget[0].DestBlend = D3D11_BLEND_ONE; bd.RenderTarget[0].BlendOp = D3D11_BLEND_OP_ADD;
    bd.RenderTarget[0].SrcBlendAlpha = D3D11_BLEND_ONE; bd.RenderTarget[0].DestBlendAlpha = D3D11_BLEND_ONE; bd.RenderTarget[0].BlendOpAlpha = D3D11_BLEND_OP_ADD;
    bd.RenderTarget[0].RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_RED;
    g_dev.dev->CreateBlendState(&bd, &s_domBlend);
    Log("cejas: mapa de opacidad %dx%d R16F (8 MB) %s", kHsAtlas / 2, kHsAtlas / 2, s_domBlend ? "listo" : "SIN mezcla");
    s_domReady.store(s_domBlend != nullptr, std::memory_order_release);
    return s_domBlend != nullptr;
}
bool HeadDomActive() { return g_cfg.live[630][0] < 0.5f && s_dsv && EnsureDom(); }
ID3D11RenderTargetView* HeadDomRTV() { return s_domRTV; }
ID3D11BlendState* HeadDomBlend() { return s_domBlend; }
ID3D11ShaderResourceView* HeadDomSRV() { return (s_count > 0 && g_cfg.live[630][0] < 0.5f) ? s_domSRV : nullptr; }
ID3D11ShaderResourceView* HeadShadowDepthSRV() { return s_srv; }
void HeadDomNoteDraw() { s_domDraws.fetch_add(1, std::memory_order_relaxed); }
int HeadDomTakeDraws() { return s_domDraws.exchange(0); }
// (15/12 q6o44g, Agustin 12:20 "me gusta lo q me propusiste": ensanche a un pixel, normal doblada y MAPAS DE OPACIDAD DE 4 CAPAS) el pelo
// marcado como modelo con hebras (hairtan.cpp) se repite sobre este RGBA16F (2048 x 2048 = 32 MB, misma uv que el atlas) con
// pes_hairdom_ps y mezcla aditiva en las 4 capas; las pasadas del sol lo leen en t63 (pes_hairdom.hlsli). Se limpia con el atlas.
// Fila 721: x fuerza (0 = 1), y fondo de la ultima capa en mm (0 = 40), w = 1 apaga (vuelve la cuenta de grosor x densidad fija).
static ID3D11BlendState* s_hdBlend = nullptr; static bool s_hdTried = false; static std::mutex s_hdMx;
static std::atomic<bool> s_hdReady{false}; static std::atomic<int> s_hdDraws{0};
static bool EnsureHairDom() {
    if (s_hdReady.load(std::memory_order_acquire)) return true;
    std::lock_guard<std::mutex> lk(s_hdMx);
    if (s_hdTried) return s_hdReady.load();
    s_hdTried = true;
    if (!g_dev.dev) return false;
    D3D11_TEXTURE2D_DESC td{}; td.Width = kHsAtlas / 2; td.Height = kHsAtlas / 2; td.MipLevels = 1; td.ArraySize = 1; td.Format = DXGI_FORMAT_R16G16B16A16_FLOAT;
    td.SampleDesc.Count = 1; td.Usage = D3D11_USAGE_DEFAULT; td.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
    if (FAILED(g_dev.dev->CreateTexture2D(&td, nullptr, &s_hdTex)) || FAILED(g_dev.dev->CreateRenderTargetView(s_hdTex, nullptr, &s_hdRTV)) ||
        FAILED(g_dev.dev->CreateShaderResourceView(s_hdTex, nullptr, &s_hdSRV))) {
        Log("pelo con hebras: no se pudo crear el mapa de opacidad de 4 capas");
        if (s_hdSRV) s_hdSRV->Release(); if (s_hdRTV) s_hdRTV->Release(); if (s_hdTex) s_hdTex->Release(); s_hdSRV = nullptr; s_hdRTV = nullptr; s_hdTex = nullptr;
        return false;
    }
    D3D11_BLEND_DESC bd{}; bd.RenderTarget[0].BlendEnable = TRUE;
    bd.RenderTarget[0].SrcBlend = D3D11_BLEND_ONE; bd.RenderTarget[0].DestBlend = D3D11_BLEND_ONE; bd.RenderTarget[0].BlendOp = D3D11_BLEND_OP_ADD;
    bd.RenderTarget[0].SrcBlendAlpha = D3D11_BLEND_ONE; bd.RenderTarget[0].DestBlendAlpha = D3D11_BLEND_ONE; bd.RenderTarget[0].BlendOpAlpha = D3D11_BLEND_OP_ADD;
    bd.RenderTarget[0].RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_ALL;
    g_dev.dev->CreateBlendState(&bd, &s_hdBlend);
    bool cbOk = true; for (int i = 0; i < kHsSlots; i++) if (!s_hdCb[i]) cbOk = false;
    Log("pelo con hebras: mapa de opacidad de 4 capas %dx%d RGBA16F (32 MB) %s", kHsAtlas / 2, kHsAtlas / 2, (s_hdBlend && cbOk) ? "listo" : "SIN mezcla o sin cbuffer");
    s_hdReady.store(s_hdBlend != nullptr && cbOk, std::memory_order_release);
    return s_hdReady.load();
}
bool HeadHairDomActive() { return g_cfg.live[721][3] < 0.5f && g_cfg.live[309][0] >= 0.5f && s_dsv && EnsureHairDom(); }
ID3D11RenderTargetView* HeadHairDomRTV() { return s_hdRTV; }
ID3D11BlendState* HeadHairDomBlend() { return s_hdBlend; }
ID3D11Buffer* HeadHairDomCB(int i) { return (i >= 0 && i < kHsSlots) ? s_hdCb[i] : nullptr; }
ID3D11ShaderResourceView* HeadHairDomSRV() { return (s_count > 0 && g_cfg.live[721][3] < 0.5f && s_hdReady.load()) ? s_hdSRV : nullptr; }
void HeadHairDomNoteDraw() { s_hdDraws.fetch_add(1, std::memory_order_relaxed); }
int HeadHairDomTakeDraws() { return s_hdDraws.exchange(0); }
bool HeadShadowClearedThisFrame() { return s_clearFrame == PresentNo(); }
void HeadShadowTessNote(int what) { (what == 0 ? s_tessDraws : what == 1 ? s_tessEarly : s_tessNoDS).fetch_add(1, std::memory_order_relaxed); }
ID3D11RasterizerState* HeadShadowAtlasRS(ID3D11RasterizerState* cur) {
    if (ID3D11RasterizerState* rs = s_lastShadowRS.load()) return rs;
    return NoCullRS(cur);   // todavia no hubo repeticion: el del dibujo sin descarte de caras
}
ID3D11DepthStencilState* HeadShadowAtlasDSS() {
    const int k = s_reversed ? 1 : 0;
    if (!s_atlasDSS[k] && g_dev.dev) {
        D3D11_DEPTH_STENCIL_DESC dd{}; dd.DepthEnable = TRUE; dd.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ALL;
        dd.DepthFunc = s_reversed ? D3D11_COMPARISON_GREATER_EQUAL : D3D11_COMPARISON_LESS_EQUAL; dd.StencilEnable = FALSE;
        g_dev.dev->CreateDepthStencilState(&dd, &s_atlasDSS[k]);
    }
    return s_atlasDSS[k];
}
ID3D11ShaderResourceView* HeadShadowSRV() { return s_count > 0 ? s_srv : nullptr; }
ID3D11DepthStencilView* HeadShadowDSV() { return s_dsv; }
ID3D11Buffer* HeadShadowCB(int i) { return (i >= 0 && i < kHsSlots) ? s_cb[i] : nullptr; }
// (22/12 tc7k1c) b2 para los VS que proyectan con m_projection x m_viewWorld (cuerpo, ropa, botines): pes_hsworld_cs.hlsl. Se arma en la placa,
// dentro de la misma lista, una vez por cascada (Build); false = no se pudo (queda como antes). w806 = 1 vuelve a lo de antes
static ID3D11Buffer* s_cbW[kHsSlots] = {}; static ID3D11Buffer* s_cbS[kHsSlots] = {}; static ID3D11Buffer* s_cbU[kHsSlots] = {};   // s_cbS: (24/12 vcc50i) lo mismo con la vista de la ESCENA (ropa con fisica, abajo)
 static ID3D11UnorderedAccessView* s_cbUAV[kHsSlots] = {};
static ID3D11ComputeShader* s_worldCS = nullptr; static bool s_worldTried = false; static std::atomic<bool> s_worldOk{false}; static std::mutex s_worldMx;
bool HeadShadowTwoStepVS(uint64_t h) { return h == 0x4ee98934df1d2b2cULL || h == 0xc6ef0c7519ec95a5ULL || h == 0xfc4ae056ff89f736ULL || h == 0xad793f5286a2e699ULL; }
static bool EnsureWorld() {
    if (s_worldOk.load(std::memory_order_acquire)) return true;
    std::lock_guard<std::mutex> lk(s_worldMx);
    if (s_worldTried) return s_worldOk.load();
    s_worldTried = true;
    if (ID3DBlob* b = CompileNamedShader(L"pes_hsworld_cs.hlsl", "cs_5_0")) { g_dev.dev->CreateComputeShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s_worldCS); b->Release(); }
    bool ok = s_worldCS != nullptr;
    D3D11_BUFFER_DESC bd{}; bd.ByteWidth = 512; bd.Usage = D3D11_USAGE_DEFAULT;
    D3D11_UNORDERED_ACCESS_VIEW_DESC ud{}; ud.Format = DXGI_FORMAT_R32G32B32A32_FLOAT; ud.ViewDimension = D3D11_UAV_DIMENSION_BUFFER; ud.Buffer.NumElements = 32;
    for (int i = 0; i < kHsSlots && ok; i++) {
        bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER; ok = SUCCEEDED(g_dev.dev->CreateBuffer(&bd, nullptr, &s_cbW[i])) && SUCCEEDED(g_dev.dev->CreateBuffer(&bd, nullptr, &s_cbS[i]));
        bd.BindFlags = D3D11_BIND_UNORDERED_ACCESS; ok = ok && SUCCEEDED(g_dev.dev->CreateBuffer(&bd, nullptr, &s_cbU[i])) && SUCCEEDED(g_dev.dev->CreateUnorderedAccessView(s_cbU[i], &ud, &s_cbUAV[i]));
    }
    Log("sombra por personaje: cuerpo y ropa ubicados con la vista de la luz de su cascada: %s", ok ? "listo (w806 = 1 = como antes)" : "NO se pudo, queda como antes");
    s_worldOk.store(ok, std::memory_order_release); return ok;
}
ID3D11Buffer* HeadShadowCBWorld(int i) { return (i >= 0 && i < kHsSlots) ? s_cbW[i] : nullptr; }
static bool BuildWorldInto(ID3D11DeviceContext* c, int cas, ID3D11Buffer** dst) {   // con el b2 de la cascada (o de la escena: cas -1, todas las cajas) puesto en el VS
    { const float w = g_cfg.live[806][3]; if ((w > 0.5f && w < 1.5f) || !EnsureWorld()) return false; }   // 1 = como antes; 2 = en su lugar, armado en cada dibujo
    ID3D11Buffer* b = nullptr; UINT first = 0, num = 0; ID3D11DeviceContext1* c1 = nullptr;
    if (SUCCEEDED(c->QueryInterface(__uuidof(ID3D11DeviceContext1), (void**)&c1)) && c1) c1->VSGetConstantBuffers1(2, 1, &b, &first, &num); else c->VSGetConstantBuffers(2, 1, &b);
    if (!b) { if (c1) c1->Release(); return false; }
    D3D11_BUFFER_DESC bd; b->GetDesc(&bd);
    if (bd.ByteWidth < first * 16 + 480) { b->Release(); if (c1) c1->Release(); return false; }
    ID3D11ComputeShader* oCS = nullptr; c->CSGetShader(&oCS, nullptr, nullptr);
    ID3D11Buffer* oB[2] = {}; UINT oF[2] = {}, oN[2] = {}; if (c1) c1->CSGetConstantBuffers1(0, 2, oB, oF, oN); else c->CSGetConstantBuffers(0, 2, oB);
    ID3D11UnorderedAccessView* oU = nullptr; c->CSGetUnorderedAccessViews(0, 1, &oU); const UINT keep = (UINT)-1; ID3D11UnorderedAccessView* nu = nullptr;
    c->CSSetShader(s_worldCS, nullptr, 0);
    if (first && c1) c1->CSSetConstantBuffers1(0, 1, &b, &first, &num); else c->CSSetConstantBuffers(0, 1, &b);
    for (int i = 0; i < kHsSlots; i++) {
        const int sc = s_slotCas[i].load(std::memory_order_relaxed);
        if ((cas < 0 ? sc < 0 : sc != cas) || !s_cb[i]) continue;
        c->CSSetConstantBuffers(1, 1, &s_cb[i]); c->CSSetUnorderedAccessViews(0, 1, &s_cbUAV[i], &keep); c->Dispatch(1, 1, 1);
        c->CSSetUnorderedAccessViews(0, 1, &nu, &keep); c->CopyResource(dst[i], s_cbU[i]);
    }
    c->CSSetShader(oCS, nullptr, 0); if (oCS) oCS->Release();
    for (UINT k = 0; k < 2; k++) { if (c1 && oB[k] && (oF[k] || (oN[k] && oN[k] < 4096))) c1->CSSetConstantBuffers1(k, 1, &oB[k], &oF[k], &oN[k]); else c->CSSetConstantBuffers(k, 1, &oB[k]); if (oB[k]) oB[k]->Release(); }
    c->CSSetUnorderedAccessViews(0, 1, &oU, &keep); if (oU) oU->Release();
    b->Release(); if (c1) c1->Release();
    return true;
}
bool HeadShadowBuildWorld(ID3D11DeviceContext* c, int cas) { return BuildWorldInto(c, cas, s_cbW); }

// ---------------------------------------------------------------- ropa con fisica en el atlas
// (24/12 vcc50i, Agustin: "las sombras bajo la remera que no estan", "que no den glitches a la remera") El mod de ropa (cloth-mod) cambia los
// vertices de la prenda solo en la pasada de color; en la de sombras queda la tela QUIETA. Por eso el atlas tenia 2 cm de margen para la ropa y el
// ruedo no daba sombra sobre el short. Ahora:
//   1) la prenda que se ve se repite en el atlas desde el G-buffer (hooks.cpp KitAtlas), donde el buffer simulado ya esta puesto. Sale en la pose
//      de reposo y la mueven los huesos, igual que la del juego: sirve el mismo VS, con un b2 armado con la vista de la escena (s_cbS)
//   2) la prenda quieta de la pasada de sombras NO se saca (un jugador fuera de cuadro no pasa por el G-buffer y su sombra en el pasto quedaria con un
//      agujero): se corre z882 cm hacia atras del sol, detras de la que se ve
//   3) con eso el margen de la ropa baja a y882 mm (pes_headshadow.hlsli)
// Seguro: el margen baja solo si se comprobo, al ejecutar las listas, que el atlas se limpia ANTES de repetir la ropa, y si la prenda quieta se
// reconoce en la pasada de sombras (mismo buffer de indices). Si no, queda como antes y lo dice el registro.
//   882 (ini): x 1 = prendido, y margen en mm (0 = 8), z cuanto se corre la quieta en cm (0 = 4), w 1 = vista de prueba: en damero, lo que se suma
//   883 (DLL): x 0..1 margen nuevo activo, y prendas repetidas en el cuadro, z prendas quietas corridas, w 1 = orden comprobado
static const int kKitRow = 882, kKitInfo = 883, kKitIbs = 128;
static std::atomic<uint64_t> s_kitIb[kKitIbs]; static std::atomic<int> s_kitIbF[kKitIbs];
static std::atomic<int> s_kitDraws{0}, s_kitSim{0}, s_kitStill{0};
static std::atomic<int> s_kitCand{0}; static std::atomic<bool> s_kitWide{false};   // costo: con mas de 160 dibujos por cuadro (camara abierta, jugadores chicos) no se repite nada
static std::atomic<bool> s_kitOrdOk{false}, s_kitQuit{false};
static std::mutex s_ordMx; static std::map<ID3D11CommandList*, int> s_ordList;
static bool s_ordCleared = false; static int s_ordGood = 0, s_ordBad = 0, s_ordScore = 0, s_ordTried = 0, s_kitMatch = 0;
static bool KitOn() { return kParamCount > kKitInfo && !g_cfg.bypass && g_cfg.live[kKitRow][0] > 0.5f && g_cfg.live[309][0] > 0.5f && !(g_cfg.live[806][3] > 0.5f && g_cfg.live[806][3] < 1.5f); }
bool HeadShadowKitWant() { return KitOn() && !s_kitQuit.load(std::memory_order_relaxed) && s_count > 0 && s_dsv && s_clearFrame >= PresentNo() - 1; }   // -1: el juego graba parte del cuadro que sigue antes del Present
bool HeadShadowKitRoom(int boxes) { s_kitCand.fetch_add(boxes, std::memory_order_relaxed); return !s_kitWide.load(std::memory_order_relaxed); }
void HeadShadowKitNote(bool sim, int boxes) { s_kitDraws.fetch_add(boxes, std::memory_order_relaxed); if (sim) s_kitSim.fetch_add(1, std::memory_order_relaxed); }
static std::atomic<int> s_kitOrd[4];   // 0 / 1 torso sin / con remera ya dibujada en su lista, 2 / 3 remera sin / con torso ya dibujado
void HeadShadowKitOrder(int what) { s_kitOrd[what & 3].fetch_add(1, std::memory_order_relaxed); }
bool HeadShadowBuildScene(ID3D11DeviceContext* c) { return BuildWorldInto(c, -1, s_cbS); }
ID3D11Buffer* HeadShadowCBScene(int i) { return (i >= 0 && i < kHsSlots) ? s_cbS[i] : nullptr; }
// modelos (buffer de indices: el mod de ropa no lo cambia) con alguna prenda repetida desde el G-buffer en los ultimos cuadros
static uint64_t KitIbKey(ID3D11DeviceContext* c) {
    ID3D11Buffer* ib = nullptr; DXGI_FORMAT f; UINT o = 0; c->IAGetIndexBuffer(&ib, &f, &o); if (!ib) return 0;
    const uint64_t k = ((uint64_t)(uintptr_t)ib ^ ((uint64_t)o << 40)) * 0x9E3779B97F4A7C15ull; ib->Release(); return k ? k : 1;
}
static bool KitIbFind(uint64_t k, int now, bool add) {
    int old = 0; const int h = (int)(k >> 57);   // 0..127
    for (int j = 0; j < 8; j++) {
        const int i = (h + j) % kKitIbs;
        if (s_kitIb[i].load(std::memory_order_relaxed) == k) { if (add) s_kitIbF[i].store(now, std::memory_order_relaxed); return now - s_kitIbF[i].load(std::memory_order_relaxed) <= 6; }
        if (s_kitIbF[i].load(std::memory_order_relaxed) < s_kitIbF[(h + old) % kKitIbs].load(std::memory_order_relaxed)) old = j;
    }
    if (add) { const int i = (h + old) % kKitIbs; s_kitIb[i].store(k, std::memory_order_relaxed); s_kitIbF[i].store(now, std::memory_order_relaxed); }
    return false;
}
bool HeadShadowKitKnown(ID3D11DeviceContext* c) { const uint64_t k = KitIbKey(c); return k && KitIbFind(k, PresentNo(), false); }
void HeadShadowKitAdd(ID3D11DeviceContext* c) { if (const uint64_t k = KitIbKey(c)) KitIbFind(k, PresentNo(), true); }
bool HeadShadowKitStill(ID3D11DeviceContext* c) {   // en la pasada de sombras: esta prenda se repite tambien desde el G-buffer?
    if (!KitOn() || !s_kitOrdOk.load(std::memory_order_relaxed) || !HeadShadowKitKnown(c)) return false;
    s_kitStill.fetch_add(1, std::memory_order_relaxed); return true;
}
void HeadShadowKitPush(D3D11_VIEWPORT& vp) {   // corre la profundidad hacia atras del sol. 0.73 = donde cae el jugador en la caja (1.5 m de frente en 5.5)
    const float cm = g_cfg.live[kKitRow][2] > 0.0f ? (std::min)(g_cfg.live[kKitRow][2], 15.0f) : 4.0f, range = kHsFront + s_back;
    const float d = (std::min)(cm * 0.01f / range / (std::max)(s_back / range, 0.3f), 0.2f);
    if (s_reversed) vp.MaxDepth = 1.0f - d; else vp.MinDepth = d;
}
// orden real en la placa: 1 = la lista limpia el atlas, 2 = repite ropa, 4 = limpia despues de repetir. Se mira al ejecutarla
// (26/12 tc7k1c, Agustin: "podes revisar la sombra propia de la cabeza para que sirva para el cuerpo y las partes de la remera lo de abajo") en su
// partido el G-buffer (la ropa) se ejecuta ANTES que el shadow map del sol, que es quien limpiaba el atlas: la ropa repetida se borraba, a los 1200
// cuadros esto se apagaba ("no se puede") y quedaba el margen de 2 cm, sin sombra del ruedo ni de la manga. Con ese orden (s_kitRev) la limpieza ya no
// va grabada en la lista del shadow map: se hace en el inmediato, justo antes de la primera lista del cuadro que use el atlas. Vuelta = lo que va
// desde despues de un shadow map hasta el siguiente. bits: 8 = la lista traia la limpieza del juego (salteada)
static bool s_revAfter = true; static int s_revClears = 0; static bool s_revS = false, s_revK = false;
static void AtlasClearNow() {
    ID3D11DeviceContext* c = g_dev.imm; if (!c || !s_dsv) return;
    const float z4[4] = { 0, 0, 0, 0 }; c->ClearDepthStencilView(s_dsv, D3D11_CLEAR_DEPTH, s_reversed ? 0.0f : 1.0f, 0);
    if (s_domRTV) c->ClearRenderTargetView(s_domRTV, z4);
    if (s_hdRTV) c->ClearRenderTargetView(s_hdRTV, z4);
}
void HeadShadowOrdRun(int bits) {   // solo contexto inmediato
    if (s_kitRev.load(std::memory_order_relaxed)) {
        if (!(bits & (2 | 8))) return;
        if (s_revAfter) { AtlasClearNow(); s_revAfter = false; s_revClears++; }
        if (bits & 2) s_revK = true;
        if (bits & 8) { s_revAfter = true; s_revS = true; }
        return;
    }
    if (bits & 2) { if (!(bits & 4) && ((bits & 1) || s_ordCleared)) s_ordGood++; else s_ordBad++; }
    if (bits & 1) s_ordCleared = true;
}
void HeadShadowOrdFinish(ID3D11CommandList* l, int bits) {
    if (!l || !bits) return;
    std::lock_guard<std::mutex> lk(s_ordMx); if (s_ordList.size() > 256) s_ordList.clear();   // listas que nunca se ejecutaron
    s_ordList[l] = bits;
}
void HeadShadowOrdExec(ID3D11CommandList* l) {
    int bits = 0;
    { std::lock_guard<std::mutex> lk(s_ordMx); if (s_ordList.empty()) return; auto it = s_ordList.find(l); if (it == s_ordList.end()) return; bits = it->second; s_ordList.erase(it); }
    HeadShadowOrdRun(bits);
}
void HeadShadowKitPresent() {
    if (kParamCount <= kKitInfo) return;
    static double s_t = 0, s_log = 0; static float s_k = 0; static int s_nD = 0, s_nS = 0, s_nQ = 0, s_nF = 0, s_nBad = 0;
    const double t = Now(); const float dt = (float)std::clamp(t - s_t, 0.0, 0.1); s_t = t;
    const int dr = s_kitDraws.exchange(0), sm = s_kitSim.exchange(0), st = s_kitStill.exchange(0), cand = s_kitCand.exchange(0);
    if (cand > 160) s_kitWide = true; else if (cand > 0 && cand < 110) s_kitWide = false;
    if (s_kitRev) {   // con el orden dado vuelta: una sola limpieza por cuadro = la ropa y el shadow map caen en la misma vuelta
        if (s_revK && s_revS) { if (s_revClears <= 1) s_ordGood = 1; else s_ordBad = 1; }
        if (s_revK && !s_revS) s_revAfter = true;   // cuadro sin shadow map: que la ropa no se acumule
        s_revClears = 0; s_revK = s_revS = false;
    }
    if (s_ordGood + s_ordBad > 0) {   // cuadro con ropa repetida y ejecutada
        s_ordTried++; if (s_ordBad) { s_nBad++; s_ordScore = (std::max)(s_ordScore - 1, 0); } else s_ordScore = (std::min)(s_ordScore + 1, 60);
        if (s_ordScore >= 12) s_kitOrdOk = true; else if (s_ordScore == 0) s_kitOrdOk = false;
        if (!s_kitRev && !s_kitQuit && s_ordTried >= 40 && s_ordScore == 0) { s_kitRev = true; s_revAfter = true; s_ordTried = 0; s_nBad = 0; Log("ropa con fisica en la sombra: el juego dibuja la ropa antes que el shadow map: el atlas se limpia antes de la primera lista del cuadro"); }
        if (s_ordTried > 1200 && !s_kitOrdOk && !s_kitQuit) { s_kitRev = false; s_kitQuit = true; Log("ropa con fisica en la sombra: el atlas se limpia DESPUES de repetir la ropa (%d cuadros mal de %d): no se usa, queda el margen de 2 cm", s_nBad, s_nF); }
    }
    s_ordGood = s_ordBad = 0; s_ordCleared = false;
    if (dr > 0) s_kitMatch = std::clamp(s_kitMatch + (st > 0 ? 1 : -1), 0, 30);
    const bool on = KitOn() && s_kitOrdOk && !s_kitQuit && s_kitMatch >= 6 && !s_kitWide;
    s_k = on ? (std::min)(s_k + dt / 0.3f, 1.0f) : 0.0f;   // entra de a poco; se va de golpe (sin la ropa repetida el margen chico mancha)
    float* I = g_cfg.live[kKitInfo]; I[0] = s_k; I[1] = (float)dr; I[2] = (float)st; I[3] = s_kitOrdOk ? 1.0f : 0.0f;
    s_nD += dr; s_nS += sm; s_nQ += st; if (dr) s_nF++;
    if (t - s_log > 10.0) { s_log = t;
        { int o[4]; for (int k = 0; k < 4; k++) o[k] = s_kitOrd[k].exchange(0);
          if (o[0] + o[1] > 0) Log("orden de dibujo remera / torso (10 s, por lista): torso antes que toda remera %d, torso despues de alguna %d; remera antes que todo torso %d, remera despues de alguno %d", o[0], o[1], o[2], o[3]); }
        if (KitOn() && (s_nF || s_count > 0))
        Log("ropa con fisica en la sombra (x882): %s; en 10 s %d cuadros, %d dibujos en el atlas, %d prendas con la tela simulada, %d prendas quietas corridas, %d cuadros con el orden al reves; margen %.1f mm",
            on ? "ACTIVA" : s_kitWide ? "en espera (camara abierta)" : s_kitQuit ? "no se puede" : !s_kitOrdOk ? "comprobando el orden" : "no se reconoce la prenda quieta", s_nF, s_nD, s_nS, s_nQ, s_nBad, 20.0f + ((g_cfg.live[kKitRow][1] > 0.0f ? std::clamp(g_cfg.live[kKitRow][1], 1.0f, 20.0f) : 8.0f) - 20.0f) * s_k);
        s_nD = s_nS = s_nQ = s_nF = s_nBad = 0; }
}
void HeadShadowViewport(int i, D3D11_VIEWPORT& vp) { vp.TopLeftX = (float)((i % 2) * kHsSlotPx); vp.TopLeftY = (float)((i / 2) * kHsSlotPx); vp.Width = vp.Height = (float)kHsSlotPx; vp.MinDepth = 0; vp.MaxDepth = 1; }

// el DSV es el shadow map del sol del juego? (se compara el recurso con el SRV que las reglas guardan como "ShadowMap")
static bool IsGameShadowRes(ID3D11DepthStencilView* v) {
    if (!v) return false;
    int f = PresentNo();
    if (s_shadowResFrame != f) { s_shadowResFrame = f; s_shadowRes = NamedSRVResource("ShadowMap"); }
    if (!s_shadowRes) return false;
    ID3D11Resource* r = nullptr; v->GetResource(&r); if (!r) return false;
    bool same = (r == s_shadowRes); r->Release();
    return same;
}
bool HeadShadowIsGameRes(ID3D11DepthStencilView* v) { return IsGameShadowRes(v); }   // (02/11) sin exigir cabezas (registro de sombras)
bool HeadShadowIsGameShadow(ID3D11DepthStencilView* v) { return s_count > 0 && IsGameShadowRes(v); }
// OMSetRenderTargets: el DSV es el shadow map del sol? se acepta aunque vengan targets de color (nulos o no: algunos motores
// ponen un target "tonto" en la pasada de sombras)
ID3D11DepthStencilView* HeadShadowBind(UINT n, ID3D11RenderTargetView* const* rt, ID3D11DepthStencilView* dsv) {
    if (!dsv || !IsGameShadowRes(dsv)) return nullptr;
    s_dBindAny.fetch_add(1, std::memory_order_relaxed);
    int nr = 0; if (rt) for (UINT i = 0; i < n && i < 8; i++) if (rt[i]) nr++;
    if (nr) s_dBindRT.fetch_add(1, std::memory_order_relaxed);
    s_dRtN.store(nr);
    if (s_count <= 0) return nullptr;
    s_dBindOk.fetch_add(1, std::memory_order_relaxed); DbgCnt(kDcSmBind);
    return dsv;
}
// el juego limpia su shadow map: se limpia el atlas con el mismo valor (y se aprende si la profundidad es invertida)
int HeadShadowOnClear(ID3D11DeviceContext* c, ID3D11DepthStencilView* v, float depth) {   // 1 = limpio el atlas en este contexto, 2 = lo limpia HeadShadowOrdRun, 0 = nada
    if (!IsGameShadowRes(v) || !s_dsv) return 0;
    bool rev = depth < 0.5f;
    if (rev != s_reversed) { s_reversed = rev; Log("sombra cabeza: el juego limpia el shadow map a %.0f (profundidad %s)", depth, rev ? "invertida" : "normal"); }
    int f = PresentNo();
    if (s_clearFrame == f) return 0;
    s_clearFrame = f;
    s_cascadeDSV.store(nullptr);
    if (s_kitRev.load(std::memory_order_relaxed)) return 2;
    c->ClearDepthStencilView(s_dsv, D3D11_CLEAR_DEPTH, depth, 0);
    if (s_domRTV) { const float z4[4] = { 0, 0, 0, 0 }; c->ClearRenderTargetView(s_domRTV, z4); }   // (13/12) mapa de opacidad de las cejas
    if (s_hdRTV) { const float z4[4] = { 0, 0, 0, 0 }; c->ClearRenderTargetView(s_hdRTV, z4); }   // (15/12 q6o44g) mapa de opacidad de 4 capas del pelo
    return 1;
}
bool HeadShadowIsNearCascade(ID3D11DeviceContext* c, ID3D11DepthStencilView* dsv, int kind) { return HeadShadowCascadeProbe(c, dsv, kind) == 0; }   // (03/12) queda por compatibilidad
void HeadShadowRelease() {
    for (auto*& d : s_atlasDSS) { if (d) d->Release(); d = nullptr; }
    for (int i = 0; i < kHsSlots; i++) { if (s_cb[i]) s_cb[i]->Release(); s_cb[i] = nullptr; }
    { std::lock_guard<std::mutex> lk(s_casMx); for (int i = 0; i < 3; i++) { if (s_casStage[i]) s_casStage[i]->Release(); s_casStage[i] = nullptr; s_casStageSize[i] = 0; } }
    if (s_srv) s_srv->Release(); if (s_dsv) s_dsv->Release(); if (s_tex) s_tex->Release(); s_srv = nullptr; s_dsv = nullptr; s_tex = nullptr;
    if (s_domBlend) s_domBlend->Release(); if (s_domSRV) s_domSRV->Release(); if (s_domRTV) s_domRTV->Release(); if (s_domTex) s_domTex->Release();
    s_domReady.store(false); s_domBlend = nullptr; s_domSRV = nullptr; s_domRTV = nullptr; s_domTex = nullptr; s_domTried = false;
    for (int i = 0; i < kHsSlots; i++) { if (s_hdCb[i]) s_hdCb[i]->Release(); s_hdCb[i] = nullptr; }   // (15/12 q6o44g)
    if (s_hdBlend) s_hdBlend->Release(); if (s_hdSRV) s_hdSRV->Release(); if (s_hdRTV) s_hdRTV->Release(); if (s_hdTex) s_hdTex->Release();
    s_hdReady.store(false); s_hdBlend = nullptr; s_hdSRV = nullptr; s_hdRTV = nullptr; s_hdTex = nullptr; s_hdTried = false;
}

int HeadShadowSlotOfNode(const void* node, int* cas) { if (node) for (int i = 0; i < kHsSlots; i++) if (s_hudNode[i] == node) { if (cas) *cas = s_slotCas[i].load(); return i; } return -1; }
// (20/12, Agustin: "posicionamiento del sol angulos de la sombra, resolucion de la sombra, que proyecta sombra") prueba Debug: estado en vivo
// (22/12 tc7k1c) revision.cpp: jugadores a la vista, cajas en uso, sin cascada, fuera del tope de dibujos
void HeadShadowCounts(int o[4]) { o[0] = s_cOk; o[1] = s_count; o[2] = s_cNoCas; o[3] = s_cBudget; }
std::string HeadShadowProbeText() {
    char b[1500]; const float* I = g_cfg.live[kHsRowInfo];
    snprintf(b, sizeof b, "shadow map del juego: cada cascada %d x %d px (3 apiladas), profundidad %s; dibujos que proyectan por cascada en el ultimo cuadro: cerca %d, media %d, lejos %d\r\n"
        "sombra por personaje del mod: atlas %d x %d, %d cajas de %d px (caja de %.1f m hacia el sol + %.1f m de fondo, %.2f m de medio ancho = %.2f mm por pixel)\r\n"
        "  cajas usadas este cuadro %d (cascada de cada una %d %d %d %d); personajes vistos %d: sin posicion %d, detras de la camara %d, fuera de pantalla %d, lejos %d, validos %d; sin cascada %d, fuera del tope %d\r\n"
        "  sol en la vista de la camara (x derecha, y arriba, z fondo): %.3f %.3f %.3f; capsulas de luz de ambiente %d",
        s_dVpW.load(), s_dVpH.load(), s_reversed ? "invertida" : "normal", s_casDrawsLast[0], s_casDrawsLast[1], s_casDrawsLast[2],
        kHsAtlas, kHsAtlas, kHsSlots, kHsSlotPx, kHsFront, s_back, g_cfg.live[kHsRowAxis][3], g_cfg.live[kHsRowAxis][3] * 2000.0f / kHsSlotPx,
        s_count, s_slotCas[0].load(), s_slotCas[1].load(), s_slotCas[2].load(), s_slotCas[3].load(), s_cAlive, s_cNoPos, s_cBehind, s_cOff, s_cFar, s_cOk, s_cNoCas, s_cBudget,
        I[1], I[2], I[3], s_capN);
    return b;
}

} // namespace fx
