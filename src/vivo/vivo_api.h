// vivo_api.h - "codigo en vivo" de PES21FX (22/12 xzklxl)
//
// Un modulo vivo es una DLL chica que la base (d3d11.dll del mod) carga desde PES21FX\vivo\*.dll y que se puede
// recompilar y cambiar CON EL JUEGO ABIERTO: la base ve que el archivo cambio, apaga la version vieja (sus ganchos
// vuelven al codigo del juego, sus variables guardan el valor) y prende la nueva en el cuadro siguiente.
//
// Reglas del contrato (C puro, para que un modulo compilado con zig / clang / MSVC hable con la base compilada con MSVC):
//   - nada de clases, std::string ni excepciones de C++ cruzando entre modulo y base: solo tipos de C y punteros.
//   - el modulo exporta UNA funcion:  extern "C" __declspec(dllexport) const VivoModulo* vivo_modulo(void);
//   - todo lo que el modulo registra (ganchos, variables, funciones por cuadro) es de ese modulo: la base lo quita sola
//     al recargar o si el modulo falla. El modulo no tiene que acordarse de nada al salir.
//   - lo que tiene que sobrevivir a una recarga va en estado(): mismo nombre = mismo bloque de memoria.
//   - registrar solo dentro de entrar(); las funciones por cuadro corren en el hilo de dibujo, despues del cuadro del juego.
#pragma once
#include <stdint.h>
#include <stddef.h>

#define VIVO_API_VERSION 1

#ifdef __cplusplus
extern "C" {
#endif

typedef struct VivoHost {
    uint32_t version;   // VIVO_API_VERSION de la base
    uint32_t size;      // sizeof(VivoHost) de la base (campos nuevos van siempre al final)

    // registro: va a PES21FX.log con "[vivo:<modulo>]" adelante
    void (*log)(const char* fmt, ...);

    // memoria que sobrevive a la recarga. Primera vez: ceros. Si el tamano crece, se copia lo que habia y el resto en cero.
    // Pedirlo de nuevo en cada entrar(): la direccion puede cambiar si cambia el tamano.
    void* (*estado)(const char* nombre, size_t bytes);

    // variable con nombre (se ve y se cambia desde el panel: GET /api/vivo, POST /api/vivo/var?n=&v=, con deshacer).
    // Si ya existia de una version anterior del modulo, *donde recibe el ultimo valor que tenia (el cambio del panel no se pierde),
    // salvo que el valor inicial escrito en el codigo haya cambiado: ahi manda el codigo.
    int (*var_float)(const char* nombre, float* donde, float minimo, float maximo, const char* ayuda);

    // funcion por cuadro (hilo de dibujo, en Present, despues del juego y antes del menu del mod)
    int (*al_cuadro)(void (*fn)(void* user), void* user);

    // gancho a una funcion del juego. direccion: absoluta (0x14...) o relativa al exe (menor que 0x10000000).
    // *original = como llamar a la funcion original. La base deja el gancho puesto para siempre y solo cambia a donde
    // salta: al recargar o fallar el modulo, salta derecho al original (nunca queda una direccion rota).
    int (*gancho)(uint64_t direccion, void* detour, void** original);

    uint64_t (*exe_base)(void);          // PES2021.exe en memoria
    void*    (*d3d_device)(void);        // ID3D11Device* del juego (sin AddRef)
    void*    (*d3d_contexto)(void);      // ID3D11DeviceContext* inmediato (sin AddRef)

    // filas del mod (PES21FX.ini, las de siempre: fila 0..kParamCount-1, componente 0..3 = x y z w). fila_set no guarda
    // el ini y la base anota como estaba: al apagar el modulo la fila vuelve sola, salvo que la hayan movido a mano despues.
    float (*fila)(int fila, int comp);
    void  (*fila_set)(int fila, int comp, float v);

    // texto en pantalla (solo este cuadro). color 0xAARRGGBB. x y en pixeles del back buffer.
    void (*texto)(float x, float y, uint32_t color, const char* s);
    // rectangulo lleno (solo este cuadro)
    void (*rect)(float x0, float y0, float x1, float y1, uint32_t color);

    uint64_t (*cuadro)(void);            // numero de cuadro de la base
    double   (*ahora)(void);             // segundos (reloj de alta precision)
    // modo del juego: 7 menu, 8 amistoso, 9 copa, 13 editar, 18 liga, 19 Liga Master, 20 Ser Leyenda, 52 entrenamiento...
    // -1 = no se sabe todavia. En los modos online la base apaga todos los modulos y los vuelve a prender al salir.
    int      (*modo)(void);
} VivoHost;

typedef struct VivoModulo {
    uint32_t version;                    // VIVO_API_VERSION con que se compilo
    const char* nombre;                  // nombre corto, sin espacios
    const char* descripcion;
    int  (*entrar)(const VivoHost* h);   // 0 = ok; otro = no se prende (la base lo anota)
    void (*salir)(void);                 // opcional (puede ser NULL)
} VivoModulo;

#ifdef _WIN32
#define VIVO_EXPORTA extern "C" __declspec(dllexport)
#else
#define VIVO_EXPORTA extern "C" __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
}

// Ganchos: corren en hilos del juego, fuera de la proteccion de la base. Escribir el cuerpo asi: si falla, el modulo se apaga
// solo y esa llamada sigue con la segunda parte (normalmente la funcion original).
//   static float MiFn(float h) { return vivo_protegido([&] { return Original(h) * 2; }, [&] { return Original(h); }); }
// Si la original CAMBIA algo (abre un archivo, suma un gol), llamarla afuera y proteger solo lo propio: si no, un fallo despues de
// llamarla la correria dos veces. Modelo: tools/vivo/modulos/archivos.cpp.
// OJO: con clang / zig un __try NO atrapa un acceso malo escrito directo adentro, solo los de una funcion que se llama desde
// ahi. Por eso el cuerpo va en vivo_aparte, que nunca se incrusta. No escribir __try a mano en los modulos.
#ifdef _WIN32
#if defined(__clang__) || defined(__GNUC__)
#define VIVO_NOINLINE __attribute__((noinline))
#else
#define VIVO_NOINLINE __declspec(noinline)
#endif
template <class F> VIVO_NOINLINE auto vivo_aparte(F& f) -> decltype(f()) { return f(); }
template <class F, class G> auto vivo_protegido(F cuerpo, G si_falla) -> decltype(cuerpo()) {
    __try { return vivo_aparte(cuerpo); } __except (1) { }
    return si_falla();
}
#else
template <class F, class G> auto vivo_protegido(F cuerpo, G) -> decltype(cuerpo()) { return cuerpo(); }
#endif
#endif
