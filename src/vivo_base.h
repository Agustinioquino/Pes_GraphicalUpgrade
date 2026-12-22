// vivo_base.h - nucleo portable del codigo en vivo (22/12 xzklxl). Sin windows.h: lo de cada sistema va en vivo_plat::
// (vivo_win.cpp en el juego; tools/vivo/prueba/plataforma_posix.cpp en la prueba del contenedor).
#pragma once
#include "vivo/vivo_api.h"
#include <string>
#include <vector>
#include <cstdint>

namespace vivo_plat {
void*  Cargar(const std::string& ruta, std::string& err);
void*  Simbolo(void* lib, const char* nombre);
void   Liberar(void* lib);
bool   Fecha(const std::string& ruta, uint64_t& mtime, uint64_t& tam);   // false = no existe
bool   Copiar(const std::string& de, const std::string& a);
std::vector<std::string> Listar(const std::string& carpeta, const char* ext);   // nombres (sin carpeta)
void   CrearCarpeta(const std::string& c);
// corre fn(arg) atrapando fallos de memoria / division / etc. false = fallo (codigo y direccion donde paso)
bool   Protegido(void (*fn)(void*), void* arg, unsigned& codigo, uint64_t& donde);
void*  MemEjecutable(size_t bytes);
int    Gancho(uint64_t dir, void* detour, void** original);   // 0 = ok: lo crea APAGADO (MinHook en el juego)
int    GanchoPrender(uint64_t dir);                           // desde aca el juego puede entrar
uint64_t ExeBase();
void*  Device(); void* Contexto();
float  Fila(int f, int c); void FilaSet(int f, int c, float v);
void   LogLinea(const char* s);
double Ahora();
bool   ExePermiteGanchos();                  // false = exe de otra version: las direcciones no valen
int    Modo();                               // indice del modo de juego (tabla 0x14350aa70), -1 = sin dato
bool   RangoDeModulo(void* lib, uint64_t& ini, uint64_t& fin);   // memoria de la DLL cargada (para saber de quien es un fallo)
}

namespace vivo {
struct TextoCuadro { float x, y, x1, y1; uint32_t color; std::string s; bool rect; };
void Iniciar(const std::string& carpeta);   // carpeta = ...\PES21FX\vivo (si no existe, el sistema no hace nada)
bool Activo();
void Cuadro();                               // hilo de dibujo, una vez por cuadro
void TomarDibujos(std::vector<TextoCuadro>& out);   // lo que pidieron dibujar este cuadro (el menu del mod lo dibuja)
bool HayDibujos();                           // hay algo para dibujar (con el menu cerrado el overlay no corre si no hace falta)
std::string Json();                          // estado para el panel
std::string Http(const std::string& metodo, const std::string& ruta, const std::string& query, const std::string& cuerpo, int& codigo);
void FalloEnDireccion(uint64_t rip, unsigned codigo);   // fallo de otro hilo (gancho): si cae en un modulo, se apaga
void Recargar(const std::string& nombre);    // vacio = todos (tambien vuelve a prender los apagados a mano)
void ApagarModulo(const std::string& nombre);   // queda apagado hasta Recargar o hasta que cambie el archivo

// LISTA DE CAMBIOS: todo lo que el codigo en vivo y el panel movieron y como estaba antes. ComoEstaba() devuelve todo junto.
// Si despues alguien movio esa opcion a mano (el menu), manda la mano: esa no se toca.
void AnotarFila(const std::string& quien, int f, int c, float antes, float puesto);   // un cambio hecho afuera de los modulos (panel)
void ComoEstaba();                           // apaga los modulos, devuelve filas y variables (se hace en el proximo Cuadro)
float FilaParaGuardar(int f, int c, float viva);   // lo que tiene que ir al ini: si la fila la puso un modulo, el valor de antes
struct InfoModulo { std::string nombre, estado, descripcion, error; bool prendido; };
struct InfoVar { std::string nombre, ayuda; float valor, minimo, maximo, defecto; };
struct InfoCambio { std::string quien, que; float antes, ahora; };
void Estado(std::vector<InfoModulo>& mods, std::vector<InfoVar>& vars, std::vector<InfoCambio>& cambios);   // para el menu
bool PonerVar(const std::string& nombre, float v, bool conDeshacer);   // false = no existe o no esta viva
}
