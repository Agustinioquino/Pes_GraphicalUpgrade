// PES21 FX (22/12 vcc50i) - MENU NUEVO: los datos salen de la base que el juego tiene cargada, no de listas guardadas.
// Agustin 22/12: "la idea es que tome bien los datos propio del juego"; "tiene que ser variabel no todas las bases de datos son iguales".
// Lee los archivos de la base tal como los cargo el juego (cualquier parche, cualquier cantidad de jugadores / equipos / ligas)
// y arma lo que piden las pantallas del menu: paises -> ligas -> equipos -> plantel, los 108 valores de cada jugador, su
// apariencia, botines y guantes. Sin Windows ni D3D: el mismo archivo se compila fuera del juego para comprobarlo contra la base real.
#pragma once
#include <cstdint>
#include <filesystem>
#include <string>

namespace fx {

// Lee la base de 'dir' (Player.bin, PlayerAppearance.bin, Country.bin, Team.bin, Competition.bin, CompetitionEntry.bin,
// PlayerAssignment.bin; Boots.bin y Glove.bin si estan). false + err si falta algo o el formato no es el esperado.
// Vuelve a leer solo si cambio algun archivo (fecha o tamano). Se puede llamar desde cualquier hilo.
bool MdLoad(const std::filesystem::path& dir, std::string* err = nullptr);
bool MdReady();
std::string MdResumenJson();              // cantidades: jugadores, equipos, ligas, paises, de que carpeta y cuando se leyo
std::string MdArbolJson();                // {paises:[{k,n,ligas:[{k,c,n,eq:[id]}]}], eq:{id:{n,j:[[jugador,dorsal]]}}, jug:{id:[nombre,puesto,media,edad,pais,promesa]}}
std::string MdJugadorJson(uint32_t id);   // {id,n,m,p,pr:[108],nac,ap:[23]} o {"error":...}
std::string MdListasJson();               // {botines:[[id,nombre,color]], guantes:[[id,nombre,color]], paises:{id:nombre}}

}   // namespace fx
