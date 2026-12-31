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

// (24/12 q6o44g, Agustin: "hay como un tiron cuando cargo la cara de Messi de cerca") LA CARGA VA EN UN HILO APARTE: antes los 5 archivos de una cara
// (19 MB) se leian del disco y se subian DENTRO del dibujo de la piel, con el juego parado esperando. Ahora el primer dibujo solo los pide; hasta
// que esten (unos cuadros) esa cara usa los comunes, y entran los cinco juntos para que no se vea cambiar la piel de a pedazos.
#include <atomic>
#include <deque>
#include <thread>
#include <condition_variable>

namespace fx {
namespace {
struct Cara { ID3D11ShaderResourceView* own = nullptr; ID3D11ShaderResourceView* z[4] = {}; bool any = false, lista = false; };
std::mutex s_mx; std::condition_variable s_cv;
std::unordered_map<std::string, Cara> s_caras;
std::deque<std::string> s_cola; bool s_hilo = false; int s_gen = 0;
std::vector<IUnknown*> s_retired;   // nada se libera con el juego andando (como skinthk.cpp)
int s_logMiss = 0;

ID3D11ShaderResourceView* Leer(const std::string& id, const wchar_t* suf, int* estado) {   // estado: 0 no hay archivo, 1 cargado, 2 no se pudo leer
    *estado = 0;
    const std::wstring p = g_cfg.baseDir + L"mapas_piel\\" + std::wstring(id.begin(), id.end()) + suf;
    if (GetFileAttributesW(p.c_str()) == INVALID_FILE_ATTRIBUTES) return nullptr;
    ID3D11Resource* res = nullptr; ID3D11ShaderResourceView* v = nullptr;
    if (FAILED(DirectX::CreateDDSTextureFromFile(g_dev.dev, p.c_str(), &res, &v))) v = nullptr;   // sin contexto: se puede desde cualquier hilo
    if (res) res->Release();
    *estado = v ? 1 : 2; return v;
}

void Hilo() {
    SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_BELOW_NORMAL);
    static const wchar_t* const suf[4] = { L"_sss.dds", L"_zonas.dds", L"_poros.dds", L"_poros2.dds" };
    for (;;) {
        std::string id; int gen;
        { std::unique_lock<std::mutex> lk(s_mx); s_cv.wait(lk, [] { return !s_cola.empty(); }); id = s_cola.front(); s_cola.pop_front(); gen = s_gen; }
        const double t0 = Now(); Cara c; int e = 0, n = 0;
        c.own = Leer(id, L".dds", &e);
        if (e == 1) Log("piel, mapas propios (645): cara %s: mapas_piel\\%s.dds cargado (reemplaza al grosor horneado solo y suma la oclusion)", id.c_str(), id.c_str());
        else if (e == 2) Log("piel, mapas propios (645): cara %s: mapas_piel\\%s.dds NO se pudo leer: sigue el horneado automatico", id.c_str(), id.c_str());
        else if (s_logMiss < 40) { s_logMiss++; Log("piel, mapas propios (645): cara %s sin archivo en mapas_piel (usa el horneado automatico)", id.c_str()); }
        for (int i = 0; i < 4; i++) { c.z[i] = Leer(id, suf[i], &e); if (e == 1) { n++; c.any = true; } else if (e == 2) Log("piel, mapas propios (897): cara %s: %ls NO se pudo leer, sigue el comun", id.c_str(), suf[i]); }
        if (n) Log("piel, mapas propios (897): cara %s: %d de 4 mapas nuevos (piel fina y sangre, sudor, poros, frente y cuello); carga en segundo plano %.0f ms", id.c_str(), n, (Now() - t0) * 1000.0);
        c.lista = true;
        std::lock_guard<std::mutex> lk(s_mx);
        if (gen == s_gen) s_caras[id] = c;
        else { if (c.own) s_retired.push_back(c.own); for (auto* v : c.z) if (v) s_retired.push_back(v); }   // se recargaron los shaders mientras tanto
    }
}

const Cara* Pedir(const std::string& id) {   // con s_mx tomado. nullptr = todavia no esta (o no hay nada)
    auto it = s_caras.find(id);
    if (it != s_caras.end()) return it->second.lista ? &it->second : nullptr;
    Cara& c = s_caras[id];
    if (id.size() > 32 || id.find_first_not_of("0123456789abcdef") != std::string::npos) { c.lista = true; return &c; }
    s_cola.push_back(id);
    if (!s_hilo) { s_hilo = true; std::thread(Hilo).detach(); }
    s_cv.notify_one(); return nullptr;
}
}

bool SkinOwnOn() { return g_cfg.live[645][0] < 0.5f; }

// el mapa propio de esta cara o nullptr. Se llama en el dibujo de la piel de la cara (cualquier contexto)
ID3D11ShaderResourceView* SkinOwnGet(const std::string& id) {
    if (id.empty() || !SkinOwnOn() || !g_dev.dev) return nullptr;
    std::lock_guard<std::mutex> lk(s_mx);
    const Cara* c = Pedir(id);
    return c ? c->own : nullptr;
}

// (24/12 q6o44g, Agustin: "hay que sumar mas mapas para mejorar el resultado de distintas cosas") CUATRO MAPAS MAS, propios de una cara. Hasta
// ahora los de translucidez / sangre, sudor, poros y frente / cuello eran UNO solo para todos los jugadores (hechos sobre otra cara o con ovalos
// pintados), asi que en cada cara caian corridos. Si mapas_piel tiene <id>_sss.dds, <id>_zonas.dds, <id>_poros.dds, <id>_poros2.dds
// (tools/sss_mapas/mapas_nuevos_cara.py, mismos canales), van en lugar de los comunes en t22 / t25 / t28 / t42 solo en esa cara; el que falte
// sigue siendo el comun. No cambia ningun shader. Fila 897: x = 1 los comunes, como antes.
bool SkinOwnZonas(const std::string& id, ID3D11ShaderResourceView* out[4]) {
    if (id.empty() || !SkinOwnOn() || g_cfg.live[897][0] > 0.5f || !g_dev.dev) return false;
    std::lock_guard<std::mutex> lk(s_mx);
    const Cara* c = Pedir(id);
    for (int i = 0; i < 4; i++) out[i] = c ? c->z[i] : nullptr;
    return c && c->any;
}

void SkinOwnReload() {   // recarga de shaders: se vuelven a buscar los archivos
    std::lock_guard<std::mutex> lk(s_mx);
    for (auto& kv : s_caras) { if (kv.second.own) s_retired.push_back(kv.second.own); for (auto* v : kv.second.z) if (v) s_retired.push_back(v); }
    s_caras.clear(); s_cola.clear(); s_gen++; s_logMiss = 0;
}

}   // namespace fx
