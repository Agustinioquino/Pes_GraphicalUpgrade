// PES21 FX (14/12 q6o44g) MAPAS DE PIEL PROPIOS DE UNA CARA. Agustin: "podrias hacer un depth map para el sss especifico para esta
// cara, al igual que otras texturas para detalle en sombras".
// PES21FX\mapas_piel\<id>.dds (id = el de caras_hd / cejas por jugador: huella del mapa de normales de la cara, 12 letras) horneado
// afuera con la malla de ESA cara a 1024 (tools/sss_mapas/hornear_grosor_curvatura.py + hornear_ao_cara.py + armar_mapa_propio.py):
// R = raiz(grosor / 30 mm), G = curvatura, B = OCLUSION (0 = abierto, 1 = tapado: aletas de la nariz, cuenca, pliegues), A = 0.75
// donde hay piel (0.75 y no 1 = "mapa propio": pes_skinthk_ps lo deja pasar y pes_skinthk.hlsli sabe que B es oclusion).
// Si el archivo esta, reemplaza para esa cara al horneado automatico de skinbake.cpp (256 px por vertice) en el mismo lugar (t0 de la
// repeticion de skinthk.cpp -> buffer de pantalla t62). Sin archivo, todo sigue como antes. Se busca una vez por cara (y otra vez al
// recargar shaders). Fila 645: x = 1 apaga los mapas propios, y = fuerza de la oclusion (0 = 0.55; negativo = sin oclusion).
#include "core.h"
#include <d3d11.h>
#include <mutex>
#include <string>
#include <unordered_map>
#include <vector>
#include <DDSTextureLoader.h>

namespace fx {
namespace {
struct Own { ID3D11ShaderResourceView* srv = nullptr; };
std::mutex s_mx;
std::unordered_map<std::string, Own> s_own;
std::vector<IUnknown*> s_retired;   // nada se libera con el juego andando (como skinthk.cpp)
int s_logMiss = 0;
struct Zonas { ID3D11ShaderResourceView* v[4] = {}; bool any = false; };
std::unordered_map<std::string, Zonas> s_zonas;
}

bool SkinOwnOn() { return g_cfg.live[645][0] < 0.5f; }

// el mapa propio de esta cara o nullptr. Se llama en el dibujo de la piel de la cara (cualquier contexto)
ID3D11ShaderResourceView* SkinOwnGet(const std::string& id) {
    if (id.empty() || !SkinOwnOn() || !g_dev.dev) return nullptr;
    std::lock_guard<std::mutex> lk(s_mx);
    auto it = s_own.find(id);
    if (it != s_own.end()) return it->second.srv;
    Own o;
    if (id.size() <= 32 && id.find_first_not_of("0123456789abcdef") == std::string::npos) {
        const std::wstring p = g_cfg.baseDir + L"mapas_piel\\" + std::wstring(id.begin(), id.end()) + L".dds";
        if (GetFileAttributesW(p.c_str()) != INVALID_FILE_ATTRIBUTES) {
            ID3D11Resource* res = nullptr;
            if (FAILED(DirectX::CreateDDSTextureFromFile(g_dev.dev, p.c_str(), &res, &o.srv))) o.srv = nullptr;
            if (res) res->Release();
            Log("piel, mapas propios (645): cara %s: mapas_piel\\%s.dds %s", id.c_str(), id.c_str(), o.srv ? "cargado (reemplaza al grosor horneado solo y suma la oclusion)" : "NO se pudo leer: sigue el horneado automatico");
        } else if (s_logMiss < 40) { s_logMiss++; Log("piel, mapas propios (645): cara %s sin archivo en mapas_piel (usa el horneado automatico)", id.c_str()); }
    }
    s_own[id] = o;
    return o.srv;
}

// (24/12 q6o44g, Agustin: "hay que sumar mas mapas para mejorar el resultado de distintas cosas") CUATRO MAPAS MAS, propios de una cara. Hasta
// ahora los de translucidez / sangre, sudor, poros y frente / cuello eran UNO solo para todos los jugadores (hechos sobre otra cara o con ovalos
// pintados), asi que en cada cara caian corridos. Si mapas_piel tiene <id>_sss.dds, <id>_zonas.dds, <id>_poros.dds, <id>_poros2.dds
// (tools/sss_mapas/mapas_nuevos_cara.py, mismos canales), van en lugar de los comunes en t22 / t25 / t28 / t42 solo en esa cara; el que falte
// sigue siendo el comun. No cambia ningun shader. Fila 897: x = 1 los comunes, como antes.
bool SkinOwnZonas(const std::string& id, ID3D11ShaderResourceView* out[4]) {
    if (id.empty() || !SkinOwnOn() || g_cfg.live[897][0] > 0.5f || !g_dev.dev) return false;
    std::lock_guard<std::mutex> lk(s_mx);
    auto it = s_zonas.find(id);
    if (it == s_zonas.end()) {
        Zonas z; int n = 0;
        if (id.size() <= 32 && id.find_first_not_of("0123456789abcdef") == std::string::npos) {
            static const wchar_t* const suf[4] = { L"_sss.dds", L"_zonas.dds", L"_poros.dds", L"_poros2.dds" };
            for (int i = 0; i < 4; i++) {
                const std::wstring p = g_cfg.baseDir + L"mapas_piel\\" + std::wstring(id.begin(), id.end()) + suf[i];
                if (GetFileAttributesW(p.c_str()) == INVALID_FILE_ATTRIBUTES) continue;
                ID3D11Resource* res = nullptr;
                if (FAILED(DirectX::CreateDDSTextureFromFile(g_dev.dev, p.c_str(), &res, &z.v[i]))) z.v[i] = nullptr;
                if (res) res->Release();
                if (z.v[i]) { n++; z.any = true; } else Log("piel, mapas propios (897): cara %s: %ls NO se pudo leer, sigue el comun", id.c_str(), suf[i]);
            }
        }
        if (n) Log("piel, mapas propios (897): cara %s: %d de 4 mapas nuevos (piel fina y sangre, sudor, poros, frente y cuello)", id.c_str(), n);
        it = s_zonas.emplace(id, z).first;
    }
    for (int i = 0; i < 4; i++) out[i] = it->second.v[i];
    return it->second.any;
}

void SkinOwnReload() {   // recarga de shaders: se vuelven a buscar los archivos
    std::lock_guard<std::mutex> lk(s_mx);
    for (auto& kv : s_own) if (kv.second.srv) s_retired.push_back(kv.second.srv);
    for (auto& kv : s_zonas) for (auto* v : kv.second.v) if (v) s_retired.push_back(v);
    s_own.clear(); s_zonas.clear(); s_logMiss = 0;
}

}   // namespace fx
