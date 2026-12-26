// PES21 FX (25/10) - manos de TorsoBody: skinning por cuaterniones duales y formas correctivas por pose (puno, dedos que se
// apoyan entre si, nudillos, venas que se marcan al cerrar). Todo el calculo esta en el vertex shader (shaders\pes_hands.hlsli,
// incluido en el VS de la piel 1c02a92a y en el de sombras c6ef0c75); la DLL solo reconoce el dibujo de cada mano por su
// cantidad de indices (la malla arm_mat de hand_l / hand_r de TorsoBody: x302 / y302) y le enlaza en t126 los datos por vertice
// de esa mano (textures\pes_hand_l.dds / pes_hand_r.dds, generados con la malla). Cualquier otro dibujo de esos VS no recibe
// t126 y sigue con el skinning del juego. x300 = 0 apaga todo (la mano vuelve exactamente a la del juego).
// (26/10) Filas 300..302 de t120 (antes 200..202: la tabla de tonos de piel por jugador de skintone.cpp usa 194..254 y las
// borraba en cada cuadro, asi que la tarjeta no se podia prender y la DLL nunca reconocia la mano).
#include "core.h"
#include <atomic>
#include <cmath>

namespace fx {

static std::atomic<int> s_handLogs{0};

ID3D11ShaderResourceView* HandDataFor(uint64_t vsHash, UINT indexCount, UINT start, INT base) {
    if (vsHash != 0x1c02a92ab4ae3362ULL && vsHash != 0xc6ef0c7519ec95a5ULL) return nullptr;
    UINT left = (UINT)(g_cfg.live[302][0] + 0.5f), right = (UINT)(g_cfg.live[302][1] + 0.5f);
    if (g_cfg.live[300][0] < 0.5f) {   // apagadas: avisar una vez si llega una mano (asi el log dice por que no se deforma)
        static std::atomic<bool> s_offNoted{false};
        if ((indexCount == left || indexCount == right) && !s_offNoted.exchange(true)) Log("manos: llega la mano (%u indices) pero la tarjeta esta apagada (x300 = 0)", indexCount);
        return nullptr;
    }
    const char* f = nullptr;
    if (left && indexCount == left) f = "file:textures\\pes_hand_l.dds";
    else if (right && indexCount == right) f = "file:textures\\pes_hand_r.dds";
    if (!f) return nullptr;
    ID3D11ShaderResourceView* v = FileTextureAny(f);
    if (s_handLogs.load(std::memory_order_relaxed) < 12) {
        s_handLogs++;
        Log("manos: dibujo de la mano %s (VS %016llx, %u indices, inicio %u, base %d): datos %s", indexCount == left ? "izquierda" : "derecha",
            (unsigned long long)vsHash, indexCount, start, base, v ? "enlazados en t126" : "NO CARGADOS");
    }
    return v;
}

// (26/10, v12.7) musculos con textura: los brazos y piernas de TorsoBody v12.6 (cada malla de piel con su cantidad de indices)
// reciben en t126 del VS 1c02a92a sus datos (textures\pes_limb_*.dds: huesos del codo / la rodilla, ejes de reposo y por vertice
// cuanto es biceps, antebrazo, deltoides, isquios, pantorrilla, cuadriceps y venas). El VS mide la pose como musculo.cpp
// (codo y rodilla doblados, brazo levantado) y le pasa al PS de la piel cuanto marcar el relieve muscular y las venas; los
// brazos y las manos reciben ademas la textura de venas (textures\pes_veins_arm.dds) en t29 del PS. x305 = 0 apaga todo.
struct LimbEntry { UINT idx; const char* file; bool arm; bool cloth = false; };   // (24/12) cloth = prenda sobre la pierna (calentador): VS 1c9bde0e y su sombra
static const LimbEntry kLimbs[] = {
    { 37458, "file:textures\\pes_limb_arm.dds", true },            { 37461, "file:textures\\pes_limb_arm_cap.dds", true },
    { 34272, "file:textures\\pes_limb_arm_glove.dds", true },      { 34278, "file:textures\\pes_limb_arm_glove_cap.dds", true },
    { 50340, "file:textures\\pes_limb_thigh_short.dds", false },   { 33102, "file:textures\\pes_limb_thigh_middle.dds", false },
    { 21690, "file:textures\\pes_limb_thigh_long.dds", false },    { 51876, "file:textures\\pes_limb_thigh_short_classic.dds", false },
    { 24525, "file:textures\\pes_limb_thigh_middle_classic.dds", false }, { 15996, "file:textures\\pes_limb_thigh_long_classic.dds", false },
    // (06/12) brazo nuevo del modelo unico (cuerpo_u_1..6, malla 4: brazo de Konami subdividido y esculpido, 6524 vertices)
    { 37752, "file:textures\\pes_limb_arm_u.dds", true },
    // (15/12 vcc50i) piernas NUEVAS (thigh_* rehechos desde un escaneo, UV propia; tools/fox/piernas): cabecera tipo 4 / 5 (pes_limbs.hlsli
    // PesLegMorphT). El muslo corto lleva 1 triangulo degenerado (65280 = la boca) y las classic 2 / 3 para no chocar con nada.
    { 65283, "file:textures\\pes_limb_thigh2_short.dds", false },  { 47616, "file:textures\\pes_limb_thigh2_middle.dds", false },
    { 34560, "file:textures\\pes_limb_thigh2_long.dds", false },   { 65289, "file:textures\\pes_limb_thigh2_short_classic.dds", false },
    { 49158, "file:textures\\pes_limb_thigh2_middle_classic.dds", false }, { 33030, "file:textures\\pes_limb_thigh2_long_classic.dds", false },
    // (19/12 vcc50i) pierna ENTERA hasta el botin en los tres largos (la media va puesta encima): conteos nuevos. El corto sigue en 65283.
    { 65292, "file:textures\\pes_limb_thigh2_middle.dds", false }, { 65295, "file:textures\\pes_limb_thigh2_long.dds", false },
    { 56841, "file:textures\\pes_limb_thigh2_short_classic.dds", false }, { 40710, "file:textures\\pes_limb_thigh2_middle_classic.dds", false },
    { 25350, "file:textures\\pes_limb_thigh2_long_classic.dds", false },
    // (24/12 vcc50i, Agustin: "hay que acomodar ... los calentadores con las piernas nuevas") CALENTADORES (tights_*, spats de
    // common_package ajustados a la pierna nueva): quedan a 2-3 mm de la piel y la piel se mueve con los 16 musculos (hasta 5 mm de
    // empuje y 15 mm de rebote): asomaba. Llevan sus propios datos por vertice (tools/fox/piernas/datos_calentadores.py: tipo 6, el
    // mismo empuje por musculo que la piel de abajo) y el VS de medias / calentadores (1c9bde0e) y el de sombras los mueven igual
    // que a la piel (pes_limbs.hlsli PesLegClothMove). El shader comprueba ademas la posicion de reposo: otra malla con la misma
    // cantidad de indices no se mueve.
    { 5568, "file:textures\\pes_limb_tights_short.dds", false, true },   { 8424, "file:textures\\pes_limb_tights_middle.dds", false, true },
    { 12708, "file:textures\\pes_limb_tights_long.dds", false, true },   { 4092, "file:textures\\pes_limb_tights_short_classic.dds", false, true },
    { 6372, "file:textures\\pes_limb_tights_middle_classic.dds", false, true }, { 9612, "file:textures\\pes_limb_tights_long_classic.dds", false, true },
    { 5916, "file:textures\\pes_limb_spats.dds", false, true },          { 4608, "file:textures\\pes_limb_spats_classic.dds", false, true },
};
static std::atomic<int> s_limbLogs{0};

ID3D11ShaderResourceView* LimbDataFor(uint64_t vsHash, UINT indexCount, UINT start, INT base, bool* isArm) {
    if (isArm) *isArm = false;
    // (16/12 vcc50i) tambien el VS de las sombras (c6ef0c75), solo en las piernas: la pierna se mueve con la tension (PesLegMorphT,
    // PesLegBulge) y la sombra tiene que tener la misma forma; si no, la pierna queda unos mm dentro de su propia sombra (corte en
    // la pantorrilla). La sombra por personaje (headshadow, x559) repite el dibujo con este mismo enlace.
    const bool shadowVS = vsHash == 0xc6ef0c7519ec95a5ULL, clothVS = vsHash == 0x1c9bde0e3060b6e0ULL;   // (24/12) 1c9bde0e = medias / calentadores
    if ((vsHash != 0x1c02a92ab4ae3362ULL && !shadowVS && !clothVS) || g_cfg.live[305][0] < 0.5f) return nullptr;
    for (const LimbEntry& e : kLimbs) {
        if (e.idx != indexCount) continue;
        if (e.cloth ? !(clothVS || shadowVS) : clothVS) continue;   // la prenda solo en su VS y en la sombra; la piel nunca en el VS de la prenda
        if (e.cloth && !(kParamCount > 880 && g_cfg.live[880][1] > 0.5f)) return nullptr;   // y880 = 0: como antes (la prenda no se mueve)
        if (shadowVS && e.arm) return nullptr;
        ID3D11ShaderResourceView* v = FileTextureAny(e.file);
        if (isArm) *isArm = e.arm;
        if (s_limbLogs.load(std::memory_order_relaxed) < 16) {
            s_limbLogs++;
            Log("musculos con textura: dibujo %s (%u indices, inicio %u, base %d): datos %s", e.file + 14, indexCount, start, base, v ? "enlazados en t126" : "NO CARGADOS");
        }
        return v;
    }
    return nullptr;
}

ID3D11ShaderResourceView* VeinTexture() {
    if (g_cfg.live[305][0] < 0.5f) return nullptr;
    static std::atomic<bool> s_noted{false};
    ID3D11ShaderResourceView* v = FileTextureAny("file:textures\\pes_veins_arm.dds");
    if (!s_noted.exchange(true)) Log("musculos con textura: textura de venas %s", v ? "cargada (t29 del PS)" : "NO CARGADA (falta textures\\pes_veins_arm.dds)");
    return v;
}

// (19/12 vcc50i) venas de la PIERNA nueva en relieve (tools/fox/piernas/venas_pierna.py, UV de thigh nuevo): para t29 del PS de la
// piel en los dibujos de pierna (mismo formato que la de brazos: R G pendiente, B mascara). Sin el archivo no se enlaza nada.
ID3D11ShaderResourceView* VeinTextureLeg() {
    if (g_cfg.live[305][0] < 0.5f) return nullptr;
    static std::atomic<bool> s_noted{false};
    ID3D11ShaderResourceView* v = FileTextureAny("file:textures\\pes_veins_thigh.dds");
    if (!s_noted.exchange(true)) Log("musculos con textura: venas de la pierna %s", v ? "cargadas (t29 del PS)" : "sin archivo (textures\\pes_veins_thigh.dds)");
    return v;
}

// (02/11) grupos musculares del brazo (tools/fox/torso/arm_anatomy.py): pendientes en t26 y cavidad en t30 del PS de la piel, solo
// en los dibujos del brazo (arm, arm_cap, arm_glove, arm_glove_cap: el mismo atlas)
ID3D11ShaderResourceView* ArmAnatTexture(int which) {
    if (g_cfg.live[305][0] < 0.5f) return nullptr;
    static std::atomic<bool> s_noted{false};
    ID3D11ShaderResourceView* v = FileTextureAny(which == 0 ? "file:textures\\pes_arm_anat_n.dds" : which == 1 ? "file:textures\\pes_arm_anat_c.dds" : "file:textures\\pes_arm_anat_g.dds");
    if (which == 0 && !s_noted.exchange(true)) Log("musculos del brazo: separaciones de los grupos %s", v ? "cargadas (t26 / t30 del PS)" : "NO CARGADAS (falta textures\\pes_arm_anat_n.dds)");
    return v;
}

// (26/10) variantes robusto / atletico de TorsoBody (pes_variants.hlsli): las mallas del torso (pants_*_sub 1..3) y de los brazos
// (arm, arm_cap, arm_glove, arm_glove_cap y sus capas de suciedad) se reconocen por su cantidad de indices y reciben en t127 del VS
// de la piel (1c02a92a) y de las sombras (c6ef0c75) sus datos por vertice (textures\pes_var_<malla>.dds, tools/fox/torso/
// make_variants.py). El shader solo los usa si la posicion de reposo del vertice coincide (si TorsoBody cambia, no deforma nada).
// Las del torso ademas llevan en el PS los mapas normales delta (t16 robusto, t17 atletico) y las estrias (t18).
// Solo se enlazan si alguna variante esta en uso (fila 264: general distinta de 0 o la tabla de jugadores) y x285 prendido.
struct VarEntry { UINT idx; const char* file; bool torso; };
static const VarEntry kVars[] = {
    { 26634, "file:textures\\pes_var_torso_1.dds", true }, { 27201, "file:textures\\pes_var_torso_2.dds", true },
    { 34683, "file:textures\\pes_var_torso_3.dds", true },
    { 37458, "file:textures\\pes_var_arm.dds", false },       { 37461, "file:textures\\pes_var_arm_cap.dds", false },
    { 34272, "file:textures\\pes_var_arm_glove.dds", false }, { 34278, "file:textures\\pes_var_arm_glove_cap.dds", false },
    { 36366, "file:textures\\pes_var_arm_dirt.dds", false },  { 34275, "file:textures\\pes_var_arm_glove_dirt.dds", false },
    { 32898, "file:textures\\pes_var_arm_glove_cap_dirt.dds", false },
    { 37752, "file:textures\\pes_var_arm_u.dds", false },   // (06/12) brazo nuevo del modelo unico (cuerpo_u, malla 4)
};
// (15/12 vcc50i) piernas nuevas: A (escaneo real) en el lugar del robusto, C (tension) en el del atletico; la piel y su capa de
// suciedad. Tabla aparte: las funciones de abajo que buscan en kVars ponen texturas del brazo a todo lo que no es torso. Van siempre
// que los musculos con textura (x305) esten prendidos: la tension las usa aunque nadie tenga variante.
static const VarEntry kLegVars[] = {
    { 65283, "file:textures\\pes_var_thigh2_short.dds", false },  { 47616, "file:textures\\pes_var_thigh2_middle.dds", false },
    { 34560, "file:textures\\pes_var_thigh2_long.dds", false },   { 50214, "file:textures\\pes_var_thigh2_short_dirt.dds", false },
    { 32550, "file:textures\\pes_var_thigh2_middle_dirt.dds", false }, { 19494, "file:textures\\pes_var_thigh2_long_dirt.dds", false },
    { 65289, "file:textures\\pes_var_thigh2_short_classic.dds", false }, { 49158, "file:textures\\pes_var_thigh2_middle_classic.dds", false },
    { 33030, "file:textures\\pes_var_thigh2_long_classic.dds", false },
    // (19/12 vcc50i) pierna entera: la piel y la suciedad son la misma malla en los tres largos (mismos datos por vertice).
    { 65292, "file:textures\\pes_var_thigh2_middle.dds", false }, { 65295, "file:textures\\pes_var_thigh2_long.dds", false },
    { 54594, "file:textures\\pes_var_thigh2_short_dirt.dds", false },
    { 56841, "file:textures\\pes_var_thigh2_short_classic.dds", false }, { 40710, "file:textures\\pes_var_thigh2_middle_classic.dds", false },
    { 25350, "file:textures\\pes_var_thigh2_long_classic.dds", false },
};
static std::atomic<int> s_varLogs{0};
static bool VariantsInUse() {
    if (g_cfg.live[285][0] < 0.5f || g_cfg.live[264][2] < 0.5f) return false;
    if (fabsf(g_cfg.live[264][0]) > 0.001f) return true;
    const int n = (int)(g_cfg.live[194][0] + 0.5f);
    if (g_cfg.live[264][1] > 0.5f) for (int i = 0; i < n && i < 20; i++) if (fabsf(g_cfg.live[265 + i][0]) > 0.001f) return true;
    return false;
}
ID3D11ShaderResourceView* VariantDataFor(uint64_t vsHash, UINT indexCount, bool* torso) {
    if (torso) *torso = false;
    if (vsHash != 0x1c02a92ab4ae3362ULL && vsHash != 0xc6ef0c7519ec95a5ULL) return nullptr;
    const VarEntry* e = nullptr; bool leg = false;
    for (const VarEntry& k : kVars) if (k.idx == indexCount) { e = &k; break; }
    if (!e) for (const VarEntry& k : kLegVars) if (k.idx == indexCount) { e = &k; leg = true; break; }
    if (!e) return nullptr;
    const bool baseOn = g_cfg.live[289][0] > 0.5f;   // (26/10 b) base esculpida: los datos van siempre (no solo con variantes)
    if (!baseOn && !VariantsInUse() && !(leg && g_cfg.live[305][0] > 0.5f)) return nullptr;
    ID3D11ShaderResourceView* v = FileTextureAny(e->file);
    if (torso) *torso = e->torso;
    if (s_varLogs.load(std::memory_order_relaxed) < 16) {
        s_varLogs++;
        Log("variantes del torso: dibujo %s (VS %016llx, %u indices): datos %s", e->file + 14, (unsigned long long)vsHash, indexCount, v ? "enlazados en t127" : "NO CARGADOS");
    }
    return v;
}
// (26/10 b) base esculpida (x289): la textura que corrige el normal map de TorsoBody (espalda suave; el volumen que ya muestra la
// malla sale de la textura) en t20 del PS de la piel, en todos los torsos
// (26/10 c) pelvis "sin short" (SinCamiseta, tecla 4): la malla 0 de pants_*_sub.fmdl pasa a ser piel (material del torso) con
// 3732 indices (pants_out_sub / inner / tight) o 3774 (pants_in_sub). Con el VS de la piel solo puede ser la pelvis (el short usa
// otro shader). Sus texturas propias cubren el cuadrante libre de abajo a la derecha de la del torso (el PS lo reescala a 0..1):
// detalle del normal map (t20), piel por zona (t21 / t24) y albedo (t23: su presencia le dice al PS que es la pelvis).
static bool PelvisDraw(uint64_t vsHash, UINT indexCount) {
    return vsHash == 0x1c02a92ab4ae3362ULL && (indexCount == 3732 || indexCount == 3774);
}
ID3D11ShaderResourceView* PelvisAlbedoFor(uint64_t vsHash, UINT indexCount) {
    if (!PelvisDraw(vsHash, indexCount)) return nullptr;
    ID3D11ShaderResourceView* v = FileTextureAny("file:textures\\pes_var_pelvis_alb.dds");
    static std::atomic<bool> s_noted{false};
    if (!s_noted.exchange(true)) Log("pelvis sin short: dibujo de la pelvis (%u indices), texturas %s", indexCount, v ? "cargadas (t20 / t21 / t23 / t24)" : "NO CARGADAS (faltan las pes_var_pelvis_*.dds)");
    return v;
}
// (26/10 d) detalle de piel real de la pelvis (poros y lineas finas del torso, mosaico de 22.5 cm; tools/fox/pelvis/skin_detail.py):
// t34 normal (BC5 SNORM) y t35 albedo (BC4) del PS de la piel, solo en el dibujo de la pelvis
bool PelvisDetailFor(uint64_t vsHash, UINT indexCount, ID3D11ShaderResourceView* out[2]) {
    out[0] = out[1] = nullptr;
    if (!PelvisDraw(vsHash, indexCount)) return false;
    out[0] = FileTextureAny("file:textures\\pes_var_pelvis_detail_n.dds");
    out[1] = FileTextureAny("file:textures\\pes_var_pelvis_detail_a.dds");
    static std::atomic<bool> s_noted{false};
    if (!s_noted.exchange(true)) Log("pelvis sin short: detalle de piel %s", (out[0] && out[1]) ? "cargado (t34 / t35)" : "NO CARGADO (faltan pes_var_pelvis_detail_n/_a.dds)");
    if (!(out[0] && out[1])) { out[0] = out[1] = nullptr; return false; }
    return true;
}
ID3D11ShaderResourceView* BaseTextureFor(uint64_t vsHash, UINT indexCount) {
    if (PelvisDraw(vsHash, indexCount)) return FileTextureAny("file:textures\\pes_var_pelvis_n.dds");
    if (vsHash != 0x1c02a92ab4ae3362ULL || g_cfg.live[289][0] <= 0.5f) return nullptr;
    const VarEntry* e = nullptr;
    for (const VarEntry& k : kVars) if (k.idx == indexCount) { e = &k; break; }
    if (!e) return nullptr;
    // torso: la del torso (v 0..0.5); brazos (y sus capas): la del brazo (todo su atlas)
    ID3D11ShaderResourceView* v = FileTextureAny(e->torso ? "file:textures\\pes_var_torso_base_n.dds" : "file:textures\\pes_var_arm_base_n.dds");
    static std::atomic<int> s_noted{0};
    const int bit = e->torso ? 1 : 2;
    if (!(s_noted.fetch_or(bit) & bit)) Log("base esculpida: textura del %s %s", e->torso ? "torso" : "brazo", v ? "cargada (t20 del PS de la piel)" : "NO CARGADA");
    return v;
}
// (26/10 b) piel real (x293): brillo / rugosidad (t21) y translucidez / rubor (t24) por zona del torso. (26/10 c) y de los brazos
// (pes_var_arm_skin_*: todo el atlas del brazo, cuadradas; el PS elige las uv por el tamano)
bool SkinTexturesFor(uint64_t vsHash, UINT indexCount, ID3D11ShaderResourceView* out[2]) {
    out[0] = out[1] = nullptr;
    if (vsHash != 0x1c02a92ab4ae3362ULL || g_cfg.live[293][0] <= 0.5f) return false;
    if (PelvisDraw(vsHash, indexCount)) {   // (26/10 c) la pelvis sin short
        out[0] = FileTextureAny("file:textures\\pes_var_pelvis_skin_a.dds");
        out[1] = FileTextureAny("file:textures\\pes_var_pelvis_skin_b.dds");
        return out[0] && out[1];
    }
    const VarEntry* e = nullptr;
    for (const VarEntry& k : kVars) if (k.idx == indexCount) { e = &k; break; }
    if (!e) return false;
    out[0] = FileTextureAny(e->torso ? "file:textures\\pes_var_torso_skin_a.dds" : "file:textures\\pes_var_arm_skin_a.dds");
    out[1] = FileTextureAny(e->torso ? "file:textures\\pes_var_torso_skin_b.dds" : "file:textures\\pes_var_arm_skin_b.dds");
    static std::atomic<int> s_noted{0};
    const int bit = e->torso ? 1 : 2;
    if (!(s_noted.fetch_or(bit) & bit)) Log("piel real: zonas del %s %s", e->torso ? "torso" : "brazo", (out[0] && out[1]) ? "cargadas (t21 / t24)" : "NO CARGADAS (faltan las pes_var_*_skin_a/b.dds)");
    return out[0] && out[1];
}
// (26/10) columna marcada (x288): el mapa normal delta de la columna en t19 del PS de la piel, en todos los torsos de TorsoBody
// (con o sin variante; no depende de x285)
ID3D11ShaderResourceView* SpineTextureFor(uint64_t vsHash, UINT indexCount) {
    if (vsHash != 0x1c02a92ab4ae3362ULL || g_cfg.live[288][0] <= 0.001f) return nullptr;
    bool torso = false;
    for (const VarEntry& k : kVars) if (k.idx == indexCount) { torso = k.torso; break; }
    if (!torso) return nullptr;
    ID3D11ShaderResourceView* v = FileTextureAny("file:textures\\pes_var_torso_spine_n.dds");
    static std::atomic<bool> s_noted{false};
    if (!s_noted.exchange(true)) Log("columna marcada: mapa %s", v ? "cargado (t19 del PS de la piel)" : "NO CARGADO (falta textures\\pes_var_torso_spine_n.dds)");
    return v;
}
// (26/10 d) tope del relieve (x307): inclinacion de la malla de cada version (base esculpida, atletico, robusto) respecto de la
// superficie original de TorsoBody en t31 / t32 / t33 del PS de la piel (torso: v 0..0.5; brazos y sus capas: todo el atlas del brazo;
// slots que ningun shader del juego usa: en t5..t7 quedarian texturas de otros dibujos).
// El PS la suma al normal map, limita el total y se la vuelve a restar (tools/fox/torso/torso_tilt.py)
bool TiltTexturesFor(uint64_t vsHash, UINT indexCount, ID3D11ShaderResourceView* out[3]) {
    out[0] = out[1] = out[2] = nullptr;
    if (vsHash != 0x1c02a92ab4ae3362ULL || g_cfg.live[307][0] <= 0.5f) return false;
    const VarEntry* e = nullptr;
    for (const VarEntry& k : kVars) if (k.idx == indexCount) { e = &k; break; }
    if (!e) return false;
    if (e->torso) {
        out[0] = FileTextureAny("file:textures\\pes_var_torso_tilt_b.dds");
        out[1] = FileTextureAny("file:textures\\pes_var_torso_tilt_a.dds");
        out[2] = FileTextureAny("file:textures\\pes_var_torso_tilt_r.dds");
    } else {
        out[0] = FileTextureAny("file:textures\\pes_var_arm_tilt_b.dds");
        out[1] = FileTextureAny("file:textures\\pes_var_arm_tilt_a.dds");
        out[2] = FileTextureAny("file:textures\\pes_var_arm_tilt_r.dds");
    }
    const bool ok = out[0] && out[1] && out[2];
    static std::atomic<int> s_noted{0};
    const int bit = e->torso ? 1 : 2;
    if (!(s_noted.fetch_or(bit) & bit)) Log("tope del relieve: inclinacion de la malla del %s %s", e->torso ? "torso" : "brazo", ok ? "cargada (t31 / t32 / t33 del PS de la piel)" : "NO CARGADA (faltan las pes_var_*_tilt_b/a/r.dds)");
    if (!ok) out[0] = out[1] = out[2] = nullptr;
    return ok;
}
bool VariantTextures(ID3D11ShaderResourceView* out[3]) {
    out[0] = FileTextureAny("file:textures\\pes_var_torso_rob_n.dds");
    out[1] = FileTextureAny("file:textures\\pes_var_torso_atl_n.dds");
    out[2] = FileTextureAny("file:textures\\pes_var_torso_rob_m.dds");
    static std::atomic<bool> s_noted{false};
    if (!s_noted.exchange(true)) Log("variantes del torso: mapas del PS %s / %s / %s", out[0] ? "ok" : "FALTA pes_var_torso_rob_n.dds", out[1] ? "ok" : "FALTA pes_var_torso_atl_n.dds", out[2] ? "ok" : "FALTA pes_var_torso_rob_m.dds");
    return out[0] && out[1];
}

} // namespace fx
