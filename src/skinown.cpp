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

void SkinOwnReload() {   // recarga de shaders: se vuelven a buscar los archivos
    std::lock_guard<std::mutex> lk(s_mx);
    for (auto& kv : s_own) if (kv.second.srv) s_retired.push_back(kv.second.srv);
    s_own.clear(); s_logMiss = 0;
}

}   // namespace fx
